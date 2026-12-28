"""IA-509: the clubs the provider still calls by a name they no longer play under. The 1,764 names of the 104 leagues were read one by one on
22-dec-2026; each of the 31 found has the page that lists the club under its name of today."""

from __future__ import annotations

from datetime import date

import pytest

from fbi.ingestion import club_names


@pytest.mark.parametrize(("provider_team_id", "says", "name"), [
    (836, "SHANGHAI SIPG", "Shanghai Port"), (1431, "Qingdao Jonoon", "Qingdao Hainiu"), (17265, "Qingdao Youth Island", "Qingdao West Coast"),
    (15516, "ATK Mohun Bagan", "Mohun Bagan Super Giant"), (16431, "Future FC", "Modern Sport FC"), (7520, "Masr", "ZED FC"),
    (2623, "York United", "Inter Toronto FC"), (2284, "Monarcas", "Atlético Morelia"), (2767, "Ulsan Hyundai FC", "Ulsan HD")])
def test_a_club_is_told_by_the_name_it_plays_under(provider_team_id: int, says: str, name: str) -> None:
    assert club_names.corrected(provider_team_id, says) == name
    assert club_names.corrected(provider_team_id, "Another Name") == "Another Name", "a name the provider changes later is its own"


def test_the_list_is_one_line_per_club_with_the_page_that_says_it() -> None:
    names = club_names.read()
    assert len(names) >= 33 and all(n.checked_on >= date(2026, 12, 22) and n.source.startswith("https://") for n in names.values())
    assert len({n.name for n in names.values()}) == len(names) - 1, "no two clubs with the same name, but Colombia's and Ecuador's Atlético FC (IA-609)"


def test_a_women_s_side_keeps_the_mark_the_code_knows_it_by() -> None:
    """« W»: what tells the news of the women's side of a club from the men's (IA-360)."""
    assert "Chicago Stars W" in [n.name for n in club_names.read().values() if n.provider_says.endswith(" W")]
    unmarked = {n.provider_team_id for n in club_names.read().values() if n.name.endswith(" W") != n.provider_says.endswith(" W")}
    assert unmarked == {22018}, "Granada, of the Liga F: the provider leaves its mark out, and it is given back (IA-614)"
