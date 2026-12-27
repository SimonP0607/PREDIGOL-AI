"""The readers' chronicle (plan UX, A11 and UX-025): what the server checks before a reader may read a sentence the AI wrote -
pure, no database, no model.

A good chronicle passes whole. Each check is shown failing on its own: a reference not given or a block where a result's own
reference is needed, a number the cited facts do not hold (a score of another match, small numbers too, and a share never stands
for a whole number), certainty and betting words in either language, the system's codes, a DESCRIPTIVE factor made a cause, a
rumour outside the risks or not called one, a probable item told as a fact, a player in doubt told as a certain absence, an injury
the provider's reason does not give, a section longer than its ceiling or one the story does not have, and a Spanish and an
English that do not say the same. A translation is kept or dropped on its own."""

from __future__ import annotations

import ast
import copy
import datetime as dt
import json
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from apps.worker import scheduler

from fbi.ai import user_budget
from fbi.ai.usage import Budget
from fbi.api.services import reading, story
from fbi.narrative import job as un
from fbi.ops.run_watchdog import JOB_TIMEOUTS, timeout_for

MU, LIV = "Manchester United", "Liverpool"


def F(ref: str, section: str, code: str, **params: Any) -> story.Fact:  # noqa: N802 - a constructor
    return story.Fact(ref, section, code, params)


FACTS = (
    F("P:fixture", "summary", "match_intro", competition="Premier League", round="Regular Season - 9", neutral=None),
    F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=4, zone="europe"),
    F("P:stakes.away", "away", "stakes_pressure", side="away", team=LIV, pressure="title"),
    F("P:form.home", "home", "form", side="home", team=MU, sequence="WWDLW", n=5, ppg=2.0, goals_for=1.8,
      goals_against=1.0, wins=3, draws=1, losses=1),
    F("P:form.away", "away", "form", side="away", team=LIV, sequence="WWWWD", n=5, ppg=2.6, goals_for=2.4,
      goals_against=0.6, wins=4, draws=1, losses=0),
    F("P:results.home.1", "home", "result", side="home", team=MU, opponent="Fulham", venue="home", goals_for=2,
      goals_against=1, outcome="W", competition="Premier League", order=1),
    F("P:results.home.2", "home", "result", side="home", team=MU, opponent="Brighton", venue="away", goals_for=0,
      goals_against=0, outcome="D", competition="Premier League", order=2),
    F("P:results.away.1", "away", "result", side="away", team=LIV, opponent="Everton", venue="away", goals_for=3,
      goals_against=0, outcome="W", competition="Premier League", order=1),
    F("P:absences.home", "home", "key_absences", side="home", team=MU, count=1, players=["Lisandro Martínez"]),
    F("P:absences.home.1", "home", "absence", side="home", team=MU, player="Lisandro Martínez", status="out",
      reason="Hamstring Injury", kind="injury", key=True),
    F("P:absences.away.1", "away", "absence", side="away", team=LIV, player="Mohamed Salah", status="doubtful",
      reason="Knock", kind="injury", key=True),
    F("P:absences.away.2", "away", "absence", side="away", team=LIV, player="Trent Alexander-Arnold", status="out",
      reason="Yellow Cards", kind="suspension", key=False),
    F("P:h2h", "h2h", "h2h", n=8, home=MU, home_wins=2, draws=3, away=LIV, away_wins=3),
    F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=1, goals_away=2, winner="away",
      home_was="home", months_ago=8, competition="Premier League", after_extra_time=None),
)
CAPS = {"summary": 2, "home": 4, "away": 4, "h2h": 2, "risks": 3}

INJURY = "Lisandro Martínez es baja por lesión para este partido."
DOUBT = "Según Marca, Mohamed Salah está en duda por unas molestias en el tobillo."
RUMOUR = "Se dice que el portero titular no viajó con el equipo."
TITLE = "Lisandro Martínez se pierde el partido ante el Liverpool por lesión"


def news(i: int, status: str, claim: str, *, translated: bool = False, title: str | None = None,
         source: str | None = "Marca") -> un.NewsItem:
    return un.NewsItem(i, f"E:{i}", "injury", status, "home", claim, "media", f"{i:064x}", title, translated, source)


def inp(**changes: Any) -> un.NarrativeInput:
    base: dict[str, Any] = {
        "fixture_id": 7, "packet_id": 70, "data_at": dt.datetime(2026, 10, 26, 18, 0, tzinfo=dt.UTC), "story_hash": "b" * 64,
        "home": MU, "away": LIV, "competition": "Premier League", "facts": FACTS,
        "news": (news(101, "CONFIRMED", INJURY, title=TITLE), news(102, "PROBABLE", DOUBT), news(103, "RUMOR", RUMOUR)),
        "caps": CAPS}
    base.update(changes)
    return un.NarrativeInput(**base)


def S(text: str, *refs: str) -> dict[str, Any]:  # noqa: N802 - a constructor
    return {"text": text, "refs": list(refs)}


def good() -> dict[str, Any]:
    return {
        "es": {
            "summary": [S("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.", "P:fixture")],
            "home": [S("Manchester United llega tras ganar 2-1 al Fulham en casa y empatar 0-0 con el Brighton fuera.",
                       "P:results.home.1", "P:results.home.2"),
                     S("Su baja más importante es Lisandro Martínez, lesionado en el isquiotibial.", "P:absences.home.1"),
                     S("Marca confirma que se pierde el partido.", "E:101")],
            "away": [S("El Liverpool viene de golear 3-0 al Everton como visitante.", "P:results.away.1"),
                     S("Mohamed Salah es duda por unas molestias y Trent Alexander-Arnold está sancionado por acumulación "
                       "de tarjetas.", "P:absences.away.1", "P:absences.away.2")],
            "h2h": [S("En 8 duelos hay 2 victorias del Manchester United, 3 empates y 3 del Liverpool.", "P:h2h"),
                    S("El último cruce, hace 8 meses, lo ganó el Liverpool por 1-2 como visitante.", "P:h2h.meeting.1")],
            "risks": [S("La duda de Mohamed Salah y la baja de Trent Alexander-Arnold pueden pesar en el Liverpool.",
                        "P:absences.away.1", "P:absences.away.2"),
                      S("Hay un rumor sin confirmar sobre el portero titular del Manchester United.", "E:103"),
                      S("Según Marca, Mohamed Salah está en duda.", "E:102")],
        },
        "en": {
            "summary": [S("Manchester United host Liverpool in round 9 of the Premier League.", "P:fixture")],
            "home": [S("Manchester United arrive after beating Fulham 2-1 at home and drawing 0-0 at Brighton.",
                       "P:results.home.1", "P:results.home.2"),
                     S("Their most important absence is Lisandro Martínez, with a hamstring injury.", "P:absences.home.1"),
                     S("Marca confirms he will miss the match.", "E:101")],
            "away": [S("Liverpool come off a 3-0 win away at Everton.", "P:results.away.1"),
                     S("Mohamed Salah is doubtful with a knock and Trent Alexander-Arnold is suspended for accumulated "
                       "cards.", "P:absences.away.1", "P:absences.away.2")],
            "h2h": [S("In 8 meetings there are 2 Manchester United wins, 3 draws and 3 for Liverpool.", "P:h2h"),
                    S("The last meeting, 8 months ago, was won by Liverpool 1-2 away from home.", "P:h2h.meeting.1")],
            "risks": [S("Mohamed Salah's doubt and Trent Alexander-Arnold's absence may weigh on Liverpool.",
                        "P:absences.away.1", "P:absences.away.2"),
                      S("There is an unconfirmed rumour about Manchester United's first-choice goalkeeper.", "E:103"),
                      S("According to Marca, Mohamed Salah is doubtful.", "E:102")],
        },
        "news": [
            {"id": 101, "headline_es": "Lisandro Martínez, baja por lesión", "headline_en": "Lisandro Martínez out injured",
             "claim_en": "Lisandro Martínez is out injured for this match."},
            {"id": 102, "headline_es": "Mohamed Salah, en duda", "headline_en": "Mohamed Salah a doubt",
             "claim_en": "According to Marca, Mohamed Salah is doubtful with discomfort in his ankle."},
            {"id": 103, "headline_es": "Rumor sobre el portero titular", "headline_en": "A rumour about the goalkeeper",
             "claim_en": "It is said that the first-choice goalkeeper did not travel with the team."},
        ],
    }


BY_MODEL = "user-narrative-table-by-model"
"""IA-351: a version whose MODEL tells the table - the readers' chronicle until IA-351, the v4 until IA-355, none since. The code writes the
table of every chronicle, so the checks of a table told by a model (IA-300 to IA-334, kept for a chronicle that would go back to it) are
shown with an input of this version."""
TABLE_ES = S("Los locales son cuartos y pelean por plazas internacionales; los visitantes, por el título.", "P:stakes.home", "P:stakes.away")
TABLE_EN = S("The home side is fourth and fights for the international places; the visitors fight for the title.",
             "P:stakes.home", "P:stakes.away")


def good_by_model() -> dict[str, Any]:
    """``good`` as a model that tells the table writes it: the lead's second sentence is the table."""
    data = good()
    data["es"]["summary"].append(dict(TABLE_ES))
    data["en"]["summary"].append(dict(TABLE_EN))
    return data


def verdict(data: dict[str, Any], **changes: Any) -> un.Verdict:
    return un.validate(un.NarrativeOut.model_validate(data), inp(**changes))


def set_text(data: dict[str, Any], lang: str, section: str, i: int, text: str, refs: list[str] | None = None) -> None:
    data[lang][section][i]["text"] = text
    if refs is not None:
        data[lang][section][i]["refs"] = refs


def test_a_good_chronicle_passes_whole_with_its_translations_and_its_sources() -> None:
    v = verdict(good())
    assert v.ok, [p.as_json() for p in v.problems]
    assert v.content is not None and list(v.content) == ["es", "en", "sources"]
    assert [s["key"] for s in v.content["es"]] == list(un.SECTIONS)
    assert [(x["text"], x.get("by")) for x in v.content["es"][0]["sentences"]] == [
        ("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.", None),
        ("Manchester United es 4.º, en plazas internacionales.", un.BY_CODE)], "IA-351: the table is the code's own sentence"
    assert v.content["en"][1]["sentences"][0]["refs"] == ["P:results.home.1", "P:results.home.2"]
    assert v.content["sources"] == [{"name": "Marca"}], "the outlet of the news it cites, once"
    assert {t.evidence_id for t in v.translations} == {101, 102, 103} and not v.dropped
    t = next(t for t in v.translations if t.evidence_id == 101)
    assert t.headline_es == "Lisandro Martínez, baja por lesión" and t.claim_en is not None


@pytest.mark.parametrize(("lang", "section", "i", "text", "refs", "why"), [
    ("es", "home", 0, "Manchester United ganó 2-1 al Fulham.", ["P:results.home.9"], "references not given"),
    ("es", "home", 0, "Manchester United llega tras ganar 3-1 al Fulham en casa.", ["P:results.home.1"],
     "numbers not in what it cites: 3"),
    ("es", "home", 0, "Manchester United llega tras ganar 3-0 al Everton.", ["P:results.home.1"],
     "numbers not in what it cites: 3"),
    ("es", "home", 0, "Manchester United llega tras ganar 2-1 al Fulham en casa y empatar 0-0 con el Brighton fuera.",
     ["P:results"], "block where the fact's own reference is needed"),
    ("es", "home", 0, "Manchester United llega tras ganar 2-1 al Fulham en casa y empatar 0-0 con el Brighton fuera.",
     ["P:results.home"], "block where the fact's own reference is needed"),
    ("es", "h2h", 1, "El último cruce lo ganó el Liverpool por 1-2.", ["P:h2h.meeting"], "block where the fact's own"),
    ("es", "home", 0, "Manchester United suma cuatro victorias seguidas.", ["P:form.home"],
     "numbers not in what it cites: cuatro"),
    ("es", "home", 0, "Manchester United ganó tres de sus últimos 5.", ["P:form.home"], None),
    ("es", "summary", 0, "La victoria del Manchester United es segura.", None, "forbidden phrase"),
    ("es", "summary", 0, "Una victoria garantizada del Manchester United.", None, "forbidden phrase"),
    ("es", "home", 0, "Hay valor en el Manchester United, que ganó 2-1 al Fulham.", ["P:results.home.1"], "forbidden phrase"),
    ("es", "home", 0, "Conviene una apuesta al Manchester United, que ganó 2-1 al Fulham.", ["P:results.home.1"],
     "forbidden phrase"),
    ("es", "home", 0, "Este pick del Manchester United viene de ganar 2-1 al Fulham.", ["P:results.home.1"],
     "forbidden phrase"),
    ("en", "summary", 0, "A Manchester United win is a sure thing.", None, "forbidden phrase"),
    ("en", "home", 0, "Manchester United look like value after a 2-1 win over Fulham.", ["P:results.home.1"],
     "forbidden phrase"),
    ("en", "home", 0, "Bet on Manchester United after a 2-1 win over Fulham.", ["P:results.home.1"], "forbidden phrase"),
    ("en", "summary", 0, "Manchester United will win.", None, "forbidden phrase"),
    ("es", "home", 0, "Con home_win el Manchester United suma 2-1 al Fulham.", ["P:results.home.1"],
     "only the system says"),
    ("es", "home", 0, "El Manchester United (P:results.home.1) ganó 2-1 al Fulham.", ["P:results.home.1"],
     "only the system says"),
    ("es", "risks", 2, "Según Marca (https://marca.com/1), Salah está en duda.", None, "only the system says"),
    ("es", "h2h", 0, "En 8 duelos hay 2 victorias del Manchester United, 3 empates y 3 del Liverpool, por eso el Liverpool "
                     "es favorito.", None, "DESCRIPTIVE factor, a cause"),
    ("en", "h2h", 1, "The last meeting, 8 months ago, was won by Liverpool 1-2 because of its tactics.", None,
     "DESCRIPTIVE factor, a cause"),
    ("es", "away", 0, "Hay un rumor sin confirmar sobre el portero titular.", ["E:103"], "outside the risks"),
    ("es", "risks", 1, "El portero titular no viajó con el equipo.", None, "not called one"),
    ("es", "risks", 2, "Mohamed Salah no jugará.", None, "told as a fact"),
    ("es", "away", 1, "Mohamed Salah y Trent Alexander-Arnold están fuera del partido.", None,
     "a player in doubt told as a certain absence"),
    ("en", "away", 1, "Mohamed Salah and Trent Alexander-Arnold are out of the match.", None,
     "a player in doubt told as a certain absence"),
    ("es", "away", 1, "Trent Alexander-Arnold está lesionado y no jugará el partido.", ["P:absences.away.2"],
     "calls an injury what the provider's reason does not"),
    ("en", "away", 1, "Trent Alexander-Arnold is out with a muscle injury.", ["P:absences.away.2"],
     "calls an injury what the provider's reason does not"),
    ("es", "risks", 0, "Corto.", None, "length"),
])
def test_each_check_refuses_on_its_own(lang: str, section: str, i: int, text: str, refs: list[str] | None,
                                       why: str | None) -> None:
    data = good()
    set_text(data, lang, section, i, text, refs)
    other = "en" if lang == "es" else "es"
    if refs is not None:  # the other language cites the same, so only the check under test speaks
        data[other][section][i]["refs"] = refs
    v = verdict(data)
    if why is None:  # «tres de sus últimos 5»: counted in words by the form's own wins and n - allowed
        reasons = [p.why for p in v.problems if p.where.startswith(f"{lang}.{section}[{i}]")]
        assert not reasons, reasons
        return
    assert not v.ok and v.content is None
    reasons = [p.why for p in v.problems if p.where.startswith(f"{lang}.{section}[{i}]")]
    assert any(why in r for r in reasons), [p.as_json() for p in v.problems]


def test_a_name_with_digits_is_a_name_and_a_share_is_written_as_its_percentage() -> None:
    mainz = inp(facts=tuple(
        story.Fact(f.ref, f.section, f.code, {k: ("Mainz 05" if v == "Fulham" else v) for k, v in f.params.items()})
        for f in FACTS))
    s = un.SentenceOut(text="Manchester United llega tras ganar 2-1 al Mainz 05 en casa.", refs=["P:results.home.1"])
    assert un.check_sentence(s, lang="es", section="home", inp=mainz) is None, "an opponent's number is no number"
    assert un.stated(un.Figure("1", 1.0, 0), {0.54}) is False, "1 never stands for 0.54"
    assert un.stated(un.Figure("4", 4.0, 0), {3.5}) is True, "3.5 rounded"
    assert un.stated(un.Figure("-2", 2.0, 0), {2.0}) is True
    zero = un.SentenceOut(text="Manchester United empató 0-0 con el Brighton fuera.", refs=["P:results.home.2"])
    assert un.check_sentence(zero, lang="es", section="home", inp=inp()) is None, "a goalless draw is told with its zeros"


def test_a_block_above_a_fact_covers_it_but_a_result_a_meeting_and_a_fact_below_one_are_not_that_block() -> None:
    above = un.SentenceOut(text="Manchester United suma 2,0 puntos por partido y Liverpool 2,6.", refs=["P:form"])
    assert un.check_sentence(above, lang="es", section="home", inp=inp()) is None
    below = un.SentenceOut(text="Manchester United suma 2,0 puntos por partido.", refs=["P:form.home.ppg"])
    assert "references not given" in (un.check_sentence(below, lang="es", section="home", inp=inp()) or "")
    record = un.SentenceOut(text="En 8 duelos hay 2 victorias del Manchester United.", refs=["P:h2h"])
    assert un.check_sentence(record, lang="es", section="h2h", inp=inp()) is None, "the record is cited by its block"


def test_the_spanish_and_the_english_say_the_same() -> None:
    fewer = good()
    fewer["en"]["risks"].pop()
    assert any("3 sentences in Spanish, 2 in English" in p.why for p in verdict(fewer).problems)
    refs = good()
    refs["en"]["home"][1]["refs"] = ["P:absences.home"]
    assert any("other references" in p.why for p in verdict(refs).problems)
    numbers = good()
    numbers["en"]["h2h"][0]["text"] = "In 8 meetings there are 2 Manchester United wins, 3 draws and 3 for Liverpool, or 0.42."
    assert any("other numbers" in p.why for p in verdict(numbers).problems)


def test_the_sections_follow_the_story_and_none_is_longer_than_its_ceiling() -> None:
    data = good()
    short = {k: v for k, v in CAPS.items() if k != "h2h"}
    v = verdict(data, caps=short)
    assert any(p.why == "a section the story does not have" for p in v.problems)
    for lang in ("es", "en"):
        data[lang]["h2h"] = []
    assert verdict(data, caps=short).ok
    empty = good()
    empty["es"]["risks"] = []
    empty["en"]["risks"] = []
    assert any(p.where == "es.risks" and p.why == "empty" for p in verdict(empty).problems)
    many = good()
    for lang in ("es", "en"):
        many[lang]["summary"] = many[lang]["summary"] * 3
    assert any("at most 2" in p.why for p in verdict(many).problems)
    tight = verdict(good(), caps={**CAPS, "home": 2})
    assert any("at most 2" in p.why and p.where == "es.home" for p in tight.problems), "a poor side takes fewer sentences"


def test_a_translation_is_kept_or_dropped_on_its_own() -> None:
    data = good()
    data["news"][0]["claim_en"] = "Lisandro Martínez is out for 3 weeks."  # a number the claim does not hold
    data["news"][1]["headline_en"] = "Lisandro Martínez se pierde el partido ante el Liverpool por lesión"  # the source's title? no
    data["news"][2]["claim_en"] = "Se dice que el portero titular no viajó con el equipo."  # the Spanish, not a translation
    data["news"].append({"id": 999, "headline_es": "Otra", "headline_en": "Another", "claim_en": "Another item."})
    v = verdict(data, news=(news(101, "CONFIRMED", INJURY, title=TITLE), news(102, "PROBABLE", DOUBT, title=TITLE),
                            news(103, "RUMOR", RUMOUR)))
    assert v.ok, "the chronicle does not depend on its translations"
    by = {t.evidence_id: t for t in v.translations}
    assert by[101].claim_en is None and by[101].headline_en == "Lisandro Martínez out injured"
    assert by[102].headline_en is None, "the source's title is never written, in any language"
    assert by[103].claim_en is None and by[103].headline_en is not None
    whys = {p.where: p.why for p in v.dropped}
    assert "numbers not in the claim" in whys["news.E:101.claim_en"]
    assert whys["news.E:102.headline_en"] == "repeats the source's title"
    assert whys["news.E:103.claim_en"] == "not English"
    assert whys["news.999"] == "not an item to translate"
    already = verdict(good(), news=(news(101, "CONFIRMED", INJURY, translated=True), news(102, "PROBABLE", DOUBT),
                                    news(103, "RUMOR", RUMOUR)))
    assert 101 not in {t.evidence_id for t in already.translations}, "an item translated already is not asked again"


def test_the_sources_are_the_outlets_of_the_news_it_cites_once_and_none_when_it_cites_none() -> None:
    other = (news(101, "CONFIRMED", INJURY, source="Marca"), news(102, "PROBABLE", DOUBT, source="AS"),
             news(103, "RUMOR", RUMOUR, source="Marca"))
    v = verdict(good(), news=other)
    assert v.content is not None and v.content["sources"] == [{"name": "Marca"}, {"name": "AS"}]
    none = good()
    for lang in ("es", "en"):
        none[lang]["home"][2] = S("Su plantel llega sin otras novedades." if lang == "es" else "The squad has no other news.",
                                  "P:form.home")
        none[lang]["risks"] = [S("La baja de Lisandro Martínez es la novedad del Manchester United." if lang == "es" else
                                 "Lisandro Martínez's absence is the news at Manchester United.", "P:absences.home.1")]
    v = verdict(none)
    assert v.ok, [p.as_json() for p in v.problems]
    assert v.content is not None and v.content["sources"] == []


def test_the_input_is_the_facts_and_the_news_and_its_hash_ignores_what_is_left_to_translate() -> None:
    body = inp().body()
    assert set(body) == {"match", "limits", "facts", "news", "translate", "note"}
    assert body["limits"] == CAPS
    assert body["facts"][0] == {"ref": "P:fixture", "section": "summary", "code": "match_intro",
                                "params": {"competition": "Premier League", "round": "Regular Season - 9", "neutral": None}}
    assert [n["ref"] for n in body["news"]] == ["E:101", "E:102", "E:103"] and len(body["translate"]) == 3
    assert body["news"][0]["source"] == "Marca"
    done = inp(news=(news(101, "CONFIRMED", INJURY, translated=True), news(102, "PROBABLE", DOUBT, translated=True),
                     news(103, "RUMOR", RUMOUR, translated=True)))
    assert done.body()["translate"] == [] and done.hash == inp().hash, "a kept translation does not make the story new"
    assert inp(story_hash="c" * 64).hash != inp().hash, "another story is another input"
    assert inp(caps={**CAPS, "home": 2}).hash != inp().hash, "another ceiling is another input"
    assert "Marca" in inp().names and "Fulham" in inp().names, "the outlets and the opponents are names, never numbers"


def test_the_prompt_explains_every_code_of_the_story_and_the_schema_has_no_bound() -> None:
    codes = set(story.READING_CODES) | {"result", "absence", "h2h_meeting"}
    assert codes == set(un.GLOSSARY), sorted(codes ^ set(un.GLOSSARY))
    listed = {code for line in un.SYSTEM.split("THE CODES OF THE FACTS", 1)[1].splitlines() if line.startswith("- ")
              for code in line[2:].split(":", 1)[0].split(", ")}
    assert listed == set(un.GLOSSARY), sorted(listed ^ set(un.GLOSSARY))
    for code in un.GLOSSARY:  # … and a prompt whose model tells the table explains each code of it
        assert f"- {code}: " in un.SYSTEM_TABLE_BY_MODEL
    never_sent = story.CODE_ONLY  # IA-352, IA-354, IA-372, IA-376, IA-389: each side's position, what the match would change in the
    # table, that it is the last match of the stage, that a side is already through to the next phase and what its last match must
    # give a side to go through are the code's alone
    assert never_sent == {story.RANK_CODE, story.MOVE_CODE, story.LAST_CODE, story.SECURED_CODE, story.ENOUGH_CODE,
                          story.RIVALS_CODE,  # IA-484: and that the two sides are on either side of a line of their table
                          story.GAMES_CODE, story.PLAYED_CODE, story.LEFT_CODE,  # IA-515: the matches played and the matches left
                          story.STAKE_CODE,  # IA-517: what the match decides for each side, proved by the scenarios engine
                          *story.CALENDAR_CODES,  # IA-520: each side's rest, its matches of the week, its run and its next match
                          # IA-521: the formation of its last match sheet and what it has done against its rival's third of the table
                          story.FORMATION_CODE, story.RECORD_CODE,
                          story.UNKNOWN_CODE,  # IA-532: that a side's last results are not known, of a story no model is sent
                          story.GAPS_CODE,  # IA-533: what PrediGol does not have of the match
                          story.FACED_CODE, story.STANDOUT_CODE,  # IA-534: where a side's last rivals are in the table, and the figure it is alone in
                          # IA-535, IA-538: each side's count of a market next to what is usual in its competition, and the sides
                          # PrediGol has too few matches of to count one
                          story.MARKET_CODE, story.MARKET_SHORT_CODE,
                          story.COUNT_CODE, story.COUNTS_APART_CODE}  # IA-590: the same of the corners, the cards, the shots and the first half
    # - no model is sent them, no prompt explains them
    assert never_sent <= un.NOT_SENT and never_sent <= un.TABLE_CODES and not never_sent & set(un.GLOSSARY)
    assert all(un.GLOSSARY[code] == un.TABLE_NOT_SENT for code in un.TABLE_CODES - never_sent), \
        "IA-351: the readers' chronicle is not sent the table"
    in_story = {f.code for f in FACTS}
    assert in_story <= set(un.GLOSSARY), sorted(in_story - set(un.GLOSSARY))

    def keys(x: Any) -> set[str]:
        if isinstance(x, dict):
            return set(x) | {k for v in x.values() for k in keys(v)}
        if isinstance(x, list):
            return {k for v in x for k in keys(v)}
        return set()

    assert not keys(un.SCHEMA) & {"minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"}
    assert set(un.SCHEMA["properties"]["es"]["required"]) == set(story.SECTIONS) == set(un.LanguageOut.model_fields)
    assert un.VERSION == reading.NARRATIVE_VERSION == "user-narrative-v3"


def test_the_story_never_names_what_the_chronicle_must_not_know() -> None:
    """The prompt and the facts hold no forecast, price, pick or Elo: the chronicle cannot tell what it was never given."""
    for word in ("expected_result", "likely", "market_favourite", "market_moved", "uncalibrated", "forecast_missing"):
        assert word not in un.GLOSSARY
    assert not any(f.ref.startswith(("P:forecast", "P:market", "P:models", "P:elo")) for f in FACTS)
    assert not {"expected_result", "likely", "market_favourite", "market_total"} & story.READING_CODES


def row(fixture: int, *, pick: bool = False, tier: int = 3, absences: int = 0, web: int = 0, hour: int = 20) -> dict[str, Any]:
    return {"fixture_id": fixture, "has_pick": pick, "tier": tier, "absences": absences, "news": web,
            "kickoff_at": dt.datetime(2026, 11, 7, hour, 0, tzinfo=dt.UTC)}


def test_the_money_goes_first_to_a_match_with_a_pick_then_the_first_tier_then_where_there_is_more_to_say() -> None:
    rows = [row(1, tier=5), row(2, tier=3, absences=6, web=2), row(3, tier=1), row(4, tier=4, pick=True),
            row(5, tier=2, absences=9), row(6, tier=1, hour=15), row(7, tier=5, hour=12)]
    order = [r["fixture_id"] for r in sorted(rows, key=un.priority)]
    assert order == [4, 6, 3, 2, 5, 7, 1], order
    assert un.priority(row(8, tier=9, absences=50, web=50))[1] == -(8 + 8), "what a match can claim is capped"
    # the same kick-off and as much to say: the query gives them in no order, and the run takes them in one
    for level in ([row(12, tier=3), row(11, tier=3)], [row(11, tier=3), row(12, tier=3)]):
        assert [r["fixture_id"] for r in sorted(level, key=un.priority)] == [11, 12]


@pytest.mark.parametrize(("raw", "mode"), [(None, "off"), ("", "off"), ("0", "off"), ("off", "off"), ("maybe", "off"),
                                           ("shadow", "shadow"), (" Shadow ", "shadow"), ("1", "on"), ("on", "on"),
                                           ("TRUE", "on")])
def test_the_switch_is_off_unless_written_shadow_or_on(raw: str | None, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    if raw is None:
        monkeypatch.delenv(reading.NARRATIVE_SWITCH, raising=False)
    else:
        monkeypatch.setenv(reading.NARRATIVE_SWITCH, raw)
    assert reading.narrative_mode() == mode


@pytest.mark.parametrize(("raw", "cap"), [("", "0"), ("abc", "0"), ("-5", "0"), ("NaN", "0"), ("Infinity", "0"),
                                          ("30", "30"), (" 12.5 ", "12.5")])
def test_the_readers_budget_is_zero_unless_the_owner_wrote_an_amount(raw: str, cap: str) -> None:
    assert user_budget.monthly_budget({user_budget.BUDGET_VAR: raw}) == Decimal(cap)
    assert user_budget.monthly_budget({}) == Decimal(0)


def test_the_owner_hears_of_each_threshold_once_with_amounts_and_nothing_of_a_reader() -> None:
    import datetime as dt

    def b(spent: str, monthly: str = "30") -> Budget:
        return Budget("NORMAL", Decimal(0), Decimal(spent), Decimal(1), Decimal(monthly), day=dt.date(2026, 11, 3))

    assert user_budget.alert_drafts(b("26")) == [], "until 90 % it is a line of his morning (UX-536)"
    near = user_budget.alert_drafts(b("27"))
    assert [d.dedup_key for d in near] == ["ai_user_budget:2026-11:90"] and near[0].kind == "ai_user_budget"
    assert "US$ 27,00 de US$ 30,00" in near[0].body and "Intelligence" in near[0].body
    assert near[0].payload["buttons"] == [[["Ver el gasto", "/admin/operation#tab=costs"]]] and "http" not in near[0].body
    full = user_budget.alert_drafts(b("30"))
    assert [d.payload["threshold"] for d in full] == [90, 100]
    assert "Se detuvo" in full[-1].body and "Se detuvo" not in full[0].body
    assert user_budget.alert_drafts(b("5", monthly="0")) == [], "no budget, no notice"


def test_the_readers_ledger_takes_every_argument_intelligences_ledger_is_given() -> None:
    """call_json records every call through the ledger it is handed, with what Intelligence's ledger takes (the IA plan's Phase 0
    added the workspace, the key, a Batch's ids and an agent's run): the readers' ledger must take all of it, or a narrative already
    paid for would end in a TypeError and its spend would go unrecorded."""
    import inspect

    from fbi.ai.usage import UsageLedger

    theirs = inspect.signature(UsageLedger.record).parameters
    ours = inspect.signature(user_budget.UserUsageLedger.record).parameters
    assert list(ours) == list(theirs)
    assert all(ours[n].kind is theirs[n].kind and ours[n].default == theirs[n].default for n in theirs)


def test_the_worker_runs_it_every_ten_minutes_only_while_the_switch_is_not_off() -> None:
    source = Path(scheduler.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
             and n.func.id == "_deadline" and isinstance(n.args[0], ast.Constant) and n.args[0].value == "user_narrative"]
    assert len(calls) == 1 and isinstance(calls[0].args[1], ast.Constant) and calls[0].args[1].value == un.JOB_TYPE
    assert un.JOB_TYPE in scheduler.WORKER_JOB_TYPES and un.JOB_TYPE in JOB_TIMEOUTS
    assert scheduler.USER_NARRATIVE_MINUTES == 10
    assert un.RUN_SECONDS < scheduler.USER_NARRATIVE_MINUTES * 60 < timeout_for(un.JOB_TYPE).total_seconds()
    assert 'if narrative_mode() != "off":' in source, "nothing runs, nothing is spent, while the switch is off"


def test_the_checks_never_read_a_flag_the_model_could_set() -> None:
    """The verdict depends on the input and the answer only: a copy of the answer validates the same."""
    data = good()
    a, b = verdict(data), verdict(copy.deepcopy(data))
    assert a.ok and b.ok and a.content == b.content


def test_a_quantity_is_the_same_whether_it_is_a_digit_or_a_word_in_either_language() -> None:
    """IA-024: «2 empates» and «two draws», «once meses» and «eleven months» say the same; a different number still does not."""
    key = un._numbers_key
    assert key("Hubo 2 empates y tres victorias hace once meses.", "es") == key("There were two draws and 3 wins eleven months ago.", "en")
    assert key("Ganó 2-1 en casa.", "es") == key("It won 2-1 at home.", "en")
    assert key("Empató 0-0 ante el Brighton.", "es") == key("A goalless draw against Brighton.", "en"), "zero and one are not compared"
    assert key("Una victoria en seis partidos.", "es") == key("One win in its last 6 matches.", "en")
    assert key("Lleva diecisiete partidos.", "es") == key("It has played 17 matches.", "en")
    assert key("Lleva cuatro partidos.", "es") != key("It has played five matches.", "en"), "a different quantity is still refused"
    assert key("Ganó 3-1 en casa.", "es") != key("It won 3-2 at home.", "en"), "a different score is still refused"
    assert key("Suma 1,8 puntos por partido.", "es") != key("It takes 1.9 points per game.", "en"), "a decimal is still compared"
    assert key("Suma 1,8 puntos por partido.", "es") == key("It takes 1.8 points per game.", "en")


def test_twice_and_what_only_looks_like_a_number_compare_as_they_mean_ia032() -> None:
    """IA-032: «dos veces» is «twice»; «ninguno de los dos» has no two in English and «el once» is the starting XI. «ambos» and «both» are not
    counted (counting them refused approved chronicles that say the same thing), so «los dos» beside «both» is still refused: the comparison errs
    on the side of refusing. A different quantity is still refused, and each language's own figures are still checked against the facts."""
    key = un._numbers_key
    assert key("Los dos equipos se han enfrentado dos veces.", "es") == key("The two sides have met twice.", "en")
    assert key("Se han enfrentado dos veces.", "es") == key("They have met twice.", "en")
    assert key("No hay posición en la tabla para ninguno de los dos.", "es") == key("No table position is given for either side.", "en")
    assert key("Ninguna de las dos aparece en la lista.", "es") == key("Neither of the two is on the list.", "en")
    assert key("Leyton Orient podría repetir el once que goleó.", "es") == key("Leyton Orient could keep the side that won big.", "en")
    assert key("Su once inicial no se conoce.", "es") == key("Its starting XI is not known.", "en")
    assert key("Es el único precedente entre ambos.", "es") == key("It is the only meeting between them.", "en"), "«ambos» is not a count"
    assert key("Ambos equipos pelean por el ascenso.", "es") == key("Both teams are chasing promotion.", "en")
    assert key("Lleva once partidos sin perder.", "es") == key("It is eleven matches unbeaten.", "en"), "eleven of something is still eleven"
    assert key("Notts County ganó los dos partidos.", "es") != key("Notts County have won both matches.", "en"), "still refused: errs on refusing"
    assert key("Ganó los dos partidos.", "es") != key("It won all three matches.", "en"), "a different quantity is still refused"


def test_keeping_out_of_the_zone_and_what_the_data_do_not_say_ia333() -> None:
    """IA-333 (sixth places LAB of 10-dic-2026): «dos equipos … que juegan para no caer a la zona de descenso» of a side in it, and
    «Petrojet no tiene una posición de la tabla que se le asocie en los datos disponibles»."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=18, zone="relegation"),
             F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=3, zone="relegation"))

    def why(text: str, lang: str = "es", refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away")) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=facts, news=()))

    assert "keep out of it" in (why("Manchester United recibe a Liverpool, en un duelo entre dos equipos que juegan para no caer a la "
                                    "zona de descenso.") or "")
    assert "keep out of it" in (why("Manchester United, 18.º, juega para no caer a la zona de descenso.") or "")
    assert "keep out of it" in (why("Manchester United are 18th and playing to stay out of the relegation zone.", "en") or "")
    assert why("Liverpool, a 3 puntos, juega para no caer a la zona de descenso.") is None
    assert why("Manchester United, 18.º, juega para salir de la zona de descenso.") is None
    assert "what the data do not say" in (why("Liverpool no tiene una posición de la tabla que se le asocie en los datos disponibles.",
                                              refs=("P:stakes.away",)) or "")
    assert "what the data do not say" in (why("The data available give Liverpool no position in the table.", "en",
                                              refs=("P:stakes.away",)) or "")


def test_the_relegation_zone_of_the_side_named_ia334() -> None:
    """IA-334 (seventh places LAB of 10-dic-2026): «Mega Sport está en zona de descenso, en puesto 19, mientras Proxy ocupa una posición de
    descenso con una ventaja de margen de 1 punto sobre esa zona» of a Proxy one point above it."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=19, zone="relegation", place="relegation"),
             F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=1, zone="relegation", place="relegation"))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:stakes.home", "P:stakes.away"]), lang=lang, section="summary",
                                 inp=inp(version=BY_MODEL, facts=facts, news=()))

    assert "the relegation zone" in (why("Manchester United está en zona de descenso, en puesto 19, mientras Liverpool ocupa una "
                                         "posición de descenso con 1 punto de margen sobre esa zona.") or "")
    assert "the relegation zone" in (why("Manchester United are 19th, in the relegation zone, while Liverpool sit in a relegation "
                                         "place, 1 point above that zone.", "en") or "")
    assert why("Manchester United está en zona de descenso, en puesto 19, mientras Liverpool tiene 1 punto de margen sobre ella.") is None
    assert why("Liverpool tiene 1 punto de margen, mientras Manchester United está en zona de descenso, en puesto 19.") is None
    assert why("Liverpool está en zona de permanencia, a 1 punto, y Manchester United es 19.º.") is None
    assert why("Manchester United recibe a Liverpool, en un duelo entre un equipo en zona de descenso y otro a 1 punto de ella.") is None
    assert why("Manchester United host Liverpool, a meeting between a side in the relegation zone and one 1 point above it.", "en") is None
    assert "the relegation zone" in (why("Manchester United are 19th, while the visitor sits in the relegation zone.", "en") or ""), \
        "«the visitor» is the away side (Liverpool, one point above), not Manchester United named before"


def test_where_a_past_meeting_was_played_ia336() -> None:
    """IA-336 (LAB of 10-dic-2026, 20 chronicles read by hand, and seven days of readers' chronicles): a meeting told «como visitante»
    of the side that played it at home. ``home_was`` is where TODAY'S home side played it; ``winner: away`` is the away side, not «won
    away»."""
    facts = (F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=1, goals_away=2, winner="away", home_was="home",
               months_ago=7, competition="FA Cup"),
             F("P:h2h.meeting.2", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=0, goals_away=6, winner="away", home_was="away",
               months_ago=8, competition="Premier League"),
             F("P:h2h.meeting.3", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=2, goals_away=0, winner="home", home_was="away",
               months_ago=14, competition="Premier League"))
    every = ("P:h2h.meeting.1", "P:h2h.meeting.2", "P:h2h.meeting.3")

    def why(text: str, lang: str = "es", refs: tuple[str, ...] = every) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="h2h", inp=inp(facts=facts, news=()))

    assert "away for Liverpool" in (why("El más reciente, hace 7 meses en la FA Cup, terminó 1-2 con el Manchester United en casa; hace "
                                        "8 meses el Liverpool ganó 6-0 como visitante.") or ""), "the 6-0 was at Liverpool's ground"
    assert "away for Liverpool" in (why("The most recent, 7 months ago in the FA Cup, ended 1-2 with Manchester United at home; 8 months "
                                        "ago Liverpool won 6-0 away.", "en") or "")
    assert "at home for Manchester United" in (why("El Liverpool ganó 2-1 hace 7 meses, mientras que el Manchester United ganó 2-0 en "
                                                   "casa hace 14 meses.") or ""), "the 2-0 was won away"
    assert "away for Liverpool" in (why("El último duelo, hace 8 meses como visitante para el Liverpool, terminó 0-6.",
                                        refs=("P:h2h.meeting.2",)) or ""), "the name after the venue"
    assert "away for Liverpool" in (why("Hace 8 meses, la victoria 0-6 fue a favor del Liverpool como visitante.",
                                        refs=("P:h2h.meeting.2",)) or "")
    # what the facts show is told
    assert why("El más reciente, hace 7 meses en la FA Cup, lo ganó el Liverpool 2-1 como visitante; hace 8 meses el Liverpool ganó 6-0 "
               "en casa, y hace 14 meses el Manchester United ganó 2-0 como visitante.") is None
    assert why("The most recent, 7 months ago, was won 2-1 by Liverpool away; 8 months ago Liverpool won 6-0 at home, and 14 months ago "
               "Manchester United won 2-0 away.", "en") is None
    assert why("El Liverpool ganó 2-1 al Manchester United como visitante hace 7 meses.", refs=("P:h2h.meeting.1",)) is None, \
        "«al Manchester United» is the other team of what is told, not who the venue is about"
    assert why("Liverpool beat Manchester United 2-1 away 7 months ago.", "en", ("P:h2h.meeting.1",)) is None
    assert why("El Manchester United perdió 0-6 en casa del Liverpool hace 8 meses.", refs=("P:h2h.meeting.2",)) is None
    assert "at home for Manchester United" in (why("El Liverpool perdió 0-2 en casa del Manchester United hace 14 meses.",
                                                   refs=("P:h2h.meeting.3",)) or "")
    assert why("Hace 7 meses el Liverpool ganó 2-1 y hace 8 meses goleó 6-0.") is None, "no venue told, nothing judged"
    # read by hand, all 344 sentences of seven days the first version refused (10-dic-2026): 18 were true. Who a venue is about:
    def told(text: str, lang: str, home: str, away: str, *meetings: tuple[int, int, int, str, str], league: str = "Serie B") -> str | None:
        cited = [F(f"P:h2h.meeting.{i}", "h2h", "h2h_meeting", home=home, away=away, months_ago=m, goals_home=gh, goals_away=ga,
                   winner=w, home_was=hw, competition=league) for i, (m, gh, ga, w, hw) in enumerate(meetings, 1)]
        return un._meeting_problem(un.fold(text), lang, cited, home, away, text)

    swansea = ((93, 2, 0, "home", "home"), (97, 1, 0, "home", "away"))
    assert told("Swansea ganó los dos últimos enfrentamientos con Bolton: 2-0 en casa hace más de 7 años y 1-0 como visitante hace más "
                "de 8 años.", "es", "Swansea", "Bolton", *swansea) is None, "«enfrentamientos con Bolton» is not Bolton at home"
    assert told("Swansea won both of the last two meetings with Bolton: 2-0 at home more than 7 years ago and 1-0 as visitors more "
                "than 8 years ago.", "en", "Swansea", "Bolton", *swansea) is None
    assert "at home for Swansea" in (told("Swansea ganó los dos últimos enfrentamientos con Bolton: 2-0 en casa hace más de 7 años y 1-0 "
                                          "en casa hace más de 8 años.", "es", "Swansea", "Bolton", *swansea) or ""), "the second was away"
    vvv = ((9, 0, 3, "away", "home"), (12, 2, 1, "home", "away"))
    assert told("El último duelo, hace 9 meses, terminó 0-3 a favor de Waalwijk jugando VVV como local; hace 12 meses VVV ganó 2-1 como "
                "visitante.", "es", "VVV Venlo", "Waalwijk", *vvv) is None, "«VVV» is VVV Venlo, not the side named before it"
    assert "at home for VVV Venlo" in (told("Hace 12 meses VVV ganó 2-1 en casa.", "es", "VVV Venlo", "Waalwijk", *vvv) or "")
    # IA-359: «como local» is read now - 18 readers' meetings of 7 days were told «como local» of a side that played them away, none true
    assert "at home for Barrow" in (told("Hace dos meses Barrow ganó 2-1 a Tamworth como local en la National League.", "es", "Barrow",
                                         "Tamworth", (2, 2, 1, "home", "away"), league="National League") or "")
    jong = ((10, 3, 0, "home", "away"), (12, 0, 1, "away", "home"))
    assert told("Hace 12 meses ganó FC OSS 1-0 con Jong AZ como local.", "es", "Jong AZ", "FC OSS", *jong, league="Eerste Divisie") is None
    assert "at home for Jong AZ" in (told("El último duelo, hace 10 meses en la Eerste Divisie, terminó 3-0 para Jong AZ como local.", "es",
                                          "Jong AZ", "FC OSS", *jong, league="Eerste Divisie") or "")
    porto = ((61, 2, 0, "home", "home"), (62, 5, 1, "home", "away"))
    assert told("El Oporto perdió 1-5 como visitante hace más de 5 años.", "es", LIV, "FC Porto", *porto) is None, \
        "«el Oporto» is nobody's name for sure: not judged, and never taken for the side named last"
    assert told("Liverpool ha ganado sus enfrentamientos previos con el Porto, el más reciente 2-0 en casa hace más de 5 años.", "es",
                LIV, "FC Porto", *porto) is None
    assert told("Avellino ganó sus dos últimos enfrentamientos contra el Sudtirol: 3-2 hace nueve meses en casa y 1-0 hace doce meses "
                "como visitante.", "es", "Avellino", "Sudtirol", (9, 3, 2, "home", "home"), (12, 1, 0, "home", "away")) is None, \
        "each «hace N meses» with its own score"
    derby = ((10, 5, 0, "home", "away"), (16, 1, 1, "draw", "home"), (23, 0, 1, "away", "away"))
    assert told("The most recent meeting, 10 months ago, was a 5-0 Derby win away from home, with a 1-1 draw 16 months ago and a 0-1 "
                "Bristol City win 23 months ago.", "en", "Derby", "Bristol City", *derby) is None, "the meeting of the score before it"
    assert "away for Bristol City" in (told("16 months ago they drew 1-1 and 23 months ago Bristol City won 1-0 away at Derby.", "en",
                                            "Derby", "Bristol City", *derby) or "")
    assert told("The latest meeting, 8 months ago, ended 1-2 in favour of Samsunspor away from home for Beşiktaş.", "en", "Beşiktaş",
                "Samsunspor", (8, 1, 2, "away", "away")) is None, "«away from home for Beşiktaş» is about Beşiktaş"
    assert "away for Iwaki" in (told("The latest meeting, 1 month ago, ended 0-2 in Iwaki's favour away from home.", "en",
                                     "Montedio Yamagata", "Iwaki", (1, 0, 2, "away", "away")) or ""), "«in Iwaki's favour» is Iwaki's"
    assert told("The latest meeting, five months ago in Copa Chile, ended 0-1 with an away win.", "en", "Universidad de Chile",
                "Union La Calera", (5, 0, 1, "away", "home"), league="Copa Chile") is None, "«Chile» of «Copa Chile» is no team"
    assert told("The latest meeting, six months ago, ended 2-3 in Almería's favour; before it came a 1-1 draw and a 2-0 home win eight "
                "months ago.", "en", "Castellón", "Almeria", (6, 2, 3, "away", "away"), (8, 2, 0, "home", "home")) is None, \
        "a clause with no name that does not go on telling of a side is about nobody we can name"
    munster = ((21, 0, 2, "away", "away"), (26, 0, 3, "away", "home"))
    assert "away for Preußen Münster" in (told("Hace 26 meses el Münster ganó 3-0 en la 2. Bundesliga, y hace 21 meses ganó 2-0 como "
                                               "visitante.", "es", "SSV Jahn Regensburg", "Preußen Münster", *munster) or ""), \
        "… and one that goes on telling of the side named before it is about that side"
    assert told("20 months ago Villa beat PSG 3-2 in the Champions League, and in the away meeting of that same edition PSG won 3-1.",
                "en", "Aston Villa", "Paris Saint Germain", (20, 3, 2, "home", "home"), (20, 1, 3, "away", "away")) is None

    # a side called by today's role in a meeting played at the other ground reads as the other team (LAB A/B of 10-dic-2026)
    paris = ((7, 1, 2, "away", "away"), (11, 2, 1, "home", "home"))
    assert "name the team" in (told("El último duelo, hace 7 meses en la Ligue 1 en el campo del Paris FC, terminó 1-2 a favor del "
                                    "visitante; hace 11 meses el PSG ganó 2-1 en casa.", "es", "Paris Saint Germain", "Paris FC", *paris,
                                    league="Ligue 1") or ""), "Paris FC won it at home: «el visitante» there was PSG"
    assert "name the team" in (told("The last meeting, 7 months ago at Paris FC, ended 1-2 to the visitors.", "en",
                                    "Paris Saint Germain", "Paris FC", *paris, league="Ligue 1") or "")
    assert told("El último duelo, hace 7 meses en el campo del Paris FC, terminó 1-2 a favor del Paris FC; hace 11 meses, en la Ligue 1, "
                "los locales ganaron 2-1.", "es", "Paris Saint Germain", "Paris FC", *paris, league="Ligue 1") is None, \
        "the meeting of 11 months ago was at today's home side's ground: «los locales» are today's"
    assert "today's role" in (told("El último duelo, hace 7 meses, terminó 1-2 a favor del visitante.", "es", "Paris Saint Germain",
                                   "Paris FC", *paris, league="Ligue 1") or ""), "no ground told: it reads both ways, and one is false"
    assert told("El último duelo, hace 7 meses, terminó 1-2 a favor del Paris FC, y el local llega mejor a este partido.", "es",
                "Paris Saint Germain", "Paris FC", *paris, league="Ligue 1") is None, "a clause that tells no meeting: today's home side"
    assert told("El último duelo, hace 7 meses, terminó 1-2 a favor del visitante de hoy.", "es", "Paris Saint Germain", "Paris FC",
                *paris, league="Ligue 1") is None
    away_win = ((4, 3, 2, "home", "away"), (20, 2, 0, "home", "home"))
    assert told("El último duelo, hace 4 meses, lo ganó el local 3-2 como visitante; hace 20 meses ganó 2-0 en casa.", "es",
                "Always Ready", "Gualberto Villarroel SJ", *away_win) is None, "«el local … como visitante»: today's home side, away then"
    assert "away for Always Ready" in (told("Hace 20 meses el local ganó 2-0 como visitante.", "es", "Always Ready",
                                            "Gualberto Villarroel SJ", *away_win) or ""), "… and judged as any name is"
    assert told("The most recent meeting, 4 months ago, ended 3-2 for Always Ready, who were the away side.", "en", "Always Ready",
                "Gualberto Villarroel SJ", *away_win) is None, "«who were the away side» says where it played: a venue, and a true one"
    assert "at home for Always Ready" in (told("The most recent meeting, 4 months ago, ended 3-2 for Always Ready, who were the home "
                                               "side.", "en", "Always Ready", "Gualberto Villarroel SJ", *away_win) or "")
    assert told("4 months ago Always Ready won 3-2 in a match where the home side was the away team.", "en", "Always Ready",
                "Gualberto Villarroel SJ", *away_win) is None, "the home side of today, away then: said, and true"
    # the replay of seven days read again (10-dic-2026): what the first rule on role words refused by chance and no check judged
    kosice = ((3, 2, 2, "draw", "away"), (10, 1, 1, "draw", "home"))
    assert "at home for FK Košice" in (told("The latest meeting, 3 months ago, ended 2-2 in Košice, with Košice as the away side on that "
                                            "occasion.", "en", "FK Košice", "Podbrezová", *kosice) or ""), "the ground by its owner's name"
    assert told("The meeting 10 months ago ended 1-1 in Košice.", "en", "FK Košice", "Podbrezová", *kosice) is None
    assert told("El duelo de hace 10 meses terminó 1-1 en Košice, y el de hace 3 meses 2-2 en Podbrezová.", "es", "FK Košice",
                "Podbrezová", *kosice) is None
    assert "at home for Podbrezová" in (told("El duelo de hace 10 meses terminó 1-1 en Podbrezová.", "es", "FK Košice", "Podbrezová",
                                             *kosice) or "")
    assert told("The meeting 3 months ago ended 2-2, in Košice's favour on away goals.", "en", "FK Košice", "Podbrezová",
                *kosice) is None, "«in Košice's favour» is no ground"
    palace = ((19, 2, 5, "away", "away"), (25, 0, 3, "away", "home"))
    city = ("Crystal Palace W", "Manchester City W")
    assert "away for Manchester City W" in (told("City ganó los dos últimos enfrentamientos con Palace: 5-2 como visitante hace 19 meses "
                                                 "y 3-0 en Palace hace más de 2 años.", "es", *city, *palace) or ""), \
        "«City» against Crystal Palace is Manchester City: the 5-2 was at its own ground (LAB A/B of 10-dic-2026)"
    assert told("City ganó los dos últimos enfrentamientos con Palace: 5-2 en casa hace 19 meses y 3-0 en Palace hace más de 2 años.",
                "es", *city, *palace) is None
    assert told("Como contra el Real Madrid, la Real Sociedad ganó 2-0 en casa hace 3 meses.", "es", "Real Sociedad", "Getafe",
                (3, 2, 0, "home", "home")) is None
    assert told("Como el Real Madrid, ganó 2-0 como visitante hace 3 meses.", "es", "Real Sociedad", "Getafe",
                (3, 2, 0, "home", "home")) is None, "«Real Madrid» is not Real Sociedad: nobody's for sure, not judged"
    casa = ((7, 1, 1, "draw", "away"), (11, 3, 1, "home", "home"))
    assert told("El último duelo, hace siete meses en la Primeira Liga, terminó 1-1 con el Rio Ave como visitante; el anterior, hace once "
                "meses, fue una victoria 3-1 del Rio Ave en casa.", "es", "Rio Ave", "Casa Pia", *casa, league="Primeira Liga") is None, \
        "«en casa» does not name Casa Pia: a word of a name only where it is written with a capital"
    assert "at home for Casa Pia" in (told("El duelo de hace once meses terminó 3-1 en Casa Pia.", "es", "Rio Ave", "Casa Pia", *casa,
                                           league="Primeira Liga") or "")
    lustenau = ((4, 1, 2, "away", "away"), (31, 2, 1, "home", "away"))
    assert "away for Austria Lustenau" in (told("El más reciente, hace 4 meses, terminó 1-2 con victoria del visitante Austria Lustenau, "
                                                "que entonces jugaba fuera.", "es", "Wolfsberger AC", "Austria Lustenau", *lustenau) or "")
    colon = ((0, 0, 2, "away", "away"), (1, 0, 1, "away", "away"), (4, 4, 1, "home", "home"))
    assert "away for Colón" in (told("0 months ago Colón beat Atenas 2-0 as Atenas's host, and 1 month ago it won 1-0 as the away side; "
                                     "4 months ago Atenas won 4-1 at home.", "en", "Atenas", "Colón", *colon) or ""), \
        "«as Atenas's host» is not who «it» is"
    # IA-342 (second LAB A/B of 10-dic-2026, the branch's own sentences): a bare score at a ground told, its host's goals second
    wels = ("WSPG Wels", "SKN ST. Polten", (1, 1, 2, "away", "away"), (7, 0, 1, "away", "away"))
    assert "host's goals second" in (told("El último duelo, hace un mes en 2. Liga, terminó 1-2 en el campo de St. Pölten.", "es",
                                          *wels) or ""), "St. Pölten won it 2-1 at home: «1-2» there reads as the visitor's win"
    assert "host's goals second" in (told("The latest meeting, one month ago in the 2. Liga, ended 1-2 on St. Pölten's ground.", "en",
                                          *wels) or "")
    assert told("El último duelo, hace un mes en 2. Liga, terminó 2-1 en el campo de St. Pölten.", "es", *wels) is None
    assert told("El último duelo, hace un mes, terminó 1-2 a favor de St. Pölten en el campo de St. Pölten.", "es", *wels) is None, \
        "who won is said"
    assert told("El Wels terminó 1-2 en el campo de St. Pölten hace un mes.", "es", *wels) is None, "the score is the side's named before it"
    assert told("El duelo de hace un mes terminó 1-2 en el campo de St. Pölten y el de hace siete meses 0-1 también allí.", "es",
                *wels) is not None
    assert "at home for WSPG Wels" in (told("El último duelo, hace un mes, terminó 1-2 en el campo de Wels.", "es", *wels) or ""), \
        "the ground itself is still judged first"
    legia = ("Legia Warszawa", "Pogon Szczecin", (5, 1, 0, "home", "away"), (8, 2, 0, "home", "away"), (14, 1, 0, "home", "home"))
    assert told("Legia won 1-0 away at Pogon 5 months ago and 2-0 away at Pogon 8 months ago; 14 months ago Legia won 1-0 at home.", "en",
                *legia) is None, "«…and 2-0 away at Pogon» goes on telling Legia's wins: its own score"
    assert "at home for Pogon Szczecin" in (told("Legia won 1-0 at Pogon's ground 14 months ago.", "en", *legia) or ""), \
        "«at Pogon's ground» is a ground"

    unknown = (F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=1, goals_away=2, winner="away", home_was=None,
                 months_ago=7, competition="FA Cup"),)
    no_ground = un.check_sentence(un.SentenceOut(text="El Liverpool ganó 2-1 como visitante hace 7 meses.", refs=["P:h2h.meeting.1"]),
                                  lang="es", section="h2h", inp=inp(facts=unknown, news=()))
    assert "does not give" in (no_ground or ""), "a meeting whose fact has no ground has none to tell"


def test_a_draw_is_level_and_a_win_is_not_ia342() -> None:
    for lang, text in (("es", "El último duelo fue un empate 4-1 en la liga."), ("es", "Ganó 1-1 al Chelsea."), ("es", "Perdió 0-0 en casa."),
                       ("en", "It was a 2-1 draw."), ("en", "The latest meeting was a 1-1 win for Leeds."), ("en", "They lost 2-2 at home.")):
        assert "level" in (un._score_word_problem(un.fold(text), lang) or ""), text
    for lang, text in (("es", "Empataron 1-1 y luego ganó 2-0."), ("es", "Tras el empate, 2-1 ganó el local."),
                       ("es", "Ganó 1-1 en la tanda de penales."), ("es", "Su registro es 2-1-2 y viene de un empate 2-2."),
                       ("es", "Viene de una victoria 2-1 y de un empate 0-0."), ("en", "They drew 2-2 and then won 3-1."),
                       ("en", "A 1-1 win on penalties."), ("en", "A 3-2 away win and a 1-1 draw."),
                       ("en", "They won 2-2 on aggregate after extra time.")):
        assert un._score_word_problem(un.fold(text), lang) is None, text
    bad = un.check_sentence(un.SentenceOut(text="El Liverpool ganó 1-1 al Manchester United hace 7 meses.", refs=["P:h2h.meeting.1"]),
                            lang="es", section="h2h", inp=inp(facts=(F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV,
                                                                    goals_home=1, goals_away=1, winner="draw", home_was="home",
                                                                    months_ago=7, competition="FA Cup"),), news=()))
    assert "level score" in (bad or "")


def test_a_page_label_of_the_research_is_not_an_outlet_ia345() -> None:
    """IA-345: «Según R1, …» - the label the research gives a page it read, copied from a claim as if it were its source."""
    probable = inp(news=(news(102, "PROBABLE", "Según R1, Mohamed Salah está en duda por unas molestias en el tobillo.", source="marca.com"),))
    for lang, text in (("es", "Según R1, Mohamed Salah está en duda por unas molestias en el tobillo."),
                       ("es", "Según la lista de bajas de R2, Mohamed Salah está en duda, una información sin confirmar."),
                       ("en", "According to R1, Mohamed Salah is a doubt with discomfort in his ankle.")):
        why = un.check_sentence(un.SentenceOut(text=text, refs=["E:102"]), lang=lang, section="away", inp=probable)
        assert why is not None and "only the system says" in why, text
    named = un.check_sentence(un.SentenceOut(text="Según marca.com, Mohamed Salah está en duda por unas molestias en el tobillo.",
                                             refs=["E:102"]), lang="es", section="away", inp=probable)
    assert named is None, named
    outlet = inp(news=(news(102, "PROBABLE", "Según R7, Mohamed Salah está en duda por unas molestias en el tobillo.", source="R7"),))
    assert un.check_sentence(un.SentenceOut(text="Según R7, Mohamed Salah está en duda por unas molestias en el tobillo.", refs=["E:102"]),
                             lang="es", section="away", inp=outlet) is None, "an outlet called R7 is a name"
    assert "«Según R1»" in un.SYSTEM


def test_a_name_written_with_its_own_letters_is_the_sides_name_ia346() -> None:
    """The LAB A/B of 11-dic-2026: «Brøndby visita a Nykobing FC en el partido de vuelta», of a second leg Brøndby hosts, passed every
    check - the provider's «Brondby» written with its ø was nobody's name, and no check of a side read the sentence."""
    assert (un.fold("Brøndby"), un.fold("Śląsk Wrocław"), un.fold("Đorđe"), un.fold("Bal\u0131kesirspor")) == (
        "brondby", "slask wroclaw", "dorde", "balikesirspor")
    assert un._raw_index("Brøndby ganó") is not None and len(un.fold("Brøndby ganó")) == len("Brøndby ganó")
    leg = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=6, away_goals=1)
    of = inp(news=(), home="Brondby", away="Nykobing FC", competition="DBU Pokalen",
             facts=(F("P:fixture", "summary", "match_intro", competition="DBU Pokalen", round="Quarter-finals"), leg))

    def said(text: str, lang: str = "es") -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture", leg.ref]), lang=lang, section="summary", inp=of) or ""

    assert "tells Nykobing FC as today's host" in said("Brøndby visita a Nykobing FC en el partido de vuelta de los cuartos de final de la "
                                                       "DBU Pokalen, tras ganar 6-1 en la ida.")
    assert said("Brøndby recibe a Nykobing FC en el partido de vuelta de los cuartos de final de la DBU Pokalen, tras ganar 6-1 en la ida.") == ""
    # … and what today's winner takes, in a second leg, is the tie's to say (the same LAB: «el ganador de este partido se queda con el título»)
    assert "PrediGol writes itself" in said("En esta vuelta, el ganador de este partido se queda con la eliminatoria.")
    assert "PrediGol writes itself" in said("Whoever wins today takes the tie.", "en")
    assert said("El ganador de la eliminatoria se medirá al vencedor de la otra llave.") == ""


def test_the_ground_told_before_after_is_todays_ia339() -> None:
    """The fifth knockout LAB (11-dic-2026): «…with Atenas hosting Colón at home after Colón won the first leg 2-0 on its own ground» was
    refused as «the first leg at home for Atenas». What stands before «after» / «tras» is today's match; the first leg comes after it."""
    leg = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=0, away_goals=2)
    of = inp(news=(), home="Atenas", away="Colón", competition="Segunda División",
             facts=(F("P:fixture", "summary", "match_intro", competition="Segunda División", round="Final"), leg))

    def said(text: str, lang: str) -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture", leg.ref]), lang=lang, section="summary", inp=of) or ""

    assert said("The second leg of the Segunda División final, with Atenas hosting Colón at home after Colón won the first leg 2-0 on its "
                "own ground.", "en") == ""
    assert said("Atenas recibe a Colón en casa tras la victoria 2-0 de Colón en la ida, jugada en su propio campo.", "es") == ""
    assert "the first leg at home for Atenas" in said("Atenas won nothing at home in the first leg, which Colón took 2-0.", "en")
    assert "the first leg at home for Atenas" in said("Atenas jugó en casa la ida, que Colón ganó 2-0.", "es")


def test_the_goals_of_the_latest_matches_are_not_a_top_scorer_ia349() -> None:
    """IA-349 (seven days of readers' chronicles to 11-dic-2026): 938 sentences of 498 matches called the story's ``top_scorer`` «su
    máximo goleador» - a player picked for his minutes, with his goals in ten matches at most. The fact is told as what it is, in the
    words handed with it, and no sentence calls a player the top scorer unless a piece of news it cites does."""
    scorer = F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=3, minutes=895, matches=9)
    facts = (*FACTS, scorer)
    said = un.spelled_out(scorer, MU, LIV)
    assert said == {"said_es": "3 goles en 9 partidos recientes", "said_en": "3 goals in 9 recent matches", "never": un.SCORER_NEVER}
    one = F("P:dossier.players.home", "home", "top_scorer", side="home", team=MU, player="Kobbie Mainoo", goals=1, minutes=90, matches=1)
    assert un.spelled_out(one, MU, LIV)["said_es"] == "1 gol en 1 partido reciente" and un.spelled_out(one, MU, LIV)["said_en"] == "1 goal in 1 recent match"
    old = F("P:dossier.players.home", "home", "top_scorer", side="home", team=MU, player="Kobbie Mainoo", goals=2, minutes=400)
    assert un.spelled_out(old, MU, LIV) == {"never": un.SCORER_NEVER}, "a story read before IA-349 has no matches: only what not to say"
    assert "top scorer" not in un.GLOSSARY["top_scorer"] and "[said_es]" in un.GLOSSARY["top_scorer"] and "[never]" in un.GLOSSARY["top_scorer"]
    assert "its top scorer" not in un.SYSTEM and "máximo goleador" not in un.SYSTEM, "what the prompt states, the model repeats"

    def why(text: str, lang: str = "es", refs: tuple[str, ...] = ("P:dossier.players.away",), news: tuple[Any, ...] = ()) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="away", inp=inp(facts=facts, news=news))

    for text in ("Su máximo goleador es Mohamed Salah, con 3 goles en 895 minutos.",
                 "Mohamed Salah es el máximo goleador del equipo con 3 goles en 895 minutos.",
                 "El máximo goleador, Mohamed Salah, tiene 3 goles en 895 minutos.",
                 "Mohamed Salah encabeza su anotación con 3 goles en 895 minutos.",
                 "Mohamed Salah, goleador del equipo, suma 3 goles.", "Su goleador es Mohamed Salah, con 3 goles.",
                 "Mohamed Salah es el pichichi del Liverpool con 3 goles.", "La referencia goleadora es Mohamed Salah, con 3 goles.",
                 "Mohamed Salah es el principal anotador, con 3 goles."):
        assert "top scorer" in (why(text) or ""), text
    for text in ("Their top scorer is Mohamed Salah, with 3 goals in 895 minutes.", "Mohamed Salah is the top scorer with 3 goals.",
                 "Mohamed Salah, Liverpool's leading scorer, has 3 goals.", "Mohamed Salah leads their scoring with 3 goals.",
                 "Mohamed Salah is their top goalscorer with 3 goals.", "Mohamed Salah tops the scoring charts with 3 goals."):
        assert "top scorer" in (why(text, "en") or ""), text
    # told as the fact gives it
    assert why("Mohamed Salah lleva 3 goles en 9 partidos recientes.") is None
    assert why("Mohamed Salah ha marcado 3 goles en 9 partidos recientes, en 895 minutos.") is None
    assert why("Mohamed Salah has 3 goals in 9 recent matches.", "en") is None
    assert why("Mohamed Salah, a forward who has scored 3 goals in 9 recent matches, travels with the squad.", "en") is None
    assert "numbers not in what it cites" in (why("Mohamed Salah lleva 12 goles en 9 partidos recientes.") or "")
    # a word that is not the claim
    assert why("El Liverpool es el equipo más goleador ante este rival: 3 victorias en 8 enfrentamientos.", refs=("P:h2h",)) is None
    assert why("Mohamed Salah, a scorer in 9 recent matches with 3 goals, is in the squad.", "en") is None
    # the outlet's own claim: told with its source, as any news
    claim = news(105, "CONFIRMED", "Mohamed Salah, máximo goleador del Liverpool, entra en la convocatoria.")
    assert why("Según Marca, Mohamed Salah, máximo goleador del Liverpool, entra en la convocatoria.", refs=("E:105",), news=(claim,)) is None
    assert "top scorer" in (why("Según Marca, Mohamed Salah, máximo goleador del Liverpool, es duda.", refs=("E:102",),
                                news=(news(102, "PROBABLE", DOUBT),)) or ""), "a piece of news that does not say it"


def test_who_hosts_today_ia346() -> None:
    """IA-346: the fourth knockout LAB (11-dic-2026) wrote the story's away side as today's host in two second legs of seven - «…en el
    que Colón recibe a Atenas tras ganar la ida 2-0 en su campo» of a second leg Atenas hosts: the first leg's ground carried over to
    today. Only a verb of today between the two sides' names is read; a past match is another check's."""
    won = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=0, away_goals=2)  # today's away side won it at its ground
    drawn = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=1, away_goals=1)

    def said(text: str, lang: str, home: str, away: str, *more: story.Fact, **intro: Any) -> str:
        of = inp(news=(), home=home, away=away, competition="Segunda División",
                 facts=(F("P:fixture", "summary", "match_intro", competition="Segunda División", round="Final", **intro), *more))
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture"]), lang=lang, section="summary", inp=of) or ""

    for lang, home, away, leg, text in (
            ("es", "Atenas", "Colón", won, "Partido de vuelta de la final de la Segunda División, en el que Colón recibe a Atenas tras ganar la ida en su campo."),
            ("en", "Atenas", "Colón", won, "The second leg of the Segunda División final, with Colón at home to Atenas after winning the first leg at its own ground."),
            ("es", "Gwangju FC", "Seoul E-Land FC", drawn, "La final se juega en partido de vuelta: Gwangju FC visita a Seoul E-Land FC tras el empate de la ida."),
            ("en", "Gwangju FC", "Seoul E-Land FC", drawn, "The final is a second leg: Gwangju FC visits Seoul E-Land FC after a draw in the first leg."),
            ("es", "Atenas", "Colón", won, "Colón, que recibe a Atenas, llega invicto a la final."),
            ("en", "Atenas", "Colón", won, "Colón are at home to Atenas in the final.")):
        why = said(text, lang, home, away, leg)
        assert f"tells {away} as today's host" in why and f"{home} is at home today" in why and "first leg was played at the other ground" in why, text
        assert "today's host" not in said(text, lang, home, away, leg, neutral=True), "on neutral ground nobody hosts"
        assert "today's host" not in said(text, lang, away, home, leg), f"true the other way round: {text}"
    assert "first leg" not in said("Colón recibe a Atenas en la final.", "es", "Atenas", "Colón"), "no first leg to tell of"
    for lang, text in (("es", "Atenas juega la ida en casa; en la vuelta, Colón recibirá a Atenas."),
                       ("en", "Atenas play the first leg at home, and Colón will host Atenas in the return leg.")):
        assert "today's host" not in said(text, lang, "Atenas", "Colón"), f"the return leg of a first leg is the away side's: {text}"
    for lang, text in (("es", "En la vuelta de la final, Colón recibirá a Atenas."), ("en", "Colón will host Atenas in the return leg of the final.")):
        assert "today's host" not in said(text, lang, "Atenas", "Colón")
        assert "today's host" in said(text, lang, "Atenas", "Colón", won), f"in the return leg itself it is today's match: {text}"
    assert "today's host" in said("Colón recibe a Atenas en la final.", "es", "Atenas", "Colón")
    for lang, text in (("es", "Atenas recibe a Colón en el partido de vuelta de la final."),
                       ("es", "En la ida, Colón recibe a Atenas y deja la final abierta."),  # the present tense of another match
                       ("es", "Colón recibió a Atenas en la ida de la final."),
                       ("en", "Colón hosted Atenas in the first leg of the final."),
                       ("en", "Colón visits Atenas for the second leg of the final."),
                       ("en", "The most recent meeting, a defeat for Atenas away to Colón, was the first leg of the final."),
                       ("en", "A defeat for Colón at home to Atenas would be its first of the final.")):
        assert "today's host" not in said(text, lang, "Atenas", "Colón", won), text


def test_where_today_is_played_ia357() -> None:
    """IA-357: the LAB A/B of IA-351 (13-dic-2026) wrote of the second leg of Liga MX's final, at Chivas's ground: «…es el partido de
    vuelta de la serie, que se juega en el estadio de Cruz Azul» - the first leg was Cruz Azul's. The ground of a past match, of the
    return leg of today's first leg, and the home side's own ground stay."""
    won = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=1, away_goals=2)  # Cruz Azul won it at its own ground

    def said(text: str, lang: str, *more: story.Fact, home: str = "Guadalajara Chivas", away: str = "Cruz Azul", **intro: Any) -> str:
        of = inp(news=(), home=home, away=away, competition="Liga MX",
                 facts=(F("P:fixture", "summary", "match_intro", competition="Liga MX", round="Apertura - Final", **intro), *more))
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture"]), lang=lang, section="summary", inp=of) or ""

    for lang, text in (
            ("es", "La final del Apertura de la Liga MX es el partido de vuelta de la serie, que se juega en el estadio de Cruz Azul."),
            ("es", "La vuelta de la final se disputa en casa del Cruz Azul."),
            ("es", "Guadalajara Chivas juega la final en el campo de Cruz Azul."),
            ("en", "The Liga MX Apertura final is the second leg of the tie, played at Cruz Azul's stadium."),
            ("en", "The second leg of the final is at the home of Cruz Azul.")):
        why = said(text, lang, won)
        assert "puts today's match at Cruz Azul's ground" in why and "Guadalajara Chivas is at home today" in why, text
        assert "today's match at" not in said(text, lang, won, neutral=True), "on neutral ground nobody hosts"
        assert "today's match at" not in said(text, lang, won, home="Cruz Azul", away="Guadalajara Chivas"), f"the home side's ground: {text}"
    for lang, text in (
            ("es", "Cruz Azul ganó la ida 2-1 en el estadio de Cruz Azul."),  # a match already played
            ("es", "El encuentro más reciente, hace 1 mes, terminó 0-0 en casa de Cruz Azul."),
            ("es", "La ida, en el estadio de Cruz Azul, la ganó Cruz Azul 2-1."),
            ("en", "The first leg, at Cruz Azul's stadium, was a 2-1 win for Cruz Azul."),
            ("en", "The latest meeting ended 1-1 at Cruz Azul's ground."),
            ("es", "Guadalajara Chivas recibe a Cruz Azul en su estadio en la vuelta de la final.")):
        assert "today's match at" not in said(text, lang, won), text
    for lang, text in (("es", "La vuelta se jugará en el estadio de Cruz Azul."), ("en", "The return leg will be played at Cruz Azul's ground.")):
        assert "today's match at" not in said(text, lang), f"the return leg of a first leg is the away side's: {text}"
        assert "today's match at" in said(text, lang, won), f"in the return leg itself it is today's match: {text}"



def test_a_streak_of_every_match_is_not_a_streak_at_a_ground_ia359() -> None:
    """IA-359: the v4 LAB of IA-355 (13-dic-2026) and 7 days of readers' chronicles told streaks of every match as streaks at one ground -
    «…corta su racha de 4 partidos sin ganar en casa» of KV Mechelen (won 3 of its last 5 at home), «…racha de cuatro partidos sin perder
    fuera de casa» of Jagiellonia (two of the four at home), «lleva cuatro partidos sin perder como visitante» of Albirex Niigata. Only a
    cited ``venue_record`` of that side, at the ground it plays today, can hold one; a streak and a record side by side are two facts."""
    def said(text: str, lang: str, home: str, away: str, *facts: story.Fact) -> str:
        of = inp(news=(), home=home, away=away, facts=facts)
        refs = sorted({f.ref for f in facts})
        return un.check_sentence(un.SentenceOut(text=text, refs=refs), lang=lang, section="summary", inp=of) or ""

    def run(side: str, team: str, n: int, kind: str = "streak_winless") -> story.Fact:
        return F(f"P:dossier.teams.{side}.streaks", side, kind, side=side, team=team, n=n)

    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    refused = "tells a streak"
    # the LAB of IA-355 and the readers' chronicles: false, refused
    mech, usg = "KV Mechelen", "Union St. Gilloise"
    why = said("Conviene observar si el KV Mechelen corta su racha de 4 partidos sin ganar en casa.", "es", mech, usg, run("home", mech, 4),
               record("home", mech, 5, 3, 0, 2))
    assert refused in why and "at home of the home side" in why, why
    kor, jag = "Korona Kielce", "Jagiellonia"
    assert refused in said("Otro punto a seguir es si Jagiellonia mantiene su racha de cuatro partidos sin perder fuera de casa.", "es",
                           kor, jag, run("away", jag, 4, "streak_unbeaten"), record("away", jag, 5, 2, 1, 2))
    avs, por = "AVS", "Portimonense"
    assert refused in said("Conviene observar si el AVS pone fin a su sequía sin victorias en casa, donde ha ganado 2 de sus últimos 5 "
                           "partidos.", "es", avs, por, run("home", avs, 6), record("home", avs, 5, 2, 2, 1))
    osn, stp = "VfL Osnabrück", "FC St. Pauli"
    assert refused in said("Conviene observar si el Osnabrück cambia su registro frente a un St. Pauli que no ha perdido en sus dos últimos "
                           "resultados fuera.", "es", osn, stp, record("away", stp, 5, 0, 3, 2))
    jub, alb = "Jubilo Iwata", "Albirex Niigata"
    assert refused in said("Albirex Niigata, de la J2 League, lleva cuatro partidos sin perder como visitante.",
                           "es", jub, alb, run("away", alb, 4, "streak_unbeaten"))
    lev, ast = "Levadiakos", "Asteras Tripolis"
    assert refused in said("Levadiakos lleva cuatro partidos sin ganar en casa y gana una de sus últimas cuatro como local.", "es",
                           lev, ast, run("home", lev, 4), record("home", lev, 4, 1, 1, 2))
    assert refused in said("Al-Wasl llega con una racha de cinco partidos sin perder como local.", "es", "Al-Wasl FC", "Al-Ittihad FC",
                           run("home", "Al-Wasl FC", 5, "streak_unbeaten"))
    assert refused in said("Antofagasta llega con cinco victorias seguidas como local, mientras San Luis suma diez partidos sin perder.",
                           "es", "Antofagasta", "San Luis", run("home", "Antofagasta", 5, "streak_unbeaten"),
                           run("away", "San Luis", 10, "streak_unbeaten"))
    assert refused in said("Jagiellonia are unbeaten in four away from home.", "en", kor, jag, run("away", jag, 4, "streak_unbeaten"))
    assert refused in said("Mechelen are on a four-match winless run at home.", "en", mech, usg, run("home", mech, 4),
                           record("home", mech, 5, 3, 0, 2))
    # a streak at the OTHER ground of the side: no fact gives it (with its record of home cited, IA-338 refuses it first)
    assert refused in said("KV Mechelen lleva cuatro partidos sin ganar fuera de casa.", "es", mech, usg, run("home", mech, 4))
    assert "away record of the home side" in said("KV Mechelen lleva cuatro partidos sin ganar fuera de casa.", "es", mech, usg,
                                                  run("home", mech, 4), record("home", mech, 5, 0, 2, 3))
    # held by the cited record, at the side's ground of today: stands
    assert refused not in said("KV Mechelen lleva cinco partidos sin ganar en casa.", "es", mech, usg, run("home", mech, 7),
                               record("home", mech, 5, 0, 2, 3))
    assert refused not in said("Castellón ha ganado cuatro partidos y empatado dos como visitante, sin perder fuera de casa en esos seis "
                               "encuentros.", "es", "Cordoba", "Castellón", run("away", "Castellón", 10, "streak_unbeaten"),
                               record("away", "Castellón", 6, 4, 2, 0))
    assert refused not in said("At home they are unbeaten in five.", "en", mech, usg, run("home", mech, 5, "streak_unbeaten"),
                               record("home", mech, 5, 3, 2, 0))
    # ... but not over more matches than the record holds
    assert refused in said("KV Mechelen lleva seis partidos sin ganar en casa.", "es", mech, usg, run("home", mech, 6),
                           record("home", mech, 5, 0, 2, 3))
    # a streak and a record side by side, or the match's ground: two facts, not judged (real sentences of 7 days)
    for text in ("Lleva cuatro partidos sin perder y en casa ha ganado sus cinco últimos encuentros.",
                 "Lleva diez partidos sin perder y como visitante ganó sus cuatro encuentros.",
                 "En casa ha ganado sus cuatro partidos y lleva nueve encuentros sin perder.",
                 "Ha ganado seis de sus siete partidos en casa y lleva siete sin perder.",
                 "KV Mechelen lleva cuatro partidos sin ganar antes de jugar en casa ante el líder.",
                 "Lleva ocho partidos sin ganar, y en casa registra una victoria y cuatro derrotas en sus últimos cinco encuentros."):
        assert refused not in said(text, "es", mech, usg, run("home", mech, 4), record("home", mech, 5, 1, 0, 4)), text
    assert refused not in said("Mechelen are winless in four and have won three of their last five at home.", "en", mech, usg,
                               run("home", mech, 4), record("home", mech, 5, 3, 0, 2))
    # a club's name is not a streak: «…al Folkestone Invicta en casa» (3 readers' chronicles of 7 days)
    dag, dor = "Dagenham & Redbridge", "Dorking Wanderers"

    def res(side: str, team: str, order: int, venue: str, outcome: str, opponent: str, gf: int, ga: int) -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, opponent=opponent, venue=venue, goals_for=gf,
                 goals_against=ga, outcome=outcome, competition="National League", order=order)

    assert refused not in said("Ganó 3-1 al Folkestone Invicta en casa; antes empató 0-0 como visitante con el Salisbury y ganó 4-1 al "
                               "Tonbridge Angels en casa.", "es", dag, dor, res("home", dag, 1, "home", "W", "Folkestone Invicta", 3, 1),
                               res("home", dag, 2, "away", "D", "Salisbury", 0, 0), res("home", dag, 3, "home", "W", "Tonbridge Angels", 4, 1))
    # the side's last results, cited in order, can hold a streak at a ground too - also at the ground it does not play today
    shef, bur = "Sheffield Utd", "Burnley"
    lost_away = (res("away", bur, 1, "home", "D", "Leeds", 1, 1), res("away", bur, 2, "away", "L", "Wrexham", 0, 2),
                 res("away", bur, 3, "away", "D", "Hull City", 1, 1))
    assert refused not in said("Burnley no ha ganado en sus dos últimos partidos como visitante ni en su último partido.", "es", shef, bur,
                               *lost_away)
    won_away = (lost_away[0], res("away", bur, 2, "away", "W", "Wrexham", 2, 0), lost_away[2])
    assert refused in said("Burnley no ha ganado en sus dos últimos partidos como visitante ni en su último partido.", "es", shef, bur,
                           *won_away)
    assert refused in said("Burnley no ha ganado en sus dos últimos partidos como visitante.", "es", shef, bur, lost_away[1]), \
        "results with one missing in the order hold nothing"
    # IA-338 reads «como local» now: the away side's record told «como local» (6 readers' sentences of 7 days, none true)
    gor = "Gornik Zabrze"
    assert "home record of the away side" in said("Como local ha ganado 1 de sus últimos 4 partidos, con dos empates y una derrota.", "es",
                                                  "Pogon Szczecin", gor, record("away", gor, 4, 1, 2, 1))
    assert "home record" not in said("Como local ha ganado 1 de sus últimos 4 partidos, con dos empates y una derrota.", "es", gor,
                                     "Pogon Szczecin", record("home", gor, 4, 1, 2, 1))


def test_a_score_is_the_score_of_a_match_the_sentence_cites_ia380() -> None:
    """IA-380: the readers' chronicle of Benfica - SC Braga (14-dic-2026) told the Taça da Liga semi-final, which ended 1-3, as «Braga
    ganó 3-2»: the 3 of the 1-3 and the 2 of the 2-2 told beside it are in what it cites, so the check of numbers let it through. A score
    is a pair, and the pair must be one of the cited matches' scores, whichever side's goals come first."""
    ben, bra = "Benfica", "SC Braga"
    m1 = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=ben, away=bra, goals_home=2, goals_away=2, winner="draw", home_was="home",
           months_ago=7, competition="Primeira Liga", after_extra_time=None)
    m2 = F("P:h2h.meeting.2", "h2h", "h2h_meeting", home=ben, away=bra, goals_home=1, goals_away=3, winner="away", home_was="home",
           months_ago=11, competition="Taça da Liga", after_extra_time=None)
    of = inp(news=(), home=ben, away=bra, facts=(m1, m2))

    def said(text: str, lang: str = "es") -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=[m1.ref, m2.ref]), lang=lang, section="h2h", inp=of) or ""

    refused = "tells a score that none of the matches it cites ended with"
    published = ("El último duelo, hace 7 meses en la Primeira Liga, terminó 2-2 en el campo del Benfica; hace 11 meses, en la Taça da "
                 "Liga, Braga ganó {} en el campo del Benfica.")
    assert refused in said(published.format("3-2")) and "'3-2'" in said(published.format("3-2"))
    assert refused in said("The latest meeting, 7 months ago in the Primeira Liga, ended 2-2 at Benfica; 11 months ago in the Taça da Liga, "
                           "Braga won 3-2 at Benfica.", "en")
    for right in ("3-1", "1-3"):
        assert said(published.format(right)) == "", right
    # the scores of the cited facts only, and every kind of match fact: a result, a meeting, the first leg of a tie
    res = F("P:results.home.2", "home", "result", side="home", team="Carrarese", opponent="Juve Stabia", venue="home", goals_for=3,
            goals_against=1, outcome="W", competition="Serie B", order=2)
    leg = F("P:context.first_leg", "summary", "first_leg", home_goals=2, away_goals=0, home="A", away="B")
    assert refused in (un._score_pair_problem(un.fold("Antes del 2-0 en Cesena, ganó 3-1 al Juve Stabia en casa."), [res]) or ""), (
        "the 2-0 of a match the sentence does not cite")
    assert un._score_pair_problem(un.fold("Ganó 3-1 al Juve Stabia en casa."), [res]) is None
    assert un._score_pair_problem(un.fold("La ida terminó 2-0 y la vuelta se juega hoy."), [leg]) is None
    assert un._score_pair_problem(un.fold("La ida terminó 0-2."), [leg]) is None, "either side's goals first: who won is IA-342's"
    # not a score: a record of wins, draws and defeats, a season, a decimal
    form = F("P:form.home", "home", "form", side="home", team="Real Betis", sequence="WWWDDL", n=6, goals_for=2.0, goals_against=1.33)
    last = F("P:results.home.1", "home", "result", side="home", team="Real Betis", opponent="Como", venue="home", goals_for=0,
             goals_against=0, outcome="D", competition="UEFA Champions League", order=1)
    assert un._score_pair_problem(un.fold("Betis's last six results are a 3-2-1 record: the latest was a 0-0 draw with Como."),
                                  [form, last]) is None
    assert un._score_pair_problem(un.fold("En la temporada 2025-26 empató 0-0 con el Como."), [last]) is None
    # a sentence that cites no match, or a news item that writes the score itself: not this check's
    assert un._score_pair_problem(un.fold("Ganó 4-1 en su último partido."), [form]) is None
    assert un._score_pair_problem(un.fold("Según Marca, ganó 4-1 al Como."), [last], [un.fold("El Betis ganó 4-1 al Como.")]) is None
    assert refused in (un._score_pair_problem(un.fold("Según Marca, ganó 4-2 al Como."), [last], [un.fold("El Betis ganó 4-1.")]) or "")



def test_a_record_at_one_ground_is_not_all_its_matches_there_ia386() -> None:
    """IA-386: the record at one ground is the side's matches there among its last ten - its last ones there - and 14 days of readers'
    chronicles told it as all of them: «Como local ha ganado sus cinco partidos disputados» (Benfica, 14-dic), «Como visitante ha perdido
    sus cinco partidos», «…y ha ganado tres de sus cinco partidos como visitante» after «En sus últimos seis partidos…». Told as the last
    or the recorded ones it stands; so does a count with no total in it, or one of the meetings (IA-381's)."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def form(side: str, team: str, seq: str) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"))

    def why(text: str, lang: str, *facts: story.Fact) -> str:
        return un._ground_total_problem(un.fold(text), lang, list(facts)) or ""

    whole = "as all of its matches there"
    ben, brg = record("home", "Benfica", 5, 5, 0, 0), record("away", "SC Braga", 6, 2, 2, 2)
    # the readers' chronicles: refused
    assert whole in why("Como local ha ganado sus cinco partidos disputados.", "es", ben)
    assert whole in why("En casa ha ganado sus cinco partidos y su xG a favor es de 2,38 por partido, por 1,15 en contra.", "es", ben)
    assert whole in why("Como visitante ha perdido sus cinco partidos, y promedia 0,85 goles esperados a favor.", "es",
                        record("away", "Arouca", 5, 0, 0, 5))
    assert whole in why("En sus últimos seis partidos suma tres victorias, un empate y dos derrotas, con 1,67 puntos por partido, y ha "
                        "ganado tres de sus cinco partidos como visitante.", "es", form("away", "Rio Ave", "WLDWLW"),
                        record("away", "Rio Ave", 5, 3, 0, 2))
    assert whole in why("Ha perdido sus cuatro partidos como visitante en esta competición.", "es", record("away", "Vasco", 4, 0, 0, 4))
    assert whole in why("Lleva diez partidos sin perder y como visitante ganó sus cuatro encuentros.", "es",
                        record("away", "Mirassol", 4, 4, 0, 0))
    assert whole in why("Black Bulls Maputo llega con dos empates en sus dos partidos como local.", "es",
                        record("home", "Black Bulls Maputo", 2, 0, 2, 0))
    assert whole in why("Benfica have won all five of their home games.", "en", ben)
    assert whole in why("Away, Braga have won two of their six matches, with two draws.", "en", brg)
    assert whole in why("Braga have won two of their six away matches.", "en", brg)
    # the last or the recorded ones, a run, no total, a meeting, no record cited: stands
    assert why("Como local ha ganado sus últimos cinco partidos.", "es", ben) == ""
    assert why("En casa ha ganado cuatro de sus cinco partidos recientes.", "es", record("home", "Lyon", 5, 4, 0, 1)) == ""
    assert why("Liverpool Montevideo ganó sus tres partidos como visitante en el periodo registrado.", "es",
               record("away", "Liverpool Montevideo", 3, 3, 0, 0)) == ""
    assert why("Como visitante ha ganado sus cinco partidos registrados.", "es", record("away", "Godoy Cruz", 5, 5, 0, 0)) == ""
    assert why("El equipo ha ganado sus 3 partidos como visitante de la muestra.", "es", record("away", "Patro", 3, 3, 0, 0)) == ""
    assert why("En casa ha ganado sus cinco partidos seguidos.", "es", ben) == ""
    assert why("Como local ha ganado 5 de 5 partidos.", "es", ben) == ""
    assert why("En casa tiene un balance de una victoria y tres empates en cuatro partidos, sin derrotas.", "es",
               record("home", "Felgueiras 1932", 4, 1, 3, 0)) == ""
    assert why("Benfica have won their last five home games.", "en", ben) == ""
    assert why("Braga have won two of their six matches in all competitions.", "en", brg) == ""
    meeting = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Benfica", away="SC Braga", goals_home=2, goals_away=2, winner="draw",
                home_was="home", months_ago=7, competition="Primeira Liga")
    assert why("Benfica ha ganado sus tres partidos en casa ante el Braga.", "es", ben, meeting) == ""
    assert why("Como local ha ganado sus cinco partidos disputados.", "es") == ""
    talas = F("P:results.away.1", "away", "result", side="away", team="Talasgücü", order=1, venue="away", outcome="W", opponent="Elaziğspor",
              competition="Türkiye Kupasi", goals_for=2, goals_against=0)
    assert why("Talasgücü Belediyespor ha ganado sus dos partidos en la Türkiye Kupasi, 2-0 como visitante al Elaziğspor y 2-0 en casa "
               "ante Kahta 02 Spor.", "es", talas) == ""
    assert whole in why("Como visitante ha ganado los 5 partidos que ha disputado fuera.", "es", record("away", "Nagoya", 5, 5, 0, 0))
    assert whole in why("Lleva ocho partidos sin perder y, en casa, ha ganado sus cuatro encuentros.", "es", record("home", "Rapid", 4, 4, 0, 0))
    assert whole in why("En sus cinco partidos en casa ganó tres, empató uno y perdió uno.", "es", record("home", "Gent", 5, 3, 1, 1))
    # wired into the check of every sentence
    of = inp(news=(), home="Benfica", away="SC Braga", facts=(ben,))
    told = un.check_sentence(un.SentenceOut(text="Como local ha ganado sus cinco partidos disputados.", refs=["P:dossier.teams.home"]),
                             lang="es", section="home", inp=of) or ""
    assert whole in told, told


def test_a_run_of_the_last_matches_is_told_from_the_results_ia385() -> None:
    """IA-385: 14 days of readers' chronicles told runs of the last matches at every ground that the side's own results contradict -
    «Racing Santander ha ganado sus últimos cinco partidos» of a form ending «…WLWWW», «Millwall have not won in their last five» of a side
    whose latest match was a win, «Hull City empató sus dos últimos partidos» of its first and fifth results - or that nothing cited gives
    («Freiburg ha ganado sus últimos cinco» citing one result and an unbeaten run). Its form, its results 1..M or, for «sin perder» /
    «sin ganar», its streak of that kind hold a run; one at a ground (IA-384), in a competition, of «un equipo que…» or with the ground
    said first is not judged."""
    def form(side: str, team: str, seq: str) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"))

    def result(side: str, team: str, order: int, outcome: str, competition: str = "Liga") -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, order=order, outcome=outcome, venue="home",
                 opponent="Rival FC", competition=competition, goals_for=1, goals_against=0 if outcome == "W" else 1)

    def streak(side: str, team: str, kind: str, n: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, kind, side=side, team=team, n=n)

    def why(text: str, lang: str, *facts: story.Fact, competitions: tuple[str, ...] = ("Liga",)) -> str:
        return un._run_problem(un.fold(text), lang, list(facts), competitions) or ""

    contradicted, unsaid = "that the cited results contradict", "that no cited result gives"
    # the readers' chronicles: false or unsaid, refused
    assert contradicted in why("Racing Santander ha ganado sus últimos cinco partidos.", "es", form("away", "Racing Santander", "WWLWWW"))
    assert contradicted in why("Getafe have lost their last five matches, the latest 0-3 at home to Valencia in La Liga.", "en",
                               form("home", "Getafe", "LLLDLL"), competitions=("La Liga",))
    assert contradicted in why("Millwall have not won in their last five matches in the recent record.", "en",
                               form("home", "Millwall", "LLLLLW"))
    assert contradicted in why("Melbourne Victory empató sus últimos seis partidos, sin ninguna victoria en ese tramo.", "es",
                               form("home", "Melbourne Victory", "LDDDDD"))
    assert contradicted in why("Al Wakrah ha ganado sus dos últimos partidos, el más reciente un 1-0 en casa al Al Sadd.", "es",
                               result("away", "Al Wakrah", 1, "W"), result("away", "Al Wakrah", 2, "L"))
    assert unsaid in why("Freiburg ha ganado sus últimos cinco, el más reciente un 2-1 como visitante.", "es",
                         streak("home", "Freiburg", "streak_unbeaten", 8), result("home", "Freiburg", 1, "W"))
    assert unsaid in why("Al Ahli Tripoli have won their last five matches.", "en", streak("home", "Al Ahli Tripoli", "streak_unbeaten", 5))
    # held by the form, the results or the streak of its kind: stands
    assert why("Pyramids FC ha ganado sus últimos seis partidos.", "es", form("home", "Pyramids FC", "WWWWWW")) == ""
    assert why("Rasi Salai no ha ganado en sus últimos diez partidos y perdió los seis últimos.", "es", form("away", "Rasi Salai", "LLLLLL"),
               streak("away", "Rasi Salai", "streak_winless", 10)) == ""
    assert why("El Sporting CP B no ha perdido en los últimos seis partidos.", "es", streak("away", "Sporting CP B", "streak_unbeaten", 7)) == ""
    assert why("Fulham have drawn their last two matches.", "en", result("home", "Fulham", 1, "D"), result("home", "Fulham", 2, "D")) == ""
    # in a competition, of some side, with the ground said first, an infinitive: not judged
    assert why("Çorum FK perdió sus dos últimos partidos de Süper Lig ante Kocaelispor y Başakşehir.", "es",
               form("away", "Çorum FK", "LWLLLW"), competitions=("Süper Lig",)) == ""
    assert why("Trabzonspor lost their last two European competition matches.", "en", result("away", "Trabzonspor", 3, "L"),
               result("away", "Trabzonspor", 5, "L")) == ""
    assert why("Real Tomayapo recibe a un equipo que no ha perdido en sus últimos cinco partidos.", "es",
               form("home", "Real Tomayapo", "LWLLDW")) == ""
    assert why("En sus seis últimos partidos suma dos victorias, y como visitante no gana en sus últimos cuatro partidos.", "es",
               form("away", "Zagłębie Lubin", "DWLLLW")) == ""
    assert why("Away, it has won its last 4 matches.", "en", form("away", "Mainz", "WWDWDW")) == ""
    assert why("Lleva cuatro partidos sin perder y no ha conseguido ganar en sus últimos cinco.", "es", form("home", "Lens", "WLDDDD")) == ""
    # wired into the check of every sentence
    of = inp(news=(), home="Racing Santander", away="Levante", facts=(form("home", "Racing Santander", "WWLWWW"),))
    told = un.check_sentence(un.SentenceOut(text="Racing Santander ha ganado sus últimos cinco partidos.", refs=["P:form.home"]),
                             lang="es", section="home", inp=of) or ""
    assert contradicted in told, told


def test_counts_and_runs_the_v4_sample_told_wrong_are_judged_ia412() -> None:
    """IA-412: the v4 sample of 16-dic-2026, read by hand, told counts and runs no check read - the ground said before or inside the count
    («Al-Fateh no ha ganado en casa en los últimos cinco» of a record at home with a win; «tras no ganar como local en sus últimos cinco»),
    a run with no number («Häcken W no ha ganado en sus últimos partidos» of a side whose last match was a win) and «ha marcado en cada uno
    de sus partidos» (ten goals in ten matches). Judged as IA-384's at a ground, as two results at least with no number, never told."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def form(side: str, team: str, seq: str) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"))

    def result(side: str, team: str, order: int, venue: str, outcome: str) -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, order=order, venue=venue, outcome=outcome,
                 opponent="Rival FC", competition="Liga", goals_for=1 if outcome != "L" else 0, goals_against=1 if outcome != "W" else 0)

    def streak(side: str, team: str, kind: str, n: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, kind, side=side, team=team, n=n)

    def ground(text: str, lang: str, *facts: story.Fact) -> str:
        return un._ground_first_problem(un.fold(text), lang, list(facts)) or ""

    def bare(text: str, lang: str, *facts: story.Fact) -> str:
        return un._run_unnumbered_problem(un.fold(text), lang, list(facts), ("Liga",)) or ""

    told = "tells a record"
    # the ground inside or before the count: refused when its record there does not give it (the v4 sample and its kind)
    assert told in ground("Al-Fateh no ha ganado en casa en los últimos cinco partidos.", "es", record("home", "Al-Fateh", 5, 1, 2, 2))
    assert told in ground("Otro punto a seguir es si el Lecce logra un resultado, tras no ganar como local en sus últimos cinco encuentros.",
                          "es", record("home", "Lecce", 5, 1, 2, 2))
    assert told in ground("Hajer have not won at home in their last five matches.", "en", record("home", "Hajer", 5, 1, 1, 3))
    assert told in ground("West Ham no ha ganado en casa en sus últimos cinco partidos disputados allí y ha recibido gol en cada uno de sus "
                          "últimos seis encuentros.", "es", form("home", "West Ham", "LDLWDL"), record("home", "West Ham", 5, 1, 1, 3))
    assert told in ground("Al Ain has lost its most recent match, 1-2 away to Al-Jazira, and has not won away in its last six venue-based "
                          "results shown.", "en", record("away", "Al Ain", 6, 2, 2, 2), result("away", "Al Ain", 1, "away", "L"))
    # «fuera de casa» and "away from home" are away (the first replay read their «casa» / "home" as home: four true sentences refused)
    assert ground("Charlton no ha ganado fuera de casa en sus últimos cinco partidos, con un empate y cuatro derrotas.", "es",
                  record("away", "Charlton", 5, 0, 1, 4)) == ""
    assert ground("Udinese has not won away from home in its last five matches, with three draws and two defeats there.", "en",
                  record("away", "Udinese", 5, 0, 3, 2)) == ""
    assert ground("Their form over six matches is two wins, one draw and three defeats, and they have not won away from home in their "
                  "last four matches, with one draw and three defeats.", "en", form("away", "Cardiff", "DWLLLW"),
                  record("away", "Cardiff", 4, 0, 1, 3)) == ""
    assert told in ground("Como local ha ganado cuatro de los últimos cinco partidos.", "es", record("home", "Gent", 5, 3, 1, 1))
    assert told in ground("At home they have won four of their last five matches.", "en", record("home", "Gent", 5, 3, 1, 1))
    assert "no cited record" in ground("Away, it has won its last 4 matches.", "en", form("away", "Mainz", "WWDWDW"))
    # ... and stands when it does (real sentences of the readers' chronicles)
    assert ground("Al-Fateh no ha ganado en casa en los últimos cinco partidos.", "es", record("home", "Al-Fateh", 5, 0, 2, 3)) == ""
    assert ground("Como local ganó cuatro de los últimos cinco partidos y empató uno, sin perder ninguno.", "es",
                  record("home", "Qarabag", 5, 4, 1, 0)) == ""
    assert ground("Como local, Cobresal ganó tres de los últimos cinco partidos y empató dos, sin derrotas.", "es",
                  record("home", "Cobresal", 5, 3, 2, 0)) == ""
    assert ground("En sus últimos seis partidos ha ganado dos, empatado dos y perdido dos, y como visitante ha ganado dos de los últimos "
                  "cuatro.", "es", form("away", "Sivasspor", "WDLWDL"), record("away", "Sivasspor", 4, 2, 1, 1)) == ""
    assert ground("At home, Hajer have won four of their last five matches.", "en", record("home", "Hajer", 5, 4, 1, 0)) == ""
    # the ground of today's match, a ground with something else between, a count said after its ground (IA-384's): not judged here
    assert ground("El City llega como visitante con cuatro victorias en sus últimos seis partidos.", "es",
                  form("away", "Manchester City", "WWLWLW")) == ""
    assert ground("Reddis juega en casa ante un Racing Santander que ha ganado cinco de sus últimos seis partidos.", "es",
                  form("away", "Racing Santander", "WWLWWW")) == ""
    assert ground("El Geish no gana desde hace diez partidos, y su balance como visitante incluye una derrota en los últimos cuatro.", "es",
                  record("away", "El Geish", 4, 0, 1, 3)) == ""
    assert ground("Lokomotiva ha ganado dos de sus últimos seis en casa.", "es", record("home", "Lokomotiva", 6, 3, 1, 2)) == ""
    # a run with no number: two at least
    run = "tells a run of the last matches"
    assert run in bare("Häcken W no ha ganado en sus últimos partidos.", "es", result("away", "Häcken W", 1, "away", "W"),
                       result("away", "Häcken W", 2, "home", "L"))
    assert run in bare("Whitby Town ha perdido sus últimos partidos, con una derrota en casa como resultado más reciente.", "es",
                       result("home", "Whitby Town", 1, "home", "L"))
    assert run in bare("El Gouna FC llega tras perder sus últimos partidos.", "es", result("home", "El Gouna FC", 1, "away", "L"))
    assert run in bare("Ninguno de los dos equipos ha ganado en sus últimos partidos.", "es", form("home", "Brugge", "WLDDLD"),
                       form("away", "Westerlo", "LLDDDW"))
    assert run in bare("Millwall have lost their recent matches.", "en", form("home", "Millwall", "LLDWLW"))
    assert bare("Ninguno de los dos equipos ha ganado en sus últimos partidos: Petrojet lleva seis sin ganar y el Abu Qair Semad diez.", "es",
                streak("home", "Petrojet", "streak_winless", 6), F("P:dossier.teams.away", "away", "streak_winless", side="away",
                                                                  team="Abu Qair Semad", n=10)) == ""
    assert bare("Al-Gharafa B llega sin ganar en sus últimos partidos y lleva ocho encuentros sin victoria.", "es",
                streak("home", "Al-Gharafa B", "streak_winless", 8)) == ""
    assert bare("Whitby Town ha perdido sus últimos partidos.", "es", form("home", "Whitby Town", "WDWLL")) == ""
    assert bare("Lokomotiva no ha ganado sus últimos partidos como visitante y en su registro tiene 0 victorias en 2 partidos.", "es",
                record("away", "Lokomotiva", 2, 0, 1, 1)) == ""
    assert run in bare("Lokomotiva no ha ganado sus últimos partidos como visitante.", "es", record("away", "Lokomotiva", 3, 1, 1, 1))
    # against the rival, in a competition, of a meeting: not judged
    meeting = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Betis", away="Racing", goals_home=2, goals_away=1, winner="home",
                home_was="home", months_ago=7, competition="Copa del Rey")
    assert bare("Betis ha ganado sus últimos partidos ante el Racing.", "es", form("home", "Betis", "LLLLLL"), meeting) == ""
    assert bare("Betis perdió sus últimos partidos de liga.", "es", form("home", "Betis", "WWWWWW")) == ""
    # «ha marcado en cada uno de sus partidos»: no fact says it, wired into the check of every sentence
    hil = F("P:form.home", "home", "form", side="home", team="Al-Hilal", sequence="WWWDW", n=5, wins=4, draws=1, losses=0)
    of = inp(news=(), home="Al-Hilal", away="Abha", facts=(hil,))
    why = un.check_sentence(un.SentenceOut(text="Conviene observar si Watkins, que ha marcado en cada uno de sus partidos recientes, mantiene "
                                                "el ritmo de Al-Hilal.", refs=["P:form.home"]), lang="es", section="closing", inp=of) or ""
    assert "scored in every match" in why, why
    fat = record("home", "Al-Fateh", 5, 1, 2, 2)
    of = inp(news=(), home="Al-Fateh", away="Al Kholood", facts=(fat,))
    why = un.check_sentence(un.SentenceOut(text="Al-Fateh no ha ganado en casa en los últimos cinco partidos.",
                                           refs=["P:dossier.teams.home"]), lang="es", section="home", inp=of) or ""
    assert "the ground inside the count" in why, why


def test_a_run_against_todays_rival_is_judged_from_the_meetings_ia414() -> None:
    """IA-414: the v4 sample of 16-dic-2026 told «Santa Fe no ha ganado a Bucaramanga en sus dos últimos enfrentamientos» of a Santa Fe
    whose 2-1 two months before the same chronicle told. A run against today's rival is judged from the cited meetings, newest first, or
    from the cited record of them when it settles it; a count («dos de los últimos tres», "once") and each side's own runs are not."""
    buc, sfe = "Bucaramanga", "Santa Fe"

    def meeting(i: int, home: str, away: str, gh: int, ga: int, months: int) -> story.Fact:
        return F(f"P:h2h.meeting.{i}", "h2h", "h2h_meeting", home=home, away=away, goals_home=gh, goals_away=ga, home_was="home",
                 winner="home" if gh > ga else "away" if ga > gh else "draw", months_ago=months, competition="Liga")

    def record(home: str, away: str, n: int, hw: int, d: int, aw: int) -> story.Fact:
        return F("P:h2h", "h2h", "h2h", n=n, n_effective=n, home=home, home_wins=hw, draws=d, away=away, away_wins=aw)

    def said(text: str, lang: str, home: str, away: str, *facts: story.Fact) -> str:
        of = inp(news=(), home=home, away=away, facts=facts)
        return un._meeting_run_problem(un.fold(text), lang, list(facts), of, text) or ""

    contradict, unsupported = "the cited meetings contradict", "no cited meeting gives"
    # the v4 sample: Santa Fe won the latest meeting
    santa_fe = "Santa Fe no ha ganado a Bucaramanga en sus dos últimos enfrentamientos."
    assert contradict in said(santa_fe, "es", buc, sfe, meeting(1, buc, sfe, 1, 2, 2), meeting(2, buc, sfe, 1, 1, 8))
    assert said(santa_fe, "es", buc, sfe, meeting(1, buc, sfe, 2, 1, 2), meeting(2, buc, sfe, 1, 1, 8)) == ""
    assert unsupported in said(santa_fe, "es", buc, sfe, meeting(1, buc, sfe, 2, 1, 2))
    assert contradict in said("Santa Fe have not beaten Bucaramanga in their last two meetings.", "en", buc, sfe,
                              meeting(1, buc, sfe, 1, 2, 2), meeting(2, buc, sfe, 1, 1, 8))
    # a record of the meetings settles it, or contradicts it (real sentences of the readers' chronicles)
    hon, fer = "Budapest Honved", "Ferencvarosi TC"
    assert said("Budapest Honved no ha ganado a Ferencvarosi TC en los ocho últimos enfrentamientos, todos ganados por Ferencvarosi.",
                "es", hon, fer, record(hon, fer, 8, 0, 0, 8)) == ""
    assert said("Budapest Honved have never beaten Ferencvarosi TC in the last eight meetings, which Ferencvarosi won all.", "en", hon,
                fer, record(hon, fer, 8, 0, 0, 8)) == ""
    assert said("West Brom no ha perdido ante Cardiff en los últimos 8 enfrentamientos: ha ganado 3 y empatado 5.", "es", "West Brom",
                "Cardiff", record("West Brom", "Cardiff", 8, 3, 5, 0)) == ""
    assert said("Betis ha ganado a Racing en sus dos últimos enfrentamientos, ambos en la Copa del Rey.", "es", "Real Betis",
                "Racing Santander", record("Real Betis", "Racing Santander", 2, 2, 0, 0)) == ""
    assert said("AVS have beaten Portimonense in the last two meetings, both 2-1.", "en", "AVS", "Portimonense",
                meeting(1, "AVS", "Portimonense", 2, 1, 30), meeting(2, "AVS", "Portimonense", 2, 1, 31)) == ""
    assert contradict in said("Everton W have beaten Arsenal W in their last 2 meetings.", "en", "Everton W", "Arsenal W",
                              record("Everton W", "Arsenal W", 8, 0, 2, 6))
    assert contradict in said("Arsenal W no ha ganado a Everton W en sus dos últimos enfrentamientos.", "es", "Everton W", "Arsenal W",
                              record("Everton W", "Arsenal W", 8, 0, 1, 7))  # seven wins in eight leave no two meetings without one
    assert unsupported in said("Arsenal W no ha ganado a Everton W en sus dos últimos enfrentamientos.", "es", "Everton W", "Arsenal W",
                               record("Everton W", "Arsenal W", 8, 0, 2, 6))  # the two draws may be the last two
    assert unsupported in said("Betis ha ganado a Racing en sus dos últimos enfrentamientos.", "es", "Real Betis", "Racing Santander",
                               record("Real Betis", "Racing Santander", 5, 3, 1, 1))
    # a count, each side's own runs (the first replay read these five as runs against the rival, all wrong): not judged
    assert said("Uxbridge ha ganado a Hanwell Town en dos de los últimos tres enfrentamientos.", "es", "Hanwell Town", "Uxbridge",
                record("Hanwell Town", "Uxbridge", 3, 0, 1, 2)) == ""
    assert said("Wadi Degla beat Ceramica Cleopatra once in the last three meetings, and the two sides drew twice.", "en", "Wadi Degla",
                "Ceramica Cleopatra", record("Wadi Degla", "Ceramica Cleopatra", 3, 1, 2, 0)) == ""
    assert said("Mardin 1969 no gana en cuatro partidos y Sarıyer no gana en sus últimos cinco partidos como visitante.", "es",  # noqa: RUF001
                "Mardin 1969", "Sarıyer") == ""  # noqa: RUF001
    assert said("Al Diriyah lleva cuatro partidos sin ganar y Al-Fayha no gana como visitante en sus últimos cinco encuentros.", "es",
                "Al Diriyah", "Al-Fayha") == ""
    assert said("Ambos llegan con forma mixta: Machida con varios empates y Verdy con tres victorias en sus últimos seis partidos.", "es",
                "Machida Zelvia", "Tokyo Verdy") == ""
    assert said("Conviene seguir si Rasi Salai United corta su racha frente a un Chonburi que ha ganado 1 de sus últimos 5 partidos en "
                "casa.", "es", "Chonburi FC", "Rasi Salai United") == ""
    # wired into the check of every sentence
    facts = (meeting(1, buc, sfe, 1, 2, 2), meeting(2, buc, sfe, 1, 1, 8))
    why = un.check_sentence(un.SentenceOut(text=santa_fe, refs=["P:h2h.meeting.1", "P:h2h.meeting.2"]), lang="es", section="h2h",
                            inp=inp(news=(), home=buc, away=sfe, facts=facts)) or ""
    assert "run against today's rival" in why, why


def test_a_streak_hung_on_a_ground_with_a_comma_is_a_streak_there_ia417() -> None:
    """IA-417: «…la solidez en casa del Atalanta, con ocho partidos sin perder» of an Atalanta with a defeat in its home record (the v4 sample
    of 16-dic-2026: its eight unbeaten were of every ground) and «una mala racha en casa, con siete partidos sin ganar» of a Petrojet that won
    one of its last five at home (14 days of readers' chronicles) are streaks at that ground, judged as IA-359 judges one."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def streak(text: str, lang: str, *facts: story.Fact) -> str:
        return un._streak_venue_problem(un.fold(text), lang, list(facts)) or ""

    ata = "Lo que define el partido es la solidez en casa del Atalanta, con ocho partidos sin perder, frente a un Cagliari irregular."
    assert "tells a streak at home of the home side" in streak(ata, "es", record("home", "Atalanta", 5, 3, 1, 1))
    assert streak(ata, "es", record("home", "Atalanta", 8, 5, 3, 0)) == ""
    pet = "Petrojet, por su parte, busca salir de una mala racha en casa, con siete partidos sin ganar en su historial reciente."
    assert "tells a streak at home" in streak(pet, "es", record("home", "Petrojet", 5, 1, 3, 1))
    assert streak(pet, "es", record("home", "Petrojet", 8, 0, 4, 4)) == ""
    solid = "Atalanta have been solid at home, where they are unbeaten in eight."
    assert "tells a streak at home" in streak(solid, "en", record("home", "Atalanta", 5, 3, 1, 1))
    assert streak("Atalanta have been solid at home, with eight games unbeaten.", "en", record("home", "Atalanta", 8, 6, 2, 0)) == ""
    assert streak("Su fortaleza como local, donde no ha perdido en sus últimos cuatro partidos, es su arma.", "es",
                  record("home", "Atalanta", 5, 4, 1, 0)) == "", "the count said after the streak"
    # a result at a ground beside the run of every ground, and another club's ground, make no such claim
    assert streak("El Atalanta ganó 2-0 en casa, con ocho partidos sin perder.", "es", record("home", "Atalanta", 5, 3, 1, 1)) == ""
    assert streak("Recuerda la solidez en casa del Mirandés, con ocho partidos sin perder.", "es", record("home", "Atalanta", 5, 3, 1, 1)) == ""


def test_a_figure_of_every_match_hung_on_a_record_at_a_ground_ia419() -> None:
    """IA-419: «Como visitante ha ganado dos de sus cinco partidos y ha perdido tres, con 1,49 goles esperados a favor y 1,24 en contra por
    partido» of a Kawasaki Frontale whose 1,49 and 1,24 are of its last seven matches with expected goals, at both grounds - the reader
    takes them for its five away matches. 14 days of readers' chronicles told 18 such sentences in 13 chronicles; with their own count
    («en los últimos diez», "over ten matches") they are told of other matches and stay."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def xg(side: str, team: str, xg_for: float, xg_against: float) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "xg", side=side, team=team, xg_for=xg_for, xg_against=xg_against, n=7)

    def form(side: str, team: str, gf: float, ga: float) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence="WLWLWL", n=6, wins=3, draws=0, losses=3, goals_for=gf,
                 goals_against=ga)

    def hung(text: str, lang: str, *facts: story.Fact) -> str:
        return un._hung_figure_problem(un.fold(text), lang, list(facts)) or ""

    kaw = (record("away", "Kawasaki Frontale", 5, 2, 0, 3), xg("away", "Kawasaki Frontale", 1.49, 1.24))
    es = "Como visitante ha ganado dos de sus cinco partidos y ha perdido tres, con 1,49 goles esperados a favor y 1,24 en contra por partido."
    en = "Away from home they have won two of their five matches and lost three, with 1.49 expected goals for and 1.24 against per match."
    assert "1,49, the cited xg of every ground" in hung(es, "es", *kaw)
    assert "1.49, the cited xg of every ground" in hung(en, "en", *kaw)
    assert "the cited form of every ground" in hung("Ha ganado 5 de 6 partidos en casa, con 1,17 goles a favor y 1,0 en contra por partido en "
                                                    "ese tramo.", "es", record("home", "New England", 6, 5, 0, 1),
                                                    form("home", "New England", 1.17, 1.0))
    assert hung("Como visitante ha ganado dos, empatado uno y perdido uno en sus últimos cuatro partidos fuera, con 1,49 goles esperados a "
                "favor y 1,24 en contra por partido, y Grodowski suma 2 goles.", "es", *kaw), "the record's own commas"
    # with a count of its own, of the run, or after a result, or a figure nobody cited: not this check's
    assert hung(es.replace("por partido.", "por partido en los últimos siete."), "es", *kaw) == ""
    assert hung(en.replace("per match.", "per match over seven matches."), "en", *kaw) == ""
    assert hung(es.replace("por partido.", "por partido en siete partidos con estadísticas."), "es", *kaw) == ""
    assert hung("Lleva ocho partidos sin perder y en casa ha ganado cuatro, con 1,49 goles esperados a favor por partido en su racha "
                "reciente.", "es", *kaw) == ""
    assert hung("Ganó 3-0 al Portimonense en casa y 2-0 al Vizela como visitante, con 1,49 goles esperados a favor por partido.", "es",
                *kaw) == ""
    assert hung(es.replace("1,49", "1,52").replace("1,24", "1,30"), "es", *kaw) == ""
    assert hung(es, "es", kaw[1]) == "", "no record at a ground cited"
    # it is one of the checks of every sentence
    told = un.check_sentence(un.SentenceOut(text=es, refs=["P:dossier.teams.away"]), lang="es", section="away",
                             inp=inp(facts=FACTS + kaw))
    assert told is not None and "as one of the record at a ground it is hung on" in told


def test_a_ground_that_opens_the_sentence_frames_its_streak_and_its_figures_ia425() -> None:
    """IA-425 (readers' chronicles of 16-dic-2026): «Como visitante, el equipo suma dos victorias y cuatro empates en ocho partidos, sin
    derrotas» of a SC Delhi with two defeats in its eight away (its «sin derrotas» was of every ground), and «Como visitante tiene un
    registro de una victoria, un empate y tres derrotas en cinco partidos, con 1,22 goles esperados…», expected goals of every match: the
    ground opens the sentence and frames its first predicate."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def run(side: str, team: str, n: int, kind: str = "streak_unbeaten") -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, kind, side=side, team=team, n=n)

    def xg(side: str, team: str, xg_for: float, xg_against: float) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "xg", side=side, team=team, xg_for=xg_for, xg_against=xg_against, n=9)

    def said(text: str, lang: str, *facts: story.Fact, home: str = "Odisha", away: str = "SC Delhi") -> str:
        of = inp(news=(), home=home, away=away, facts=facts)
        return un.check_sentence(un.SentenceOut(text=text, refs=sorted({f.ref for f in facts})), lang=lang, section="away", inp=of) or ""

    delhi = (record("away", "SC Delhi", 8, 2, 4, 2), run("away", "SC Delhi", 6))
    assert "tells a streak away" in said("Como visitante, el equipo suma dos victorias y cuatro empates en ocho partidos, sin derrotas.",
                                         "es", *delhi)
    assert "tells a streak away" in said("Away from home, the side has two wins and four draws in eight matches, unbeaten.", "en", *delhi)
    clean = (record("away", "SC Delhi", 8, 4, 4, 0), run("away", "SC Delhi", 6))
    assert said("Como visitante, el equipo suma cuatro victorias y cuatro empates en ocho partidos, sin derrotas.", "es", *clean) == ""
    assert said("Como visitante ganó dos de sus últimos ocho partidos, y lleva seis partidos sin perder.", "es", *delhi) == "", "a new predicate"
    assert said("Lleva seis partidos sin perder, y como visitante suma dos victorias y cuatro empates en ocho partidos.", "es", *delhi) == ""
    home = (record("home", "Odisha", 6, 4, 1, 1), run("home", "Odisha", 5))
    assert said("At home they have four wins, one draw and one defeat in six matches, and have not lost in five matches.", "en", *home) == ""
    assert said("Away from home they have won two of eight matches, with four draws and two defeats, although they have gone six matches "
                "unbeaten.", "en", *delhi) == "", "a clause of its own"
    assert "tells a streak at home" in said("At home they have won four of their last six matches, with one draw and no defeats in that "
                                            "stretch.", "en", *home)
    cov = (record("away", "Coventry", 5, 1, 1, 3), xg("away", "Coventry", 1.22, 1.14))
    hung = "as one of the record at a ground it is hung on"
    assert hung in said("Como visitante tiene un registro de una victoria, un empate y tres derrotas en cinco partidos, con 1,22 goles "
                        "esperados a favor y 1,14 en contra por partido.", "es", *cov, away="Coventry")
    assert hung in said("Away it has a record of one win, one draw and three defeats in five matches, with 1.22 expected goals for and "
                        "1.14 against per match.", "en", *cov, away="Coventry")
    assert said("Como visitante tiene una victoria, un empate y tres derrotas en cinco partidos, con 1,22 goles esperados a favor y 1,14 en "
                "contra por partido en sus últimos nueve.", "es", *cov, away="Coventry") == "", "with a count of its own"



def _form_fact(side: str, team: str, seq: str) -> story.Fact:
    return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"), draws=seq.count("D"),
             losses=seq.count("L"))


def _said(text: str, lang: str, *facts: story.Fact, home: str, away: str, section: str = "home") -> str:
    of = inp(news=(), home=home, away=away, facts=facts)
    return un.check_sentence(un.SentenceOut(text=text, refs=sorted({f.ref for f in facts})), lang=lang, section=section, inp=of) or ""


def test_a_streak_of_every_ground_told_with_its_number_ia427() -> None:
    """IA-427 (the v4 control sample of 16-dic-2026 and 14 days of readers' chronicles): «Las cifras de forma muestran a El Dakhleya sin
    ganar en sus últimos seis partidos» of a form with a win, «Peterborough no gana desde hace seis partidos…», «el visitante sin derrotas
    en sus últimos seis» of a form with a defeat - a streak of every ground told with its number, unread until now."""
    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *facts, home="El Dakhleya", away="La Viena")

    def run(side: str, team: str, n: int, kind: str = "streak_unbeaten") -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, kind, side=side, team=team, n=n)

    dakh = _form_fact("home", "El Dakhleya", "LLDWDL")
    viena = _form_fact("away", "La Viena", "WWDWLW")
    wrong = "tells a streak of the last 6 that the cited results contradict"
    assert wrong in said("Las cifras de forma muestran a El Dakhleya sin ganar en sus últimos seis partidos.", "es", dakh)
    assert wrong in said("El Dakhleya lleva seis partidos sin ganar.", "es", dakh)
    assert wrong in said("El Dakhleya no gana desde hace seis partidos, con una sola victoria en ese tramo.", "es", dakh)
    assert wrong in said("El Dakhleya have gone six matches without a win.", "en", dakh)
    assert wrong in said("El Dakhleya are winless in their last six matches.", "en", dakh)
    assert wrong in said("La Viena es mejor que el del local, que no gana desde hace seis partidos.", "es", dakh, viena), "«del local»"
    assert "tells a streak of the last 2 that the cited results contradict" in said("La Viena llega invicta en sus últimos dos partidos.",
                                                                                    "es", viena)
    assert said("El Dakhleya no gana desde hace dos partidos.", "es", dakh) == "", "its last two: a draw and a defeat"
    assert said("El Dakhleya lleva seis partidos sin ganar.", "es", _form_fact("home", "El Dakhleya", "LLDDDL")) == ""
    assert said("La Viena lleva seis partidos sin perder.", "es", viena, run("away", "La Viena", 6)) == "", "its streak of six"
    six = F("P:dossier.teams.away", "away", "xg", side="away", team="La Viena", xg_for=1.2, xg_against=1.0, n=6)
    assert "tells a streak of the last 6 that no cited result or streak gives" in said("La Viena lleva seis partidos sin perder.", "es",
                                                                                       run("away", "La Viena", 4), six)
    assert said("El Dakhleya no ha tenido una racha sin ganar en sus últimos seis partidos.", "es", dakh) == "", "denied"
    assert said("El Dakhleya suma una sola actuación sin perder en sus últimos seis partidos.", "es",
                _form_fact("home", "El Dakhleya", "LLLDLL")) == "", "one of the last six: a count, not a streak"
    assert said("El Dakhleya recibe a un rival que llega invicto en sus últimos seis partidos.", "es", dakh) == "", "the rival's"
    assert said("La Viena hosts a side unbeaten in its last six matches.", "en", dakh) == "", "some side's"
    assert said("El Dakhleya llega sin ganar en sus últimos seis partidos de liga.", "es", dakh) == "", "in one competition"
    assert wrong not in said("En casa, El Dakhleya lleva seis partidos sin ganar.", "es", dakh), "a streak at a ground is IA-359's"


def test_a_count_hung_on_the_way_a_side_plays_at_a_ground_ia428() -> None:
    """IA-428 (the v4 control sample of 16-dic-2026): «El momento fuera de casa de Vitesse ha sido flojo, con cinco derrotas en sus últimos
    seis partidos» of a Vitesse with three defeats in five away (its five were of every ground), and «…mantiene su buen rendimiento en
    casa, con su racha de diez partidos sin perder» of an AFC Telford with ten unbeaten of every ground."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    vitesse = (_form_fact("away", "Vitesse", "LLLWLL"), record("away", "Vitesse", 5, 1, 1, 3))

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *facts, home="Almere City", away="Vitesse", section="away")

    assert "tells a record away of the away side" in said("El momento fuera de casa de Vitesse ha sido flojo, con cinco derrotas en sus "
                                                          "últimos seis partidos.", "es", *vitesse)
    assert "tells a record away of the away side" in said("Vitesse's away form has been poor, with five defeats in their last six "
                                                          "matches.", "en", *vitesse)
    assert said("El momento fuera de casa de Vitesse ha sido flojo, con tres derrotas en sus últimos cinco partidos.", "es", *vitesse) == ""
    assert said("Vitesse ha sido flojo, con cinco derrotas en sus últimos seis partidos.", "es", *vitesse) == "", "no ground"
    assert said("El rendimiento en casa del Mirandés fue bueno, con cinco derrotas de Vitesse en sus últimos seis partidos.", "es",
                *vitesse) == "", "another club's ground"
    telford = (record("home", "AFC Telford United", 4, 2, 2, 0),
               F("P:dossier.teams.home", "home", "streak_unbeaten", side="home", team="AFC Telford United", n=10))
    assert "tells a streak at home of the home side" in _said(
        "Conviene observar si el AFC Telford United mantiene su buen rendimiento en casa, con su racha de diez partidos sin perder.", "es",
        *telford, home="AFC Telford United", away="Worksop Town", section="closing")



def test_a_list_of_results_is_judged_whole_ia430() -> None:
    """IA-430 (the v4 control sample of 16-dic-2026 and 14 days of chronicles): «dos victorias, un empate y cuatro derrotas en sus últimos
    seis partidos» (seven for six), «En sus últimos seis resultados tiene una victoria, una derrota y una victoria» (three), a sequence
    told in order that is not the side's: every count of the list is judged, not only the one before «en sus últimos N»."""
    def said(text: str, lang: str, seq: str, *more: story.Fact) -> str:
        return _said(text, lang, _form_fact("home", "Helmond Sport", seq), *more, home="Helmond Sport", away="Ajax")

    two = F("P:dossier.teams.home", "home", "xg", side="home", team="Helmond Sport", xg_for=1.1, xg_against=1.4, n=2)
    assert "tells 7 results for its last 6 matches" in said(
        "Helmond Sport llega con dos victorias, un empate y cuatro derrotas en sus últimos seis partidos.", "es", "LWDLLL", two)
    assert said("Helmond Sport llega con una victoria, un empate y cuatro derrotas en sus últimos seis partidos.", "es", "LWDLLL") == ""
    assert "tells 3 results in order for its last 6 matches" in said(
        "En sus últimos seis resultados tiene una victoria, una derrota y una victoria.", "es", "LWLDLW")
    order = "Los últimos seis resultados de Helmond Sport son "
    assert said(order + "una victoria, una derrota, un empate, dos victorias y una derrota.", "es", "WLDWWL") == "", "oldest first"
    assert said(order + "una derrota, dos victorias, un empate, una derrota y una victoria.", "es", "WLDWWL") == "", "latest first"
    assert "tells a list of results of the last 6 that the cited results contradict" in said(
        order + "una derrota, una victoria, dos derrotas y dos empates.", "es", "WLDWWL")
    assert "tells a list of results of the last 6 that the cited results contradict" in said(
        "Over their last six matches they have two wins, two draws and two defeats.", "en", "LLLDDW")
    assert said("Over their last six matches they have one win, two draws and three defeats.", "en", "LLLDDW") == ""
    assert said("Helmond Sport has won its last five matches out of six, with 5 wins and 1 defeat.", "en", "LWWWWW") == "", "two numbers"


def test_a_count_told_after_its_number_of_matches_ia431() -> None:
    """IA-431 (the v4 sample of 16-dic-2026, 17:00 UTC): «La forma en casa de Stellenbosch en sus últimos 6 partidos muestra solo una
    victoria», of a Stellenbosch with two wins in its last six and in its last five at home - a count said after «en sus últimos N»."""
    form = _form_fact("home", "Stellenbosch", "LWDLWD")
    home = F("P:dossier.teams.home", "home", "venue_record", side="home", team="Stellenbosch", n=5, wins=2, draws=1, losses=2)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, form, home, home="Stellenbosch", away="Mamelodi Sundowns")

    wrong = "tells a record of the last 6 that the cited results contradict"
    assert wrong in said("En sus últimos seis partidos, Stellenbosch solo tiene una victoria.", "es")
    assert wrong in said("In their last six matches, Stellenbosch have only one win.", "en")
    assert said("En sus últimos seis partidos, Stellenbosch suma dos victorias.", "es") == ""
    assert "tells a record at home of the home side" in said(
        "La forma en casa de Stellenbosch en sus últimos 6 partidos muestra solo una victoria.", "es")
    assert said("La forma en casa de Stellenbosch en sus últimos 5 partidos muestra dos victorias.", "es") == ""
    assert said("En sus últimos seis partidos, Stellenbosch no ha logrado más de una victoria.", "es") == "", "a qualified count"
    assert said("En sus últimos seis partidos de liga, Stellenbosch suma una victoria.", "es") == "", "in one competition"

def test_the_forms_code_letters_are_not_told_in_spanish_ia429() -> None:
    """IA-429 (the v4 control sample of 16-dic-2026 and 14 days of chronicles): «la secuencia L, W, L, D, L, W», «resultados DLWWWL» -
    English letters a Spanish reader takes for others («D» reads as «derrota»)."""
    leeds = _form_fact("home", "Leeds", "DLWWWL")

    def said(text: str, lang: str) -> str:
        return _said(text, lang, leeds, home="Leeds", away="Ipswich")

    letters = "shows the form's code letters"
    assert letters in said("Leeds llega con la secuencia D, L, W, W, W, L en sus últimos seis partidos.", "es")
    assert letters in said("Leeds llega con resultados DLWWWL en sus últimos seis partidos.", "es")
    assert said("Leeds arrive with results DLWWWL in their last six matches.", "en") == "", "English readers read a form so"
    assert said("Leeds llega con tres victorias, un empate y dos derrotas en sus últimos seis partidos.", "es") == ""


def test_a_figure_of_one_side_tied_to_the_other_side_ia433() -> None:
    """IA-433 (the v4 LAB sample of 17-dic-2026): «El xG del equipo local, de 1,00 por partido frente a los 1,04 encajados por Maniema
    Union…» - the 1,04 is CR Belouizdad's own expected goals against; Maniema Union's are 0,68."""
    home, away = "CR Belouizdad", "Maniema Union"
    xg_home = F("P:dossier.teams.home", "home", "xg", side="home", team=home, xg_for=1.0, xg_against=1.04, n=8)
    xg_away = F("P:dossier.teams.away", "away", "xg", side="away", team=away, xg_for=1.29, xg_against=0.68, n=5)
    form_home = F("P:form.home", "home", "form", side="home", team=home, sequence="LDDWLW", n=6, wins=2, draws=2, losses=2,
                  goals_for=1.67, goals_against=0.83)
    form_away = F("P:form.away", "away", "form", side="away", team=away, sequence="WLWWWL", n=6, wins=4, draws=0, losses=2,
                  goals_for=2.0, goals_against=0.83)

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *(facts or (xg_home, xg_away)), home=home, away=away, section="risks")

    wrong = "ties a figure of the home side (1,04, its cited xg_against) to the away side"
    assert wrong in said("El xG del equipo local, de 1,00 por partido frente a los 1,04 encajados por Maniema Union, será una medida útil "
                         "del ataque de CR Belouizdad.", "es")
    assert "ties a figure of the home side (1.04, its cited xg_against) to the away side" in said(
        "The home side's xG of 1.00 per match against the 1.04 conceded by Maniema Union will be a useful measure.", "en")
    assert "ties a figure of the away side (1.29, its cited xg_for) to the home side" in said(
        "CR Belouizdad's 1.29 expected goals per match will be tested.", "en")
    assert "ties a figure of the away side (2,0, its cited goals_for) to the home side" in said(
        "El ataque de Maniema Union se medirá con los 2,0 goles por partido de CR Belouizdad.", "es", form_home, form_away)
    # the side's own figure, a figure both sides have, a figure tied by other words: they stay
    assert said("El xG del local, de 1,00 por partido, frente a los 0,68 encajados por Maniema Union, será la medida.", "es") == ""
    assert said("The home side's 1.00 per match against Maniema Union's 0.68 conceded will be the measure.", "en") == ""
    assert said("CR Belouizdad ha marcado 1,67 goles por partido, frente a 2,0 de Maniema Union.", "es", form_home, form_away) == ""
    assert said("Los dos encajan 0,83 goles por partido: los 0,83 de Maniema Union igualan a los del local.", "es", form_home,
                form_away) == "", "both sides' figure"
    assert said("La defensa de Maniema Union, que ha encajado 0,68 goles esperados por partido, recibe al ataque de CR Belouizdad.",
                "es") == ""

def test_a_figure_coordinated_with_a_record_and_a_first_meeting_of_sides_that_met_ia420() -> None:
    """IA-420 (14 days of readers' chronicles): «En casa ha ganado tres de sus seis últimos partidos, con empates 1 y derrotas 2, y genera 1,6
    goles esperados por partido frente a 1,32 concedidos» of an Enppi whose 1,6 is of every ground (13 sentences more than IA-419's), and «Es
    el primer enfrentamiento registrado entre ambos equipos» of a Badalona II - Espanyol II that met four months before (6 sentences)."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def xg(side: str, team: str, xg_for: float, xg_against: float, n: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "xg", side=side, team=team, xg_for=xg_for, xg_against=xg_against, n=n)

    def hung(text: str, lang: str, *facts: story.Fact) -> str:
        return un._hung_figure_problem(un.fold(text), lang, list(facts)) or ""

    enppi = (record("home", "Enppi", 6, 3, 1, 2), xg("home", "Enppi", 1.6, 1.32, 6))
    es = ("En casa ha ganado tres de sus seis últimos partidos, con empates 1 y derrotas 2, y genera 1,6 goles esperados por partido frente "
          "a 1,32 concedidos.")
    assert "1,6, the cited xg of every ground" in hung(es, "es", *enppi)
    assert "the cited xg of every ground" in hung("At home they have won three of their last six, with one draw and two defeats, and average "
                                                 "1.6 expected goals per match.", "en", *enppi)
    # with its own count, said before the verb or after the figure, it is told of other matches
    sociedad = (record("away", "Real Sociedad", 4, 0, 0, 4), xg("away", "Real Sociedad", 1.8, 2.04, 10))
    assert hung("Como visitante, el registro de Real Sociedad es de cuatro derrotas en cuatro partidos, y en sus últimos 10 partidos genera "
                "1,8 goles esperados y concede 2,04 por partido.", "es", *sociedad) == ""
    assert hung("Away, Real Sociedad have 4 defeats in 4 matches, and over their last 10 matches they create 1.8 expected goals and "
                "concede 2.04 per match.", "en", *sociedad) == ""
    assert hung(es.replace("concedidos.", "concedidos en sus últimos diez encuentros con estadísticas."), "es", *enppi) == ""
    # a first meeting of two sides the story has met
    met = inp(facts=FACTS)
    assert "tells a first meeting of two sides that have met" in (un._first_meeting_problem(
        un.fold("Es el primer enfrentamiento registrado entre ambos equipos en los datos disponibles."), "es", met) or "")
    assert "tells a first meeting" in (un._first_meeting_problem(un.fold("The two sides have never met."), "en", met) or "")
    assert un._first_meeting_problem(un.fold("Es el primer enfrentamiento de la temporada entre ambos equipos."), "es", met) is None
    assert un._first_meeting_problem(un.fold("It is the first meeting between the two sides in the group stage."), "en", met) is None
    alone = inp(facts=tuple(f for f in FACTS if not f.code.startswith("h2h")))
    assert un._first_meeting_problem(un.fold("Es el primer enfrentamiento entre ambos equipos."), "es", alone) is None, "never met: true"
    told = un.check_sentence(un.SentenceOut(text="Es el primer enfrentamiento entre ambos equipos.", refs=["P:fixture"]), lang="es",
                             section="summary", inp=met)
    assert told is not None and "tells a first meeting" in told


def test_a_total_told_with_its_participle_and_an_outlet_named_but_not_cited_ia421() -> None:
    """IA-421 (14 days of readers' chronicles): «Como local ganó los cuatro partidos disputados» (Lyon W, 16-dic), a record at one ground
    told as all of its matches there in words IA-386 did not read; «No gana en sus últimos seis partidos y ha perdido los cuatro partidos
    que ha jugado en casa», whose «últimos» is of the other count; and «Según diadejogo.pt, …» citing two other outlets' news."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def why(text: str, lang: str, *facts: story.Fact) -> str:
        return un._ground_total_problem(un.fold(text), lang, list(facts)) or ""

    whole = "as all of its matches there"
    lyon, vitesse = record("home", "Lyon W", 4, 4, 0, 0), record("home", "Vitesse", 4, 0, 0, 4)
    assert whole in why("Como local ganó los cuatro partidos disputados.", "es", lyon)
    assert whole in why("Como local ganó los cuatro partidos disputados. Hegerberg marcó 8 goles en 7 partidos recientes.", "es", lyon), (
        "the «recientes» of the next sentence")
    assert whole in why("Hegerberg marcó 8 goles en 7 partidos recientes. Como local ganó los cuatro partidos disputados.", "es", lyon)
    assert whole in why("En sus últimos diez partidos marcó 15 goles. Como local ganó los cuatro partidos disputados y perdió uno.", "es",
                        lyon), "a frame of another sentence"
    assert whole in why("Como visitante ha perdido los cinco partidos disputados.", "es", record("away", "Charlton W", 5, 0, 0, 5))
    assert whole in why("Lleva diez partidos sin perder y en casa ha ganado los cinco que ha disputado.", "es",
                        record("home", "Rangers", 5, 5, 0, 0))
    assert whole in why("Como visitantes han ganado los cuatro partidos que han disputado.", "es", record("away", "Goa", 4, 4, 0, 0))
    assert whole in why("Como local ha ganado dos de los cuatro partidos disputados y ha perdido dos.", "es",
                        record("home", "Vitesse", 4, 2, 0, 2))
    assert whole in why("At home they have won all four matches played.", "en", lyon)
    # the «últimos» of another count of the sentence does not make this one the last ones
    assert whole in why("No gana en sus últimos seis partidos y ha perdido los cuatro partidos que ha jugado en casa.", "es", vitesse)
    assert whole in why("Eyüpspor no gana en sus últimos 5 partidos y ha perdido los 5 que ha jugado en casa.", "es",
                        record("home", "Eyüpspor", 5, 0, 0, 5))
    # told as the last or the recorded ones, or under a frame of the last matches that holds for all the clause tells: stands
    assert why("Ha ganado los cinco partidos que ha disputado en casa en el periodo registrado.", "es", record("home", "X", 5, 5, 0, 0)) == ""
    assert why("Como visitante ha perdido los seis partidos disputados allí en esta muestra.", "es", record("away", "Y", 6, 0, 0, 6)) == ""
    assert why("Ha ganado los seis encuentros disputados como local en el registro disponible.", "es", record("home", "Z", 6, 6, 0, 0)) == ""
    assert why("En sus últimos diez partidos ha ganado cinco y ha perdido los cuatro que ha jugado como visitante.", "es",
               record("away", "W", 4, 0, 0, 4)) == ""
    assert why("Como local ha ganado sus últimos cuatro partidos y ha perdido los dos últimos fuera.", "es", lyon) == ""
    assert why("Hegerberg marcó 8 goles en 7 partidos jugados.", "es", lyon) == "", "no ground"

    # an outlet of the match's news named by its address, with none of its news cited
    deia, record_pt = news(201, "RUMOR", "Ioannidis está fuera del partido, según Paulo Fonseca.", source="diadejogo.pt"), news(
        202, "PROBABLE", "Manuel Mendonça podría perder su lugar en el once.", source="www.record.pt")
    relay = news(203, "RUMOR", "Un medio, citando a diadejogo.pt, dice que Ioannidis no juega.", source="www.ukr.net")
    match = inp(news=(deia, record_pt, relay))

    def outlet(text: str, *refs: str) -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang="es", section="risks", inp=match) or ""

    assert "names an outlet none of the news it cites comes from ('diadejogo.pt')" in outlet(
        "Según diadejogo.pt y record.pt, Manuel Mendonça podría perder su lugar en el once.", "E:202")
    assert outlet("Según diadejogo.pt, Ioannidis está fuera del partido, según Paulo Fonseca; es un rumor sin confirmar.", "E:201") == ""
    assert outlet("Un medio, citando a diadejogo.pt, dice que Ioannidis no juega; es un rumor sin confirmar.", "E:203") == "", (
        "its claim names it")
    assert outlet("Según Record, Manuel Mendonça podría perder su lugar en el once.", "E:202") == "", "a name with no dot is a word"
    assert un._host("www.Record.pt") == "record.pt" and un._host("Marca") is None


def test_todays_ground_a_count_beside_a_record_and_a_possessive_of_the_other_side_ia423() -> None:
    """IA-423 (the v4 LAB sample of 16-dic-2026, 17:00 UTC): of the second leg of Colombia's final at Bucaramanga's ground, «Es la final
    de vuelta…, disputada en el campo de Santa Fe, donde Bucaramanga ganó la ida 2-0 en el campo de Santa Fe» and «…obliga a Santa Fe a
    responder en su propio campo»; «…frente a un Bishop's Stortford que llega con dos derrotas en sus últimos tres partidos», unjudged
    because the streak's reference also cites the record at a ground; and «Su último resultado…» of Göztepe right after Amed."""
    def said(text: str, lang: str = "es", **tie: Any) -> str:
        of = inp(news=(), home="Bucaramanga", away="Santa Fe", competition="Primera A", tie=tie,
                 facts=(F("P:fixture", "summary", "match_intro", competition="Primera A", round="Clausura - Final"),))
        return un._ground_problem(un.fold(text), lang, of, text) or ""

    final = {"kind": "second_leg"}
    assert "puts today's match at Santa Fe's ground" in said(
        "Es la final de vuelta de la Primera A Clausura, disputada en el campo de Santa Fe, donde Bucaramanga ganó la ida 2-0 en el campo "
        "de Santa Fe.", **final)
    assert "tells Santa Fe to play today on its own ground" in said(
        "La ventaja de 2-0 de Bucaramanga obliga a Santa Fe a responder en su propio campo en el partido decisivo.", **final)
    assert "tells Santa Fe to play today on its own ground" in said(
        "Bucaramanga's 2-0 lead forces Santa Fe to respond on their own ground in the decisive match.", "en", **final)
    # another match's ground, told with its own words, stays
    assert said("La ida, disputada en el estadio de Santa Fe, la ganó Bucaramanga 2-0.", **final) == ""
    assert said("El último enfrentamiento, disputado en el campo de Santa Fe hace dos meses, terminó 2-1.", **final) == ""
    assert said("Santa Fe ganó 2-1 en su propio campo hace dos meses.", **final) == ""
    assert said("La vuelta, disputada en el campo de Santa Fe, decidirá el título.") == "", "the return leg of a first leg"
    assert said("Bucaramanga recibe a Santa Fe, que responderá en su propio campo en la vuelta.") == "", "the return leg of a first leg"

    # a count of all the last matches, in a sentence that also cites a record at a ground
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def form(side: str, team: str, seq: str) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"))

    cited = [record("away", "Worcester City", 4, 3, 0, 1),
             F("P:dossier.teams.away", "away", "streak_unbeaten", side="away", team="Worcester City", n=4),
             form("home", "Bishop's Stortford", "DLWWLD")]
    beside = ("El partido se decidirá por si el Worcester City mantiene su racha de cuatro partidos sin perder frente a un Bishop's "
              "Stortford que llega con dos derrotas en sus últimos tres partidos.")
    assert "that the cited results contradict" in (un._record_problem(un.fold(beside), "es", cited) or "")
    assert un._record_problem(un.fold(beside.replace("dos derrotas", "una derrota")), "es", cited) is None
    assert un._record_problem(un.fold("Como visitante, el Worcester City ha ganado tres de sus últimos cuatro."), "es", cited) is None, (
        "a count at a ground is IA-384's")
    assert un._record_problem(un.fold("It is worth following whether Worcester City keep their away record, with 3 wins in their last 4 "
                                      "matches at this venue."), "en", cited) is None
    assert un._record_problem(un.fold("El rendimiento visitante del Worcester City, con tres victorias en sus últimos cuatro partidos "
                                      "allí, es la clave."), "es", cited) is None
    assert "contradict" in (un._record_problem(un.fold(
        "Bishop's Stortford have lost two of their last three matches and have not won most of their recent home games."), "en", cited)
        or ""), "the ground of the next predicate is not this count's"

    # «su» of the other side, named last, in a paragraph that tells both
    data = good()
    data["es"]["summary"] = [S("El Liverpool visita al Manchester United en la jornada 9 de la Premier League.", "P:fixture"),
                             S("Su último resultado fue un 3-0 al Everton como visitante.", "P:results.away.1")]
    data["en"]["summary"] = [S("Liverpool visit Manchester United on matchday 9 of the Premier League.", "P:fixture"),
                             S("Their latest result was a 3-0 win at Everton.", "P:results.away.1")]
    refused = un.validate(un.NarrativeOut.model_validate(data), inp())
    assert [p.where for p in refused.problems if "(IA-423)" in p.why] == ["es.summary[1]", "en.summary[1]"]
    data["es"]["summary"][0] = S("El Manchester United recibe al Liverpool en la jornada 9 de la Premier League.", "P:fixture")
    data["en"]["summary"][0] = S("Manchester United host Liverpool on matchday 9 of the Premier League.", "P:fixture")
    assert not [p for p in un.validate(un.NarrativeOut.model_validate(data), inp()).problems if "(IA-423)" in p.why], (
        "the side named last is the possessive's own")


def test_a_paragraph_opened_by_the_possessive_of_one_side_ia434() -> None:
    """IA-434 (the v4 LAB sample of 17-dic-2026): Almería - Valladolid's form paragraph, about both sides, opened with «Su último resultado
    fue un empate 3-3 en casa ante el Albacete…» of Almería, right after a lead that named Valladolid last."""
    def opened(data: dict[str, Any]) -> list[str]:
        return [p.where for p in un.validate(un.NarrativeOut.model_validate(data), inp()).problems if "(IA-434)" in p.why]

    data = good()  # its head-to-head ends naming Liverpool: «…lo ganó el Liverpool por 1-2 como visitante»
    data["es"]["risks"][0] = S("Su baja más sensible es Lisandro Martínez, lesionado en el isquiotibial.", "P:absences.home.1")
    data["en"]["risks"][0] = S("Their most sensitive absence is Lisandro Martínez, with a hamstring injury.", "P:absences.home.1")
    assert opened(data) == ["es.risks[0]", "en.risks[0]"]
    data["es"]["risks"][0] = S("Su duda es Mohamed Salah, por unas molestias.", "P:absences.away.1")
    data["en"]["risks"][0] = S("Their doubt is Mohamed Salah, with a knock.", "P:absences.away.1")
    assert opened(data) == [], "Liverpool's, the side named last before it"
    data = good()  # nothing before the lead
    data["es"]["summary"] = [S("Su último resultado fue un 3-0 al Everton como visitante.", "P:results.away.1"), good()["es"]["summary"][0]]
    data["en"]["summary"] = [S("Their latest result was a 3-0 win at Everton.", "P:results.away.1"), good()["en"]["summary"][0]]
    assert opened(data) == ["es.summary[0]", "en.summary[0]"]
    data = good()  # a side's own paragraph, and a sentence about both sides
    data["es"]["home"][0] = S("Su último resultado fue una victoria 2-1 ante el Fulham en casa.", "P:results.home.1")
    data["en"]["home"][0] = S("Their latest result was a 2-1 home win over Fulham.", "P:results.home.1")
    data["es"]["h2h"][0] = S("Sus últimos 8 duelos dejan 2 victorias del Manchester United, 3 empates y 3 del Liverpool.", "P:h2h")
    data["en"]["h2h"][0] = S("Their last 8 meetings brought 2 Manchester United wins, 3 draws and 3 for Liverpool.", "P:h2h")
    assert opened(data) == []


def test_a_figure_of_every_match_told_away_with_the_singular_goal_ia435() -> None:
    """IA-435 (the v4 LAB sample of 17-dic-2026, 04:45 UTC): «…frente a un Osijek que ha promediado 1,0 gol por partido como visitante»
    - the 1,0 is Osijek's figure of every match; IA-415 read «goles», not «gol»."""
    form = F("P:form.away", "away", "form", side="away", team="NK Osijek", sequence="WLLWLW", n=6, wins=3, draws=0, losses=3,
             goals_for=1.0, goals_against=1.83)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, form, home="Istra 1961", away="NK Osijek", section="risks")

    wrong = "tells a figure of every match (1"
    assert wrong in said("La forma del Istra 1961 en casa se mide con un Osijek que ha promediado 1,0 gol por partido como visitante.", "es")
    assert wrong in said("Istra 1961 face an Osijek side that has averaged 1.0 goal per match away from home.", "en")
    assert wrong in said("El Osijek ha marcado 1,0 goles por partido como visitante.", "es"), "the plural, as before"
    assert said("El Osijek ha marcado 1,0 gol por partido en sus últimos seis partidos.", "es") == ""


def test_the_forms_spanish_letters_are_not_told_either_ia436() -> None:
    """IA-436 (14 days of stored chronicles and the v4 LAB sample of 17-dic-2026): «una secuencia de GGPPGG», «G G G G E P» of a form
    PGGGGE, «la secuencia L G G G P G» - letters again, Spanish or mixed, five of 19 not the side's form."""
    leeds = _form_fact("home", "Leeds", "WWLLWW")

    def said(text: str, lang: str) -> str:
        return _said(text, lang, leeds, home="Leeds", away="Ipswich")

    letters = "shows the form's code letters"
    assert letters in said("Leeds llega con una secuencia de GGPPGG en sus últimos seis partidos.", "es")
    assert letters in said("Sus últimos seis resultados son G, G, P, P, G, G.", "es")
    assert letters in said("Leeds llega con la secuencia L G G P G G en sus últimos seis partidos.", "es"), "mixed"
    assert said("Leeds llega con cuatro victorias y dos derrotas en sus últimos seis partidos.", "es") == ""
    assert said("Leeds arrive with four wins and two defeats in their last six matches.", "en") == ""


def test_the_matchdays_ordinal_is_its_number_in_both_languages_ia438() -> None:
    """IA-438 (readers' chronicles of 10 to 17-dic-2026): «Partido de la sexta jornada de la UEFA Europa Conference League…» / "Match of
    matchday 6 of the UEFA Europa Conference League…" was refused as other numbers - the lead's only sentence, so the whole chronicle."""
    def same(es: str, en: str) -> bool:
        return un._same_numbers(es, en, inp())

    assert same("Manchester United recibe al Liverpool en la novena jornada de la Premier League.",
                "Manchester United host Liverpool on matchday 9 of the Premier League.")
    assert same("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.",
                "Manchester United host Liverpool on the ninth matchday of the Premier League.")
    assert same("El partido corresponde a la sexta jornada de la fase de liga.", "The match is a sixth-day league phase fixture.")
    assert same("Partido de la sexta jornada.", "Sixth-matchday fixture.")
    assert not same("Manchester United recibe al Liverpool en la décima jornada de la Premier League.",
                    "Manchester United host Liverpool on matchday 9 of the Premier League."), "another number is still refused"
    assert same("Juega en la Segunda División desde la segunda vuelta.", "They play in the Segunda División since the second half of the "
                "season."), "an ordinal of no matchday is no number, as before"


def test_the_digits_of_a_sides_own_name_written_short_ia439() -> None:
    """IA-439 (Conference League, 17-dic-2026): «Iberia 1999 perdió 0-1 en casa ante el Crvena Zvezda…» of FC Iberia 1999 was refused for
    «numbers not in what it cites: 1999» - the name taken out only as the facts write it."""
    last = F("P:results.away.1", "away", "result", side="away", team="FC Iberia 1999", opponent="Crvena Zvezda", venue="home",
             goals_for=0, goals_against=1, outcome="L", competition="UEFA Europa Conference League", order=1)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, last, home="FK Jablonec", away="FC Iberia 1999", section="away")

    assert said("Iberia 1999 perdió 0-1 en casa ante el Crvena Zvezda en su último partido.", "es") == ""
    assert said("Iberia 1999 lost 0-1 at home to Crvena Zvezda in their latest match.", "en") == ""
    assert "numbers not in what it cites: 1998" in said("Iberia 1998 perdió 0-1 en casa ante el Crvena Zvezda en su último partido.",
                                                        "es"), "a number of no name stays refused"


def test_a_probable_item_put_in_its_outlets_mouth_with_a_verb_is_attributed_ia441() -> None:
    """IA-441 (Copa del Rey, 17-dic-2026): «Sports Mole indica que…», «Sport señala que…» were refused as «a probable item told as a fact»,
    and the chronicle of Real Madrid with them: the outlet named with its verb is the attribution the rule asks for."""
    claim = "Mohamed Salah está en duda por unas molestias en el tobillo."
    probable = inp(news=(news(102, "PROBABLE", claim, source="Sports Mole"),))

    def verdict_of(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["E:102"]), lang=lang, section="risks", inp=probable)

    told = "a probable item told as a fact (attribute it)"
    assert verdict_of(claim) == told, "without its outlet it is told as a fact"
    assert verdict_of("Sports Mole indica que Mohamed Salah está en duda por unas molestias en el tobillo.") is None
    assert verdict_of("Sports Mole señala que Mohamed Salah está en duda por unas molestias en el tobillo.") is None
    assert verdict_of("Sports Mole says Mohamed Salah is a doubt with an ankle problem.", "en") is None
    assert verdict_of("Mohamed Salah is a doubt with an ankle problem.", "en") == told
    assert verdict_of("El Liverpool no cuenta con Mohamed Salah, en duda por unas molestias en el tobillo.") == told, "«no cuenta con» is no outlet"
    assert verdict_of("Se confirma que Mohamed Salah está en duda por unas molestias en el tobillo.") == told, "nor is «se confirma»"
    said = inp(news=(news(103, "PROBABLE", "Wesley Saïd está en duda por una lesión en el muslo.", source="Sports Mole"),))
    named = un.SentenceOut(text="Wesley Saïd is a doubt with a thigh injury.", refs=["E:103"])
    assert un.check_sentence(named, lang="en", section="risks", inp=said) == told, "«Saïd» folds to «said», and is no outlet"


def test_a_players_place_on_the_pitch_that_no_fact_gives_ia437() -> None:
    """IA-437 (the v4 LAB sample of 17-dic-2026 and 14 days of stored chronicles): «La condición física de N. Mujakic marcará el centro del
    campo y la defensa del Erzurumspor FK», «…el ataque de Cardiff podría perder a uno de sus jugadores clave» (of a defender) - the
    provider gives an absence's name, status and reason, never the player's position."""
    home, away = "Başakşehir", "Erzurumspor FK"
    mujakic = F("P:absences.away.2", "away", "absence", side="away", team=away, player="N. Mujakic", status="doubtful",
                reason="Muscle Injury", kind="injury", key=True)
    bayram = F("P:absences.home.2", "home", "absence", side="home", team=home, player="E. Bayram", status="out",
               reason="Knee Injury", kind="injury", key=True)
    scorer = F("P:dossier.players.home", "home", "top_scorer", side="home", team=home, player="E. Bayram", goals=5, matches=10)

    def said(text: str, lang: str, *facts: story.Fact, news_items: tuple[un.NewsItem, ...] = ()) -> str:
        cited = facts or (mujakic,)
        of = inp(news=news_items, home=home, away=away, facts=cited)
        refs = sorted({f.ref for f in cited} | {n.ref for n in news_items})
        return un.check_sentence(un.SentenceOut(text=text, refs=refs), lang=lang, section="risks", inp=of) or ""

    place = "tells a player's place on the pitch"
    assert place in said("La condición física de N. Mujakic, que es duda, marcará el centro del campo y la defensa del Erzurumspor FK.", "es")
    assert place in said("N. Mujakic es duda, por lo que el ataque del Erzurumspor FK podría perder a uno de sus jugadores.", "es")
    assert place in said("N. Mujakic is a doubt, so Erzurumspor FK's defence could be without a key player.", "en")
    assert place in said("Erzurumspor FK, con N. Mujakic en duda, puede perder presencia ofensiva.", "es")
    # no line said, the other side's line, a news item that says it, the attack of a side without its scorer
    assert said("N. Mujakic es duda por una lesión muscular en el Erzurumspor FK.", "es") == ""
    assert said("Conviene observar el ataque de Başakşehir frente a un Erzurumspor FK con N. Mujakic en duda.", "es") == ""
    gazzetta = un.NewsItem(301, "E:301", "lineup", "PROBABLE", "away", "Según Gazzetta, Mujakic es duda y el centro del campo cambia.",
                           "media", "c" * 64, None, False, "Gazzetta")
    assert said("Según Gazzetta, N. Mujakic es duda y el centro del campo del Erzurumspor FK puede cambiar.", "es", mujakic,
                news_items=(gazzetta,)) == ""
    assert said("Sin E. Bayram, que ha marcado 5 goles en 10 partidos, el ataque de Başakşehir pierde sus goles.", "es", bayram,
                scorer) == ""
    assert place in said("Sin E. Bayram, la defensa de Başakşehir pierde a un jugador clave.", "es", bayram, scorer), "not the attack"


def test_what_happened_at_one_ground_is_told_from_its_record_ia415() -> None:
    """IA-415: the v4 sample of 16-dic-2026 told «la racha sin derrotas de Chennaiyin en casa» (a defeat in its last six there), «las derrotas
    que ha sufrido fuera» of a Häcken W with none away, and «sus 1,36 goles esperados por partido en casa» of a Lecce whose 1,36 is its
    figure of every match. 14 days of readers' chronicles told the last one 9 times (Fortuna Sittard, Athletic, Pafos…)."""
    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def result(side: str, team: str, order: int, venue: str, outcome: str) -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, order=order, venue=venue, outcome=outcome,
                 opponent="Rival FC", competition="Liga", goals_for=1 if outcome != "L" else 0, goals_against=1 if outcome != "W" else 0)

    def xg(side: str, team: str, xg_for: float, xg_against: float) -> story.Fact:
        return F(f"P:xg.{side}", side, "xg", side=side, team=team, xg_for=xg_for, xg_against=xg_against, n=10)

    def form(side: str, team: str, seq: str, gf: float, ga: float) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"), goals_for=gf, goals_against=ga)

    def streak(text: str, lang: str, *facts: story.Fact) -> str:
        return un._streak_venue_problem(un.fold(text), lang, list(facts)) or ""

    def own(text: str, lang: str, *facts: story.Fact) -> str:
        return un._own_at_ground_problem(un.fold(text), lang, list(facts)) or ""

    def figure(text: str, lang: str, *facts: story.Fact) -> str:
        return un._per_match_at_ground_problem(un.fold(text), lang, list(facts)) or ""

    # the side's name between a streak and its ground (IA-359 widened)
    che = "El partido medirá la racha sin derrotas de Chennaiyin en casa ante un Inter Kashi que encaja mucho."
    assert "tells a streak at home of the home side" in streak(che, "es", record("home", "Chennaiyin", 6, 3, 2, 1))
    assert streak(che, "es", record("home", "Chennaiyin", 6, 3, 3, 0)) == ""
    assert "tells a streak at home of the home side" in streak("It will test the unbeaten run of Chennaiyin at home.", "en",
                                                               record("home", "Chennaiyin", 6, 3, 2, 1))
    assert "of the away side" in streak("Se verá la racha sin derrotas de Inter Kashi en casa.", "es", record("home", "Chennaiyin", 6, 3, 2, 1),
                                        record("away", "Inter Kashi", 4, 1, 1, 2))  # its record away does not tell its home
    assert streak("Lleva cinco partidos sin perder en sus últimos cinco partidos de liga en casa.", "es",
                  record("home", "Sporting Clube de Portugal", 5, 3, 2, 0)) == ""
    # defeats, wins or draws told as the side's own at a ground
    hac = "Conviene seguir si Häcken W evita las derrotas que ha sufrido fuera."
    assert "does not have" in own(hac, "es", record("away", "Häcken W", 3, 1, 2, 0))
    assert own(hac, "es", record("away", "Häcken W", 3, 1, 1, 1)) == ""
    assert "does not have" in own("Häcken W will try to avoid the defeats it has suffered away.", "en", record("away", "Häcken W", 3, 1, 2, 0))
    assert "no cited record" in own("Conviene seguir si Häcken W corrige sus derrotas como visitante.", "es",
                                    form("away", "Häcken W", "WLWDLW", 1.5, 1.2))
    assert own("Conviene seguir si Häcken W evita las derrotas fuera de casa.", "es", record("away", "Häcken W", 3, 1, 2, 0)) == ""
    assert own("Häcken W sumó sus victorias en casa.", "es", result("away", "Häcken W", 1, "home", "W")) == ""
    # a figure of every match told at one ground (the readers' chronicles) ...
    assert "the cited xg of every ground" in figure("El Lecce llega con sus 1,36 goles esperados por partido en casa.", "es",
                                                    xg("home", "Lecce", 1.36, 1.2))
    assert "as one at home" in figure("Fortuna Sittard ha encajado 1,73 goles esperados por partido en casa en sus últimos diez partidos.",
                                      "es", xg("home", "Fortuna Sittard", 1.15, 1.73))
    assert "as one at home" in figure("El Athletic ha ganado dos de sus tres partidos en casa y promedia 1,96 goles esperados por partido "
                                      "como local.", "es", record("home", "Athletic Club", 3, 2, 0, 1), xg("home", "Athletic Club", 1.96, 1.2))
    assert "as one away" in figure("Pafos have conceded 2.88 expected goals per match away in their last 10 matches with statistics.", "en",
                                   xg("away", "Pafos", 1.07, 2.88))
    assert "the cited form of every ground" in figure("El registro fuera de casa de Lorient mostrará si puede mantener los 0,83 goles "
                                                      "recibidos por partido como visitante.", "es", form("away", "Lorient", "WDLWDL", 0.67, 0.83))
    assert "as one at home" in figure("En casa, el Lecce genera 1,4 goles esperados por partido.", "es", xg("home", "Lecce", 1.36, 1.2))
    # ... and not a record at a ground beside a figure of every match (the first replay read these 10 as one: all true)
    assert figure("Al-Qadisiyah FC ganó 5 de sus 6 partidos como visitante y promedia 2,34 goles esperados por partido en sus últimos 10.",
                  "es", record("away", "Al-Qadisiyah FC", 6, 5, 1, 0), xg("away", "Al-Qadisiyah FC", 2.34, 1.42)) == ""
    assert figure("Real Madrid has won all five of its away matches and averages 2.89 expected goals per match in its last ten with "
                  "statistics.", "en", xg("away", "Real Madrid", 2.89, 1.05)) == ""
    assert figure("Córdoba ha ganado sus cuatro partidos en casa esta temporada y promedia 3 goles por partido en su forma reciente.", "es",
                  form("home", "Cordoba", "DWDWWW", 3.0, 1.17)) == ""
    assert figure("Chippa United tiene 1 victoria, 3 empates y 2 derrotas en sus últimos 6 partidos en casa, y promedia 0,68 goles esperados "
                  "a favor y 0,93 en contra en sus últimos 10 partidos.", "es", xg("home", "Chippa United", 0.68, 0.93)) == ""
    assert figure("El Lecce marca 2,10 goles por partido en casa.", "es", xg("home", "Lecce", 1.36, 1.2)) == ""  # not a cited figure
    # wired into the check of every sentence
    lecce = xg("home", "Lecce", 1.36, 1.2)
    why = un.check_sentence(un.SentenceOut(text="El Lecce llega con sus 1,36 goles esperados por partido en casa.", refs=["P:xg.home"]),
                            lang="es", section="home", inp=inp(news=(), home="Lecce", away="Inter", facts=(lecce,))) or ""
    assert "a figure of every match" in why, why
    hk = record("away", "Häcken W", 3, 1, 2, 0)
    why = un.check_sentence(un.SentenceOut(text=hac, refs=["P:dossier.teams.away"]), lang="es", section="closing",
                            inp=inp(news=(), home="Lyon W", away="Häcken W", facts=(hk,))) or ""
    assert "does not have" in why, why


def test_a_count_at_one_ground_is_told_from_its_record_ia384() -> None:
    """IA-384: 14 days of readers' chronicles told counts of results AT ONE GROUND that nothing cited gives - «Lokomotiva ha ganado dos
    de sus últimos seis en casa» and «El Estrela ha ganado solo una vez en sus últimos seis partidos fuera de casa», from forms of every
    ground; «perdió sus últimos cuatro encuentros en casa» from a record at home of five matches with a draw, in no order. Only the side's
    cited ``venue_record`` (the ground it plays today), or its cited last results in order, can hold one."""
    def said(text: str, lang: str, home: str, away: str, *facts: story.Fact) -> str:
        of = inp(news=(), home=home, away=away, facts=facts)
        refs = sorted({f.ref for f in facts})
        return un.check_sentence(un.SentenceOut(text=text, refs=refs), lang=lang, section="summary", inp=of) or ""

    def form(side: str, team: str, seq: str) -> story.Fact:
        return F(f"P:form.{side}", side, "form", side=side, team=team, sequence=seq, n=len(seq), wins=seq.count("W"),
                 draws=seq.count("D"), losses=seq.count("L"))

    def record(side: str, team: str, n: int, w: int, d: int, lost: int) -> story.Fact:
        return F(f"P:dossier.teams.{side}", side, "venue_record", side=side, team=team, n=n, wins=w, draws=d, losses=lost)

    def result(side: str, team: str, order: int, venue: str, outcome: str) -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, order=order, venue=venue, outcome=outcome,
                 opponent="Rival FC", competition="Liga", goals_for=1 if outcome != "L" else 0, goals_against=1 if outcome != "W" else 0)

    refused = "tells a record"
    # the readers' chronicles: false or unsaid, refused
    lok, din = "Lokomotiva", "Dinamo Zagreb"
    why = said("Dinamo llega con cuatro victorias en sus últimos seis partidos, mientras que Lokomotiva ha ganado dos de sus últimos seis "
               "en casa.", "es", lok, din, form("home", lok, "LLWLWD"), form("away", din, "WLWWWL"))
    assert refused in why and "at home of the home side that no cited record" in why, why
    assert refused in said("Dinamo arrives with four wins in its last six matches, while Lokomotiva has won two of its last six at home.",
                           "en", lok, din, form("home", lok, "LLWLWD"), form("away", din, "WLWWWL"))
    por, est = "FC Porto", "Estrela"
    assert refused in said("El Estrela ha ganado solo una vez en sus últimos seis partidos fuera de casa.", "es", por, est,
                           form("away", est, "LLLWDW"))
    assert refused in said("Estrela have won only once in their last six matches away from home.", "en", por, est,
                           form("away", est, "LLLWDW"))
    wor, lee = "Workington", "Leek Town"
    assert refused in said("Workington llega sin ganar en cinco partidos, mientras que Leek Town no ha perdido sus dos últimos partidos de "
                           "liga como local.", "es", lee, wor, record("away", wor, 5, 2, 0, 3), form("home", lee, "WLDDLW"))
    assert refused in said("Workington have gone five matches without a win, while Leek Town have not lost their last two league matches "
                           "at home.", "en", lee, wor, record("away", wor, 5, 2, 0, 3), form("home", lee, "WLDDLW"))
    bol = "Boluspor"
    why = said("Boluspor perdió sus últimos cuatro encuentros en casa.", "es", bol, "Sakaryaspor", record("home", bol, 5, 0, 1, 4))
    assert refused in why and "the cited record of its matches there does not give" in why, why
    assert refused in said("Boluspor have lost their last four at home.", "en", bol, "Sakaryaspor", record("home", bol, 5, 0, 1, 4))
    assert refused in said("Hajer has not won in its last five home matches.", "en", "Hajer", "Al-Fateh", record("home", "Hajer", 5, 1, 1, 3))
    assert refused in said("Lokomotiva ha ganado tres de sus últimos seis en casa.", "es", lok, din, record("home", lok, 6, 2, 1, 3))
    # the record of the ground, cited and saying it: stands (real sentences)
    assert refused not in said("Kashima suma tres victorias y dos empates en sus últimos cinco partidos como local.", "es", "Kashima",
                               "Urawa", record("home", "Kashima", 5, 3, 2, 0))
    assert refused not in said("Como visitante tiene dos victorias y dos empates en sus últimos cuatro partidos fuera de casa.", "es",
                               "Vitesse", "Volendam", record("away", "Volendam", 4, 2, 2, 0))
    assert refused not in said("Heracles ganó sus últimos cuatro partidos como local.", "es", "Heracles", "PEC Zwolle",
                               record("home", "Heracles", 4, 4, 0, 0))
    assert refused not in said("Gol Gohar empató sus dos últimos partidos en casa.", "es", "Gol Gohar", "Sepahan",
                               record("home", "Gol Gohar", 2, 0, 2, 0))
    assert refused not in said("Orduspor 1967 arrives as host with four wins in its last four home matches.", "en", "Orduspor 1967",
                               "Fatih Karagümrük", record("home", "Orduspor 1967", 4, 4, 0, 0))
    assert refused not in said("Lokomotiva ha ganado dos de sus últimos seis en casa.", "es", lok, din, record("home", lok, 6, 2, 1, 3))
    # ... or its cited results in order, at that ground
    bur = "Burnley"
    assert refused not in said("Burnley ha ganado sus dos últimos partidos como visitante.", "es", "Everton", bur,
                               result("away", bur, 1, "away", "W"), result("away", bur, 2, "home", "D"), result("away", bur, 3, "away", "W"))
    assert refused in said("Burnley ha ganado sus tres últimos partidos como visitante.", "es", "Everton", bur,
                           result("away", bur, 1, "away", "W"), result("away", bur, 2, "home", "D"), result("away", bur, 3, "away", "W"))
    # a count of every ground, the match's own ground, a streak (IA-359's) or an infinitive: not judged
    assert refused not in said("Reddis juega en casa ante un Racing Santander que ha ganado cinco de sus últimos seis partidos.", "es",
                               "Reddis", "Racing Santander", form("away", "Racing Santander", "WWLWWW"))
    assert refused not in said("El City llega como visitante con cuatro victorias en sus últimos seis partidos.", "es", "Crystal Palace",
                               "Manchester City", form("away", "Manchester City", "WWLWLW"))
    assert refused not in said("Lleva cuatro partidos sin perder y no ha conseguido ganar en sus últimos cinco en casa.", "es", lok, din,
                               record("home", lok, 5, 3, 2, 0))


def test_the_meetings_are_told_as_they_are_ia381() -> None:
    """IA-381: the head-to-head is the LAST meetings PrediGol holds, the first the latest. The readers' chronicles of two weeks told a
    total no fact gives («Los dos equipos se han enfrentado ocho veces», of Villarreal - Real Sociedad) and, as the latest meeting, one
    that was not («El encuentro más reciente, un empate 3-3 …», of FC Nordsjaelland - Lyngby: the latest was the 0-0 of the week
    before)."""
    nor, lyn = "FC Nordsjaelland", "Lyngby"
    h2h = F("P:h2h", "h2h", "h2h", n=8, home_wins=1, draws=5, away_wins=2, home=nor, away=lyn)
    m1 = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=nor, away=lyn, goals_home=0, goals_away=0, winner="draw", home_was="home",
           months_ago=0, competition="Superliga", after_extra_time=None)
    m2 = F("P:h2h.meeting.2", "h2h", "h2h_meeting", home=nor, away=lyn, goals_home=0, goals_away=4, winner="away", home_was="away",
           months_ago=1, competition="DBU Pokalen", after_extra_time=None)
    m3 = F("P:h2h.meeting.3", "h2h", "h2h_meeting", home=nor, away=lyn, goals_home=3, goals_away=3, winner="draw", home_was="away",
           months_ago=2, competition="Superliga", after_extra_time=None)
    last = F("P:results.home.1", "home", "result", side="home", team=nor, opponent="HNK Hajduk Split", venue="away", goals_for=4,
             goals_against=0, outcome="W", competition="UEFA Europa Conference League", order=1)
    of = inp(news=(), home=nor, away=lyn, facts=(h2h, m1, m2, m3, last))

    def said(text: str, refs: list[str], lang: str = "es") -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=refs), lang=lang, section="h2h", inp=of) or ""

    total = "tells how many times the two have met"
    assert total in said("Los dos equipos se han enfrentado ocho veces: el Nordsjaelland ganó uno, el Lyngby dos y cinco fueron empates.",
                         [h2h.ref])
    assert total in said("The two sides have met eight times, with Nordsjaelland winning one, Lyngby two and five draws.", [h2h.ref], "en")
    assert total in said("Se han medido en ocho ocasiones, con cinco empates.", [h2h.ref])
    assert total in said("Los dos equipos se han enfrentado ocho veces; el último duelo terminó 0-0.", [h2h.ref, m1.ref]), (
        "the last ones said in another clause")
    for kept in ("En sus últimos ocho enfrentamientos hubo una victoria del Nordsjaelland, cinco empates y dos del Lyngby.",
                 "Se han enfrentado ocho veces en los últimos tres años, con cinco empates.",
                 "Los equipos se han enfrentado ocho veces en el registro de estos datos, con cinco empates."):
        assert said(kept, [h2h.ref]) == "", kept
    assert said("They have met eight times in the last three seasons, with five draws.", [h2h.ref], "en") == ""
    assert un._total_meetings_problem(un.fold("Según el club, se han enfrentado 41 veces en partido oficial."), "es") is not None
    told = news(104, "CONFIRMED", "Se han enfrentado 41 veces en partido oficial.", source="fcn.dk")
    with_news = inp(news=(told,), home=nor, away=lyn, facts=(h2h,))
    why = un.check_sentence(un.SentenceOut(text="Según fcn.dk, se han enfrentado 41 veces en partido oficial.", refs=[told.ref]),
                            lang="es", section="h2h", inp=with_news) or ""
    assert total not in why, "a total a cited news item tells is its source's to tell"

    latest = "tells as the latest meeting one that is not"
    published = ("El encuentro más reciente, un empate 3-3 en el campo del Lyngby en la Superliga, fue hace dos meses; la ida de la DBU "
                 "Pokalen terminó 4-0 para el Lyngby.")
    assert latest in said(published, [m3.ref, m2.ref]) and "meeting 2, 3" in said(published, [m3.ref, m2.ref])
    assert latest in said("The most recent meeting, a 3-3 draw at Lyngby's ground in the Superliga, was two months ago.", [m3.ref], "en")
    assert latest in said("El último duelo, hace dos meses, terminó 3-3 en el campo del Lyngby.", [m3.ref])
    assert said("El encuentro más reciente, la semana pasada, terminó 0-0 en el campo del Nordsjaelland; antes, el Lyngby ganó 4-0 la ida "
                "de la DBU Pokalen.", [m1.ref, m2.ref]) == ""
    assert said("Hace dos meses empataron 3-3 en el campo del Lyngby.", [m3.ref]) == "", "no latest meeting told"
    assert said("En los últimos ocho enfrentamientos hubo cinco empates; hace dos meses empataron 3-3 en el campo del Lyngby.",
                [h2h.ref, m3.ref]) == "", "the last ones, not the latest one"
    assert un._latest_meeting_problem(un.fold("Su victoria más reciente fue un 4-0 al Hajduk Split; hace dos meses empató 3-3 con el "
                                              "Lyngby."), "es", [last.ref, m3.ref], [last, m3]) is None, "a result is the side's own"

def test_the_round_and_how_it_is_settled_ia344() -> None:
    """IA-344: in 21 days, 33 of the 133 readers' chronicles of a knockout round said something false of the round: «Es una final a
    partido único» of the first leg of a final (the packet's phase knew it was a first leg; the story did not tell it and the model
    guessed), «un partido de eliminatoria en el que el ganador avanza» of a first leg, «semifinal» of every match of a «4th Round». The
    model is now told the round's name and how it is settled, and a sentence may say only that."""
    def cup(label: str, kind: str | None = None, *more: story.Fact, size: int | None = None) -> un.NarrativeInput:
        return inp(news=(), competition="Copa", tie={**({"kind": kind} if kind else {}), **({"round_size": size} if size else {})},
                   facts=(F("P:fixture", "summary", "match_intro", competition="Copa", round=label), *more))

    def said(text: str, lang: str, of: un.NarrativeInput, section: str = "summary", ref: str = "P:fixture") -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=[ref]), lang=lang, section=section, inp=of) or ""

    # what the model is told: the round by its name, the tie as the packet's phase knows it
    fourth = F("P:fixture", "summary", "match_intro", competition="Copa", round="4th Round")
    assert un.spelled_out(fourth, MU, LIV, {"kind": "single_match"}) == {
        "tie_es": "a partido único", "tie_en": "single-match tie", "round_es": "la cuarta ronda", "round_en": "the fourth round"}
    assert un.spelled_out(fourth, MU, LIV) == {"tie_es": un.TIE_NOT_KNOWN, "tie_en": un.TIE_NOT_KNOWN, "tie_never": un.TIE_NEVER_UNKNOWN,
                                               "round_es": "la cuarta ronda", "round_en": "the fourth round"}
    assert un.spelled_out(F("P:fixture", "summary", "match_intro", competition="Liga", round="Apertura - Play Offs"), MU, LIV,
                          {"kind": "first_leg"}) == {**dict(zip(("tie_es", "tie_en"), un.TIE_SAID["first_leg"], strict=True)),
                                                     "tie_never": un.TIE_NEVER["first_leg"]}, "a round with no name here, a tie that is known"
    assert un.spelled_out(F("P:fixture", "summary", "match_intro", competition="Liga", round=None, match_day=9), MU, LIV) == {}
    told_leg = cup("Semi-finals", "first_leg").body()["facts"][0]["params"]
    assert (told_leg["tie_es"], told_leg["tie_en"]) == un.TIE_SAID["first_leg"] == (
        "partido de ida; la vuelta está por jugarse", "first leg; the return leg is still to be played")
    assert told_leg["tie_never"] == un.TIE_NEVER["first_leg"], "the LABs: a first leg not told so is called «a partido único»"
    final = F("P:fixture", "summary", "match_intro", competition="Copa", round="Final")
    assert un.spelled_out(final, MU, LIV, {"kind": "single_match"})["tie_never"] == un.FINAL_NEVER
    assert un.spelled_out(final, MU, LIV, {"kind": "first_leg"})["tie_never"] == f"{un.TIE_NEVER['first_leg']}; {un.FINAL_NEVER}"
    assert "nobody goes through" not in " ".join(un.GLOSSARY.values()), \
        "stated as a fact, the fifth LAB told it to the reader («En una final no pasa nadie»): it is listed with the match's data"
    assert set(un.TIE_NEVER) == set(un.TIE_KINDS) - {"single_match"} and all(v.startswith("a single match") for v in un.TIE_NEVER.values())
    assert not {"tie_es", "tie_en", "tie_never"} & set(cup("Semi-finals", "first_leg").body(spelled=False)["facts"][0]["params"]), \
        "never part of the story nor of the hash"
    # each match is handed only its own words, and the glossary says that «knockout» does not mean one match (the LABs: «una
    # eliminatoria a partido único» is how the model writes the story's ``match_kind``, whatever the tie)
    assert "partido único" not in un.GLOSSARY["match_intro"] and "single-match" not in un.GLOSSARY["match_intro"]
    assert "does not say that one match settles it" in un.GLOSSARY["match_kind"]
    assert all(un.ONE_MATCH_SURE[lang].search(un.fold(words)) is None
               for tie_kind, said_as in un.TIE_SAID.items() if tie_kind != "single_match"
               for lang, words in zip(("es", "en"), said_as, strict=True))
    for tie_kind, said_as in un.TIE_SAID.items():  # … and its own words pass the checks of its own kind, in both languages
        for lang, words in zip(("es", "en"), said_as, strict=True):
            lead = f"Los dos se enfrentan en la Copa: {words}." if lang == "es" else f"The two meet in the Copa: {words}."
            assert said(lead, lang, cup("Quarter-finals", tie_kind)) == "", (tie_kind, lead)
    assert cup("Final", "first_leg").hash == cup("Final", "single_match").hash == cup("Final").hash
    assert un.round_named("Semi-final") == ("semi", "la semifinal", "the semi-final"), "the FIFA Intercontinental Cup files one, in the singular"
    assert un.round_named("Quarter-final") == un.round_named("Quarter-finals")
    assert [un.round_named(x) for x in ("Play-in Final", "Super Final", "3rd Place Final", "1/128-finals")] == [None] * 4
    assert [un.round_named(x) for x in ("Final", "Clausura - Semi-finals", "Round of 32", "2nd Preliminary Round", "Play Offs", None)] == [
        ("final", "la final", "the final"), ("semi", "las semifinales", "the semi-finals"),
        ("r32", "los dieciseisavos de final", "the round of 32"), ("p2", "la segunda ronda preliminar", "the second preliminary round"),
        None, None]

    # one match, when it is the first leg of two - or when nobody knows
    for kind in ("first_leg", "second_leg", None):
        for lang, text in (("es", "Es una eliminatoria a partido único, con el pase en juego para ambos equipos."),
                           ("es", "El partido es un único encuentro eliminatorio en el que ambos equipos juegan para avanzar."),
                           ("es", "Es un partido a una sola cuenta, sin repechaje ni segunda vuelta que lo condicione."),
                           ("es", "El cruce enfrenta a los dos equipos en un partido de una sola jornada decisiva."),
                           ("es", "El cruce es un partido a un solo juego en el que cada equipo juega por el pase."),
                           ("en", "It is a single-match tie in which each side plays to go through."),
                           ("en", "The match is a single knockout meeting in which both sides play to go through."),
                           ("en", "It is a single knockout match, with no second leg or playoff attached to it."),
                           ("en", "Both teams play to advance in the tie, and the match decides it in one game.")):
            assert "settled in one match" in said(text, lang, cup("Semi-finals", kind)), (kind, text)
            assert said(text, lang, cup("Semi-finals", "single_match")) == "", text
    assert "it is the first leg of two" in said("Es una final a partido único.", "es", cup("Final", "first_leg"))
    assert "no fact tells how the round is settled" in said("Es una final a partido único.", "es", cup("Final"))
    assert said("Es una final a partido único.", "es", cup("Final", "single_match")) == ""

    # «el ganador avanza» is true of a single match and of a return leg, false of a first leg
    for lang, text in (("es", "Los dos se enfrentan en los cuartos de final, un partido de eliminación directa en el que el ganador avanza."),
                       ("es", "Los dos se enfrentan en los cuartos de final, un partido de eliminatoria en el que el perdedor queda eliminado."),
                       ("es", "Un cruce de eliminatoria en el que se define quién avanza."),
                       ("en", "They meet in the quarter-finals, a knockout match in which the winner moves on."),
                       ("en", "They meet in a quarter-final, a knockout tie in which the loser is eliminated.")):
        assert "settles who goes through" in said(text, lang, cup("Quarter-finals", "first_leg")), text
        for kind in ("single_match", "second_leg", None):
            assert said(text, lang, cup("Quarter-finals", kind)) == "", (kind, text)
    assert "settled today" in said("El pase a la final se define en este encuentro.", "es", cup("Semi-finals", "first_leg"))
    assert said("El pase a la final se define en este encuentro.", "es", cup("Semi-finals", "single_match")) == ""

    assert "settled today" in said("Es una final, así que el partido decide la ronda en sí misma.", "es", cup("Final", "first_leg"))
    assert "settled in one match" in said("Es un partido de una sola vuelta entre los dos equipos.", "es", cup("Final", "first_leg"))

    # … and the same words turned around, or said of the return leg, are true of a first leg (the first LAB refused 12 of them)
    for lang, text in (
            ("en", "The two play the first leg of the Copa final; the return leg has not been played yet, so nothing is settled today."),
            ("en", "It is a knockout tie, and nothing is decided today: the winner of the tie will be known after the return leg."),
            ("es", "Nada queda definido en este encuentro: el ganador de la llave avanzará y el perdedor quedará eliminado tras la vuelta."),
            ("es", "Nada está decidido hoy: el ganador de la llave avanza y el perdedor queda eliminado solo tras el partido de vuelta."),
            ("es", "Es una final a dos partidos, y el ganador de la serie avanza en la definición del torneo."),
            ("es", "Los dos se enfrentan en la ida de la final de la Copa, una eliminatoria que se decidirá en la vuelta.")):
        assert said(text, lang, cup("Final", "first_leg")) == "", text
    for lang, text in (("es", "Es la ida de las semifinales de la Copa, así que este partido no decide quién pasa."),  # the sixth LAB
                       ("en", "It is the first leg of the Copa semi-finals, so this match does not decide who goes through.")):
        assert said(text, lang, cup("Semi-finals", "first_leg")) == "", text
        told_so = said(text.replace("no decide", "decide").replace("does not decide", "decides"), lang, cup("Semi-finals", "first_leg"))
        assert "settled today" in told_so or "settles who goes through" in told_so, text
    for lang, text in (("es", "Es una eliminatoria de copa a partido único, sin partido de ida ni de vuelta."),
                       ("en", "It is a knockout tie played as one match, with no first or second leg.")):
        assert said(text, lang, cup("Final", "single_match")) == "", text
        assert "settled in one match" in said(text, lang, cup("Final", "first_leg")), text
    # how a tie of two legs is settled is no quantity: its two may be said in one language and not in the other (the first and third LABs)
    leg, single = cup("Quarter-finals", "first_leg"), cup("Quarter-finals", "single_match")
    for es_two, en_two in (
            ("Partido de ida de los cuartos de final de la Copa, una eliminatoria de ida y vuelta que se decidirá en la vuelta.",
             "First leg of the Copa quarter-finals, a two-legged knockout tie that will be decided in the second leg."),
            ("Los dos se enfrentan en el partido de ida de la final de la Copa.",
             "The final of the Copa, played as the first leg of two, so the return leg is still to be played."),
            ("Se juega en dos partidos y la vuelta está pendiente.", "A tie played over two matches with the return still to be played."),
            ("Una eliminatoria a dos partidos.", "A two-legged tie."),
            ("Una eliminatoria a doble partido.", "A tie over two legs.")):
        assert un._same_numbers(es_two, en_two, leg), (es_two, en_two)
    assert not un._same_numbers("Una eliminatoria de ida y vuelta.", "A two-legged tie.", single), "only in a tie of two legs"
    assert not un._same_numbers("Ganó tres partidos seguidos antes de la ida.", "It won two matches in a row before the first leg.", leg)
    assert not un._same_numbers("Ganó la ida de la eliminatoria a doble partido.", "It won the first leg of the two-legged tie by two goals.", leg), \
        "one two for each time the words say it, no more"
    assert not un._same_numbers("Marcó goles en la ida.", "It scored two goals in the first leg.", leg), "a two of something else is a quantity"
    assert un._numbers_key("Ganó tres goles en dos partidos.", "es") == un._numbers_key("It scored three goals in two matches.", "en"), \
        "«in two matches» is a quantity like any other when both languages say it"

    # a leg, when one match settles it or nobody knows; never a doubt in a tie of two
    first = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=1, away_goals=2)
    for kind in ("single_match", None):
        assert "a leg of a two-legged tie" in said("Los dos se enfrentan en la final de la Copa, partido de ida.", "es", cup("Final", kind))
        assert "a leg of a two-legged tie" in said("They meet in the Copa final, first leg.", "en", cup("Final", kind))
    assert said("Los dos se enfrentan en la final de la Copa, partido de ida.", "es", cup("Final", "first_leg")) == ""
    assert said("Los dos se enfrentan en la vuelta de la final de la Copa.", "es", cup("Final", "second_leg", first)) == ""
    assert said("Los dos se enfrentan en la vuelta de la final de la Copa.", "es", cup("Final", None, first)) == "", "the first leg is a fact"

    # the words that count matches are not a claim about the round
    league = inp(news=())
    for lang, text, ref in (("es", "Con un solo partido registrado, el cruce describe poco más que ese resultado.", "P:h2h"),
                            ("es", "El Liverpool ha ganado el único partido disputado entre ambos.", "P:h2h"),
                            ("en", "With a single meeting on record, the head-to-head shows little.", "P:h2h"),
                            ("en", "That single meeting gives no trend.", "P:h2h")):
        assert said(text, lang, league, "h2h", ref) == "", text
    for section in ("h2h", "away"):  # read in seven days of chronicles: the head-to-head of a group match, never a round
        assert un._legs_problem("it is a single-match head-to-head, with a win for the home side in the only precedent", "en", [], league,
                                section) is None

    # the round by its name: its own, or the next one
    for lang, text in (("es", "Semifinal de la Copa, eliminatoria en la que los dos se enfrentan."),
                       ("es", "Ambos equipos se juegan el pase a la final de la competición."),
                       ("en", "The two meet in the Copa semi-finals, a knockout tie."),
                       ("en", "Both sides are playing for a place in the final of the competition.")):
        assert "names a round" in said(text, lang, cup("4th Round", "single_match")), text
    assert said("Los dos se enfrentan en la cuarta ronda de la Copa; el ganador jugará la quinta ronda.", "es", cup("4th Round", "single_match")) == ""
    assert "names a round" in said("Los dos se enfrentan en la Copa, dieciseisavos de final.", "es", cup("Round of 128", "single_match"))
    assert "names a round" in said("El local recibe al visitante en la ronda de 16 avos de final de la Copa.", "es", cup("Round of 16"))
    assert "names a round" in said("They meet in the first round of the Copa.", "en", cup("Round of 128"))
    assert said("Los dos se enfrentan en los octavos de final de la Copa y buscan los cuartos de final.", "es", cup("Round of 16")) == ""
    assert said("Los dos se enfrentan en semifinales con el pase a la final en juego.", "es", cup("Semi-finals")) == ""
    assert said("They meet in the round of 32 of the Copa.", "en", cup("Round of 32")) == ""
    assert "names a round" in said("Los dos se enfrentan en la final de la Copa tras eliminar a sus rivales en semifinales.", "es", cup("Final"))
    assert un._round_problem(un.fold("Llega invicto en sus últimos cuatro partidos, tercero en la tabla."), "es", cup("Round of 32")) is None
    assert un._round_problem("it is unbeaten in its last four matches, the last eight at home", "en", cup("Round of 32")) is None, \
        "«the last four» are matches, never the semi-finals"
    assert said("Semifinal de la Copa.", "es", cup("Apertura - Play Offs")) == "" == said("Semifinal de la liga.", "es", league), \
        "a round with no name here, or a match day, is not judged"
    # nobody goes through from a final (the second LAB: «Es una final a partido único: el ganador avanza y el perdedor queda eliminado»)
    for lang, text in (("es", "Es una final a partido único: el ganador avanza y el perdedor queda eliminado."),
                       ("en", "It is a single-match final: the winner advances and the loser is eliminated."),
                       ("es", "Los dos buscan en la final el pase a la siguiente ronda.")):
        assert "a round after the final" in said(text, lang, cup("Final", "single_match")), text
        assert "a round after the final" not in said(text.replace("final", "semifinal").replace("semifinal:", "semifinal,"), lang,
                                                     cup("Semi-finals", "single_match")), text
    assert said("Los dos se enfrentan en la final de la Copa, a partido único.", "es", cup("Final", "single_match")) == ""
    assert "a round after the final" in said("Whoever wins the final goes through.", "en", cup("Final", "single_match"))
    for text in ("Nobody goes through today: the tie is decided only after the second leg, and the winner of the final wins it.",
                 "Nobody goes through or is eliminated today, and the title is decided only with the return leg."):
        assert said(text, "en", cup("Final", "first_leg")) == "", text  # the fourth LAB refused both: they tell no round after the final
    assert said("Liverpool goes through a poor spell before the final of the Copa.", "en", cup("Final", "single_match")) == "", \
        "what is gone through is a spell of form, not a round"

    # a label with more matches than its round can hold is not the round's name: the Turkish cup's 27 «Semi-finals»
    filed = cup("Semi-finals", "single_match", size=27)
    assert un.round_named("Semi-finals", 27) is None and un.round_named("Final", 4) is None, "Brazil's Serie B files two ties as «Final»"
    assert un.round_named("Semi-finals", 4) == un.round_named("Semi-finals") and un.round_named("4th Round", 27) is not None
    assert un.round_named("Semi-finals", 0) is None, "no match of the season is filed under the label any more: the provider renamed it"
    told_filed = un.spelled_out(filed.facts[0], MU, LIV, filed.tie)
    assert told_filed["round_es"] == told_filed["round_en"] == un.ROUND_NOT_KNOWN.format(n=27)
    assert (told_filed["tie_es"], told_filed["tie_en"]) == un.TIE_SAID["single_match"]
    for lang, text in (("es", "Semifinal de la Copa, eliminatoria a partido único entre los dos equipos."),
                       ("es", "El ganador avanza a la final y el perdedor queda eliminado."),
                       ("en", "Semi-final of the Copa, a single-match knockout tie between the two.")):
        assert "that is not the round's name" in said(text, lang, filed), text
        assert said(text, lang, cup("Semi-finals", "single_match", size=2)) == "", text
    assert said("Los dos se enfrentan en la Copa, en una eliminatoria a partido único.", "es", filed) == ""
    quoted = inp(competition="Copa", facts=(F("P:fixture", "summary", "match_intro", competition="Copa", round="4th Round"),),
                 news=(news(101, "CONFIRMED", "El club prioriza la semifinal de la Libertadores."),), tie={"kind": "single_match"})
    assert "names a round" not in (un.check_sentence(un.SentenceOut(text="Según Marca, el club prioriza la semifinal de la Libertadores.",
                                                                    refs=["E:101"]), lang="es", section="home", inp=quoted) or ""), \
        "what a news item says of a round is its source's to say"


def test_the_order_of_the_last_results_ia337() -> None:
    """IA-337: a side's last results told in an order they did not have. Order 1 is the latest. Newcastle - Sunderland of 6-dic-2026 told
    a reader «su último resultado fue una victoria 1-0 en casa ante el Chelsea», Sunderland's fifth result back."""
    def result(order: int, opponent: str, outcome: str, gf: int, ga: int, venue: str = "home") -> story.Fact:
        return F(f"P:results.away.{order}", "away", "result", side="away", team=LIV, opponent=opponent, venue=venue, goals_for=gf,
                 goals_against=ga, outcome=outcome, competition="Premier League", order=order)

    facts = (result(1, "Everton", "L", 1, 2, "away"), result(2, "Tottenham", "L", 0, 2), result(3, "Jagiellonia", "D", 1, 1),
             result(4, "Aston Villa", "D", 0, 0, "away"), result(5, "Chelsea", "W", 1, 0))

    def why(text: str, lang: str = "es", orders: tuple[int, ...] = (1, 2, 3, 4, 5)) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=[f"P:results.away.{o}" for o in orders]), lang=lang, section="away",
                                 inp=inp(facts=facts, news=()))

    assert "not the latest" in (why("Su último resultado fue una victoria 1-0 en casa ante el Chelsea.", orders=(5,)) or "")
    assert "not the latest" in (why("Their latest match was a 1-0 home win over Chelsea.", "en", (5,)) or "")
    assert why("Empató 1-1 en casa con el Jagiellonia, y después perdió 0-2 en casa con el Tottenham.", orders=(3, 2)) is None, \
        "the defeat did come after the draw"
    assert "later than another" in (why("Perdió 0-2 en casa con el Tottenham, y después empató 1-1 en casa con el Jagiellonia.",
                                        orders=(2, 3)) or ""), "the draw came before the defeat"
    assert "later than another" in (why("Su último resultado fue una derrota 1-2 como visitante ante el Everton, antes de perder 0-2 en "
                                        "casa con el Tottenham.", orders=(1, 2)) or ""), "«antes de perder» puts the second one later"
    assert "later than another" in (why("Their latest result was a 1-2 defeat away to Everton, before a 0-2 home defeat to Tottenham.",
                                        "en", (1, 2)) or "")
    assert "earlier than another" in (why("Sus resultados, del último al primero: ganó 1-0 en casa al Chelsea; antes empató 0-0 como "
                                          "visitante con el Aston Villa; antes empató 1-1 en casa con el Jagiellonia.",
                                          orders=(5, 4, 3)) or ""), "told from the oldest"
    assert "earlier than another" in (why("Ganó 1-0 en casa al Chelsea, tras empatar 0-0 como visitante con el Aston Villa.",
                                          orders=(5, 4)) or "")
    # the order they had
    assert why("Su último resultado fue una derrota 1-2 como visitante ante el Everton; antes perdió 0-2 en casa con el Tottenham, empató "
               "1-1 en casa con el Jagiellonia, empató 0-0 como visitante con el Aston Villa y ganó 1-0 en casa al Chelsea.") is None
    assert why("Their latest result was a 1-2 defeat away to Everton; before that they lost 0-2 at home to Tottenham and drew 1-1 at home "
               "with Jagiellonia.", "en", (1, 2, 3)) is None
    assert why("Perdió 1-2 como visitante ante el Everton en su último partido, y antes perdió 0-2 en casa con el Tottenham.",
               orders=(1, 2)) is None, "«en su último partido» is the result told before it"
    assert why("Perdió 0-2 en casa con el Tottenham en su último partido en casa.", orders=(2,)) is None, \
        "the last match at home, or of a competition, is not the order of its results"
    assert why("Llega tras caer 0-2 en casa con el Tottenham y tras perder 1-2 como visitante ante el Everton.", orders=(2, 1)) is None, \
        "«tras… y tras…» orders nothing: both are before today"
    assert why("Ganó 1-0 en casa al Chelsea y empató 0-0 como visitante con el Aston Villa.", orders=(5, 4)) is None, "no order told"
    twice = (result(1, "Everton", "L", 1, 2, "away"), result(2, "Everton", "W", 2, 0))
    assert un.check_sentence(un.SentenceOut(text="Ganó 2-0 en casa al Everton y después perdió 1-2 como visitante ante el Everton.",
                                            refs=["P:results.away.1", "P:results.away.2"]), lang="es", section="away",
                             inp=inp(facts=twice, news=())) is None, "the same opponent twice: which is which is not known"
    # read by hand, every sentence of seven days the first version refused (10-dic-2026): these were true, and stay told
    assert why("Perdió 1-2 como visitante ante el Everton en su último partido, cayó 0-2 en casa con el Tottenham y empató 1-1 en casa "
               "con el Jagiellonia.", orders=(1, 2, 3)) is None, "«en su último partido» is of the result before it, not the next"
    assert "not the latest" in (why("Empató 1-1 en casa con el Jagiellonia y perdió 0-2 en casa con el Tottenham en su último partido.",
                                    orders=(3, 2)) or ""), "… and when that one is not the latest, it is refused"
    assert why("Antes empató 0-0 como visitante con el Aston Villa, y ganó 1-0 en casa al Chelsea en su quinto resultado más reciente.",
               orders=(4, 5)) is None, "the fifth most recent is not «the latest»"
    assert why("Their fifth most recent result was a 1-0 home win over Chelsea.", "en", (5,)) is None
    assert why("Su último resultado local fue una victoria 1-0 ante el Chelsea.", orders=(5,)) is None, "the last result at home"
    assert why("Fuera de casa, su último resultado allí fue un empate 0-0 con el Aston Villa.", orders=(4,)) is None
    assert why("Llega con una victoria 1-0 en casa ante el Chelsea, su resultado más reciente en esa competición.", orders=(5,)) is None
    assert why("They drew 0-0 away at Aston Villa, and their latest result before the run was a 1-0 home win over Chelsea.", "en",
               (4, 5)) is None, "«before the run» orders nothing, and that «latest» is of before it"
    assert "later than another" in (why("They lost 1-2 away to Everton, before losing 0-2 at home to Tottenham.", "en", (1, 2)) or ""), \
        "in English «A, before losing to B» puts B after A"
    assert "not the latest" in (why("They arrive after a 1-0 home win over Chelsea in their latest match, and before that they drew 0-0 "
                                    "away at Aston Villa.", "en", (5, 4)) or ""), "«…; before that» is another clause, not «latest before»"


def test_the_record_at_the_venue_of_today_ia338() -> None:
    """IA-338: ``venue_record`` is the home side's record at home and the away side's record away - never the other."""
    facts = (F("P:dossier.teams.home", "home", "venue_record", side="home", team=MU, n=5, wins=3, draws=1, losses=1),
             F("P:dossier.teams.away", "away", "venue_record", side="away", team=LIV, n=5, wins=1, draws=1, losses=3),
             F("P:dossier.players.away", "away", "top_scorer", side="away", team=LIV, player="Mohamed Salah", goals=3, minutes=895, matches=10),
             F("P:results.away.1", "away", "result", side="away", team=LIV, opponent="Everton", venue="home", goals_for=2, goals_against=1,
               outcome="W", competition="Premier League", order=1))

    def why(text: str, lang: str = "es", refs: tuple[str, ...] = ("P:dossier.teams.away",), section: str = "away") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section=section, inp=inp(facts=facts, news=()))

    assert "home record of the away side" in (why("Mohamed Salah lleva 3 goles en 10 partidos recientes, y en su casa el equipo tiene 1 "
                                                  "victoria, 1 empate y 3 derrotas en 5 partidos.",
                                                  refs=("P:dossier.players.away", "P:dossier.teams.away")) or "")
    assert "home record of the away side" in (why("At home they have 1 win, 1 draw and 3 defeats in 5 matches.", "en") or "")
    assert "away record of the home side" in (why("Como visitante suma 3 victorias, 1 empate y 1 derrota en 5 partidos.",
                                                  refs=("P:dossier.teams.home",), section="home") or "")
    assert why("Como visitante tiene 1 victoria, 1 empate y 3 derrotas en 5 partidos.") is None
    assert why("Fuera de casa ha ganado 1, empatado 1 y perdido 3 de sus últimos 5 partidos.") is None
    assert why("En casa suma 3 victorias, 1 empate y 1 derrota en 5 partidos.", refs=("P:dossier.teams.home",), section="home") is None
    assert why("Ganó 2-1 en casa al Everton; como visitante tiene 1 victoria en 5 partidos.",
               refs=("P:results.away.1", "P:dossier.teams.away")) is None, "a result's own venue is told beside the record"


def tie(home_goals: int, away_goals: int) -> un.NarrativeInput:
    lead = home_goals - away_goals
    return inp(news=(), caps={"summary": 2}, facts=(
        F("P:fixture", "summary", "match_intro", competition="Liga MX", round="Semi-finals"),
        F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=home_goals, away_goals=away_goals),
        F("P:phase.tie.outlook", "summary", "tie_outlook", ahead_from=1 - lead, level_at=-lead, home=MU, away=LIV)))


def test_what_each_result_is_worth_in_a_tie_is_written_by_the_code_ia339() -> None:
    """IA-339: in 21 days, 12 of the 25 readers' chronicles of a second leg said something false about the tie («un empate de 1-1 deja la
    serie igualada» after losing the first leg 1-2). The arithmetic is the code's: its sentence closes the lead, the model is not sent
    the outlook, and a model's sentence that says what a result is worth is refused."""
    def told(home_goals: int, away_goals: int, lang: str = "es") -> str:
        said = un.tie_told(tie(home_goals, away_goals))
        assert said is not None and said[lang]["refs"] == ["P:phase.tie.outlook"] and said[lang]["by"] == "code"
        return str(said[lang]["text"])

    assert told(1, 2) == ("En el global, Manchester United queda por delante si gana por dos goles o más; si gana por un gol, la "
                          "eliminatoria queda igualada, y con cualquier otro resultado queda por delante Liverpool.")
    assert told(1, 2, "en") == ("On aggregate, a win by two goals or more puts Manchester United ahead, a win by one goal levels the tie "
                                "and any other result leaves Liverpool ahead.")
    assert told(0, 0) == "El global llega igualado: quien gane este partido queda por delante y un empate deja la eliminatoria igualada."
    assert told(3, 2) == ("En el global, Manchester United queda por delante si gana o empata; si pierde por un gol, la eliminatoria "
                          "queda igualada, y Liverpool necesita ganar por dos goles o más para quedar por delante.")
    assert told(2, 0, "en") == ("A win, a draw or a one-goal defeat keeps Manchester United ahead on aggregate; a defeat by two goals "
                                "levels the tie, and only a win by three goals or more puts Liverpool ahead.")
    assert told(5, 2) == ("En el global, Manchester United queda por delante si gana, empata o pierde por dos goles o menos; si pierde "
                          "por tres goles, la eliminatoria queda igualada, y Liverpool necesita ganar por cuatro goles o más para quedar "
                          "por delante.")
    assert un.tie_told(inp()) is None, "no second leg, no sentence"

    def why(text: str, lang: str = "es", first: tuple[int, int] = (1, 2), refs: tuple[str, ...] = ("P:dossier.context.second_leg",)
            ) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=tie(*first))

    worth = "which PrediGol writes itself"
    assert worth in (why("Manchester United necesita ganar por dos goles o más para avanzar; un empate de 1-1 deja la serie igualada.") or "")
    assert worth in (why("Manchester United need to win by two goals or more to go through, while a one-goal win levels the tie.", "en") or "")
    assert worth in (why("El Liverpool ganó la ida 2-1 y le basta el empate para avanzar.") or "")
    assert worth in (why("Liverpool puede perder por un gol y forzar la prórroga.") or "")
    assert worth in (why("Liverpool pasa en caso de empate, si gana o si pierde por un gol.") or "")
    # the first leg: its score, who won it, where it was played
    assert why("Manchester United recibe al Liverpool en la vuelta de las semifinales, tras el 1-2 de la ida a favor del Liverpool.",
               refs=("P:fixture", "P:dossier.context.second_leg")) is None
    assert why("Manchester United host Liverpool in the second leg of the semi-final, with Liverpool leading 2-1 from the first leg.",
               "en", refs=("P:fixture", "P:dossier.context.second_leg")) is None
    assert why("Manchester United recibe al Liverpool tras perder 1-2 como visitante en la ida.") is None
    assert "played at Liverpool's ground" in (why("El Liverpool llega por delante tras ganar 2-1 como visitante en la ida.") or "")
    assert "played at Liverpool's ground" in (why("Liverpool arrive ahead after a 2-1 away win in the first leg.", "en") or "")
    assert "played at Liverpool's ground" in (why("Manchester United perdió 1-2 la ida en casa.") or "")
    assert "says the opposite" in (why("Semifinal de vuelta, tras la ventaja de 2-1 que logró el Manchester United en la ida.") or "")
    assert "says the opposite" in (why("The visitors trail 2-1 from the first leg.", "en") or "")
    assert "a draw" in (why("Manchester United recibe al Liverpool, con la eliminatoria igualada tras la ida.") or "")
    assert "a draw" in (why("Manchester United host Liverpool with the tie level after the first leg.", "en") or "")
    assert why("Manchester United y Liverpool llegan a la vuelta tras empatar 0-0 en la ida.", first=(0, 0)) is None
    # IA-343: the winner named after the verb («la ganó X»), as the basic chronicle writes it
    assert why("La ida, en el campo de Liverpool, la ganó el Liverpool 2-1.") is None
    assert "says the opposite" in (why("La ida, en el campo de Liverpool, la ganó el Manchester United 2-1.") or "")
    assert "says the opposite" in (why("La ida la perdió el Liverpool 1-2.") or "")
    # IA-342: the first leg's score told bare at its ground, with the host's goals second (Liverpool won it 2-1 at home)
    assert "host's goals second" in (why("La ida terminó 1-2 en Liverpool.") or "")
    assert "host's goals second" in (why("The first leg ended 1-2 at Liverpool's ground.", "en") or "")
    assert why("La ida terminó 2-1 en Liverpool.") is None
    assert why("La ida terminó 1-2 en Liverpool a favor del Liverpool.") is None, "who won is said"
    assert "a winner of the first leg" in (why("El Liverpool ganó la ida.", first=(1, 1)) or "")

    out = good()
    for lang, text in (("es", "Manchester United recibe al Liverpool en la vuelta de las semifinales de la Liga MX."),
                       ("en", "Manchester United host Liverpool in the second leg of the Liga MX semi-finals.")):
        out[lang] = {"summary": [S(text, "P:fixture")], "home": [], "away": [], "h2h": [], "risks": []}
    out["news"] = []
    verdict = un.validate(un.NarrativeOut.model_validate(out), tie(1, 2))
    assert verdict.ok and verdict.content is not None
    lead = verdict.content["es"][0]["sentences"]
    assert [x.get("by") for x in lead] == [None, "code"] and lead[1]["text"] == told(1, 2), "the code's sentence closes the lead"
    assert verdict.content["en"][0]["sentences"][1]["text"] == told(1, 2, "en")
    sent = tie(1, 2).body()
    assert "tie_outlook" not in {f["code"] for f in sent["facts"]}, "the model is not sent the outlook"
    first = next(f for f in sent["facts"] if f["code"] == "first_leg")
    assert first["params"]["played_at"] == "the ground of Liverpool" and first["params"]["won_by"] == "Liverpool"


def test_a_stored_chronicle_is_judged_again_as_the_answer_it_was_ia340() -> None:
    """IA-340: what today's checks make of a chronicle already stored - nothing when it stands; the same chronicle without what no longer
    stands; taken back when too much of it falls. The code's own sentence is never judged as a model's, and is written again."""
    story_ = replace(tie(1, 2), caps={"summary": 4})
    told = {"es": ["Manchester United recibe al Liverpool en la vuelta de las semifinales de la Liga MX.",
                   "Manchester United llega tras perder 1-2 como visitante en la ida.",
                   "El Liverpool ganó la ida 2-1."],
            "en": ["Manchester United host Liverpool in the second leg of the Liga MX semi-finals.",
                   "Manchester United arrive after losing 1-2 away in the first leg.",
                   "Liverpool won the first leg 2-1."]}
    refs = (["P:fixture"], ["P:dossier.context.second_leg"], ["P:dossier.context.second_leg"])
    out: dict[str, Any] = {lang: {"summary": [S(text, *r) for text, r in zip(told[lang], refs, strict=True)], "home": [], "away": [],
                                  "h2h": [], "risks": []} for lang in ("es", "en")} | {"news": []}
    first = un.validate(un.NarrativeOut.model_validate(out), story_)
    assert first.ok and first.content is not None, first.problems
    stored = first.content
    assert [x.get("by") for x in stored["es"][0]["sentences"]] == [None, None, None, "code"]
    assert un.rechecked(stored, story_) == ("stands", None), "its own sentence of the tie is not judged: a model's would be refused"

    before = copy.deepcopy(stored)  # as it was written before IA-339: no sentence of the code, and the model's own arithmetic
    for lang, text in (("es", "Un empate de 1-1 deja la serie igualada."), ("en", "A 1-1 draw leaves the tie level.")):
        before[lang][0]["sentences"][3] = {"text": text, "refs": ["P:dossier.context.second_leg"]}
    state, again = un.rechecked(before, story_)
    assert state == "rechecked" and again is not None and again.content == stored, "the same chronicle, the code's sentence in its place"
    assert [p.why for p in again.dropped if "taken out (IA-264)" in p.why and "PrediGol writes itself" in p.why], again.dropped
    assert un.rechecked(again.content or {}, story_) == ("stands", None)

    gone = copy.deepcopy(before)  # two of its four sentences no longer stand: more than one in three
    for lang, text in (("es", "Liverpool puede perder por un gol y forzar la prórroga."),
                       ("en", "Liverpool can lose by one goal and force extra time.")):
        gone[lang][0]["sentences"][2] = {"text": text, "refs": ["P:dossier.context.second_leg"]}
    state, why = un.rechecked(gone, story_)
    assert state == "withdrawn" and why is not None and not why.ok and len(why.problems) == 4, "taken back, with what was refused"
    assert un.rechecked({"es": [{"key": "summary", "sentences": [{"refs": []}]}], "en": []}, story_) == ("unreadable", None)

    # a paragraph left with no sentence: the head-to-head or the risks go and the rest is kept; a side's paragraph cannot go
    whole = verdict(good()).content
    assert whole is not None and un.rechecked(whole, inp()) == ("stands", None)
    no_h2h = copy.deepcopy(whole)
    for lang, text in (("es", "El último cruce, hace 8 meses, lo ganó el Liverpool por 1-2 en casa."),
                       ("en", "The last meeting, 8 months ago, was won by Liverpool 1-2 at home.")):
        next(x for x in no_h2h[lang] if x["key"] == "h2h")["sentences"] = [{"text": text, "refs": ["P:h2h.meeting.1"]}]
    state, again = un.rechecked(no_h2h, inp())
    assert state == "rechecked" and again is not None and again.content is not None, (state, again)
    assert [x["key"] for x in again.content["es"]] == ["summary", "home", "away", "risks"] == [x["key"] for x in again.content["en"]]
    assert [x for x in again.content["es"] if x["key"] != "h2h"] == [x for x in whole["es"] if x["key"] != "h2h"], "the rest as it was"
    assert any("taken out with its paragraph (IA-340)" in p.why and "at home for Liverpool" in p.why for p in again.dropped)
    assert un.rechecked(again.content, inp()) == ("stands", None), "and judged again it stands, without its head-to-head"
    no_away = copy.deepcopy(whole)
    for lang, text in (("es", "El Liverpool es seguro ganador tras golear 3-0 al Everton."), ("en", "Liverpool are sure winners after a 3-0 at Everton.")):
        next(x for x in no_away[lang] if x["key"] == "away")["sentences"] = [{"text": text, "refs": ["P:results.away.1"]}]
    assert un.rechecked(no_away, inp())[0] == "withdrawn", "a chronicle is not shown without a side: taken back, to be written again"
    # the lead of a second leg whose only sentence was the model's arithmetic keeps the code's own
    second = inp(facts=(*FACTS, *tie(1, 2).facts[1:]))
    lead_gone = copy.deepcopy(whole)
    for lang, text in (("es", "Liverpool puede perder por un gol y forzar la prórroga."), ("en", "Liverpool can lose by one goal and force extra time.")):
        lead_gone[lang][0]["sentences"] = [{"text": text, "refs": ["P:dossier.context.second_leg"]}]
    state, again = un.rechecked(lead_gone, second)
    assert state == "rechecked" and again is not None and again.content is not None, (state, again)
    assert [x["key"] for x in again.content["es"]] == ["summary", "home", "away", "h2h", "risks"]
    assert [(x.get("by"), x["text"][:12]) for x in again.content["es"][0]["sentences"]] == [
        ("code", "Manchester U"), ("code", "En el global")], "IA-351: the table, then the worth of the second leg"
    assert un.rechecked(again.content, second) == ("stands", None)
    state, again = un.rechecked(lead_gone, inp())  # IA-351: with no tie, the lead keeps the code's sentence of the table
    assert state == "rechecked" and again is not None and again.content is not None
    assert [(x.get("by"), x["text"]) for x in again.content["es"][0]["sentences"]] == [
        ("code", "Manchester United es 4.º, en plazas internacionales.")]
    no_table = inp(facts=tuple(f for f in FACTS if f.code not in un.TABLE_CODES))
    assert un.rechecked(lead_gone, no_table)[0] == "withdrawn", "with no tie and no table there is no sentence of the code: no lead, no chronicle"

    tidy = copy.deepcopy(stored)  # made right as an answer is before it is judged (IA-306): «también no» reads «tampoco»
    tidy["es"][0]["sentences"][0]["text"] = "Manchester United recibe al Liverpool en la vuelta de las semifinales, que también no es un torneo menor."
    state, again = un.rechecked(tidy, story_)
    assert state == "rechecked" and again is not None and again.content is not None, (state, again)
    assert again.content["es"][0]["sentences"][0]["text"].endswith("que tampoco es un torneo menor.") and not again.dropped


def test_a_fact_of_a_past_match_is_spelled_out_for_the_model_and_the_input_is_the_same_ia336() -> None:
    """IA-336 to IA-338: what the model is sent says in words what the codes mean - and the identity of the input does not move, so no
    match is written again for it."""
    by_ref = {f["ref"]: f["params"] for f in inp().body()["facts"]}
    assert by_ref["P:results.home.1"]["when"] == "the latest match"
    assert by_ref["P:results.home.2"]["when"] == "one match before the latest"
    assert by_ref["P:h2h.meeting.1"]["played_at"] == "the ground of Manchester United" and by_ref["P:h2h.meeting.1"]["won_by"] == LIV
    plain = {f["ref"]: f["params"] for f in inp().body(spelled=False)["facts"]}
    assert "when" not in plain["P:results.home.1"] and "played_at" not in plain["P:h2h.meeting.1"]
    assert plain["P:results.home.1"] == dict(next(f for f in FACTS if f.ref == "P:results.home.1").params)
    record = F("P:dossier.teams.away", "away", "venue_record", side="away", team=LIV, n=5, wins=1, draws=1, losses=3)
    assert un.spelled_out(record, MU, LIV) == {"where": "away"}
    meeting = F("P:h2h.meeting.2", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=1, goals_away=1, winner="draw", home_was="away")
    assert un.spelled_out(meeting, MU, LIV) == {"played_at": "the ground of Liverpool", "won_by": "nobody (a draw)",
                                                "score_that_day": "Liverpool 1-1 Manchester United"}
    assert un.spelled_out(F("P:form.home", "home", "form", side="home"), MU, LIV) == {}
    # the hash is the story's own facts: «b» * 64 and FACTS give what they gave before the facts were spelled out
    import hashlib
    body = {k: v for k, v in inp().body(spelled=False).items() if k != "translate"}
    assert inp().hash == hashlib.sha256(json.dumps({"v": un.VERSION, "story": "b" * 64, "body": body}, sort_keys=True,
                                                   ensure_ascii=False, default=str).encode()).hexdigest()
    for word in ("played_at", "won_by", "order 1 is the LATEST"):
        assert word in un.SYSTEM


def test_a_knockout_round_named_with_its_number_is_no_quantity_ia332() -> None:
    """IA-332: «the Round of 16» is «los octavos de final», with no number in the Spanish. 90 English sentences of 14 days were refused as
    «other numbers» for it. A different quantity next to it is still refused."""
    key = un._numbers_key
    assert key("Columbus Crew recibe a Inter Miami en la vuelta de los octavos de final de la MLS, tras ganar la ida 3-0.", "es") == key(
        "Columbus Crew host Inter Miami in the second leg of the Round of 16 of Major League Soccer, after Columbus won the first leg 3-0.",
        "en")
    assert key("Chambly recibe a Avranches en los treintaidosavos de final de la Copa de Francia.", "es") == key(
        "Chambly Thelle FC hosts Avranches in the Round of 128 of the Coupe de France.", "en")
    assert key("Se enfrentan en los dieciseisavos de final (Round of 128) de la Coupe de France.", "es") == key(
        "They meet in the Coupe de France Round of 128.", "en"), "the competition's own name inside the Spanish too"
    assert key("Juegan la ronda de 16 de la copa.", "es") == key("They play the round of sixteen of the cup.", "en")
    assert key("Ganó la ida de los octavos 3-0.", "es") != key("They won the first leg of the Round of 16 2-0.", "en"), "a score still counts"


def test_the_two_sides_and_a_number_over_twenty_in_words_compare_as_they_mean_ia320() -> None:
    """IA-320 (LAB, 7-dic-2026): pairs the readers' chronicle refused for «other numbers» that say the same thing. «the two sides», «between
    the two», «the two drew» and «los dos equipos» are both sides of the match, never a count; «veintidós» is «twenty-two». Two of something
    is still two, and a different quantity, a missing figure or a different number over twenty is still refused."""
    key = un._numbers_key
    assert key("Ambos equipos se enfrentaron hace más de 2 años en la FA Cup, con un empate 3-3 tras la prórroga.", "es") == key(
        "The two sides met more than 2 years ago in the FA Cup, drawing 3-3 after extra time.", "en")
    assert key("Es el único precedente registrado entre ambos, por lo que el historial no permite extraer una tendencia.", "es") == key(
        "It is the only meeting on record between the two, so the head-to-head offers no clear trend.", "en")
    assert key("Los dos equipos luchan por el ascenso y se encuentran a 13 puntos de la zona de descenso.", "es") == key(
        "Both teams are fighting for promotion and sit 13 points above the relegation zone.", "en")
    assert key("Hace 15 meses el Hertha ganó 3-0 en Hannover, y hace 19 meses ambos empataron 1-1.", "es") == key(
        "15 months ago Hertha won 3-0 at Hannover, and 19 months ago the two drew 1-1.", "en")
    assert key("Es un derbi entre dos clubes de Dubái.", "es") == key("It is a derby between two Dubai-area clubs.", "en")
    assert key("Hace veintidós meses cayó 1-4 en casa ante el Zwolle.", "es") == key("Twenty-two months ago Sittard lost 1-4 at home to Zwolle.", "en")
    assert key("Hace 22 meses cayó 1-4 en casa.", "es") == key("Twenty-two months ago they lost 1-4 at home.", "en")
    assert key("Hace treinta y un días.", "es") == key("Thirty-one days ago.", "en")
    assert key("Empató 1-1 y 0-0 en las dos citas siguientes.", "es") == key("It drew 1-1 and 0-0 in the two meetings that followed.", "en")
    assert key("Es un duelo entre los dos primeros de la tabla.", "es") == key("It is a meeting between the two leaders of the table.", "en")
    assert key("Empató 1-1 y 0-0 en las dos citas siguientes.", "es") != key("It drew 1-1 and 0-0 in the three meetings that followed.", "en")
    assert key("Notts County ganó los dos partidos.", "es") != key("Notts County have won both matches.", "en"), "two matches are still two"
    assert key("Hace veintidós meses cayó 1-4.", "es") != key("Twenty-three months ago they lost 1-4.", "en"), "a different number is refused"
    assert key("El HSV está a seis puntos de las plazas internacionales.", "es") != key(
        "HSV are playing to stay clear of the drop.", "en"), "a figure said in one language only is still refused"
    assert key("Dos equipos por encima.", "es") != key("Three teams above them.", "en"), "three teams are still three"
    meeting = (*[f for f in FACTS if f.ref != "P:h2h.meeting.1"],
               F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=3, goals_away=0, winner="home", months_ago=23,
                 competition="Premier League"))

    def why(text: str, lang: str = "en") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:h2h.meeting.1"]), lang=lang, section="h2h", inp=inp(facts=meeting))

    assert why("Manchester United won 3-0 twenty-three months ago in the Premier League.") is None, "not a «three» of nothing"
    assert why("Manchester United ganó 3-0 hace veintitrés meses en la Premier League.", "es") is None
    assert why("Manchester United won 3-0 twenty-five months ago.") == "numbers not in what it cites: twenty-five"
    assert why("Manchester United ganó 3-0 hace treinta y cinco meses.", "es") == "numbers not in what it cites: treinta y cinco"


def _risk(text: str, lang: str = "es", section: str = "risks", refs: tuple[str, ...] = ("E:103",)) -> str | None:
    return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section=section, inp=inp())


@pytest.mark.parametrize(("lang", "text"), [
    ("es", "La noticia sobre el portero titular no está confirmada."),
    ("es", "Las informaciones sobre el portero titular no han sido verificadas."),
    ("es", "Según un medio de calidad no verificada, el portero titular no habría viajado."),
    ("es", "Ninguna otra fuente lo confirma: el portero titular no habría viajado con el equipo."),
    ("es", "El club no ha confirmado que el portero titular se quedara en casa."),
    ("es", "Se habla del portero titular, sin confirmación oficial."),
    ("en", "An unverified outlet says the first-choice goalkeeper did not travel."),
    ("en", "The first-choice goalkeeper's absence has not been confirmed."),
    ("en", "Reports about the first-choice goalkeeper come with no confirmation."),
    ("en", "No other source confirms that the first-choice goalkeeper stayed at home."),
    ("en", "Whether the first-choice goalkeeper travelled is yet to be confirmed."),
    ("es", "La situación del portero titular no pudo verificarse."),
    ("es", "La presencia del portero titular sigue sin confirmarse."),
    ("es", "El portero titular sería duda, pero el club no lo ha confirmado."),
    ("es", "Las informaciones no confirman el estado del portero titular."),
    ("es", "La ausencia del portero titular es una previsión, no una baja confirmada."),
    ("es", "No se ha publicado una alineación confirmada con el portero titular."),
    ("es", "Las alineaciones con el portero titular son previsiones, no alineaciones oficiales."),
    ("en", "The first-choice goalkeeper's fitness could not be verified."),
    ("en", "The reports do not confirm the first-choice goalkeeper's status."),
    ("en", "The goalkeeper's absence is a forecast, not a confirmed absence."),
    ("en", "No confirmed line-up with the first-choice goalkeeper has been published."),
    ("en", "The line-ups without the first-choice goalkeeper are forecasts, not official line-ups."),
])
def test_a_rumour_called_unconfirmed_in_other_words_is_called_one_ia048(lang: str, text: str) -> None:
    """IA-048: refusals that were wrong - those of 10 Nov 2026 («no está confirmada», «no verificada», «ninguna otra fuente la confirma»,
    «unverified», «no confirmation») and those the replay of every stored refusal found since 7 Nov («no pudo verificarse», «no lo ha confirmado»,
    «no una baja confirmada», «could not be verified», «do not confirm», «not a confirmed absence», «not official line-ups»): the denial attached
    to the confirmation, as «no confirmada» already was."""
    assert _risk(text, lang) is None


@pytest.mark.parametrize(("lang", "text"), [
    ("es", "Las informaciones sobre el portero titular no coinciden."),
    ("es", "Las fuentes difieren sobre el portero titular."),
    ("es", "Un medio da de baja al portero titular, lo que contrasta con las informaciones del club."),
    ("en", "Reports on the first-choice goalkeeper conflict: one says he is out, another that he travelled."),
    ("en", "One outlet says the first-choice goalkeeper is out, which conflicts with reports that he travelled."),
    ("en", "Sources differ on the first-choice goalkeeper."),
    ("en", "The details that do not fully match the official list are about the first-choice goalkeeper."),
    ("en", "Reports on Mohamed Salah conflict: one says he is out, another that he may play."),
    ("es", "Las informaciones sobre el estado de Mohamed Salah no coinciden."),
])
def test_a_contradiction_named_with_its_reports_is_called_one_ia048(lang: str, text: str) -> None:
    """IA-048, from the replay of every stored refusal: «reports conflict», «sources differ», «las informaciones no coinciden» name a contradiction
    as «contradictorias» and «conflicting» already did - always together with the reports they are about, even when the check took out a name
    that stood between them («Reports on Mohamed Salah conflict»)."""
    contradictory = inp(news=(news(101, "CONFIRMED", INJURY, title=TITLE), news(102, "PROBABLE", DOUBT), news(104, "CONTRADICTORY", RUMOUR)))
    assert un.check_sentence(un.SentenceOut(text=text, refs=["E:104"]), lang=lang, section="risks", inp=contradictory) is None
    assert "none of them is CONTRADICTORY" in (_risk(text, lang) or ""), "IA-424: a rumour is never called a contradiction"


def test_news_are_called_contradictory_only_when_one_of_them_is_ia424() -> None:
    """IA-424 (14 days of readers' chronicles to 16-dic-2026): «hay informaciones contradictorias» of items that agree, of different
    players or of a single item - a clash no source reports. Whether items contradict each other is the classifier's to say
    (``CONTRADICTORY``); a cited claim that tells the clash itself («aunque otras fuentes lo dan de baja») is only reported."""
    table = "Según la tabla de bajas, Juan Bernat aparece como baja del Eibar."
    radio = "Beteve indica que el Eibar no contará con Juan Bernat."
    clash = "Según el club, Juan Bernat entrenó con normalidad, aunque otras fuentes lo dan de baja."
    items = inp(news=(news(201, "RUMOR", table), news(202, "RUMOR", radio), news(203, "CONTRADICTORY", table), news(204, "RUMOR", clash),
                      news(205, "PROBABLE", radio)))

    def why(text: str, *refs: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="risks", inp=items)

    said = "but none of them is CONTRADICTORY"
    assert said in (why("Hay informaciones contradictorias sobre la baja de Juan Bernat, rumores sin confirmar.", "E:201", "E:202") or "")
    assert said in (why("There are conflicting reports on Juan Bernat, unconfirmed rumours.", "E:201", "E:202", lang="en") or "")
    assert said in (why("Las informaciones sobre Juan Bernat no coinciden, según Beteve.", "E:205") or "")
    assert said in (why("Reports on Juan Bernat conflict, according to Beteve.", "E:205", lang="en") or "")
    assert why("Hay informaciones contradictorias sobre la baja de Juan Bernat.", "E:201", "E:203") is None, "one is CONTRADICTORY"
    assert why("Las fuentes difieren sobre Juan Bernat: un rumor sin confirmar lo da de baja.", "E:204") is None, "the claim tells it"
    assert why("Un rumor sin confirmar da de baja a Juan Bernat.", "E:201", "E:202") is None, "a rumour called a rumour"
    assert why("Según Beteve, el Eibar no contará con Juan Bernat.", "E:205") is None


@pytest.mark.parametrize(("lang", "text"), [
    ("es", "El portero titular no viajó con el equipo."),
    ("es", "El portero titular se lesionó y su disponibilidad es desconocida."),
    ("es", "El portero titular se lesionó y su puesto queda por confirmar."),
    ("es", "El club confirmó que el portero titular no viajó."),
    ("en", "The first-choice goalkeeper is injured and his availability is unknown."),
    ("en", "The first-choice goalkeeper's knee injury is still being assessed."),
    ("en", "The club has confirmed that the first-choice goalkeeper did not travel."),
    ("es", "La disponibilidad del portero titular no está clara: un reporte lo da como duda, mientras otras fuentes lo dan de baja."),
    ("es", "Según un agregador, el portero titular se lesionó."),
    ("es", "El portero titular se lesionó y los horarios del club no coinciden con los del partido."),
    ("es", "El portero titular no viajó y su baja está confirmada."),
    ("en", "The first-choice goalkeeper's availability is uncertain: he must be assessed and is a doubt."),
    ("en", "Sky Sport lists the first-choice goalkeeper as injured or doubtful."),
    ("en", "The first-choice goalkeeper is injured, which conflicts with the coach's plans."),
    ("en", "The first-choice goalkeeper is injured, and his form and his rating do not match."),
    ("en", "The first-choice goalkeeper did not travel, a confirmed absence."),
    ("en", "Reports on the first-choice goalkeeper say he is injured; the conflict with the coach goes on."),
])
def test_a_rumour_told_as_a_fact_is_still_refused_ia048(lang: str, text: str) -> None:
    """What only says that something else is unknown or uncertain, what only attributes, what confirms, what describes a clash without naming it,
    and a «conflict» or a «do not match» about anything but the reports: each tells the item's content as a fact - still refused."""
    assert _risk(text, lang) == "a rumour or a contradiction not called one"


def test_a_rumour_is_still_told_only_among_the_risks_whatever_it_is_called_ia048() -> None:
    assert "outside the risks" in (_risk("El portero titular no viajó, aunque no está confirmado.", section="home") or "")
    assert "outside the risks" in (_risk("An unverified outlet says the goalkeeper did not travel.", "en", section="away") or "")


def test_the_starting_eleven_is_no_number_but_eleven_of_something_still_is_ia048() -> None:
    """IA-048: the English «starting eleven», «a changed eleven», «the eleven may differ» are the XI, as «el once titular» is (IA-032). «eleven
    matches», «the first eleven minutes» and «the same eleven players» are still eleven of something, checked against what the sentence cites."""
    def en(text: str, *refs: str) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang="en", section="home", inp=inp())

    assert en("Manchester United could change its starting eleven after the 2-1 win over Fulham.", "P:results.home.1") is None
    assert en("The eleven may differ from the one that beat Fulham 2-1 at home.", "P:results.home.1") is None
    assert en("Manchester United fielded a heavily changed eleven against Fulham and won 2-1.", "P:results.home.1") is None
    assert en("Manchester United have eleven matches unbeaten.", "P:form.home") == "numbers not in what it cites: eleven"
    assert en("Manchester United scored in the first eleven minutes against Fulham.", "P:results.home.1") == \
        "numbers not in what it cites: eleven"
    assert en("The same eleven players beat Fulham 2-1.", "P:results.home.1") == "numbers not in what it cites: eleven"
    key = un._numbers_key
    assert key("Repetirá el once titular.", "es") == key("It will keep the same starting eleven.", "en")
    assert key("André Silva podría salir del once de Porto.", "es") == key("André Silva may leave Porto's XI.", "en"), "«del once» is «el once»"
    assert key("Su once inicial cambió tras ganar 2-1.", "es") == key("Its first eleven changed after the 2-1 win.", "en")
    assert key("Lleva once partidos sin perder.", "es") == key("It is eleven matches unbeaten.", "en"), "eleven of something is eleven"
    assert key("Lleva diez partidos sin perder.", "es") != key("It has gone eleven matches unbeaten.", "en")
    item = un.NewsOut(id=101, headline_es=None, headline_en=None,
                      claim_en="Oxford United fielded a heavily changed eleven; no lineup is confirmed for this match.")
    kept, refused = un.check_translation(item, news(101, "PROBABLE", "Oxford United alineó un once muy cambiado."))
    assert kept is not None and kept.claim_en is not None and not refused, "a translation that names the XI is kept"


def test_an_outlet_with_digits_in_its_address_is_no_number_ia321() -> None:
    """IA-321 (readers' chronicles since 4-dic-2026): «Un informe de 365scores…» was refused for a «365» no fact states; the outlet was
    recorded as «www.365scores.com». A number the sentence states beside it is still checked, and a short name without digits («goal»,
    «marca») is never taken out of a sentence as a name."""
    assert un.outlet_names("www.365scores.com") == ["www.365scores.com", "365scores.com", "365scores"]
    assert un.outlet_names("https://www.goal.com/en") == ["https://www.goal.com/en"]
    assert un.outlet_names("marca.com") == ["marca.com"]
    assert un.outlet_names("Sports Mole") == ["Sports Mole"]
    scores = inp(news=(news(102, "PROBABLE", DOUBT, source="www.365scores.com"),))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["E:102"]), lang=lang, section="risks", inp=scores)

    assert why("Según un informe de 365scores, Mohamed Salah está en duda por unas molestias en el tobillo.") is None
    assert why("According to a 365scores report, Mohamed Salah is a doubt with an ankle problem.", "en") is None
    assert why("Según 365scores, Mohamed Salah está en duda por 3 molestias en el tobillo.") == "numbers not in what it cites: 3"
    assert "365scores" in scores.names and "goal" not in inp(news=(news(102, "PROBABLE", DOUBT, source="www.goal.com"),)).names

def test_a_name_is_no_number_when_the_two_languages_are_compared_ia048() -> None:
    """IA-048: «League Two» and «Once Caldas» are names in both languages, as each language's own check already reads them; a different score in
    the same competition is still refused."""
    key = un._numbers_key
    names = ("League Two", "Once Caldas", "Rotherham")
    es, en = "Antes ganó 2-1 en casa al Rotherham en la League Two.", "Before that they beat Rotherham 2-1 at home in League Two."
    assert key(es, "es") != key(en, "en"), "without the names, «Two» was read as a two (the refusals of 10 Nov 2026)"
    assert key(es, "es", names) == key(en, "en", names)
    assert key("Empató 1-1 con Once Caldas.", "es", names) == key("It drew 1-1 with Once Caldas.", "en", names)
    assert key("Antes ganó 3-1 en casa al Rotherham en la League Two.", "es", names) != key(en, "en", names), "a different score is still refused"
    schalke = ("FC Schalke 04",)  # replayed 11 Nov 2026: a name whole in one language and short in the other keeps its digits on both sides
    assert key("Antes ganó 1-0 como visitante al Schalke 04.", "es", schalke) == key("Before that they won 1-0 away at FC Schalke 04.", "en", schalke)
    league = inp(facts=tuple(story.Fact(f.ref, f.section, f.code, {**f.params, "competition": "League Two"}) if f.ref == "P:results.home.1"
                             else f for f in FACTS))
    data = good()
    data["es"]["home"][0] = S("Manchester United llega tras ganar 2-1 al Fulham en casa en la League Two y empatar 0-0 con el Brighton fuera.",
                              "P:results.home.1", "P:results.home.2")
    data["en"]["home"][0] = S("Manchester United arrive after beating Fulham 2-1 at home in League Two and drawing 0-0 at Brighton.",
                              "P:results.home.1", "P:results.home.2")
    v = un.validate(un.NarrativeOut.model_validate(data), league)
    assert v.ok, [p.as_json() for p in v.problems]


@pytest.mark.parametrize(("lang", "text"), [
    ("es", "El Manchester United pelea por las plazas europeas desde la cuarta posición."),
    ("en", "Manchester United are fighting for the European places from fourth."),
    ("es", "El Manchester United, cuarto, sueña con la Champions League."),
])
def test_a_chronicle_of_a_south_american_league_never_names_europe_ia262(lang: str, text: str) -> None:
    s = un.SentenceOut(text=text, refs=["P:stakes.home"])
    brazil = inp(country="Brazil", competition="Serie A")
    assert "names Europe" in (un.check_sentence(s, lang=lang, section="home", inp=brazil) or "")
    # in a European competition the same sentence is not refused for that (it may still be refused for something else)
    assert "names Europe" not in (un.check_sentence(s, lang=lang, section="home", inp=inp(country="England")) or "")
    # and a country PrediGol does not place in a confederation is not judged by it
    assert "names Europe" not in (un.check_sentence(s, lang=lang, section="home", inp=inp(country="World")) or "")


def test_international_places_are_fine_anywhere_and_a_competition_name_is_a_name_ia262() -> None:
    fine = un.SentenceOut(text="El Manchester United, cuarto, pelea por las plazas internacionales.", refs=["P:stakes.home"])
    assert un.check_sentence(fine, lang="es", section="home", inp=inp(country="Brazil", version=BY_MODEL)) is None
    named = un.SentenceOut(text="El Manchester United llega a la AFC Champions League Elite con buena forma.", refs=["P:form.home"])
    afc = inp(country="Saudi-Arabia", competition="AFC Champions League Elite")
    assert "names Europe" not in (un.check_sentence(named, lang="es", section="home", inp=afc) or "")


def test_the_country_is_not_sent_to_the_model_nor_part_of_the_hash_ia262() -> None:
    a, b = inp(), inp(country="Brazil")
    assert a.hash == b.hash and "Brazil" not in json.dumps(b.body())
    prompt = un.SYSTEM_TABLE_BY_MODEL  # the prompt of a model that tells the table (no version since IA-355): the chronicles tell none
    assert "never «European»" in prompt and "plazas internacionales" in prompt


def _salvage(data: dict[str, Any]) -> tuple[un.Verdict, un.Verdict]:
    out = un.NarrativeOut.model_validate(data)
    refused = un.validate(out, inp())
    return refused, un.salvage(out, inp(), refused)


def test_a_chronicle_refused_on_one_sentence_keeps_the_rest_in_both_languages_ia264() -> None:
    data = good()
    set_text(data, "es", "home", 2, "Es seguro que Lisandro Martínez se pierde el partido.", ["E:101"])  # a forbidden word
    refused, kept = _salvage(data)
    assert not refused.ok and kept.ok and kept.problems == []
    assert kept.content is not None
    home_es = next(s for s in kept.content["es"] if s["key"] == "home")["sentences"]
    home_en = next(s for s in kept.content["en"] if s["key"] == "home")["sentences"]
    assert len(home_es) == len(home_en) == 2, "the refused sentence goes in both languages, nothing else"
    assert all("seguro" not in s["text"] for s in home_es)
    assert any("taken out (IA-264)" in p.why for p in kept.dropped), "what was taken out is recorded"


def test_a_section_left_empty_or_too_many_sentences_taken_out_is_still_refused_ia264() -> None:
    data = good()
    set_text(data, "es", "away", 0, "Es seguro que el Liverpool gana fuera.", ["P:results.away.1"])
    set_text(data, "es", "away", 1, "Es seguro que Salah juega.", ["P:absences.away.1"])
    refused, kept = _salvage(data)
    assert not kept.ok and kept is refused, "a section of the story with nothing left is no chronicle"
    many = good()
    for section, i in (("summary", 0), ("home", 0), ("h2h", 0), ("risks", 0), ("away", 0)):
        set_text(many, "es", section, i, "Es seguro que pasa algo en este partido.", many["es"][section][i]["refs"])
    assert not _salvage(many)[1].ok, "more than a third of the sentences is no longer the same chronicle"


def test_a_sentence_left_pointing_back_at_one_taken_out_goes_too_ia413() -> None:
    """IA-413: in 14 days of readers' chronicles, 46 kept by IA-264 had a sentence left pointing back at one taken out right before it -
    «Antes perdió 0-2 como visitante…» once the side's latest results went, «Otro rumor sin confirmar…» once the first rumour went. It goes
    too, in both languages, and counts as taken out (the one-in-three share applies)."""
    data = good()
    set_text(data, "es", "home", 1, "Es seguro que Lisandro Martínez se pierde el partido.")  # a forbidden word: taken out
    set_text(data, "es", "home", 2, "Además, Marca confirma que se pierde el partido.")
    set_text(data, "en", "home", 2, "Also, Marca confirms he will miss the match.")
    refused, kept = _salvage(data)
    assert not refused.ok and kept.ok, [p.as_json() for p in kept.problems]
    assert kept.content is not None
    for lang in ("es", "en"):
        home = next(s for s in kept.content[lang] if s["key"] == "home")["sentences"]
        assert len(home) == 1, f"{lang}: the sentence taken out and the one pointing back at it go, the first stays"
    assert any("taken out (IA-413)" in p.why for p in kept.dropped), "the one pointing back is recorded as taken out"
    # pointing back in one language is enough; nothing taken out before it: it stays
    data = good()
    set_text(data, "es", "home", 1, "Es seguro que Lisandro Martínez se pierde el partido.")
    set_text(data, "en", "home", 2, "Also, Marca confirms he will miss the match.")
    one = _salvage(data)[1]
    assert one.ok and one.content is not None
    assert len(next(s for s in one.content["es"] if s["key"] == "home")["sentences"]) == 1
    data = good()
    set_text(data, "es", "home", 2, "Además, Marca confirma que se pierde el partido.")
    set_text(data, "en", "home", 2, "Also, Marca confirms he will miss the match.")
    assert verdict(data).ok, "a sentence that points back at one still there is fine"
    # the share of IA-264 counts it: three taken out and the one pointing back is more than a third of eleven
    data = good()
    set_text(data, "es", "home", 1, "Es seguro que Lisandro Martínez se pierde el partido.")
    set_text(data, "es", "home", 2, "Además, Marca confirma que se pierde el partido.")
    set_text(data, "en", "home", 2, "Also, Marca confirms he will miss the match.")
    set_text(data, "es", "away", 1, "Es seguro que Salah es duda.", ["P:absences.away.1", "P:absences.away.2"])
    set_text(data, "es", "h2h", 1, "Es seguro que el último cruce lo ganó el Liverpool.", ["P:h2h.meeting.1"])
    refused, kept = _salvage(data)
    assert not kept.ok and kept is refused, "with the sentence pointing back, more than a third of the chronicle goes"
    data["es"]["home"][2]["text"] = "Marca confirma que se pierde el partido."
    data["en"]["home"][2]["text"] = "Marca confirms he will miss the match."
    assert _salvage(data)[1].ok, "without it, three of eleven is within the share"


def test_a_possessive_left_after_the_other_side_goes_too_ia417() -> None:
    """IA-417: «Su último resultado fue un empate 4-4 como visitante…» of Leganés stayed right after a sentence of Real Sociedad II once the
    one that named Leganés was taken out (v4, 5-dic-2026), and Al Hilal's «Su último resultado…» right after Pyramids in the LAB of 16-dic.
    In a paragraph that tells both sides, a sentence that opens with «Su / Sus», "Its / Their" right after one taken out goes too when
    the side it is about is not the last side named before it, or nothing is left before it; in a side's own paragraph «su» is that side."""
    gone_es = S("Es seguro que el Manchester United pierde a Lisandro Martínez.", "P:absences.home.1")  # a forbidden word: taken out
    gone_en = S("Manchester United will surely be without Lisandro Martínez.", "P:absences.home.1")
    his_es = S("Su baja más importante es Lisandro Martínez, lesionado en el isquiotibial.", "P:absences.home.1")
    his_en = S("Their most important absence is Lisandro Martínez, with a hamstring injury.", "P:absences.home.1")

    def risks(kept: un.Verdict, lang: str) -> list[str]:
        assert kept.content is not None
        return [x["text"] for x in next(s for s in kept.content[lang] if s["key"] == "risks")["sentences"]]

    # right after Liverpool, named last: the reader would give Liverpool the absence of Manchester United's
    data = good()
    data["es"]["risks"][1], data["en"]["risks"][1] = dict(gone_es), dict(gone_en)
    data["es"]["risks"][2], data["en"]["risks"][2] = dict(his_es), dict(his_en)
    refused, kept = _salvage(data)
    assert not refused.ok and kept.ok, [p.as_json() for p in kept.problems]
    assert risks(kept, "es") == [good()["es"]["risks"][0]["text"]] and len(risks(kept, "en")) == 1, "it goes in both languages"
    assert any(p.why.startswith("taken out (IA-417): its possessive follows the other side") for p in kept.dropped)
    # the same side named last: it stays
    data["es"]["risks"][0] = S("La baja de Lisandro Martínez es la más sensible del Manchester United.", "P:absences.home")
    data["en"]["risks"][0] = S("Lisandro Martínez's absence is the most sensitive for Manchester United.", "P:absences.home")
    refused, kept = _salvage(data)
    assert kept.ok and len(risks(kept, "es")) == 2, [p.as_json() for p in kept.problems]
    # nothing left before it: it goes
    data = good()
    data["es"]["risks"][0], data["en"]["risks"][0] = dict(gone_es), dict(gone_en)
    data["es"]["risks"][1], data["en"]["risks"][1] = dict(his_es), dict(his_en)
    kept = _salvage(data)[1]
    assert kept.ok and risks(kept, "es") == [good()["es"]["risks"][2]["text"]], [p.as_json() for p in kept.problems]
    assert any("first word of what is left of its paragraph" in p.why for p in kept.dropped)
    # «su rival» is the other side by its own words
    data = good()
    data["es"]["risks"][1], data["en"]["risks"][1] = dict(gone_es), dict(gone_en)
    data["es"]["risks"][2] = S("Su rival, el Manchester United, no tendrá a Lisandro Martínez.", "P:absences.home.1")
    data["en"]["risks"][2] = S("Their opponents, Manchester United, will be without Lisandro Martínez.", "P:absences.home.1")
    kept = _salvage(data)[1]
    assert kept.ok and len(risks(kept, "es")) == 2, [p.as_json() for p in kept.problems]
    # in the side's own paragraph «su» is that side, whatever was taken out before it
    data = good()
    data["es"]["home"][0] = S("Es seguro que el Manchester United ganó 2-1 al Fulham en casa.", "P:results.home.1")
    kept = _salvage(data)[1]
    assert kept.ok and kept.content is not None, [p.as_json() for p in kept.problems]
    home = next(s for s in kept.content["es"] if s["key"] == "home")["sentences"]
    assert home[0]["text"].startswith("Su baja más importante"), "the side's paragraph keeps its «su»"
    # a sentence about both sides or none is not judged by it
    both = un.SentenceOut(text="Sus dos últimos cruces terminaron con victoria del Liverpool.", refs=["P:h2h.meeting.1"])
    assert un._owner_lost([both], 0, set(), "es", "h2h", inp()) is None


def test_a_structural_fault_is_never_salvaged_ia264() -> None:
    data = good()
    data["en"]["home"] = data["en"]["home"][:2]  # the English one sentence shorter than the Spanish
    refused, kept = _salvage(data)
    assert not refused.ok and not kept.ok


def test_a_sentence_may_cite_up_to_six_facts_ia264() -> None:
    s = un.SentenceOut(text="Bajas: Lisandro Martínez, Mohamed Salah y Trent Alexander-Arnold, con el cara a cara y la forma.",
                       refs=["P:absences.home.1", "P:absences.away.1", "P:absences.away.2", "P:h2h", "P:form.home", "P:form.away"])
    assert "references" not in (un.check_sentence(s, lang="es", section="risks", inp=inp()) or "")
    s7 = un.SentenceOut(text=s.text, refs=[*s.refs, "P:fixture"])
    assert "7 references" in (un.check_sentence(s7, lang="es", section="risks", inp=inp()) or "")


def test_a_paragraph_the_story_does_not_have_is_dropped_not_the_chronicle_ia283() -> None:
    """IA-283: refused only for writing a paragraph the story does not have (here «risks»), the chronicle is kept without it; with any
    other fault besides, it stays refused."""
    caps = {k: v for k, v in CAPS.items() if k != "risks"}
    out = un.NarrativeOut.model_validate(good())
    refused = un.validate(out, inp(caps=caps))
    assert not refused.ok and {p.why for p in refused.problems} == {"a section the story does not have"}
    kept = un.salvage(out, inp(caps=caps), refused)
    assert kept.ok and kept.content is not None
    assert [s["key"] for s in kept.content["es"]] == ["summary", "home", "away", "h2h"]
    assert sum(len(s["sentences"]) for s in kept.content["es"]) == 9, "every sentence of the story's own paragraphs is kept"
    broken = good()
    broken["en"]["home"] = broken["en"]["home"][:2]
    out2 = un.NarrativeOut.model_validate(broken)
    refused2 = un.validate(out2, inp(caps=caps))
    assert not un.salvage(out2, inp(caps=caps), refused2).ok, "a structural fault is never salvaged"


def test_matches_never_told_keep_their_turn_ia284() -> None:
    """IA-284 (C-11): with more due matches than candidates, the ones never told still get half of the places, best first."""
    ko = dt.datetime(2026, 12, 5, 15, 0, tzinfo=dt.UTC)
    told = [{"fixture_id": i, "kickoff_at": ko, "tier": 1, "absences": 3, "news": 1, "has_pick": True, "told": True} for i in range(100)]
    untold = [{"fixture_id": 1000 + i, "kickoff_at": ko, "tier": 3, "absences": 0, "news": 0, "has_pick": False, "told": False}
              for i in range(60)]
    got = un.candidates(told + untold)
    assert len(got) == un.CANDIDATES
    assert sum(1 for f in got if f >= 1000) == un.CANDIDATES // un.UNTOLD_SHARE
    assert got[0] < 1000, "still best first: the told tier-1 match with a pick leads"
    few = untold[:5]
    assert un.candidates(told[:3] + few) == [0, 1, 2, *[f["fixture_id"] for f in few]], "with room for all, nothing changes"


def test_a_paragraph_over_its_limit_is_trimmed_only_when_the_prompt_asks_ia291() -> None:
    """IA-291: a prompt with ``trim_over`` keeps a paragraph over its limit up to the limit, in both languages; without it the paragraph is
    refused as before. IA-310: both the v4 and the readers' v3 have it."""
    caps = {**CAPS, "home": 2}
    out = un.NarrativeOut.model_validate(good())
    refused = un.validate(out, inp(caps=caps))
    assert not refused.ok and any(p.why == "3 sentences (at most 2)" for p in refused.problems)
    assert un.salvage(out, inp(caps=caps), refused) is refused, "without trim_over a paragraph over its limit is a structural fault"
    assert un.V3.trim_over, "IA-310: the readers' chronicle trims it"
    kept = un.salvage(out, inp(caps=caps), refused, trim_over=True)
    assert kept.ok and kept.content is not None
    home_es = next(s for s in kept.content["es"] if s["key"] == "home")["sentences"]
    home_en = next(s for s in kept.content["en"] if s["key"] == "home")["sentences"]
    assert [s["text"] for s in home_es] == [s.text for s in out.es.home[:2]] and len(home_en) == 2, "the first ones, in both languages"
    assert any("taken out (IA-264)" in p.why and "at most 2" in p.why for p in kept.dropped)
    broken = good()
    broken["en"]["away"] = broken["en"]["away"][:1]
    out2 = un.NarrativeOut.model_validate(broken)
    refused2 = un.validate(out2, inp(caps=caps))
    assert not un.salvage(out2, inp(caps=caps), refused2, trim_over=True).ok, "any other structural fault is still refused"


def test_a_team_is_in_the_relegation_zone_only_where_a_cited_fact_puts_it_ia304() -> None:
    """IA-304 (readers' chronicles of 6-dic-2026): «con ambos equipos en la zona de descenso» of Krasnodar and Rubin, ten and six points
    above it. The zone is said only of a side a cited ``stakes_zone`` puts there, and «ambos» only when it puts both."""
    down_home = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=18, zone="relegation"),
                 F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=6, zone="relegation"))
    down_both = (*down_home, F("P:stakes.away.z", "away", "stakes_zone", side="away", team=LIV, rank=19, zone="relegation"))

    def why(text: str, facts: tuple[Any, ...], refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away"), lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=facts))

    assert why("Manchester United está en zona de descenso.", down_home) is None
    assert "no cited fact" in (why("Liverpool está en la zona de descenso.", FACTS) or "")
    assert why("Partido entre dos equipos, con ambos equipos en la zona de descenso.", down_home) \
        == "puts both teams in the relegation zone when the facts put one"
    assert why("Ambos equipos están en zona de descenso.", down_both, refs=("P:stakes.home", "P:stakes.away", "P:stakes.away.z")) is None
    assert why("Liverpool no está en zona de descenso y le saca seis puntos.", down_home) is None, "a denial is no claim"
    assert "no cited fact" in (why("Both sides are in the relegation zone.", FACTS, lang="en") or "")


def test_the_relegation_zone_said_in_other_words_and_a_relegation_play_off_need_a_cited_fact_ia315() -> None:
    """IA-315 (fourth v4 sample and readers' chronicles of 72 h, 6-dic-2026): «Mumbai City juega para salir de la zona de descenso» of a
    side one point ABOVE it, «Mainz, que ocupa un puesto de descenso» six above it, «playing for a place in the relegation play-off» of
    sides whose fact says the play-off (the title one). The words that put a side IN the zone need a cited stakes_zone; a relegation
    play-off needs a cited fact naming it. «ambos» counts only right before the zone."""
    above = (F("P:stakes.home", "home", "stakes_gap_down", side="home", team=MU, gap=1, zone="relegation"),
             F("P:stakes.home.p", "home", "stakes_pressure", side="home", team=MU, pressure="playoff"),
             F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=18, zone="relegation"))
    refs = ("P:stakes.home", "P:stakes.home.p")

    def why(text: str, lang: str = "es", r: tuple[str, ...] = refs, facts: tuple[Any, ...] = above) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(r)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=facts))

    for text in ("Manchester United juega para salir de la zona de descenso.", "Manchester United ocupa un puesto de descenso.",
                 "Manchester United, dentro de la zona de descenso, recibe al Liverpool.",
                 "Manchester United ocupa la posición de descenso a un punto de salir de la zona."):
        assert "no cited fact puts there" in (why(text) or ""), text
    for text in ("Manchester United are fighting to climb out of the relegation zone.", "Manchester United occupy a relegation place."):
        assert "no cited fact puts there" in (why(text, "en") or ""), text
    assert why("Manchester United está a 1 punto de la zona de descenso y lucha por no caer en ella.") is None
    assert why("Manchester United, a 1 punto por encima de la zona de descenso, quiere alejarse del descenso.") is None
    assert why("Manchester United are within the relegation zone's reach.", "en") is None, "the zone's reach is not the zone"
    assert why("El Liverpool juega para salir de la zona de descenso.", r=("P:stakes.away",)) is None, "a side the fact puts there"
    assert "relegation play-off" in (why("Manchester United juega por una plaza en el playoff de permanencia.") or "")
    assert "relegation play-off" in (why("Manchester United play for a place in the relegation play-off.", "en") or "")
    assert why("Manchester United pelea por una plaza de playoff.") is None
    named = (*above, F("P:stakes.home.v6", "home", "stakes_pressure", side="home", team=MU, pressure="relegation", place="relegation_playoff"))
    assert why("Manchester United juega por evitar el playoff de descenso.", r=(*refs, "P:stakes.home.v6"), facts=named) is None
    both = ("P:stakes.home", "P:stakes.away")
    assert why("El Liverpool ocupa el puesto 18, dentro de la zona de descenso, por lo que ambos juegan por la permanencia.", r=both) is None
    assert why("Ninguno de los dos tiene nada en juego: el Liverpool ocupa el puesto 18, dentro de la zona de descenso.", r=both) is None
    assert why("Partido con ambos equipos dentro de la zona de descenso.", r=both) \
        == "puts both teams in the relegation zone when the facts put one"


def test_a_distance_to_a_zone_is_told_in_its_own_direction_ia305() -> None:
    """IA-305 (v4 sample for the owner, 6-dic-2026): «Frankfurt está 3 puntos por encima de las plazas internacionales» of a 7th three
    points below them; «Zbrojovka Brno está 4 puntos por debajo de la zona de descenso» of a 10th four points above it."""
    gaps = (F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=3, zone="europe"),
            F("P:stakes.home.d", "home", "stakes_gap_down", side="home", team=MU, gap=9, zone="relegation"))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:stakes.home", "P:stakes.home.d"]), lang=lang, section="summary",
                                 inp=inp(version=BY_MODEL, facts=gaps))

    assert "UP to the zone above" in (why("Manchester United está 3 puntos por encima de las plazas internacionales.") or "")
    assert "below it" in (why("Manchester United está 9 puntos por debajo de la zona de descenso.") or "")
    assert why("Manchester United está a 3 puntos de las plazas internacionales y 9 puntos por encima de la zona de descenso.") is None
    assert why("Manchester United está tres puntos por debajo de las plazas internacionales.") is None
    assert "UP to the zone above" in (why("Manchester United are 3 points above the European places.", lang="en") or "")


def test_a_place_and_a_position_are_told_only_where_a_cited_stakes_zone_puts_the_team_ia323() -> None:
    """IA-323 (readers' chronicles of 8-dic-2026, the hour FBI_CONTEXT_PLACES was on): «El Benevento ocupa una plaza de playoff por el
    ascenso a 3 puntos de distancia» of a side three points BELOW the play-off places - the place of its stakes_gap_up read as its own -,
    «Mantova está en la zona de promoción por el ascenso directo» of a 3rd in the play-off places, «Bolton ocupa la sexta posición» of a
    side with no position among its facts, «Watford ... lucha por salir de ella» of a side above the relegation zone, and «Bolton es
    quinto... no, Bolton está...»."""
    below = (F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=3, zone="promotion", place="playoff"),
             F("P:stakes.home.d", "home", "stakes_gap_down", side="home", team=MU, gap=11, zone="relegation", place="relegation"),
             F("P:stakes.home.p", "home", "stakes_pressure", side="home", team=MU, pressure="promotion"))
    third = (F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=3, zone="promotion", place="playoff"),
             F("P:stakes.away.u", "away", "stakes_gap_up", side="away", team=LIV, gap=7, zone="promotion", place="promotion"))
    v5 = (F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=8, zone="promotion"),
          F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=3, zone="promotion"))

    def why(text: str, lang: str = "es", facts: tuple[Any, ...] = below + third,
            refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away")) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=facts))

    home, away = ("P:stakes.home",), ("P:stakes.away",)
    for text, lang in (("Manchester United ocupa una plaza de playoff por el ascenso a 3 puntos de distancia.", "es"),
                       ("Manchester United ocupa la plaza de playoff de ascenso con 3 puntos menos que la zona de ascenso directo.", "es"),
                       ("Manchester United occupy a promotion playoff place, 3 points below the zone above it.", "en"),
                       ("Manchester United sit in the play-off places, 3 points behind.", "en")):
        assert "a play-off place that no cited fact puts there" in (why(text, lang, refs=home) or ""), text
    for text, lang in (("Manchester United está a 3 puntos de la plaza de playoff de ascenso y lucha por el ascenso.", "es"),
                       ("Manchester United busca entrar en la zona de playoff, a 3 puntos.", "es"),
                       ("Manchester United pelea por una plaza de playoff.", "es"),
                       ("Manchester United are 3 points short of the play-off places, in the hunt for play-off places.", "en")):
        assert why(text, lang, refs=home) is None, text
    assert why("Liverpool es tercero y ocupa la plaza de playoff de ascenso, a 7 puntos del ascenso directo.", refs=away) is None
    assert "a direct promotion place" in (why("Liverpool está en la zona de promoción por el ascenso directo, a 7 puntos.", refs=away) or "")
    assert "a direct promotion place" in (why("Liverpool are in the automatic promotion places.", "en", refs=away) or "")
    assert why("Manchester United y Liverpool, ambos dentro de la zona de playoff por el ascenso.") \
        == "puts both teams in a play-off place when the facts put one"
    # a play-off with no zone and no distance among the facts (the Champions League's own, a stakes_pressure only) is not judged
    pressure = (F("P:stakes.home", "home", "stakes_pressure", side="home", team=MU, pressure="playoff"),
                F("P:stakes.away", "away", "stakes_pressure", side="away", team=LIV, pressure="playoff"))
    assert why("Manchester United y Liverpool, ambos en la zona de playoff de la tabla.", facts=pressure) is None
    assert why("Manchester United is playing for a place in the playoff zone.", "en", facts=pressure) is None
    assert why("Manchester United is playing for a place in the playoff zone.", "en", refs=home) is None, "a wish, not a place"
    # stakes-v5 alone (FBI_CONTEXT_PLACES off or shadow): a promotion zone may be a play-off place or a direct one - not judged
    assert why("Liverpool, octavo clasificado, está en zona de playoff de ascenso.", facts=v5, refs=away) is None
    assert why("Liverpool está en puestos de ascenso directo.", facts=v5, refs=away) is None
    assert "a play-off place that no cited fact" in (why("Manchester United ocupa una plaza de playoff, a 3 puntos.", facts=v5, refs=home) or "")
    assert "quinto clasificado" in (why("Manchester United es el quinto clasificado de la zona de ascenso.", facts=v5, refs=home) or "")
    # a position in words is checked against a cited stakes_zone's rank, as «13.º» is
    assert "a position no cited fact gives" in (why("Manchester United ocupa la sexta posición, a 3 puntos de la zona de playoff.", refs=home) or "")
    assert "a position no cited fact gives" in (why("Manchester United are sixth, 3 points below the play-off zone.", "en", refs=home) or "")
    assert "a position no cited fact gives" in (why("Liverpool es quinto, en zona de playoff.", refs=away) or "")
    assert why("Manchester United pelea por la sexta plaza y está a 3 puntos de la sexta posición.", refs=home) is None
    assert why("Manchester United busca el ascenso desde 3 puntos... y la sexta posición a 3 puntos.", refs=home) is None
    assert why("Manchester United chase promotion, and sixth place is 3 points away.", "en", refs=home) is None
    assert why("Es la segunda vez que Manchester United juega en Segunda División.", refs=home) is None
    assert why("Liverpool are third, in the promotion play-off places.", "en", refs=away) is None
    # «salir de ella» puts the side in the relegation zone, as «salir de la zona de descenso» does (IA-315)
    assert "relegation zone" in (why("Manchester United está a 11 puntos de la zona de descenso y lucha por salir de ella.", refs=home) or "")
    assert "relegation zone" in (why("Manchester United are 11 points above the relegation zone and fight to climb out of it.", "en",
                                     refs=home) or "")
    assert why("Manchester United está a 11 puntos de la zona de descenso y lucha por no caer en ella.", refs=home) is None
    assert why("Manchester United are 11 points above the relegation zone and fight to avoid it.", "en", refs=home) is None
    assert (why("Liverpool es tercero... no, Manchester United está a 3 puntos de la zona de playoff.") or "").startswith("corrects itself")
    # a place up of either kind («zona de ascenso», «plaza de promoción») of a side below it, with stakes-v5 too (7 days of readers'
    # chronicles: «Valladolid ocupa una posición de ascenso a cinco puntos de distancia»)
    assert "a promotion place that no cited fact" in (why("Manchester United ocupa una posición de plaza de ascenso, a 3 puntos.", refs=home) or "")
    assert "a promotion place that no cited fact" in (why("Manchester United ocupa una plaza de ascenso a 3 puntos.", facts=v5, refs=home) or "")
    assert "a promotion place that no cited fact" in (why("The home side sit in a promotion place, 3 points behind.", "en", refs=home) or "")
    assert why("Liverpool está en la zona de promoción, a 7 puntos del ascenso directo.", refs=away) is None
    assert why("Liverpool, en zona de ascenso.", facts=v5, refs=away) is None
    # the claim is about the side named last before it: «y AVS también está en la plaza de playoff de permanencia» of a side above it
    # (LAB of 8-dic-2026), «Waalwijk está también a 2 puntos..., en plaza de playoff» beside a third in the play-off places
    stay = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=16, zone="relegation", place="relegation_playoff"),
            F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=4, zone="relegation", place="relegation_playoff"))
    assert why("Manchester United ocupa el puesto 16, en la plaza de playoff de permanencia.", facts=stay, refs=home) is None
    assert "the relegation play-off that no cited fact" in (why(
        "Manchester United, en la plaza de playoff de permanencia, y Liverpool también está en la plaza de playoff de permanencia.",
        facts=stay) or "")
    assert "the relegation play-off that no cited fact" in (why("Liverpool is in the relegation play-off place, 4 points above it.", "en",
                                                                facts=stay, refs=away) or "")
    assert why("Liverpool tiene 4 puntos de margen sobre la plaza de playoff de permanencia.", facts=stay, refs=away) is None
    mixed = (*third, *below)
    assert "a play-off place that no cited fact" in (why(
        "Liverpool es tercero, en el playoff, y Manchester United está también a 3 puntos del ascenso directo, en plaza de playoff.",
        facts=mixed) or "")
    assert why("Manchester United está a 3 puntos y el visitante, Liverpool, es tercero, en plaza de playoff.", facts=mixed) is None
    assert why("Manchester United recibe a Liverpool, y el visitante es tercero, en plaza de playoff.", facts=mixed) is None
    assert "a play-off place that no cited fact" in (why("Liverpool visita a Manchester United; el local, a 3 puntos, en plaza de playoff.",
                                                         facts=mixed) or "")
    assert "a position no cited fact gives" in (why("Liverpool es tercero y Manchester United es tercero, a 3 puntos.", facts=mixed) or "")


def test_the_second_position_of_a_pair_is_checked_too_ia324() -> None:
    """IA-324 (a readers' chronicle rewritten on 8-dic-2026, 09:59 UTC): «Swansea ocupa la quinta posición, en zona de ascenso, y Bolton
    la sexta, a cinco puntos…» of a Bolton with no position among its facts. A position told once for two sides is checked for both."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=5, zone="promotion"),
             F("P:stakes.away", "away", "stakes_gap_up", side="away", team=LIV, gap=5, zone="promotion"))
    both = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=7, zone="promotion"),
            F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=6, zone="promotion"))

    def why(text: str, lang: str = "es", f: tuple[Any, ...] = facts) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:stakes.home", "P:stakes.away"]), lang=lang, section="summary",
                                 inp=inp(version=BY_MODEL, facts=f))

    assert "a position no cited fact gives" in (why("Manchester United ocupa la quinta posición, en zona de ascenso, y Liverpool la "
                                                     "sexta, a 5 puntos de la zona de ascenso.") or "")
    assert "a position no cited fact gives" in (why("Manchester United are fifth, in the promotion zone, and Liverpool sixth, 5 points "
                                                     "behind it.", "en") or "")
    assert why("Manchester United ocupa la séptima posición y Liverpool la sexta, ambos en zona de ascenso.", f=both) is None
    assert why("Manchester United are seventh and Liverpool sixth.", "en", f=both) is None
    assert why("En sus dos últimos enfrentamientos hubo una victoria de cada uno: la primera, de Manchester United.") is None, (
        "no position before it")  # IA-381: «se han enfrentado dos veces» is a total no fact gives


def test_a_position_beside_the_name_and_the_code_of_a_place_ia326() -> None:
    """IA-326 (LAB of 8-dic-2026 with the deployed code and FBI_CONTEXT_PLACES on): «El Cardiff, octavo en la tabla y a 8 puntos de los
    playoffs» of a Cardiff with no position among its facts, and «El Rayo está a 4 puntos de la plaza de la UECL»."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=2, zone="promotion", place="promotion"),
             F("P:stakes.away", "away", "stakes_gap_up", side="away", team=LIV, gap=8, zone="promotion", place="playoff"))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:stakes.home", "P:stakes.away"]), lang=lang, section="summary",
                                 inp=inp(version=BY_MODEL, facts=facts))

    assert "a position no cited fact gives" in (why("El Liverpool, octavo en la tabla y a 8 puntos de los playoffs, visita al líder.") or "")
    assert "a position no cited fact gives" in (why("Liverpool, eighth in the table, are 8 points off the play-offs.", "en") or "")
    assert why("Manchester United, segundo en la tabla, recibe al Liverpool, a 8 puntos de los playoffs.") is None
    assert "only the system says" in (why("Liverpool está a 8 puntos de la plaza de la UECL.") or "")
    assert why("Liverpool está a 8 puntos de la plaza de la Conference League.") is None


def test_the_true_places_are_checked_in_shadow_too_and_a_distance_to_the_right_place_ia327() -> None:
    """IA-327 (readers' chronicles of 8-dic-2026, 14:09 UTC, FBI_CONTEXT_PLACES in shadow): «VVV Venlo ocupa la tercera plaza de ascenso
    directo» of a 3rd in the play-off places and «West Ham está a 1 punto de la zona de ascenso directo» of a side one point below the
    PLAY-OFF. The facts carry no place in shadow; the checks read the places the packet carries (never sent to the model)."""
    v5 = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=3, zone="promotion"),
          F("P:stakes.home.u", "home", "stakes_gap_up", side="home", team=MU, gap=2, zone="promotion"),
          F("P:stakes.away", "away", "stakes_gap_up", side="away", team=LIV, gap=1, zone="promotion"))
    truth = {"home": {"place": "playoff", "place_above": "promotion"}, "away": {"place_above": "playoff"}}
    shadow, blind = inp(version=BY_MODEL, facts=v5, places=truth), inp(version=BY_MODEL, facts=v5)

    def why(text: str, lang: str = "es", i: Any = shadow, refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away")) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=i)

    assert shadow.hash == blind.hash, "the true places are not part of the input's hash"
    assert "places" not in json.dumps(shadow.body())
    assert "a direct promotion place" in (why("Manchester United ocupa la tercera plaza, en zona de ascenso directo.") or "")
    assert why("Manchester United ocupa la tercera plaza, en zona de ascenso directo.", i=blind) is None, "unknown places: not judged"
    assert "a direct promotion place" in (why("Manchester United ocupa la tercera plaza de ascenso directo.") or "")
    assert why("Manchester United es tercero, en zona de playoff, a 2 puntos del ascenso directo.") is None
    assert "a distance to direct promotion" in (why("Liverpool está a 1 punto de la zona de ascenso directo.") or "")
    assert "a distance to direct promotion" in (why("Liverpool are 1 point off automatic promotion.", "en") or "")
    assert why("Liverpool está a 1 punto de la zona de playoff.") is None
    assert "a distance to the play-off" in (why("Manchester United está a 2 puntos de los playoffs.", refs=("P:stakes.home",)) or "")
    assert why("Liverpool está a 1 punto de la zona de ascenso directo.", i=blind) is None


def test_out_of_relegation_marking_a_zone_and_the_first_place_outside_ia328() -> None:
    """IA-328 (LAB of 8-dic-2026 with the deployed code IA-323 to IA-327): «El local está a 6 puntos de la zona de descenso, por lo que
    juega para salir del descenso», «el Folkestone Invicta marca la zona de descenso a 8 puntos de distancia por arriba», «West Ham ocupa
    la primera plaza fuera de la zona de playoff» and «Buxton está en el puesto que deja fuera de la zona de promoción»."""
    above = (F("P:stakes.home", "home", "stakes_gap_down", side="home", team=MU, gap=6, zone="relegation", place="relegation"),
             F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=4, zone="promotion", place="playoff"))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:stakes.home", "P:stakes.away"]), lang=lang, section="summary",
                                 inp=inp(version=BY_MODEL, facts=above, news=()))  # no outlet «Marca» among the names: «marca» is a verb here

    assert "relegation zone" in (why("Manchester United está a 6 puntos de la zona de descenso y juega para salir del descenso.") or "")
    assert "relegation zone" in (why("Manchester United marca la zona de descenso a 6 puntos de distancia.") or "")
    assert why("Manchester United está a 6 puntos de la zona de descenso y juega para alejarse del descenso.") is None
    assert why("Liverpool marca un puesto de playoff de ascenso.") is None
    below = (F("P:stakes.home", "home", "stakes_gap_up", side="home", team=MU, gap=3, zone="promotion", place="playoff"),)
    assert "a play-off place" in (un.check_sentence(un.SentenceOut(text="Manchester United marca un puesto de playoff, a 3 puntos.",
                                                                   refs=["P:stakes.home"]), lang="es", section="summary",
                                                    inp=inp(version=BY_MODEL, facts=below, news=())) or "")
    assert "a position no cited fact gives" in (why("Manchester United ocupa la primera plaza fuera de la zona de playoff.") or "")
    assert "a position no cited fact gives" in (why("Manchester United está en el puesto que deja fuera de la zona de promoción.") or "")
    assert "a position no cited fact gives" in (why("Manchester United sit in the first place outside the play-off places.", "en") or "")


def test_direct_relegation_told_apart_from_its_play_off_ia329() -> None:
    """IA-329 (fourth places LAB of 8-dic-2026): «El Amarante llega en zona de descenso directo» of the 16th in the relegation play-off,
    «el AVS está 4 puntos por encima de la zona de descenso directo» of a side four points over the play-off, «Marine … a 10 puntos de
    margen sobre la promoción al descenso» of a side ten points over direct relegation."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=16, zone="relegation", place="relegation_playoff"),
             F("P:stakes.home.d", "home", "stakes_gap_down", side="home", team=MU, gap=1, zone="relegation", place="relegation"),
             F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=4, zone="relegation", place="relegation_playoff"))
    direct = (F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=10, zone="relegation", place="relegation"),)

    def why(text: str, lang: str = "es", f: tuple[Any, ...] = facts, refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away")) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=f, news=()))

    assert "direct relegation that no cited fact" in (why("Manchester United llega en zona de descenso directo, en el puesto 16.") or "")
    assert why("Manchester United ocupa el puesto 16, en zona de promoción por el descenso, a 1 punto del descenso directo.") is None
    assert "a distance to direct relegation" in (why("Liverpool está 4 puntos por encima de la zona de descenso directo.",
                                                     refs=("P:stakes.away",)) or "")
    assert "a distance to direct relegation" in (why("Liverpool are 4 points clear of automatic relegation.", "en",
                                                     refs=("P:stakes.away",)) or "")
    assert why("Liverpool tiene 4 puntos de margen sobre la promoción al descenso.", refs=("P:stakes.away",)) is None
    assert "the relegation play-off" in (why("Liverpool tiene 10 puntos de margen sobre la promoción al descenso.", f=direct,
                                              refs=("P:stakes.away",)) or "")
    assert why("Liverpool tiene 10 puntos de margen sobre el descenso directo.", f=direct, refs=("P:stakes.away",)) is None


def test_a_record_of_the_last_matches_is_checked_against_the_cited_results_ia330() -> None:
    """IA-330 (fifth v4 sample of 8-dic-2026): «ha ganado cuatro de sus últimos seis» of a side whose cited form is five results with
    three wins. The numbers check let it pass: a 4 and a 6 were somewhere in what it cited."""
    form = (F("P:form.home", "home", "form", side="home", team=MU, sequence="LWWWL", n=5, wins=3, draws=0, losses=2, ppg=1.8,
              goals_for=1.4, goals_against=1.0),
            F("P:xg.home", "home", "xg", side="home", team=MU, xg_for=1.4, xg_against=1.0, n=6),
            F("P:form.away", "away", "form", side="away", team=LIV, sequence="DWLLW", n=5, wins=2, draws=1, losses=2, ppg=1.4,
              goals_for=1.2, goals_against=1.2))
    results = tuple(F(f"P:result.away.{i}", "away", "result", side="away", team=LIV, order=i, opponent="Everton", venue="home",
                      competition="Premier League", goals_for=g, goals_against=a, outcome=o)
                    for i, (g, a, o) in enumerate(((2, 0, "W"), (0, 1, "L"), (1, 1, "D")), start=1))
    mu = ("P:form.home", "P:xg.home", "P:stakes.home")  # 5, 3, 2, 6 and the 4th place: every number is somewhere

    def why(text: str, lang: str = "es", refs: tuple[str, ...] = mu) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="home",
                                 inp=inp(version=BY_MODEL, facts=FACTS + form + results, news=()))

    assert "no cited result gives" in (why("Manchester United ha ganado cuatro de sus últimos seis partidos.") or "")
    assert "the cited results contradict" in (why("Manchester United ha ganado cuatro de sus últimos cinco partidos.") or "")
    assert why("Manchester United ha ganado tres de sus últimos cinco partidos.") is None
    assert why("Manchester United ha ganado tres de sus últimos cuatro partidos.") is None  # WWWL: the last four, oldest first
    assert "the cited results contradict" in (why("Manchester United have won four of their last five.", "en") or "")
    assert why("Manchester United have lost two of their last five.", "en") is None
    at_home = "Manchester United ha ganado cuatro de sus últimos seis partidos en casa."
    assert un._record_problem(un.fold(at_home), "es", list(form)) is None  # at home: not IA-330's to judge, the form has every ground
    assert "tells a record at home of the home side" in (why(at_home) or "")  # IA-384: only a cited record at home can hold it
    away = tuple(f"P:result.away.{i}" for i in (1, 2, 3))
    assert why("Liverpool suma una victoria en sus últimos tres partidos.", refs=away) is None
    assert "the cited results contradict" in (why("Liverpool suma dos victorias en sus últimos tres partidos.", refs=away) or "")

def test_the_last_place_leading_and_level_with_the_top_ia331() -> None:
    """IA-331 (fifth places LAB of 9-dic-2026): «El local ocupa la última posición de la tabla» of a 21st of 24, «Hednesford Town lidera su
    zona de playoff de ascenso en la cuarta posición», «Polessya llega igualado en puntos con la cabeza de la tabla» of a leader one
    point clear."""
    facts = (F("P:stakes.home", "home", "stakes_zone", side="home", team=MU, rank=4, zone="promotion", place="playoff"),
             F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=1, zone="title"),
             F("P:stakes.away.d", "away", "stakes_gap_down", side="away", team=LIV, gap=1, zone="europe"))
    level = (F("P:stakes.away", "away", "stakes_gap_down", side="away", team=LIV, gap=0, zone="europe"),)

    def why(text: str, lang: str = "es", f: tuple[Any, ...] = facts, refs: tuple[str, ...] = ("P:stakes.home", "P:stakes.away")) -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="summary", inp=inp(version=BY_MODEL, facts=f, news=()))

    assert "a position no cited fact gives" in (why("Manchester United ocupa la última posición de la tabla.") or "")
    assert "a position no cited fact gives" in (why("Manchester United sit bottom of the table.", "en") or "")
    assert why("En último lugar, Manchester United es cuarto.") is None  # «lastly»
    assert "puts a team first" in (why("Manchester United lidera su zona de playoff de ascenso en la cuarta posición.",
                                       refs=("P:stakes.home",)) or "")
    assert why("Liverpool lidera la tabla y Manchester United es cuarto.") is None
    assert why("Liverpool lead the table.", "en") is None
    assert "puts a team first" in (why("Manchester United lead the table.", "en", refs=("P:stakes.home",)) or "")
    assert why("Manchester United recibe al Liverpool, en un duelo entre el líder de la tabla y el cuarto.") is None  # Liverpool leads
    # a player: not judged as a team's place - and no fact tells who leads a scorers' list (IA-349)
    assert "top scorer" in (why("El delantero de Manchester United lidera la tabla de goleadores.") or "")
    assert why("El delantero de Manchester United lidera la tabla de asistencias.") is None
    assert "level on points with the top" in (why("Liverpool llega igualado en puntos con la cabeza de la tabla.",
                                                  refs=("P:stakes.away", "P:stakes.away.d")) or "")
    assert why("Liverpool llega igualado en puntos con la cabeza de la tabla.", f=facts[:2] + level,
               refs=("P:stakes.away",)) is None


def test_a_meeting_of_two_years_or_more_is_told_in_years_ia306() -> None:
    """IA-306 (v4 sample for the owner, 6-dic-2026): «el último enfrentamiento fue hace 84 meses». Both chronicles tell it in whole years
    («hace 7 años», «hace más de 2 años»); the check allows the years of a cited meeting and nothing else."""
    assert un.tidy("Fue hace 84 meses, antes hace 30 meses y hace 13 meses.", "es") \
        == "Fue hace 7 años, antes hace más de 2 años y hace 13 meses."
    assert un.tidy("It was 24 months ago.", "en") == "It was 2 years ago."
    assert un.tidy("También no juega Sidibe, y Le Mans también no cuenta con él.", "es") \
        == "Tampoco juega Sidibe, y Le Mans tampoco cuenta con él."
    assert un.tidy("Also not Sidibe, también no, 1.67 goals.", "en") == "Also not Sidibe, también no, 1.67 goals.", "only Spanish"
    assert un.tidy("Media de 1.67 goles a favor y 2.00.", "es") == "Media de 1,67 goles a favor y 2,00."
    # IA-325: a meeting of this month, and the months at the start of a sentence
    assert un.tidy("El último duelo, hace 0 meses, terminó 2-1.", "es") == "El último duelo, hace menos de un mes, terminó 2-1."
    assert un.tidy("The last meeting, 0 months ago, ended 2-1.", "en") == "The last meeting, less than a month ago, ended 2-1."
    assert un.tidy("Hace 30 meses empataron; hace 10 meses ganó.", "es") == "Hace más de 2 años empataron; hace 10 meses ganó."
    assert un.tidy("It ended 1-1 10 months ago.", "en") == "It ended 1-1 10 months ago."
    assert un.tidy("El último duelo, hace cero meses, terminó 2-1; el anterior, hace 1 meses, 0-0.", "es") == \
        "El último duelo, hace menos de un mes, terminó 2-1; el anterior, hace 1 mes, 0-0."
    assert un.tidy("The last meeting, zero months ago, ended 2-1; the one before, 1 months ago, 0-0.", "en") == \
        "The last meeting, less than a month ago, ended 2-1; the one before, 1 month ago, 0-0."
    old = (*[f for f in FACTS if f.ref != "P:h2h.meeting.1"],
           F("P:h2h.meeting.1", "h2h", "h2h_meeting", home=MU, away=LIV, goals_home=3, goals_away=0, winner="home", months_ago=84,
             competition="Premier League"))

    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:h2h.meeting.1"]), lang=lang, section="h2h", inp=inp(facts=old))

    assert why("Manchester United ganó 3-0 hace 7 años en la Premier League.") is None
    assert why("Manchester United won 3-0 more than 7 years ago.", lang="en") is None
    assert "numbers not in what it cites" in (why("Manchester United ganó 3-0 hace 8 años.") or "")

    def s(text: str) -> un.SentenceOut:
        return un.SentenceOut(text=text, refs=["P:h2h.meeting.1"])

    empty: dict[str, list[un.SentenceOut]] = {k: [] for k in un.SECTIONS}
    out = un.NarrativeOut(es=un.LanguageOut(**{**empty, "h2h": [s("Fue hace 84 meses.")]}),
                          en=un.LanguageOut(**{**empty, "h2h": [s("It was 84 months ago.")]}))
    fixed = un.normalize_v3(out)
    assert (fixed.es.h2h[0].text, fixed.en.h2h[0].text) == ("Fue hace 7 años.", "It was 7 years ago.")
    told = un.TABLE_TOLD_BY_MODEL  # what a model that tells the table is told (no version since IA-355)
    assert "BELOW the zone above it" in told["stakes_gap_up"] and "ABOVE the zone below it" in told["stakes_gap_down"]


def test_a_parameter_name_is_never_told_to_a_reader_ia311() -> None:
    """IA-311 (third v4 sample for the owner, 6-dic-2026): «Plaza Amador llega con cinco victorias, con un ppg de 2,5»."""
    def why(text: str, lang: str = "es") -> str | None:
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:form.home"]), lang=lang, section="home", inp=inp())

    assert "only the system says" in (why("Manchester United llega con 3 victorias, con un ppg de 2,0.") or "")
    assert "only the system says" in (why("Manchester United arrive with a PPG of 2.0.", lang="en") or "")
    assert why("Manchester United suma 2,0 puntos por partido en sus últimos 5.") is None


def test_a_chronicle_whose_only_risk_is_a_run_already_told_keeps_without_risks_ia319() -> None:
    """IA-319 (7 days to 7-dic-2026): 19 v3 chronicles refused only for an empty risks paragraph, all of them with a winless run as the
    story's only risk, told in its side's paragraph. Kept without the risks paragraph; refused as before when there is anything else to
    tell among the risks, or when the run is told nowhere."""
    run = F("P:streak.home", "home", "streak_winless", side="home", team=MU, n=5)
    facts = (*[f for f in FACTS if f.code not in ("absence", "key_absences")], run)
    story_in = inp(facts=facts, news=(), caps={"summary": 2, "home": 4, "away": 4, "h2h": 2, "risks": 3})
    data = good()
    data["news"] = []
    for lang, text in (("es", "Manchester United lleva 5 partidos sin ganar."), ("en", "Manchester United are 5 matches without a win.")):
        data[lang]["home"] = [data[lang]["home"][0], S(text, "P:streak.home")]
        data[lang]["away"] = data[lang]["away"][:1]
        data[lang]["risks"] = []
    out = un.NarrativeOut.model_validate(data)
    refused = un.validate(out, story_in)
    assert {p.where for p in refused.problems} == {"es.risks", "en.risks"}, [p.as_json() for p in refused.problems]
    kept = un.salvage(out, story_in, refused)
    assert kept.ok and kept.content is not None, [p.as_json() for p in kept.problems]
    assert [s["key"] for s in kept.content["es"]] == ["summary", "home", "away", "h2h"], "the chronicle without its risks paragraph"
    assert any("taken out (IA-264): empty" in p.why for p in kept.dropped)
    untold = un.NarrativeOut.model_validate({**data, "es": {**data["es"], "home": data["es"]["home"][:1]},
                                             "en": {**data["en"], "home": data["en"]["home"][:1]}})
    assert not un.salvage(untold, story_in, un.validate(untold, story_in)).ok, "the run told nowhere: still refused"
    rumour = replace(story_in, news=(news(103, "RUMOR", RUMOUR),))
    assert not un.salvage(out, rumour, un.validate(out, rumour)).ok, "a rumour to tell among the risks: still refused"


def test_a_chronicle_whose_faults_are_all_in_its_head_to_head_keeps_without_it_ia361() -> None:
    """IA-361 (C-11, 6 to 13-dic-2026): 12 of the 45 matches left with no chronicle by a refusal had faults in the head-to-head, and for 5
    they were the only ones - both of its sentences refused, so the paragraph was left with none. The readers' chronicle (``V3``) is
    judged without it; a chronicle already shown keeps its own rule (IA-340) and the v4 is not touched."""
    def keep(data: dict[str, Any], **flags: Any) -> tuple[un.Verdict, un.Verdict]:
        out = un.NarrativeOut.model_validate(data)
        refused = un.validate(out, inp())
        opts: dict[str, Any] = {"trim_over": un.V3.trim_over, "whole_h2h": un.V3.whole_h2h} | flags  # IA-422 (mypy 2.5)
        return refused, un.salvage(out, inp(), refused, **opts)

    assert un.V3.whole_h2h and not un.Spec("v", "s", {}, un.NarrativeOut, un.SECTIONS).whole_h2h, "the readers' chronicle only"
    data = good()
    set_text(data, "es", "h2h", 0, "Es seguro que el cara a cara favorece al Liverpool.", ["P:h2h"])  # a forbidden word, in Spanish only
    set_text(data, "en", "h2h", 1, "The last meeting, 8 months ago, was won by Liverpool 1-3.", ["P:h2h.meeting.1"])  # another score
    refused, kept = keep(data)
    assert {p.where.split("[")[0].removeprefix("es.").removeprefix("en.") for p in refused.problems} == {"h2h"}, \
        [p.as_json() for p in refused.problems]
    assert kept.ok and kept.content is not None, [p.as_json() for p in kept.problems]
    whole = verdict(good()).content
    assert whole is not None
    for lang in ("es", "en"):
        assert [s["key"] for s in kept.content[lang]] == ["summary", "home", "away", "risks"], "the chronicle without its head-to-head"
        assert list(kept.content[lang]) == [s for s in whole[lang] if s["key"] != "h2h"], "every other sentence kept as it was"
    assert any("taken out (IA-361)" in p.why for p in kept.dropped), "what was dropped is recorded"
    assert not keep(data, whole_h2h=False)[1].ok, "without the flag (a chronicle already shown, the v4) nothing changes here"
    # left empty, or longer in one language than in the other: the same
    for es, en in (([], []), ([], data["en"]["h2h"]), (good()["es"]["h2h"], good()["en"]["h2h"][:1])):
        uneven = good()
        uneven["es"]["h2h"], uneven["en"]["h2h"] = es, en
        again = keep(uneven)[1]
        assert again.ok and again.content is not None and "h2h" not in [s["key"] for s in again.content["es"]], (es, en)
    # one sentence of it refused: only that one goes, as before (IA-264)
    one = good()
    set_text(one, "es", "h2h", 0, "Es seguro que el cara a cara favorece al Liverpool.", ["P:h2h"])
    kept = keep(one)[1]
    assert kept.ok and kept.content is not None and not any("IA-361" in p.why for p in kept.dropped)
    assert [len(s["sentences"]) for s in kept.content["es"] if s["key"] == "h2h"] == [1]
    # the one-in-three share still holds: the head-to-head's two sentences and two more are more than a third of eleven
    many = good()
    for section, i in (("h2h", 0), ("h2h", 1), ("home", 0), ("away", 0)):
        set_text(many, "es", section, i, "Es seguro que pasa algo en este partido.", many["es"][section][i]["refs"])
    assert not keep(many)[1].ok
    # a structural fault anywhere else is never salvaged, head-to-head or not
    broken = good()
    broken["en"]["home"] = broken["en"]["home"][:2]
    set_text(broken, "es", "h2h", 0, "Es seguro que el cara a cara favorece al Liverpool.", ["P:h2h"])
    set_text(broken, "es", "h2h", 1, "Es seguro que el Liverpool gana otra vez.", ["P:h2h.meeting.1"])
    assert not keep(broken)[1].ok
    # a side's paragraph left with no sentence: still refused
    no_away = good()
    for i in (0, 1):
        set_text(no_away, "es", "away", i, "Es seguro que el Liverpool gana fuera.", no_away["es"]["away"][i]["refs"])
    assert not keep(no_away)[1].ok


def test_todays_ground_told_before_tras_and_the_first_leg_after_it_ia442() -> None:
    """IA-442 (the v4 LAB sample of 17-dic-2026): «…el partido de vuelta de la eliminatoria, disputado en el campo de Colon Santa Fe tras el
    empate 1-1 de la ida» - the second leg was at Deportivo Madryn's ground; the first leg after «tras» made IA-423 read the ground as its."""
    def said(text: str, lang: str = "es") -> str:
        of = inp(news=(), home="Deportivo Madryn", away="Colon Santa Fe", competition="Primera Nacional", tie={"kind": "second_leg"},
                 facts=(F("P:fixture", "summary", "match_intro", competition="Primera Nacional", round="Final"),))
        return un._ground_problem(un.fold(text), lang, of, text) or ""

    assert "puts today's match at Colon Santa Fe's ground" in said(
        "Es la final de la Primera Nacional, el partido de vuelta de la eliminatoria, disputado en el campo de Colon Santa Fe tras el empate "
        "1-1 de la ida.")
    assert "puts today's match at Colon Santa Fe's ground" in said(
        "It is the final of the Primera Nacional, the second leg, played at Colon Santa Fe's ground after the 1-1 draw of the first leg.", "en")
    # the first leg's ground, told as the first leg's, stays
    assert said("La ida, disputada en el campo de Colon Santa Fe tras un largo parón, terminó 1-1.") == ""
    assert said("Es la vuelta de la final, tras el empate 1-1 de la ida en el campo de Colon Santa Fe.") == ""


def test_the_latest_meeting_told_with_another_meetings_score_ia443() -> None:
    """IA-443 (the v4 LAB sample of 17-dic-2026): «El último duelo, hace más de 2 años en la 2. Bundesliga, lo ganó el Elversberg 4-2 en su
    campo; hace 21 meses, Hamburger SV y Elversberg empataron 0-0 en Hamburgo» - the 4-2 is meeting 2; the latest is the 0-0."""
    meetings = (F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Hamburger SV", away="SV Elversberg", goals_home=0, goals_away=0,
                  winner="draw", home_was="away", months_ago=21, competition="2. Bundesliga"),
                F("P:h2h.meeting.2", "h2h", "h2h_meeting", home="SV Elversberg", away="Hamburger SV", goals_home=4, goals_away=2,
                  winner="home", home_was="home", months_ago=26, competition="2. Bundesliga"))
    refs = [f.ref for f in meetings]

    def said(text: str, lang: str = "es") -> str:
        return un._latest_meeting_problem(un.fold(text), lang, refs, meetings) or ""

    assert "the '4-2' of meeting 2" in said("El último duelo, hace más de 2 años en la 2. Bundesliga, lo ganó el Elversberg 4-2 en su campo; "
                                            "hace 21 meses, Hamburger SV y Elversberg empataron 0-0 en Hamburgo.")
    assert "the '4-2' of meeting 2" in said("The latest meeting, over two years ago, was a 4-2 Elversberg win at home; 21 months ago they "
                                            "drew 0-0 in Hamburg.", "en")
    assert said("El último duelo terminó 0-0 en Hamburgo hace 21 meses; antes, el Elversberg ganó 4-2 en su campo.") == ""
    assert said("El más reciente terminó 0-0, y antes el Elversberg ganó 4-2 en su campo.") == "", "each score in its own clause"
    assert said("El último duelo fue hace 21 meses en Hamburgo, y antes el Elversberg ganó 4-2.") == "", "no score in the latest's clause"
    # the latest before another one, and the latest of a kind, are other claims (two readers' chronicles of 14 days)
    assert said("Empataron 0-0 en Hamburgo hace 21 meses, y el más reciente antes de ese, un 4-2, lo ganó el Elversberg.") == ""
    assert said("They drew 0-0 in Hamburg 21 months ago, and the most recent meeting before that was a 4-2 Elversberg win.", "en") == ""
    assert said("Empataron 0-0 en Hamburgo, y la victoria más reciente fue el 4-2 del Elversberg en su campo.") == ""
    assert said("They drew 0-0 in Hamburg; the most recent win was Elversberg's 4-2 at home.", "en") == ""


def test_the_opponent_of_a_next_match_that_no_fact_gives_ia444() -> None:
    """IA-444 (the v4 LAB sample of 17-dic-2026): «Morecambe jugará después en campo de Spennymoor Town en 7 días» - a next match says
    when, where and in which competition, never against whom."""
    nxt = F("P:schedule.home.next", "context", "next_match", side="home", team="Morecambe", competition="National League - North",
            days_after=7, home=False)
    result = F("P:results.home.2", "home", "result", side="home", team="Morecambe", opponent="Spennymoor Town", venue="away",
               goals_for=1, goals_against=0, outcome="W", competition="National League - North", order=2)
    of = inp(news=(), home="Morecambe", away="Harborough Town", competition="National League - North", facts=(nxt, result))

    def said(text: str, *cited: story.Fact) -> str:
        return un._next_opponent_problem(text, cited or (nxt,), of) or ""

    assert "names the opponent of a next match ('Spennymoor Town')" in said(
        "Morecambe jugará después en campo de Spennymoor Town en 7 días, mientras que Harborough Town recibirá a un rival en casa en 7 días.")
    assert "('Spennymoor Town')" in said("Morecambe's next match is away at Spennymoor Town in seven days.")
    assert said("Morecambe jugará su próximo partido como visitante dentro de 7 días, en la National League North.") == ""
    assert said("Morecambe, que ganó 1-0 en el campo de Spennymoor Town, jugará fuera dentro de 7 días.", nxt, result) == "", (
        "a side a cited result carries")
    assert un._next_opponent_problem("Morecambe ganó 1-0 en el campo de Spennymoor Town.", (result,), of) is None, "no next match cited"


def test_goals_let_in_or_scored_in_a_cited_result_are_that_results_ia445() -> None:
    """IA-445 (the v4 LAB sample of 17-dic-2026, 08:05 UTC): «El Torquay encajó dos goles en su última derrota ante el Dover…» of a 2-3 at
    home - Torquay scored two and let in three; «dos» is no checked quantity and 2 is the result's own goals for."""
    lost = F("P:results.home.1", "home", "result", side="home", team="Torquay", opponent="Dover", venue="home", goals_for=2,
             goals_against=3, outcome="L", competition="National League - South", order=1)
    scorer = F("P:dossier.players.home", "home", "top_scorer", side="home", team="Torquay", player="Aaron Jarvis", goals=6, minutes=812,
               matches=10)

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *(facts or (lost,)), home="Torquay", away="Tonbridge Angels")

    wrong = "of a result that is 2-3 against Dover"
    assert wrong in said("El Torquay encajó dos goles en su última derrota ante el Dover, así que su defensa es el otro punto a seguir.", "es")
    assert wrong in said("Torquay conceded two goals in their last defeat, against Dover, so their defence is the other thing to watch.", "en")
    assert wrong in said("El Torquay perdió 2-3 en casa ante el Dover, que le marcó dos goles.", "es"), "read from the Dover's side"
    assert wrong in said("Dover scored two goals at Torquay in a 2-3 home defeat.", "en")
    assert wrong in said("En su última derrota, ante el Dover, encajó dos goles.", "es"), "the Dover after «ante» is no subject"
    assert wrong in said("En su última derrota ante el Dover encajó dos goles.", "es")
    assert said("El Torquay perdió 2-3 en casa ante el Dover, donde marcó dos goles.", "es") == "", "the side's, after «donde»"
    assert said("Torquay lost 2-3 at home to Dover, scoring two goals.", "en") == ""
    assert said("El Torquay encajó tres goles en su última derrota ante el Dover.", "es") == ""
    assert said("El Torquay perdió 2-3 en casa ante el Dover, que le marcó tres goles.", "es") == ""
    assert said("Torquay scored two goals in their last defeat, against Dover.", "en") == ""
    assert said("Aaron Jarvis marcó dos goles en la derrota 2-3 ante el Dover.", "es", lost, scorer) == "", "a player's, not the result's"
    assert said("El Torquay encajó dos goles en sus últimos tres partidos.", "es") == "", "no result's"


def test_a_figure_tied_to_a_side_by_a_clause_on_its_name_ia446() -> None:
    """IA-446 (the v4 LAB sample of 17-dic-2026, 08:05 UTC): «…se enfrenta a un Crawley Town que ha encajado 1,33 por partido» - the
    1,33 is York's own goals against; Crawley's are 1,0. IA-433 read only «de / del / por» after the figure."""
    york = F("P:form.home", "home", "form", side="home", team="York", sequence="WDLWWL", n=6, ppg=1.67, goals_for=2.17,
             goals_against=1.33, wins=3, draws=1, losses=2)
    crawley = F("P:form.away", "away", "form", side="away", team="Crawley Town", sequence="WDDLWD", n=6, ppg=1.5, goals_for=1.0,
                goals_against=1.0, wins=2, draws=3, losses=1)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, york, crawley, home="York", away="Crawley Town", section="risks")

    wrong = "ties a figure of the home side (1"
    assert wrong in said("Conviene observar cómo el ataque de York, que marcó 2,17 goles por partido en sus últimos seis, se enfrenta a un "
                         "Crawley Town que ha encajado 1,33 por partido en el mismo periodo.", "es")
    assert wrong in said("It is worth watching how York's attack, which scored 2.17 goals per game in its last six, fares against a "
                         "Crawley Town side that has conceded 1.33 per game over the same stretch.", "en")
    assert wrong in said("La defensa del Crawley Town, que ha recibido 1,33 por partido, se medirá con York.", "es")
    assert said("Conviene observar cómo el ataque de York, que marcó 2,17 goles por partido en sus últimos seis, se enfrenta a un "
                "Crawley Town que ha encajado 1,00 por partido en el mismo periodo.", "es") == "", "Crawley's own"
    assert said("York's attack faces Crawley Town, who have conceded 1.00 per game.", "en") == ""


def test_a_possessive_after_a_preposition_that_opens_the_sentence_ia447() -> None:
    """IA-447 (the v4 LAB sample of 17-dic-2026, 08:05 UTC): Maccabi Netanya - Beitar Jerusalem's form paragraph opened with «En sus
    últimos 5 partidos en casa…» of Maccabi Netanya right after «Beitar Jerusalem es 5.º», and told Beitar's «En sus últimos 4 partidos
    como visitante…» right after a sentence that named Maccabi Netanya."""
    def problems(data: dict[str, Any], code: str) -> list[str]:
        return [p.where for p in un.validate(un.NarrativeOut.model_validate(data), inp()).problems if f"({code})" in p.why]

    data = good()  # its head-to-head ends naming Liverpool: «…lo ganó el Liverpool por 1-2 como visitante»
    data["es"]["risks"][0] = S("En sus últimos 5 partidos ha ganado 3, empatado 1 y perdido 1.", "P:form.home")
    data["en"]["risks"][0] = S("In their last 5 matches they have won 3, drawn 1 and lost 1.", "P:form.home")
    assert problems(data, "IA-434") == ["es.risks[0]", "en.risks[0]"]
    data["es"]["risks"][0] = S("En sus últimos 5 partidos, el Manchester United ha ganado 3, empatado 1 y perdido 1.", "P:form.home")
    data["en"]["risks"][0] = S("In their last 5 matches, Manchester United have won 3, drawn 1 and lost 1.", "P:form.home")
    assert problems(data, "IA-434") == [], "it names its own side"
    data = good()  # «…pueden pesar en el Liverpool», then Manchester United's record
    data["es"]["risks"][1] = S("En sus últimos 5 partidos ha ganado 3, empatado 1 y perdido 1.", "P:form.home")
    data["en"]["risks"][1] = S("In their last 5 matches they have won 3, drawn 1 and lost 1.", "P:form.home")
    assert problems(data, "IA-423") == ["es.risks[1]", "en.risks[1]"]
    data["es"]["risks"][1] = S("En sus últimos 5 partidos el Liverpool no ha perdido.", "P:form.away")
    data["en"]["risks"][1] = S("In their last 5 matches Liverpool have not lost.", "P:form.away")
    assert problems(data, "IA-423") == []


def test_one_match_told_as_the_last_one_ia448() -> None:
    """IA-448 (the v4 LAB samples of 16 and 17-dic-2026): «En sus últimos 1 enfrentamientos…» - one match told as «the last N»."""
    h2h = F("P:h2h", "h2h", "h2h", n=1, home="York", home_wins=1, draws=0, away="Crawley Town", away_wins=0)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, h2h, home="York", away="Crawley Town", section="h2h")

    assert "tells one match as the last 1" in said("En sus últimos 1 enfrentamientos, York ganó 1.", "es")
    assert "tells one match as the last 1" in said("In their last 1 meetings, York won 1.", "en")
    assert "last 1" not in said("En el único enfrentamiento entre los dos, ganó York.", "es")
    assert "last 1" not in said("In their only meeting, York won.", "en")


def test_the_spanish_v_among_the_forms_letters_ia449() -> None:
    """IA-449 (the v4 LAB sample of 17-dic-2026, 09:45 UTC): «una secuencia de GVVDVV» of a form LWWLWW and «EDDEVE» of LDDLWD passed:
    the letters IA-436 refuses lacked the «V» of «victoria»."""
    form = F("P:form.home", "home", "form", side="home", team="Cleethorpes Town", sequence="LWWLWW", n=6, ppg=2.0, goals_for=2.33,
             goals_against=1.33, wins=4, draws=0, losses=2)

    def said(text: str) -> str:
        return _said(text, "es", form, home="Cleethorpes Town", away="Leek Town")

    assert "shows the form's code letters ('GVVDVV')" in said(
        "En sus últimos seis partidos, Cleethorpes Town suma una secuencia de GVVDVV, con cuatro victorias y dos derrotas.")
    assert "shows the form's code letters ('V, V, D')" in said("Cleethorpes Town suma V, V, D en sus últimos tres partidos.")
    assert "code letters" not in said("En sus últimos seis partidos, Cleethorpes Town suma cuatro victorias y dos derrotas.")
    vvv = F("P:form.home", "home", "form", side="home", team="VVV Venlo", sequence="WWLDWW", n=6, ppg=2.17, goals_for=1.5,
            goals_against=0.83, wins=4, draws=1, losses=1)
    assert "code letters" not in _said("El VVV ha ganado cuatro de sus últimos seis partidos.", "es", vvv, home="VVV Venlo",
                                       away="Den Bosch"), "a word of a name: VVV Venlo"
    assert "code letters" not in _said("Las alineaciones probables de Feyenoord y de GVVV son rumores sin confirmar.", "es", vvv,
                                       home="Feyenoord", away="GVVV Veenendaal"), "a word of a name: GVVV Veenendaal"


def test_a_figure_tied_to_the_opponent_with_no_name_ia450() -> None:
    """IA-450 (the v4 LAB sample of 17-dic-2026, 09:45 UTC): «…Ironi Tiberias… frente a una defensa que ha encajado 1,33 por encuentro»
    - the defence is Ironi Kiryat Shmona's (0,83); the 1,33 is Ironi Tiberias's own goals against."""
    home = F("P:form.home", "home", "form", side="home", team="Ironi Tiberias", sequence="DDDWLD", n=6, ppg=1.17, goals_for=1.17,
             goals_against=1.33, wins=1, draws=4, losses=1)
    away = F("P:form.away", "away", "form", side="away", team="Ironi Kiryat Shmona", sequence="DWLLDD", n=6, ppg=1.0, goals_for=0.67,
             goals_against=0.83, wins=1, draws=3, losses=2)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, home, away, home="Ironi Tiberias", away="Ironi Kiryat Shmona", section="risks")

    wrong = "ties a figure of the home side (1"
    assert wrong in said("Conviene observar si Ironi Tiberias mantiene su producción ofensiva de 1,17 goles por partido frente a una "
                         "defensa que ha encajado 1,33 por encuentro.", "es")
    assert wrong in said("It is worth watching whether Ironi Tiberias keep scoring 1.17 goals per game against a defence that has "
                         "conceded 1.33 per match.", "en")
    assert said("Conviene observar si Ironi Tiberias mantiene su producción ofensiva de 1,17 goles por partido frente a una defensa que "
                "ha encajado 0,83 por encuentro.", "es") == "", "Ironi Kiryat Shmona's own"


def test_a_player_told_absent_whom_nothing_cited_gives_ia451() -> None:
    """IA-451 (the v4 LAB sample of 17-dic-2026, 09:45 UTC): «…si el Trabzonspor puede sobrellevar la ausencia de Mohamed Salah, que ha
    marcado 4 goles en 9 partidos recientes» - it cites his goals; no fact gives him out and the news that do are rumours."""
    scorer = F("P:dossier.players.away", "away", "top_scorer", side="away", team="Trabzonspor", player="Mohamed Salah", goals=4,
               minutes=723, matches=9)
    out = F("P:absences.away.1", "away", "absence", side="away", team="Trabzonspor", player="Fabinho", status="out", reason="Injury",
            kind="injury", key=True)
    rumour = news(201, "RUMOR", "Según Fanatik, Mohamed Salah no viajará a Belgrado por una lesión.", source="Fanatik")
    of = inp(news=(rumour,), home="FK Crvena Zvezda", away="Trabzonspor", competition="UEFA Europa Conference League", facts=(scorer, out))

    def said(text: str, lang: str, *refs: str) -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="risks", inp=of) or ""

    wrong = "tells the absence of 'Mohamed Salah'"
    assert wrong in said("Los puntos a seguir son si el Trabzonspor puede sobrellevar la ausencia de Mohamed Salah, que ha marcado 4 "
                         "goles en 9 partidos recientes.", "es", "P:dossier.players.away")
    assert wrong in said("The key is whether Trabzonspor can cope with the absence of Mohamed Salah, who has scored 4 goals in 9 recent "
                         "matches.", "en", "P:dossier.players.away")
    assert wrong in said("Trabzonspor will feel Salah's absence.", "en", "P:dossier.players.away")
    assert "absence of" not in said("La baja de Fabinho pesa en el Trabzonspor.", "es", "P:absences.away.1")
    assert "absence of" not in said("Según Fanatik, un rumor sin confirmar, la ausencia de Mohamed Salah pesaría en el Trabzonspor.", "es",
                                    "E:201"), "a cited news item: the news checks judge it"


def test_a_figure_of_the_side_that_scorers_of_both_sides_face_ia452() -> None:
    """IA-452 (the v4 LAB sample of 17-dic-2026, 10:45 UTC): «Conviene observar cómo Ștefan Baiaram y A. Cornelius, los dos goleadores
    recientes, se enfrentan a un equipo que ha encajado 1,67 goles por partido en sus últimos seis» - the 1,67 is FC Copenhagen's own
    goals against and A. Cornelius plays for it; the side he faces, Universitatea Craiova, concede 1,17."""
    home = F("P:form.home", "home", "form", side="home", team="Universitatea Craiova", sequence="DWLWWW", n=6, ppg=2.17, goals_for=2.17,
             goals_against=1.17, wins=4, draws=1, losses=1)
    away = F("P:form.away", "away", "form", side="away", team="FC Copenhagen", sequence="LDLDDL", n=6, ppg=0.5, goals_for=0.5,
             goals_against=1.67, wins=0, draws=3, losses=3)
    baiaram = F("P:dossier.players.home", "home", "top_scorer", side="home", team="Universitatea Craiova", player="Ștefan Baiaram",
                goals=4, minutes=530, matches=8)
    cornelius = F("P:dossier.players.away", "away", "top_scorer", side="away", team="FC Copenhagen", player="A. Cornelius", goals=2,
                  minutes=418, matches=6)
    of = inp(news=(), home="Universitatea Craiova", away="FC Copenhagen", competition="UEFA Europa Conference League",
             facts=(home, away, baiaram, cornelius))

    def said(text: str, lang: str, *refs: str) -> str:
        return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="risks", inp=of) or ""

    both = "to the side that scorers of both sides face"
    assert both in said("Conviene observar cómo Ștefan Baiaram y A. Cornelius, los dos goleadores recientes, se enfrentan a un equipo "
                        "que ha encajado 1,67 goles por partido en sus últimos seis.", "es",
                        "P:dossier.players.home", "P:dossier.players.away", "P:form.away")
    assert both in said("It is worth watching how Ștefan Baiaram and A. Cornelius, the two recent scorers, face a side that has "
                        "conceded 1.67 goals per game in its last six.", "en",
                        "P:dossier.players.home", "P:dossier.players.away", "P:form.away")
    one = "ties a figure of the home side (1,17"
    assert one in said("Ștefan Baiaram, con 4 goles en 8 partidos recientes, se enfrenta a una defensa que ha encajado 1,17 goles por "
                       "partido.", "es", "P:dossier.players.home", "P:form.home"), "Baiaram faces Copenhagen, not his own side"
    assert said("Ștefan Baiaram, con 4 goles en 8 partidos recientes, se enfrenta a una defensa que ha encajado 1,67 goles por partido.",
                "es", "P:dossier.players.home", "P:form.away") == "", "FC Copenhagen's own: the side he faces"
    level = F("P:form.away", "away", "form", side="away", team="FC Copenhagen", sequence="LDLDDL", n=6, ppg=0.5, goals_for=0.5,
              goals_against=1.17, wins=0, draws=3, losses=3)
    of = inp(news=(), home="Universitatea Craiova", away="FC Copenhagen", competition="UEFA Europa Conference League",
             facts=(home, level, baiaram, cornelius))
    assert said("Conviene observar cómo Ștefan Baiaram y A. Cornelius, los dos goleadores recientes, se enfrentan a un equipo que ha "
                "encajado 1,17 goles por partido en sus últimos seis.", "es",
                "P:dossier.players.home", "P:dossier.players.away", "P:form.away") == "", "both sides concede 1,17"


def test_the_last_one_in_the_singular_and_before_the_numbers_ia453() -> None:
    """IA-453: «En su último 1 enfrentamiento», "In their last 1 meeting" (the 13th v4 LAB sample) - and read before the numbers, so the
    model is told why («numbers not in what it cites: 1» told it nothing)."""
    meeting = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Bengaluru", away="East Bengal II", goals_home=3, goals_away=3,
                winner="draw", home_was="away", months_ago=8, competition="Indian Super League", after_extra_time=None)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, meeting, home="Bengaluru", away="East Bengal II", section="h2h")

    wrong = "tells one match as the last 1"
    assert wrong in said("In their last 1 meeting, which ended 3-3 at East Bengal II's ground 8 months ago, neither side won.", "en")
    assert wrong in said("En su último 1 enfrentamiento, empataron 3-3 en el campo de East Bengal II hace 8 meses.", "es")
    assert wrong in said("En sus últimos 1 enfrentamientos, el único encuentro reciente fue un empate 3-3 en el campo de East Bengal II "
                         "hace 8 meses.", "es"), "told why, not «numbers not in what it cites: 1»"
    assert said("El único enfrentamiento entre ambos, hace 8 meses en la Indian Super League, terminó 3-3 en el campo de East Bengal "
                "II.", "es") == ""


def test_todays_opponent_named_as_the_opponent_of_a_next_match_ia454() -> None:
    """IA-454 (the 13th v4 LAB sample, 17-dic-2026): «Después, Bursaspor jugará como visitante ante Ümraniyespor en la Türkiye Kupasi
    dentro de 4 días…» - both next matches are away; the calendar never says against whom."""
    home = F("P:schedule.home.next", "context", "next_match", side="home", team="Bursaspor", competition="Türkiye Kupasi", days_after=4,
             home=False)
    away = F("P:schedule.away.next", "context", "next_match", side="away", team="Ümraniyespor", competition="Türkiye Kupasi",
             days_after=4, home=False)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, home, away, home="Bursaspor", away="Ümraniyespor", section="context")

    wrong = "as the opponent of a next match"
    assert wrong in said("Después, Bursaspor jugará como visitante ante Ümraniyespor en la Türkiye Kupasi dentro de 4 días, y "
                         "Ümraniyespor también visitará en esa competición en 4 días.", "es")
    assert wrong in said("Bursaspor visitan después al Ümraniyespor cuatro días después de este partido.", "es")
    assert wrong in said("Next, Bursaspor will play away against Ümraniyespor in the Türkiye Kupasi in 4 days.", "en")
    assert said("Bursaspor juega después en la Türkiye Kupasi, dentro de 4 días y como visitante, y Ümraniyespor también visitará en esa "
                "competición en 4 días.", "es") == ""
    assert said("Tras recibir hoy a Ümraniyespor, Bursaspor jugará como visitante en la Türkiye Kupasi dentro de 4 días.", "es") == ""
    assert said("After hosting Ümraniyespor today, Bursaspor play away in the Türkiye Kupasi in 4 days.", "en") == ""


def test_the_away_side_called_todays_host_ia455() -> None:
    """IA-455 (the 13th v4 LAB sample, 17-dic-2026): «Es la vuelta de la final de la Copa Colombia, con América de Cali como anfitrión
    tras ganar la ida 1-0 en su estadio» - Once Caldas hosts the second leg."""
    intro = F("P:fixture", "context", "match_intro", competition="Copa Colombia", round="Final", neutral=None)
    leg = F("P:dossier.context.second_leg", "context", "first_leg", home_goals=0, away_goals=1)
    of = replace(inp(news=(), home="Once Caldas", away="America de Cali", competition="Copa Colombia", facts=(intro, leg)),
                 tie={"kind": "second_leg", "round_size": 2})

    def said(text: str, lang: str) -> str:
        out = un.SentenceOut(text=text, refs=["P:fixture", "P:dossier.context.second_leg"])
        return un.check_sentence(out, lang=lang, section="context", inp=of) or ""

    wrong = "as today's host"
    assert wrong in said("Es la vuelta de la final de la Copa Colombia, con America de Cali como anfitrión tras ganar la ida 1-0 en su "
                         "estadio.", "es")
    assert wrong in said("It is the second leg of the Copa Colombia final, with America de Cali as hosts after winning the first leg 1-0 "
                         "at their ground.", "en")
    assert said("La ida la ganó America de Cali como anfitrión, 1-0.", "es") == "", "a past match"
    assert said("Once Caldas, como anfitrión, recibe a America de Cali en la vuelta de la final.", "es") == ""


def test_the_only_match_of_a_final_of_two_legs_ia456() -> None:
    """IA-456 (the 13th v4 LAB sample, 17-dic-2026): «La final se juega como partido de vuelta de la eliminatoria, y es el único partido
    de la final» of the second leg of the Primera Nacional's final (the first leg was 1-1)."""
    intro = F("P:fixture", "context", "match_intro", competition="Primera Nacional", round="Final", neutral=None)
    leg = F("P:dossier.context.second_leg", "context", "first_leg", home_goals=1, away_goals=1)

    def said(text: str, lang: str, kind: str) -> str:
        of = replace(inp(news=(), home="Deportivo Madryn", away="Colon Santa Fe", competition="Primera Nacional",
                         facts=(intro, leg) if kind == "second_leg" else (intro,)), tie={"kind": kind, "round_size": 2})
        return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture"]), lang=lang, section="context", inp=of) or ""

    wrong = "says the round is settled in one match"
    assert wrong in said("La final se juega como partido de vuelta de la eliminatoria, y es el único partido de la final.", "es",
                         "second_leg")
    assert wrong in said("It is the second leg and the only match of the final.", "en", "second_leg")
    assert said("Es el único partido de la final, en el campo de Deportivo Madryn.", "es", "single_match") == "", "a final of one match"


def test_a_result_told_as_frequent_of_both_sides_ia457() -> None:
    """IA-457 (the 13th v4 LAB sample, 17-dic-2026): «Ambos equipos han empatado con frecuencia recientemente…» of a Baladiyyat Al
    Mehalla with no draw in its last six."""
    home = F("P:form.home", "home", "form", side="home", team="Baladiyyat Al Mehalla", sequence="WLLWWL", n=6, wins=3, draws=0,
             losses=3, ppg=1.5, goals_for=0.67, goals_against=0.67)
    away = F("P:form.away", "away", "form", side="away", team="El Seka El Hadid", sequence="LLDDDW", n=6, wins=1, draws=3, losses=2,
             ppg=1.0, goals_for=0.83, goals_against=1.33)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, home, away, home="Baladiyyat Al Mehalla", away="El Seka El Hadid", section="closing")

    wrong = "tells both sides' draws as frequent"
    assert wrong in said("Ambos equipos han empatado con frecuencia recientemente, y sus promedios de 0,67 y 0,83 goles por partido "
                         "apuntan a un duelo cerrado.", "es")
    assert wrong in said("Both sides have drawn often recently.", "en")
    assert "as frequent" not in said("Ambos equipos han perdido con frecuencia en sus últimos seis partidos.", "es"), "three and two"


def test_a_figure_of_every_match_told_in_those_matches_of_a_ground_ia458() -> None:
    """IA-458 (the 13th v4 LAB sample, 17-dic-2026): «…el Egnatia ha empatado tres y perdido dos, sin victorias; sus goles esperados son
    1,36 a favor y 1,20 en contra por partido en esos cinco» - the expected goals are of its five matches with statistics, every ground."""
    record = F("P:dossier.teams.away", "away", "venue_record", side="away", team="Egnatia Rrogozhine", where="away", wins=0, draws=3,
               losses=2, n=5)
    xg = F("P:xg.away", "away", "xg", side="away", team="Egnatia Rrogozhine", xg_for=1.36, xg_against=1.2, n=5)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, record, xg, home="SC Braga", away="Egnatia Rrogozhine", section="form")

    wrong = "to the matches of its record at a ground"
    assert wrong in said("En sus últimos cinco partidos como visitante el Egnatia Rrogozhine ha empatado tres y perdido dos, sin victorias; "
                         "sus goles esperados son 1,36 a favor y 1,20 en contra por partido en esos cinco.", "es")
    assert wrong in said("In its last five away matches Egnatia Rrogozhine drew three and lost two; its expected goals are 1.36 for and 1.20 "
                         "against per match in those five.", "en")
    assert said("En sus últimos cinco partidos como visitante el Egnatia Rrogozhine ha empatado tres y perdido dos; sus goles esperados "
                "son 1,36 a favor y 1,20 en contra por partido en sus últimos cinco partidos con estadísticas.", "es") == ""


def test_a_run_told_by_its_noun_with_no_number_ia459() -> None:
    """IA-459 (the 13th v4 LAB sample, 17-dic-2026): «Dulwich Hamlet busca cortar su serie de derrotas…» - its last two were a draw and a
    defeat."""
    form = F("P:form.home", "home", "form", side="home", team="Dulwich Hamlet", sequence="LLDWDL", n=6, wins=1, draws=2, losses=3, ppg=0.83,
             goals_for=1.83, goals_against=2.33)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, form, home="Dulwich Hamlet", away="Ramsgate", section="closing")

    wrong = "tells a run of the last matches of the home side"
    assert wrong in said("Dulwich Hamlet busca cortar su serie de derrotas y mejorar su registro en casa.", "es")
    assert wrong in said("Dulwich Hamlet look to end their losing run.", "en")
    assert said("Dulwich Hamlet busca cortar su mala racha: una victoria en sus últimos seis partidos.", "es") == ""


def test_the_solidity_at_a_ground_that_took_it_to_a_run_ia460() -> None:
    """IA-460 (the 13th v4 LAB sample, 17-dic-2026): «…la solidez en casa que lo ha llevado a 10 partidos sin perder» of a Bursaspor whose
    ten unbeaten were of every ground (four at home)."""
    record = F("P:dossier.teams.home", "home", "venue_record", side="home", team="Bursaspor", where="home", wins=4, draws=0, losses=0, n=4)
    run = F("P:dossier.teams.home.streak", "home", "streak_unbeaten", side="home", team="Bursaspor", n=10)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, record, run, home="Bursaspor", away="Umraniyespor", section="closing")

    wrong = "tells a streak at home of the home side"
    assert wrong in said("Conviene observar si Bursaspor mantiene la solidez en casa que lo ha llevado a 10 partidos sin perder.", "es")
    assert wrong in said("Bursaspor's strength at home, which has taken them to 10 games unbeaten, is the point to watch.", "en")
    assert said("Bursaspor lleva 10 partidos sin perder y ha ganado sus últimos 4 partidos en casa.", "es") == ""


def test_a_figure_of_every_match_that_a_side_holds_at_a_ground_ia461() -> None:
    """IA-461 (the 13th v4 LAB sample, 17-dic-2026): «…reducir los 2,33 goles encajados por partido que acumula como local» - the 2,33 is
    Nyiregyhaza's figure of every match."""
    form = F("P:form.home", "home", "form", side="home", team="Nyiregyhaza", sequence="LDLLWL", n=6, wins=1, draws=1, losses=4, ppg=0.67,
             goals_for=1.83, goals_against=2.33)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, form, home="Nyiregyhaza", away="Vasas", section="closing")

    wrong = "tells a figure of every match (2"
    assert wrong in said("Conviene observar si Nyiregyhaza logra reducir los 2,33 goles encajados por partido que acumula como local.", "es")
    assert wrong in said("It is worth watching whether Nyiregyhaza can cut the 2.33 goals per match that they have conceded at home.", "en")
    assert said("Conviene observar si Nyiregyhaza logra reducir los 2,33 goles encajados por partido que acumula en sus últimos seis.",
                "es") == ""


def test_the_digits_of_a_cited_opponents_name_ia462() -> None:
    """IA-462 (the 13th v4 LAB sample, 17-dic-2026): a sentence of Grasshoppers' results was taken out for «numbers not in what it cites:
    1893» - the FC Basel 1893 it beat 2-1, named in other words than the provider's («el Basilea 1893»)."""
    result = F("P:results.home.3", "home", "result", side="home", team="Grasshoppers", opponent="FC Basel 1893", venue="home", goals_for=2,
               goals_against=1, outcome="W", order=3)
    assert _said("Antes, Grasshoppers ganó 2-1 en casa al Basilea 1893.", "es", result, home="Grasshoppers", away="FC Luzern",
                 section="form") == ""
    assert "numbers not in what it cites: 1894" in _said("Antes, Grasshoppers ganó 2-1 en casa al Basilea 1894.", "es", result,
                                                         home="Grasshoppers", away="FC Luzern", section="form")


def test_an_only_meeting_of_a_head_to_head_of_several_ia463() -> None:
    """IA-463 (the 14th v4 LAB sample, 17-dic-2026): «Su único enfrentamiento reciente fue el empate 1-1 en Colon Santa Fe, y antes Colon
    Santa Fe ganó 2-1 en Madryn hace 5 meses» of a head-to-head of five meetings."""
    h2h = F("P:h2h", "h2h", "h2h", n=5, home="Deportivo Madryn", home_wins=1, draws=2, away="Colon Santa Fe", away_wins=2)
    latest = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Deportivo Madryn", away="Colon Santa Fe", goals_home=1, goals_away=1,
               winner="draw", home_was="away", months_ago=1, competition="Primera Nacional")
    before = F("P:h2h.meeting.2", "h2h", "h2h_meeting", home="Deportivo Madryn", away="Colon Santa Fe", goals_home=1, goals_away=2,
               winner="away", home_was="home", months_ago=5, competition="Primera Nacional")

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *(facts or (h2h, latest, before)), home="Deportivo Madryn", away="Colon Santa Fe", section="h2h")

    wrong = "tells an only meeting of two sides whose head-to-head has 5"
    assert wrong in said("Su único enfrentamiento reciente fue el empate 1-1 en el campo de Colon Santa Fe, y antes Colon Santa Fe ganó "
                         "2-1 en el campo de Deportivo Madryn hace 5 meses.", "es")
    assert wrong in said("Their only recent meeting was a 1-1 draw at Colon Santa Fe.", "en")
    assert said("El único enfrentamiento de esta temporada terminó 1-1 en el campo de Colon Santa Fe.", "es") == "", "of the season"
    two = replace(h2h, params={**h2h.params, "n": 2, "home_wins": 0, "draws": 1, "away_wins": 1})
    assert said("Los dos únicos enfrentamientos registrados dan una victoria a Colon Santa Fe y un empate.", "es", two, latest, before) == ""
    one = replace(h2h, params={**h2h.params, "n": 1, "home_wins": 0, "draws": 1, "away_wins": 0})
    assert said("En el único duelo registrado entre ambos, empataron 1-1 en el campo de Colon Santa Fe.", "es", one, latest) == ""


def test_a_run_of_wins_or_defeats_told_with_its_count_before_it_ia464() -> None:
    """IA-464 (the 14th v4 LAB sample, 17-dic-2026): «…si Cheshunt logra cortar su racha de seis derrotas seguidas fuera de casa» of a
    Cheshunt that lost its last six, five of them away (its record away: 0-0-5 in five)."""
    record = F("P:dossier.teams.away", "away", "venue_record", side="away", team="Cheshunt", where="away", wins=0, draws=0, losses=5, n=5)
    form = _form_fact("away", "Cheshunt", "LLLLLL")

    def said(text: str, lang: str) -> str:
        return _said(text, lang, record, form, home="Maldon & Tiptree", away="Cheshunt", section="closing")

    wrong = "tells a streak away of the away side that no cited record of its matches there gives"
    assert wrong in said("Otro punto a seguir es si Cheshunt logra cortar su racha de seis derrotas seguidas fuera de casa.", "es")
    assert wrong in said("Another point is whether Cheshunt can end their run of six straight defeats away from home.", "en")
    assert said("Otro punto a seguir es si Cheshunt logra cortar su racha de cinco derrotas seguidas fuera de casa.", "es") == ""
    assert said("Another point is whether Cheshunt can end their run of five defeats in a row away from home.", "en") == ""


def test_a_figure_of_one_player_hung_on_two_ia465() -> None:
    """IA-465 (the 14th v4 LAB sample, 17-dic-2026): «Bernardo Vilar y B. Davis, con 4 goles en 8 partidos recientes, son las principales
    amenazas ofensivas a seguir» of a Bernardo Vilar with 2 goals in 7 and a B. Davis with 4 in 8."""
    vilar = F("P:dossier.players.home", "home", "top_scorer", side="home", team="Prachuap", player="Bernardo Vilar", goals=2, minutes=628,
              matches=7)
    davis = F("P:dossier.players.away", "away", "top_scorer", side="away", team="Uthai Thani", player="B. Davis", goals=4, minutes=693,
              matches=8)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, vilar, davis, home="Prachuap", away="Uthai Thani", section="closing")

    wrong = "hangs on two players a figure of one: 4 is b. davis's alone"
    assert wrong in said("Bernardo Vilar y B. Davis, con 4 goles en 8 partidos recientes, son las principales amenazas ofensivas a seguir.",
                         "es")
    assert wrong in said("Bernardo Vilar and B. Davis, with 4 goals in 8 recent matches, are the main attacking threats to watch.", "en")
    assert said("Bernardo Vilar y B. Davis, con 2 y 4 goles respectivamente, son las principales amenazas ofensivas a seguir.", "es") == ""
    assert said("Bernardo Vilar y B. Davis, con 2 y 4 goles en sus partidos recientes, son las amenazas a seguir.", "es") == "", "each its own"
    assert said("Bernardo Vilar y B. Davis, que ha marcado 4 goles en 8 partidos recientes, son las amenazas a seguir.", "es") == ""


def test_goals_over_the_last_matches_that_their_results_do_not_sum_to_ia466() -> None:
    """IA-466 (the 14th v4 LAB sample, 17-dic-2026, and v4's shadow chronicles): «Horoya llega con una derrota 0-3 en casa y solo un gol
    marcado en sus dos últimos partidos fuera de casa» of a Horoya whose last two away were 0-0 and 0-1; «Lorient have not scored more
    than one goal in their last six matches» of a Lorient with a 2-0 among its last three."""
    def result(side: str, team: str, order: int, opponent: str, venue: str, gf: int, ga: int) -> story.Fact:
        return F(f"P:results.{side}.{order}", side, "result", side=side, team=team, opponent=opponent, venue=venue, goals_for=gf,
                 goals_against=ga, outcome="W" if gf > ga else "D" if gf == ga else "L", order=order)

    horoya = (result("away", "Horoya", 1, "Pyramids FC", "home", 0, 3), result("away", "Horoya", 2, "Al Hilal Omdurman", "away", 0, 0),
              result("away", "Horoya", 3, "Al Merreikh", "away", 0, 1))

    def said(text: str, lang: str, *facts: story.Fact, home: str = "Maghreb Fes", away: str = "Horoya") -> str:
        return _said(text, lang, *(facts or horoya), home=home, away=away, section="closing")

    assert "tells 1 goal(s) scored over the away side's last 2 matches there, whose results give 0" in said(
        "Horoya llega con una derrota 0-3 en casa y solo un gol marcado en sus dos últimos partidos fuera de casa.", "es")
    assert said("Horoya llega con una derrota 0-3 en casa y solo un gol encajado en sus dos últimos partidos fuera de casa.", "es") == ""
    lorient = (result("away", "Lorient", 1, "Paris Saint Germain", "away", 0, 2), result("away", "Lorient", 2, "Rennes", "home", 1, 1),
               result("away", "Lorient", 3, "Le Havre", "away", 2, 0), _form_fact("away", "Lorient", "WLDWDL"))
    assert "tells at most 1 goal(s) scored in each of the away side's last 6 matches, and one of them has 2" in said(
        "Lorient have not scored more than one goal in their last six matches.", "en", *lorient, home="Strasbourg", away="Lorient")
    assert said("Lorient have not scored more than two goals in their last three matches.", "en", *lorient, home="Strasbourg",
                away="Lorient") == ""


def test_a_run_of_the_side_faced_with_only_one_side_named_ia467() -> None:
    """IA-467 (the LAB of IA-463, 17-dic-2026): «…frente a un equipo que no pierde en sus últimos tres partidos» of a Fagiano Okayama that
    lost 0-3 two matches before, in a sentence that names only Kyoto Sanga."""
    kyoto = _form_fact("home", "Kyoto Sanga", "WWLLLL")
    fagiano = _form_fact("away", "Fagiano Okayama", "WWDDLD")

    def said(text: str, lang: str) -> str:
        return _said(text, lang, kyoto, fagiano, home="Kyoto Sanga", away="Fagiano Okayama", section="closing")

    assert "of the last 3 that the cited results contradict" in said(
        "El partido medirá si Kyoto Sanga puede convertir su registro en casa en un resultado frente a un equipo que no pierde en sus "
        "últimos tres partidos.", "es")
    assert "the last 3" in said("The match will show whether Kyoto Sanga can turn their home record into a result against a side that "
                                "has not lost in their last three matches.", "en")
    assert said("El partido medirá si Kyoto Sanga puede ganar frente a un equipo que no gana en sus últimos tres partidos.", "es") == ""
    assert said("Kyoto Sanga, un equipo que no gana en sus últimos cuatro partidos, recibe a Fagiano Okayama.", "es") == "", "its own"
    assert said("Kyoto Sanga host a Fagiano side that has not won in six matches.", "en") == "", "a side named («a Vaduz side»)"


def test_more_meetings_told_than_the_head_to_head_has_ia468() -> None:
    """IA-468 (the LAB of IA-463, 17-dic-2026): «En sus últimos 3 enfrentamientos, Gyori ETO FC ganó 3-2…» of a head-to-head of ONE
    meeting (the 3 is «hace 3 meses»)."""
    h2h = F("P:h2h", "h2h", "h2h", n=1, home="Budapest Honved", home_wins=0, draws=0, away="Gyori ETO FC", away_wins=1)
    meeting = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Budapest Honved", away="Gyori ETO FC", goals_home=2, goals_away=3,
                winner="away", home_was="away", months_ago=3, competition="NB I")

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *(facts or (h2h, meeting)), home="Budapest Honved", away="Gyori ETO FC", section="h2h")

    wrong = "tells 3 meetings of a head-to-head of 1"
    assert wrong in said("En sus últimos 3 enfrentamientos, Gyori ETO FC ganó 3-2 en su propio campo a Budapest Honved, hace 3 meses en "
                         "la NB I.", "es")
    assert wrong in said("In their last 3 meetings, Gyori ETO FC beat Budapest Honved 3-2 at home 3 months ago in the NB I.", "en")
    assert said("En su último enfrentamiento, hace 3 meses en la NB I, Gyori ETO FC ganó 3-2 en su propio campo a Budapest Honved.",
                "es") == ""
    eight = replace(h2h, params={**h2h.params, "n": 8, "home_wins": 3, "draws": 2, "away_wins": 3})
    assert said("En sus últimos 8 enfrentamientos, Budapest Honved ha ganado 3, empatado 2 y perdido 3 ante Gyori ETO FC.", "es",
                eight) == ""


def test_a_figure_of_every_match_joined_to_a_record_at_a_ground_ia469() -> None:
    """IA-469 (the LAB of IA-463, 17-dic-2026): «…la solidez de ST Mirren en casa, con una sola victoria en sus últimos cinco partidos en
    casa y una media de 2,05 goles esperados en contra» - the 2,05 is of its ten matches with statistics, every ground."""
    record = F("P:dossier.teams.home", "home", "venue_record", side="home", team="ST Mirren", where="home", wins=1, draws=1, losses=3, n=5)
    xg = F("P:xg.home", "home", "xg", side="home", team="ST Mirren", xg_for=1.27, xg_against=2.05, n=10)

    def said(text: str, lang: str) -> str:
        return _said(text, lang, record, xg, home="ST Mirren", away="Falkirk", section="closing")

    wrong = "joined to the record at a ground before it"
    assert wrong in said("El partido pondrá a prueba la solidez de ST Mirren en casa, con una sola victoria en sus últimos cinco partidos "
                         "en casa y una media de 2,05 goles esperados en contra.", "es")
    assert wrong in said("The match will test ST Mirren at home, with one win in their last five home matches and an average of 2.05 "
                         "expected goals against.", "en")
    assert said("ST Mirren tiene una sola victoria en sus últimos cinco partidos en casa y una media de 2,05 goles esperados en contra en "
                "sus últimos 10 partidos con estadísticas.", "es") == "", "with its own count"
    assert _said("ST Mirren have not won in their last five matches, and they average 1.27 expected goals for and 2.05 against.", "en",
                 record, xg, _form_fact("home", "ST Mirren", "WLLDLL"), home="ST Mirren", away="Falkirk", section="closing") == "", \
        "no ground: the scan of 14 days"


def test_a_side_told_at_the_ground_where_it_does_not_play_today_ia470() -> None:
    """IA-470 (the v4 LAB sample of 17-dic-2026, 16:00 UTC): «…así que su defensa en casa será puesta a prueba…» of a Cove Rangers that
    plays away, «Hay que seguir la forma de Wimborne Town como visitante…» of a Wimborne Town at home. The story has each side's record
    at the ground it plays today only."""
    cove = (_form_fact("home", "East Fife", "WDLWW"), _form_fact("away", "Cove Rangers", "LLDLW"))

    def said(text: str, lang: str = "es", home: str = "East Fife", away: str = "Cove Rangers", *more: story.Fact) -> str:
        return _said(text, lang, *cove, *more, home=home, away=away, section="closing")

    wrong = "and the story has its record there only"
    assert wrong in said("Cove Rangers llega en mala forma, así que su defensa en casa será puesta a prueba.")
    assert "the away side's defensa at home" in said("Cove Rangers llega en mala forma, así que su defensa en casa será puesta a prueba.")
    assert wrong in said("Hay que seguir la forma de Cove Rangers en casa y la de East Fife.")
    assert wrong in said("Hay que seguir la solidez a domicilio de East Fife.")
    assert wrong in said("El rendimiento de East Fife como visitante ha sido irregular.")
    assert wrong in said("Cove Rangers' home form has been poor.", "en")
    assert wrong in said("East Fife's record on the road has been poor.", "en")
    assert wrong in said("East Fife's home form is not the same as their away form.", "en"), "Al-Ahli: their away form"
    # what the facts can give, or what is not a claim about one ground
    assert wrong not in said("Hay que seguir la forma de Cove Rangers como visitante y la solidez de East Fife en casa.")
    assert wrong not in said("La solidez en casa de East Fife será clave.")
    assert wrong not in said("Cove Rangers' away form and East Fife's home form decide it.", "en")
    assert wrong not in said("Su defensa en casa será puesta a prueba.", "es"), "nobody named: nothing judged"
    assert wrong not in said("Cove Rangers busca una racha de tres victorias fuera de casa.", "es"), "a count: IA-359's and IA-384's"
    assert wrong not in said("La forma de East Fife en casa y fuera es buena.", "es"), "both grounds"
    assert wrong not in said("East Fife's home and away form is good.", "en")
    assert wrong not in said("El rendimiento en casa del Cove Rangers fue malo cuando East Fife lo visitó.", "es"), "«en casa del X»"
    scored = "Los resultados de East Fife como visitante incluyen un 0-2 en Arbroath."
    assert un._other_ground_problem(un.fold(scored), "es", cove, inp(news=(), home="East Fife", away="Cove Rangers", facts=cove),
                                    scored) is None, "a result with its score"
    assert wrong not in said("The away side's form will be tested.", "en")
    away_loss = F("P:results.home.2", "home", "result", side="home", team="East Fife", opponent="Arbroath", venue="away", goals_for=1,
                  goals_against=3, outcome="L", competition="League Two", order=2)
    assert wrong not in said("El rendimiento de East Fife como visitante ha sido irregular, con una derrota ante Arbroath.", "es",
                             "East Fife", "Cove Rangers", away_loss), "the Celtic case of 14 days: its result away, told with it"
    assert wrong in said("El rendimiento de East Fife como visitante ha sido irregular.", "es", "East Fife", "Cove Rangers",
                         replace(away_loss, params={**away_loss.params, "venue": "home"})), "a result at home tells nothing away"
    neutral = F("P:fixture", "summary", "match_intro", competition="Scottish Cup", round="Final", neutral=True)
    assert wrong not in said("El rendimiento de East Fife como visitante ha sido irregular.", "es", "East Fife", "Cove Rangers", neutral), \
        "a neutral ground: neither side at home"


def test_a_meeting_told_as_a_win_or_a_defeat_of_its_host_or_its_visitor_ia471() -> None:
    """IA-471 (14 days of readers' chronicles): «El último duelo fue una victoria visitante del City por 0-3» of a 0-3 at Manchester City's
    ground, «una victoria local de Universitario por 2-1» of a 2-1 Universitario won away, "a 0-1 home defeat to Derby" of a 0-1 Derby won
    at home. ``goals_home``/``goals_away`` and ``winner`` are today's sides'; ``home_was`` is where today's home side played it."""
    def told(text: str, lang: str, *meetings: tuple[int, int, int, str, str | None], home: str = "Brentford",
             away: str = "Manchester City", more: tuple[story.Fact, ...] = ()) -> str | None:
        cited = [F(f"P:h2h.meeting.{i}", "h2h", "h2h_meeting", home=home, away=away, months_ago=m, goals_home=gh, goals_away=ga, winner=w,
                   home_was=hw, competition="Premier League") for i, (m, gh, ga, w, hw) in enumerate(meetings, 1)]
        return un._meeting_role_problem(un.fold(text), lang, [*cited, *more])

    at_city = (5, 0, 3, "away", "away")  # Brentford 0-3 City, at City's ground: the host won
    at_brentford = (17, 1, 2, "away", "home")  # Brentford 1-2 City, at Brentford: the visitor won
    wrong = "that its fact contradicts"
    assert wrong in (told("El último duelo fue una victoria visitante del City por 0-3.", "es", at_city) or "")
    assert "a win of its visitor" in (told("El último duelo fue una victoria visitante del City por 0-3.", "es", at_city) or "")
    assert wrong in (told("The last meeting was a 0-3 away win for City.", "en", at_city) or "")
    assert wrong in (told("Hace 17 meses, el City ganó 1-2 con una victoria local.", "es", at_city, at_brentford) or ""), "its 1-2"
    assert wrong in (told("El Brentford sufrió una derrota local por 0-3 hace 5 meses.", "es", at_city) or ""), "Brentford was away"
    universitario = (8, 2, 1, "home", "away")  # Universitario 2-1 away
    assert wrong in (told("El último cruce fue una victoria local de Universitario por 2-1.", "es", universitario, home="Universitario",
                          away="Cusco") or "")
    derby = (4, 0, 1, "away", "away")  # Bristol City 0-1 Derby, at Derby
    assert wrong in (told("Their latest meeting was a 0-1 home defeat to Derby.", "en", derby, home="Bristol City", away="Derby") or "")
    # what the facts show
    assert told("El último duelo fue una victoria local del City por 0-3.", "es", at_city) is None
    assert told("Hace 17 meses, el City logró una victoria visitante por 1-2.", "es", at_city, at_brentford) is None
    assert told("The last meeting was a 0-3 home win for City.", "en", at_city) is None
    assert told("Their latest meeting was a 0-1 home win for Derby.", "en", derby, home="Bristol City", away="Derby") is None
    assert told("Bristol City suffered a 0-1 away defeat at Derby.", "en", derby, home="Bristol City", away="Derby") is None
    assert told("El Dortmund sufrió una derrota local por 0-2 ante el Bayern.", "es", (3, 0, 2, "away", "home"), home="Dortmund",
                away="Bayern") is None
    assert told("Eastbourne logró una victoria visitante 1-0.", "es", (6, 1, 0, "home", "away"), home="Eastbourne", away="Dover") is None
    # not judged
    assert told("No hay ninguna victoria visitante en los últimos enfrentamientos.", "es", at_city) is None, "a role of no meeting"
    assert told("There have been no away wins in their meetings.", "en", at_city) is None
    assert told("El empate 1-1 fue una victoria moral del visitante actual.", "es", (5, 1, 1, "draw", "away")) is None, "a draw"
    assert told("La victoria visitante del City por 0-3 llegó tras una derrota con el Arsenal.", "es", at_city,
                more=(F("P:results.away.1", "away", "result", side="away", team="Manchester City", opponent="Arsenal"),)) is None, \
        "a sentence that cites a result is IA-336's"
    unknown = (5, 0, 3, "away", None)
    assert told("El último duelo fue una victoria visitante del City por 0-3.", "es", unknown) is None, "no ground known"
    # through the sentence's checks
    city = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Brentford", away="Manchester City", months_ago=5, goals_home=0, goals_away=3,
             winner="away", home_was="away", competition="Premier League")
    assert wrong in _said("El último duelo, hace 5 meses, fue una victoria visitante del Manchester City por 0-3.", "es", city,
                          home="Brentford", away="Manchester City", section="h2h")


def test_the_meetings_wins_counted_by_ground_ia473() -> None:
    """IA-473 (14 days of readers' chronicles): «…con tres empates y ninguna victoria visitante» of a head-to-head whose [away_wins] of 0
    are the wins of today's away side, not the wins of the visitors; «…siete victorias locales en los ocho enfrentamientos» of the seven
    wins of today's home side, wherever they were played."""
    count = F("P:h2h", "h2h", "h2h", n=8, home="Shakhtar", home_wins=5, draws=3, away="Kryvbas", away_wins=0)

    def meeting(i: int, gh: int, ga: int, winner: str, was: str) -> story.Fact:
        return F(f"P:h2h.meeting.{i}", "h2h", "h2h_meeting", home="Shakhtar", away="Kryvbas", goals_home=gh, goals_away=ga, winner=winner,
                 home_was=was, months_ago=3 * i, competition="Premier League")

    def said(text: str, lang: str, *facts: story.Fact) -> str:
        return _said(text, lang, *facts, home="Shakhtar", away="Kryvbas", section="h2h")

    wrong = "counts the meetings' wins by ground"
    assert wrong in said("Shakhtar ha ganado cinco de los ocho últimos enfrentamientos con Kryvbas, con tres empates y ninguna victoria "
                         "visitante.", "es", count)
    assert wrong in said("Shakhtar have won five of the last eight meetings with Kryvbas, with three draws and no away wins.", "en", count)
    assert wrong in said("Kryvbas no gana desde hace ocho enfrentamientos, sin empates ni victorias locales del Shakhtar.", "es", count), \
        "Shakhtar won five of them: where, no fact says"
    assert wrong in said("Shakhtar suma cinco victorias locales en los ocho últimos enfrentamientos con Kryvbas.", "es", count)
    assert wrong in said("Shakhtar have five home wins in the last eight meetings with Kryvbas.", "en", count)
    # the meetings it cites are what is counted, when they are all the count has
    three = replace(count, params={**count.params, "n": 3, "home_wins": 2, "draws": 1})
    m1, m2, m3 = meeting(1, 2, 0, "home", "home"), meeting(2, 1, 1, "draw", "away"), meeting(3, 3, 1, "home", "home")
    assert said("Shakhtar ha ganado dos de los tres últimos enfrentamientos con Kryvbas, con un empate y ninguna victoria visitante.", "es",
                three, m1, m2, m3) == "", "the three meetings: two home wins and a draw"
    assert said("Shakhtar ha ganado dos de los tres últimos enfrentamientos con Kryvbas, con dos victorias locales.", "es",
                three, m1, m2, m3) == ""
    away_win = meeting(3, 3, 1, "home", "away")  # Shakhtar won 3-1 at Kryvbas: an away win
    assert "counts 0 away wins in the meetings, and the meetings have 1" in said(
        "Shakhtar ha ganado dos de los tres últimos enfrentamientos con Kryvbas, con un empate y ninguna victoria visitante.", "es",
        three, m1, m2, away_win)
    assert "and the meetings have 1" in said("In the last three meetings there were no away wins.", "en", m1, m2, away_win), \
        "without the count, the cited meetings are what is counted"
    # not judged
    assert wrong not in said("El último duelo fue una victoria visitante del Shakhtar.", "es", count, away_win), "one meeting: IA-471's"
    assert wrong not in said("Shakhtar llega sin victorias como visitante en sus últimos cinco partidos.", "es", count), "its own record"
    assert said("Shakhtar ha ganado cinco de los ocho últimos enfrentamientos con Kryvbas, con tres empates.", "es", count) == ""
    assert said("Shakhtar ha ganado cinco de los ocho últimos enfrentamientos, con tres empates y ninguna victoria visitante del Kryvbas.",
                "es", count) == "", "Kryvbas won none of them: true of it"
    assert said("Shakhtar have won five of the last eight meetings, with three draws and no away wins for the visitors.", "en", count) == ""
    assert wrong in said("Kryvbas no tiene ninguna victoria local del Shakhtar en los ocho últimos enfrentamientos.", "es", count), \
        "Shakhtar won five: where, no fact says"


def test_a_first_name_no_fact_gives_is_written_as_the_facts_write_him_ia474() -> None:
    """IA-474 (14 days of readers' chronicles): «Victoria Osimhen and Ross Sallai are out» of a V. Osimhen and an R. Sallai, «Los jugadores
    clave de Luton Kyle Palmer y Mason Andersen…» of Kasey Palmer and Magnus Andersen - first names no fact gives, many not his."""
    facts = (F("P:absences.home.1", "home", "absence", side="home", team="Napoli", player="V. Osimhen", status="out", reason="Knee",
               kind="injury", key=True),
             F("P:absences.home.2", "home", "absence", side="home", team="Napoli", player="R. Sallai", status="out", reason="Hamstring",
               kind="injury", key=False),
             F("P:absences.home", "home", "key_absences", side="home", team="Napoli", count=1, players=["V. Osimhen"]),
             F("P:dossier.players.away", "away", "top_scorer", side="away", team="Falkirk", player="J. Murrell", goals=8),
             F("P:absences.away.1", "away", "absence", side="away", team="Falkirk", player="Pablo Fornals", status="out", reason="Calf",
               kind="injury", key=False),
             F("P:absences.away.2", "away", "absence", side="away", team="Falkirk", player="A. Nusa", status="out", reason="Knee",
               kind="injury", key=False))
    of = inp(facts=facts, news=(news(1, "PROBABLE", "Jacob Murrell ya estaba ausente en el Falkirk."),))

    def told(es: str, en: str) -> tuple[str, str]:
        out = un.NarrativeOut.model_validate({lang: {"summary": [S(text)], "home": [], "away": [], "h2h": [], "risks": []}
                                              for lang, text in (("es", es), ("en", en))})
        new = un.fact_names(out, of)
        return new.es.summary[0].text, new.en.summary[0].text

    assert told("Victoria Osimhen y Ross Sallai son baja.", "Victoria Osimhen and Ross Sallai are out.") == (
        "V. Osimhen y R. Sallai son baja.", "V. Osimhen and R. Sallai are out.")
    assert told("La rodilla de Victor Osimhen preocupa.", "Victor Osimhen's knee is a worry.") == (
        "La rodilla de V. Osimhen preocupa.", "V. Osimhen's knee is a worry.")
    assert told("Jacob Murrell marcó 8 goles.", "Jacob Murrell scored 8 goals.") == (
        "Jacob Murrell marcó 8 goles.", "Jacob Murrell scored 8 goals."), "a news item gives that very name"
    assert told("Pablo Fornals es baja.", "Pablo Fornals is out.") == ("Pablo Fornals es baja.", "Pablo Fornals is out."), "the facts' own"
    assert told("V. Osimhen es baja; Sallai volverá.", "V. Osimhen is out; Sallai returns.") == (
        "V. Osimhen es baja; Sallai volverá.", "V. Osimhen is out; Sallai returns."), "nothing to write"
    assert told("Ver a Osimhen será difícil; Ross Sallai, también.", "Alongside Nusa, Ross Sallai is out.") == (
        "Ver a Osimhen será difícil; R. Sallai, también.", "Alongside Nusa, R. Sallai is out."), \
        "«a» stands between, and «Alongside» is no first name"
    assert told("Alassane Nusa es baja.", "Alassane Nusa is out.") == ("A. Nusa es baja.", "A. Nusa is out.")
    assert told("Delantero Osimhen, Ross Sallai.", "Then Sallai returns, Victoria Osimhen too.") == (
        "Delantero Osimhen, R. Sallai.", "Then Sallai returns, V. Osimhen too.")
    plain = un.NarrativeOut.model_validate({lang: {"summary": [S("Napoli recibe al Falkirk.")], "home": [], "away": [], "h2h": [],
                                                   "risks": []} for lang in ("es", "en")})
    assert un.fact_names(plain, inp(facts=(), news=())) is plain, "no player named by an initial: the same answer"
