"""RP-11.2 (IA-243): the audit of the settlement states and the dependence of the parlays kept in the shadow (``parlay-states-audit-v1``),
pure part. The readings on the real tables are in ``tests/integration/test_parlay_states_audit.py``."""

from __future__ import annotations

import ast
import inspect
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from scripts import ia_parlays_v6 as script

from fbi.parlays import correlation, door, settlement_states, states_audit
from fbi.parlays.correlation import Estimate
from fbi.parlays.states_audit import Kept, Leg
from fbi.tracking import parlay_v6

BACKEND = Path(__file__).resolve().parents[2]
D = Decimal
DAY_1, DAY_2 = (7, "2026-11-28"), (7, "2026-11-29")
NEGATIVE = Estimate("home_win", -0.20, 0.05, 40, 900)
UNCERTAIN = Estimate("btts", 0.02, 0.05, 40, 900)
POSITIVE = Estimate("over_2_5", 0.20, 0.05, 40, 900)
THIN = Estimate("draw", -0.30, 0.05, 12, 200)
ESTIMATES = {e.market: e for e in (NEGATIVE, UNCERTAIN, POSITIVE, THIN)}


def leg(parlay: int, no: int, fixture: int, market: str = "1X2", selection: str = "Home", line: str = "0", *, p: float = 0.5, odds: float = 2.1,
        group: tuple[int, str] | None = DAY_1) -> Leg:
    return Leg(parlay, no, fixture, market, selection, D(line), odds, p, group)


def run(parlays: list[Kept], legs: list[Leg], **kw: Any) -> states_audit.Audit:
    return states_audit.audit(parlays, legs, can_push=kw.pop("can_push", script.could_push), estimates=kw.pop("estimates", ESTIMATES))


# ── the words are the ones of the code it audits ───────────────────────────────────────────────────────────

def test_the_rule_it_asks_again_is_parlay_v6s_and_the_door_asks_for_distinct_matches() -> None:
    assert script.could_push("OU", "Over", D("2.5")) is False and script.could_push("OU", "Over", D("2.0")) is True
    assert script.could_push("AH", "Home", D("-0.25")) is True and script.could_push("CORNERS", "Over", D("9.5")) is True
    assert all(not script.could_push(m, s, D(0)) for m, s in (("1X2", "Draw"), ("DC", "1X"), ("BTTS", "No")))
    assert "not v6.no_push(" in inspect.getsource(script.could_push)
    assert parlay_v6.MAX_PER_MATCH == 2, "parlay-v6 lets two legs of one match in: what the audit counts apart"
    assert "distinct_fixtures" in inspect.getsource(door), "and the door refuses them, always"
    for market in states_audit.GOALS:
        assert f'"{market}"' in inspect.getsource(parlay_v6.no_push), f"{market} is a market parlay-v6 takes legs from"
    assert states_audit.WINDOW_DAYS == 30 and D("2.5") == states_audit.MEASURED_TOTAL
    assert correlation.market_of("OU", "Over") == "over_2_5", "icc-v1 measures the totals at 2.5 only: the audit says so by the line"


def test_the_module_does_not_import_the_shadows_rule() -> None:
    tree = ast.parse((BACKEND / "src" / "fbi" / "parlays" / "states_audit.py").read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in imported if m.startswith("fbi.tracking")], "only the shadow's doors import fbi.tracking"
    code = (BACKEND / "src" / "fbi" / "parlays" / "states_audit.py").read_text().split('"""', 2)[2]
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|CREATE)\b", code), "every statement is a SELECT"
    importers = sorted(str(p.relative_to(BACKEND)) for p in [*(BACKEND / "src").rglob("*.py"), *(BACKEND / "scripts").glob("*.py"), *(BACKEND / "apps").rglob("*.py")]
                       if re.search(r"\bstates_audit\b", p.read_text()) and p.name != "states_audit.py")
    assert importers == ["scripts/ia_parlays_v6.py"]


# ── the audit ───────────────────────────────────────────────────────────────────────────

def test_a_parlay_of_lines_that_cannot_push_has_its_distribution_and_it_adds_up_to_one() -> None:
    a = run([Kept(1, 2, 0.30)], [leg(1, 1, 10, p=0.6, odds=1.8), leg(1, 2, 11, p=0.5)])
    assert (a.parlays, a.audited, a.not_one, a.could_push, a.same_match, a.product_differs, a.legs_missing) == (1, (1,), (), (), (), (), ())
    assert a.states_with_weight == {"win+loss": 2} and a.criterion_met is True
    three = run([Kept(2, 3, 0.6 * 0.5 * 0.4)], [leg(2, 1, 10, p=0.6), leg(2, 2, 11, p=0.5), leg(2, 3, 12, p=0.4)])
    assert three.audited == (2,) and three.product_differs == () and sum(three.marks.values()) == 3, "three legs, three pairs"


def test_a_leg_that_could_return_or_split_the_stake_gets_no_distribution_and_none_is_made_up() -> None:
    a = run([Kept(1, 2, 0.30), Kept(2, 2, 0.25)], [leg(1, 1, 10, "OU", "Over", "2.0", p=0.6), leg(1, 2, 11, p=0.5), leg(2, 1, 10), leg(2, 2, 11)])
    assert (a.could_push, a.audited, a.states_with_weight) == ((1,), (2,), {"win+loss": 2})
    assert a.criterion_met is False, "one parlay without a distribution: «in every parlay» does not hold"
    quarter = run([Kept(3, 2, 0.30)], [leg(3, 1, 10, "AH", "Home", "-0.25"), leg(3, 2, 11)])
    assert quarter.could_push == (3,) and quarter.audited == ()


def test_two_legs_of_one_match_are_never_combined_by_the_model_of_states() -> None:
    a = run([Kept(1, 2, 0.33)], [leg(1, 1, 10, "1X2", "Home", p=0.6), leg(1, 2, 10, "OU", "Over", "2.5", p=0.55)])
    assert (a.same_match, a.audited, a.criterion_met, a.cross_family_same_match) == ((1,), (), False, 0), "both of the goals family"
    mixed = run([Kept(2, 2, 0.3)], [leg(2, 1, 10, "1X2", "Home"), leg(2, 2, 10, "CORNERS", "Over", "9.5")])
    assert mixed.cross_family_same_match == 1 and mixed.could_push == (2,), "the pair EXP-E7's table is about, counted from what is stored"
    apart = run([Kept(3, 2, 0.25)], [leg(3, 1, 10, "1X2", "Home"), leg(3, 2, 11, "CORNERS", "Over", "9.5")], can_push=lambda *_: False)
    assert apart.cross_family_same_match == 0 and apart.audited == (3,), "different matches: not a pair of one match"


def test_the_product_kept_is_the_product_of_the_legs_within_what_rounding_allows() -> None:
    legs = [leg(1, 1, 10, p=0.612345, odds=1.8), leg(1, 2, 11, p=0.487654)]
    exact = 0.612345 * 0.487654
    assert run([Kept(1, 2, round(exact, 8))], legs).product_differs == ()
    assert run([Kept(1, 2, exact + 4e-6)], legs).product_differs == () and run([Kept(1, 2, exact + 6e-6)], legs).product_differs == (1,)
    assert run([Kept(1, 2, None)], legs).product_differs == (1,), "no product kept is not a product that agrees"
    assert run([Kept(1, 2, 0.5)], legs).product_differs == (1,)


def test_the_pairs_are_marked_by_the_measure_of_their_market_and_only_where_it_measures() -> None:
    def marks(first: Leg, second: Leg, **kw: Any) -> dict[str, int]:
        return dict(run([Kept(1, 2, first.p * second.p)], [first, second], **kw).marks)

    assert marks(leg(1, 1, 10), leg(1, 2, 11)) == {"dependiente_negativa": 1}, "home wins of one competition's day, measured below zero"
    assert marks(leg(1, 1, 10), leg(1, 2, 11, group=DAY_2)) == {"independiente": 1}, "another day: nothing shared"
    assert marks(leg(1, 1, 10), leg(1, 2, 11, group=None)) == {"independiente": 1}
    assert marks(leg(1, 1, 10, "BTTS", "Yes"), leg(1, 2, 11, "BTTS", "Yes")) == {"independiente": 1}, "an interval that holds zero"
    assert marks(leg(1, 1, 10, "OU", "Over", "2.5"), leg(1, 2, 11, "OU", "Over", "2.5")) == {"dependiente_positiva": 1}
    assert marks(leg(1, 1, 10, "OU", "Over", "3.5"), leg(1, 2, 11, "OU", "Over", "3.5")) == {"sin_medida": 1}, "icc-v1 measures 2.5 only"
    assert marks(leg(1, 1, 10, "1X2", "Draw"), leg(1, 2, 11, "1X2", "Draw")) == {"sin_medida": 1}, "too few days behind the measure"
    assert marks(leg(1, 1, 10), leg(1, 2, 11, "BTTS", "Yes")) == {"sin_medida": 1}, "two markets: nothing measures the pair"
    assert marks(leg(1, 1, 10), leg(1, 2, 11), estimates={}) == {"sin_medida": 1}
    assert marks(leg(1, 1, 10, "DC", "1X"), leg(1, 2, 11, "DC", "1X")) == {"sin_medida": 1}


def test_what_parlay_v6_kept_of_its_own_dependence_is_counted_by_source_for_every_parlay() -> None:
    kept = [Kept(1, 2, 0.25, ({"source": "measured_icc", "rho": -0.1},)), Kept(2, 2, 0.25, ({"source": "score_matrix"}, {"rho": 0.1})),
            Kept(3, 2, 0.25)]
    a = run(kept, [leg(1, 1, 10), leg(1, 2, 11), leg(2, 1, 10), leg(2, 2, 10, "OU", "Over", "2.5"), leg(3, 1, 10), leg(3, 2, 11)])
    assert a.stored_sources == {"measured_icc": 1, "score_matrix": 1, "sin_fuente": 1}, "the parlay of two legs of one match is counted too"
    assert a.same_match == (2,) and a.audited == (1, 3)


def test_a_parlay_whose_legs_are_not_all_there_is_said_and_no_parlay_is_no_data() -> None:
    a = run([Kept(1, 3, 0.125), Kept(2, 2, 0.25)], [leg(1, 1, 10), leg(1, 2, 11)])
    assert a.legs_missing == (1, 2) and a.audited == (1,) and a.product_differs == (1,), "two of three legs: its product cannot be the one kept"
    assert a.criterion_met is False
    said = "\n".join(states_audit.lines(window(a)))
    assert "Parlays cuyo número de patas guardado no es el de las patas leídas: 2 · 1, 2" in said
    nothing = run([], [])
    assert nothing.criterion_met is None and nothing.parlays == 0


def test_a_distribution_that_does_not_add_up_is_caught(monkeypatch: Any) -> None:
    monkeypatch.setattr(settlement_states, "check", lambda _d: False)
    a = run([Kept(1, 2, 0.25)], [leg(1, 1, 10), leg(1, 2, 11)])
    assert a.not_one == (1,) and a.audited == (1,) and a.criterion_met is False


# ── the report ──────────────────────────────────────────────────────────────────────────

def window(a: states_audit.Audit) -> states_audit.Window:
    return states_audit.Window(date(2026, 11, 1), date(2026, 11, 30), "decision-v2-shadow-v1", ("btts", "home_win"), a)


def test_the_report_says_the_criterion_first_and_why_a_parlay_has_no_distribution() -> None:
    kept = [Kept(1, 2, 0.25, ({"source": "measured_icc"},)), Kept(2, 2, 0.30), Kept(3, 2, 0.33, ({"source": "score_matrix"},)), Kept(4, 2, 0.9)]
    legs = [leg(1, 1, 10), leg(1, 2, 11), leg(2, 1, 10, "OU", "Over", "2.0"), leg(2, 2, 11), leg(3, 1, 10), leg(3, 2, 10, "OU", "Over", "2.5"),
            leg(4, 1, 10), leg(4, 2, 11)]
    w = window(run(kept, legs))
    text = "\n".join(states_audit.lines(w))
    assert "días 2026-11-01 a 2026-11-30" in text and "Criterio (los estados suman uno en todos los parlays en sombra): NO SE CUMPLE" in text
    assert "Parlays construidos: 4 · con distribución de estados: 2 · que no suman uno: 0" in text
    assert "podría devolver o partir la apuesta (no se guardó esa probabilidad y no se inventa): 1 · 2" in text
    assert "dos patas del mismo partido (la puerta de parlays exige partidos distintos): 1 · 3" in text
    assert "El producto guardado no es el de sus patas: 1 · 4" in text and "Patas por los estados con peso: win+loss 4" in text
    assert "por su marca: dependiente_negativa 2 (mercados con medida: btts, home_win)" in text
    assert "por su fuente: measured_icc 1, score_matrix 1" in text and "(los que cubre la tabla de EXP-E7): 0" in text
    doc = states_audit.as_json(w)
    assert (doc["criterion_met"], doc["parlays"], doc["audited"], doc["could_push"], doc["same_match"], doc["product_differs"]) == (False, 4, 2, [2], [3], [4])
    assert json.loads(json.dumps(doc)) == doc and doc["version"] == "parlay-states-audit-v1"


def test_an_empty_window_is_no_data_and_a_clean_one_is_met() -> None:
    empty = "\n".join(states_audit.lines(window(run([], []))))
    assert "SIN DATO: ningún parlay construido en la ventana" in empty and len(empty.splitlines()) == 2
    clean = "\n".join(states_audit.lines(window(run([Kept(1, 2, 0.25)], [leg(1, 1, 10), leg(1, 2, 11)]))))
    assert "): SE CUMPLE" in clean and "NO SE CUMPLE" not in clean and "número de patas guardado" not in clean


def test_a_long_list_is_cut_and_its_count_is_whole() -> None:
    kept = [Kept(i, 2, 0.25) for i in range(1, 46)]
    legs = [x for i in range(1, 46) for x in (leg(i, 1, 10), leg(i, 2, 10, "BTTS", "Yes"))]
    text = "\n".join(states_audit.lines(window(run(kept, legs))))
    assert "exige partidos distintos): 45 · 1, 2, 3" in text and ", 40 …" in text and ", 41" not in text
