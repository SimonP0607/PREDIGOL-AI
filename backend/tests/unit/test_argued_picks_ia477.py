"""IA-477: the pick of the day chosen by its argument (``daily-set-v8``, ``fbi.picks.argued``) - the pure rules."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from fbi.intel import state_v2
from fbi.picks import argued, news_link
from fbi.picks.daily import AiView, Ranked
from fbi.picks.why import argument_size

D = Decimal
AT = datetime(2032, 8, 1, 12, tzinfo=UTC)
DAY = date(2032, 8, 1)


def row(n: int = 1, *, p_raw: str = "0.62", p_low: str | None = "0.55", price: str = "1.90", p_fair: str = "0.50", hours: float = 6,
        market: str = "1X2", selection: str = "Home", competition: int = 7, pick_id: int | None = None) -> dict[str, Any]:
    return {"pick_id": pick_id or n, "fixture_id": n, "kickoff_at": AT + timedelta(hours=hours), "fixture_status": "scheduled",
            "home_team_id": 100 + 2 * n, "away_team_id": 101 + 2 * n, "market_key": market, "selection": selection, "line": D(0),
            "pick_status": "shadow", "model_status": "active", "p_model": D(p_raw), "p_push": None, "p_low": None if p_low is None else D(p_low),
            "p_fair": D(p_fair), "best_odds": D(price), "price_at": AT - timedelta(minutes=20), "n_bookmakers": 5, "competition_id": competition,
            "model": "elo_ologit", "model_version_id": 3, "bookmaker": "Pinnacle", "bookmaker_id": 9}


def decision(n: int = 1, *, p_cal: str | None = "0.55", reasons: tuple[str, ...] = ("ev_cal_below",), market: str = "1X2",
             selection: str = "Home") -> dict[str, Any]:
    return {"id": 900 + n, "fixture_id": n, "market_key": market, "selection": selection, "line": D(0), "known_at": AT - timedelta(hours=1),
            "checkpoint": "T-6h", "state": "RECHAZADO", "reasons": list(reasons), "p_cal": None if p_cal is None else D(p_cal)}


def one(n: int = 1, **kw: Any) -> tuple[Ranked, argued.Band]:
    """A selection through the figure and the value gate."""
    cal = kw.pop("p_cal", "0.55")
    kept, _ = argued.calibrated([row(n, **kw)], [decision(n, p_cal=cal, market=kw.get("market", "1X2"), selection=kw.get("selection", "Home"))])
    passed, stops = argued.gated(kept, at=AT)
    assert passed, stops
    return passed[0]


def view(x: Ranked, *, review: str | None = "APPROVE", searched: bool = True, day_pass: bool = True, ready: bool = True,
         mode: str = "shadow") -> AiView:
    c = x.leg.candidate
    reviews = {} if review is None else {c.selection_key: {"id": 1, "decision": review, "engine_version": "rules-review-v2+none", "model": None,
                                                          "reviewed_at": AT, "confidence": D("0.6"), "output": {"reason": "prueba"}}}
    return AiView(reviews=reviews, mode=mode, day_passed=frozenset({c.fixture_id} if day_pass else ()),
                  searched=frozenset({c.fixture_id} if searched else ()), days_ready=frozenset({DAY} if ready else ()))


GOOD = argued.Argument("en_conflicto", ("cifra_distinta",), 2, False, "El equipo elegido ganó 6 de sus 8 partidos en casa esta temporada.", 1)


def test_the_switch_is_off_unless_the_word_is_argued() -> None:
    assert not argued.enabled({})
    assert not argued.enabled({argued.SWITCH: "legacy"}) and not argued.enabled({argued.SWITCH: "on"})
    assert argued.enabled({argued.SWITCH: " Argued "})


def test_the_bands_are_the_owners() -> None:
    assert [argued.band_of(D(p)) for p in ("1.29", "1.30", "2.20", "2.21", "3.00", "3.01")] == [None, "A", "A", "B", "B", None]


def test_the_figure_is_the_calibrated_one_and_a_selection_without_it_is_not_a_pick() -> None:
    rows = [row(1), row(2), row(3), row(4, p_low=None)]
    decisions = [decision(1, p_cal="0.55"), decision(3, p_cal=None), decision(4, p_cal="0.58")]
    kept, stops = argued.calibrated(rows, decisions)
    assert [(r["fixture_id"], r["p_model"], r["p_raw"], r["p_low"]) for r in kept] == [(1, D("0.55"), D("0.62"), D("0.55")),
                                                                                        (4, D("0.58"), D("0.62"), D("0.58"))]
    assert stops == Counter({"not_decided": 1, "not_calibrated": 1})
    assert rows[0]["p_model"] == D("0.62"), "nothing given is changed"


@pytest.mark.parametrize("reason", sorted(argued.DECISION_STOPS))
def test_a_stop_of_the_decision_keeps_its_selection_out(reason: str) -> None:
    kept, stops = argued.calibrated([row(1)], [decision(1, reasons=("ev_cal_below", reason))])
    assert kept == [] and stops == Counter({f"decision_{reason}": 1})


def test_the_value_and_the_evaluation_reasons_of_a_decision_are_not_stops() -> None:
    free = {"ev_cal_below", "price_stale", "price_not_fresh", "edge_not_validated", "correlated_same_match", "risk"}
    assert free | argued.DECISION_STOPS == set(state_v2.REASON_EFFECT), "every reason a decision can carry is either a stop or named as free"
    kept, stops = argued.calibrated([row(1)], [decision(1, reasons=tuple(sorted(free)))])
    assert len(kept) == 1 and not stops


def test_the_value_gate_judges_the_calibrated_probability_at_the_price_of_now() -> None:
    kept, _ = argued.calibrated([row(1, price="1.90"), row(2, price="1.90")], [decision(1, p_cal="0.55"), decision(2, p_cal="0.50")])
    passed, stops = argued.gated(kept, at=AT)
    assert [(x.leg.candidate.fixture_id, band, x.leg.candidate.p_model, x.leg.ev) for x, band in passed] == [(1, "A", D("0.55"), D("0.045000"))]
    assert stops == Counter({"non_positive_ev": 1}), "0.50 at 1.90 is worth less than its price, whatever the raw 0.62 said"


def test_a_price_outside_the_bands_or_the_window_is_not_a_pick_of_the_day() -> None:
    rows = [row(1, price="1.25", p_fair="0.79"), row(2, price="3.20", p_fair="0.30"), row(3, price="1.90", hours=30), row(4, price="2.60", p_fair="0.37")]
    decisions = [decision(1, p_cal="0.85"), decision(2, p_cal="0.35"), decision(3), decision(4, p_cal="0.40")]
    kept, _ = argued.calibrated(rows, decisions)
    passed, stops = argued.gated(kept, at=AT)
    assert [(x.leg.candidate.fixture_id, band) for x, band in passed] == [(4, "B")]
    assert stops == Counter({"odds_below_band": 1, "odds_above_cap": 1, "outside_window": 1})


def test_one_per_selection_its_newest_pick() -> None:
    kept, _ = argued.calibrated([row(1, pick_id=11), row(1, pick_id=12)], [decision(1)])
    passed, _ = argued.gated(kept, at=AT)
    assert [x.leg.candidate.pick_id for x, _ in passed] == [12]


def test_a_selection_with_research_argument_and_no_news_against_is_an_option() -> None:
    x, band = one()
    assert argued.stop_of(x, band, ai=view(x), argument=GOOD, news=argued.News()) is None


@pytest.mark.parametrize(("change", "stop"), [
    ({"mode": "off"}, "ai_off"), ({"ready": False}, "day_not_ready"), ({"day_pass": False}, "no_day_pass"),
    ({"review": None}, "not_reviewed"), ({"review": "REJECT"}, "review_against"), ({"review": "DOWNGRADE"}, "review_against"),
    ({"searched": False}, "not_searched")])
def test_research_comes_first(change: dict[str, Any], stop: str) -> None:
    x, band = one()
    assert argued.stop_of(x, band, ai=view(x, **change), argument=GOOD, news=argued.News()) == stop


@pytest.mark.parametrize(("argument", "stop"), [
    (None, "no_explanation"),
    (argued.Argument("sin_respaldo", (), 0, False, None, 1), "no_fact_in_favour"),
    (argued.Argument("explicable", (), 1, False, None, 1), "no_fact_in_favour"),
    (argued.Argument("en_conflicto", ("revision_la_rebaja",), 2, False, "Hecho.", 1), "explanation_revision_la_rebaja"),
    (argued.Argument("en_conflicto", ("cifra_distinta", "datos_viejos"), 2, False, "Hecho.", 1), "explanation_datos_viejos")])
def test_without_an_argument_there_is_no_pick_of_the_day(argument: argued.Argument | None, stop: str) -> None:
    x, band = one()
    assert argued.stop_of(x, band, ai=view(x), argument=argument, news=argued.News()) == stop


def test_the_conflicts_about_the_raw_figure_do_not_stop_a_pick_judged_with_the_calibrated_one() -> None:
    x, band = one()
    both = argued.Argument("en_conflicto", ("cifra_distinta", "modelos_en_desacuerdo"), 2, True, "Hecho.", 1)
    assert argued.stop_of(x, band, ai=view(x), argument=both, news=argued.News()) is None


def test_an_argument_that_a_contrary_fact_cancels_out_is_not_a_pick_of_the_day() -> None:
    x, band = one()
    cancelled = argued.Argument("en_conflicto", ("cifra_distinta",), 1, True, "Perdió 3 de 15. En contra: el rival ganó 7 de 8 en casa.", 1)
    assert argued.score(cancelled, argued.News()) < argued.MIN_SCORE
    assert argued.stop_of(x, band, ai=view(x), argument=cancelled, news=argued.News()) == "argument_offset"
    assert argued.stop_of(x, band, ai=view(x), argument=cancelled, news=argued.News(confirms=1)) is None, "a piece of news in its favour tips it"
    alone = argued.Argument("explicable", (), 1, False, "Ganó 6 de 8.", 1)
    assert argued.stop_of(x, band, ai=view(x), argument=alone, news=argued.News()) is None, "one fact with nothing against it is an argument"


def test_news_against_stops_any_band_and_band_b_needs_news_in_its_favour() -> None:
    a, band_a = one()
    b, band_b = one(2, price="2.60", p_fair="0.37", p_cal="0.40")
    assert (band_a, band_b) == ("A", "B")
    assert argued.stop_of(a, band_a, ai=view(a), argument=GOOD, news=argued.News(risks=1, confirms=2)) == "news_against"
    assert argued.stop_of(b, band_b, ai=view(b), argument=GOOD, news=argued.News()) == "band_b_without_news"
    assert argued.stop_of(b, band_b, ai=view(b), argument=GOOD, news=argued.News(confirms=1)) is None


def test_the_score_is_facts_plus_news_minus_a_contrary_fact() -> None:
    assert argued.score(GOOD, argued.News()) == 2
    assert argued.score(GOOD, argued.News(confirms=5)) == 2 + argued.MAX_NEWS_IN_SCORE
    assert argued.score(argued.Argument("explicable", (), 1, True, "Hecho.", 1), argued.News(confirms=1)) == 1


def option(n: int, *, band_price: str = "1.90", group: int = 4, score: int = 2, competition: int = 7, p_cal: str = "0.55",
           p_fair: str = "0.50") -> argued.Option:
    x, band = one(n, price=band_price, competition=competition, p_cal=p_cal, p_fair=p_fair)
    return argued.Option(x, band, group, score, GOOD, argued.News(), decision(n), D("0.62"))


def test_the_order_is_band_then_the_owners_competitions_then_the_argument_then_the_value() -> None:
    b = option(1, band_price="2.60", p_cal="0.45", p_fair="0.37", group=1, score=5)
    low_group = option(2, group=4, score=5)
    weak = option(3, group=1, score=1)
    strong = option(4, group=1, score=3)
    richer = option(5, group=1, score=3, p_cal="0.57")
    assert [o.fixture_id for o in sorted([b, low_group, weak, strong, richer], key=argued.order_key)] == [5, 4, 3, 2, 1]


def test_the_day_takes_one_per_match_two_per_competition_and_never_more_than_its_room() -> None:
    options = [option(n, competition=7) for n in (1, 2, 3)] + [option(4, competition=8), option(5, competition=9)]
    assert [o.fixture_id for o in argued.choose(options, fixtures=set(), competitions=Counter(), room=5)] == [1, 2, 4, 5]
    assert [o.fixture_id for o in argued.choose(options, fixtures={1}, competitions=Counter({7: 1}), room=2)] == [2, 4]
    assert argued.choose(options, fixtures=set(), competitions=Counter(), room=0) == []
    assert argued.choose([], fixtures=set(), competitions=Counter(), room=5) == [], "a day with no option has no pick: never padded"


def test_what_an_item_freezes_says_how_it_was_chosen() -> None:
    o = option(1)
    got = argued.frozen(o, at=AT, ai=view(o.ranked))
    assert got["rule_version"] == "daily-set-v8" and got["source"] == "evaluation"
    assert got["p_model"] == "0.55", "the calibrated probability is the pick's figure"
    assert got["argued"]["p_raw"] == "0.62" and got["argued"]["p_cal"] == "0.55" and got["argued"]["band"] == "A"
    assert got["argued"]["decision"] == {"id": 901, "state": "RECHAZADO", "reasons": ["ev_cal_below"],
                                         "known_at": (AT - timedelta(hours=1)).isoformat(), "checkpoint": "T-6h"}
    assert got["argued"]["explanation"] == {"pick_id": 1, "verdict": "en_conflicto", "conflicts": ["cifra_distinta"]}
    assert got["argued"]["why"] == GOOD.why and got["ai"]["web_searched"] is True


def test_a_player_who_is_back_is_not_a_risk_for_his_side() -> None:
    out = {"news_side": "away", "kind": "suspension"}
    assert news_link.relation("1X2", "Away", **out) == "riesgo" and news_link.relation("1X2", "Home", **out) == "confirma"
    for assertion in sorted(news_link.BACK):
        assert news_link.relation("1X2", "Away", assertion=assertion, **out) == "contexto"
        assert news_link.relation("1X2", "Home", assertion=assertion, **out) == "contexto"
    assert news_link.relation("1X2", "Away", assertion="out", **out) == "riesgo"
    assert news_link.VERSION == "pick-news-v2"


def test_the_size_of_an_argument_counts_what_a_reader_can_be_told() -> None:
    def fact(code: str, es: str) -> dict[str, Any]:
        return {"code": code, "es": es, "en": es}

    explanation = {"parts": [
        {"code": "fundamento", "statements": [fact("hecho_a_favor", "Ganó 6 de 8."), fact("hecho_a_favor", "Racha WWDLW."),
                                              fact("hecho_a_favor", "Ganó 6 de 8."), fact("hecho_a_favor", "El rival perdió 5 de 8.")]},
        {"code": "en_contra", "statements": [fact("hecho_en_contra", "Empató 4 de 8."), fact("cifra_distinta", "Las cifras difieren.")]}]}
    assert argument_size(explanation) == (2, True), "a code no reader reads and a repeated sentence are not counted"
    assert argument_size({"parts": [{"code": "fundamento", "statements": [fact("sin_respaldo", "Ningún dato.")]}]}) == (0, False)
    assert argument_size({}) == (0, False)


def test_the_rule_touches_the_evaluation_set_alone_and_no_switch_of_publication() -> None:
    source = Path(argued.__file__).read_text(encoding="utf-8")
    code = source.split('"""', 2)[2]
    assert argued.SOURCE == "evaluation" and "FBI_PICKS_SOURCE" not in code and "FBI_AI_MODE" not in code
    daily = (Path(argued.__file__).parent / "daily.py").read_text(encoding="utf-8")
    assert 'if source == "evaluation" and argued.enabled():' in daily, "the set of qualified picks is chosen as before either way"
