"""IA-719, read in the accounts of 31 December 2026 and 1 January 2027 before the owner did. Of 58, three denied their own list of absences: a man of the ones who weigh most was in doubt and
on no list, and the answer said «Ninguna de peso». Four said that nobody was missing where nobody could tell. Eight gave one thing in two numbers, a 0.95 of chances was «pocas» beside a
0.90 that was not, and two men's names came broken."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.api.services.aftermath import ideas, played, say, surprise
from fbi.api.services.center import leader_name
from fbi.api.services.reading import spelled
from fbi.picks.ideas import store
from fbi.picks.ideas.grade import Played

from .account_matches import AWAY, HOME, NAMES, STATS, TEAMS, absence, content, the_account
from .idea_matches import better_away, sheet_of, usual_board
from .test_pick_ideas_ia635 import chosen

AFTER = played.After({"home": HOME, "away": AWAY}, NAMES)


def asked(listed: list[dict[str, Any]], *, after: played.After = AFTER, expected: bool = True) -> tuple[str, dict[str, Any], str]:
    """What is answered of Puerto Azul, that the page saw winning, with its facts and its words. The eleven it expected is the official one, so that nobody is missing unannounced."""
    sides = content()["line_ups"]
    sides["away"]["expected"] = {**sides["away"]["expected"], "eleven": [[m, 9000] for m in sorted(AWAY.eleven)]} if expected else None
    q = the_account(content(absences=listed, line_ups=sides), after=after)["surprise"]["questions"][1]
    return q["answer"], q["facts"], say.answered(q, TEAMS)[0]


# ── who weighed and was not there ───────────────────────────────────────────────

def test_a_man_in_doubt_who_was_on_no_list_was_missing() -> None:
    """Port Vale - Fleetwood Town: J. Lawrence-Gabriel, in doubt and of the ones who weigh most, was on no list, and the account said that nobody of weight was missing."""
    answer, facts, es = asked([absence(48, "away", level="doubt", firm=False, key=True)])
    assert (answer, es) == ("si", "Sí: Puerto Azul no tuvo a Gael Roca, de los que más pesan en el equipo. Estaba en duda.")
    assert facts["key"] == [{"id": 48, "name": "Gael Roca", "doubt": True}] and facts["out"] == 0, "he was not one of the known absences"
    assert asked([absence(31, "away", level="doubt", firm=False, key=True)])[0] == "no", "one in doubt who was on the bench was there"


def test_a_man_given_out_whom_the_list_has_was_there() -> None:
    """The line-ups that come after the last look: «no tuvo a R. Hedges», who began the match."""
    answer, facts, es = asked([absence(36, "away", key=True), absence(48, "away")])
    assert answer == "no" and facts["out"] == 1 and es == "Ninguna de peso en Puerto Azul. Bajas conocidas: una suya y ninguna de Costa Verde."
    other = played.After({"home": HOME, "away": AWAY}, {**NAMES, 636: "D. Cruz"})
    assert played.absences({"absences": [absence(636, "away") | {"name": "D. Cruz"}]}, other)[0]["fate"] == played.STARTED, "nor was one whom the list has by another number"


def test_who_the_rival_was_without_goes_beside_it() -> None:
    """Al-Nassr - Al-Hilal: «Ninguna de peso. Dos bajas conocidas en Al-Hilal Saudi FC y ocho en Al-Nassr», four of them among the heaviest of Al-Nassr."""
    answer, _, es = asked([absence(48, "away"), absence(90, "home", key=True)])
    assert answer == "no", "the question is about the side that was expected to win"
    assert es == "Ninguna de peso en Puerto Azul. Bajas conocidas: una suya y una de Costa Verde. A Costa Verde le faltó uno de los que más pesan: Lucas Prado."


def test_where_there_is_nothing_to_set_the_line_up_against_nobody_knows() -> None:
    """Flint Town United - Llandudno: both line-ups came, nobody lists who is out in Wales and PrediGol had worked no eleven out."""
    answer, facts, es = asked([], expected=False)
    assert answer == "no_se_sabe" and facts["line_up_known"] and not facts["compared"]
    assert es == "No se sabe: de ninguno de los dos se conocía una baja, y no hay un once calculado antes del partido con el que comparar la alineación oficial."
    assert asked([])[::2] == ("no", "Ninguna de peso en Puerto Azul. No se conocía ninguna baja, ni suya ni de Costa Verde."), "with an eleven to compare it with, it is known"
    assert asked([absence(90, "home")], expected=False)[0] == "no", "nor where somebody lists who is out"


def test_a_man_who_weighs_in_doubt_and_no_line_up_is_what_nobody_knows() -> None:
    answer, _, es = asked([absence(48, "away", level="doubt", firm=False, key=True), absence(40, "away")], after=played.After())
    assert (answer, es) == ("no_se_sabe", "No se sabe: Gael Roca, de los que más pesan en el equipo, estaba en duda y la alineación oficial no llegó.")
    assert asked([absence(48, "away")], after=played.After())[2].endswith("No se sabe si faltó un titular sin aviso.")


MEN = [{"id": i, "name": n, "doubt": d} for i, (n, d) in enumerate((("N. Pijnaker", False), ("R. Wynne", True), ("M. Harris", True)), 1)]


@pytest.mark.parametrize(("answer", "facts", "es"), [
    ("si", {"key": MEN[:2]}, "Sí: Costa Verde no tuvo a N. Pijnaker ni a R. Wynne, de los que más pesan en el equipo. R. Wynne estaba en duda."),
    ("si", {"key": MEN}, "Sí: Costa Verde no tuvo a N. Pijnaker, a R. Wynne ni a M. Harris, de los que más pesan en el equipo. R. Wynne y M. Harris estaban en duda."),
    ("si", {"key": MEN[1:], "rival_key": MEN[:1]}, "Sí: Costa Verde no tuvo a R. Wynne ni a M. Harris, de los que más pesan en el equipo. Estaban en duda. A Puerto Azul le faltó uno de los que más "
                                                   "pesan: N. Pijnaker."),
    ("no", {"rival_out": 8, "out": 2, "rival_key": MEN}, "Ninguna de peso en Costa Verde. Bajas conocidas: dos suyas y ocho de Puerto Azul. A Puerto Azul le faltaron tres de los que más pesan: "
                                                         "N. Pijnaker, R. Wynne y M. Harris."),
    ("no", {"doubts_out": 4, "rival_doubts_out": 6}, "Ninguna de peso en Costa Verde. No se conocía ninguna baja segura, ni suya ni de Puerto Azul. No estuvieron en la lista cuatro suyos y seis de "
                                                     "Puerto Azul que estaban en duda."),
    ("no", {"out": 3, "rival_out": 1, "rival_doubts_out": 1}, "Ninguna de peso en Costa Verde. Bajas seguras: tres suyas y una de Puerto Azul. No estuvo en la lista uno de Puerto Azul que estaba "
                                                              "en duda."),
    ("no", {"rival_out": 3, "compared": False}, "Ninguna de peso en Costa Verde. Bajas conocidas: ninguna suya y tres de Puerto Azul. No se sabe si faltó un titular sin aviso."),
    ("no_se_sabe", {"unsure": MEN[1:], "line_up_known": False}, "No se sabe: R. Wynne y M. Harris, de los que más pesan en el equipo, estaban en duda y la alineación oficial no llegó.")])
def test_it_is_told_in_whole_sentences(answer: str, facts: dict[str, Any], es: str) -> None:
    whole = {"side": "home", "out": 0, "key": [], "unannounced": [], "unsure": [], "line_up_known": True, "compared": True, "rival_out": 0, "rival_key": [], "doubts_out": 0, "rival_doubts_out": 0}
    told = say.answered({"key": "bajas", "answer": answer, "facts": whole | facts}, TEAMS)
    assert told[0] == es and not say.causal(told[0]) and not say.causal(told[1]) and told[1].endswith(".") and "  " not in told[1]


# ── few chances ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("goals", "xg", "on_target", "answer"), [(1, 0.95, 3, "no"), (1, 0.90, 5, "no"), (1, 0.94, 2, "no"), (2, 1.57, 2, "si"), (1, 0.70, 3, "si"), (2, 1.24, 5, "si")])
def test_one_goal_from_chances_for_one_is_not_making_the_most_of_few(goals: int, xg: float, on_target: int, answer: str) -> None:
    given = the_account(events=[], score=(goals, 0), half=(0, 0), stats={"home": {**STATS["home"], "shots_on_target": on_target, "expected_goals": xg}, "away": STATS["away"]})
    assert given["surprise"]["questions"][4]["answer"] == answer and surprise.VERSION == "unexpected-v4"


# ── one thing, one number ────────────────────────────────────────────────────────

def told_of(code: str, idea: str, axis: str, points: str, total: float, at: datetime | None) -> dict[str, Any]:
    fact = {"code": code, "axis": axis, "points": points, "layer": "estadistica", "weight": 1, "ref": "P:dossier.teams", "side": None, "confirmed": False, "who": [],
            "params": {"home_team": "Costa Verde", "away_team": "Puerto Azul", "total": total}}
    return {"id": 1, "version": "x", "known_at": at, "ideas": [{"idea": idea, "outcome": "sin_pick", "why_not": None, "for": [fact], "against": []}]}


def test_what_two_catalogues_tell_is_told_with_one_number() -> None:
    """Walsall - Cheltenham: «hay ocasiones para 3,16 goles» among the goals and «para 3,01» among the shots, each of the day its catalogue was last kept."""
    noon, night = datetime(2027, 1, 1, 12, tzinfo=UTC), datetime(2026, 12, 31, 22, tzinfo=UTC)
    goals, shots = told_of("chances_total", "abierto", "goals", "open", 3.16, noon), told_of("chances_volume", "muchos_tiros", "shots", "more", 3.01, night)
    match = Played(2, 1, {"home": {"xg": 1.2}, "away": {"xg": 1.0}})
    said = {f["es"] for i in ideas.ideas([goals, shots], match) for f in i["for"]}
    assert said == {"en los partidos de los dos hay ocasiones para 3,16 goles en promedio"}, "the one of the newest look"
    assert shots["ideas"][0]["for"][0]["params"]["total"] == 3.01, "what was kept is not touched"
    undated = [told_of("chances_total", "abierto", "goals", "open", 3.16, None), told_of("chances_volume", "muchos_tiros", "shots", "more", 3.01, None)]
    assert len({f["es"] for i in ideas.ideas(undated, match) for f in i["for"]}) == 2, "with no day of either nobody can tell which is newer"


def test_a_reading_is_kept_again_when_a_number_it_tells_moves() -> None:
    """By its codes alone it stayed as it was first kept while the averages behind it moved, and the page told the old ones."""
    def digest(**moved: float) -> str:
        choices = [replace(c, reading=replace(c.reading, speaks_for=tuple(replace(s, params={**s.params, **{k: v for k, v in moved.items() if k in s.params}}) for s in c.reading.speaks_for)))
                   for c in chosen(sheet_of(better_away), usual_board()).values()]
        return store.digest_of(choices)

    assert digest() == digest() != digest(made=2.22)


# ── names ───────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("given", "written"), [
    ("Delano McCoy-Splatt\\t", "Delano McCoy-Splatt"), ("Laia\\tBalleste", "Laia Balleste"), ("Hisa  Ramadani\\t", "Hisa Ramadani"), ("A.Malanda", "A. Malanda"), ("A.J.Smith", "A.J. Smith"),
    ("J.P. Guzmán", "J.P. Guzmán"), ("J.-K. Duplus", "J.-K. Duplus"), ("Brandon·Singh Khela", "Brandon Singh Khela"), ("A. N&apos;Diaye", "A. N'Diaye"), ("Marcel·lí Coll", "Marcel·lí Coll")])
def test_a_name_is_written_as_it_is_written(given: str, written: str) -> None:
    assert spelled(given) == written == leader_name(None, given), "and the leaders of a competition go by the same one"
