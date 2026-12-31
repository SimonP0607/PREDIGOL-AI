"""IA-605: the 43 leagues of the first batch of the prediction markets have what the leagues followed before have - their sheet, their entry
in the list of rulebooks, their dates in the calendar of readings and, 38 of them, the zones of their table read against the rules of 2026-27 -
and none takes the research of the leagues followed before until the owner orders the leagues."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from fbi.ai import context as ctx
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.competitions import review_calendar as rc
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh
from fbi.competitions import side_division as sd
from fbi.competitions import zone_words as zw
from fbi.competitions.confederation import confederation, continent

EXPANSION = yaml.safe_load((Path(__file__).resolve().parents[2] / "config" / "expansion.yaml").read_text(encoding="utf-8"))
CANDIDATES = {int(c["league_id"]): c for c in EXPANSION["candidates"]}
BATCH = {int(b["batch"]): b for b in EXPANSION["batches"]}[10]
LEAGUES: tuple[int, ...] = tuple(BATCH["leagues"])
NOT_READ = {398, 275, 673, 346}
"""Bangladesh (last season's table), Indonesia's Championship, the Liga MX Femenil and the Czech second division (none)."""


def entry(league: int) -> sh.CompetitionEntry:
    e = sh.entry_of(league)
    assert e is not None, league
    return e


def test_every_league_of_the_batch_has_its_sheet_its_rulebook_entry_and_its_dates() -> None:
    assert len(LEAGUES) == 43 and set(LEAGUES) <= {e.league_id for e in sh.loaded().sheets.competitions}
    coverage = {c.league_id: c for c in rl.Library.read().coverage.competitions}
    dated = {i for r in rc.read().reviews if r.done is None for i in r.leagues}
    for i in LEAGUES:
        e = entry(i)
        assert (e.name, e.country) == (CANDIDATES[i]["name"], CANDIDATES[i]["country"]), "the provider's name and country, as they will be followed"
        assert e.kind == "league" and e.division is not None and e.format is not None and e.organiser and e.note, i
        assert e.source is not None or i == 322, "only Jamaica's league has no site that works"
        assert e.confederation == confederation(e.country) and continent(e.country) is not None, i
        assert coverage[i].detail and i in dated, i  # what each rulebook is waiting for: test_rulebooks_ia610.py


def test_no_new_league_takes_the_research_of_the_ones_followed_before() -> None:
    assert {e.league_id for e in sh.loaded().sheets.competitions if e.research is not None} >= set(LEAGUES)
    assert all(entry(i).research == "C" and sh.level_for(i) is None for i in LEAGUES)
    assert entry(200).division == 1 and sh.level_for(239) == "A" and sh.level_for(141) == "A" and sh.level_for(43) == "B", "the others keep theirs"


def test_a_division_may_give_a_league_the_second_level_and_no_more() -> None:
    raw = {"league_id": 200, "name": "Botola Pro", "country": "Morocco", "official": "Botola Pro D1", "kind": "league", "division": 1,
           "pyramid": "men", "scope": "national", "source": {"publisher": "LNFP", "url": "https://lnfp.example"}, "review_by": "2027-05-28"}
    for research, level in ((None, "A"), ("B", "B"), ("C", None)):
        e = sh.CompetitionEntry.model_validate({**raw, "research": research})
        base = sh.Loaded(sh.loaded().sheets, "x", {200: e})
        assert sh.level_for(200, base=base) == level, research


def test_a_league_followed_says_its_division_in_its_sheet_and_nowhere_else() -> None:
    assert not {i for x in sd.lower().leagues for i in x.ids} & set(LEAGUES)
    assert (sd.divisions()[435], sd.divisions()[492], sd.divisions()[184]) == (3, 3, 4)


# ── the zones of the 38 tables ─────────────────────────────────────────────

TITLE, UP, PLAYS_UP, NEXT = ("title", "title"), ("promotion", "promotion"), ("promotion", "playoff"), ("playoff", "playoff")
DOWN, STAYS, ABROAD = ("relegation", "relegation"), ("relegation", "relegation_playoff"), ("europe", "continental")
CL = {"UEFA": ("europe", "ucl"), "AFC": ("europe", "afc_cl"), "CAF": ("europe", "caf_cl")}


def places(*told: tuple[tuple[str, str], int, int]) -> dict[int, tuple[str, str]]:
    return {rank: zone for zone, first, last in told for rank in range(first, last + 1)}


SERIE_C = places((UP, 1, 1), (PLAYS_UP, 2, 10), (STAYS, 16, 19), (DOWN, 20, 20))
PRIMERA_FEDERACION = places((UP, 1, 1), (PLAYS_UP, 2, 5), (DOWN, 16, 20))
AFRICA = ((TITLE, 1, 1), (CL["CAF"], 2, 2), (ABROAD, 3, 3))
SIZE = {310: 10, 186: 16, 190: 11, 419: 12, 418: 10, 417: 12, 588: 12, 146: 8, 162: 10, 370: 12, 184: 10, 373: 10, 142: 16, 435: 20, 436: 20,
        110: 16, 494: 16, 339: 12, 234: 12, 274: 18, 699: 12, 408: 12, 382: 16, 138: 20, 942: 20, 943: 20, 322: 14, 387: 10, 278: 12, 200: 16,
        91: 10, 492: 18, 368: 8, 208: 10, 297: 18, 589: 8, 202: 16, 340: 14, 380: 11}
TOLD: dict[int, dict[int, tuple[str, str]]] = {
    408: places((TITLE, 1, 1)),  # it splits: the half gives no place
    186: places(*AFRICA, (DOWN, 14, 16)), 202: places(*AFRICA, (DOWN, 14, 16)), 200: places(*AFRICA, (STAYS, 13, 14), (DOWN, 15, 16)),
    419: places((TITLE, 1, 1), (("europe", "uecl"), 2, 3), (STAYS, 11, 11), (DOWN, 12, 12)),
    418: places((UP, 1, 1), (PLAYS_UP, 2, 2), (STAYS, 9, 9), (DOWN, 10, 10)),
    417: places((TITLE, 1, 1), (STAYS, 9, 10), (DOWN, 11, 12)), 588: places((DOWN, 11, 12)),
    274: places((TITLE, 1, 1), (ABROAD, 2, 2), (DOWN, 16, 18)), 278: places((CL["AFC"], 1, 1)),
    190: places((NEXT, 1, 6)), 162: places((NEXT, 1, 4)), 370: places((NEXT, 1, 6)), 322: places((NEXT, 1, 6)),
    184: places((UP, 1, 1), (PLAYS_UP, 2, 4), (STAYS, 10, 10)), 208: places((UP, 1, 1), (PLAYS_UP, 2, 2), (DOWN, 10, 10)),
    297: places((UP, 1, 2), (PLAYS_UP, 3, 6), (DOWN, 16, 18)),
    435: PRIMERA_FEDERACION, 436: PRIMERA_FEDERACION, 138: SERIE_C, 942: SERIE_C, 943: SERIE_C,
    494: {}, 340: {},  # not told, or no words at all
    339: places((NEXT, 1, 6)),  # IA-615: its rulebook
    380: places((TITLE, 1, 1), (DOWN, 11, 11)), 234: places((NEXT, 1, 6), (STAYS, 12, 12)),  # IA-618: their rulebooks
    # IA-610: the ones whose rulebook says what each place gives, and not the provider's words
    110: places((TITLE, 1, 1), (STAYS, 14, 14), (DOWN, 15, 16)), 310: places((TITLE, 1, 1), (STAYS, 9, 9), (DOWN, 10, 10)),
    382: places((NEXT, 1, 8), (STAYS, 14, 14), (DOWN, 15, 16)), 146: places((TITLE, 1, 1), (NEXT, 2, 4)),
    142: places((TITLE, 1, 1), (CL["UEFA"], 2, 3), (DOWN, 15, 16)), 91: places((TITLE, 1, 1), (CL["UEFA"], 2, 2)),
    373: places((TITLE, 1, 1), (("europe", "uecl"), 2, 3), (STAYS, 9, 9), (DOWN, 10, 10)), 368: places((TITLE, 1, 1)), 492: places((TITLE, 1, 1)),
    387: places((TITLE, 1, 1), (DOWN, 9, 10)), 699: places((UP, 1, 1), (PLAYS_UP, 2, 3), (DOWN, 11, 12)), 589: places((TITLE, 1, 1)),  # IA-677: Taiwan, active
}


@pytest.fixture
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)


def season_of(league: int) -> tuple[int, int]:
    return (league, 2027 if league == 340 else 2026)


@pytest.mark.usefixtures("_the_production_rule")
@pytest.mark.parametrize("league", sorted(TOLD))
def test_each_table_tells_only_the_places_its_rules_give(league: int) -> None:
    season, n = season_of(league), SIZE[league]
    conf = confederation(entry(league).country)
    for group, said in REVIEWED_WORDS[season].items():
        told = zw.told_table(league, season[1], group, n)
        words = dict(said) if told is None else zw.words(told, range(1, n + 1))
        rows = [ctx.TableRow(1000 + r, r, 3 * (n - r) + 2, 10, words.get(r)) for r in range(1, n + 1)]
        got = ctx.row_zones(rows, league_season=season, group=group, uefa=conf == "UEFA", confederation=conf, with_places=True)
        assert {team - 1000: zone for team, zone in (got or {}).items()} == TOLD[league], (season, group)


def test_the_leagues_without_a_table_of_this_season_tell_only_a_position() -> None:
    assert set(TOLD) == set(LEAGUES) - NOT_READ == set(SIZE)
    assert not [i for i in NOT_READ for s in (2026, 2027) if ctx.zone_review_of((i, s))]


def test_a_reserve_side_goes_up_where_its_first_team_is_two_divisions_above() -> None:
    """The table of 27-dic-2026: Athletic Club's second team 3rd of its group of Primera Federación, Lugo first."""
    assert not ctx.cannot_go_up("Athletic Club II", (435, 2026)) and not ctx.cannot_go_up("Juventus U23", (138, 2026))
    assert ctx.cannot_go_up("Real Sociedad II", (141, 2026)) and ctx.cannot_go_up("Jong Ajax", (89, 2026)), "one division below its first team's"
    assert ctx.cannot_go_up("Athletic Club II", (435, 2027)), "the next season is read again: a first team may have gone down"
    assert not ctx.cannot_go_up("Lugo", (435, 2026)) and not ctx.cannot_go_up(None, (141, 2026))
    words = dict(REVIEWED_WORDS[(435, 2026)]["Segunda B: Group 1"])
    rows = [ctx.TableRow(r, r, 60 - r, 17, words.get(r)) for r in range(1, 21)]
    third = ctx.stakes(rows, 3, 21, with_places=True, uefa=True, confederation="UEFA", ineligible=frozenset())
    sixth = ctx.stakes(rows, 6, 21, with_places=True, uefa=True, confederation="UEFA", ineligible=frozenset())
    assert third is not None and third.places is not None and third.places.place == "playoff"
    assert sixth is not None and sixth.zone is None and sixth.gap_up == 1, "the 6th is one point below the play-off, not in it"


def test_a_confederations_second_competition_is_a_place_abroad_and_not_its_champions_league() -> None:
    assert ctx.named_place("Promotion - CAF Confederation Cup (Qualification)", "CAF") == "continental"
    assert ctx.named_place("Promotion - CAF Champions League (Qualification)", "CAF") == "caf_cl"
    assert ctx.named_place("Promotion - AFC Challenge League", "AFC") == "continental"
    assert ctx.named_place("Promotion - CONCACAF Central American Cup", "CONCACAF") == "continental"
    assert ctx.named_place("Promotion - Conference League (Qualification)", "UEFA") == "uecl"
    assert ctx.split_group("Promotion - Leumit League (Promotion Group)") and not ctx.split_group("Promotion - Thai League 1")


def test_every_country_of_the_new_leagues_has_its_confederation() -> None:
    assert (confederation("Myanmar"), confederation("Chinese-Taipei"), confederation("Aruba")) == ("AFC", "AFC", "CONCACAF")
    assert confederation("Atlantis") is None and confederation("World") is None and continent("Suriname") == "América del Sur"
    for i in (i for b in EXPANSION["batches"] for i in b["leagues"] if i in CANDIDATES):
        country = str(CANDIDATES[i]["country"])
        assert country == "World" or confederation(country) is not None, country
