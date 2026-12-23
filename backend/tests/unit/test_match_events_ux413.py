"""UX-413: a substitution says who goes off and who comes on, with a line-up and without one."""

from __future__ import annotations

from typing import Any

from fbi.api.contracts.center import MatchEvent
from fbi.api.services.match_events import told

RONALDO, COMAN, TONEY, SUB = 874, 508, 19220, 777
NAMES = {RONALDO: "C. Ronaldo", COMAN: "K. Coman", TONEY: "I. Toney", SUB: "A. Al Hamdan"}


def event(minute: int, kind: str, first: int | None, second: int | None = None, detail: str = "", known: bool = True) -> dict[str, Any]:
    """A row of ``repositories.center.EVENTS``; our own number of a man is the provider's plus a million, and None when we do not know him."""
    ours = lambda n: n + 1_000_000 if n and known else None  # noqa: E731
    return {"seq": minute, "minute": minute, "extra_minute": None, "side": "away", "player": NAMES.get(first or 0), "player_id": ours(first),
            "assist": NAMES.get(second or 0), "assist_id": ours(second), "type": kind, "detail": detail or None, "comments": None,
            "first": first, "second": second}


def change(e: MatchEvent) -> tuple[str | None, str | None]:
    return e.player, e.assist


def test_the_supercup_of_23_december() -> None:
    """Al-Ahli Jeddah - Al-Nassr, without a line-up: Ronaldo scored on 72 and went off on 77; the page said that he came on."""
    goal, sub = told([event(72, "Goal", RONALDO, detail="Penalty"), event(77, "subst", RONALDO, COMAN, "Substitution 2")], ())
    assert (goal.player, goal.assist) == ("C. Ronaldo", None)
    assert change(sub) == ("C. Ronaldo", "K. Coman")
    assert (sub.player_id, sub.assist_id) == (RONALDO + 1_000_000, COMAN + 1_000_000)


def test_written_the_other_way_round_it_is_turned() -> None:
    # by the line-up: the man written second started
    (sub,) = told([event(60, "subst", COMAN, RONALDO)], (RONALDO, TONEY))
    assert change(sub) == ("C. Ronaldo", "K. Coman") and (sub.player_id, sub.assist_id) == (RONALDO + 1_000_000, COMAN + 1_000_000)
    # and by what the match has told, where there is none: he had scored
    _, sub = told([event(9, "Goal", RONALDO), event(60, "subst", COMAN, RONALDO)], ())
    assert change(sub) == ("C. Ronaldo", "K. Coman")


def test_a_substitute_who_goes_off_again_goes_off() -> None:
    first, again = told([event(24, "subst", TONEY, COMAN), event(80, "subst", COMAN, SUB)], (TONEY,))
    assert change(first) == ("I. Toney", "K. Coman") and change(again) == ("K. Coman", "A. Al Hamdan")


def test_a_man_we_have_no_number_for_goes_off_all_the_same() -> None:
    (sub,) = told([event(60, "subst", TONEY, COMAN, known=False)], (TONEY,))
    assert change(sub) == ("I. Toney", "K. Coman") and (sub.player_id, sub.assist_id) == (None, None)


def test_where_nothing_says_who_was_on_the_pitch_it_stays_as_written() -> None:
    (sub,) = told([event(60, "subst", TONEY, COMAN)], ())
    assert change(sub) == ("I. Toney", "K. Coman")
    # one who left cannot be the one of the next change: both were off the pitch, and nothing is turned
    _, odd = told([event(50, "subst", TONEY, COMAN), event(60, "subst", SUB, TONEY)], (TONEY,))
    assert change(odd) == ("A. Al Hamdan", "I. Toney")


def test_the_other_events_are_as_they_came() -> None:
    rows = [event(9, "Goal", COMAN, RONALDO, "Normal Goal"), event(30, "Card", RONALDO, detail="Yellow Card"), event(40, "Var", TONEY)]
    out = told(rows, (RONALDO,))
    assert [(e.player, e.assist, e.type, e.detail) for e in out] == [
        ("K. Coman", "C. Ronaldo", "Goal", "Normal Goal"), ("C. Ronaldo", None, "Card", "Yellow Card"), ("I. Toney", None, "Var", None)]
    assert told([], (RONALDO,)) == []
