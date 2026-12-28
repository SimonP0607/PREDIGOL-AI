"""IA-510: the second reading of the clubs' names, against the lists of each league (22-dec-2026), and what reads a name's ending."""

from __future__ import annotations

import pytest

from fbi.ai import context as ctx
from fbi.ai.packet import MENS_SIDE
from fbi.competitions import card, reserves
from fbi.ingestion import club_names


@pytest.mark.parametrize(("provider_team_id", "says", "name"), [
    (1468, "Depor FC", "Atlético FC"), (27411, "Ind. Yumbo", "Independiente Valle del Cauca"), (15727, "La Equidad W", "Internacional de Bogotá W"),
    (133, "Vasco DA Gama", "Vasco da Gama"), (134, "Atletico Paranaense", "Athletico Paranaense"), (458, "Argentinos JRS", "Argentinos Juniors"),
    (4668, "Airdrie United", "Airdrieonians"), (251, "ST Mirren", "St Mirren"), (762, "GIL Vicente", "Gil Vicente"),
    (9571, "Celta de Vigo II", "Celta Fortuna"), (1674, "Lyon W", "OL Lyonnes W"), (16601, "United Nordic", "Nordic United")])
def test_a_club_is_told_by_the_name_its_league_lists(provider_team_id: int, says: str, name: str) -> None:
    assert club_names.corrected(provider_team_id, says) == name


def test_the_second_reading_is_in_the_list() -> None:
    names = club_names.read()
    assert len(names) == 235 and len({n.name for n in names.values()}) == 234  # IA-516, IA-609: with their accents; Atlético FC is of two countries
    womens = {n.provider_says: n.name for n in names.values() if n.provider_says.endswith(" W")}
    assert womens == {"Chicago Red Stars W": "Chicago Stars W", "La Equidad W": "Internacional de Bogotá W", "Lyon W": "OL Lyonnes W",
                      "Kansas City W": "Kansas City Current W", "Atletico Madrid W": "Atlético de Madrid W", "Edf Logrono W": "Logroño United W",
                      "FC Levante Badalona W": "Badalona W", "Granad. Tenerife W": "Costa Adeje Tenerife W"}


def test_no_word_is_left_typed_in_capitals() -> None:
    """«GIL Vicente», «ST Mirren», «Vasco DA Gama»: what the second reading looked for, in the names it writes."""
    shouted = {"DA", "DE", "EL", "AL", "ST", "GO", "GIL", "RED", "PAU", "UMM", "NU", "JRS", "OSS"}
    assert not [n.name for n in club_names.read().values() if shouted & set(n.name.replace(".", " ").split())]


def test_a_second_team_with_a_name_of_its_own_is_one() -> None:
    """Austria's 2. Liga has four second teams in 2026-27 and only two say it in their name; Celta's stopped saying it in 2023."""
    assert [ctx.reserve_team(n) for n in ("Rapid Wien II", "Sturm Graz II", "FC Liefering", "Young Violets Austria Wien", "Austria Vienna (Am)",
                                          "Celta Fortuna", "Celta de Vigo II")] == [True] * 7
    assert [ctx.reserve_team(n) for n in ("Austria Vienna", "Austria Salzburg", "Celta Vigo", "Willem II", "", None)] == [False] * 6
    names = ["FC Liefering", "Celta Fortuna", "Rapid Wien II", "Willem II", "Admira Wacker"]
    assert card.reserve_sides(names) == ("Celta Fortuna", "FC Liefering", "Rapid Wien II")


def test_every_second_team_the_list_renames_is_still_one() -> None:
    """A corrected name must not turn a side that cannot go up into one that can."""
    for n in club_names.read().values():
        if n.provider_team_id != 21137 and ctx.reserve_team(n.provider_says):  # East Bengal is the first team, filed under the id of its second
            assert ctx.reserve_team(n.name), n.name
    assert all(o == o.lower() for o in reserves.OWN_NAMES)


def test_a_women_s_side_with_another_name_keeps_its_club() -> None:
    names = club_names.read()
    assert set(MENS_SIDE) <= set(names) and MENS_SIDE[1674] == "Lyon"
    assert all(names[i].name.endswith(" W") and names[i].name[:-2] != men for i, men in MENS_SIDE.items())
