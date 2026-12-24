"""IA-548 (the owner's fourth axis, «redacción más humana, futbolística y atractiva»): the code's own chronicle in the voice of the
model's (IA-540) - a side told as a paragraph that is read in one go, behind the same switch. Pure: what the pass stores is
``tests/integration/test_user_narrative.py``."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from fbi.api.services import reading as reading_service
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_basic_narrative import story, text
from .test_user_narrative import FACTS, LIV, MU, F

CAPS = {"summary": 2, "home": 5, "away": 5, "h2h": 2}
HOME_RUN = F("P:dossier.teams.home", "home", "streak_unbeaten", side="home", team=MU, n=4)


@pytest.fixture(autouse=True)
def voice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading_service.VOICE_SWITCH, "on")


def swap(facts: tuple[Any, ...], ref: str, **params: Any) -> tuple[Any, ...]:
    return tuple(replace(f, params={**f.params, **params}) if f.ref == ref else f for f in facts)


def told(facts: tuple[Any, ...] = FACTS, **changes: Any) -> dict[str, Any]:
    """The chronicle of match 8: its home side's counts are said the first way and its away side's the second (``turn``)."""
    verdict = basic.told(story(facts=facts, **{"caps": CAPS, "fixture_id": 8, **changes}))
    assert verdict.ok and verdict.content is not None and not verdict.dropped, (verdict.problems, verdict.dropped)
    return verdict.content


def test_a_side_is_told_as_a_paragraph_that_names_it_once_ia548() -> None:
    facts = (*FACTS, HOME_RUN,
             F("P:dossier.teams.home", "home", "venue_record", side="home", team=MU, n=4, wins=2, draws=1, losses=1),
             F("P:dossier.teams.away", "away", "venue_record", side="away", team=LIV, n=5, wins=5, draws=0, losses=0))
    c = told(facts)
    assert c["level"] == "basic" and c["basic"] == {"v": "basic-narrative-v1", "voice": "IA-548"}
    assert [sec["key"] for sec in c["es"]] == ["summary", "home", "away", "h2h"] == [sec["key"] for sec in c["en"]]
    assert text(c, "es", "home") == [
        f"{MU} viene de vencer 2-1 a Fulham en casa y lleva 4 partidos sin perder.",
        "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra.",
        "En sus últimos 4 partidos en casa tiene 2 victorias, 1 empate y 1 derrota.",
        "No cuenta con Lisandro Martínez, baja por una lesión de isquiotibiales."]
    assert text(c, "en", "home") == [
        f"{MU} comes off a 2-1 win over Fulham at home and is unbeaten in 4 matches.",
        "It has 3 wins, 1 draw and 1 defeat in its last 5 matches, with 9 goals scored and 5 conceded.",
        "In its last 4 home matches it has 2 wins, 1 draw and 1 defeat.",
        "It is without Lisandro Martínez, out with a hamstring injury."]
    assert text(c, "es", "away") == [
        f"{LIV} viene de golear 3-0 a Everton como visitante.",
        "Su balance en los últimos 5 partidos es de 4 victorias y 1 empate, con 12 goles a favor y 3 en contra.",
        "En sus últimos 5 partidos como visitante tiene 5 victorias.",
        "No cuenta con Trent Alexander-Arnold, baja por acumulación de tarjetas amarillas."], "a doubt is still not told"
    assert text(c, "en", "away")[1] == "Its record in its last 5 matches is 4 wins and 1 draw, with 12 goals scored and 3 conceded."
    assert text(c, "en", "away")[0] == f"{LIV} comes off a 3-0 win over Everton away."
    home = next(sec for sec in c["es"] if sec["key"] == "home")["sentences"]
    assert [s["refs"] for s in home] == [["P:results.home.1", "P:dossier.teams.home"], ["P:form.home"], ["P:dossier.teams.home"],
                                         ["P:absences.home.1"]], "every sentence stands on the facts it tells"
    assert sum(MU in s["text"] for s in home) == 1, "the side is named once: the sentences after the first lean on it"
    # the head-to-head is told as before: its words are the ones the checks read
    assert text(c, "es", "h2h")[0] == f"En sus últimos 8 enfrentamientos hubo 2 victorias de {MU}, 3 empates y 3 victorias de {LIV}."
    assert basic.told(story(facts=facts, caps=CAPS, fixture_id=8)).content == c, "the same story, the same chronicle"


def test_off_the_chronicle_is_the_one_of_before_ia548(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reading_service.VOICE_SWITCH)
    verdict = basic.told(story())
    assert verdict.ok and verdict.content is not None
    c = verdict.content
    assert c["basic"] == {"v": "basic-narrative-v1"} and un.VOICE_MARK not in c
    assert text(c, "es", "home") == [f"{MU} suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos.",
                                     "Su último partido fue una victoria 2-1 en casa ante Fulham.", f"{MU} no cuenta con Lisandro Martínez."]
    assert basic.written(story()) == basic.written(story(), voice=False)
    assert basic.written(story(), voice=True)["home"][0][0] == f"{MU} viene de vencer 2-1 a Fulham en casa."


def test_a_result_is_told_with_a_verb_of_football_ia548() -> None:
    def latest(lang: str = "es", **result: Any) -> str:
        return text(told(swap(FACTS, "P:results.home.1", **result)), lang, "home")[0]

    assert latest() == f"{MU} viene de vencer 2-1 a Fulham en casa."
    assert latest(goals_for=1, goals_against=1, outcome="D", venue="away") == f"{MU} viene de empatar 1-1 con Fulham como visitante."
    assert latest(goals_for=0, goals_against=2, outcome="L") == f"{MU} viene de caer 0-2 ante Fulham en casa."
    assert latest("en", goals_for=0, goals_against=2, outcome="L") == f"{MU} comes off a 0-2 defeat to Fulham at home."
    assert latest("en", goals_for=1, goals_against=1, outcome="D") == f"{MU} comes off a 1-1 draw with Fulham at home."
    # «golear» only of a win by three goals or more - what the voice's own check asks of a model (``job.voice_check``)
    assert latest(goals_for=3, goals_against=1) == f"{MU} viene de vencer 3-1 a Fulham en casa."
    assert latest(goals_for=4, goals_against=1) == f"{MU} viene de golear 4-1 a Fulham en casa."
    assert un.ROUT_BY == 3
    assert latest(after_extra_time=True) == f"{MU} viene de vencer 2-1 a Fulham en casa, tras la prórroga."
    # IA-529: a match settled on penalties is told as that, never as the draw its score reads
    kicks: dict[str, Any] = {"goals_for": 1, "goals_against": 1, "outcome": "D", "shootout": "won", "shootout_for": 5, "shootout_against": 4}
    assert latest(**kicks, after_extra_time=True) == f"{MU} ganó en los penaltis (5-4) su último partido, un 1-1 en casa ante Fulham tras la prórroga."
    assert latest("en", **{**kicks, "shootout": "lost", "shootout_for": 2}) == \
        f"{MU} lost its latest match on penalties (2-4), a 1-1 at home against Fulham."
    # a score and an outcome that do not agree are not told: the paragraph opens with the count, and names the side there
    assert latest(goals_for=0, goals_against=2) == \
        f"{MU} suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra."


def test_a_run_goes_with_the_latest_result_only_when_they_agree_ia548() -> None:
    winless = F("P:dossier.teams.home", "home", "streak_winless", side="home", team=MU, n=7)
    drew = swap(FACTS, "P:results.home.1", goals_for=1, goals_against=1, outcome="D")
    assert text(told((*drew, winless)), "es", "home")[:2] == [
        f"{MU} viene de empatar 1-1 con Fulham en casa y lleva 7 partidos sin ganar.",
        "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra."]
    assert text(told((*swap(FACTS, "P:results.home.1", after_extra_time=True), HOME_RUN)), "en", "home")[0] == \
        f"{MU} comes off a 2-1 win over Fulham at home, after extra time, and is unbeaten in 4 matches."
    # a run without a win is not told beside a win (the two are counted from other matches): it ends the count of the last ones
    assert text(told((*FACTS, winless)), "es", "home")[:2] == [
        f"{MU} viene de vencer 2-1 a Fulham en casa.",
        "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra, y lleva 7 partidos sin ganar."]
    # no latest result: the count opens the paragraph, with the side's name and its run
    no_latest = tuple(f for f in (*FACTS, HOME_RUN) if f.ref != "P:results.home.1")
    assert text(told(no_latest), "en", "home")[0] == \
        f"{MU} has 3 wins, 1 draw and 1 defeat in its last 5 matches, with 9 goals scored and 5 conceded, and is unbeaten in 4 matches."
    # a run alone
    alone = tuple(f for f in (*FACTS, HOME_RUN) if f.ref not in ("P:results.home.1", "P:form.home"))
    assert text(told(alone), "es", "home")[0] == f"{MU} lleva 4 partidos sin perder."


def test_the_goals_of_the_last_matches_are_whole_totals_or_are_not_told_ia548() -> None:
    count = "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos"
    assert text(told(), "es", "home")[1] == f"{count}, con 9 goles a favor y 5 en contra."
    assert text(told(swap(FACTS, "P:form.home", goals_for=0.2)), "es", "home")[1] == f"{count}, con 1 gol a favor y 5 en contra."
    assert text(told(swap(FACTS, "P:form.home", goals_for=0.2)), "en", "home")[1].endswith("with 1 goal scored and 5 conceded.")
    assert text(told(swap(FACTS, "P:form.home", goals_for=1.83)), "es", "home")[1] == f"{count}.", "a mean of no whole total is no total"
    assert text(told(swap(FACTS, "P:form.home", goals_for=0.0)), "es", "home")[1] == f"{count}.", "a count of none is not told"
    assert text(told(swap(FACTS, "P:form.home", goals_against=0.0)), "en", "home")[1] == "It has 3 wins, 1 draw and 1 defeat in its last 5 matches."


def test_who_is_out_is_told_with_the_cause_the_page_shows_ia548() -> None:
    def out(lang: str, *more: Any, **first: Any) -> str:
        return text(told((*swap(FACTS, "P:absences.home.1", **first), *more)), lang, "home")[-1]

    def absent(i: int, player: str, reason: str | None, kind: str = "injury") -> Any:
        return F(f"P:absences.home.{i}", "home", "absence", side="home", team=MU, player=player, status="out", reason=reason, kind=kind,
                 key=False)

    assert out("es") == "No cuenta con Lisandro Martínez, baja por una lesión de isquiotibiales."
    assert out("es", reason="Jumpers Knee") == "No cuenta con Lisandro Martínez, baja por una tendinitis rotuliana."  # IA-543
    assert out("en", reason="Surgery", kind="other") == "It is without Lisandro Martínez, out after surgery."
    # a reason that names no cause, one that is not read and none at all: the player, and nothing made up
    for reason in ("Inactive", "Strange Thing", None):
        assert out("es", reason=reason, kind="other") == "No cuenta con Lisandro Martínez."
    several = (absent(2, "J. King", "Ankle Injury"), absent(3, "O. Bobb", "Inactive", "other"), absent(4, "A. Robinson", "Red Card", "suspension"))
    assert out("es", *several) == "No cuenta con Lisandro Martínez (por una lesión de isquiotibiales), J. King (por una lesión de tobillo) ni O. Bobb."
    assert out("en", *several) == "It is without Lisandro Martínez (with a hamstring injury), J. King (with an ankle injury) and O. Bobb."
    assert basic.MAX_OUT == 3, "three names at most: the fourth is not told"
    # IA-364: a name stored as UTF-8 read as Latin-1 is not written
    assert out("es", absent(2, "J. GarcÃ\u00ada", "Ankle Injury")) == "No cuenta con Lisandro Martínez, baja por una lesión de isquiotibiales."
    # a name that ends in a full stop is not followed by another
    assert out("es", player="J. Smith Jr.", reason=None, kind="other") == "No cuenta con J. Smith Jr."
    assert out("en", player="J. Smith Jr.", reason=None, kind="other") == "It is without J. Smith Jr."


def test_a_players_goals_and_the_chances_a_side_creates_ia548() -> None:
    def scorer(goals: int) -> Any:
        return F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=goals, minutes=600, matches=7)

    chances = F("P:dossier.teams.away", "away", "xg", side="away", team=LIV, n=10, xg_for=1.93, xg_against=1.1)
    c = told((*FACTS, scorer(4), chances))
    away = next(sec for sec in c["es"] if sec["key"] == "away")["sentences"]
    assert [s["text"] for s in away][-2:] == [
        "Mohamed Salah ha marcado 4 goles en 7 partidos recientes.",
        f"{LIV} genera más de lo que concede: crea ocasiones para 1,93 goles por partido y permite a sus rivales ocasiones para 1,1, en 10 "
        "partidos recientes."]
    assert [s.get("by") for s in away][-2:] == [None, un.BY_CODE], "the chances are the checker's own sentence, as in the model's chronicle"
    assert text(c, "en", "away")[-2] == "Mohamed Salah has scored 4 goals in 7 recent matches."
    # three goals at least: with fewer sentences his fits in almost every paragraph, and two goals in ten matches say nothing of a side
    assert basic.SCORER_LEAST == 3 and "Mohamed Salah ha marcado 3 goles en 7 partidos recientes." in text(told((*FACTS, scorer(3))), "es", "away")
    assert not any("Salah" in t for t in text(told((*FACTS, scorer(2))), "es", "away"))


def test_a_count_is_said_in_one_of_two_ways_by_the_match_and_the_side_ia548() -> None:
    """The two paragraphs of a chronicle are not the same sentences with other figures."""
    facts = (*FACTS, F("P:dossier.teams.home", "home", "venue_record", side="home", team=MU, n=4, wins=2, draws=1, losses=1),
             F("P:dossier.teams.away", "away", "venue_record", side="away", team=LIV, n=5, wins=5, draws=0, losses=0))
    suma = "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra."
    balance = "Su balance en los últimos 5 partidos es de 3 victorias, 1 empate y 1 derrota, con 9 goles a favor y 5 en contra."
    tiene, dejan = "En sus últimos 4 partidos en casa tiene 2 victorias, 1 empate y 1 derrota.", "En casa, sus últimos 4 partidos dejan 2 victorias, 1 empate y 1 derrota."
    assert [text(told(facts, fixture_id=i), "es", "home")[1:3] for i in (6, 7, 8, 9)] == [[suma, dejan], [balance, dejan], [suma, tiene], [balance, tiene]]
    assert text(told(facts, fixture_id=7), "en", "home")[1:3] == [
        "Its record in its last 5 matches is 3 wins, 1 draw and 1 defeat, with 9 goals scored and 5 conceded.",
        "At home, its last 4 matches have brought 2 wins, 1 draw and 1 defeat."]
    for i in (6, 7, 8, 9):  # the two sides of a match never say their count the same way
        home, away = (text(told(facts, fixture_id=i), "es", side)[1] for side in ("home", "away"))
        assert home.startswith("Suma ") != away.startswith("Suma "), i
    assert text(told(facts, fixture_id=9), "es", "away")[2] == "Como visitante, sus últimos 5 partidos dejan 5 victorias."
    assert text(told(facts, fixture_id=9), "en", "away")[2] == "Away, its last 5 matches have brought 5 wins."
    # as the sentence that opens the paragraph, each names the side
    counts = tuple(f for f in facts if not f.ref.startswith("P:results."))
    assert text(told(counts, fixture_id=8), "es", "away")[0] == f"El balance de {LIV} en sus últimos 5 partidos es de 4 victorias y 1 empate, con 12 goles a favor y 3 en contra."
    assert text(told(counts, fixture_id=8), "en", "away")[0] == f"The record of {LIV} in its last 5 matches is 4 wins and 1 draw, with 12 goals scored and 3 conceded."
    grounds = tuple(f for f in facts if not f.ref.startswith(("P:results.", "P:form.")))
    assert text(told(grounds, fixture_id=6), "es", "away")[0] == f"Como visitante, los últimos 5 partidos de {LIV} dejan 5 victorias."
    assert text(told(grounds, fixture_id=6), "en", "away")[0] == f"Away, the last 5 matches of {LIV} have brought 5 wins."
    assert text(told(grounds, fixture_id=8), "es", "away")[0] == f"En sus últimos 5 partidos como visitante, {LIV} tiene 5 victorias."
    # a run that ends the count is said the first way, whatever the turn: «su balance… lleva» would be the record's run
    winless = F("P:dossier.teams.home", "home", "streak_winless", side="home", team=MU, n=7)
    assert text(told((*FACTS, winless), fixture_id=7), "es", "home")[1] == \
        "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra, y lleva 7 partidos sin ganar."


def test_the_lead_opens_in_one_of_three_ways_by_the_match_ia548() -> None:
    def lead(fixture_id: int, lang: str = "es", **changes: Any) -> str:
        return text(told(fixture_id=fixture_id, **changes), lang, "summary")[0]

    assert [lead(i) for i in (6, 7, 8)] == [f"{MU} recibe a {LIV} en la Premier League.", f"{LIV} visita a {MU} en la Premier League.",
                                            f"{MU} y {LIV} se miden en la Premier League."]
    assert [lead(i, "en") for i in (6, 7, 8)] == [f"{MU} hosts {LIV} in Premier League.", f"{LIV} visits {MU} in Premier League.",
                                                  f"{MU} and {LIV} meet in Premier League."]
    # a ground that is neither side's is told whatever the turn of the match
    neutral = swap(FACTS, "P:fixture", neutral=True)
    assert text(told(neutral, fixture_id=7), "es", "summary")[0] == f"{MU} y {LIV} se enfrentan en campo neutral en la Premier League."


def test_e_before_a_name_that_begins_with_the_sound_of_an_i_ia548(monkeypatch: pytest.MonkeyPatch) -> None:
    names = {MU: "Getafe", LIV: "Ittihad"}
    facts = tuple(replace(f, params={k: names.get(v, v) if isinstance(v, str) else v for k, v in f.params.items()}) for f in FACTS)
    assert text(told(facts, home="Getafe", away="Ittihad", fixture_id=8), "es", "summary")[0] == "Getafe e Ittihad se miden en la Premier League."
    neutral = swap(facts, "P:fixture", neutral=True)
    monkeypatch.delenv(reading_service.VOICE_SWITCH)  # … and in the chronicle of before
    verdict = basic.told(story(facts=neutral, home="Getafe", away="Ittihad"))
    assert verdict.ok and verdict.content is not None
    assert text(verdict.content, "es", "summary")[0] == "Getafe e Ittihad se enfrentan en campo neutral en la Premier League."


def test_one_full_stop_at_the_end_of_a_sentence_ia548(monkeypatch: pytest.MonkeyPatch) -> None:
    """Read in production on 24-dic-2026: «Su último partido fue una victoria 2-0 en casa ante Manisa F.K..»"""
    monkeypatch.delenv(reading_service.VOICE_SWITCH)
    verdict = basic.told(story(facts=swap(FACTS, "P:results.home.1", opponent="Manisa F.K.")))
    assert verdict.ok and verdict.content is not None
    assert text(verdict.content, "es", "home")[1] == "Su último partido fue una victoria 2-1 en casa ante Manisa F.K."
    assert text(verdict.content, "en", "home")[1] == "Its latest match was a 2-1 win at home against Manisa F.K."
    assert basic._stop("Sigue…") == "Sigue…" and basic._stop("Sigue...") == "Sigue..." and basic._stop("Fin.") == "Fin."


def test_a_paragraph_left_without_its_first_sentence_still_opens_with_its_side_ia548(monkeypatch: pytest.MonkeyPatch) -> None:
    real = basic._latest_voice

    def wrong(team: str, facts: Any) -> Any:
        pair = real(team, facts)
        if pair is None or team != MU:
            return pair
        (es, en, refs), (es2, en2, _) = pair[0]
        return ((es.replace("2-1", "2-2"), en.replace("2-1", "2-2"), refs), (es2.replace("2-1", "2-2"), en2.replace("2-1", "2-2"), refs)), pair[1]

    monkeypatch.setattr(basic, "_latest_voice", wrong)
    verdict = basic.told(story(caps=CAPS, fixture_id=8))
    assert verdict.ok and verdict.content is not None
    assert any(p.where.endswith("home[0]") for p in verdict.dropped), "what the checks said of the wrong sentence is kept"
    assert text(verdict.content, "es", "home") == [
        f"{MU} suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra.",
        "No cuenta con Lisandro Martínez, baja por una lesión de isquiotibiales."]
    assert text(verdict.content, "en", "home")[0].startswith(f"{MU} has 3 wins")
    assert text(verdict.content, "es", "away")[0] == f"{LIV} viene de golear 3-0 a Everton como visitante.", "the other side is as it was"


def test_a_short_paragraph_keeps_the_result_and_the_count_ia548() -> None:
    c = told(caps={"summary": 2, "home": 2, "away": 2, "h2h": 2})
    assert text(c, "es", "home") == [f"{MU} viene de vencer 2-1 a Fulham en casa.",
                                     "Suma 3 victorias, 1 empate y 1 derrota en sus últimos 5 partidos, con 9 goles a favor y 5 en contra."]
    assert len(text(c, "en", "away")) == 2


def test_the_chronicle_shown_is_written_again_when_the_voice_turns_on_ia548(monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-537: the pass compares what the code writes today with the story's row. The switch is read when the worker starts, so the
    first look after it is turned on writes each chronicle of the next three days again - no call, no cost."""
    now = basic.told(story(caps=CAPS))
    monkeypatch.delenv(reading_service.VOICE_SWITCH)
    before = basic.told(story(caps=CAPS))
    assert before.ok and now.ok and before.content is not None and now.content is not None
    shown = {"status": "ok", "content": before.content}
    assert basic.due(shown, before) is None and basic.due(shown, now) == "again"
    assert basic.due({"status": "ok", "content": now.content}, before) == "again", "… and back, when it is turned off"
