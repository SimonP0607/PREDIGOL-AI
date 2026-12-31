"""The owner's bot over a real database (UX-603): the picks of the day in one message that fills up as they end, what he asks and what he is answered, that nobody else
is answered, and that each side of the system leaves its half without reading the other's."""

from __future__ import annotations

import contextlib
import hashlib
import json
import time
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.messaging import notices
from fbi.notify import service, side
from fbi.ownerbot import listen, menu, picks_day
from fbi.ownerbot.hands import HANDS

from .conftest import Seed
from .test_intel import IntelWorld
from .test_owner_morning_ux536 import came, paid, reader

AT = datetime(2031, 3, 5, 14, 0, tzinfo=UTC)
"""A Wednesday, 9:00 in the morning in Bogotá."""
DAY = date(2031, 3, 5)
OWNER = "4242"
SECRETS = ("laura", "Laura", "zzq-5360", "@example.org")


class Kept:
    """The test's connection, whose work is thrown away: what the notifier commits is not kept here either."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)

    def commit(self) -> None:
        return None


class Chat:
    """The owner's chat: what was sent, and what was written over it."""
    name = "telegram"

    def __init__(self) -> None:
        self.sent: list[tuple[str, str, dict[str, Any]]] = []
        self.over: list[tuple[int, str, str]] = []

    def send(self, title: str, body: str, **how: Any) -> int:
        self.sent.append((title, body, how))
        return len(self.sent)

    def edit(self, message: int, title: str, body: str, **how: Any) -> None:
        self.over.append((message, title, body))


@pytest.fixture()
def world(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    monkeypatch.setenv("FBI_PICK_IDEAS", "on")
    monkeypatch.setenv("FBI_PRODUCT_EVENTS", "on")
    monkeypatch.setattr(service, "WEB_BASE", "https://predigolai.com")
    monkeypatch.setenv("FBI_AI_MONTHLY_BUDGET_USD", "0")
    db.execute("DELETE FROM audit.owner_side")
    db.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    for email, name, role in (("dueno@example.org", "Simón Pérez", "SUPER_ADMIN"), ("laura@example.org", "Laura zzq-5360", "USER")):
        db.execute("INSERT INTO auth.users (email, display_name, role, status, password_hash, created_at) VALUES (%s, %s, %s, 'active', %s, %s)",
                   (email, name, role, "$argon2id$v=19$not-a-real-hash", AT - timedelta(days=40)))
    yield Kept(db)


def match(w: IntelWorld, hours: int) -> int:
    """A match of the day with its price."""
    fid = w.fixture(AT + timedelta(hours=hours))
    w.consensus(fid, "OU", "Over", "2.5", p_fair=0.55, best=1.9, as_of=AT - timedelta(hours=1))
    return fid


def read(db: Any, fid: int, kickoff: datetime, why: str | None, odds: float | None = None) -> int:
    """A match read before it began, with one idea: what it lacked to give a pick, or nothing if it gave one."""
    said: dict[str, Any] = {"idea": "abierto", "outcome": "pick" if why is None else "sin_pick", "why_not": why, "for": [], "against": [],
            "price": None if odds is None else {"market": "OU", "selection": "Over", "line": 2.5, "odds": odds, "page": 0.5376}}
    row = db.execute("INSERT INTO intel.pick_readings (fixture_id, version, known_at, kickoff_at, packet_id, data_at, outcome, ideas, digest, code_version) "
                     "VALUES (%s, 'ideas-v1', %s, %s, 1, %s, %s, %s, %s, 'test') RETURNING id",
                     (fid, AT - timedelta(hours=2), kickoff, AT - timedelta(hours=3), "pick" if why is None else "sin_pick", Jsonb([said]),
                      hashlib.sha256(f"{fid}".encode()).hexdigest())).fetchone()
    return int(row[0])


def given(db: Any, fid: int, kickoff: datetime, says: str, odds: str, page: str) -> int:
    row = db.execute("INSERT INTO intel.idea_picks (reading_id, fixture_id, version, idea, family, scope, known_at, kickoff_at, market_key, selection, line, p_page, p_page_at, "
                     "p_houses, houses, odds, bookmaker_id, bookmaker, price_at, min_odds, band, strength, content, code_version) "
                     "VALUES (%s, %s, 'ideas-v1', 'abierto', 'goles', 'pick', %s, %s, 'OU', 'Over', 2.5, %s, %s, 0.5, 5, %s, (SELECT min(id) FROM market.bookmakers), 'Bet365', "
                     "%s, 1.5, 'prioridad', 10, %s, 'test') RETURNING id",
                     (read(db, fid, kickoff, None), fid, AT - timedelta(hours=1), kickoff, page, AT - timedelta(hours=1), odds, AT - timedelta(hours=1),
                      Jsonb({"pick": {"es": says, "en": says}}))).fetchone()
    db.execute("INSERT INTO intel.idea_pick_events (pick_id, at, event, moved_by) VALUES (%s, %s, 'publicado', 'pase')", (row[0], AT - timedelta(hours=1)))
    return int(row[0])


def ended(db: Any, pick: int, status: str, units: str) -> None:
    db.execute("INSERT INTO intel.idea_pick_results (pick_id, status, profit_units, basis, settled_at) VALUES (%s, %s, %s, 'reg', %s)", (pick, status, units, AT + timedelta(hours=9)))


def test_the_picks_of_the_day_are_one_message_that_fills_up_as_they_end(world: Any, seed: Seed) -> None:
    """In place of one message a pick and another a result: the owner's rule «un solo mensaje», and it is his alone until PrediGol publishes them."""
    w, chat, report = IntelWorld(world, seed), Chat(), service.NotifyReport()
    first, last, other = (match(w, h) for h in (3, 6, 8))
    a = given(world, first, AT + timedelta(hours=3), "más de 2,5 goles", "1.92", "0.57")
    b = given(world, last, AT + timedelta(hours=6), "más de 2,5 goles", "1.75", "0.62")
    read(world, other, AT + timedelta(hours=8), "precio_corto", 1.80)
    [draft] = [d for d in service.collect(world, at=AT, hands=HANDS) if d.kind == "picks_day"]
    assert (draft.kind, draft.dedup_key, draft.title) == ("picks_day", "picks_day:2031-03-05", "Picks de hoy: 2")
    assert "12:00" in draft.body and "Más de 2,5 goles, a 1,92 en Bet365" in draft.body and "Probabilidad 57 %. La cuota pide 52 %." in draft.body
    assert draft.body.endswith("En evaluación: solo los ves tú.") and "El otro:" in draft.body, "and why the third match gave none"
    service.record(world, [draft], report=report)
    world.execute("UPDATE audit.notifications SET created_at = %s WHERE dedup_key = %s", (AT, draft.dedup_key))  # it is of that day
    service.send_queued(world, chat, at=AT, report=report)
    assert [t for t, _, _ in chat.sent] == ["🎯 Picks de hoy: 2"] and picks_day.drafts(world, at=AT + timedelta(minutes=10)) == [], "once a day"
    service.keep_up(world, chat, at=AT, report=report, hands=HANDS)
    assert chat.over == [], "nothing has changed"

    ended(world, a, "win", "0.92")
    service.keep_up(world, chat, at=AT + timedelta(hours=9), report=report, hands=HANDS)
    [(number, title, body)] = chat.over
    assert (number, title) == (1, "🎯 Picks de hoy: 2") and "✅" in body and "1. " not in body and "2. " in body, "the one still to play keeps its number"
    ended(world, b, "loss", "-1")
    service.keep_up(world, chat, at=AT + timedelta(hours=9), report=report, hands=HANDS)
    assert chat.over[-1][1] == "🎯 Picks de hoy: 1 ganado y 1 perdido" and "Probabilidad" not in chat.over[-1][2]
    service.keep_up(world, chat, at=AT + timedelta(hours=10), report=report, hands=HANDS)
    assert len(chat.over) == 2 and len(chat.sent) == 1, "closed: not written again, and never a second message"
    kept = world.execute("SELECT title, payload->>'done', message_id, edited_at IS NOT NULL FROM audit.notifications WHERE dedup_key = 'picks_day:2031-03-05'").fetchone()
    assert kept == ("Picks de hoy: 1 ganado y 1 perdido", "true", 1, True), "the console shows it as he reads it"


def test_a_day_without_picks_has_no_message_and_the_bot_says_why(world: Any, seed: Seed) -> None:
    w = IntelWorld(world, seed)
    for hours, why, odds in ((3, "precio_corto", 1.80), (5, "sin_razones", None), (7, "en_duda", None)):
        read(world, match(w, hours), AT + timedelta(hours=hours), why, odds)
    assert picks_day.drafts(world, at=AT) == []
    said = menu.answer(world, "picks", at=AT)
    assert said.body.startswith("Hoy todavía no hay picks.") and "El que más cerca está" in said.body
    seen = menu.answer(world, "seen:2031-03-05", at=AT)
    assert seen.title == "🔎 Lo analizado hoy" and "De los que no" in seen.body and "Los que más cerca estuvieron" in seen.body
    monkey = menu.answer(world, "seen:no es un día", at=AT)
    assert monkey.title.startswith("🔎"), "whatever a button brings, there is an answer"


def test_before_six_the_day_has_not_begun(world: Any, seed: Seed) -> None:
    fid = IntelWorld(world, seed).fixture(AT + timedelta(hours=3))
    given(world, fid, AT + timedelta(hours=3), "más de 2,5 goles", "1.92", "0.57")
    assert picks_day.drafts(world, at=AT.replace(hour=10, minute=59)) == [], "5:59 a. m. in Bogotá"
    assert len(picks_day.drafts(world, at=AT.replace(hour=11, minute=0))) == 1


def test_what_the_messenger_leaves_is_counts_and_the_bot_says_them(world: Any) -> None:
    """SEG-020: the process that talks to the owner may not read the readers, and what is left for it names nobody."""
    laura = reader(world)
    paid(world, laura, AT - timedelta(days=1))
    came(world, 12)
    notices.keep_side(world, at=AT)
    kept = side.read(world, "readers", at=AT)
    assert kept is not None and not [s for s in SECRETS if s in json.dumps(kept.payload, ensure_ascii=False)]
    said = menu.answer(world, "readers", at=AT + timedelta(minutes=4))
    assert "• 1 pago por confirmar" in said.body and said.title == "👥 Lectores, ahora"
    today = menu.answer(world, "today", at=AT + timedelta(minutes=4))
    assert today.body.startswith("Te necesita\n• 1 pago por confirmar, desde ayer")
    assert "no responde" in menu.answer(world, "readers", at=AT + timedelta(hours=1)).body, "an old count is not told as of now"
    notices.keep_side(world, at=AT + timedelta(hours=1))
    assert world.execute("SELECT count(*) FROM audit.owner_side WHERE part = 'readers'").fetchone() == (1,), "written over"


def test_he_asks_for_no_sound_and_only_what_is_down_makes_it(world: Any) -> None:
    chat, report = Chat(), service.NotifyReport()
    assert menu.answer(world, "hush", at=AT).title
    until = side.quiet_until(world, at=AT)
    assert until == AT + menu.HUSH
    for key, kind, title in (("nt:pay", "payment_request_new", "Un lector avisó un pago"), ("nt:down", "worker_down", "PrediGol se detuvo")):
        world.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES (%s, %s, %s, 'b', '{}')", (kind, key, title))
    service.send_queued(world, chat, at=AT + timedelta(minutes=5), report=report)
    assert {title[2:]: how["quiet"] for title, _, how in chat.sent} == {"Un lector avisó un pago": True, "PrediGol se detuvo": False}
    menu.answer(world, "sound", at=AT + timedelta(minutes=6))
    assert side.quiet_until(world, at=AT + timedelta(minutes=6)) is None


def test_the_system_says_what_fails_and_what_the_server_left(world: Any) -> None:
    side.keep(world, "server", {"backup_at": (AT - timedelta(hours=9)).isoformat(), "disk_pct": 61, "disk_until": "2031-06-20", "faults": 2, "longest_min": 14, "open": 0}, at=AT)
    for minutes in (30, 20, 10):
        world.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, started_at, finished_at, status, last_error) VALUES ('nt', 'odds_capture', %s, %s, 'failed', 'x')",
                      (AT - timedelta(minutes=minutes), AT - timedelta(minutes=minutes - 1)))
    said = menu.answer(world, "system", at=AT)
    assert said.body.startswith("Falla ahora\n• Cuotas antes del partido, desde las 8:30") and "PM" in said.body
    assert "Copia de seguridad de anoche, lista." in said.body and "En los últimos 7 días: 2 fallas, la más larga de 14 minutos. Ninguna sigue abierta." in said.body and "Disco al 61 %" in said.body
    later = menu.answer(world, "system", at=AT + timedelta(hours=31))
    assert "Disco" not in later.body and "Copia" not in later.body, "what the server left a day ago is not how it is now"


class Telegram:
    """What Telegram answers: what is waiting the first time, and nothing after."""

    def __init__(self, *updates: dict[str, Any]) -> None:
        self.waiting, self.asked = list(updates), []  # type: ignore[var-annotated]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        method, body = request.url.path.rsplit("/", 1)[1], json.loads(request.content)
        self.asked.append((method, body))
        if method == "getUpdates":
            waiting, self.waiting = self.waiting, []
            return httpx.Response(200, json={"ok": True, "result": waiting})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(self.asked)}})


def _wrote(update: int, who: str, text: str, *, chat: str | None = None, kind: str = "private", ago: int = 5) -> dict[str, Any]:
    return {"update_id": update, "message": {"date": int(time.time()) - ago, "chat": {"id": int(chat or who), "type": kind}, "from": {"id": int(who)}, "text": text}}


def test_it_answers_the_owner_and_passes_over_everybody_else(world: Any) -> None:
    touched = {"update_id": 14, "callback_query": {"id": "77", "data": "menu", "from": {"id": int(OWNER)}, "message": {"date": 1, "chat": {"id": int(OWNER), "type": "private"}}}}
    strange = {"update_id": 15, "callback_query": {"id": "78", "data": "readers", "from": {"id": 9}, "message": {"date": 1, "chat": {"id": 9, "type": "private"}}}}
    telegram = Telegram(_wrote(10, OWNER, "¿Cómo va el SISTEMA?"), _wrote(11, "9", "lectores"), _wrote(12, OWNER, "lectores", chat="-100", kind="group"),
                        _wrote(13, OWNER, "picks", ago=4000), touched, strange)
    bot = listen.Ears("not-a-key", OWNER, transport=httpx.MockTransport(telegram))
    after = listen.turn(lambda: contextlib.nullcontext(world), bot, OWNER, None, wait=0)
    sent = [body for method, body in telegram.asked if method == "sendMessage"]
    assert after == 15 and {body["chat_id"] for body in sent} == {OWNER}
    assert [body["text"].split("\n")[0] for body in sent] == ["<b>⚙️ Sistema</b>", "<b>¿Qué quieres ver?</b>"], "his word and his button; not a stranger's, a group's nor an old one"
    assert [body["callback_query_id"] for method, body in telegram.asked if method == "answerCallbackQuery"] == ["77"]
    assert all(body["disable_notification"] for body in sent), "he is looking at it"
    listen.turn(lambda: contextlib.nullcontext(world), bot, OWNER, after, wait=0)
    assert [body.get("offset") for method, body in telegram.asked if method == "getUpdates"] == [None, 16], "each thing is answered once"
    bot.close()


def test_in_a_group_it_does_not_listen(monkeypatch: pytest.MonkeyPatch) -> None:
    """Whoever is in it would be answered."""
    import threading

    monkeypatch.setattr(listen, "Ears", lambda *a, **kw: pytest.fail("it was going to listen"))
    listen.listen(lambda: contextlib.nullcontext(None), token="not-a-key", chat_id="-100123", stop=threading.Event())  # type: ignore[arg-type]
