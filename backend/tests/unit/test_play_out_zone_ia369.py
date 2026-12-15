"""IA-369 (measurement of 13-dic-2026): Italy's «Serie B (Play Out)» is a relegation zone. The 16th and the 17th play the play-out to
stay up and the loser goes down (Lega B's rules, as Ligue 1's «Relegation Playoffs» or Portugal's «Liga Portugal (Relegation)»). The
words read «other»: the chronicle told «Arezzo es 16.º en la tabla, a 5 puntos de los puestos de playoff de ascenso y con 4 puntos de
margen sobre los puestos de descenso directo» - true, without the play-out it is in - and of the 14th, one point above it, only its
distance to the play-off places. On the provider's Serie B table of 13-dic-2026."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import reading, story
from fbi.narrative import job

P, PO = "Promotion - Serie A", "Serie B (Play Out)"
SF, QF = "Promotion - Serie B (Play Offs: Semi-finals)", "Promotion - Serie B (Play Offs: Quarter-finals)"
SERIE_B = [(1, 501, 38, 17, P), (2, 502, 33, 16, P), (3, 503, 30, 17, SF), (4, 504, 27, 17, SF), (5, 505, 25, 16, QF),
           (6, 506, 24, 17, QF), (7, 507, 23, 16, QF), (8, 508, 23, 17, QF), (9, 509, 23, 17, None), (10, 510, 22, 17, None),
           (11, 511, 22, 16, None), (12, 512, 21, 16, None), (13, 513, 20, 16, None), (14, 514, 19, 16, None), (15, 515, 19, 17, None),
           (16, 516, 18, 16, PO), (17, 517, 17, 17, PO), (18, 518, 14, 16, "Relegation"), (19, 519, 12, 17, "Relegation"),
           (20, 520, 11, 16, "Relegation")]


def _stakes(team: int, *, places: bool = True) -> dict[str, Any]:
    table = [ctx.TableRow(team_id, rank, pts, played, desc) for rank, team_id, pts, played, desc in SERIE_B]
    st = ctx.stakes(table, team, 21, with_places=places, uefa=True)
    assert st is not None
    return st.as_json()


def _told(monkeypatch: pytest.MonkeyPatch, word: str, team: str, team_id: int) -> str | None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    content = {"fixture": {"home": {"name": team}, "away": {"name": "Rival"}}, "stakes": {"home": _stakes(team_id), "away": {}}}
    facts = [f for f in (*story.reading_facts(content), *story.rank_facts(content)) if f.code in job.TABLE_CODES
             and f.params.get("side") == "home"]
    told = job.side_table(team, facts)
    return None if told is None else told[0]


def test_the_play_out_is_a_relegation_zone_with_its_own_place() -> None:
    zones = ctx.table_zones(d for *_, d in SERIE_B)
    assert ctx.zone_kind(PO, 16, table=zones) == "relegation"
    assert ctx.zone_kind("Relegation", 18, table=zones) == "relegation"
    arezzo, catanzaro = _stakes(516), _stakes(514)
    assert arezzo["zone"] == "relegation" and arezzo["places"]["place"] == "relegation_playoff"
    assert arezzo["zone_below"] == "relegation" and arezzo["places"]["place_below"] == "relegation" and arezzo["gap_down"] == 4
    assert catanzaro["zone"] is None and catanzaro["zone_below"] == "relegation" and catanzaro["gap_down"] == 1
    assert catanzaro["places"]["place_below"] == "relegation_playoff"
    assert _stakes(518)["places"]["place"] == "relegation", "the 18th to the 20th go down straight away"


def test_the_chronicle_tells_the_play_out_with_the_exact_places(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _told(monkeypatch, "on", "Arezzo", 516) == (
        "Arezzo es 16.º, en puestos de playoff de permanencia, con 4 puntos de margen sobre los puestos de descenso directo.")
    assert _told(monkeypatch, "on", "Padova", 517) == (
        "Padova es 17.º, en puestos de playoff de permanencia, con 3 puntos de margen sobre los puestos de descenso directo.")
    assert _told(monkeypatch, "on", "Catanzaro", 514) == (
        "Catanzaro es 14.º en la tabla, a 4 puntos de los puestos de playoff de ascenso y con 1 punto de margen sobre los puestos de "
        "playoff de permanencia.")
    assert _told(monkeypatch, "on", "Virtus Entella", 518) == (
        "Virtus Entella es 18.º, en puestos de descenso directo, a 3 puntos de los puestos de playoff de permanencia.")
    assert _told(monkeypatch, "on", "Avellino", 507) == "Avellino es 7.º, en puestos de playoff de ascenso.", "the top: as before"


def test_with_the_zones_alone_the_play_out_is_the_relegation_zone_and_no_distance_inside_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """With ``FBI_CONTEXT_PLACES`` in shadow the words are the zone's: the play-out holds its place in the relegation zone, as a relegation
    play-off does, and the distance from it to the places that go down straight away is not told (two zones of one kind)."""
    assert _told(monkeypatch, "shadow", "Arezzo", 516) == "Arezzo es 16.º, en zona de descenso."
    assert _told(monkeypatch, "shadow", "Catanzaro", 514) == (
        "Catanzaro es 14.º en la tabla, a 4 puntos de la zona de ascenso y con 1 punto de margen sobre la zona de descenso.")


@pytest.mark.parametrize("word", ["shadow", "on"])
def test_the_reading_puts_the_16th_in_the_relegation_zone(monkeypatch: pytest.MonkeyPatch, word: str) -> None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", word)
    content = {"fixture": {"home": {"name": "Arezzo"}, "away": {"name": "Rival"}}, "stakes": {"home": _stakes(516), "away": {}}}
    r = reading.Reading()
    reading.context(r, content)
    facts = {f.code: dict(f.params) for f in r.sections["context"] if f.params.get("side") == "home"}
    assert facts["stakes_zone"]["zone"] == "relegation" and facts["stakes_zone"]["rank"] == 16
    assert facts["stakes_pressure"]["pressure"] == "relegation"
    if word == "on":
        assert facts["stakes_zone"]["place"] == "relegation_playoff"
        assert facts["stakes_gap_down"] == {"side": "home", "team": "Arezzo", "rank": 16, "gap": 4, "zone": "relegation", "place": "relegation"}
    else:
        assert "stakes_gap_down" not in facts, "IA-300: no distance to a zone of the same kind without the places that tell them apart"
