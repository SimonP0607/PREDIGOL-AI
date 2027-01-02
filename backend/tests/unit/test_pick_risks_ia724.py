"""IA-724: the twenty-two risks of a pick, measured again every month of matches nobody had seen (``fbi.research.pick_risks``). The protocol is registered before its first match, its numbers are
the code's, the risks and their cuts are the ones of the study, and what a look answers is what its rule says. Pure: the reading is ``tests/integration/test_pick_risks_db_ia724.py``."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any, get_args

import numpy as np
import pytest

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import units
from fbi.research import pick_risks as pr
from fbi.research import protocol as proto

KO = datetime(2027, 1, 20, 19, tzinfo=UTC)
MADE = KO - timedelta(hours=22)


def one(**changes: Any) -> pr.Said:
    """The home side at 55 per cent, paid 2.00 by nine houses that say 54."""
    return replace(pr.Said(10, KO, 5, "1X2", "Home", 0.0, 0.55, 0.54, MADE, MADE, 2.0, 9, True), **changes)


def market(key: str, pages: dict[str, float], **changes: Any) -> list[pr.Said]:
    return [one(market=key, selection=s, page=p, **changes) for s, p in pages.items()]


# ── the protocol ───────────────────────────────────────────────────────────────────────────

def test_it_is_registered_before_its_first_match_and_changes_no_unit() -> None:
    p = proto.require(pr.PROTOCOL)
    assert pr.PROTOCOL in proto.LEARNING and p.registered_on == "2027-01-02" and datetime(2027, 1, 3, 5, tzinfo=UTC) == pr.SINCE and "3-ene-2027 a las 05:00 UTC" in p.data
    assert "Nada se elige ni se ajusta" in p.split and "Pasar no cambia ninguna unidad" in p.pass_rule and "Seis miradas y ninguna más" in p.stopping


def test_its_numbers_are_the_ones_of_the_code() -> None:
    p = proto.require(pr.PROTOCOL)
    assert len(pr.RISKS) == len(set(pr.RISKS)) == 22 and set(pr.RISKS) == set(get_args(pr.Risk)) and "22 riesgos" in p.title
    assert tuple((2027, m) for m in range(2, 8)) == pr.MONTHS and "de febrero a julio de 2027" in p.split
    assert pr.LEVEL == 0.005 and p.pass_rule.count("0,5 %") == 2 and pr.SURE == 0.995 and "99,5 %" in p.reject_rule and pr.SMALL == 1.0 and "menos de 1 de cada 100" in p.reject_rule
    assert f"{pr.LEAST} selecciones con el riesgo y {pr.LEAST} sin él, en {pr.LEAST_DAYS} días" in p.min_sample and timedelta(hours=20) == pr.LEAD and "20 horas o más" in p.data
    assert (float(cat.LOWEST), float(cat.HIGHEST), 3) == (pr.LOWEST, pr.HIGHEST, pr.HOUSES) and "cuota de 1,30 a 3,00, tres casas o más" in p.data and pr.PAGE in p.data


def test_what_it_takes_off_is_what_the_unit_of_a_pick_counts() -> None:
    """The two numbers of ``stake-v2`` are written here again, because this package does not import the picks'."""
    assert (pr.OF_OURS, pr.WHO_IS_OUT, pr.NOT_A_GAP) == (units.OF_OURS, units.WHO_IS_OUT, units.NOT_A_GAP) and units.RULE == "stake-v2"
    held = {r for r, how in pr.COUNTED.items() if how == "tope"}
    assert held == set(get_args(units.Hold)) - {"fair_reasons"}, "the reasons of a pick are judged apart: a selection has none"
    assert {r for r, how in pr.COUNTED.items() if how == "valor"} == {"over_houses", *(w for w in get_args(units.Why) if w.endswith("absence"))}


# ── who is asked ───────────────────────────────────────────────────────────────────────────

def test_of_each_match_and_market_the_likeliest_the_rule_of_the_picks_could_take() -> None:
    result = market("1X2", {"Home": 0.55, "Draw": 0.25, "Away": 0.20})
    goals = market("OU", {"Over": 0.48, "Under": 0.52}, line=2.5)
    both = market("BTTS", {"Yes": 0.51, "No": 0.49})
    assert [(c.market, c.selection) for c in pr.candidates([*result, *goals, *both])] == [("1X2", "Home"), ("BTTS", "Yes"), ("OU", "Under")]


@pytest.mark.parametrize(("pages", "changes"), [
    ({"Home": 0.44, "Draw": 0.28, "Away": 0.28}, {"odds": 2.4}),       # under 45 per cent
    ({"Home": 0.46, "Draw": 0.17, "Away": 0.37}, {"odds": 2.4}),       # nine points over the other side
    ({"Home": 0.30, "Draw": 0.55, "Away": 0.15}, {}),                 # a draw is never one
    ({"Home": 0.55, "Draw": 0.25, "Away": 0.20}, {"odds": 1.80}),      # pays less than our figure asks
    ({"Home": 0.90, "Draw": 0.06, "Away": 0.04}, {"odds": 1.25}),      # under 1.30
    ({"Home": 0.55, "Draw": 0.25, "Away": 0.20}, {"odds": 3.05}),      # over 3.00
    ({"Home": 0.55, "Draw": 0.25, "Away": 0.20}, {"books": 2}),        # two houses
    ({"Home": 0.55, "Draw": 0.25, "Away": 0.20}, {"odds": None}),      # no price
    ({"Home": 0.55, "Away": 0.20}, {})])                               # half a market
def test_what_the_rule_could_not_take_is_not_asked(pages: dict[str, float], changes: dict[str, Any]) -> None:
    assert pr.candidates(market("1X2", pages, **changes)) == []


def test_a_market_is_taken_whole_and_of_its_newest_capture() -> None:
    old = market("1X2", {"Home": 0.55, "Draw": 0.25, "Away": 0.20})
    newer = [replace(s, priced_at=MADE + timedelta(hours=1)) if s.selection == "Home" else s for s in old]
    assert len(pr.candidates(old)) == 1 and pr.candidates(newer) == []


@pytest.mark.parametrize(("key", "selection", "score", "won"), [
    ("1X2", "Home", (2, 1), True), ("1X2", "Away", (2, 1), False), ("1X2", "Draw", (1, 1), True), ("OU", "Over", (2, 1), True), ("OU", "Under", (1, 1), True), ("OU", "Under", (3, 0), False),
    ("BTTS", "Yes", (1, 1), True), ("BTTS", "No", (3, 0), True), ("BTTS", "No", (1, 2), False)])
def test_whether_it_came_true(key: str, selection: str, score: tuple[int, int], won: bool) -> None:
    assert pr.came_true(key, selection, *score) is won


# ── its risks ─────────────────────────────────────────────────────────────────────────────

def facts(**changes: Any) -> dict[str, Any]:
    """A match of a good league with everything known and nothing wrong."""
    team = {"key_out": 0, "players": []}
    calendar = {"rest_days": 6.0, "next_match": {"days_after": 7.0}}
    return {"tier": 1, "league": True, "missing": ["lineups"], "data_class": "MODEL_READY", "context": {"cup": False}, "home_stats": 10, "away_stats": 9, "absences": {"home": team, "away": team},
            "schedule": {"home": calendar, "away": calendar}, "prices": [["1X2", "Home", 0.0, 1.05, 0.005], ["1X2", "Away", -0.05, 1.2, 0.05]],
            "models": [["1X2", "Home", 0.55], ["1X2", "Home", 0.551], ["1X2", "Away", 0.9]], "news": None, "played": 15, **changes}


FINE = (0.01, 0.05)
"""How its league had been going: our figures short by a point, and its market winning."""
OUT = {"key_out": 1, "players": [{"type": "Missing Fixture"}]}
DOUBT = {"key_out": 0, "players": [{"type": "Questionable"}]}
NOBODY = {"key_out": 0, "players": []}


def soon(rest: float | None, after: float | None) -> dict[str, Any]:
    calm = {"rest_days": 6.0, "next_match": {"days_after": 7.0}}
    return {"home": {"rest_days": rest, "next_match": None if after is None else {"days_after": after}}, "away": calm}


def test_a_selection_with_nothing_wrong_has_no_risk() -> None:
    found = pr.risks_of(one(), facts(), FINE)
    assert set(found) == {*pr.RISKS, pr.CONTROL} and {k for k, v in found.items() if v} == {"long_odds", pr.CONTROL} and None not in found.values(), "2,00 is over 1,80, and 10 is even"


@pytest.mark.parametrize(("risk", "selection", "known", "league"), [
    ("data_grade", {}, {"data_class": "SHADOW"}, FINE),
    ("few_stats", {}, {"away_stats": 7}, FINE),
    ("season_start", {}, {"played": 7}, FINE),
    ("old_figure", {"made_at": KO - timedelta(hours=33)}, {}, FINE),
    ("few_houses", {"books": 5}, {}, FINE),
    ("houses_apart", {}, {"prices": [["1X2", "Home", 0.0, 1.05, 0.010]]}, FINE),
    ("high_margin", {}, {"prices": [["1X2", "Home", 0.0, 1.080, 0.005]]}, FINE),
    ("price_rising", {}, {"prices": [["1X2", "Home", -0.015, 1.05, 0.005]]}, FINE),
    ("over_houses", {"houses": 0.52}, {}, FINE),
    ("models_apart", {}, {"models": [["1X2", "Home", 0.55], ["1X2", "Home", 0.527]]}, FINE),
    ("league_missing", {}, {}, (-0.03, 0.05)),
    ("own_absence", {}, {"absences": {"home": OUT, "away": OUT}}, FINE),
    ("rival_absence", {}, {"absences": {"home": NOBODY, "away": OUT}}, FINE),
    ("rumours", {}, {"news": {"RUMOR": 2, "CONFIRMED": 1}}, FINE),
    ("rumours", {}, {"news": {"CONTRADICTORY": 1, "CONFIRMED": 5}}, FINE),
    ("gaps", {}, {"missing": ["lineups", "standings"]}, FINE),
    ("doubts", {}, {"absences": {"home": DOUBT, "away": NOBODY}}, FINE),
    ("next_match", {}, {"schedule": soon(6.0, 4.0)}, FINE),
    ("short_rest", {}, {"schedule": soon(3.0, 7.0)}, FINE),
    ("cup", {}, {"context": {"knockout": True}}, FINE),
    ("low_league", {}, {"tier": 10}, FINE),
    ("league_losing", {}, {}, (0.01, -0.001))])
def test_each_risk_begins_where_the_study_wrote_it(risk: str, selection: dict[str, Any], known: dict[str, Any], league: tuple[float, float]) -> None:
    found = pr.risks_of(one(**selection), facts(**known), league)
    assert {k for k, v in found.items() if v} - {"long_odds", pr.CONTROL} == {risk}


@pytest.mark.parametrize(("risk", "selection", "known", "league"), [
    ("data_grade", {}, {"data_class": None}, FINE), ("few_stats", {}, {"home_stats": None}, FINE), ("season_start", {}, {"league": False}, FINE), ("few_houses", {"books": 6}, {}, FINE),
    ("houses_apart", {}, {"prices": [["1X2", "Home", 0.0, 1.05, 0.008]]}, FINE), ("houses_apart", {}, {"prices": None}, FINE), ("high_margin", {}, {"prices": [["1X2", "Home", 0.0, 1.07, 0.005]]}, FINE),
    ("price_rising", {}, {"prices": [["1X2", "Home", None, 1.05, 0.005]]}, FINE), ("over_houses", {"houses": 0.53}, {}, FINE), ("models_apart", {}, {"models": [["1X2", "Home", 0.55]]}, FINE),
    ("models_apart", {}, {"models": [["1X2", "Home", 0.55], ["1X2", "Home", 0.56]]}, FINE), ("league_missing", {}, {}, (None, 0.05)), ("own_absence", {}, {"absences": None}, FINE),
    ("rival_absence", {}, {"absences": {"home": NOBODY}}, FINE), ("rival_absence", {"market": "OU", "selection": "Over"}, {}, FINE), ("next_match", {}, {"schedule": {}}, FINE),
    ("short_rest", {}, {"schedule": None}, FINE), ("low_league", {}, {"tier": 7}, FINE), ("low_league", {}, {"tier": None}, FINE), ("league_losing", {}, {}, (0.01, None))])
def test_what_is_not_known_or_falls_in_between_is_on_neither_side(risk: str, selection: dict[str, Any], known: dict[str, Any], league: tuple[float | None, float | None]) -> None:
    assert pr.risks_of(one(**selection), facts(**known), league)[risk] is None


def test_the_news_that_bear_on_a_side_are_its_own_and_on_the_goals_both_s() -> None:
    away_hurt = facts(absences={"home": NOBODY, "away": {"key_out": 1, "players": [{"type": "Questionable"}]}})
    home, over = pr.risks_of(one(), away_hurt, FINE), pr.risks_of(one(market="OU", selection="Over", line=2.5), away_hurt, FINE)
    assert (home["own_absence"], home["doubts"]) == (False, False) and (over["own_absence"], over["doubts"]) == (True, True)


@pytest.mark.parametrize(("home", "away", "selection", "who"), [
    (1, 0, "Home", -1), (1, 0, "Away", 1), (0, 2, "Home", 1), (1, 1, "Home", 0), (0, 0, "Home", 0), (None, 1, "Home", 0)])
def test_who_is_out_on_one_side_alone(home: int | None, away: int | None, selection: str, who: int) -> None:
    known = facts(absences={"home": {"key_out": home}, "away": {"key_out": away}})
    assert pr.who_is_out(one(selection=selection), known) == who and pr.who_is_out(one(market="BTTS", selection="Yes"), known) == 0


def test_what_became_of_it_less_what_its_unit_said_before() -> None:
    """Taken at 2.00 where the houses said 54 and closed at 52: four of every hundred staked. A twentieth of our point over them is 0.1, and a weighty man of its own out alone, 0.6 less."""
    told = pr.row(one(), 0.52, facts(absences={"home": OUT, "away": NOBODY}), FINE)
    assert [told.moved, told.counted, told.missed, told.beyond] == pytest.approx([-4.0, 0.1 - 0.6, 45.0, -3.5])
    assert told.day == date(2027, 1, 20) and told.risks["own_absence"] is True
    unasked = pr.row(one(won=False), None, facts(), FINE)
    assert unasked.moved is None and unasked.beyond is None and unasked.missed == pytest.approx(-55.0)


def past(n: int, *, days: float, won: int, kind: str = "1X2", league: int = 5, odds: float = 2.0) -> list[pr.Said]:
    """Matches of a league, of each the likeliest thing of a market and another one that was not."""
    at = KO - timedelta(days=days)
    return [s for i in range(n) for s in (one(fixture_id=1000 * int(days * 10) + i, kickoff=at, league=league, market=kind, selection="Home", page=0.6, won=i < won, odds=odds),
                                          one(fixture_id=1000 * int(days * 10) + i, kickoff=at, league=league, market=kind, selection="Away", page=0.2, won=i >= won))]


def test_how_a_league_had_been_going_is_of_its_last_sixty_days_and_of_thirty_matches() -> None:
    history = pr.History([*past(20, days=10, won=8), *past(10, days=59, won=4), *past(50, days=61, won=50), *past(50, days=0.9, won=50), *past(50, days=5, won=50, league=6)])
    assert list(history.before(one())) == pytest.approx([0.4 - 0.6, 12 / 30 * 2 - 1]), "nothing of longer ago, nor of the matches that were not over when it was looked at"
    missed, paid = history.before(one(market="OU"))
    assert missed == pytest.approx(-0.2) and paid is None, "its market had not been played thirty times"
    assert pr.History(past(29, days=10, won=8)).before(one()) == (None, None)


# ── the sums ───────────────────────────────────────────────────────────────────────────────

def rows(n_days: int = 90, each: int = 24, *, takes: float = 0.0, adds: float = 0.0, moves: float = 1.0, control: float = 0.0, seed: int = 3, share: float = 0.3) -> list[pr.Row]:
    """Selections whose price moves five of every hundred staked until the match; the ones of «doubts» end up worth ``takes`` less, the ones of «cup» move ``moves`` times as much."""
    rng, out = np.random.default_rng(seed), []
    for d in range(n_days):
        for i in range(each):
            n = 1000 * d + i
            has = {k: bool(rng.random() < share) for k in ("doubts", "cup", "rival_absence")}
            moved = float(rng.normal(0, 5)) * (moves if has["cup"] else 1.0) - takes * has["doubts"] + adds * has["rival_absence"] + control * (n % 2 == 0)
            risks: dict[str, bool | None] = {k: bool(rng.random() < share) for k in pr.RISKS} | has | {"old_figure": i == 0 and d < 40, "rumours": None, pr.CONTROL: n % 2 == 0}
            out.append(pr.Row(n, date(2027, 1, 3) + timedelta(days=d), ("1X2", "OU", "BTTS")[i % 3], moved, 0.0, float(rng.choice([45.0, -55.0], p=[0.55, 0.45])), risks))
    return out


def test_a_gap_is_measured_market_by_market() -> None:
    """A risk that is nearly all of the market that moves most is not taken for what moves it."""
    rng, mixed = np.random.default_rng(5), []
    for d in range(60):
        for i in range(30):
            result = i < 15
            has = bool(rng.random() < (0.8 if result else 0.2))
            mixed.append((pr.Row(100 * d + i, date(2027, 1, 3) + timedelta(days=d), "1X2" if result else "OU", 0.0, 0.0, 0.0, {}), float(rng.normal(3.0 if result else 0.0, 1)), has))
    plain = np.mean([x for _, x, h in mixed if h]) - np.mean([x for _, x, h in mixed if not h])
    found = pr.gap(mixed)
    assert plain > 1.5 and found is not None and abs(found.value) < 0.2 and (found.n + found.n_rest, found.days) == (1800, 60)
    assert pr.gap(mixed[:150]) is None, "five days say nothing"
    few = [(r, x, i < 59) for i, (r, x, _) in enumerate(mixed)]
    assert pr.gap(few) is None and pr.gap([(r, abs(x) * (2 if h else 1), h) for r, x, h in mixed], times=True) is not None


def test_what_a_look_says_is_what_its_rule_says() -> None:
    found = pr.look(rows(takes=2.0, adds=2.0, moves=1.8), number=4, until=KO)
    told = {r["key"]: r for r in found["rows"]}
    assert (found["look"], found["of"], found["selections"], found["days"], found["valid"], found["protocol"]) == (4, 6, 2160, 90, True, pr.PROTOCOL) and list(told) == list(pr.RISKS)
    assert told["doubts"]["answer"] == "quita" and told["doubts"]["takes"][2] < 0 and told["rival_absence"]["answer"] == "suma" and told["rival_absence"]["takes"][1] > 0
    assert told["cup"]["less_sure"] is True and 1.5 < told["cup"]["moves"][0] < 2.1 and [k for k, r in told.items() if r["less_sure"]] == ["cup"]
    assert told["rumours"] == {"key": "rumours", "with": 0, "without": 0, "answer": "sin_respuesta", "less_sure": False, "takes": None, "moves": None, "misses": None}
    assert told["old_figure"]["with"] == 40 and told["old_figure"]["takes"] is None and told["old_figure"]["answer"] == "sin_respuesta", "forty are not sixty"
    assert all(r["misses"] is None or abs(r["misses"][0]) < 15 for r in told.values())


def test_a_risk_that_takes_less_than_one_in_a_hundred_for_sure_does_not_weigh() -> None:
    many = {r["key"]: r["answer"] for r in pr.look(rows(150, 40), number=6, until=KO)["rows"]}
    assert {a for k, a in many.items() if k not in ("old_figure", "rumours")} == {"no_pesa"}
    few = [r["answer"] for r in pr.look(rows(15, 20), number=1, until=KO)["rows"]]
    assert few.count("sin_respuesta") > few.count("no_pesa") and set(few) == {"sin_respuesta", "no_pesa"}, "three hundred selections cannot say it of most of them"


def test_when_the_control_speaks_the_look_is_void_and_answers_nothing_for_later() -> None:
    void = pr.look(rows(control=3.0, takes=2.0), number=1, until=KO)
    assert void["valid"] is False and pr.look(rows(8, 20), number=1, until=KO)["valid"] is False, "nor one in which the control has no sample"
    assert pr.answered([{"risks": void}]) == {}


def test_what_was_answered_stays_answered() -> None:
    first = pr.look(rows(takes=2.5, moves=2.0), number=1, until=KO)
    again = pr.look(rows(seed=8), number=2, until=KO, earlier=[{"week": "x"}, {"risks": None}, {"risks": first}])
    told, alone = {r["key"]: r for r in again["rows"]}, {r["key"]: r for r in pr.look(rows(seed=8), number=2, until=KO)["rows"]}
    assert (told["doubts"]["answer"], alone["doubts"]["answer"]) == ("quita", "no_pesa") and (told["cup"]["less_sure"], alone["cup"]["less_sure"]) == (True, False)
    assert told["doubts"]["takes"] == alone["doubts"]["takes"], "its figure goes on being the one of now"


@pytest.mark.parametrize(("week", "done", "number"), [
    (date(2027, 1, 4), [], None), (date(2027, 2, 1), [], 1), (date(2027, 2, 8), [], 1), (date(2027, 2, 8), [1], None), (date(2027, 3, 1), [1], 2), (date(2027, 4, 5), [1], 3), (date(2027, 7, 5), [1, 2], 6),
    (date(2027, 8, 2), [1, 2], None), (date(2028, 2, 7), [], None)])
def test_the_first_report_of_each_month_looks_and_the_next_one_when_that_could_not(week: date, done: list[int], number: int | None) -> None:
    assert pr.due(week, [{"risks": {"look": n}} for n in done] + [{"risks": None}, {}]) == number


def test_in_between_it_is_told_how_many_there_are_and_not_how_they_go() -> None:
    some = rows(3, 10, takes=5.0)
    assert pr.progress([*some, replace(some[0], moved=None)]) == {"selections": 31, "matches": 30, "days": 3, "with_close": 30}
