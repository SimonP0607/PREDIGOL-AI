"""The readers' bot, on Telegram's side (UX-537): the calls. What it says is ``fbi.customer.bot``; whose chat is whose, ``fbi.customer.telegram``.

    send       one message with its buttons; what became of it: ``sent``, ``stopped`` (the reader stopped the bot), ``later`` or ``refused``
    heard      a button was pressed: Telegram stops its little clock
    register   the webhook, the menu of commands and the bot's own page, told to Telegram by the messenger when it starts (fbi.messaging.runner): the
               day the owner writes the key on the server everything is on, and nobody has to run anything

Nothing is raised for an answer of Telegram, and its key is never in an error or a log line: the address of a call carries it.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime
from html import unescape
from typing import Any, Final, Literal

import httpx
import psycopg
import structlog

from fbi.customer import telegram as rules
from fbi.customer.bot import Key, Say
from fbi.customer.bot_texts import EN, ES

log = structlog.get_logger("messaging.telegram")

TIMEOUT_S: Final = 10.0
WEBHOOK_PATH: Final = "/api/v1/telegram/readers"
UPDATES: Final = ("message", "callback_query", "my_chat_member")
"""What the bot is told of: what readers write, the buttons they press and that they stopped it. Nothing of a group, a channel or an edited message."""
COMMANDS: Final = (("menu", "c_menu"), ("picks", "c_picks"), ("partidos", "c_matches"), ("membresia", "c_membership"), ("avisos", "c_notices"),
                   ("ayuda", "c_help"), ("persona", "c_person"))
COMMANDS_EN: Final = (("menu", "c_menu"), ("picks", "c_picks"), ("matches", "c_matches"), ("membership", "c_membership"), ("notices", "c_notices"),
                      ("help", "c_help"), ("person", "c_person"))
Sent = Literal["sent", "stopped", "later", "refused"]


@dataclass(frozen=True, slots=True)
class Answer:
    ok: bool
    status: int
    result: Any = None


def web_base() -> str:
    return os.environ.get("FBI_WEB_BASE_URL", "").rstrip("/")


def _key(k: Key) -> dict[str, str]:
    out = {"text": k.text}
    if k.data is not None:
        out["callback_data"] = k.data
    else:
        out["url"] = k.link or f"{web_base()}{k.page}"
    if k.main:
        out["style"] = "success"
    return out


def markup(say: Say) -> dict[str, Any] | None:
    """The buttons under a message, or the box that opens to answer it."""
    if say.ask is not None:
        return {"force_reply": True, "input_field_placeholder": say.ask[:64]}
    return {"inline_keyboard": [[_key(k) for k in row] for row in say.keys]} if say.keys else None


def plain(html: str) -> str:
    return unescape(re.sub(r"</?(?:b|i)>", "", html))


class Telegram:
    def __init__(self, key: str, *, transport: httpx.BaseTransport | None = None) -> None:
        self._key = key
        self._http = httpx.Client(base_url="https://api.telegram.org", timeout=TIMEOUT_S, transport=transport or httpx.HTTPTransport(retries=1))

    def close(self) -> None:
        self._http.close()

    def call(self, method: str, **params: Any) -> Answer:
        try:
            r = self._http.post(f"/bot{self._key}/{method}", json=params)
        except httpx.HTTPError as exc:
            log.warning("telegram.unreachable", method=method, error=type(exc).__name__)
            return Answer(False, 0)
        try:
            body = r.json()
        except ValueError:
            body = {}
        ok = r.status_code == 200 and isinstance(body, dict) and body.get("ok") is True
        if not ok:
            log.warning("telegram.refused", method=method, status=r.status_code)
        return Answer(ok, r.status_code, body.get("result") if isinstance(body, dict) else None)

    def send(self, say: Say, *, quiet: bool = False) -> Sent:
        """One message. A format Telegram refuses (400) goes once more as plain text without its buttons: what is said is never lost for how it looks."""
        params: dict[str, Any] = {"chat_id": say.chat_id, "text": say.html, "parse_mode": "HTML", "link_preview_options": {"is_disabled": True}}
        keys = markup(say)
        if keys is not None:
            params["reply_markup"] = keys
        if quiet:
            params["disable_notification"] = True
        got = self.call("sendMessage", **params)
        if got.status == 400:
            got = self.call("sendMessage", chat_id=say.chat_id, text=plain(say.html))
        if got.ok:
            return "sent"
        if got.status == 403:
            return "stopped"
        return "later" if got.status in (0, 429) or got.status >= 500 else "refused"

    def heard(self, press_id: str) -> None:
        self.call("answerCallbackQuery", callback_query_id=press_id)


def from_env(transport: httpx.BaseTransport | None = None) -> Telegram | None:
    key = rules.token()
    return Telegram(key, transport=transport) if key else None


def register(conn: psycopg.Connection[Any], bot: Telegram, *, at: datetime) -> str | None:
    """Tell Telegram where the bot answers, its commands and what its page says; keep its user name, which the site needs for the link. None when Telegram
    did not take it: the messenger tries again on its next cycle. Doing it again changes nothing."""
    key, base = rules.token(), web_base()
    if key is None or not base.startswith("https://"):
        return None
    me = bot.call("getMe")
    name = me.result.get("username") if me.ok and isinstance(me.result, dict) else None
    if not isinstance(name, str):
        return None
    hook = bot.call("setWebhook", url=f"{base}{WEBHOOK_PATH}", secret_token=rules.webhook_secret(key), allowed_updates=list(UPDATES), max_connections=10)
    if not hook.ok:
        return None
    for language, texts, commands in ((None, ES, COMMANDS), ("en", EN, COMMANDS_EN)):
        only = {"language_code": language} if language else {}
        bot.call("setMyCommands", commands=[{"command": c, "description": texts[words]} for c, words in commands], **only)
        bot.call("setMyDescription", description=texts["description"], **only)
        bot.call("setMyShortDescription", short_description=texts["about"], **only)
    rules.registered(conn, name, at=at)
    log.info("telegram.registered", bot=name)
    return name


_registered: str | None = None
"""The bot this process has told Telegram about, by its webhook's secret: done once for each start of the messenger, and again if the key changes."""


def keep_registered(conn: psycopg.Connection[Any], *, at: datetime, transport: httpx.BaseTransport | None = None) -> bool:
    """A step of the messenger's cycle: until Telegram takes it, and then nothing. True when it was done now."""
    global _registered
    key = rules.token()
    if key is None or _registered == rules.webhook_secret(key):
        return False
    bot = Telegram(key, transport=transport)
    try:
        done = register(conn, bot, at=at) is not None
    finally:
        bot.close()
    if done:
        _registered = rules.webhook_secret(key)
    return done
