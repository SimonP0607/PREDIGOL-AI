"""IA-722 (the owner's ninth axis): how much of a unit a pick carries (``fbi.picks.ideas.units``). What its price pays over the houses is nearly all of it, what the page sees over them a
twentieth; a cup, few houses or a gap hold it at half, out of prudence; what has no figure to trust has none; and a limit of its match, its competition and its day cuts it. Pure: what reads
the database is ``tests/integration/test_pick_units_db_ia722.py``. The matches are ``idea_matches``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, get_args

import pytest

from fbi.api.contracts.intelligence import idea_picks as c19
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import counts, reasons, units
from fbi.picks.ideas.choose import Choice, Outcome, SaidAs
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.ideas.units import Stake

from .idea_matches import (
    AWAY,
    HOME,
    absent,
    better_away,
    board_of,
    goals,
    open_match,
    price,
    result,
    sheet_of,
    tight_match,
    usual_board,
)

Change = Callable[[dict[str, Any]], None]
BOARD = usual_board()


def pick(sheet: Sheet, idea: str, p: Price, *, said: SaidAs = "win", outcome: Outcome = "pick") -> Choice:
    return Choice(next(r for r in (*reasons.readings(sheet), *counts.readings(sheet)) if r.idea.name == idea), outcome, price=p, said_as=said)


def away(odds: float, houses: float, *, page: float | None = None, **more: Any) -> Price:
    return price("1X2", "Away", odds=odds, houses=houses, page=houses if page is None else page, **more)


def weighed(p: Price, *changes: Change, idea: str = "superior:away", said: SaidAs = "win", board: Board = BOARD) -> Stake:
    sheet = sheet_of(better_away, *changes)
    return units.weigh(pick(sheet, idea, p, said=said), sheet, board)


def codes(stake: Stake) -> list[str]:
    return [h.code for h in stake.held]


def out(side: str, *names: str, **marks: Any) -> Change:
    of: dict[str, Any] = {"key": True, **marks}

    def change(c: dict[str, Any]) -> None:
        c["absences"][side] = {"players": [absent(n, player_id=60 + i, **of) for i, n in enumerate(names)]}
    return change


# ── what it is worth, and the unit that gives ───────────────────────────────────────────────────

@pytest.mark.parametrize(("houses", "worth", "unit"), [(0.52, 4.0, 1.0), (0.50, 0.0, 1.0), (0.4995, -0.1, 0.5), (0.49, -2.0, 0.5), (0.4895, -2.1, 0.25), (0.45, -10.0, 0.25)])
def test_the_price_against_the_houses_gives_the_unit(houses: float, worth: float, unit: float) -> None:
    stake = weighed(away(2.0, houses))
    assert (stake.worth, stake.units, stake.weighed, stake.held, stake.none) == (worth, unit, unit, (), None)
    assert [(p.code, p.points) for p in stake.parts] == [("price", worth), ("our_figure", 0.0)]


def test_what_the_page_sees_over_the_houses_counts_a_twentieth() -> None:
    """Ten points over them, which is what Kelly's rule put the most on, add one per cent at 2,00; they do not buy a whole unit for a price that pays three per cent less than the houses say."""
    stake = weighed(away(2.0, 0.485, page=0.585))
    assert [(p.code, p.points) for p in stake.parts] == [("price", -3.0), ("our_figure", 1.0)] and stake.parts[1].params == {"over": 10.0}
    assert (stake.worth, stake.units) == (-2.0, 0.5)
    under = weighed(away(2.0, 0.52, page=0.50))
    assert [(p.code, p.points) for p in under.parts] == [("price", 4.0), ("our_figure", -0.2)] and under.units == 1.0


def test_the_parts_as_they_are_told_add_up_to_what_decides() -> None:
    for odds, houses, page in ((1.83, 0.5317, 0.5712), (1.37, 0.7061, 0.7333), (2.11, 0.4659, 0.5129), (1.95, 0.5083, 0.5291)):
        stake = weighed(away(odds, houses, page=page), out("home", "Uno"))
        assert stake.worth == pytest.approx(sum(p.points for p in stake.parts)) and all(round(p.points, 1) == p.points for p in stake.parts)


def test_a_weighty_man_out_on_one_side_alone_moves_it() -> None:
    fair = away(2.0, 0.50)
    mine, theirs = weighed(fair, out("away", "Suyo")), weighed(fair, out("home", "Del rival", "Otro"))
    assert [(p.code, p.points, dict(p.params)) for p in mine.parts[2:]] == [("own_absence", -0.6, {"players": ["Suyo"]})] and mine.units == 0.5
    assert [(p.code, p.points, dict(p.params)) for p in theirs.parts[2:]] == [("rival_absence", 0.6, {"players": ["Del rival", "Otro"]})] and theirs.units == 1.0
    for both in ((out("away", "Suyo"), out("home", "Del rival")), (out("away", "En duda", doubt=True),), (out("away", "Cualquiera", key=False),)):
        assert [p.code for p in weighed(fair, *both).parts] == ["price", "our_figure"], "on both sides, in doubt, or a man who does not weigh: nothing"


def test_the_goals_are_of_nobody_and_an_absence_does_not_move_them() -> None:
    stake = weighed(goals(0.55, odds=(1.9, 1.9), houses=0.54)[0], open_match, out("home", "Uno"), idea="abierto", said="goals")
    assert [p.code for p in stake.parts] == ["price", "our_figure"]


# ── what holds it at half a unit ─────────────────────────────────────────────────────────────────

def test_what_the_houses_say_is_not_settled_yet_and_it_carries_half_at_most() -> None:
    """Nothing came out worse there: it is prudence, and it takes nothing from what the pick is worth."""
    def cup(c: dict[str, Any]) -> None:
        c["dossier"]["context"] = {"knockout": True}

    def between_countries(c: dict[str, Any]) -> None:
        c["fixture"]["competition_type"] = "Cup"

    def low(c: dict[str, Any]) -> None:
        c["fixture"] |= {"competition_type": "League", "competition_tier": units.LOW_LEAGUE}

    def gap(c: dict[str, Any]) -> None:
        c["missing"] = ["lineups", "h2h", "market", "stats"]

    good = away(2.0, 0.53)
    for p, changes, held in ((replace(good, books=5), (), "few_houses"), (good, (cup,), "cup"), (good, (between_countries,), "cup"), (good, (low,), "low_league"), (good, (gap,), "gaps"),
                             (away(2.21, 0.50), (), "long_odds")):
        stake = weighed(p, *changes)
        assert codes(stake) == [held] and stake.worth is not None and stake.worth > 5 and (stake.units, stake.weighed) == (0.5, 0.5), held
    assert weighed(good, gap).held[0].params == {"gaps": ["h2h", "stats"]}, "the line-ups come later and the prices are read elsewhere: no gap"
    assert codes(weighed(replace(good, books=6))) == [] and codes(weighed(away(2.20, 0.50))) == []
    assert codes(weighed(good, cup, low)) == ["cup"], "a cup is told once"


def test_reasons_that_are_only_enough_hold_it_too() -> None:
    def one_against(c: dict[str, Any]) -> None:
        c["absences"]["away"]["players"] = [absent("Ricardo Horta", player_id=7, key=True), absent("Tiago Sá", player_id=8, first_choice_gk=True)]

    sheet = sheet_of(better_away, one_against)
    c = pick(sheet, "superior:away", away(2.0, 0.53))
    assert c.evidence == "justa" and "fair_reasons" in codes(units.weigh(c, sheet, BOARD))


def test_it_holds_and_never_lifts() -> None:
    short = weighed(away(2.5, 0.35))
    assert codes(short) == ["long_odds"] and short.units == 0.25, "a quarter stays a quarter"


# ── what carries none ─────────────────────────────────────────────────────────────────────

def test_what_cannot_be_judged_carries_none_and_says_why() -> None:
    sheet = sheet_of(better_away)
    studied = units.weigh(pick(sheet, "superior:away", away(3.4, 0.31), outcome="estudio"), sheet, BOARD)
    nobody = units.weigh(pick(sheet, "superior:away", replace(away(2.0, 0.5), houses=None)), sheet, BOARD)
    corner = units.weigh(pick(sheet, "muchos_corners", price("CORNERS_OU", "Over", 9.5, odds=1.9, page=0.56, state="experimental"), said="count"), sheet, BOARD)
    assert [(s.units, s.none, s.parts, s.worth) for s in (studied, nobody, corner)] == [(None, "en_estudio", (), None), (None, "sin_casas", (), None), (None, "en_evaluacion", (), None)]
    assert all(s.kept()["units"] is None and s.kept()["none"] for s in (studied, nobody, corner))


# ── what makes it fail ───────────────────────────────────────────────────────────────────────

def test_what_makes_it_fail_is_told_with_the_page_s_own_figures() -> None:
    board = board_of(*result(0.21, 0.24, 0.55))
    sheet, open_, tight = sheet_of(better_away), sheet_of(open_match), sheet_of(tight_match)
    win = units.fails(pick(sheet, "superior:away", away(1.9, 0.55)), board)
    margin = units.fails(pick(sheet, "superior:away", price("AH", "Away", -1.5, odds=2.9, page=0.30), said="margin"), board)
    assert win == (("draw", 0.24), ("loses", 0.21)), "the likeliest first"
    assert [c for c, _ in margin] == ["by_one", "draw", "loses"] and [p for _, p in margin] == pytest.approx([0.25, 0.24, 0.21]), "what its win has and it has not: all it is short of one"
    for s, idea, said, p, code in ((open_, "abierto", "goals", goals(0.6)[0], "few_goals"), (tight, "cerrado", "goals", goals(0.4)[1], "many_goals"),
                                   (open_, "abierto", "both", price("BTTS", "Yes", odds=1.7, page=0.6), "one_scoreless"), (tight, "cerrado", "both", price("BTTS", "No", odds=1.7, page=0.6), "both_score")):
        ((found, left),) = units.fails(pick(s, idea, p, said=said), board)  # type: ignore[arg-type]
        assert found == code and left == pytest.approx(0.4)
    assert units.fails(pick(sheet, "superior:away", away(1.9, 0.55)), board_of()) == (), "without the page's figures of the result nothing is made up"


# ── the room that is left ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("units_left", "step"), [(5.0, 1.0), (1.0, 1.0), (0.99, 0.5), (0.5, 0.5), (0.3, 0.25), (0.25, 0.25), (0.24, 0.0), (0.0, 0.0)])
def test_the_largest_unit_that_fits(units_left: float, step: float) -> None:
    assert units.step(units_left) == step


def test_a_limit_cuts_it_says_which_and_leaves_what_it_was_worth() -> None:
    whole = weighed(away(2.0, 0.53))
    for room, unit, by in (({"partido": 1.0, "competicion": 2.0, "dia": 10.0}, 1.0, None), ({"partido": 0.5, "competicion": 2.0, "dia": 9.0}, 0.5, "partido"),
                           ({"partido": 1.0, "competicion": 0.25, "dia": 6.0}, 0.25, "competicion"), ({"partido": 1.0, "competicion": 2.0, "dia": 0.1}, 0.0, "dia"),
                           ({"partido": 0.5, "competicion": 0.5, "dia": 0.5}, 0.5, "partido")):
        held = units.within(whole, room)  # type: ignore[arg-type]
        assert (held.units, held.bound_by, held.weighed, held.worth, dict(held.room)) == (unit, by, 1.0, whole.worth, room)
    assert units.within(units.Stake(None, none="en_estudio"), {"partido": 0.0, "competicion": 0.0, "dia": 0.0}) == units.Stake(None, none="en_estudio"), "what carries none takes no room"
    assert units.less({"partido": 1.0, "competicion": 2.0, "dia": 0.25}, 0.5) == {"partido": 0.5, "competicion": 1.5, "dia": 0.0}
    assert units.less({"partido": 1.0, "competicion": 2.0, "dia": 3.0}, None) == {"partido": 1.0, "competicion": 2.0, "dia": 3.0}


def test_a_match_never_carries_more_than_a_unit_whatever_its_two_picks_are_worth() -> None:
    left = dict(units.LIMITS)
    given = []
    for _ in range(2):
        stake = units.within(weighed(away(2.0, 0.53)), left)
        left = units.less(left, stake.units)
        given.append(stake.units)
    assert given == [1.0, 0.0], "the one behind by its reasons gets what the first one leaves"


# ── its words ───────────────────────────────────────────────────────────────────────

def test_every_part_is_told_in_both_languages() -> None:
    say = units.part_words
    assert say("price", -1.3, {}, team=AWAY, rival=HOME) == ("La cuota paga 1,3 % menos de lo que dicen las casas juntas.", "The price pays 1.3% less than the houses say together.")
    assert say("price", 2.0, {}, team=AWAY, rival=HOME)[0] == "La cuota paga 2,0 % más de lo que dicen las casas juntas."
    assert say("price", 0.0, {}, team=AWAY, rival=HOME) == ("La cuota paga lo que dicen las casas juntas.", "The price pays what the houses say together.")
    assert say("our_figure", 0.3, {"over": 3.2}, team=AWAY, rival=HOME)[0] == "Nuestra cifra va 3,2 puntos por encima de las casas. De eso cuenta una vigésima parte."
    assert say("our_figure", -0.1, {"over": -1.1}, team=AWAY, rival=HOME)[1] == "Our figure is 1.1 points under the houses. A twentieth of it counts."
    assert say("our_figure", 0.0, {"over": 0.0}, team=AWAY, rival=HOME)[0] == "Nuestra cifra dice lo mismo que las casas."
    assert say("own_absence", -0.6, {"players": ["Uno"]}, team=AWAY, rival=HOME)[0] == f"A {AWAY} le falta Uno, de los que más pesan. En {HOME} no hay bajas seguras de ese peso."
    assert say("rival_absence", 0.6, {"players": ["Uno", "Dos", "Tres"]}, team=AWAY, rival=HOME) == (
        f"A {HOME} le faltan Uno, Dos y Tres, de los que más pesan. En {AWAY} no hay bajas seguras de ese peso.",
        f"{HOME} are without Uno, Dos and Tres, of the ones who weigh the most. {AWAY} have nobody of that weight out for certain.")


def test_what_holds_it_and_what_makes_it_fail_are_told_too() -> None:
    assert units.held_words("few_houses", {"books": 4})[0] == "Solo la cotizan 4 casas, y lo que dicen se mueve más hasta el partido."
    assert units.held_words("gaps", {"gaps": ["h2h", "stats"]})[0] == "Falta parte de la lectura: sus enfrentamientos y estadística de sus partidos."
    told = {c: units.fail_words(c, team=AWAY, rival=HOME, line=2.5)[0] for c in get_args(units.Fail)}
    assert told == {"draw": "que empaten", "loses": f"que gane {HOME}", "by_one": f"que {AWAY} gane por un solo gol", "few_goals": "que haya 2 goles o menos",
                    "many_goals": "que haya 3 goles o más", "one_scoreless": "que uno de los dos no marque", "both_score": "que marquen los dos"}
    assert units.fail_words("few_goals", team=None, rival=None, line=1.5) == ("que haya 1 gol o menos", "1 goal or fewer")


def test_every_block_a_packet_can_lack_has_its_word() -> None:
    """A new block of the packet is told as «otros datos» until it has one, and never by its code."""
    import re

    from fbi.ai import packet

    named = set(re.findall(r'missing\.append\("([a-z0-9_]+)"\)', Path(packet.__file__).read_text(encoding="utf-8")))
    assert {"h2h", "stats", "lineups", "market"} <= named and named - units.NOT_A_GAP <= set(units.GAPS)
    assert units.held_words("gaps", {"gaps": ["factors", "forecast", "algo_nuevo", "stats"]}) == (
        "Falta parte de la lectura: otros datos y estadística de sus partidos.", "Part of the reading is missing: other data and statistics of their matches.")


def test_no_word_of_it_is_a_code_or_says_luck_or_why_it_would_fail() -> None:
    """The reader never sees them; the owner does, and they are written as the rest of his page is."""
    every = [*(units.part_words(c, x, {"over": 2.0, "players": ["Uno"]}, team=AWAY, rival=HOME) for c in get_args(units.Why) for x in (-1.0, 1.0)),
             *(units.held_words(c, {"books": 3, "gaps": list(units.GAPS)}) for c in get_args(units.Hold)), *(units.fail_words(c, team=AWAY, rival=HOME, line=2.5) for c in get_args(units.Fail)),
             *units.BOUND_WORDS.values(), *units.NONE_WORDS.values()]
    for es, en in every:
        assert es and en and es != en and not any(bad in f"{es} {en}".lower() for bad in ("suerte", "luck", "proveedor", "provider", "_", "none", "segura al", "garant"))
    assert set(units.BOUND_WORDS) == set(get_args(units.Bound)) == set(units.LIMITS) and set(units.NONE_WORDS) == set(get_args(units.NoUnit))


# ── the rule and what depends on it ─────────────────────────────────────────────────────────────

def test_the_numbers_of_the_rule_are_the_ones_that_were_written() -> None:
    """A change of any of them is another rule: ``stake-v3``, with its own protocol."""
    assert (units.RULE, units.STEPS, units.FAIR, units.SHORT, units.OF_OURS, units.WHO_IS_OUT, units.PRUDENT, units.FEW_HOUSES, units.LOW_LEAGUE, dict(units.LIMITS)) == \
        ("stake-v2", (1.0, 0.5, 0.25), 0.0, -2.0, 0.05, 0.3, 0.5, 5, 10, {"partido": 1.0, "competicion": 2.0, "dia": 10.0})
    assert str(cat.PRIORITY_TO) == "2.20"


def test_the_contract_knows_every_word_of_the_rule() -> None:
    for mine, theirs in ((units.Why, c19.StakeWhy), (units.Hold, c19.StakeHold), (units.Fail, c19.StakeFail), (units.Bound, c19.StakeBound), (units.NoUnit, c19.StakeNone)):
        assert get_args(mine) == get_args(theirs)
    assert set(c19.UNITS) == {0.0, *units.STEPS}


def test_what_is_kept_says_everything_that_decided() -> None:
    kept = units.within(weighed(away(2.0, 0.4917, page=0.53, books=4), out("away", "Suyo")), {"partido": 1.0, "competicion": 0.25, "dia": 3.0}).kept()
    assert kept == {"rule": "stake-v2", "units": 0.25, "weighed": 0.5, "worth": -1.9,
                    "parts": [{"code": "price", "points": -1.7, "params": {}}, {"code": "our_figure", "points": 0.4, "params": {"over": 3.8}},
                              {"code": "own_absence", "points": -0.6, "params": {"players": ["Suyo"]}}],
                    "held": [{"code": "few_houses", "params": {"books": 4}}], "fails": [{"code": "draw", "p": 0.24}, {"code": "loses", "p": 0.21}],
                    "none": None, "room": {"partido": 1.0, "competicion": 0.25, "dia": 3.0}, "bound_by": "competicion"}
