"""IA-731: whether several things of one match come in together as often as Mi parlay says (``SA-IA731-JUNTAS``), asked of matches nobody had seen. Pure: the reading is
``tests/integration/test_one_match_db_ia731.py``."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache

import numpy as np
import pytest
from scripts import forward_tests as ft

from fbi.parlays import one_match, together
from fbi.parlays.one_match import COMBINATIONS, Played
from fbi.picks.settlement import Status, market_outcome
from fbi.research import protocol

PAGES = (((0.52, 0.26, 0.22), 0.54), ((0.38, 0.29, 0.33), 0.46), ((0.19, 0.24, 0.57), 0.58), ((0.68, 0.19, 0.13), 0.61))
"""What the pages of four matches say: who wins and over 2.5. In the third the favourite is away."""
account = lru_cache(maxsize=None)(together.goals_of)


@pytest.fixture(autouse=True)
def once(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """The account of each page's goals is looked for once."""
    monkeypatch.setattr(one_match, "goals_of", account)
    yield


def season(*, each: int = 750, days: int = 30, what: Callable[[np.ndarray], np.ndarray] = lambda p: p) -> list[Played]:
    """So many matches of each page, ending as often in each score as ``what`` makes of its account: no luck in it."""
    out = []
    for n, (result, over) in enumerate(PAGES):
        goals = account(result, over)
        assert goals is not None
        p = what(goals.matrix.p)
        ends = np.searchsorted((p / p.sum()).ravel().cumsum(), (np.arange(each) + 0.5) / each)
        out += [Played(n * each + k, date(2027, 1, 3) + timedelta(days=k * 7 % days), result, over, int(cell // p.shape[1]), int(cell % p.shape[1])) for k, cell in enumerate(ends)]
    return out


def more_goals(p: np.ndarray) -> np.ndarray:
    i, j = np.indices(p.shape)
    return p * np.exp(0.12 * (i + j))


def test_the_rule_is_the_one_of_its_protocol() -> None:
    p = protocol.require(one_match.PROTOCOL)
    assert one_match.ASKED == (3000, 6000) and "3.000 partidos en 28 días distintos o más; la ampliación, 6.000" in p.min_sample and one_match.DAYS == 28
    assert "más de 2 puntos" in p.pass_rule and one_match.CLOSE == 2 and "más de 3,5 errores estándar" in p.reject_rule and one_match.SURE == 3.5
    assert "3-ene-2027" in p.data and date(2027, 1, 3) == one_match.SINCE and "Veintidós combinaciones" in p.data and len(COMBINATIONS) == 22


def test_no_two_combinations_ask_the_same_of_a_score() -> None:
    def asks(of: tuple[str, ...], at_home: bool) -> tuple[bool, ...]:
        things = one_match._things(of, at_home)
        return tuple(all(market_outcome(t.market, t.selection, t.line, i, j) is Status.WIN for t in things) for i in range(8) for j in range(8))

    assert len({asks(of, True) for of in COMBINATIONS}) == len(COMBINATIONS)
    for of in COMBINATIONS:  # the favourite away is the same match seen from the other side
        there, here = asks(of, False), asks(of, True)
        assert [there[8 * j + i] for i in range(8) for j in range(8)] == list(here), of


def test_what_it_asks_is_what_a_reader_is_answered() -> None:
    (result, over), goals = PAGES[0], account(*PAGES[0])
    (gap,) = [g for g in one_match.gaps([Played(1, date(2027, 1, 3), result, over, 2, 1)])[0] if g.of == ("does_not_lose", "under_3_5", "both")]
    told = together.together([together.Thing("DC", "1X", Decimal(0), 0.78), together.Thing("OU", "Under", Decimal("3.5"), 0.71),
                              together.Thing("BTTS", "Yes", Decimal(0), 0.56)], goals)
    assert told.p is not None and (round(gap.said, 6), gap.came, gap.matches) == (round(100 * told.p, 6), 100.0, 1)


def test_it_passes_when_what_is_said_is_what_happens() -> None:
    found = one_match.judge(season())
    assert (found["verdict"], found["matches"], found["days"], found["without"], found["wrong"]) == ("pasa", 3000, 30, 0, [])
    assert abs(found["furthest"][1]) < 0.3 and len(found["combinations"]) == 22 and {n for _, _, n in found["combinations"].values()} == {3000}


def test_it_does_not_when_the_matches_have_more_goals_than_their_pages_say() -> None:
    found = one_match.judge(season(what=more_goals))
    assert found["verdict"] == "no_pasa" and "over_2_5+both" in found["wrong"] and abs(found["furthest"][1]) > 2


def test_a_miss_that_may_be_chance_is_asked_once_more_and_nothing_else(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(one_match, "SURE", 1e9)
    rows = season(what=more_goals)
    assert one_match.judge(rows)["verdict"] == "inconcluso" and one_match.judge(rows, widened=True) == {"verdict": "sin_muestra", "matches": 3000}
    assert ft.VERDICTS["inconcluso"] == "inconcluso" and [t.sizes for t in ft.TESTS if t.protocol == one_match.PROTOCOL] == [(3000, 6000)]


def test_it_takes_the_first_days_whole_that_hold_enough_whenever_it_is_looked_at() -> None:
    rows = season(each=800, days=32)
    taken = one_match.first(rows, 2700)
    assert taken is not None and len({r.day for r in taken}) == 28 and len(taken) == 2800 and max(r.day for r in taken) == date(2027, 1, 30)
    assert one_match.first([r for r in rows if r.day <= date(2027, 1, 30)], 2700) == taken, "the days after do not change it"
    assert one_match.first([r for r in rows if r.day < date(2027, 1, 30)], 2000) is None, "matches enough and not days"


def test_a_match_whose_goals_nobody_states_says_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(one_match, "goals_of", lambda result, over: None)
    assert one_match.gaps(season(each=2)) == ([], 8)


def test_where_one_thing_already_holds_the_other_there_is_no_figure() -> None:
    """As in Mi parlay: of a side that wins 99.9 % of the times «gana» and «no pierde» are one bet."""
    sure = Played(1, date(2027, 1, 3), (0.52, 0.26, 0.22), 0.54, 1, 0)
    things = [together.Thing("1X2", "Home", Decimal(0), 1.0), together.Thing("DC", "1X", Decimal(0), 1.0)]
    assert together.together(things, account(sure.result, sure.over)).problem == "repetida"
    assert all(together.together(one_match._things(of, r.favourite_at_home), account(r.result, r.over)).p is not None for of in COMBINATIONS for r in season(each=1))
