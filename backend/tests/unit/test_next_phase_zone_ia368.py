"""IA-368 (accepted by UX in UX-321, 13-dic-2026): the reading names the zone of the competition's own next phase (``playoff``) - in
its own place and in the distance to it - and the chronicle's sentences of the table and of what the match changes in it are what they
were. On the provider's tables of 13-dic-2026: the Conference League's league phase (1st-8th to the round of 16, 9th-24th to the knockout
play-offs: UEFA, 2026/27) and the A-League Men (top six to the finals series: A-Leagues' 2026/27 rules)."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import reading, story
from fbi.narrative import job

R16, KO = "Promotion - Conference League (Play Offs: 1/8-finals)", "Promotion - Conference League (Play Offs: 1/16-finals)"
POINTS = [13, 13, 12, 12, 11, 10, 10, 10, 10, 9, 9, 9, 8, 8, 8, 8, 8, 8, 7, 7, 7, 6, 5, 5, 4, 4, 4, 4, 4, 3, 3, 3, 3, 3, 3, 1]
UECL = [(rank, 300 + rank, pts, 5, R16 if rank <= 8 else KO if rank <= 24 else None) for rank, pts in enumerate(POINTS, start=1)]
SF, EF = "Promotion - A-League (Play Offs: Semi-finals)", "Promotion - A-League (Play Offs: Quarter-finals)"
ALM = [(1, 401, 14, 7, SF), (2, 402, 13, 6, SF), (3, 403, 12, 7, EF), (4, 404, 11, 6, EF), (5, 405, 11, 5, EF), (6, 406, 10, 6, EF),
       (7, 407, 9, 7, None), (8, 408, 8, 7, None), (9, 409, 7, 7, None), (10, 410, 3, 7, None), (11, 411, 2, 5, None),
       (12, 412, 1, 6, None)]


def _stakes(rows: list[tuple[int, int, int, int, str | None]], team: int, remaining: int) -> dict[str, Any]:
    table = [ctx.TableRow(team_id, rank, pts, played, desc) for rank, team_id, pts, played, desc in rows]
    st = ctx.stakes(table, team, remaining, with_places=True, uefa=True, whole=True)
    assert st is not None
    return st.as_json()


def _content(team: str, st: dict[str, Any]) -> dict[str, Any]:
    return {"fixture": {"home": {"name": team}, "away": {"name": "Rival"}}, "stakes": {"home": st, "away": {}}}


def _facts(monkeypatch: pytest.MonkeyPatch, word: str, content: dict[str, Any]) -> dict[str, dict[str, Any]]:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    r = reading.Reading()
    reading.context(r, content)
    return {f.code: dict(f.params) for f in r.sections["context"] if f.params.get("side") == "home"}


@pytest.mark.parametrize("word", ["off", "on"])
def test_the_reading_names_the_next_phase_zone_and_the_distance_to_it(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    getafe = _facts(monkeypatch, word, _content("Getafe", _stakes(UECL, 325, 1)))
    assert "stakes_zone" not in getafe, "25th: out of the knockout places"
    assert getafe["stakes_gap_up"]["zone"] == "playoff" and getafe["stakes_gap_up"]["gap"] == 1
    ajax = _facts(monkeypatch, word, _content("Ajax", _stakes(UECL, 310, 1)))
    assert ajax["stakes_zone"]["zone"] == "playoff" and ajax["stakes_zone"]["rank"] == 10
    assert "stakes_gap_up" not in ajax, "in the knockout play-off places: the round of 16's are of the same kind, nothing tells them apart"
    sydney = _facts(monkeypatch, word, _content("Sydney", _stakes(ALM, 403, 20)))
    assert sydney["stakes_zone"]["zone"] == "playoff" and "stakes_gap_up" not in sydney
    auckland = _facts(monkeypatch, word, _content("Auckland", _stakes(ALM, 407, 20)))
    assert auckland["stakes_gap_up"] == {"side": "home", "team": "Auckland", "gap": 1, "zone": "playoff",
                                         **({"place": "playoff"} if word == "on" else {})}


@pytest.mark.parametrize("team", [303, 310, 316, 325, 330])
def test_the_chronicle_tells_the_table_as_before(monkeypatch: pytest.MonkeyPatch, team: int) -> None:
    """The sentence of the table is the same with the new facts and without them (as the reading gave them before IA-368)."""
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "on")
    content = _content("X", _stakes(UECL, team, 1))
    facts = [f for f in (*story.reading_facts(content), *story.rank_facts(content)) if f.code in job.TABLE_CODES
             and f.params.get("side") == "home"]
    before = [f for f in facts if f.params.get("zone") != "playoff"]
    assert job.side_table("X", facts) == job.side_table("X", before)
    told = job.side_table("X", facts)
    assert told is not None and "clasificación" not in told[0]


def test_what_the_match_changes_in_the_table_does_not_name_the_next_phase_yet() -> None:
    assert "playoff" in reading.ZONES and "playoff" not in reading.CHRONICLE_ZONES
    assert story._told_zone("playoff", 10) == story._UNTOLD
    assert story._told_zone("relegation", 18) == "relegation" and story._told_zone(None, 12) is None
