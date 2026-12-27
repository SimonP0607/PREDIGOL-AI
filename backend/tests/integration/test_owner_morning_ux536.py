"""The owner's morning (UX-536): one message at seven with what can wait for it. The messenger writes the readers' half and the worker's notifier adds
PrediGol's; neither reads what the other does, no reader is named, and no broken part takes the message with it."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import user_budget
from fbi.customer import updates
from fbi.messaging import notices
from fbi.notify import morning, service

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
    for email, name, role, ago in (("dueno@example.org", "Simón Pérez", "SUPER_ADMIN", 400), ("laura@example.org", "Laura zzq-5360", "USER", 40),
                                   ("nuevo@example.org", "Nuevo zzq-5360", "USER", 1)):
        db.execute("INSERT INTO auth.users (email, display_name, role, status, password_hash, created_at) VALUES (%s, %s, %s, 'active', %s, %s)",
                   (email, name, role, "$argon2id$v=19$not-a-real-hash", AT - timedelta(days=ago)))
    yield db


def reader(db: psycopg.Connection[Any], email: str = "laura@example.org") -> int:
    row = db.execute("SELECT id FROM auth.users WHERE email = %s", (email,)).fetchone()
    assert row is not None
    return int(row[0])


def paid(db: psycopg.Connection[Any], user: int) -> None:
    db.execute("INSERT INTO customer.payment_requests (user_id, expected_amount, currency, declared_amount, declared_paid_on, method, payer_name, note, "
               "terms_version, terms_sha256, accepted_at) VALUES (%s, 150000, 'COP', 150000, %s, 'nequi', 'Laura zzq-5360', 'zzq-5360', '2030-01-01', %s, %s)",
               (user, DAY, "0" * 64, AT))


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
    paid(db, laura)
    came(db, 34)
    picks(db, seed, "WIN", "LOSS", "WIN")
    db.execute("INSERT INTO customer.lifecycle_snapshots (user_id, day, state, reasons) VALUES (%s, %s, 'at_risk', ARRAY['silent_7d'])", (laura, DAY))
    monkeypatch.setattr(updates, "between", lambda first, last: [
        updates.Update("2031-03-05-reto", "x", "El reto del día", "x"), updates.Update("2031-03-04-tu-perfil", "x", "Tu perfil, más corto", "x", "improvement"),
        updates.Update("2031-03-04-corte", "x", "Esta noche hay un corte", "x", "notice")])
    [draft] = notices.morning(db, at=AT)
    assert (draft.kind, draft.dedup_key, draft.title) == ("lifecycle_daily", "lifecycle_daily:2031-03-05", "Buenos días, Simón")
    assert draft.payload["buttons"] == [[["Confirmar el pago", "/admin/payments", "success"], ["Ver al cliente", "/admin/users?view=at_risk"]],
                                        [["Abrir la consola", "/admin"]]]
    said = json.dumps([draft.title, draft.body, draft.payload], ensure_ascii=False)
    assert not [s for s in SECRETS if s in said], "counts, never who"
    # the worker's half
    written(db, service.Draft("lifecycle_daily", "lifecycle_daily:2031-03-04", "x", "x", {"version": "aaaa"}))
    db.execute("INSERT INTO raw.worker_heartbeats (worker_id, hostname, pid, code_version, started_at, last_beat_at, tick_interval_s) "
               "VALUES ('w', 'h', 1, 'bbbb', %s, %s, 60)", (AT - timedelta(hours=5, minutes=14), AT))
    db.execute("INSERT INTO ai.user_usage (at, purpose, tier, provider, model, cost_usd, status) VALUES (%s, 'user_narrative', 'bulk', 'anthropic', 'm', 14.6, 'ok')",
               (AT - timedelta(days=2),))
    monkeypatch.setenv(user_budget.BUDGET_VAR, "30")
    monkeypatch.setenv("FBI_AI_MONTHLY_BUDGET_USD", "0")
    body, payload = morning.finish(db, draft.payload, at=AT, spend=user_budget.month_lines)
    assert body.replace("\u00a0", " ") == """Miércoles 5 de marzo

Te necesita
• 1 pago por confirmar
• 1 cliente en riesgo

Ayer
• 34 lectores entraron, 1 cuenta nueva
• 3 picks: 2 ganados y 1 perdido

PrediGol
• Todo funciona. Se actualizó a la 1:48 a. m.
• Nuevo: El reto del día
• Mejora: Tu perfil, más corto
• IA de los lectores: US$15 de US$30 este mes"""
    assert payload["version"] == "bbbb" and payload["parts"] == draft.payload["parts"], "the messenger's half stays as it was"
    assert morning.finish(db, payload, at=AT, spend=user_budget.month_lines)[0] == body, "finished again, nothing is there twice"
    assert morning.finish(db, payload, at=AT + timedelta(hours=18))[0].startswith("Miércoles 5 de marzo"), "a message that waited all day keeps its day"


def test_a_morning_with_nothing_to_do_says_so_and_no_news_is_told_twice(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = world
    news = [updates.Update(f"2031-03-05-{i}", "x", f"Novedad {i}", "x") for i in range(5)]
    monkeypatch.setattr(updates, "between", lambda first, last: news)
    [draft] = notices.morning(db, at=AT)
    assert draft.body.startswith("Miércoles 5 de marzo\n\nHoy no tienes nada pendiente.\n\nAyer\n• No entró ningún lector, y hay 1 cuenta nueva")
    assert draft.payload["parts"]["news"] == ["Nuevo: Novedad 0", "Nuevo: Novedad 1", "Nuevo: Novedad 2", "Y 2 novedades más"]
    assert draft.payload["buttons"] == [[["Abrir la consola", "/admin"]]]
    written(db, draft)
    assert notices.morning(db, at=AT + timedelta(minutes=5)) == [], "once a day"
    [next_day] = notices.morning(db, at=AT + timedelta(days=1))
    assert next_day.payload["parts"]["news"] == [] and next_day.payload["told"] == []


def test_it_is_a_message_of_the_morning(world: psycopg.Connection[Any]) -> None:
    db = world
    for hour, minute, written_ in ((11, 59, 0), (12, 0, 1), (16, 59, 1), (17, 0, 0)):  # 6:59, 7:00, 11:59 and noon in Bogotá
        assert len(notices.morning(db, at=AT.replace(hour=hour, minute=minute))) == written_, (hour, minute)


def test_without_the_messengers_half_the_message_leaves_and_says_what_is_missing(world: psycopg.Connection[Any]) -> None:
    db = world
    assert morning.missing(db, at=AT.replace(hour=12, minute=29)) == [], "it is still in time"
    [alone] = morning.missing(db, at=AT.replace(hour=12, minute=30))
    assert alone.dedup_key == "lifecycle_daily:2031-03-05" and "no responde. Avísale a Seguridad." in alone.body
    assert morning.missing(db, at=AT.replace(hour=17)) == [], "not in the afternoon"
    written(db, alone)
    assert morning.missing(db, at=AT.replace(hour=13)) == [] and notices.morning(db, at=AT.replace(hour=13)) == [], "one message a day, whoever wrote it"
    assert "Te necesita\n• No pude leer lo de tus lectores" in morning.finish(db, alone.payload, at=AT.replace(hour=13))[0]


def test_what_cannot_be_read_is_left_out_and_the_rest_leaves(world: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db = world
    monkeypatch.setattr(morning, "PICKS_SQL", "SELECT a_column_that_is_not_there FROM picks.daily_shown WHERE day = %s")
    [draft] = notices.morning(db, at=AT)
    body, _ = morning.finish(db, draft.payload, at=AT)
    assert "picks" not in body and "\nPrediGol\n• Todo funciona." in body


def test_a_task_that_fails_is_said_there_too(world: psycopg.Connection[Any]) -> None:
    db = world
    for job in ("odds_capture", "news_stories", "synthetic_journey"):
        for minutes in (30, 20, 10):
            db.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, started_at, finished_at, status, last_error) VALUES ('nt', %s, %s, %s, 'failed', 'x')",
                       (job, AT - timedelta(minutes=minutes), AT - timedelta(minutes=minutes - 1)))
    [line] = morning._health(db, AT)
    assert line.startswith("Falla: Cuotas antes del partido, ") and line.endswith(". Avísale a PM.")
    at_once = {d.payload["job_type"] for d in service.collect(db, at=AT) if d.kind == "job_failing"}
    assert {"odds_capture", "news_stories"} <= at_once and "synthetic_journey" not in at_once, "the visit has a notice of its own"


@pytest.mark.parametrize(("ended", "words"), [
    ({}, "No hubo picks"), ({"WIN": 1}, "1 pick: ganado"), ({"PENDING": 2}, "2 picks: 2 sin terminar"), ({"WIN": 1, "LOSS": 1, "VOID": 1}, "3 picks: 1 ganado, 1 perdido y 1 anulado"),
    ({"HALF_WIN": 1, "PUSH": 1}, "2 picks: 1 medio ganado y 1 devuelto")])
def test_the_picks_of_yesterday_in_words(ended: dict[str, int], words: str) -> None:
    assert morning.picks_words(ended) == words
