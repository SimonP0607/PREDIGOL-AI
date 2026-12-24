"""IA-551 (the owner's fourth axis, «redacción más humana, futbolística y atractiva»: the names): THE MODEL NAMES A COMPETITION AS THE PAGE
DOES. IA-549 gave the code's chronicle the page's names; the model went on telling the provider's. Read in production on the first day
of the voice (24-dic-2026): «Ceramica Cleopatra recibe a Al Ahly en la Premier League, en la jornada 12» - Egypt's - and, of Al Ahly in
its own paragraph, «Por su parte, en sus seis últimos compromisos tiene cinco victorias y una derrota».

The voice's model is given the name where it is not the provider's, its lead is refused when it tells the bare one, and «Por su parte»
opens the away side's paragraph and nothing else of a side's own."""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

from fbi.api.services import competition_words as words
from fbi.api.services import story
from fbi.narrative import job as un

from .test_user_narrative import FACTS, LIV, MU, F, S, good, inp

EGYPT, SCOTLAND, EMIRATES = "Egypt", "Scotland", "United-Arab-Emirates"


def intro(competition: str) -> story.Fact:
    return F("P:fixture", "summary", "match_intro", competition=competition, round="Regular Season - 12", neutral=None)


def result(competition: str, order: int = 1) -> story.Fact:
    return F(f"P:results.home.{order}", "home", "result", side="home", team=MU, opponent="Fulham", venue="home", goals_for=2,
             goals_against=1, outcome="W", competition=competition, order=order)


def meeting(competition: str) -> story.Fact:
    return F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=1, goals_away=2, winner="away", home_was="home",
             months_ago=8, competition=competition, after_extra_time=None)


def sent(narrative: un.NarrativeInput, ref: str) -> dict[str, Any]:
    (fact,) = [f for f in narrative.body()["facts"] if f["ref"] == ref]
    return dict(fact["params"])


# ── the page's own name, as a sentence says it ─────────────────────────────────────────────────

def test_the_pages_own_name_is_said_with_its_article_and_without_the_country_a_shared_name_goes_with() -> None:
    assert words.called("FA Cup", SCOTLAND) == ("la Copa de Escocia", "Scottish Cup")
    assert words.called("Division 1", EMIRATES) == ("la Segunda División", "First Division League")
    assert words.told("Division 1", EMIRATES) == ("Segunda División de EAU", "First Division League (UAE)"), "the lead says of where"
    assert words.called("Emperor Cup", "Japan") == ("la Copa del Emperador", "Emperor's Cup")
    assert words.called("UEFA Europa Conference League", None) == ("la UEFA Conference League", "UEFA Conference League")
    assert words.called("Friendlies Clubs", None) == ("los Amistosos de clubes", "Club friendlies")
    assert words.called("World Cup - Qualification Europe", None) == ("las Eliminatorias al Mundial de Europa",
                                                                      "World Cup qualifying (Europe)")
    assert words.called("Premier League", EGYPT) is None and words.called("Serie A", "Italy") is None, "the provider's name is its name"
    assert words.called("FA Cup", None) is None and words.called("Cup", None) is None, "a country's cup, and nobody said which country"
    for name, country in (("Premier League", EGYPT), ("FA Cup", SCOTLAND), ("EFL Trophy", "England"), ("La Liga", "Spain")):
        assert words.said(name, country) == (words._with_article(words.told(name, country)[0]), words.told(name, country)[1])


# ── what the model is sent ───────────────────────────────────────────────────────────────

def test_the_lead_is_given_the_name_only_where_it_is_not_the_providers() -> None:
    egypt = un.competition_named(intro("Premier League"), "Premier League", EGYPT)
    assert egypt == {"competition_es": "la Premier League de Egipto", "competition_en": "Premier League (Egypt)"}
    assert un.competition_named(intro("Emperor Cup"), "Emperor Cup", "Japan") == {
        "competition_es": "la Copa del Emperador", "competition_en": "Emperor's Cup"}
    assert un.competition_named(intro("Division 1"), "Division 1", EMIRATES) == {
        "competition_es": "la Segunda División de EAU", "competition_en": "First Division League (UAE)"}
    assert un.competition_named(intro("Championship"), "Championship", SCOTLAND)["competition_es"] == "la Championship de Escocia"
    for name, country in (("Premier League", "England"), ("Championship", "England"), ("Serie A", "Italy"), ("Thai League 1", "Thailand"),
                          ("Premier League", None), ("", EGYPT)):
        assert un.competition_named(intro(name), name, country) == {}, (name, country)
    for friendly in ("Friendlies", "Friendlies Clubs"):
        assert words.told(friendly, "World")[0].startswith("Amistosos") and un.competition_named(intro(friendly), friendly, "World") == {}, \
            "a friendly is no competition to name: «juegan un amistoso», not «en los Amistosos de clubes»"
        assert un.competition_named(result(friendly), "Premier League", "England") == {} == un.competition_named(result(friendly), friendly, "World")


def test_a_past_match_is_given_the_pages_name_of_todays_competition_or_of_a_tournament_of_no_country() -> None:
    cup = {"competition_es": "la Copa de Escocia", "competition_en": "Scottish Cup"}
    assert un.competition_named(result("FA Cup"), "FA Cup", SCOTLAND) == cup, "a result of today's competition"
    assert un.competition_named(meeting("FA Cup"), "FA Cup", SCOTLAND) == cup
    assert un.competition_named(result("FA Cup"), "Championship", SCOTLAND) == {}, \
        "another competition: the fact does not say of which country, and a Welsh club in England plays two cups"
    assert un.competition_named(result("Premier League"), "Premier League", EGYPT) == {}, \
        "today's league keeps its name in a paragraph: the lead already said of where"
    europe = {"competition_es": "la UEFA Conference League", "competition_en": "UEFA Conference League"}
    assert un.competition_named(result("UEFA Europa Conference League"), "Championship", SCOTLAND) == europe
    assert un.competition_named(result("UEFA Champions League"), "Premier League", "England") == {}, "the page calls it as the provider"
    form = F("P:form.home", "home", "form", side="home", team=MU, n=5, competition="FA Cup")
    assert un.competition_named(form, "FA Cup", SCOTLAND) == {} and {"result", "h2h_meeting"} == un.COMPETITION_OF
    assert un.competition_named(F("P:results.home.1", "home", "result", competition=None), "FA Cup", SCOTLAND) == {}


def test_only_the_voice_is_sent_the_name_and_a_match_told_by_the_providers_name_is_the_input_it_was() -> None:
    facts = (intro("FA Cup"), *FACTS[1:5], result("FA Cup"), result("Championship", 2), meeting("FA Cup"))
    plain = inp(facts=facts, competition="FA Cup", country=SCOTLAND)
    voice = un.voiced(plain)
    assert sent(voice, "P:fixture")["competition_es"] == "la Copa de Escocia" and sent(voice, "P:fixture")["competition"] == "FA Cup"
    assert sent(voice, "P:results.home.1")["competition_en"] == "Scottish Cup" and "competition_es" not in sent(voice, "P:results.home.2")
    assert sent(voice, "P:h2h.meeting.1")["competition_es"] == "la Copa de Escocia"
    for ref in ("P:fixture", "P:results.home.1", "P:h2h.meeting.1"):
        assert "competition_es" not in sent(plain, ref), "an input that is not the voice's is sent what it was"
    assert all("competition_es" not in f["params"] for f in voice.body(spelled=False)["facts"]), "words for the model: not the story"
    assert voice.hash == replace(voice, country=None).hash, "the identity of the story does not read the country"
    assert voice.told != replace(voice, country=None).told, "the model is told another name: asked again when the story changes"
    england = un.voiced(inp())  # the Premier League, England's
    assert all("competition_es" not in f["params"] for f in england.body()["facts"])
    assert england.told == replace(england, country="England").told, "the same to the model: its chronicle is carried"


def test_the_voices_instruction_says_how_and_the_readers_and_the_paragraph_chronicles_do_not() -> None:
    assert set(un.VOICE_COMPETITION) == {"match_intro", "result", "h2h_meeting"} <= set(un.VOICE_GLOSSARY)
    for code, (old, new) in un.VOICE_COMPETITION.items():
        assert un.GLOSSARY[code].count(old) == 1 and un.VOICE_GLOSSARY[code] == un.GLOSSARY[code].replace(old, new), code
        assert "[competition_es] / [competition_en]" in un.VOICE_GLOSSARY[code] and "[competition]" in un.VOICE_GLOSSARY[code], code
        assert f"- {code}: {un.VOICE_GLOSSARY[code]}" in un.SYSTEM_VOICE and f"- {code}: {un.GLOSSARY[code]}" in un.SYSTEM, code
    assert "competition_es" not in un.SYSTEM and un.V3.system == un.SYSTEM, "the readers' instruction without the voice is what it was"
    assert "named ONLY as they give it" in un.VOICE_GLOSSARY["match_intro"]


# ── the lead that tells the bare name ────────────────────────────────────────────────────────

def test_a_lead_that_tells_the_bare_name_is_refused_and_one_that_tells_it_as_given_is_not() -> None:
    egypt = un.voiced(inp(country=EGYPT))

    def why(text: str, narrative: un.NarrativeInput = egypt, lang: str = "es", section: str = "summary") -> str | None:
        return un.voice_written(un.SentenceOut(**S(text, "P:fixture")), lang, section, narrative)

    refused = why("Manchester United recibe al Liverpool en la Premier League, en la jornada 12.")
    assert refused == ("names the competition by the bare «Premier League», a name other competitions share: name it as "
                       "[competition_es] gives it - «la Premier League de Egipto»")
    assert why("Manchester United recibe al Liverpool en la jornada 12 de la Premier League de Egipto.") is None
    assert why("El Liverpool visita al Manchester United en la PREMIER LEAGUE DE EGIPTO.") is None, "read without case nor accents"
    assert why("Manchester United recibe al Liverpool en la jornada 12.") is None, "it names none: nothing wrong is told"
    assert why("Manchester United host Liverpool on matchday 12 of the Premier League (Egypt).", lang="en") is None
    english = why("Manchester United host Liverpool on matchday 12 of the Egyptian Premier League.", lang="en")
    assert english is not None and english.endswith("[competition_en] gives it - «Premier League (Egypt)»")
    assert why("Viene de ganar 2-1 al Fulham en la Premier League.", section="home") is None, "a paragraph: the lead said of where"
    assert why("Manchester United recibe al Liverpool en la jornada 12 de la Premier League.", un.voiced(inp(country="England"))) is None
    assert why("Manchester United recibe al Liverpool en la jornada 12 de la Premier League.", un.voiced(inp())) is None, \
        "no country is known: nothing to tell it by"

    cup = un.voiced(inp(competition="FA Cup", country=SCOTLAND, facts=(intro("FA Cup"), *FACTS[1:])))
    assert why("Manchester United recibe al Liverpool en la quinta ronda de la FA Cup.", cup) is not None
    assert why("Manchester United recibe al Liverpool en la quinta ronda de la Copa de Escocia.", cup) is None
    emirates = un.voiced(inp(competition="Division 1", country=EMIRATES, facts=(intro("Division 1"), *FACTS[1:])))
    assert why("Manchester United recibe al Liverpool en la jornada 15 de la Division 1.", emirates) is not None
    assert why("Manchester United recibe al Liverpool en la jornada 15 de la Segunda División de EAU.", emirates) is None
    assert why("Manchester United recibe al Liverpool en la jornada 15 de la Subdivision 12.", emirates) is None, "a whole name only"


def test_the_codes_own_lead_passes_the_check_it_is_judged_with() -> None:
    from fbi.narrative import basic

    for competition, country in (("Premier League", EGYPT), ("Division 1", EMIRATES), ("Championship", SCOTLAND), ("FA Cup", SCOTLAND),
                                 ("Premier League", "England")):
        narrative = un.voiced(inp(competition=competition, country=country, facts=(intro(competition), *FACTS[1:])))
        lead = basic._intro(narrative, narrative.facts)
        assert lead is not None, competition
        assert words.told(competition, country)[0] in lead[0], lead[0]
        for lang, text in (("es", lead[0]), ("en", lead[1])):
            assert un.voice_written(un.SentenceOut(**S(text, "P:fixture")), lang, "summary", narrative) is None, (competition, text)


# ── a lead of one sentence ───────────────────────────────────────────────────────────────────

def test_a_derby_has_a_lead_of_one_sentence_and_its_name_is_added_when_the_lead_does_not_say_it() -> None:
    derby = F("P:dossier.context", "summary", "match_kind", kind="derby", rivalry_es="un derbi de Lanarkshire",
              rivalry_en="a Lanarkshire derby")
    voice = un.voiced(inp(facts=(*FACTS, derby)))
    assert voice.caps["summary"] == 1 and inp(facts=(*FACTS, derby)).caps["summary"] == 2, "the voice only: the story's own limit stays"
    assert "A second sentence ONLY for the first leg's score" in un.SYSTEM_VOICE and "in that ONE sentence" in un.VOICE_STYLE
    two = copy.deepcopy(good())
    two["es"]["summary"].append(S("Es el penúltimo enfrentamiento entre ambos en nuestros registros.", "P:h2h"))
    two["en"]["summary"].append(S("It is the eighth-to-last meeting between them in our records.", "P:h2h"))
    refused = un.validate(un.normalize_voice(un.NarrativeOut.model_validate(two)), voice, extra=un.V3_VOICE.extra)
    assert any(p.why == "2 sentences (at most 1)" for p in refused.problems), [p.why for p in refused.problems]
    kept = un.still_kept(un.normalize_voice(un.NarrativeOut.model_validate(two)), voice, refused, un.V3_VOICE)
    assert kept.ok and kept.content is not None, "asked again and, told so twice, kept with the first sentence only"
    lead = list(next(p for p in kept.content["es"] if p["key"] == "summary")["sentences"])
    assert [x["text"] for x in lead if x.get("by") != "code"] == [good()["es"]["summary"][0]["text"]]
    named = un.rivalry_told(voice, {"es": [x["text"] for x in lead if x.get("by") != "code"], "en": []})
    assert not named or named["es"]["text"].startswith("Es "), "the code names the match when the lead does not"

    before = replace(voice, caps={**voice.caps, "summary": 2})  # the limit a derby's lead had until IA-551
    shown = un.validate(un.NarrativeOut.model_validate(two), before, extra=un.voice_check)
    assert shown.ok and shown.content is not None, "written and shown with its two sentences"
    state, again = un.rechecked(dict(shown.content), voice)
    assert state == "rechecked" and again is not None and again.content is not None, "kept, without a call to any model"
    told = [x["text"] for x in next(p for p in again.content["es"] if p["key"] == "summary")["sentences"] if x.get("by") != "code"]
    assert told == [good()["es"]["summary"][0]["text"]] and len(again.dropped) == 2, "… with its first sentence; the second is on record"


# ── «Por su parte» ───────────────────────────────────────────────────────────────────────────

def placed(change: dict[str, dict[str, list[tuple[int, str]]]]) -> un.NarrativeOut:
    data = copy.deepcopy(good())
    for lang, sections in change.items():
        for section, sentences in sections.items():
            for i, text in sentences:
                data[lang][section][i]["text"] = text
    return un.normalize_voice(un.NarrativeOut.model_validate(data))


def test_por_su_parte_opens_the_away_sides_paragraph_and_nothing_else_of_a_sides_own() -> None:
    out = placed({
        "es": {"home": [(0, "Por su parte, Manchester United llega tras ganar 2-1 al Fulham en casa."),
                        (1, "Por su parte, su baja más importante es Lisandro Martínez.")],
               "away": [(0, "Por su parte, el Liverpool viene de golear 3-0 al Everton como visitante."),
                        (1, "Por su parte, en sus cinco últimos compromisos tiene cuatro victorias y un empate.")],
               "risks": [(1, "Por su parte, hay un rumor sin confirmar sobre el portero titular del Manchester United.")]},
        "en": {"away": [(0, "For their part, Liverpool come off a 3-0 win away at Everton."),
                        (1, "For their part, in their last five matches they have four wins and a draw.")],
               "home": [(1, "For its part, the side's most important absence is Lisandro Martínez.")]}})
    assert [s.text for s in out.es.home[:2]] == ["Manchester United llega tras ganar 2-1 al Fulham en casa.",
                                                 "Su baja más importante es Lisandro Martínez."]
    assert [s.text for s in out.es.away] == ["Por su parte, el Liverpool viene de golear 3-0 al Everton como visitante.",
                                             "En sus cinco últimos compromisos tiene cuatro victorias y un empate."]
    assert out.es.risks[1].text.startswith("Por su parte, hay un rumor"), "the risks tell of both sides: a turn from one to the other"
    assert [s.text for s in out.en.away] == ["For their part, Liverpool come off a 3-0 win away at Everton.",
                                             "In their last five matches they have four wins and a draw."]
    assert out.en.home[1].text == "The side's most important absence is Lisandro Martínez."
    assert out.es.away[1].refs == good()["es"]["away"][1]["refs"], "the sentence is the same one: its references too"


def test_nothing_else_is_touched_and_the_voice_is_the_readers_chronicle_made_right_so() -> None:
    answer = un.NarrativeOut.model_validate(good())
    assert un.normalize_voice(answer) == un.normalize_v3(answer) and un.connectors_placed(answer) == answer
    mid = placed({"es": {"away": [(1, "Mohamed Salah es duda y, por su parte, Trent Alexander-Arnold está sancionado.")]}})
    assert mid.es.away[1].text == "Mohamed Salah es duda y, por su parte, Trent Alexander-Arnold está sancionado.", "only what opens it"
    assert un.V3_VOICE.normalize is un.normalize_voice and un.V3.normalize is un.normalize_v3
    assert replace(un.V3, system=un.SYSTEM_VOICE, extra=un.voice_written, normalize=un.normalize_voice,
                   kept_with=un.voice_check) == un.V3_VOICE


def shown_with(content: dict[str, Any], section: str, i: int, es: str, en: str) -> dict[str, Any]:
    shown = copy.deepcopy(content)
    for lang, text in (("es", es), ("en", en)):
        (paragraph,) = [p for p in shown[lang] if p["key"] == section]
        paragraph["sentences"][i]["text"] = text
    return shown


def test_a_chronicle_already_shown_is_kept_without_the_connector_and_its_lead_is_not_taken_from_it() -> None:
    voice = un.voiced(inp())
    written = un.validate(un.NarrativeOut.model_validate(good()), voice, extra=un.voice_check)
    assert written.ok and written.content is not None and un.rechecked(written.content, voice)[0] == "stands"
    content = dict(written.content)

    turned = shown_with(content, "away", 1, "Por su parte, Mohamed Salah es duda por unas molestias y Trent Alexander-Arnold está "
                        "sancionado por acumulación de tarjetas.", "For their part, Mohamed Salah is doubtful with a knock and Trent "
                        "Alexander-Arnold is suspended for accumulated cards.")
    state, verdict = un.rechecked(turned, voice)
    assert state == "rechecked" and verdict is not None and verdict.content is not None, "kept, without a call to any model"
    (away,) = [p for p in verdict.content["es"] if p["key"] == "away"]
    assert away["sentences"][1]["text"].startswith("Mohamed Salah es duda por unas molestias"), "the same sentence, without the connector"
    assert un.rechecked(verdict.content, voice)[0] == "stands", "the next look changes nothing more"

    egypt = un.voiced(inp(country=EGYPT))
    answer = un.NarrativeOut.model_validate(good())
    asked_again = un.validate(answer, egypt, extra=un.V3_VOICE.extra)
    assert [p.where for p in asked_again.problems] == ["es.summary[0]", "en.summary[0]"], "written today, it is asked again with the name"
    assert not un.salvage(answer, egypt, asked_again, extra=un.V3_VOICE.extra, trim_over=True, whole_h2h=True).ok, \
        "a lead that falls takes the chronicle with it"
    still = un.still_kept(answer, egypt, asked_again, un.V3_VOICE)
    assert still.ok and still.content is not None and not still.dropped, "told so twice: kept as it was kept until today"
    assert next(p for p in still.content["es"] if p["key"] == "summary")["sentences"][0]["text"].endswith("de la Premier League.")
    plain = un.validate(answer, un.voiced(inp()), extra=un.V3_VOICE.extra)
    assert un.still_kept(answer, un.voiced(inp()), plain, un.V3) == un.salvage(answer, un.voiced(inp()), plain, trim_over=True, whole_h2h=True), \
        "a version that keeps an answer with the checks it is written with: what it always was"
    assert un.rechecked(content, egypt)[0] == "stands", \
        "shown already, it keeps its lead: without it the code's sentences would be the whole lead (IA-432)"
    named = shown_with(content, "summary", 0, "Manchester United recibe al Liverpool en la jornada 9 de la Premier League de Egipto.",
                       "Manchester United host Liverpool in round 9 of the Premier League (Egypt).")
    assert un.rechecked(named, egypt)[0] == "stands"
