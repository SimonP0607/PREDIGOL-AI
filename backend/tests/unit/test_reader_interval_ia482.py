"""IA-482: a reader gets no interval with the probability of a price (C-14) nor with a pick's figure and expected value (C-02)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fbi.api.contracts.intelligence.base import Missing, PctInterval, Probability
from fbi.api.contracts.intelligence.market_probs import MarketProbs
from fbi.api.contracts.intelligence.selection import Band, ExpectedValue, SelectionIntelligence
from fbi.api.services import market_probs, selection_intelligence

EXAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence"
AT = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
NONE = Missing(missing_reason="sin_datos")


def figure(interval: tuple[int, int] | Missing) -> Probability:
    return Probability.of(0.56, calibration="calibrada", as_of=AT, origin="forecast-v1", evaluation=NONE, evaluation_version=NONE,
                          interval=interval)


def load(contract: str, name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((EXAMPLES / contract / name).read_text(encoding="utf-8"))
    return data


def test_a_figure_loses_only_its_interval() -> None:
    with_band = figure((56, 57))
    bare = market_probs.without_interval(with_band)
    assert isinstance(bare.interval_pct, Missing) and bare.interval_pct.missing_reason == "sin_datos"
    assert bare.model_dump(exclude={"interval_pct"}) == with_band.model_dump(exclude={"interval_pct"})
    already = figure(NONE)
    assert market_probs.without_interval(already) is already


def test_the_readers_prices_carry_no_interval_and_nothing_else_changes() -> None:
    answer = MarketProbs.model_validate(load("C-14", "partido.public.json"))
    first = answer.markets.items[0]
    banded = first.selections[0].model_copy(update={"model": figure((55, 58))})
    answer = answer.model_copy(update={"markets": answer.markets.model_copy(update={"items": [
        first.model_copy(update={"selections": [banded, *first.selections[1:]]}), *answer.markets.items[1:]]})})
    read = market_probs.for_reader(answer)
    models = [s.model for m in read.markets.items for s in m.selections if isinstance(s.model, Probability)]
    assert models and all(isinstance(p.interval_pct, Missing) for p in models)
    assert isinstance(answer.markets.items[0].selections[0].model, Probability)
    assert isinstance(answer.markets.items[0].selections[0].model.interval_pct, PctInterval)  # the answer given is not changed in place

    def bare(a: MarketProbs) -> Any:
        d = a.model_dump(mode="json")
        for m in d["markets"]["items"]:
            for s in m["selections"]:
                if isinstance(s.get("model"), dict):
                    s["model"].pop("interval_pct", None)
        return d
    assert bare(read) == bare(answer)


def test_an_answer_without_prices_is_given_as_it_is() -> None:
    answer = MarketProbs.model_validate(load("C-14", "sin_precios.public.json"))
    assert market_probs.for_reader(answer) is answer


def test_the_readers_pick_carries_no_interval_of_its_figure_nor_of_its_value() -> None:
    answer = SelectionIntelligence.model_validate(load("C-02", "publicada.public.json"))
    answer = answer.model_copy(update={
        "probability": Probability.of(0.56, calibration="sin_calibrar", as_of=AT, origin="forecast-v1", evaluation=NONE,
                                      evaluation_version=NONE, interval=(52, 60)),
        "expected_value": ExpectedValue(pct=4.2, interval_pct=Band(low=-1.0, high=9.5))})
    read = selection_intelligence.for_reader(answer)
    assert isinstance(read.probability, Probability) and isinstance(read.probability.interval_pct, Missing)
    assert isinstance(read.expected_value, ExpectedValue) and isinstance(read.expected_value.interval_pct, Missing)
    assert read.probability.pct == 56 and read.expected_value.pct == 4.2
    assert read.model_dump(exclude={"probability", "expected_value"}) == answer.model_dump(exclude={"probability", "expected_value"})
    assert selection_intelligence.for_reader(read) is read
