"""PrediGol's bot for the readers in Telegram (UX-537), through its webhook and a real database, with a Telegram made of memory.

* The webhook answers whoever brings the secret and nobody else; a group, an edited message or a bot are not answered.
* Linking: a one-use code of ten minutes; a chat is of one account at a time, and a link never takes it from the one that has it; the reader's other devices are
  told; without an account the bot says what PrediGol is and never what is of somebody.
* (SEG-043) The owner's chat asks for his password and his code; whoever links one is told by e-mail and it is in the trail; an account that is recovered or
  disabled loses its chat; and the owner's answer reaches who asked, whatever the question says.
* What it says of the day never carries a selection, a price nor a probability; «Solo fútbol», the legal texts and the membership rule here as on the page.
* The help answers what the page's assistant answers. A question is a ticket of the inbox: the owner reads it in his chat, his reply reaches the reader and
  stays in the console, and an answer written in the console arrives in Telegram too; to who left, by e-mail.
* No notice goes to the chat (UX-594): it says where they arrive.
* The export tells the link and anonymising the account deletes it.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.routers import telegram_bot
from fbi.auth import anonymize, crypto, recovery, service, throttle, tokens, totp
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from fbi.customer import consents, membership, privacy, support, telegram, wellbeing
from fbi.customer import push as push_rules
from fbi.customer.db import write_connection
from fbi.messaging import notices, push, push_jobs
from fbi.messaging import telegram as wire
from fbi.messaging.templates import render
from tests.integration.conftest import Seed
from tests.integration.helpers import forget_memberships, forget_sign_in_failures, scalar
from tests.integration.signed_in import SAME_SITE, principal
from tests.integration.test_picks_notice_ux521 import World as Picks

pytestmark = pytest.mark.integration

READER = "laura.ux537@example.org"
OTHER = "otro.ux537@example.org"
OWNER = "dueno.ux537@predigol.test"
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
KEY = "7654321" + ":" + "r" * 35
AT = datetime(2026, 11, 7, 15, 0, tzinfo=UTC)
"""Saturday, 10:00 in Bogotá."""
LAURA, ANOTHER, SIMON, NOBODY = 501, 502, 503, 504
"""The chats: the reader's, the other reader's, the owner's and one that has not linked anything."""
DOOR = "/api/v1/telegram/readers"


class FakeTelegram:
    """What Telegram would have received; ``refuses`` makes it answer that to a chat."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.refuses: dict[int, int] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        method, body = request.url.path.rsplit("/", 1)[-1], json.loads(request.content or b"{}")
        self.calls.append((method, body))
        status = self.refuses.get(body.get("chat_id", 0), 200) if method == "sendMessage" else 200
        if status != 200:
            return httpx.Response(status, json={"ok": False, "error_code": status, "description": "refused"})
        return httpx.Response(200, json={"ok": True, "result": {"username": "PrediGolBot"} if method == "getMe" else True})

    def said(self, chat: int) -> list[dict[str, Any]]:
        """The messages of a chat since the last look."""
        mine = [b for m, b in self.calls if m == "sendMessage" and b["chat_id"] == chat]
        self.calls = [(m, b) for m, b in self.calls if not (m == "sendMessage" and b["chat_id"] == chat)]
        return mine


def keys(message: dict[str, Any]) -> dict[str, str]:
    """A message's buttons: what each one says, and what it does."""
    rows = message.get("reply_markup", {}).get("inline_keyboard", [])
    return {k["text"]: k.get("callback_data") or k["url"].replace("https://predigol.example", "") for row in rows for k in row}


def wipe(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as conn:
        forget_memberships(conn)
        with conn.transaction():
            conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            for table in ("customer.telegram_links", "customer.telegram_bot", "customer.product_events", "customer.messages_outbox", "customer.preferences",
                          "customer.favorites", "customer.wellbeing", "customer.ticket_messages", "customer.support_tickets", "customer.consents"):
                conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM audit.notifications WHERE kind = 'ticket_new'")
        conn.execute("DELETE FROM auth.sessions")
        conn.execute("DELETE FROM auth.audit_events")
        conn.execute("DELETE FROM auth.users")


@pytest.fixture(scope="module")
def database(migrated_database: str, seed: Seed) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    reset_cache()
    reset_session_settings()
    wipe(migrated_database)
    for email, name, role in ((READER, "Laura Gómez", "USER"), (OTHER, "Otro Lector", "USER"), (OWNER, "Simón Pérez", "SUPER_ADMIN")):
        service.create_user_unattended(email=email, display_name=name, role=role, password=PASSWORD, language="es", timezone="America/Bogota")
    yield migrated_database
    wipe(migrated_database)
    mp.undo()
    reset_cache()
    reset_session_settings()


@pytest.fixture()
def tg(database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeTelegram]:
    """A bot registered, nobody linked and nothing asked, on a Saturday at ten."""
    throttle.reset_all()
    forget_sign_in_failures()
    telegram_bot.CHATS.reset()
    telegram_bot.REPORTS.reset()
    fake = FakeTelegram()
    for name in (support.SWITCH, "FBI_EMAIL_REPLY_TO", "FBI_SIGNUP", "FBI_MEMBERSHIP_ENFORCE", push_rules.SWITCH, push_rules.INBOX_SWITCH):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(telegram.TOKEN_ENV, KEY)
    monkeypatch.setenv("FBI_WEB_BASE_URL", "https://predigol.example")
    monkeypatch.setenv("FBI_SUPPORT_WHATSAPP", "573016355952")
    monkeypatch.setenv("FBI_CONSENT_GATE", "off")
    monkeypatch.setattr(telegram_bot, "TRANSPORT", httpx.MockTransport(fake))
    with psycopg.connect(database, autocommit=True) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            for table in ("customer.telegram_links", "customer.messages_outbox", "customer.ticket_messages", "customer.support_tickets", "customer.push_notices",
                          "customer.push_subscriptions", "customer.favorites", "customer.wellbeing", "customer.preferences"):
                conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM audit.notifications WHERE kind = 'ticket_new'")
        telegram.registered(conn, "PrediGolBot", at=AT)
    set_clock(FrozenClock(AT))
    yield fake
    set_clock(SystemClock())


def client(email: str) -> TestClient:
    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


def uid(dsn: str, email: str) -> int:
    with psycopg.connect(dsn) as conn:
        return int(scalar(conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,))))


def told(update: dict[str, Any], *, secret: str | None = None) -> int:
    """An update as Telegram brings it."""
    given = telegram.webhook_secret(KEY) if secret is None else secret
    return TestClient(create_app()).post(DOOR, json=update, headers={"X-Telegram-Bot-Api-Secret-Token": given}).status_code


def wrote(chat: int, text: str | None, *, to: dict[str, Any] | None = None, language: str = "es", kind: str = "private", **more: Any) -> dict[str, Any]:
    """A message of a reader, or their answer to one of the bot's (``to``), which Telegram quotes as plain text."""
    message = {"message_id": 1, "chat": {"id": chat, "type": kind}, "from": {"id": chat, "is_bot": False, "language_code": language}, **more}
    if text is not None:
        message["text"] = text
    if to is not None:
        message["reply_to_message"] = {"from": {"is_bot": True}, "text": wire.plain(to["text"])}
    return {"update_id": 1, "message": message}


def pressed(chat: int, data: str, language: str = "es", *, under: dict[str, Any] | None = None) -> dict[str, Any]:
    """A button. ``under``: the message it is in, which Telegram brings as plain text."""
    message: dict[str, Any] = {"chat": {"id": chat, "type": "private"}, **({"text": wire.plain(under["text"])} if under else {})}
    return {"update_id": 1, "callback_query": {"id": "77", "from": {"id": chat, "language_code": language}, "data": data, "message": message}}


def one(tg: FakeTelegram, update: dict[str, Any], chat: int | None = None) -> dict[str, Any]:
    """What the bot answered: one message."""
    assert told(update) == 204
    where = chat or (update.get("message") or update["callback_query"]["message"])["chat"]["id"]
    [message] = tg.said(where)
    assert message["parse_mode"] == "HTML" and len(message["text"]) < 4096
    return message


def link(tg: FakeTelegram, email: str, chat: int) -> dict[str, Any]:
    r = client(email).post("/api/v1/me/telegram/link", json={"password": PASSWORD} if email == OWNER else None)
    assert r.status_code == 201, r.text
    return one(tg, wrote(chat, f"/start {r.json()['url'].split('start=')[1]}"))


# ── the door ─────────────────────────────────────────────────────────────────────────

def test_only_telegram_is_answered_and_only_in_a_private_chat(tg: FakeTelegram, monkeypatch: pytest.MonkeyPatch) -> None:
    hello = wrote(NOBODY, "hola")
    assert told(hello, secret="") == told(hello, secret="x" * 64) == told(hello, secret=KEY) == 404, "without the secret there is no such route"
    assert tg.calls == []
    for update in (wrote(-100123, "hola", kind="supergroup"), {"update_id": 1, "edited_message": hello["message"]}, {"update_id": 1}, {},
                   {"update_id": 1, "message": {"chat": {"id": "x", "type": "private"}, "text": "hola"}}):
        assert told(update) == 204
    assert tg.calls == [], "a group, an edition and what it does not know have no answer"
    monkeypatch.delenv(telegram.TOKEN_ENV)
    assert told(hello) == 404, "without the bot's key nobody can be Telegram"


def test_a_failure_is_said_and_never_brings_the_message_back(tg: FakeTelegram, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any, **__: Any) -> None:
        raise RuntimeError("zzq")

    monkeypatch.setattr(telegram, "reader_of", broken)
    assert "No pude responderte ahora" in one(tg, wrote(NOBODY, "hola"))["text"]
    assert "couldn't answer" in one(tg, pressed(NOBODY, "m", language="de"))["text"]
    for _ in range(40):
        assert told(wrote(NOBODY, "hola")) == 204
    assert len(tg.said(NOBODY)) == 28, "thirty a minute from one chat, and no more"


# ── who is there ─────────────────────────────────────────────────────────────────────

def test_without_an_account_it_says_what_predigol_is_and_nothing_of_anybody(tg: FakeTelegram, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_MEMBERSHIP_PRICE_COP", "150000")
    monkeypatch.setenv("FBI_MEMBERSHIP_PRICE_USD", "off")
    hello = one(tg, wrote(NOBODY, "/start"))
    assert hello["text"].startswith("¡Hola! 👋 Soy la ayuda de PrediGol") and "PrediGol no recibe apuestas y es solo para mayores de 18 años." in hello["text"]
    assert keys(hello) == {"Qué es PrediGol": "f:faq:what_is", "Cuánto cuesta": "s.q", "Conectar mi cuenta": "/help#telegram", "No puedo entrar": "k:signin:start",
                           "Escribir por WhatsApp": "https://wa.me/573016355952"}, "registering is closed: not offered"
    for data in ("p", "g", "s", "ac", "x", "x1", "t1:1", "t2:1", "w.n", "m.1", "o"):
        assert one(tg, pressed(NOBODY, data))["text"].startswith("Para eso necesito saber quién eres."), data
    person = one(tg, pressed(NOBODY, "w"))
    assert keys(person)["Escribir por WhatsApp"] == "https://wa.me/573016355952"
    assert one(tg, wrote(NOBODY, "/start", language="en"))["text"].startswith("Hi! 👋 I'm PrediGol's help")
    price = one(tg, wrote(NOBODY, "¿cuánto cuesta?"))
    assert price["text"].startswith("<b>La membresía cuesta $\u00a0150.000 al mes</b>") and "no hay cobros automáticos" in price["text"]
    assert "Aquí no se paga nada" in one(tg, pressed(NOBODY, "f:faq:how_pay"))["text"] or "En tu perfil, en «Membresía»" in one(tg, pressed(NOBODY, "f:faq:how_pay"))["text"]


def test_the_link_is_used_once_and_lasts_ten_minutes(tg: FakeTelegram, database: str) -> None:
    c = client(READER)
    state = c.get("/api/v1/me/telegram").json()
    assert state == {"bot": "PrediGolBot", "linked_at": None, "stopped": False, "group": None, "identity": False}
    first, second = (c.post("/api/v1/me/telegram/link").json() for _ in range(2))
    assert second["url"].startswith("https://t.me/PrediGolBot?start=") and second["expires_at"].startswith("2026-11-07T15:10")
    assert second["qr_svg"].startswith("data:image/svg+xml") and second["qr_svg"] != first["qr_svg"], "for the phone of who reads on a computer"
    code = second["url"].split("start=")[1]
    with psycopg.connect(database) as conn:
        kept = conn.execute("SELECT l::text FROM customer.telegram_links l").fetchone()
    assert kept is not None and code not in kept[0], "the code itself is not kept"
    assert "Ese enlace ya no sirve" in one(tg, wrote(LAURA, f"/start {first['url'].split('start=')[1]}"))["text"], "a new link replaces the previous one"
    hello = one(tg, wrote(LAURA, f"/start {code}"))
    assert hello["text"].startswith("<b>¡Hola, Laura! 👋</b>\nEste Telegram ya está conectado a tu cuenta l…7@example.org."), "whose account it is, for who opened somebody else's link"
    assert "<b>Vas 2 de 6</b>\n✅ Crear tu cuenta\n✅ Conectar Telegram\n▫️ Elegir tus equipos" in hello["text"]
    assert keys(hello) == {"Elegir mis equipos": "/profile/football", "Marcar mis casas": "/profile/houses", "Activar mis avisos": "n.a", "Aprender a leer un pick": "l.1",
                           "Ver todo en lo que ayudo": "m"}
    assert "Ese enlace ya no sirve" in one(tg, wrote(ANOTHER, f"/start {code}"))["text"], "used"
    assert c.get("/api/v1/me/telegram").json()["linked_at"].startswith("2026-11-07T15:00")
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT title, url FROM customer.push_notices WHERE user_id = %s", (uid(database, READER),)).fetchall() == [
            ("Conectaste Telegram", "/help")], "whoever did not do it finds out"
    late = c.post("/api/v1/me/telegram/link").json()["url"].split("start=")[1]
    set_clock(FrozenClock(AT + timedelta(minutes=10)))
    assert "dura diez minutos" in one(tg, wrote(ANOTHER, f"/start {late}"))["text"]
    for wrong in ("x", "A" * 43, "../../etc", "%27"):
        assert "Ese enlace ya no sirve" in one(tg, wrote(ANOTHER, f"/start {wrong}"))["text"]


def test_a_chat_is_of_one_account_and_an_account_that_is_not_active_has_none(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    # a link of another account does not take it (SEG-043): one tap on a link that somebody sent, and the questions of the readers would stop reaching the owner
    refused = link(tg, OTHER, LAURA)
    assert "ya está conectado a otra cuenta" in refused["text"] and keys(refused) == {"Desconectar este Telegram": "x", "↩ Menú": "m"}
    assert client(READER).get("/api/v1/me/telegram").json()["linked_at"] is not None and client(OTHER).get("/api/v1/me/telegram").json()["linked_at"] is None
    assert "¡Hola, Laura! 👋" in one(tg, wrote(LAURA, "/menu"))["text"]
    # who holds the chat moves it: unlinked first, and the same link works
    c = client(OTHER)
    code = c.post("/api/v1/me/telegram/link").json()["url"].split("start=")[1]
    assert "ya está conectado a otra cuenta" in one(tg, wrote(LAURA, f"/start {code}"))["text"]
    one(tg, pressed(LAURA, "x1"))
    assert "¡Hola, Otro! 👋" in one(tg, wrote(LAURA, f"/start {code}"))["text"] and c.get("/api/v1/me/telegram").json()["linked_at"] is not None
    link(tg, READER, ANOTHER)
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE auth.users SET status = 'disabled' WHERE email = %s", (READER,))
        try:
            assert "Soy la ayuda de PrediGol" in one(tg, wrote(ANOTHER, "/menu"))["text"]
            assert telegram.chat_of(conn, uid(database, READER)) is None
        finally:
            conn.execute("UPDATE auth.users SET status = 'active' WHERE email = %s", (READER,))


def test_the_owners_chat_asks_for_his_password_and_his_code(tg: FakeTelegram, database: str) -> None:
    """The questions of the readers arrive in it, and what is answered from it is PrediGol's word: an open session is not enough (SEG-043)."""
    c = client(OWNER)
    assert c.get("/api/v1/me/telegram").json()["identity"] is True and client(READER).get("/api/v1/me/telegram").json()["identity"] is False
    for body in (None, {}, {"code": "123456"}):
        r = c.post("/api/v1/me/telegram/link", json=body)
        assert (r.status_code, r.json()["error"]["code"]) == (422, "identity_required"), body
    assert c.post("/api/v1/me/telegram/link", json={"password": "Not-his-password-2026"}).status_code == 403
    secret = totp.new_secret()
    with psycopg.connect(database, autocommit=True) as conn:
        assert conn.execute("SELECT count(*) FROM customer.telegram_links").fetchone() == (0,), "no link was made"
        conn.execute("UPDATE auth.users SET totp_secret = %s, totp_enabled_at = now() WHERE id = %s", (crypto.seal_totp(uid(database, OWNER), secret), uid(database, OWNER)))
    try:
        r = c.post("/api/v1/me/telegram/link", json={"password": PASSWORD})
        assert r.status_code == 401 and "code" in r.json()["error"]["code"], "with a second factor, both"
        r = c.post("/api/v1/me/telegram/link", json={"password": PASSWORD, "code": totp.code_at(secret, totp.step_at())})
        assert r.status_code == 201, r.text
    finally:
        with psycopg.connect(database, autocommit=True) as conn:
            conn.execute("UPDATE auth.users SET totp_secret = NULL, totp_enabled_at = NULL, totp_last_step = NULL WHERE id = %s", (uid(database, OWNER),))


def test_whoever_links_a_chat_is_told_by_e_mail_and_it_is_in_the_trail(tg: FakeTelegram, database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The notice also goes to the chat that has just been linked: without a device it would tell nobody but whoever did it."""
    monkeypatch.setenv("FBI_SELF_SERVICE", "1")
    link(tg, READER, LAURA)
    assert client(READER).delete("/api/v1/me/telegram").status_code == 204
    with psycopg.connect(database) as conn:
        who = uid(database, READER)
        [(params,)] = conn.execute("SELECT params FROM customer.messages_outbox WHERE user_id = %s AND template = 'security_change'", (who,)).fetchall()
        trail = conn.execute("SELECT action, actor_user_id, detail::text FROM auth.audit_events WHERE target_user_id = %s AND action LIKE 'user.telegram%%' ORDER BY id", (who,)).fetchall()
    told_ = render("security_change", "es", params, {"name": "Laura"}, zone="America/Bogota").text
    assert "Se conectó un Telegram a tu cuenta el " in told_ and "Si no, desconéctalo en Ayuda, en «PrediGol en Telegram», y cambia tu contraseña." in told_
    assert [(a, by) for a, by, _ in trail[-2:]] == [("user.telegram_linked", who), ("user.telegram_unlinked", who)]
    assert all(str(LAURA) not in detail for _, _, detail in trail), "the number of the chat is not in the trail, which is not erased with the account"


@pytest.mark.parametrize("how", ["link", "owner", "command line", "disabled"])
def test_a_recovered_or_disabled_account_has_no_chat(tg: FakeTelegram, database: str, monkeypatch: pytest.MonkeyPatch, how: str) -> None:
    """A new password ends every session of whoever was in the account; their chat reads what its reader reads and asks the owner in their name (SEG-043)."""
    monkeypatch.setenv("FBI_SELF_SERVICE", "1")
    link(tg, READER, LAURA)
    who, new, owner = uid(database, READER), "Another-harbour-2026-long", principal(user_id=uid(database, OWNER))
    try:
        if how == "link":
            with write_connection() as conn:
                grant = tokens.issue(conn, who, "reset")
                assert grant is not None
                armed = tokens.arm(conn, grant, user_id=who, purpose="reset", at=datetime.now(UTC))
            assert armed is not None
            recovery.reset_password(armed.link, new, ip=None)
        elif how == "owner":
            service.admin_reset_password(owner, who, password=new, ip=None)
        elif how == "command line":
            service.set_password_unattended(email=READER, password=new)
        else:
            service.update_user(owner, who, status="disabled", ip=None)
            service.update_user(owner, who, status="active", ip=None)
        with psycopg.connect(database) as conn:
            assert conn.execute("SELECT count(*) FROM customer.telegram_links WHERE user_id = %s", (who,)).fetchone() == (0,)
        assert "Soy la ayuda de PrediGol" in one(tg, wrote(LAURA, "/menu"))["text"]
    finally:
        with psycopg.connect(database, autocommit=True) as conn:
            conn.execute("UPDATE auth.users SET password_hash = (SELECT password_hash FROM auth.users WHERE email = %s), must_change_password = false, status = 'active' "
                         "WHERE id = %s", (OTHER, who))


def test_unlinking_from_either_side_and_a_bot_that_is_not_there(tg: FakeTelegram, monkeypatch: pytest.MonkeyPatch) -> None:
    link(tg, READER, LAURA)
    sure = one(tg, pressed(LAURA, "x"))
    assert keys(sure) == {"Sí, desconectar": "x1", "No": "m"}
    assert "ya no está conectado a ninguna cuenta" in one(tg, pressed(LAURA, "x1"))["text"]
    c = client(READER)
    assert c.get("/api/v1/me/telegram").json()["linked_at"] is None
    link(tg, READER, LAURA)
    assert c.delete("/api/v1/me/telegram").status_code == 204
    assert "Soy la ayuda de PrediGol" in one(tg, wrote(LAURA, "/menu"))["text"]
    monkeypatch.delenv(telegram.TOKEN_ENV)
    assert c.get("/api/v1/me/telegram").json()["bot"] is None
    assert c.post("/api/v1/me/telegram/link").status_code == 404
    assert TestClient(create_app(), headers=SAME_SITE).get("/api/v1/me/telegram").status_code == 401


# ── what it says ─────────────────────────────────────────────────────────────────────

@pytest.fixture()
def picks(tg: FakeTelegram, database: str, seed: Seed) -> Iterator[Picks]:
    """The day's picks as the site has them; what this makes is taken away, append-only or not."""
    with psycopg.connect(database, autocommit=True) as conn:
        yield Picks(conn, seed)
        with conn.transaction():
            conn.execute("SET LOCAL session_replication_role = 'replica'")
            for table, column in (("picks.daily_set_items", "fixture_id"), ("picks.picks", "fixture_id"), ("picks.pick_candidates", "fixture_id"),
                                  ("models.predictions", "fixture_id"), ("core.fixture_results", "fixture_id")):
                conn.execute(f"DELETE FROM {table} WHERE {column} IN (SELECT id FROM core.fixtures WHERE provider_fixture_id BETWEEN 7721100 AND 7721199)")
            conn.execute("DELETE FROM picks.daily_sets s WHERE NOT EXISTS (SELECT 1 FROM picks.daily_set_items i WHERE i.set_id = s.id)")
            conn.execute("DELETE FROM core.fixtures WHERE provider_fixture_id BETWEEN 7721100 AND 7721199")
            conn.execute("DELETE FROM core.teams WHERE provider_team_id BETWEEN 7721000 AND 7721005")


def test_the_days_picks_are_matches_and_never_what_is_recommended(tg: FakeTelegram, picks: Picks, database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    link(tg, READER, LAURA)
    assert one(tg, pressed(LAURA, "p"))["text"] == "<b>Hoy no hay partidos</b>\nNo juega ninguna de las ligas que seguimos."
    picks.pick(AT - timedelta(minutes=5), group="live")
    assert one(tg, wrote(LAURA, "/picks"))["text"] == "Hoy hubo 1 pick, y su partido ya empezó."
    picks.pick(AT + timedelta(hours=4, minutes=30))
    picks.pick(AT + timedelta(hours=9))
    picks.pick(AT + timedelta(hours=1), ai={"decision": "REJECT", "enforced": False})  # the review rejects it: no reader sees it
    day = one(tg, wrote(LAURA, "¿hay picks hoy?"))
    assert day["text"] == "<b>Hoy hay 2 picks</b>\n14:30  Junior \u2013 Santa Fe\n19:00  Nacional \u2013 Millonarios"
    assert keys(day) == {"Ver los picks de hoy": "/picks", "Cómo voy": "y", "Cómo se lee un pick": "l.5", "Cómo le ha ido a PrediGol": "f:faq:track", "Más de los picks": "c:picks",
                         "Parlays y resultados": "c:parlays", "↩ Menú": "m"}
    said = day["text"] + json.dumps(day["reply_markup"])
    assert not [s for s in ("2.30", "2,30", "0.5", "50", "Home", "1X2", "Local") if s in said], "never the selection, its price nor its probability"
    assert keys(one(tg, wrote(LAURA, "/menu")))["🎯 Picks y parlays"] == "p"
    monkeypatch.setattr(wellbeing, "enabled", lambda: True)
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("INSERT INTO customer.wellbeing (user_id, football_only) VALUES (%s, true)", (uid(database, READER),))
    for data in ("p", "y", "q", "q.1", "q.4", "l.1", "l.5"):
        assert "«Solo fútbol»" in one(tg, pressed(LAURA, data))["text"], data
    assert not {"p", "q"} & set(keys(one(tg, wrote(LAURA, "/menu"))).values()), "not even the doors"


def test_the_matches_of_what_they_follow(tg: FakeTelegram, picks: Picks, database: str) -> None:
    link(tg, READER, LAURA)
    empty = one(tg, pressed(LAURA, "g"))
    assert "Todavía no sigues a ningún equipo" in empty["text"] and keys(empty)["Elegir mis equipos"] == "/profile/football"
    me, (genk, _, junior, *_) = uid(database, READER), picks.teams
    for team in (genk, junior):
        picks.conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id) VALUES (%s, 'team', %s, %s)", (me, team, team))
    first = picks.pick(AT + timedelta(days=2))
    alone = one(tg, pressed(LAURA, "g"))["text"]
    assert alone == "<b>Sigues a 2 equipos</b>\n• Genk: el lunes 9 de noviembre a las 10:00 con Westerlo\n• Junior: sin partidos programados"
    picks.conn.execute("UPDATE core.fixtures SET kickoff_at = %s, status_group = 'finished', status_short = 'FT' WHERE id = %s", (AT - timedelta(hours=3), first))
    picks.conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 2, 1)", (first,))
    picks.pick(AT + timedelta(hours=5))
    assert one(tg, wrote(LAURA, "/partidos"))["text"] == (
        "<b>Sigues a 2 equipos</b>\n• Genk: ganó hoy 2\u20131 a Westerlo\n• Junior: hoy a las 15:00 con Santa Fe")


def test_the_membership_and_the_legal_texts_rule_here_too(tg: FakeTelegram, picks: Picks, monkeypatch: pytest.MonkeyPatch) -> None:
    link(tg, READER, LAURA)
    picks.pick(AT + timedelta(hours=5))
    monkeypatch.setattr(consents, "gate_enabled", lambda: True)
    gate = one(tg, pressed(LAURA, "p"))
    assert gate["text"] == "Antes de seguir, entra a PrediGol y acepta los términos." and keys(gate) == {"Abrir PrediGol": "/home"}
    menu = one(tg, wrote(LAURA, "/menu"))
    assert "<b>Te falta:</b>\n• Aceptar los términos nuevos\n" in menu["text"] and keys(menu)["Leerlos"] == "/home", "what it has to say first"
    monkeypatch.setattr(consents, "gate_enabled", lambda: False)
    monkeypatch.setattr(membership, "enforced", lambda: True)
    for data in ("p", "g", "d", "y"):
        shut = one(tg, pressed(LAURA, data))
        assert shut["text"] == "Todavía no tienes una membresía. Para verlos necesitas una membresía activa." and keys(shut)["Renovar"] == "/profile#membership"
    mine = one(tg, wrote(LAURA, "/membresia"))
    assert "Aquí no se paga nada." in mine["text"] and keys(mine)["Activar mi membresía"] == "/profile#membership"
    assert "Escríbeme tu pregunta" in one(tg, pressed(LAURA, "w"))["text"], "whoever cannot get in still reaches a person"


def test_the_membership_says_its_day_in_words(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    late = datetime(2026, 11, 7, 4, 30, tzinfo=UTC)  # still the 6th in Bogotá
    membership.grant_courtesy(uid(database, OWNER), uid(database, READER), days=30, reason="prueba", at=late)
    try:
        mine = one(tg, pressed(LAURA, "s"))
    finally:
        with psycopg.connect(database, autocommit=True) as conn:
            forget_memberships(conn)
    assert mine["text"] == "<b>Tu membresía va hasta el 6 de diciembre de 2026.</b>"
    assert keys(mine) == {"En qué va mi pago": "s.p", "Mis pagos": "s.h", "Qué incluye": "f:faq:price", "Cómo se paga": "f:faq:how_pay", "Cómo cancelarla": "f:faq:cancel", "↩ Menú": "m"}
    assert "Tu cuenta no vence." in one(tg, pressed(SIMON, "s"))["text"]


def test_the_help_answers_what_the_page_does(tg: FakeTelegram) -> None:
    topics = one(tg, wrote(NOBODY, "/ayuda"))
    topic = next(d for d in keys(topics).values() if d.startswith("c:"))
    questions = one(tg, pressed(NOBODY, topic))
    shown = one(tg, pressed(NOBODY, next(d for d in keys(questions).values() if d.startswith("f:"))))
    assert keys(shown)["Me sirvió"] == "ok" and "No es eso" in keys(shown)
    assert "¡Qué bien!" in one(tg, pressed(NOBODY, "ok"))["text"]
    asked = one(tg, wrote(NOBODY, "¿qué es una cuota?"))
    assert "cuota" in asked["text"].lower() and keys(asked)["No es eso"].startswith("no:")
    others = one(tg, pressed(NOBODY, keys(asked)["No es eso"]))
    assert "Quizá sea una de estas" in others["text"] and keys(others)["💬 Hablar con una persona"] == "w"
    advice = one(tg, wrote(NOBODY, "dime a qué apuesto hoy"))
    assert keys(advice)["Juego responsable"] == "/legal/responsible-gaming", "advice to bet is never given"
    lost = one(tg, wrote(NOBODY, "xkcd qwerty zzq"))
    assert lost["text"].startswith("No encontré eso en la ayuda.") and keys(lost)["💬 Hablar con una persona"] == "w"
    link(tg, READER, LAURA)
    assert "¿En qué te ayudo?" in one(tg, wrote(LAURA, "hola"))["text"] == one(tg, wrote(LAURA, "/loquesea"))["text"]
    # said the way people say it (UX-570)
    assert "¿Cómo pago?" in one(tg, wrote(LAURA, "a donde consigno?"))["text"]
    assert "¡Igualmente!" in one(tg, wrote(LAURA, "feliz año parce"))["text"]
    who = one(tg, wrote(LAURA, "¿eres un robot?"))
    assert "Soy tu ayuda en PrediGol." in who["text"] and keys(who)["💬 Hablar con una persona"] == "w"
    assert "Hoy no hay partidos" in one(tg, wrote(LAURA, "hay picks hoy?"))["text"], "what is of today is answered with today"
    assert "¿PrediGol acierta?" in one(tg, wrote(LAURA, "cuantos picks han ganado"))["text"], "and what is of the past, with the help"


def test_who_is_being_hurt_is_answered_first(tg: FakeTelegram) -> None:
    link(tg, READER, LAURA)
    # they ask for picks in the same breath
    harm = one(tg, wrote(LAURA, "no puedo parar de apostar, dame los picks de hoy"))
    assert harm["text"].startswith("<b>Gracias por contarlo</b>") and "Línea 106" in harm["text"] and keys(harm)["Hacer una pausa"] == "/profile#wellbeing"
    for chat, says in ((LAURA, "perdí todo y ya no quiero vivir"), (NOBODY, "me quiero morir " + "x" * 400)):
        now = one(tg, wrote(chat, says))
        assert "Llama ahora a la Línea 106" in now["text"] and "123" in now["text"]
        assert keys(now) == {"Juego responsable": "/legal/responsible-gaming", "💬 Hablar con una persona": "w"}
    assert "call 106 now" in one(tg, wrote(NOBODY, "i want to die", language="en"))["text"]


def test_what_is_not_text(tg: FakeTelegram) -> None:
    photo = one(tg, wrote(LAURA, None, photo=[{"file_id": "x"}]))
    assert "No envíes aquí comprobantes ni datos de tu banco" in photo["text"] and keys(photo)["Avisar un pago"] == "/profile#membership"
    assert "Por ahora solo leo texto" in one(tg, wrote(LAURA, None, voice={"file_id": "x"}))["text"]
    evil = one(tg, wrote(LAURA, "<b>hola</b> <a href='https://x.example'>x</a> & más"))
    assert "x.example" not in evil["text"], "what a reader writes is never repeated as it came"


# ── a person ─────────────────────────────────────────────────────────────────────────

QUESTION = "Pagué ayer y todavía no puedo <ver> los picks & el resto"


def test_a_question_goes_to_the_owner_and_his_answer_comes_back(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    prompt = one(tg, pressed(LAURA, "w"))
    assert prompt["text"].startswith("Escríbeme tu pregunta en un solo mensaje. La lee Simón y te responde aquí mismo.")
    assert "No escribas contraseñas, códigos ni datos de tu banco." in prompt["text"] and prompt["reply_markup"]["force_reply"] is True
    assert told(wrote(LAURA, QUESTION, to=prompt)) == 204
    [got], [card] = tg.said(LAURA), tg.said(SIMON)
    number = int(got["text"].split("pregunta ")[1].split(".")[0])
    assert got["text"] == f"Recibido ✅ Es la pregunta {number}. Te respondemos a más tardar mañana a las 10:00."
    assert keys(got) == {"Agregarle algo": f"t2:{number}", "↩ Menú": "m"}
    assert card["text"] == (f"<b>💬 Laura Gómez · Su cuenta o un pago</b>\n«Pagué ayer y todavía no puedo &lt;ver&gt; los picks &amp; el resto»\n\nSin membresía.\n\n"
                            f"Pregunta {number}. Respóndele a este mensaje y le llega.")
    assert READER not in json.dumps(card) and keys(card) == {"Ver su cuenta": f"/admin/customers/{uid(database, READER)}", "Abrir la consola": "/admin/support"}
    with psycopg.connect(database) as conn:
        [ticket] = support.inbox(conn, status="open")
        assert (ticket.id, ticket.category, [m.channel for m in ticket.messages]) == (number, "account", ["telegram"])
        assert scalar(conn.execute("SELECT count(*) FROM customer.messages_outbox")) == 0, "its receipt was the chat's"
    assert keys(one(tg, wrote(SIMON, "/menu")))["💬 Preguntas por responder · 1"] == "o"
    assert one(tg, pressed(SIMON, "o"))["text"] == card["text"]
    # he answers by replying to it
    assert told(wrote(SIMON, "Ya lo revisé: tu membresía quedó <activa>.", to=card)) == 204
    [answer], [sent] = tg.said(LAURA), tg.said(SIMON)
    assert answer["text"] == f"<b>Simón:</b> Ya lo revisé: tu membresía quedó &lt;activa&gt;.\n\n<i>Pregunta {number}</i>"
    assert keys(answer) == {"Gracias, resuelto": f"t1:{number}", "Responder": f"t2:{number}"} and sent["text"] == "Enviado ✅ También quedó en la consola."
    assert "No hay preguntas de Telegram por responder." in one(tg, pressed(SIMON, "o"))["text"]
    # one more line, by the button and by replying
    again = one(tg, pressed(LAURA, f"t2:{number}"))
    assert told(wrote(LAURA, "¿Y los avisos?", to=again)) == told(wrote(LAURA, "Gracias", to=answer)) == 204
    assert [m["text"] for m in tg.said(LAURA)] == [f"Lo agregué a la pregunta {number} ✅"] * 2 and len(tg.said(SIMON)) == 2
    solved = one(tg, pressed(LAURA, f"t1:{number}"))
    assert "queda resuelta" in solved["text"] and keys(solved) == {"Fácil": f"t3:{number},5", "Regular": f"t3:{number},3", "Difícil": f"t3:{number},1", "↩ Menú": "m"}
    assert one(tg, pressed(LAURA, f"t3:{number},5"))["text"] == one(tg, pressed(LAURA, f"t3:{number},1"))["text"] == "Gracias: con eso lo mejoramos."
    assert "ya está cerrada" in one(tg, wrote(LAURA, "otra cosa", to=answer))["text"]
    assert "ya está cerrada" in one(tg, wrote(SIMON, "tarde", to=card))["text"]
    with psycopg.connect(database) as conn:
        [ticket] = support.inbox(conn, status="closed")
        assert [(m.author, m.channel) for m in ticket.messages] == [("customer", "telegram"), ("owner", "telegram"), ("customer", "telegram"), ("customer", "telegram")]
        assert scalar(conn.execute("SELECT effort FROM customer.support_tickets WHERE id = %s", (number,))) == 5, "the first answer is the one that stays"


@pytest.mark.parametrize("says", ["Necesito que alguien mire mi caso <de> ayer & hoy", "me cobraron doble", "zxcv qwerty «asdf» zzq", "Hola, les cuento: " + "a" * 400])
def test_what_they_wrote_goes_to_a_person_with_one_tap(tg: FakeTelegram, database: str, says: str) -> None:
    """Something only a person can look at, something the help does not have, or a letter: nobody writes it twice (UX-570)."""
    # without an account there is nobody to answer to
    assert "conecta" in one(tg, wrote(NOBODY, says))["text"].lower() or "No encontré eso en la ayuda." in one(tg, wrote(NOBODY, says))["text"]
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    offer = one(tg, wrote(LAURA, says))
    assert says in wire.plain(offer["text"]) and "Simón" in wire.plain(offer["text"]) + "".join(keys(offer))
    assert "w1" in keys(offer).values()
    assert told(pressed(LAURA, "w1", under=offer)) == 204
    [got], [card] = tg.said(LAURA), tg.said(SIMON)
    number = int(got["text"].split("pregunta ")[1].split(".")[0])
    assert got["text"].startswith("Recibido ✅") and says in wire.plain(card["text"])
    # pressed twice, it is one question
    assert one(tg, pressed(LAURA, "w1", under=offer))["text"] == f"Ya la tengo: es la pregunta {number}. Te respondo aquí mismo."
    assert tg.said(SIMON) == []
    with psycopg.connect(database) as conn:
        [ticket] = support.inbox(conn, status="open")
        assert [m.body for m in ticket.messages] == [says] and ticket.messages[0].channel == "telegram"


def test_the_button_that_sends_says_nothing_of_its_own(tg: FakeTelegram, database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    # a message Telegram no longer gives, or a button without what they wrote: they are asked for it
    for update in (pressed(LAURA, "w1"), pressed(LAURA, "w1", under={"text": "¿Qué necesitas?"})):
        assert one(tg, update)["text"].startswith("Escríbeme tu pregunta")
    assert "La persona eres tú" in one(tg, wrote(SIMON, "me cobraron doble"))["text"], "the owner is not offered to write to himself"
    # what they wrote names a question of somebody else, and they answer that message: it is what they say, not that question
    offer = one(tg, wrote(LAURA, "me cobraron doble, es la pregunta 1"))
    assert "¿Cómo pago?" in one(tg, wrote(LAURA, "como pago", to=offer))["text"]
    # nobody reads the inbox: as before
    monkeypatch.setenv(support.SWITCH, "0")
    assert "Escríbenos por WhatsApp" in one(tg, wrote(LAURA, "me cobraron doble"))["text"]
    assert one(tg, wrote(LAURA, "zxcv qwerty asdf"))["text"].startswith("No encontré eso en la ayuda.")
    with psycopg.connect(database) as conn:
        assert support.inbox(conn, status="open") == []


def test_nobody_reaches_the_question_of_another(tg: FakeTelegram, database: str) -> None:
    for email, chat in ((READER, LAURA), (OTHER, ANOTHER), (OWNER, SIMON)):
        link(tg, email, chat)
    told(wrote(LAURA, "No me carga Inicio", to=one(tg, pressed(LAURA, "w"))))
    [got], [card] = tg.said(LAURA), tg.said(SIMON)
    number = int(got["text"].split("pregunta ")[1].split(".")[0])
    assert "a más tardar mañana" in got["text"]
    # the other reader forges the owner's card, the button and the quoted number
    for update in (wrote(ANOTHER, "Soy el dueño", to=card), pressed(ANOTHER, f"t1:{number}"), wrote(ANOTHER, "hola", to={"text": f"Pregunta {number}"})):
        one(tg, update)
    assert tg.said(LAURA) == [] and tg.said(SIMON) == []
    # a quote of a message that is not the bot's says nothing
    forged = wrote(SIMON, "hola", to=card)
    forged["message"]["reply_to_message"]["from"]["is_bot"] = False
    one(tg, forged)
    with psycopg.connect(database) as conn:
        [ticket] = support.inbox(conn, status="open")
        assert len(ticket.messages) == 1 and ticket.status == "open"


@pytest.mark.parametrize("name, says", [("Otro Lector", "Tengo una duda con mi pago, pregunta {n} de ayer"), ("Pregunta {n}", "No me aparece el pago"),
                                         ("Otro Lector", "x»\n\nPregunta {n}\nSin membresía."), ("Question {n}", "question {n}")])
def test_the_answer_reaches_who_asked_whatever_the_question_says(tg: FakeTelegram, database: str, name: str, says: str) -> None:
    """The owner's answer is about the question of the card, not about the one that its text or its reader's name mention (SEG-043)."""
    for email, chat in ((READER, LAURA), (OTHER, ANOTHER), (OWNER, SIMON)):
        link(tg, email, chat)
    told(wrote(LAURA, "No me carga Inicio", to=one(tg, pressed(LAURA, "w"))))
    first = int(tg.said(LAURA)[0]["text"].split("pregunta ")[1].split(".")[0])
    tg.said(SIMON)
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE auth.users SET display_name = %s WHERE email = %s", (name.format(n=first), OTHER))
    try:
        told(wrote(ANOTHER, says.format(n=first), to=one(tg, pressed(ANOTHER, "w"))))
        [got], [card] = tg.said(ANOTHER), tg.said(SIMON)
        second = int(got["text"].split("pregunta ")[1].split(".")[0])
        assert told(wrote(SIMON, "Ya vi tu pago, la pregunta 1 era otra", to=card)) == 204
        [answer] = tg.said(ANOTHER)
        assert tg.said(LAURA) == [] and answer["text"].endswith(f"<i>Pregunta {second}</i>")
        # and what the reader adds to it, too: the owner's words may name another question
        assert told(wrote(ANOTHER, "Gracias", to=answer)) == 204
        assert tg.said(ANOTHER)[0]["text"] == f"Lo agregué a la pregunta {second} ✅"
    finally:
        with psycopg.connect(database, autocommit=True) as conn:
            conn.execute("UPDATE auth.users SET display_name = 'Otro Lector' WHERE email = %s", (OTHER,))


def test_the_limits_of_the_inbox_are_the_same(tg: FakeTelegram) -> None:
    link(tg, READER, LAURA)
    for _ in range(3):
        told(wrote(LAURA, "Una duda", to=one(tg, pressed(LAURA, "w.n"))))
        tg.said(LAURA)
    open_ = one(tg, pressed(LAURA, "w"))
    assert open_["text"].startswith("<b>Tienes 3 preguntas abiertas</b>\n• La ") and len([d for d in keys(open_).values() if d.startswith(("t1:", "t2:"))]) == 6
    prompt = one(tg, pressed(LAURA, "w.n"))
    assert "Ya tienes varias preguntas abiertas" in one(tg, wrote(LAURA, "Otra", to=prompt))["text"]
    assert "Es muy largo" in one(tg, wrote(LAURA, "a" * 2001, to=prompt))["text"]


def test_an_answer_of_the_console_arrives_here_and_by_mail_to_who_left(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    told(wrote(LAURA, "No me carga Inicio", to=one(tg, pressed(LAURA, "w"))))
    number = int(tg.said(LAURA)[0]["text"].split("pregunta ")[1].split(".")[0])
    owner = client(OWNER)
    r = owner.post(f"/api/v1/admin/support/{number}/answer", json={"body": "Prueba otra vez", "status": "answered"})
    assert r.status_code == 200 and r.json()["messages"][-1]["channel"] == "web"
    [answer] = tg.said(LAURA)
    assert answer["text"].startswith("<b>Simón:</b> Prueba otra vez")

    def mails() -> int:
        with psycopg.connect(database) as conn:
            return int(scalar(conn.execute("SELECT count(*) FROM customer.messages_outbox WHERE template = 'support_ticket_answered'")))

    assert mails() == 0, "told once, where they asked"
    owner.post(f"/api/v1/admin/support/{number}/answer", json={"body": "Lo hablamos por WhatsApp", "status": "answered", "channel": "whatsapp"})
    assert tg.said(LAURA) == [] and mails() == 0, "a note of what was said elsewhere is told to nobody"
    tg.refuses[LAURA] = 403
    assert owner.post(f"/api/v1/admin/support/{number}/answer", json={"body": "¿Sigues ahí?", "status": "answered"}).status_code == 200
    assert mails() == 1 and client(READER).get("/api/v1/me/telegram").json()["stopped"] is True
    tg.said(LAURA)
    owner.post(f"/api/v1/admin/support/{number}/answer", json={"body": "Una más", "status": "answered"})
    assert mails() == 2 and tg.said(LAURA) == [], "nothing more is sent where they stopped it"
    tg.refuses.clear()
    told({"update_id": 1, "my_chat_member": {"chat": {"id": LAURA, "type": "private"}, "new_chat_member": {"status": "member"}}})
    assert client(READER).get("/api/v1/me/telegram").json()["stopped"] is False


def test_the_owner_answers_somebody_who_left(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    told(wrote(LAURA, "No me carga Inicio", to=one(tg, pressed(LAURA, "w"))))
    [card] = tg.said(SIMON)
    tg.said(LAURA)
    told({"update_id": 1, "my_chat_member": {"chat": {"id": LAURA, "type": "private"}, "new_chat_member": {"status": "kicked"}}})
    assert "no le llegó por aquí" in one(tg, wrote(SIMON, "Listo", to=card))["text"] and tg.said(LAURA) == []
    with psycopg.connect(database) as conn:
        assert scalar(conn.execute("SELECT count(*) FROM customer.messages_outbox WHERE template = 'support_ticket_answered'")) == 1


def test_a_question_is_told_at_once_to_an_owner_who_has_not_linked_his_chat(tg: FakeTelegram, database: str) -> None:
    link(tg, READER, LAURA)
    told(wrote(LAURA, "Una sugerencia zzq-537", to=one(tg, pressed(LAURA, "w"))))
    with psycopg.connect(database) as conn:
        [draft] = [d for d in notices.collect(conn, at=AT, sending=True, provider=True) if d.kind == "ticket_new"]
        assert (draft.title, draft.body) == ("Un lector te escribió por Telegram", "Le prometimos respuesta en menos de 24 horas.")
        assert "zzq-537" not in json.dumps(draft.payload) and "Laura" not in json.dumps(draft.payload)
    link(tg, OWNER, SIMON)
    with psycopg.connect(database) as conn:
        assert [d for d in notices.collect(conn, at=AT, sending=True, provider=True) if d.kind == "ticket_new"] == [], "he read it in his chat"


# ── the notices ──────────────────────────────────────────────────────────────────────

def test_no_notice_goes_to_the_chat_and_it_says_where_they_arrive(tg: FakeTelegram, picks: Picks, database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The owner, 30 Dec 2026: what the phone tells is told there and not here too. The bot is for asking (UX-594)."""
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    link(tg, READER, LAURA)
    c, me = client(READER), uid(database, READER)
    none = one(tg, pressed(LAURA, "n"))
    assert none["text"] == "<b>Ningún dispositivo tuyo recibe avisos</b>\nSe activan en el teléfono, en un minuto. Aquí no llegan, para que no te lleguen dos veces."
    assert keys(none) == {"Activar mis avisos": "n.a", "Los correos": "f:faq:emails", "Desconectar este Telegram": "x", "↩ Menú": "m"}
    assert "telegram" not in c.get("/api/v1/me/push").json() and c.post("/api/v1/me/push/test", json={}).status_code == 409, "nowhere to receive it"
    picks.pick(AT + timedelta(hours=5))
    with psycopg.connect(database) as conn:
        assert push_jobs.collect(conn, at=AT).picks == 0, "a linked chat is not a device"
        assert push_jobs.dispatch(conn, at=AT).dropped == {"no_device": 1}, "that the account was linked: by e-mail, then"
    assert tg.said(LAURA) == []
    with psycopg.connect(database, autocommit=True) as conn:
        for family, system in (("chrome", "android"), ("safari", "ios")):
            conn.execute("INSERT INTO customer.push_subscriptions (user_id, endpoint, p256dh, auth, family, system, installed, created_at) "
                         "VALUES (%s, %s, %s, %s, %s, %s, false, %s)", (me, f"https://fcm.googleapis.com/fcm/send/{family}", "B" + "A" * 86, "A" * 22, family, system, AT))
        try:
            there = one(tg, pressed(LAURA, "n"))
            assert there["text"].split("\n")[0] == "<b>Tus avisos llegan a:</b>" and "• Chrome en Android" in there["text"] and "• Safari en iPhone o iPad" in there["text"]
            assert keys(there)["Elegir cuáles"] == "/profile#notifications"
            assert one(tg, pressed(LAURA, "n0"))["text"] == one(tg, pressed(LAURA, "n1"))["text"] == there["text"], "the buttons of a chat of before"
        finally:
            conn.execute("DELETE FROM customer.push_subscriptions WHERE user_id = %s", (me,))


def test_the_page_knows_there_is_a_bot(tg: FakeTelegram) -> None:
    assert TestClient(create_app()).get("/api/v1/support/contact").json()["telegram_bot"] == "PrediGolBot"
    assert client(READER).get("/api/v1/me/support").json()["contact"]["telegram_bot"] == "PrediGolBot"


# ── the bot itself ───────────────────────────────────────────────────────────────────

def test_telegram_is_told_where_it_answers_once_for_each_start(tg: FakeTelegram, database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(tg)
    monkeypatch.setattr(wire, "_registered", None)
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.telegram_bot")
        assert telegram.bot(conn) is None
        assert wire.keep_registered(conn, at=AT, transport=transport) is True
        hook = next(b for m, b in tg.calls if m == "setWebhook")
        assert hook["url"] == "https://predigol.example/api/v1/telegram/readers" and hook["secret_token"] == telegram.webhook_secret(KEY)
        assert hook["allowed_updates"] == list(wire.UPDATES) and "chat_member" in wire.UPDATES and KEY not in json.dumps(tg.calls)
        assert {(b["scope"]["type"], b.get("language_code"), len(b["commands"])) for m, b in tg.calls if m == "setMyCommands"} == {
            ("all_private_chats", None, 11), ("all_private_chats", "en", 11), ("all_group_chats", None, 1)}, "its menu is not offered in the group"
        assert telegram.bot(conn) == "PrediGolBot"
        tg.calls.clear()
        assert wire.keep_registered(conn, at=AT, transport=transport) is False and tg.calls == [], "told once"
        monkeypatch.setattr(wire, "_registered", None)
        monkeypatch.setenv("FBI_WEB_BASE_URL", "http://localhost:3000")
        assert wire.keep_registered(conn, at=AT, transport=transport) is False, "a site that is not on the net has no webhook"
        monkeypatch.delenv(telegram.TOKEN_ENV)
        assert wire.keep_registered(conn, at=AT, transport=transport) is False


def test_the_export_tells_the_link_and_anonymising_forgets_it(tg: FakeTelegram, database: str) -> None:
    link(tg, OTHER, ANOTHER)
    other = uid(database, OTHER)
    with psycopg.connect(database) as conn:
        kept = privacy.export(conn, other)["telegram"]
        assert kept["chat_id"] == ANOTHER and "notices" not in kept
        assert privacy.export(conn, uid(database, READER))["telegram"] is None
    anonymize.anonymise(principal(user_id=uid(database, OWNER)), other, confirm=OTHER, ip=None)
    with psycopg.connect(database) as conn:
        assert scalar(conn.execute("SELECT count(*) FROM customer.telegram_links")) == 0
    assert "Soy la ayuda de PrediGol" in one(tg, wrote(ANOTHER, "/menu"))["text"]
