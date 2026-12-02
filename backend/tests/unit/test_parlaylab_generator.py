"""IA-257: the generator of the parlay laboratory is deterministic, stratified, budgeted and never assumes independence it cannot defend."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fbi.parlaylab import generator as g

T0 = datetime(2026, 12, 3, 20, 0, tzinfo=UTC)


def leg(fixture: int, market: str = "1X2", selection: str = "home", *, odds: str = "1.80", p: str = "0.60", day_offset: int = 0, home: int | None = None,
        away: int | None = None, books: int = 5, p_low: str | None = "0.52", p_high: str | None = "0.68", line: str = "0") -> g.PoolLeg:
    kickoff = T0 + timedelta(days=day_offset, minutes=fixture)
    return g.PoolLeg(pick_id=fixture * 10, fixture_id=fixture, kickoff_at=kickoff, day=kickoff.date().isoformat(), home_team_id=home or fixture * 2,
                     away_team_id=away or fixture * 2 + 1, competition_id=fixture % 3, market_key=market, selection=selection, line=Decimal(line),
                     odds=Decimal(odds), p_model=Decimal(p), p_low=None if p_low is None else Decimal(p_low),
                     p_high=None if p_high is None else Decimal(p_high), p_market=Decimal("0.5"), n_bookmakers=books, price_at=T0)


def pool(n: int = 40) -> list[g.PoolLeg]:
    out: list[g.PoolLeg] = []
    for f in range(1, n + 1):
        out.append(leg(f, odds=str(1.5 + (f % 7) * 0.25), day_offset=f % 3))
        out.append(leg(f, "OU", "over", odds="1.90", p="0.55", line="2.5", day_offset=f % 3))
    return out


def test_the_same_pool_and_wave_give_the_same_combinations() -> None:
    a, _ = g.generate(pool(), wave="2026-12-03#0")
    b, _ = g.generate(list(reversed(pool())), wave="2026-12-03#0")
    assert [c.key for c in a] == [c.key for c in b]
    assert [c.key for c in a] != [c.key for c in g.generate(pool(), wave="2026-12-03#1")[0]]


def test_the_budget_and_the_strata_are_respected() -> None:
    combos, rep = g.generate(pool(), wave="w", budget=g.Budget(max_combos=200))
    assert 0 < len(combos) <= 200 and len({c.key for c in combos}) == len(combos)
    assert {c.n_legs for c in combos} <= {2, 3, 4, 5}
    assert any(c.structure == "same_match" for c in combos) and any(c.structure == "distinct" for c in combos)
    assert rep.combos == len(combos) and sum(rep.by_stratum.values()) == len(combos)
    assert len({c.band for c in combos}) >= 3, "several bands of combined odds are drawn, not only the likeliest"
    assert all(c.band == n.split(":")[1] for c in combos for n in [c.stratum] if c.structure == "distinct")


def test_the_time_budget_stops_the_draw_without_changing_the_finished_strata() -> None:
    ticks = iter(range(0, 10_000))
    combos, rep = g.generate(pool(), wave="w", budget=g.Budget(max_combos=200, max_seconds=3), clock=lambda: float(next(ticks)))
    assert rep.stopped_by == "time" and len(combos) < 200
    full, _ = g.generate(pool(), wave="w", budget=g.Budget(max_combos=200))
    assert {c.key for c in combos} <= {c.key for c in full}


def test_a_big_pool_is_cut_to_the_budget_deterministically() -> None:
    big = pool(60)
    a, ra = g.generate(big, wave="w", budget=g.Budget(max_combos=50, max_pool=30))
    b, _ = g.generate(big, wave="w", budget=g.Budget(max_combos=50, max_pool=30))
    assert ra.pool_used == 30 and [c.key for c in a] == [c.key for c in b]


def test_two_legs_of_one_match_are_never_given_a_joint_probability_by_product() -> None:
    same = g.build([leg(1), leg(1, "OU", "over", line="2.5")], structure="same_match", stratum="s2:any")
    assert same.p_joint is None and same.p_joint_method == "not_computed" and not same.eligible
    assert "dos_patas_del_mismo_partido" in same.exploratory_reasons and same.dependence[0]["kind"] == "same_match"


def test_a_team_in_two_legs_is_exploratory_and_has_no_product() -> None:
    c = g.build([leg(1, home=7), leg(2, home=7)], structure="distinct", stratum="d2:x")
    assert c.p_joint is None and "equipo_repetido" in c.exploratory_reasons and not c.eligible


def test_distinct_matches_get_the_product_and_it_is_said_to_be_an_assumption() -> None:
    c = g.build([leg(1), leg(2, odds="2.00", p="0.55")], structure="distinct", stratum="d2:x")
    assert c.p_joint == Decimal("0.33000000") and c.combined_odds == Decimal("3.6000") and c.p_joint_method == "product_independent"
    assert c.eligible and c.exploratory_reasons == () and c.dependence[0]["kind"] in {"assumed_independent", "same_competition_day"}
    assert c.ev == Decimal("0.188000")


def test_each_rule_a_leg_breaks_makes_the_combination_exploratory_and_says_which() -> None:
    bad = [leg(1, books=2), leg(2, odds="3.40"), leg(3, p="0.40", odds="2.00"), leg(4, line="0.25", selection="home"), leg(5, p_low=None)]
    reasons = {r for x in bad for r in x.passes_rules()}
    assert reasons == {"pocas_casas", "cuota_sobre_el_tope", "sin_valor_al_precio", "linea_de_cuarto", "intervalo_ancho_o_sin_medir"}
    c = g.build([bad[0], leg(9)], structure="distinct", stratum="d2:x")
    assert not c.eligible and "pata:pocas_casas" in c.exploratory_reasons


def test_the_key_depends_on_the_odds_so_a_new_price_is_a_new_combination() -> None:
    a = g.build([leg(1), leg(2)], structure="distinct", stratum="x")
    b = g.build([leg(1, odds="1.85"), leg(2)], structure="distinct", stratum="x")
    assert a.key != b.key and a.key == g.build([leg(2), leg(1)], structure="distinct", stratum="x").key


def test_with_too_few_matches_nothing_is_forced() -> None:
    combos, _ = g.generate([leg(1), leg(2)], wave="w", budget=g.Budget(max_combos=100))
    assert all(c.n_legs == 2 or c.structure == "same_match" for c in combos)


def test_a_third_of_the_distinct_budget_is_drawn_only_from_legs_that_pass_every_rule() -> None:
    combos, rep = g.generate(pool(), wave="w", budget=g.Budget(max_combos=300))
    good = [c for c in combos if c.stratum.startswith("e")]
    assert good and all(not x.passes_rules() for c in good for x in c.legs)
    assert all(c.eligible or c.exploratory_reasons == ("equipo_repetido",) for c in good), "only a repeated team can still keep one out"
    assert rep.eligible >= len(good) // 2
