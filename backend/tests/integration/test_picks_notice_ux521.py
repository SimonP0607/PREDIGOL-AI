"""«Hoy hay picks» (UX-521) against the migrated database: once a day and only on a day with picks, to every reader who did not leave it (UX-535).

* ``picks.daily_shown`` shows of each day exactly what a reader is shown (``fbi.picks.user_status``, the one table), and nothing of a
  pick but its day, its place and its match.
* It is told once a day to whoever has a device or «Avisos»: how many picks there are still to start where the reader is and which match
  is the first. Not to who left it, nor in «solo fútbol» or a pause, nor to an account that cannot open Picks.
* The quiet hours: told in the morning with what is still to start then.

The job runs with the messenger's own user under xdist (SEG-020), as the loop does.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.api.services.records import item_state
from fbi.customer import membership, wellbeing
from fbi.customer import push as rules
from fbi.messaging import push, push_jobs
from fbi.picks import user_status
from tests.integration import as_the_messenger
from tests.integration.conftest import XDIST_WORKER, Seed
from tests.integration.helpers import scalar
from tests.integration.test_pick_states import PICK_COLS

pytestmark = pytest.mark.integration

AT = datetime(2026, 11, 7, 15, 0, tzinfo=UTC)
"""Saturday, 10:00 in Bogotá."""
DAY = date(2026, 11, 7)
TEAMS = ("Genk", "Westerlo", "Junior", "Santa Fe", "Nacional", "Millonarios")
tell: Callable[..., int] = as_the_messenger.as_the_messenger(push_jobs.picks_today) if XDIST_WORKER else push_jobs.picks_today


class World:
    """The day's picks and the readers of one test, in its transaction."""

    def __init__(self, conn: psycopg.Connection[Any], seed: Seed) -> None:
        self.conn, self.seed, self.n = conn, seed, 0
        self.teams = [int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id",
                                              (7_721_000 + i, name)))) for i, name in enumerate(TEAMS)]

    def pick(self, kickoff: datetime, *, ai: dict[str, Any] | None = None, day: date = DAY, source: str = "qualified",
             group: str = "scheduled") -> int:
        """One pick of a day's set, on a match of its own: the match."""
        self.n += 1
        one = self.conn.execute
        home, away = self.teams[(2 * self.n - 2) % 6], self.teams[(2 * self.n - 1) % 6]
        fid = int(scalar(one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                             "status_group) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                             (7_721_100 + self.n, self.seed.season_id, home, away, kickoff, group))))
        cutoff = min(AT, kickoff) - timedelta(hours=8)
        prediction = scalar(one(
            "INSERT INTO models.predictions (fixture_id, model_version_id, market_key, selection, p_raw, p_calibrated, p_lo, p_hi, "
            "feature_set_hash, data_cutoff_ts) VALUES (%s, %s, '1X2', 'Home', 0.5, 0.5, 0.45, 0.55, 'ux521', %s) RETURNING id",
            (fid, self.seed.model_version_id, cutoff)))
        candidate = scalar(one(
            "INSERT INTO picks.pick_candidates (run_id, fixture_id, prediction_id, market_key, selection, bookmaker_id, market_odds, "
            "p_calibrated, p_market_fair, edge, price_edge, ev, ev_adjusted, decision) VALUES (%s, %s, %s, '1X2', 'Home', %s, 2.30, 0.50, "
            "0.43, 0.07, 0.08, 0.15, 0.10, 'selected') RETURNING id", (self.seed.run_id, fid, prediction, self.seed.bookmaker_id)))
        pick = scalar(one(
            f"INSERT INTO picks.picks ({PICK_COLS}) VALUES (%s, %s, '1X2', 'Home', %s, 'ux521', %s, 'shadow-rule-v2', 'ux521', %s, 2.30, %s, "
            "0.50, 0.50, 0.45, 0.55, 0.43, 2.0, 0.07, 0.08, 0.15, 0.10, 0.11, 1, '{}') RETURNING id",
            (candidate, fid, self.seed.model_version_id, cutoff, self.seed.bookmaker_id, cutoff)))
        found = one("SELECT id FROM picks.daily_sets WHERE day = %s AND source = %s", (day, source)).fetchone()
        set_id = found[0] if found else scalar(one(
            "INSERT INTO picks.daily_sets (day, timezone, source, rule_version, status, created_at, updated_at) VALUES (%s, 'America/Bogota', "
            "%s, 'daily-set-v5', 'BUILDING', %s, %s) RETURNING id", (day, source, cutoff, cutoff)))
        rank = int(scalar(one("SELECT count(*) + 1 FROM picks.daily_set_items WHERE set_id = %s", (set_id,))))
        one("INSERT INTO picks.daily_set_items (set_id, rank, pick_id, fixture_id, market_key, selection, line, stage, selected_at, odds, "
            "bookmaker_id, price_at, p_model, p_low, p_push, p_market, ev, model_version_id, inputs) VALUES (%s, %s, %s, %s, '1X2', 'Home', 0, "
            "'T-6h', %s, 2.30, %s, %s, 0.50, 0.45, 0, 0.43, 0.10, %s, %s)",
            (set_id, rank, pick, fid, cutoff, self.seed.bookmaker_id, cutoff, self.seed.model_version_id,
             Jsonb({} if ai is None else {"ai": ai})))
        return fid

    def reader(self, name: str, *, left: bool = False, device: bool = True, zone: str = "America/Bogota", language: str = "es") -> int:
        user = int(scalar(self.conn.execute(
            "INSERT INTO auth.users (email, display_name, password_hash, role, language, timezone) VALUES (%s, %s, "
            "'$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM', 'USER', %s, %s) RETURNING id",
            (f"{name}.ux521@example.org", name, language, zone))))
        if left:
            self.conn.execute("INSERT INTO customer.preferences (user_id, notice_level, push_off) VALUES (%s, 'mine', '{picks}') ON CONFLICT (user_id) DO UPDATE "
                              "SET notice_level = 'mine', push_off = EXCLUDED.push_off", (user,))
        if device:
            self.conn.execute("INSERT INTO customer.push_subscriptions (user_id, endpoint, p256dh, auth, family, system) VALUES (%s, %s, %s, "
                              "%s, 'chrome', 'android')", (user, f"https://fcm.googleapis.com/fcm/send/{name}", "B" + "A" * 86, "A" * 22))
        return user

    def told(self, user: int) -> list[tuple[Any, ...]]:
        return self.conn.execute("SELECT dedup_key, title, body, url, not_before, expires_at FROM customer.push_notices "
                                 "WHERE user_id = %s AND category = 'picks' ORDER BY id", (user,)).fetchall()


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv(push.KEY_ENV, push.new_private_key())
    for name in (rules.SWITCH, rules.INBOX_SWITCH):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(membership, "enforced", lambda: False)
    return World(db, seed)


def test_the_view_shows_what_a_reader_is_shown_and_nothing_of_the_pick(world: World) -> None:
    said: list[dict[str, Any] | None] = [None, {}, *({"decision": d, "enforced": e} for d, e in itertools.product(
        (None, *user_status.DECISIONS), (True, False)))]
    days = [DAY + timedelta(days=i // 5) for i in range(len(said))]  # a day's set has five places
    ids = {world.pick(AT + timedelta(hours=2 + i), ai=ai, day=day): ai for i, (ai, day) in enumerate(zip(said, days, strict=True))}
    evaluation = world.pick(AT + timedelta(hours=3), source="evaluation")
    cur = world.conn.execute("SELECT * FROM picks.daily_shown WHERE day = ANY(%s)", (days,))
    assert [c.name for c in cur.description or ()] == ["day", "rank", "fixture_id"], "never the selection, a price nor a probability"
    seen = {int(r[2]) for r in cur.fetchall()}
    ours = {f for f, ai in ids.items() if user_status.for_readers(item_state({"inputs": {} if ai is None else {"ai": ai}}, "qualified").status)}
    assert seen == ours and 0 < len(ours) < len(ids) and evaluation not in seen


def test_the_day_is_told_once_to_whoever_did_not_leave_it(world: World) -> None:
    me, quiet = world.reader("lectora"), world.reader("lo-quito", left=True)
    assert tell(world.conn, at=AT) == 0, "a day without picks says nothing"
    world.pick(AT + timedelta(hours=9))
    first = AT + timedelta(hours=4, minutes=30)
    world.pick(first)
    world.pick(AT + timedelta(hours=1), ai={"decision": "REJECT", "enforced": False})  # the review rejects it: not shown, not counted
    world.pick(AT - timedelta(minutes=5), group="live")  # already playing
    world.pick(AT + timedelta(hours=2), day=DAY + timedelta(days=1))  # of another day's set
    assert tell(world.conn, at=AT) == 1
    assert world.told(me) == [("picks:2026-11-07", "Hoy hay 2 picks", "El primero: Junior\u2013Santa Fe, a las 14:30.", "/picks", AT, first)]
    assert world.told(quiet) == [], "they left it"
    world.pick(AT + timedelta(hours=6))
    assert tell(world.conn, at=AT + timedelta(hours=1)) == 0, "once a day: a pick that comes later is not told again"


def test_one_pick_and_a_reader_in_english_on_another_clock(world: World) -> None:
    madrid = world.reader("reader", zone="Europe/Madrid", language="en")
    world.conn.execute("INSERT INTO customer.preferences (user_id, time_format) VALUES (%s, '12h') ON CONFLICT (user_id) DO UPDATE SET "
                       "time_format = EXCLUDED.time_format", (madrid,))
    world.pick(AT + timedelta(hours=2))  # 18:00 in Madrid
    assert tell(world.conn, at=AT) == 1
    assert [r[1:3] for r in world.told(madrid)] == [("1 pick today", "Genk\u2013Westerlo, at 6:00\u00a0pm.")]


def test_the_quiet_hours_wait_for_the_morning_and_count_what_is_still_to_start(world: World) -> None:
    me = world.reader("lectora")
    dawn = datetime(2026, 11, 7, 6, 0, tzinfo=UTC)  # 01:00 in Bogotá
    morning = datetime(2026, 11, 7, 12, 0, tzinfo=UTC)  # 07:00
    world.pick(morning - timedelta(hours=1))
    assert tell(world.conn, at=dawn) == 0, "the only one starts while the reader sleeps: nothing to tell in the morning"
    noon = world.conn.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (world.pick(morning + timedelta(hours=4)),)).fetchone()
    assert tell(world.conn, at=dawn) == 1
    (key, title, _, _, not_before, expires), = world.told(me)
    assert (key, title, not_before, expires) == ("picks:2026-11-07", "Hoy hay un pick", morning, noon[0] if noon else None)


def test_who_sees_no_picks_is_not_told_of_them(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    football, pause, limited, bell = (world.reader(n) for n in ("solo-futbol", "pausa", "vencida", "sin-aparato"))
    world.conn.execute("DELETE FROM customer.push_subscriptions WHERE user_id = %s", (bell,))
    world.conn.execute("INSERT INTO customer.wellbeing (user_id, football_only) VALUES (%s, true)", (football,))
    world.conn.execute("INSERT INTO customer.wellbeing (user_id, paused_until) VALUES (%s, %s)", (pause, AT + timedelta(days=3)))
    monkeypatch.setattr(wellbeing, "enabled", lambda: True)
    world.pick(AT + timedelta(hours=5))
    real = membership.of_many

    def of_many(conn: Any, users: Any, at: Any = None) -> dict[int, membership.Membership]:
        out = real(conn, users, at)
        return {u: (membership.compute([], [], AT, enforce=True) if u == limited else m) for u, m in out.items()}

    monkeypatch.setattr(membership, "of_many", of_many)
    assert membership.compute([], [], AT, enforce=True).limited, "an account without a period, while the membership is asked for"
    assert tell(world.conn, at=AT) == 0
    assert [world.told(u) for u in (football, pause, limited, bell)] == [[], [], [], []]
    monkeypatch.setenv(rules.INBOX_SWITCH, "1")
    assert tell(world.conn, at=AT) == 1, "«Avisos» is on: kept for who has no device"
    assert len(world.told(bell)) == 1
