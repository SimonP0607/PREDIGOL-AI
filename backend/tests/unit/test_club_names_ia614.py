"""IA-614 (28-dec-2026): the clubs of the 43 leagues that came in on 27 December, by the name they play under today."""

from __future__ import annotations

import pytest

from fbi.ai import context as ctx
from fbi.competitions import card
from fbi.ingestion import club_names
from fbi.providers.football_data.names import similarity

TODAY = {4204: "Lion City Sailors", 4200: "FC Jurong", 2442: "Borneo FC Samarinda", 2444: "Madura United", 10430: "Star City FC", 2517: "Kuala Lumpur City",
         10108: "Kuching City", 3672: "Cong An Ho Chi Minh City", 9167: "Ninh Binh FC", 16400: "Cong An Hanoi", 9161: "Dong Nai City", 4207: "Lee Man",
         4457: "Tai Po", 357: "Connah's Quay Nomads", 1715: "Juventus Next Gen", 980: "Espérance de Tunis", 990: "Étoile du Sahel"}


def test_a_club_goes_by_the_name_it_plays_under() -> None:
    names = club_names.read()
    assert {i: names[i].name for i in TODAY} == TODAY
    assert club_names.corrected(4204, "Home United") == "Lion City Sailors"
    assert club_names.corrected(4204, "Lion City Sailors FC") == "Lion City Sailors FC", "the day the provider writes another, that one is kept"


def test_clubs_with_one_word_in_common_are_told_apart() -> None:
    """Two Sabah, two Inter, two Carpi and two Granada: the page and the search say which."""
    names = club_names.read()
    assert (names[2505].name, names[13976].name) == ("Sabah FC", "Sabah FK")
    assert (names[26154].name, names[17825].name, names[22018].name) == ("Inter Santa Tecla", "AC Carpi", "Granada W")


def test_juventus_next_gen_is_still_a_second_team_that_may_go_up() -> None:
    assert ctx.reserve_team("Juventus Next Gen") and card.reserve_sides(["Juventus Next Gen", "Lecco"]) == ("Juventus Next Gen",)
    assert not ctx.cannot_go_up("Juventus Next Gen", (138, 2026)) and ctx.cannot_go_up("Juventus Next Gen", (999, 2026))


@pytest.mark.parametrize(("provider_team_id", "theirs"), [
    (2442, "Borneo Samarinda"), (2442, "Borneo FC Samarinda"), (2444, "Madura United"), (2444, "Madura United FC")])
def test_the_exchanges_find_borneo_and_madura(provider_team_id: int, theirs: str) -> None:
    """The match of 28 December that none of the three could place, by the names Kalshi, Polymarket and Smarkets give its clubs."""
    c = club_names.read()[provider_team_id]
    assert similarity(c.name, theirs) >= 0.9 > similarity(c.provider_says, theirs)
