"""IA-727, the parlay laboratory asked of combinations that share no match: which ones are counted, when a question is answered, that it is answered once, and what the table beside it says.
Pure; the rows of the database are ``tests/integration/test_lab_answers_db_ia727.py``."""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services.aftermath import lab_say, learning
from fbi.parlaylab import answers as lab
from fbi.parlaylab import patterns
from fbi.parlaylab.preregistered import PREREGISTERED

BEGAN = datetime(2026, 12, 3, 7, 42, tzinfo=UTC)
FIRST = date(2026, 12, 4)
QUESTION = patterns.Hypothesis("control_mas_selecciones_aciertan_menos", "3 contra 2", "…", "hit_rate", {"n_legs": 3}, {"n_legs": 2}, "less", BEGAN)


def combo(n: int, day: date, legs: int, won: bool, matches: tuple[int, ...], **also: Any) -> dict[str, Any]:
    return {"id": n, "n_legs": legs, "structure": "distinct", "scope": "same_day", "band": "lt2_5", "eligible": True, "p_joint": 0.4, "combined_odds": 2.4, "p_market_joint": 0.4,
            "known_at": datetime(day.year, day.month, day.day, 12, tzinfo=UTC), "day": day, "result": "won" if won else "lost", "profit_units": 1.4 if won else -1.0, "markets": ["1X2"], "plain": True,
            "fixture_ids": list(matches), **also}


def month(days: int = 30, *, a_day: int = 8, won: dict[int, float] | None = None) -> list[dict[str, Any]]:
    """Each day, ``a_day`` combinations of 3 and as many of 2, each of matches of its own; a share of each kind won, drawn with a fixed seed."""
    share, rows, n, match, rng = won or {2: 0.5, 3: 0.25}, [], 0, 0, random.Random(7)
    for d in range(days):
        for legs in (2, 3):
            for _ in range(a_day):
                n += 1
                rows.append(combo(n, FIRST + timedelta(days=d), legs, rng.random() < share[legs], tuple(range(match, match + legs))))
                match += legs
    return rows


def ask(rows: list[dict[str, Any]], question: patterns.Hypothesis = QUESTION, *, among: int = 16) -> dict[str, Any]:
    return lab.answer(question, rows, until=FIRST + timedelta(days=400), among=among)


def test_none_of_the_ones_counted_shares_a_match_and_both_sides_grow_together() -> None:
    day = [combo(i, FIRST, 2, False, (i, i + 1)) for i in range(40)]  # each shares one with the next
    used: set[int] = set()
    left, right = lab.apart((day[:20], day[20:]), word="x", used=used)
    taken = [m for r in (*left, *right) for m in r["fixture_ids"]]
    assert len(taken) == len(set(taken)) and used == set(taken) and abs(len(left) - len(right)) <= 3 and len(left) >= 6
    assert patterns.clusters([{**r, "pick_ids": r["fixture_ids"]} for r in day]).values() and len(set(patterns.clusters([{**r, "pick_ids": r["fixture_ids"]} for r in day]).values())) == 1, \
        "counted as groups of the ones tied by something, the forty are one"
    behind, ahead = lab.apart((day[:20], day[20:]), word="x", used=set(), have=(0, 30))
    assert len(behind) > len(ahead) == 0 or len(behind) >= len(ahead), "the side with fewer goes first"


def test_which_ones_are_counted_has_nothing_to_do_with_how_they_ended() -> None:
    rows = month(20)
    other = [{**r, "result": "lost" if r["result"] == "won" else "won", "profit_units": 0.4 - r["profit_units"]} for r in rows]
    until = FIRST + timedelta(days=400)
    mine, theirs = lab.sample(QUESTION, rows, until=until), lab.sample(QUESTION, other, until=until)
    assert [(d, len(g), len(b)) for d, g, b in mine[0]] == [(d, len(g), len(b)) for d, g, b in theirs[0]]
    assert ask(rows) == ask(list(reversed(rows))), "nor with the order they come in"


def test_a_question_waits_for_two_hundred_of_each_side_in_twenty_eight_days_and_is_answered_with_the_first_that_have_them() -> None:
    few = ask(month(27))
    assert (few["state"], few["group"], few["baseline"], few["days"]) == ("en_marcha", 216, 216, 27) and "difference" not in few, "how it goes is not said while it waits"
    assert ask(month(40, a_day=4))["state"] == "en_marcha", "forty days of four are 160"
    there = ask(month(28))
    assert (there["state"], there["group"], there["days"], there["answered_with"]) == ("sustentada", 224, 28, (FIRST + timedelta(days=27)).isoformat())
    assert there["difference"] == pytest.approx(-0.25, abs=0.1) and there["ci95"][0] < there["difference"] < there["ci95"][1] < 0 and there["p_value"] < there["bar"] == pytest.approx(0.05 / 16, abs=1e-5)
    after = month(28) + [{**r, "id": r["id"] + 10_000, "day": r["day"] + timedelta(days=60), "known_at": r["known_at"] + timedelta(days=60), "fixture_ids": [f + 90_000 for f in r["fixture_ids"]],
                          "profit_units": 5.0, "result": "won"} for r in month(28)]
    assert ask(after) == there, "no day after the ones that answered it counts"


def test_it_says_when_it_is_the_other_way_round_and_when_nothing_is_seen() -> None:
    assert ask(month(28, won={2: 0.25, 3: 0.5}))["state"] == "al_reves"
    alike = ask(month(28, won={2: 0.5, 3: 0.5}))
    assert alike["state"] == "no_sustentada" and alike["ci95"][0] < 0 < alike["ci95"][1]
    assert ask(month(28, won={2: 0.5, 3: 0.25}), replace(QUESTION, direction="different"))["state"] == "sustentada"


def test_an_answer_keeps_what_was_said_and_what_came_on_each_side() -> None:
    told = ask(month(28), replace(QUESTION, metric="optimism", direction="greater"))
    assert (told["state"], told["said_group"], told["said_baseline"]) == ("sustentada", 0.4, 0.4) and told["mean_group"] == pytest.approx(0.15, abs=0.08) and told["mean_baseline"] == pytest.approx(-0.1, abs=0.08)
    es, en = lab_say.sides(told) or ("", "")
    assert es.startswith("Decía 40,0 % y se ganó el ") and ". En el otro lado decía 40,0 % y se ganó el " in es and en.startswith("It said 40.0% and ") and en.endswith("% were won")
    assert "said_group" not in ask(month(28)) and lab_say.sides(ask(month(27))) is None
    money = {"metric": "roi", "mean_group": -0.064, "mean_baseline": -0.2513}
    assert lab_say.sides(money) == ("De cada 100 puestas se perdieron 6,4; en el otro lado, 25,1", "Of every 100 staked 6.4 were lost; on the other side, 25.1")
    assert lab_say.sides({**money, "mean_group": 0.02}) == ("De cada 100 puestas se ganaron 2,0; en el otro lado se perdieron 25,1", "Of every 100 staked 2.0 were won; on the other side, 25.1 were lost")


def test_nothing_of_before_it_was_registered_counts() -> None:
    late = replace(QUESTION, registered_at=datetime(2026, 12, 20, tzinfo=UTC))
    assert ask(month(30), late)["days"] == 14


def test_a_side_the_laboratory_does_not_draw_closes_the_question() -> None:
    of_one = replace(QUESTION, group={"structure": "same_match"}, baseline={"structure": "distinct"})
    assert ask(month(27), of_one)["state"] == "en_marcha"
    closed = ask(month(28), of_one)
    assert (closed["state"], closed["group"]) == ("sin_un_lado", 0) and closed["state"] in lab.CLOSED and closed["state"] not in lab.ANSWERED


def test_an_answer_that_was_given_is_not_asked_again() -> None:
    kept = {QUESTION.key: {"key": QUESTION.key, "state": "no_sustentada", "group": 201}}
    other = replace(QUESTION, key="otra")
    told = lab.answers([QUESTION, other], month(28), until=FIRST + timedelta(days=60), kept=kept)
    assert told[0] == kept[QUESTION.key] and told[1]["state"] == "sustentada" and [h.key for h in lab.still_open([QUESTION, other], kept)] == ["otra"]
    again = {"control": {"key": "control", "state": "en_marcha"}}
    assert lab.still_open([replace(QUESTION, key="control")], again), "one on its way is asked"


def test_one_that_gives_something_back_says_nothing_of_how_often_they_are_won() -> None:
    """A handicap of one goal that ends on the line counts as won, and what was said of it was said of the times it does not end there."""
    given_back = [{**r, "plain": False, "result": "partial_void", "profit_units": 0.9} for r in month(28)]
    assert ask(given_back)["days"] == 0 and ask(given_back, replace(QUESTION, metric="optimism"))["days"] == 0
    assert ask(given_back, replace(QUESTION, metric="roi"))["days"] == 28, "in money, what is given back is already in the sum"
    assert set(lab.TOLD_BY_HOW_OFTEN) == set(patterns.METRICS) - {"roi"} and lab.table(given_back, until=FIRST + timedelta(days=60)) == []


def test_only_the_days_that_are_whole_are_looked_at() -> None:
    assert lab.answer(QUESTION, month(30), until=FIRST + timedelta(days=9), among=16)["days"] == 10
    assert timedelta(hours=48) + timedelta(hours=72) + timedelta(days=1) <= lab.WAIT, "as far as a combination reaches, and until a match without a result is void"


def test_the_table_says_what_the_houses_expected_what_came_and_what_was_lost() -> None:
    rows = [*month(30), combo(9_999, FIRST, 2, True, (900_001,), structure="same_match")]
    told = {(t["by"], t["kind"]): t for t in lab.table(rows, until=FIRST + timedelta(days=60))}
    two, three = told[("selecciones", "2")], told[("selecciones", "3")]
    assert (two["combinations"], two["days"], two["enough"], two["houses"], two["came_in"]) == (240, 30, True, 0.4, pytest.approx(0.5, abs=0.08)) and two["left"] == pytest.approx(two["came_in"] * 2.4 - 1, abs=1e-3) and two["announced"] == pytest.approx(-0.04)
    assert three["came_in"] < two["came_in"] and three["left_ci95"][0] < three["left"] < three["left_ci95"][1] and ("selecciones", "10-20") not in told
    assert told[("mercado", "1X2")]["combinations"] == 480 and ("dias", "multiday") not in told, "a kind with none is not there"
    assert not {t["enough"] for t in lab.table(month(20), until=FIRST + timedelta(days=60))} - {False}


def test_every_question_and_every_kind_has_its_words() -> None:
    assert set(lab_say.SUPPOSED) == {str(q["key"]) for q in PREREGISTERED} and len(lab_say.SUPPOSED) == 16
    assert set(lab_say.KINDS) == {(by, kind) for by, kind, _ in lab.KINDS} and set(lab_say.STATES) == {"en_marcha", *lab.CLOSED}


def test_what_was_answered_is_told_once_and_the_rest_is_counted() -> None:
    def q(key: str, state: str) -> dict[str, Any]:
        return {"key": key, "title": key, "state": state, "group": 204, "baseline": 231, "days": 28, "asked": 200, "asked_days": 28}

    keys = list(lab_say.SUPPOSED)
    look = {"version": lab.VERSION, "until": "2027-01-04", "questions": [q(k, "sustentada" if i < 5 else "en_marcha") for i, k in enumerate(keys)], "table": []}
    (told,) = learning.of_lab(look, [])
    assert told["es"].startswith("El laboratorio de parlays contestó 5 de sus 16 preguntas. Se cumple que los de 3 selecciones se ganan menos que los de 2; ") and told["es"].endswith("; y 2 más.")
    assert told["figures"] == {"answered": keys[:5], "open": 11} and told["next_es"] == "No cambia nada por sí solo. Siguen abiertas 11."
    assert learning.of_lab(look, [{"conclusions": [], "held_back": [], "lab": look}]) == [] and learning.of_lab(None, []) == []
