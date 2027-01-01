"""The account of a match does not deny itself (IA-716). Read whole, the first 45 accounts of 1 January 2027 said of a 1-0 won at 90+2 that the winner «nunca estuvo por delante»; of an idea
with its pick on the same sheet, that it gave none; that a price nobody had been given was a pick; that there had been no goals in a cup tie won 2-0 in extra time; and of a 0-3 that «sí,
dos datos apuntaban a que no marcaran los dos», with the two that pointed the other way behind it."""

from __future__ import annotations

import json
from typing import Any

import pytest

from fbi.api.contracts.intelligence import match_account as c20
from fbi.api.services import match_account as service
from fbi.api.services.aftermath import account, ideas, learning, say, surprise
from fbi.knowledge import events as ev

from .account_matches import (
    KICKOFF,
    NAMES,
    OUTCOME,
    TEAMS,
    content,
    event,
    reading,
    the_account,
    what,
)
from .test_match_account_contract_ia672 import served


def signal(points: str, *, weight: int = 1, went: bool = True, es: str = "un dato") -> dict[str, Any]:
    return {"family": "goles" if points in ("open", "closed") else "resultado", "points": points, "went": went, "weight": weight, "es": es, "en": "a fact", "code": "x", "side": None}


def came(market: str, selection: str) -> dict[str, Any]:
    return {"market": market, "selection": selection, "p": 0.4}


# ── where a fact pointed ───────────────────────────────────────────────────────

@pytest.mark.parametrize(("market", "selection", "there", "elsewhere", "answer"), [
    ("BTTS", "No", 1, 2, "no"), ("BTTS", "Yes", 2, 1, "si"), ("OU", "Over", 2, 1, "si"), ("OU", "Under", 1, 2, "no")])
def test_a_fact_pointed_to_what_came_and_not_to_how_many_goals_there_were(market: str, selection: str, there: int, elsewhere: int, answer: str) -> None:
    """Of a 0-3 the facts for many goals were right, and none of them said that one of the two would not score."""
    goals = [signal("open", went=True, es="marcaron los dos en 7 de 10"), signal("open", went=True, es="hay ocasiones para 3,02 goles"), signal("closed", went=False, es="es el que menos marca")]
    q = surprise.signs(came(market, selection), 0.4, [*goals, signal("home", weight=9)])
    assert (q["answer"], q["facts"]["there"], q["facts"]["elsewhere"]) == (answer, there, elsewhere)
    told = [x["es"] for x in q["facts"]["main"]]
    assert told == ["marcaron los dos en 7 de 10", "hay ocasiones para 3,02 goles"], "what weighed most is what is told, and it is of the side it is said to be of"


def test_the_scorer_left_on_the_bench_spoke_for_one_of_them_not_scoring() -> None:
    """Norwich 3-0 Lincoln, 1 January 2027: «No: un dato apuntaba a otra cosa y ninguno a que no marcaran los dos. Lo que más pesaba: R. Hackett, goleador de Lincoln, no sale»."""
    q = surprise.signs(came("BTTS", "No"), 0.46, [signal("closed", went=False, es="R. Hackett, goleador de Lincoln, no sale desde el inicio")])
    assert say.answered({"key": "senales", **q}, TEAMS)[0] == (
        "Sí: un dato de antes del partido apuntaba a que no marcaran los dos y ninguno a otra cosa. Lo que más pesaba: R. Hackett, goleador de Lincoln, no sale desde el inicio. "
        "Las casas le daban un 46 % a que no marcaran los dos.")


def test_every_thing_that_can_come_has_its_way_of_pointing() -> None:
    assert {m for m, _ in surprise.POINTS} == set(surprise.MARKETS) and len(surprise.POINTS) == 7
    for market, selection in surprise.POINTS:
        assert surprise.signs(came(market, selection), None, [])["answer"] == "no_se_sabe"
    assert surprise.signs(came("OU", "Over"), None, None)["facts"]["told"] is None, "no reading of it was kept"


def old(kept: dict[str, Any]) -> dict[str, Any]:
    """The account as it was made until today: its signs asked how many goals there were."""
    aged = json.loads(json.dumps(kept))
    q = next(q for q in aged["surprise"]["questions"] if q["key"] == "senales")
    q["answer"], q["facts"] = "a_medias", {**q["facts"], "there": 7, "elsewhere": 7, "main": []}
    return aged


def test_an_account_made_before_is_read_like_one_made_now() -> None:
    kept = the_account()
    assert surprise.again(kept) == kept["surprise"], "what is made now is what is read of it"
    assert surprise.again(old(kept)) == kept["surprise"]
    assert surprise.again({**kept, "surprise": None}) is None and surprise.again({**old(kept), "reading": None}) == old(kept)["surprise"]
    assert served(old(kept), "firme", sealed=content()) == served(kept, "firme", sealed=content())


def test_the_monday_report_counts_them_like_the_account_tells_them() -> None:
    kept = the_account()
    week = [learning.Account(match=4242, kickoff=KICKOFF, competition=3, content=old(kept), seal=None)]
    assert learning.not_expected(week)[0]["yes"] == [q["key"] for q in kept["surprise"]["questions"] if q["answer"] == "si"]


# ── who was ahead ──────────────────────────────────────────────────────────────

def dominated(minutes: int, beside: say.Beside) -> tuple[str, str]:
    return say.answered({"key": "domino", "answer": "si", "facts": {"side": "home", "minutes_ahead": minutes}}, TEAMS, beside)


@pytest.mark.parametrize(("minutes", "beside", "es", "en"), [
    (0, say.Beside(), "Nunca estuvo por delante.", "They were never ahead."),
    (0, say.Beside(at_the_end=True), "Solo estuvo por delante en el tiempo añadido.", "They were ahead only in stoppage time."),
    (0, say.Beside(went_on=True), "En los 90 minutos nunca estuvo por delante.", "In the 90 minutes they were never ahead."),
    (1, say.Beside(), "Estuvo por delante un minuto.", "They were ahead for one minute."),
    (33, say.Beside(at_the_end=True), "Estuvo por delante 33 minutos.", "They were ahead for 33 minutes.")])
def test_nobody_who_was_ahead_is_told_never_to_have_been(minutes: int, beside: say.Beside, es: str, en: str) -> None:
    assert dominated(minutes, beside) == (f"Sí. {es}", f"Yes. {en}")


def answer(given: c20.MatchAccount, key: str) -> str:
    assert isinstance(given.surprise, c20.Surprise)
    return next(q.text.es for q in given.surprise.questions if q.key == key)


@pytest.mark.parametrize(("events", "score", "es"), [
    ([event(0, 90, "away", "Goal", "Normal Goal", 7, extra=2)], (0, 1), "Solo estuvo por delante en el tiempo añadido."),
    ([event(0, 90, "home", "Goal", "Normal Goal", 9, extra=2)], (1, 0), "Nunca estuvo por delante."),
    ([event(0, 80, "away", "Goal", "Normal Goal", 7)], (0, 1), "Estuvo por delante 10 minutos.")])
def test_the_winner_at_ninety_and_two_was_ahead(events: list[Any], score: tuple[int, int], es: str) -> None:
    """Accrington Stanley 1-0 Shrewsbury, Grimsby 3-2 Tranmere and Walsall 3-2 Cheltenham, all three on 1 January 2027. The one that was expected to win here is Puerto Azul."""
    outcome = {**OUTCOME, "goals_ft_home": score[0], "goals_ft_away": score[1]}
    assert answer(served(the_account(events=events, score=score, half=(0, 0), outcome=outcome), "firme", sealed=content()), "domino").endswith(es)


# ── a match that went on ───────────────────────────────────────────────────────

def extra_time() -> dict[str, Any]:
    """0-0 in the ninety minutes and 0-2 after extra time, like Al Ahly and Petrojet on 1 January 2027."""
    kept = the_account(events=[], score=(0, 0), half=(0, 0), outcome={**OUTCOME, "goals_ft_home": 0, "goals_ft_away": 0})
    kept["happened"]["result"] |= {"decided_by": "extra_time", "final": {"home": 0, "away": 2}}
    return kept


def test_the_goals_of_extra_time_are_not_denied() -> None:
    told = served(extra_time(), "firme", sealed=content())
    assert answer(told, "gol_temprano") == "No hubo goles en los 90 minutos."
    assert say.answered({"key": "gol_temprano", "answer": "no", "facts": {"side": "away", "first_goal": None, "half_time": None}}, TEAMS) == ("No hubo goles.", "There were no goals.")


def test_the_chances_of_two_hours_are_set_against_the_goals_of_two_hours() -> None:
    happened = {**what(events=[], score=(0, 0), half=(0, 0))}
    happened["result"] = {**happened["result"], "decided_by": "extra_time", "final": {"home": 2, "away": 1}}
    happened["events"] = [{"kind": ev.OWN_GOAL, "side": "home", "minute": 104, "extra": None, "player": {"id": 40, "name": NAMES[40]}, "other": None, "score": [1, 0]}]
    m = surprise.Match(content(), OUTCOME, happened, the_account()["played"], None)
    facts = surprise.surprise(m)["questions"][4]["facts"]
    assert (facts["goals"], facts["own"]) == (1, 1), "the shots and the chances are the ones of the whole match, and so are its goals"


# ── the picks ──────────────────────────────────────────────────────────────────

def test_an_idea_with_its_pick_on_the_same_sheet_gave_one() -> None:
    """Middlesbrough 7-1 Preston: the pick of the day before stood, the last look gave none, and the account said «dio pick: no» over «gana Middlesbrough a 1,32, ganado»."""
    kept = the_account()
    for i in kept["reading"]:
        i["gave_a_pick"] = False
    told = served(kept, "firme", sealed=content())
    assert {(i.key, i.side) for i in told.reading.items if i.gave_a_pick} == {("superior", "away")} and [p.id for p in told.picks.items] == [901]


def test_an_idea_looked_into_for_its_price_was_never_a_pick() -> None:
    """Millwall 2-0 Wolves: «gana Millwall a 3,60 … ganado» of an idea «en estudio», that nobody was ever given."""
    sealed = content()
    sealed["picks"].append({**sealed["picks"][0], "id": 902, "idea": "superior:home", "scope": "estudio", "stands": False, "selection": "Home", "odds": 3.6})
    kept = the_account(sealed)
    assert [p["id"] for p in kept["picks"]] == [901, 902], "what is kept does not change"
    told = served(kept, "firme", sealed=sealed)
    assert [p.id for p in told.picks.items] == [901] and not any(i.gave_a_pick for i in told.reading.items if i.side == "home")
    assert service._given(kept, None) == kept["picks"] and service._given(kept, {"picks": {"missing_reason": "no_se_pudo_leer"}}) == kept["picks"]


@pytest.mark.parametrize(("lines", "shots", "cards"), [
    (None, None, None), ({"corners": 9.5, "cards": 4.5, "shots": 24.5}, True, True), ({"cards": 5.5, "shots": 25.5}, False, False), ({"shots": None}, None, None)])
def test_an_idea_no_fact_of_which_names_a_line_is_asked_with_the_one_of_its_competition(lines: dict[str, Any] | None, shots: bool | None, cards: bool | None) -> None:
    """«Que haya muchas tarjetas · no se sabe», of Millwall 2-0 Wolves, over «6 tarjetas»: what spoke for it was that both fight for promotion, which says many and no number."""
    m = ideas.match_of(what(), on_the_pitch=(), started=())
    assert m is not None
    held = {i["idea"]: i["held"] for i in ideas.ideas([{**reading(), **({} if lines is None else {"lines": lines})}], m)}
    assert (held["muchos_tiros"], held["muchas_tarjetas"]) == (shots, cards), "25 shots and five cards"
    assert held["pocos_tiros"] is (None if shots is None else not shots)


def test_the_line_a_fact_names_is_the_one_it_is_asked_with() -> None:
    idea = {"idea": "muchos_corners", "for": [{"params": {"line": 10.5}}], "against": []}
    assert ideas._central(idea, {"corners": 9.5}) == 10.5 and ideas._central({**idea, "for": []}, {"corners": 9.5}) == 9.5
    assert ideas._central({"idea": "superior:home", "for": [], "against": []}, {"corners": 9.5}) is None


# ── who was in doubt, and the goal at 90+6 ─────────────────────────────────────

@pytest.mark.parametrize(("doubts", "es"), [
    (0, "No se sabe: de ninguno de los dos se conocía una baja, y la alineación oficial no llegó."),
    (1, "No se sabe: de ninguno de los dos se conocía una baja segura, había uno en duda y la alineación oficial no llegó."),
    (5, "No se sabe: de ninguno de los dos se conocía una baja segura, había cinco en duda y la alineación oficial no llegó.")])
def test_who_was_in_doubt_is_not_nobody(doubts: int, es: str) -> None:
    facts = {"side": "away", "out": 0, "key": [], "unannounced": [], "line_up_known": False, "rival_out": 0}
    told = say.answered({"key": "bajas", "answer": "no_se_sabe", "facts": facts}, TEAMS, say.Beside(doubts=doubts))
    assert told[0] == es and say.causal(told[0]) == [] and say.causal(told[1]) == []
    assert ("was in doubt" in told[1], "were in doubt" in told[1]) == (doubts == 1, doubts > 1)


def test_the_goal_of_a_man_who_came_on_has_the_minute_of_its_event() -> None:
    late = [event(0, 87, "home", "subst", "Substitution 1", 9, 14), event(1, 90, "home", "Goal", "Normal Goal", 14, extra=1), event(2, 90, "home", "Goal", "Normal Goal", 14, extra=6)]
    told = served(the_account(events=late, score=(2, 0), half=(0, 0)), "firme", sealed=content())
    assert [(g.minute, g.extra, g.came_on) for g in told.played.goals_by_substitutes.items] == [(90, 1, 87), (90, 6, 87)]
    plain = served(the_account(), "firme", sealed=content()).played.goals_by_substitutes.items
    assert [(g.minute, g.extra) for g in plain] == [(77, None)] and "extra" not in plain[0].model_dump(), "the field is not there when it was not scored in added time"


def test_what_is_kept_of_a_match_does_not_change() -> None:
    assert account.VERSION == "account-v3" and surprise.VERSION == "unexpected-v3"
