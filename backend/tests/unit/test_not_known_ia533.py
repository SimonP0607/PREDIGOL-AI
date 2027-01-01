"""IA-533 (the owner's third axis: «qué información falta, qué no puede concluirse con fiabilidad»): what PrediGol does not have of a match is
a fact of its story, and the code says it at the end of the risks of every chronicle."""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

from fbi.api.services import reading, story
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_story import CONTENT, RESULTS, told
from .test_user_narrative import CAPS, FACTS, F, good, inp, verdict


def content(*missing: str, **changes: Any) -> dict[str, Any]:
    c = copy.deepcopy(CONTENT) | {"missing": list(missing)} | changes
    return {k: v for k, v in c.items() if v is not None}


def gaps(s: story.Story) -> list[str] | None:
    return next((list(f.params["gaps"]) for f in s.facts if f.code == story.GAPS_CODE), None)


# ── the story ────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_story_that_does_not_say_what_its_packet_lacks_names_no_gap() -> None:
    assert gaps(told()) is None and gaps(told(content())) is None, "the packet lacks nothing, and the match has news and meetings"


def test_each_gap_is_told_when_it_is_one() -> None:
    assert gaps(told(content(evidence=None))) == ["news"]
    provider_only = [e for e in CONTENT["evidence"] if e["origin"] == "provider"]
    assert gaps(told(content(evidence=provider_only))) == ["news"], "the provider's report is no news a reader is told"
    assert gaps(told(content("absences"))) is None, "the story names who is out: nothing is missing of it"
    assert gaps(told(content("absences", absences=None))) == ["absences"]
    assert gaps(told(content(absences={"checked": False, "home": {"players": []}, "away": {"players": []}}))) == ["absences"]
    assert gaps(told(content(absences={"checked": True, "home": {"players": []}, "away": {"players": []}}))) is None, "read, and nobody out"
    nobody = {"checked": True, "home": {"players": []}, "away": {"players": []}}
    assert gaps(told(content(absences=nobody, coverage={"injuries": False}))) == ["absences"], "the provider gives none in this competition"
    assert gaps(told(content(absences=nobody, coverage={"injuries": None}))) is None, "not known whether it does: nothing is claimed"
    assert gaps(told(content(coverage={"injuries": False}))) is None, "… and somebody is named out all the same"
    assert gaps(told(content(h2h=None))) == ["h2h"]
    assert gaps(told(content("standings", "stats", stakes=None))) == ["table", "stats"]
    cup = content("standings", stakes=None)
    cup["fixture"]["round"] = "Quarter-finals"
    assert gaps(told(cup)) is None, "a cup tie has no table to miss"
    assert gaps(told(content("absences", "stats", evidence=None, absences=None, h2h=None))) == ["news", "absences", "h2h", "stats"]
    (fact,) = [f for f in told(content(evidence=None)).facts if f.code == story.GAPS_CODE]
    assert (fact.ref, fact.section) == ("P:missing", "risks") and story.GAPS_CODE in story.CODE_ONLY and story.GAPS_CODE in un.NOT_SENT


def test_the_reading_hands_the_story_what_the_packet_lacks() -> None:
    import inspect

    source = inspect.getsource(reading.reading_basis)
    assert 'content["missing"] = sorted(missing)' in source and 'content["coverage"] = {"injuries": fixture.get("covers_injuries")}' in source
    assert "lc.injuries AS covers_injuries" in reading.FIXTURE_SQL


# ── the sentence ─────────────────────────────────────────────────────────────────────────────────────────────────────

def known(*what: str) -> story.Fact:
    return F("P:missing", "risks", story.GAPS_CODE, gaps=list(what))


def test_what_is_not_known_is_said_in_one_sentence() -> None:
    said = un.gaps_told(inp(facts=(*FACTS, known("news", "absences", "h2h")), news=()))
    assert said is not None and said["es"] == {
        "text": "De este partido PrediGol no tiene noticias verificadas, la lista de bajas de cada equipo ni enfrentamientos anteriores entre "
                "los dos equipos: no puede saberse quién falta.", "refs": ["P:missing"], "by": un.BY_CODE}
    assert said["en"]["text"] == ("For this match PrediGol has no verified news, no list of each side's absences and no earlier meeting of the "
                                  "two sides: who is missing cannot be known.")
    for lang in ("es", "en"):  # the owner's rule of 23-dic-2026 (UX-401): no text a reader is given puts what is missing on a provider
        for words in un.GAP_WORDS.values():
            assert "proveedor" not in words[0] and "provider" not in words[1]
        assert "proveedor" not in said[lang]["text"] and "provider" not in said[lang]["text"]
    one = un.gaps_told(inp(facts=(*FACTS, known("news"))))
    assert one is not None and (one["es"]["text"], one["en"]["text"]) == ("De este partido PrediGol no tiene noticias verificadas.",
                                                                           "For this match PrediGol has no verified news.")
    table = un.gaps_told(inp(facts=(*FACTS, known("absences", "table", "stats")), news=()))
    assert table is not None and table["es"]["text"] == ("De este partido PrediGol no tiene la lista de bajas de cada equipo, la tabla de esta "
                                                          "fase ni estadísticas de juego de sus últimos partidos.")
    assert table["en"]["text"] == ("For this match PrediGol has no list of each side's absences, no table of this stage and no match "
                                   "statistics of their latest matches.")
    assert un.gaps_told(inp()) is None and un.gaps_told(inp(facts=(*FACTS, known()))) is None


def test_who_tells_some_absences_does_not_say_it_has_none() -> None:
    """IA-647, Rangers - Dundee of 30 Dec 2026: five absences told, with their outlets, and «PrediGol no tiene la lista de bajas» after them."""
    said = un.gaps_told(inp(facts=(*FACTS, known("absences", "h2h"))))
    assert any(n.kind == "injury" for n in inp().news) and said is not None
    assert said["es"]["text"] == ("De este partido PrediGol no tiene la lista completa de bajas de cada equipo ni enfrentamientos anteriores entre los dos "
                                  "equipos.")
    assert said["en"]["text"] == "For this match PrediGol has no full list of each side's absences and no earlier meeting of the two sides."
    lineup = un.gaps_told(inp(facts=(*FACTS, known("absences")), news=tuple(replace(n, kind="lineup") for n in inp().news)))
    assert lineup is not None and lineup["es"]["text"] == "De este partido PrediGol no tiene la lista de bajas de cada equipo.", "news of who starts, of nobody missing"


def last(v: un.Verdict, lang: str = "es") -> tuple[str, dict[str, Any]]:
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    return v.content[lang][-1]["key"], v.content[lang][-1]["sentences"][-1]


def test_it_ends_the_risks_of_the_chronicle() -> None:
    v = verdict(good(), facts=(*FACTS, known("absences", "h2h")))
    key, sentence = last(v)
    assert key == "risks" and sentence["by"] == un.BY_CODE and sentence["text"].startswith("De este partido PrediGol no tiene la lista completa de bajas")
    assert v.content is not None and len(v.content["es"][-1]["sentences"]) == 4, "after the three the model wrote"
    assert last(v, "en")[1]["text"].startswith("For this match PrediGol has no full list of each side's absences")


def test_a_chronicle_with_no_risks_gets_the_paragraph() -> None:
    data = good()
    for lang in ("es", "en"):
        data[lang]["risks"] = []
    caps = {k: n for k, n in CAPS.items() if k != "risks"}
    v = verdict(data, facts=(*FACTS, known("stats")), caps=caps)
    assert v.content is not None and [sec["key"] for sec in v.content["es"]] == ["summary", "home", "away", "h2h", "risks"]
    assert last(v) == ("risks", {"text": "De este partido PrediGol no tiene estadísticas de juego de sus últimos partidos.", "refs": ["P:missing"],
                                 "by": un.BY_CODE})
    assert un.rechecked(v.content, inp(facts=(*FACTS, known("stats")), caps=caps))[0] == "stands", "read back, it is the same chronicle"
    plain = verdict(data, caps=caps)
    assert plain.content is not None and [sec["key"] for sec in plain.content["es"]][-1] == "h2h", "a match with nothing missing is as it was"


def test_the_code_s_chronicle_says_it_too() -> None:
    s = told(content("absences", evidence=None, absences=None), results=RESULTS)
    v = basic.told(inp(facts=s.facts, caps=dict(s.caps), news=(), version=reading.BASIC_NARRATIVE_VERSION))
    key, sentence = last(v)
    assert key == "risks" and sentence["text"] == ("De este partido PrediGol no tiene noticias verificadas ni la lista de bajas de cada equipo: no "
                                                    "puede saberse quién falta.")
