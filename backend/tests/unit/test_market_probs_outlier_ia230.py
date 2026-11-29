"""IA-230: C-14's mark «se puede añadir a Mi parlay» makes the check of the outlier price the server makes when the leg comes in.

Plan PM's shadow of the matrix found it on 28-nov-2026: 638 selections of 321 matches (extreme lines: over 3.5, over 6.5, under 0.5, over 4.5)
that C-14 marked ``ok`` and ``validate_parlay`` refused with ``outlier_price`` - the page offered what the server would not take."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import get_args

import pytest

from fbi.api.contracts.intelligence.market_probs import ParlayFlag, ParlayReason
from fbi.api.services.market_probs import _parlay_flag
from fbi.market.eligibility import Verdict
from fbi.odds.quote_current import CurrentQuote
from fbi.userdata.records import OUTLIER_EDGE, outlier_price

AT = datetime(2034, 3, 1, 12, tzinfo=UTC)
TAKEN = Verdict(True, "ok")


def best(odds: str) -> CurrentQuote:
    return CurrentQuote(bookmaker_id=1, bookmaker="Casa 1", bet_id=5, family="goals", period="FT", subject="match", kind="over_under",
                        has_line=True, market_key="OU", provider_name="", selection="Over", line=Decimal("6.5"), odds=Decimal(odds),
                        captured_at=AT, since=AT)


def fair(p: float) -> tuple[float, int, datetime]:
    """A row of ``fbi.market.in_force.implied``: the consensus, the houses and its moment."""
    return (p, 3, AT)


def test_a_price_far_above_its_fair_price_is_not_offered_and_says_why() -> None:
    flag = _parlay_flag(TAKEN, best("26.00"), fair(0.05))  # 26 x 0.05 = 1.30: 30 % above the fair price
    assert (flag.allowed, flag.reason) == (False, "precio_atipico")


def test_a_price_near_its_fair_price_is_offered_as_before() -> None:
    flag = _parlay_flag(TAKEN, best("1.04"), fair(0.95))
    assert (flag.allowed, flag.reason) == (True, "ok")


def test_the_limit_is_the_servers_own_and_a_price_exactly_on_it_is_taken() -> None:
    assert Decimal("0.25") == OUTLIER_EDGE, "the gate's limit: a change there moves this mark with it"
    assert _parlay_flag(TAKEN, best("2.50"), fair(0.5)).allowed, "2.50 x 0.5 - 1 = 0.25 exactly: not above the limit"
    assert not _parlay_flag(TAKEN, best("2.51"), fair(0.5)).allowed


def test_a_selection_the_rule_refuses_keeps_the_rules_reason() -> None:
    """The server never reaches the price of a leg its rule refuses (``_catalogue_leg`` returns no price), so the mark keeps that reason."""
    for reason in ("interruptor_apagado", "menos_de_3_casas", "linea_de_cuarto", "empezado", "sin_cobertura", "sin_regla", "no_ofrecer"):
        flag = _parlay_flag(Verdict(False, reason), best("26.00"), fair(0.05))
        assert (flag.allowed, flag.reason) == (False, reason)


def test_without_a_consensus_there_is_nothing_to_compare_and_the_rule_decides() -> None:
    """``outlier_price`` says no when the fair price is missing; the mark does the same."""
    assert _parlay_flag(TAKEN, best("26.00"), None).allowed
    assert outlier_price({"best_odds": Decimal("26.00"), "p_fair": None}) is False


@pytest.mark.parametrize("odds", ["1.01", "1.50", "2.00", "3.40", "7.50", "13.00", "26.00", "101.00"])
@pytest.mark.parametrize("p", [0.0123456789, 0.05, 0.0961538, 0.1249999, 0.125, 0.3333333, 0.5, 0.62, 0.9871])
def test_the_mark_and_the_server_agree_on_every_price(odds: str, p: float) -> None:
    """The server's leg (``fbi.userdata.records._catalogue_leg``) rounds the consensus to six places before it compares: the mark compares the
    same two numbers, so there is no price the page offers and the server refuses, nor the other way."""
    server = outlier_price({"best_odds": Decimal(odds), "p_fair": Decimal(str(round(p, 6)))})
    assert _parlay_flag(TAKEN, best(odds), fair(p)).allowed is (not server)


def test_the_contract_names_the_reason_and_keeps_its_rule() -> None:
    assert "precio_atipico" in get_args(ParlayReason)
    assert ParlayFlag(allowed=False, reason="precio_atipico").reason == "precio_atipico"
    with pytest.raises(ValueError, match="allowed exactly when its reason is ok"):
        ParlayFlag(allowed=True, reason="precio_atipico")
