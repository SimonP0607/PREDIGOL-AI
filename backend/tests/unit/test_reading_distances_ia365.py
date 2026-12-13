"""IA-365: the reading gives the distances the chronicle can tell - none of a side for which nothing can change any more, and with the
places of stakes-v6 on, none between two international places the chronicle does not tell apart. On the provider's tables of 13-dic-2026
(production, read only): Ligue 1 after its 14th round and the Eliteserien before its last."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import reading, story
from fbi.narrative import job

UCL, UEL = "Champions League league stage", "Europa League league stage"
LIGUE_1 = [  # rank, team id, points, played, description - the provider's words of 13-dic-2026
    (1, 1, 35, 14, UCL), (2, 2, 24, 13, UCL), (3, 3, 24, 14, UCL), (4, 4, 23, 13, "Qualifying"), (5, 5, 23, 13, UEL),
    (6, 6, 22, 13, "Play-offs"), (7, 7, 21, 14, None), (8, 8, 20, 14, None), (9, 9, 20, 14, None), (10, 10, 20, 13, None),
    (11, 11, 19, 13, None), (12, 12, 18, 14, None), (13, 13, 15, 14, None), (14, 14, 14, 14, None), (15, 15, 13, 14, None),
    (16, 16, 13, 14, "Relegation Playoffs"), (17, 17, 11, 14, "Relegation"), (18, 18, 8, 14, "Relegation")]
LIGUE_1_NAMES = {1: "Paris Saint Germain", 2: "Marseille", 3: "Paris FC", 4: "Lyon", 5: "Monaco", 6: "Lille", 7: "Stade Brestois 29",
                 8: "Lens", 9: "Nice", 10: "Rennes", 11: "Lorient", 12: "Toulouse", 13: "Le Mans", 14: "Estac Troyes",
                 15: "Strasbourg", 16: "Auxerre", 17: "Angers", 18: "Le Havre"}
ELITESERIEN = [  # one round to play
    (1, 101, 71, 29, "Promotion - Champions League (Qualification)"), (2, 102, 68, 29, "Promotion - Champions League (Qualification)"),
    (3, 103, 51, 29, "Promotion - Conference League (Qualification)"), (4, 104, 51, 29, "Promotion - Conference League (Qualification)"),
    (5, 105, 47, 29, None), (6, 106, 44, 29, None), (7, 107, 39, 29, None), (8, 108, 34, 29, None), (9, 109, 34, 29, None),
    (10, 110, 34, 29, None), (11, 111, 33, 29, None), (12, 112, 32, 29, None), (13, 113, 31, 29, None),
    (14, 114, 30, 29, "Eliteserien (Relegation)"), (15, 115, 25, 29, "Relegation - OBOS-ligaen"), (16, 116, 25, 29, "Relegation - OBOS-ligaen")]
TROMSO, AALESUND = 105, 115
PRO_LEAGUE = [  # Belgium, after its 14th round
    (1, 201, 35, 13, "Promotion - Champions League (League phase)"), (2, 202, 31, 13, "Promotion - Champions League (Qualification)"),
    (3, 203, 29, 13, "Promotion - Europa League (Qualification)"), (4, 204, 28, 13, "Promotion - Conference League (Qualification)"),
    *((rank, 200 + rank, 30 - rank, 14, None) for rank in range(5, 17)),
    (17, 217, 11, 14, "Relegation - Challenger Pro League"), (18, 218, 6, 14, "Relegation - Challenger Pro League")]


def _stakes(rows: list[tuple[int, int, int, int, str | None]], team: int, remaining: int) -> dict[str, Any]:
    table = [ctx.TableRow(team_id, rank, pts, played, desc) for rank, team_id, pts, played, desc in rows]
    st = ctx.stakes(table, team, remaining, with_places=True, uefa=True, whole=True)  # the whole calendar (IA-347), as in the packet
    assert st is not None and st.places is not None
    return st.as_json()


def _content(home: str, home_stakes: dict[str, Any]) -> dict[str, Any]:
    return {"fixture": {"home": {"name": home}, "away": {"name": "Rival"}}, "stakes": {"home": home_stakes, "away": {}}}


def _distances(monkeypatch: pytest.MonkeyPatch, word: str, content: dict[str, Any]) -> dict[str, dict[str, Any]]:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    r = reading.Reading()
    reading.context(r, content)
    return {f.code: dict(f.params) for f in r.sections["context"] if f.params.get("side") == "home"}


def test_no_distance_between_an_unnamed_international_place_and_a_named_one(monkeypatch: pytest.MonkeyPatch) -> None:
    """Lyon, 4th («Qualifying», the Champions League qualifiers in 2027/28), was given «a 1 punto de los puestos de Champions League»
    and «le saca 0 puntos a los puestos de Europa League»; Monaco, 5th in the Europa League places, «está a 0 puntos de las plazas
    internacionales» and «le saca 1 punto a las plazas internacionales»; Lille, 6th («Play-offs»), «a 1 punto de los puestos de Europa
    League». The chronicle tells none of them (IA-363)."""
    for team in (3, 4, 5, 6):
        st = _stakes(LIGUE_1, team, 21)
        on = _distances(monkeypatch, "on", _content(LIGUE_1_NAMES[team], st))
        for code in ("stakes_gap_up", "stakes_gap_down"):
            fact = on.get(code)
            assert fact is None or fact["zone"] != "europe", (LIGUE_1_NAMES[team], code, fact)
        assert on["stakes_zone"]["place"] == st["places"]["place"], "the side's own place is still told"
    lille = _distances(monkeypatch, "on", _content("Lille", _stakes(LIGUE_1, 6, 21)))
    assert lille["stakes_gap_down"] == {"side": "home", "team": "Lille", "gap": 9, "zone": "relegation", "place": "relegation_playoff"}


def test_a_side_in_no_zone_keeps_its_distance_to_the_international_places(monkeypatch: pytest.MonkeyPatch) -> None:
    lorient = _distances(monkeypatch, "on", _content("Lorient", _stakes(LIGUE_1, 11, 21)))
    assert lorient["stakes_gap_up"] == {"side": "home", "team": "Lorient", "gap": 3, "zone": "europe", "place": "continental"}
    assert lorient["stakes_gap_down"]["place"] == "relegation_playoff" and lorient["stakes_gap_down"]["gap"] == 6


def test_the_places_the_chronicle_tells_apart_keep_their_distance() -> None:
    assert not reading._abroad_apart("europe", "europe", "ucl", "uel"), "the Champions League above the Europa League"
    assert not reading._abroad_apart("europe", "europe", "playoff", "uel"), "a play-off for a place, below the Europa League places"
    assert not reading._abroad_apart("europe", "europe", "playoff", "continental")
    assert not reading._abroad_apart(None, "europe", None, "ucl"), "a side in no zone"
    assert reading._abroad_apart("europe", "europe", "continental", "ucl") and reading._abroad_apart("europe", "europe", "uel", "continental")
    assert frozenset(job.TABLE_COMPETITIONS) == reading.NAMED_ABROAD, "the same named places as the chronicle"


def test_the_reading_and_the_chronicle_give_the_same_distances_between_international_places(monkeypatch: pytest.MonkeyPatch) -> None:
    """For every side of the table: a distance from an international place to another one is in the reading if and only if the
    chronicle's sentence tells it."""
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "on")
    for _, team, *_ in LIGUE_1:
        name = LIGUE_1_NAMES[team]
        content = _content(name, _stakes(LIGUE_1, team, 21))
        r = reading.Reading()
        reading.context(r, content)
        abroad = [f for f in r.sections["context"] if f.params.get("side") == "home" and f.code in ("stakes_gap_up", "stakes_gap_down")
                  and f.params["zone"] == "europe" and content["stakes"]["home"].get("zone") == "europe"]
        facts = [f for f in (*story.reading_facts(content), *story.rank_facts(content)) if f.code in job.TABLE_CODES
                 and f.params.get("side") == "home"]
        told = job.side_table(name, facts)
        sentence = told[0] if told is not None else ""
        for f in abroad:
            words = job.TABLE_ZONES[("europe", str(f.params["place"]))]
            assert f"{words.the} {words.es}" in sentence, (name, f.params, sentence)
        assert sentence.count(" de los puestos de ") + sentence.count(" sobre los puestos de ") + sentence.count(" las plazas internacionales") \
            >= len(abroad), (name, sentence)


@pytest.mark.parametrize("word", ["off", "on"])
def test_a_side_for_which_nothing_can_change_has_no_distance(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    """One round to play: Tromso, 5th, four points behind the 4th, was given «está a 4 puntos de los puestos de Conference League» (in
    shadow, «de la zona de plazas internacionales») beside «Tromso ya no se juega nada en la tabla»; Aalesund, 15th, «está a 5 puntos de
    los puestos de playoff de permanencia», which it can no longer reach. The chronicle says «ya no se juega nada en ella» and «ya no
    puede salir de ellos», and no distance."""
    for team, name in ((TROMSO, "Tromso"), (AALESUND, "Aalesund")):
        st = _stakes(ELITESERIEN, team, 1)
        assert st["pressure"] == "settled"
        told = _distances(monkeypatch, word, _content(name, st))
        assert "stakes_gap_up" not in told and "stakes_gap_down" not in told, (name, told)
        assert told["stakes_pressure"]["pressure"] == "settled"
    still = _stakes(ELITESERIEN, TROMSO, 2)
    assert still["pressure"] != "settled"
    assert _distances(monkeypatch, word, _content("Tromso", still))["stakes_gap_up"]["gap"] == 4, "with two rounds, the distance is told"


@pytest.mark.parametrize("word", ["off", "on"])
def test_the_leader_is_told_no_margin_over_the_international_places_below_it(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    """«Union St. Gilloise le saca 4 puntos a los puestos de Champions League» (in shadow, «a la zona de plazas internacionales») of
    the leader of Belgium, who goes to the Champions League's league phase. The chronicle: «Union St. Gilloise es líder de la tabla,
    con 4 puntos de ventaja sobre el segundo»."""
    st = _stakes(PRO_LEAGUE, 201, 21)
    assert st["zone"] == "title" and st["zone_below"] == "europe" and st["gap_down"] == 4
    told = _distances(monkeypatch, word, _content("Union St. Gilloise", st))
    assert "stakes_gap_down" not in told and told["stakes_zone"]["zone"] == "title"
    second = _distances(monkeypatch, word, _content("Club Brugge KV", _stakes(PRO_LEAGUE, 202, 21)))
    assert second["stakes_gap_up"]["gap"] == 4 and second["stakes_gap_up"]["zone"] == "title", "the second's distance to the leader stays"
