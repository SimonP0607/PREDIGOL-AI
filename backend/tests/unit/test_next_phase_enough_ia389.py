"""IA-389 (PM-05-08, «la importancia del partido»): WHAT A SIDE'S LAST MATCH MUST GIVE IT TO GO THROUGH, WHATEVER THE OTHERS DO, WRITTEN
BY THE CODE. The packet proves, for a side playing its last match of the stage, the least result of that match that puts it in the
places of the competition's own next phase whatever the other matches give (``ctx.next_phase_with``: this match's result fixed, every
other match left counted as a win for every other side, ties against the claim, the calendar agreeing with the table); the story keeps
it as a fact only the code tells (``story.enough_facts``) and the code writes it after the sides already through (``job.enough_told``):
«Si gana, Brighton se clasifica para la siguiente fase del torneo, pase lo que pase en los demás partidos.» Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.ai import packet, views
from fbi.api.services import reading, story
from fbi.narrative import job as un

from .test_next_phase_secured_ia376 import NEXT, POINTS, TOP, WORDS, _calendar, _table
from .test_user_narrative import BY_MODEL, FACTS, LIV, MU, good, inp, verdict


def enough(team: int, rival: int, gain: int, points: list[int] = POINTS, **changes: Any) -> bool | None:
    total, left = changes.pop("calendar", _calendar())
    return ctx.next_phase_with(_table(points, **changes), team, rival, total, left, gain=gain)


# A league phase of six (``POINTS``: 13, 12, 10, 8, 4, 1 after five of six matches), two to the round of 16, two to the knock-out
# play-offs, two out - the places of the next phase are the first four.

@pytest.mark.parametrize(("team", "rival", "gain", "expected", "why"), [
    (5, 6, ctx.WIN, False, "the 5th wins: 7 - the 1st (16), the 2nd (15), the 3rd (13) and the 4th (11) can all end above"),
    (5, 4, ctx.WIN, False, "the 5th beats the 4th: 7 - the 4th stays on 8, above it, with the first three: 5th at worst"),
    (5, 4, ctx.DRAW, False, "a draw with the 4th: 5 - the 4th ends on 9, above, and the first three too"),
    (4, 5, ctx.DRAW, True, "the 4th draws with the 5th: 9 - the 5th ends on 5; only the first three can end level or above"),
    (4, 6, ctx.DRAW, True, "the 4th draws with the 6th: 9 - the 5th reaches 7, below"),
    (4, 3, ctx.DRAW, True, "the 4th draws with the 3rd: 9 - the 3rd ends on 11, above, with the 1st and the 2nd: 4th at worst"),
    (6, 5, ctx.WIN, False, "the last wins: 4 - it cannot reach the places"),
])
def test_a_result_is_enough_when_even_with_every_other_side_winning_the_side_stays_in(team: int, rival: int, gain: int,
                                                                                      expected: bool, why: str) -> None:
    assert enough(team, rival, gain) is expected, why


def test_a_tie_goes_against_the_claim() -> None:
    level = [13, 12, 10, 8, 6, 1]
    # the 4th draws with the 6th: 9 - the 5th, on 6, wins its own and draws level on 9: it may end 4th on a tie-break
    assert enough(4, 6, ctx.DRAW, level) is False, "level with what the 5th can reach: not enough"
    assert enough(4, 6, ctx.WIN, level) is True, "a win: 11 - the 5th reaches 9, below"
    # the 5th beats the 4th: 8 against the 4th's 8 - level, not above
    assert enough(5, 4, ctx.WIN, [13, 12, 10, 8, 5, 1]) is False


def test_the_opponent_gets_only_this_matchs_points() -> None:
    table = [13, 12, 10, 6, 4, 1]
    # beating the 4th, the 5th (4 points) ends on 7 and the 4th stays on 6, below: only the first three can end above
    assert enough(5, 4, ctx.WIN, table) is True
    # the same win over the 6th: the 4th wins its own match and ends on 9, above - the 5th could end 5th
    assert enough(5, 6, ctx.WIN, table) is False


def test_said_only_of_the_sides_last_match_of_the_stage() -> None:
    total, left = _calendar(n=7, played=5)
    assert enough(4, 5, ctx.DRAW, calendar=(total, left)) is None, "two matches left: not its last"
    total, left = _calendar()
    left[5], total[5] = 0, 5
    assert enough(4, 5, ctx.DRAW, calendar=(total, left)) is None, "the opponent has no match left: not this match"


@pytest.mark.parametrize(("change", "why"), [
    ({"played": 4}, "the table is a match behind the calendar"),
    ({"calendar": (dict.fromkeys(range(1, 6), 6), dict.fromkeys(range(1, 6), 1))}, "a side of the table with no match on the calendar"),
])
def test_nothing_is_said_when_the_table_and_the_calendar_disagree(change: dict[str, Any], why: str) -> None:
    assert enough(4, 5, ctx.DRAW, **change) is None, why


def test_nothing_is_said_of_a_table_that_does_not_read_as_one() -> None:
    assert enough(4, 5, ctx.DRAW, [13, 12, 10, 11, 4, 1]) is None, "points not in the order of the ranks"
    rows = _table()
    rows[3] = ctx.TableRow(4, 3, 8, 5, NEXT)
    assert ctx.next_phase_with(rows, 4, 5, *_calendar(), gain=ctx.DRAW) is None, "a rank twice"
    assert ctx.next_phase_with(_table(), 99, 5, *_calendar(), gain=ctx.WIN) is None, "a side not in the table"
    assert ctx.next_phase_with(_table(), 4, 99, *_calendar(), gain=ctx.WIN) is None, "an opponent not in the table"
    assert ctx.next_phase_with(_table(), 4, 4, *_calendar(), gain=ctx.WIN) is None, "a side against itself"
    assert ctx.next_phase_with(_table(), 4, 5, *_calendar(), gain=2) is None, "a result that is neither a win nor a draw"
    every = dict.fromkeys(range(1, 7), TOP)
    assert enough(4, 5, ctx.DRAW, words=every) is None, "every side goes through: nothing to win"


def test_only_the_places_of_the_competitions_own_next_phase_from_the_top() -> None:
    league = {1: "Promotion - Champions League (League phase)", 2: "Promotion - Europa League (League phase)", 6: "Relegation"}
    assert enough(2, 3, ctx.WIN, words=league) is None, "a league's places abroad are another kind (europe)"
    title_above = {1: "Champion", 2: NEXT, 3: NEXT, 4: NEXT}
    assert enough(4, 5, ctx.DRAW, words=title_above) is None, "the places do not start at the first place"
    assert enough(4, 5, ctx.DRAW, words={}) is None, "a table with no zones (IA-375: a season nobody reviewed)"
    assert {ctx.zone_kind(w, r, table=ctx.table_zones(WORDS.values())) for r, w in WORDS.items()} == {"playoff"}


P2 = [13, 12, 10, 6, 4, 1]
"""The table of the story's tests: the 4th (6 points) goes through with a draw against the 5th (7, the 5th 5); the 5th (4 points), by
beating the 4th (7 against 6). Neither has secured anything, and neither is out of reach."""


def content(*, block: dict[str, Any] | None = None, teams: tuple[int, int] = (4, 5), remaining: int = 1,
            played: tuple[int, int] = (5, 5), secured: dict[str, Any] | None = None) -> dict[str, Any]:
    """The blocks of a packet the story reads: the round, each side's stakes and row, and the ``table_enough`` block."""
    table = _table(P2)
    out: dict[str, Any] = {"fixture": {"round": "League Stage - 6", "home": {"name": MU}, "away": {"name": LIV}},
                           "stakes": {}, "standings": {}}
    for side, me, p in (("home", teams[0], played[0]), ("away", teams[1], played[1])):
        st = ctx.stakes(table, me, remaining, whole=True)
        assert st is not None
        out["stakes"][side] = st.as_json()
        out["standings"][side] = {"rank": me, "points": P2[me - 1] if p else 0, "played": p}
    out["table_enough"] = block if block is not None else {"version": packet.TABLE_ENOUGH, "basis": "whole_calendar",
                                                           "home": "draw", "away": "win"}
    if secured is not None:
        out["table_secured"] = secured
    return out


def test_the_story_keeps_the_fact_of_each_side_with_its_least_result() -> None:
    facts = story.enough_facts(content())
    assert [(f.ref, f.section, f.code, f.params) for f in facts] == [
        ("P:table_enough.home", "home", story.ENOUGH_CODE, {"side": "home", "team": MU, "result": "draw"}),
        ("P:table_enough.away", "away", story.ENOUGH_CODE, {"side": "away", "team": LIV, "result": "win"})]
    assert story.ENOUGH_CODE in story.CODE_ONLY


@pytest.mark.parametrize(("changes", "kept", "why"), [
    ({"block": {"home": "draw"}}, ["home"], "a side the packet said nothing of"),
    ({"block": {"home": "lose", "away": "win"}}, ["away"], "a result the block cannot name"),
    ({"block": {}}, [], "no side"),
    ({"remaining": 2}, [], "not their last match of the stage"),
    ({"played": (0, 5)}, ["away"], "a side with no match and no point in its table yet"),
    ({"secured": {"home": True}}, ["away"], "a side already told to be through (IA-376)"),
])
def test_the_story_keeps_nothing_else(changes: dict[str, Any], kept: list[str], why: str) -> None:
    assert [f.section for f in story.enough_facts(content(**changes))] == kept, why


def test_a_side_the_table_already_calls_settled_is_not_told() -> None:
    blocks = content()
    blocks["stakes"]["home"] = {**blocks["stakes"]["home"], "pressure": "settled", "settled": True}
    assert [f.section for f in story.enough_facts(blocks)] == ["away"]


def _with(**changes: Any) -> tuple[story.Fact, ...]:
    return (*FACTS, *story.enough_facts(content(**changes)))


def test_the_code_writes_it_in_both_languages_home_first() -> None:
    told = un.enough_told(inp(facts=_with()))
    assert told == {
        "es": [{"text": f"A {MU} le basta un empate para clasificarse para la siguiente fase del torneo, pase lo que pase en los demás "
                        "partidos.", "refs": ["P:table_enough.home"], "by": un.BY_CODE},
               {"text": f"Si gana, {LIV} se clasifica para la siguiente fase del torneo, pase lo que pase en los demás partidos.",
                "refs": ["P:table_enough.away"], "by": un.BY_CODE}],
        "en": [{"text": f"A draw is enough for {MU} to go through to the next phase of the competition, whatever happens in the other "
                        "matches.", "refs": ["P:table_enough.home"], "by": un.BY_CODE},
               {"text": f"With a win, {LIV} goes through to the next phase of the competition, whatever happens in the other matches.",
                "refs": ["P:table_enough.away"], "by": un.BY_CODE}]}
    assert un.enough_told(inp(facts=FACTS)) == {"es": [], "en": []}, "no such fact: no sentence"
    assert un.enough_told(inp(version=BY_MODEL, facts=_with())) == {"es": [], "en": []}, (
        "a version whose model tells the table: none of the code's")


def test_it_comes_after_the_table_and_the_sides_already_through() -> None:
    blocks = content(block={"away": "win"}, secured={"home": True})
    told = un.code_told(inp(facts=(*FACTS, *story.secured_facts(blocks), *story.enough_facts(blocks))))
    texts = [x["text"] for x in told["es"]]
    assert texts[-2:] == [f"{MU} ya está clasificado para la siguiente fase del torneo.",
                          f"Si gana, {LIV} se clasifica para la siguiente fase del torneo, pase lo que pase en los demás partidos."], texts
    assert all(x["by"] == un.BY_CODE for x in told["es"] + told["en"]) and len(told["es"]) == len(told["en"])


def test_no_model_is_sent_it_and_the_chronicle_of_the_match_is_carried() -> None:
    plain, with_enough = inp(facts=FACTS), inp(facts=_with())
    assert story.ENOUGH_CODE not in {f["code"] for f in with_enough.body()["facts"]}, "the model is not sent it"
    assert with_enough.told == plain.told, "what the model is sent is the same: the chronicle shown is carried, no call (IA-353)"
    before = story.Story(facts=FACTS, caps={}, richness={}, news=(), thin=False)
    after = story.Story(facts=_with(), caps={}, richness={}, news=(), thin=False)
    assert after.hash != before.hash and after.unranked == before.unranked
    assert "table_enough" in views.CODE_BLOCKS and "table_enough" in reading.PACKET_BLOCKS
    assert "table_enough" not in views.model_view({"stakes": {}, "table_enough": {"home": "win"}})


def test_what_the_code_writes_passes_every_check_of_a_sentence_told_by_a_model() -> None:
    told = un.enough_told(inp(facts=_with()))
    story_ = inp(version=BY_MODEL, facts=_with(), news=())
    for lang in ("es", "en"):
        for x in told[lang]:
            sentence = un.SentenceOut(text=x["text"], refs=x["refs"])
            assert un.check_sentence(sentence, lang=lang, section="summary", inp=story_) is None, (lang, x["text"])
            assert un.FORBIDDEN[lang].search(un.fold(x["text"])) is None, "no word of certainty"
    for es, en in zip(told["es"], told["en"], strict=True):
        assert un._same_numbers(es["text"], en["text"], story_)


def test_the_checked_chronicle_ends_its_lead_with_it() -> None:
    v = verdict(good(), facts=_with())
    assert v.ok and v.content is not None, v.problems
