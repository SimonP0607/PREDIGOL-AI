"""Follow tracked matches while they are played: state, events, statistics, line-ups.

One /fixtures?ids= request covers up to 20 fixtures and carries everything the
Match Center shows - status, minute, score, events, team statistics, line-ups
and player statistics - so following every tracked match in play costs
ceil(n / 20) requests a minute: about 3,000 a day on a full Saturday, against a
75,000 plan.

Which matches: tracked fixtures that kicked off in the last three hours (or
start within two minutes) and are not known to be over, plus anything the odds
feed reported in play in the last few minutes. Kick-off alone is not enough -
the fixture row says 'NS' until something moves it, which is exactly what this
does.

Everything written goes through the writers that already exist and are
monotonic on the fetch instant: the fixture status and final score through
``apply_fixtures_payload``, the detail through ``apply_fixture_details``. A
live tick can therefore never overwrite a later full-time payload, and the
full-time payload replaces the last live one. What the existing tables could
not hold - the score and minute DURING play - goes to core.fixture_live_states,
one row per change.

A reading of a match as finished that cannot be true - sooner after kick-off than a match lasts
(``fbi.core.match_state.final_is_plausible``) - is declined by the sink and by this follow alike: no result, no
state row, no detail. The match stays what it was, the next pass asks again, and the run's notes count the
declined readings.

A reading the table cannot hold (``LiveMatchState.impossible``: a negative minute, a minute past 200, a negative score)
is declined the same way, match by match: nothing of that match's reading is stored - no fixture row, result, detail or
state - and one match's bad reading never costs the others of its batch. On 25 Oct 2026, at 01:00 UTC, when the clocks
changed, the provider sent minutes 59 short - -2 in a second half, -38, -37 and -44 in first halves, one match per
minute - the table's CHECK refused the row, the batch's transaction rolled back (fixtures, details, states and the
payload's own index row, for all 19 matches followed) and the pass ended 'partial' four minutes running. Now the match
with the bad reading stays what it was until the next pass, the other 18 are stored as usual, and the run's notes
count the declined readings. A data fault this check does not foresee (any other integrity or data error of the
database) costs its batch of at most 20 matches, not the pass: the error is recorded on the run, the payload stays
indexed, and the next batch goes on.

With ``FBI_LIVE_SCORE`` (BE-153, off by default) the job wakes every 20 seconds and ``fbi.ingestion.live_score`` says which matches to
read between two whole passes; whatever is read goes through ``capture_live_matches``, so nothing of the above changes.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import psycopg
import psycopg.errors
from psycopg.rows import tuple_row

from fbi.catalog.neutral_store import undecided
from fbi.core import match_state
from fbi.core.clock import now
from fbi.core.errors import ProviderError
from fbi.core.logging import get_logger
from fbi.ingestion.apply import _classify_venues, apply_fixtures_payload
from fbi.ingestion.details import apply_fixture_details
from fbi.ingestion.fixtures import tracked_season_ids
from fbi.ingestion.ledger import RunCounters, RunLedger
from fbi.providers.api_football.normalize import canonical_status
from fbi.providers.api_football.provider import MAX_IDS
from fbi.providers.base import RawResponse

log = get_logger(__name__)

FOLLOW_AFTER_KICKOFF = timedelta(hours=3)
FOLLOW_BEFORE_KICKOFF = timedelta(minutes=2)
ODDS_FEED_RECENT = timedelta(minutes=5)

NOT_OVER = "(f.status_group IN ('scheduled', 'live') OR f.status_short = 'SUSP')"
"""Not known to be over. A suspended match is stored in the 'postponed' group (fbi.core.match_state) but has
kicked off and may resume within minutes, so it is followed like one in play."""

FOLLOW_SQL = """
SELECT f.id, f.provider_fixture_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked
   AND f.kickoff_at BETWEEN %(at)s - %(after)s AND %(at)s + %(before)s
   AND """ + NOT_OVER + """
UNION
SELECT f.id, f.provider_fixture_id
  FROM market.live_fixture_current s
  JOIN core.fixtures f ON f.id = s.fixture_id
 WHERE s.captured_at > %(at)s - %(recent)s
   AND NOT COALESCE(s.is_finished, false)
   AND """ + NOT_OVER + """
ORDER BY 2
"""

ENDED_SQL = """
SELECT id FROM core.fixtures WHERE provider_fixture_id = ANY(%(ids)s) AND upper(status_short) = ANY(%(ended)s)
"""


MINUTE_MAX = 200
"""The largest minute core.fixture_live_states holds (CHECK live_state_minute_is_possible, migration 0041)."""
SMALLINT_MAX = 32767
"""Minute, added time and both scores are smallint columns."""


@dataclass(frozen=True, slots=True)
class LiveMatchState:
    provider_fixture_id: int
    status_short: str
    elapsed: int | None
    extra: int | None
    goals_home: int | None
    goals_away: int | None

    def key(self) -> tuple[Any, ...]:
        return (self.status_short, self.elapsed, self.extra, self.goals_home, self.goals_away)

    @property
    def goals(self) -> int:
        """The goals of the match, both sides together; a score not given yet is none."""
        return (self.goals_home or 0) + (self.goals_away or 0)

    def impossible(self) -> str | None:
        """Why the table cannot hold this reading, or None. The same limits as the table's own (the minute from 0 to
        ``MINUTE_MAX``, no negative score, nothing past smallint), and a negative added time besides - which the table
        would take but no match has. Declined, a reading like this never reaches the INSERT: refused there it would
        roll back the whole batch (module docstring, 25 Oct 2026)."""
        for name, value, high in (("elapsed", self.elapsed, MINUTE_MAX), ("extra", self.extra, SMALLINT_MAX),
                                  ("goals_home", self.goals_home, SMALLINT_MAX),
                                  ("goals_away", self.goals_away, SMALLINT_MAX)):
            if value is not None and not 0 <= value <= high:
                return f"{name} {value}"
        return None


def _int(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().lstrip("-").isdigit():
        return int(v)
    return None


def iter_live_states(body: dict[str, Any]) -> Iterator[LiveMatchState]:
    """One state per fixture in a /fixtures response. A fixture without an id or a
    status is skipped: a state is never guessed."""
    for entry in body.get("response") or []:
        if not isinstance(entry, dict):
            continue
        fx: dict[str, Any] = entry["fixture"] if isinstance(entry.get("fixture"), dict) else {}
        status: dict[str, Any] = fx["status"] if isinstance(fx.get("status"), dict) else {}
        fid, short = _int(fx.get("id")), status.get("short")
        if fid is None or not isinstance(short, str) or not short:
            continue
        goals: dict[str, Any] = entry["goals"] if isinstance(entry.get("goals"), dict) else {}
        yield LiveMatchState(fid, canonical_status(short), _int(status.get("elapsed")), _int(status.get("extra")),
                             _int(goals.get("home")), _int(goals.get("away")))


def fixtures_to_follow(conn: psycopg.Connection, *, at: datetime) -> list[tuple[int, int]]:
    """(fixture_id, provider_fixture_id) for every tracked match that may be in play."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(FOLLOW_SQL, {"at": at, "after": FOLLOW_AFTER_KICKOFF,
                                 "before": FOLLOW_BEFORE_KICKOFF, "recent": ODDS_FEED_RECENT})
        return [(int(a), int(b)) for a, b in cur.fetchall()]


def write_states(conn: psycopg.Connection, states: Sequence[LiveMatchState], *,
                 observed_at: datetime, payload_hash: str) -> int:
    """Append a row for each fixture whose state differs from its last one. Returns rows written. A state the table
    cannot hold (``LiveMatchState.impossible``) is skipped, whoever calls: the match keeps its last state."""
    if not states:
        return 0
    written = 0
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT provider_fixture_id, id FROM core.fixtures WHERE provider_fixture_id = ANY(%s)",
                    ([s.provider_fixture_id for s in states],))
        ids = {int(a): int(b) for a, b in cur.fetchall()}
        for s in states:
            fixture_id = ids.get(s.provider_fixture_id)
            if fixture_id is None or s.impossible() is not None:
                continue
            cur.execute(
                "SELECT status_short, elapsed, extra, goals_home, goals_away, observed_at "
                "FROM core.fixture_live_states WHERE fixture_id = %s ORDER BY observed_at DESC LIMIT 1",
                (fixture_id,),
            )
            last = cur.fetchone()
            if last is not None and (tuple(last[:5]) == s.key() or last[5] >= observed_at):
                continue  # unchanged, or a newer state is already held
            cur.execute(
                "INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, extra, "
                "goals_home, goals_away, payload_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) "
                "ON CONFLICT (fixture_id, observed_at) DO NOTHING",
                (fixture_id, observed_at, s.status_short, s.elapsed, s.extra, s.goals_home, s.goals_away,
                 payload_hash),
            )
            written += max(cur.rowcount, 0)
    return written


@dataclass
class LiveMatchReport:
    followed: int = 0
    requests: int = 0
    states_written: int = 0
    fixtures_updated: int = 0
    results_written: int = 0
    detail_fixtures: int = 0
    errors: list[str] = field(default_factory=list)
    run_id: int | None = None
    ended: list[int] = field(default_factory=list)
    """Fixtures (our ids) that this pass found ended - finished, cancelled, postponed, suspended, abandoned or
    awarded: what the fast settlement settles at once (fbi.picks.fast_settlement)."""
    premature_finals: int = 0
    """Readings of a match as finished, made sooner after kick-off than a match can last: declined, so nothing of them
    is stored (``fbi.core.match_state.final_is_plausible``). The follow keeps asking for the match."""
    impossible_states: int = 0
    """Readings whose minute or score the table cannot hold (a negative minute at the change of the clocks, 25 Oct
    2026): declined like a premature final - nothing of them is stored, the match stays what it was, the rest of its
    batch is stored as usual (``LiveMatchState.impossible``) and the next pass asks again."""
    batches_failed: int = 0
    """Batches the database refused for a reason the check above does not foresee (an integrity or data error): rolled
    back to their savepoint, recorded in ``errors``, and the pass went on with the next batch."""
    behind: list[int] = field(default_factory=list)
    """Matches (the provider's ids) whose reading had fewer goals than they were known to have at that same moment (``at_least``): it is
    from before, so nothing of it is stored and the match stays what it was (BE-153)."""


STALE_SQL = """
SELECT f.id, f.provider_fixture_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked
   AND """ + NOT_OVER + """
   AND f.kickoff_at BETWEEN %(at)s - %(oldest)s AND %(at)s - %(after)s
   AND (f.source_fetched_at IS NULL OR f.source_fetched_at <= %(at)s - CASE
          WHEN f.kickoff_at > %(at)s - %(fresh)s THEN %(every_fresh)s
          WHEN f.kickoff_at > %(at)s - %(recent)s THEN %(every_recent)s
          ELSE %(every_old)s END)
 ORDER BY f.source_fetched_at ASC NULLS FIRST, f.kickoff_at DESC
"""
STALE_AFTER = timedelta(hours=3)
STALE_OLDEST = timedelta(days=30)
REPAIR_BACKOFF = (
    (timedelta(hours=12), timedelta(minutes=25)),
    (timedelta(days=3), timedelta(hours=2)),
)
"""How often a match that should be over is asked about again, by age: every run (30 min) in its first 12 hours,
every 2 hours until it is 3 days old, then every 6 hours (REPAIR_BACKOFF_OLD) until it leaves the 30-day window."""
REPAIR_BACKOFF_OLD = timedelta(hours=6)


def stale_to_repair(conn: psycopg.Connection, *, at: datetime) -> list[tuple[int, int]]:
    """Tracked fixtures that kicked off over three hours ago and still say they have not finished: what the date
    sweep missed, or what the provider has not closed yet (Rayo Vallecano - Athletic, 10 Oct 2026: "INT" for a
    day). The one read longest ago first, so a request cap cannot starve an old match behind the newest ones; a
    match read recently waits its turn (REPAIR_BACKOFF)."""
    (fresh, every_fresh), (recent, every_recent) = REPAIR_BACKOFF
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(STALE_SQL, {"at": at, "after": STALE_AFTER, "oldest": STALE_OLDEST, "fresh": fresh,
                                "every_fresh": every_fresh, "recent": recent, "every_recent": every_recent,
                                "every_old": REPAIR_BACKOFF_OLD})
        return [(int(a), int(b)) for a, b in cur.fetchall()]


async def repair_stale_results(conn: psycopg.Connection, provider: Any, *, at: datetime | None = None,
                               max_requests: int = 5) -> LiveMatchReport:
    """Fetch the fixtures the results sync left behind by id - status, score and
    detail in one request per 20 - instead of widening the date sweep."""
    moment = at or now()
    return await _follow(conn, provider, stale_to_repair(conn, at=moment), job_type="results_repair",
                         moment=moment, max_requests=max_requests)


POST_MATCH_SQL = """
SELECT f.id, f.provider_fixture_id,
       CASE WHEN f.kickoff_at <= %(at)s - %(late)s THEN 'late' ELSE 'settled' END AS stage
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.status_group = 'finished'
   AND f.kickoff_at BETWEEN %(at)s - %(oldest)s AND %(at)s - %(settled)s
   AND NOT EXISTS (
       SELECT 1 FROM core.fixture_detail_coverage d
        WHERE d.fixture_id = f.id AND d.dataset = 'team_statistics'
          AND d.fetched_at >= f.kickoff_at + CASE WHEN f.kickoff_at <= %(at)s - %(late)s
                                                  THEN %(late)s ELSE %(settled)s END)
   AND NOT EXISTS (
       SELECT 1 FROM core.detail_asks a
        WHERE a.fixture_id = f.id
          AND a.stage = CASE WHEN f.kickoff_at <= %(at)s - %(late)s THEN 'late' ELSE 'settled' END)
 ORDER BY f.kickoff_at DESC
"""
POST_MATCH_SETTLED = timedelta(minutes=150)
"""Kick-off to a detail worth keeping: the final whistle, plus the provider's own corrections.

The live follower's last read lands at the final whistle, when the statistics are still
being completed and the timeline still corrected: the truth audit found 63% of last
week's matches with their detail read only then (passes, possession and events that the
provider has since changed). One more read, once the match has settled, costs one
request per 20 matches."""
POST_MATCH_LATE = timedelta(hours=26)
"""Kick-off to the late read. The settled read was not the provider's last word: on 5 Oct 2026 the truth audits found
team statistics revised after it (passes 444 -> 434, a red card count withdrawn), players identified in line-ups that
had come without ids, and a line-up published 21 hours after the match. A second read a day later costs one request
per 20 matches."""
POST_MATCH_OLDEST = timedelta(days=7)


def post_match_to_refresh(conn: psycopg.Connection, *, at: datetime) -> list[tuple[int, int]]:
    """Finished tracked matches of the last week whose detail was not read at their current stage: once settled
    (kick-off + 150 min), and once more a day later (kick-off + 26 h). A stage asked is done (``core.detail_asks``),
    so an answer identical to the last one is not asked for again."""
    return [(fid, pid) for fid, pid, _ in post_match_stages(conn, at=at)]


def post_match_stages(conn: psycopg.Connection, *, at: datetime) -> list[tuple[int, int, str]]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(POST_MATCH_SQL, {"at": at, "settled": POST_MATCH_SETTLED, "late": POST_MATCH_LATE,
                                     "oldest": POST_MATCH_OLDEST})
        return [(int(a), int(b), str(c)) for a, b, c in cur.fetchall()]


def record_detail_asks(conn: psycopg.Connection, asks: Sequence[tuple[int, str]], *, at: datetime,
                       payload_hash: str | None, run_id: int | None) -> None:
    """One row per (fixture, stage) asked; asking again updates the time."""
    if not asks:
        return
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO core.detail_asks (fixture_id, stage, asked_at, payload_hash, run_id) VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (fixture_id, stage) DO UPDATE SET asked_at = EXCLUDED.asked_at, "
            "payload_hash = EXCLUDED.payload_hash, run_id = EXCLUDED.run_id",
            [(fid, stage, at, payload_hash, run_id) for fid, stage in asks])


async def refresh_post_match(conn: psycopg.Connection, provider: Any, *, at: datetime | None = None,
                             max_requests: int = 10) -> LiveMatchReport:
    """Read each finished match once more after it settled, and once more a day later: final statistics, events,
    line-ups."""
    moment = at or now()
    due = post_match_stages(conn, at=moment)
    stage_of = {pid: (fid, stage) for fid, pid, stage in due}

    def asked(provider_ids: Sequence[int], raw: RawResponse, run_id: int | None) -> None:
        record_detail_asks(conn, [stage_of[p] for p in provider_ids if p in stage_of], at=moment,
                           payload_hash=raw.payload_hash, run_id=run_id)

    return await _follow(conn, provider, [(fid, pid) for fid, pid, _ in due], job_type="post_match_detail",
                         moment=moment, max_requests=max_requests, on_batch=asked)


PREMATCH_LINEUPS_SQL = """
SELECT f.id, f.provider_fixture_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.status_group = 'scheduled'
   AND f.kickoff_at > %(at)s + %(follow)s AND f.kickoff_at <= %(at)s + %(window)s
   AND (SELECT count(DISTINCT l.team_side) FROM core.fixture_lineups l WHERE l.fixture_id = f.id) < 2
 ORDER BY f.kickoff_at, f.id
"""
LINEUPS_WINDOW = timedelta(minutes=75)
"""Line-ups come out 20 to 60 minutes before kick-off; the follow itself starts only 2 minutes before it
(REVIEW 11 Oct 2026, point 7: 13 minutes before Barcelona - Getafe the page still had none)."""
LINEUPS_EVERY = timedelta(minutes=10)
_lineups_asked: dict[int, datetime] = {}
"""When each upcoming match was last asked for its line-ups, in this worker (a restart asks once more: harmless)."""


def prematch_lineups_due(conn: psycopg.Connection, *, at: datetime) -> list[tuple[int, int]]:
    """Tracked matches starting in the next 75 minutes (before the follow takes them) without both line-ups,
    not asked in the last 10 minutes."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(PREMATCH_LINEUPS_SQL, {"at": at, "follow": FOLLOW_BEFORE_KICKOFF, "window": LINEUPS_WINDOW})
        rows = [(int(a), int(b)) for a, b in cur.fetchall()]
    return [(fid, pid) for fid, pid in rows
            if (last := _lineups_asked.get(fid)) is None or last <= at - LINEUPS_EVERY]


async def refresh_prematch_lineups(conn: psycopg.Connection, provider: Any, *, at: datetime | None = None,
                                   max_requests: int = 3) -> LiveMatchReport:
    """Ask the upcoming matches for their line-ups every 10 minutes in the last 75 before kick-off. One
    /fixtures?ids= request covers 20 matches and the writers are the follow's own (monotonic)."""
    moment = at or now()
    due = prematch_lineups_due(conn, at=moment)
    by_provider = {pid: fid for fid, pid in due}

    def asked(provider_ids: Sequence[int], raw: RawResponse, run_id: int | None) -> None:
        for pid in provider_ids:
            if pid in by_provider:
                _lineups_asked[by_provider[pid]] = moment

    return await _follow(conn, provider, due, job_type="prematch_lineups", moment=moment,
                         max_requests=max_requests, on_batch=asked)


LIVE_JOB = "live_match_capture"
"""The ledger's name of a pass over EVERY match in play. A pass over some of them has another (``fbi.ingestion.live_score.JOB``): a completed
run of this one is read as «every match in play was asked» (``fbi.truth.freshness.LIVE_SQL``)."""
OnBatch = Callable[[Sequence[int], RawResponse, "int | None"], None]


async def capture_live_matches(conn: psycopg.Connection, provider: Any, *, at: datetime | None = None,
                               max_requests: int = 10, matches: list[tuple[int, int]] | None = None, job_type: str = LIVE_JOB,
                               on_batch: OnBatch | None = None, at_least: Mapping[int, int] | None = None) -> LiveMatchReport:
    """One pass over every match that may be in play - or over ``matches``, under another ``job_type``. Opens its own ledger run
    only when there is something to follow, so an empty night writes nothing. ``at_least``: the goals a match is known to have at
    this moment, by the provider's id; a reading with fewer is from before and is declined (``LiveMatchReport.behind``)."""
    moment = at or now()
    return await _follow(conn, provider, fixtures_to_follow(conn, at=moment) if matches is None else matches, job_type=job_type,
                         moment=moment, max_requests=max_requests, on_batch=on_batch, at_least=at_least)


async def _follow(conn: psycopg.Connection, provider: Any, follow: list[tuple[int, int]], *, job_type: str,
                  moment: datetime, max_requests: int, on_batch: OnBatch | None = None,
                  at_least: Mapping[int, int] | None = None) -> LiveMatchReport:
    report = LiveMatchReport()
    known = at_least or {}
    report.followed = len(follow)
    if not follow:
        return report
    ledger = RunLedger(conn)
    run_id = ledger.open(job_type, params={"fixtures": len(follow)}, scheduled_for=moment)
    report.run_id = run_id
    counters = RunCounters()
    season_ids = tracked_season_ids(conn)
    provider_ids = [p for _, p in follow]
    try:
        for start in range(0, len(provider_ids), MAX_IDS):
            if report.requests >= max_requests:
                # A cap is a plan, not an error: the run is 'aborted' (capped), not 'partial' (5 Oct 2026).
                counters.stopped_early = (f"request cap {max_requests} reached; "
                                          f"{len(provider_ids) - start} fixtures not followed this pass")
                break
            batch = provider_ids[start:start + MAX_IDS]
            try:
                details, raw = await provider.fetch_fixture_details(provider_fixture_ids=batch)
            except ProviderError as exc:
                report.requests += 1
                counters.api_calls += 1
                counters.errors.append(str(exc))
                report.errors.append(str(exc))
                log.warning("live_match.fetch_failed", error=str(exc))
                continue
            report.requests += 1
            counters.api_calls += 1
            counters.payloads_stored += ledger.record_payloads(run_id, [raw])
            observed_at = ledger.indexed_at(raw.payload_hash) or raw.fetched_at
            readings = list(iter_live_states(raw.body))
            impossible = [s for s in readings if s.impossible() is not None]
            impossible_ids = frozenset(s.provider_fixture_id for s in impossible)
            behind_ids = frozenset(s.provider_fixture_id for s in readings if s.goals < known.get(s.provider_fixture_id, 0)
                                   and s.provider_fixture_id not in impossible_ids)
            try:
                # In a savepoint: a fault of the database in this batch (a value a table refuses) costs this batch of
                # at most 20 matches, not the pass, and the payload's index row written above stays for whoever looks.
                with conn.transaction():
                    # A reading that cannot be true is declined everywhere - a final whistle the sink finds too early
                    # (premature), a minute or a score the table cannot hold (impossible), fewer goals than the match is
                    # known to have by now (behind): no fixture row, no result,
                    # no live state saying "FT 90'" on the board, no detail of a snapshot that contradicts itself. The
                    # match stays what it was and the next pass asks again.
                    outcome = apply_fixtures_payload(conn, provider, raw.body, payload_hash=raw.payload_hash,
                                                     fetched_at=observed_at, season_ids=season_ids,
                                                     skip_ids=impossible_ids | behind_ids, classify=False)
                    # Whether the ground is neutral was decided days ago, and it is looked at again with the final result. Asked here every minute,
                    # it read every league match ever played: a second for each batch with one of a cup (BE-161).
                    _classify_venues(conn, undecided(conn, outcome.ours_ids), payload_hash=raw.payload_hash)
                    declined = outcome.premature_ids | impossible_ids | behind_ids
                    playing = {s.provider_fixture_id for s in readings if match_state.is_live(s.status_short) and s.status_short not in match_state.ENDED}
                    rep = apply_fixture_details(conn, [d for d in details if d.provider_fixture_id not in declined],
                                                payload_hash=raw.payload_hash, fetched_at=observed_at, run_id=run_id, playing=playing)
                    written = write_states(conn, [s for s in readings if s.provider_fixture_id not in declined],
                                           observed_at=observed_at, payload_hash=raw.payload_hash)
                    if on_batch is not None:
                        on_batch(batch, raw, run_id)
            except (psycopg.errors.IntegrityError, psycopg.errors.DataError) as exc:
                report.batches_failed += 1
                message = f"batch of {len(batch)} fixtures not applied: {type(exc).__name__}: {exc}"[:500]
                counters.errors.append(message)
                report.errors.append(message)
                log.error("live_match.batch_not_applied", payload_hash=raw.payload_hash, fixtures=len(batch),
                          error=type(exc).__name__, detail=str(exc)[:300])
                conn.commit()  # what the savepoint kept: the payload's index row
                continue
            report.fixtures_updated += outcome.fixtures_updated
            report.results_written += outcome.results_written
            report.premature_finals += len(outcome.premature_ids)
            report.detail_fixtures += rep.fixtures
            report.states_written += written
            report.behind.extend(sorted(behind_ids))
            if impossible:
                report.impossible_states += len(impossible)
                log.warning("live_match.impossible_state", payload_hash=raw.payload_hash,
                            fetched_at=observed_at.isoformat(),
                            fixtures=[{"provider_fixture_id": s.provider_fixture_id, "status": s.status_short,
                                       "reading": s.impossible()} for s in impossible])
            conn.commit()
            with conn.cursor(row_factory=tuple_row) as cur:
                cur.execute(ENDED_SQL, {"ids": batch, "ended": sorted(match_state.ENDED)})
                report.ended.extend(int(r[0]) for r in cur.fetchall())
            conn.commit()
        counters.rows_normalized = report.detail_fixtures
        counters.rows_inserted = report.states_written
        counters.rows_updated = report.fixtures_updated + report.results_written
    finally:
        declined_note = f", {report.premature_finals} premature final(s) declined" if report.premature_finals else ""
        impossible_note = (f", {report.impossible_states} impossible reading(s) declined"
                           if report.impossible_states else "")
        behind_note = f", {len(report.behind)} reading(s) from before declined" if report.behind else ""
        failed_note = f", {report.batches_failed} batch(es) not applied" if report.batches_failed else ""
        ledger.close(run_id, counters, notes=(f"{report.followed} followed, {report.requests} requests"
                                              f"{declined_note}{impossible_note}{behind_note}{failed_note}"))
        conn.commit()
    log.info(f"{job_type}.done", followed=report.followed, requests=report.requests,
             states=report.states_written, fixtures_updated=report.fixtures_updated,
             results=report.results_written, premature_finals=report.premature_finals,
             impossible_states=report.impossible_states, behind=len(report.behind), batches_failed=report.batches_failed)
    return report
