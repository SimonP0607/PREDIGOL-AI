"""IA-490: the points a disciplinary body takes from (or gives to) a club count in its phase's table - the Championship's Southampton
(-4), Serie B's Juve Stabia (-2 and -2) and the Pro League's Anderlecht (-1) of 2026/27, from their decisions files."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st


def match(fixture: int, home: int, away: int, hg: int, ag: int) -> st.Match:
    return st.Match(season=2026, fixture=fixture, round="Regular Season - 1", status="FT", home=home, away=away, home_goals=hg,
                    away_goals=ag)


def adjustment(team: int, points: int, phase: str = "season.league") -> st.Adjustment:
    return st.Adjustment(team=team, points=points, phase=phase, source="https://example.org/decision", decided_on=date(2026, 5, 19),
                         evidence="a decision of the disciplinary body, read on its page")


def decisions(*adj: st.Adjustment, league: int = 40) -> dict[int, st.Decisions]:
    return {2026: st.Decisions.model_validate({"schema": "competition-decisions/1", "league_id": league, "season": 2026,
                                               "adjustments": [a.model_dump() for a in adj]})}


CHAMPIONSHIP = rl.Library.read().rules_for(40, 2026)


def test_the_three_decisions_files_hold_and_their_rules_are_coded() -> None:
    for league, points in ((40, -4), (136, -4), (144, -1)):
        found = st.load_decisions(league)[2026]
        assert sum(a.points for a in found.adjustments) == points and all(a.source.startswith("https://") for a in found.adjustments)
        assert isinstance(rl.rules_for(league, 2026), rl.Coded)


def test_a_deduction_counts_in_the_points_and_moves_the_club_down() -> None:
    assert isinstance(CHAMPIONSHIP, rl.Coded)
    ms = [match(1, 1, 2, 1, 0), match(2, 3, 4, 2, 0), match(3, 2, 3, 0, 0), match(4, 4, 1, 0, 0)]
    plain = st.compute(CHAMPIONSHIP.rules, 2026, ms)
    rows = {r["team"]: r for r in plain.phases[0].rows}
    assert rows[1]["points"] == 4 and rows[1]["position"] <= 2
    taken = st.compute(CHAMPIONSHIP.rules, 2026, ms, decisions=decisions(adjustment(1, -4)))
    rows = {r["team"]: r for r in taken.phases[0].rows}
    assert rows[1]["points"] == 0 and rows[1]["position"] == 4, "four points fewer: last"
    assert rows[1]["played"] == 2 and rows[1]["wins"] == 1, "its results stay as they were"
    assert taken.decisions.adjustments[0]["points"] == -4 and taken.as_json()["decisions"]["adjustments"]
    assert taken.decisions.unverified == 0 and taken.phases[0].unverified_decisions == 0, (
        "the reader's note speaks of results decided off the pitch: a deduction is no result")


def test_an_adjustment_of_a_phase_the_rules_do_not_have_or_of_a_club_that_does_not_play_is_said_and_not_applied() -> None:
    assert isinstance(CHAMPIONSHIP, rl.Coded)
    ms = [match(1, 1, 2, 1, 0)]
    r = st.compute(CHAMPIONSHIP.rules, 2026, ms, decisions=decisions(adjustment(1, -4, phase="season.nowhere"), adjustment(99, -2)))
    assert not r.decisions.adjustments
    assert any("no phase season.nowhere" in p for p in r.decisions.problems)
    assert any("plays no match" in p for p in r.decisions.problems)
    assert {x["team"]: x["points"] for x in r.phases[0].rows} == {1: 3, 2: 0}


@pytest.mark.parametrize("points", [0, 61, -61])
def test_an_adjustment_adds_or_takes_some_points(points: int) -> None:
    with pytest.raises(ValueError):
        adjustment(1, points)


def test_a_file_of_another_league_or_season_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "40_x" / "decisions"
    folder.mkdir(parents=True)
    (folder / "2026.yaml").write_text("schema: competition-decisions/1\nleague_id: 41\nseason: 2026\n", encoding="utf-8")
    with pytest.raises(rl.RulesError):
        st.load_decisions(40, root=tmp_path)
