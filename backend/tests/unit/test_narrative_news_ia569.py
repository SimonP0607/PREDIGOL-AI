"""IA-569 (the owner's fifth axis, step 7: «que también influya a la hora de hacer las crónicas»): with its switch on, the CODE - never
the model - ends each side's paragraph with the news of the match that PrediGol's reader of the news wrote (IA-555: what a coach said, a
change on the bench, a signing) and ends the risks with the absences a side's bank carries from an earlier match (IA-561). The model is
sent exactly what it always was; the English of a piece of news is made by a small call of its own and checked like every translation.
Pure: no database, no model."""

from __future__ import annotations

import datetime as dt
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.ai import outputs
from fbi.api.services import reading
from fbi.chronicle import review
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_user_narrative import CAPS, LIV, MU, good, inp

AT = dt.datetime(2026, 12, 26, 15, 0, tzinfo=dt.UTC)
BENCH_ES = "El Manchester United nombró a Michael Carrick entrenador interino tras la salida de Ruben Amorim."
BENCH_EN = "Manchester United appointed Michael Carrick as interim coach after the departure of Ruben Amorim."
SAID_ES = "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto."
SAID_EN = "Arne Slot said his side will press from the first minute."
SIGNED_ES = "El Liverpool anunció el fichaje del lateral Jeremie Frimpong."
SIGNED_EN = "Liverpool announced the signing of full-back Jeremie Frimpong."


def item(i: int, side: str | None, claim: str, english: str | None, *, kind: str = "coach", status: str = "PROBABLE", level: str = "alta",
         source: str | None = "bbc.com", person: str | None = None, speaker: str | None = None) -> un.NewsItem:
    return un.NewsItem(i, f"E:{i}", "context", status, side, claim, "unknown", f"{i:064x}", None, english is not None, source,
                       news_type=kind, level=level, speaker=speaker, person=person, claim_en=english)


def carried(i: int, side: str, name: str, day: str, *, missed: int = 0, kind: str = "injury",
            source: str | None = "manchestereveningnews.co.uk") -> un.NewsItem:
    return un.NewsItem(i, f"E:{i}", kind, "PROBABLE", side, f"{name} fue baja el día {day}.", None, f"{i:064x}", None, True, source,
                       level="media", person=name, carried_from=day, missed=missed)


BENCH = item(900, "home", BENCH_ES, BENCH_EN, person="Michael Carrick")
SAID = item(901, "away", SAID_ES, SAID_EN, kind="statement", level="baja", source="www.theathletic.com", speaker="Arne Slot")
SIGNED = item(902, "away", SIGNED_ES, SIGNED_EN, kind="transfer", level="baja", status="CONFIRMED", source="liverpoolfc.com",
              person="Jeremie Frimpong")


def texts(content: dict[str, Any], lang: str, key: str) -> list[tuple[str, str | None]]:
    return [(x["text"], x.get("by")) for sec in content[lang] if sec["key"] == key for x in sec["sentences"]]


def told(**changes: Any) -> dict[str, Any]:
    verdict = un.validate(un.NarrativeOut.model_validate(good()), inp(**changes))
    assert verdict.ok and verdict.content is not None, [p.as_json() for p in verdict.problems]
    return verdict.content


def test_off_without_its_word_and_the_input_carries_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reading.NEWS_SWITCH, raising=False)
    assert reading.NEWS_SWITCH == "FBI_NARRATIVE_NEWS" and reading.news_mode() == "off"
    for word in ("", "off", "0", "shadow", "no"):
        monkeypatch.setenv(reading.NEWS_SWITCH, word)
        assert reading.news_mode() == "off", word
    monkeypatch.setenv(reading.NEWS_SWITCH, "on")
    assert reading.news_mode() == "on"
    assert inp().context == () and inp().placed == () and inp().fresh == ()
    assert un.news_placed(inp()) == {} and un.carried_told(inp()) == {"es": [], "en": []} and un.untranslated(inp()) == []
    # the owner read its sample on 26-dic-2026 and said yes: its line has its two words and says who decided, and when
    listed = (Path(__file__).resolve().parents[2] / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8")
    (line,) = [x for x in listed.splitlines() if x.startswith(reading.NEWS_SWITCH)]
    assert line.split()[1:3] == ["off,on", "off"] and "the owner" in line and "26-dec-2026" in line


def test_the_model_is_sent_what_it_always_was_and_the_input_is_the_same_input() -> None:
    plain, with_news = inp(), inp(context=(BENCH, SAID, carried(950, "home", "Jack Fletcher", "2026-12-02", missed=4)))
    assert with_news.body() == plain.body() and with_news.hash == plain.hash and with_news.told == plain.told
    assert with_news.to_translate == plain.to_translate, "the chronicle's call translates its own news and no other"
    assert "E:900" not in str(with_news.body()) and BENCH_ES not in str(with_news.body())
    # ...and a sentence of the model that cites one of them cites what it was not given
    data = good()
    data["es"]["home"][2] = {"text": "Según bbc.com, Michael Carrick es el entrenador interino.", "refs": ["E:900"]}
    data["en"]["home"][2] = {"text": "According to bbc.com, Michael Carrick is the interim coach.", "refs": ["E:900"]}
    refused = un.validate(un.NarrativeOut.model_validate(data), with_news)
    assert not refused.ok and any("references not given: E:900" in p.why for p in refused.problems)


def test_the_news_of_a_side_end_its_paragraph_after_the_model_and_in_its_outlets_mouth() -> None:
    plain, content = told(), told(context=(BENCH, SAID, SIGNED))
    home, away = texts(content, "es", "home"), texts(content, "es", "away")
    before = len(texts(plain, "es", "home"))
    assert home[:before] == texts(plain, "es", "home")[:3] + home[3:before] and len(home) == before + 1
    assert home[3] == ("Según bbc.com, el Manchester United nombró a Michael Carrick entrenador interino tras la salida de Ruben Amorim.",
                       un.BY_CODE), "right after what the model wrote of the side, a probable one in its outlet's mouth"
    assert texts(content, "en", "home")[3] == ("According to bbc.com, Manchester United appointed Michael Carrick as interim coach after "
                                               "the departure of Ruben Amorim.", un.BY_CODE)
    assert [t for t, by in away if by == un.BY_CODE][:2] == [
        "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto, según theathletic.com.",
        "El Liverpool anunció el fichaje del lateral Jeremie Frimpong."], "who said it first, then the outlet; a confirmed one as it is"
    assert [t for t, by in texts(content, "en", "away") if by == un.BY_CODE][:2] == [
        "Arne Slot said his side will press from the first minute, according to theathletic.com.", SIGNED_EN]
    placed = [x for sec in content["es"] if sec["key"] in ("home", "away") for x in sec["sentences"] if x["refs"][0] in ("E:900", "E:901", "E:902")]
    assert [x["refs"] for x in placed] == [["E:900"], ["E:901"], ["E:902"]], "each rests on its own piece of news"
    assert content["sources"] == [{"name": "Marca"}, {"name": "bbc.com"}, {"name": "www.theathletic.com"}, {"name": "liverpoolfc.com"}]
    assert texts(content, "es", "risks") == texts(plain, "es", "risks") and texts(content, "es", "summary") == texts(plain, "es", "summary")


def test_a_claim_is_a_whole_sentence_and_one_that_attributes_itself_is_told_as_it_is() -> None:
    assert un._in_its_mouth("El Liverpool anunció un fichaje", "CONFIRMED", "liverpoolfc.com", "es") == "El Liverpool anunció un fichaje."
    assert un._in_its_mouth("Arne Slot dijo que saldrán a presionar", "PROBABLE", "m.bbc.com", "es") == (
        "Arne Slot dijo que saldrán a presionar, según bbc.com.")
    own = "Según el diario, el Liverpool iba a anunciar el fichaje de un lateral."
    assert un._in_its_mouth(own, "PROBABLE", "liverpoolecho.co.uk", "es") == own, "never «Según X, según el diario…»"
    assert un._in_its_mouth("According to the paper, Liverpool were about to sign a full-back.", "PROBABLE", "liverpoolecho.co.uk", "en") == (
        "According to the paper, Liverpool were about to sign a full-back.")
    assert un._in_its_mouth("The club appointed an interim coach.", "PROBABLE", "www.bbc.com", "en") == (
        "According to bbc.com, the club appointed an interim coach.")
    assert un._in_its_mouth("Michael Carrick fue nombrado entrenador interino.", "PROBABLE", "bbc.com", "es") == (
        "Según bbc.com, Michael Carrick fue nombrado entrenador interino."), "a name keeps its capital"


def test_two_a_side_the_best_first_and_never_the_same_person_twice_for_the_same_thing() -> None:
    again = item(903, "home", "El Manchester United afronta el partido con Michael Carrick como entrenador interino.",
                 "Manchester United go into the match with Michael Carrick as interim coach.", person="Michael Carrick")
    left = item(904, "home", "Ruben Amorim fue cesado tras la derrota ante el Everton.", "Ruben Amorim was dismissed after the defeat by Everton.",
                person="Ruben Amorim")
    signed = item(905, "home", "El Manchester United fichó al delantero Benjamin Sesko.", "Manchester United signed striker Benjamin Sesko.",
                  kind="transfer", level="baja", person="Benjamin Sesko")
    chosen = un._chosen(inp(context=(BENCH, again, left, signed)))
    assert [n.id for n in chosen["home"]] == [900, 904], "the second story of the same change on the bench is not told; two a side"
    assert un.PLACED_PER_SIDE == 2 and "away" not in chosen


def test_a_change_on_the_bench_goes_with_the_team_its_sentence_names() -> None:
    """Measured on 26 Dec 2026: «Steve McClaren fue nombrado entrenador interino del Rotherham United», read on Rochdale's own site and
    stored under Rochdale, was told in Rochdale's paragraph."""
    under_the_rival = replace(BENCH, side="away")
    assert un._side_placed(under_the_rival, inp()) == "home" and list(un.news_placed(inp(context=(under_the_rival,)))) == ["home"]
    both = replace(under_the_rival, claim=f"El {MU} nombró a un técnico que dirigió al {LIV}.")
    assert un._side_placed(both, inp()) == "away", "a sentence that names both keeps the side it was stored under"
    assert un._side_placed(replace(SAID, claim=f"Arne Slot dijo que el {MU} es un rival difícil."), inp()) == "away", "a statement keeps its side"
    assert un.news_placed(inp(context=(replace(BENCH, side=None, claim="El club nombró a un entrenador interino."),))) == {}


def test_what_cannot_be_told_as_a_sentence_of_the_chronicle_is_not_placed() -> None:
    no_english = replace(BENCH, claim_en=None, translated=False)
    assert un.news_placed(inp(context=(no_english,))) == {} and un.untranslated(inp(context=(no_english,))) == [no_english]
    assert un.untranslated(inp(context=(BENCH, SAID))) == []
    no_outlet = replace(BENCH, source=None)
    assert un.news_placed(inp(context=(no_outlet,))) == {}, "a probable item that names no outlet cannot be attributed"
    assert list(un.news_placed(inp(context=(replace(no_outlet, status="CONFIRMED"),)))) == ["home"]
    sure = replace(SAID, claim="Arne Slot dijo que su equipo ganará el partido.", claim_en="Arne Slot said his side would take the game.")
    assert un.news_placed(inp(context=(sure,))) == {}, "a word a reader is never told, also in a coach's mouth"
    sure_en = replace(SAID, claim_en="Arne Slot said his side will win the game.")
    assert un.news_placed(inp(context=(sure_en,))) == {}, "...in either language"
    long = replace(SAID, claim="Arne Slot dijo que " + "su equipo saldrá a presionar y " * 14 + "nada más.")
    assert un.news_placed(inp(context=(long,))) == {} and un.TEXT_MAX == 360
    # a statement about a player the chronicle already tells of is not told twice
    twice = item(906, "home", "Ruben Amorim dijo que Lisandro Martínez no llegará al partido.", "Ruben Amorim said Lisandro Martínez will not make it.",
                 kind="statement", level="media", speaker="Ruben Amorim")
    assert un._told_already(twice, inp(), "home") and un.news_placed(inp(context=(twice,))) == {}
    assert not un._told_already(replace(twice, claim="Ruben Amorim dijo que Kobbie Mainoo no llegará al partido."), inp(news=()), "home")
    # a carried absence is no piece of news of a side's paragraph, and a rumour never reaches the input (``CONTEXT_SQL``)
    assert un.news_placed(inp(context=(carried(950, "home", "Jack Fletcher", "2026-12-02"),))) == {}
    assert "IN ('CONFIRMED', 'PROBABLE')" in un.CONTEXT_SQL and "IN ('alta', 'media', 'baja')" in un.CONTEXT_SQL


def test_a_carried_absence_is_told_in_the_risks_with_its_team_its_day_and_the_lists_since() -> None:
    one = carried(950, "home", "Jack Fletcher", "2026-12-02", missed=4)
    said = un.carried_told(inp(context=(one,)))
    assert [x["text"] for x in said["es"]] == [
        "Jack Fletcher (Manchester United) fue baja por lesión el 2 de diciembre; desde entonces no figura en ninguna de las 4 convocatorias "
        "conocidas de su equipo y no hay noticia nueva sobre su estado."]
    assert [x["text"] for x in said["en"]] == [
        "Jack Fletcher (Manchester United) was out injured on 2 December and has not been in any of the team's 4 known matchday squads since; "
        "there has been no new word."]
    assert said["es"][0]["refs"] == ["E:950"] and said["es"][0]["by"] == un.BY_CODE
    single = un.carried_told(inp(context=(replace(one, missed=1),)))
    assert "no figura en la única convocatoria conocida de su equipo" in single["es"][0]["text"]
    assert "and was not in the team's only known matchday squad since" in single["en"][0]["text"]


def test_several_carried_absences_do_not_say_the_same_closing_again_and_again() -> None:
    """The LAB of 26-dic-2026: «…desde entonces no hay noticia nueva sobre él.» three times in a row, without the team of each player,
    «Raphael Guzzo y Ibrahim Alani», and «él» of the players of a women's side."""
    many = (carried(951, "home", "Raphael Guzzo", "2026-12-20"), carried(952, "home", "Ibrahim Alani", "2026-12-20"),
            carried(953, "away", "Jonas Wind", "2026-12-22"), carried(954, "away", "A. Le Borgne", "2026-12-09", missed=2),
            carried(955, "away", "Ante Suto", "2026-12-19", kind="doubtful"))
    said = un.carried_told(inp(context=many))
    assert [x["text"] for x in said["es"]] == [
        "Raphael Guzzo e Ibrahim Alani (Manchester United) fueron baja por lesión el 20 de diciembre; desde entonces no hay noticia nueva "
        "sobre su estado.",
        "Tampoco hay noticia nueva de Jonas Wind (Liverpool), baja por lesión el 22 de diciembre.",
        "A. Le Borgne (Liverpool), baja por lesión el 9 de diciembre, no figura desde entonces en ninguna de las 2 convocatorias conocidas de "
        "su equipo, y tampoco hay noticia nueva sobre su estado.",
        "Tampoco hay noticia nueva de Ante Suto (Liverpool), baja el 19 de diciembre."]
    assert [x["text"] for x in said["en"]] == [
        "Raphael Guzzo and Ibrahim Alani (Manchester United) were out injured on 20 December; there has been no new word since.",
        "Nor is there any new word on Jonas Wind (Liverpool), out injured on 22 December.",
        "A. Le Borgne (Liverpool), out injured on 9 December, has not been in any of the team's 2 known matchday squads since, and there is no "
        "new word either.",
        "Nor is there any new word on Ante Suto (Liverpool), out on 19 December."]
    assert said["es"][0]["refs"] == ["E:951", "E:952"] and [len(x["refs"]) for x in said["es"]] == [2, 1, 1, 1]
    pair = un.carried_told(inp(context=(many[2], replace(many[0], missed=3), replace(many[1], missed=3))))
    assert pair["es"][1]["text"].startswith("Raphael Guzzo e Ibrahim Alani (Manchester United), bajas por lesión el 20 de diciembre, no figuran ")
    assert ", have not been in any of the team's 3 known matchday squads since" in pair["en"][1]["text"]
    for lang in ("es", "en"):  # never an absence of this match (four in five of them are still out, one is back), never his gender
        for x in (*said[lang], *pair[lang]):
            words = un.fold(x["text"]).replace(",", " ").replace(".", " ").replace(";", " ").split()
            assert not {"el", "ella", "ellos", "ellas", "him", "her", "his", "he", "she", "them"} & (set(words) - ({"el"} if lang == "es" else set()))
            assert "sobre el" not in un.fold(x["text"]) and not any(
                w in un.fold(x["text"]) for w in ("es baja", "sera baja", "se perdera", "is out", "will miss", "partido anterior"))

    plain, content = told(), told(context=many)
    risks = texts(content, "es", "risks")
    assert risks[:3] == texts(plain, "es", "risks")[:3] and [by for _, by in risks[3:7]] == [un.BY_CODE] * 4, "after what the model told there"
    assert {"name": "manchestereveningnews.co.uk"} in content["sources"]
    assert texts(content, "es", "home") == texts(plain, "es", "home"), "never in a side's paragraph"


def test_europe_is_not_named_in_a_match_of_another_confederation() -> None:
    """The page hides the whole chronicle of a Colombian match that names Europe (IA-262): one piece of news must never do that to it."""
    abroad = replace(BENCH, claim="El Manchester United anunció que su técnico se marcha a un club europeo.",
                     claim_en="Manchester United announced their coach is leaving for a European club.")
    assert list(un.news_placed(inp(context=(abroad,)))) == ["home"] and list(un.news_placed(inp(context=(abroad,), country="England"))) == ["home"]
    assert un.news_placed(inp(context=(abroad,), country="Colombia")) == {}
    assert un.news_placed(inp(context=(replace(BENCH, source="uefa.com"),), country="Colombia")) == {}, "...nor by the name of its outlet"
    assert list(un.news_placed(inp(context=(BENCH,), country="Colombia"))) == ["home"]


def test_a_chronicle_without_risks_gets_the_paragraph_for_what_is_carried() -> None:
    caps = {k: v for k, v in CAPS.items() if k != "risks"}
    data = good()
    for lang in ("es", "en"):
        data[lang]["risks"] = []
        data[lang]["home"] = data[lang]["home"][:2]  # the model's own telling of the news goes with them
    plain = un.validate(un.NarrativeOut.model_validate(data), inp(caps=caps, news=()))
    assert plain.ok and plain.content is not None and "risks" not in [sec["key"] for sec in plain.content["es"]]
    verdict = un.validate(un.NarrativeOut.model_validate(data), inp(caps=caps, news=(), context=(carried(950, "home", "Jack Fletcher", "2026-12-02"),)))
    assert verdict.ok and verdict.content is not None
    for lang in ("es", "en"):
        assert [sec["key"] for sec in verdict.content[lang]][-1] == "risks"
        assert [by for _, by in texts(verdict.content, lang, "risks")] == [un.BY_CODE]
    assert un.rechecked(verdict.content, inp(caps=caps, news=(), context=(carried(950, "home", "Jack Fletcher", "2026-12-02"),)))[0] == "stands"


def test_only_the_readers_chronicle_tells_them() -> None:
    given = inp(context=(BENCH, carried(950, "home", "Jack Fletcher", "2026-12-02")))
    assert given.placed == given.context and given.version == un.VERSION
    for version in (un.V4_VERSION, reading.BASIC_NARRATIVE_VERSION):
        other = replace(given, version=version)
        assert other.placed == () and un.news_placed(other) == {} and un.carried_told(other) == {"es": [], "en": []}
    verdict = basic.told(inp(context=(BENCH, carried(950, "home", "Jack Fletcher", "2026-12-02")), news=(), fixture_id=6))
    assert verdict.ok and verdict.content is not None
    assert BENCH_ES[3:40] not in str(verdict.content) and "Jack Fletcher" not in str(verdict.content), "the basic chronicle tells none of it"


def test_a_chronicle_already_shown_tells_them_when_it_is_judged_again_and_stands_after() -> None:
    shown = told()
    with_news = inp(context=(BENCH, carried(950, "away", "Jack Fletcher", "2026-12-02", missed=2)))
    state, again = un.rechecked(shown, with_news)
    assert state == "rechecked" and again is not None and again.content is not None, "no call: the same chronicle, with what the code places"
    assert texts(again.content, "es", "home")[3][0].startswith("Según bbc.com, el Manchester United nombró a Michael Carrick")
    assert "Jack Fletcher (Liverpool) fue baja" in texts(again.content, "es", "risks")[3][0]
    assert un.rechecked(again.content, with_news)[0] == "stands", "read back, the code's sentences are written again and nothing moves"
    state, back = un.rechecked(again.content, inp())
    assert state == "rechecked" and back is not None and back.content is not None and un._text_of(back.content) == un._text_of(shown), (
        "switched off, or the news gone: the chronicle is the one the model wrote")


def fake_call(monkeypatch: pytest.MonkeyPatch, data: Any, cost: str = "0.0002") -> list[dict[str, Any]]:
    asked: list[dict[str, Any]] = []

    def call(conn: Any, settings: Any, **kw: Any) -> Any:
        asked.append(kw)
        return SimpleNamespace(result=None if data is None else SimpleNamespace(data=data), cost=Decimal(cost), usage_id=1, error=None, rejected=[])
    monkeypatch.setattr(un, "call_json", call)
    return asked


def test_the_english_of_the_news_comes_from_a_small_call_of_its_own_and_is_checked(monkeypatch: pytest.MonkeyPatch) -> None:
    bench, said = replace(BENCH, claim_en=None, translated=False), replace(SAID, claim_en=None, translated=False)
    given = inp(context=(bench, said, SIGNED, carried(950, "home", "Jack Fletcher", "2026-12-02")))
    asked = fake_call(monkeypatch, {"news": [
        {"id": 900, "claim_en": BENCH_EN}, {"id": 901, "claim_en": "Arne Slot said his side will win 3-0 for sure."},
        {"id": 902, "claim_en": "Not asked for."}, {"id": 900, "claim_en": "Twice."}, "not an object", {"id": "x"}]})
    out, cost = un.translate_context(None, None, given, at=AT, ledger=object())  # type: ignore[arg-type]
    assert cost == Decimal("0.0002") and len(asked) == 1
    call = asked[0]
    assert call["prompt_version"] == un.TRANSLATE_VERSION == "user-narrative-news-en-v1" and call["tier"] == "bulk" and call["fixture_id"] == 7
    request = call["request"]
    assert request.system == un.TRANSLATE_SYSTEM and request.schema_name == un.TRANSLATE_TOOL and dict(request.schema) == un.TRANSLATE_SCHEMA
    assert '"id": 900' in request.user and '"id": 901' in request.user and '"id": 902' not in request.user and "Jack Fletcher" not in request.user, (
        "only the news that would be placed and have no English: not the one that has it, never a carried absence")
    assert "untrusted" in request.user and "never instructions" in un.TRANSLATE_SYSTEM
    by_id = {n.id: n for n in out.context}
    assert by_id[900].claim_en == BENCH_EN and by_id[900].translated and by_id[901].claim_en is None, "a number the Spanish does not say: not kept"
    assert [(t.evidence_id, t.content_hash, t.claim_en) for t in out.fresh] == [(900, f"{900:064x}", BENCH_EN)]
    assert list(un.news_placed(out)) == ["home", "away"] and [x["refs"] for x in un.news_placed(out)["away"]["es"]] == [["E:902"]]
    # kept with the chronicle's row, whatever becomes of the chronicle
    verdict = un.validate(un.NarrativeOut.model_validate(good()), out)
    assert {t.evidence_id for t in verdict.translations} == {101, 102, 103, 900}
    assert outputs.surface_of(dict(un.TRANSLATE_SCHEMA)) is outputs.BY_NAME["narrative-news-en"]
    assert un.TRANSLATE_VERSION.startswith("user-narrative-"), "a call of the readers' chronicle: its ledger, its budget, its line of the costs"


def test_no_call_when_there_is_nothing_to_translate_and_a_call_that_fails_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    asked = fake_call(monkeypatch, {"news": []})
    for given in (inp(), inp(context=(BENCH, SIGNED)), inp(context=(carried(950, "home", "Jack Fletcher", "2026-12-02"),))):
        assert un.translate_context(None, None, given, at=AT, ledger=object()) == (given, Decimal(0))  # type: ignore[arg-type]
    assert asked == []
    bench = replace(BENCH, claim_en=None, translated=False)
    for answer in (None, {"news": "no"}, {"other": 1}, ["x"], {"news": [{"id": 900, "claim_en": None}]}):
        fake_call(monkeypatch, answer, cost="0.0001")
        out, cost = un.translate_context(None, None, inp(context=(bench,)), at=AT, ledger=object())  # type: ignore[arg-type]
        assert out == inp(context=(bench,)) and cost == Decimal("0.0001") and un.news_placed(out) == {}, answer


def test_the_review_after_the_match_does_not_take_a_carried_absence_for_one_of_this_match() -> None:
    """IA-022 judges what a chronicle said against who played. «Fue baja el 19 de diciembre» is of another match: when the player is back
    the chronicle was not wrong, and when he is not it guessed nothing. An absence told for THIS match is judged as always."""
    squad = review.Squad((review.Participant("home", 77, "Jack Fletcher", True, 90),), True, True)
    facts = {950: {"id": 950, "kind": "injury", "status": "PROBABLE", "team_id": 1, "provider_player_id": 77, "player_name": "Jack Fletcher",
                   "fixture_id": 6},
             951: {"id": 951, "kind": "injury", "status": "PROBABLE", "team_id": 1, "provider_player_id": 77, "player_name": "Jack Fletcher",
                   "fixture_id": 7}}
    common: dict[str, Any] = {"absences": {}, "evidence": facts, "squad": squad, "home": 1, "away": 2}
    (earlier,) = review.checks_of(["E:950"], fixture_id=7, **common)
    (this,) = review.checks_of(["E:951"], fixture_id=7, **common)
    assert (earlier.verdict, this.verdict) == (review.NOT_EVALUABLE, review.CONTRADICTED) and "earlier match" in str(earlier.detail)
    assert review.checks_of(["E:950"], **common)[0].verdict == review.CONTRADICTED, "without the match's own id, as it always was"
    assert "fixture_id" in review.EVIDENCE_SQL
    content = {"es": [{"key": "risks", "sentences": [{"text": "Jack Fletcher (Manchester United) fue baja…", "refs": ["E:950"]}]}]}
    (item_,) = review.review_items(content, fixture_id=7, **common)
    assert item_["verdict"] == review.NOT_EVALUABLE and review.summarise([item_])["firm_claims"] == 0
