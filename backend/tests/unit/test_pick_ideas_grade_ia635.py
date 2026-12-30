"""What is asked of each reason of a pick once its match is over (IA-635): whether the match ended where it pointed, and whether the fact itself was seen in it."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.picks.ideas import answers, choose, grade, reasons
from fbi.picks.ideas.catalogue import Side
from fbi.picks.ideas.grade import Played
from fbi.picks.ideas.reasons import Signal
from tests.unit.idea_matches import AT, absent, better_away, sheet_of, usual_board

STATS: dict[Side, dict[str, float]] = {"home": {"xg": 0.8, "sot": 3.0}, "away": {"xg": 1.9, "sot": 7.0}}


def reason(code: str, points: str, side: str | None = None, who: tuple[int, ...] = (), **params: Any) -> dict[str, Any]:
    return {"code": code, "axis": "goals" if points in ("open", "closed") else "result", "points": points, "side": side, "who": list(who), "params": params, "layer": "estadistica",
            "weight": 1}


@pytest.mark.parametrize(("points", "score", "yes"), [
    ("home", (2, 1), True), ("home", (1, 1), False), ("away", (0, 1), True), ("draw", (1, 1), True), ("draw", (0, 1), False), ("open", (2, 1), True), ("open", (1, 1), False),
    ("closed", (1, 1), True), ("closed", (3, 0), False)])
def test_whether_the_match_ended_where_a_fact_pointed(points: str, score: tuple[int, int], yes: bool) -> None:
    assert grade.went(reason("form_good", points), Played(*score)) is yes


@pytest.mark.parametrize(("of", "match", "said"), [
    (reason("chances_ahead", "away", "away"), Played(1, 0, STATS), True),
    (reason("chances_ahead", "home", "home"), Played(1, 0, STATS), False),
    (reason("chances_ahead", "away", "away"), Played(1, 0), None),
    (reason("shots_ahead", "away", "away"), Played(1, 0, {"home": {"sot": 4.0}, "away": {"sot": 4.0}}), False),
    (reason("chances_total", "open"), Played(0, 0, STATS), False),
    (reason("chances_total", "closed"), Played(0, 0, {"home": {"xg": 1.0}, "away": {"xg": 1.1}}), True),
    (reason("shots_total", "open"), Played(0, 0, STATS), True),
    (reason("goals_seen", "open"), Played(2, 1), True), (reason("met_goals", "closed"), Played(2, 1), False),
    (reason("both_scored", "open"), Played(3, 0), False), (reason("both_scored", "closed"), Played(3, 0), True),
    (reason("stands_out", "away", "home", metric="sot_against", end="most", value=5.57), Played(1, 0, STATS), True),
    (reason("stands_out", "home", "home", metric="goals_for", end="most", value=2.1), Played(1, 0, STATS), False),
    (reason("stands_out", "closed", "away", metric="goals_against", end="least", value=0.6), Played(0, 0), True),
    (reason("stands_out", "away", "home", metric="sot_for", end="least", value=2.4), Played(0, 0), None),
    (reason("absent", "away", "home", who=(8, 9)), Played(0, 0, {}, frozenset({1, 2})), True),
    (reason("absent", "away", "home", who=(8, 9)), Played(0, 0, {}, frozenset({1, 9})), False),
    (reason("absent", "away", "home", who=()), Played(0, 0, {}, frozenset({1, 9})), None),
    (reason("keeper_out", "open", "home", who=(8,)), Played(0, 0), None),
    (reason("not_starting", "away", "home", who=(8,)), Played(0, 0, {}, frozenset({8}), frozenset({1})), True),
    (reason("form_good", "home", "home"), Played(1, 0, STATS), None), (reason("both_fear", "closed"), Played(0, 0), None)])
def test_whether_the_fact_itself_was_seen(of: dict[str, Any], match: Played, said: bool | None) -> None:
    """A player who came on late did not start: what was told of him was true. And how a side arrived is not something a match says."""
    assert grade.seen(of, match)[0] is said


def test_every_reason_of_a_pick_is_graded_in_its_place() -> None:
    def change(c: dict[str, Any]) -> None:
        better_away(c)
        c["absences"]["home"]["players"] = [absent("Lucas França", player_id=8, first_choice_gk=True, reason="Red Card")]
        c["standings"]["away"]["away_record"] = [1, 1, 6]

    sheet = sheet_of(change)
    pick = next(c for c in choose.decide(reasons.readings(sheet), sheet, usual_board(), at=AT) if c.outcome == "pick")
    kept = answers.content(pick, sheet)
    found = grade.grades(kept, Played(0, 2, STATS, frozenset({1, 2, 3})))
    assert [(g.speaks, g.place, g.code) for g in found] == [("for", i, r["code"]) for i, r in enumerate(kept["reasons"])] + [("against", i, r["code"]) for i, r in enumerate(kept["against"])]
    by = {(g.speaks, g.code): (g.went, g.seen) for g in found}
    assert by["for", "absent"] == (True, True) and by["for", "chances_ahead"] == (True, True) and by["for", "form_bad"] == (True, None) and by["against", "ground_bad"] == (False, None)
    assert answers.unbacked(kept) == []


def test_every_code_is_measured_or_known_not_to_be() -> None:
    """A new fact has to say what is asked of it afterwards: ``seen`` answers for each code the words know, with statistics and line-ups in."""
    from fbi.api.services.idea_picks import MEASURED
    from fbi.picks.ideas.words import CODES

    counted = {side: {**of, "corners": 5.0, "cards": 2.0, "shots": 11.0} for side, of in STATS.items()}
    match = Played(2, 1, counted, frozenset({1}), frozenset({1}))
    said = {c for c in CODES if grade.seen(reason(c, "open" if c in ("chances_total", "shots_total", "goals_seen", "both_scored", "met_goals") else "home", "home", who=(8,),
                                                  metric="goals_for", end="most", value=1.0, line=9.5, count="corners"), match)[0] is not None}
    assert said == MEASURED
    assert Signal("result", "home", "noticias", "absent", 1, "P:x").who == ()
