"""IA-553 (fifth axis, step 2): who the player of a web fact is and which of the two teams he plays for (``fbi.ai.web_players``), by the
two squads of the match and the linker the code already has (``fbi.ai.mentions``). The names and the sentences are of production
(24 Dec 2026)."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import web_players
from fbi.ai.web_players import ABOUT_A_PLAYER, OUTCOMES, TOLD, Placed, place, squads

KOLN, MANNHEIM = (10, "FC Viktoria Köln"), (20, "Waldhof Mannheim")


def member(team: int, pid: int, squad_name: str, name: str | None = None, first: str | None = None, last: str | None = None) -> dict[str, Any]:
    return {"team_id": team, "provider_player_id": pid, "player_name": squad_name, "name": name, "firstname": first, "lastname": last}


ROWS = [
    member(10, 101, "A. Prokopenko", "Alexander Prokopenko"),
    member(10, 102, "L. Dietz", "Lars Dietz"),
    member(10, 103, "S. Schmidt", "Simon Schmidt"),
    member(10, 104, "P. Schmidt", "Patrick Schmidt"),
    member(20, 201, "Y. Hör", "Yannis Hör"),
    member(20, 202, "M. Polte", "Moritz Polte"),
    member(20, 203, "D. Michel", "Diego Michel"),
    member(20, 204, "Gumbau", None, "Gerard", "Gumbau"),
    member(20, 205, "W. Patati", "Weslley Patati"),
    member(10, 206, "K. Loan", "Kevin Loan"),
    member(20, 206, "K. Loan", "Kevin Loan"),
]
KNOWN = squads(KOLN, MANNHEIM, ROWS, competition="3. Liga")


def test_a_player_of_the_squad_of_the_team_the_fact_was_written_under_is_his() -> None:
    assert place("Yannis Hör", "Yannis Hör no está disponible para el partido.", side="away", known=KNOWN) == Placed("away", 20, 201, "own")
    assert place("Prokopenko", "Prokopenko figura como lesionado.", side="home", known=KNOWN) == Placed("home", 10, 101, "own"), "a surname"
    assert place("Gerard Gumbau", "Gerard Gumbau es baja.", side="away", known=KNOWN).player_id == 204, "the squad says «Gumbau» alone"
    assert place("gumbau", "Gumbau es baja.", side="away", known=KNOWN).how == "own"


@pytest.mark.parametrize(("player", "claim"), [
    ("Yannis Hör", "Yannis Hör no está disponible para el Waldhof Mannheim, según el informe publicado."),
    ("Moritz Polte", "La participación de Moritz Polte con el Waldhof Mannheim es dudosa."),
    ("Diego Michel", "Según R1, Diego Michel está lesionado."),
    ("Hör", "Hör fehlt laut Vorschau wegen eines grippalen Infekts."),
])
def test_a_player_of_the_other_squad_only_takes_his_fact_to_his_team(player: str, claim: str) -> None:
    placed = place(player, claim, side="home", known=KNOWN)
    assert placed.moved and (placed.side, placed.team_id) == ("away", 20) and placed.player_id in {201, 202, 203}
    assert placed.how in TOLD


def test_a_sentence_that_names_the_team_it_was_written_under_is_not_moved_and_tells_nobody() -> None:
    placed = place("Weslley Patati", "Weslley Patati (Viktoria Köln) está de nuevo disponible tras su lesión, según informó el entrenador.",
                   side="home", known=KNOWN)
    assert placed == Placed("home", 10, None, "named"), "the sentence may know better than a squad list (a loan, a signing)"
    assert not placed.moved and placed.how not in TOLD


def test_a_player_of_both_squads_stays_where_he_was_written() -> None:
    assert place("Kevin Loan", "Kevin Loan es duda.", side="home", known=KNOWN) == Placed("home", 10, 206, "both")
    assert place("Kevin Loan", "Kevin Loan es duda.", side="away", known=KNOWN) == Placed("away", 20, 206, "both")


def test_a_name_that_tells_nobody_or_more_than_one_tells_nobody() -> None:
    assert place("Schmidt", "Schmidt es baja.", side="home", known=KNOWN).player_id is None, "two Schmidts and no second signal"
    assert place("Simon Schmidt", "Simon Schmidt es baja.", side="home", known=KNOWN) == Placed("home", 10, 103, "own"), "...with it, him"
    several = place("Lars Dietz / Alexander Prokopenko", "Dietz y Prokopenko, bajas.", side="home", known=KNOWN)
    assert several == Placed("home", 10, None, "several")
    assert place("Manuel Neuer", "Neuer es baja.", side="home", known=KNOWN) == Placed("home", 10, None, "nobody")
    for nothing in (None, "", "   "):
        assert place(nothing, "El equipo llega sin bajas.", side="away", known=KNOWN) == Placed("away", 20, None, "no_name")


def test_without_the_squad_of_the_written_team_nothing_is_moved() -> None:
    only_away = squads(KOLN, MANNHEIM, [r for r in ROWS if r["team_id"] == 20])
    assert place("Yannis Hör", "Yannis Hör es baja.", side="home", known=only_away) == Placed("home", 10, None, "no_squad"), \
        "nobody knows who plays for the team it was written under: he may be theirs"
    assert place("Lars Dietz", "Lars Dietz es baja.", side="home", known=only_away) == Placed("home", 10, None, "no_squad")
    none = squads(KOLN, MANNHEIM, [])
    assert place("Yannis Hör", "Yannis Hör es baja.", side="away", known=none) == Placed("away", 20, None, "no_squad")
    assert none.members == {10: frozenset(), 20: frozenset()}


def test_a_player_neither_squad_has_is_told_by_what_the_provider_put_in_the_written_team() -> None:
    """IA-570: the stored squad of a club leaves out who has been injured for months."""
    seen = [member(10, 150, "S. Largo", "Stefan Largo"), member(20, 151, "E. Antiguo", "Evan Antiguo"),
            member(10, 201, "Y. Hör", "Yannis Hör"),  # Mannheim's squad has him: where he was before counts for nothing
            member(10, 160, "R. Doble", "Rui Doble"), member(10, 161, "R. Doble", "Rafa Doble")]
    known = squads(KOLN, MANNHEIM, ROWS, competition="3. Liga", seen=seen)
    assert known.members == KNOWN.members and known.seen == {10: frozenset({150, 160, 161}), 20: frozenset({151})}
    assert place("Stefan Largo", "Stefan Largo sigue de baja.", side="home", known=known) == Placed("home", 10, 150, "seen")
    assert place("Largo", "Largo sigue de baja.", side="home", known=known).player_id == 150, "by his surname too"
    assert place("Evan Antiguo", "Evan Antiguo es baja.", side="home", known=known) == Placed("home", 10, None, "nobody"), \
        "he was put in the other team: that never moves a fact"
    assert place("Doble", "Doble es baja.", side="home", known=known).player_id is None, "two of them, and no second signal"
    assert place("Yannis Hör", "Yannis Hör es baja.", side="home", known=known).how == "moved", "the squads are asked first, and as before"
    assert place("Lars Dietz", "Lars Dietz es baja.", side="home", known=known) == Placed("home", 10, 102, "own")
    assert KNOWN.wider is None and KNOWN.seen == {}, "without them nothing is different"
    without_squad = squads(KOLN, MANNHEIM, [], seen=seen[:1])
    assert place("Stefan Largo", "Stefan Largo es baja.", side="home", known=without_squad).how == "seen"


def test_every_outcome_keeps_its_word() -> None:
    cases = [("Yannis Hör", "x", "away"), ("Yannis Hör", "Yannis Hör es baja.", "home"), ("Weslley Patati", "Patati (Viktoria Köln) vuelve.", "home"),
             ("Kevin Loan", "x", "home"), ("Schmidt", "x", "home"), ("Lars Dietz / Alexander Prokopenko", "x", "home"), ("Nadie", "x", "home"),
             (None, "x", "home")]
    seen = set()
    for player, claim, side in cases:
        placed = place(player, claim, side=side, known=KNOWN)
        seen.add(placed.how)
        assert placed.how in OUTCOMES
        assert (placed.player_id is not None) == (placed.how in TOLD), "a player is told exactly when the outcome says who he is"
        written = 10 if side == "home" else 20
        assert (placed.team_id != written) == placed.moved == (placed.side != side), "a fact changes team only when it is moved"
        if placed.player_id is not None:
            assert placed.player_id in KNOWN.members[placed.team_id], "and the player is of the squad of the team the fact is stored under"
    assert seen == {"own", "moved", "named", "both", "nobody", "several", "no_name"}


def test_the_names_a_player_has_are_all_read_and_a_row_without_a_name_or_of_another_team_is_left_out() -> None:
    known = squads(KOLN, MANNHEIM, [member(20, 204, "Gumbau", None, "Gerard", "Gumbau"), member(20, 300, ""), member(99, 301, "Otro Equipo")])
    assert known.members == {10: frozenset(), 20: frozenset({204})}
    (gumbau,) = known.catalogue.players
    assert gumbau.names == ("Gumbau", "Gerard Gumbau") and gumbau.side == "away" and gumbau.sources == ("squad",)
    assert [t.name for t in known.catalogue.teams] == ["FC Viktoria Köln", "Waldhof Mannheim"]
    assert known.other(10) == 20 and known.other(20) == 10


def test_the_collector_asks_the_squads_only_about_a_player() -> None:
    assert frozenset({"injury", "suspension", "doubtful", "lineup"}) == ABOUT_A_PLAYER
    assert "coach" not in ABOUT_A_PLAYER and "news" not in ABOUT_A_PLAYER
    assert web_players.SQUADS_SQL.lstrip().upper().startswith("SELECT"), "it reads"
    assert web_players.SEEN_SQL.lstrip().upper().startswith("WITH") and "SELECT" in web_players.SEEN_SQL
