"""IA-726: what a match can put in a parlay, the one that loses least in one house, two ideas of one match, the ones of a day, how they end and whether what is said of them comes true.
Pure: the tables and the pages are ``tests/integration/test_reading_parlays_db_ia726.py``."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.core.calendar import day_start, local_day
from fbi.parlays import acceptance
from fbi.parlays.builder import FilterError, Filters
from fbi.picks.ideas.choose import decide
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import readings
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.parlays import build, forward, give, job, pair, pool, rules, settle
from fbi.picks.parlays.build import Asked
from fbi.picks.parlays.pool import Idea, Match, Offer
from fbi.research import protocol

from . import idea_matches as im

D = Decimal
DAY = date(2027, 1, 2)
MORNING = day_start(DAY) + timedelta(hours=6, minutes=10)
SAID = ({"es": "El local no pierde hace ocho partidos.", "en": "The home side are eight matches unbeaten.", "ref": "P:form.home"},)


def paid(board: Board, *houses: tuple[int, float]) -> Board:
    """The same prices in several houses: what each one pays, as a share of the best."""
    return Board({k: replace(p, paid={h: (p.odds * D(str(s))).quantize(D("0.01")) for h, s in houses}) for k, p in board.prices.items()})


def offered(sheet: Sheet, board: Board, *, at: datetime = im.AT) -> Match:
    return pool.offered(sheet, board, decide(readings(sheet), sheet, board, at=at), at=at)


# ── what a match can put in one ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

USUAL = paid(im.usual_board(), (8, 1.0), (32, 0.98), (4, 0.97))


def test_a_match_offers_what_its_page_has_a_figure_for_and_its_ideas_go_with_their_reasons() -> None:
    m = offered(im.sheet_of(im.better_away), USUAL)
    says = {(o.market, o.selection): (o.idea, o.role) for o in m.offers if o.idea is not None}
    assert says == {("1X2", "Away"): ("superior:away", "idea"), ("DC", "X2"): ("superior:away", "prudente")}
    idea = m.ideas["superior:away"]
    assert 1 <= len(idea.reasons) <= 3 and all(r["es"].endswith(".") and r["en"] and r["ref"] for r in idea.reasons) and idea.waits_for == ()
    assert m.account == (0.21, 0.24, 0.55, 0.51) == m.fair
    win = next(o for o in m.offers if o.ref == ("1X2", "Away", D(0)))
    assert (win.page, win.houses, win.books, win.paid) == (0.55, 0.55, 8, {8: D("1.86"), 32: D("1.82"), 4: D("1.80")})
    assert m.said() == tuple(o for o in m.offers if o.idea is not None)


def test_nothing_that_speaks_against_what_the_reading_says_is_offered() -> None:
    """Braga are the better side: neither Marítimo nor the draw, whatever they pay; the goals and the double chance go with it."""
    m = offered(im.sheet_of(im.better_away), USUAL)
    there = {(o.market, o.selection, str(o.line)) for o in m.offers}
    assert not there & {("1X2", "Home", "0"), ("1X2", "Draw", "0")} and ("AH", "Away", "-1.5") in there
    bare = offered(im.sheet_of(), USUAL)
    assert bare.ideas == {} and {("1X2", "Away"), ("1X2", "Draw"), ("1X2", "Home")} <= {(o.market, o.selection) for o in bare.offers}, "where nothing is held, nothing is against it"


def test_an_idea_whose_price_gives_no_pick_is_held_all_the_same() -> None:
    """«Va a ganar el City. No importa que no tenga valor la cuota.» At 1,70 it is no pick - the page is worth 1,82 -, and it is here with its reasons."""
    sheet, board = im.sheet_of(im.better_away), paid(im.usual_board(away_odds=1.70), (8, 1.0))
    found = {c.idea.name: c for c in decide(readings(sheet), sheet, board, at=im.AT)}["superior:away"]
    assert (found.outcome, found.why_not) == ("sin_pick", "precio_corto") and "superior:away" in offered(sheet, board).ideas
    against = im.board_of(*im.result(0.40, 0.25, 0.35, odds=(2.4, 3.6, 2.7)), *im.goals(0.51))
    assert offered(sheet, paid(against, (8, 1.0))).ideas == {}, "an idea the page's figure does not agree with is none"


def test_a_price_nobody_should_believe_is_not_offered() -> None:
    def left(**change: Any) -> set[str]:
        prices = dict(USUAL.prices)
        prices[("1X2", "Away", D(0))] = replace(prices[("1X2", "Away", D(0))], **change)
        return {o.selection for o in offered(im.sheet_of(), Board(prices)).offers if o.market == "1X2"}

    assert "Away" in left()
    for change in ({"books": 2}, {"page": None}, {"houses": None}, {"state": "shown"}, {"asked_at": im.AT - timedelta(hours=4)}, {"behind": 0.02}, {"houses": 0.59}, {"paid": {8: D("2.10")}},
                   {"paid": {8: D("1.04")}}):
        assert "Away" not in left(**change), change
    assert left(paid={8: D("2.10"), 32: D("1.90")}) >= {"Away"}, "the house that pays too much is dropped, and the other stays"


def test_only_what_comes_in_or_not_is_offered() -> None:
    board = im.board_of(*im.result(0.50, 0.26, 0.24, odds=(2.0, 3.6, 4.0)), *im.goals(0.6), *im.goals(0.55, 2.75), *im.goals(0.5, 3), im.price("AH", "Home", -0.5, odds=2.0, page=0.5),
                        im.price("AH", "Home", -1, odds=2.6, page=0.36), im.price("AH", "Home", -1.5, odds=3.2, page=0.3))
    lines = {(o.market, str(o.line)) for o in offered(im.sheet_of(), paid(board, (8, 1.0))).offers if o.market in ("OU", "AH")}
    assert lines == {("OU", "2.5"), ("AH", "-1.5")}, "no whole line, no quarter, and half a goal is the result said again"


def test_an_idea_that_hangs_on_a_player_in_doubt_waits_for_the_line_ups() -> None:
    def keeper_in_doubt(c: dict[str, Any]) -> None:
        c["absences"]["away"]["players"] = [im.absent("Tiago Sá", player_id=8, first_choice_gk=True, doubt=True)]

    for board in (USUAL, paid(im.usual_board(away_odds=1.70), (8, 1.0))):  # at a price for a pick, and at one that gives none
        m = offered(im.sheet_of(im.better_away, keeper_in_doubt), board)
        assert m.ideas["superior:away"].waits_for == ("Tiago Sá",) and m.said() == ()
        assert all(o.idea is None for o in build.wanted(m, Asked(2, 3, reasoned=False))), "nor is it offered to whoever asks for anything"


def test_it_is_read_back_as_it_was_kept() -> None:
    m = offered(im.sheet_of(im.better_away), USUAL)
    assert pool.of_json(m.fixture_id, m.kickoff_at, m.at, pool.as_json(m)) == m


# ── the one that loses least ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def match(fid: int, *offers: Offer, hours: float = 8, ideas: Sequence[str] = ("superior:home",), evidence: str = "alta", account: pool.Account | None = (0.62, 0.21, 0.17, 0.64)) -> Match:
    return Match(fid, MORNING + timedelta(hours=hours), MORNING - timedelta(minutes=30), account, account, {i: Idea(i, 120, evidence, SAID) for i in ideas}, offers, fid % 3)


def offer(page: float, *houses: float, market: str = "1X2", selection: str = "Home", line: str = "0", idea: str | None = "superior:home", fair: float | None = None) -> Offer:
    """``houses``: what each pays, the first is house 1."""
    return Offer(market, selection, D(line), page, page if fair is None else fair, 8, MORNING, {n: D(str(o)) for n, o in enumerate(houses, start=1)}, idea, None if idea is None else "idea")


def test_it_is_made_in_the_one_house_that_leaves_most_of_it_whole() -> None:
    """The best price of each is in two houses, and a parlay is made in one: 1,60 and 1,45 in the first, 1,55 and 1,55 in the second."""
    two = [match(1, offer(0.62, 1.60, 1.55)), match(2, offer(0.64, 1.45, 1.55))]
    found = build.build(two, Asked(2.0, 2.6))
    assert found is not None and (found.house, str(found.odds)) == (2, "2.40") and found.page == pytest.approx(0.62 * 0.64) and found.keeps == pytest.approx(2.40 * 0.62 * 0.64)
    here = build.build(two, Asked(2.0, 2.6), houses=[1])
    assert here is not None and (here.house, str(here.odds)) == (1, "2.32")
    assert build.build(two, Asked(2.0, 2.6), houses=[9]) is None and build.build(two[:1], Asked(1.2, 2.6)) is None, "two selections at least"


def test_at_the_same_cost_the_one_with_more_behind_it_goes_first() -> None:
    weak, strong = match(1, offer(0.60, 1.62), evidence="justa"), match(2, offer(0.60, 1.62))
    fixed = match(3, offer(0.60, 1.62))
    found = build.build([weak, strong, fixed], Asked(2.5, 2.7, most=2))
    assert found is not None and {leg.match.fixture_id for leg in found.legs} == {2, 3}
    bare, cheaper = (match(4, offer(page, 1.62, idea=None), ideas=()) for page in (0.61, 0.615))
    any_of = Asked(2.5, 2.7, most=2, reasoned=False)
    of = build.build([strong, bare, fixed], any_of)
    assert of is not None and {leg.match.fixture_id for leg in of.legs} == {2, 3}, "1.6 of a hundred cheaper is not enough to go before one with reasons"
    of = build.build([strong, cheaper, fixed], any_of)
    assert of is not None and 4 in {leg.match.fixture_id for leg in of.legs}, "and 2.5 is"
    assert build.build([bare, cheaper], Asked(2.5, 2.7)) is None, "PrediGol's own are made of reasons alone"


def test_the_filters_are_of_the_market_and_of_the_odds_of_each() -> None:
    of = [match(i, offer(0.60, 1.62), offer(0.80, 1.22, market="DC", selection="1X")) for i in (1, 2, 3, 4)]
    short = build.build(of, Asked(1.4, 1.6, markets=frozenset({"DC"})))
    assert short is not None and {leg.offer.market for leg in short.legs} == {"DC"} and len(short.legs) == 2
    high = build.build(of, Asked(2.5, 2.8, odds_from=D("1.50")))
    assert high is not None and all(leg.odds >= D("1.50") for leg in high.legs)


def test_what_is_said_of_it_is_worked_out_of_its_selections() -> None:
    assert build.falls_by_one([0.5, 0.5]) == pytest.approx(0.5 / 0.75) and build.falls_by_one([1.0, 1.0]) == 0.0
    b = build.build([match(1, offer(0.70, 1.40)), match(2, offer(0.55, 1.78)), match(3, offer(0.80, 1.22))], Asked(2.9, 3.2))
    assert b is not None and len(b.legs) == 3 and b.legs[build.hardest(b.legs)].match.fixture_id == 2
    assert [build.units(D(o), k) for o, k in (("2.10", 0.985), ("2.10", 0.97), ("20.00", 0.99))] == [D("0.5"), D("0.25"), D("0.25")], "and never more than half (D3)"


def test_the_one_drawn_at_random_is_the_same_every_time_and_chooses_nothing() -> None:
    there = [match(i, offer(0.5 + i / 100, 1.5 + i / 50, idea=None), offer(0.3, 2.9, selection="Away", idea=None), ideas=()) for i in range(1, 25)]
    drawn = [build.at_random(there, Asked(4.5, 6.0, 2, 8), house=1, seed=f"d{n}") for n in range(40)]
    assert all(d is not None and 4.5 <= float(d.odds) <= 6.01 and len({leg.match.fixture_id for leg in d.legs}) == len(d.legs) for d in drawn)
    assert build.at_random(there, Asked(4.5, 6.0, 2, 8), house=1, seed="d3") == drawn[3] and len({tuple(leg.match.fixture_id for leg in d.legs) for d in drawn if d is not None}) > 30
    assert build.at_random(there, Asked(4.5, 6.0, 2, 8), house=7, seed="d3") is None


# ── two ideas of one match ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

MORE = offer(0.64, 1.50, 1.48, 1.47, market="OU", selection="Over", line="2.5", idea="abierto")
WIN = offer(0.62, 1.55, 1.52, 1.53)
SOLD = {("result_and_total", "Home/Over", D("2.5")): {1: D("2.05"), 2: D("2.10"), 3: D("2.00")}}


def test_two_ideas_of_a_match_are_counted_on_its_goals_and_paid_at_the_price_the_house_asks() -> None:
    m = match(1, WIN, MORE, ideas=("superior:home", "abierto"))
    (found,) = pair.pairs(m, SOLD)
    assert (found.house, str(found.odds), str(found.apart), found.books) == (2, "2.10", "2.2496", 3)
    assert found.page == pytest.approx(0.4527, abs=5e-4) == found.houses and found.keeps == pytest.approx(0.951, abs=1e-3)
    size = next(s for s in rules.SIZES if s.kind == "del_partido")
    assert pair.best([found], size) is found and pair.best([replace(found, odds=D("1.80"))], size) is None, "0.81 of every unit is not enough"
    given = give.given_pair(found, size, among=1)
    assert (given.kind, given.size, given.odds, len(given.legs)) == ("del_partido", "dos_cosas", D("2.10"), 2) and given.content["multiplied"] == pytest.approx(0.3968)
    assert given.content["multiplied"] < given.page, "multiplying would say 40 where it is 45"


def test_a_pair_needs_two_ideas_three_houses_and_a_price_to_believe() -> None:
    m = match(1, WIN, MORE, ideas=("superior:home", "abierto"))
    assert pair.twos(match(1, WIN, replace(MORE, idea="superior:home"))) == [] and pair.pairs(match(1, WIN), SOLD) == []
    key = next(iter(SOLD))
    assert pair.pairs(m, {key: {1: D("2.05"), 2: D("2.10")}}) == [] and pair.pairs(m, {}) == []
    (kept,) = pair.pairs(m, {key: {1: D("2.05"), 2: D("2.60"), 3: D("2.00")}})
    assert kept.house == 1, "2.60 is eighteen of a hundred over what the houses say: it is a mistake of that house"


# ── the ones of a day ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def a_saturday(n: int = 30) -> list[Match]:
    """``n`` matches with an idea each, half of them today, and as many without any."""
    out = []
    for i in range(1, n + 1):
        page = 0.50 + (i * 7 % 20) / 100
        best = round(0.985 / page, 2)
        out.append(match(i, offer(page, best, round(best * 0.97, 2)), offer(min(page + 0.22, 0.93), round(0.975 / min(page + 0.22, 0.93), 2), market="DC", selection="1X"), hours=3 + i % 12 + 24 * (i % 2)))
        out.append(match(100 + i, offer(page, round(0.93 / page, 2), round(0.94 / page, 2), idea=None), hours=3 + i % 12 + 24 * (i % 2), ideas=()))
    return out


def test_a_day_has_one_of_each_total_and_no_match_is_in_two_of_them() -> None:
    found, missing = give.of_a_day(a_saturday(), DAY, pairs_of=lambda left: [])
    armed = [g for g in found if g.arm == "armado"]
    assert [(g.kind, g.size) for g in armed] == [("del_dia", "dos"), ("del_dia", "cinco"), ("varios_dias", "veinte"), ("varios_dias", "doscientos")] and missing == ["dos_cosas"]
    for g, size in zip(armed, [s for s in rules.SIZES if s.kind != "del_partido"], strict=True):
        assert size.low <= g.odds <= size.high and size.least <= len(g.legs) <= size.most and g.content["keeps"] >= size.keeps and g.units <= D("0.5")
        assert all(leg.idea is not None and leg.content["reasons"] for leg in g.legs)
        days = {local_day(leg.kickoff_at) for leg in g.legs}
        assert days == {DAY} if g.kind == "del_dia" else len(days) == 2
    used = [leg.fixture_id for g in armed for leg in g.legs]
    assert len(used) == len(set(used)), "one that fails loses one parlay and not four"
    twins = {g.size: g for g in found if g.arm == "control"}
    assert set(twins) == {"dos", "cinco", "veinte", "doscientos"} and all(twins[g.size].house == g.house and twins[g.size].kind == g.kind for g in armed)
    assert give.of_a_day(a_saturday(), DAY, pairs_of=lambda left: []) == (found, missing), "the same matches give the same ones"


def test_a_quiet_day_has_fewer_and_none_is_padded() -> None:
    few = [m for m in a_saturday(8) if local_day(m.kickoff_at) == DAY]
    found, missing = give.of_a_day(few, DAY, pairs_of=lambda left: [])
    assert {g.size for g in found if g.arm == "armado"} <= {"dos", "cinco"} and {"veinte", "doscientos"} <= set(missing), "of several days it needs more than one"
    assert give.of_a_day([m for m in few if not m.ideas], DAY, pairs_of=lambda left: [])[0] == []
    dear = [match(i, offer(0.60, 1.45)) for i in range(1, 6)]
    assert "dos" in give.of_a_day(dear, DAY, pairs_of=lambda left: [])[1], "two selections that leave 0.87 each are not given"


def test_the_pair_is_of_a_match_no_other_parlay_of_the_day_holds() -> None:
    asked: list[set[int]] = []
    size = next(s for s in rules.SIZES if s.kind == "del_partido")
    both = match(7, WIN, MORE, ideas=("superior:home", "abierto"))

    def read(left: Sequence[Match]) -> list[pair.Pair]:
        asked.append({m.fixture_id for m in left})
        return pair.pairs(both, SOLD)

    found, missing = give.of_a_day(a_saturday(), DAY, pairs_of=read)
    armed = {g.size: {leg.fixture_id for leg in g.legs} for g in found if g.arm == "armado"}
    assert size.name not in missing and armed["dos_cosas"] == {7} and not asked[0] & (armed["dos"] | armed["cinco"]) and 7 not in armed["veinte"] | armed["doscientos"]


def test_they_are_given_in_the_morning_of_bogota() -> None:
    def at(hour: int, minute: int = 0) -> datetime:
        return day_start(DAY) + timedelta(hours=hour, minutes=minute)

    assert [give.is_time(at(*x)) for x in ((5, 59), (6, 0), (12, 59), (13, 0))] == [False, True, True, False]
    assert [job.mode({rules.SWITCH: w}) for w in ("", "off", "shadow", "on", "yes")] == ["off", "off", "shadow", "on", "off"] and job.mode({}) == "off"


# ── how they end ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_how_a_parlay_ends_by_how_its_selections_do() -> None:
    def ends(*states: str, one_match: bool = False) -> tuple[str, Decimal | None]:
        return settle.outcome([(s, D("1.50")) for s in states], total=D("2.25"), one_match=one_match)

    assert ends("win", "win") == ("won", D("1.25")) and ends("win", "pending") == ("open", None) and ends("pending", "loss") == ("lost", D(-1))
    assert ends("win", "void") == ("partial_void", D("0.50")) and ends("void", "void") == ("void", D(0)) and ends("win", "void", one_match=True) == ("void", D(0))
    assert ends("void", "pending") == ("open", None) and ends("void", "loss") == ("lost", D(-1))


# ── whether it comes true ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def ended(n: int, *, page: float = 0.4, won: float = 0.4, size: str = "dos", arm: str = "armado", a_day: int = 2, together: int = 1) -> list[forward.Ended]:
    """``n`` parlays, ``a_day`` a day, a share of them won, spread evenly; ``together``: the won ones come so many in a row, and the days are less alike."""
    one = forward.Selection(0.63, 0.62, 1.58, True, 0.62)
    out = []
    for i in range(n):
        step = i // together
        good = int((step + 1) * won + 1e-9) > int(step * won + 1e-9)
        out.append(forward.Ended(DAY + timedelta(days=i // a_day), size, arm, 2.4, page, page, good, (one, replace(one, won=good))))
    return out


def test_it_is_judged_with_the_owner_s_own_criterion_once_it_has_its_sample() -> None:
    assert forward.judge(ended(99))["verdict"] == "sin_muestra" and forward.judge(ended(100, a_day=4))["verdict"] == "sin_muestra", "25 days are not 30"
    good = forward.judge(ended(160))
    assert (good["verdict"], good["parlays"], good["days"]) == ("pasa", 100, 50) and abs(good["over"]) <= 100 * acceptance.MAX_OPTIMISM and good["low"] <= 0 <= good["high"]
    assert forward.judge(ended(100, page=0.55, won=0.2))["verdict"] == "no_pasa" and forward.judge(ended(100, page=0.2, won=0.6))["verdict"] == "no_pasa", "too low is not calibrated either"
    unsure = forward.judge(ended(100, page=0.46, together=2))
    assert unsure["verdict"] == "inconcluso" and unsure["over"] == 6.0 and unsure["low"] < 0 < unsure["high"] and forward.judge(ended(150), widened=True)["verdict"] == "sin_muestra"
    assert forward.judge(ended(220), widened=True)["parlays"] == 200
    assert (forward.ASKED[0], forward.DAYS) == (acceptance.MIN_SETTLED, acceptance.MIN_DAYS)


def test_the_protocol_says_what_is_done() -> None:
    p = protocol.require(forward.PROTOCOL)
    asked, widened = forward.ASKED
    assert p.registered_on == "2027-01-02" and p.seed == acceptance.SEED and rules.VERSION in p.question and rules.VERSION in p.data
    assert f"{asked} parlays en {forward.DAYS} días o más" in p.split and "Un día cuenta cuando todos los suyos están decididos" in p.split
    assert f"una sola ampliación a {widened}" in p.reject_rule and p.min_sample == f"{asked} parlays decididos en {forward.DAYS} días distintos o más; la ampliación, {widened}."
    assert f"más de {100 * acceptance.MAX_OPTIMISM:.0f} puntos" in p.null and "27-nov-2026" in p.pass_rule and "lo decide el dueño" in p.pass_rule
    assert f"{acceptance.BOOTSTRAP:,}".replace(",", ".") in p.primary_metric and "fbi.parlays.acceptance" in p.primary_metric
    assert set(forward.COUNTED) == {s.name for s in rules.SIZES if s.high <= 6} and "de cuota 2, de cuota 5 o de dos cosas del mismo partido" in p.unit
    assert {s.name for s in rules.SIZES} - set(forward.COUNTED) == {"veinte", "doscientos"} and "cuota 20 y de cuota 200" in p.secondary[0]


def test_the_long_ones_and_the_ones_drawn_are_told_and_decide_nothing() -> None:
    rows = [*ended(100), *ended(60, size="doscientos", page=0.005, won=0.0), *ended(100, arm="control", page=0.9, won=0.0)]
    assert forward.judge(rows) == forward.judge(ended(100)) and forward.counted(rows) == ended(100)
    of = forward.by_size(rows)
    assert of["doscientos"] == {"parlays": 60, "won": 0, "expected": 0.3, "units": -60.0, "by_one": 60} and of["dos"]["won"] == 40
    sides = forward.chosen_against_drawn(rows)
    assert sides["armado"]["selections"] == 320 and sides["control"] == {"selections": 200, "won": 100, "houses": 124.0, "page": 126.0}


# ── what a person may ask for ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_builder_takes_twenty_selections_and_the_odds_it_is_asked_for() -> None:
    from fbi.api.services.reading_parlays import asked_of

    (one,) = asked_of(Filters(total_odds=D(200), min_legs=8, max_legs=20))
    assert (round(one.low), round(one.high), one.least, one.most, one.odds_from, one.odds_to, one.reasoned) == (184, 224, 8, 20, D("1.10"), D("3.00"), False)
    (limit,) = asked_of(Filters(max_total_odds=D(10), min_odds=D("1.01"), max_odds=D("1.60"), reasoned=True))
    assert (limit.low, limit.high, limit.odds_from, limit.odds_to, limit.reasoned) == (8.0, 10.0, rules.LOWEST, D("1.60"), True), "a limit is not passed"
    assert [(a.low, a.high) for a in asked_of(Filters())] == [(4.5, 6.0), (1.2, 1000.0)]
    for bad in ({"max_legs": 21}, {"total_odds": D(1)}):
        with pytest.raises(FilterError):
            Filters(**bad)


def test_every_price_of_the_board_says_what_each_house_pays() -> None:
    """Without it there is nothing to make a parlay with in one house: an offer nobody pays is none."""
    assert all(isinstance(p, Price) and p.paid == {} for p in im.usual_board().prices.values()) and offered(im.sheet_of(), im.usual_board()).offers == ()


def test_the_clock_of_these_tests_is_the_day_s() -> None:
    assert MORNING.astimezone(UTC).hour == 11 and give.is_time(MORNING)
