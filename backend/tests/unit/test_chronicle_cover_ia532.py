"""IA-532 (the owner's third axis, 6.1 level C and 6.2): a match in which a side lacks its last results has a brief chronicle that says so,
only one with nothing to check stays «información insuficiente» - with its reason -, an answer with a key too many is still an answer, and the
coverage is counted by level and by how early the chronicle was there."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.api.services import chronicle_coverage as coverage
from fbi.api.services import reading, story
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_story import CONTENT, LIV, MU, RESULTS, result, told
from .test_user_narrative import good, inp

HOME_ONLY = [r for r in RESULTS if r.side == "home"]


# ── the story ────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_thin_story_says_what_is_not_known_and_has_a_brief_plan() -> None:
    s = told(results=[*HOME_ONLY, result("away", 1)])
    assert s.thin and dict(s.caps) == {} and s.insufficient is None
    assert dict(s.brief) == {"summary": 2, "home": 3, "away": 3, "h2h": 2}
    (missing,) = [f for f in s.facts if f.code == story.UNKNOWN_CODE]
    assert (missing.ref, missing.section, dict(missing.params)) == ("P:results.away", "away", {"side": "away", "team": LIV, "known": 1})
    assert story.UNKNOWN_CODE in story.CODE_ONLY, "no model is sent it"


def test_a_whole_story_is_what_it_was() -> None:
    s = told()
    assert not s.thin and not s.brief and s.insufficient is None and not any(f.code == story.UNKNOWN_CODE for f in s.facts)


def test_a_thin_story_with_nothing_to_check_is_insufficient_and_says_why() -> None:
    bare: dict[str, Any] = {"fixture": copy.deepcopy(CONTENT["fixture"])}
    s = story.story_facts(bare, [], ())
    assert s.thin and not s.brief and s.insufficient == "nothing_to_check"
    assert story.story_facts({}, [], ()).insufficient == "no_match_intro"
    assert story.story_facts(bare, [result("home", 1)], ()).brief, "one result of one side is something to check"


# ── the brief chronicle ──────────────────────────────────────────────────────────────────────────────────────────────

def brief(results: list[story.Result], *, away_known: bool = True) -> un.NarrativeInput:
    content = copy.deepcopy(CONTENT)
    if not away_known:  # nothing of the away side but its name: a club of a league PrediGol does not follow
        for block in ("form", "absences", "stakes"):
            del content[block]["away"]
    s = told(content, results=results)
    return inp(facts=s.facts, caps=dict(s.brief), news=(), version=reading.BASIC_NARRATIVE_VERSION)


def sentences(v: un.Verdict, section: str, lang: str = "es") -> list[tuple[str, str | None]]:
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    return [(x["text"], x.get("by")) for sec in v.content[lang] if sec["key"] == section for x in sec["sentences"]]


def test_the_brief_chronicle_tells_what_is_known_and_what_is_not() -> None:
    v = basic.told(brief([*HOME_ONLY, result("away", 1, gf=0, ga=0, venue="away")], away_known=False))
    assert v.content is not None and v.content["level"] == "basic" and v.content["basic"]["brief"] is True
    away = sentences(v, "away")
    assert away[-1] == ("Es el único resultado reciente de Liverpool que tiene PrediGol: no alcanza para decir cómo llega.", un.BY_CODE)
    assert any("0-0" in text for text, by in away[:-1] if by is None), "the one result it has is told"
    assert sentences(v, "away", "en")[-1][0] == "It is the only recent result of Liverpool that PrediGol has: not enough to tell how it arrives."
    assert all(by is None for _, by in sentences(v, "home")), "nothing is missing of the side with its results"


def test_a_side_with_no_result_has_a_paragraph_of_what_is_not_known() -> None:
    assert not basic.unknown(brief(HOME_ONLY)), "a side whose form the packet counted is told by it"
    v = basic.told(brief(HOME_ONLY, away_known=False))
    assert sentences(v, "away") == [("PrediGol no tiene resultados recientes de Liverpool en las competiciones que sigue: no puede decirse cómo llega.",
                                     un.BY_CODE)]
    assert [sec["key"] for sec in (v.content or {})["es"]] == ["summary", "home", "away", "h2h"]
    assert sentences(v, "home")[0][0].startswith(MU)


def test_a_whole_story_s_basic_chronicle_is_not_brief() -> None:
    s = told()
    v = basic.told(inp(facts=s.facts, caps=dict(s.caps), news=(), version=reading.BASIC_NARRATIVE_VERSION))
    assert v.content is not None and "brief" not in v.content["basic"]
    assert not any("no tiene resultados" in x["text"] for sec in v.content["es"] for x in sec["sentences"])


# ── a key too many ───────────────────────────────────────────────────────────────────────────────────────────────────

def test_an_answer_with_a_key_nobody_reads_is_the_answer_without_it() -> None:
    data = good()
    data["en"]["en_placeholder"] = []
    data["en"]["es"] = copy.deepcopy(data["es"])
    data["en"]["es"]["note"] = "a key inside a key that goes too"
    data["news"][0]["claim_es"] = "Lisandro Martínez es baja."
    data["news"][1]["headline_en_check"] = True
    data["es"]["home"][0]["note"] = "x"
    with pytest.raises(ValidationError) as refused:
        un.NarrativeOut.model_validate(data)
    before = copy.deepcopy(data)
    out = un.without_extra_keys(un.NarrativeOut, data, refused.value)
    assert out is not None and out.model_dump() == un.NarrativeOut.model_validate(good()).model_dump() and data == before
    assert un.validate(out, inp()).ok


def test_what_the_contract_asks_for_is_still_asked() -> None:
    data = good()
    data["en"]["en_placeholder"] = []
    del data["en"]["home"]
    with pytest.raises(ValidationError) as refused:
        un.NarrativeOut.model_validate(data)
    assert un.without_extra_keys(un.NarrativeOut, data, refused.value) is None, "a key missing is not a key too many"


# ── the coverage ─────────────────────────────────────────────────────────────────────────────────────────────────────

def row(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"competition": "Primera A", "country": "Colombia", "packet": True, "told": None, "refused": False, "invalid": False,
                            "results": 2, "cost_usd": 0.0, "basic": False, "press": None, "model_hours": None, "any_hours": None}
    return base | changes


def test_each_match_has_one_level() -> None:
    assert coverage.level(row(told=True, press=True)) == "advanced"
    assert coverage.level(row(told=True, press=False)) == "contextual"
    assert coverage.level(row(refused=True, basic=True)) == "basic"
    assert coverage.level(row(results=1, basic=True)) == "basic", "IA-532: a thin story with its brief chronicle"
    assert coverage.level(row(results=0)) == "insufficient"
    assert coverage.level(row(refused=True)) == "none" and coverage.level(row(packet=False)) == "none"


def test_a_day_is_counted_by_level_and_by_how_early() -> None:
    day = coverage.summary([row(told=True, press=True, model_hours=9.0, any_hours=30.0), row(told=True, press=False, model_hours=2.5, any_hours=2.5),
                            row(told=True, press=True, model_hours=7.0, any_hours=26.0), row(refused=True, basic=True, any_hours=40.0),
                            row(results=0), row(refused=True)])
    assert day["levels"] == {"advanced": 2, "contextual": 1, "basic": 1, "insufficient": 1, "none": 1}
    assert day["ready"] == {"model_median_hours": 7.0, "model_under_3h": 1, "any_24h": 3}
    assert sum(day["levels"].values()) == day["eligible"]
    said = coverage.line(day)
    assert "Por nivel: avanzada 2, contextual 1, básica 1, información insuficiente 1, sin crónica 1." in said
    assert "La del modelo, 7 h antes (mediana), 1 con menos de 3 h; con alguna crónica 24 h antes, 3." in said
    assert coverage.summary([])["ready"] == {"model_median_hours": None, "model_under_3h": 0, "any_24h": 0}
