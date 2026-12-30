"""IA-643: «X es superior» rests on something of X, or of the two compared, and not only on what is wrong with the other."""

from __future__ import annotations

from typing import Any

from fbi.picks.ideas import choose, reasons, words
from fbi.picks.ideas.catalogue import AWAY_BETTER

from .idea_matches import AT, absent, better_away, board_of, result, sheet_of


def rival_down(c: dict[str, Any]) -> None:
    """The home side arrives badly and without its goalkeeper and three more; of the away side there is nothing good to say: Kilmarnock - Falkirk of 30 Dec 2026."""
    c["form"]["home"] |= {"sequence": "LLDLLL", "ppg": 0.17}
    c["dossier"]["teams"]["home"]["streaks"] = {"unbeaten": 0, "winless": 6}
    c["absences"]["home"]["players"] = [absent("Joel Robles", player_id=1, first_choice_gk=True), *(absent(f"Titular {i}", player_id=10 + i, key=True) for i in range(3))]


def of(*changes: Any) -> choose.Choice:
    sheet = sheet_of(*changes)
    board = board_of(*result(0.22, 0.26, 0.52, odds=(3.6, 3.5, 1.95)))
    return next(c for c in choose.decide(reasons.readings(sheet), sheet, board, at=AT) if c.idea.name == AWAY_BETTER.name)


def test_a_weak_rival_does_not_make_a_side_the_better_one() -> None:
    choice = of(rival_down)
    assert choice.reading.why_not is None and len(choice.reading.layers_for) >= 2, "two reasons of different layers: it held before"
    assert {s.side for s in choice.reading.speaks_for} == {"home"} and (choice.outcome, choice.why_not) == ("sin_pick", "razones_ajenas")
    assert words.why_not({"why_not": choice.why_not, "idea": choice.idea.name})[0] == "Las razones son los problemas del rival, y ninguna es de lo que este equipo hace bien."


def test_one_fact_of_its_own_or_of_the_two_is_enough() -> None:
    def in_form(c: dict[str, Any]) -> None:
        rival_down(c)
        c["form"]["away"] |= {"sequence": "WWDWWL", "ppg": 2.17}

    def more_chances(c: dict[str, Any]) -> None:
        rival_down(c)
        c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 2.4, "xg_against": 0.9}

    for change in (in_form, more_chances, better_away):
        choice = of(change)
        assert choice.reading.of_its_own and choice.outcome == "pick", (change.__name__, choice.why_not)


def test_what_is_wrong_with_a_count_is_told_as_before() -> None:
    assert words.why_not({"why_not": "razones_ajenas", "idea": "muchas_tarjetas"})[0] == "Las razones no hablan de lo que mide ese mercado."
