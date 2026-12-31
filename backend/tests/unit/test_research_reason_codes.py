"""C-11 1.1 (AP-A04, AP-A05): every reason the research writes has its code, read from the very sentences ``fbi.research.roles.model_role`` produces - so a
change of wording that loses a code fails here, not in the console - and from the sentences the weekly research left stored (retired, IA-684): those are
kept here word for word, for the console still reads those rows. An unknown sentence has no code."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast, get_args

import pytest

from fbi.api.contracts.research import ResearchEntry
from fbi.research.reason_codes import CODES, ReasonCode, reason_code
from fbi.research.roles import model_role


def comparison(mean: float, lo: float, hi: float, n: int = 1700, blocks: int = 60) -> Any:
    verdict = "better" if hi < 0 else "worse" if lo > 0 else "inconclusive"
    return SimpleNamespace(logloss_diff=SimpleNamespace(mean=mean, lo=lo, hi=hi), n_common=n, verdict=verdict,
                           n_blocks=blocks)


def blend(w: float, lo: float, hi: float, *, beats: bool) -> Any:
    return SimpleNamespace(w_test=w, w_test_lo=lo, w_test_hi=hi, adds_information=lo > 0, blend_beats_market=beats,
                           diff_mean=-0.01 if beats else 0.01, diff_lo=-0.02 if beats else 0.0,
                           diff_hi=-0.001 if beats else 0.02)


@pytest.mark.parametrize(("vs", "bl", "role", "code"), [
    (None, None, "RESEARCH", "sin_partidos_comunes"),
    (comparison(-0.02, -0.03, -0.01), None, "CHALLENGER", "mejor_que_mercado"),
    (comparison(0.01, -0.01, 0.02), blend(0.3, 0.1, 0.5, beats=True), "CHALLENGER", "aporta_informacion"),
    (comparison(0.02, 0.01, 0.03), blend(0.0, -0.1, 0.1, beats=False), "REJECTED", "rechazado_peor_que_mercado"),
    (comparison(0.02, 0.01, 0.03), None, "REJECTED", "rechazado_peor_que_mercado"),
    (comparison(0.0, -0.01, 0.01), None, "RESEARCH", "evidencia_insuficiente"),
])
def test_each_role_of_a_model_has_its_code(vs: Any, bl: Any, role: str, code: str) -> None:
    r = model_role(cast(Any, vs), cast(Any, bl), champion="pinnacle/closing/shin")
    assert (r.role, reason_code(r.reason)) == (role, code)


@pytest.mark.parametrize(("stored", "code"), [
    ("12 matches with a forecast and a closing price on 3 days: fewer than 50 matches or 5 days, not judged", "muestra_insuficiente"),
    ("0 matches with a forecast and a closing price on 0 days: fewer than 50 matches or 5 days, not judged", "muestra_insuficiente"),
    ("beats the closing consensus prospectively: log loss vs the close -0.0200 [-0.0300, -0.0100] on 400 matches; no blend weight", "mejor_que_mercado"),
    ("worse than the closing consensus and adds nothing to it: log loss vs the close +0.0200 [+0.0100, +0.0300] on 400 matches; "
     "blend weight +0.000 [-0.100, +0.100]", "rechazado_peor_que_mercado"),
    ("the evidence cannot tell: log loss vs the close +0.0000 [-0.0100, +0.0100] on 400 matches; no blend weight", "evidencia_insuficiente"),
])
def test_the_reasons_the_weekly_research_left_stored_keep_their_codes(stored: str, code: str) -> None:
    assert reason_code(stored) == code


def test_the_two_market_reasons_have_their_codes() -> None:
    assert reason_code("lowest log loss of the de-vigged market baselines, 0.95000 on the 1700 fixtures every one of "
                       "them priced") == "campeon_mercado"
    assert reason_code("a market variant: log loss 0.96000, +0.01000 against the champion on the same 1700 "
                       "fixtures") == "variante_mercado"


@pytest.mark.parametrize("reason", [None, "", "because", "12 matches with a forecast", "Worse than the champion"])
def test_an_unknown_reason_has_no_code(reason: str | None) -> None:
    assert reason_code(reason) is None


def test_the_codes_are_the_contracts_and_an_older_entry_still_reads() -> None:
    assert get_args(ReasonCode) == CODES
    base = {"experiment_id": 1, "name": "x", "kind": "backtest", "model_family": "m", "role": None, "role_reason": None,
            "segment": None, "finished_at": None, "data_as_of": None, "metrics": {}}
    for code in CODES:
        assert ResearchEntry.model_validate(base | {"role_reason_code": code}).role_reason_code == code
    with pytest.raises(ValueError):
        ResearchEntry.model_validate(base | {"role_reason_code": "worse"})
    old = {"experiment_id": 1, "name": "x", "kind": "backtest", "model_family": "m", "role": "REJECTED",
           "role_reason": "worse than the champion and adds nothing to it", "segment": None, "finished_at": None,
           "data_as_of": None, "metrics": {}}
    entry = ResearchEntry.model_validate(old)  # an answer without the new field (the API before C-11 1.1)
    assert entry.role_reason_code is None
