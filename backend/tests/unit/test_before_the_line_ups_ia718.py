"""IA-718: what the chronicle had said of who plays is judged on what it said BEFORE the official line-ups were in, and what moved between two accounts is told in sentences.

On 1 January 2027 the accounts of 57 matches said «of the 105 men it had out or back, 105»: they counted the absences of the page at its last look, and by then the page reads them off the
official line-ups. Before them nine of the 117 it had out as certain were in the squad, and five of the nine began the match."""

from __future__ import annotations

from collections import Counter
from typing import Any

import pytest
from pydantic import BaseModel

from fbi.api.contracts.intelligence import match_account as c20
from fbi.api.services import match_account as service
from fbi.api.services.aftermath import account, changed, happened, played, say

from .account_matches import AWAY, HOME, NAMES, TEAMS, content, said, the_account
from .test_match_account_contract_ia672 import corrected, firm, provisional, served

LISTED = {"home": {"players": [{"player_id": 90, "name": "Lucas Prado", "type": "Missing Fixture"}, {"player_id": 77, "name": None, "type": "Missing Fixture"},
                               {"player_id": 8, "name": "Bruno Oca", "type": "Questionable"}]},
          "away": {"players": [{"player_id": 48, "name": "Gael Roca", "type": "Missing Fixture"}]}}
"""The list of a packet. One of it has no name: the facts of the story leave him out, and number the others without him."""


def section(*refs: str) -> list[dict[str, Any]]:
    return [{"key": "home", "sentences": [{"text": "…", "refs": list(refs)}]}, {"key": "risks", "sentences": []}]


def news(number: int, man: int | None, assertion: str, side: str | None = "away", *, firm: bool = True) -> dict[str, Any]:
    return {"id": number, "player": man, "name": NAMES.get(man or 0), "assertion": assertion, "side": side, "status": "OUTDATED", "firm": firm}


# ── who the chronicle had out ────────────────────────────────────────────────────

def test_who_it_had_out_is_read_off_its_references() -> None:
    told = played.said_of_men(section("P:absences.home.1", "P:absences.home.2", "P:form.home", "P:absences.away.7", "E:5"), LISTED, [news(5, 33, "out")])
    assert [(t["side"], t["id"], t["level"], t["firm"], t["by"]) for t in told] == [
        ("away", 33, "out", True, ["noticias"]), ("home", 8, "doubt", True, ["informe"]), ("home", 90, "out", True, ["informe"])], "a reference to nobody is nobody"
    assert played.news_cited(section("E:5", "P:absences.home.1", "E:12")) == {5, 12}


def test_what_it_left_in_the_mouth_of_an_outlet_is_not_its_word() -> None:
    (told,) = played.said_of_men(section("E:5"), None, [news(5, 33, "out", firm=False)])
    assert (told["level"], told["firm"]) == ("out", False)


def test_two_things_of_one_man_are_a_doubt_and_one_twice_is_one() -> None:
    both = played.said_of_men(section("P:absences.away.1", "E:5", "E:6"), LISTED, [news(5, 48, "out"), news(6, 48, "doubtful", firm=False)])
    assert [(t["id"], t["level"], t["by"]) for t in both] == [(48, "doubt", ["informe", "noticias"])]
    once = played.said_of_men(section("P:absences.away.1", "E:5"), LISTED, [news(5, 48, "out", firm=False)])
    assert [(t["id"], t["level"], t["firm"]) for t in once] == [(48, "out", True)], "the list has him out, and that is enough for it to be its word"


def test_a_guess_at_the_eleven_and_a_man_nobody_places_are_not_counted() -> None:
    assert played.said_of_men(section("E:5", "E:6", "E:7"), LISTED, [news(5, 33, "starts"), news(6, None, "out"), news(7, 33, "out", side=None)]) == []


def test_a_man_the_list_has_under_another_number_was_there() -> None:
    """The provider files some men twice: «Gael Roca» was told out by one of his numbers and is on the bench with the other."""
    after = played.After({"home": HOME, "away": played.Squad(AWAY.eleven, AWAY.bench | {480}, AWAY.on)}, {**NAMES, 480: "G. Roca"})
    (told,) = played.told([said(48, "away", "out")], after)
    assert (told["fate"], told["held"]) == ("suplente", False)


def test_a_man_expected_twice_is_expected_once() -> None:
    """Macarthur, 1 January 2027: the eleven of the day before had «J. Reec» and «Jing Reec», the two numbers of one man. He was on the bench, came on, and was told as missing."""
    kept = content()
    kept["line_ups"]["home"]["expected"]["eleven"] = [*([m, 9000] for m in (1, 2, 3, 4, 5, 6, 8, 9, 10)), [14, 7400], [140, 7300]]
    home = the_account(kept, after=played.After({"home": HOME, "away": AWAY}, {**NAMES, 140: "N. Faro"}))["played"]["home"]
    assert (home["eleven"]["right"], [(m["id"], m["fate"]) for m in home["eleven"]["missed"]], home["unannounced"]) == (9, [(14, "entro")], [])


def test_without_a_list_nobody_was_right_or_wrong() -> None:
    (told,) = played.told([said(48, "away", "out")], played.After({}, NAMES))
    assert (told["fate"], told["held"], say.who_played([told])) == ("no_se_sabe", None, None)


# ── in words ─────────────────────────────────────────────────────────────────────

def words(*rows: dict[str, Any]) -> tuple[str, str]:
    told = say.who_played(played.told(rows, played.After({"home": HOME, "away": AWAY}, NAMES)))
    assert told is not None
    return told


@pytest.mark.parametrize(("rows", "es", "en"), [
    ((said(90, "home", "out"),), "Antes de la alineación oficial dio por fuera a Lucas Prado, y no estuvo en la lista.",
     "Before the official line-ups it had Lucas Prado out, and he was not in the squad."),
    ((said(33, "away", "out"),), "Antes de la alineación oficial dio por fuera a Beto Lira, y fue titular.", "Before the official line-ups it had Beto Lira out, and he started."),
    ((said(90, "home", "out"), said(48, "away", "out")), "Antes de la alineación oficial dio por fuera a dos jugadores, y ninguno estuvo en la lista.",
     "Before the official line-ups it had two players out, and none of them was in the squad."),
    ((said(33, "away", "out"), said(36, "away", "out"), said(14, "home", "out")),
     "Antes de la alineación oficial dio por fuera a tres jugadores, y todos estaban en la lista. Beto Lira y Dani Cruz fueron titulares; Nico Faro entró en el partido.",
     "Before the official line-ups it had three players out, and all of them were in the squad. Beto Lira and Dani Cruz started; Nico Faro came on."),
    ((said(90, "home", "out"), said(31, "away", "out")), "Antes de la alineación oficial dio por fuera a dos jugadores, y uno no estuvo en la lista. Mario Soto se quedó en el banco.",
     "Before the official line-ups it had two players out, and one of them was not in the squad. Mario Soto stayed on the bench."),
    ((said(90, "home", "out", by=("noticias",), firm=False),), "Antes de la alineación oficial contó, citando al medio que lo decía, que Lucas Prado no estaría, y no estuvo en la lista.",
     "Before the official line-ups it told, naming the outlet that said so, that Lucas Prado would be missing, and he was not in the squad."),
    ((said(90, "home", "back"), said(33, "away", "back")), "Dijo que Beto Lira podía jugar, y estuvo en la lista. Dijo que Lucas Prado podía jugar, y no estuvo en la lista.",
     "It said Beto Lira could play, and he was in the squad. It said Lucas Prado could play, and he was not in the squad.")])
def test_it_is_told_in_whole_sentences(rows: tuple[dict[str, Any], ...], es: str, en: str) -> None:
    told = words(*sorted(rows, key=lambda r: (r["side"], r["id"])))
    assert told == (es, en) and not say.causal(" ".join(told))


def test_a_doubt_is_neither_right_nor_wrong() -> None:
    assert say.who_played(played.told([said(31, "away", "doubt")], played.After({"home": HOME, "away": AWAY}, NAMES))) is None


def test_the_account_tells_who_it_got_wrong() -> None:
    chronicle = firm().chronicle
    assert isinstance(chronicle, c20.ChronicleAccount) and (chronicle.men.so, chronicle.men.of) == (2, 3)
    assert chronicle.men_text is not None and chronicle.men_text.es == (
        "Antes de la alineación oficial dio por fuera a tres jugadores, y dos no estuvieron en la lista. Beto Lira fue titular. También contó, citando al medio que lo decía, que Nico Faro "
        "no estaría, y entró en el partido.")
    assert chronicle.men_wrong is not None
    assert [(m.player.name, m.said, m.firm, m.fate) for m in chronicle.men_wrong.items] == [("Beto Lira", "baja", True, "titular"), ("Nico Faro", "baja", False, "entro")]


def test_an_account_of_before_says_nothing_of_what_could_not_be_wrong() -> None:
    old = the_account()
    del old["chronicle"]["told"]
    old["chronicle"]["men"] = [105, 105]
    told = served(old, "firme", sealed=content()).chronicle
    assert isinstance(told, c20.ChronicleAccount) and (told.men.so, told.men.of) == (0, 0) and "men_text" not in told.model_dump() and "men_wrong" not in told.model_dump()


def test_the_eleven_of_the_day_before_says_what_came_to_be_known_of_a_man() -> None:
    kept = content(absences=[{**content()["absences"][0], "id": 13, "name": NAMES[13], "level": "out", "from": ["noticias"]}])
    eleven = served(the_account(kept), "firme", sealed=kept).played.home.eleven
    assert isinstance(eleven, c20.Eleven) and eleven.as_of is not None
    assert [(m.player.name, m.pct, m.said, m.fate) for m in eleven.missed.items] == [("Omar Luz", 84, "baja", "no_convocado")]
    plain = firm().played.home.eleven
    assert isinstance(plain, c20.Eleven) and "said" not in plain.missed.items[0].model_dump()


def test_a_man_is_written_in_one_way() -> None:
    """«D. Lopy» in the line-up and «Dion Lopy» in the list of changes are one man, and on one sheet he has one name: the one with his first name whole."""
    kept = the_account(after=played.After({"home": HOME, "away": AWAY}, {**NAMES, 14: "N. Faro", 33: "B. Lira"}))
    ways = {name for man in happened._people(kept) for name in [man["name"]] if man["id"] in (14, 33)}
    assert ways == {"N. Faro", "Nico Faro", "B. Lira", "Beto Lira"}
    told = served(kept, "firme", sealed=content())
    assert {p.name for p in _men(told) if p.id == 5014} == {"Nico Faro"} and {p.name for p in _men(told) if p.id == 5033} == {"Beto Lira"}
    assert isinstance(told.chronicle, c20.ChronicleAccount) and told.chronicle.men_text is not None and "Nico Faro no estaría" in told.chronicle.men_text.es
    assert happened.one_name({"a": [{"id": 1, "name": None}, {"id": 1, "name": "Abel Mora"}], "picks": [{"id": 1, "idea": "x"}]}) == {
        "a": [{"id": 1, "name": "Abel Mora"}, {"id": 1, "name": "Abel Mora"}], "picks": [{"id": 1, "idea": "x"}]}
    assert happened._fuller(Counter({"Nasser Al-Haleel": 1, "Nasser Al Haleel": 2, "N. Al-Haleel": 9})) == "Nasser Al Haleel"


def _men(x: Any) -> list[c20.Person]:
    if isinstance(x, c20.Person):
        return [x]
    if isinstance(x, BaseModel):
        return [p for name in type(x).model_fields for p in _men(getattr(x, name))]
    return [p for v in x for p in _men(v)] if isinstance(x, list | tuple) else []


# ── what is not as it was ────────────────────────────────────────────────────────

def told(now: dict[str, Any], rows: list[dict[str, Any]], picks: dict[int, dict[str, str]] | None = None) -> list[str]:
    return [es for es, _ in changed.told(rows, now, TEAMS, picks or {})]


def moved(what: str, was: Any, now: Any) -> dict[str, Any]:
    return {"what": what, "was": was, "now": now}


def test_what_moved_is_told_with_its_two_sides() -> None:
    now = the_account()
    assert told(now, [moved("stats.shots.home", 6.0, 7.0), moved("stats.xg.away", 1.95, 2.1), moved("stats.possession.home", 40.0, 38.0), moved("stats.possession.away", 60.0, 62.0)]) == [
        "Tiros: 7-18; en la cuenta anterior, 6-18.", "Goles que daban las ocasiones: 0,90-2,10; en la cuenta anterior, 0,90-1,95.",
        "Posesión: 38 %-62 %; en la cuenta anterior, 40 %-60 %."]


def test_every_kind_of_fact_has_its_sentence() -> None:
    now = the_account()
    rows = [moved("result.away", 2, 1), moved("result.half_time.home", None, 1), moved("result.half_time.away", None, 0), moved("result.decided_by", "extra_time", "regulation"),
            moved("events.sub", 9, 10), moved("events.var_goal_cancelled", None, 1), moved("expected.cards", None, False), moved("lines.told", 20, now["lines"]["told"]),
            moved("lines.happened", 11, now["lines"]["happened"]), moved("picks.901", None, "loss"), moved("surprise.unexpected", False, True)]
    assert told(now, rows, {901: {"es": "gana Puerto Azul", "en": "Puerto Azul to win"}}) == [
        "Marcador de los 90 minutos: 2-1; en la cuenta anterior, 2-2.", "Al descanso: 1-0; en la cuenta anterior, sin dato.",
        "Dónde se decidió: en los 90 minutos; en la cuenta anterior, en el tiempo extra.", "Cambios de jugadores: 10; en la cuenta anterior, 9.",
        "Goles anulados por el VAR: 1; en la cuenta anterior, 0.", "Menos de 4,5 tarjetas: no se dio; en la cuenta anterior, no se sabe.",
        f"De lo que la página veía más probable se dieron: {now['lines']['happened']} de {now['lines']['told']}; en la cuenta anterior, 11 de 20.",
        "Pick, gana Puerto Azul: perdido; en la cuenta anterior, sin dato.", "Ahora cuenta como inesperado."]
    assert told(now, [moved("surprise.unexpected", True, False)]) == ["Ya no cuenta como inesperado."] and told(now, [moved("surprise.unexpected", True, None)]) == []


def test_every_fact_that_can_move_is_told() -> None:
    """Whatever ``account.changes`` writes down has a sentence: a path nobody words is a change the owner is not told of."""
    now = the_account()
    for path, value in account._flat(now).items():
        other = {True: False, False: True}.get(value) if isinstance(value, bool) else None
        if path == "surprise.unexpected":
            other = not value
        assert len(told(now, [moved(path, other, value)])) == 1, path


def test_the_account_has_them_ready_to_be_drawn() -> None:
    sheet = corrected()
    assert sheet.changed is not None and [c.es for c in sheet.changed.items] == ["Tiros: 8-18; en la cuenta anterior, 7-18."]
    assert [c.en for c in sheet.changed.items] == ["Shots: 8-18; in the account before, 7-18."]
    assert "changed" not in firm().model_dump() and "changed" not in provisional().model_dump(), "the field is not there when nothing moved"


def test_no_word_of_them_says_why() -> None:
    for es, en in (*changed.STATS.values(), *changed.EVENTS.values(), *changed.DECIDED.values(), *changed.ENDED.values(), changed.BEFORE, changed.UNKNOWN):
        assert not say.causal(es) and not say.causal(en)
    assert set(service.SAID.values()) == {"baja", "duda", "vuelve"} and set(changed.EVENTS) == happened.TOLD and set(changed.STATS) == set(happened.STATS) - account.PASSES


def test_a_surname_is_not_written_small() -> None:
    assert [happened.named(n) for n in ("Ali hayder", "hamza bouhadi", "Delano McCoy-Splatt\t", "Virgil van Dijk", "Yan", "iago", None)] == [
        "Ali Hayder", "Hamza Bouhadi", "Delano McCoy-Splatt", "Virgil van Dijk", "Yan", "Iago", None]
