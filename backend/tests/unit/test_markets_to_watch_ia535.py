"""IA-535, IA-538 (the owner's third axis, level A of the chronicle: «mercados que podrían ser interesantes»; his answer to the sample,
23-dic-2026: yes, with seven of ten, in every match, «más específicamente a la liga»): in how many of each side's last matches a
market went one way, and what is usual in the match's competition, are facts of every story that no model is sent; with its switch
on, the code tells them in a paragraph of its own, and of two sides at the same end what such matches went on to be in competitions
like this one - never the count alone."""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final, get_args

import pytest
import yaml
from scripts import market_patterns as script

from fbi.ai import market_form, views
from fbi.api.contracts.reading import NarrativeKey
from fbi.api.services import market_patterns as mp
from fbi.api.services import reading, story
from fbi.narrative import basic, v4
from fbi.narrative import job as un

from .test_story import CONTENT, RESULTS, told
from .test_user_narrative import CAPS, FACTS, LIV, MU, F, good, inp

ON_DAY = date(2026, 12, 24)
NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
"""The moment of the data of the chronicles of these tests: the day after the file was counted."""
TOLD = {
    ("goals", "many", 50): (59, 1287, 53), ("goals", "many", 55): (62, 1878, 57), ("goals", "many", 60): (65, 1716, 61),
    ("goals", "few", 35): (68, 2155, 64),
    ("btts", "many", 50): (57, 1418, 53), ("btts", "many", 55): (60, 2377, 57), ("btts", "many", 60): (63, 1189, 59)}
"""What the file of the repository tells: the patterns counted over a thousand matches or more, at each level of competition."""


# ── the level of a competition ─────────────────────────────────────────────────────────

def test_a_competition_is_at_a_level_of_five_in_a_hundred_from_fifty_matches() -> None:
    assert [market_form.level(yes, 100) for yes in (0, 34, 39, 40, 44, 45, 57, 59, 60, 64, 65, 99, 100)] == [
        35, 35, 35, 40, 40, 45, 55, 55, 60, 60, 65, 65, 65]
    assert market_form.level(177, 310) == 55 and market_form.level(25, 50) == 50
    assert market_form.level(25, 49) is None, "under fifty matches: a cup's first rounds, not a competition's habit"
    assert market_form.level(51, 50) is None and market_form.level(-1, 60) is None
    assert market_form.level(True, 60) is None and market_form.level(30, None) is None and market_form.level("30", 60) is None
    assert market_form.LEVELS == (35, 40, 45, 50, 55, 60, 65) and (market_form.DAYS, market_form.MIN_MATCHES) == (365, 50)
    assert "reg_goals_home" in market_form.LEAGUE_SQL and "r.settled_at <= %(at)s" in market_form.LEAGUE_SQL, "at 90', as known then"
    assert "market_form" in views.CODE_BLOCKS and "market_form" in reading.PACKET_BLOCKS, "only code reads it, and the reading hands it on"


# ── what matches like this one went on to be ───────────────────────────────────────────────

def test_the_file_of_the_repository_is_what_was_counted_and_says_it_for_two_hundred_days() -> None:
    file = mp.load()
    assert mp.PATTERNS_FILE.is_file() and mp.PATTERNS_FILE.parts[-3:] == ("config", "chronicle", "market_patterns.yaml")
    assert (file.version, file.measured_on, file.since, file.days, file.league_min) == (
        "market-patterns/2", date(2026, 12, 23), date(2024, 7, 1), 365, 50)
    assert [x.level for x in file.goals] == list(market_form.LEVELS) == [x.level for x in file.btts]
    got = {(m, w, level): mp.told(m, w, level, on=ON_DAY) for m in mp.MARKETS for w in mp.WAYS for level in market_form.LEVELS}
    assert {k: (v.of_100, v.matches, v.usual_of_100) for k, v in got.items() if v is not None} == TOLD
    assert all(v.since == date(2024, 7, 1) for v in got.values() if v is not None)
    assert mp.told("goals", "many", 55, on=date(2027, 7, 11)) is not None and mp.told("goals", "many", 55, on=date(2027, 7, 12)) is None
    assert mp.fresh(date(2027, 7, 11)) and not mp.fresh(date(2027, 7, 12)), "200 days"
    assert mp.told("goals", "many", 55, on=date(2026, 12, 22)) is None and not mp.fresh(date(2026, 12, 22)), "nor before it was counted"
    assert (mp.N, mp.MANY, mp.FEW, mp.SOME, mp.MIN_MATCHES, mp.MAX_AGE_DAYS) == (10, 7, 3, 5, 1000, 200)
    assert [mp.way_of(h, a) for h, a in ((7, 7), (10, 7), (6, 9), (3, 3), (0, 3), (4, 2), (5, 5))] == [
        "many", "many", None, "few", "few", None, None], "seven of ten, as the owner chose: both sides, or it is no end"


def changed(level: int = 55, **cells: dict[str, int]) -> mp.PatternsFile:
    body = mp.load().model_dump(mode="json")
    next(x for x in body["goals"] if x["level"] == level).update(cells)
    return mp.PatternsFile.model_validate(body)


def test_a_count_over_too_few_matches_is_not_told_and_one_that_meant_nothing_is() -> None:
    thin = changed(many={"matches": 999, "positive": 700})
    assert mp.told("goals", "many", 55, on=ON_DAY, file=thin) is None, "under a thousand matches"
    same = mp.told("goals", "many", 55, on=ON_DAY, file=changed(many={"matches": 1878, "positive": 1073}))
    assert same is not None and (same.of_100, same.usual_of_100) == (57, 57), "as any match of those competitions: that is what there is to say"
    less = mp.told("goals", "few", 55, on=ON_DAY, file=changed(few={"matches": 1200, "positive": 800}))
    assert less is not None and (less.of_100, less.usual_of_100) == (33, 43), "nor is it hidden when it went the other way"
    assert mp.told("goals", "many", None, on=ON_DAY) is None, "a competition with no level"
    assert mp.told("goals", "many", 57, on=ON_DAY) is None and mp.told("goals", "many", 45, on=ON_DAY) is None, "442 matches at that level"
    assert mp.told("cards", "many", 55, on=ON_DAY) is None and mp.told("goals", "most", 55, on=ON_DAY) is None
    assert mp.of_100(1, 2) == 50 and mp.of_100(119, 200) == 60 and mp.of_100(1165, 1878) == 62 and mp.of_100(0, 7) == 0


@pytest.mark.parametrize("change", [
    {"measured_on": "2024-07-01"}, {"version": "market-patterns/1"}, {"days": 180}, {"league_min": 30}, {"extra": 1},
    {"goals": [{"level": 57, "every": {"matches": 9, "positive": 5}, "many": {"matches": 1, "positive": 1}, "few": {"matches": 1, "positive": 0}}]},
    {"goals": [{"level": 55, "every": {"matches": 5, "positive": 6}, "many": {"matches": 1, "positive": 1}, "few": {"matches": 1, "positive": 0}}]},
    {"goals": [{"level": 55, "every": {"matches": 5, "positive": 3}, "many": {"matches": 4, "positive": 1}, "few": {"matches": 2, "positive": 0}}]},
    {"btts": [{"level": 55, "every": {"matches": 5, "positive": 3}, "many": {"matches": 1, "positive": 1}, "few": {"matches": 1, "positive": 0}}] * 2}])
def test_a_file_that_is_not_right_is_refused_whole(change: dict[str, Any], tmp_path: Path) -> None:
    whole = {**mp.load().model_dump(mode="json"), **change}
    with pytest.raises(ValueError):
        mp.PatternsFile.model_validate(whole)
    path = tmp_path / "market_patterns.yaml"
    path.write_text(yaml.safe_dump(whole), encoding="utf-8")
    with pytest.raises(ValueError):
        mp.load(path)
    assert not mp.fresh(ON_DAY, file=None) or mp.load() is not None, "the file of the repository is not this one"


def test_the_script_writes_the_file_it_reads_and_each_half_apart() -> None:
    rows = [{"market": m, "level": level, "later": later, "way": way, "matches": n, "yes": yes}
            for m in mp.MARKETS for level in (55, None)
            for way, (n, yes) in {"many": (939, 583), "few": (62, 36), "rest": (7073, 3995)}.items() for later in (False, True)]
    found = script.counted(rows)
    assert found["goals"][55] == {"every": {"matches": 16148, "positive": 9228}, "many": {"matches": 1878, "positive": 1166},
                                  "few": {"matches": 124, "positive": 72}}
    assert found["goals"][50]["every"] == {"matches": 0, "positive": 0} and set(found["btts"]) == set(market_form.LEVELS), "no level, in none"
    body = script.body(found, since=date(2024, 7, 1), on=date(2026, 12, 23))
    assert "yes" not in body, "YAML reads that word as a flag"
    again = mp.PatternsFile.model_validate(yaml.safe_load(body))
    assert again.goals[4].many == mp.Counted(matches=1878, positive=1166) and again.btts[4].every.matches == 16148
    lines = script.halves(rows)
    assert lines[0] == ("#   goals at 55: many 62.1 % of 939 and 62.1 % of 939; few 58.1 % of 62 and 58.1 % of 62; every 57.1 % of 8074 and "
                        "57.1 % of 8074") and len(lines) == 4 and lines[1].startswith("#   goals at no level: ")
    for said in ("ROWS BETWEEN %(n)s PRECEDING AND 1 PRECEDING", "reg_goals_home", "PARTITION BY p.competition_id", "%(league_min)s"):
        assert said in mp.MEASURE_SQL, "the ten before, at 90', and the competition's own year before the match"
    assert script.main(["check"]) == 0


# ── the story ────────────────────────────────────────────────────────────

LEAGUE = {"n": 310, "over_2_5": 177, "btts": 155}
"""A competition where 57 matches of a hundred have more than 2.5 goals (level 55) and 50 both sides scoring (level 50)."""


def dossier(home: dict[str, Any], away: dict[str, Any], league: dict[str, int] | None = LEAGUE) -> dict[str, Any]:
    c = copy.deepcopy(CONTENT)
    c["dossier"] = {**(c.get("dossier") or {}), "teams": {"home": {"all": {"n": 10, **home}}, "away": {"all": {"n": 10, **away}}}}
    if league is not None:
        c["market_form"] = {"v": market_form.VERSION, "days": 365, "league": dict(league)}
    return c


def markets(c: dict[str, Any]) -> list[tuple[Any, ...]]:
    return [(f.params["market"], f.params.get("way"), f.params["home"], f.params["away"], f.params.get("level")) for f in story.market_facts(c)]


def test_every_match_has_a_fact_for_each_market_and_an_end_only_when_both_sides_are_at_it() -> None:
    assert markets(dossier({"over_2_5": 5, "btts": 4}, {"over_2_5": 6, "btts": 6})) == [("goals", None, 5, 6, 55), ("btts", None, 4, 6, 50)]
    assert markets(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9})) == [("goals", "many", 8, 7, 55), ("btts", "many", 7, 9, 50)]
    assert markets(dossier({"over_2_5": 3, "btts": 0}, {"over_2_5": 2, "btts": 3})) == [("goals", "few", 3, 2, 55), ("btts", "few", 0, 3, 50)]
    assert markets(dossier({"over_2_5": 9, "btts": 5}, {"over_2_5": 6, "btts": 5})) == [("goals", None, 9, 6, 55), ("btts", None, 5, 5, 50)], \
        "one side alone says nothing of a match of two: the count is told, and no end"
    (fact, other) = story.market_facts(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 5}))
    assert (fact.ref, fact.section, fact.code) == ("P:markets.goals", "markets", story.MARKET_CODE)
    assert fact.params == {"market": "goals", "way": "many", "home": 8, "away": 7, "home_n": 10, "away_n": 10, "home_team": MU,
                           "away_team": LIV, "usual": 57, "level": 55}
    assert other.ref == "P:markets.btts" and "way" not in other.params and (other.params["usual"], other.params["level"]) == (50, 50)
    for code in (story.MARKET_CODE, story.MARKET_SHORT_CODE):
        assert code in story.CODE_ONLY and code in un.NOT_SENT
    with_them, without = told(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}), results=RESULTS), told(results=RESULTS)
    assert with_them.caps == without.caps and with_them.unranked == without.unranked, "the model is asked and sent the same"
    assert with_them.hash != without.hash, "… and the story is another: the paragraph is of this one"
    one_more = dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}, league={"n": 311, "over_2_5": 178, "btts": 156})
    assert told(one_more, results=RESULTS).hash == with_them.hash, "a match more in the competition and the same 57 of a hundred: the same story"
    moved = dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}, league={"n": 320, "over_2_5": 190, "btts": 155})
    assert told(moved, results=RESULTS).hash != with_them.hash, "59 of a hundred: what a reader is told has changed"


def test_what_is_not_there_is_not_told() -> None:
    both = ({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9})
    assert story.market_facts(dossier(*both, league=None)) == [], "a packet built before it said what is usual: nothing until the next one"
    assert story.market_facts({**dossier(*both), "market_form": {"v": "market-form-v0", "league": LEAGUE}}) == []
    thin = markets(dossier(*both, league={"n": 49, "over_2_5": 30, "btts": 25}))
    assert thin == [("goals", "many", 8, 7, None), ("btts", "many", 7, 9, None)], "a competition of a few matches has no level"
    (fact, _) = story.market_facts(dossier(*both, league={"n": 49, "over_2_5": 30, "btts": 25}))
    assert "usual" not in fact.params and "level" not in fact.params
    nine = story.market_facts(dossier({"n": 9, "over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}))
    assert [(f.params["home_n"], f.params["away_n"], f.params.get("way")) for f in nine] == [(9, 10, None), (9, 10, None)], \
        "nine matches are told as nine, and are no end: the rule was counted with ten"
    (short,) = story.market_facts(dossier({"n": 4, "over_2_5": 4, "btts": 4}, {"over_2_5": 7, "btts": 9}))
    assert (short.ref, short.section, short.code) == ("P:markets.short", "markets", story.MARKET_SHORT_CODE)
    assert short.params == {"sides": ["home"], "teams": [MU], "have": [4]}
    (neither,) = story.market_facts(dossier({"n": 0}, {"n": 2, "over_2_5": 1, "btts": 1}))
    assert neither.params == {"sides": ["home", "away"], "teams": [MU, LIV], "have": [0, 2]}
    assert markets(dossier({"over_2_5": 11, "btts": 7}, {"over_2_5": 7, "btts": 7})) == [("btts", "many", 7, 7, 50)], "a count that is not one"
    assert markets(dossier({"over_2_5": True, "btts": None}, {"over_2_5": 7, "btts": 7})) == []
    assert story.market_facts({}) == [] and story.market_facts({"market_form": {"v": market_form.VERSION}}) == [], "no names, no dossier"


# ── the paragraph ──────────────────────────────────────────────────────────

def seen(market: str, home: int, away: int, *, league: tuple[int, int] | None = (310, 177), hn: int = 10, an: int = 10,
         behind: dict[str, int] | None = None) -> story.Fact:
    params: dict[str, Any] = {"market": market, "home": home, "away": away, "home_n": hn, "away_n": an, "home_team": MU, "away_team": LIV}
    if hn == an == 10 and (way := mp.way_of(home, away)) is not None:
        params["way"] = way
    if league is not None and (level := market_form.level(league[1], league[0])) is not None:
        params |= {"usual": mp.of_100(league[1], league[0]), "level": level}
    return F(f"P:markets.{market}", "markets", story.MARKET_CODE, **params, **(behind or {}))


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")


def said(*facts: story.Fact, lang: str = "es", **changes: Any) -> list[str]:
    paragraph = un.markets_told(inp(facts=(*FACTS, *facts), data_at=NOW, **changes))
    assert paragraph is not None
    return [x["text"] for x in paragraph[lang]]


GOALS_ES = ["Este partido llega con goles por los dos lados: hubo más de 2,5 goles en 8 de los últimos 10 compromisos de Manchester United y "
            "en 7 de los últimos 10 de Liverpool, por encima de lo habitual en su competición (57 de cada 100 en el último año).",
            "En competiciones donde eso es igual de frecuente, cuando dos equipos llegaron así hubo más de 2,5 goles en 62 de cada 100 "
            "partidos (1.878 desde julio de 2024), por 57 en general: el antecedente acompaña, pero no decide el partido."]
"""The match of these tests (``inp``: fixture 7) is told with the second opening of each pair and calls a match «un compromiso»."""
LAST_ES = "Son partidos ya jugados, a 90 minutos: una guía para mirar el partido, no un pronóstico ni un juicio sobre la cuota."
LAST_EN = "These are matches already played, at 90 minutes: a guide to watching the match, not a forecast nor a judgement on a price."


def test_off_without_its_word_and_its_line_says_who_decided_it(monkeypatch: pytest.MonkeyPatch) -> None:
    given = inp(facts=(*FACTS, seen("goals", 8, 7)), data_at=NOW)
    monkeypatch.delenv(reading.MARKETS_SWITCH, raising=False)
    assert reading.markets_mode() == "off" and un.markets_told(given) is None
    for word in ("off", "shadow", "", "0"):
        monkeypatch.setenv(reading.MARKETS_SWITCH, word)
        assert reading.markets_mode() == "off" and un.markets_told(given) is None, word
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")
    assert reading.markets_mode() == "on" and un.markets_told(given) is not None
    listed = (Path(__file__).resolve().parents[2] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in listed.splitlines() if x.startswith(reading.MARKETS_SWITCH)]
    assert line.split()[1:3] == ["off,on", "off"] and "the owner" in line and "23-dec-2026" in line, "the owner's yes, with its day"
    plain = un.validate(un.NarrativeOut.model_validate(good()), inp(data_at=NOW))
    monkeypatch.delenv(reading.MARKETS_SWITCH)
    off = un.validate(un.NarrativeOut.model_validate(good()), given)
    assert off.content is not None and plain.content is not None and off.content["es"] == plain.content["es"], "off: the chronicle of before"


def test_every_match_is_told_its_counts_next_to_what_is_usual_in_its_competition(switched_on: None) -> None:
    facts = (seen("goals", 5, 6, league=(310, 161)), seen("btts", 4, 6, league=(310, 155)))
    assert said(*facts) == [
        "Los goles no separan a estos dos equipos de lo habitual: hubo más de 2,5 goles en 5 de los últimos 10 compromisos de Manchester "
        "United y en 6 de los últimos 10 de Liverpool (en su competición, 52 de cada 100 en el último año).",
        "En el ambos marcan tampoco hay un patrón: marcaron los dos equipos en 4 de los 10 de Manchester United y en 6 de los 10 de "
        "Liverpool (en su competición, 50 de cada 100).", LAST_ES]
    assert said(*facts, lang="en") == [
        "Goals do not set these two sides apart from what is usual: there were over 2.5 goals in 5 of the last 10 games of Manchester "
        "United and in 6 of the last 10 of Liverpool (in their competition, 52 of every 100 in the last year).",
        "On both teams to score there is no pattern either: both sides scored in 4 of the 10 of Manchester United and in 6 of the 10 of "
        "Liverpool (in their competition, 50 of every 100).", LAST_EN]
    paragraph = un.markets_told(inp(facts=(*FACTS, *facts), data_at=NOW))
    assert paragraph is not None and all(x["by"] == un.BY_CODE for lang in ("es", "en") for x in paragraph[lang])
    assert [x["refs"] for x in paragraph["es"]] == [["P:markets.goals"], ["P:markets.btts"], ["P:markets.goals", "P:markets.btts"]], \
        "the last sentence is of every market told"
    friendly = F("P:dossier.context", "summary", "match_kind", kind="friendly")
    assert [x.rpartition(" (")[2] for x in said(friendly, *facts)[:2]] == ["en los amistosos, 52 de cada 100 en el último año).",
                                                                          "en los amistosos, 50 de cada 100)."]
    assert said(friendly, *facts, lang="en")[0].endswith("(in friendlies, 52 of every 100 in the last year).")
    assert said(seen("goals", 5, 6, league=(1310, 681)))[0] == said(seen("goals", 5, 6, league=(310, 161)))[0], \
        "so many of a hundred, and never the competition's count of matches: that moves with every match played in it"


def test_two_sides_at_the_same_end_are_told_what_followed_in_competitions_like_this_one(switched_on: None) -> None:
    assert said(seen("goals", 8, 7), seen("btts", 4, 6, league=(310, 155))) == [
        *GOALS_ES,
        "En el ambos marcan no hay un patrón claro: marcaron los dos equipos en 4 de los 10 de Manchester United y en 6 de los 10 de "
        "Liverpool (en su competición, 50 de cada 100).", LAST_ES], "one market at an end: of the other, its counts and that it has no pattern"
    assert said(seen("goals", 8, 7), lang="en") == [
        "This match arrives with goals on both sides: there were over 2.5 goals in 8 of the last 10 games of Manchester United and in 7 "
        "of the last 10 of Liverpool, above what is usual in their competition (57 of every 100 in the last year).",
        "In competitions where it is just as frequent, when two sides came like that there were over 2.5 goals in 62 of every 100 matches "
        "(1,878 since July 2024), against 57 overall: the precedent leans that way, but it settles nothing.", LAST_EN]
    # both at the low end: told by the market's other side, every count of the sentence turned with it
    assert said(seen("goals", 3, 2, league=(400, 140)))[:2] == [
        "Este partido llega corto de goles por los dos lados: hubo menos de 2,5 goles en 7 de los últimos 10 compromisos de Manchester "
        "United y en 8 de los últimos 10 de Liverpool, por encima de lo habitual en su competición (65 de cada 100 en el último año).",
        "En competiciones donde eso es igual de frecuente, cuando dos equipos llegaron así hubo menos de 2,5 goles en 68 de cada 100 "
        "partidos (2.155 desde julio de 2024), por 64 en general: la diferencia es pequeña."]
    assert said(seen("btts", 0, 3, league=(310, 155)), lang="en")[0] == (
        "Both sides come from matches in which the two rarely score: at least one side failed to score in all of the last 10 games of "
        "Manchester United and in 7 of the last 10 of Liverpool, well above what is usual in their competition (50 of every 100 in the "
        "last year).")
    both = said(seen("goals", 8, 7), seen("btts", 7, 9, league=(310, 171)))
    assert both[2:] == [
        "En el ambos marcan también coinciden: marcaron los dos equipos en 7 de los 10 de Manchester United y en 9 de los 10 de Liverpool, "
        "muy por encima de lo habitual en su competición (55 de cada 100).",
        "En partidos así, marcaron los dos equipos en 60 de cada 100 (2.377 desde julio de 2024), por 57 en general: la diferencia es "
        "pequeña.", LAST_ES], "the second market: of the same matches, over the same year, counted in the same competitions - said once"
    after = said(seen("goals", 5, 6, league=(310, 161)), seen("btts", 7, 9, league=(310, 171)))
    assert after[1].startswith("Donde sí coinciden es en el ambos marcan: marcaron los dos equipos en 7 de los 10 de Manchester United")
    assert after[2].startswith("En competiciones donde eso es igual de frecuente, cuando dos equipos llegaron así marcaron los dos equipos "
                               "en 60 de cada 100 partidos"), "the first end the paragraph tells says where such matches are counted"
    alone = said(seen("btts", 7, 9, league=(310, 171)), lang="en")
    assert alone[0].startswith("Both teams to score is the first argument of this match: both sides scored in 7 of the last 10 games of")


def test_an_end_is_never_told_without_what_it_meant_or_that_it_cannot_be_said(switched_on: None, monkeypatch: pytest.MonkeyPatch) -> None:
    few = "En competiciones donde eso es igual de frecuente hay pocos partidos así para decir qué pasó después."
    assert said(seen("goals", 8, 7, league=(310, 145)))[1] == few, "level 45: 442 such matches, under the thousand the count needs"
    assert said(seen("btts", 2, 3, league=(310, 155)))[1] == few and said(seen("goals", 8, 7, league=(310, 145)), lang="en")[1] == (
        "In competitions where it is just as frequent there are too few such matches to say what followed.")
    bare = said(seen("goals", 8, 7, league=(49, 30)))
    assert bare == ["Este partido llega con goles por los dos lados: hubo más de 2,5 goles en 8 de los últimos 10 compromisos de Manchester "
                    "United y en 7 de los últimos 10 de Liverpool.",
                    "PrediGol tiene pocos partidos de esta competición para decir qué es lo normal en ella.", LAST_ES]
    late = un.markets_told(inp(facts=(*FACTS, seen("goals", 8, 7)), data_at=datetime(2027, 9, 1, tzinfo=UTC)))
    assert late is not None and late["es"][1]["text"] == "PrediGol no tiene un recuento reciente de qué pasó después en partidos así.", \
        "after 200 days"
    real = mp.told

    def moved(by: int) -> Any:
        def told_so(market: str, way: str, level: int | None, **k: Any) -> mp.Told | None:
            got = real(market, way, level, **k)
            return None if got is None else got.model_copy(update={"usual_of_100": got.of_100 - by})
        return told_so

    # what followed is an expectation, said with what it is worth: the same 62 of a hundred next to 57, 59, 62 and 64 in general
    for by, es, en in ((5, "por 57 en general: el antecedente acompaña, pero no decide el partido.",
                        "against 57 overall: the precedent leans that way, but it settles nothing."),
                       (3, "por 59 en general: la diferencia es pequeña.", "against 59 overall: the difference is small."),
                       (0, "lo mismo que en general: el recuento, por sí solo, no inclina nada.", "the same as overall: the count alone tips nothing."),
                       (-2, "por 64 en general: el antecedente no acompaña.", "against 64 overall: the precedent does not lean that way.")):
        monkeypatch.setattr(mp, "told", moved(by))
        assert said(seen("goals", 8, 7))[1].endswith(f"(1.878 desde julio de 2024), {es}"), by
        assert said(seen("goals", 8, 7), lang="en")[1].endswith(f"(1,878 since July 2024), {en}"), by


def test_a_side_with_few_matches_is_said_so_and_never_counted_as_an_end(switched_on: None) -> None:
    nine = said(seen("goals", 8, 7, hn=9), seen("btts", 7, 9, hn=9, league=(310, 155)))
    assert nine == [
        "Hubo más de 2,5 goles en 8 de los últimos 9 compromisos de Manchester United y en 7 de los últimos 10 de Liverpool (en su "
        "competición, 57 de cada 100 en el último año).",
        "Marcaron los dos equipos en 7 de los 9 de Manchester United y en 9 de los 10 de Liverpool (en su competición, 50 de cada 100).",
        "PrediGol tiene menos de 10 partidos recientes de Manchester United: no alcanzan para decir si los dos equipos coinciden.", LAST_ES], \
        "counts and no reading: nine matches are no ten"
    assert said(seen("goals", 4, 3, hn=6, an=5), lang="en")[1] == (
        "PrediGol has fewer than 10 recent matches of Manchester United or of Liverpool: not enough to say whether the two sides have it in "
        "common.")
    short = F("P:markets.short", "markets", story.MARKET_SHORT_CODE, sides=["away"], teams=[LIV], have=[3])
    alone = un.markets_told(inp(facts=(*FACTS, short), data_at=NOW))
    assert alone is not None and [x["text"] for x in alone["es"]] == [
        "PrediGol no tiene bastantes partidos recientes de Liverpool para contar los mercados de este partido."]
    assert alone["es"][0] == {"text": alone["es"][0]["text"], "refs": ["P:markets.short"], "by": un.BY_CODE}
    two = F("P:markets.short", "markets", story.MARKET_SHORT_CODE, sides=["home", "away"], teams=[MU, LIV], have=[0, 2])
    assert said(two) == ["PrediGol no tiene bastantes partidos recientes de Manchester United ni de Liverpool para contar los mercados de este partido."]
    assert said(two, lang="en") == ["PrediGol does not have enough recent matches of Manchester United or of Liverpool to count the markets of "
                                    "this match."]


def _texts(x: Any) -> list[str]:
    """Every string of a constant of the paragraph, whatever its shape."""
    if isinstance(x, str):
        return [x]
    if isinstance(x, dict):
        return [t for v in x.values() for t in _texts(v)]
    return [t for v in x for t in _texts(v)] if isinstance(x, (tuple, list)) else []


def test_nothing_of_it_is_a_forecast_a_price_or_a_pick(switched_on: None) -> None:
    assert un.markets_told(inp(data_at=NOW)) is None, "a story with no fact of it (a packet of before): no paragraph"
    assert un.markets_told(inp(facts=(*FACTS, seen("cards", 8, 7)), data_at=NOW)) is None
    assert un.markets_told(inp(facts=(*FACTS, seen("goals", 11, 7)), data_at=NOW)) is None, "a count that is not one"
    words = _texts((un._MARKET_WHAT, un._ABOVE, un._CLOSE, un._MARKET_NOUNS, un._MARKET_WHERE, un._MARKET_LEAD, un._MARKET_SEEN,
                    un._MARKET_USUAL, un._MARKET_USUAL_READ, un._MARKET_BEHIND, un._MARKET_WENT, un._MARKET_VERSUS, un._MARKET_AGAINST,
                    un._MARKET_TOO_FEW, un._MARKET_STALE, un.MARKETS_FEWER, un.MARKETS_SHORT, un.MARKETS_NOT_A_FORECAST))
    assert len(words) == 113, "every word of the paragraph is read here: a new one is added to this list"
    for text in words:
        low = text.lower()
        assert not any(w in low for w in ("probab", "valor esperado", "apuesta", "bet ", "recomend", "recommend", "segur", "sure", "garant",
                                          "guarant", "proveedor", "provider", "api-football", "!", "ganará", "will win")), text
    assert set(un._MARKET_WHAT) == {(m, over) for m in mp.MARKETS for over in (True, False)}
    assert {key[0] for key in un._MARKET_LEAD} == set(mp.MARKETS) and set(un._MARKET_BEHIND) == set(mp.MARKETS)
    for versus in _texts((un._MARKET_VERSUS, un._MARKET_AGAINST)):
        assert ": " in versus, "what followed never goes without what it is worth"


# ── IA-539: the same facts, told as an argument ────────────────────────────────────────

USUAL_52: Final = (310, 161)
"""A competition where 52 matches of a hundred have more than 2.5 goals."""
USUAL_35: Final = (400, 140)
USUAL_70: Final = (400, 280)


def test_a_side_is_above_or_below_what_is_usual_in_its_competition_from_fifteen_in_a_hundred_ia539() -> None:
    def case(home: int, away: int, league: tuple[int, int] | None = USUAL_52, hn: int = 10) -> tuple[str, str | None]:
        return un._market_case(seen("goals", home, away, league=league, hn=hn))

    assert un._APART == 15 and mp.of_100(161, 310) == 52
    assert case(8, 7) == ("many", None) and case(3, 1) == ("few", None), "the ends the rule was counted with"
    assert case(5, 6) == ("none", None) and case(6, 4) == ("none", None), "60 and 40 next to 52: what is usual there"
    assert case(7, 4) == ("one_up", MU) and case(5, 8) == ("one_up", LIV), "70 next to 52 is above it"
    assert case(3, 5) == ("one_down", MU) and case(6, 2) == ("one_down", LIV)
    assert case(8, 3) == ("split", None) and case(2, 9) == ("split", None)
    assert case(6, 6, USUAL_35) == ("both_up", None), "six of ten where 35 of a hundred is usual: above it, and no end of the rule's"
    assert case(4, 6, USUAL_35) == ("one_up", LIV) and case(1, 4, USUAL_35) == ("one_down", MU)
    assert case(5, 4, USUAL_70) == ("both_down", None) and case(7, 7, USUAL_70) == ("many", None)
    assert case(8, 7, hn=9) == ("plain", None) and case(5, 6, (49, 30)) == ("plain", None), \
        "nine matches, or a competition with too few to say what is usual: the counts alone"
    assert case(8, 7, (49, 30)) == ("many", None)


def test_each_count_opens_with_its_reading_and_a_match_reads_the_same_every_time_ia539(switched_on: None) -> None:
    def first(*facts: story.Fact, fixture: int = 7, lang: str = "es") -> str:
        return said(*facts, fixture_id=fixture, lang=lang)[0].partition(":")[0]

    assert first(seen("goals", 8, 3, league=USUAL_52)) == "En los goles van en direcciones opuestas"
    assert first(seen("goals", 8, 3, league=USUAL_52), fixture=8) == "En los goles, cada equipo viene de un tipo de partido distinto"
    assert first(seen("goals", 8, 5, league=USUAL_52)) == "De los dos, es Manchester United el que viene de más partidos con goles de lo habitual"
    assert first(seen("goals", 6, 2, league=USUAL_52), lang="en") == "Of the two, it is Liverpool who come from fewer high-scoring matches than usual"
    assert first(seen("goals", 6, 6, league=USUAL_35)) == "Los dos vienen de más partidos con goles de lo habitual"
    assert first(seen("goals", 5, 4, league=USUAL_70)) == "Los dos vienen de menos partidos con goles de lo habitual"
    assert first(seen("goals", 8, 7), fixture=8) == "Los goles son el primer argumento de este partido"
    assert first(seen("goals", 3, 2), fixture=8, lang="en") == "Both sides come from low-scoring matches"
    openings = [x.partition(":")[0] for x in said(seen("goals", 5, 6, league=USUAL_52), seen("btts", 8, 5, league=(310, 155)))[:2]]
    assert openings == ["Los goles no separan a estos dos equipos de lo habitual", "En el ambos marcan destaca Manchester United, por encima de lo habitual"]
    assert [x.partition(":")[0] for x in said(seen("goals", 8, 3, league=USUAL_52), seen("btts", 2, 9, league=(310, 155)))[:2]] == [
        "En los goles van en direcciones opuestas", "En el ambos marcan van por caminos distintos"]
    assert said(seen("goals", 3, 2), seen("btts", 2, 3, league=(310, 155)))[2].startswith("También coinciden en que rara vez marcan los dos: al menos uno")
    # a match is «un partido», «un compromiso» or «un encuentro»: by the match, and always the same for one match
    nouns = [said(seen("goals", 5, 6, league=USUAL_52), fixture_id=n)[0].split(" últimos 10 ")[1].split()[0] for n in (9, 7, 8)]
    assert nouns == ["partidos", "compromisos", "encuentros"]
    assert [said(seen("goals", 5, 6, league=USUAL_52), fixture_id=n, lang="en")[0].split(" last 10 ")[1].split()[0] for n in (8, 7)] == ["matches", "games"]
    once, twice = said(seen("goals", 8, 7), seen("btts", 4, 6)), said(seen("goals", 8, 7), seen("btts", 4, 6))
    assert once == twice, "one chronicle always reads the same: a rewrite would be for nothing"
    how_far = [said(seen("goals", 9, 9, league=(310, n)))[0].partition(", ")[2].partition(" en su")[0] for n in (161, 248, 270)]
    assert how_far == ["muy por encima de lo habitual", "por encima de lo habitual", "cerca de lo habitual"], "90 next to 52, 80 and 87"
    plain_none = " ".join(said(seen("goals", 5, 6, league=USUAL_52), seen("btts", 4, 6, league=(310, 155))))
    assert len(plain_none.split()) < 110, "three matches in four have no end: their paragraph is the short one"


def test_two_sides_at_the_same_end_are_told_with_the_figures_of_that_market_ia539(switched_on: None) -> None:
    goals = {"home_for": 24, "home_against": 13, "away_for": 15, "away_against": 16}
    scored = {"home_scored": 8, "home_conceded": 7, "away_scored": 9, "away_conceded": 6}
    told_so = said(seen("goals", 9, 7, behind=goals), seen("btts", 7, 9, league=(310, 171), behind=scored))
    assert told_so[1] == "En ese tramo, Manchester United ha marcado 24 tantos y encajado 13; Liverpool, 15 y 16."
    assert len(told_so) == 6 and not any(x.startswith("En ese tramo") for x in told_so[2:]), "once in a paragraph: of its first end"
    assert said(seen("goals", 9, 7, behind=goals), lang="en")[1] == "Over that stretch Manchester United have scored 24 goals and conceded 13; Liverpool, 15 and 16."
    assert said(seen("goals", 2, 3, behind={**goals, "home_for": 1}))[1].startswith("En ese tramo, Manchester United ha marcado 1 tanto y encajado 13;")
    after = said(seen("goals", 5, 6, league=USUAL_52, behind=goals), seen("btts", 7, 9, league=(310, 171), behind=scored))
    assert after[2] == "En ese tramo, Manchester United marcó en 8 de sus 10 compromisos y encajó en 7; Liverpool, en 9 y en 6."
    assert said(seen("btts", 7, 9, league=(310, 171), behind=scored), lang="en")[1] == (
        "Over that stretch Manchester United scored in 8 of their 10 games and conceded in 7; Liverpool, in 9 and in 6.")
    assert not any(x.startswith("En ese tramo") for x in said(seen("goals", 5, 6, league=USUAL_52, behind=goals))), "no end, no figures behind it"
    assert len(said(seen("goals", 9, 7, behind={"home_for": 24, "home_against": 13, "away_for": 15}))) == 3, "the figures of both sides, or none"
    # the story takes them from the same ten matches of each side: a total only when the mean the dossier keeps is of a whole number
    block = {"over_2_5": 8, "btts": 7, "goals_for": 2.4, "goals_against": 1.3, "failed_to_score": 2, "clean_sheets": 3}
    other = {"over_2_5": 7, "btts": 9, "goals_for": 1.5, "goals_against": 1.6, "failed_to_score": 1, "clean_sheets": 4}
    (g, b) = story.market_facts(dossier(block, other))
    assert {k: v for k, v in g.params.items() if k in goals} == goals
    assert {k: v for k, v in b.params.items() if k in scored} == {"home_scored": 8, "home_conceded": 7, "away_scored": 9, "away_conceded": 6}
    assert story.total_of(1.57, 7) == 11 and story.total_of(0.0, 10) == 0 and story.total_of(2.4, 10) == 24
    assert story.total_of(1.55, 7) is None and story.total_of(None, 10) is None and story.total_of(True, 10) is None and story.total_of(-1.0, 10) is None
    (g, b) = story.market_facts(dossier({**block, "goals_for": 2.44}, {**other, "clean_sheets": 11}))
    assert not set(g.params) & set(goals) and not set(b.params) & set(scored), "a figure that is not one: nothing behind the count"
    with_them = told(dossier(block, other), results=RESULTS)
    without = told(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}), results=RESULTS)
    assert with_them.caps == without.caps and with_them.unranked == without.unranked, "the model is asked and sent the same"


def keys(v: un.Verdict, lang: str = "es") -> list[str]:
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    return [sec["key"] for sec in v.content[lang]]


def test_the_paragraph_goes_before_the_risks_and_read_back_the_chronicle_stands(switched_on: None) -> None:
    given = inp(facts=(*FACTS, seen("goals", 8, 7)), data_at=NOW)
    v = un.validate(un.NarrativeOut.model_validate(good()), given)
    assert keys(v) == ["summary", "home", "away", "h2h", "markets", "risks"] == keys(v, "en")
    assert v.content is not None
    paragraph = v.content["es"][4]
    assert [x["text"] for x in paragraph["sentences"]] == [*GOALS_ES, LAST_ES] and all(x["by"] == un.BY_CODE for x in paragraph["sentences"])
    plain = un.validate(un.NarrativeOut.model_validate(good()), inp(data_at=NOW))
    assert plain.content is not None and [s for s in v.content["es"] if s["key"] != "markets"] == plain.content["es"], "nothing else moves"
    assert un.rechecked(v.content, given)[0] == "stands" and un.rechecked(plain.content, given)[0] == "rechecked"
    # a chronicle with no risks: after the head-to-head; and what is not known (IA-533) still makes its paragraph, after it
    data = good()
    for lang in ("es", "en"):
        data[lang]["risks"] = []
    caps = {k: n for k, n in CAPS.items() if k != "risks"}
    bare = un.validate(un.NarrativeOut.model_validate(data), inp(facts=(*FACTS, seen("goals", 8, 7)), caps=caps, data_at=NOW))
    assert keys(bare) == ["summary", "home", "away", "h2h", "markets"]
    gaps = F("P:missing", "risks", story.GAPS_CODE, gaps=["stats"])
    with_gaps = inp(facts=(*FACTS, seen("goals", 8, 7), gaps), caps=caps, data_at=NOW)
    both = un.validate(un.NarrativeOut.model_validate(data), with_gaps)
    assert keys(both) == ["summary", "home", "away", "h2h", "markets", "risks"] and un.rechecked(both.content or {}, with_gaps)[0] == "stands"
    assert "markets" in get_args(NarrativeKey) and reading.MARKETS_KEY == "markets"


def test_the_codes_chronicle_and_the_paragraph_one_carry_it_too(switched_on: None) -> None:
    s = told(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 5}), results=RESULTS)
    v = basic.told(inp(facts=s.facts, caps=dict(s.caps), news=(), version=reading.BASIC_NARRATIVE_VERSION, data_at=NOW))
    assert "markets" in keys(v) and keys(v).index("markets") == len(keys(v)) - (2 if "risks" in keys(v) else 1)
    assert v.content is not None and len(next(sec for sec in v.content["es"] if sec["key"] == "markets")["sentences"]) == 4
    assert v4.SECTIONS.index("risks") < v4.SECTIONS.index("closing")
    content: dict[str, Any] = {"es": [{"key": k, "sentences": []} for k in ("context", "form", "h2h", "closing")],
                               "en": [{"key": "closing", "sentences": []}]}
    un._with_markets(content, {"es": [{"text": "x", "refs": ["P:markets.goals"], "by": un.BY_CODE}], "en": []}, v4.SECTIONS)
    assert [sec["key"] for sec in content["es"]] == ["context", "form", "h2h", "markets", "closing"], "before the closing, where the risks go"
    assert [sec["key"] for sec in content["en"]] == ["markets", "closing"]


# ── the API ──────────────────────────────────────────────────────────────

def test_a_paragraph_this_contract_has_no_key_for_is_left_out_and_the_rest_is_shown() -> None:
    assert reading._known_paragraph({"key": "markets", "sentences": []}) and reading._known_paragraph({"key": "risks"})
    assert not reading._known_paragraph({"key": "closing"}) and not reading._known_paragraph({"sentences": []})
    assert reading._known_paragraph("not a mapping"), "left to the contract, which refuses it as before"
