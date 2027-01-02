"""The pass that seals the matches about to start (IA-668). Started by the worker every two minutes, only when a match asks for it, in a process of its own
(``scripts.match_seal``, PM-13-05).

WHEN. A match is sealed twice: once in its last ``RESERVE`` (50 minutes), so that a restart of the worker or a server that stops at the wrong minute never leaves it without a
seal, and once more in its last ``LAST_LOOK`` (8 minutes), over the first: that one is the seal. By then the pass of the picks has looked at it within the quarter of an hour
and the official line-ups, that come in some twenty minutes before the kick-off, are in. From the kick-off on the table refuses any change, by its own clock.

WHAT THE PAGE SAID, NOT WHAT IT WOULD SAY. Every block is read with the function the page reads it with, in one snapshot of the database, as of one moment. Nothing is computed
here. A block that cannot be read says so and the rest of the seal is kept: a seal with a hole is taken again two minutes later, while there is time.

Database only: no provider is asked, and no language model. It writes ``intel.match_seals`` and nothing else.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.contracts.intelligence.market_probs import MarketProbsPrivate
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn as ApiConn
from fbi.api.repositories import fetch_all, fetch_one
from fbi.api.services import count_outlook, market_probs
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reading as reading_service
from fbi.api.services.aftermath import seal
from fbi.api.services.market_status import MarketCatalogue, load_catalogue
from fbi.core.clock import now
from fbi.picks.ideas import sheet as sheets
from fbi.picks.ideas import store as picks_store

log = structlog.get_logger(__name__)

JOB: Final = "match_seal"
SWITCH: Final = "FBI_MATCH_SEAL"
EVERY_MINUTES: Final = 2
LAST_LOOK: Final = timedelta(minutes=8)
RESERVE: Final = timedelta(minutes=50)
SECONDS: Final = 100.0
"""What a pass may take before it leaves the rest to the next one: a hundred matches can start at the same minute of a Saturday, and the nearest go first."""
LOCK: Final = 668_2026
UNREADABLE: Final = (psycopg.Error, ApiError, ValueError, LookupError, ArithmeticError, TypeError, AttributeError, AssertionError)
"""What a match with a shape nobody expected can raise: its block says so, and the rest of the match and the other matches go on."""

DUE_SQL: Final = """
SELECT f.id, f.kickoff_at, s.sealed_at, s.complete
  FROM core.fixtures f LEFT JOIN intel.match_seals s ON s.fixture_id = f.id AND s.kickoff_at = f.kickoff_at
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id)
 ORDER BY f.kickoff_at, f.id
"""
MATCH_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id, h.name AS home, f.away_team_id, a.name AS away, c.id AS competition_id, c.name AS competition, c.competition_type AS kind, cs.season,
       f.round, f.is_neutral
  FROM core.fixtures f JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = %(f)s
"""
READINGS_SQL: Final = """
SELECT DISTINCT ON (split_part(r.version, '-', 1)) r.id, r.version, r.known_at, r.outcome FROM intel.pick_readings r
 WHERE r.fixture_id = %(f)s AND r.kickoff_at = %(kickoff)s AND r.known_at <= %(at)s ORDER BY split_part(r.version, '-', 1), r.known_at DESC, r.id DESC
"""
PICKS_NOW_SQL: Final = """
SELECT n.pick_id, n.at, n.p_page, n.odds FROM intel.idea_pick_now n JOIN intel.idea_picks p ON p.id = n.pick_id WHERE p.fixture_id = %(f)s
"""
OFFICIAL_SQL: Final = """
SELECT l.team_side AS side, coalesce(l.first_seen_at, l.fetched_at) AS seen_at, l.formation, l.coach_name AS coach, l.coach_id,
       array_agg(p.provider_player_id ORDER BY p.provider_player_id) FILTER (WHERE p.is_starter) AS eleven,
       array_agg(p.provider_player_id ORDER BY p.provider_player_id) FILTER (WHERE NOT p.is_starter) AS bench
  FROM core.fixture_lineups_sided l JOIN core.fixture_lineup_players_sided p ON p.fixture_id = l.fixture_id AND p.team_side = l.team_side AND p.source = l.source
 WHERE l.fixture_id = %(f)s AND l.source = 'api-football' AND l.team_side IN ('home', 'away') AND p.provider_player_id IS NOT NULL
 GROUP BY 1, 2, 3, 4, 5 ORDER BY 1
"""
EXPECTED_SQL: Final = """
WITH last AS (SELECT e.team_id, max(e.known_at) AS k FROM intel.lineup_estimates e WHERE e.fixture_id = %(f)s AND e.known_at <= %(at)s AND NOT e.lineup_confirmed GROUP BY 1)
SELECT CASE WHEN e.team_id = f.home_team_id THEN 'home' ELSE 'away' END AS side, e.provider_player_id AS player, e.position, e.p_start, e.known_at, e.version, e.lineup_confirmed
  FROM intel.lineup_estimates e JOIN last l ON l.team_id = e.team_id AND l.k = e.known_at JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.fixture_id = %(f)s AND e.team_id IN (f.home_team_id, f.away_team_id) AND NOT e.lineup_confirmed
"""
"""The last estimate made without the official line-up: with it the eleven expected is the official one, and there is nothing to compare."""
KEEP_SQL: Final = """
INSERT INTO intel.match_seals AS s (fixture_id, kickoff_at, first_sealed_at, sealed_at, version, complete, content, digest, code_version)
VALUES (%(f)s, %(kickoff)s, %(at)s, %(at)s, %(version)s, %(complete)s, %(content)s, %(digest)s, %(code)s)
ON CONFLICT ON CONSTRAINT match_seals_once DO UPDATE
   SET sealed_at = EXCLUDED.sealed_at, looks = s.looks + 1, version = EXCLUDED.version, complete = EXCLUDED.complete, content = EXCLUDED.content, digest = EXCLUDED.digest,
       code_version = EXCLUDED.code_version
 WHERE EXCLUDED.sealed_at > s.sealed_at AND (EXCLUDED.complete OR NOT s.complete OR s.sealed_at < s.kickoff_at - %(last)s)
RETURNING s.id
"""
"""A seal with a hole never takes the place of a whole one of the last look; of the one kept in reserve, it does: it is nearer the match."""


def mode(env: Mapping[str, str] | None = None) -> str:
    """``on`` unless the switch says ``off``: the owner approved the seal on 31-dic-2026 and it costs nothing."""
    word = (os.environ if env is None else env).get(SWITCH, "on").strip().lower()
    return "off" if word in ("off", "0", "no", "false") else "on"


@dataclass
class Report:
    due: int = 0
    sealed: int = 0
    last: int = 0
    """Of the sealed, the ones of the last look."""
    holes: int = 0
    left: int = 0
    failed: int = 0
    skipped: str | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def rows(self) -> int:
        return self.sealed

    def as_log(self) -> dict[str, Any]:
        return {"due": self.due, "sealed": self.sealed, "last": self.last, "holes": self.holes, "left": self.left, "failed": self.failed, "errors": self.errors[:3],
                **({} if self.skipped is None else {"skipped": self.skipped})}


def asks(kickoff: datetime, sealed_at: datetime | None, complete: bool | None, at: datetime) -> bool:
    """Whether a match asks for a seal at ``at``: it has none, or it is about to start and the one it has is the reserve, or has a hole."""
    if not timedelta(0) < kickoff - at <= RESERVE:
        return False
    if sealed_at is None:
        return True
    return kickoff - at <= LAST_LOOK and (kickoff - sealed_at > LAST_LOOK or not complete)


def due(conn: psycopg.Connection[Any], at: datetime) -> list[tuple[int, datetime]]:
    """The matches to seal now, the nearest first."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"at": at, "until": at + RESERVE})
        return [(int(r["id"]), r["kickoff_at"]) for r in cur.fetchall() if asks(r["kickoff_at"], r["sealed_at"], r["complete"], at)]


@dataclass(frozen=True, slots=True)
class Taken:
    content: dict[str, Any]
    complete: bool
    errors: tuple[str, ...] = ()


def look(conn: ApiConn, fixture_id: int, *, at: datetime, code_version: str, catalogue: MarketCatalogue | None = None, answer: MarketProbsPrivate | None = None) -> Taken:
    """What the page of a match says at ``at``, block by block. ``answer``: the figures beside each price when the caller has them already."""
    lost: dict[str, str] = {}

    def attempt[T](name: str, read: Callable[[], T]) -> T | None:
        """What a reader of the page says, in a savepoint of its own; None when it could not be read, and it is written down."""
        try:
            with conn.transaction():
                return read()
        except UNREADABLE as exc:
            lost[name] = f"{fixture_id}:{name}: {type(exc).__name__}: {exc}"[:200]
            log.warning("match_seal.block_unread", fixture_id=fixture_id, block=name, error=f"{type(exc).__name__}: {exc}"[:300])
            return None

    row = fetch_one(conn, MATCH_SQL, {"f": fixture_id})
    if row is None:
        raise ApiError(404, "not_found", "no such fixture")
    kickoff: datetime = row["kickoff_at"]
    prices = answer if answer is not None else attempt(
        "figures", lambda: market_probs.build(conn, fixture_id, at=at, catalogue=catalogue, shadow=True, histories=False))
    basis = attempt("reading_basis", lambda: reading_service.reading_basis(conn, fixture_id, at=at))
    page = None if basis is None else attempt("sheet", lambda: sheets.read(conn, fixture_id, at=at))  # None too for a match with no story to tell yet
    told = None if basis is None else attempt("chronicle", lambda: reading_service.narrative_for(conn, basis, preview=False))
    counts = attempt("counts", lambda: count_outlook.expected(conn, fixture_id, at=at)) or ()
    blocks: dict[str, Any] = {
        "match": {"home": {"id": int(row["home_team_id"]), "name": str(row["home"])}, "away": {"id": int(row["away_team_id"]), "name": str(row["away"])},
                  "competition": {"id": int(row["competition_id"]), "name": str(row["competition"])}, "season": int(row["season"]), "kind": str(row["kind"]),
                  "round": row["round"], "neutral": bool(row["is_neutral"])},
        "figures": None if prices is None else attempt("figures", lambda: seal.figures(prices)),
        "stated": attempt("stated", lambda: seal.stated(forecast_service.stated_rows(conn, fixture_id, at=at))),
        "expects": None if basis is None else seal.expects(sheets.expected_of(basis.sections), counts),
        "reading": attempt("reading", lambda: seal.readings(fetch_all(conn, READINGS_SQL, {"f": fixture_id, "kickoff": kickoff, "at": at}))),
        "picks": attempt("picks", lambda: seal.picks(picks_store.held(conn, fixture_id), {int(r["pick_id"]): r for r in fetch_all(conn, PICKS_NOW_SQL, {"f": fixture_id})})),
        "chronicle": attempt("chronicle", lambda: seal.chronicle(told)),
        "absences": None if basis is None else attempt("absences", lambda: seal.absences(
            basis.content, () if page is None else page.facts, () if page is None else page.told, told)),
        "line_ups": attempt("line_ups", lambda: seal.line_ups(fetch_all(conn, OFFICIAL_SQL, {"f": fixture_id}), fetch_all(conn, EXPECTED_SQL, {"f": fixture_id, "at": at}))),
        "accounts": seal.accounts(packet_id=None if basis is None else basis.packet_id, data_at=None if basis is None else basis.data_at, answer=prices, code_version=code_version),
    }
    if basis is not None and told is None and "chronicle" not in lost:
        blocks["chronicle"] = seal.nobody("sin_cronica")  # it was read, and there was none on the page: that is what it said
    content = seal.whole_sheet(blocks)
    return Taken(content, not lost and not any(seal.is_missing(content[b]) for b in seal.BLOCKS), tuple(lost.values()))


def keep(conn: psycopg.Connection[Any], fixture_id: int, kickoff: datetime, taken: Taken, *, at: datetime, code_version: str) -> int | None:
    """Writes the seal, over the one the match had: its id, or None when the one it had is better."""
    row = conn.execute(KEEP_SQL, {"f": fixture_id, "kickoff": kickoff, "at": at, "version": seal.VERSION, "complete": taken.complete, "content": Jsonb(taken.content),
                                  "digest": seal.digest(taken.content), "code": code_version, "last": LAST_LOOK}).fetchone()
    return None if row is None else int(row[0] if not isinstance(row, Mapping) else row["id"])


def run_pass(conn: psycopg.Connection[Any], *, code_version: str, clock: Callable[[], datetime] = now, timer: Callable[[], float] = time.monotonic,
             seconds: float = SECONDS, fixtures: Sequence[tuple[int, datetime]] | None = None, commit: bool = True) -> Report:
    """One pass: the matches that ask for their seal, each in one snapshot and as of the moment it is read. ``commit``: False leaves the caller's transaction as its own (tests)."""
    report = Report()
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not (got[0] if not isinstance(got, Mapping) else next(iter(got.values()))):
        report.skipped = "another pass is running"
        return report
    began = timer()
    try:
        asked = list(fixtures) if fixtures is not None else due(conn, clock())
        if commit:
            conn.commit()  # each match is a transaction of its own
        report.due = len(asked)
        catalogue = load_catalogue()
        for n, (fixture_id, kickoff) in enumerate(asked):
            if timer() - began > seconds:
                report.left = len(asked) - n
                break
            at = clock()
            if at >= kickoff:
                report.failed += 1
                report.errors.append(f"{fixture_id}: su partido empezó antes de llegar a él")
                continue
            try:
                with conn.transaction():
                    taken = look(conn, fixture_id, at=at, code_version=code_version, catalogue=catalogue)
                    kept = keep(conn, fixture_id, kickoff, taken, at=at, code_version=code_version)
            except UNREADABLE as exc:
                report.failed += 1
                report.errors.append(f"{fixture_id}: {type(exc).__name__}: {exc}"[:200])
                log.warning("match_seal.match_failed", fixture_id=fixture_id, error=f"{type(exc).__name__}: {exc}"[:300])
                continue
            report.sealed += kept is not None
            report.last += kept is not None and kickoff - at <= LAST_LOOK
            report.holes += not taken.complete
            report.errors.extend(taken.errors[:1])
    finally:
        if commit:
            conn.rollback()  # what was left half done; what was written is already committed
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


__all__ = ["EVERY_MINUTES", "JOB", "LAST_LOOK", "RESERVE", "SWITCH", "Report", "Taken", "asks", "due", "keep", "look", "mode", "run_pass"]
