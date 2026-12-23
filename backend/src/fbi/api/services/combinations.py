"""The combinations of results of a match, as a table (IA-525; the owner, 23-dic-2026: «¿Quieres las combinaciones de tres o más partidos
como tabla en la ficha?» - «Si»; his second axis, 5.1: «Cuando corresponda, también debe calcular combinaciones de resultados de partidos
simultáneos»).

WHAT
----
Where a match is a side's LAST in its table and what it plays for also depends on other matches, the chronicle tells the case of ONE other
match in a sentence (IA-518: «necesita ganar y que Junior no gane a Tolima») and of more it said only «necesita otros resultados». Three or
more matches do not fit in a sentence: they are a table. For each open objective of the side and each result of its own, how many of which
rivals have to end behind it - counted, not listed: every combination that serves is one where enough of them do - and, of each rival, its
points and where each result of its match leaves it.

WHERE IT COMES FROM
-------------------
The scenarios engine (``fbi.competitions.scenarios.with_the_others``) counts it into its reading of the season; this service reads it from
THE VERY READING the match's packet took (``match_stakes.reading``), and the packet took it because it was made from the season as it stood
(``fbi.ai.match_stakes_store``). So the table and the chronicle rest on the same proofs, and the guards of the chronicle are this table's:
the objectives the engine has words for (``match_stakes.worded``), a calendar known to be whole (``story.calendar_whole``), nothing of a
place that depends on something outside the table. Names, crests and kick-offs are read now.

No probability is computed or told here, nor how many of the combinations serve: a share of them reads as a likelihood, and is not one.
Reads ``intel.scenario_readings``, ``core.teams`` and ``core.fixtures``; writes nothing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final, get_args

from fbi.ai import match_stakes
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.reading import (
    CombinationMatch,
    CombinationObjective,
    CombinationResult,
    CombinationRival,
    CombinationSide,
    MatchCombinations,
    ObjectiveCode,
    PhaseCode,
    ResultState,
    SideResult,
    Standing,
)
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import story
from fbi.api.services.competition_format import criterion_code
from fbi.competitions import rules as rl
from fbi.competitions import stake_words

SIDES: Final = ("home", "away")
CODES: Final[dict[str, ObjectiveCode]] = {
    "champion": "title", "promotion": "promotion", "promotion_direct": "promotion_direct", "relegation": "stay_up",
    "relegation_direct": "stay_up_direct", "next": "advance", "direct": "advance_direct", "playoff": "advance_playoff"}
"""The objectives with words (``match_stakes.worded``) as the page's codes: each is something to reach, so relegation is staying up."""
PHASES: Final[dict[str | None, PhaseCode]] = {p: p for p in get_args(PhaseCode)}
RESULTS: Final[tuple[tuple[SideResult, str], ...]] = (("win", "victoria"), ("draw", "empate"), ("loss", "derrota"))
"""A result of the side's, and the engine's word for it (``match_stakes.RESULTS``)."""
STATES: Final[dict[str, ResultState]] = {"conseguido": "in", "descartado": "out", "abierto": "others"}
STANDINGS: Final[dict[str, Standing]] = {"detras": "behind", "igualado": "level", "por_encima": "above"}

READING_SQL: Final = """
SELECT r.computed_at, t.value->'matches'->%(fixture)s AS match,
       (SELECT jsonb_agg(jsonb_build_object('team', x->'team', 'puntos', x->'puntos')) FROM jsonb_array_elements(t.value->'teams') x) AS teams
  FROM intel.scenario_readings r
 CROSS JOIN LATERAL jsonb_array_elements(r.reading->'tables') t
 WHERE r.id = %(reading)s AND t.value->>'key' = %(table)s
"""
TEAMS_SQL: Final = "SELECT id, name, provider_team_id, logo_url FROM core.teams WHERE id = ANY(%(ids)s)"
KICKOFFS_SQL: Final = "SELECT id, kickoff_at FROM core.fixtures WHERE id = ANY(%(ids)s)"
SEASON_SQL: Final = """
SELECT c.provider_league_id AS league, s.season FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
 WHERE f.id = %(fixture)s
"""


def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def open_aims(content: Mapping[str, Any], side: str) -> list[tuple[str, Mapping[str, Any]]]:
    """The objectives of a side a table can be given of, the tightest first, each with the key of its words: those still open in the last
    match it has left in the table, with some result of it that leaves them to the others. Empty where the calendar may not be whole
    (``story.calendar_whole``). Pure."""
    mine = _obj(_obj(content.get("match_stakes")).get(side))
    if mine.get("left") != 1 or not story.calendar_whole(content, side):
        return []
    found = [(key, a) for key, a in match_stakes.worded(mine) if a["now"] == "abierto"]
    return found if any(a[result] == "abierto" for _key, a in found for result, _name in RESULTS) else []


def _needs(row: Any, name: str) -> Mapping[str, Any] | None:
    """What the engine counted of the others for one result of the side (``con_los_demas``), when it is whole."""
    need = _obj(_obj(row).get("con_los_demas")).get(name)
    return need if isinstance(need, Mapping) and isinstance(need.get("rivales"), list) else None


def _objective(key: str, aim: Mapping[str, Any], row: Any, teams: Mapping[int, TeamRef], kickoffs: Mapping[int, datetime | None]
               ) -> CombinationObjective | None:
    """One objective with its three results; None when it has no words, or a club of it cannot be named. Pure."""
    target = match_stakes.target_of(aim)
    text = stake_words.objective(key, target)
    if text is None:
        return None
    results: list[CombinationResult] = []
    for result, name in RESULTS:
        state, need = STATES[str(aim[result])], _needs(row, name)
        if state != "others" or need is None or not need["rivales"]:
            # nobody's order with it is open and the place is: level on points with clubs that have finished
            results.append(CombinationResult(result=result, state="level" if state == "others" and need is not None else state))
            continue
        rivals: list[CombinationRival] = []
        for r in need["rivales"]:
            team, match, by = teams.get(int(r["team"])), _obj(r.get("partido")), _obj(r.get("si"))
            home, away = (teams.get(int(match.get(s) or 0)) for s in SIDES)
            if team is None or (match and (home is None or away is None)):
                return None
            rivals.append(CombinationRival(
                team=team, points=int(r["puntos"]), left=int(r["restantes"]),
                match=None if home is None or away is None else CombinationMatch(
                    fixture_id=int(match["fixture"]), home=home, away=away, kickoff_at=kickoffs.get(int(match["fixture"]))),
                if_wins=STANDINGS.get(str(by.get("victoria"))), if_draws=STANDINGS.get(str(by.get("empate"))),
                if_loses=STANDINGS.get(str(by.get("derrota"))), level_with=r.get("iguala_con"), above_with=r.get("pasa_con")))
        sure = bool(need["seguro"])  # without it no combination puts enough of them behind, and the number would name one that does not exist
        results.append(CombinationResult(result=result, state=state, points=int(need["puntos"]), behind=int(need["detras"]) if sure else None,
                                         not_above=int(need["sin_pasarlo"]), certain=sure, rivals=rivals))
    return CombinationObjective(code=CODES[key], phase=PHASES.get(target), within=int(aim["within"]), es=text[0], en=text[1], results=results)


def side_of(content: Mapping[str, Any], side: str, match: Any, points: Mapping[int, int], teams: Mapping[int, TeamRef],
            kickoffs: Mapping[int, datetime | None]) -> CombinationSide | None:
    """One side of the table, or None: no objective of it depends on the others, or the reading counted none of it. Pure."""
    mine, theirs = _obj(_obj(content.get("match_stakes")).get(side)), _obj(_obj(match).get(side))
    team = teams.get(int(mine.get("team") or 0))
    if team is None or team.id not in points or theirs.get("team") != team.id:
        return None
    rows = {int(o["terminar_entre_los"]): o for o in theirs.get("objetivos", []) if o.get("con_los_demas")}
    objectives = [o for key, aim in open_aims(content, side)
                  if (o := _objective(key, aim, rows.get(int(aim["within"])), teams, kickoffs)) is not None]
    if not any(r.rivals for o in objectives for r in o.results):
        return None
    return CombinationSide(team=team, place=mine.get("place"), place_shared=bool(mine.get("place_shared")), points=points[team.id],
                           objectives=objectives)


def named_in(content: Mapping[str, Any], match: Any) -> tuple[set[int], set[int]]:
    """The clubs and the matches a table names: the two sides, each rival and the sides of its match. Pure."""
    teams: set[int] = set()
    fixtures: set[int] = set()
    for side in SIDES:
        theirs = _obj(_obj(match).get(side))
        if not open_aims(content, side) or theirs.get("team") is None:
            continue
        teams.add(int(theirs["team"]))
        for o in theirs.get("objetivos", []):
            for _result, name in RESULTS:
                for r in (_needs(o, name) or {}).get("rivales", []):
                    teams.add(int(r["team"]))
                    if r.get("partido"):
                        teams |= {int(r["partido"]["home"]), int(r["partido"]["away"])}
                        fixtures.add(int(r["partido"]["fixture"]))
    return teams, fixtures


def ties_of(rules: rl.CompetitionRules, table: str) -> tuple[list[str], list[str]]:
    """The criteria for clubs level on points of a table of one phase (``tournament.phase`` and its group), in the codes of the «Formato»
    tab, and the list for two clubs alone. Pure."""
    ref = table.split(":", 1)[0]
    for t, p in rules.phases():
        if f"{t.key}.{p.key}" == ref and p.ranking is not None:
            return [criterion_code(x) for x in p.ranking.tiebreakers], [criterion_code(x) for x in p.ranking.tiebreakers_if_two or ()]
    return [], []


def match_combinations(conn: Conn, fixture_id: int, content: Mapping[str, Any]) -> MatchCombinations | None:
    """The table of a match from its packet's blocks (``content``), or None: nearly always, and without reading anything - no side plays
    its last match of a table with something open that the others decide too."""
    block = _obj(content.get("match_stakes"))
    if not isinstance(block.get("reading"), int) or not any(open_aims(content, s) for s in SIDES):
        return None
    row = fetch_one(conn, READING_SQL, {"reading": block["reading"], "table": str(block.get("table")), "fixture": str(fixture_id)})
    if row is None or row["match"] is None:
        return None
    ids, fixtures = named_in(content, row["match"])
    if not fixtures and len(ids) < 2:
        return None
    teams = {int(r["id"]): TeamRef(id=int(r["id"]), name=str(r["name"]), provider_team_id=int(r["provider_team_id"]), logo_url=r["logo_url"])
             for r in fetch_all(conn, TEAMS_SQL, {"ids": sorted(ids)})}
    kickoffs = {int(r["id"]): r["kickoff_at"] for r in fetch_all(conn, KICKOFFS_SQL, {"ids": sorted(fixtures)})}
    points = {int(r["team"]): int(r["puntos"]) for r in _rows(row["teams"])}
    home, away = (side_of(content, s, row["match"], points, teams, kickoffs) for s in SIDES)
    if home is None and away is None:
        return None
    season = fetch_one(conn, SEASON_SQL, {"fixture": fixture_id})
    answer = None if season is None else rl.rules_for(int(season["league"]), int(season["season"]))
    ties, of_two = ties_of(answer.rules, str(block["table"])) if isinstance(answer, rl.Coded) else ([], [])
    return MatchCombinations(computed_at=row["computed_at"], ties=ties, ties_of_two=of_two, home=home, away=away)


def _rows(x: Any) -> Sequence[Mapping[str, Any]]:
    return [r for r in x if isinstance(r, Mapping) and r.get("puntos") is not None] if isinstance(x, list) else []


__all__ = ["CODES", "match_combinations", "named_in", "open_aims", "side_of", "ties_of"]
