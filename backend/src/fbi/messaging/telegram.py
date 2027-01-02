"""The readers' bot, on Telegram's side (UX-537): the calls. What it says is ``fbi.api.bot``; whose chat is whose, ``fbi.customer.telegram``.

    send       one message with its buttons; what became of it: ``sent``, ``stopped`` (the reader stopped the bot), ``later`` or ``refused``
    act        something in the group: a person in or out, a message out (UX-538)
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

from fbi.customer import community
from fbi.customer import telegram as rules
from fbi.customer.bot_say import Do, Key, Say
from fbi.customer.bot_texts import EN, ES
from fbi.customer.community_texts import C_REPORT

log = structlog.get_logger("messaging.telegram")

TIMEOUT_S: Final = 10.0
WEBHOOK_PATH: Final = "/api/v1/telegram/readers"
UPDATES: Final = ("message", "edited_message", "callback_query", "my_chat_member", "chat_member", "chat_join_request")
"""What the bot is told of: what readers write, the buttons they press and that they stopped it; and in PrediGol's group what is written, who asks to join, who
comes and who goes. ``chat_member`` is only told to who asks for it by name."""
COMMANDS: Final = (("menu", "c_menu"), ("partidos", "c_matches"), ("picks", "c_picks"), ("membresia", "c_membership"), ("avisos", "c_notices"), ("cuenta", "c_account"),
                   ("cuotas", "c_odds"), ("aprender", "c_learn"), ("juegos", "c_games"), ("ayuda", "c_help"), ("persona", "c_person"))
COMMANDS_EN: Final = (("menu", "c_menu"), ("matches", "c_matches"), ("picks", "c_picks"), ("membership", "c_membership"), ("notices", "c_notices"), ("account", "c_account"),
                      ("odds", "c_odds"), ("learn", "c_learn"), ("games", "c_games"), ("help", "c_help"), ("person", "c_person"))
GROUP_COMMANDS: Final = (("reportar", C_REPORT),)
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


ADMIN_RIGHTS: Final = ("is_anonymous", "can_manage_chat", "can_delete_messages", "can_manage_video_chats", "can_restrict_members", "can_promote_members", "can_change_info",
                       "can_invite_users", "can_post_stories", "can_edit_stories", "can_delete_stories", "can_pin_messages", "can_manage_topics")


def rights(*, of_the_owner: bool) -> dict[str, bool]:
    """An administrator's permissions as Telegram wants them, every one said: the bot's, only what it needs; the owner's, who has to be able to give them."""
    needs = {"can_manage_chat", *community.RIGHTS, *({"can_promote_members"} if of_the_owner else ())}
    return {name: name in needs for name in ADMIN_RIGHTS}


def markup(say: Say) -> dict[str, Any] | None:
    """The buttons under a message, the box that opens to answer it, or the button with which the owner makes the group."""
    if say.ask is not None:
        return {"force_reply": True, "input_field_placeholder": say.ask[:64]}
    if say.choose_group is not None:
        wanted = {"request_id": 1, "chat_is_channel": False, "chat_is_forum": True, "chat_is_created": True,
                  "user_administrator_rights": rights(of_the_owner=True), "bot_administrator_rights": rights(of_the_owner=False)}
        return {"keyboard": [[{"text": say.choose_group, "request_chat": wanted}]], "resize_keyboard": True, "one_time_keyboard": True}
    if say.clear:
        return {"remove_keyboard": True}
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

    def write(self, say: Say) -> Answer:
        """One message. A format Telegram refuses (400) goes once more as plain text without its buttons: what is said is never lost for how it looks."""
        where: dict[str, Any] = {"chat_id": say.chat_id}
        if say.thread is not None:
            where["message_thread_id"] = say.thread
        if say.reply_to is not None:
            where["reply_parameters"] = {"message_id": say.reply_to, "allow_sending_without_reply": True}
        if say.quiet:
            where["disable_notification"] = True
        keys = markup(say)
        got = self.call("sendMessage", **where, text=say.html, parse_mode="HTML", link_preview_options={"is_disabled": True},
                        **({"reply_markup": keys} if keys is not None else {}))
        return self.call("sendMessage", **where, text=plain(say.html)) if got.status == 400 else got

    def send(self, say: Say) -> Sent:
        return became(self.write(say))

    def act(self, do: Do) -> bool:
        """Something in the group; whether Telegram did it."""
        return self.call(do.method, **do.params).ok

    def heard(self, press_id: str) -> None:
        self.call("answerCallbackQuery", callback_query_id=press_id)


def became(got: Answer) -> Sent:
    """What an answer of Telegram means for a message."""
    if got.ok:
        return "sent"
    if got.status == 403:
        return "stopped"
    return "later" if got.status in (0, 429) or got.status >= 500 else "refused"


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
        bot.call("setMyCommands", commands=[{"command": c, "description": texts[words]} for c, words in commands], scope={"type": "all_private_chats"}, **only)
        bot.call("setMyDescription", description=texts["description"], **only)
        bot.call("setMyShortDescription", short_description=texts["about"], **only)
    bot.call("setMyCommands", commands=[{"command": c, "description": says} for c, says in GROUP_COMMANDS], scope={"type": "all_group_chats"})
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
