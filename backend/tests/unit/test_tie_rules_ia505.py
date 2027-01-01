"""IA-505: what the rules say of a cup tie - what happens when it is level, what its winner plays next - and the division of each side
(``fbi.competitions.tie_rules``, ``fbi.competitions.side_division``), and how the code tells it. Pure: the repository's files."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions import sheet
from fbi.competitions import side_division as sd
from fbi.competitions import tie_rules as tr
from fbi.competitions.context import reading_of
from fbi.narrative import job as un

from .test_round_words_ia504 import ties
from .test_user_narrative import F, inp


@pytest.mark.parametrize(("league", "season", "label", "legs", "level", "after"), [
    (143, 2026, "Round of 16", 1, ("extra_time", "penalties"), "Quarter-finals"),  # the Copa del Rey
    (143, 2026, "Semi-finals", 2, ("extra_time", "penalties"), "Final"),
    (143, 2026, "Final", 1, ("extra_time", "penalties"), None),
    (137, 2026, "Round of 16", 1, ("penalties",), "Quarter-finals"),  # the Coppa Italia: no extra time
    (45, 2026, "4th Round Qualifying", 1, ("replay",), "1/128-finals"),  # the FA Cup: over the replays, to the first round proper
    (45, 2026, "4th Round Qualifying Replays", 1, ("extra_time", "penalties"), "1/128-finals"),
    (2, 2026, "Round of 32", 2, ("extra_time", "penalties"), "Round of 16"),  # UEFA: several rounds in one phase, two labels for the first
    (2, 2026, "Knockout Round Play-offs", 2, ("extra_time", "penalties"), "Round of 16"),
    (2, 2026, "1st Qualifying Round", 2, ("extra_time", "penalties"), "2nd Qualifying Round"),
    (2, 2026, "3rd Qualifying Round", 2, ("extra_time", "penalties"), "Play-offs"),
    (2, 2026, "Play-offs", 2, ("extra_time", "penalties"), None),  # then the league phase: no round of the knock-out
    (12, 2026, "Semi-finals", 2, ("away_goals", "penalties"), "Final"),  # the CAF Champions League
    (13, 2027, "Quarter-finals", 2, ("penalties",), "Semi-finals"),  # the Libertadores: points of the legs and goals, then penalties
    (262, 2026, "Apertura - Quarter-finals", 2, ("better_league_position",), "Apertura - Semi-finals"),
    (5, 2026, "3rd place", 1, ("penalties",), None),  # nobody goes from it to the final
    (824, 2027, "Round of 32", 1, ("penalties",), None),  # the rulebook has only this round
])
def test_what_the_rules_say_of_a_tie(league: int, season: int, label: str, legs: int, level: tuple[str, ...], after: str | None) -> None:
    rule = tr.rule_of(league, season, label)
    assert rule is not None and (rule.legs, rule.level, rule.next_label) == (legs, level, after)
    assert rule.last == (label.lower() in ("final", "3rd place"))


@pytest.mark.parametrize(("league", "season", "label"), [
    (39, 2026, "Regular Season - 3"), (143, 1999, "Final"), (103, 2026, "Final"), (None, 2026, "Final"), (143, 2026, None), (143, 2026, "3rd Round")])
def test_nothing_is_said_without_a_rule(league: int | None, season: int, label: str | None) -> None:
    assert tr.rule_of(league, season, label) is None


@pytest.mark.parametrize("kind", ["cup", "league"])
def test_every_round_of_the_rulebooks_goes_to_one_that_comes_after_it(kind: str) -> None:
    """The next round is one of the same tournament, later in it or smaller, and a reader can be told its name."""
    unnamed = []
    for rules, season, tournament, phase, label in ties(kind):
        rule = tr.rule_of(rules.league_id, season, label)
        assert rule is not None, (rules.league_id, label)
        assert not set(rule.level) & tr.GOALS and (rule.level == () or rule.level in un.LEVEL_ONE or rule.level in un.LEVEL_TWO), rule
        if rule.next_label is None:
            continue
        found = rules.phase_of_round(rule.next_label)
        assert found is not None and found[0].key == tournament.key and rule.next_label != label
        order = [p.key for p in tournament.phases]
        assert order.index(found[1].key) >= order.index(phase.key)
        told = rw.told(rules.league_id, season, rule.next_label, kind=kind)
        if un.round_called(rule.next_label, {} if told is None else {"told": told}) is None:
            unnamed.append((rules.league_id, label, rule.next_label))
    assert unnamed == []


def test_every_final_of_a_cup_says_what_its_title_gives_or_that_it_gives_no_place() -> None:
    """A rulebook of a new season asks for the prize of that season: last year's is not told."""
    file, seen = rw.words_file(), set()
    for rules, season, tournament, phase, label in ties("cup"):
        reading = reading_of(label)
        if reading is None or reading.role != "final":
            continue
        league = rules.league_id
        own = file.competitions.get(league, rw.CompetitionWords()).rounds
        named = any(k in own for k in rw.keys(tournament.key, phase.key, label))
        assert named or league in file.title_alone or (league in file.finals and file.finals[league].season == season), (league, season, label)
        seen.add(league)
        told = rw.told(league, season, label)
        assert (league in file.finals) == (told is not None and told.words is not None and str(told.words.decides_es).startswith("el título")), league
    assert set(file.finals) | set(file.title_alone) <= seen, "a line for a cup with no rulebook says nothing to anybody"


def test_a_title_gives_what_it_gave_that_season() -> None:
    prize = {"season": 2025, "es": "la próxima Copa", "en": "the next Cup", "source": "https://example.org/a"}
    tie = {"es": "la final", "en": "the final"}
    file = {"schema": "round-words/1", "checked_at": "2026-12-22", "ties": {}, "competitions": {1: {"rounds": {"final": tie}}}}
    said = rw.RoundWordsFile.model_validate({**file, "finals": {143: prize}})
    assert rw.told(143, 2026, "Final", file=said) is None, "the prize of another season"
    said = rw.RoundWordsFile.model_validate({**file, "finals": {143: {**prize, "season": 2026}}})
    told = rw.told(143, 2026, "Final", file=said)
    assert told is not None and told.words is not None and told.words.decides_en == "the title, which gives a place in the next Cup"
    assert rw.told(143, 2026, "Semi-finals", file=said) is None and rw.told(39, 2026, "Final", file=said) is not None, "only of the final of a cup"
    for wrong in ({"finals": {143: prize}, "title_alone": [143]}, {"title_alone": [143, 143]}, {"finals": {143: {**prize, "source": "page"}}}):
        with pytest.raises(ValidationError):
            rw.RoundWordsFile.model_validate({**file, **wrong})


def test_the_division_of_a_league() -> None:
    known = sd.divisions()
    assert (known[140], known[141], known[435], known[879], known[456]) == (1, 2, 3, 4, 5), "Spain, down to the Tercera Federación"
    assert (known[63], known[67]) == (3, 4), "France's Ligue 3 and what the provider still calls National 2"
    followed = {e.league_id: e for e in sheet.loaded().by_id.values()}
    assert not {i for x in sd.lower().leagues for i in x.ids} & set(followed), "a league followed says its division in its sheet"
    assert 475 not in known and followed[475].scope == "regional", "a state championship is no division of the country"
    assert 44 not in known, "nor is a women's league one of the men's"


# ── how the code tells it ────────────────────────────────────────────────────────────────────────────────────────────


def cup(league: int, season: int, label: str, *, kind: str | None = "single_match", facts: tuple[Any, ...] = (), **more: Any) -> un.NarrativeInput:
    rule, told = tr.rule_of(league, season, label), rw.told(league, season, label)
    tie: dict[str, Any] = {**({"kind": kind} if kind else {}), **({"rule": rule} if rule else {}), **({"told": told} if told else {}), **more}
    if rule is not None and rule.next_label is not None:
        after = rw.told(league, season, rule.next_label)
        tie["next"] = un.round_called(rule.next_label, {} if after is None else {"told": after})
    return inp(news=(), home="Antequera", away="Real Sociedad", competition="Copa", tie=tie, caps={"summary": 2, "home": 3, "away": 3},
               facts=(F("P:fixture", "summary", "match_intro", competition="Copa", round=label), *facts))


def lead(x: un.NarrativeInput, lang: str = "es") -> list[str]:
    said = un.code_told(x)[lang]
    assert all(s["by"] == un.BY_CODE and s["refs"] for s in said)
    return [s["text"] for s in said]


OUTLOOK = F("P:phase.tie.outlook", "summary", "tie_outlook", ahead_from=2, level_at=1)


@pytest.mark.parametrize(("x", "es", "en"), [
    (cup(143, 2026, "Round of 16", divisions=(3, 1)),
     ["Antequera juega en la tercera categoría y Real Sociedad, en la primera.",
      "El partido decide quién juega los cuartos de final; si termina empatado, habrá prórroga y, si hace falta, penaltis."],
     ["Antequera plays in the third tier and Real Sociedad in the first.",
      "The match decides who plays in the quarter-finals; a draw goes to extra time and, if needed, penalties."]),
    (cup(137, 2026, "Quarter-finals"),
     ["El partido decide quién juega las semifinales; si termina empatado, se decide en los penaltis, sin prórroga."],
     ["The match decides who plays in the semi-finals; a draw goes straight to penalties, with no extra time."]),
    (cup(45, 2026, "Round of 64"),
     ["El partido decide quién juega la cuarta ronda; si termina empatado, habrá prórroga y, si hace falta, penaltis."],
     ["The match decides who plays in the fourth round; a draw goes to extra time and, if needed, penalties."]),
    (cup(824, 2027, "Round of 32"),  # the Emir Cup's preliminary round, of 1 and 2 January 2027
     ["El partido decide quién juega los octavos de final; si termina empatado, se decide en los penaltis, sin prórroga."],
     ["The match decides who plays in the round of 16; a draw goes straight to penalties, with no extra time."]),
    (cup(97, 2026, "Final"), ["Si termina empatado, se decide en los penaltis, sin prórroga."],
     ["A draw goes straight to penalties, with no extra time."]),
    (cup(143, 2026, "Semi-finals", kind="first_leg"), ["La eliminatoria decide quién juega la final."],
     ["The tie decides who plays in the final."]),  # nothing is settled today
    (cup(143, 2026, "Semi-finals", kind="second_leg", facts=(OUTLOOK,)),
     ["La eliminatoria decide quién juega la final.",
      "En el global, Antequera queda por delante si gana por dos goles o más; si gana por un gol, la eliminatoria queda igualada, y con cualquier "
      "otro resultado queda por delante Real Sociedad.",
      "Si el global queda igualado, habrá prórroga y, si hace falta, penaltis."],
     ["The tie decides who plays in the final.",
      "On aggregate, a win by two goals or more puts Antequera ahead, a win by one goal levels the tie and any other result leaves Real Sociedad "
      "ahead.",
      "If the tie is level on aggregate, there is extra time and, if needed, penalties."]),
    (cup(143, 2026, "Final"),
     ["El partido decide el título, que da una plaza en la fase liga de la próxima Europa League; si termina empatado, habrá prórroga y, si hace "
      "falta, penaltis."],
     ["The match decides the title, which gives a place in the league phase of next season's Europa League; a draw goes to extra time and, if "
      "needed, penalties."]),
    (cup(102, 2026, "Final"),  # its official record said it on the day: 90 minutes, extra time and penalties (IA-710)
     ["El partido decide el título, que da una plaza en la próxima AFC Champions League Two; si termina empatado, habrá prórroga y, si hace falta, "
      "penaltis."],
     ["The match decides the title, which gives a place in next season's AFC Champions League Two; a draw goes to extra time and, if needed, "
      "penalties."]),
    (cup(714, 2026, "Final"), [], []),  # Egypt's: nobody says what a draw does, nor what the title gives, and nothing is made up
    (cup(12, 2026, "Final", kind="second_leg", facts=(OUTLOOK,)),
     ["La eliminatoria decide el título, que da una plaza en la próxima Champions League de la CAF.",
      "En el global, Antequera queda por delante si gana por dos goles o más; si gana por un gol, el global queda igualado, y con cualquier otro "
      "resultado queda por delante Real Sociedad.",
      "Si el global queda igualado, gana el que marcó más goles fuera de casa y, si también son iguales, se decide en los penaltis."],
     ["The tie decides the title, which gives a place in the next CAF Champions League.",
      "On aggregate, a win by two goals or more puts Antequera ahead, a win by one goal levels the aggregate score and any other result leaves "
      "Real Sociedad ahead.",
      "If the tie is level on aggregate, the side with more away goals wins it and, if those are level too, it goes to penalties."]),
    (cup(262, 2026, "Apertura - Semi-finals", kind="second_leg"),
     ["La eliminatoria decide quién juega la final.", "Si el global queda igualado, pasa el mejor clasificado en la liga."],
     ["The tie decides who plays in the final.", "If the tie is level on aggregate, the side placed higher in the league goes through."]),
    (cup(143, 2026, "Round of 16", kind=None), ["El cruce decide quién juega los cuartos de final."],
     ["The tie decides who plays in the quarter-finals."]),  # how it is settled is not known: nor what a draw does
])
def test_what_the_code_says_of_a_cup_tie(x: un.NarrativeInput, es: list[str], en: list[str]) -> None:
    assert lead(x) == es and lead(x, "en") == en


def test_a_match_with_no_rule_has_none_of_it() -> None:
    assert lead(cup(1168, 2026, "Final")) == [] and lead(cup(39, 2026, "Regular Season - 3", kind=None)) == []


def test_every_way_a_rulebook_settles_a_level_tie_has_words() -> None:
    legs = {(p.knockout.legs, tuple(x for x in p.knockout.level if x not in tr.GOALS))
            for f in rl.library().files if f.rules.state == "coded" for _t, p in f.rules.phases() if p.knockout is not None}
    assert {level for n, level in legs if n == 1 and level} <= set(un.LEVEL_ONE)
    assert {level for n, level in legs if n == 2 and level} <= set(un.LEVEL_TWO)
    for text in (*un.LEVEL_ONE.values(), *un.LEVEL_TWO.values()):
        assert text[0] and text[1] and not text[0].endswith(".")
