"""The owner's morning (UX-536): one message at seven with what can wait for it. The messenger writes the readers' half and the worker's notifier adds
PrediGol's; neither reads what the other does, no reader is named, and no broken part takes the message with it."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import competition_watch, user_budget
from fbi.competitions.card import WatchItem
from fbi.customer import updates
from fbi.messaging import notices
from fbi.notify import morning, service, side, week
from fbi.ownerbot import finish
from fbi.ownerbot.hands import HANDS

from .conftest import Seed

AT = datetime(2031, 3, 5, 12, 2, tzinfo=UTC)
"""A Wednesday, 7:02 in the morning in Bogotá."""
DAY = date(2031, 3, 5)
SECRETS = ("laura", "Laura", "zzq-5360", "@example.org")


@pytest.fixture()
def world(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> Iterator[psycopg.Connection[Any]]:
    """The owner, two readers - one of them of yesterday - and the switches as they are on the server. Rolled back."""
    monkeypatch.setenv("FBI_PRODUCT_EVENTS", "on")
    monkeypatch.setenv("FBI_LIFECYCLE", "1")
    monkeypatch.setattr(updates, "between", lambda first, last: [])
    db.execute("DELETE FROM audit.owner_side")
    for email, name, role, ago in (("dueno@example.org", "Simón Pérez", "SUPER_ADMIN", 400), ("laura@example.org", "Laura zzq-5360", "USER", 40),
                                   ("nuevo@example.org", "Nuevo zzq-5360", "USER", 1)):
        db.execute("INSERT INTO auth.users (email, display_name, role, status, password_hash, created_at) VALUES (%s, %s, %s, 'active', %s, %s)",
                   (email, name, role, "$argon2id$v=19$not-a-real-hash", AT - timedelta(days=ago)))
    yield db


def reader(db: psycopg.Connection[Any], email: str = "laura@example.org") -> int:
    row = db.execute("SELECT id FROM auth.users WHERE email = %s", (email,)).fetchone()
    assert row is not None
    return int(row[0])


def paid(db: psycopg.Connection[Any], user: int, at: datetime = AT) -> None:
    db.execute("INSERT INTO customer.payment_requests (user_id, expected_amount, currency, declared_amount, declared_paid_on, method, payer_name, note, "
               "terms_version, terms_sha256, accepted_at, created_at) VALUES (%s, 150000, 'COP', 150000, %s, 'nequi', 'Laura zzq-5360', 'zzq-5360', '2030-01-01', %s, %s, %s)",
               (user, DAY, "0" * 64, at, at))


def came(db: psycopg.Connection[Any], how_many: int) -> None:
    for i in range(how_many):
        db.execute("INSERT INTO customer.activity_daily (day, subject, events, counts, first_at, last_at) VALUES (%s, %s, 1, '{}', %s, %s)",
                   (DAY - timedelta(days=1), f"{i:020x}", AT, AT))


def picks(db: psycopg.Connection[Any], seed: Seed, *endings: str) -> None:
    """Yesterday's published picks, each on a match of its own."""
    from tests.integration.test_intel import IntelWorld

    w = IntelWorld(db, seed)
    at = AT - timedelta(days=1)
    made = db.execute("INSERT INTO picks.daily_sets (day, timezone, source, rule_version, status, created_at, updated_at) "
                      "VALUES (%s, 'America/Bogota', 'qualified', 'daily-set-v5', 'COMPLETE', %s, %s) RETURNING id", (DAY - timedelta(days=1), at, at)).fetchone()
    assert made is not None
    for rank, status in enumerate(endings, start=1):
        fid = w.fixture(at + timedelta(hours=rank))
        pick = w.pick(fid, "OU", "Over", "2.5", p_model=0.6, p_market=0.55, odds=1.9, created=at)
        db.execute("INSERT INTO picks.daily_set_items (set_id, rank, pick_id, fixture_id, market_key, selection, line, stage, selected_at, odds, price_at, "
                   "p_model, p_low, p_market, ev, model_version_id, inputs, status, settled_at) VALUES (%s, %s, %s, %s, 'OU', 'Over', 2.5, 'T-3h', %s, 1.9, %s, "
                   "0.6, 0.55, 0.52, 0.05, %s, '{}', %s, %s)", (made[0], rank, pick, fid, at, at, seed.model_version_id, status, None if status == "PENDING" else at))


def written(db: psycopg.Connection[Any], draft: service.Draft) -> None:
    db.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload, created_at) VALUES (%s, %s, %s, %s, %s, %s)",
               (draft.kind, draft.dedup_key, draft.title, draft.body, json.dumps(draft.payload), AT))


def test_the_whole_message_says_what_waits_what_happened_and_how_it_all_is(world: psycopg.Connection[Any], seed: Seed,
                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    db = world
    laura = reader(db)
    paid(db, laura, AT - timedelta(days=1))
    came(db, 34)
    picks(db, seed, "WIN", "LOSS", "WIN")
    db.execute("INSERT INTO customer.lifecycle_snapshots (user_id, day, state, reasons) VALUES (%s, %s, 'at_risk', ARRAY['silent_7d'])", (laura, DAY))
    [draft] = notices.morning(db, at=AT)
    assert (draft.kind, draft.dedup_key, draft.title) == ("lifecycle_daily", "lifecycle_daily:2031-03-05", "Buenos días, Simón")
    assert draft.payload["buttons"] == [[["Confirmar el pago", "/admin/payments", "success"]], [["Ver quién es", "/admin/users?view=at_risk"]],
                                        [["Ver el día en la consola", "/admin"]]]
    assert draft.payload["not_before"] == "2031-03-05T07:00:00-05:00"
    said = json.dumps([draft.title, draft.body, draft.payload], ensure_ascii=False)
    assert not [s for s in SECRETS if s in said], "counts, never who"
    # the worker's half; the readings of the competitions' calendar have a test of their own
    monkeypatch.setattr(competition_watch, "watch_items", lambda conn, *, at: [])
    side.keep(db, "server", {"backup_at": (AT - timedelta(hours=9)).isoformat()}, at=AT)
    db.execute("INSERT INTO ai.user_usage (at, purpose, tier, provider, model, cost_usd, status) VALUES (%s, 'user_narrative', 'bulk', 'anthropic', 'm', 14.6, 'ok')",
               (AT - timedelta(days=2),))
    monkeypatch.setenv(user_budget.BUDGET_VAR, "30")
    monkeypatch.setenv("FBI_AI_MONTHLY_BUDGET_USD", "0")
    body, payload = finish.morning(db, draft.payload, AT)
    assert body.replace("\u00a0", " ") == """Te necesita
• 1 pago por confirmar, desde ayer
• 1 lector en riesgo de irse

Ayer
• 3 picks: 2 ganados y 1 perdido
• Entraron 34 lectores, y hay 1 cuenta nueva

PrediGol
• Todo funciona. Copia de seguridad de anoche, lista.
• IA de los lectores: US$ 15 de US$ 30"""
    assert payload["parts"] == draft.payload["parts"], "the messenger's half stays as it was"
    assert HANDS.finish[draft.kind](db, draft.payload, AT)[0] == body, "and it is what the worker hands to the notifier"
    assert finish.morning(db, payload, AT)[0] == body, "finished again, nothing is there twice"


def test_the_regulations_to_read_are_told_from_their_day(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """He asked for it on 21 Dec 2026: how many in the message, and which ones behind its button."""
    [draft] = notices.morning(world, at=AT)
    due = [WatchItem(239, "Colombia, Liga BetPlay 2027", None, "review_planned", "hace falta antes del 22-01-2027: x", 0), WatchItem(39, "Premier League", "England", "entry_due", "", 0)]
    monkeypatch.setattr(competition_watch, "watch_items", lambda conn, *, at: due)
    body, payload = finish.morning(world, draft.payload, AT)
    assert "Hoy\n• Intelligence tiene 1 reglamento por leer" in body and payload["buttons"][-1] == [["Ver los reglamentos", "ask:competitions"]]
    assert finish.morning(world, payload, AT)[1]["buttons"] == payload["buttons"], "finished again, its button is there once"
    monkeypatch.setattr(competition_watch, "watch_items", lambda conn, *, at: None)
    assert "reglamento" not in finish.morning(world, payload, AT)[0], "and what cannot be read is not said"


def test_a_morning_with_nothing_to_do_says_so(world: psycopg.Connection[Any]) -> None:
    db = world
    [draft] = notices.morning(db, at=AT)
    assert draft.body == "Hoy no tienes nada pendiente.\n\nAyer\n• No entró ningún lector, y hay 1 cuenta nueva"
    assert draft.payload["buttons"] == [[["Ver el día en la consola", "/admin"]]]
    written(db, draft)
    assert notices.morning(db, at=AT + timedelta(minutes=5)) == [], "once a day"
    assert len(notices.morning(db, at=AT + timedelta(days=1))) == 1


def test_what_is_new_for_the_readers_is_told_once_and_without_a_sound(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-603: a message of its own the moment it is there, in place of a line of the next morning."""
    db = world
    news = [updates.Update("2031-03-05-reto", "x", "El reto del día", "x"), updates.Update("2031-03-04-tu-perfil", "x", "Tu perfil, más corto", "x", "improvement"),
            updates.Update("2031-03-04-corte", "x", "Esta noche hay un corte", "x", "notice")]
    monkeypatch.setattr(updates, "between", lambda first, last: news)
    [draft] = notices.release(db, at=AT)
    assert (draft.kind, draft.title, draft.body) == ("release", "PrediGol se actualizó", "Tus lectores ya ven 2 novedades:\n• El reto del día\n• Tu perfil, más corto")
    assert draft.payload["buttons"] == [[["Ver las novedades", "/updates"]]] and service.quiet("release", draft.payload, AT)
    written(db, draft)
    assert notices.release(db, at=AT + timedelta(hours=1)) == [], "each entry once"
    news.append(updates.Update("2031-03-05-polla", "x", "La polla", "x"))
    [more] = notices.release(db, at=AT + timedelta(hours=2))
    assert more.body == "Tus lectores ya ven 1 novedad:\n• La polla"


def test_his_monday_counts_the_readers_of_the_week_before(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = world
    monday = datetime(2031, 3, 10, 12, 1, tzinfo=UTC)  # 7:01 in the morning in Bogotá
    came(db, 34)  # on Tuesday the 4th
    db.execute("INSERT INTO customer.activity_daily (day, subject, events, counts, first_at, last_at) VALUES ('2031-02-25', 'aaaaaaaaaaaaaaaaaaaa', 1, '{}', %s, %s)", (AT, AT))
    laura = reader(db)
    for n, amount in enumerate((150000, 100000)):
        db.execute("INSERT INTO customer.payments (user_id, amount, currency, method, idempotency_key, recorded_at) VALUES (%s, %s, 'COP', 'nequi', %s, %s)", (laura, amount, f"the-week-{n}", AT))
    [draft] = notices.week(db, at=monday)
    assert (draft.kind, draft.dedup_key, draft.title, draft.payload["week"]) == ("week", "week:2031-03-03", "Tu semana", ["2031-03-03", "2031-03-09"])
    assert draft.payload["not_before"] == "2031-03-10T07:05:00-05:00"
    assert [x.replace("\u00a0", " ") for x in draft.payload["parts"]["readers"]] == ["Entraron 34, 33 más que la semana anterior", "1 nuevo", "Recibiste $ 250.000 en 2 pagos"]
    monkeypatch.setenv("FBI_AI_MONTHLY_BUDGET_USD", "0")
    side.keep(db, "server", {"faults": 1, "longest_min": 14, "open": 1, "disk_pct": 61}, at=monday)
    monkeypatch.setenv("FBI_OWNER_USER_ID", str(laura))  # an account with two parlays, as his
    for status, units in (("WON", "1.8"), ("LOST", "-1")):
        db.execute("INSERT INTO picks.user_parlays (user_id, name, created_at, combined_odds, validation, status, profit_units) VALUES (%s, 'x', %s, 2.8, '{}', %s, %s)", (laura, AT, status, units))
    body, payload = finish.week(db, draft.payload, monday)
    assert body.startswith("Del 3 al 9 de marzo\n\nLectores\n• Entraron 34") and "PrediGol\n• 1 falla, la más larga de 14 minutos. 1 sin resolver\n• Disco al 61 %" in body
    assert "Tus parlays\n• 2: 1 ganado y 1 perdido, +0,80 unidades" in body
    assert [row[0][1] for row in payload["buttons"]] == ["ask:parlays", "ask:stakes", "/admin/analytics"]
    written(db, draft)
    assert notices.week(db, at=monday + timedelta(minutes=5)) == [] and notices.week(db, at=monday + timedelta(days=1)) == [], "on Mondays, once"
    assert notices.week(db, at=monday - timedelta(minutes=10)) == [], "and not before its hour"


@pytest.mark.parametrize(("asked", "says"), [
    ({}, []), ({"football": 1}, ["Tu bot contestó 1 pregunta, de partidos y equipos (1)"]), ({"unknown": 1}, ["Una no la entendió tu bot"]),
    ({"football": 21, "membership": 12, "notices": 6, "odds": 5, "unknown": 4}, [
        "Tu bot contestó 44 preguntas, sobre todo de partidos y equipos (21), la membresía (12) y los avisos (6)", "4 no las entendió"])])
def test_his_monday_says_what_the_readers_asked_the_bot(world: psycopg.Connection[Any], asked: dict[str, int], says: list[str]) -> None:
    """How many and about what (UX-605): whose they were is written nowhere."""
    for topic, n in asked.items():
        for day, more in (("2031-03-04", n - 1), ("2031-03-09", 1), ("2031-03-10", 50)):  # the last one is of this week
            if more:
                world.execute("INSERT INTO customer.bot_days (day, topic, n) VALUES (%s, %s, %s)", (day, topic, more))
    [draft] = notices.week(world, at=datetime(2031, 3, 10, 12, 1, tzinfo=UTC))
    assert [x for x in draft.payload["parts"]["readers"] if "bot" in x or "entendió" in x] == says


def test_a_monday_without_the_messenger_still_has_its_message(world: psycopg.Connection[Any]) -> None:
    monday = datetime(2031, 3, 10, 12, 45, tzinfo=UTC)
    [alone] = week.missing(world, at=monday)
    assert alone.dedup_key == "week:2031-03-03" and "No pude leer lo de tus lectores" in alone.body
    assert week.missing(world, at=monday - timedelta(minutes=10)) == [] and week.missing(world, at=monday + timedelta(days=1)) == []


def test_it_is_a_message_of_the_morning(world: psycopg.Connection[Any]) -> None:
    db = world
    for hour, minute, written_ in ((11, 53, 0), (11, 54, 1), (12, 0, 1), (16, 59, 1), (17, 0, 0)):  # 6:53, 6:54, 7:00, 11:59 and noon in Bogotá: a cycle early
        assert len(notices.morning(db, at=AT.replace(hour=hour, minute=minute))) == written_, (hour, minute)


def test_without_the_messengers_half_the_message_leaves_and_says_what_is_missing(world: psycopg.Connection[Any]) -> None:
    db = world
    assert morning.missing(db, at=AT.replace(hour=12, minute=29)) == [], "it is still in time"
    [alone] = morning.missing(db, at=AT.replace(hour=12, minute=30))
    assert alone.dedup_key == "lifecycle_daily:2031-03-05" and "no responde. Avísale a Seguridad." in alone.body
    assert morning.missing(db, at=AT.replace(hour=17)) == [], "not in the afternoon"
    written(db, alone)
    assert morning.missing(db, at=AT.replace(hour=13)) == [] and notices.morning(db, at=AT.replace(hour=13)) == [], "one message a day, whoever wrote it"
    assert "Te necesita\n• No pude leer lo de tus lectores" in finish.morning(db, alone.payload, AT.replace(hour=13))[0]


def test_what_cannot_be_read_is_left_out_and_the_rest_leaves(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = world
    from fbi.ownerbot import picks_day

    monkeypatch.setattr(picks_day, "READERS_SQL", "SELECT a_column_that_is_not_there FROM picks.daily_shown WHERE day = %(day)s")
    [draft] = notices.morning(db, at=AT)
    body, _ = finish.morning(db, draft.payload, AT)
    assert "picks" not in body and "\nPrediGol\n• Todo funciona." in body


def test_a_task_that_fails_is_said_there_too(world: psycopg.Connection[Any]) -> None:
    db = world
    for job in ("odds_capture", "news_stories", "synthetic_journey"):
        for minutes in (30, 20, 10):
            db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, started_at, finished_at, status, last_error) VALUES ('nt', %s, %s, %s, 'failed', 'x')",
                       (job, AT - timedelta(minutes=minutes), AT - timedelta(minutes=minutes - 1)))
    [line] = finish.health(db, AT)
    assert line.startswith("Falla: Cuotas antes del partido, ") and line.endswith(". Avísale a PM.")
    at_once = {d.payload["job_type"] for d in service.collect(db, at=AT) if d.kind == "job_failing"}
    assert {"odds_capture", "news_stories"} <= at_once and "synthetic_journey" not in at_once, "the visit has a notice of its own"


@pytest.mark.parametrize(("ended", "words"), [
    ({"WIN": 1}, "1 pick: ganado"), ({None: 2}, "2 picks: 2 por terminar"), ({"WIN": 1, "LOSS": 1, "VOID": 1}, "3 picks: 1 ganado, 1 perdido y 1 anulado"),
    ({"HALF_WIN": 1, "PUSH": 1}, "2 picks: 1 medio ganado y 1 devuelto")])
def test_the_picks_of_yesterday_in_words(ended: dict[str | None, int], words: str) -> None:
    from decimal import Decimal

    from fbi.ownerbot.picks_day import Pick, Picks

    given = tuple(Pick(i, i, "A", "B", AT, "x", Decimal(2), "B", 0.5, e) for i, e in enumerate(x for e, n in ended.items() for x in [e] * n))
    assert finish.picks_word(Picks(given)) == words
