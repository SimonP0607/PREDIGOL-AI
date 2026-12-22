"""IA-499: the places abroad of a league are the confederation's list and the federation's decision, not the provider's words of last season.
UEFA's provisional access list of 2027/28 (Circulars 54/2026 and 66/2026, reprinted by the Croatian federation) against what the rulebook of
each league that is one table tells of it, and the sentence a reader gets of the leagues that told nothing."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import story
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import sheet as sh
from fbi.competitions import zone_words as zw
from fbi.narrative import job as un

CL, EL, UECL = "champions_league", "europa_league", "conference_league"
LIST: dict[int, tuple[int, dict[int, str]]] = {
    # league: (association's place in the list, the league's own places after the champion's)
    135: (2, {2: CL, 3: CL, 4: CL, 5: EL, 6: UECL}), 78: (4, {2: CL, 3: CL, 4: CL, 5: EL, 6: UECL}), 61: (5, {2: CL, 3: CL, 4: CL, 5: EL, 6: UECL}),
    106: (12, {2: CL, 3: EL, 4: UECL}), 210: (20, {2: UECL, 3: UECL}), 271: (22, {2: UECL, 3: UECL})}
WOMEN = {44: 1, 82: 4}
"""League -> its association's place in the women's list: the first three to the Champions League."""


@pytest.fixture(autouse=True)
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")


def rules(league: int, season: int = 2026) -> rl.CompetitionRules:
    answer = rl.rules_for(league, season)
    assert isinstance(answer, rl.Coded), league
    return answer.rules


def abroad(league: int, season: int = 2026) -> dict[int, str]:
    told = rules(league, season).provider_zones
    assert told is not None, league
    return {n: what for n, what in told.tables[0].by_place().items()
            if what not in ("title", "relegation", "relegation_playoff", "promotion", "promotion_playoff", "next_phase")}


@pytest.mark.parametrize("league", sorted(LIST))
def test_a_league_tells_the_places_of_uefas_list(league: int) -> None:
    row, expected = LIST[league]
    assert abroad(league) == expected
    cited = [s for s in rules(league).sources if s.publisher.startswith("UEFA, Circular 54/2026")]
    assert len(cited) == 1 and f"row {row}" in (cited[0].articles or ""), "and names the row of the list"


@pytest.mark.parametrize("league", sorted(WOMEN))
def test_a_womens_league_tells_its_three_places(league: int) -> None:
    assert abroad(league) == {2: CL, 3: CL}
    assert any(s.publisher.startswith("UEFA, Circular 66/2026") and f"row {WOMEN[league]}" in (s.articles or "") for s in rules(league).sources)


def test_the_places_outside_uefa_come_from_the_decision_that_fixes_them() -> None:
    assert abroad(98, 2027) == dict.fromkeys(range(2, 6), "afc_champions_league"), "J.League, 20-aug-2026"
    assert abroad(307) == dict.fromkeys(range(2, 6), "afc_champions_league"), "Saudi federation, 29-apr-2026"
    assert abroad(288) == {2: "caf_champions_league", 3: "caf_confederation_cup"}, "CAF's regulations"
    for league in (301, 305, 296):  # how the federation shares the places of 2027/28 is not published
        assert abroad(league) == {}
        told = rules(league).provider_zones
        assert told is not None and "not published" in told.note


def test_a_place_abroad_is_never_certified_from_the_table() -> None:
    for league, season in ((*((lg, 2026) for lg in (*LIST, *WOMEN, 307, 288)), (98, 2027))):
        zones = [z for _t, p in rules(league, season).phases() for z in p.zones if z.kind == "continental"]
        assert zones and all(z.conditional and z.target for z in zones), league


def test_last_seasons_bundesliga_keeps_its_own_version() -> None:
    assert (rules(78, 2025).version, rules(78, 2026).version) == (1, 2)
    assert rules(78, 2025).provider_zones is None, "the list is of this season's places"


def test_the_sheet_leads_where_the_list_says() -> None:
    """A league from the 16th association down gives no Europa League place: it is the cup winner's."""
    for league, has in ((218, False), (179, False), (286, False), (207, False), (333, False), (210, False), (271, False), (106, True), (318, True),
                        (119, True), (345, True)):
        e = sh.entry_of(league)
        assert e is not None and ("UEFA Europa League" in {f.to for f in e.feeds}) is has, league


def told(league: int, season: int, teams: int, rank: int, *, confederation: str) -> str:
    """The chronicle's sentence of the side at ``rank`` of a table its rulebook says, a point between each side and the next."""
    table = zw.told_table(league, season, "x", teams)
    assert table is not None
    words = zw.words(table, range(1, teams + 1))
    served = [ctx.TableRow(r, r, 60 - r, 18, words.get(r)) for r in range(1, teams + 1)]
    st = ctx.stakes(served, rank, 18, with_places=True, uefa=confederation == "UEFA", confederation=confederation)
    assert st is not None
    content = {"fixture": {"home": {"name": "Uno"}, "away": {"name": "Otro"}}, "stakes": {"home": st.as_json(), "away": None},
               "standings": {"home": {"rank": rank, "points": 60 - rank, "played": 18, "teams": teams, "group": "x", "stage": "x"}}}
    facts: list[Any] = [*story.reading_facts(content), *story.rank_facts(content)]
    said = un.side_table("Uno", [f for f in facts if f.params.get("side") == "home"])
    assert said is not None
    return said[0]


def test_what_a_reader_is_told_of_them() -> None:
    assert told(210, 2026, 10, 3, confederation="UEFA").startswith("Uno es 3.º, en puestos de Conference League")
    assert told(106, 2026, 18, 3, confederation="UEFA").startswith("Uno es 3.º, en puestos de Europa League")
    assert "en puestos de Conference League" in told(135, 2026, 20, 6, confederation="UEFA"), "«en plazas internacionales» until 22-dic-2026"
    fourth, sixth = (told(307, 2026, 18, n, confederation="AFC") for n in (4, 6))
    assert fourth.startswith("Uno es 4.º, en puestos de ") and "1 punto" in sixth and "en puestos" not in sixth.split(",")[0]
    assert "plazas internacionales" in told(288, 2026, 16, 3, confederation="CAF")
    for league in (301, 305, 296):
        size = rules(league).provider_zones.tables[0].teams  # type: ignore[union-attr]
        assert "internacional" not in told(league, 2026, size, 3, confederation="AFC") and "Champions" not in told(league, 2026, size, 3, confederation="AFC")


def test_romania_and_the_indian_league_are_told_by_their_own_page() -> None:
    romania = rules(283)
    assert {g.topic for g in romania.gaps} == {"table", "tiebreak", "playoff"} and romania.provider_zones is not None
    assert zw.told_table(283, 2026, "Liga I", 16) is not None
    taken = {a.team: a.points for a in st.load_decisions(283)[2026].adjustments}
    assert taken == {2246: -11, 2598: -8}, "CFR Cluj and Petrolul, by the FRF's licensing commission (9 and 10-dec-2026)"
    india = rules(323)
    assert "relegation" in {g.topic for g in india.gaps} and ctx.WITHHELD_ZONES[(323, 2026)] == frozenset({"relegation"}), "the sources disagree"
    ties = {p.key: p.knockout.legs for _t, p in india.phases() if p.knockout is not None}
    assert ties == {"knockout_round": 1, "semi_finals": 2, "final": 1}
