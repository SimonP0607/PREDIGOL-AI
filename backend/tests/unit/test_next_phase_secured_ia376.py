"""IA-376 (PM-05-08, «la importancia del partido»): A SIDE ALREADY THROUGH TO THE NEXT PHASE, WRITTEN BY THE CODE. The packet proves
that a side in the places of the competition's own next phase can no longer finish outside them (``ctx.next_phase_secured``: every
match left counted for every other side, ties against the claim, the calendar agreeing with the table); the story keeps it as a fact
only the code tells (``story.secured_facts``) and the code writes it after the table and the last match of the stage
(``job.secured_told``): «Brighton ya está clasificado para la siguiente fase del torneo.» Pure: no database, no model.

On 13-dic-2026, one match from the end of the league phase, 18 of the 36 sides of the Conference League and 8 of the 18 of the
women's Champions League could no longer finish outside the knock-out places."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.ai import packet, views
from fbi.api.services import reading, story
from fbi.narrative import job as un

from .test_user_narrative import BY_MODEL, FACTS, LIV, MU, good, inp, verdict

TOP = "Promotion - Conference League (Play Offs: 1/8-finals)"
NEXT = "Promotion - Conference League (Play Offs: 1/16-finals)"
WORDS = {1: TOP, 2: TOP, 3: NEXT, 4: NEXT}
"""A league phase of six as the provider words the Conference League's: two straight to the round of 16, two to the knock-out
play-offs, two out."""
POINTS = [13, 12, 10, 8, 4, 1]


def _table(points: list[int] = POINTS, played: int = 5, words: dict[int, str] = WORDS) -> list[ctx.TableRow]:
    return [ctx.TableRow(i + 1, i + 1, p, played, words.get(i + 1)) for i, p in enumerate(points)]


def _calendar(n: int = 6, played: int = 5) -> tuple[dict[int, int], dict[int, int]]:
    """Every side with ``n`` matches of the stage on the calendar, ``n - played`` of them still to play."""
    return dict.fromkeys(range(1, 7), n), dict.fromkeys(range(1, 7), n - played)


def secured(team: int, points: list[int] = POINTS, **changes: Any) -> bool | None:
    total, left = changes.pop("calendar", _calendar())
    return ctx.next_phase_secured(_table(points, **changes), team, total, left)


def test_the_tiers_of_the_next_phase_are_one_zone_the_playoff_kind() -> None:
    zones = ctx.table_zones(WORDS.values())
    assert {ctx.zone_kind(w, r, table=zones) for r, w in WORDS.items()} == {"playoff"}


@pytest.mark.parametrize(("team", "expected", "why"), [
    (1, True, "13 points: only the 2nd (15) and the 3rd (13) can end level or above - 3rd at worst"),
    (2, True, "12: the 1st, the 3rd (13) - 3rd at worst"),
    (3, True, "10: the 1st, the 2nd and the 4th (11) - 4th at worst, the last place of the zone"),
    (4, True, "8: the 1st, the 2nd and the 3rd - the 5th, 4 points with a match left, reaches 7"),
    (5, None, "out of the zone: nothing to secure"),
    (6, None, "out of the zone"),
])
def test_a_side_secures_the_zone_when_even_losing_it_cannot_be_pushed_out(team: int, expected: bool | None, why: str) -> None:
    assert secured(team) is expected, why


def test_a_tie_goes_against_the_claim() -> None:
    # the 5th on 5 points can reach 8, the 4th's points: level, it may finish above on a tie-break - the 4th has not secured the zone
    assert secured(4, [13, 12, 10, 8, 5, 1]) is False
    assert secured(3, [13, 12, 10, 8, 5, 1]) is True, "the 3rd: the 5th reaches 8, below its 10"


def test_every_match_left_is_counted_for_every_side() -> None:
    # two matches left: the 5th reaches 10 - the 4th and the 3rd (10, level) are no longer through
    total, left = _calendar(n=7, played=5)
    assert secured(3, calendar=(total, left)) is False
    assert secured(2, calendar=(total, left)) is True, "12: the 4th reaches 14, the 5th 10 - 4th at worst"
    # the matches a side has left are its own: a side with a postponed match has one more
    total, left = _calendar()
    total[5], left[5] = 7, 2
    assert secured(4, calendar=(total, left)) is False, "the 5th, a match in hand, reaches 10"


@pytest.mark.parametrize(("change", "why"), [
    ({"played": 4}, "the table is a match behind the calendar: played and what is left are not the whole calendar"),
    ({"calendar": (dict.fromkeys(range(1, 6), 6), dict.fromkeys(range(1, 6), 1))}, "a side of the table with no match on the calendar"),
])
def test_nothing_is_said_when_the_table_and_the_calendar_disagree(change: dict[str, Any], why: str) -> None:
    assert secured(3, **change) is None, why


def test_nothing_is_said_of_a_table_that_does_not_read_as_one() -> None:
    assert secured(3, [13, 12, 10, 11, 4, 1]) is None, "points not in the order of the ranks"
    rows = _table()
    rows[3] = ctx.TableRow(4, 3, 8, 5, NEXT)
    assert ctx.next_phase_secured(rows, 3, *_calendar()) is None, "a rank twice"
    assert ctx.next_phase_secured(_table(), 99, *_calendar()) is None, "a side not in the table"
    every = dict.fromkeys(range(1, 7), TOP)
    assert secured(3, words=every) is None, "every side goes through: no place to secure"


def test_only_the_places_of_the_competitions_own_next_phase() -> None:
    league = {1: "Promotion - Champions League (League phase)", 2: "Promotion - Europa League (League phase)", 6: "Relegation"}
    assert secured(1, words=league) is None, "a league's places abroad are another kind (europe)"
    title_above = {1: "Champion", 2: NEXT, 3: NEXT}
    assert secured(2, words=title_above) is None, "a zone above that the side could still go up to"
    assert secured(3, words={}) is None, "a table with no zones (IA-375: a season nobody reviewed)"


def test_the_story_keeps_the_fact_of_a_side_in_the_zone_that_has_secured_it() -> None:
    facts = story.secured_facts(content())
    assert [(f.ref, f.section, f.code, f.params) for f in facts] == [
        ("P:table_secured.home", "home", story.SECURED_CODE, {"side": "home", "team": MU}),
        ("P:table_secured.away", "away", story.SECURED_CODE, {"side": "away", "team": LIV})]
    assert story.SECURED_CODE in story.CODE_ONLY


def content(*, block: dict[str, Any] | None = None, teams: tuple[int, int] = (3, 4), whole: bool = True,
            played: tuple[int, int] = (5, 5)) -> dict[str, Any]:
    """The blocks of a packet the story reads: the round, each side's stakes and row, and the ``table_secured`` block."""
    table = _table()
    out: dict[str, Any] = {"fixture": {"round": "League Stage - 6", "home": {"name": MU}, "away": {"name": LIV}},
                           "stakes": {}, "standings": {}}
    for side, me, p in (("home", teams[0], played[0]), ("away", teams[1], played[1])):
        st = ctx.stakes(table, me, 1, whole=whole)
        assert st is not None
        out["stakes"][side] = st.as_json()
        out["standings"][side] = {"rank": me, "points": POINTS[me - 1] if p else 0, "played": p}
    out["table_secured"] = block if block is not None else {"version": packet.TABLE_SECURED, "basis": "whole_calendar",
                                                            "home": True, "away": True}
    return out


@pytest.mark.parametrize(("changes", "kept", "why"), [
    ({"block": {"home": True, "away": False}}, ["home"], "only the side that has secured it"),
    ({"block": {"home": True}}, ["home"], "a side the packet said nothing of"),
    ({"block": {}}, [], "no side"),
    ({"teams": (3, 5)}, ["home"], "the 5th is in no zone: whatever the block says, it is not told"),
    ({"played": (0, 5)}, ["away"], "a side with no match and no point in its table yet"),
])
def test_the_story_keeps_nothing_else(changes: dict[str, Any], kept: list[str], why: str) -> None:
    assert [f.section for f in story.secured_facts(content(**changes))] == kept, why


def test_a_side_the_table_already_calls_settled_is_not_told_twice() -> None:
    blocks = content()
    blocks["stakes"]["home"] = {**blocks["stakes"]["home"], "pressure": "settled", "settled": True}
    assert [f.section for f in story.secured_facts(blocks)] == ["away"], "«ya no puede salir de ella» is the table's own sentence"


def _with(**changes: Any) -> tuple[story.Fact, ...]:
    return (*FACTS, *story.secured_facts(content(**changes)))


def test_the_code_writes_it_in_both_languages_one_sentence_for_both_sides() -> None:
    both = un.secured_told(inp(facts=_with()))
    refs = ["P:table_secured.home", "P:table_secured.away"]
    assert both == {"es": {"text": f"{MU} y {LIV} ya están clasificados para la siguiente fase del torneo.", "refs": refs,
                           "by": un.BY_CODE},
                    "en": {"text": f"{MU} and {LIV} have already qualified for the next phase of the competition.", "refs": refs,
                           "by": un.BY_CODE}}
    one = un.secured_told(inp(facts=_with(block={"away": True})))
    assert one == {"es": {"text": f"{LIV} ya está clasificado para la siguiente fase del torneo.", "refs": ["P:table_secured.away"],
                          "by": un.BY_CODE},
                   "en": {"text": f"{LIV} has already qualified for the next phase of the competition.",
                          "refs": ["P:table_secured.away"], "by": un.BY_CODE}}
    assert un.secured_told(inp(facts=FACTS)) is None, "no such fact: no sentence"
    assert un.secured_told(inp(version=BY_MODEL, facts=_with())) is None, "a version whose model tells the table: none of the code's"


def test_e_before_a_name_that_sounds_i() -> None:
    told = un.secured_told(inp(home="Brighton", away="Inter Club d'Escaldes", facts=_with()))
    assert told is not None and told["es"]["text"].startswith("Brighton e Inter Club d'Escaldes ya están clasificados")


def test_it_comes_after_the_table() -> None:
    told = un.code_told(inp(facts=_with()))
    assert [x["text"][:24] for x in told["es"]] == [f"{MU} es 4.º, en plaza"[:24], f"{MU} y {LIV} ya están c"[:24]]
    assert all(x["by"] == un.BY_CODE for x in told["es"] + told["en"]) and len(told["es"]) == len(told["en"])


def test_no_model_is_sent_it_and_the_chronicle_of_the_match_is_carried() -> None:
    plain, with_secured = inp(facts=FACTS), inp(facts=_with())
    assert story.SECURED_CODE not in {f["code"] for f in with_secured.body()["facts"]}, "the model is not sent it"
    assert with_secured.told == plain.told, "what the model is sent is the same: the chronicle shown is carried, no call (IA-353)"
    before = story.Story(facts=FACTS, caps={}, richness={}, news=(), thin=False)
    after = story.Story(facts=_with(), caps={}, richness={}, news=(), thin=False)
    assert after.hash != before.hash and after.unranked == before.unranked, (
        "the story is another one (its chronicle is written again by the code), the same but for what only the code tells")


def test_what_the_code_writes_passes_every_check_of_a_sentence_told_by_a_model() -> None:
    told = un.secured_told(inp(facts=_with()))
    assert told is not None
    story_ = inp(version=BY_MODEL, facts=_with(), news=())
    for lang in ("es", "en"):
        sentence = un.SentenceOut(text=told[lang]["text"], refs=told[lang]["refs"])
        assert un.check_sentence(sentence, lang=lang, section="summary", inp=story_) is None, lang
        assert un.FORBIDDEN[lang].search(un.fold(told[lang]["text"])) is None, "no word of certainty"
    assert un._same_numbers(told["es"]["text"], told["en"]["text"], story_)


def test_the_checked_chronicle_ends_its_lead_with_it() -> None:
    v = verdict(good(), facts=_with())
    assert v.ok and v.content is not None, v.problems
    for lang, last in (("es", f"{MU} y {LIV} ya están clasificados para la siguiente fase del torneo."),
                       ("en", f"{MU} and {LIV} have already qualified for the next phase of the competition.")):
        lead = v.content[lang][0]["sentences"]
        assert lead[-1] == {"text": last, "refs": ["P:table_secured.home", "P:table_secured.away"], "by": un.BY_CODE}


def test_a_block_only_code_reads_and_the_reading_carries_for_the_story() -> None:
    assert "table_secured" in views.CODE_BLOCKS and "table_secured" in reading.PACKET_BLOCKS
    blocks = {"stakes": {}, "table_secured": {"home": True}}
    assert "table_secured" not in views.model_view(blocks), "the brief, which reads the packet whole, is not given it"


def test_the_stage_matches_of_each_side_as_of_the_packets_moment() -> None:
    from datetime import UTC, datetime

    at = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
    early, late = datetime(2026, 12, 1, 20, 0, tzinfo=UTC), datetime(2026, 12, 17, 20, 0, tzinfo=UTC)
    matches = [{"home_team_id": 1, "away_team_id": 2, "kickoff_at": early, "status_group": "finished"},
               {"home_team_id": 1, "away_team_id": 3, "kickoff_at": late, "status_group": "scheduled"},
               {"home_team_id": 2, "away_team_id": 3, "kickoff_at": early, "status_group": "postponed"},
               {"home_team_id": 2, "away_team_id": 1, "kickoff_at": late, "status_group": "finished"}]
    total, left = packet._stage_matches(matches, at)
    assert total == {1: 3, 2: 3, 3: 2}
    assert left == {1: 2, 2: 2, 3: 2}, "a postponed match is still to play; a match after the packet's moment too, whatever it says now"
