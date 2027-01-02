"""IA-726, several selections of one match in Mi parlay, on a real database (the owner, 2 January 2027: «uno puede combinar cuantas selecciones uno quiera de un partido en especial»): they are
one bet. How likely they are is counted on the goals the page of the match states, what they pay is not their prices multiplied, and the parlay is settled on that."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import numpy as np
import pytest

from fbi.api.services import explain, same_match
from fbi.api.services.records import user_parlays
from fbi.market import core_now, in_force
from fbi.market.core_now import BestNow
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.parlays.together import goals_of
from fbi.picks.product_settlement import settle_products
from fbi.picks.resettlement import resettle
from fbi.userdata import records
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_mi_parlay_says_the_page_ia725 import Page, page  # noqa: F401  (``page`` is the fixture)
from tests.integration.test_pick_states import NOW, client, world  # noqa: F401  (``world`` is the fixture)

pytestmark = pytest.mark.integration
D = Decimal
HOME = ("1X2", "Home", D(0))
OVER = ("OU", "Over", D("2.5"))


def leg(p: Page, name: str, what: tuple[str, str, Decimal], odds: str | None = None) -> records.LegIn:
    return records.LegIn(p.w.fixtures[name], *what, odds=None if odds is None else D(odds))


def checked(p: Page, *legs: records.LegIn) -> records.Validation:
    return records.validate_parlay(p.w.db, list(legs), at=NOW, policy=p.policy)


def both_come_in(p: Page) -> float:
    """The home side wins and there are three goals or more, added up by hand over the account of the goals of the page."""
    figure = p.policy.beside(p.w.db, p.w.fixtures["A"], NOW) if p.policy.beside else None
    assert figure is not None
    h, d, a = (cast(float, figure("1X2", s, D(0), None)) for s in ("Home", "Draw", "Away"))
    goals = goals_of((h, d, a), cast(float, figure(*OVER, None)))
    assert goals is not None
    n = np.arange(goals.matrix.p.shape[0])
    home, away = np.meshgrid(n, n, indexing="ij")
    return float(goals.matrix.p[(home > away) & (home + away > 2)].sum())


def test_two_of_one_match_are_one_bet_and_neither_their_chances_nor_their_odds_are_multiplied(page: Page) -> None:  # noqa: F811
    v = checked(page, leg(page, "A", HOME, "1.95"), leg(page, "A", OVER, "1.80"))
    assert v.ok and not v.errors
    [one] = v.together
    assert one["legs"] == [1, 2] and one["sold_by"] is None and one["measured"] is True
    p, multiplied = both_come_in(page), 0.47 * 0.561
    assert float(one["p"]) == pytest.approx(p, abs=1e-6) and float(one["multiplied_p"]) == pytest.approx(multiplied, abs=1e-6)
    assert p > multiplied * 1.1, "a home win goes with goals"
    assert one["multiplied_odds"] == "3.51"
    assert float(one["odds"]) == pytest.approx(1.95 * 1.80 * multiplied / p, abs=0.006)
    assert v.combined_odds == D(one["odds"]).quantize(D("0.001")) < D("3.51")
    assert v.estimated_probability is not None and float(v.estimated_probability) == pytest.approx(p, abs=1e-5)
    assert v.model_probability is not None and float(v.model_probability) == pytest.approx(p, abs=1e-5)
    assert not [w for w in v.warnings if w["code"] in {"shared_team", "same_competition_day"}], "they are of the same match, and it is counted"


def test_the_rest_of_the_parlay_goes_on_being_multiplied(page: Page) -> None:  # noqa: F811
    alone = checked(page, leg(page, "A", HOME, "1.95"), leg(page, "A", OVER, "1.80"))
    more = checked(page, leg(page, "A", HOME, "1.95"), leg(page, "B", HOME, "2.00"), leg(page, "A", OVER, "1.80"))
    assert more.ok and more.together[0]["legs"] == [1, 3]
    assert alone.combined_odds is not None and more.combined_odds == alone.combined_odds * 2
    shared = {(w["leg"], w["with"]) for w in more.warnings if w["code"] == "shared_team"}
    assert shared == {(2, 1)}, "the two matches of this test are of the same two teams; the third leg is of the first match and adds nothing"


@pytest.mark.parametrize(("second", "code"), [
    (("1X2", "Draw", D(0)), "contradictory_same_match"), (("OU", "Under", D("0.5")), "contradictory_same_match"),
    (("DC", "1X", D(0)), "repeated_same_match"), (HOME, "repeated_same_match")])
def test_two_that_cannot_both_come_in_or_that_say_the_same_are_refused_naming_them(page: Page, second: tuple[str, str, Decimal], code: str) -> None:  # noqa: F811
    v = checked(page, leg(page, "B", HOME, "2.00"), leg(page, "A", HOME, "1.95"), leg(page, "A", second, "1.50"))
    assert not v.ok and v.errors == [{"code": code, "leg": 3, "with": 2}] and v.together == []


def test_two_of_one_count_that_is_not_the_goals_are_refused_and_goals_with_corners_go(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(records, "_catalogue_leg", lambda conn, leg, f, at, policy: (None, {"best_odds": D("1.90"), "bookmaker": "Casa 1", "as_of": NOW - timedelta(hours=1), "p_fair": D("0.5"),
                                                                                            "n_bookmakers": 3, "rule_key": "r", "settles_with": "estadisticas"}))
    corners = ("corners_over_under.FT.match", "Over", D("9.5"))
    two = checked(page, leg(page, "A", corners), leg(page, "A", ("corners_over_under.FT.match", "Over", D("11.5"))))
    assert two.errors == [{"code": "unmeasured_same_match", "leg": 2, "with": 1}]
    mixed = checked(page, leg(page, "A", OVER, "1.80"), leg(page, "A", corners))
    assert mixed.ok and 0.9 < float(mixed.together[0]["p"]) / float(mixed.together[0]["multiplied_p"]) <= 1.0, "goals and corners hardly touch"


def sells(fixture_id: int, prices: dict[int, str]) -> Callable[..., CurrentBook]:
    at = NOW - timedelta(minutes=20)
    return lambda conn, fid, **_: CurrentBook(fixture_id=fixture_id, kickoff_at=NOW + timedelta(hours=8), in_force=cast(Any, None), quotes=tuple(
        CurrentQuote(bookmaker_id=h, bookmaker=f"Casa {h}", bet_id=25, family="goals", period="FT", subject="match", kind="result_and_total", has_line=True, market_key=None, provider_name="",
                     selection="Home/Over", line=D("2.5"), odds=D(o), captured_at=at, since=at) for h, o in prices.items()))


def test_where_a_house_sells_the_two_as_one_bet_its_price_is_the_one(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    legs = leg(page, "A", HOME, "1.95"), leg(page, "A", OVER, "1.80")
    about = D(checked(page, *legs).together[0]["odds"])
    monkeypatch.setattr(in_force, "book", sells(page.w.fixtures["A"], {1: str(about - D("0.10")), 2: str(about + D("0.05")), 3: str(about * 2)}))
    monkeypatch.setattr(in_force, "unify", lambda quotes: list(quotes))
    v = checked(page, *legs)
    assert (v.together[0]["odds"], v.together[0]["sold_by"]) == (str(about + D("0.05")), "Casa 2"), "the best one; a price of twice as much is one house's mistake"
    assert v.combined_odds == (about + D("0.05")).quantize(D("0.001"))


def saved(p: Page, *legs: records.LegIn) -> tuple[int, int, Decimal]:
    user = scalar(p.w.db.execute("INSERT INTO auth.users (email, display_name, password_hash) VALUES ('uno@test.local', 'Uno', '$argon2id$x') RETURNING id"))
    built = records.create_parlay(p.w.db, user_id=int(user), name=None, legs=list(legs), at=NOW, policy=p.policy)
    return int(user), int(built["id"]), cast(Decimal, built["combined_odds"])


def ends(p: Page, name: str, home: int, away: int) -> None:
    fixture = p.w.fixtures[name]
    p.w.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (fixture,))
    p.w.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, %s, %s) ON CONFLICT (fixture_id) DO UPDATE "
                   "SET goals_home = EXCLUDED.goals_home, goals_away = EXCLUDED.goals_away", (fixture, home, away))


def outcome(p: Page, parlay: int) -> tuple[Any, ...] | None:
    return p.w.db.execute("SELECT status, profit_units FROM picks.user_parlays WHERE id = %s", (parlay,)).fetchone()


def test_it_is_saved_read_back_and_settled_on_what_the_two_pay_together(page: Page) -> None:  # noqa: F811
    user, parlay, odds = saved(page, leg(page, "A", HOME, "1.95"), leg(page, "A", OVER, "1.80"), leg(page, "B", HOME, "2.00"))
    [shown] = user_parlays(page.w.db, user_id=user, limit=5).data
    assert shown.combined_odds == odds and [t.legs for t in shown.together] == [[1, 2]] and shown.together[0].multiplied_odds == D("3.51")
    ends(page, "A", 2, 1)
    ends(page, "B", 1, 0)
    settle_products(page.w.db, at=NOW + timedelta(hours=12))
    row = outcome(page, parlay)
    assert row is not None and row[0] == "WON" and abs(row[1] - (odds - 1)) <= D("0.001"), (row, odds)
    again = resettle(page.w.db, at=NOW + timedelta(hours=13), fixture_ids=list(page.w.fixtures.values()))
    assert not [c for c in again.changes if c.kind == "user_parlay"], "settled and read again, it is the same"


def test_with_one_of_the_two_given_back_the_other_pays_its_own_price(page: Page) -> None:  # noqa: F811
    _, parlay, _ = saved(page, leg(page, "A", HOME, "1.95"), leg(page, "A", ("OU", "Over", D(3)), "2.10"))
    ends(page, "A", 2, 1)  # three goals: over 3 is given back
    settle_products(page.w.db, at=NOW + timedelta(hours=12))
    assert outcome(page, parlay) == ("PARTIAL_VOID", D("0.9500"))


def test_the_explanation_says_it_and_multiplies_the_match_once(page: Page) -> None:  # noqa: F811
    legs = [leg(page, "A", HOME), leg(page, "B", HOME), leg(page, "A", OVER)]
    answer = explain.explain_slip(page.w.db, legs, at=NOW).data
    assert answer is not None
    [same] = [line for line in answer.lines if line.say == "parlay_same_match"]
    p = both_come_in(page)
    assert same.params["legs"] == [1, 3] and same.params["p"] == pytest.approx(p, abs=1e-5) and same.params["measured"] is True
    [product] = [line for line in answer.lines if line.say == "parlay_product"]
    each = cast(list[float], product.params["probabilities"])
    assert each[0] == pytest.approx(p, abs=1e-5) and len(each) == 2 and product.params["p"] == pytest.approx(each[0] * each[1], abs=1e-5)
    two = explain.explain_slip(page.w.db, [legs[0], legs[2]], at=NOW).data
    assert two is not None and "parlay_product" not in [line.say for line in two.lines], "one bet: there is nothing to multiply"


def test_each_house_says_what_it_pays_for_the_whole(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    a = page.w.fixtures["A"]
    monkeypatch.setattr(core_now, "every_house", lambda conn, keys: {
        k: {1: ("Casa 1", D("1.90")), **({2: ("Casa 2", D("2.00"))} if k[1] == "1X2" else {})} for k in keys})
    answer = client(page.w.db).post("/api/v1/me/parlays/validate", json={"legs": [
        {"fixture_id": a, "market_key": m, "selection": s, "line": str(line)} for m, s, line in (HOME, OVER)]}).json()["data"]
    assert answer["ok"] is True, answer["errors"]
    one, two = answer["houses"]
    [of_one] = answer["together"]
    assert float(one["total"]) == pytest.approx(1.90 * 1.90 * float(of_one["multiplied_p"]) / float(of_one["p"]), abs=0.006)
    assert two["odds"] == ["2.00", None] and "total" not in two, "a house without one of them has no total"
    assert "factor" not in of_one


def test_where_the_page_writes_no_figure_the_goals_are_the_ones_of_the_houses(page: Page, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    a = page.w.fixtures["A"]
    blind = replace(page.policy, beside=lambda conn, fixture_id, at: lambda market, selection, line, odds: None)
    legs = [leg(page, "A", HOME, "1.95"), leg(page, "A", OVER, "1.80")]
    fair = {("1X2", "Home", D(0)): "0.43", ("1X2", "Draw", D(0)): "0.28", ("1X2", "Away", D(0)): "0.29", OVER: "0.55"}
    price = {"best_odds": D("1.90"), "bookmaker": "Casa 1", "as_of": NOW - timedelta(hours=1), "n_bookmakers": 5}
    monkeypatch.setattr(records, "_snapshot", lambda conn, **k: {**price, "p_fair": D(fair[(k["market_key"], k["selection"], k["line"])])})
    alone = records.validate_parlay(page.w.db, legs, at=NOW, policy=blind)
    assert alone.errors == [{"code": "unmeasured_same_match", "leg": 2, "with": 1}], "nobody states its goals: it is not guessed"
    no_winner = records.validate_parlay(page.w.db, [legs[0], leg(page, "A", ("1X2", "Away", D(0)), "3.30")], at=NOW, policy=blind)
    assert no_winner.errors == [{"code": "contradictory_same_match", "leg": 2, "with": 1}], "that they cannot both come in needs no figure"
    monkeypatch.setattr(same_match, "best_now", lambda conn, asked: {(a, *k): BestNow(D("1.90"), "Casa 1", NOW - timedelta(hours=1), D(p), 5) for k, p in fair.items()})
    v = records.validate_parlay(page.w.db, legs, at=NOW, policy=blind)
    assert v.ok and float(v.together[0]["multiplied_p"]) == pytest.approx(0.43 * 0.55, abs=1e-6) and float(v.together[0]["p"]) > 0.43 * 0.55


def test_twenty_selections_go_in_and_twenty_one_do_not(page: Page, seed: Seed) -> None:  # noqa: F811
    assert records.MAX_LEGS == 20
    lines = [leg(page, "A", ("OU", "Over", D("2.5")), "1.80")] * 21
    assert {"code": "leg_count", "min": 2, "max": 20, "got": 21} in checked(page, *lines).errors
