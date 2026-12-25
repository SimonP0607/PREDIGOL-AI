"""IA-557 (the owner's sixth axis, 25 Dec 2026): the double chance of the families is stated WHOLE - its three outcomes overlap and add up
to two - and one stored before, at half its value, is read as it was stated (``fbi.market.coherence``, ``fbi.families.rows``,
``fbi.families.score``, ``fbi.api.services.forecast``)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import forecast as page
from fbi.families import rows, score
from fbi.families.fit import NO_DISPERSION, Dispersion, Prediction, prediction
from fbi.market import catalogue
from fbi.market import coherence as c
from fbi.odds.quote_taxonomy import extracted_specs

KEYS = catalogue.key_defs(list(extracted_specs()))
AVAILABLE = frozenset(KEYS)
AT = datetime(2026, 12, 25, 18, tzinfo=UTC)


def _pred(home: float, away: float, d: Dispersion = NO_DISPERSION) -> Prediction:
    return prediction(home, away, d)


FIRST, SECOND = _pred(0.55, 0.40), _pred(0.70, 0.55)
CORNERS = _pred(5.6, 4.4, Dispersion(0.12, 0.12, 0.09))
YELLOW = _pred(2.1, 2.3, Dispersion(0.10, 0.10, 0.06))


def _families() -> dict[str, dict[str, float]]:
    markets = [*rows.goals_by_half_markets(FIRST, SECOND, available=AVAILABLE),
               *rows.count_markets(CORNERS, prefix="CORNERS", total_lines=(9.5,), side_lines=(4.5,), available=AVAILABLE),
               *rows.count_markets(YELLOW, prefix="YELLOW", total_lines=(3.5,), side_lines=(1.5,), available=AVAILABLE)]
    return {m.market_key: dict(m.outcomes) for m in markets if m.line == 0.0}


@pytest.mark.parametrize(("key", "result"), [("DC_1H", "1X2_1H"), ("DC_2H", "1X2_2H"), ("CORNERS_DC", "CORNERS_1X2"), ("YELLOW_DC", "YELLOW_1X2")])
def test_a_double_chance_of_a_family_is_the_sum_of_its_two_outcomes_and_the_three_add_up_to_two(key: str, result: str) -> None:
    stated = _families()
    dc, three = stated[key], stated[result]
    assert list(dc) == ["1X", "12", "X2"], "in the words and the order of the price tables"
    assert sum(three.values()) == pytest.approx(1.0, abs=1e-12)
    assert sum(dc.values()) == pytest.approx(2.0, abs=1e-9), "two outcomes of three, three times: never one"
    assert dc == pytest.approx({"1X": three["Home"] + three["Draw"], "12": three["Home"] + three["Away"], "X2": three["Draw"] + three["Away"]})
    for selection, parts in c.DOUBLE_CHANCE.items():
        if selection in dc:
            assert all(dc[selection] >= three[p] for p in parts), "a double chance is at least as likely as either outcome it is made of"
    assert all(0.0 < p < 1.0 for p in dc.values())


def test_every_other_market_of_a_family_still_adds_up_to_one() -> None:
    markets = [*rows.goals_by_half_markets(FIRST, SECOND, available=AVAILABLE),
               *rows.count_markets(CORNERS, prefix="CORNERS", total_lines=(8.5, 9.5), side_lines=(4.5,), available=AVAILABLE)]
    seen = {m.market_key for m in markets}
    assert {"DC_1H", "DC_2H", "CORNERS_DC"} <= seen
    for m in markets:
        assert m.total == pytest.approx(1.0 if KEYS[m.market_key].is_exclusive else 2.0, abs=1e-9), m.market_key


def test_a_result_that_is_almost_sure_states_a_double_chance_that_is_never_one() -> None:
    sure = c.double_chances(1.0 - 2e-9, 1e-9, 1e-9)
    assert sure["1X"] == sure["12"] == 1.0 - c.DC_CLIP and sure["X2"] == c.DC_CLIP
    assert c.DC_CLIP == rows.CLIP


def test_a_key_is_a_double_chance_exactly_when_the_catalogue_says_its_outcomes_overlap() -> None:
    assert KEYS, "the catalogue derives keys"
    overlapping = {key for key, definition in KEYS.items() if not definition.is_exclusive}
    assert overlapping >= {"DC_1H", "DC_2H", "CORNERS_DC", "YELLOW_DC"}
    assert {key for key in KEYS if c.is_double_chance(key)} == overlapping
    assert c.is_double_chance("DC") and not c.is_double_chance("1X2") and not c.is_double_chance("DCX") and not c.is_double_chance("CORNERS_DCX")


def test_a_set_stored_at_half_is_read_at_twice_what_it_says_and_a_whole_one_as_it_is() -> None:
    whole = {"1X": 0.898, "12": 0.916, "X2": 0.186}
    halved = {k: v / 2 for k, v in whole.items()}
    assert c.double_chance_halved(list(halved.values())) and not c.double_chance_halved(list(whole.values()))
    assert c.double_chance_whole(halved) == pytest.approx(whole)
    assert c.double_chance_whole(whole) == whole
    assert c.double_chance_ok(list(c.double_chance_whole(halved).values()))


def test_what_is_not_the_three_outcomes_of_a_double_chance_is_left_alone() -> None:
    result = {"Home": 0.386, "Draw": 0.158, "Away": 0.456}
    assert c.double_chance_whole(result) == result, "the three outcomes of a result add up to one and are not a double chance"
    two = {"1X": 0.4, "12": 0.4}
    assert c.double_chance_whole(two) == two and not c.double_chance_halved(list(two.values()))
    assert c.double_chance_whole({}) == {}


def test_a_halved_outcome_that_was_almost_sure_is_read_below_one() -> None:
    read = c.double_chance_whole({"1X": 0.5, "12": 0.499999, "X2": 0.000001})
    assert read["1X"] == 1.0 - c.DC_CLIP and 0.0 < read["X2"] < 1.0


def _row(key: str, selection: str, p: float, *, fixture: int = 1, known_at: datetime = AT, model: str = "family-corners_ft") -> score.Row:
    return score.Row(fixture, model, key, Decimal(0), selection, p, known_at)


def test_the_scoreboard_grades_a_double_chance_of_before_with_what_was_stated() -> None:
    before = [_row("CORNERS_DC", "1X", 0.449), _row("CORNERS_DC", "12", 0.458), _row("CORNERS_DC", "X2", 0.093)]
    since = [_row("CORNERS_DC", "1X", 0.80, fixture=2), _row("CORNERS_DC", "12", 0.90, fixture=2), _row("CORNERS_DC", "X2", 0.30, fixture=2)]
    others = [_row("CORNERS_1X2", "Home", 0.386), _row("CORNERS_1X2", "Draw", 0.158), _row("CORNERS_1X2", "Away", 0.456),
              score.Row(1, "family-corners_ft", "CORNERS_OU", Decimal("9.5"), "Over", 0.495, AT)]
    read = score.whole_double_chances([*before, *since, *others])
    assert [r.p for r in read[:3]] == pytest.approx([0.898, 0.916, 0.186]), "twice what the rows of before say: what was stated"
    assert read[3:] == [*since, *others], "a set that adds up to two and every other market come back as they are"
    assert [(r.fixture_id, r.key, r.selection, r.known_at) for r in read] == [(r.fixture_id, r.key, r.selection, r.known_at)
                                                                              for r in [*before, *since, *others]]


def test_three_rows_that_are_not_one_writing_are_left_alone() -> None:
    later = datetime(2026, 12, 25, 21, tzinfo=UTC)
    mixed = [_row("DC_1H", "1X", 0.40, model="family-goals_halves"), _row("DC_1H", "12", 0.35, model="family-goals_halves"),
             _row("DC_1H", "X2", 0.25, model="family-goals_halves", known_at=later)]
    assert score.whole_double_chances(mixed) == mixed
    half = [_row("DC_1H", "1X", 0.40, model="family-goals_halves"), _row("DC_1H", "12", 0.35, model="family-goals_halves")]
    assert score.whole_double_chances(half) == half


def _stored(key: str, selection: str, p: str, *, line: str = "0") -> dict[str, Any]:
    return {"market_key": key, "line": Decimal(line), "family": "CORNERS", "selection": selection, "model_name": "family-corners_ft",
            "calibration": "UNCALIBRATED", "basis": "no_champion", "known_at": AT, "data_cutoff_ts": AT, "p": Decimal(p), "p_lo": None,
            "p_hi": None, "p_model": Decimal(p)}


def test_the_preview_shows_a_double_chance_of_before_as_it_was_stated() -> None:
    before = [_stored("CORNERS_DC", "1X", "0.449000"), _stored("CORNERS_DC", "12", "0.458000"), _stored("CORNERS_DC", "X2", "0.093000")]
    others = [_stored("CORNERS_OU", "Over", "0.495000", line="9.5"), _stored("CORNERS_OU", "Under", "0.505000", line="9.5")]
    shown = page.whole_double_chances([*before, *others])
    assert [(r["selection"], r["p"], r["p_model"]) for r in shown[:3]] == [
        ("1X", Decimal("0.898"), Decimal("0.898")), ("12", Decimal("0.916"), Decimal("0.916")), ("X2", Decimal("0.186"), Decimal("0.186"))]
    assert shown[3:] == others
    assert before[0]["p"] == Decimal("0.449000"), "the rows it was given are not changed"
    whole = [_stored("CORNERS_DC", "1X", "0.898000"), _stored("CORNERS_DC", "12", "0.916000"), _stored("CORNERS_DC", "X2", "0.186000")]
    assert page.whole_double_chances(whole) == whole
