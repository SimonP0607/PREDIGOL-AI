"""IA-354: WHAT THIS MATCH WOULD CHANGE IN THE TABLE, WRITTEN BY THE CODE. The table of the match's stage after each of its results
- the two sides on their new points, every other side on today's - is read by the stakes themselves (``context.after_match``); the
story keeps the moves that are certain (``story.move_facts``) and the code writes them at the end of the lead (``job.moves_told``):
a climb under its condition («con los demás equipos en sus puntos de hoy»), a fall only when it is one whatever the others do. No
model is sent those facts, and no model is given the packet's block. Pure: no database, no model.

Read on the provider's tables of 11-dic-2026 (55 matches with both sides in one table, each sentence beside its table): 14 moves in
12 matches, all climbs, all true as told - Bromley, 23rd with 14 points, out of the relegation zone with a win; Forte Virtus, 3rd
and level with the 2nd, into the promotion zone if it does not lose; Salisbury and Dorking Wanderers, level on 34: «el que gane
entraría en zona de ascenso». A fall for sure needs a direct rival right below the line, and that day had none: the falls below are
built by hand and proved by counting every result of the other sides."""

from __future__ import annotations

import itertools
import random
from collections.abc import Mapping
from typing import Any

from fbi.ai import context as ctx
from fbi.ai import packet, views
from fbi.api.services import reading, story
from fbi.narrative import job as un

from .test_user_narrative import BY_MODEL, FACTS, LIV, MU, F, good, inp, tie, verdict

TOP = {1: "Promotion - Champions League (League phase)", 2: "Promotion - Champions League (Qualification)",
       3: "Promotion - Europa League (Qualification)", 9: "Relegation - Division 2", 10: "Relegation - Division 2"}
"""A first division of ten: the leader, two places abroad, two down."""
SECOND = {1: "Promotion - Liga A", 2: "Promotion - Liga A", 3: "Promotion - Liga A (Play Offs)", 4: "Promotion - Liga A (Play Offs)",
          9: "Liga B (Relegation)", 10: "Relegation - Liga C"}
"""A second division of ten: two straight up, two to the play-offs, a relegation play-off and one straight down."""
POINTS = [30, 28, 27, 20, 19, 18, 17, 12, 11, 5]
HOME, AWAY = "Local", "Visitante"
PREMISE_ES, PREMISE_EN = un.OTHERS_AS_TODAY


def league(points: list[int], words: Mapping[int, str | None], played: int = 10) -> list[ctx.TableRow]:
    """A table by its points, best first: the team of id k is k-th."""
    return [ctx.TableRow(i + 1, i + 1, p, played, words.get(i + 1)) for i, p in enumerate(points)]


def content(table: list[ctx.TableRow], home: int, away: int, *, places: bool = False, group: str = "Liga", stage: str = "league",
            **kw: Any) -> dict[str, Any]:
    """The blocks of a packet the story reads for the table of a match, made as ``PacketBuilder._standings`` makes them."""
    by = {r.team_id: r for r in table}
    out: dict[str, Any] = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "stakes": {}, "standings": {},
                           "table_moves": {"version": packet.TABLE_MOVES, "basis": "this_match_alone", "group": group}}
    for side, me, other in (("home", home, away), ("away", away, home)):
        st = ctx.stakes(table, me, 10, with_places=places, uefa=kw.get("uefa", False), ineligible=kw.get("ineligible", frozenset()))
        assert st is not None
        out["stakes"][side] = st.as_json()
        out["standings"][side] = {"rank": by[me].rank, "points": by[me].points, "played": by[me].played, "group": group,
                                  "stage": stage, "teams": len(table)}
        out["table_moves"][side] = ctx.after_match(table, me, other, 10, with_places=places, **kw)
    return out


def moves(c: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    told = story.move_facts(c)
    assert all(f.code == story.MOVE_CODE and f.section == f.params["side"] for f in told)
    return [(f.ref, {k: v for k, v in f.params.items() if k not in ("side", "team")}) for f in told]


def told(c: dict[str, Any], lang: str = "es", **changes: Any) -> list[str]:
    out = un.moves_told(inp(home=HOME, away=AWAY, facts=tuple(story.move_facts(c)), **changes))
    assert all(x["by"] == un.BY_CODE for x in out["es"] + out["en"]) and len(out["es"]) == len(out["en"])
    return [x["text"] for x in out[lang]]


# ── the table after each result ─────────────────────────────────────────────────────────────────────────────────────────


def test_the_table_after_each_result_is_read_by_the_stakes_with_the_words_on_the_places() -> None:
    table = league(POINTS, TOP)
    # the 9th, 11 points and in the relegation zone, at the 8th, 12 points: a six-pointer on the line
    low = ctx.after_match(table, 9, 8, 10)
    assert set(low) == {"win", "draw", "loss"} == set(ctx.MATCH_POINTS)
    assert low["win"]["places"] == [{"rank": 8, "zone": None, "place": None}], "14 points against 12: 8th"
    assert low["draw"]["places"] == low["loss"]["places"] == [{"rank": 9, "zone": "relegation", "place": None}]
    high = ctx.after_match(table, 8, 9, 10)
    assert high["loss"]["places"] == [{"rank": 9, "zone": "relegation", "place": None}], "the words stay with the 9th place"
    assert high["win"]["places"][0]["rank"] == high["draw"]["places"][0]["rank"] == 8
    # every place from the best one it could hold to the last, by the table's own words
    assert high["loss"]["from_there_down"] == {"zones": ["relegation"], "shifting": False}
    assert high["win"]["from_there_down"] == {"zones": [None, "relegation"], "shifting": False}
    assert ctx.after_match(table, 1, 2, 10)["win"]["from_there_down"]["zones"] == [None, "europe", "relegation", "title"]
    # equal points leave the order open: the side is read at EVERY place its points allow, the best first
    level = ctx.after_match(league([30, 28, 27, 20, 19, 18, 17, 14, 11, 5], TOP), 9, 1, 10)["win"]["places"]
    assert [(x["rank"], x["zone"]) for x in level] == [(8, None), (9, "relegation")]
    # … not only the first and the last: the words of a table can leave a place between two of a zone with none
    gap = {1: "Promotion - Liga A", 2: "Promotion - Liga A", 4: "Promotion - Liga A (Play Offs)", 8: "Relegation"}
    between = ctx.after_match(league([9, 8, 8, 8, 5, 5, 4, 1], gap), 5, 8, 10)["win"]["places"]
    assert [(x["rank"], x["zone"]) for x in between] == [(2, "promotion"), (3, None), (4, "promotion"), (5, None)]
    # with the places of stakes-v6, the exact place of each reading
    named = ctx.after_match(league([30, 28, 27, 26, 19, 18, 17, 12, 11, 5], TOP), 4, 10, 10, with_places=True, uefa=True)
    assert named["win"]["places"] == [{"rank": 2, "zone": "europe", "place": "ucl"}], "29 points: above the 28"
    assert [x["place"] for x in named["draw"]["places"]] == ["uel", None], "27 points: level with the 3rd"
    # a side that is not in the table, a side against itself, a table whose places repeat: nothing
    assert ctx.after_match(table, 1, 99, 10) == {} == ctx.after_match(table, 99, 1, 10) and ctx.after_match(table, 3, 3, 10) == {}
    twice = [*table[:9], ctx.TableRow(10, 9, 5, 10, None)]
    assert ctx.after_match(twice, 1, 2, 10) == {}
    # the corrections the stakes make are made here too: a reserve side is never read a promotion, a table with sides that cannot
    # go up says so, and a half of a split table is no place
    second = league(POINTS, SECOND)
    assert ctx.after_match(second, 5, 4, 10)["win"]["places"][0]["zone"] == "promotion"
    assert ctx.after_match(second, 5, 4, 10, reserve=True)["win"]["places"][0]["zone"] is None
    assert ctx.after_match(second, 5, 4, 10, reserve=True)["win"]["from_there_down"]["shifting"] is True
    assert ctx.after_match(second, 5, 4, 10, ineligible=frozenset({7}))["loss"]["from_there_down"]["shifting"] is True
    halves = league(POINTS, dict.fromkeys(range(1, 7), "Championship Round") | dict.fromkeys(range(7, 11), "Relegation Round"))
    assert {x["zone"] for r in ctx.after_match(halves, 7, 6, 10).values() for x in r["places"]} == {None}
    # the table it was given is not touched, and the same table gives the same reading
    assert table == league(POINTS, TOP) and ctx.after_match(table, 8, 9, 10) == high


def test_a_table_is_read_only_when_it_counts_three_points_a_win() -> None:
    def row(wins: int, draws: int, points: int | None) -> dict[str, Any]:
        return {"home_wins": wins, "home_draws": draws, "away_wins": 0, "away_draws": 0, "points": points}

    clean = [row(5, 2, 17), row(4, 1, 13), row(3, 3, 12), row(2, 2, 8), row(1, 4, 7), row(1, 1, 4), row(0, 3, 3), row(0, 1, 1)]
    assert packet.three_points_a_win(clean)
    assert packet.three_points_a_win([*clean[:6], row(0, 3, 0), row(0, 1, -2)]), "two deductions in eight rows"
    assert not packet.three_points_a_win([*clean[:5], row(1, 1, 3), row(0, 3, 0), row(0, 1, -2)]), "a third row that does not add up"
    assert not packet.three_points_a_win([row(w, d, 2 * w + d) for w, d in ((5, 2), (4, 1), (3, 3), (2, 2), (1, 4), (1, 1))]), "two a win"
    assert not packet.three_points_a_win([row(5, 2, 9), row(4, 1, 7), row(3, 3, 6), row(2, 2, 4)]), "points halved at a split"
    assert packet.three_points_a_win(clean[:4]) and packet.three_points_a_win([*clean[:3], row(2, 2, 7)]), "a group of four: one at most"
    assert not packet.three_points_a_win([*clean[:2], row(3, 3, 11), row(2, 2, 7)]) and not packet.three_points_a_win([*clean[:2], row(3, 3, 11)])
    assert packet.three_points_a_win([*clean[:7], row(0, 1, 0)]), "one row in eight"
    # rows that do not say how the points were made say nothing, and a table with none of them is not known to count that way
    unknown = {"home_wins": None, "home_draws": None, "away_wins": None, "away_draws": None, "points": 9}
    assert packet.three_points_a_win([*clean, unknown]) and not packet.three_points_a_win([unknown, unknown]) and not packet.three_points_a_win([])


# ── the facts of the story ──────────────────────────────────────────────────────────────────────────────────────────────


def test_a_climb_and_a_fall_are_facts_of_the_story_with_the_reference_of_their_result(monkeypatch: Any) -> None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    # the 8th loses to the 9th: it is 9th whatever the others do, and the 9th and the 10th are the relegation zone
    six = content(league(POINTS, TOP), 8, 9)
    assert moves(six) == [("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": None, "zone": "relegation"}),
                          ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": "relegation", "zone": None})]
    assert told(six) == [f"{HOME} caería a la zona de descenso si pierde.",
                         f"{PREMISE_ES}{AWAY} saldría de la zona de descenso si gana."]
    assert told(six, "en") == [f"{HOME} would drop into the relegation zone with a defeat.",
                               f"{PREMISE_EN}{AWAY} would climb out of the relegation zone with a win."]
    # the leader, two points ahead of the 2nd, at home to it
    top = content(league(POINTS, TOP), 1, 2)
    assert moves(top) == [("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": "title", "zone": "europe"}),
                          ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": "europe", "zone": "title"})]
    assert told(top) == [f"{HOME} dejaría de ser líder si pierde.", f"{PREMISE_ES}{AWAY} sería líder si gana."]
    assert told(top, "en") == [f"{HOME} would lose top spot with a defeat.", f"{PREMISE_EN}{AWAY} would go top with a win."]
    # the 3rd, in a place abroad, one point ahead of the 4th
    abroad = content(league([30, 28, 21, 20, 19, 18, 17, 12, 11, 5], TOP), 3, 4)
    assert moves(abroad) == [("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": "europe", "zone": None}),
                             ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "europe"})]
    assert told(abroad) == [f"{HOME} saldría de las plazas internacionales si pierde.",
                            f"{PREMISE_ES}{AWAY} entraría en plazas internacionales si gana."]
    assert told(abroad, "en") == [f"{HOME} would drop out of the international places with a defeat.",
                                  f"{PREMISE_EN}{AWAY} would move into the international places with a win."]
    # a second division: the 4th, in a play-off place, one point ahead of the 5th
    up = content(league(POINTS, SECOND), 4, 5)
    assert moves(up) == [("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": "promotion", "zone": None}),
                         ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "promotion"})]
    assert told(up) == [f"{HOME} saldría de la zona de ascenso si pierde.", f"{PREMISE_ES}{AWAY} entraría en zona de ascenso si gana."]
    # a win or a draw alike (Forte Virtus, 11-dic-2026: 3rd, level on points with the 2nd, two places go up)
    direct = {1: "Promotion - Liga A", 2: "Promotion - Liga A", 9: "Relegation", 10: "Relegation"}
    level = content(league([25, 23, 23, 21, 20, 19, 18, 12, 9, 5], direct), 7, 3)
    assert moves(level) == [("P:table_moves.away.win", {"kind": "up", "on": "win_draw", "zone_now": None, "zone": "promotion"})]
    assert told(level) == [f"{PREMISE_ES}{AWAY} entraría en zona de ascenso si no pierde."]
    assert told(level, "en") == [f"{PREMISE_EN}{AWAY} would move into the promotion zone if it avoids defeat."]
    # a move within a zone is none (the 2nd to the 1st of two that go straight up), nor a result that changes nothing
    assert moves(content(league([25, 24, 20, 19, 18, 17, 16, 12, 9, 5], direct), 2, 7)) == []
    assert moves(content(league(POINTS, TOP), 5, 6)) == []


def test_a_move_that_is_not_certain_is_no_fact(monkeypatch: Any) -> None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    # a win that only draws level on points: the 8th or the 9th, by a tie-break nobody has counted
    assert moves(content(league([30, 28, 27, 20, 19, 18, 17, 14, 11, 5], TOP), 9, 1)) == []
    # … nor a win that leaves it level with two sides, 2nd to 4th, in a table whose 3rd place has no words between two that go up:
    # the first and the last of the places its points allow are the promotion zone, and the one between them is not
    whole = {1: "Promotion - Liga A", 2: "Promotion - Liga A", 3: "Promotion - Liga A (Play Offs)", 4: "Promotion - Liga A (Play Offs)",
             8: "Relegation"}
    assert moves(content(league([9, 8, 8, 6, 5, 4, 3, 1], whole), 5, 1)) == [
        ("P:table_moves.home.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "promotion"})]
    assert moves(content(league([9, 8, 8, 6, 5, 4, 3, 1], {k: v for k, v in whole.items() if k != 3}), 5, 1)) == []
    # A FALL THAT IS ONE ONLY WITH THE OTHERS ON TODAY'S POINTS IS NOT TOLD. The last place of this table has no words: a side
    # that loses and is 9th today could end the round 10th, which the table does not call relegation
    open_end = content(league(POINTS, {**TOP, 10: None}), 8, 9)
    assert open_end["table_moves"]["home"]["loss"]["from_there_down"]["zones"] == [None, "relegation"]
    assert moves(open_end) == [("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": "relegation", "zone": None})]
    # … a place abroad further down the table: out of the 3rd place is not out of the places abroad
    further = content(league([30, 28, 21, 20, 19, 18, 17, 12, 11, 5], {**TOP, 6: "Promotion - Conference League (Qualification)"}), 3, 4)
    assert [ref for ref, _ in moves(further)] == ["P:table_moves.away.win"]
    # … a promotion zone in a table with a side that cannot go up: its places follow the sides, not the places (IA-316)
    reserves = content(league(POINTS, SECOND), 4, 5, ineligible=frozenset({7}))
    assert [ref for ref, _ in moves(reserves)] == ["P:table_moves.away.win"]
    assert story._falls_for_sure(None, "relegation", {"zones": ["relegation"], "shifting": True}), "the relegation zone follows the places"
    # … and what the packet does not say is not sure
    unsaid: list[dict[str, Any]] = [{}, {"zones": []}, {"zones": None}, {"zones": "relegation"}]
    for below in unsaid:
        assert not story._falls_for_sure(None, "relegation", below), below
    assert not story._falls_for_sure("europe", "promotion", {"zones": [None], "shifting": False}), "a move the code has no words for"
    assert story._falls_for_sure("title", "europe", {"zones": [None, "europe", "title"], "shifting": False}), "off the top: always"


def test_nothing_is_told_of_a_table_that_is_not_read_as_one(monkeypatch: Any) -> None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    six = content(league(POINTS, TOP), 8, 9)
    assert len(moves(six)) == 2
    # a side with no match and no point in its table (IA-352)
    early = content(league(POINTS, TOP), 8, 9)
    early["standings"]["away"].update(played=0, points=0)
    assert [ref for ref, _ in moves(early)] == ["P:table_moves.home.loss"]
    # a lower part of a split league counted from 1 (IA-352, Finland's «Relegration Group»)
    part = content(league(POINTS, TOP), 8, 9, group="Relegration Group", stage="Relegation Group")
    assert moves(part) == []
    # IA-374: the places of the competition's own next phase (a liguilla, a league phase) are a zone the chronicle tells: the 7th, one
    # point behind the 6th, gets in with a win (with the others on today's points: 20 points, level with the 4th); the 6th drops out
    # with a defeat whatever the others do (six sides would have more points, and none below can be the next phase)
    liguilla = dict.fromkeys(range(1, 7), "Promotion - Liga MX (Play Offs: Quarter-finals)")
    phase = content(league([30, 28, 27, 20, 19, 18, 17, 12, 11, 5], liguilla), 7, 6)
    assert phase["stakes"]["away"]["zone"] == "playoff" and phase["table_moves"]["home"]["win"]["places"][0]["zone"] == "playoff"
    assert moves(phase) == [("P:table_moves.home.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "playoff"}),
                            ("P:table_moves.away.loss", {"kind": "down", "on": "loss", "zone_now": "playoff", "zone": None})]
    assert told(phase) == ["Visitante saldría de la zona de clasificación a la siguiente fase si pierde.",
                           f"{PREMISE_ES}Local entraría en zona de clasificación a la siguiente fase si gana."]
    assert told(phase, "en") == ["Visitante would drop out of the places for the next phase with a defeat.",
                                 f"{PREMISE_EN}Local would move into the places for the next phase with a win."]
    # a «title» zone that is not the first place (a table with no relegation words reads «title» wherever it reads «Champions»)
    assert story._told_zone("title", 1) == "title" and story._told_zone("title", 2) == story._UNTOLD
    assert story._told_zone(None, 4) is None and story._told_zone("other", 9) == story._UNTOLD
    assert story._told_zone("playoff", 4) == "playoff", "IA-374: the next phase is told"
    # a packet without the block, with half of it, or with a side's stakes missing: no fact, never an error
    for broken in ({**six, "table_moves": None}, {**six, "table_moves": {"home": {"win": {"places": "x"}, "loss": {"places": [None, 3]}}}},
                   {**six, "table_moves": {"home": {"win": {"places": []}}, "away": {"win": {"best": {"rank": 8, "zone": None}}}}},
                   {**six, "stakes": None}, {**six, "stakes": {"home": None, "away": {"rank": "x"}}}, {**six, "fixture": {}}, {}):
        assert story.move_facts(broken) == [], broken


def test_with_the_places_of_stakes_v6_a_climb_names_its_place_and_a_fall_only_its_zone(monkeypatch: Any) -> None:
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "on")
    six = content(league(POINTS, SECOND), 8, 9, places=True)
    assert moves(six) == [
        ("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": None, "zone": "relegation"}),
        ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": "relegation", "zone": None, "place_now": "relegation_playoff"})]
    # the 8th that loses is 9th with the others on today's points - the relegation play-off - and could end 10th, straight down: the
    # fall is told to the zone, never to the place
    assert told(six) == [f"{HOME} caería a la zona de descenso si pierde.",
                         f"{PREMISE_ES}{AWAY} saldría de los puestos de playoff de permanencia si gana."]
    assert told(six, "en") == [f"{HOME} would drop into the relegation zone with a defeat.",
                               f"{PREMISE_EN}{AWAY} would climb out of the relegation play-off places with a win."]
    up = content(league(POINTS, SECOND), 4, 5, places=True)
    assert moves(up) == [("P:table_moves.home.loss", {"kind": "down", "on": "loss", "zone_now": "promotion", "zone": None, "place_now": "playoff"}),
                         ("P:table_moves.away.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "promotion", "place": "playoff"})]
    assert told(up) == [f"{HOME} saldría de los puestos de playoff de ascenso si pierde.",
                        f"{PREMISE_ES}{AWAY} entraría en puestos de playoff de ascenso si gana."]
    named = content(league([30, 28, 27, 26, 19, 18, 17, 12, 11, 5], TOP), 4, 10, places=True, uefa=True)
    assert moves(named) == [("P:table_moves.home.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "europe", "place": "ucl"})]
    assert told(named) == [f"{PREMISE_ES}{HOME} entraría en puestos de Champions League si gana."]
    assert told(named, "en") == [f"{PREMISE_EN}{HOME} would move into the Champions League places with a win."]
    # a place the two readings do not share is told as the zone: 28 points, level with the 2nd - straight up or the play-off
    both = content(league([30, 28, 27, 26, 25, 24, 17, 12, 11, 5], SECOND), 5, 10, places=True)
    assert moves(both) == [("P:table_moves.home.win", {"kind": "up", "on": "win", "zone_now": None, "zone": "promotion"})]
    assert told(both) == [f"{PREMISE_ES}{HOME} entraría en zona de ascenso si gana."]
    # the same packet read with the places off tells the zones alone
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    assert told(six)[1] == f"{PREMISE_ES}{AWAY} saldría de la zona de descenso si gana."
    assert all("place" not in params and "place_now" not in params for _, params in moves(up) + moves(named))


def _zone_at(words: Mapping[int, str | None], n: int, rank: int) -> str | None:
    """What the chronicle calls the place ``rank`` of a table of ``n`` by its words alone - counted here, not by ``after_match``."""
    kind = ctx.zone_kind(words.get(rank), rank, table=ctx.table_zones(words.get(k) for k in range(1, n + 1)))
    return story._told_zone(kind, rank)


def test_every_fall_told_holds_whatever_the_others_do_and_every_climb_with_the_others_on_todays_points(monkeypatch: Any) -> None:
    """The proof by counting. Tables at random - words with and without gaps, points with ties - and every pair of sides: for each
    fact of the story, the places the side could hold are counted again from the points alone (1 + the sides with more points … 1 +
    the sides with as many). A CLIMB must hold at every such place with every other side on today's points. A FALL must hold at every
    such place for EVERY combination of the other sides winning, drawing or losing a match of their own."""
    monkeypatch.setenv("FBI_CONTEXT_PLACES", "off")
    shapes: list[dict[int, str | None]] = [
        {1: TOP[1], 2: TOP[2], 3: TOP[3], -2: TOP[9], -1: TOP[10]},
        {1: SECOND[1], 2: SECOND[2], 3: SECOND[3], 4: SECOND[4], -2: SECOND[9], -1: SECOND[10]},
        {1: TOP[1], 2: TOP[2], -2: TOP[9]},  # the last place without words
        {1: TOP[1], 2: TOP[2], 5: "Promotion - Conference League (Qualification)", -1: TOP[10]},  # a place abroad after a gap
        {1: "Promotion - Liga A", -3: "Relegation", -1: "Relegation"},  # a gap in the relegation zone
        {1: "Promotion - Liga A", 2: "Promotion - Liga A", 4: "Promotion - Liga A (Play Offs)", -1: "Relegation"},
        {},
    ]
    rng = random.Random(354)
    seen = {"up": 0, "down": 0, "tables": 0, "worlds": 0}
    for _ in range(700):
        n = rng.choice((6, 7, 8))
        shape = rng.choice(shapes)
        words = {(k if k > 0 else n + 1 + k): v for k, v in shape.items()}
        points = sorted((rng.randint(0, 9) for _ in range(n)), reverse=True)
        table = league(points, words)
        a = rng.randint(1, n)
        b = rng.choice([k for k in (a - 1, a + 1) if 1 <= k <= n]) if rng.random() < 0.8 else rng.choice([k for k in range(1, n + 1) if k != a])
        c = content(table, a, b)
        seen["tables"] += 1
        for f in story.move_facts(c):
            me, other = (a, b) if f.params["side"] == "home" else (b, a)
            rest = [r.team_id for r in table if r.team_id not in (me, other)]
            now, after, kind = f.params["zone_now"], f.params["zone"], f.params["kind"]
            results = {"win": [(3, 0)], "win_draw": [(3, 0), (1, 1)], "loss": [(0, 3)]}[f.params["on"]]
            worlds = [tuple(0 for _ in rest)] if kind == "up" else list(itertools.product((0, 1, 3), repeat=len(rest)))
            seen[kind] += 1
            for mine, theirs in results:
                for extra in worlds:
                    seen["worlds"] += 1
                    pts = {r.team_id: r.points for r in table} | {me: points[me - 1] + mine, other: points[other - 1] + theirs}
                    for team, more in zip(rest, extra, strict=True):
                        pts[team] += more
                    best = 1 + sum(1 for t, p in pts.items() if t != me and p > pts[me])
                    worst = 1 + sum(1 for t, p in pts.items() if t != me and p >= pts[me])
                    for rank in range(best, worst + 1):
                        zone = _zone_at(words, n, rank)
                        why = (points, words, f.params, extra, rank, zone)
                        if kind == "up":
                            assert zone == after, why
                        elif after == "relegation":
                            assert zone == "relegation", why
                        elif now == "title":
                            assert rank > 1, why
                        else:
                            assert after is None and zone != now, why
    assert seen["up"] > 150 and seen["down"] > 40 and seen["worlds"] > 20_000, seen


# ── the words ───────────────────────────────────────────────────────────────────────────────────────────────────────────


def move(side: str, team: str, kind: str, on: str, now: str | None, after: str | None, **places: Any) -> story.Fact:
    return F(f"P:table_moves.{side}.{'loss' if kind == 'down' else 'win'}", side, story.MOVE_CODE, side=side, team=team, kind=kind, on=on,
             zone_now=now, zone=after, **places)


def test_two_sides_that_would_climb_share_the_sentence_and_its_condition() -> None:
    def lead(*facts: story.Fact, **changes: Any) -> list[tuple[str, list[str]]]:
        out = un.moves_told(inp(home="Al Ain", away="Hatta SC", facts=facts, **changes))
        return [(x["text"], x["refs"]) for x in out["es"]]

    a, h = move("home", "Al Ain", "up", "win", None, "europe"), move("away", "Hatta SC", "up", "win", "relegation", None)
    both = ["P:table_moves.home.win", "P:table_moves.away.win"]
    # Al Ain - Hatta SC, 11-dic-2026: the 5th three points off the 3rd and the last three points off the 11th
    assert lead(a, h) == [(f"{PREMISE_ES}Al Ain entraría en plazas internacionales si gana, y Hatta SC saldría de la zona de descenso si gana.", both)]
    out = un.moves_told(inp(home="Al Ain", away="Hatta SC", facts=(a, h)))
    assert [x["text"] for x in out["en"]] == [
        f"{PREMISE_EN}Al Ain would move into the international places with a win, and Hatta SC would climb out of the relegation zone with a win."]
    # Salisbury - Dorking Wanderers: level on 34 points, three off the play-off places
    s, d = (move(side, team, "up", "win", None, "promotion") for side, team in (("home", "Salisbury"), ("away", "Dorking Wanderers")))
    same = un.moves_told(inp(home="Salisbury", away="Dorking Wanderers", facts=(s, d)))
    assert [(x["text"], x["refs"]) for x in same["es"]] == [(f"{PREMISE_ES}el que gane entraría en zona de ascenso.", both)]
    assert [x["text"] for x in same["en"]] == [f"{PREMISE_EN}whichever side wins would move into the promotion zone."]
    # … not when one of them only needs a draw, nor when they would climb to different places
    assert lead(move("home", "Al Ain", "up", "win_draw", None, "promotion"), move("away", "Hatta SC", "up", "win_draw", None, "promotion")) == [
        (f"{PREMISE_ES}Al Ain entraría en zona de ascenso si no pierde, y Hatta SC entraría en zona de ascenso si no pierde.", both)]
    assert lead(move("home", "Al Ain", "up", "win", None, "promotion", place="promotion"),
                move("away", "Hatta SC", "up", "win", None, "promotion", place="playoff"))[0][0] == (
        f"{PREMISE_ES}Al Ain entraría en puestos de ascenso directo si gana, y Hatta SC entraría en puestos de playoff de ascenso si gana.")
    # «e» before a name that starts with the sound of an i
    for name, word in (("Ittifaq", "e"), ("Inter", "e"), ("Hibernian", "e"), ("Hierro FC", "y"), ("Yokohama", "y"), ("Udinese", "y")):
        text = un.moves_told(inp(home="Al Ain", away=name, facts=(a, move("away", name, "up", "win", "relegation", None))))["es"][0]["text"]
        assert f"si gana, {word} {name} saldría" in text, text
    # a fall is a sentence of its own, with no condition, and comes first - whichever side it is of
    fall = move("away", "Hatta SC", "down", "loss", None, "relegation")
    assert lead(a, fall) == [("Hatta SC caería a la zona de descenso si pierde.", ["P:table_moves.away.loss"]),
                             (f"{PREMISE_ES}Al Ain entraría en plazas internacionales si gana.", ["P:table_moves.home.win"])]
    # one move a side at most: the fall, when it has both
    mine = (move("home", "Al Ain", "up", "win", "europe", "title"), move("home", "Al Ain", "down", "loss", "europe", None))
    assert lead(*mine) == [("Al Ain saldría de las plazas internacionales si pierde.", ["P:table_moves.home.loss"])]
    assert lead(*reversed(mine)) == lead(*mine)
    # a chronicle whose model tells the table itself (no version since IA-355) gets no sentence of the code
    assert lead(a, h, version=BY_MODEL) == [] and un.moves_told(inp()) == {"es": [], "en": []}


def test_every_move_has_its_words_or_none() -> None:
    zones: list[str | None] = [None, "relegation", "promotion", "europe", "title"]
    places: list[str | None] = [None, *ctx.PLACE_CODES]
    told_, silent = 0, 0
    for kind, on in (("up", "win"), ("up", "win_draw"), ("down", "loss")):
        for now, after, place_now, place in itertools.product(zones, zones, places, places):
            f = move("home", MU, kind, on, now, after, **({"place_now": place_now} if place_now else {}), **({"place": place} if place else {}))
            words, sentence = un.move_words(f), un.side_move(MU, f)
            assert (words is None) == (sentence is None)
            if words is None or sentence is None:
                silent += 1
                continue
            told_ += 1
            es, en, on_es, on_en, climb = words
            assert climb == (kind == "up") and (on_es, on_en) == un.MOVE_ON[on]
            assert sentence == ((f"{PREMISE_ES}{MU} {es} {on_es}.", f"{PREMISE_EN}{MU} {en} {on_en}.") if climb else
                                (f"{MU} {es} {on_es}.", f"{MU} {en} {on_en}."))
            assert "None" not in es + en and "  " not in sentence[0] + sentence[1]
            if kind == "down":  # the zone it falls to is never an exact place: it may fall further
                assert not any(un.TABLE_ZONES[k].es in es for k in un.TABLE_ZONES if k[0] == "relegation" and k[1] is not None), es
    assert told_ > 500 and silent > 500
    # a fact that does not read as a move is not told: a climb on a defeat, a fall on a win, a kind or a result nobody knows
    for bad in (move("home", MU, "up", "loss", None, "europe"), move("home", MU, "down", "win", "europe", None),
                move("home", MU, "sideways", "win", None, "europe"), move("home", MU, "up", "abandoned", None, "europe")):
        assert un.move_words(bad) is None and un.side_move(MU, bad) is None
    # and a climb to nowhere it can name: out of a zone that is not the relegation zone, by winning
    assert un.side_move(MU, move("home", MU, "up", "win", "europe", None)) is None


# ── no model is sent them; the chronicle carries them ───────────────────────────────────────────────────────────────────


def test_no_model_is_sent_what_the_match_would_change_and_the_packets_block_is_given_to_none() -> None:
    climb, fall = move("away", LIV, "up", "win", "europe", "title"), move("home", MU, "down", "loss", "europe", None)
    with_moves = (*FACTS, climb, fall)
    assert story.MOVE_CODE in story.CODE_ONLY and story.CODE_ONLY <= un.NOT_SENT and story.CODE_ONLY <= un.TABLE_CODES
    assert story.MOVE_CODE not in story.READING_CODES and story.MOVE_CODE not in un.GLOSSARY, "no fact of the reading: the web is shown what it was"
    for version in (un.VERSION, BY_MODEL):
        sent = {f["code"] for f in inp(version=version, facts=with_moves).body()["facts"]}
        assert story.MOVE_CODE not in sent and "form" in sent, version
    # what the model is sent is the same with and without them: the chronicle of one story is carried to the other (IA-353)
    assert inp(facts=with_moves).told == inp().told and inp(facts=with_moves).hash != inp().hash
    assert inp(version=BY_MODEL, facts=with_moves).told == inp(version=BY_MODEL).told
    # the story without what only the code tells is the story it was before
    told_ = story.Story(tuple(with_moves), {"summary": 2}, {}, (), False)
    assert told_.unranked == story.Story(FACTS, {"summary": 2}, {}, (), False).hash != told_.hash
    # the packet's block: named among the blocks only code reads, and so given to no model
    assert "table_moves" in views.CODE_BLOCKS and "table_moves" in reading.PACKET_BLOCKS
    block = {"version": packet.TABLE_MOVES, "basis": "this_match_alone", "home": {"win": {"places": [{"rank": 1, "zone": "title", "place": None}]}}}
    whole = {"fixture": {"id": 7}, "standings": {"home": {"rank": 2}}, "stakes": {"home": {"rank": 2}}, "table_moves": block}
    bare = {k: v for k, v in whole.items() if k != "table_moves"}
    assert views.review_view(whole) == views.review_view(bare) == bare, "the pick reviewer reads the packet it read"
    assert views.model_view(whole) == bare and views.model_view(bare) == bare, "… and so does the brief"
    with_block, without = packet.Packet(7, FACTS_AT, whole, [], []), packet.Packet(7, FACTS_AT, bare, [], [])
    assert with_block.hash != without.hash, "the packet is another packet"
    assert views.review_hash(with_block, views.review_view(whole)) == views.review_hash(without, views.review_view(bare)), \
        "… and the same to the reviewer: the block never buys a review"


FACTS_AT = inp().data_at


def test_the_lead_carries_the_table_then_what_the_match_would_change_then_the_worth_of_a_second_leg() -> None:
    climb = move("away", LIV, "up", "win", "europe", "title")
    table = (F("P:stakes.away", "away", "stakes_zone", side="away", team=LIV, rank=2, zone="europe"),)
    v = verdict(good(), facts=(*FACTS, *table, climb))
    assert v.ok and v.content is not None, v.problems
    for lang, expected in (
            ("es", ["Manchester United recibe al Liverpool en la jornada 9 de la Premier League.",
                    "Manchester United es 4.º, en plazas internacionales.", "Liverpool es 2.º, en plazas internacionales.",
                    f"{PREMISE_ES}Liverpool sería líder si gana."]),
            ("en", ["Manchester United host Liverpool in round 9 of the Premier League.",
                    "Manchester United is 4th, in the international places.", "Liverpool is 2nd, in the international places.",
                    f"{PREMISE_EN}Liverpool would go top with a win."])):
        lead = v.content[lang][0]["sentences"]
        assert [x["text"] for x in lead] == expected and [x.get("by") for x in lead] == [None, un.BY_CODE, un.BY_CODE, un.BY_CODE]
        assert lead[-1]["refs"] == ["P:table_moves.away.win"]
    # judged again (IA-340), it stands: the code's own sentences are written again and are the same
    assert un.rechecked(v.content, inp(facts=(*FACTS, *table, climb))) == ("stands", None)
    # the day the table moves and the climb is no longer one, the same chronicle is kept without it - nothing is rewritten
    state, again = un.rechecked(v.content, inp(facts=(*FACTS, *table)))
    assert state == "rechecked" and again is not None and again.content is not None and not again.dropped
    assert [x["text"] for x in again.content["es"][0]["sentences"]] == [
        "Manchester United recibe al Liverpool en la jornada 9 de la Premier League.",
        "Manchester United es 4.º, en plazas internacionales.", "Liverpool es 2.º, en plazas internacionales."]
    assert [sec["sentences"] for sec in again.content["es"][1:]] == [sec["sentences"] for sec in v.content["es"][1:]]
    # a second leg whose story also has a table: the table, the move, then what each result is worth in the tie
    second = inp(facts=(*FACTS, climb, *tie(1, 2).facts[1:]))
    assert [x["text"][:12] for x in un.code_told(second)["es"]] == ["Manchester U", "Con los demá", "En el global"]
    # a chronicle whose model tells the table itself gets none of it
    assert un.code_told(inp(version=BY_MODEL, facts=(*FACTS, climb))) == {"es": [], "en": []}
