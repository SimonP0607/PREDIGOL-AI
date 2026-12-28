"""IA-618: A TABLE THE PROVIDER LEAVES UNOPENED, SHORT OF A CLUB OR WITHOUT WHAT A LEAGUE DECIDED, PUT RIGHT FROM THE SEASON'S OWN MATCHES.

On 28-dec-2026 four of the forty-three leagues that had just come in had a table no reader should be shown. Hong Kong's gave its eleven clubs no match and
no point with 53 matches played. Tunisia's had fifteen of its sixteen clubs: US Monastir was nowhere, and the sixth place was empty. Guatemala's counted
as the draw it was on the pitch a match its league had given to Mixco, and Greece's second division left Panserraikos third with the four points it had
been taken in October: it was seventh.

The provider's snapshot is stored as it came, always. After it goes ONE MORE, in these three cases and no other:

* UNOPENED  every row counts nothing though matches of the season have been played. With an active rulebook whose only ranked phase is of those very clubs,
            the table it gives (``fbi.competitions.season_tables``, the function the daily check compares with every table the provider does give), under
            the provider's own label. Without a rulebook nothing is made up: the order of level clubs is the regulation's. A season of two tournaments is
            left alone: the table of the second, not begun, has every right to count nothing.
* SHORT     the places of the season's only table skip some number, and as many clubs that have played are not in it. Each gets a row with what its matches
            say, in the place left empty; every other row is the provider's, untouched. Only while the rows it does give say what the matches say
            (``AGREE``) and the new ones keep its order of points: a table that counts something else is not ours to complete.
* DECIDED   a result or some points were decided off the pitch, the document is on file (``config/rules/<league>/decisions/<season>.yaml``) and the table does
            not count it. With an active rulebook the table is the one it gives, as long as the only clubs whose figures change are those of the decisions;
            without one only points can be taken or given, to a club whose row still says all its results gave it, and it goes to the place its points and
            its goals leave it. The words the provider writes belong to a place, and stay in it.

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
from fbi.competitions import table_check as tc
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
GROUP: Final = '"group"'
Row = dict[str, Any]

WHY: Final[dict[str, str]] = {
    "unopened": "the provider's table counts nothing though matches have been played",
    "short": "the provider's table leaves out clubs that have played, and their places empty",
    "decided": "the provider's table does not count what the league decided off the pitch"}


@dataclass(frozen=True, slots=True)
class Righted:
    """The table to write and why the provider's was not one."""

    why: str
    rows: tuple[Row, ...]
    ours: tuple[int, ...]
    """The provider's ids of the clubs whose figures are ours."""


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
    return {**dict.fromkeys(STANDING_COLUMNS), "provider_team_id": team, GROUP: group}


def suspect(given: Sequence[Row]) -> Literal["unopened", "short"] | None:
    """What the provider's newest table of a season looks like by itself: one that counts nothing, one whose places skip a number, or a table. A season of
    several tables is never looked at: a group not begun counts nothing, and the places of each start again. Pure."""
    if not given or len({r[GROUP] for r in given}) != 1:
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
    rows = [{**_blank(int(x["team"]), given[0][GROUP]), **said.get(int(x["team"]), nothing), "rank": place, "points": int(x["points"])}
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
    added = [{**_blank(t, given[0][GROUP]), **said[t], "rank": place} for t, place in zip(missing, empty, strict=True)]
    rows = sorted([*map(dict, given), *added], key=lambda r: int(r["rank"]))
    if any(int(a["points"]) < int(b["points"]) for a, b in pairwise(rows)):
        return None
    return Righted("short", tuple(rows), tuple(missing))


def _placed(rows: Sequence[Row], order: Sequence[int], figures: Mapping[int, Mapping[str, Any]]) -> list[Row]:
    """The rows of one table in ``order``, some with other figures, and the words of each place where they were."""
    words = {int(r["rank"]): r["description"] for r in rows}
    of = {int(r["provider_team_id"]): r for r in rows}
    return [{**of[t], **figures.get(t, {}), "rank": place, "description": words.get(place)} for place, t in enumerate(order, start=1)]


def _by_the_rules(given: Sequence[Row], matches: Sequence[st.Match], season: int, rules: rl.CompetitionRules, decisions: Mapping[int, st.Decisions]
                  ) -> dict[str, list[Row]]:
    """The tables the rulebook gives otherwise than the provider, only for what is on file, by the provider's label."""
    d = decisions[season]
    named = {a.team for a in d.adjustments} | {t for x in d.decisions for t in (x.home, x.away)}
    tables: dict[str, list[Row]] = {}
    for r in given:
        tables.setdefault(str(r[GROUP]), []).append(r)
    provider = {label: [{"team": int(r["provider_team_id"]), **{k: int(r[k]) for k in ("rank", *tc.FIGURES)}} for r in rows] for label, rows in tables.items()}
    ranked = {f"{t.key}.{p.key}" for t, p in rules.phases()}
    found = [c for c in tc.check(rules, season, matches, provider, decisions=decisions) if c.table.partition(":")[0] in ranked]
    settled = st.apply_decisions([m for m in matches if m.season == season], decisions).matches
    out: dict[str, list[Row]] = {}
    for c in found:
        clubs = {int(x["team"]) for x in c.differences}
        if not clubs or c.computed is None or not clubs <= named or sum(x.provider_table == c.provider_table for x in found) != 1:
            continue
        if any(x["provider"][0] != x["computed"][0] for x in c.differences):
            continue  # another number of matches: something else is not counted
        mine = {int(x["team"]): x for x in c.computed.rows}
        first = {t: min(i for i, x in enumerate(c.computed.rows) if int(x["team"]) in (t, *map(int, mine[t]["shared_with"]))) for t in mine}
        theirs = {int(r["provider_team_id"]): int(r["rank"]) for r in tables[c.provider_table]}
        said = tallies([m for m in settled if m.fixture in c.computed.fixtures])
        figures = {t: {**said[t], "points": int(mine[t]["points"])} for t in clubs}
        out[c.provider_table] = _placed(tables[c.provider_table], sorted(mine, key=lambda t: (first[t], theirs[t])), figures)
    return out


def _by_the_points(given: Sequence[Row], matches: Sequence[st.Match], season: int, decisions: Mapping[int, st.Decisions]) -> list[Row] | None:
    """The only table of a season with no rulebook, with the points on file taken from (or given to) the clubs whose row still has all their results gave."""
    if len({r[GROUP] for r in given}) != 1:
        return None
    changed: dict[int, dict[str, Any]] = {}
    for a in decisions[season].adjustments:
        r = next((x for x in given if int(x["provider_team_id"]) == a.team), None)
        own = [m for m in matches if m.season == season and m.counts and a.team in (m.home, m.away)]
        if r is None or len(own) < int(r["played"]) or not r["played"]:
            return None
        if tallies(own[:int(r["played"])])[a.team]["points"] == r["points"]:
            changed[a.team] = {"points": int(changed.get(a.team, r)["points"]) + a.points}
    if not changed:
        return None

    def worth(r: Mapping[str, Any]) -> tuple[int, int, int]:
        return int(r["points"]), int(r["goals_for"]) - int(r["goals_against"]), int(r["goals_for"])

    order = [r for r in sorted(given, key=lambda r: int(r["rank"])) if int(r["provider_team_id"]) not in changed]
    for r in sorted((r for r in given if int(r["provider_team_id"]) in changed), key=lambda r: worth({**r, **changed[int(r["provider_team_id"])]}), reverse=True):
        now = {**r, **changed[int(r["provider_team_id"])]}
        order.insert(sum(worth(x) > worth(now) for x in order), now)
    return _placed(given, [int(r["provider_team_id"]) for r in order], changed)


def _decided(given: Sequence[Row], matches: Sequence[st.Match], season: int, rules: rl.CompetitionRules | None, decisions: Mapping[int, st.Decisions]
             ) -> Righted | None:
    if season not in decisions or not given or any(r["rank"] is None or r["played"] is None for r in given):
        return None
    if rules is None:
        points = _by_the_points(given, matches, season, decisions)
        tables = {} if points is None else {str(given[0][GROUP]): points}
    else:
        tables = _by_the_rules(given, matches, season, rules, decisions)
    if not tables:
        return None
    before = {(str(r[GROUP]), int(r["provider_team_id"])): tuple(r[k] for k in NUMBERS[1:]) for r in given}
    rows = [*(r for r in given if str(r[GROUP]) not in tables), *(r for label in sorted(tables) for r in tables[label])]
    ours = {int(r["provider_team_id"]) for r in rows if tuple(r[k] for k in NUMBERS[1:]) != before[(str(r[GROUP]), int(r["provider_team_id"]))]}
    return Righted("decided", tuple(rows), tuple(sorted(ours)))


def righted(given: Sequence[Row], matches: Sequence[st.Match], *, season: int, rules: rl.CompetitionRules | None,
            decisions: Mapping[int, st.Decisions] | None = None) -> Righted | None:
    """The season's table when the provider's (``given``, its newest) is unopened, short or without what was decided off the pitch; None when it is a table,
    or when what is missing cannot be said from the matches (in the order they were played) and the documents on file. Pure."""
    why, decisions = suspect(given), decisions or {}
    if why is None:
        return _decided(given, matches, season, rules, decisions)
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
    def told(of: Sequence[Row]) -> set[tuple[Any, ...]]:
        return {(str(r[GROUP]), int(r["provider_team_id"]), *(int(r[k]) for k in NUMBERS)) for r in of}

    return told(rows) == told(last)


def read(conn: psycopg.Connection[Any], cs_id: int, *, league: int, season: int) -> tuple[Righted | None, bool]:
    """What a season's table should say, and whether the last snapshot already says it (reading only)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": True})
        given = [_quoted(r) for r in cur.fetchall()]
        decisions = st.load_decisions(league)
        if suspect(given) is None and season not in decisions:
            return None, False
        cur.execute(MATCHES_SQL, {"cs": cs_id})
        matches = [st.Match(season=season, fixture=int(r["fixture"]), round=r["round"], status=str(r["status_short"]), home=int(r["home"]),
                            away=int(r["away"]), home_goals=r["goals_home"], away_goals=r["goals_away"], pen_home=r["pen_home"],
                            pen_away=r["pen_away"]) for r in cur.fetchall()]
        answer = rl.rules_for(league, season)
        found = righted(given, matches, season=season, rules=answer.rules if isinstance(answer, rl.Coded) else None, decisions=decisions)
        if found is None:
            return None, False
        cur.execute(ROWS_SQL, {"cs": cs_id, "given": False})
        return found, _same(found.rows, [_quoted(r) for r in cur.fetchall()])


def _quoted(r: Mapping[str, Any]) -> Row:
    """A row by the names of ``STANDING_COLUMNS`` (the column ``group`` is a reserved word)."""
    return {(GROUP if k == "group" else k): v for k, v in r.items()}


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
        (RULE, cs_id, league, {"unopened": "no match counted", "short": f"{len(found.rows) - len(found.ours)} rows"}.get(found.why, "without the decision"),
         f"{len(found.rows)} rows at {moment.isoformat()}, {len(found.ours)} from the season's matches", WHY[found.why],
         f"league={league} season={season} clubs={','.join(map(str, found.ours[:30]))}; the provider's snapshot is kept as it came"))
    log.info("standings.from_the_matches", league=league, season=season, why=found.why, rows=len(found.rows), ours=len(found.ours))
    return found


__all__ = ["AGREE", "MATCHES_SQL", "NUMBERS", "ROWS_SQL", "RULE", "SEASONS_SQL", "Righted", "complete", "read", "righted", "suspect", "tallies"]
