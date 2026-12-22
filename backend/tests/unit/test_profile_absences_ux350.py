"""UX-350: the provider's report of absences is of the match; a club's profile says only its own (``fbi.api.services.profiles``)."""

from __future__ import annotations

from typing import Any

from fbi.api.services.profiles import own_absences

SQUAD = [(1, "Uno"), (2, "Dos")]


def listed(pid: int, team: int | None) -> dict[str, Any]:
    return {"provider_player_id": pid, "provider_team_id": team, "player_name": f"Jugador {pid}"}


def pids(*rows: dict[str, Any]) -> list[int]:
    return [int(r["provider_player_id"]) for r in own_absences(rows, 50, SQUAD)]


def test_the_rivals_players_are_not_the_clubs() -> None:
    assert pids(listed(1, 50), listed(9, 51)) == [1]


def test_a_man_the_provider_gives_to_the_club_counts_even_out_of_the_stored_squad() -> None:
    assert pids(listed(7, 50)) == [7]


def test_without_a_team_the_squad_says_whose_he_is() -> None:
    assert pids(listed(2, None), listed(9, None)) == [2]
