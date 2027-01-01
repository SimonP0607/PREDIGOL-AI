"""IA-697: the places abroad of six leagues that are one table and told none of them (or only the Champions League's): England, Spain, Portugal,
Belgium, Turkey and Ukraine, from UEFA's provisional access list of 2027/28. The provider's words say the same places, so the readers' chronicle
does not change; what was missing was for the engine that says what a side plays for and how a season ends."""

from __future__ import annotations

import pytest

from fbi.competitions import rules as rl

CL, EL, UECL = "UEFA Champions League", "UEFA Europa League", "UEFA Conference League"
LIST: dict[int, tuple[str, list[tuple[int, int, str]]]] = {
    39: ("row 1 England", [(1, 4, CL), (5, 5, EL)]),
    140: ("row 3 Spain", [(1, 4, CL), (5, 5, EL), (6, 6, UECL)]),
    94: ("row 6 Portugal", [(1, 3, CL), (4, 4, EL), (5, 5, UECL)]),
    144: ("row 8 Belgium", [(1, 2, CL), (3, 3, EL), (4, 4, UECL)]),
    203: ("row 9 Türkiye", [(1, 2, CL), (3, 3, EL), (4, 4, UECL)]),
    333: ("row 23 Ukraine", [(1, 1, CL), (2, 3, UECL)]),
}


def rules(league: int, season: int = 2026) -> rl.CompetitionRules:
    answer = rl.rules_for(league, season)
    assert isinstance(answer, rl.Coded), league
    return answer.rules


@pytest.mark.parametrize("league", sorted(LIST))
def test_a_league_writes_the_places_of_uefas_list(league: int) -> None:
    row, expected = LIST[league]
    r = rules(league)
    [table] = [p for _, p in r.phases() if p.ranking is not None]
    size = table.teams
    assert size is not None
    abroad = [(pos.start, pos.stop - 1, z.target) for z in table.zones if z.kind == "continental" and (pos := z.positions(size))]
    assert abroad == expected
    assert all(z.conditional and z.note for z in table.zones if z.kind == "continental"), "a cup winner or UEFA's final list can move them: never certified"
    cited = [s for s in r.sources if s.publisher.startswith("UEFA, Circular 54/2026")]
    assert len(cited) == 1 and (cited[0].articles or "").startswith(row)


def test_last_season_keeps_its_own_version() -> None:
    """The list is of the places this season gives."""
    for league, old, new in ((39, 1, 2), (140, 3, 4)):
        assert (rules(league, 2025).version, rules(league).version) == (old, new)
        assert not any(s.publisher.startswith("UEFA, Circular 54/2026") for s in rules(league, 2025).sources)


def test_england_says_who_has_the_conference_league_place() -> None:
    """It is the EFL Cup winner's: no place of the table is written for it, and the gap keeps «nothing is at stake» from being proved."""
    r = rules(39)
    assert {g.topic for g in r.gaps} == {"continental"} and "EFL Cup" in r.gaps[0].reason
    assert not any(z.target == UECL for _, p in r.phases() for z in p.zones)
