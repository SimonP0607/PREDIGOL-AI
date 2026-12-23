"""IA-535 (the owner's third axis, level A of the chronicle: «mercados que podrían ser interesantes»): what the two sides' last ten
matches have in common in a market's own terms is a fact of the story no model is sent, and - only with its switch on, which waits for
the owner's yes - the code tells it in a paragraph of its own, never without what matches like that went on to be."""

from __future__ import annotations

import copy
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, get_args

import pytest
import yaml
from scripts import market_patterns as script

from fbi.api.contracts.reading import NarrativeKey
from fbi.api.services import market_patterns as mp
from fbi.api.services import reading, story
from fbi.narrative import basic, v4
from fbi.narrative import job as un

from .test_story import CONTENT, RESULTS, told
from .test_user_narrative import CAPS, FACTS, F, good, inp

ON_DAY = date(2026, 12, 24)
NOW = datetime(2026, 12, 24, 12, tzinfo=UTC)
"""The moment of the data of the chronicles of these tests: the day after the file was counted."""
FILE = mp.PatternsFile.model_validate({
    "version": "market-patterns/1", "measured_on": "2026-12-23", "since": "2024-07-01",
    "goals": {"every": {"matches": 83496, "positive": 43556}, "many": {"matches": 6550, "positive": 4078},
              "few": {"matches": 4113, "positive": 1586}},
    "btts": {"every": {"matches": 83496, "positive": 44520}, "many": {"matches": 5794, "positive": 3446},
             "few": {"matches": 2468, "positive": 1111}}})


# ── what matches like this one went on to be ───────────────────────────────────────────────

def test_the_file_of_the_repository_is_what_was_counted_and_says_it_for_two_hundred_days() -> None:
    file = mp.load()
    assert file == FILE and mp.PATTERNS_FILE.is_file() and mp.PATTERNS_FILE.parts[-3:] == ("config", "chronicle", "market_patterns.yaml")
    got = {(m, w): mp.told(m, w, on=ON_DAY) for m in mp.MARKETS for w in mp.WAYS}
    assert {k: (v.of_100, v.matches, v.usual_of_100) for k, v in got.items() if v is not None} == {
        ("goals", "many"): (62, 6550, 52), ("goals", "few"): (61, 4113, 48), ("btts", "many"): (59, 5794, 53), ("btts", "few"): (55, 2468, 47)}
    assert all(v is not None and v.since == date(2024, 7, 1) for v in got.values())
    assert mp.told("goals", "many", on=date(2027, 7, 11)) is not None and mp.told("goals", "many", on=date(2027, 7, 12)) is None, "200 days"
    assert mp.told("goals", "many", on=date(2026, 12, 22)) is None, "nor before it was counted"
    assert (mp.N, mp.MANY, mp.FEW, mp.MIN_MATCHES, mp.MAX_AGE_DAYS) == (10, 7, 3, 1000, 200)


def changed(**pattern: dict[str, int]) -> mp.PatternsFile:
    body = FILE.model_dump(mode="json")
    body["goals"].update(pattern)
    return mp.PatternsFile.model_validate(body)


def test_a_count_that_is_thin_or_points_the_other_way_is_not_told() -> None:
    assert mp.told("goals", "many", on=ON_DAY, file=changed(many={"matches": 999, "positive": 700})) is None, "under a thousand matches"
    assert mp.told("goals", "many", on=ON_DAY, file=changed(many={"matches": 6550, "positive": 3406})) is None, "52 of 100, as any match"
    assert mp.told("goals", "few", on=ON_DAY, file=changed(few={"matches": 4113, "positive": 2300})) is None, "it does not point that way"
    assert mp.told("goals", "few", on=ON_DAY, file=changed(many={"matches": 10, "positive": 9})) is not None, "the other end is its own"
    assert mp.told("cards", "many", on=ON_DAY) is None and mp.told("goals", "most", on=ON_DAY) is None
    assert mp._of_100(1, 2) == 50 and mp._of_100(119, 200) == 60 and mp._of_100(3446, 5794) == 59 and mp._of_100(0, 7) == 0


@pytest.mark.parametrize("body", [
    {"measured_on": "2024-07-01"}, {"version": "market-patterns/2"}, {"goals": {"every": {"matches": 5, "positive": 6}, "many": {"matches": 1, "positive": 1},
                                                                                 "few": {"matches": 1, "positive": 0}}}, {"extra": 1}])
def test_a_file_that_is_not_right_is_refused_whole(body: dict[str, Any], tmp_path: Path) -> None:
    whole = {**FILE.model_dump(mode="json"), **body}
    with pytest.raises(ValueError):
        mp.PatternsFile.model_validate(whole)
    path = tmp_path / "market_patterns.yaml"
    path.write_text(yaml.safe_dump(whole), encoding="utf-8")
    with pytest.raises(ValueError):
        mp.load(path)


def test_the_script_writes_the_file_it_reads_and_each_half_apart() -> None:
    rows = [{"market": m, "later": later, "way": way, "matches": n, "yes": yes}
            for m, by in (("goals", {"many": (3275, 2039), "few": (2000, 786), "rest": (36473, 18954)}),
                          ("btts", {"many": (2897, 1723), "few": (1234, 556), "rest": (37617, 19981)}))
            for way, (n, yes) in by.items() for later in (False, True)]
    found = script.counted(rows)
    assert found["goals"] == {"every": {"matches": 83496, "positive": 43558}, "many": {"matches": 6550, "positive": 4078},
                              "few": {"matches": 4000, "positive": 1572}}
    body = script.body(found, since=date(2024, 7, 1), on=date(2026, 12, 23))
    assert "yes" not in body, "YAML reads that word as a flag"
    again = mp.PatternsFile.model_validate(yaml.safe_load(body))
    assert again.goals.many == mp.Counted(matches=6550, positive=4078) and again.btts.every.matches == 83496
    lines = script.halves(rows)
    assert lines[0] == "# goals many: earlier half 3275 matches, 62.3 % yes; later half 3275 matches, 62.3 % yes" and len(lines) == 6
    assert "ROWS BETWEEN %(n)s PRECEDING AND 1 PRECEDING" in mp.MEASURE_SQL and "reg_goals_home" in mp.MEASURE_SQL, "the ten before, at 90'"
    assert script.main(["check"]) == 0


# ── the story ────────────────────────────────────────────────────────────�

def dossier(home: dict[str, Any], away: dict[str, Any]) -> dict[str, Any]:
    c = copy.deepcopy(CONTENT)
    c["dossier"] = {**(c.get("dossier") or {}), "teams": {"home": {"n": home.get("n", 10), "all": {"n": 10, **home}},
                                                         "away": {"n": away.get("n", 10), "all": {"n": 10, **away}}}}
    return c


def markets(c: dict[str, Any]) -> list[tuple[str, str, int, int]]:
    return [(f.params["market"], f.params["way"], f.params["home"], f.params["away"]) for f in story.market_facts(c)]


def test_a_market_is_a_fact_only_when_both_sides_are_at_the_same_end() -> None:
    assert markets(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9})) == [("goals", "many", 8, 7), ("btts", "many", 7, 9)]
    assert markets(dossier({"over_2_5": 3, "btts": 0}, {"over_2_5": 2, "btts": 3})) == [("goals", "few", 3, 2), ("btts", "few", 0, 3)]
    assert markets(dossier({"over_2_5": 9, "btts": 5}, {"over_2_5": 6, "btts": 5})) == [], "one side alone says nothing of a match of two"
    assert markets(dossier({"over_2_5": 8, "btts": 2}, {"over_2_5": 7, "btts": 3})) == [("goals", "many", 8, 7), ("btts", "few", 2, 3)]
    assert markets(dossier({"n": 9, "over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9})) == [], "a side with nine matches"
    assert markets(dossier({"over_2_5": 11, "btts": 7}, {"over_2_5": 7, "btts": 7})) == [("btts", "many", 7, 7)], "a count that is not one"
    assert markets(dossier({"over_2_5": True, "btts": None}, {"over_2_5": 7, "btts": 7})) == []
    assert story.market_facts({}) == [] and story.market_facts({"dossier": {"teams": {"home": {"all": {"n": 10, "over_2_5": 9}},
                                                                                      "away": {"all": {"n": 10, "over_2_5": 9}}}}}) == []
    (fact, _) = story.market_facts(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}))
    assert (fact.ref, fact.section, fact.code) == ("P:markets.goals", "markets", story.MARKET_CODE)
    assert fact.params == {"market": "goals", "way": "many", "home": 8, "away": 7, "n": 10, "home_team": "Manchester United",
                           "away_team": "Liverpool"}
    assert story.MARKET_CODE in story.CODE_ONLY and story.MARKET_CODE in un.NOT_SENT
    with_them, without = told(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 9}), results=RESULTS), told(results=RESULTS)
    assert with_them.caps == without.caps and with_them.unranked == without.unranked, "the model is asked and sent the same"


# ── the paragraph ──────────────────────────────────────────────────────────�

def seen(market: str, way: str, home: int, away: int) -> story.Fact:
    return F(f"P:markets.{market}", "markets", story.MARKET_CODE, market=market, way=way, home=home, away=away, n=10,
             home_team="Manchester United", away_team="Liverpool")


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")


GOALS_ES = ["En 8 de los últimos 10 partidos de Manchester United y en 7 de los últimos 10 de Liverpool hubo más de 2,5 goles.",
            "Desde julio de 2024, en los partidos cuyos dos equipos llegaban así, hubo más de 2,5 goles 62 de cada 100 veces (6.550 partidos); "
            "en un partido cualquiera, 52 de cada 100."]
LAST_ES = ("Son recuentos de partidos ya jugados, de cualquier competición y a los 90 minutos: no son un pronóstico de PrediGol ni dicen "
           "que una cuota tenga valor.")


def test_off_until_the_owner_says_and_no_word_turns_it_on_from_the_server(monkeypatch: pytest.MonkeyPatch) -> None:
    given = inp(facts=(*FACTS, seen("goals", "many", 8, 7)), data_at=NOW)
    monkeypatch.delenv(reading.MARKETS_SWITCH, raising=False)
    assert reading.markets_mode() == "off" and un.markets_told(given) is None
    for word in ("off", "shadow", "", "0"):
        monkeypatch.setenv(reading.MARKETS_SWITCH, word)
        assert reading.markets_mode() == "off" and un.markets_told(given) is None, word
    monkeypatch.setenv(reading.MARKETS_SWITCH, "on")
    assert reading.markets_mode() == "on" and un.markets_told(given) is not None
    listed = (Path(__file__).resolve().parents[2] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    assert reading.MARKETS_SWITCH not in listed, "its line, and its word «on», come with the owner's yes to the sample"
    plain = un.validate(un.NarrativeOut.model_validate(good()), inp(data_at=NOW))
    monkeypatch.delenv(reading.MARKETS_SWITCH)
    off = un.validate(un.NarrativeOut.model_validate(good()), given)
    assert off.content is not None and plain.content is not None and off.content["es"] == plain.content["es"], "off: the chronicle of before"


def test_the_count_is_told_with_what_such_matches_went_on_to_be_and_that_it_is_no_forecast(switched_on: None) -> None:
    said = un.markets_told(inp(facts=(*FACTS, seen("goals", "many", 8, 7)), data_at=NOW))
    assert said is not None and [x["text"] for x in said["es"]] == [*GOALS_ES, LAST_ES]
    assert [x["text"] for x in said["en"]] == [
        "8 of the last 10 matches of Manchester United and 7 of the last 10 of Liverpool had more than 2.5 goals.",
        "Since July 2024, in matches whose two sides came like that, there were more than 2.5 goals 62 times in 100 (6,550 matches); in any "
        "match, 52 in 100.",
        "These are counts of matches already played, in any competition and at 90 minutes: they are not a forecast by PrediGol and do not say "
        "that a price has value."]
    assert all(x["by"] == un.BY_CODE and x["refs"] == ["P:markets.goals"] for lang in ("es", "en") for x in said[lang])
    few = un.markets_told(inp(facts=(*FACTS, seen("goals", "few", 3, 2), seen("btts", "few", 0, 3)), data_at=NOW))
    assert few is not None and [x["text"] for x in few["es"]] == [
        "En 7 de los últimos 10 partidos de Manchester United y en 8 de los últimos 10 de Liverpool hubo menos de 2,5 goles.",
        "Desde julio de 2024, en los partidos cuyos dos equipos llegaban así, hubo menos de 2,5 goles 61 de cada 100 veces (4.113 partidos); en "
        "un partido cualquiera, 48 de cada 100.",
        "Al menos uno de los dos equipos se quedó sin marcar en 10 de los últimos 10 partidos de Manchester United y en 7 de los últimos 10 "
        "de Liverpool.",
        "Desde julio de 2024, en los partidos cuyos dos equipos llegaban así, al menos uno de los dos se quedó sin marcar 55 de cada 100 veces "
        "(2.468 partidos); en un partido cualquiera, 47 de cada 100.", LAST_ES]
    assert few["es"][-1]["refs"] == ["P:markets.goals", "P:markets.btts"], "the last sentence is of every market told"
    both = un.markets_told(inp(facts=(*FACTS, seen("btts", "many", 7, 9)), data_at=NOW))
    assert both is not None and both["en"][0]["text"] == ("Both sides scored in 7 of the last 10 matches of Manchester United and in 9 of the "
                                                          "last 10 of Liverpool.")
    assert both["es"][1]["text"].startswith("Desde julio de 2024, en los partidos cuyos dos equipos llegaban así, marcaron los dos equipos 59 de")
    assert set(un._MARKET_SEEN) == set(un._MARKET_WENT) == {(m, w) for m in mp.MARKETS for w in mp.WAYS}
    for lang in (0, 1):
        for text in (*(x[lang] for x in un._MARKET_SEEN.values()), *(x[lang] for x in un._MARKET_WENT.values()), un.MARKETS_NOT_A_FORECAST[lang]):
            assert not any(w in text.lower() for w in ("probab", "valor esperado", "apuesta", "bet ", "recomend", "recommend", "segur", "sure")), text


def test_never_the_count_alone(switched_on: None, monkeypatch: pytest.MonkeyPatch) -> None:
    given = inp(facts=(*FACTS, seen("goals", "many", 8, 7), seen("btts", "many", 7, 9)), data_at=NOW)
    whole = un.markets_told(given)
    assert whole is not None and len(whole["es"]) == 5
    real = mp.told
    monkeypatch.setattr(mp, "told", lambda market, way, **k: None if market == "goals" else real(market, way, **k))
    one = un.markets_told(given)
    assert one is not None and len(one["es"]) == 3 and "marcaron" in one["es"][0]["text"] and one["es"][-1]["refs"] == ["P:markets.btts"]
    monkeypatch.setattr(mp, "told", lambda market, way, **k: None)
    assert un.markets_told(given) is None, "a count too old or too thin: nothing of the markets"
    monkeypatch.setattr(mp, "told", real)
    late = inp(facts=(*FACTS, seen("goals", "many", 8, 7)), data_at=datetime(2027, 9, 1, tzinfo=UTC))
    assert un.markets_told(late) is None, "by the day of the chronicle's data: after 200 days it is counted again or not told"
    early = inp(facts=(*FACTS, seen("goals", "many", 8, 7)), data_at=datetime(2026, 12, 22, tzinfo=UTC))
    assert un.markets_told(early) is None, "… nor a chronicle of before the day it was counted"
    assert un.markets_told(inp(facts=(*FACTS, seen("goals", "many", 11, 7)), data_at=NOW)) is None and un.markets_told(inp(data_at=NOW)) is None
    assert un.markets_told(inp(facts=(*FACTS, seen("cards", "many", 8, 7)), data_at=NOW)) is None


def keys(v: un.Verdict, lang: str = "es") -> list[str]:
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    return [sec["key"] for sec in v.content[lang]]


def test_the_paragraph_goes_before_the_risks_and_read_back_the_chronicle_stands(switched_on: None) -> None:
    given = inp(facts=(*FACTS, seen("goals", "many", 8, 7)), data_at=NOW)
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
    bare = un.validate(un.NarrativeOut.model_validate(data), inp(facts=(*FACTS, seen("goals", "many", 8, 7)), caps=caps, data_at=NOW))
    assert keys(bare) == ["summary", "home", "away", "h2h", "markets"]
    gaps = F("P:missing", "risks", story.GAPS_CODE, gaps=["stats"])
    with_gaps = inp(facts=(*FACTS, seen("goals", "many", 8, 7), gaps), caps=caps, data_at=NOW)
    both = un.validate(un.NarrativeOut.model_validate(data), with_gaps)
    assert keys(both) == ["summary", "home", "away", "h2h", "markets", "risks"] and un.rechecked(both.content or {}, with_gaps)[0] == "stands"
    assert "markets" in get_args(NarrativeKey) and reading.MARKETS_KEY == "markets"


def test_the_codes_chronicle_and_the_paragraph_one_carry_it_too(switched_on: None) -> None:
    s = told(dossier({"over_2_5": 8, "btts": 7}, {"over_2_5": 7, "btts": 5}), results=RESULTS)
    v = basic.told(inp(facts=s.facts, caps=dict(s.caps), news=(), version=reading.BASIC_NARRATIVE_VERSION, data_at=NOW))
    assert "markets" in keys(v) and keys(v).index("markets") == len(keys(v)) - (2 if "risks" in keys(v) else 1)
    assert v4.SECTIONS.index("risks") < v4.SECTIONS.index("closing")
    content: dict[str, Any] = {"es": [{"key": k, "sentences": []} for k in ("context", "form", "h2h", "closing")],
                               "en": [{"key": "closing", "sentences": []}]}
    un._with_markets(content, {"es": [{"text": "x", "refs": ["P:markets.goals"], "by": un.BY_CODE}], "en": []}, v4.SECTIONS)
    assert [sec["key"] for sec in content["es"]] == ["context", "form", "h2h", "markets", "closing"], "before the closing, where the risks go"
    assert [sec["key"] for sec in content["en"]] == ["markets", "closing"]


# ── the API ──────────────────────────────────────────────────────────────�

def test_a_paragraph_this_contract_has_no_key_for_is_left_out_and_the_rest_is_shown() -> None:
    assert reading._known_paragraph({"key": "markets", "sentences": []}) and reading._known_paragraph({"key": "risks"})
    assert not reading._known_paragraph({"key": "closing"}) and not reading._known_paragraph({"sentences": []})
    assert reading._known_paragraph("not a mapping"), "left to the contract, which refuses it as before"
