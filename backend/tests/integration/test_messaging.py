"""The messages to readers against the migrated database (plan UX, A5), with the provider simulated.

* The queue: one message per deduplication key, in the reader's language, with only the template's own parameters;
  what was asked never changes and nothing is deleted.
* The messenger: the address and the name read when sending, the reader's choices and their address's state
  applied, retries after 1 min, 5 min, 30 min, 2 h and 12 h then 'failed', a permanent refusal at once, a broken
  configuration stopping the pass, the provider's quota and the daily cap waiting, two messengers never sending the
  same message, one ledger row per cycle.
* The signed webhook: a hard bounce or a complaint recorded and stopping the address; nothing unsigned or stale.
* The reader's preferences over HTTP; a privacy request and its answer queuing their messages without their words;
  the owner's queue and preview.
* The owner's notices: counts and a link to the console, never a reader's address, alias or words.
* A material change of a legal text: one message per reader who accepted the text before, only once it is published.
"""

from __future__ import annotations

import base64
import json
import threading
import time
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.auth import service, throttle
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.config import reset_cache
from fbi.customer import consents, legal, privacy, workdays
from fbi.ingestion.ledger import RunLedger
from fbi.messaging import notices, outbox, runner, templates, webhooks
from fbi.messaging.legal_change import enqueue_legal_changes
from fbi.messaging.provider import Outgoing, ProviderError
from fbi.messaging.templates import Copy, Template, TemplateError
from fbi.notify.service import Draft
from tests.integration.as_the_messenger import as_the_messenger
from tests.integration.conftest import XDIST_WORKER
from tests.integration.helpers import forget_memberships, forget_sign_in_failures

READER = "zq.distinto+a5@example.org"
READER_NAME = "Zacarías Quintero-Pérez"
READER_EN = "reader.en@example.org"
OTHER = "otro.lector@example.org"
OWNER = "owner.a5@predigol.test"
ROBOT = "robot.a5@predigol.test"
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
SAME_SITE = {"x-requested-with": "predigol"}
SECRET_TEXT = "Texto privado zzq-7781 del lector"
OWNER_TEXT = "Respuesta privada del dueño qq-5512"
WEBHOOK_SECRET = "whsec_" + base64.b64encode(b"a5-integration-webhook-secret-32").decode()  # gitleaks:allow - made up


def wipe_messaging(dsn: str) -> None:
    with psycopg.connect(dsn) as conn:
        conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
        for table in ("customer.messages_outbox", "customer.preferences", "customer.ticket_messages",
                      "customer.support_tickets", "customer.consents"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM audit.notifications WHERE kind IN ('ticket_new', 'lifecycle_daily', 'outbox_failing', "
                     "'synthetic_failed')")
        conn.execute("DELETE FROM raw.ingestion_runs WHERE job_type IN ('messenger_cycle', 'synthetic_journey')")


@pytest.fixture(scope="module")
def database(migrated_database: str) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    mp.setenv("FBI_SYNTHETIC_EMAIL", ROBOT)
    mp.setenv("FBI_WEB_BASE_URL", "https://predigol.example")
    reset_cache()
    reset_session_settings()

    def wipe() -> None:
        wipe_messaging(migrated_database)
        with psycopg.connect(migrated_database, autocommit=True) as conn:
            conn.execute("DELETE FROM auth.sessions")
            conn.execute("DELETE FROM auth.audit_events")
            conn.execute("DELETE FROM picks.user_picks")
            forget_memberships(conn)
            conn.execute("DELETE FROM auth.users")

    wipe()
    for email, name, role, lang in ((READER, READER_NAME, "USER", "es"), (READER_EN, "Reader En", "USER", "en"),
                                    (OTHER, "Otro", "USER", "es"), (OWNER, "Owner", "SUPER_ADMIN", "es"),
                                    (ROBOT, "Robot", "USER", "es")):
        service.create_user_unattended(email=email, display_name=name, role=role, password=PASSWORD, language=lang,
                                       timezone="America/Bogota")
    yield migrated_database
    wipe()
    mp.undo()
    reset_cache()
    reset_session_settings()


@pytest.fixture()
def fresh(database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    throttle.reset_all()
    forget_sign_in_failures()
    wipe_messaging(database)
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE auth.users SET display_name = %s WHERE email = %s", (READER_NAME, READER))
    consents._clear.clear()
    monkeypatch.setenv(consents.GATE_ENV, "0")
    monkeypatch.delenv("FBI_EMAIL_SEND", raising=False)
    monkeypatch.delenv("FBI_RESEND_WEBHOOK_SECRET", raising=False)
    yield database
    consents._clear.clear()


@pytest.fixture()
def conn(fresh: str) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(fresh) as c:
        yield c


def user_id(conn: psycopg.Connection[Any], email: str) -> int:
    row = conn.execute("SELECT id FROM auth.users WHERE email = %s", (email,)).fetchone()
    assert row is not None
    return int(row[0])


def queue(conn: psycopg.Connection[Any], email: str = READER, *, key: str | None = None,
          template: str = "privacy_request_answered", params: dict[str, str] | None = None) -> int:
    mid = outbox.enqueue(conn, user_id=user_id(conn, email), template=template,
                         params=params or {"request": "privacy_query", "ticket": "7"},
                         dedup_key=key or f"test:{uuid.uuid4().hex}")
    conn.commit()
    assert mid is not None
    return mid


def message(conn: psycopg.Connection[Any], mid: int) -> dict[str, Any]:
    from psycopg.rows import dict_row

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT * FROM customer.messages_outbox WHERE id = %s", (mid,))
        row = cur.fetchone()
    conn.commit()
    assert row is not None
    return dict(row)


class FakeProvider:
    name = "fake"

    def __init__(self, *script: str | ProviderError) -> None:
        self.script = list(script)
        self.sent: list[Outgoing] = []

    def send(self, msg: Outgoing) -> str:
        self.sent.append(msg)
        if self.script:
            item = self.script.pop(0)
            if isinstance(item, ProviderError):
                raise item
            return item
        return f"prov-{uuid.uuid4().hex}"


def client(email: str) -> TestClient:
    from fbi.api.app import create_app

    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


# Tomorrow at 15:00 UTC: the rows carry the database's real created_at, so a fixed date in the past would not find them due (and the day's cap
# counts what was created since the start of the simulated day) - this way the suite does not depend on the day it is run.
NOW = (datetime.now(UTC) + timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0)


# ── the queue ─────────────────────────────────────────────────────────────────────────

def test_a_message_is_queued_once_in_the_readers_language_without_a_body(conn: psycopg.Connection[Any]) -> None:
    es = queue(conn, READER, key="test:once-es")
    en = queue(conn, READER_EN, key="test:once-en")
    assert outbox.enqueue(conn, user_id=user_id(conn, READER), template="privacy_request_answered",
                          params={"request": "privacy_query", "ticket": "7"}, dedup_key="test:once-es") is None
    assert message(conn, es)["locale"] == "es" and message(conn, en)["locale"] == "en"
    row = message(conn, es)
    assert row["status"] == "queued" and row["category"] == "privacy" and row["attempts"] == 0
    assert row["params"] == {"request": "privacy_query", "ticket": "7"}
    columns = {c for (c,) in conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'customer' "
        "AND table_name = 'messages_outbox'").fetchall()}
    assert not columns & {"body", "subject", "html", "text", "email", "address", "name", "to"}


def test_the_queue_refuses_what_it_must_never_keep(conn: psycopg.Connection[Any]) -> None:
    uid = user_id(conn, READER)
    for params in ({"request": "privacy_query", "ticket": "7", "token": "abc"},
                   {"request": "privacy_query", "ticket": "7", "name": READER_NAME},
                   {"request": "privacy_query"}):
        with pytest.raises(TemplateError):
            outbox.enqueue(conn, user_id=uid, template="privacy_request_answered", params=params,
                           dedup_key=f"test:{uuid.uuid4().hex}")
    with pytest.raises(TemplateError, match="deduplication key"):
        outbox.enqueue(conn, user_id=uid, template="privacy_request_answered",
                       params={"request": "privacy_query", "ticket": "7"}, dedup_key="short")
    conn.rollback()
    assert conn.execute("SELECT count(*) FROM customer.messages_outbox").fetchone() == (0,)


def test_what_was_asked_never_changes_and_nothing_is_deleted(conn: psycopg.Connection[Any]) -> None:
    mid = queue(conn)
    for sql in ("UPDATE customer.messages_outbox SET template = 'legal_change' WHERE id = %s",
                "UPDATE customer.messages_outbox SET params = '{}' WHERE id = %s",
                "UPDATE customer.messages_outbox SET user_id = user_id + 1 WHERE id = %s",
                "DELETE FROM customer.messages_outbox WHERE id = %s"):
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute(sql, (mid,))
        conn.rollback()
    conn.execute("UPDATE customer.messages_outbox SET status = 'suppressed', last_error = 'x' WHERE id = %s", (mid,))
    conn.commit()
    with pytest.raises(psycopg.errors.CheckViolation):  # 'sent' needs the provider's id and the moment
        conn.execute("UPDATE customer.messages_outbox SET status = 'sent' WHERE id = %s", (mid,))
    conn.rollback()


# ── the messenger ─────────────────────────────────────────────────────────────────────

def test_a_message_leaves_with_the_address_and_the_name_of_that_moment(conn: psycopg.Connection[Any]) -> None:
    mid = queue(conn, key="test:moment")
    conn.execute("UPDATE auth.users SET display_name = 'Zacarías Q.' WHERE email = %s", (READER,))
    conn.commit()
    fake = FakeProvider("re-id-1")
    report = outbox.dispatch(conn, fake, at=NOW)
    assert report.sent == 1 and report.failed == report.retried == 0
    [sent] = fake.sent
    assert sent.to == READER and "Hola, Zacarías Q." in sent.text and "(n.º 7)" in sent.text
    assert sent.idempotency_key == f"test:moment@{int(message(conn, mid)['created_at'].timestamp())}"
    assert sent.tags == {"category": "privacy", "template": "privacy_request_answered"}
    row = message(conn, mid)
    assert row["status"] == "sent" and row["provider_id"] == "re-id-1" and row["attempts"] == 1
    assert row["sent_at"] == NOW and row["last_error"] is None
    assert outbox.dispatch(conn, FakeProvider(), at=NOW).sent == 0, "a sent message is not sent again"


def test_retries_follow_the_schedule_and_then_the_message_fails(conn: psycopg.Connection[Any]) -> None:
    mid = queue(conn)
    at = NOW
    gaps = []
    for attempt in range(1, outbox.MAX_ATTEMPTS + 1):
        report = outbox.dispatch(conn, FakeProvider(ProviderError("retry", "resend 503 service_unavailable")), at=at)
        row = message(conn, mid)
        assert row["attempts"] == attempt and row["last_error"] == "resend 503 service_unavailable"
        if attempt < outbox.MAX_ATTEMPTS:
            assert report.retried == 1 and row["status"] == "queued"
            gaps.append(row["next_attempt_at"] - at)
            assert outbox.dispatch(conn, FakeProvider(), at=row["next_attempt_at"] - timedelta(seconds=1)).sent == 0
            at = row["next_attempt_at"]
        else:
            assert report.failed == 1 and row["status"] == "failed"
    assert gaps == list(outbox.RETRY_DELAYS)


def test_a_permanent_refusal_fails_at_once_and_a_broken_configuration_stops_the_pass(
        conn: psycopg.Connection[Any]) -> None:
    bad, good = queue(conn), queue(conn)
    report = outbox.dispatch(conn, FakeProvider(ProviderError("permanent", "resend 422 validation_error"), "ok-2"),
                             at=NOW)
    assert report.failed == 1 and report.sent == 1
    assert message(conn, bad)["status"] == "failed" and message(conn, good)["status"] == "sent"
    first, second = queue(conn), queue(conn)
    fake = FakeProvider(ProviderError("config", "resend 403 validation_error"))
    report = outbox.dispatch(conn, fake, at=NOW)
    assert report.retried == 1 and report.stopped == "resend 403 validation_error" and len(fake.sent) == 1
    assert message(conn, first)["attempts"] == 1 and message(conn, second)["attempts"] == 0


def test_the_providers_daily_quota_waits_for_midnight_without_spending_an_attempt(
        conn: psycopg.Connection[Any]) -> None:
    mid, other = queue(conn), queue(conn)
    report = outbox.dispatch(conn, FakeProvider(ProviderError("quota_day", "resend 429 daily_quota_exceeded")), at=NOW)
    row = message(conn, mid)
    assert report.deferred == 1 and report.stopped == "resend 429 daily_quota_exceeded"
    assert row["attempts"] == 0 and row["status"] == "queued"
    assert row["next_attempt_at"] == (NOW + timedelta(days=1)).replace(hour=0, minute=5)
    assert message(conn, other)["attempts"] == 0


def test_the_daily_cap_keeps_the_rest_queued(conn: psycopg.Connection[Any]) -> None:
    first, second = queue(conn), queue(conn)
    report = outbox.dispatch(conn, FakeProvider(), at=NOW, cap=1)
    assert report.sent == 1 and report.capped
    assert {message(conn, first)["status"], message(conn, second)["status"]} == {"sent", "queued"}
    assert outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(hours=1), cap=1).sent == 0
    assert outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(days=1), cap=1).sent == 1


def test_the_readers_choices_and_the_address_stop_what_they_must(
        conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    support = Template("test_support_note", "support", ("ticket",), "/profile",
                       es=Copy("Respuesta", ("Hola, {name}.", "Te respondimos ({ticket}).")),
                       en=Copy("Answer", ("Hello, {name}.", "We answered ({ticket}).")),
                       values=lambda p, _locale, _zone: {"ticket": p["ticket"]}, sample=(("ticket", "1"),))
    monkeypatch.setitem(templates.TEMPLATES, support.name, support)
    uid = user_id(conn, READER)

    def both() -> tuple[int, int]:
        return (queue(conn, template="test_support_note", params={"ticket": "1"}), queue(conn))

    conn.execute("INSERT INTO customer.preferences (user_id, email_off) VALUES (%s, '{support}')", (uid,))
    conn.commit()
    optional, mandatory = both()
    assert outbox.dispatch(conn, FakeProvider(), at=NOW).suppressed == 1
    assert message(conn, optional)["status"] == "suppressed"
    assert message(conn, optional)["last_error"] == "switched off by the reader"
    assert message(conn, mandatory)["status"] == "sent"

    conn.execute("UPDATE customer.preferences SET email_off = '{}', email_status = 'complained', "
                 "email_status_at = now() WHERE user_id = %s", (uid,))
    conn.commit()
    optional, mandatory = both()
    outbox.dispatch(conn, FakeProvider(), at=NOW)
    assert message(conn, optional)["last_error"] == "address complained"
    assert message(conn, mandatory)["status"] == "sent"

    conn.execute("UPDATE customer.preferences SET email_status = 'bounced' WHERE user_id = %s", (uid,))
    conn.commit()
    optional, mandatory = both()
    fake = FakeProvider()
    assert outbox.dispatch(conn, fake, at=NOW).suppressed == 2 and fake.sent == []
    assert message(conn, mandatory)["last_error"] == "address bounced"


def test_two_messengers_never_send_the_same_message(fresh: str, conn: psycopg.Connection[Any]) -> None:
    first, second = queue(conn), queue(conn)
    with psycopg.connect(fresh) as other:
        other.execute("SELECT 1 FROM customer.messages_outbox WHERE id = %s FOR UPDATE", (first,))
        fake = FakeProvider()
        report = outbox.dispatch(conn, fake, at=NOW)
        other.rollback()
    assert report.sent == 1 and message(conn, second)["status"] == "sent"
    assert message(conn, first)["status"] == "queued"


def test_the_messenger_runs_alone(fresh: str) -> None:
    lock = runner.try_lock(fresh)
    assert lock is not None
    try:
        assert runner.try_lock(fresh) is None
    finally:
        lock.close()
    again = runner.try_lock(fresh)
    assert again is not None
    again.close()


def test_a_cycle_is_one_row_of_the_ledger_and_sends_only_when_switched_on(
        fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mid = queue(conn)
    stop = threading.Event()
    alive = tmp_path / "alive"
    fake = FakeProvider()
    totals = runner.run_cycle(fresh, fake, stop, tick_s=0.01, cycle_s=0.05, alive_file=alive)
    assert totals.sent == 0 and fake.sent == [] and message(conn, mid)["status"] == "queued"
    assert runner.alive(alive)
    monkeypatch.setenv("FBI_EMAIL_SEND", "1")
    totals = runner.run_cycle(fresh, fake, stop, tick_s=0.01, cycle_s=0.05, alive_file=alive)
    assert totals.sent == 1 and message(conn, mid)["status"] == "sent"
    stop.set()
    runner.run_cycle(fresh, fake, stop, tick_s=0.01, cycle_s=0.05, alive_file=alive)
    rows = conn.execute("SELECT status, notes, rows_updated FROM raw.ingestion_runs WHERE job_type = 'messenger_cycle' "
                        "ORDER BY id").fetchall()
    conn.commit()
    assert [r[0] for r in rows] == ["completed", "completed", "interrupted"]
    assert rows[0][1].startswith("sending off") and "sent 1" in rows[1][1] and rows[1][2] == 1


def test_the_next_messenger_closes_the_cycle_that_a_deploy_cut(fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """OPS-050: cut before it could write its end, its row stayed open for a quarter of an hour and the owner was told that something was wrong inside."""
    ledger = RunLedger(conn)
    cut, somebody_elses = ledger.open(runner.JOB_TYPE), ledger.open("live_odds_capture")
    if XDIST_WORKER:  # (with the messenger's own permissions, where the roles of the server are)
        monkeypatch.setattr(runner, "close_what_was_left", as_the_messenger(runner.close_what_was_left))
    stop = threading.Event()
    seen: list[Any] = []

    def look() -> None:
        seen.extend(conn.execute("SELECT status, finished_at IS NOT NULL, last_error FROM raw.ingestion_runs WHERE id = ANY(%s) ORDER BY id", ([cut, somebody_elses],)).fetchall())
        conn.commit()
        stop.set()

    runner.run(stop, dsn=fresh, provider_factory=look, tick_s=0.01, cycle_s=0.05, alive_file=tmp_path / "alive")
    assert seen[0][:2] == ("interrupted", True) and "closed by the next one" in seen[0][2], "before its own first cycle"
    assert seen[1] == ("running", False, None), "the worker's are the worker's"


def test_a_messenger_that_cannot_close_them_works_all_the_same(fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def refused(lock: psycopg.Connection[Any]) -> int:
        raise psycopg.errors.InsufficientPrivilege("permission denied")

    monkeypatch.setattr(runner, "close_what_was_left", refused)
    stop = threading.Event()
    monkeypatch.setattr(runner, "start_of_cycle", lambda *a, **k: stop.set())
    runner.run(stop, dsn=fresh, provider_factory=lambda: None, tick_s=0.01, cycle_s=0.05, alive_file=tmp_path / "alive")
    assert conn.execute("SELECT count(*) FROM raw.ingestion_runs WHERE job_type = %s", (runner.JOB_TYPE,)).fetchone() == (1,), "its cycle ran"
    conn.commit()


# ── the webhook ───────────────────────────────────────────────────────────────────────

def sent_message(conn: psycopg.Connection[Any], email: str = READER) -> tuple[int, str]:
    mid = queue(conn, email)
    provider_id = f"re-{uuid.uuid4().hex}"
    outbox.dispatch(conn, FakeProvider(provider_id), at=NOW)
    return mid, provider_id


def event(kind: str, provider_id: str, **data: Any) -> dict[str, Any]:
    return {"type": kind, "created_at": "2026-10-27T15:00:00Z",
            "data": {"email_id": provider_id, "to": [READER], "subject": "x", **data}}


def deliverability(conn: psycopg.Connection[Any], email: str = READER) -> str | None:
    row = conn.execute("SELECT email_status FROM customer.preferences WHERE user_id = %s",
                       (user_id(conn, email),)).fetchone()
    conn.commit()
    return str(row[0]) if row else None


def test_a_hard_bounce_is_recorded_once_and_stops_the_address(conn: psycopg.Connection[Any]) -> None:
    mid, provider_id = sent_message(conn)
    temporary = webhooks.apply_event(conn, event("email.bounced", provider_id, bounce={"type": "Temporary"}))
    conn.commit()
    assert not temporary.applied and message(conn, mid)["status"] == "sent" and deliverability(conn) is None
    outcome = webhooks.apply_event(conn, event("email.bounced", provider_id,
                                               bounce={"type": "Permanent", "subType": "Suppressed",
                                                       "message": f"{READER} does not exist"}))
    conn.commit()
    assert outcome.applied and outcome.status == "bounced"
    row = message(conn, mid)
    assert row["status"] == "bounced" and row["last_error"] == "bounced: Permanent/Suppressed"
    assert READER not in str(row)
    assert deliverability(conn) == "bounced"
    assert not webhooks.apply_event(conn, event("email.bounced", provider_id)).applied, "the same event twice"
    conn.commit()
    later = queue(conn)
    assert outbox.dispatch(conn, FakeProvider(), at=NOW).suppressed == 1
    assert message(conn, later)["last_error"] == "address bounced"


def test_a_complaint_stops_only_what_the_reader_can_switch_off_and_unknown_events_change_nothing(
        conn: psycopg.Connection[Any]) -> None:
    mid, provider_id = sent_message(conn)
    assert webhooks.apply_event(conn, event("email.complained", provider_id)).applied
    conn.commit()
    assert message(conn, mid)["status"] == "complained" and deliverability(conn) == "complained"
    for kind in ("email.delivered", "email.opened", "email.clicked", "email.sent"):
        assert not webhooks.apply_event(conn, event(kind, provider_id)).applied
    assert not webhooks.apply_event(conn, event("email.bounced", "re-nobody")).applied
    assert not webhooks.apply_event(conn, {"type": "email.bounced"}).applied
    conn.commit()
    _, other = sent_message(conn, READER_EN)
    assert webhooks.apply_event(conn, event("email.suppressed", other)).status == "suppressed"
    conn.commit()
    assert deliverability(conn, READER_EN) == "bounced"


def signed(body: bytes, *, ts: int | None = None) -> dict[str, str]:
    stamp = str(ts if ts is not None else int(time.time()))
    msg_id = f"msg_{uuid.uuid4().hex[:12]}"
    return {**SAME_SITE, "svix-id": msg_id, "svix-timestamp": stamp,
            "svix-signature": f"v1,{webhooks.sign(WEBHOOK_SECRET, msg_id, stamp, body)}"}


def test_the_webhook_believes_only_signed_fresh_events(conn: psycopg.Connection[Any],
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.api.app import create_app

    mid, provider_id = sent_message(conn)
    body = json.dumps(event("email.bounced", provider_id, bounce={"type": "Permanent"})).encode()
    api = TestClient(create_app())
    assert api.post("/api/v1/webhooks/resend", content=body, headers=signed(body)).status_code == 404
    monkeypatch.setenv("FBI_RESEND_WEBHOOK_SECRET", WEBHOOK_SECRET)
    assert api.post("/api/v1/webhooks/resend", content=body).status_code == 401
    assert api.post("/api/v1/webhooks/resend", content=body,
                    headers=signed(body, ts=int(time.time()) - 600)).status_code == 401
    tampered = body.replace(b"Permanent", b"Temporary")
    assert api.post("/api/v1/webhooks/resend", content=tampered, headers=signed(body)).status_code == 401
    assert message(conn, mid)["status"] == "sent"
    assert api.post("/api/v1/webhooks/resend", content=b"not json", headers=signed(b"not json")).status_code == 400
    r = api.post("/api/v1/webhooks/resend", content=body, headers=signed(body))
    assert r.status_code == 204, r.text
    assert message(conn, mid)["status"] == "bounced"


# ── the reader and the owner over HTTP ────────────────────────────────────────────────

def test_the_reader_chooses_the_optional_categories_only(fresh: str) -> None:
    c = client(READER)
    prefs = c.get("/api/v1/me/preferences").json()
    assert prefs["email_status"] == "ok" and prefs["email_status_at"] is None
    assert {e["category"]: (e["on"], e["locked"]) for e in prefs["email"]} == {
        "account": (True, True), "security": (True, True), "membership": (True, False), "support": (True, False),
        "privacy": (True, True), "legal": (True, True), "service": (True, False)}
    r = c.patch("/api/v1/me/preferences", json={"email": {"membership": False}})
    assert r.status_code == 200, r.text
    assert {e["category"]: e["on"] for e in r.json()["email"]}["membership"] is False
    refused = c.patch("/api/v1/me/preferences", json={"email": {"privacy": False}})
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "mandatory_category"
    assert c.patch("/api/v1/me/preferences", json={"email": {"marketing": True}}).status_code == 422
    assert c.patch("/api/v1/me/preferences", json={"email": {"membership": True}}).json()["email"][2]["on"] is True
    no_header = TestClient(c.app)
    no_header.cookies = c.cookies
    assert no_header.patch("/api/v1/me/preferences", json={"email": {"support": False}}).status_code == 403
    assert TestClient(c.app, headers=SAME_SITE).get("/api/v1/me/preferences").status_code == 401


def test_a_privacy_request_and_its_answer_queue_their_messages_without_their_words(fresh: str) -> None:
    reader, owner = client(READER), client(OWNER)
    r = reader.post("/api/v1/me/privacy-requests", json={"kind": "privacy_query", "message": SECRET_TEXT})
    assert r.status_code == 201, r.text
    ticket = r.json()
    a = owner.post(f"/api/v1/admin/privacy-requests/{ticket['id']}/answer",
                   json={"body": OWNER_TEXT, "status": "answered"})
    assert a.status_code == 200, a.text
    with psycopg.connect(fresh) as conn:
        rows = conn.execute("SELECT template, params, dedup_key FROM customer.messages_outbox ORDER BY id").fetchall()
    assert [r[0] for r in rows] == ["privacy_request_received", "privacy_request_answered"]
    assert rows[0][1] == {"request": "privacy_query", "ticket": str(ticket["id"]), "deadline": ticket["due_on"]}
    assert rows[0][2] == f"privacy_request_received:{ticket['id']}"
    assert rows[1][1] == {"request": "privacy_query", "ticket": str(ticket["id"])}
    assert SECRET_TEXT not in str(rows) and OWNER_TEXT not in str(rows)

    queue_view = owner.get("/api/v1/admin/messages").json()
    assert queue_view["sending"] is False and queue_view["counts"]["queued"] == 2
    assert [m["template"] for m in queue_view["messages"]] == ["privacy_request_answered", "privacy_request_received"]
    assert queue_view["messages"][0]["user_email"] == READER
    receipt = queue_view["messages"][1]["id"]
    preview = owner.get(f"/api/v1/admin/messages/{receipt}/preview").json()
    assert preview["link"] == "https://predigol.example/profile#privacy"
    assert READER_NAME in preview["text"] and SECRET_TEXT not in preview["text"] + preview["html"]
    assert owner.get("/api/v1/admin/messages", params={"status": "sent"}).json()["messages"] == []
    assert reader.get("/api/v1/admin/messages").status_code == 403
    assert owner.get("/api/v1/admin/messages/999999/preview").status_code == 404


def test_the_console_previews_any_template_and_sends_a_test_only_to_its_own_administrator(fresh: str) -> None:
    """AP-M02: the preview is the render the messenger calls; the test is queued for the administrator's own account, in
    the language shown, at most five an hour, recorded in the trail; a reader reaches neither."""
    reader, owner = client(READER), client(OWNER)
    es = owner.post("/api/v1/admin/messages/preview", json={"template": "privacy_request_answered", "locale": "es"})
    assert es.status_code == 200, es.text
    en = owner.post("/api/v1/admin/messages/preview", json={"template": "privacy_request_answered", "locale": "en"})
    assert en.status_code == 200 and en.json()["subject"] != es.json()["subject"]
    given = owner.post("/api/v1/admin/messages/preview", json={
        "template": "privacy_request_answered", "locale": "es", "params": {"request": "privacy_claim", "ticket": "99"}})
    assert given.status_code == 200 and given.json()["html"] != es.json()["html"]
    assert owner.post("/api/v1/admin/messages/preview", json={"template": "privacy_request_answered", "locale": "es",
                                                               "params": {"token": "x"}}).status_code == 422
    assert owner.post("/api/v1/admin/messages/preview", json={"template": "no_such", "locale": "es"}).status_code == 404
    assert owner.post("/api/v1/admin/messages/preview", json={"template": "welcome", "locale": "fr"}).status_code == 422
    assert reader.post("/api/v1/admin/messages/preview",
                       json={"template": "privacy_request_answered", "locale": "es"}).status_code == 403
    assert reader.post("/api/v1/admin/messages/test",
                       json={"template": "privacy_request_answered", "locale": "es"}).status_code == 403

    with psycopg.connect(fresh) as conn:
        before = int(conn.execute("SELECT count(*) FROM auth.audit_events WHERE action = 'admin.message_test' "
                                  "AND at > now() - interval '1 hour'").fetchone()[0])  # type: ignore[index]
        assert conn.execute("SELECT count(*) FROM customer.messages_outbox").fetchone() == (0,)  # a preview queues nothing
    sent = owner.post("/api/v1/admin/messages/test", json={"template": "privacy_request_answered", "locale": "en"})
    assert sent.status_code == 200 and sent.json() == {"queued": True}
    with psycopg.connect(fresh) as conn:
        rows = conn.execute("SELECT u.email, o.locale, o.template FROM customer.messages_outbox o "
                            "JOIN auth.users u ON u.id = o.user_id").fetchall()
        assert rows == [(OWNER, "en", "privacy_request_answered")]
        event = conn.execute("SELECT detail FROM auth.audit_events WHERE action = 'admin.message_test' "
                             "ORDER BY id DESC LIMIT 1").fetchone()
        assert event is not None and event[0] == {"template": "privacy_request_answered"}
    # a message with a one-use link is previewed, never sent as a test
    assert owner.post("/api/v1/admin/messages/test", json={"template": "email_verification", "locale": "es"}
                      ).status_code == 422
    allowed = max(0, outbox_test_limit() - before - 1)
    for _ in range(allowed):
        assert owner.post("/api/v1/admin/messages/test",
                          json={"template": "privacy_request_answered", "locale": "es"}).status_code == 200
    limited = owner.post("/api/v1/admin/messages/test", json={"template": "privacy_request_answered", "locale": "es"})
    assert limited.status_code == 429 and limited.json()["error"]["code"] == "test_limit"


def outbox_test_limit() -> int:
    from fbi.api.routers.messaging import TEST_PER_HOUR

    return TEST_PER_HOUR


def test_the_branded_layout_is_what_the_queue_preview_shows_when_the_switch_is_on(
        fresh: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """AP-M01 through the real endpoint: with FBI_EMAIL_V2 the owner's preview of a queued message is the branded page."""
    reader, owner = client(READER), client(OWNER)
    r = reader.post("/api/v1/me/privacy-requests", json={"kind": "privacy_query", "message": SECRET_TEXT})
    assert r.status_code == 201, r.text
    queued = owner.get("/api/v1/admin/messages").json()["messages"][0]["id"]
    plain = owner.get(f"/api/v1/admin/messages/{queued}/preview").json()["html"]
    assert "#0e2318" not in plain
    monkeypatch.setenv("FBI_EMAIL_V2", "on")
    branded = owner.get(f"/api/v1/admin/messages/{queued}/preview").json()["html"]
    assert "#0e2318" in branded and "<script" not in branded and "http://" not in branded
    assert SECRET_TEXT not in branded


# ── the owner's notices ───────────────────────────────────────────────────────────────

def synthetic_run(conn: psycopg.Connection[Any], status: str, at: datetime) -> None:
    conn.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, params, started_at, finished_at, status, "
                 "last_error) VALUES ('a5-synthetic', 'synthetic_journey', '{}'::jsonb, %s, %s, %s, %s)",
                 (at, at + timedelta(seconds=20), status, "home: HTTP 502" if status == "failed" else None))
    conn.commit()


def test_the_owners_notices_carry_counts_and_a_button_never_a_readers_data(fresh: str, conn: psycopg.Connection[Any],
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    privacy.open_request(user_id(conn, READER), "privacy_query", SECRET_TEXT)
    today = privacy.bogota_today(datetime.now(UTC))
    conn.execute("""
        INSERT INTO customer.support_tickets (user_id, kind, opened_at, due_on) VALUES (%s, 'privacy_claim', now(), %s)
    """, (user_id(conn, READER), workdays.add_business_days(today, 1)))
    failed = queue(conn)
    conn.execute("UPDATE customer.messages_outbox SET status = 'failed', attempts = 6, "
                 "last_error = 'resend 422 validation_error' WHERE id = %s", (failed,))
    conn.commit()
    stuck = queue(conn)
    with psycopg.connect(fresh) as maint:
        maint.execute("SET LOCAL fbi.customer_maintenance = 'on'")
        maint.execute("UPDATE customer.messages_outbox SET created_at = now() - interval '2 hours', "
                      "next_attempt_at = now() - interval '2 hours' WHERE id = %s", (stuck,))
    start = datetime.now(UTC) - timedelta(hours=1)
    synthetic_run(conn, "failed", start)
    synthetic_run(conn, "failed", start + timedelta(minutes=15))

    monkeypatch.setattr(notices, "MORNING_HOUR", 24)  # the morning's message has its own test, at its own hour
    drafts = notices.collect(conn, at=datetime.now(UTC), sending=True, provider=False)
    conn.commit()
    assert sorted(d.kind for d in drafts) == ["outbox_failing", "synthetic_failed", "ticket_new"]
    forbidden = (READER, READER.split("@")[0], READER_NAME, "Zacarías", SECRET_TEXT, "zzq-7781", READER_EN, OTHER)
    for d in drafts:
        text = " ".join((d.title, d.body, json.dumps(d.payload, ensure_ascii=False)))
        assert not [f for f in forbidden if f in text], (d.kind, text)
        assert "http" not in d.body and d.payload["buttons"][0][0][1].startswith("/admin/"), d.kind
    by_kind = {d.kind: d for d in drafts}
    assert by_kind["ticket_new"].title == "2 mensajes nuevos de lectores"
    assert "1 reclamo sobre sus datos y 1 consulta sobre sus datos" in by_kind["ticket_new"].body or \
        "1 consulta sobre sus datos y 1 reclamo sobre sus datos" in by_kind["ticket_new"].body
    assert "falta conectar el servicio de correo" in by_kind["outbox_failing"].body and "FBI_" not in by_kind["outbox_failing"].body
    assert "1 correo falló" in by_kind["outbox_failing"].body and "1 correo espera" in by_kind["outbox_failing"].body
    assert "resend 422 validation_error" in by_kind["outbox_failing"].body
    assert by_kind["synthetic_failed"].title == "PrediGol falla para tus lectores"
    assert "Dile a Seguridad: «la visita de prueba falla»." in by_kind["synthetic_failed"].body
    assert "UTC" not in by_kind["synthetic_failed"].body, "the owner's own hour (UX-518)"
    assert notices.write(conn, drafts) == 3
    assert notices.write(conn, notices.collect(conn, at=datetime.now(UTC), sending=True, provider=False)) == 0
    rows = conn.execute("SELECT kind, status FROM audit.notifications WHERE kind IN ('ticket_new', 'privacy_due', "
                        "'outbox_failing', 'synthetic_failed')").fetchall()
    conn.commit()
    assert sorted(rows) == sorted((k, "queued") for k in by_kind), "queued for the worker's notifier"


def test_a_new_ticket_is_one_notice_and_the_journey_needs_two_failures_in_a_row(
        conn: psycopg.Connection[Any]) -> None:
    privacy.open_request(user_id(conn, READER), "privacy_query", "uno")
    assert notices.write(conn, notices.ticket_new(conn)) == 1
    assert notices.ticket_new(conn) == []
    privacy.open_request(user_id(conn, OTHER), "privacy_query", "dos")
    [second] = notices.ticket_new(conn)
    assert second.payload["count"] == 1 and second.title == "Un lector te escribió sobre sus datos"
    start = datetime.now(UTC) - timedelta(hours=2)
    synthetic_run(conn, "failed", start)
    assert notices.synthetic_failed(conn) == []
    synthetic_run(conn, "completed", start + timedelta(minutes=15))
    synthetic_run(conn, "failed", start + timedelta(minutes=30))
    assert notices.synthetic_failed(conn) == [], "a pass in between: no streak"
    synthetic_run(conn, "failed", start + timedelta(minutes=45))
    [streak] = notices.synthetic_failed(conn)
    synthetic_run(conn, "failed", start + timedelta(minutes=60))
    [longer] = notices.synthetic_failed(conn)
    assert streak.dedup_key == longer.dedup_key and longer.payload["runs"] == 3
    assert notices.write(conn, [longer]) == 1
    synthetic_run(conn, "completed", start + timedelta(minutes=100))
    synthetic_run(conn, "completed", start + timedelta(minutes=115))
    [again] = notices.synthetic_failed(conn)
    assert (again.title, again.body) == ("PrediGol ya funciona otra vez", "Falló durante 1 hora y 10 minutos."), "from the first failure to the first visit that passed"
    assert again.payload == {"again": True} and notices.write(conn, [again]) == 1 and notices.synthetic_failed(conn) == [], "once"
    assert notices.outbox_failing(conn, at=datetime.now(UTC), sending=False, provider=False) == []


def test_a_mail_kept_for_tomorrow_on_a_full_day_is_not_told_as_stuck(fresh: str, conn: psycopg.Connection[Any]) -> None:
    """The notices that can wait are kept for tomorrow (hold_notices): by then they are over an hour old, and nothing is wrong."""
    at = datetime.now(UTC)
    kept = queue(conn)

    def put(values: str) -> list[Draft]:
        with psycopg.connect(fresh) as maint:
            maint.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            maint.execute(f"UPDATE customer.messages_outbox SET created_at = now() - interval '3 hours', {values} WHERE id = %s", (kept,))
        found = notices.outbox_failing(conn, at=at, sending=True, provider=True)
        conn.commit()
        return found

    assert put("attempts = 0, next_attempt_at = now() + interval '9 hours'") == []
    [late] = put("attempts = 0, next_attempt_at = now() - interval '2 hours'")
    assert late.payload["stuck"] == 1 and "1 correo espera desde hace más de una hora" in late.body
    assert put("attempts = 0, next_attempt_at = now() - interval '20 minutes'") == [], "its turn has just come"
    [retried] = put("attempts = 2, next_attempt_at = now() + interval '1 hour'")
    assert retried.payload["stuck"] == 1, "tried twice and still here"


# ── a material change of a legal text ─────────────────────────────────────────────────

def test_a_published_material_change_is_one_message_per_reader_who_accepted_the_text_before(
        conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    real = legal.register()

    def published(*versions: tuple[str, bool]) -> tuple[legal.Version, ...]:
        base = real["terms"][0]
        return tuple(legal.Version(version=v, date=v[:10], draft=False, material=m, changes=base.changes,
                                   sha256=base.sha256) for v, m in versions)

    fake: dict[legal.DocumentName, tuple[legal.Version, ...]] = {
        "terms": published(("2026-11-01", True), ("2026-12-01", True)),
        "privacy": published(("2026-11-01", True)),
        "responsible_gaming": published(("2026-11-01", True)),
    }
    monkeypatch.setattr(legal, "register", lambda: fake)
    legal.load.cache_clear()  # load() is cached: the texts of the fake register must not outlive this test
    request.addfinalizer(legal.load.cache_clear)
    monkeypatch.setenv(consents.GATE_ENV, "1")
    accepted_before = (READER, READER_EN, OWNER, ROBOT)
    for email in accepted_before:
        conn.execute("""
            INSERT INTO customer.consents (user_id, kind, granted, document, version, sha256, locale, statement, source)
            VALUES (%s, 'terms', true, 'terms', '2026-11-01', %s, 'es', 'Acepto', 'gate')
        """, (user_id(conn, email), "0" * 64))
    conn.execute("""
        INSERT INTO customer.consents (user_id, kind, granted, document, version, sha256, locale, statement, source)
        VALUES (%s, 'terms', true, 'terms', '2026-12-01', %s, 'en', 'I accept', 'gate')
    """, (user_id(conn, READER_EN), "0" * 64))
    conn.commit()
    assert enqueue_legal_changes(conn) == 1
    conn.commit()
    rows = conn.execute("SELECT user_id, template, locale, params, dedup_key FROM customer.messages_outbox").fetchall()
    conn.commit()
    assert rows == [(user_id(conn, READER), "legal_change", "es", {"document": "terms", "version": "2026-12-01"},
                     f"legal_change:terms:2026-12-01:{user_id(conn, READER)}")]
    assert enqueue_legal_changes(conn) == 0, "once per reader and version"
    conn.rollback()
    monkeypatch.setenv(consents.GATE_ENV, "drafts")
    fake["terms"] = published(("2026-11-01", True), ("2026-12-01", False))
    assert enqueue_legal_changes(conn) == 0, "a change that is not material asks no one"
    fake["terms"] = published(("2026-12-01", True))
    assert enqueue_legal_changes(conn) == 0, "the first published version is not a change"
    monkeypatch.setenv(consents.GATE_ENV, "0")
    fake["terms"] = published(("2026-11-01", True), ("2027-01-01", True))
    assert enqueue_legal_changes(conn) == 0, "without the gate the e-mail would promise what does not happen"
    conn.rollback()


def test_a_request_due_soon_or_late_waits_for_the_morning(conn: psycopg.Connection[Any]) -> None:
    today = privacy.bogota_today(datetime.now(UTC))
    conn.execute("""
        INSERT INTO customer.support_tickets (user_id, kind, opened_at, due_on)
        VALUES (%s, 'privacy_query', now() - interval '20 days', %s), (%s, 'privacy_claim', now(), %s)
    """, (user_id(conn, READER), today - timedelta(days=1), user_id(conn, OTHER),
          workdays.add_business_days(today, 10)))
    conn.commit()
    lines, buttons, counts = notices._needs(conn, at=datetime.now(UTC), today=today)
    assert (counts["privacy_soon"], counts["privacy_late"]) == (0, 1)
    assert "1 solicitud de datos sin responder y con el plazo legal vencido" in lines and ("Responder", "/admin/support") in buttons
    assert isinstance(today, date)


def test_the_operators_real_test_goes_through_the_queue(fresh: str, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import email_test

    assert email_test.main(["queue", "--user", "nobody@example.org"]) == 1
    assert email_test.main(["queue", "--user", READER.upper()]) == 0
    out = capsys.readouterr().out
    assert "queued message" in out and "OFF" in out
    mid = int(out.split("queued message ")[1].split()[0])
    assert email_test.main(["status", str(mid)]) == 0
    status = capsys.readouterr().out
    assert "queued, 0 attempt(s)" in status and READER not in status and READER_NAME not in status
    assert email_test.main(["status", "999999"]) == 1


def test_the_readers_export_holds_their_messages_and_choices_and_nobody_elses(conn: psycopg.Connection[Any]) -> None:
    mine, _ = queue(conn, READER), queue(conn, OTHER)
    conn.execute("INSERT INTO customer.preferences (user_id, email_off) VALUES (%s, '{membership}')",
                 (user_id(conn, READER),))
    conn.commit()
    outbox.dispatch(conn, FakeProvider("re-export-1"), at=NOW)
    document = privacy.export(conn, user_id(conn, READER))
    conn.commit()
    assert [(m["template"], m["status"]) for m in document["messages"]] == [("privacy_request_answered", "sent")]
    assert document["notification_preferences"]["email_switched_off"] == ["membership"]
    assert document["notification_preferences"]["email_status"] == "ok"
    assert "re-export-1" not in json.dumps(document) and "provider_id" not in json.dumps(document)
    assert mine and OTHER not in json.dumps(document)


# ── closing plan 4.1: the service's notices, the only reminder and the QA mailbox ─────────────────────────────────

def maintenance(conn: psycopg.Connection[Any], email: str = READER, *, key: str | None = None) -> int:
    """A scheduled maintenance that ends two days after the simulated moment: never «too late» while the test runs."""
    return queue(conn, email, key=key, template="maintenance_scheduled",
                 params={"starts": (NOW + timedelta(days=1)).isoformat(timespec="seconds"),
                         "ends": (NOW + timedelta(days=1, hours=1)).isoformat(timespec="seconds")})


def important_change(conn: psycopg.Connection[Any], email: str = READER) -> int:
    return queue(conn, email, template="important_change", params={"update": "2026-11-04-explicame"})


def test_service_notices_have_their_own_daily_cap_and_never_hold_back_the_accounts_mail(
        conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EMAIL_SERVICE_DAILY_CAP", "2")
    service = [maintenance(conn) for _ in range(3)]
    mandatory = queue(conn)  # a privacy answer: queued after them, sent before them (the priorities)
    fake = FakeProvider()
    report = outbox.dispatch(conn, fake, at=NOW, cap=90)
    assert report.sent == 3 and report.deferred == 1 and not report.capped
    assert message(conn, mandatory)["status"] == "sent"
    assert [message(conn, m)["status"] for m in service] == ["sent", "sent", "queued"]
    held = message(conn, service[2])
    assert held["attempts"] == 0 and held["next_attempt_at"] > NOW + timedelta(hours=8), "no attempt is spent"
    assert outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(hours=1), cap=90).sent == 0
    late_mandatory = queue(conn)
    assert outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(hours=2), cap=90).sent == 1, \
        "the account's mail still leaves while the service's waits"
    assert message(conn, late_mandatory)["status"] == "sent"
    next_day = outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(days=1), cap=90)
    assert next_day.sent == 1 and message(conn, service[2])["status"] == "sent"


def test_the_ends_and_the_service_notices_take_half_of_the_day_and_the_rest_is_for_who_is_waiting(conn: psycopg.Connection[Any]) -> None:
    """UX-631: with many trials ending on one morning, whoever opens an account at noon still gets the link that lets them in."""
    ends = {"ends": (NOW + timedelta(days=3)).isoformat(timespec="seconds"), "kind": "trial"}
    told = [queue(conn, template="membership_expiring", params=ends) for _ in range(3)]
    service = maintenance(conn)
    report = outbox.dispatch(conn, FakeProvider(), at=NOW, cap=4)
    assert (report.sent, report.deferred, report.capped) == (2, 2, False)
    assert [message(conn, m)["status"] for m in (*told, service)] == ["sent", "sent", "queued", "queued"]
    held = message(conn, told[2])
    assert held["attempts"] == 0 and held["next_attempt_at"] > NOW + timedelta(hours=8), "no attempt is spent"
    waiting = [queue(conn) for _ in range(3)]
    noon = outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(hours=2), cap=4)
    assert noon.sent == 2 and noon.capped, "the other half of the day, and never more than the whole"
    assert [message(conn, m)["status"] for m in waiting] == ["sent", "sent", "queued"]
    outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(days=1), cap=4)
    assert [message(conn, m)["status"] for m in (waiting[2], told[2], service)] == ["sent", "sent", "sent"]


def test_what_is_left_of_the_day_counts_what_left_and_what_waits_in_front(
        conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EMAIL_DAILY_CAP", "10")
    assert outbox.left_today(conn, NOW) == 10
    queue(conn)
    outbox.dispatch(conn, FakeProvider(), at=NOW)
    queue(conn)
    maintenance(conn)  # it gives way: a link leaves before it
    assert outbox.left_today(conn, NOW) == 8
    assert outbox.left_today(conn, NOW + timedelta(days=1)) == 9, "what left yesterday is yesterday's"


def test_a_service_cap_of_zero_holds_every_service_notice_and_the_whole_cap_is_never_exceeded(
        conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EMAIL_SERVICE_DAILY_CAP", "0")
    service = maintenance(conn)
    assert outbox.dispatch(conn, FakeProvider(), at=NOW, cap=90).sent == 0
    assert message(conn, service)["status"] == "queued"
    monkeypatch.setenv("FBI_EMAIL_SERVICE_DAILY_CAP", "50")
    queued_again = maintenance(conn)
    report = outbox.dispatch(conn, FakeProvider(), at=NOW + timedelta(days=1), cap=1)
    assert report.sent == 1 and report.capped, "the service's own cap never lifts the day's cap as a whole"
    assert {message(conn, service)["status"], message(conn, queued_again)["status"]} == {"sent", "queued"}


def test_an_important_change_reaches_who_switched_service_off_but_never_a_bad_address(
        conn: psycopg.Connection[Any]) -> None:
    uid = user_id(conn, READER)
    conn.execute("INSERT INTO customer.preferences (user_id, email_off) VALUES (%s, '{service}')", (uid,))
    conn.commit()
    plain, critical = maintenance(conn), important_change(conn)
    outbox.dispatch(conn, FakeProvider(), at=NOW)
    assert message(conn, plain)["status"] == "suppressed"
    assert message(conn, plain)["last_error"] == "switched off by the reader"
    assert message(conn, critical)["status"] == "sent", "an important change is never switched off"
    conn.execute("UPDATE customer.preferences SET email_status = 'complained', email_status_at = now() "
                 "WHERE user_id = %s", (uid,))
    conn.commit()
    refused = important_change(conn, READER_EN) and important_change(conn)
    outbox.dispatch(conn, FakeProvider(), at=NOW)
    assert message(conn, refused)["last_error"] == "address complained"
    conn.execute("UPDATE customer.preferences SET email_status = 'bounced' WHERE user_id = %s", (uid,))
    conn.commit()
    bounced = important_change(conn)
    outbox.dispatch(conn, FakeProvider(), at=NOW)
    assert message(conn, bounced)["last_error"] == "address bounced"


def test_the_reader_can_switch_the_service_off_and_the_database_keeps_the_choice(fresh: str) -> None:
    c = client(READER)
    prefs = c.get("/api/v1/me/preferences").json()
    assert {e["category"]: e["on"] for e in prefs["email"]}["service"] is True
    off = c.patch("/api/v1/me/preferences", json={"email": {"service": False}})
    assert off.status_code == 200, off.text
    assert {e["category"]: e["on"] for e in off.json()["email"]}["service"] is False
    with psycopg.connect(fresh) as db:
        row = db.execute("SELECT email_off FROM customer.preferences WHERE user_id = (SELECT id FROM auth.users "
                         "WHERE email = %s)", (READER,)).fetchone()
    assert row is not None and list(row[0]) == ["service"]
    assert c.patch("/api/v1/me/preferences", json={"email": {"service": True}}).json()["email"][-1]["on"] is True


@pytest.fixture()
def invitations(fresh: str) -> Iterator[None]:
    """The invited accounts a test creates (all at invited.test) go with it: the accounts of the module stay."""
    def forget() -> None:
        with psycopg.connect(fresh) as c:
            c.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            who = "(SELECT id FROM auth.users WHERE email LIKE '%%@invited.test')"
            for table in ("customer.messages_outbox", "customer.preferences", "auth.account_tokens"):
                c.execute(f"DELETE FROM {table} WHERE user_id IN {who}")
            c.execute("DELETE FROM auth.audit_events WHERE target_user_id IN " + who)
            c.execute("DELETE FROM auth.users WHERE email LIKE '%%@invited.test'")

    forget()
    yield
    forget()


def invited(conn: psycopg.Connection[Any], email: str, *, sent_hours_ago: float | None) -> tuple[int, int]:
    """An invited account and its invitation: sent that long ago (``None``: the e-mail has not left yet)."""
    from fbi.auth import passwords, store, tokens

    row = store.insert_user(conn, email=email, display_name=f"Invitada {email}", password_hash=passwords.unusable_hash(),
                            role="USER", language="es", timezone="America/Bogota", status="invited")
    uid = int(row["id"])
    grant = tokens.issue(conn, uid, "invite")
    assert grant is not None
    if sent_hours_ago is not None:
        sent = datetime.now(UTC) - timedelta(hours=sent_hours_ago)
        conn.execute("UPDATE auth.account_tokens SET token_hash = %s, sent_at = %s, expires_at = %s WHERE id = %s",
                     (uuid.uuid4().hex + uuid.uuid4().hex, sent, sent + tokens.LIFETIME["invite"], grant))
    conn.commit()
    return uid, grant


def test_an_invitation_nobody_used_gets_one_reminder_after_72_hours_with_its_own_link(
        invitations: None, fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.auth import tokens
    from fbi.messaging import reminders

    waiting, waiting_grant = invited(conn, "waiting@invited.test", sent_hours_ago=73)
    invited(conn, "young@invited.test", sent_hours_ago=60)  # not yet
    invited(conn, "unsent@invited.test", sent_hours_ago=None)  # the invitation's e-mail has not even left
    expired, _ = invited(conn, "expired@invited.test", sent_hours_ago=24 * 8)  # its link no longer works
    spam, _ = invited(conn, "spam@invited.test", sent_hours_ago=80)
    conn.execute("INSERT INTO customer.preferences (user_id, email_status, email_status_at) VALUES (%s, 'complained', "
                 "now())", (spam,))
    conn.commit()
    now = datetime.now(UTC)
    monkeypatch.delenv(tokens.SWITCH, raising=False)
    assert reminders.queue(conn, at=now) == 0, "with self-service off no link is issued, and none is reminded"
    monkeypatch.setenv(tokens.SWITCH, "1")
    assert reminders.queue(conn, at=now) == 1
    assert reminders.queue(conn, at=now + timedelta(hours=1)) == 0, "the same invitation is reminded once"
    row = conn.execute("SELECT user_id, template, category, params, dedup_key FROM customer.messages_outbox "
                       "WHERE template = 'activation_reminder'").fetchall()
    conn.commit()
    assert row == [(waiting, "activation_reminder", "account", {"grant": str(waiting_grant)},
                    f"activation_reminder:{waiting_grant}")]
    assert expired not in {r[0] for r in row}
    # it leaves with the invitation's own link and the same expiry: nothing is extended
    link_before = conn.execute("SELECT token_hash, expires_at FROM auth.account_tokens WHERE id = %s",
                               (waiting_grant,)).fetchone()
    conn.commit()
    fake = FakeProvider()
    assert outbox.dispatch(conn, fake, at=datetime.now(UTC)).sent == 1
    [mail] = [m for m in fake.sent if "invitación" in m.subject]
    assert "activate#t=" in mail.text
    assert conn.execute("SELECT token_hash, expires_at FROM auth.account_tokens WHERE id = %s",
                        (waiting_grant,)).fetchone() == link_before
    conn.commit()


def test_a_new_invitation_starts_a_new_count_and_an_activated_account_is_never_reminded(
        invitations: None, fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.auth import tokens
    from fbi.messaging import reminders

    monkeypatch.setenv(tokens.SWITCH, "1")
    uid, first = invited(conn, "again@invited.test", sent_hours_ago=100)
    assert reminders.queue(conn, at=datetime.now(UTC)) == 1
    second = tokens.issue(conn, uid, "invite")  # the owner sends it again: the first link stops working
    assert second is not None and second != first
    sent = datetime.now(UTC) - timedelta(hours=75)
    conn.execute("UPDATE auth.account_tokens SET token_hash = %s, sent_at = %s, expires_at = %s WHERE id = %s",
                 (uuid.uuid4().hex + uuid.uuid4().hex, sent, sent + tokens.LIFETIME["invite"], second))
    conn.commit()
    assert reminders.queue(conn, at=datetime.now(UTC)) == 1, "a new invitation, a new reminder"
    conn.execute("UPDATE auth.users SET status = 'active' WHERE id = %s", (uid,))
    conn.commit()
    assert reminders.queue(conn, at=datetime.now(UTC) + timedelta(days=1)) == 0


def test_the_messenger_queues_the_reminder_at_the_start_of_every_cycle(
        invitations: None, fresh: str, conn: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    from fbi.auth import tokens

    monkeypatch.setenv(tokens.SWITCH, "1")
    monkeypatch.setenv("FBI_LIFECYCLE", "0")  # the cycle's other jobs are proved elsewhere: this one proves its own step
    invited(conn, "cycle@invited.test", sent_hours_ago=96)
    totals = runner.CycleTotals()
    runner.start_of_cycle(conn, totals, sending=False, provider=False)
    assert totals.reminders == 1 and not totals.errors
    assert "activation reminders 1" in totals.notes(sending=False, provider=False)
    again = runner.CycleTotals()
    runner.start_of_cycle(conn, again, sending=False, provider=False)
    assert again.reminders == 0, "a cycle repeated adds nothing"


def test_the_qa_mailbox_queues_one_sample_of_every_email_for_the_owners_own_account(
        fresh: str, conn: psycopg.Connection[Any], capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import email_test

    assert email_test.main(["queue", "--user", READER, "--all"]) == 0
    assert "queued messages" in capsys.readouterr().out
    rows = conn.execute("SELECT template, status FROM customer.messages_outbox ORDER BY template").fetchall()
    conn.commit()
    assert {r[0] for r in rows} == {t.name for t in email_test.samples()}
    assert all(r[1] == "queued" for r in rows)
    # every sample leaves, rendered, through the fake provider (the owner's mailbox, with the real one)
    fake = FakeProvider()
    report = outbox.dispatch(conn, fake, at=datetime.now(UTC), limit=50)
    assert report.sent == len(rows) and report.suppressed == 0 and report.failed == 0, report
    assert {m.tags["template"] for m in fake.sent} == {r[0] for r in rows}
    assert all(m.to == READER and READER_NAME.split()[0] in m.text for m in fake.sent)
