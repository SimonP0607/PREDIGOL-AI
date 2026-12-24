"""IA-540 (the owner's fourth axis, «redacción más humana, futbolística y atractiva», 23-dic-2026): the readers' chronicle in the
voice - the same story and the same checks, told in the words football is told with. What changes is what the model is told and sent
(the instruction's style, a side's goals as totals, three results a side, no expected goals) and what the code writes itself (a
side's chances, in plain words); the chronicle written so says it in its row, and one that is not is what it always was."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from fbi.api.services import reading, story
from fbi.narrative import job as un
from fbi.narrative import v4

from .test_user_narrative import FACTS, LIV, MU, F, S, good, inp


def xg(side: str, team: str, made: float, allowed: float, n: int = 10) -> story.Fact:
    return F(f"P:dossier.teams.{side}", side, "xg", side=side, team=team, xg_for=made, xg_against=allowed, n=n)


def results(side: str, team: str, many: int) -> list[story.Fact]:
    return [F(f"P:results.{side}.{i}", side, "result", side=side, team=team, order=i, opponent=f"Rival {i}", venue="home",
              goals_for=2, goals_against=1, outcome="W") for i in range(1, many + 1)]


# ── the instruction ──────────────────────────────────────────────────────────

def test_the_voice_is_the_readers_instruction_but_for_its_style_and_the_facts_it_explains() -> None:
    now, voice = un.SYSTEM, un.SYSTEM_VOICE
    assert "WORDS OF FOOTBALL" in voice and "WORDS OF FOOTBALL" not in now and un.V3.system == now, "the readers' instruction is what it was"
    assert un.VOICE_LEAD[0] in now and un.VOICE_LEAD[1] in voice and un.VOICE_LEAD[0] not in voice
    head = now.replace(un.VOICE_LEAD[0], un.VOICE_LEAD[1])
    assert voice[:voice.index("STYLE. ")] == head[:head.index("STYLE. ")], "the input, the sections and their order: the same"
    tail_now, tail_voice = now[now.index("RUNS AND MOTIVES."):], voice[voice.index("RUNS AND MOTIVES."):]
    changed = [(a, b) for a, b in zip(tail_now.split("\n"), tail_voice.split("\n"), strict=True) if a != b]
    assert [a.partition(":")[0] for a, _ in changed] == [f"- {code}" for code in ("form", "venue_record", "xg", "h2h")], \
        "every rule after the style is the readers' own; four codes are explained in the voice's words"
    assert set(un.VOICE_GLOSSARY) == {"form", "xg", "h2h", "venue_record"} and "(not sent)" in un.VOICE_GLOSSARY["xg"]
    for word in ("compromiso", "encuentro", "conjunto", "tantos", "encajar", "se impuso", "cayó", "firmó tablas", "Por su parte"):
        assert word in un.VOICE_STYLE, word
    for never in ("goles esperados", "xG", "puntos por partido"):
        assert f"«{never}»" in un.VOICE_STYLE, never
    assert replace(un.V3, system=un.SYSTEM_VOICE, extra=un.voice_check) == un.V3_VOICE, "the same version, schema, paragraphs and checks"
    assert un.V3_VOICE.version == un.VERSION and v4.SYSTEM.count("WORDS OF FOOTBALL") == 0, "the paragraph chronicle is not touched"


# ── what the model is sent ───────────────────────────────────────────────────────

def test_the_story_is_the_same_and_an_input_that_is_not_the_voices_has_the_identity_it_always_had() -> None:
    plain = inp()
    voice = un.voiced(plain)
    assert voice.voice and not plain.voice and voice.story_hash == plain.story_hash and voice.version == plain.version
    assert voice.hash != plain.hash and voice.told != plain.told, "written again, once, when the voice is turned on"
    body = {k: v for k, v in plain.body(spelled=False).items() if k != "translate"}
    as_before = hashlib.sha256(json.dumps({"v": plain.version, "story": plain.story_hash, "body": body}, sort_keys=True,
                                          ensure_ascii=False, default=str).encode()).hexdigest()
    assert plain.hash == as_before, "no chronicle a reader is shown today is written again for this"
    told = {k: v for k, v in plain.body().items() if k != "translate"}
    assert plain.told == hashlib.sha256(json.dumps({"v": plain.version, "told": told}, sort_keys=True, ensure_ascii=False,
                                                   default=str).encode()).hexdigest()
    assert un.voiced(plain).hash == voice.hash, "the same match, the same voice input"


def test_a_sides_goals_are_sent_as_the_totals_they_are_and_its_points_a_match_are_not() -> None:
    form = F("P:form.home", "home", "form", side="home", team=MU, sequence="WWDLWL", n=6, wins=3, draws=1, losses=2, ppg=1.67,
             goals_for=1.83, goals_against=1.17)
    (sent,) = [f for f in un.voiced(inp(facts=(*FACTS, form))).facts if f.ref == "P:form.home" and f.params.get("n") == 6]
    assert sent.params == {"side": "home", "team": MU, "sequence": "WWDLWL", "n": 6, "wins": 3, "draws": 1, "losses": 2,
                           "goals_scored": 11, "goals_conceded": 7}
    odd = replace(form, params={**form.params, "goals_for": 1.8})
    (kept,) = un.voiced(inp(facts=(odd,))).facts
    assert "ppg" not in kept.params and (kept.params["goals_for"], kept.params["goals_against"]) == (1.8, 1.17), \
        "a rate that is of no whole number stays a rate: a total is never rounded into one"
    assert "goals_scored" not in kept.params


def test_the_model_is_given_three_results_a_side_and_is_not_sent_the_expected_goals() -> None:
    facts = (*FACTS, *results("home", MU, 5), *results("away", LIV, 4), xg("home", MU, 1.73, 1.23))
    plain = inp(facts=facts)
    voice = un.voiced(plain)
    assert [f.ref for f in voice.facts if f.code == "result" and f.params.get("opponent", "").startswith("Rival")] == [
        "P:results.home.1", "P:results.home.2", "P:results.home.3", "P:results.away.1", "P:results.away.2", "P:results.away.3"]
    assert un.VOICE_RESULTS == v4.RESULTS_PER_SIDE == 3
    sent = lambda i: {f["code"] for f in i.body()["facts"]}  # noqa: E731
    assert "xg" in sent(plain) and "xg" not in sent(voice) and "xg" in {f.code for f in voice.facts}, \
        "a fact of the story still, for the code to tell: only the model is not sent it"
    assert voice.not_sent == plain.not_sent | un.VOICE_NOT_SENT == plain.not_sent | {"xg"}


def test_the_lead_is_one_sentence_opened_as_the_match_says_and_the_risks_only_what_no_other_paragraph_tells() -> None:
    assert un.voiced(inp()).caps == {**inp().caps, "summary": 1}, "the test story has news that are only probable and a rumour: risks stay"
    derby = F("P:dossier.context", "summary", "match_kind", kind="derby")
    assert un.voiced(inp(facts=(*FACTS, derby))).caps["summary"] == 2, "the name of a derby is the lead's to tell"
    quiet = inp(news=(), facts=tuple(f for f in FACTS if f.code != "absence"))
    assert "risks" in quiet.caps and "risks" not in un.voiced(quiet).caps, "a run is told in its side's paragraph, once"
    out = inp(news=(), facts=tuple(f for f in FACTS if f.params.get("status") != "doubtful"))
    assert any(f.code == "absence" and f.params.get("status") == "out" for f in out.facts) and "risks" not in un.voiced(out).caps, \
        "a player who is out is told in his side's paragraph"
    assert any(f.params.get("status") == "doubtful" for f in FACTS) and un.voiced(inp(news=())).caps["risks"] == inp().caps["risks"], \
        "a doubt is the risks' to tell"
    openings = [next(f.params["lead_opening"] for f in un.voiced(inp(fixture_id=n)).facts if f.code == "match_intro") for n in (6, 7, 8)]
    assert openings == ["host", "visitor", "both"] == list(un._VOICE_OPENINGS), "by the match: the same match always opens the same way"
    assert all("lead_opening" not in f.params for f in inp().facts)


# ── what the code writes ─────────────────────────────────────────────────────────

def test_a_sides_chances_are_told_by_the_code_in_plain_words_with_their_reading() -> None:
    assert un.chances_told(xg("home", "Avellino", 1.73, 1.23)) == (
        "Avellino genera más de lo que concede: crea ocasiones para 1,73 goles por partido y permite a sus rivales ocasiones para 1,23, "
        "en 10 partidos recientes.",
        "Avellino create more than they allow: they create chances worth 1.73 goals a match and allow their opponents chances worth 1.23, "
        "over 10 recent matches.")
    es = [(un.chances_told(xg("away", "Burnley", a, b)) or ("", ""))[0].partition(":")[0] for a, b in ((1.65, 2.25), (1.4, 1.5), (1.5, 1.25))]
    assert es == ["Burnley concede más de lo que genera", "Burnley genera y concede casi lo mismo", "Burnley genera más de lo que concede"]
    assert un.CHANCES_APART == 0.25
    assert (un.chances_told(xg("home", MU, 2.0, 1.0, n=8)) or ("", ""))[0].endswith("ocasiones para 2 goles por partido y permite a sus "
                                                                                 "rivales ocasiones para 1, en 8 partidos recientes.")
    for bad in (xg("home", "", 1.5, 1.2), xg("home", MU, -1.0, 1.2), xg("home", MU, 1.5, 1.2, n=0),
                F("P:x", "home", "xg", side="home", team=MU, xg_for=None, xg_against=1.2, n=10),
                F("P:x", "home", "form", side="home", team=MU, xg_for=1.5, xg_against=1.2, n=10)):
        assert un.chances_told(bad) is None
    words = " ".join(un._CHANCES + tuple(w for pair in un._CHANCES_READ for w in pair)).lower()
    assert not any(w in words for w in ("esperados", "xg", "expected", "probab", "promedio"))


def test_the_chances_end_the_sides_paragraph_only_in_the_voice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reading.MARKETS_SWITCH, raising=False)
    facts = (*FACTS, xg("home", MU, 1.73, 1.23), xg("away", LIV, 1.4, 1.5))
    plain, voice = inp(facts=facts), un.voiced(inp(facts=facts))
    assert un.side_told(plain) == {"home": {"es": [], "en": []}, "away": {"es": [], "en": []}}
    told = un.side_told(voice)
    assert [x["text"].partition(":")[0] for x in told["home"]["es"]] == [f"{MU} genera más de lo que concede"]
    assert told["away"]["en"] == [{"text": f"{LIV} create and allow about the same: they create chances worth 1.4 goals a match and allow "
                                           "their opponents chances worth 1.5, over 10 recent matches.",
                                   "refs": ["P:dossier.teams.away"], "by": un.BY_CODE}]
    v = un.validate(un.NarrativeOut.model_validate(good()), voice, extra=un.voice_check)
    assert v.ok and v.content is not None, [p.as_json() for p in v.problems]
    home = next(sec for sec in v.content["es"] if sec["key"] == "home")
    assert home["sentences"][-1]["by"] == un.BY_CODE and home["sentences"][-1]["text"].startswith(f"{MU} genera más de lo que concede")
    assert v.content[un.VOICE_MARK] == un.VOICE, "a chronicle written in the voice says so in its row"
    before = un.validate(un.NarrativeOut.model_validate(good()), plain)
    assert before.ok and before.content is not None and un.VOICE_MARK not in before.content


# ── the voice's own checks ────────────────────────────────────────────────────────

def test_a_technical_word_an_older_result_told_as_the_latest_and_a_rout_that_was_none_are_refused() -> None:
    facts = (*FACTS, *results("home", MU, 3),
             F("P:results.away.1", "away", "result", side="away", team=LIV, order=1, opponent="Mainz", venue="home", goals_for=4,
               goals_against=0, outcome="W"),
             F("P:h2h.meeting.9", "h2h", "h2h_meeting", goals_home=5, goals_away=1))
    voice = un.voiced(inp(facts=facts))

    def why(text: str, *refs: str, lang: str = "es") -> str | None:
        return un.voice_check(un.SentenceOut(**S(text, *refs)), lang, "home", voice)

    assert why("Genera 1,8 goles esperados por partido.", "P:form.home") is not None and why("Su xG es alto.", "P:form.home") is not None
    assert why("They average 1.9 points per game.", "P:form.home", lang="en") is not None
    assert why("Suma dos victorias y un empate, con seis tantos a favor.", "P:form.home") is None
    assert why("Viene de imponerse 2-1 al Rival 1.", "P:results.home.1") is None
    assert why("Viene de imponerse 2-1 al Rival 2.", "P:results.home.2") == (
        "«viene de» / \"comes off\" is said only of the latest result (order 1): this sentence cites an older one")
    assert why("Llega tras vencer 2-1 al Rival 1; antes se impuso 2-1 al Rival 2.", "P:results.home.1", "P:results.home.2") is None
    assert why("They come off a 2-1 win over Rival 3.", "P:results.home.3", lang="en") is not None
    assert why("Llega con dos victorias seguidas.", "P:form.home") is None, "«llega con» is no «llega tras»"
    assert why("Goleó 2-1 al Rival 1.", "P:results.home.1") == "«goleo» of a match won by fewer than 3 goals: say «venció», «se impuso» / \"beat\""
    assert why("Goleó 4-0 al Mainz.", "P:results.away.1") is None and why("They thrashed Mainz 4-0.", "P:results.away.1", lang="en") is None
    assert why("La última goleada entre ambos fue un 5-1.", "P:h2h.meeting.9") is None
    assert why("Una goleada marcó su racha.", "P:form.home") is not None, "no result is cited: nothing says it was one"
    assert un.ROUT_BY == 3


# ── the switch ───────────────────────────────────────────────────────────────

def test_off_without_its_word_and_without_a_line_until_the_owner_has_read_the_sample(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reading.VOICE_SWITCH, raising=False)
    assert reading.VOICE_SWITCH == "FBI_NARRATIVE_VOICE" and reading.voice_mode() == "off"
    for word in ("off", "shadow", "", "0", "lab"):
        monkeypatch.setenv(reading.VOICE_SWITCH, word)
        assert reading.voice_mode() == "off", word
    monkeypatch.setenv(reading.VOICE_SWITCH, "on")
    assert reading.voice_mode() == "on"
    listed = (Path(__file__).resolve().parents[2] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    assert reading.VOICE_SWITCH not in listed, "a word that is not approved yet is no line of the list: the owner reads the sample first"


def test_a_chronicle_written_in_the_voice_is_judged_again_as_what_it_is() -> None:
    facts = (*FACTS, xg("home", MU, 1.73, 1.23))
    plain = inp(facts=facts)
    voice = un.voiced(plain)
    written = un.validate(un.NarrativeOut.model_validate(good()), voice, extra=un.voice_check)
    assert written.ok and written.content is not None
    assert un.rechecked(written.content, voice)[0] == "stands"
    state, verdict = un.rechecked(written.content, plain)
    assert state == "rechecked" and verdict is not None and verdict.content is not None and un.VOICE_MARK not in verdict.content, \
        "judged against the input that is not the voice's it would lose what the code wrote for the voice: ``recheck`` gives it its own"
    data: dict[str, Any] = good()
    data["es"]["home"][0] = S("Viene de golear 2-1 con unos goles esperados altos.", *data["es"]["home"][0]["refs"])
    assert not un.validate(un.NarrativeOut.model_validate(data), voice, extra=un.voice_check).ok
