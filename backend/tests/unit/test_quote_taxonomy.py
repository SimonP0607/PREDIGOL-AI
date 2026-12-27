"""The registry of the provider's bets (plan F1, the price clock)."""

from __future__ import annotations

import json
from pathlib import Path

from fbi.odds.quote_current import market_key, market_rank
from fbi.odds.quote_extract import EXTRACTOR_VERSION
from fbi.odds.quote_parse import SCHEMAS
from fbi.odds.quote_taxonomy import (
    AMENDED,
    EXTRACTED,
    PERIODS,
    SHOWN,
    STATUSES,
    SUBJECTS,
    TAXONOMY_VERSION,
    catalogue_specs,
    extracted_specs,
    known_bet_ids,
    same_name,
    spec_for,
    version_of,
)
from fbi.providers.api_football.normalize import PREMATCH_BETS

CATALOGUE = Path(__file__).parents[2] / "docs" / "api-football" / "catalogues" / "bets_prematch.json"


def catalogue() -> dict[int, str]:
    return {int(b["id"]): str(b["name"]) for b in json.loads(CATALOGUE.read_text())}


def test_every_bet_of_the_providers_catalogue_is_classified() -> None:
    """A bet the taxonomy has not seen would arrive as 'unclassified': visible, but not a decision. Today the registry
    says something about each of the 338, so a gap here means the catalogue moved and the taxonomy did not."""
    missing = sorted(set(catalogue()) - known_bet_ids())
    assert not missing, f"bets in the provider's catalogue that the taxonomy does not classify: {missing}"


def test_the_taxonomy_knows_no_bet_the_catalogue_does_not() -> None:
    """A typo in an id would silently classify (and maybe extract) somebody else's bet."""
    extra = sorted(known_bet_ids() - set(catalogue()))
    assert not extra, f"bet ids in the taxonomy that the provider's catalogue does not list: {extra}"


def test_the_names_of_the_extracted_bets_are_the_catalogue_names() -> None:
    """The extractor refuses a bet whose name in the payload is not the one registered (a provider renumbering must refuse
    prices, never relabel them). A hand-typed name that is not the catalogue's would refuse every price of the bet."""
    names = catalogue()
    wrong = [(s.bet_id, s.name, names.get(s.bet_id)) for s in EXTRACTED if not same_name(s.name, names.get(s.bet_id, ""))]
    assert not wrong, wrong


def test_the_five_bets_the_live_pipeline_reads_are_extracted_under_its_own_ids_and_names() -> None:
    by_key = {s.market_key: s for s in EXTRACTED if s.market_key}
    assert set(by_key) == set(PREMATCH_BETS)
    for key, bet in PREMATCH_BETS.items():
        spec = by_key[key]
        assert (spec.bet_id, spec.name) == (bet.bet_id, bet.name), key
        assert spec.schema == "legacy", "the five are read by the pipeline's own function, so the two series cannot disagree"


def test_every_extracted_bet_has_a_reader_and_a_consistent_line_policy() -> None:
    for spec in extracted_specs():
        assert spec.extract
        assert spec.schema in SCHEMAS, spec
        assert spec.period in PERIODS and spec.subject in SUBJECTS and spec.status in STATUSES, spec
        lined = spec.schema in {"ou", "ou_half", "ah"} or (spec.schema == "legacy" and spec.market_key in {"OU", "AH"})
        assert spec.has_line == lined, f"{spec.bet_id} {spec.name}: has_line must follow its schema"
        if spec.line_is_signed:
            assert spec.has_line, spec
        if spec.away_line_negated:
            assert spec.line_is_signed, spec


def test_a_bet_reclassified_after_the_version_carries_its_own_and_the_extractor_does_not_start_again() -> None:
    """BE-144: a new ``TAXONOMY_VERSION`` reads every payload ever stored again and rewrites its rows (8.9 GiB). One more bet switched on moves
    only its own row."""
    assert set(AMENDED) == {77, 170, 171, 173, 175} | {s.bet_id for s in SHOWN} and f"qx-1/{TAXONOMY_VERSION}" == EXTRACTOR_VERSION
    for bet_id, version in AMENDED.items():
        assert bet_id in known_bet_ids() and version == f"{TAXONOMY_VERSION}/{bet_id}" and version_of(bet_id) == version
    assert version_of(45) == TAXONOMY_VERSION


def test_the_corners_of_the_first_half_are_the_only_half_extracted_and_only_at_half_lines() -> None:
    halves = [s for s in EXTRACTED if s.family == "corners" and s.period != "FT"]
    assert [(s.bet_id, s.period, s.subject, s.kind, s.schema, s.has_line) for s in halves] == [(77, "1H", "match", "over_under", "ou_half", True)]
    assert [s.bet_id for s in EXTRACTED if s.schema == "ou_half"] == [77]
    assert market_key(77, "1H", "match") == "corners_over_under.1H.match" and market_rank(58) < market_rank(77) < market_rank(307)


def test_the_bets_on_the_score_are_read_off_the_book_and_never_stored_as_history() -> None:
    """IA-574 and IA-577: the page of the match shows them; ``market.odds_quotes`` does not grow by them."""
    assert [(s.bet_id, s.family, s.kind, s.schema, s.has_line, s.line_is_signed, s.away_line_negated) for s in SHOWN[:3]] == [
        (9, "result", "european_handicap", "eh", True, True, False), (21, "goals", "odd_even", "oe", False, False, False),
        (10, "goals", "exact_score", "score", False, False, False)]
    names = catalogue()
    for spec in SHOWN:
        assert spec.shown and not spec.extract and spec_for(spec.bet_id) == spec and spec.schema in SCHEMAS and same_name(spec.name, names[spec.bet_id])
        inferred = spec_for(99_999, spec.name)  # the period and whose goals they are, as the provider's own name says them
        assert spec.bet_id in AMENDED and spec.family in {"result", "goals", "goals_half", "corners", "cards"}
        assert (spec.period, spec.subject) == (inferred.period, inferred.subject), spec
        if spec.kind == "asian_handicap":
            assert spec.has_line and spec.line_is_signed and spec.away_line_negated, "read like bet 4: the home handicap printed on both rows"
    assert set(catalogue_specs()) == {*EXTRACTED, *SHOWN} and not any(s.shown for s in extracted_specs())
    assert market_key(9, "FT", "match") == "result_european_handicap.FT.match" and market_key(21, "FT", "match") == "goals_odd_even.FT.match"
    assert market_key(10, "FT", "match") == "goals_exact_score.FT.match" and market_rank(2) < market_rank(9) < market_rank(5) < market_rank(21) < market_rank(10)


def test_no_bet_is_extracted_twice() -> None:
    ids = [s.bet_id for s in EXTRACTED]
    assert len(ids) == len(set(ids))


def test_the_extracted_set_is_the_plans_families_and_nothing_else() -> None:
    """Result and goals markets around the five, goals by half, corners, cards, team shots and fouls (IA-568). Players, goalkeepers,
    timing and the other sports stay in RAW (extracting is a cost, not-extracting loses nothing)."""
    families = {s.family for s in EXTRACTED}
    assert families <= {"result", "goals", "goals_half", "corners", "cards", "shots", "fouls"}, families
    for spec in EXTRACTED:
        assert spec.subject in {"match", "home", "away"}, f"a player or a goalkeeper must not be extracted: {spec}"


def test_a_bet_nobody_classified_is_unclassified_and_not_extracted() -> None:
    spec = spec_for(99999, "Something New")
    assert spec.family == "unclassified" and not spec.extract and spec.status == "NOT_MODELABLE"
    assert spec.name == "Something New"


def test_a_parked_bet_takes_its_period_and_subject_from_its_name() -> None:
    spec = spec_for(73, "Goal Line (2nd Half)")
    assert spec.period == "2H" and not spec.extract
    assert spec_for(72, "Goal Line (1st Half)").period == "1H"
    assert spec_for(264, "Player Shots").subject == "player"


def test_the_names_compare_without_caring_for_case_or_spacing() -> None:
    assert same_name("Goals  Over/Under", "goals over/under")
    assert not same_name("Goals Over/Under", "Goals Over/Under First Half")


def test_the_handicaps_by_half_are_extracted_with_the_convention_measured_on_their_own_prices() -> None:
    """Bets 19 and 104 repeat the HOME handicap on both rows exactly like bet 4 (measured on the server on 22 Oct 2026), so they
    are extracted with the away row negated; the other relatives of bet 4 stay parked until someone measures them."""
    for bet_id, name, period in ((4, "Asian Handicap", "FT"), (19, "Asian Handicap First Half", "1H"),
                                 (104, "Asian Handicap (2nd Half)", "2H")):
        spec = spec_for(bet_id, name)
        assert spec.extract and spec.name == name and spec.period == period, bet_id
        assert (spec.schema == "ah" or bet_id == 4) and spec.line_is_signed and spec.away_line_negated, bet_id
    assert spec_for(19).family == spec_for(104).family == "goals_half"
    assert not spec_for(56).extract and not spec_for(81).extract, "corner and card handicaps wait for their own measurement"
