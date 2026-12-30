"""IA-635 (the owner's seventh axis): a pick is born from the reading of its match - two reasons of different layers, more for it than against it -, carries the
page's figure, is said with one market and one line, and asks the price last. Every number of its words is one of its data. The matches are ``idea_matches``."""

from __future__ import annotations

import ast
import inspect
from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.narrative import job as narrative
from fbi.picks.ideas import answers, choose, counts, prices, reasons, store, words
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import AWAY_BETTER, CLOSED, HOME_BETTER, IDEAS, OPEN
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.prices import Board
from fbi.picks.ideas.reasons import Reading, Signal
from fbi.picks.ideas.sheet import Expected, Sheet

from .idea_matches import (
    AT,
    AWAY,
    HOME,
    KICKOFF,
    absent,
    better_away,
    board_of,
    goals,
    met,
    news_item,
    open_match,
    price,
    result,
    sheet_of,
    tight_match,
    usual_board,
)

Change = Callable[[dict[str, Any]], None]


def read(sheet: Sheet) -> dict[str, Reading]:
    return {r.idea.name: r for r in reasons.readings(sheet)}


def signals(sheet: Sheet, code: str) -> list[Signal]:
    return [s for s in reasons.signals(sheet) if s.code == code]


def chosen(sheet: Sheet, board: Board) -> dict[str, Choice]:
    return {c.idea.name: c for c in choose.decide(reasons.readings(sheet), sheet, board, at=sheet.at)}


# ── the catalogue ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_an_idea_has_one_contrary_and_a_match_never_gives_both() -> None:
    contrary = {(a.name, b.name) for a in IDEAS for b in IDEAS if a.opposite(b)}
    assert contrary == {("superior:home", "superior:away"), ("superior:away", "superior:home"), ("abierto", "cerrado"), ("cerrado", "abierto")}
    for changes in ((better_away,), (open_match,), (tight_match,), ()):
        held = [r.idea for r in reasons.readings(sheet_of(*changes)) if r.why_not is None]
        assert not any(a.opposite(b) for a in held for b in held)


@pytest.mark.parametrize(("odds", "band"), [("1.29", "baja"), ("1.30", "prioridad"), ("2.20", "prioridad"), ("2.21", "alta"), ("3.00", "alta"), ("3.01", "estudio")])
def test_the_bands_are_the_owners(odds: str, band: str) -> None:
    assert cat.band_of(Decimal(odds)) == band


# ── the reading ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_plain_match_says_nothing_for_any_idea() -> None:
    sheet = sheet_of()
    assert reasons.signals(sheet) == () and {r.why_not for r in reasons.readings(sheet)} == {"sin_razones"}


def test_the_example_of_the_owner_is_read_as_his_analysis_read_it() -> None:
    found = read(sheet_of(better_away))
    braga = found["superior:away"]
    assert braga.layers_for == ("llegada", "estadistica") and braga.layers_against == () and braga.why_not is None
    assert {s.code for s in braga.speaks_for} == {"form_bad", "form_good", "ground_bad", "winless", "table_gap", "chances_ahead", "met_won"}
    # the same facts, read for the contrary, are what goes against it
    assert found["superior:home"].speaks_against == braga.speaks_for and found["superior:home"].why_not == "sin_razones"
    assert [s.code for s in braga.ordered()][:2] == ["form_bad", "chances_ahead"], "the first of each layer, before the rest of any"


def test_two_facts_of_one_layer_are_one_reason() -> None:
    def only_results(c: dict[str, Any]) -> None:
        better_away(c)
        for side in ("home", "away"):
            c["dossier"]["teams"][side]["all"] |= {"xg_for": 1.3, "xg_against": 1.3}
        c["h2h"] = met()

    braga = read(sheet_of(only_results))["superior:away"]
    assert len(braga.speaks_for) >= 4 and braga.layers_for == ("llegada",) and braga.why_not == "sin_razones"


def test_past_meetings_accompany_and_are_never_a_reason_by_themselves() -> None:
    def results_and_meetings(c: dict[str, Any]) -> None:
        better_away(c)
        for side in ("home", "away"):
            c["dossier"]["teams"][side]["all"] |= {"xg_for": 1.3, "xg_against": 1.3}

    braga = read(sheet_of(results_and_meetings))["superior:away"]
    assert "met_won" in {s.code for s in braga.speaks_for} and braga.layers_for == ("llegada",)


def test_as_much_against_as_for_is_no_idea() -> None:
    def shared(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["away"]["players"] = [absent("Ricardo Horta", player_id=7, key=True), absent("Tiago Sá", player_id=8, first_choice_gk=True)]
        c["stakes"]["away"] |= {"pressure": "settled"}
        c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 1.3, "xg_against": 1.3}
        c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 1.3, "xg_against": 1.3}

    braga = read(sheet_of(shared))["superior:away"]
    assert braga.layers_for == ("llegada",) and set(braga.layers_against) == {"en_juego", "noticias"} and braga.why_not == "sin_razones"


def test_the_ground_is_the_one_each_side_plays_on_and_a_neutral_one_says_nothing() -> None:
    def strong_at_home(c: dict[str, Any]) -> None:
        c["standings"]["home"] |= {"home_record": [6, 1, 0]}
        c["standings"]["away"] |= {"home_record": [7, 0, 0], "away_record": [0, 3, 4]}

    assert [(s.code, s.points, s.weight, s.params["wins"], s.params["n"]) for s in reasons.signals(sheet_of(strong_at_home))] == \
        [("ground_good", "home", 2, 6, 7), ("ground_bad", "home", 2, 0, 7)]

    def neutral(c: dict[str, Any]) -> None:
        strong_at_home(c)
        c["fixture"]["neutral"] = True

    assert reasons.signals(sheet_of(neutral)) == ()


def test_the_table_speaks_only_of_two_sides_of_one_table_that_follows_its_points() -> None:
    def far(c: dict[str, Any]) -> None:
        c["standings"]["home"] |= {"rank": 2, "points": 34}

    assert [(s.points, s.weight) for s in signals(sheet_of(far), "table_gap")] == [("home", 1)]
    for change in ({"group": "Grupo B"}, {"rank": 12}, {"played": 7}):
        def apart(c: dict[str, Any], change: dict[str, Any] = change) -> None:
            far(c)
            c["standings"]["home"] |= change
        assert signals(sheet_of(apart), "table_gap") == []


def test_the_shots_speak_only_where_the_chances_are_not_counted() -> None:
    def shots(c: dict[str, Any]) -> None:
        c["dossier"]["teams"]["home"]["all"] |= {"sot": 6.1, "sot_against": 2.9}

    assert signals(sheet_of(shots), "shots_ahead") == []

    def without_chances(c: dict[str, Any]) -> None:
        shots(c)
        for side in ("home", "away"):
            c["dossier"]["teams"][side]["all"] |= {"xg_for": None, "xg_against": None}
            c["stats"][side]["n_xg"] = 0

    assert [(s.points, s.weight) for s in signals(sheet_of(without_chances), "shots_ahead")] == [("home", 1)]


def test_the_goals_of_the_last_matches_are_set_against_what_is_usual_there() -> None:
    sheet = sheet_of(open_match)
    assert [(s.points, s.weight, s.params["home"], s.params["away"], s.params["usual"]) for s in signals(sheet, "goals_seen")] == [("open", 2, 8, 7, 50)]
    assert read(sheet)["abierto"].why_not is None

    def where_goals_are_usual(c: dict[str, Any]) -> None:
        open_match(c)
        c["market_form"]["league"]["over_2_5"] = 200  # 65 of a hundred or more

    assert signals(sheet_of(where_goals_are_usual), "goals_seen") == [], "seven of ten is what happens there every week"
    assert read(sheet_of(tight_match))["cerrado"].layers_for == ("llegada", "estadistica")


def test_who_is_missing_speaks_for_the_other_side_and_a_doubt_is_a_condition_and_no_reason() -> None:
    def out(c: dict[str, Any]) -> None:
        c["absences"]["home"]["players"] = [absent("Lucas França", first_choice_gk=True, reason="Red Card"), absent("Pedro Silva", player_id=91)]

    found = signals(sheet_of(out), "absent")
    assert [(s.points, s.weight, s.confirmed, [p["name"] for p in s.params["players"]]) for s in found] == [("away", 1, True, ["Lucas França"])]
    assert [s.points for s in signals(sheet_of(out), "keeper_out")] == ["open"]

    def doubt(c: dict[str, Any]) -> None:
        c["absences"]["home"]["players"] = [absent("Lucas França", first_choice_gk=True, doubt=True)]

    sheet = sheet_of(doubt)
    assert reasons.signals(sheet) == ()
    assert [(n.code, n.params["player"]) for n in reasons.notes(sheet, HOME_BETTER)] == [("doubt", "Lucas França")]
    assert reasons.notes(sheet, AWAY_BETTER) == (), "a doubt of the other side is no condition of this one"


def test_the_official_line_up_has_the_last_word() -> None:
    def lined_up(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["away"]["players"] = [absent("Tiago Sá", player_id=8, first_choice_gk=True, doubt=True)]
        c["lineups"] = {"confirmed": True, "home": {"starters": list(range(100, 111))}, "away": {"starters": [8, *range(200, 210)]}}

    sheet = sheet_of(lined_up)
    assert sheet.lineups and reasons.missing(sheet, "away") == [] == reasons.in_doubt(sheet, "away"), "the goalkeeper in doubt plays"
    benched = signals(sheet, "not_starting")
    assert [(s.axis, s.points, s.params["player"], s.confirmed) for s in benched] == [("result", "home", "Ricardo Horta", True), ("goals", "closed", "Ricardo Horta", True)]
    assert read(sheet)["superior:away"].layers_against == ("noticias",)


def test_the_goalkeeper_in_doubt_who_does_not_start_is_a_fact_of_the_match() -> None:
    def left_out(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["home"]["players"] = [absent("Lucas França", player_id=8, first_choice_gk=True, doubt=True)]
        c["lineups"] = {"confirmed": True, "home": {"starters": list(range(100, 111))}, "away": {"starters": [7, *range(200, 210)]}}

    sheet = sheet_of(left_out)
    assert [(s.axis, s.points, s.params["player"], s.who) for s in signals(sheet, "not_starting")] == [("result", "away", "Lucas França", (8,)), ("goals", "open", "Lucas França", (8,))]
    assert words.clause(signals(sheet, "not_starting")[0])[0] == "Lucas França, arquero titular de Marítimo, no sale desde el inicio"
    assert reasons.in_doubt(sheet, "home") == [] and reasons.notes(sheet, HOME_BETTER) == (), "with the official line-up nobody is in doubt"
    assert read(sheet)["superior:away"].layers_for == ("llegada", "estadistica", "noticias")


def test_an_idea_that_hangs_on_a_starter_in_doubt_waits_for_the_line_ups() -> None:
    """«Una idea que depende de un titular espera a la alineación»: the goalkeeper or the scorer of its side; and a usual starter is told and does not hold it."""
    def doubt(side: str, **marks: Any) -> Change:
        def change(c: dict[str, Any]) -> None:
            better_away(c)
            c["absences"][side]["players"] = [absent("Tiago Sá", player_id=8, doubt=True, **marks)]
        return change

    held = chosen(sheet_of(doubt("away", first_choice_gk=True)), usual_board())["superior:away"]
    assert (held.outcome, held.why_not, held.waits_for) == ("sin_pick", "en_duda", ("Tiago Sá",)) and held.price is not None
    assert words.why_not(store.as_row(held))[0] == "Depende de que juegue Tiago Sá: espera a la alineación oficial."
    assert chosen(sheet_of(doubt("home", first_choice_gk=True)), usual_board())["superior:away"].outcome == "pick", "the other side's goalkeeper is not its own"
    assert chosen(sheet_of(doubt("away", key=True)), usual_board())["superior:away"].outcome == "pick", "a usual starter is one of eleven"
    assert chosen(sheet_of(doubt("away", first_choice_gk=True)), usual_board(away_odds=1.72))["superior:away"].why_not == "precio_corto", "the price is said first"

    def plays(c: dict[str, Any]) -> None:
        doubt("away", first_choice_gk=True)(c)
        c["lineups"] = {"confirmed": True, "home": {"starters": list(range(100, 111))}, "away": {"starters": [7, 8, *range(200, 209)]}}

    assert chosen(sheet_of(plays), usual_board())["superior:away"].outcome == "pick"


def test_a_pick_never_says_the_contrary_of_what_the_chronicle_expects() -> None:
    """The two are read from the same figures; if one day they part, there is no pick (step 6 of the owner's analysis)."""
    def why(change: Change, board: Board, name: str, **expects: Expected) -> str | None:
        market = {"result": "1X2", "total": "OU", "both": "BTTS"}
        return chosen(sheet_of(change, expects={market[k]: v for k, v in expects.items()}), board)[name].why_not

    assert why(better_away, usual_board(), "superior:away", result=Expected("away", 0.55)) is None
    assert why(better_away, usual_board(), "superior:away", result=Expected("draw", 0.40)) == "contra_cronica"
    usual = board_of(*goals(0.52, odds=(2.0, 1.9)), price("BTTS", "Yes", odds=1.9, page=0.56), price("BTTS", "No", odds=1.9, page=0.44))
    assert why(open_match, usual, "abierto", total=Expected("under", 0.56, 2.5)) == "contra_cronica"
    assert why(open_match, usual, "abierto", total=Expected("under", 0.52, 2.5)) is None, "under fifty-five the chronicle takes no side"
    assert why(open_match, usual, "abierto", total=Expected("under", 0.56, 3.5)) is None, "another line is another thing"
    assert why(open_match, usual, "abierto", both=Expected("no", 0.60)) is None, "three goals and one side without any are not contrary"

    def both_score(c: dict[str, Any]) -> None:
        for side in ("home", "away"):
            c["dossier"]["teams"][side]["all"] |= {"over_2_5": 5, "btts": 8, "xg_for": 1.8, "xg_against": 1.7}

    assert why(both_score, usual, "abierto", both=Expected("yes", 0.56)) is None and why(both_score, usual, "abierto", both=Expected("no", 0.56)) == "contra_cronica"
    assert narrative.OUTLOOK_LEAN["OU"] == narrative.OUTLOOK_LEAN["BTTS"] == cat.EXPECTED_FROM and float(choose.GOAL_LINE) == narrative.OUTLOOK_LINE


def test_the_goals_are_named_as_the_chronicle_names_them() -> None:
    """«Un partido abierto» is, in the chronicle, one with no clear winner: the pick beside it cannot use the words for something else."""
    written = inspect.getsource(narrative.outlook_told)
    for idea in (OPEN, CLOSED):
        es, en = words.idea(idea, HOME, AWAY)
        assert f'"un {es}"' in written and f'"{en}"' in written
    told = " ".join(s["es"] for name, change, board in (("abierto", open_match, board_of(*goals(0.58, odds=(1.75, 2.1)))), ("cerrado", tight_match, board_of(*goals(0.42, odds=(2.3, 1.75)))))
                    for s in kept(change, board=board, name=name)["text"])
    assert "abierto" not in told and "cerrado" not in told


def test_what_each_side_plays_for() -> None:
    def settled(c: dict[str, Any]) -> None:
        c["stakes"]["home"]["pressure"], c["stakes"]["away"]["pressure"] = "settled", "europe"

    assert [(s.points, s.params["team"]) for s in signals(sheet_of(settled), "settled")] == [("away", HOME)]

    def fear(c: dict[str, Any]) -> None:
        c["stakes"]["home"]["pressure"] = c["stakes"]["away"]["pressure"] = "relegation"

    assert [s.points for s in signals(sheet_of(fear), "both_fear")] == ["closed"]

    def draw_is_enough(c: dict[str, Any]) -> None:
        c["table_enough"] = {"home": "draw"}
        c["stakes"]["home"]["remaining"] = 1

    assert {(s.axis, s.points) for s in signals(sheet_of(draw_is_enough), "draw_enough")} == {("result", "draw"), ("goals", "closed")}


def test_a_second_leg_changes_who_has_to_go_and_get_it() -> None:
    def second_leg(c: dict[str, Any]) -> None:
        c["dossier"]["context"] = {"second_leg": {"first_leg_score_home_side": 0, "first_leg_score_away_side": 2}}

    sheet = sheet_of(second_leg)
    assert [(s.code, s.points, s.weight, s.params["team"]) for s in reasons.signals(sheet)] == [("tie_ahead", "draw", 2, AWAY), ("tie_behind", "open", 2, HOME)]
    assert "ninety" in {n.code for n in reasons.notes(sheet, AWAY_BETTER)}


def test_a_calendar_is_told_and_never_counted() -> None:
    def tired(c: dict[str, Any]) -> None:
        c["schedule"] |= {"flags": ["away_short_rest"]}
        c["schedule"]["away"]["rest_days"] = 2.9
        c["calendar_notes"]["away"] |= {"trip": {"km": 1210, "neutral": False}, "next": {"days": 3.0, "competition": "Europa League", "other": True, "home": True}}

    sheet = sheet_of(tired)
    assert reasons.signals(sheet) == () and [n.code for n in reasons.notes(sheet, AWAY_BETTER)] == ["next_match", "rest", "trip"]
    assert reasons.notes(sheet, HOME_BETTER) == () and len(reasons.notes(sheet, OPEN)) == 3


# ── the choice ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_reading_holds_and_the_price_says_whether_it_is_one_to_take() -> None:
    sheet = sheet_of(better_away)
    given = chosen(sheet, usual_board())["superior:away"]
    assert (given.outcome, given.said_as, given.band, given.evidence) == ("pick", "win", "prioridad", "media")
    assert given.price is not None and (given.price.pct, given.price.least) == (55, Decimal("1.82"))
    assert [(a.role, a.price.ref) for a in given.alternatives] == [("prudente", ("DC", "X2", 0)), ("arriesgada", ("AH", "Away", Decimal("-1.5")))]
    short = chosen(sheet, usual_board(away_odds=1.72))["superior:away"]
    assert (short.outcome, short.why_not) == ("sin_pick", "precio_corto"), "a clear reading, no pick: the price already has it"


@pytest.mark.parametrize(("change", "why"), [
    ({"books": 2}, "pocas_casas"), ({"asked": timedelta(hours=4)}, "cuota_vieja"), ({"houses": 0.70}, "cuota_atipica"), ({"state": "en_calibracion"}, "sin_cifra")])
def test_why_a_price_is_not_one_to_take(change: dict[str, Any], why: str) -> None:
    board = board_of(*result(0.21, 0.24, 0.55, odds=(4.9, 3.8, 1.86)))
    held = dict(board.prices)
    held["1X2", "Away", Decimal(0)] = price("1X2", "Away", odds=1.86, page=0.55, **change)
    found = chosen(sheet_of(better_away), Board(held))["superior:away"]
    assert (found.outcome, found.why_not) == ("sin_pick", why)


def test_a_price_may_be_older_while_the_match_is_further_away() -> None:
    old = price("1X2", "Away", odds=1.86, page=0.55, asked=timedelta(hours=6))
    assert old.old(AT, KICKOFF) and not old.old(AT, AT + timedelta(hours=30))


def test_the_page_has_to_agree_and_what_it_does_not_say_is_studied_only_over_three() -> None:
    sheet = sheet_of(better_away)
    against = board_of(*result(0.33, 0.30, 0.37, odds=(3.0, 3.3, 2.8)))
    assert chosen(sheet, against)["superior:away"].why_not == "cifra_en_contra"
    far = board_of(*result(0.42, 0.30, 0.28, odds=(2.3, 3.3, 3.75)))
    studied = chosen(sheet, far)["superior:away"]
    assert (studied.outcome, studied.why_not, studied.band) == ("estudio", "en_estudio", "estudio")
    assert chosen(sheet, Board())["superior:away"].why_not == "sin_cuota"
    assert chosen(sheet, board_of(*result(0.21, 0.24, 0.55), price("1X2", "Draw", odds=3.5, page=None)))["superior:away"].why_not == "sin_cifra"


def test_a_win_that_pays_too_little_is_said_with_a_margin_only_when_there_are_reasons_for_one() -> None:
    def board(margin: float) -> Board:
        return board_of(*result(0.08, 0.14, 0.78, odds=(12.0, 7.0, 1.25)), price("AH", "Away", -1.5, odds=1.8, page=margin), price("AH", "Away", -2.5, odds=3.0, page=0.33))

    def thrashing(c: dict[str, Any]) -> None:
        better_away(c)
        c["dossier"]["teams"]["home"]["all"] |= {"goals_for": 0.7, "goals_against": 2.1}
        c["dossier"]["teams"]["away"]["all"] |= {"goals_for": 2.6, "goals_against": 0.8}

    by_two = chosen(sheet_of(thrashing), board(0.57))["superior:away"]
    assert (by_two.outcome, by_two.said_as) == ("pick", "margin") and by_two.price is not None and by_two.price.line == Decimal("-1.5")
    assert chosen(sheet_of(thrashing), board(0.48))["superior:away"].why_not == "cuota_baja", "the page does not say so"
    assert chosen(sheet_of(better_away), board(0.57))["superior:away"].why_not == "cuota_baja", "there is no reason for more than a win"


def test_the_goals_are_said_with_two_and_a_half_with_the_next_line_or_with_both_sides_scoring() -> None:
    usual = board_of(*goals(0.58, odds=(1.75, 2.1)), *goals(0.34, 3.5, odds=(2.9, 1.4)), *goals(0.8, 1.5, odds=(1.25, 3.9)), price("BTTS", "Yes", odds=1.8, page=0.57))
    found = chosen(sheet_of(open_match), usual)["abierto"]
    assert found.price is not None and (found.said_as, found.price.ref) == ("goals", ("OU", "Over", Decimal("2.5")))
    assert [a.price.line for a in found.alternatives] == [Decimal("1.5"), Decimal("3.5")]
    low = board_of(*goals(0.80, odds=(1.27, 3.6)), *goals(0.60, 3.5, odds=(1.72, 2.1)))
    further = chosen(sheet_of(open_match), low)["abierto"]
    assert further.price is not None and (further.outcome, further.said_as, further.price.line) == ("pick", "goals_next", Decimal("3.5"))

    def both_score(c: dict[str, Any]) -> None:
        open_match(c)
        for side in ("home", "away"):
            c["dossier"]["teams"][side]["all"] |= {"over_2_5": 5, "btts": 8}

    both = chosen(sheet_of(both_score), usual)["abierto"]
    assert both.price is not None and (both.said_as, both.price.ref) == ("both", ("BTTS", "Yes", Decimal(0)))


def test_from_two_twenty_to_three_a_pick_needs_the_owners_five_conditions() -> None:
    def board(page: float, houses: float) -> Board:
        held = dict(board_of(*result(0.27, 0.27, page, odds=(3.6, 3.5, 2.3))).prices)
        held["1X2", "Away", Decimal(0)] = price("1X2", "Away", odds=2.3, page=page, houses=houses)
        return Board(held)

    plain = chosen(sheet_of(better_away), board(0.46, 0.42))["superior:away"]
    assert plain.why_not == "condiciones" and set(plain.unmet) == {"hecho_confirmado", "en_contra_escrito"}

    def with_facts(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["home"]["players"] = [absent("Lucas França", first_choice_gk=True)]
        c["stakes"]["away"]["pressure"], c["stakes"]["home"]["pressure"] = "settled", "relegation"

    assert chosen(sheet_of(with_facts), board(0.46, 0.42))["superior:away"].outcome == "pick"
    assert chosen(sheet_of(with_facts), board(0.45, 0.43))["superior:away"].unmet == ("valor",)


def test_a_match_that_can_give_no_pick_says_so_before_anything_else() -> None:
    def friendly(c: dict[str, Any]) -> None:
        better_away(c)
        c["dossier"]["context"] = {"friendly": True}

    def no_statistics(c: dict[str, Any]) -> None:
        better_away(c)
        c["dossier"]["teams"]["home"]["all"]["n_stats"] = 2

    assert {c.why_not for c in chosen(sheet_of(friendly), usual_board()).values()} == {"amistoso"}
    assert {c.why_not for c in chosen(sheet_of(no_statistics), usual_board()).values()} == {"sin_estadistica"}


def test_two_picks_a_match_of_different_families_in_order_of_their_reasons() -> None:
    def both(c: dict[str, Any]) -> None:
        better_away(c)
        for side, over in (("home", 7), ("away", 8)):
            c["dossier"]["teams"][side]["all"] |= {"over_2_5": over}
        c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 1.2, "xg_against": 2.4}
        c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 2.2, "xg_against": 1.1}

    held = dict(usual_board().prices) | {p.ref: p for p in goals(0.58, odds=(1.75, 2.1))}
    found = chosen(sheet_of(both), Board(held))
    given = [c for c in found.values() if c.outcome == "pick"]
    assert {c.idea.name for c in given} == {"superior:away", "abierto"} and len({c.idea.family for c in given}) == 2


def test_the_order_never_looks_at_the_value() -> None:
    source = ast.parse(inspect.getsource(choose.strength))
    read_ = {n.attr for n in ast.walk(source) if isinstance(n, ast.Attribute)}
    assert not read_ & {"over_fair", "over_houses", "odds", "second"}


# ── the words and the ten answers ──────────────────────────────────────────────────────────────────────────────────────────────────────

def kept(*changes: Change, board: Board | None = None, name: str = "superior:away", **more: Any) -> dict[str, Any]:
    sheet = sheet_of(*changes, **more)
    found = chosen(sheet, board or usual_board())[name]
    assert found.outcome == "pick", found.why_not
    return answers.content(found, sheet)


def test_every_reason_has_its_words_and_no_word_without_a_reason() -> None:
    said = {a.value for module in (reasons, counts) for n in ast.walk(ast.parse(inspect.getsource(module)))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "Signal" for a in (n.args[3],) if isinstance(a, ast.Constant)}
    said |= {"unbeaten", "winless", "chances_ahead", "shots_ahead", "goals_seen", "both_scored", "chances_total", "shots_total"}  # named in a table of the module
    said |= {"corners_ahead", "corners_ground"}  # and given to the function that says which side is ahead
    assert said == words.CODES


def test_a_pick_answers_the_ten_questions_and_every_number_is_one_of_its_data() -> None:
    news = (news_item(), news_item("n2", status="RUMOR", player="Alguien"), news_item("n3", side="away", kind="news", news_type="statement", status="PROBABLE", es="El técnico espera un partido difícil", en=None))
    body = kept(better_away, news=news)
    assert [a["key"] for a in body["answers"]] == list(answers.QUESTIONS) and all(a["es"] and a["en"] and len(a["es"]) == len(a["en"]) for a in body["answers"])
    assert answers.unbacked(body) == []
    assert [n["id"] for n in body["news"]] == ["n1", "n3"], "a rumour is no news of a pick"
    assert body["answers"][3]["es"] == ["Otro Jugador se pierde el partido (confirmada, CS Marítimo).", "El técnico espera un partido difícil (probable, CS Marítimo)."]
    assert body["answers"][5]["es"] == ["55 %, y las casas dicen 55 %."] and body["answers"][0]["es"][1] == "Cuota mínima: 1,82."
    assert len(body["reasons"]) >= 2 and len({r["layer"] for r in body["reasons"]}) >= 2 and all(r["ref"] for r in body["reasons"])
    assert body["unknown"] == ["lineups", "news"] or body["unknown"][0] == "lineups"


@pytest.mark.parametrize(("change", "board", "name"), [
    (better_away, None, "superior:away"),
    (open_match, board_of(*goals(0.58, odds=(1.75, 2.1)), *goals(0.34, 3.5, odds=(2.9, 1.4)), *goals(0.8, 1.5, odds=(1.25, 3.9))), "abierto"),
    (tight_match, board_of(*goals(0.42, odds=(2.3, 1.75)), *goals(0.22, 3.5, odds=(4.2, 1.27)), *goals(0.7, 1.5, odds=(1.4, 3.4))), "cerrado")])
def test_the_justification_is_of_four_to_six_sentences_in_the_two_languages(change: Change, board: Board | None, name: str) -> None:
    body = kept(change, board=board, name=name)
    text = body["text"]
    assert answers.SENTENCES[0] <= len(text) <= answers.SENTENCES[1]
    assert text[0]["role"] == "idea" and [s["role"] for s in text][-3:] == ["against", "figure", "depends"] and {s["role"] for s in text[1:-3]} <= {"reason"}
    assert all(s[lang].endswith(".") and s[lang][0].isupper() and "{" not in s[lang] for s in text for lang in ("es", "en"))
    assert answers.unbacked(body) == []


def test_what_goes_against_it_is_always_said() -> None:
    def tired_and_poor_away(c: dict[str, Any]) -> None:
        better_away(c)
        c["standings"]["away"]["away_record"] = [1, 1, 6]

    body = kept(tired_and_poor_away)
    assert [a["code"] for a in body["against"]] == ["ground_bad"]
    assert "En contra: Braga ganó solo 1 de sus 8 partidos como visitante esta temporada." in [s["es"] for s in body["text"]]
    clean = kept(better_away)
    assert clean["against"] == [] and any(s["es"].startswith("En contra no encontramos nada: miramos ") for s in clean["text"])


def test_the_houses_that_say_less_are_told_as_a_risk() -> None:
    held = dict(usual_board().prices)
    held["1X2", "Away", Decimal(0)] = price("1X2", "Away", odds=1.86, page=0.55, houses=0.51)

    def opened(c: dict[str, Any]) -> None:
        better_away(c)
        c["market"] = {"selections": [{"market": "1X2", "selection": "Away", "line": "0", "p_fair": 0.52, "opening_p_fair": 0.56}]}

    body = kept(opened, board=Board(held))
    assert [n["code"] for n in body["notes"]] == ["houses_lower", "drift"] and answers.unbacked(body) == []
    assert "Las casas lo daban al 56 % cuando abrieron y ahora al 51 %." in body["answers"][6]["es"]


def test_a_number_that_is_not_one_of_the_data_is_found() -> None:
    body = kept(better_away)
    body["text"][0]["es"] = "Vemos a Braga superior: ganó 10 partidos con 2,47 goles."
    assert answers.unbacked(body) == ["2.47"], "ten is in the data: the matches of his scorer"


def test_no_reader_is_told_whose_the_data_is_nor_promised_anything() -> None:
    forbidden = ("proveedor", "provider", "segur", "garant", "sure", "guarantee", "modelo", "model", "valor", "value")
    for change, board, name in ((better_away, None, "superior:away"), (open_match, board_of(*goals(0.58, odds=(1.75, 2.1))), "abierto")):
        body = kept(change, board=board, name=name)
        told = " ".join([*(s[lang] for s in body["text"] for lang in ("es", "en")), *(s for a in body["answers"] for s in (*a["es"], *a["en"]))]).lower()
        assert not [w for w in forbidden if w in told]


def _signal(code: str, **params: Any) -> Signal:
    return Signal("result", "home", "llegada", code, 1, "P:x", "home", {"team": HOME, "rival": AWAY, **params})


@pytest.mark.parametrize(("signal", "es"), [
    (_signal("form_good", points=18, of=18, n=6), "Marítimo ganó sus últimos 6 partidos"),
    (_signal("form_bad", points=0, of=18, n=6), "Marítimo perdió sus últimos 6 partidos"),
    (_signal("ground_bad", wins=0, n=7, ground="away"), "Marítimo no ganó ninguno de sus 7 partidos como visitante esta temporada"),
    (_signal("ground_good", wins=7, n=7, ground="home"), "Marítimo ganó sus 7 partidos en casa esta temporada"),
    (_signal("unbeaten", n=10, at_least=True), "Marítimo lleva al menos 10 partidos sin perder"),
    (_signal("similar_bad", wins=0, played=5, first=13, last=18), "Marítimo no ganó ninguno de sus 5 partidos ante los equipos que están entre el 13.º y el 18.º, la zona de Braga"),
    (_signal("table_gap", rank=2, points=34, played=15, rival_rank=9, rival_points=20, rival_played=12), "Marítimo es 2.º con 34 puntos en 15 partidos y Braga, 9.º con 20 en 12"),
    (_signal("absent", count=1, players=[{"name": "Lucas França", "mark": "keeper", "kind": "suspension"}]), "Marítimo no tendrá a su arquero titular, Lucas França (sanción)"),
    (_signal("absent", count=5, players=[{"name": "A", "mark": "keeper", "kind": None}, {"name": "B", "mark": "scorer", "kind": "injury"}, {"name": "C", "mark": "starter", "kind": None}]),
     "Marítimo no tendrá a su arquero titular, A, ni a su goleador, B (lesión), ni a otros tres titulares"),
    (_signal("absent", count=3, players=[{"name": n, "mark": "starter", "kind": None} for n in ("A", "B", "Ibrahim")]), "Marítimo no tendrá a tres titulares: A, B e Ibrahim"),
    (_signal("tie_behind", gap=1), "Marítimo llega a la vuelta un gol abajo y tiene que salir a buscarlo"),
    (_signal("stands_out", metric="sot_against", end="most", value=5.57, total=78, n=14), "Marítimo es el que más tiros al arco recibe de su tabla: 5,57 por partido")])
def test_the_words_of_a_fact(signal: Signal, es: str) -> None:
    told = words.clause(signal)
    assert told[0] == es and "{" not in told[1]


def test_the_market_is_said_as_a_reader_says_it() -> None:
    said = {p.ref: words.market(p, HOME, AWAY) for p in usual_board().prices.values() if p.selection != "Draw"}
    assert said["AH", "Away", Decimal("-1.5")] == ("Braga gana por dos goles o más", "Braga to win by two goals or more")
    assert said["DC", "X2", Decimal(0)][0] == "Braga gana o empata" and said["OU", "Under", Decimal("2.5")] == ("menos de 2,5 goles", "under 2.5 goals")
    with pytest.raises(ValueError, match="no words"):
        words.market(price("AH", "Home", 0, odds=1.9, page=0.5), HOME, AWAY)


# ── the prices ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("p", "least"), [(0.55, "1.82"), (0.5, "2.00"), (0.58, "1.73"), (0.625, "1.60"), (0.3333, "3.01")])
def test_the_least_price_is_the_fair_one_rounded_up(p: float, least: str) -> None:
    assert prices.least_odds(p) == Decimal(least)


def test_the_contraries_are_never_said_together_on_the_goals_either() -> None:
    found = chosen(sheet_of(open_match), board_of(*goals(0.5, odds=(2.05, 2.05))))
    assert found[OPEN.name].outcome == "pick" and found[CLOSED.name].outcome == "sin_pick"
