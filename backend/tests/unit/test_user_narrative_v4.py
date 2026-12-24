"""IA-268 (second audit, C-07): the paragraph chronicle ``user-narrative-v4``. Its plan of paragraphs from the story's facts and news, its
instruction (v3's rules, a fixed plan, paraphrase only) and the checks it adds to v3's. Pure."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from fbi.api.services import story
from fbi.api.services.story import Fact
from fbi.narrative import job, v4
from fbi.narrative.job import NarrativeInput, NewsItem, SentenceOut

from .test_user_narrative import DOUBT, INJURY, LIV, MU, RUMOUR, S, tie
from .test_user_narrative import FACTS as STORY
from .test_user_narrative import news as v3_news

AT = datetime(2026, 12, 3, 17, tzinfo=UTC)


def fact(ref: str, code: str, section: str = "home", **params: object) -> Fact:
    return Fact(ref, section, code, params)


def news(i: int, kind: str, status: str = "CONFIRMED", source: str | None = "Kicker") -> NewsItem:
    return NewsItem(i, f"E:{i}", kind, status, "home", f"claim {i}", "media", "h" * 8, None, True, source)


FACTS = (fact("P:fixture", "match_intro", "summary", competition="Bundesliga"),
         fact("P:stakes.home", "stakes_pressure", "home", pressure="title", leader_gap=1, place="ucl"),
         fact("P:stakes.away", "stakes_pressure", "away", pressure="relegation"),
         fact("P:form.home", "form", "home", n=5, wins=4),
         fact("P:results.home.1", "result", "home", goals_for=2, goals_against=1),
         fact("P:dossier.players.home", "top_scorer", "home", player="Kane", goals=14),
         fact("P:absences.home.1", "absence", "home", player="Upamecano", status="out", kind="injury"),
         fact("P:h2h.meeting.1", "h2h_meeting", "h2h", months_ago=6))


def test_the_facts_go_to_their_paragraph_and_the_plan_follows_them() -> None:
    placed, caps, edition = v4.plan(FACTS, (), {"summary": 2, "home": 4, "away": 2, "h2h": 2})
    assert {f.ref: f.section for f in placed} == {"P:fixture": "context", "P:stakes.home": "context", "P:stakes.away": "context",
                                                  "P:form.home": "form", "P:results.home.1": "form", "P:dossier.players.home": "form",
                                                  "P:absences.home.1": "availability", "P:h2h.meeting.1": "h2h"}
    assert list(caps) == ["context", "form", "availability", "h2h", "closing"] and edition == "basic"
    assert caps["form"] == 5 and caps["availability"] == 2 and caps["closing"] == 2
    assert len(caps) >= 4, "the audit's acceptance: at least four paragraphs for a match of the first group"


def test_press_makes_the_advanced_edition_and_a_rumour_is_not_press() -> None:
    items = (news(1, "news"), news(2, "coach", "PROBABLE"), news(3, "news", "RUMOR"), news(4, "injury"))
    _, caps, edition = v4.plan(FACTS, items, {"summary": 2, "risks": 3})
    assert edition == "advanced" and caps["press"] == 2 and caps["availability"] == 3 and caps["risks"] == 3
    assert [v4.is_press(n) for n in items] == [True, True, False, False]


def test_the_instruction_keeps_v3s_rules_with_a_plan_of_paragraphs_and_no_quotes() -> None:
    s = v4.SYSTEM
    assert "PARAGRAPHS, in this order" in s and "SECTIONS, in this order" not in s
    assert "TRANSLATE." not in s and "PARAPHRASE ONLY" in s and "Quote someone only if" not in s
    for rule in ("EACH SENTENCE is", "Never certainty or guarantees", "es and en say exactly the same", "RUNS AND MOTIVES"):
        assert rule in s, rule
    listed = {code for line in s.split("THE CODES OF THE FACTS", 1)[1].splitlines() if line.startswith("- ")
              for code in line[2:].split(":", 1)[0].split(", ")}  # IA-355: the four codes of the table share one line, as in v3's
    assert set(job.GLOSSARY) <= listed, sorted(set(job.GLOSSARY) - listed)
    assert set(v4.SCHEMA["properties"]["es"]["required"]) == set(v4.SECTIONS)


def test_the_switch_is_born_off() -> None:
    assert v4.mode({}) == "off" and v4.mode({"FBI_USER_NARRATIVE_VERSION": "v4"}) == "off"
    assert v4.mode({"FBI_USER_NARRATIVE_VERSION": "shadow"}) == "shadow"


def _inp(items: tuple[NewsItem, ...]) -> NarrativeInput:
    placed, caps, edition = v4.plan(FACTS, items, {})
    return NarrativeInput(1, 1, AT, "s", "Bayern", "Paderborn", "Bundesliga", placed, items, caps, version=v4.VERSION,
                          translate=False, edition=edition)


def test_what_v4_adds_to_the_checks_of_a_sentence() -> None:
    inp = _inp((news(1, "news"), news(4, "injury"), news(5, "coach", source=None)))

    def why(text: str, section: str, *refs: str, lang: str = "es") -> str | None:
        return v4.extra_check(SentenceOut(text=text, refs=list(refs)), lang, section, inp)

    assert why("Según Kicker, Kompany rotará en la defensa.", "press", "E:1") is None
    assert why("El técnico explicó en rueda de prensa que rotará.", "press", "E:5") is None
    assert why("Kompany rotará en la defensa.", "press", "E:5") == "a press sentence that does not say who says it"
    assert why("Kicker adelanta que Kompany rotará.", "press", "P:fixture") == "a press sentence cites no news item"
    assert "quotation mark" in (why("Kompany dijo: «rotaremos», según Kicker.", "press", "E:1") or "")
    assert "quotation mark" in (why('Kompany said "we will rotate", according to Kicker.', "press", "E:1", lang="en") or "")
    assert why("Bayern's coach will rotate, according to Kicker.", "press", "E:1", lang="en") is None, "an apostrophe is no quote"
    assert (why("Según Kicker, Kompany rotará.", "form", "E:1") or "").startswith("press (E:1) outside")
    assert why("Upamecano es baja, según Kicker.", "availability", "E:4") is None, "availability news stays in its paragraph"
    assert why("Habrá que ver cómo suple el Bayern a Upamecano.", "closing", "P:absences.home.1") is None
    assert why("Habrá que ver si se confirma lo que publica Kicker.", "closing", "E:4") == "the closing rests on news"


def test_the_sheet_adds_the_next_match_and_the_referee_with_its_sample_ia268_second_part() -> None:
    content = {"fixture": {"home": {"name": "Bayern"}, "away": {"name": "Paderborn"}, "referee": "D. Siebert"},
               "schedule": {"home": {"next_match": {"days_after": 3.6, "competition": "UEFA Champions League", "home": False}},
                            "away": {"next_match": None}},
               "dossier": {"referee": {"name": "D. Siebert", "matches": 40, "with_stats": 31, "cards_per_match": 4.27}}}
    got = {f.ref: (f.section, f.code, dict(f.params)) for f in v4.extra_facts(content)}
    assert got["P:schedule.home.next"] == ("context", "next_match", {"side": "home", "team": "Bayern", "competition": "UEFA Champions League",
                                                                     "days_after": 4, "home": False})
    assert got["P:referee"] == ("context", "referee", {"referee": "D. Siebert", "matches": 40, "with_stats": 31, "cards_per_match": 4.3})
    assert "P:schedule.away.next" not in got
    thin = {"fixture": {"referee": "X"}, "dossier": {"referee": {"with_stats": 4, "cards_per_match": 6.0}}}
    assert [dict(f.params) for f in v4.extra_facts(thin)] == [{"referee": "X"}], "no rate without its sample"
    _, caps, _ = v4.plan(FACTS + tuple(v4.extra_facts(content)), (), {})
    assert caps["context"] == 2, "IA-355: what the match is and what comes next; the table is the code's, and asks for no sentence"
    assert "- next_match:" in v4.SYSTEM and "- referee:" in v4.SYSTEM and "always say the sample" in v4.SYSTEM


def test_confirmed_line_ups_are_a_new_fact_and_a_new_input_ia268_c09() -> None:
    content = {"fixture": {"home": {"name": "Bayern"}, "away": {"name": "Paderborn"}},
               "lineups": {"confirmed": True, "home": {"formation": "4-2-3-1", "coach": "V. Kompany", "starters": [1, 2]},
                           "away": {"formation": "3-5-2", "coach": None}}}
    got = {f.ref: (f.section, dict(f.params)) for f in v4.extra_facts(content)}
    assert got["P:lineups.home"] == ("availability", {"side": "home", "team": "Bayern", "formation": "4-2-3-1", "coach": "V. Kompany"})
    assert got["P:lineups.away"][1]["coach"] is None
    assert not [f for f in v4.extra_facts({"lineups": {"confirmed": False, "home": {"formation": "4-4-2"}}}) if f.code == "lineup"]
    assert v4.NEAR_RECHECK < job.RECHECK_AFTER, "near the kick-off v4 is looked at again sooner"
    assert "- lineup:" in v4.SYSTEM


def test_the_prompt_says_the_answers_shape_ia283() -> None:
    """IA-283: the common output guard refused most v4 answers of the first shadow hour for an extra key in es/en or a missing news."""
    assert "THE ANSWER'S SHAPE." in v4.SYSTEM and v4.SYSTEM.rstrip().endswith(v4.OUTPUT_TEXT)
    assert all(s in v4.OUTPUT_TEXT for s in v4.SECTIONS) and "no news" in v4.OUTPUT_TEXT and "placeholder" in v4.OUTPUT_TEXT
    assert set(v4.SCHEMA["properties"]["es"]["required"]) == set(v4.SECTIONS)


def test_the_answer_has_no_news_list_and_form_has_room_ia285() -> None:
    """IA-285: real calls of 5-dic put the news list inside es/en; v4 answers es and en only. Form gets up to eight sentences."""
    assert v4.SCHEMA["required"] == ["es", "en"] and set(v4.SCHEMA["properties"]) == {"es", "en"}
    assert "return news as an empty list" not in v4.SYSTEM and "translate:" not in v4.SYSTEM.split("PARAGRAPHS")[0]
    empty: dict[str, list[object]] = {s: [] for s in v4.SECTIONS}
    assert v4.NarrativeOutV4.model_validate({"es": empty, "en": empty}).news == []
    many = tuple(fact(f"P:results.home.{i}", "result", "home") for i in range(10)) + tuple(
        fact(f"P:x.{c}", c, "home") for c in ("venue_record", "xg", "top_scorer", "streak_unbeaten", "venue_record"))
    _, caps, _ = v4.plan(many, (), {"summary": 2})
    assert caps["form"] == 8


def test_form_is_asked_one_sentence_less_than_it_may_have_ia285() -> None:
    """IA-285: the model is told the form limit minus one; the checks keep the limit (v3's input is unchanged)."""
    base = _inp(())
    assert base.asked is None and base.body()["limits"] == dict(base.caps)
    v = replace(base, caps={"context": 3, "form": 7, "closing": 2}, asked={"context": 3, "form": 6, "closing": 2})
    assert v.body()["limits"]["form"] == 6 and v.caps["form"] == 7


def test_both_chronicles_trim_a_paragraph_over_its_limit_ia291_ia310() -> None:
    assert v4.SPEC.trim_over and job.V3.trim_over, "IA-310: the readers' chronicle (v3) too - 6 of its 40 refusals of 48 h had no other fault"
    assert v4.SPEC.retry_invalid and job.V3.retry_invalid, "IA-292: the v4 asks again after a refused shape; IA-314: the v3 too"


def test_the_v3_asks_again_after_a_wrong_shape_and_keeps_its_prompt_ia314() -> None:
    """IA-314: 139 of 840 readers' calls of 48 h (6-dic-2026) came back with a wrong shape. The v3 asks once more with its own three keys;
    its prompt does not change (the same words at its end did not lower the wrong shapes in the LAB). The v4 keeps its own words."""
    assert job.V3.system == job.SYSTEM, "the readers' prompt is untouched"
    assert "three keys at the top" in job.V3.shape_hint and "never a string" in job.V3.shape_hint
    assert "two keys" in v4.SPEC.shape_hint and v4.SYSTEM.rstrip().endswith(v4.OUTPUT_TEXT)


def test_a_sentence_names_neither_predigol_nor_the_text_above_ia423() -> None:
    """IA-423 (the LAB sample of 16-dic-2026, 17:00 UTC): «Ese es el único enfrentamiento de la serie reciente que dispone PrediGol, y
    solo describe el antecedente directo…» - from IA-418's words for the head-to-head - and «…el de Leiston como visitante, ambos
    expuestos arriba»."""
    inp = _inp(())

    def why(text: str, section: str = "h2h", lang: str = "es") -> str | None:
        return v4.extra_check(SentenceOut(text=text, refs=["P:h2h" if section == "h2h" else "P:form.home"]), lang, section, inp)

    meta = "a sentence about the data, not about the match"
    assert why("Ese es el único enfrentamiento de la serie reciente que dispone PrediGol, y solo describe el antecedente directo.") == meta
    assert why("Conviene seguir el rendimiento de Halesowen Town en casa y el de Leiston como visitante, ambos expuestos arriba.",
               section="closing") == meta
    assert why("It is the only meeting PrediGol has between the two sides.", lang="en") == meta
    assert why("Both records, set out above, are the ones to follow.", section="closing", lang="en") == meta
    assert why("Arriba en la tabla, el Leiston busca su tercera victoria seguida.", section="closing") is None, "football, not the text"


def test_what_the_owners_sample_showed_is_checked_or_fixed_ia301() -> None:
    """IA-301 (the owner's sample of 6-dic-2026): a sentence about the data («no aparecen en el registro de sede que se muestra») and
    «2.17 goles» in Spanish. A form sentence without its team («Lleva siete partidos sin ganar») is asked against in the prompt."""
    inp = _inp(())

    def why(text: str, section: str = "form", lang: str = "es") -> str | None:
        return v4.extra_check(SentenceOut(text=text, refs=["P:form.home"]), lang, section, inp)

    assert why("Kane lleva 14 goles en 9 partidos recientes.") is None, (
        "a check that every form sentence names its team took out right ones on 20 real matches (LAB): the prompt asks it instead")
    assert why("Sus resultados como visitante no aparecen en el registro de sede que se muestra.", section="risks") \
        == "a sentence about the data, not about the match"
    assert why("According to the data available, Paderborn lost.", section="risks", lang="en") \
        == "a sentence about the data, not about the match"
    assert why("Paderborn no figura entre los mejores locales.", section="risks") is None, "football, not the data"

    def s(text: str) -> SentenceOut:
        return SentenceOut(text=text, refs=["P:form.home"])

    empty: dict[str, list[SentenceOut]] = {k: [] for k in v4.SECTIONS}
    out = v4.NarrativeOutV4(es=v4.LanguageOutV4(**{**empty, "form": [s("El Bayern marca 2.17 goles y 1.000 aficionados; ganó 2-1.")]}),
                            en=v4.LanguageOutV4(**{**empty, "form": [s("Bayern score 2.17 goals a game.")]}))
    fixed = v4.normalize(out)
    assert fixed.es.form[0].text == "El Bayern marca 2,17 goles y 1.000 aficionados; ganó 2-1."
    assert fixed.en.form[0].text == "Bayern score 2.17 goals a game.", "English keeps its point"
    assert v4.SPEC.normalize is v4.normalize and job.V3.normalize is job.normalize_v3, "IA-306: v3 gets years and «tampoco»"
    assert "names the team it is about" in v4.PLAN_TEXT and "decimals take a comma" in v4.PLAN_TEXT and "never «después»" in v4.PLAN_TEXT


def test_what_the_second_owners_sample_showed_is_checked_or_fixed_ia306() -> None:
    """IA-306 (second sample for the owner, 6-dic-2026): «hace 84 meses», «Le Mans también no cuenta con…», «…según se ha descrito arriba»
    and Hojlund, OUT for the provider, told in risks as «solo rumor sin confirmar»."""
    inp = _inp(())

    def why(text: str, section: str = "risks", lang: str = "es") -> str | None:
        return v4.extra_check(SentenceOut(text=text, refs=["E:1"]), lang, section, inp)

    assert why("Varias bajas son solo rumor sin confirmar, entre ellas Stark y Upamecano.") \
        == "tells as a rumour a player the provider lists out (upamecano)"
    assert why("Unconfirmed rumours say Upamecano could miss the match.", lang="en") is not None
    assert why("Varias bajas son solo rumor sin confirmar, entre ellas Stark y Topp.") is None, "players the provider does not list out"
    assert why("Upamecano está de baja por lesión.") is None, "an absence told as one is no rumour"
    assert why("La forma de Bayern en casa es el punto a seguir, según se ha descrito arriba.", section="closing") \
        == "a sentence about the data, not about the match"
    assert why("As noted above, Bayern are unbeaten at home.", section="closing", lang="en") \
        == "a sentence about the data, not about the match"

    def s(text: str) -> SentenceOut:
        return SentenceOut(text=text, refs=["P:h2h.meeting.1"])

    empty: dict[str, list[SentenceOut]] = {k: [] for k in v4.SECTIONS}
    out = v4.NarrativeOutV4(
        es=v4.LanguageOutV4(**{**empty, "h2h": [s("El último fue hace 84 meses; Le Mans también no cuenta con Sidibe; marcó 2.17.")]}),
        en=v4.LanguageOutV4(**{**empty, "h2h": [s("The last one was 84 months ago, and 30 months ago before it.")]}))
    fixed = v4.normalize(out)
    assert fixed.es.h2h[0].text == "El último fue hace 7 años; Le Mans tampoco cuenta con Sidibe; marcó 2,17."
    assert fixed.en.h2h[0].text == "The last one was 7 years ago, and more than 2 years ago before it."
    assert "Each fact is told ONCE" in v4.PLAN_TEXT and "según se ha descrito arriba" in v4.PLAN_TEXT


def test_a_news_item_about_who_plays_is_availability_whatever_its_kind_ia313() -> None:
    """IA-313 (third v4 sample, 6-dic-2026): 4 of 8 refusals were an empty press paragraph - the only «press» items were ``news`` about the
    squad («salvo Amaury García, toda su plantilla disponible», «se quedan fuera de la lista»), which the model told in availability."""
    def item(kind: str, claim: str, status: str = "PROBABLE") -> NewsItem:
        return NewsItem(9, "E:9", kind, status, "home", claim, "media", "h" * 8, None, True, "Marca")

    squad = item("news", "Manu González y Morante se quedan fuera de la lista y reforzarán al filial, según Marca.")
    whole = item("news", "La nota indica que, salvo Amaury García, Cruz Azul tendría prácticamente toda su plantilla disponible.")
    penalties = item("news", "Welinton Júnior cobrou dois penáltis na vitória por 2-1 em casa do Feirense.")
    coach = item("coach", "El técnico dijo que el equipo está preparado.")
    rumour = item("news", "Se quedan fuera de la lista dos juveniles.", status="RUMOR")
    assert [v4.is_press(n) for n in (squad, whole, penalties, coach, rumour)] == [False, False, True, True, False]
    assert [v4.reads_as_availability(n) for n in (squad, whole, penalties, coach)] == [True, True, False, False]
    _, caps, edition = v4.plan(FACTS, (squad, whole), {"summary": 2})
    assert "press" not in caps and edition == "basic" and caps["availability"] >= 3, "no press paragraph to leave empty"
    _, caps, edition = v4.plan(FACTS, (squad, penalties), {"summary": 2})
    assert caps["press"] == 1 and edition == "advanced"
    inp = _inp((squad,))
    assert v4.extra_check(SentenceOut(text="Según Marca, Manu González se queda fuera de la lista.", refs=["E:9"]), "es", "availability",
                          inp) is None, "told where it belongs"
    assert "whatever their kind" in v4.PLAN_TEXT and "do not say who will or will not play" in v4.PLAN_TEXT


# ── IA-355: the v4 with the table the code writes ──────────────────────────────────────────────────────────────────────

def _story_inp(*more: Fact) -> NarrativeInput:
    """A v4 input of the readers' chronicle's story (Manchester United - Liverpool: the table of both sides, absences, three news items),
    planned in paragraphs as ``v4.build_input`` plans it."""
    items = (v3_news(101, "CONFIRMED", INJURY), v3_news(102, "PROBABLE", DOUBT), v3_news(103, "RUMOR", RUMOUR))
    placed, caps, edition = v4.plan(STORY + more, items, {"summary": 2, "home": 4, "away": 4, "h2h": 2, "risks": 3})
    return NarrativeInput(7, 70, AT, "b" * 64, MU, LIV, "Premier League", placed, items, caps, version=v4.VERSION, translate=False,
                          edition=edition)


def _answer(context_es: str, context_en: str, *refs: str) -> v4.NarrativeOutV4:
    """A paragraph chronicle of that story that passes every check, with the context sentence given."""
    def lang(es: bool) -> dict[str, Any]:
        def t(a: str, b: str) -> str:
            return a if es else b

        return {
            "context": [S(t(context_es, context_en), *refs)],
            "form": [S(t("Manchester United llega tras ganar 2-1 al Fulham en casa y empatar 0-0 con el Brighton fuera.",
                         "Manchester United arrive after beating Fulham 2-1 at home and drawing 0-0 at Brighton."),
                       "P:results.home.1", "P:results.home.2"),
                     S(t("El Liverpool viene de golear 3-0 al Everton como visitante.", "Liverpool come off a 3-0 win away at Everton."),
                       "P:results.away.1")],
            "availability": [S(t("Lisandro Martínez es baja por una lesión en el isquiotibial.",
                                 "Lisandro Martínez is out with a hamstring injury."), "P:absences.home.1")],
            "press": [],
            "h2h": [S(t("El último cruce, hace 8 meses, lo ganó el Liverpool por 1-2 como visitante.",
                        "The last meeting, 8 months ago, was won by Liverpool 1-2 away from home."), "P:h2h.meeting.1")],
            "risks": [S(t("Hay un rumor sin confirmar sobre el portero titular del Manchester United.",
                          "There is an unconfirmed rumour about Manchester United's first-choice goalkeeper."), "E:103")],
            "closing": [S(t("Habrá que ver cómo suple el Manchester United la baja de Lisandro Martínez.",
                            "It remains to be seen how Manchester United cover for Lisandro Martínez."), "P:absences.home.1")],
        }

    return v4.NarrativeOutV4.model_validate({"es": lang(True), "en": lang(False)})


INTRO = ("Manchester United recibe al Liverpool en la jornada 9 de la Premier League.",
         "Manchester United host Liverpool in round 9 of the Premier League.")


def test_the_v4_is_not_sent_the_table_and_the_code_writes_it_at_the_end_of_context_ia355() -> None:
    """IA-355: the v4 was the last chronicle whose model told the table - the source of the false places of its samples («en zona de
    descenso» of a side one point above it, a «playoff de permanencia» that does not exist). Its model is sent none of it, and the
    code's own sentences (IA-351, IA-354, IA-339) close its ``context`` paragraph, as they close the readers' lead."""
    inp = _story_inp()
    assert inp.table_by_code and v4.VERSION in job.TABLE_VERSIONS and job.V4_VERSION == v4.VERSION == "user-narrative-v4"
    sent = {f["code"] for f in inp.body()["facts"]}
    assert not sent & job.TABLE_CODES and "tie_outlook" not in sent and "match_intro" in sent
    assert {f["code"] for f in inp.body(spelled=False)["facts"]} >= {"stakes_zone", "stakes_pressure"}, "the input's identity has them"
    assert inp.caps["context"] == 1, "what the match is: the table asks the model for no sentence"
    v = job.validate(_answer(*INTRO, "P:fixture"), inp, sections=v4.SECTIONS, extra=v4.extra_check)
    assert v.ok and v.content is not None, v.problems
    code = job.code_told(inp)
    assert [x["text"] for x in code["es"]] == ["Manchester United es 4.º, en plazas internacionales."], "the side whose facts tell it"
    assert len(code["en"]) == len(code["es"])
    for lang in ("es", "en"):
        context = v.content[lang][0]
        assert context["key"] == "context" and context["sentences"][0]["text"] == INTRO[0 if lang == "es" else 1]
        assert context["sentences"][1:] == [dict(x) for x in code[lang]], "the code's own sentences close the paragraph"
        assert all(x["by"] == job.BY_CODE for x in context["sentences"][1:])
        assert [s["key"] for s in v.content[lang]][1:] == ["form", "availability", "h2h", "risks", "closing"]
    # a story whose model would be sent nothing of the context still gets the code's sentences in a context paragraph of their own
    bare = replace(inp, caps={k: n for k, n in inp.caps.items() if k != "context"})
    out = _answer(*INTRO, "P:fixture")
    out = out.model_copy(update={lang: getattr(out, lang).model_copy(update={"context": []}) for lang in ("es", "en")})
    v = job.validate(out, bare, sections=v4.SECTIONS, extra=v4.extra_check)
    assert v.ok and v.content is not None and v.content["es"][0] == {"key": "context", "sentences": [dict(x) for x in code["es"]]}


def test_a_v4_sentence_of_its_own_that_tells_the_table_is_refused_ia355() -> None:
    inp = _story_inp()
    cited = job.validate(_answer("Manchester United, cuarto, recibe al Liverpool en la jornada 9 de la Premier League.",
                                 "Manchester United, fourth, host Liverpool in round 9 of the Premier League.", "P:fixture", "P:stakes.home"),
                         inp, sections=v4.SECTIONS, extra=v4.extra_check)
    assert not cited.ok and any("PrediGol writes itself" in p.why for p in cited.problems), cited.problems
    told = job.validate(_answer("Manchester United pelea por las plazas internacionales y recibe al Liverpool en la jornada 9.",
                                "Manchester United fight for the international places and host Liverpool in round 9.", "P:fixture"),
                        inp, sections=v4.SECTIONS, extra=v4.extra_check)
    assert not told.ok and any("tells the table" in p.why for p in told.problems), told.problems


def test_the_codes_own_facts_go_to_context_and_ask_the_model_for_no_sentence_ia355() -> None:
    rank = Fact("P:stakes.home.rank", "home", story.RANK_CODE, {"side": "home", "team": MU, "rank": 4})
    climb = Fact("P:table_moves.away.win", "away", story.MOVE_CODE, {"side": "away", "team": LIV, "kind": "up", "on": "win",
                                                                     "zone_now": "europe", "zone": "title"})
    placed, caps, _ = v4.plan((*STORY, rank, climb), (), {})
    sections = {f.ref: f.section for f in placed}
    assert sections["P:stakes.home.rank"] == sections["P:table_moves.away.win"] == sections["P:stakes.home"] == "context"
    assert caps["context"] == 1
    second = tie(1, 2).facts  # a second leg: its first leg's score is the model's to tell, what each result is worth the code's
    _, caps, _ = v4.plan(second, (), {})
    assert caps["context"] == 2
    _, caps, _ = v4.plan(tuple(f for f in second if f.code != "first_leg"), (), {})
    assert caps["context"] == 1
    assert not set(v4.BY_CODE) - (job.NOT_SENT | job.TABLE_CODES) and {"tie_outlook", story.RANK_CODE, story.MOVE_CODE} <= v4.BY_CODE


def test_the_v4s_instruction_tells_nothing_of_the_table_ia355() -> None:
    s = v4.SYSTEM
    assert "Nothing of the table: PrediGol adds each side's place in it at the end of this paragraph." in s
    assert "[leader_gap]" not in s and "what EACH side plays for" not in s and "the points to the leader or to the zone" not in s
    assert "- stakes_zone, stakes_gap_up, stakes_gap_down, stakes_pressure: (not sent)" in s
    assert "You are not given the table: PrediGol writes it itself." in s
    assert "the same place, the same distance" not in v4.PLAN_TEXT
    assert hashlib.sha256(s.encode()).hexdigest()[:16] == "3eb155b108545a5e", (
        "IA-355 (12-dic-2026), IA-418 (16-dic-2026), IA-453 and IA-463 (17-dic-2026), IA-529 (23-dic-2026: how a past match was settled, in the "
        "readers' words too), IA-531 (23-dic-2026: a derby or a clásico is called by its name, and only a match that has one), IA-543 "
        "(24-dic-2026: an absence's cause in the words the fact gives, in the readers' words too): the v4's instruction its next sample "
        "is read with - a change here is a change of the v4, made on purpose")


def test_the_v4_tells_the_last_ones_as_its_checks_read_them_ia418() -> None:
    """IA-418: in the two LAB samples of 16-dic-2026 (48 matches), 12 attempts in 10 matches told a side's record at a ground as all its
    matches there and 11 in 9 how many times the two have met - both refused (IA-386, IA-381) - and 4 in 3 made the head-to-head a cause.
    The v4's words for those facts say «en sus últimos [n]…»; the readers' v3 keeps its own (no chronicle of theirs is written again)."""
    s = v4.SYSTEM
    assert "«en sus últimos [n] enfrentamientos»" in s and "never «se han enfrentado [n] veces»" in s
    assert "in its LAST [n] matches there, never all of them" in s and "never «sus [n] partidos en casa»" in s
    assert "Never in one sentence with a figure of every match" in s and "the head-to-head only describes" in s
    assert all(was not in s for was, _ in v4.V4_WORDS), "the old words are gone from the v4"
    assert all(now not in job.SYSTEM for _, now in v4.V4_WORDS), "the readers' v3 keeps its words"
    assert v4.V4_WORDS[0][0] in job.SYSTEM and v4.V4_WORDS[1][0] in job.SYSTEM


def test_a_head_to_head_of_one_meeting_is_that_meeting_ia453() -> None:
    """IA-453 (the 13th v4 LAB sample, 17-dic-2026): with a head-to-head of one meeting, the model wrote «En sus últimos 1
    enfrentamientos…» attempt after attempt (Bengaluru - East Bengal II, AFC Hornchurch - Harrogate Town). Its count is not sent when the
    meeting is a fact. IA-463: the words IA-453 gave a single meeting («el único enfrentamiento entre ambos») are gone - the model told
    them of a head-to-head of five (the 14th sample: Deportivo Madryn - Colón) - and meeting 1 is «su último enfrentamiento»: without
    words for it, the model wrote «sus últimos 1» again."""
    count = Fact("P:h2h", "h2h", "h2h", {"n": 1, "home": "AFC Hornchurch", "home_wins": 0, "draws": 0, "away": "Harrogate Town",
                                        "away_wins": 1})
    meeting = Fact("P:h2h.meeting.1", "h2h", "h2h_meeting", {"home": "AFC Hornchurch", "away": "Harrogate Town", "goals_home": 0,
                                                            "goals_away": 3, "winner": "away", "home_was": "away", "months_ago": 2,
                                                            "competition": "National League"})
    placed, caps, _ = v4.plan((count, meeting), (), {})
    assert [f.ref for f in placed] == ["P:h2h.meeting.1"] and caps["h2h"] == 1, "one meeting, one sentence"
    two = replace(count, params={**count.params, "n": 2, "home_wins": 1})
    placed, caps, _ = v4.plan((two, meeting), (), {})
    assert [f.ref for f in placed] == ["P:h2h", "P:h2h.meeting.1"] and caps["h2h"] == 2, "a count of two meetings is sent"
    placed, _, _ = v4.plan((count,), (), {})
    assert [f.ref for f in placed] == ["P:h2h"], "with no meeting among the facts, the count is all there is"
    s = v4.SYSTEM
    assert "sus últimos 1" not in s and "last 1 " not in s, "the words the model copied are gone"
    assert "único" not in s and "their only meeting" not in s, "IA-463: and the words it told of a head-to-head of five"
    assert "meeting 1 is «su último enfrentamiento» / «their latest meeting»" in s, "IA-463: the latest, whatever the count"


def test_a_closing_that_leans_on_a_scorer_who_will_not_play_ia472() -> None:
    """IA-472 (the v4 LAB sample of 17-dic-2026, 16:00 UTC): «Los 2 goles de Marc Gual en 7 partidos recientes son la referencia ofensiva
    del Kairat Almaty», in the closing of a chronicle whose availability paragraph says, from two outlets, that Marc Gual will not play.
    The closing may not cite news, so it can never say why."""
    scorer = fact("P:dossier.players.away", "top_scorer", "away", player="Marc Gual", goals=2, n=7)

    def item(i: int, claim: str, status: str = "PROBABLE", kind: str = "injury") -> NewsItem:
        return NewsItem(i, f"E:{i}", kind, status, "away", claim, "media", "h" * 8, None, True, "Twenteinsite")

    def why(text: str, items: tuple[NewsItem, ...], *more: Fact, lang: str = "es") -> str | None:
        of = NarrativeInput(1, 1, AT, "s", "Twente", "Kairat Almaty", "Conference League", (scorer, *more), items, {},
                            version=v4.VERSION, translate=False, edition="advanced")
        return v4.extra_check(SentenceOut(text=text, refs=["P:dossier.players.away"]), lang, "closing", of)

    out = (item(1, "Marc Gual no estará disponible para el partido ante el Twente por una lesión muscular."),)
    leans = "the closing leans on Marc Gual"
    lab = "Los 2 goles de Marc Gual en 7 partidos recientes son la referencia ofensiva del Kairat Almaty."
    assert leans in (why(lab, out) or "") and "a PROBABLE news item (E:1) says he will not play" in (why(lab, out) or "")
    assert leans in (why("Marc Gual's 2 goals in 7 recent matches are Kairat Almaty's attacking reference.", out, lang="en") or "")
    assert leans in (why("El Kairat Almaty confía en los goles de su máximo goleador para competir.", out) or ""), "unnamed, still him"
    assert leans in (why("Los goles de Marc Gual son la referencia de un Kairat Almaty que en este tramo de la temporada llega sin "
                         "victorias.", out) or ""), "«sin» far from him tells nothing of him"
    murrell = fact("P:dossier.players.away", "top_scorer", "away", player="J. Murrell", goals=8, n=15)
    of = NarrativeInput(1, 1, AT, "s", "Dundee", "Falkirk", "Premiership", (murrell,),
                        (item(2, "J. Murrell ya estaba ausente en el último partido y no viaja a Dundee."),), {}, version=v4.VERSION,
                        translate=False, edition="advanced")
    assert "the closing leans on J. Murrell" in (v4.extra_check(SentenceOut(
        text="El ataque de Falkirk, liderado por J. Murrell con 8 goles, se enfrenta a un Dundee que encaja poco.",
        refs=["P:dossier.players.away"]), "es", "closing", of) or "")
    listed = fact("P:absences.away.1", "absence", "away", player="Marc Gual", status="out", kind="injury")
    assert (why("Los 2 goles de Marc Gual son la referencia del Kairat Almaty.", (), listed) or "").endswith("the provider lists him out")
    # the closing tells the absence itself, or he plays
    assert why("Sin Marc Gual, autor de 2 goles en 7 partidos, el Kairat Almaty tendrá que buscar otra referencia.", out) is None
    assert why("Without Marc Gual, scorer of 2 in 7, Kairat Almaty need another reference.", out, lang="en") is None
    assert why("La baja de su máximo goleador obliga al Kairat Almaty a buscar goles en otra parte.", out) is None
    fit = (item(3, "Marc Gual entrenó con normalidad y se espera que esté disponible ante el Twente."),)
    assert why(lab, fit) is None, "the Zabiri case: fit"
    assert why(lab, (item(4, "Marc Gual no estará disponible.", status="RUMOR"),)) is None, "a rumour is not told"
    assert why(lab, (item(5, "Dani Pacheco no estará disponible."),)) is None, "another player"
    assert why(lab, (item(6, "Marc Gual no estará disponible.", kind="coach"),)) is None, "press about something else: not who plays"
    doubt = fact("P:absences.away.1", "absence", "away", player="Marc Gual", status="doubtful", kind="injury")
    assert why(lab, (), doubt) is None, "a doubt is not an absence"
    assert v4.extra_check(SentenceOut(text=lab, refs=["P:fixture"]), "es", "closing", NarrativeInput(
        1, 1, AT, "s", "Twente", "Kairat Almaty", "Conference League", (scorer,), out, {}, version=v4.VERSION, translate=False,
        edition="advanced")) is None, "a closing that does not cite him"


def test_the_v4_names_its_players_as_the_facts_do_ia474() -> None:
    """IA-474 on the v4's paragraphs: the same rewrite, whatever the sections."""
    facts = (fact("P:absences.home.1", "absence", "home", player="V. Osimhen", status="out", kind="injury"),)
    of = NarrativeInput(1, 1, AT, "s", "Napoli", "Inter", "Serie A", facts, (), {}, version=v4.VERSION, translate=False, edition="basic")
    body: dict[str, list[dict[str, Any]]] = {k: [] for k in v4.SECTIONS}
    out = v4.NarrativeOutV4.model_validate({lang: {**body, "availability": [S(text, "P:absences.home.1")]}
                                            for lang, text in (("es", "Victor Osimhen es baja."), ("en", "Victor Osimhen is out."))})
    new = job.fact_names(out, of)
    assert new.es.availability[0].text == "V. Osimhen es baja." and new.en.availability[0].text == "V. Osimhen is out."
    assert new.es.availability[0].refs == ["P:absences.home.1"], "only the text changes"
