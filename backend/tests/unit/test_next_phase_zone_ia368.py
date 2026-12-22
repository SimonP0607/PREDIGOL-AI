"""IA-368 (accepted by UX in UX-321, 13-dic-2026): the reading names the zone of the competition's own next phase (``playoff``) - in
its own place and in the distance to it - and, since IA-374, the chronicle's sentences of the table and of what the match changes in it tell it too. On the provider's tables of 13-dic-2026: the Conference League's league phase (1st-8th to the round of 16, 9th-24th to the knockout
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
    assert auckland["stakes_gap_up"] == {"side": "home", "team": "Auckland", "rank": 7, "gap": 1, "zone": "playoff",
                                         **({"place": "playoff"} if word == "on" else {})}


@pytest.mark.parametrize(("team", "sentence"), [
    (303, "X es 3.º, en zona de clasificación a la siguiente fase."),
    (310, "X es 10.º, en zona de clasificación a la siguiente fase."),
    (316, "X es 16.º, en zona de clasificación a la siguiente fase."),
    (325, "X es 25.º en la tabla, a 1 punto de la zona de clasificación a la siguiente fase."),
    (330, "X es 30.º en la tabla, a 2 puntos de la zona de clasificación a la siguiente fase."),
    (336, "X es 36.º en la tabla y ya no se juega nada en ella."),
])
@pytest.mark.parametrize("word", ["on", "shadow"])
def test_the_chronicle_tells_the_next_phase_ia374(monkeypatch: pytest.MonkeyPatch, team: int, sentence: str, word: str) -> None:
    """IA-374: the sentence of the table tells the zone of the next phase as the reading does, in the web's words. The two tiers of a
    league phase (1st-8th to the round of 16, 9th-24th to the knockout play-offs) are one zone and stakes-v6 words both «playoff»: no
    distance from one to the other (the 10th is one point off the 8th, said of no one). Out of it, the points to its last place; the 36th,
    who cannot reach it with the match left, has nothing to play for."""
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    content = _content("X", _stakes(UECL, team, 1))
    facts = [f for f in (*story.reading_facts(content), *story.rank_facts(content)) if f.code in job.TABLE_CODES
             and f.params.get("side") == "home"]
    told = job.side_table("X", facts)
    assert told is not None and told[0] == sentence


def test_what_the_match_changes_in_the_table_names_the_next_phase_ia374() -> None:
    assert "playoff" in reading.ZONES and reading.CHRONICLE_ZONES == reading.ZONES
    assert story._told_zone("playoff", 10) == "playoff"
    assert story._told_zone("relegation", 18) == "relegation" and story._told_zone(None, 12) is None


@pytest.mark.parametrize("word", ["off", "on"])
def test_a_distance_carries_the_sides_position_ia390(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    """IA-390 (UX, 15-dic-2026): the web's «Cifras clave» read a side's position only from ``stakes_zone``, so a side in no zone showed
    «—» beside «con 0 puntos de margen sobre el descenso directo». A distance now carries the position as ``stakes_zone`` does."""
    getafe = _facts(monkeypatch, word, _content("Getafe", _stakes(UECL, 325, 1)))
    assert "stakes_zone" not in getafe and getafe["stakes_gap_up"]["rank"] == 25, "in no zone: the distance says where it stands"
    ajax = _facts(monkeypatch, word, _content("Ajax", _stakes(UECL, 310, 1)))
    assert ajax["stakes_zone"]["rank"] == 10 and all(f.get("rank") == 10 for c, f in ajax.items() if c.startswith("stakes_gap"))
