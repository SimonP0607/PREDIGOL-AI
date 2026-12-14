"""IA-370 (UX, 13-dic-2026, with the places on): the reading gives the distances the chronicle tells, with the same rules
(``fbi.narrative.job.side_table``): up to nine points, never across the table, the margin over relegation of a side in no zone up to six,
to the title zone only the leader's distance. UX saw «Gaziantep FK (17.º) está en puestos de descenso directo» beside «Gaziantep FK
está a 21 puntos de los puestos de Conference League»: in the key figures, «21 a Conference League» was its only distance to a zone."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import reading, story
from fbi.narrative import job

CL_LP, CL_Q = "Promotion - Champions League (League phase)", "Promotion - Champions League (Qualification)"
EL_Q, ECL_Q = "Promotion - Europa League (Qualification)", "Promotion - Conference League (Qualification)"
REL = "Relegation - 1. Lig"
POINTS = [38, 34, 30, 29, 27, 27, 24, 24, 23, 22, 19, 18, 16, 14, 13, 13, 8, 6]
SUPER_LIG = [(rank, 600 + rank, pts, 15,
              CL_LP if rank == 1 else CL_Q if rank == 2 else EL_Q if rank == 3 else ECL_Q if rank == 4 else REL if rank >= 16 else None)
             for rank, pts in enumerate(POINTS, start=1)]  # the shape of the Süper Lig of 13-dic-2026: 1st to 4th abroad, 16th-18th down


def _content(team: str, team_id: int) -> dict[str, Any]:
    table = [ctx.TableRow(tid, rank, pts, played, desc) for rank, tid, pts, played, desc in SUPER_LIG]
    st = ctx.stakes(table, team_id, 19, with_places=True, uefa=True)
    assert st is not None
    return {"fixture": {"home": {"name": team}, "away": {"name": "Rival"}}, "stakes": {"home": st.as_json(), "away": {}}}


def _facts(monkeypatch: pytest.MonkeyPatch, word: str, team: str, team_id: int) -> dict[str, dict[str, Any]]:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    r = reading.Reading()
    reading.context(r, _content(team, team_id))
    return {f.code: dict(f.params) for f in r.sections["context"] if f.params.get("side") == "home"}


@pytest.mark.parametrize("word", ["shadow", "on"])
def test_a_side_in_the_relegation_places_is_not_told_its_distance_to_an_international_one(monkeypatch: pytest.MonkeyPatch,
                                                                                         word: str) -> None:
    gaziantep = _facts(monkeypatch, word, "Gaziantep FK", 617)
    assert gaziantep["stakes_zone"]["zone"] == "relegation" and gaziantep["stakes_pressure"]["pressure"] == "relegation"
    assert "stakes_gap_up" not in gaziantep, "21 points to the Conference League places, across the table"


@pytest.mark.parametrize("word", ["shadow", "on"])
def test_an_international_side_is_not_told_its_margin_over_relegation(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    besiktas = _facts(monkeypatch, word, "Beşiktaş", 604)
    assert besiktas["stakes_zone"]["zone"] == "europe"
    assert "stakes_gap_down" not in besiktas, "16 points over the relegation places, across the table"
    if word == "on":
        assert besiktas["stakes_gap_up"]["place"] == "uel" and besiktas["stakes_gap_up"]["gap"] == 1, "same kind, two places: told"


@pytest.mark.parametrize("word", ["shadow", "on"])
def test_a_side_in_no_zone_keeps_the_near_distances_and_loses_the_far_ones(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    kasimpasa = _facts(monkeypatch, word, "Kasimpasa", 605)
    assert kasimpasa["stakes_gap_up"]["gap"] == 2, "two points from the Conference League place: told"
    assert "stakes_gap_down" not in kasimpasa, "14 points over relegation: beyond six"
    corum = _facts(monkeypatch, word, "Çorum FK", 613)
    assert corum["stakes_gap_down"]["gap"] == 3 and corum["stakes_gap_down"]["zone"] == "relegation", "within six: told"
    assert "stakes_gap_up" not in corum, "13 points from the Conference League place: beyond nine"


@pytest.mark.parametrize("word", ["shadow", "on"])
def test_the_title_zone_is_the_leaders_distance_of_the_second_alone(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    trabzonspor = _facts(monkeypatch, word, "Trabzonspor", 602)
    assert trabzonspor["stakes_gap_up"]["zone"] == "title" and trabzonspor["stakes_gap_up"]["gap"] == 4
    galatasaray = _facts(monkeypatch, word, "Galatasaray", 601)
    assert "stakes_gap_down" not in galatasaray, "nothing below the title zone"


def test_the_limits_are_the_chronicles() -> None:
    assert (reading.MAX_GAP, reading.NEAR_MARGIN) == (job.MAX_GAP, job.NEAR_MARGIN)


@pytest.mark.parametrize("team_id", list(range(601, 619)))
def test_the_chronicle_tells_the_same_with_the_reading_of_ia370(monkeypatch: pytest.MonkeyPatch, team_id: int) -> None:
    """Every distance the chronicle tells is still a fact of the reading: its sentence is the one it was."""
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "on")
    content = _content("X", team_id)
    facts = [f for f in (*story.reading_facts(content), *story.rank_facts(content)) if f.code in job.TABLE_CODES
             and f.params.get("side") == "home"]
    told = job.side_table("X", facts)
    assert told is not None
    for f in facts:
        if f.code in ("stakes_gap_up", "stakes_gap_down"):
            gap = int(f.params["gap"])
            assert gap <= reading.MAX_GAP
    st = content["stakes"]["home"]
    for key, direction in (("gap_up", "a "), ("gap_down", "margen")):
        gap = st.get(key)
        if gap is not None and f" {gap} punto" in told[0] and direction in told[0]:
            assert any(f.code == f"stakes_{key}" for f in facts), told[0]
