"""The notifier records every kind it drafts (revision 0067).

From 5 Oct 2026 05:45 UTC the run watchdog's messages (run_recovered, job_failing) were drafted but refused by the
database CHECK, and each refusal rolled back every other message of the run: nothing was recorded for 21 hours."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import competition_watch
from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.notify import service
from fbi.notify.service import KINDS, Draft, run_notifier
from fbi.ops.run_watchdog import recover_runs
from fbi.ownerbot.hands import HANDS

from .conftest import Seed


class Seen:
    """A channel that keeps what it was given, and numbers it as Telegram does."""
    name = "seen"

    def __init__(self) -> None:
        self.messages: list[tuple[str, str, dict[str, Any]]] = []
        self.edits: list[tuple[int, str, str]] = []

    def send(self, title: str, body: str, **how: Any) -> int:
        self.messages.append((title, body, how))
        return len(self.messages)

    def edit(self, message: int, title: str, body: str, **how: Any) -> None:
        self.edits.append((message, title, body))


@pytest.fixture()
def conn(migrated_database: str) -> Iterator[psycopg.Connection]:
    with psycopg.connect(migrated_database) as c:
        top = c.execute("SELECT coalesce(max(id), 0) FROM audit.notifications").fetchone()
        c.commit()
        yield c
        c.rollback()
        c.execute("DELETE FROM audit.notifications WHERE id > %s", (top[0] if top else 0,))
        c.execute("DELETE FROM raw.ingestion_runs WHERE job_name LIKE 'nt-%' OR job_type LIKE 'nt_%'")
        c.commit()


def test_every_kind_the_notifier_drafts_is_a_kind_the_database_accepts(conn: psycopg.Connection) -> None:
    row = conn.execute("SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                       "WHERE conname = 'notifications_kind_check'").fetchone()
    assert row is not None
    accepted = set(re.findall(r"'([a-z_]+)'", row[0]))
    assert set(KINDS) <= accepted, f"kinds drafted but refused by the database: {set(KINDS) - accepted}"
    source = (service.__file__ or "")
    with open(source, encoding="utf-8") as fh:
        drafted = set(re.findall(r'Draft\(\s*"([a-z_]+)"', fh.read()))
    assert drafted and drafted <= set(KINDS), f"drafted without being listed in KINDS: {drafted - set(KINDS)}"
    with pytest.raises(ValueError, match="not in KINDS"):
        Draft("a_new_kind", "k", "t", "b")


def _run(conn: psycopg.Connection, job: str, status: str, at: datetime) -> None:
    conn.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, started_at, finished_at, status, last_error) VALUES ('nt-run', %s, %s, %s, %s, %s)",
                 (job, at, at + timedelta(minutes=1), status, None if status == "completed" else "boom"))


def _told(conn: psycopg.Connection, job: str, at: datetime) -> list[Draft]:
    return [d for d in service.collect(conn, at=at) if d.payload.get("job_type") == job]


def test_a_run_that_does_not_end_is_not_a_message_and_a_task_that_keeps_failing_is(conn: psycopg.Connection) -> None:
    """UX-536: a run the watchdog closed goes again at its hour, and the owner had nothing to do about it."""
    ledger = RunLedger(conn)
    for _ in range(3):
        ledger.close(ledger.open("nt_broken"), RunCounters(errors=["boom"]))
    hung = ledger.open("live_match_capture")
    conn.execute("UPDATE raw.ingestion_runs SET job_name = 'nt-hung' WHERE id = %s", (hung,))
    conn.commit()
    recover_runs(conn, at=datetime.now(UTC) + timedelta(minutes=11))
    report = run_notifier(conn, None, at=datetime.now(UTC) + timedelta(minutes=12))
    assert report.refused == 0
    kinds = {k for (k,) in conn.execute("SELECT kind FROM audit.notifications WHERE dedup_key = %s "
                                        "OR dedup_key LIKE 'job_failing:nt_broken:%%'",
                                        (f"run:{hung}:stale",)).fetchall()}
    assert kinds == {"job_failing"}


def test_three_restarts_within_the_hour_break_nothing(conn: psycopg.Connection) -> None:
    """Regression (26 Dec 2026, 9:34 p. m.): «Una tarea se corta cada vez: Correos y avisos a los lectores» - three deploys had cut three of its
    runs of five minutes, and nothing was wrong with it."""
    at = datetime.now(UTC)
    _run(conn, "nt_cut", "completed", at - timedelta(minutes=50))
    for minutes in (40, 25, 10):
        _run(conn, "nt_cut", "interrupted", at - timedelta(minutes=minutes))
    assert _told(conn, "nt_cut", at) == []
    _run(conn, "nt_cut_for_real", "completed", at - timedelta(hours=3))
    for minutes in range(5, 95, 5):  # cut every five minutes for an hour and a half: the last three are ten minutes apart
        _run(conn, "nt_cut_for_real", "interrupted", at - timedelta(minutes=minutes))
    [cut] = _told(conn, "nt_cut_for_real", at)
    assert cut.title.startswith("Una tarea se corta cada vez") and "las últimas 18 veces" in cut.body
    for minutes in (9, 6, 3):
        _run(conn, "nt_fails", "failed", at - timedelta(minutes=minutes))
    [fails] = _told(conn, "nt_fails", at)
    assert fails.title.startswith("Una tarea falla"), "a real failure does not wait for the hour"


def test_a_failing_task_is_told_once_a_day_and_once_more_when_it_works_again(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    at = datetime(2031, 3, 5, 15, 0, tzinfo=UTC)
    for minutes in (30, 20, 10):
        _run(conn, "nt_fails", "failed", at - timedelta(minutes=minutes))
    real, sent = service.collect, Seen()
    monkeypatch.setattr(service, "collect", lambda c, at, hands=None: [d for d in real(c, at=at) if d.payload.get("job_type") == "nt_fails"])
    conn.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    assert run_notifier(conn, sent, at=at).new == 1
    _run(conn, "nt_fails", "failed", at + timedelta(hours=2))
    assert run_notifier(conn, sent, at=at + timedelta(hours=2, minutes=5)).new == 0, "it was a message an hour for as long as it lasted"
    conn.execute("UPDATE audit.notifications SET created_at = %s WHERE dedup_key LIKE 'job_failing:nt_fails:%%'", (at,))  # the notice is of that day
    _run(conn, "nt_fails", "completed", at + timedelta(hours=3))
    assert run_notifier(conn, sent, at=at + timedelta(hours=3, minutes=5)).new == 1
    assert run_notifier(conn, sent, at=at + timedelta(hours=3, minutes=15)).new == 0, "once"
    assert [(title, how["quiet"]) for title, _, how in sent.messages] == [("🟠 Una tarea falla: nt fails", False)], "a problem is one message (UX-603)"
    [(number, title, body)] = sent.edits
    assert (number, title) == (1, "🟢 Ya funciona otra vez: nt fails") and "Falló durante 3 horas y 31 minutos, de 9:30" in body, "which turns green when it ends, and says how long"
    told = conn.execute("SELECT status, message_id, edited_at IS NOT NULL FROM audit.notifications WHERE dedup_key LIKE 'job_failing:nt_fails:%%' ORDER BY id").fetchall()
    assert told == [("sent", 1, True), ("sent", 1, False)], "both rows are of the same message"


def test_a_problem_that_ended_before_it_could_be_told_is_not_told(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    conn.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload, attempts) VALUES ('job_failing', 'nt:late', 'Falla', 'b', %s, 1)", (json.dumps({"job_type": "nt_x"}),))
    conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES ('job_failing', 'nt:late:again', 'Ya', 'b', %s)", (json.dumps({"again": True, "of": "nt:late"}),))
    seen = Seen()
    run_notifier(conn, seen)
    assert seen.messages == [] and seen.edits == [], "Telegram did not answer while it lasted"
    assert conn.execute("SELECT DISTINCT status, last_error FROM audit.notifications WHERE dedup_key LIKE 'nt:late%%'").fetchall() == [("skipped", service.OVER_ALREADY)]


def test_what_cannot_be_written_over_is_a_message_of_its_own(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """One told before the bot kept its number, or that he has deleted."""
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    conn.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    for n, number in ((1, None), (2, 7)):
        conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload, status, sent_at, channel, message_id) VALUES ('job_failing', %s, 'Falla', 'b', '{}', 'sent', now(), 'x', %s)",
                     (f"nt:old{n}", number))
        conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES ('job_failing', %s, 'Ya', 'b', %s)", (f"nt:old{n}:again", json.dumps({"again": True, "of": f"nt:old{n}"})))

    class Gone(Seen):
        def edit(self, message: int, title: str, body: str, **how: Any) -> None:
            raise service.ChannelError("telegram answered HTTP 400")

    seen = Gone()
    assert run_notifier(conn, seen).sent == 2
    assert [(title, how["quiet"]) for title, _, how in seen.messages] == [("🟢 Ya", True)] * 2


def test_a_message_waits_for_its_hour(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    conn.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    seven = datetime.now(UTC).replace(microsecond=0)
    conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES ('release', 'nt:hour', 't', 'b', %s)", (json.dumps({"not_before": seven.isoformat()}),))
    assert run_notifier(conn, Seen(), at=seven - timedelta(minutes=5)).sent == 0
    assert run_notifier(conn, Seen(), at=seven + timedelta(seconds=30)).sent == 1


def test_a_message_the_database_refuses_does_not_take_the_others_with_it(conn: psycopg.Connection,
                                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    refused = Draft("worker_down", "nt:refused", None, "no title")  # type: ignore[arg-type]
    kept = Draft("worker_down", "nt:kept", "Worker silent", "kept")
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [refused, kept])
    report = run_notifier(conn, None)
    assert (report.drafted, report.refused, report.new) == (2, 1, 1)
    rows = conn.execute("SELECT dedup_key FROM audit.notifications WHERE dedup_key LIKE 'nt:%'").fetchall()
    assert rows == [("nt:kept",)]


def test_only_the_picks_not_announced_yet_are_drafted(db: psycopg.Connection, seed: Seed) -> None:
    """Regression (13 Oct 2026): every run re-drafted every shadow pick of the week - 137,974 drafts every ten
    minutes, one savepoint each - which held the notifier's transaction open 7-9 minutes of every 10."""
    from tests.integration.test_intel import IntelWorld

    w = IntelWorld(db, seed)
    at = datetime.now(UTC)
    fid = w.fixture(at + timedelta(hours=5))
    told = w.pick(fid, "OU", "Over", "2.5", p_model=0.6, p_market=0.55, odds=1.9, created=at - timedelta(hours=1))
    new = w.pick(fid, "BTTS", "Yes", "0", p_model=0.6, p_market=0.55, odds=1.9, created=at - timedelta(minutes=30))
    db.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) "
               "VALUES ('shadow_pick', %s, 't', 'b', '{}')", (f"pick:{told}:created",))
    keys = {d.dedup_key for d in service.collect(db, at=at)}
    assert f"pick:{new}:created" in keys and f"pick:{told}:created" not in keys
    # once it settles, the announced pick comes back for its result - and only until that is recorded too
    w.settle(told, True, at)
    db.execute("UPDATE picks.picks SET status = 'settled', status_changed_at = clock_timestamp() WHERE id = %s",
               (told,))
    keys = {d.dedup_key for d in service.collect(db, at=at)}
    assert f"pick:{told}:settled" in keys
    db.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) "
               "VALUES ('pick_settled', %s, 't', 'b', '{}')", (f"pick:{told}:settled",))
    keys = {d.dedup_key for d in service.collect(db, at=at)}
    assert not {f"pick:{told}:created", f"pick:{told}:settled"} & keys


def _queued(db: psycopg.Connection, kind: str, key: str, title: str) -> int:
    row = db.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) "
                     "VALUES (%s, %s, %s, 'b', '{}') RETURNING id", (kind, key, title)).fetchone()
    assert row is not None
    return int(row[0])


def _order(db: psycopg.Connection) -> list[int]:
    """What would leave, in its order."""
    tried: list[int] = []
    while (row := db.execute(service.NEXT_SQL, {"tried": tried, "picks": service.picks_notices_on(), "at": datetime.now(UTC)}).fetchone()) is not None:
        tried.append(int(row[0]))
    return tried


def test_the_operational_messages_go_out_before_the_shadow_picks(db: psycopg.Connection) -> None:
    """Regression (13 Oct 2026): 132,082 shadow-pick messages were queued; a budget alert behind them would have
    waited weeks for its turn (20 a run, every 10 minutes)."""
    picks = [_queued(db, "shadow_pick", f"nt:queue:{i}", "t") for i in range(25)]
    budget = _queued(db, "ai_budget", "nt:queue:budget", "Presupuesto de IA: 50 % del mes")
    order = _order(db)
    assert order.index(budget) < min(order.index(p) for p in picks), "the alert first, though it was queued last"


def test_with_the_picks_notices_off_no_pick_is_drafted_and_the_rest_still_is(
        db: psycopg.Connection, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """Closing plan 4.4 (P14): the owner's chat can be left without the notices of shadow picks and their settlement
    while the operational messages stay. The switch changes whom the notifier tells and nothing else: the picks are
    not read for it and nothing recorded changes."""
    from tests.integration.test_intel import IntelWorld

    w = IntelWorld(db, seed)
    at = datetime.now(UTC)
    fid = w.fixture(at + timedelta(hours=5))
    pick = w.pick(fid, "OU", "Over", "2.5", p_model=0.6, p_market=0.55, odds=1.9, created=at - timedelta(minutes=30))
    before = db.execute("SELECT status, p_calibrated FROM picks.picks WHERE id = %s", (pick,)).fetchone()
    monkeypatch.delenv(service.PICKS_ENV, raising=False)
    assert f"pick:{pick}:created" in {d.dedup_key for d in service.collect(db, at=at)}
    monkeypatch.setenv(service.PICKS_ENV, "off")
    kinds = {d.kind for d in service.collect(db, at=at)}
    assert not kinds & {"shadow_pick", "pick_settled"}
    assert db.execute("SELECT status, p_calibrated FROM picks.picks WHERE id = %s", (pick,)).fetchone() == before


def test_with_the_picks_notices_off_what_is_queued_about_picks_waits_untouched(
        conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """Uses ``conn`` (it commits, and removes what it left): a queued pick message left behind would be sent by the
    notifier of the pick pipeline's test."""
    db = conn
    monkeypatch.setenv(service.PICKS_ENV, "off")
    old = _queued(db, "shadow_pick", "nt:off:pick", "t")
    budget = _queued(db, "ai_budget", "nt:off:budget", "Presupuesto de IA: 50 % del mes")
    seen = Seen()
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    run_notifier(db, seen)
    titles = [title for title, _, _ in seen.messages]
    assert "🟠 Presupuesto de IA: 50 % del mes" in titles and "t" not in titles
    rows: dict[int, str] = dict(
        db.execute("SELECT id, status FROM audit.notifications WHERE id IN (%s, %s)", (old, budget)).fetchall())
    assert rows == {old: "queued", budget: "sent"}


def test_the_picks_switch_reads_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(service.PICKS_ENV, raising=False)
    assert service.picks_notices_on()
    for off in ("off", "OFF", "0", "false", "no"):
        monkeypatch.setenv(service.PICKS_ENV, off)
        assert not service.picks_notices_on()
    monkeypatch.setenv(service.PICKS_ENV, "on")
    assert service.picks_notices_on()


class Flaky:
    """A channel that answers as told, message by message; what is not told goes through."""
    name = "flaky"

    def __init__(self, *answers: service.ChannelError | None) -> None:
        self.answers = list(answers)
        self.tried: list[str] = []

    def edit(self, message: int, title: str, body: str, **how: Any) -> None:
        raise AssertionError("nothing here is written over")

    def send(self, title: str, body: str, **how: Any) -> int | None:
        self.tried.append(title)
        answer = self.answers.pop(0) if self.answers else None
        if answer is not None:
            raise answer
        return None


SILENT = service.ChannelError("telegram unreachable (ConnectError)", again=True)
REFUSED = service.ChannelError("telegram answered HTTP 400")


def _state(db: psycopg.Connection, nid: int) -> tuple[str, int, str | None]:
    row = db.execute("SELECT status, attempts, last_error FROM audit.notifications WHERE id = %s", (nid,)).fetchone()
    assert row is not None
    return str(row[0]), int(row[1]), row[2]


def test_a_message_the_channel_did_not_answer_goes_out_on_the_next_run(conn: psycopg.Connection,
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression (23 Dec 2026, 12:01 UTC): Telegram did not answer for an instant, the owner's morning count was marked
    'failed' at the first try, and no later run read it again."""
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    count = _queued(conn, "lifecycle_daily", "nt:again:1", "Clientes de ayer")
    ticket = _queued(conn, "ticket_new", "nt:again:2", "Un mensaje nuevo")
    channel = Flaky(SILENT)
    silent = run_notifier(conn, channel)
    assert (silent.sent, silent.waiting, silent.failed) == (0, 1, 0)
    assert channel.tried == ["☀️ Clientes de ayer"], "the rest wait for the next run, not 15 seconds each"
    assert _state(conn, count) == ("queued", 1, "telegram unreachable (ConnectError)")
    assert _state(conn, ticket) == ("queued", 0, None)
    back = run_notifier(conn, channel)
    assert (back.sent, back.waiting, back.failed) == (2, 0, 0)
    assert _state(conn, count) == ("sent", 2, None) and _state(conn, ticket) == ("sent", 1, None)
    assert run_notifier(conn, channel).sent == 0, "once"


def test_a_day_without_an_answer_is_a_failure_and_a_refusal_is_one_at_once(conn: psycopg.Connection,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    refused = _queued(conn, "ticket_new", "nt:day:1", "refused")
    waits = _queued(conn, "ai_budget", "nt:day:2", "waits")
    first = run_notifier(conn, Flaky(REFUSED, SILENT))
    assert (first.waiting, first.failed) == (1, 1), "a refusal does not stop the others"
    assert _state(conn, refused) == ("failed", 1, "telegram answered HTTP 400")
    almost = run_notifier(conn, Flaky(SILENT), at=datetime.now(UTC) + service.KEEP_TRYING - timedelta(minutes=5))
    assert (almost.waiting, almost.failed) == (1, 0)
    late = run_notifier(conn, Flaky(SILENT), at=datetime.now(UTC) + service.KEEP_TRYING + timedelta(minutes=5))
    assert (late.waiting, late.failed) == (0, 1)
    assert _state(conn, waits) == ("failed", 3, "telegram unreachable (ConnectError)")


def test_a_message_that_never_goes_through_does_not_hold_back_the_new_ones(conn: psycopg.Connection,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    stuck = _queued(conn, "ticket_new", "nt:stuck:1", "stuck")
    pick = _queued(conn, "shadow_pick", "nt:stuck:pick", "pick")
    run_notifier(conn, Flaky(SILENT))
    alert = _queued(conn, "ai_budget", "nt:stuck:2", "alert")
    for picks in ("off", "on"):
        monkeypatch.setenv(service.PICKS_ENV, picks)
        mine = [i for i in _order(conn) if i in (stuck, pick, alert)]
        assert mine == ([alert, stuck, pick] if picks == "on" else [alert, stuck]), "and an alert still goes before a pick"


def test_the_morning_is_finished_as_it_is_sent_and_the_record_keeps_what_left(conn: psycopg.Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-536: the messenger wrote the readers' half; the notifier adds PrediGol's, and the console shows the message the owner read."""
    monkeypatch.setattr(service, "collect", lambda conn, at, hands=None: [])
    monkeypatch.setattr(competition_watch, "watch_items", lambda conn, *, at: None)  # the regulations to read have a test of their own
    conn.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    parts = {"needs": ["1 pago por confirmar"], "yesterday": ["Entraron 34 lectores"], "today": ["Termina la membresía de 2 lectores"]}
    buttons = [[["Confirmar el pago", "/admin/payments", service.DO]]]
    conn.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body, payload) VALUES ('lifecycle_daily', 'nt:morning', 'Buenos días, Simón', 'half', %s)",
                 (json.dumps({"day": "2031-03-05", "parts": parts, "buttons": buttons}),))
    seen = Seen()
    assert run_notifier(conn, seen, at=datetime(2031, 3, 5, 12, 5, tzinfo=UTC), hands=HANDS).sent == 1
    [(title, body, how)] = seen.messages
    assert title == "☀️ Buenos días, Simón" and how == {"buttons": buttons, "bold": ("Te necesita", "Ayer", "Hoy", "PrediGol"), "quiet": False}
    assert body.startswith("Te necesita\n• 1 pago por confirmar\n\nAyer\n• No hubo picks\n• Entraron 34 lectores\n\nHoy\n• Termina la membresía de 2 lectores\n\nPrediGol\n• Todo funciona.")
    kept = conn.execute("SELECT body, status, payload->'parts' FROM audit.notifications WHERE dedup_key = 'nt:morning'").fetchone()
    assert kept == (body, "sent", parts)
