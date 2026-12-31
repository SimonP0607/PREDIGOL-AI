"""The nightly pass that makes the memory of each club again (IA-673), of the competitions that have played since the last one. Started by the worker, in a process of its own
(``scripts.club_sheets``, PM-13-05).

Which competitions: the ones that have played in the last ``AGAIN`` days, and the ones being played (``PLAYING``) that have no sheet yet. Friendlies have none.

A sheet is worked out whole from the finished matches of its competition - this season's and the one before -, never from the picks nor from the sheet it had, so making it twice says
the same twice: ``as_of`` is the kick-off of the last match it knows. It is written over (``intel.club_sheets``): the matches stay where they are, and the sheet of any day can be made
again. A match is read again the day after it was played, so the competitions of the last ``AGAIN`` days are made once more, and one that says the same is not written.

Database only: no provider is asked and no language model. It writes ``intel.club_sheets`` and nothing else, and moves no probability.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.services import forecast
from fbi.api.services.aftermath import seal
from fbi.catalog.scopes import FRIENDLY_LEAGUES
from fbi.core.clock import now
from fbi.people import one_coach
from fbi.stats import club_history as history
from fbi.stats import club_sheet

log = structlog.get_logger(__name__)

JOB: Final = "club_sheets"
SWITCH: Final = "FBI_CLUB_SHEETS"
HOUR, MINUTE = 11, 20
"""UTC: after the figures of the matches of the evening before last were read again, and before the night of Intelligence."""
AGAIN: Final = timedelta(days=3)
PLAYING: Final = timedelta(days=200)
"""A competition that has not played for longer than this has ended."""
SECONDS: Final = 900.0
LOCK: Final = 673_2026
UNREADABLE: Final = (psycopg.Error, ValueError, LookupError, ArithmeticError, TypeError, AttributeError, AssertionError)

DUE_SQL: Final = """
SELECT cs.competition_id, cs.season, c.competition_type = 'domestic_league' AS league, max(f.kickoff_at) AS last_at
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(playing)s AND f.kickoff_at < %(at)s AND c.is_tracked AND NOT (c.provider_league_id = ANY(%(friendly)s::int[]))
 GROUP BY 1, 2, 3
HAVING max(f.kickoff_at) >= %(since)s OR NOT EXISTS (SELECT 1 FROM intel.club_sheets s WHERE s.competition_id = cs.competition_id AND s.season = cs.season AND s.version = %(version)s)
 ORDER BY 1, 2
"""
MATCHES_SQL: Final = """
WITH m AS (SELECT f.id, cs.season, f.kickoff_at, f.home_team_id, f.away_team_id, r.reg_goals_home, r.reg_goals_away, r.ht_goals_home, r.ht_goals_away
             FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
            WHERE cs.competition_id = %(competition)s AND cs.season = ANY(%(seasons)s::int[]) AND f.status_group = 'finished' AND NOT coalesce(f.is_neutral, false)
              AND f.kickoff_at < %(at)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL),
     g AS (SELECT DISTINCT ON (e.fixture_id) e.fixture_id, e.team_side
             FROM core.fixture_events_sided e JOIN m ON m.id = e.fixture_id WHERE e.event_type = 'Goal' AND e.detail <> 'Missed Penalty'
            ORDER BY e.fixture_id, e.minute, coalesce(e.extra_minute, 0), e.seq)
SELECT m.id AS fixture_id, m.season, (extract(epoch FROM m.kickoff_at) / 86400)::float8 AS day, m.home_team_id AS home, m.away_team_id AS away, m.reg_goals_home AS gh,
       m.reg_goals_away AS ga, m.ht_goals_home AS hh, m.ht_goals_away AS ha, sh.corners AS ch, sa.corners AS ca, sh.yellow_cards AS yh, sa.yellow_cards AS ya,
       sh.red_cards AS rh, sa.red_cards AS ra, sh.expected_goals::float8 AS xh, sa.expected_goals::float8 AS xa, lh.coach_id AS kh, la.coach_id AS ka, g.team_side AS first
  FROM m LEFT JOIN core.fixture_team_stats sh ON sh.fixture_id = m.id AND sh.team_side = 'home' AND sh.source = 'api-football'
  LEFT JOIN core.fixture_team_stats sa ON sa.fixture_id = m.id AND sa.team_side = 'away' AND sa.source = 'api-football'
  LEFT JOIN core.fixture_lineups_sided lh ON lh.fixture_id = m.id AND lh.team_side = 'home' AND lh.source = 'api-football'
  LEFT JOIN core.fixture_lineups_sided la ON la.fixture_id = m.id AND la.team_side = 'away' AND la.source = 'api-football'
  LEFT JOIN g ON g.fixture_id = m.id
 ORDER BY m.kickoff_at, m.id
"""
STARTERS_SQL: Final = """
SELECT p.fixture_id, p.team_side AS side, array_agg(p.provider_player_id ORDER BY p.provider_player_id) AS men
  FROM core.fixture_lineup_players_sided p
 WHERE p.fixture_id = ANY(%(ids)s::bigint[]) AND p.source = 'api-football' AND p.is_starter AND p.team_side IN ('home', 'away') AND p.provider_player_id IS NOT NULL
 GROUP BY 1, 2 ORDER BY 1, 2
"""
ELEVEN: Final = 11
"""A list with more or fewer is not a line-up."""
MEN_SQL: Final = """
SELECT DISTINCT ON (p.provider_player_id) p.provider_player_id AS man, p.player_name AS name FROM core.fixture_lineup_players p
 WHERE p.fixture_id = ANY(%(ids)s::bigint[]) AND p.source = 'api-football' AND p.provider_player_id = ANY(%(men)s::bigint[]) AND p.player_name IS NOT NULL
 ORDER BY p.provider_player_id, p.fixture_id DESC, p.player_name
"""
BENCHES_SQL: Final = """
SELECT c.id AS number, c.name, btrim(concat_ws(' ', c.firstname, c.lastname)) AS whole, c.birth_date AS born,
       ARRAY(SELECT DISTINCT l.coach_name FROM core.fixture_lineups l WHERE l.coach_id = c.id AND btrim(coalesce(l.coach_name, '')) <> '' ORDER BY 1) AS written
  FROM core.coaches c WHERE c.id = ANY(%(numbers)s::bigint[]) ORDER BY c.id
"""
"""Every way the name of some coaches is written, in whatever match: a name does not depend on the side."""
DAYS_SQL: Final = """
SELECT f.home_team_id AS home, f.away_team_id AS away, (extract(epoch FROM f.kickoff_at) / 86400)::float8 AS day FROM core.fixtures f
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(at)s AND (f.home_team_id = ANY(%(clubs)s::bigint[]) OR f.away_team_id = ANY(%(clubs)s::bigint[]))
"""
SAID_SQL: Final = """
WITH last AS (SELECT x.fixture_id, x.market_key, x.line, max(x.known_at) AS k FROM models.match_forecasts x JOIN core.fixtures f ON f.id = x.fixture_id
               WHERE x.fixture_id = ANY(%(ids)s::bigint[]) AND x.known_at < f.kickoff_at AND x.version = %(version)s
                 AND ((x.market_key = '1X2' AND x.line = 0) OR (x.market_key = 'OU' AND x.line = 2.5) OR (x.market_key = 'BTTS' AND x.line = 0)) GROUP BY 1, 2, 3)
SELECT x.fixture_id, x.market_key AS market, x.selection, x.p::float8 AS p
  FROM last l JOIN models.match_forecasts x ON x.fixture_id = l.fixture_id AND x.market_key = l.market_key AND x.line = l.line AND x.known_at = l.k AND x.version = %(version)s
 WHERE x.calibration = 'CALIBRATED'
"""
"""What the page stated of each match at its last look before it, calibrated."""
KEEP_SQL: Final = """
INSERT INTO intel.club_sheets AS s (team_id, competition_id, season, version, as_of, made_at, matches, content, digest, code_version)
VALUES (%(team)s, %(competition)s, %(season)s, %(version)s, %(as_of)s, %(at)s, %(matches)s, %(content)s, %(digest)s, %(code)s)
ON CONFLICT (team_id, competition_id, season, version) DO UPDATE
   SET as_of = EXCLUDED.as_of, made_at = EXCLUDED.made_at, matches = EXCLUDED.matches, content = EXCLUDED.content, digest = EXCLUDED.digest, code_version = EXCLUDED.code_version
 WHERE s.digest <> EXCLUDED.digest
RETURNING s.team_id
"""


def mode(env: Mapping[str, str] | None = None) -> str:
    """``on`` unless the switch says ``off``: the owner approved the memory of the clubs on 31-dic-2026 and it costs nothing."""
    word = (os.environ if env is None else env).get(SWITCH, "on").strip().lower()
    return "off" if word in ("off", "0", "no", "false") else "on"


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _two(a: Any, b: Any) -> history.Two | None:
    return None if a is None or b is None else (float(a), float(b))


Benches = Mapping[tuple[int, int], int]
"""(club, number on its bench) -> the number that man goes by there (``fbi.people.one_coach``)."""


def benches(rows: Sequence[Mapping[str, Any]], known: Iterable[Mapping[str, Any]]) -> tuple[dict[tuple[int, int], int], dict[int, str]]:
    """Who sat on each bench, a man by one number, and how each is called. ``rows``: the matches in order of time; ``known``: the rows of ``BENCHES_SQL``."""
    names, ways, born = {}, {}, {}
    for r in known:
        number = int(r["number"])
        ways[number] = {str(x) for x in (r["name"], *r["written"]) if x}
        names[number] = ways[number] | ({str(r["whole"])} if r["whole"] else set())
        if r["born"] is not None:
            born[number] = r["born"]
    sat: dict[int, list[int]] = defaultdict(list)
    for r in reversed(rows):
        for club, number in ((r["home"], r["kh"]), (r["away"], r["ka"])):
            if number is not None:
                sat[int(club)].append(int(number))
    who: dict[tuple[int, int], int] = {}
    called: dict[int, set[str]] = defaultdict(set)
    for club, numbers in sat.items():
        for number, his in one_coach.each_once(numbers, names, born).items():
            who[(club, number)] = his
            called[his] |= ways.get(number, set())
    return who, {number: name for number, said in called.items() if (name := one_coach.called(said)) is not None}


def played(rows: Iterable[Mapping[str, Any]], starters: Mapping[tuple[int, str], frozenset[int]], who: Benches) -> list[history.Played]:
    """The rows of ``MATCHES_SQL`` as the lines of a club need them. The provider says no red card with a blank: with the yellow ones told, a blank red is none."""
    out = []
    for r in rows:
        coaches = (r["kh"] if r["kh"] is None else who[(int(r["home"]), int(r["kh"]))], r["ka"] if r["ka"] is None else who[(int(r["away"]), int(r["ka"]))])
        told = r["yh"] is not None and r["ya"] is not None
        reds = (int(r["rh"] or 0), int(r["ra"] or 0)) if told else None
        half = _two(r["hh"], r["ha"])
        out.append(history.Played(
            int(r["fixture_id"]), float(r["day"]), (int(r["home"]), int(r["away"])), (int(r["gh"]), int(r["ga"])), None if half is None else (int(half[0]), int(half[1])),
            _two(r["ch"], r["ca"]), None if reds is None else (float(r["yh"]) + reds[0], float(r["ya"]) + reds[1]), _two(r["xh"], r["xa"]),
            r["first"] if r["first"] in ("home", "away") else None, reds, coaches,
            (starters.get((int(r["fixture_id"]), "home"), frozenset()), starters.get((int(r["fixture_id"]), "away"), frozenset()))))
    return out


def _named(content: dict[str, Any], coaches: Mapping[int, str], men: Mapping[int, str], season: int) -> dict[str, Any]:
    """What the pure part cannot know: how the coach and the men are called, and which season is the one before."""
    coach = content["tecnico"]
    if coach is not None:
        coach["name"] = coaches.get(int(coach["id"]))
    for man in content["ausencias"]["men"]:
        man["name"] = men.get(int(man["id"]))
    content["before"]["season"] = season - 1
    return content


@dataclass
class Report:
    competitions: int = 0
    made: int = 0
    same: int = 0
    few: int = 0
    """Competitions without a table to set a club against."""
    left: int = 0
    failed: int = 0
    skipped: str | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def rows(self) -> int:
        return self.made

    def as_log(self) -> dict[str, Any]:
        return {"competitions": self.competitions, "made": self.made, "same": self.same, "few": self.few, "left": self.left, "failed": self.failed, "errors": self.errors[:3],
                **({} if self.skipped is None else {"skipped": self.skipped})}


def read(conn: psycopg.Connection[Any], competition: int, season: int, at: datetime, *, league: bool = True) -> dict[int, dict[str, Any]]:
    """The sheet of each club of a competition and a season as of ``at``; ``league``: whether it has a table of everybody against everybody."""
    rows = _rows(conn, MATCHES_SQL, {"competition": competition, "seasons": [season, season - 1], "at": at})
    now_rows = [r for r in rows if r["season"] == season]
    if not now_rows:
        return {}
    ids = [int(r["fixture_id"]) for r in rows]
    starters = {(int(r["fixture_id"]), str(r["side"])): frozenset(int(x) for x in r["men"]) for r in _rows(conn, STARTERS_SQL, {"ids": ids}) if len(r["men"]) == ELEVEN}
    clubs = sorted({int(r[k]) for r in rows for k in ("home", "away")})
    days = history.days_of((int(r["home"]), int(r["away"]), float(r["day"])) for r in _rows(conn, DAYS_SQL, {"clubs": clubs, "since": at - timedelta(days=800), "at": at}))
    said: dict[int, dict[str, dict[str, float]]] = defaultdict(lambda: defaultdict(dict))
    for r in _rows(conn, SAID_SQL, {"ids": [int(r["fixture_id"]) for r in now_rows], "version": forecast.VERSION}):
        said[int(r["fixture_id"])][str(r["market"])][str(r["selection"])] = float(r["p"])
    who, coaches = benches(rows, _rows(conn, BENCHES_SQL, {"numbers": sorted({int(r[k]) for r in rows for k in ("kh", "ka") if r[k] is not None})}))
    sheets = club_sheet.sheets(played(now_rows, starters, who), played([r for r in rows if r["season"] != season], starters, who), days, said, table=league)
    told = sorted({int(m["id"]) for content in sheets.values() for m in content["ausencias"]["men"]})
    men = {int(r["man"]): str(r["name"]) for r in _rows(conn, MEN_SQL, {"ids": ids, "men": told})} if told else {}
    return {club: _named(content, coaches, men, season) for club, content in sheets.items()}


def keep(conn: psycopg.Connection[Any], competition: int, season: int, sheets: Mapping[int, Mapping[str, Any]], *, as_of: datetime, at: datetime, code_version: str) -> int:
    """Writes the sheets that do not say what they said; how many."""
    written = 0
    for club, content in sorted(sheets.items()):
        row = conn.execute(KEEP_SQL, {"team": club, "competition": competition, "season": season, "version": club_sheet.VERSION, "as_of": as_of, "at": at, "matches": content["matches"],
                                      "content": Jsonb(content), "digest": seal.digest(content), "code": code_version}).fetchone()
        written += row is not None
    return written


def run_pass(conn: psycopg.Connection[Any], *, code_version: str, since: timedelta = AGAIN, clock: Callable[[], datetime] = now, timer: Callable[[], float] = time.monotonic,
             seconds: float = SECONDS, commit: bool = True, competitions: Sequence[int] | None = None) -> Report:
    """One pass over the competitions of ``DUE_SQL``. ``commit``: False leaves the caller's transaction as its own (tests)."""
    report = Report()
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not (got[0] if not isinstance(got, Mapping) else next(iter(got.values()))):
        report.skipped = "another pass is running"
        return report
    began = timer()
    try:
        at = clock()
        asked = [r for r in _rows(conn, DUE_SQL, {"since": at - since, "playing": at - PLAYING, "at": at, "version": club_sheet.VERSION, "friendly": sorted(FRIENDLY_LEAGUES)}) if competitions is None or int(r["competition_id"]) in competitions]
        if commit:
            conn.commit()
        report.competitions = len(asked)
        for n, r in enumerate(asked):
            if timer() - began > seconds:
                report.left = len(asked) - n
                break
            competition, season = int(r["competition_id"]), int(r["season"])
            try:
                with conn.transaction():
                    sheets = read(conn, competition, season, at, league=bool(r["league"]))
                    made = keep(conn, competition, season, sheets, as_of=r["last_at"], at=at, code_version=code_version)
            except UNREADABLE as exc:
                report.failed += 1
                report.errors.append(f"{competition}/{season}: {type(exc).__name__}: {exc}"[:200])
                log.warning("club_sheets.competition_failed", competition=competition, season=season, error=f"{type(exc).__name__}: {exc}"[:300])
                continue
            report.few += not sheets
            report.made += made
            report.same += len(sheets) - made
    finally:
        if commit:
            conn.rollback()
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


__all__ = ["AGAIN", "HOUR", "JOB", "MINUTE", "SWITCH", "Report", "keep", "mode", "played", "read", "run_pass"]
