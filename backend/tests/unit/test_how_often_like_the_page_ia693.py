"""IA-693: how often a figure like this one comes true is one number. The page says it beside a forecast («de cada 100 pronósticos como este se cumplen 60», UX-617, UX-618, UX-623) and the
account of the match beside what it had said; the account read the whole ten points of its range and said 64 of the same 61 %."""

from __future__ import annotations

import re
from decimal import Decimal
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from fbi.api.contracts.intelligence import match_account as c20
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.transparency import CalibrationBin
from fbi.api.services import match_account, transparency
from fbi.api.services.aftermath import say, surprise

WEB = Path(__file__).resolve().parents[3] / "web" / "src" / "product" / "forecasts"
BIN = re.compile(r'bin\("([\d.]+)", "([\d.]+)", "([\d.]+)", "([\d.]+)"\)')
CASE = re.compile(r"expect\(happensOf\(BINS, ([\d.]+)\)\)\.(?:toBe\((\d+)\)|(toBeNull)\(\))")
BINS = [CalibrationBin(low=Decimal(a), high=Decimal(b), predicted=Decimal(c), observed=Decimal(d), n=500)
        for a, b, c, d in BIN.findall((WEB / "fixtures.ts").read_text(encoding="utf-8"))]
CASES = CASE.findall((WEB / "model.test.ts").read_text(encoding="utf-8"))


def row(market: str, outcome: str, p: int, line: float | None = None) -> dict[str, Any]:
    return {"market": market, "outcome": outcome, "line": line, "p": p}


def often(e: dict[str, Any], **record: list[CalibrationBin]) -> tuple[int, int] | None:
    got = match_account._like_it(e, {{"result": "1X2"}.get(k, k): v for k, v in record.items()})
    return None if isinstance(got, Missing) else (got.pct, got.matches)


def test_the_cases_of_the_web_are_read() -> None:
    assert len(BINS) == 6 and len(CASES) >= 7 and any(null for _, _, null in CASES)


@pytest.mark.parametrize(("share", "said", "null"), CASES)
def test_the_page_and_the_account_read_the_record_the_same_way(share: str, said: str, null: str) -> None:
    """The cases are the web's own (``model.test.ts``): whoever changes how the page reads the record finds out here that the account reads it too."""
    got = transparency.happens_of(BINS, float(share))
    assert (None if got is None else got[0]) == (None if null else int(said))


def test_a_range_beside_none_says_its_own() -> None:
    alone = [b for b in BINS if b.low == Decimal("0.6")]
    assert transparency.happens_of(alone, 0.61) == (64, 500)
    assert transparency.happens_of([], 0.61) is None


def test_who_wins_is_the_number_beside_the_forecast() -> None:
    assert often(row("1X2", "home", 6100), result=BINS) == (60, 500), "the whole range said 64"
    assert often(row("1X2", "draw", 6100), result=BINS) == (60, 500), "the record counts the three results alike"


def test_the_goals_and_both_scoring_are_read_from_the_side_the_record_counts() -> None:
    over = transparency.happens_of(BINS, 0.42)
    assert over is not None and over[0] == 43
    assert often(row("OU", "under", 5800, 2.5), OU=BINS) == (57, 500) and often(row("BTTS", "no", 5800), BTTS=BINS) == (57, 500)
    assert often(row("OU", "over", 6100, 2.5), OU=BINS) == (60, 500) and often(row("BTTS", "yes", 6100), BTTS=BINS) == (60, 500)


def test_without_a_record_and_for_the_counts_it_is_what_was_measured() -> None:
    assert often(row("1X2", "home", 6471)) == (64, 892), "a range at its own average says what it saw"
    assert often(row("1X2", "home", 6100)) == (60, 892), "and between two, what lies between"
    assert often(row("OU", "over", 6100, 3.5), OU=[]) == often(row("OU", "over", 6100, 2.5)), "the record counts 2.5 goals and no other line"
    assert often(row("corners", "over", 6600, 8.5), corners=BINS) == (65, 18774), "the record has no corners: a range alone says its own"
    assert often(row("cards", "over", 7100, 2.5)) == (71, 14164)
    assert often(row("BTTS", "yes", 7500)) is None, "33 matches say nothing"


def test_the_question_on_the_figure_says_the_number_that_stands_beside_the_favourite() -> None:
    """The account of the Emperor's Cup final said «se cumplen 44 de cada 100» of Kashima's 43 % and, among the questions, «ganan 46 de cada 100» (IA-710)."""
    teams, favourite = {"home": "Puerto Azul", "away": "Costa Verde"}, {"side": "away", "p": 0.61, "houses": 0.6}
    kept = {"happened": {"result": None, "events": None}, "played": {"absences": []}}
    beside = match_account._beside(kept, "away", favourite, {"1X2": BINS})
    asked = {"key": "cifra_inflada", "answer": "no", "facts": favourite}
    es, en = say.answered(asked, teams, beside)
    assert often(row("1X2", "away", 6100), result=BINS) == (60, 500)
    assert es == "No frente a las casas: la página le daba un 61 % a Costa Verde y las casas, un 60 %. De los equipos a los que la página da algo así ganan 60 de cada 100."
    assert en.endswith("Of the teams the page gives something like it, 60 in every 100 win.")
    nobody = match_account._beside(kept, "away", None, {"1X2": BINS})
    assert nobody == say.ALONE and say.answered({**asked, "answer": "no_se_sabe", "facts": {}}, teams, nobody) == say.NOBODY_KNOWS, "without a favourite there is no figure to count"


def test_the_ranges_that_were_measured_are_whole() -> None:
    """Three numbers a range: how many, how many came, and what was said on average - which is inside it."""
    for market, bands in surprise.rates()["bands"].items():
        for low, (n, came, said) in bands.items():
            assert 0 <= came <= n and float(low) <= said <= (1.0 if low == "0.8" else float(low) + 0.1), (market, low)
        kept = surprise.measured(market)
        assert [b["n"] for b in kept] == [n for n, _, _ in bands.values() if n >= surprise.LEAST_MATCHES]
        assert all(b["high"] == after["low"] for b, after in pairwise(kept)), market
    assert surprise.measured("offsides") == []


def test_the_contract_says_where_the_number_comes_from() -> None:
    assert "«Cómo le va a PrediGol»" in (c20.LikeIt.__doc__ or "")
