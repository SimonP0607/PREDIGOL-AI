"""The places of a league table in the order of its regulation, where the provider's is known not to be the official one (IA-495; the owner's
first axis, 21-dic-2026, 4.3: «Las tablas y escenarios deben calcularse utilizando las reglas reales de la competición, la temporada y la
fase correspondiente») - and, since IA-497, what each place gives, where the provider's words do not say it (``fbi.competitions.zone_words``).

WHY
---
Readers see the provider's table. Its figures are right; its order of the clubs level on points is not always the official one: on
21-dic-2026 it had Paks 6th in Hungary (4th by its wins, which the MLSZ counts first), Rubin 8th in Russia (6th by the matches between the
level clubs) and Leixões above Vizela in Portugal's second division. The place told in a page, a chronicle or a reason to pick was then
another club's.

WHAT IT DOES
------------
* Only for a competition season whose rulebook is active and says so (``CompetitionRules.provider_order``): a person read the official
  table and found it in the order of the rulebook. Everywhere else the provider's table is served as it comes.
* Only when the figures agree: every club's matches, points and goals are the ones the results give, a table some hours behind compared on
  the matches it counts (``fbi.competitions.table_check``). If one does not, the table is served as it comes.
* The figures of every row stay the provider's. The PLACE changes, and with it the words the provider writes on each place («Promotion»,
  «Relegation»): they belong to the place, not to the club. Clubs our rules leave level keep the order the provider gives them.
* IA-497: a table the rulebook lists in ``provider_zones`` carries the words of its regulation on each place, whatever the provider writes
  there (nothing, other places, the halves of a split), in the order of the table as it is served.
* Behind ``FBI_COMPETITION_TABLES`` (``fbi.competitions.season_tables.switch_on``), on since 18-dic-2026: off, nothing changes.

``official`` is pure; ``reorder`` reads the season's matches that had kicked off by the table's own snapshot (never a later one: a table of
the past is ordered with what it counted) and never raises: a table it cannot order is served as it came.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc
from fbi.competitions import zone_words as zw

VERSION: Final = "standing-order-v2"

MATCHES_SQL: Final = """
SELECT s.season, f.provider_fixture_id, f.round, f.status_short, th.provider_team_id, ta.provider_team_id,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s AND f.kickoff_at < %(at)s
 ORDER BY f.kickoff_at, f.id
"""
TABLE_SQL: Final = """
SELECT st.group_key, st.rank, st.team_id, t.provider_team_id, st.points, st.played, st.goals_for, st.goals_against, st.description
  FROM core.standings st JOIN core.teams t ON t.id = st.team_id
 WHERE st.competition_season_id = %(cs)s AND st.snapshot_at = %(at)s AND st.rank IS NOT NULL
"""


def _active(league: int | None, season: int | None) -> rl.CompetitionRules | None:
    """The active rulebook of a season; None without one and while the switch is off."""
    if league is None or season is None or not st.switch_on():
        return None
    answer = rl.rules_for(int(league), int(season))
    return answer.rules if isinstance(answer, rl.Coded) else None


def rulebook(league: int | None, season: int | None) -> rl.CompetitionRules | None:
    """The active rulebook of a season whose provider table is known to be in another order than the official one; None for every other
    season (almost all), and while the switch is off."""
    rules = _active(league, season)
    return None if rules is None or rules.provider_order is None else rules


def official(rules: rl.CompetitionRules, season: int, matches: Sequence[st.Match], provider: tc.Provider,
             decisions: Mapping[int, st.Decisions] | None = None) -> dict[str, dict[int, int]]:
    """Per provider table that must be put in order: club -> its official place (pure). A table that already agrees, or whose figures are
    not the ones the results give, is not listed."""
    out: dict[str, dict[int, int]] = {}
    for c in tc.check(rules, season, matches, provider, decisions=decisions):
        if not c.wrong_order or c.computed is None or c.provider_table in out:
            continue
        given = {int(r["team"]): int(r["rank"]) for r in provider[c.provider_table]}
        level = {int(r["team"]): sorted({int(r["team"]), *map(int, r["shared_with"])}, key=lambda t: given[t]) for r in c.computed.rows}
        order: list[int] = []
        for team in c.computed.order():
            if team not in order:
                order.extend(level[team])
        out[c.provider_table] = {team: i for i, team in enumerate(order, start=1)}
    return out


@dataclass(frozen=True, slots=True)
class Place:
    rank: int
    words: str | None
    """What that place gives, whoever is in it: the provider's words on it («Promotion», «Relegation») or, in a table the rulebook lists,
    its own (IA-497)."""


def _matches(conn: psycopg.Connection[Any], cs_id: int, at: datetime) -> list[st.Match]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(MATCHES_SQL, {"cs": cs_id, "at": at})
        return [st.Match(int(s), int(f), None if rd is None else str(rd), str(stt), int(h), int(a), None if gh is None else int(gh),
                         None if ga is None else int(ga), None if ph is None else int(ph), None if pa is None else int(pa))
                for s, f, rd, stt, h, a, gh, ga, ph, pa in cur.fetchall()]


def _tables(conn: psycopg.Connection[Any], cs_id: int, at: datetime) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(TABLE_SQL, {"cs": cs_id, "at": at})
        for key, rank, team_id, provider_id, points, played, gf, ga, words in cur.fetchall():
            out.setdefault(str(key), []).append({"team": int(provider_id), "team_id": int(team_id), "rank": int(rank), "points": points,
                                                 "played": played, "goals_for": gf, "goals_against": ga, "words": words, "snapshot_at": at})
    return out


def _with_figures(tables: Mapping[str, Sequence[Mapping[str, Any]]]) -> dict[str, list[dict[str, Any]]]:
    """The rows whose matches, points and goals are all known (the ones a table can be compared on)."""
    return {key: mine for key, rows in tables.items()
            if (mine := [dict(r) for r in rows if None not in (r["points"], r["played"], r["goals_for"], r["goals_against"])])}


def placed(tables: Mapping[str, Sequence[Mapping[str, Any]]], order: Mapping[str, Mapping[int, int]], league: int, season: int
           ) -> dict[tuple[str, int], Place]:
    """Each club's place and its words in the tables that ``order`` (table -> club -> its official place) puts in another order or the
    rulebook of the season says the places of (IA-497); a table with neither is not listed. Pure."""
    out: dict[tuple[str, int], Place] = {}
    for key, rows in tables.items():
        told = zw.told_table(league, season, key, len(rows))
        moved = order.get(key)
        if told is None and moved is None:
            continue
        given: dict[int, str | None] = {int(r["rank"]): r["words"] for r in rows}
        words: Mapping[int, str | None] = given if told is None else zw.words(told, given)
        for r in rows:
            rank = int(r["rank"]) if moved is None else moved.get(int(r["team"]), int(r["rank"]))
            out[(key, int(r["team_id"]))] = Place(rank, words.get(rank))
    return out


def places(conn: psycopg.Connection[Any], cs_id: int, at: datetime, *, league: int | None, season: int | None
           ) -> dict[tuple[str, int], Place]:
    """The official place of each club (PrediGol's team id) in each table of one snapshot that must be put in order, and what the places
    give in each table the rulebook says it of. Empty for a season whose provider order and words are the regulation's (almost all), and
    when it cannot be read."""
    rules = _active(league, season)
    if rules is None or league is None or season is None or (rules.provider_order is None and rules.provider_zones is None):
        return {}
    try:
        with conn.transaction():
            tables = _tables(conn, cs_id, at)
            matches = [] if rules.provider_order is None else _matches(conn, cs_id, at)
        order = {} if rules.provider_order is None else official(rules, int(season), matches, _with_figures(tables),
                                                                 st.load_decisions(rules.league_id))
    except (psycopg.Error, rl.RulesError, ValueError):
        return {}
    return placed(tables, order, int(league), int(season))


def apply(rows: Sequence[Mapping[str, Any]], order: Mapping[tuple[str, int], Place]) -> list[dict[str, Any]]:
    """The rows of one snapshot (``group_key``, ``team_id``, ``rank`` and, when they carry it, ``description``), whole tables or some of
    their rows, with the official place of each club and the words of that place (pure). The same rows, in the same order, when no club
    has to move; else by table and place, as the queries give them."""
    out = [dict(r) for r in rows]
    moved = False
    for r in out:
        place = order.get((str(r["group_key"]), int(r["team_id"])))
        if place is None or r.get("rank") is None:
            continue
        if "description" in r:
            r["description"] = place.words
        moved = moved or place.rank != int(r["rank"])
        r["rank"] = place.rank
    if moved:
        out.sort(key=lambda r: (str(r["group_key"]), r.get("rank") is None, r.get("rank") or 0))
    return out


def reorder(conn: psycopg.Connection[Any], rows: Sequence[Mapping[str, Any]], *, cs_id: int, at: datetime, league: int | None,
            season: int | None) -> list[dict[str, Any]]:
    """``apply`` with the places read here."""
    return apply(rows, places(conn, cs_id, at, league=league, season=season) if rows else {})


__all__ = ["VERSION", "Place", "apply", "official", "placed", "places", "reorder", "rulebook"]
