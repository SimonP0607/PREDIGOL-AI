"""IA-514: the table of a season the provider gives none of, from its matches and its rulebook. The matches are production's of 22-dec-2026; the
points and the order, the published ones: the EFL Trophy's by Sky and Football Web Pages, the Scottish League Cup's by Betfred over the SPFL's
draw, the women's league of Colombia by Publimetro, Claro Sports and Vanguardia."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fbi.api.services import computed_standings as own
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st

SAVED = json.loads((Path(__file__).parents[1] / "fixtures" / "competitions" / "ia514_no_provider_table.json").read_text(encoding="utf-8"))["leagues"]

EFL_TROPHY = {
    "Group North - Group A": "Accrington ST 7, Sheffield Wednesday 6, Salford City 4, Sunderland U21 1",
    "Group North - Group B": "Wigan 9, Blackpool 5, Crewe 4, Aston Villa U21 0",
    "Group North - Group C": "Bradford 9, Newcastle United U21 6, Rotherham 2, York 1",
    "Group North - Group D": "Chesterfield 8, Port Vale 7, Manchester City U21 3, Mansfield Town 0",
    "Group North - Group E": "Stockport County 8, Tranmere 7, Shrewsbury 3, Everton U21 0",
    "Group North - Group F": "Notts County 9, Nottingham Forest U21 5, Burton Albion 3, Grimsby 1",
    "Group North - Group G": "Fleetwood Town 6, Oldham 6, Barnsley 3, Leeds United U21 3",
    "Group North - Group H": "Huddersfield 9, Doncaster 6, Liverpool U21 2, Rochdale 1",
    "Group South - Group A": "Oxford United 7, Exeter City 6, Cheltenham 4, Tottenham Hotspur U21 1",
    "Group South - Group B": "Stevenage 8, Leicester 6, Walsall 3, Fulham U21 1",
    "Group South - Group C": "Wycombe 7, Chelsea U21 5, Reading 3, Bristol Rovers 3",
    "Group South - Group D": "Luton 8, Peterborough 6, Colchester 3, Ipswich Town U21 1",
    "Group South - Group E": "Plymouth 8, Crystal Palace U21 6, Newport County 4, Swindon Town 0",
    "Group South - Group F": "Barnet 8, Arsenal U21 6, AFC Wimbledon 2, Leyton Orient 2",
    "Group South - Group G": "Cambridge United 9, Gillingham 6, Brighton U21 3, Northampton 0",
    "Group South - Group H": "Milton Keynes Dons 9, Brentford U21 6, Crawley Town 3, Bromley 0",
}
LEAGUE_CUP = {
    "Group A": "Aberdeen 12, Queen's Park 9, Kelty Hearts 5, Queen of the South 4, Brora Rangers 0",
    "Group B": "Dundee Utd 9, Montrose 9, Arbroath 6, Stirling Albion 3, Spartans 3",
    "Group C": "ST Mirren 9, Dunfermline 9, East Kilbride 6, Dumbarton 3, Cove Rangers 3",
    "Group D": "Ross County 11, Dundee 10, Clyde 6, Airdrie United 3, Annan Athletic 0",
    "Group E": "Stenhousemuir 10, Partick 9, Livingston 8, Forfar Athletic 3, Brechin 0",
    "Group F": "Inverness CT 11, East Fife 9, ST Johnstone 7, Linlithgow Rose 3, Morton 0",
    "Group G": "Ayr Utd 12, Falkirk 7, Edinburgh City 6, Alloa Athletic 4, Stranraer 1",
    "Group H": "Kilmarnock 9, Hamilton Academical 8, Raith Rovers 8, Peterhead 5, Elgin City 0",
}


def computed(league: int, *, with_places: bool = False, matches: int | None = None) -> list[own.Own]:
    saved = SAVED[str(league)]
    answer = rl.rules_for(league, saved["season"])
    assert isinstance(answer, rl.Coded)
    ms = [st.Match(season=saved["season"], fixture=m[0], round=m[1], status=m[2], home=m[3], away=m[4], home_goals=m[5], away_goals=m[6],
                   pen_home=m[7], pen_away=m[8]) for m in saved["matches"][:matches]]
    clubs: dict[int, dict[str, Any]] = {int(k): {"id": 10_000 + int(k), "name": v, "logo_url": f"{k}.png"} for k, v in saved["clubs"].items()}
    return own.tables(answer.rules, saved["season"], ms, clubs, decisions=st.load_decisions(league), with_places=with_places)


def told(table: Any) -> str:
    return ", ".join(f"{r.team} {r.points}" for r in table.rows)


@pytest.mark.parametrize(("league", "published"), [(46, EFL_TROPHY), (185, LEAGUE_CUP)])
def test_the_groups_have_the_published_points_and_the_draw_s_names(league: int, published: dict[str, str]) -> None:
    got = computed(league)
    assert {x.table.label: told(x.table) for x in got} == published
    assert [x.table.label for x in got] == list(published), "in the order of their names"
    assert {x.table.kind for x in got} == {"group"} and all(x.stage == x.table.stage for x in got)
    assert all(r.home is None and r.away is None for x in got for r in x.table.rows), "a shoot-out's point is of no side's three and one"


def test_the_women_s_league_of_colombia_as_it_was_told() -> None:
    phase, a, b = computed(712)
    assert (phase.stage, phase.table.label, phase.table.kind, len(phase.table.rows)) == ("Regular Season", "Regular Season", "full", 16)
    assert told(phase.table).startswith("Atlético Nacional W 39, Deportivo Cali W 38, Millonarios W 35, América de Cali W 35, La Equidad W ")
    assert [r.team for r in phase.table.rows][5:9] == ["Santa Fe W", "Internacional Palmira W", "Orsomarso W", "Independiente Medellín W"]
    assert [r.zone for r in phase.table.rows] == ["playoff"] * 8 + [None] * 8 and phase.table.zones_reviewed
    # the provider files the cuadrangulares as «Promotion Group»: they give no promotion
    assert {(x.stage, x.table.stage) for x in (a, b)} == {("Promotion Group", "Quadrangular")}
    assert (a.table.label, told(a.table)) == ("Group A", "Millonarios W 12, Atlético Nacional W 9, Internacional Palmira W 7, La Equidad W 5")
    assert (b.table.label, told(b.table)) == ("Group B", "Deportivo Cali W 11, Santa Fe W 11, América de Cali W 10, Orsomarso W 1")
    assert [r.rank for r in b.table.rows] == [1, 2, 3, 4], "level on 11, the 2nd of Fase I goes before (art. 9)"


def test_each_club_carries_its_own_row_and_its_games_at_home_and_away() -> None:
    first = computed(712)[0].table.rows[0]
    assert (first.team_id, first.team_logo, first.goals_diff) == (25_722, "15722.png", 25)
    for x in computed(712):
        for r in x.table.rows:
            assert r.home is not None and r.away is not None
            assert (r.home.played + r.away.played, r.home.wins + r.away.wins, r.home.draws + r.away.draws) == (r.played, r.wins, r.draws)
            assert (r.home.goals_for + r.away.goals_for, r.home.goals_against + r.away.goals_against) == (r.goals_for, r.goals_against)


def test_a_season_under_way_has_the_table_of_what_it_has_played() -> None:
    tables = computed(712, matches=24)
    assert [x.stage for x in tables] == ["Regular Season"] and sum(r.played for r in tables[0].table.rows) == 48


def test_a_conditional_place_marks_nobody_and_a_place_is_told_only_when_the_places_are() -> None:
    reading = st.TableReading("cup.groups:1", "Cup", "group", True, [], zones=[
        {"kind": "next_phase", "teams": [1], "state": "definitivo"}, {"kind": "next_phase", "teams": [2], "state": "condicional"},
        {"kind": "eliminated", "teams": [3], "state": "definitivo"}, {"kind": "relegation", "teams": [4], "state": "provisional"},
        {"kind": "promotion", "teams": [1], "state": "definitivo"}])
    assert own.zones_of(reading, with_places=False) == {1: ("promotion", None), 4: ("relegation", None)}
    assert own.zones_of(reading, with_places=True) == {1: ("promotion", "promotion"), 4: ("relegation", "relegation")}


def test_the_names_of_the_groups_are_whole_or_the_file_is_refused() -> None:
    answer = rl.rules_for(712, 2026)
    assert isinstance(answer, rl.Coded)
    phase = next(p for _t, p in answer.rules.phases() if p.key == "cuadrangulares")
    for names in ({"Group A": 15722}, {"Group A": 15722, "Group B": 15722}):
        with pytest.raises(ValueError, match="group_names"):
            rl.Phase.model_validate({**phase.model_dump(by_alias=True), "group_names": names})
