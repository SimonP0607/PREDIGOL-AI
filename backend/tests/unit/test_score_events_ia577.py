"""The other bets the houses price on the goals, the corners and the cards (sixth axis, IA-577). Pure: no database.

One definition says how a selection settles and how likely it is, so the test of one is the test of the other: the chance of a bet is the sum of the
chances of the scores it settles as won on, half by half. Then that they add up with the figures a reader already sees, that every bet that is shown
has its rule, its code and its test, and that the handicaps of corners and cards are the difference between the two sides."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from itertools import product
from math import comb
from pathlib import Path

import numpy as np
import pytest
from scripts import ia_reader_lines as tool

from fbi.api.services import reader_lines as service
from fbi.core import selection_words as words
from fbi.families import rows
from fbi.families.fit import Dispersion, prediction
from fbi.forecasting import score_matrix as sm
from fbi.market import coherence, in_force, score_events
from fbi.market import reader_lines as rl
from fbi.market.catalogue import OPEN_OUTCOMES, market_key_for
from fbi.market.rules import RULES_BY_KEY, rule_for
from fbi.odds.quote_current import MARKET_CODES
from fbi.odds.quote_parse import HALF_LINE_KINDS, reads_line
from fbi.odds.quote_taxonomy import SHOWN, BetSpec
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status
from tests.unit.test_reader_lines_ia571 import CALIBRATED, EVERY, said, sets_of, stated_of

D = Decimal
SHARE = rl.FIRST_HALF
LOCALES = Path(__file__).resolve().parents[3] / "web" / "src" / "locales"
EVENTS = sorted(service.EVENTS.items())


@pytest.fixture(scope="module")
def r() -> service.ReaderLines:
    return service.ReaderLines(gate=EVERY, stated=stated_of(CALIBRATED), signed={}, counts={})


def ways(score: sm.ScoreMatrix) -> Iterator[tuple[tuple[int, int, int, int], float]]:
    """Every way the goals can fall in the halves, by hand: each goal in the first with probability ``SHARE``."""
    n = score.p.shape[0]
    for h, a in product(range(n), range(n)):
        for h1, a1 in product(range(h + 1), range(a + 1)):
            split = comb(h, h1) * SHARE ** h1 * (1 - SHARE) ** (h - h1) * comb(a, a1) * SHARE ** a1 * (1 - SHARE) ** (a - a1)
            yield (h1, a1, h - h1, a - a1), float(score.p[h, a]) * split


def columns(goals: tuple[int, int, int, int]) -> dict[str, int | None]:
    h1, a1, h2, a2 = goals
    return {"goals_ft_home": h1 + h2, "goals_ft_away": a1 + a2, "goals_1h_home": h1, "goals_1h_away": a1, "goals_2h_home": h2, "goals_2h_away": a2}


def test_the_chance_of_a_bet_is_the_sum_of_the_scores_it_wins_on(r: service.ReaderLines) -> None:
    assert r.whole is not None
    every = [(columns(goals), p) for goals, p in ways(r.whole.goals.score) if p > 1e-12]
    for unit, spec in EVENTS:
        rule = rule_for(spec)
        assert rule is not None, unit
        line = tool.lines_of(spec)[-1]
        for selection in (*tool.asked(spec)[:2], tool.asked(spec)[-1]):
            exact = sum(p for goals, p in every if settle_numbers(rule, spec.kind, spec.subject, selection, line, goals) == Status.WIN)
            assert said(r, unit, selection, line) == (pytest.approx(exact, abs=1e-9) if rl.sayable(exact) else None), (unit, selection)


def test_they_add_up_with_what_a_reader_already_sees(r: service.ReaderLines) -> None:
    def p(unit: str, selection: str, line: str = "0") -> float:
        found = said(r, unit, selection, line)
        assert found is not None, (unit, selection, line)
        return found

    for result in ("Home", "Draw", "Away"):
        assert p("1X2BTTS", f"{result}/Yes") + p("1X2BTTS", f"{result}/No") == pytest.approx(p("1X2", result), abs=1e-6)
        assert p("1X2OU", f"{result}/Over", "2.5") + p("1X2OU", f"{result}/Under", "2.5") == pytest.approx(p("1X2", result), abs=1e-6)
    assert p("OUBTTS", "Over/Yes", "2.5") + p("OUBTTS", "Over/No", "2.5") == pytest.approx(p("OU", "Over", "2.5"), abs=1e-6)
    assert p("CLEAN_HOME", "Yes") == pytest.approx(p("OU_AWAY", "Under", "0.5")) and p("CLEAN_HOME", "No") == pytest.approx(p("OU_AWAY", "Over", "0.5"))
    assert p("NIL", "Home") < min(p("1X2", "Home"), p("CLEAN_HOME", "Yes")) and p("NIL", "Home") + p("1X2BTTS", "Home/Yes") == pytest.approx(p("1X2", "Home"), abs=1e-6)
    assert p("EXACT", "0") == pytest.approx(p("CS", "0:0")) == pytest.approx(p("MARGIN", "No goal")) == pytest.approx(p("BAND", "0-1") - p("EXACT", "1"))
    assert p("EXACT", "3+") == pytest.approx(p("OU", "Over", "2.5")) and p("EXACT_1H", "1+") == pytest.approx(p("OU_1H", "Over", "0.5"))
    assert p("MARGIN", "1 by 1") == pytest.approx(p("EH", "Draw", "-1")) and p("MARGIN", "Score Draw") + p("MARGIN", "No goal") == pytest.approx(p("1X2", "Draw"), abs=1e-6)
    assert p("WINBOTH", "Home") < p("1X2", "Home") < p("WINEITHER", "Home") and p("GOALBOTH", "Yes") > p("GOALBOTH_HOME", "Yes") > p("BTTSBOTH", "Yes")
    assert p("OE_HOME", "Odd") + p("OE_HOME", "Even") == pytest.approx(1.0) and p("CS_2H", "1:0") > p("CS_1H", "2:0")


@pytest.mark.parametrize(("kind", "subject", "selection", "goals", "wins"), [
    ("result_and_btts", "match", "Home/Yes", (1, 0, 1, 1), True), ("result_and_btts", "match", "Home/No", (1, 0, 1, 1), False),
    ("clean_sheet", "home", "Yes", (0, 0, 1, 0), True), ("clean_sheet", "away", "Yes", (0, 0, 1, 0), False),
    ("win_to_nil", "match", "Home", (0, 0, 0, 0), False), ("win_to_nil", "match", "Away", (0, 1, 0, 0), True),
    ("exact_count", "home", "2", (1, 3, 1, 0), True), ("exact_count", "match", "4+", (1, 3, 1, 0), True), ("exact_count", "match", "6+", (1, 3, 1, 0), False),
    ("count_band", "match", "2-3", (1, 1, 1, 0), True), ("count_band", "match", "2-3", (1, 0, 0, 0), False),
    ("winning_margin", "match", "2 by 4+", (0, 3, 0, 2), True), ("winning_margin", "match", "1 by 1", (0, 1, 2, 0), True),
    ("winning_margin", "match", "No goal", (0, 0, 1, 1), False), ("winning_margin", "match", "Score Draw", (0, 0, 1, 1), True),
    ("win_both_halves", "match", "Home", (1, 0, 2, 1), True), ("win_both_halves", "match", "Home", (1, 0, 1, 1), False),
    ("win_either_half", "match", "Away", (2, 0, 0, 1), True), ("win_either_half", "match", "Home", (0, 0, 1, 1), False),
    ("score_in_both_halves", "away", "Yes", (0, 1, 0, 2), True), ("score_in_both_halves", "match", "Yes", (1, 0, 0, 1), True),
    ("score_in_both_halves", "home", "No", (1, 0, 0, 1), True), ("btts_in_both_halves", "match", "Yes", (1, 1, 1, 0), False)])
def test_how_each_settles(kind: str, subject: str, selection: str, goals: tuple[int, int, int, int], wins: bool) -> None:
    rule = RULES_BY_KEY["goals_halves@v1" if kind in score_events.ON_BOTH_HALVES else "goals_ft@v1"]
    assert settle_numbers(rule, kind, subject, selection, D(0), columns(goals)) == (Status.WIN if wins else Status.LOSS)
    assert settle_numbers(rule, kind, subject, selection, D(0), dict.fromkeys(columns(goals))) is None, "a score that is not known settles nothing"


def test_a_selection_nobody_understands_is_refused() -> None:
    for kind, selection in (("result_and_btts", "Home"), ("result_and_btts", "X/Yes"), ("result_and_btts", "Home/Maybe"), ("exact_count", "2-3"),
                            ("winning_margin", "3 by 1"), ("win_to_nil", "Draw"), ("clean_sheet", "Home"), ("count_band", "many")):
        with pytest.raises(ValueError, match="unknown"):
            score_events.on_one_count(kind, "home", selection, 0, 1, 0)
    with pytest.raises(ValueError, match="half line"):
        score_events.on_one_count("result_and_total", "match", "Home/Over", D(3), 1, 0)
    with pytest.raises(ValueError, match="unknown"):
        score_events.on_both_halves("win_both_halves", "match", "Yes", (1, 0), (1, 0))


def test_every_bet_that_is_shown_is_understood_from_end_to_end() -> None:
    codes = set()
    for spec in SHOWN:
        key, rule = market_key_for(spec), rule_for(spec)
        assert key is not None and rule is not None and spec.bet_id in MARKET_CODES, spec
        codes.add((MARKET_CODES[spec.bet_id], spec.period, spec.subject))
        assert spec.has_line == (spec.kind in {"european_handicap", "asian_handicap", "three_way_total", *score_events.LINED}), spec
    assert len(codes) == len(SHOWN), "no two of them would share a place on the page"
    one_by_one = {market_key_for(s) for s in SHOWN if s.kind == "exact_score" or s.kind in (*score_events.ON_ONE_COUNT, *score_events.ON_BOTH_HALVES)}
    assert one_by_one | {"HTFT"} == rl.OPEN_UNITS, "and half time / full time, whose nine results are let through one by one too (IA-597)"
    assert set(service.EVENTS) == {k for k in rl.OPEN_UNITS if not k.startswith("CS") and k != "HTFT"}
    assert score_events.LINED == HALF_LINE_KINDS, "one rule for the lines that are read"
    joined, corners = next(s for s in SHOWN if s.bet_id == 25), next(s for s in SHOWN if s.bet_id == 85)
    assert reads_line(joined, D("2.5")) and not reads_line(joined, D(3)) and reads_line(corners, D(10)) and not reads_line(corners, D("9.5"))


def test_a_price_implies_a_probability_only_where_the_outcomes_are_all_there_and_apart() -> None:
    from fbi.market.catalogue import KINDS

    open_ones = {kind for kind, (_, outcomes) in KINDS.items() if outcomes == OPEN_OUTCOMES}
    assert open_ones | score_events.NOT_EXCLUSIVE == coherence.OPEN_KINDS
    at = datetime(2026, 12, 26, tzinfo=UTC)
    from fbi.odds.quote_current import CurrentQuote

    def quote(spec: BetSpec, selection: str, odds: str, book: int) -> CurrentQuote:
        return CurrentQuote(bookmaker_id=book, bookmaker=f"Casa {book}", bet_id=spec.bet_id, family=spec.family, period=spec.period, subject=spec.subject,
                            kind=spec.kind, has_line=spec.has_line, market_key=None, provider_name=spec.name, selection=selection, line=D(0), odds=D(odds),
                            captured_at=at, since=at)

    nil, both = next(s for s in SHOWN if s.bet_id == 36), next(s for s in SHOWN if s.bet_id == 24)
    assert in_force.implied([quote(nil, s, "3.4", n) for s in ("Home", "Away") for n in (1, 2)]) == {}
    found = in_force.implied([quote(both, s, "5.5", n) for s in tool.asked(both) for n in (1, 2)])
    assert len(found) == 6 and sum(p for p, _, _ in found.values()) == pytest.approx(1.0)


def test_the_handicaps_of_corners_are_the_difference_between_the_two_sides() -> None:
    match = prediction(5.4, 4.6, Dispersion(0.09, 0.10, 0.02))
    markets = rows.count_markets(match, prefix="CORNERS", total_lines=[x + 0.5 for x in range(4, 16)], side_lines=[x + 0.5 for x in range(1, 10)],
                                 available=frozenset({"CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY", "CORNERS_1X2"}))
    r = service.ReaderLines(gate=EVERY, stated={}, signed={}, counts=sets_of(markets))
    joint = np.outer(match.pmf_home, match.pmf_away)
    i, j = np.indices(joint.shape)
    for line in ("-2.5", "-0.5", "1.5"):
        exact = float(joint[i - j + float(line) > 0].sum())
        assert said(r, "CORNERS_AH", "Home", line) == pytest.approx(exact, abs=1e-3)
        assert said(r, "CORNERS_AH", "Away", str(-D(line))) == pytest.approx(1 - exact, abs=1e-3)
    assert said(r, "CORNERS_AH", "Home", "-0.5") == pytest.approx(said(r, "CORNERS_1X2", "Home")), "half a corner is who takes more"
    whole = said(r, "CORNERS_AH", "Home", "-1")
    assert whole == pytest.approx(float(joint[i - j > 1].sum()) / float(1 - joint[i - j == 1].sum()), abs=1e-3), "level, the stake comes back"
    three = [said(r, "CORNERS_EH", s, "-1") for s in ("Home", "Draw", "Away")]
    assert sum(x or 0 for x in three) == pytest.approx(1.0) and three[1] == pytest.approx(float(joint[i - j == 1].sum()), abs=1e-3)
    sides = [said(r, "CORNERS_OXU", s, "10") for s in ("Over", "Exactly", "Under")]
    assert sum(x or 0 for x in sides) == pytest.approx(1.0) and sides[0] == pytest.approx(said(r, "CORNERS_OU", "Over", "10.5"))
    assert said(r, "CORNERS_OE", "Odd") == pytest.approx(float(match.pmf_total[1::2].sum()), abs=1e-3)
    assert said(r, "CORNERS_OXU", "Over", "9.5") is None and said(r, "CARDS_AH", "Home", "-0.5") is None, "no cards were stated"
    assert settle_numbers(RULES_BY_KEY["corners_ft@v1"], "three_way_total", "match", "Exactly", D(10), {"corners_ft_home": 6, "corners_ft_away": 4}) == Status.WIN


@pytest.mark.parametrize(("key", "chosen", "line", "es", "en"), [
    ("goals_result_btts.FT.match", "Home/Yes", "0", "Junior y ambos marcan", "Junior and both score"),
    ("goals_result_btts.FT.match", "Draw/No", "0", "Empate y no marcan ambos", "Draw and not both score"),
    ("goals_result_total.FT.match", "Away/Over", "2.5", "Cali y más de 2,5", "Cali and over 2.5"),
    ("goals_total_btts.FT.match", "Under/Yes", "3.5", "Ambos marcan y menos de 3,5", "Both score and under 3.5"),
    ("goals_exact_total.1H.match", "1", "0", "1 gol", "1 goal"), ("goals_exact_total.FT.home", "3+", "0", "3 goles o más", "3 goals or more"),
    ("goals_total_bands.FT.match", "2-3", "0", "2 o 3 goles", "2 or 3 goals"), ("goals_total_bands.FT.match", "0-2", "0", "De 0 a 2 goles", "0 to 2 goals"),
    ("goals_winning_margin.FT.match", "2 by 4+", "0", "Cali por 4 o más", "Cali by 4 or more"),
    ("goals_winning_margin.FT.match", "Score Draw", "0", "Empate con goles", "Draw with goals"),
    ("goals_win_to_nil.FT.match", "Home", "0", "Junior", "Junior"), ("goals_clean_sheet.FT.away", "Yes", "0", "Sí", "Yes"),
    ("halves_btts_both.FT.match", "No", "0", "No", "No"), ("halves_win_both.FT.match", "Away", "0", "Cali", "Cali"),
    ("corners_three_way.FT.match", "Exactly", "10", "Exactamente 10", "Exactly 10"),
    ("corners_european_handicap.FT.match", "Draw", "2", "Empate (Junior +2)", "Draw (Junior +2)"),
    ("cards_asian_handicap.FT.match", "Away", "0.5", "Cali +0,5", "Cali +0.5"),
    ("goals_result_total.FT.match", "Home/Maybe", "2.5", "Home/Maybe 2,5", "Home/Maybe 2.5")])
def test_the_file_of_a_reader_says_them_as_the_page(key: str, chosen: str, line: str, es: str, en: str) -> None:
    assert words.selection(key, chosen, D(line), home="Junior", away="Cali", lang="es") == es
    assert words.selection(key, chosen, D(line), home="Junior", away="Cali", lang="en") == en


def test_the_words_of_two_things_at_once_are_the_pages() -> None:
    for n, lang in enumerate(("es", "en")):
        event = json.loads((LOCALES / lang / "match.json").read_text(encoding="utf-8"))["catalog"]["event"]
        flat: dict[str, str] = {}

        def walk(at: str, x: dict[str, object], flat: dict[str, str] = flat) -> None:
            for k, v in x.items():
                if isinstance(v, dict):
                    walk(f"{at}{k}.", v)
                else:
                    flat[f"{at}{k}"] = str(v)

        walk("", event)
        assert {k: v[n] for k, v in words.EVENTS.items()} == flat
