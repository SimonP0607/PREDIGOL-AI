"""IA-372 (PM-05-08, «la importancia del partido»): THE LAST MATCH OF THE STAGE, WRITTEN BY THE CODE. The packet already counts each
side's matches left in its stage and whether the calendar they were counted on is the whole stage (IA-347); the story keeps it as a
fact only the code tells (``story.last_facts``) and the code writes it after the table (``job.last_told``): «Es el último partido de
los dos en la fase de liga.» Pure: no database, no model.

On 13-dic-2026 the 27 matches of the last match day of the league phase of the Conference League and of the women's Champions League
(«League Stage - 6») had one match left for both sides, with the whole calendar known; no other match of the five days after."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.api.services import story
from fbi.narrative import job as un

from .test_user_narrative import BY_MODEL, FACTS, LIV, MU, good, inp, tie, verdict

WORDS = {1: "Promotion - Round of 16", 2: "Promotion - Round of 16", 3: "Promotion - Knockout Round Play-offs",
         4: "Promotion - Knockout Round Play-offs"}
"""A league phase of six: two straight to the round of 16, two to the play-off round, two out."""
POINTS = [13, 12, 10, 8, 4, 1]


def _table() -> list[ctx.TableRow]:
    return [ctx.TableRow(i + 1, i + 1, p, 5, WORDS.get(i + 1)) for i, p in enumerate(POINTS)]


def content(label: str | None = "League Stage - 6", *, left: tuple[int | None, int | None] = (1, 1), whole: bool = True,
            played: tuple[int, int] = (5, 5)) -> dict[str, Any]:
    """The blocks of a packet the story reads for the stage of a match: its round, each side's stakes (the 3rd at the 4th) and row."""
    table = _table()
    out: dict[str, Any] = {"fixture": {"round": label, "home": {"name": MU}, "away": {"name": LIV}}, "stakes": {}, "standings": {}}
    for side, me, n, p in (("home", 3, left[0], played[0]), ("away", 4, left[1], played[1])):
        st = ctx.stakes(table, me, n, whole=whole)
        assert st is not None
        out["stakes"][side] = st.as_json()
        out["standings"][side] = {"rank": me, "points": POINTS[me - 1] if p else 0, "played": p}
    return out


@pytest.mark.parametrize(("label", "words"), [
    ("League Stage - 6", ("la fase de liga", "the league phase")),
    ("League Phase - 8", ("la fase de liga", "the league phase")),
    ("Group Stage - 6", ("la fase de grupos", "the group stage")),
    ("Group B - 6", ("la fase de grupos", "the group stage")),
    ("Regular Season - 34", ("la fase regular", "the regular season")),
    ("Apertura - 17", ("el Apertura", "the Apertura")),
    ("Clausura - 19", ("el Clausura", "the Clausura")),
    ("Championship Round - 10", None),
    ("1st Phase - 10", None),
    ("Round of 16", None),
    ("Final", None),
    ("League Stage", None),
    (None, None),
])
def test_the_words_of_a_stage_are_told_only_when_they_are_known(label: str | None, words: tuple[str, str] | None) -> None:
    assert story.stage_words(label) == words


def test_both_sides_last_match_of_the_stage_with_the_whole_calendar_known() -> None:
    facts = story.last_facts(content())
    assert [(f.ref, f.section, f.code) for f in facts] == [("P:stakes.home.remaining", "home", story.LAST_CODE),
                                                           ("P:stakes.away.remaining", "away", story.LAST_CODE)]
    assert facts[0].params == {"side": "home", "team": MU, "remaining": 1, "stage_es": "la fase de liga",
                               "stage_en": "the league phase"}
    assert story.LAST_CODE in story.CODE_ONLY


@pytest.mark.parametrize(("changes", "why"), [
    ({"left": (1, 2)}, "a side with another match left (one postponed): the sentence is of the match, both sides or none"),
    ({"left": (2, 2)}, "two matches left"),
    ({"left": (None, 1)}, "matches left not known"),
    ({"whole": False}, "the calendar is not known to be the whole stage (IA-347): 16 of 30 rounds held reads «one left» too"),
    ({"label": "Championship Round - 10"}, "a stage whose words are not known"),
    ({"label": "Quarter-finals"}, "a knock-out round"),
    ({"played": (0, 5)}, "a side with no match and no point in its table yet"),
])
def test_nothing_is_told_otherwise(changes: dict[str, Any], why: str) -> None:
    assert story.last_facts(content(**changes)) == [], why


def _with_last(**changes: Any) -> tuple[story.Fact, ...]:
    return (*FACTS, *story.last_facts(content(**changes)))


def test_the_code_writes_it_in_both_languages_citing_both_sides() -> None:
    told = un.last_told(inp(facts=_with_last()))
    assert told == {"es": {"text": "Es el último partido de los dos equipos en la fase de liga.",
                           "refs": ["P:stakes.home.remaining", "P:stakes.away.remaining"], "by": un.BY_CODE},
                    "en": {"text": "It is both sides' last match of the league phase.",
                           "refs": ["P:stakes.home.remaining", "P:stakes.away.remaining"], "by": un.BY_CODE}}
    apertura = un.last_told(inp(facts=_with_last(label="Apertura - 17")))
    assert apertura is not None and apertura["es"]["text"] == "Es el último partido de los dos equipos en el Apertura."
    assert un.last_told(inp(facts=FACTS)) is None, "no such fact: no sentence"
    assert un.last_told(inp(facts=(*FACTS, story.last_facts(content())[0]))) is None, "one side alone: no sentence"
    assert un.last_told(inp(version=BY_MODEL, facts=_with_last())) is None, "a version whose model tells the table: none of the code's"


def test_it_comes_after_the_table_and_before_what_the_match_changes_and_a_second_leg() -> None:
    both = (*_with_last(), *tie(1, 2).facts[1:])
    told = un.code_told(inp(facts=both))
    assert [x["text"][:20] for x in told["es"]] == ["Manchester United es", "Es el último partido", "En el global, Manche"]
    assert all(x["by"] == un.BY_CODE for x in told["es"] + told["en"]) and len(told["es"]) == len(told["en"])


def test_no_model_is_sent_it_and_the_chronicle_of_the_match_is_carried() -> None:
    plain, with_last = inp(facts=FACTS), inp(facts=_with_last())
    assert story.LAST_CODE not in {f["code"] for f in with_last.body()["facts"]}, "the model is not sent it"
    assert with_last.told == plain.told, "what the model is sent is the same: the chronicle shown is carried, no call (IA-353)"
    before = story.Story(facts=FACTS, caps={}, richness={}, news=(), thin=False)
    after = story.Story(facts=_with_last(), caps={}, richness={}, news=(), thin=False)
    assert after.hash != before.hash and after.unranked == before.unranked, (
        "the story is another one (its chronicle is written again by the code), the same but for what only the code tells")


def test_what_the_code_writes_passes_every_check_of_a_sentence_told_by_a_model() -> None:
    told = un.last_told(inp(facts=_with_last()))
    assert told is not None
    story_ = inp(version=BY_MODEL, facts=_with_last(), news=())
    for lang in ("es", "en"):
        sentence = un.SentenceOut(text=told[lang]["text"], refs=told[lang]["refs"])
        assert un.check_sentence(sentence, lang=lang, section="summary", inp=story_) is None, lang
    assert un._same_numbers(told["es"]["text"], told["en"]["text"], story_)


def test_the_checked_chronicle_ends_its_lead_with_it() -> None:
    v = verdict(good(), facts=_with_last())
    assert v.ok and v.content is not None, v.problems
    for lang, last in (("es", "Es el último partido de los dos equipos en la fase de liga."),
                       ("en", "It is both sides' last match of the league phase.")):
        lead = v.content[lang][0]["sentences"]
        assert lead[-1] == {"text": last, "refs": ["P:stakes.home.remaining", "P:stakes.away.remaining"], "by": un.BY_CODE}
        assert lead[-2]["by"] == un.BY_CODE and lead[-2]["text"].startswith(MU), "after the table"
