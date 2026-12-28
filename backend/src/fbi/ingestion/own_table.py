"""IA-618: A TABLE THE PROVIDER LEAVES UNOPENED, OR SHORT OF A CLUB, PUT RIGHT FROM THE SEASON'S OWN MATCHES.

On 28-dec-2026 two of the forty-three leagues that had just come in had a table no reader should be shown. Hong Kong's gave its eleven clubs no match and
no point with 53 matches played. Tunisia's had fifteen of its sixteen clubs: US Monastir was nowhere, and the sixth place was empty.

The provider's snapshot is stored as it came, always. After it goes ONE MORE, made of what the season's matches say, in these two cases and no other:

* UNOPENED  every row counts nothing though matches of the season have been played. With an active rulebook whose only ranked phase is of those very clubs,
            the table it gives (``fbi.competitions.season_tables``, the function the daily check compares with every table the provider does give), under
            the provider's own label. Without a rulebook nothing is made up: the order of level clubs is the regulation's. A season of two tournaments is
            left alone: the table of the second, not begun, has every right to count nothing.
* SHORT     the places of the season's only table skip some number, and as many clubs that have played are not in it. Each gets a row with what its matches
            say, in the place left empty; every other row is the provider's, untouched. Only while the rows it does give say what the matches say
            (``AGREE``) and the new ones keep its order of points: a table that counts something else is not ours to complete.

A snapshot is never edited: the newest one is read, by the page, the chronicle and the stakes alike, so they all say the same. The rows of ours carry no
``payload_hash`` - no payload says them - and each time they are written there is a row of ``audit.data_repairs`` (``RULE``). Nothing is written while the
last snapshot already says it, and the provider's takes over the moment it gives a whole one. No request is made.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions.phases import stage_of
from fbi.core.logging import get_logger
from fbi.ingestion.details import STANDING_COLUMNS, STANDING_SPLIT

log = get_logger(__name__)

RULE: Final = "standings_from_the_matches"
AGREE: Final = 0.8
"""How many of the clubs a short table does give must have the points and the matches their results say, for the missing ones to be added."""
AFTER: Final = timedelta(seconds=1)
"""How long after the provider's answer ours is dated: the newest snapshot is the one everybody reads."""
FORM: Final = 5
"""The last results of a club, newest first, as the provider writes them."""

ROWS_SQL: Final = f"""
SELECT {', '.join('s.' + c for c in STANDING_COLUMNS)}, t.provider_team_id
  FROM core.standings s JOIN core.teams t ON t.id = s.team_id
 WHERE s.competition_season_id = %(cs)s AND s.snapshot_at = (
       SELECT max(x.snapshot_at) FROM core.standings x WHERE x.competition_season_id = %(cs)s AND (NOT %(given)s OR x.payload_hash IS NOT NULL))
 ORDER BY s.rank, s.team_id
"""
"""The newest snapshot of a season; ``given``: the newest the provider sent."""

MATCHES_SQL: Final = """
SELECT f.provider_fixture_id AS fixture, f.round, f.status_short, th.provider_team_id AS home, ta.provider_team_id AS away,
       r.goals_home, r.goals_away, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.competition_season_id = %(cs)s
 ORDER BY f.kickoff_at, f.id
"""

SEASONS_SQL: Final = """
SELECT cs.id, c.provider_league_id AS league, cs.season, c.name, c.country
  FROM core.competition_seasons cs JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND cs.is_current AND c.provider_league_id IS NOT NULL
   AND EXISTS (SELECT 1 FROM core.standings s WHERE s.competition_season_id = cs.id)
   AND EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished')
 ORDER BY c.provider_league_id
"""
"""The seasons in play that have a table and a match played: what the script goes through."""

NUMBERS: Final = ("rank", "points", "played", "wins", "draws", "losses", "goals_for", "goals_against")
Row = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Righted:
    """The table to write and why the provider's was not one."""

    why: str
    rows: tuple[Row, ...]
    added: tuple[int, ...]
    """The provider's ids of the clubs whose row is ours."""


def tallies(matches: Sequence[st.Match]) -> dict[int, Row]:
    """Each club's row as its matches say it, at home and away too; three points a win and one a draw. ``matches`` in the order they were played. Pure."""
    seen: dict[int, dict[str, Counter[str]]] = {}
    letters: dict[int, list[str]] = {}
    for m in matches:
        if not m.counts or m.home_goals is None or m.away_goals is None:
            continue
        for team, side, scored, against in ((m.home, "home", m.home_goals, m.away_goals), (m.away, "away", m.away_goals, m.home_goals)):
            n = seen.setdefault(team, {"home": Counter(), "away": Counter()})[side]
            how = "wins" if scored > against else "losses" if scored < against else "draws"
            letters.setdefault(team, []).append(how[0].upper())
            n["played"] += 1
            n[how] += 1
            n["goals_for"] += scored
            n["goals_against"] += against
    out: dict[int, Row] = {}
    for team, sides in seen.items():
        whole = sides["home"] + sides["away"]
        out[team] = {**{k: whole[k] for k in STANDING_SPLIT}, "points": 3 * whole["wins"] + whole["draws"],
                     "goals_diff": whole["goals_for"] - whole["goals_against"], "form": "".join(reversed(letters[team][-FORM:])),
                     **{f"{side}_{k}": n[k] for side, n in sides.items() for k in STANDING_SPLIT}}
    return out


def _blank(team: int, group: str | None) -> Row:
    return {**dict.fromkeys(STANDING_COLUMNS), "provider_team_id": team, '"group"': group}


def suspect(given: Sequence[Row]) -> Literal["unopened", "short"] | None:
    """What the provider's newest table of a season looks like by itself: one that counts nothing, one whose places skip a number, or a table. A season of
    several tables is never looked at: a group not begun counts nothing, and the places of each start again. Pure."""
    if not given or len({r['"group"'] for r in given}) != 1:
        return None
    if all(not r["played"] and not r["points"] for r in given):
        return "unopened"
    ranks = {int(r["rank"]) for r in given}
    return "short" if len(ranks) == len(given) and max(ranks) > len(given) else None


def _opened(given: Sequence[Row], said: Mapping[int, Row], reading: st.Reading) -> Righted | None:
    clubs = {int(r["provider_team_id"]) for r in given}
    phase = next((p for p in reading.phases if {int(x["team"]) for x in p.rows} == clubs), None)
    if phase is None or len(reading.phases) != 1:
        return None
    nothing: Row = {**dict.fromkeys((*STANDING_SPLIT, "goals_diff"), 0), "form": None}
    rows = [{**_blank(int(x["team"]), given[0]['"group"']), **said.get(int(x["team"]), nothing), "rank": place, "points": int(x["points"])}
            for place, x in enumerate(phase.rows, start=1)]
    return Righted("unopened", tuple(rows), tuple(sorted(clubs)))


def _completed(given: Sequence[Row], said: Mapping[int, Row]) -> Righted | None:
    ranks = {int(r["rank"]) for r in given}
    empty = sorted(set(range(1, max(ranks))) - ranks)
    absent = set(said) - {int(r["provider_team_id"]) for r in given}
    agree = sum((r["points"], r["played"]) == (x["points"], x["played"]) for r in given if (x := said.get(int(r["provider_team_id"]))) is not None)
    if len(empty) != len(absent) or agree < AGREE * len(given):
        return None
    missing = sorted(absent, key=lambda t: (-said[t]["points"], -said[t]["goals_diff"], -said[t]["goals_for"], t))
    added = [{**_blank(t, given[0]['"group"']), **said[t], "rank": place} for t, place in zip(missing, empty, strict=True)]
    rows = sorted([*map(dict, given), *added], key=lambda r: int(r["rank"]))
    if any(int(a["points"]) < int(b["points"]) for a, b in pairwise(rows)):
        return None
    return Righted("short", tuple(rows), tuple(missing))


def righted(given: Sequence[Row], matches: Sequence[st.Match], *, season: int, rules: rl.CompetitionRules | None,
            decisions: Mapping[int, st.Decisions] | None = None) -> Righted | None:
    """The season's table when the provider's (``given``, its newest) is unopened or short; None when it is a table, or when what is missing cannot be
    said from the matches (in the order they were played). Pure."""
    why, decisions = suspect(given), decisions or {}
    if why is None:
        return None
    played = [m for m in st.apply_decisions([m for m in matches if m.season == season], decisions).matches if m.counts]
    said = tallies(played)
    if not said or len({stage_of(m.round) for m in played}) != 1:
        return None
    if why == "short":
        return _completed(given, said)
    if rules is None or sum(p.ranking is not None for _t, p in rules.phases()) != 1:
        return None
    return _opened(given, said, st.compute(rules, season, matches, decisions=decisions))


def _same(rows: Sequence[Row], last: Sequence[Row]) -> bool:
    def told(of: Sequence[Row]) -> set[tuple[int, ...]]:
        return {(int(r["provider_team_id"]), *(int(r[k]) for k in NUMBERS)) for r in of}

    return told(rows) == told(last)


def read(conn: psycopg.Connection[Any], cs_id: int, *, league: int, season: int) -> tuple[Righted | None, bool]:
    """What a season's table should say, and whether the last snapshot already says it (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": True})
        given = [_quoted(r) for r in cur.fetchall()]
        if suspect(given) is None:
            return None, False
        cur.execute(MATCHES_SQL, {"cs": cs_id})
        matches = [st.Match(season=season, fixture=int(r["fixture"]), round=r["round"], status=str(r["status_short"]), home=int(r["home"]),
                            away=int(r["away"]), home_goals=r["goals_home"], away_goals=r["goals_away"], pen_home=r["pen_home"],
                            pen_away=r["pen_away"]) for r in cur.fetchall()]
        answer = rl.rules_for(league, season)
        found = righted(given, matches, season=season, rules=answer.rules if isinstance(answer, rl.Coded) else None,
                        decisions=st.load_decisions(league))
        if found is None:
            return None, False
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": False})
        return found, _same(found.rows, [_quoted(r) for r in cur.fetchall()])


def _quoted(r: Mapping[str, Any]) -> Row:
    """A row by the names of ``STANDING_COLUMNS`` (the column ``group`` is a reserved word)."""
    return {('"group"' if k == "group" else k): v for k, v in r.items()}


def complete(conn: psycopg.Connection[Any], cs_id: int, *, league: int, season: int, at: datetime) -> Righted | None:
    """After the provider's table of a season was asked for at ``at``: one snapshot more when it is not one. None when there was nothing to put right or it
    already is. The caller commits."""
    found, told = read(conn, cs_id, league=league, season=season)
    if found is None or told:
        return None
    moment = at + AFTER
    clubs = [int(r["provider_team_id"]) for r in found.rows]
    ids = {int(p): int(i) for p, i in conn.execute("SELECT provider_team_id, id FROM core.teams WHERE provider_team_id = ANY(%s)", (clubs,)).fetchall()}
    marks = ", ".join(["%s"] * len(STANDING_COLUMNS))
    for r in found.rows:
        row = {**r, "competition_season_id": cs_id, "team_id": ids[int(r["provider_team_id"])], "snapshot_at": moment, "payload_hash": None}
        conn.execute(f"INSERT INTO core.standings ({', '.join(STANDING_COLUMNS)}) VALUES ({marks}) ON CONFLICT DO NOTHING",
                     tuple(row[c] for c in STANDING_COLUMNS))
    conn.execute(
        "INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason, evidence) "
        "VALUES (%s, 'core.standings', %s, %s, 'newest snapshot', %s, %s, %s, %s)",
        (RULE, cs_id, league, "no match counted" if found.why == "unopened" else f"{len(found.rows) - len(found.added)} rows",
         f"{len(found.rows)} rows at {moment.isoformat()}, {len(found.added)} from the season's matches",
         "the provider's table counts nothing though matches have been played" if found.why == "unopened" else
         "the provider's table leaves out clubs that have played, and their places empty",
         f"league={league} season={season} clubs={','.join(map(str, found.added[:30]))}; the provider's snapshot is kept as it came"))
    log.info("standings.from_the_matches", league=league, season=season, why=found.why, rows=len(found.rows), ours=len(found.added))
    return found


__all__ = ["AGREE", "MATCHES_SQL", "NUMBERS", "ROWS_SQL", "RULE", "SEASONS_SQL", "Righted", "complete", "read", "righted", "suspect", "tallies"]
