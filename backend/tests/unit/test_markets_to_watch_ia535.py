"""IA-535, IA-538 (the owner's third axis, level A of the chronicle: «mercados que podrían ser interesantes»; his answer to the sample,
23-dic-2026: yes, with seven of ten, in every match, «más específicamente a la liga»): in how many of each side's last matches a
market went one way, and what is usual in the match's competition, are facts of every story that no model is sent; with its switch
on, the code tells them in a paragraph of its own, and of two sides at the same end what such matches went on to be in competitions
like this one - never the count alone."""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, get_args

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

def seen(market: str, home: int, away: int, *, league: tuple[int, int] | None = (310, 177), hn: int = 10, an: int = 10) -> story.Fact:
    params: dict[str, Any] = {"market": market, "home": home, "away": away, "home_n": hn, "away_n": an, "home_team": MU, "away_team": LIV}
    if hn == an == 10 and (way := mp.way_of(home, away)) is not None:
        params["way"] = way
    if league is not None and (level := market_form.level(league[1], league[0])) is not None:
        params |= {"usual": mp.of_100(league[1], league[0]), "level": level}
    return F(f"P:markets.{market}", "markets", story.MARKET_CODE, **params)


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")


def said(*facts: story.Fact, lang: str = "es", **changes: Any) -> list[str]:
    paragraph = un.markets_told(inp(facts=(*FACTS, *facts), data_at=NOW, **changes))
    assert paragraph is not None
    return [x["text"] for x in paragraph[lang]]


GOALS_ES = ["Más de 2,5 goles: pasó en 8 de los últimos 10 partidos de Manchester United y en 7 de los últimos 10 de Liverpool; en esta "
            "competición, en 57 de cada 100 partidos de los últimos 12 meses.",
            "En competiciones donde eso es igual de frecuente, cuando los dos equipos de un partido llegaban así pasó en 62 de cada 100 "
            "partidos (1.878 partidos desde julio de 2024), frente a 57 de cada 100 en el conjunto de sus partidos."]
LAST_ES = "Son recuentos de partidos ya jugados, a los 90 minutos: no son un pronóstico de PrediGol ni dicen que una cuota tenga valor."
LAST_EN = "These are counts of matches already played, at 90 minutes: they are not a forecast by PrediGol and do not say that a price has value."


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
        "Más de 2,5 goles: pasó en 5 de los últimos 10 partidos de Manchester United y en 6 de los últimos 10 de Liverpool; en esta "
        "competición, en 52 de cada 100 partidos de los últimos 12 meses.",
        "Marcan los dos equipos: pasó en 4 de los últimos 10 partidos de Manchester United y en 6 de los últimos 10 de Liverpool; en esta "
        "competición, en 50 de cada 100.",
        "En ninguno de los dos mercados llegan los dos equipos a 7 de sus últimos 10 partidos, ni se quedan los dos en 3 o menos.", LAST_ES]
    assert said(*facts, lang="en") == [
        "Over 2.5 goals: it happened in 5 of the last 10 matches of Manchester United and in 6 of the last 10 of Liverpool; in this "
        "competition, in 52 of every 100 matches of the last 12 months.",
        "Both teams to score: it happened in 4 of the last 10 matches of Manchester United and in 6 of the last 10 of Liverpool; in this "
        "competition, in 50 of every 100.",
        "In neither market do both sides reach 7 of their last 10 matches, nor do both stay at 3 or fewer.", LAST_EN]
    paragraph = un.markets_told(inp(facts=(*FACTS, *facts), data_at=NOW))
    assert paragraph is not None and all(x["by"] == un.BY_CODE for lang in ("es", "en") for x in paragraph[lang])
    assert [x["refs"] for x in paragraph["es"]] == [["P:markets.goals"], ["P:markets.btts"], ["P:markets.goals", "P:markets.btts"]] * 1 + [
        ["P:markets.goals", "P:markets.btts"]], "the last two sentences are of every market told"
    assert said(seen("goals", 9, 6))[-2] == "En ese mercado no llegan los dos equipos a 7 de sus últimos 10 partidos, ni se quedan los dos en 3 o menos."
    friendly = F("P:dossier.context", "summary", "match_kind", kind="friendly")
    assert said(friendly, *facts)[:2] == [
        "Más de 2,5 goles: pasó en 5 de los últimos 10 partidos de Manchester United y en 6 de los últimos 10 de Liverpool; en los "
        "amistosos, en 52 de cada 100 partidos de los últimos 12 meses.",
        "Marcan los dos equipos: pasó en 4 de los últimos 10 partidos de Manchester United y en 6 de los últimos 10 de Liverpool; en los "
        "amistosos, en 50 de cada 100."]
    assert said(seen("goals", 5, 6, league=(1310, 681)))[0] == said(seen("goals", 5, 6, league=(310, 161)))[0], \
        "so many of a hundred, and never the competition's count of matches: that moves with every match played in it"


def test_two_sides_at_the_same_end_are_told_what_followed_in_competitions_like_this_one(switched_on: None) -> None:
    assert said(seen("goals", 8, 7), seen("btts", 4, 6, league=(310, 155))) == [
        *GOALS_ES,
        "Marcan los dos equipos: pasó en 4 de los últimos 10 partidos de Manchester United y en 6 de los últimos 10 de Liverpool; en esta "
        "competición, en 50 de cada 100.", LAST_ES], "one market at an end: nothing is said of the other but its counts"
    assert said(seen("goals", 8, 7), lang="en") == [
        "Over 2.5 goals: it happened in 8 of the last 10 matches of Manchester United and in 7 of the last 10 of Liverpool; in this "
        "competition, in 57 of every 100 matches of the last 12 months.",
        "In competitions where that is just as frequent, when the two sides of a match came like that it happened in 62 of every 100 "
        "matches (1,878 matches since July 2024), against 57 of every 100 across all their matches.", LAST_EN]
    # both at the low end: told by the market's other side, every count of the sentence turned with it
    assert said(seen("goals", 3, 2, league=(400, 140)))[:2] == [
        "Menos de 2,5 goles: pasó en 7 de los últimos 10 partidos de Manchester United y en 8 de los últimos 10 de Liverpool; en esta "
        "competición, en 65 de cada 100 partidos de los últimos 12 meses.",
        "En competiciones donde eso es igual de frecuente, cuando los dos equipos de un partido llegaban así pasó en 68 de cada 100 "
        "partidos (2.155 partidos desde julio de 2024), frente a 64 de cada 100 en el conjunto de sus partidos."]
    assert said(seen("btts", 0, 3, league=(310, 155)), lang="en")[0].startswith(
        "At least one side fails to score: it happened in 10 of the last 10 matches of Manchester United and in 7 of the last 10 of Liverpool; "
        "in this competition, in 50 of every 100 matches")
    both = said(seen("goals", 8, 7), seen("btts", 7, 9, league=(310, 171)))
    assert len(both) == 5 and both[3].startswith("En competiciones donde eso es igual de frecuente") and "60 de cada 100" in both[3], both
    assert both[2].endswith("en esta competición, en 55 de cada 100."), "the time it is counted over is said once"


def test_an_end_is_never_told_without_what_it_meant_or_that_it_cannot_be_said(switched_on: None, monkeypatch: pytest.MonkeyPatch) -> None:
    few = "Los dos equipos coinciden en eso, pero en competiciones donde es igual de frecuente hay pocos partidos así para decir qué pasó después."
    assert said(seen("goals", 8, 7, league=(310, 145)))[1] == few, "level 45: 442 such matches, under the thousand the count needs"
    assert said(seen("btts", 2, 3, league=(310, 155)))[1] == few and said(seen("goals", 8, 7, league=(310, 145)), lang="en")[1] == (
        "The two sides have that in common, but in competitions where it is just as frequent there are too few such matches to say what "
        "followed.")
    bare = said(seen("goals", 8, 7, league=(49, 30)))
    assert bare == ["Más de 2,5 goles: pasó en 8 de los últimos 10 partidos de Manchester United y en 7 de los últimos 10 de Liverpool.",
                    "Los dos equipos coinciden en eso, pero PrediGol tiene pocos partidos de esta competición para decir qué es lo normal en ella.",
                    LAST_ES]
    late = un.markets_told(inp(facts=(*FACTS, seen("goals", 8, 7)), data_at=datetime(2027, 9, 1, tzinfo=UTC)))
    assert late is not None and late["es"][1]["text"] == (
        "Los dos equipos coinciden en eso; PrediGol no tiene un recuento reciente de qué pasó después en partidos así."), "after 200 days"
    real = mp.told

    def as_usual(market: str, way: str, level: int | None, **k: Any) -> mp.Told | None:
        got = real(market, way, level, **k)
        return None if got is None else got.model_copy(update={"usual_of_100": got.of_100})

    monkeypatch.setattr(mp, "told", as_usual)
    assert said(seen("goals", 8, 7))[1].endswith("(1.878 partidos desde julio de 2024), lo mismo que en el conjunto de sus partidos.")
    assert said(seen("goals", 8, 7), lang="en")[1].endswith("the same as across all their matches.")


def test_a_side_with_few_matches_is_said_so_and_never_counted_as_an_end(switched_on: None) -> None:
    nine = said(seen("goals", 8, 7, hn=9), seen("btts", 7, 9, hn=9, league=(310, 155)))
    assert nine == [
        "Más de 2,5 goles: pasó en 8 de los últimos 9 partidos de Manchester United y en 7 de los últimos 10 de Liverpool; en esta "
        "competición, en 57 de cada 100 partidos de los últimos 12 meses.",
        "Marcan los dos equipos: pasó en 7 de los últimos 9 partidos de Manchester United y en 9 de los últimos 10 de Liverpool; en esta "
        "competición, en 50 de cada 100.",
        "PrediGol tiene menos de 10 partidos recientes de Manchester United: no alcanzan para decir si los dos equipos coinciden.", LAST_ES]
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


def test_nothing_of_it_is_a_forecast_a_price_or_a_pick(switched_on: None) -> None:
    assert un.markets_told(inp(data_at=NOW)) is None, "a story with no fact of it (a packet of before): no paragraph"
    assert un.markets_told(inp(facts=(*FACTS, seen("cards", 8, 7)), data_at=NOW)) is None
    assert un.markets_told(inp(facts=(*FACTS, seen("goals", 11, 7)), data_at=NOW)) is None, "a count that is not one"
    words = [text for pair in (*un._MARKET_NAMED.values(), un._MARKET_SEEN, *un._MARKET_USUAL.values(), un._MARKET_WENT,
                               *un._MARKET_VERSUS.values(), *un._MARKET_TOO_FEW.values(), un._MARKET_STALE, *un.MARKETS_NO_END.values(),
                               un.MARKETS_FEWER, un.MARKETS_SHORT, un.MARKETS_NOT_A_FORECAST) for text in pair]
    assert len(words) == 2 * 20
    for text in words:
        low = text.lower()
        assert not any(w in low for w in ("probab", "valor esperado", "apuesta", "bet ", "recomend", "recommend", "segur", "sure",
                                          "proveedor", "provider", "api-football")), text
    assert set(un._MARKET_NAMED) == {(m, over) for m in mp.MARKETS for over in (True, False)}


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
