"""IA-646: a sentence that names a team only as the one the match is against is not about a player of that team. On 30 Dec 2026 the page told of Ipswich four absences of
Chelsea: «Reece James no jugará contra el Ipswich» had been written under Ipswich, and a sentence that names the team it was written under was taken to know better
than the squads. The sentences are of production."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.ai import evidence
from fbi.ai.news_certainty import OF_THE_RIVAL
from fbi.ai.web_players import TOLD, Placed, only_as_the_rival, place, squads

IPSWICH, CHELSEA = (10, "Ipswich"), (7, "Chelsea")


def member(team: int, pid: int, called: str, first: str, last: str) -> dict[str, Any]:
    return {"team_id": team, "provider_player_id": pid, "player_name": called, "name": called, "firstname": first, "lastname": last}


ROWS = [member(10, 19577, "D. Furlong", "Darnell", "Furlong"), member(10, 6002, "E. Palacios", "Exequiel", "Palacios"), member(10, 900, "C. Wood", "Connor", "Wood"),
        member(7, 19545, "R. James", "Reece", "James"), member(7, 341642, "J. Hato", "Jorrel", "Hato"), member(7, 203762, "E. Emegha", "Emmanuel", "Emegha"),
        member(7, 900, "C. Wood", "Connor", "Wood")]
KNOWN = squads(IPSWICH, CHELSEA, ROWS, competition="Premier League")


@pytest.mark.parametrize(("player", "claim", "who"), [
    ("Reece James", "The Standard dice que el capitán Reece James no jugará contra el Ipswich mientras se recupera de su lesión de rodilla.", 19545),
    ("Reece James", "Xabi Alonso confirma que Reece James no estará disponible para el partido contra el Ipswich, aunque probablemente regresará en el nuevo año.", 19545),
    ("Jorrel Hato", "Sports Mole dice que Jorrel Hato (espalda) está descartado para el partido contra el Ipswich.", 341642),
    ("Emmanuel Emegha", "Emmanuel Emegha (isquiotibiales) está descartado para el partido en Ipswich.", 203762),
    ("Emmanuel Emegha", "Emegha will miss the trip to Ipswich.", 203762),
    ("Reece James", "Reece James no viajará para medirse a los locales: se pierde la visita a Ipswich.", 19545)])
def test_who_will_not_play_against_a_team_does_not_play_for_it(player: str, claim: str, who: int) -> None:
    placed = place(player, claim, side="home", known=KNOWN)
    assert placed == Placed("away", 7, who, "moved") and placed.moved and placed.how in TOLD


def test_somebody_no_squad_has_goes_to_the_other_team_and_nobody_is_told() -> None:
    """«Callum Morton está suspendido y no podrá jugar contra Salisbury», of two clubs with no squad."""
    alone = squads((1, "Salisbury"), (2, "Torquay"), [])
    placed = place("Callum Morton", "Según Devon Live, Callum Morton está suspendido por un partido más y no podrá jugar contra Salisbury.", side="home", known=alone)
    assert placed == Placed("away", 2, None, "rival") and placed.moved and placed.how not in TOLD
    assert place("Un Desconocido", "Un Desconocido es baja contra el Ipswich.", side="home", known=KNOWN) == Placed("away", 7, None, "rival")


@pytest.mark.parametrize(("player", "claim", "side", "expected"), [
    # the team it was written under is told as his: the sentence may know better than a squad list
    ("Reece James", "Reece James (Ipswich) está de nuevo disponible, según informó el entrenador.", "home", Placed("home", 10, None, "named")),
    ("Reece James", "El Ipswich no contará con Reece James contra el Chelsea.", "home", Placed("home", 10, None, "named")),
    ("Reece James", "Reece James es baja en el Ipswich.", "home", Placed("home", 10, None, "named")),
    # his own team's squad has him: the sentence speaks of something else
    ("Darnell Furlong", "Darnell Furlong, que marcó contra el Ipswich en agosto, es baja.", "home", Placed("home", 10, 19577, "own")),
    # and what was right stays as it was
    ("Darnell Furlong", "Darnell Furlong (rodilla) es duda para el partido contra el Chelsea.", "home", Placed("home", 10, 19577, "own")),
    ("Reece James", "Reece James (rodilla) está descartado para el partido en Ipswich.", "away", Placed("away", 7, 19545, "own")),
    ("Reece James", "Reece James está lesionado.", "home", Placed("away", 7, 19545, "moved"))])
def test_a_sentence_that_ties_him_to_the_team_is_read_as_before(player: str, claim: str, side: str, expected: Placed) -> None:
    assert place(player, claim, side=side, known=KNOWN) == expected


def test_a_player_of_the_two_squads_is_of_the_one_the_sentence_does_not_face() -> None:
    assert place("Connor Wood", "Connor Wood es duda.", side="home", known=KNOWN) == Placed("home", 10, 900, "both")
    assert place("Connor Wood", "Connor Wood no jugará contra el Ipswich.", side="home", known=KNOWN) == Placed("away", 7, 900, "moved")


def test_a_name_of_several_words_is_one_mention_and_one_of_two_is_enough_to_name_the_team() -> None:
    cologne = squads((1, "FC Viktoria Köln"), (2, "Waldhof Mannheim"), []).catalogue
    assert only_as_the_rival("Hör fehlt gegen den FC Viktoria Köln.", 1, cologne) and only_as_the_rival("Hör, baja ante el Viktoria Köln.", 1, cologne)
    assert not only_as_the_rival("El Viktoria Köln llega sin bajas al duelo contra el Mannheim.", 1, cologne)
    assert not only_as_the_rival("Hör es baja.", 1, cologne), "a sentence that does not name it says nothing of it"
    both = "Hör (Viktoria Köln) se perderá el partido contra el Viktoria Köln II."
    assert not only_as_the_rival(both, 1, cologne)


def row(rid: int, team: int, *, rival: bool = False, player: str = "reece james", domain: str = "standard.co.uk", **more: Any) -> evidence.Row:
    at = datetime(2026, 12, 29, 17, 12, tzinfo=UTC)
    base: dict[str, Any] = {"id": rid, "fixture_id": 7902, "team_id": team, "player_id": None, "player_name": player, "kind": "injury", "origin": "web", "tier": "media",
                            "domain": domain, "assertion": "out", "published_at": at, "retrieved_at": at, "story_key": f"web:7902:{team}:{player}:injury:out", "status": "CONFIRMED",
                            "attributes": {"player_name": player}, "rival": rival}
    return evidence.Row(**(base | more))


def test_a_stored_fact_of_the_wrong_team_is_set_aside_and_takes_part_in_nothing() -> None:
    at = datetime(2026, 12, 30, 16, tzinfo=UTC)
    wrong = [row(1, 10, rival=True), row(2, 10, rival=True, domain="sportsmole.co.uk"), row(3, 10, rival=True, domain="chelseafc.com")]
    right = [row(4, 7), row(5, 7, domain="bbc.com")]
    decided = evidence.classify([*wrong, *right], kickoff=datetime(2026, 12, 30, 20, 15, tzinfo=UTC), at=at, lineup_starters={}, absences_checked_at=None)
    assert {decided[i] for i in (1, 2, 3)} == {("OUTDATED", OF_THE_RIVAL)}
    assert decided[4] == decided[5] == evidence.classify(right, kickoff=datetime(2026, 12, 30, 20, 15, tzinfo=UTC), at=at, lineup_starters={}, absences_checked_at=None)[4]
