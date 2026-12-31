"""Rachas (UX-522): the teams that play in the next seven days and what they have been repeating (``fbi.statmath.streaks`` has the rules).

One reading for everybody, kept ten minutes and made ready by ``fbi.api.warm``: the last official matches of each of those teams - and of
the ones that played in the last day and a half, for the runs that ended - and how often each thing happens in their leagues. A window of
the page («hoy», «mañana», the week) is a cut of that reading in the reader's time zone.

A friendly is not an official match, and neither is one decided off the pitch (awarded, walkover).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from fbi.api.cache import STALE_DAY, shared
from fbi.api.contracts.product import TeamBadge
from fbi.api.contracts.streaks import (
    MatchStreaks,
    StreakAlso,
    StreakBoard,
    StreakCompetition,
    StreakDetail,
    StreakEnded,
    StreakHighlight,
    StreakLine,
    StreakMatch,
    StreakNext,
    StreakSide,
    StreakTeam,
    StreakWindow,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.services.home_board import board_group
from fbi.catalog.scopes import FRIENDLY_LEAGUES
from fbi.core.clock import now as clock_now
from fbi.statmath import streaks as rules

KEPT_SECONDS: Final = 600.0
AHEAD: Final = timedelta(days=7)
JUST: Final = timedelta(hours=36)
YEAR: Final = timedelta(days=365)
OLDEST: Final = timedelta(days=730)
"""A match older than this says nothing of a team today: a run stops there."""
ENDED_SHOWN: Final = 8
FRIENDLY: Final = sorted(FRIENDLY_LEAGUES)

COMING_SQL: Final = """
SELECT DISTINCT ON (t.team_id) t.team_id, t.home, t.rival_id, f.id AS fixture_id, f.kickoff_at, cs.competition_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  CROSS JOIN LATERAL (VALUES (f.home_team_id, true, f.away_team_id), (f.away_team_id, false, f.home_team_id)) AS t(team_id, home, rival_id)
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at < %(until)s AND c.is_tracked AND c.type <> 'friendly' AND c.provider_league_id <> ALL(%(friendly)s)
 ORDER BY t.team_id, f.kickoff_at, f.id
"""
"""Each team's next match."""

JUST_SQL: Final = """
SELECT DISTINCT t.team_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  CROSS JOIN LATERAL (VALUES (f.home_team_id), (f.away_team_id)) AS t(team_id)
 WHERE f.status_group = 'finished' AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(at)s AND c.is_tracked AND c.type <> 'friendly' AND c.provider_league_id <> ALL(%(friendly)s)
"""

_SIDE = """
SELECT f.id, f.kickoff_at, {home} AS home, f.{rival}_team_id AS rival_id, cs.competition_id, c.type,
       r.reg_goals_{own} AS scored, r.reg_goals_{rival} AS conceded, r.ht_goals_{own} AS scored_first, r.ht_goals_{rival} AS conceded_first
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.{own}_team_id = t.team_id AND f.kickoff_at <= %(at)s AND f.kickoff_at > %(oldest)s AND f.status_short IN ('FT', 'AET', 'PEN')
   AND c.type <> 'friendly' AND c.provider_league_id <> ALL(%(friendly)s) AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
 ORDER BY f.kickoff_at DESC LIMIT %(read)s
"""

PLAYED_SQL: Final = f"""
SELECT t.team_id, m.*, k.corners
  FROM unnest(%(teams)s::bigint[]) AS t(team_id)
  CROSS JOIN LATERAL (
      SELECT * FROM (({_SIDE.format(home="true", own="home", rival="away")})
                     UNION ALL ({_SIDE.format(home="false", own="away", rival="home")})) x
       ORDER BY x.kickoff_at DESC, x.id DESC LIMIT %(read)s) m
  LEFT JOIN LATERAL (
      SELECT CASE WHEN count(s.corners) = 2 THEN sum(s.corners)::int END AS corners
        FROM core.fixture_team_stats s WHERE s.fixture_id = m.id AND s.source = 'api-football') k ON true
 ORDER BY t.team_id, m.kickoff_at DESC, m.id DESC
"""
"""Each team's last official matches, the newest first, seen from its side."""

RATES_SQL: Final = """
SELECT cs.competition_id, count(*) AS matches,
       count(*) FILTER (WHERE r.reg_goals_home = r.reg_goals_away) AS draws,
       count(*) FILTER (WHERE r.reg_goals_home + r.reg_goals_away > 2) AS over_25,
       count(*) FILTER (WHERE r.reg_goals_home > 0 AND r.reg_goals_away > 0) AS btts,
       count(*) FILTER (WHERE r.reg_goals_home > 0) + count(*) FILTER (WHERE r.reg_goals_away > 0) AS sides_scoring,
       count(*) FILTER (WHERE r.ht_goals_home IS NOT NULL AND r.ht_goals_away IS NOT NULL) AS halves,
       count(*) FILTER (WHERE r.ht_goals_home + r.ht_goals_away > 0) AS half_with_goal,
       count(*) FILTER (WHERE r.ht_goals_home > 0 AND r.ht_goals_away IS NOT NULL)
         + count(*) FILTER (WHERE r.ht_goals_away > 0 AND r.ht_goals_home IS NOT NULL) AS sides_scoring_first,
       count(k.corners) AS cornered, count(*) FILTER (WHERE k.corners > 9) AS corners_over
  FROM core.competition_seasons cs
  JOIN core.fixtures f ON f.competition_season_id = cs.id AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(at)s
  JOIN core.fixture_results r ON r.fixture_id = f.id AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
  LEFT JOIN LATERAL (
      SELECT CASE WHEN count(s.corners) = 2 THEN sum(s.corners) END AS corners
        FROM core.fixture_team_stats s WHERE s.fixture_id = f.id AND s.source = 'api-football') k ON true
 WHERE cs.competition_id = ANY(%(leagues)s) AND f.status_short IN ('FT', 'AET', 'PEN')
 GROUP BY cs.competition_id
"""

TEAMS_SQL: Final = "SELECT id, name, logo_url FROM core.teams WHERE id = ANY(%(ids)s)"
COMPETITIONS_SQL: Final = ("SELECT id, name, country, logo_url, flag_url, provider_league_id, type FROM core.competitions "
                           "WHERE id = ANY(%(ids)s)")

Conn = psycopg.Connection[Any]


@dataclass(frozen=True, slots=True)
class Everything:
    """What every reader's page is cut from."""

    at: datetime
    teams: list[StreakTeam]
    ended: list[StreakEnded]
    leagues: dict[int, StreakCompetition]


def _league_of(played: Sequence[tuple[rules.Played, str]]) -> int | None:
    """Its league: the one of the last ten matches it played most in, among the competitions that are a league."""
    seen: dict[int, int] = defaultdict(int)
    for m, kind in played[:rules.SHOWN]:
        if kind == "league":
            seen[m.competition_id] += 1
    return max(seen, key=lambda c: (seen[c], -c)) if seen else None


def _read(conn: Conn, teams: Sequence[int], at: datetime) -> dict[int, list[tuple[rules.Played, str]]]:
    out: dict[int, list[tuple[rules.Played, str]]] = {}
    with conn.cursor(row_factory=dict_row) as cur:
        for r in cur.execute(PLAYED_SQL, {"teams": list(teams), "at": at, "oldest": at - OLDEST, "read": rules.READ,
                                         "friendly": FRIENDLY}):
            out.setdefault(int(r["team_id"]), []).append((rules.Played(
                fixture_id=int(r["id"]), kickoff_at=r["kickoff_at"], home=bool(r["home"]), rival_id=int(r["rival_id"]),
                competition_id=int(r["competition_id"]), scored=int(r["scored"]), conceded=int(r["conceded"]),
                scored_first=r["scored_first"], conceded_first=r["conceded_first"], corners=r["corners"]), str(r["type"])))
    return out


def _rates(conn: Conn, leagues: Sequence[int], at: datetime) -> dict[int, dict[rules.Key, float]]:
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(RATES_SQL, {"leagues": list(leagues), "at": at, "since": at - YEAR}).fetchall()
    return {int(r["competition_id"]): rules.rates_of(rules.Season(**{k: int(v) for k, v in r.items() if k != "competition_id"})) for r in rows}


def _line(run: rules.Run, rates: dict[rules.Key, float]) -> StreakLine:
    rate = rates.get(run.key)
    return StreakLine(key=run.key, family=rules.BY_KEY[run.key].family, count=run.count, open_ended=run.open_ended, last=run.last,
                      league_rate=None if rate is None else round(rate, 3))


class _Names:
    """The badges of the teams and competitions named, read at once."""

    def __init__(self, conn: Conn, teams: set[int], competitions: set[int]) -> None:
        with conn.cursor(row_factory=dict_row) as cur:
            self.teams = {int(r["id"]): TeamBadge(id=int(r["id"]), name=r["name"], logo_url=r["logo_url"])
                          for r in cur.execute(TEAMS_SQL, {"ids": sorted(teams)})}
            self.competitions = {int(r["id"]): StreakCompetition(
                id=int(r["id"]), name=r["name"], country=r["country"], logo_url=r["logo_url"], flag_url=r["flag_url"],
                provider_league_id=int(r["provider_league_id"]), priority_group=board_group(r["provider_league_id"]))
                for r in cur.execute(COMPETITIONS_SQL, {"ids": sorted(competitions)})}


def _group(names: _Names, competition: int | None) -> int:
    return names.competitions[competition].priority_group if competition in names.competitions else 4


def longest(t: StreakTeam) -> tuple[int, float, datetime, int]:
    """The order of the page: the longest run first; among equals, the one least seen in its league, and then the match that starts first."""
    kind = rules.BY_KEY[t.main.key]
    return (-t.main.count, (kind.typical if t.main.league_rate is None else t.main.league_rate) ** t.main.count, t.next.kickoff_at, t.team.id)


def work_out(conn: Conn, at: datetime) -> Everything:
    """Every team that plays in the next seven days with a run, and the runs that ended in the last day and a half."""
    with conn.cursor(row_factory=dict_row) as cur:
        coming = {int(r["team_id"]): r for r in cur.execute(COMING_SQL, {"at": at, "until": at + AHEAD, "friendly": FRIENDLY})}
        just = {int(r["team_id"]) for r in cur.execute(JUST_SQL, {"at": at, "since": at - JUST, "friendly": FRIENDLY})}
    played = _read(conn, sorted(set(coming) | just), at)
    league = {t: _league_of(p) for t, p in played.items()}
    rates = _rates(conn, sorted({c for c in league.values() if c is not None}), at)
    runs: dict[int, list[rules.Run]] = {}
    cut: dict[int, rules.Run] = {}
    for t, p in played.items():
        mine, matches = rates.get(league[t] or 0, {}), [m for m, _ in p]
        if t in coming and (found := rules.runs(matches, mine)):
            runs[t] = found
        if t in just and matches and matches[0].kickoff_at > at - JUST and (over := rules.ended(matches, mine)):
            cut[t] = over
    names = _Names(conn, set(runs) | set(cut) | {int(coming[t]["rival_id"]) for t in runs} | {played[t][0][0].rival_id for t in cut},
                   {int(coming[t]["competition_id"]) for t in runs} | {c for t in (*runs, *cut) if (c := league[t]) is not None})
    entries = []
    for t, found in runs.items():
        n, mine = coming[t], rates.get(league[t] or 0, {})
        entries.append(StreakTeam(
            team=names.teams[t], league_id=league[t], main=_line(found[0], mine),
            more=[StreakAlso(key=r.key, count=r.count, open_ended=r.open_ended) for r in found[1:]],
            next=StreakNext(fixture_id=int(n["fixture_id"]), kickoff_at=n["kickoff_at"], home=bool(n["home"]),
                            rival=names.teams[int(n["rival_id"])], competition_id=int(n["competition_id"]))))
    over_now = []
    for t, r in cut.items():
        m = played[t][0][0]
        over_now.append((_group(names, league[t]), StreakEnded(
            team=names.teams[t], key=r.key, count=r.count, open_ended=r.open_ended, fixture_id=m.fixture_id, kickoff_at=m.kickoff_at,
            rival=names.teams[m.rival_id], scored=m.scored, conceded=m.conceded)))
    return Everything(at=at, teams=sorted(entries, key=longest), leagues=names.competitions,
                      ended=[e for _, e in sorted(over_now, key=lambda x: (x[0], -x[1].count, x[1].team.id))])


@shared(KEPT_SECONDS)
def everything(conn: Conn) -> Everything:
    return work_out(conn, clock_now())


def _cuts(at: datetime, zone: str) -> tuple[datetime, datetime, datetime]:
    """When today and tomorrow end for the reader, and the week."""
    tz = ZoneInfo(zone)
    start = at.astimezone(tz).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
    today, tomorrow = ((start + timedelta(days=d)).replace(tzinfo=tz) for d in (1, 2))
    return today, tomorrow, at + AHEAD


def board(conn: Conn, *, window: StreakWindow, zone: str) -> Envelope[StreakBoard]:
    found, at = everything(conn), clock_now()
    ahead = [t for t in found.teams if t.next.kickoff_at > at]
    today, tomorrow, week = _cuts(at, zone)
    of = {"today": [t for t in ahead if t.next.kickoff_at < today],
          "tomorrow": [t for t in ahead if today <= t.next.kickoff_at < tomorrow],
          "week": [t for t in ahead if t.next.kickoff_at < week]}
    teams = of[window]
    named = {c for t in teams for c in (t.league_id, t.next.competition_id) if c is not None}
    return ok(StreakBoard(window=window, today=len(of["today"]), tomorrow=len(of["tomorrow"]), week=len(of["week"]), teams=teams,
                          leagues=[found.leagues[c] for c in sorted(named)], ended=found.ended[:ENDED_SHOWN]),
              count=len(teams), data_as_of=found.at)


def detail(conn: Conn, team_id: int, key: rules.Key) -> Envelope[StreakDetail]:
    """The matches of one run of a team, and the one before it in which it did not happen."""
    at = clock_now()
    matches = [m for m, _ in _read(conn, [team_id], at).get(team_id, [])]
    kind = rules.BY_KEY[key]
    if not matches:
        raise ApiError(404, "not_found", "no official match of that team")
    run = rules.run_of(kind, matches)
    shown = matches[:min(run.count, rules.SHOWN + 1)]
    if run.count < len(matches):
        shown = [*shown, matches[run.count]]
    names = _Names(conn, {team_id} | {m.rival_id for m in shown}, set())
    return ok(StreakDetail(team=names.teams[team_id], key=key, count=run.count, open_ended=run.open_ended, matches=[StreakMatch(
        fixture_id=m.fixture_id, kickoff_at=m.kickoff_at, home=m.home, rival=names.teams[m.rival_id], scored=m.scored, conceded=m.conceded,
        scored_first=m.scored_first, conceded_first=m.conceded_first, corners=m.corners, happened=kind.happened(m)) for m in shown]))


@shared(KEPT_SECONDS, stale=STALE_DAY)
def of_match(conn: Conn, fixture_id: int) -> Envelope[MatchStreaks]:
    """What the two teams of a match arrive with (or arrived with: for one already played, up to the match before it)."""
    with conn.cursor(row_factory=dict_row) as cur:
        f = cur.execute("SELECT home_team_id, away_team_id, kickoff_at FROM core.fixtures WHERE id = %s", (fixture_id,)).fetchone()
    if f is None:
        raise ApiError(404, "not_found", "no such fixture")
    before = min(clock_now(), f["kickoff_at"] - timedelta(seconds=1))
    home, away = int(f["home_team_id"]), int(f["away_team_id"])
    played = _read(conn, [home, away], before)
    league = {t: _league_of(p) for t, p in played.items()}
    rates = _rates(conn, sorted({c for c in league.values() if c is not None}), before)
    names = _Names(conn, {home, away}, set())

    def side(team: int) -> StreakSide:
        mine = rates.get(league.get(team) or 0, {})
        return StreakSide(team=names.teams[team], lines=[_line(r, mine) for r in rules.runs([m for m, _ in played.get(team, [])], mine)])
    return ok(MatchStreaks(fixture_id=fixture_id, home=side(home), away=side(away)))


FOLLOWED_SQL: Final = "SELECT team_id FROM customer.favorites WHERE user_id = %s AND kind = 'team'"


def highlight(conn: Conn, *, user_id: int, zone: str) -> Envelope[StreakHighlight]:
    """Inicio's line: a team the reader follows that plays today with a run; if none, the first of the most followed leagues."""
    page = board(conn, window="today", zone=zone).data
    today, group = page.teams, {c.id: c.priority_group for c in page.leagues}
    followed = {int(r[0]) for r in conn.execute(FOLLOWED_SQL, (user_id,)).fetchall()}
    mine = next((t for t in today if t.team.id in followed), None)
    known = next((t for t in today if group[t.next.competition_id] < 4), None)
    return ok(StreakHighlight(team=mine or known, mine=mine is not None, today=len(today)))
