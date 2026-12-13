"""IA-268 (second audit, C-07): the paragraph chronicle ``user-narrative-v4``. Its plan of paragraphs from the story's facts and news, its
instruction (v3's rules, a fixed plan, paraphrase only) and the checks it adds to v3's. Pure."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

from fbi.api.services.story import Fact
from fbi.narrative import job, v4
from fbi.narrative.job import NarrativeInput, NewsItem, SentenceOut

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
    for code in job.GLOSSARY:
        assert f"- {code}:" in s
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
    assert caps["context"] == 3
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
