"""IA-347 and IA-348: «nothing at stake» only when nothing can change, on a calendar known to be whole; and the side's own group.

Read on 11-dic-2026 in the packets of the matches of 4 to 13-dic: 57 sides «settled» - a side of the Frauen-Bundesliga's relegation zone
with 15 matches left, the qualifying places of the CAF Champions League groups after one match of six, Dubai City (15th of the UAE's
Division 1 in December, three matches of a half-loaded calendar left) - and seven tables that hold several groups under one name
(Colombia's and Venezuela's quadrangulars, Uruguay's Torneo Intermedio, the Australian Championship)."""

from __future__ import annotations

from collections.abc import Mapping

from fbi.ai import context as ctx
from fbi.ai.context import TableRow

UCL = "Promotion - Champions League (League phase: )"
UEL = "Promotion - Europa League (League phase: )"
UECL = "Promotion - Conference League (Qualification: )"
DOWN = "Relegation - Segunda"


def table(points: list[int], words: Mapping[int, str | None], played: int | list[int] = 36) -> list[TableRow]:
    """A table of ``len(points)`` sides: ``points`` by rank, ``words`` the description of the ranks that have one."""
    games = played if isinstance(played, list) else [played] * len(points)
    return [TableRow(100 + i, i + 1, p, games[i], words.get(i + 1)) for i, p in enumerate(points)]


LIGA = {1: UCL, 2: UCL, 3: UCL, 4: UCL, 5: UEL, 6: UECL, 18: DOWN, 19: DOWN, 20: DOWN}
#        1   2   3   4   5   6   7   8   9  10  11  12  13  14  15  16  17  18  19  20
END = [82, 81, 70, 66, 60, 57, 56, 50, 48, 47, 46, 45, 44, 43, 42, 40, 38, 36, 30, 20]
"""Two rounds from the end of 38: the leader one point clear, the 6th one above the 7th, the 18th two from safety, the 20th down."""


def left(rows: list[TableRow], rank: int, remaining: int = 2, *, whole: bool = True) -> bool | None:
    return ctx.nothing_left(rows, rows[rank - 1], remaining, whole=whole)


def test_a_calendar_is_whole_when_it_has_last_seasons_rounds_for_its_sides() -> None:
    assert ctx.whole_calendar(38, 20, 38, 20)
    assert ctx.whole_calendar(34, 18, 38, 20), "a league of two sides fewer plays its two rounds in 34"
    assert ctx.whole_calendar(17, 18, 17, 18), "a tournament played once (Liga MX) is whole when last season's was the same"
    assert ctx.whole_calendar(6, 8, 6, 8), "a quadrangular: six rounds, as the season before"
    assert not ctx.whole_calendar(22, 12, 33, 12), "Switzerland, 11-dic-2026: 22 of the 33 rounds of its regular season"
    assert not ctx.whole_calendar(16, 15, 30, 16), "the UAE's Division 1: 16 rounds of 15 sides, where 16 sides played 30"
    assert not ctx.whole_calendar(19, 18, 34, 18)
    assert ctx.whole_calendar(30, 15, 30, 16), "fifteen sides play each other twice in 30 rounds (one rests each round), sixteen too"
    for unknown in ((None, 20, 38, 20), (38, 20, None, 20), (38, 20, 38, 0), (0, 20, 38, 20), (38, 1, 38, 20)):
        assert not ctx.whole_calendar(*unknown), "a stage the season before did not have, or one with no rounds: not known"


def test_nothing_is_settled_on_a_calendar_not_known_to_be_whole() -> None:
    rows = table(END, LIGA)
    assert left(rows, 20, whole=False) is None and left(rows, 10, whole=False) is None
    assert ctx.nothing_left(rows, rows[9], None, whole=True) is None, "the matches left are not known"
    st = ctx.stakes(rows, rows[19].team_id, 2)
    assert st is not None and st.settled is None and st.pressure == "relegation", "the zone the side is in, never «settled»"
    st = ctx.stakes(rows, rows[9].team_id, 2)
    assert st is not None and st.settled is None and st.pressure == "mid_table"


def test_a_side_in_the_relegation_zone_is_measured_to_the_line_of_safety() -> None:
    rows = table(END, LIGA)
    assert left(rows, 18) is False, "two points from the 17th with six to play: it can still stay up"
    assert left(rows, 19) is True, "eight from the 17th with six to play: down"
    assert left(rows, 20) is True
    for rank, pressure in ((18, "relegation"), (20, "settled")):
        st = ctx.stakes(rows, rows[rank - 1].team_id, 2, whole=True)
        assert st is not None and st.pressure == pressure and st.settled is (pressure == "settled")
    # until IA-347 the «zone above» of the 18th was the Conference League, 21 points away: «nada en juego» for a side two from safety
    assert rows[5].points - rows[17].points > 6


def test_a_side_in_a_zone_can_lose_it_to_the_sides_with_no_zone_below() -> None:
    rows = table(END, LIGA)
    assert left(rows, 6) is False, "the 7th, one point behind, can take the last continental place (and the 5th's is three away)"
    assert left(rows, 5) is False, "the 4th is six away with six to play"
    assert left(rows, 4) is False, "the 5th, six behind with six to play, can reach the 4th"
    assert left(rows, 3) is True, "twelve from the title, and only the 4th can pass it: it stays in the Champions League places"
    plain = dict.fromkeys((1, 2, 3, 4, 5, 6), UCL) | {18: DOWN, 19: DOWN, 20: DOWN}
    one_zone = table(END, plain)
    assert ctx.nothing_left(one_zone, one_zone[5], 2, whole=True) is False, "the last place of a zone, the 7th one behind"
    # until IA-347 its «zone below» was the relegation zone, 21 points away, and its «zone above» none: «nada en juego»
    old = ctx.stakes(one_zone, one_zone[5].team_id, 2)
    assert old is not None and old.gap_up is None and old.gap_down == 21
    st = ctx.stakes(rows, rows[5].team_id, 2, whole=True)
    assert st is not None and st.pressure == "europe" and st.settled is False


def test_the_title_is_open_while_the_leader_can_be_caught() -> None:
    rows = table(END, LIGA)
    assert left(rows, 1) is False and left(rows, 2) is False, "one point between them and six to play"
    done = table([90, 81, *END[2:]], LIGA)
    assert left(done, 1) is True, "nine clear with six to play: champions, and nothing else can change"
    assert left(done, 2) is True, "the title is gone and the Champions League place cannot be lost: 81 against the 5th's 60"
    group = {1: UCL, 2: UCL, 3: UEL, 4: UEL}  # a championship group: no relegation zone, the first two share their words
    race = table([86, 85, 61, 60], group, played=39)
    assert ctx.nothing_left(race, race[0], 1, whole=True) is False and ctx.nothing_left(race, race[1], 1, whole=True) is False, (
        "the first place of ANY table: one point between them and a match to play")
    won = table([86, 70, 61, 60], group, played=39)
    assert ctx.nothing_left(won, won[0], 1, whole=True) is True and ctx.nothing_left(won, won[1], 1, whole=True) is True
    for rank in (1, 2):
        st = ctx.stakes(done, done[rank - 1].team_id, 2, whole=True)
        assert st is not None and st.pressure == "settled"
        st = ctx.stakes(rows, rows[rank - 1].team_id, 2, whole=True, with_places=True)
        assert st is not None and st.settled is False and st.places is not None and st.places.pressure == "title"


def test_a_side_with_no_zone_is_settled_when_it_reaches_none_and_none_reaches_it() -> None:
    rows = table(END, LIGA)
    assert left(rows, 7) is False, "one point from the Conference League place"
    assert left(rows, 10) is True, "ten from the 6th and nine above the 18th... eleven above: neither can be reached with six points"
    assert left(rows, 16) is False, "four above the 18th, which has six to play for"
    assert left(rows, 17) is False
    assert left(rows, 14) is True, "three sides below can reach its 43 points; it would take four to put it in the 18th place"


def test_a_side_below_reaches_as_far_as_its_own_matches_left() -> None:
    nxt = "Promotion - CAF Champions League (Play Offs: Quarter-finals)"
    level = [TableRow(1, 1, 10, 5, nxt), TableRow(2, 2, 6, 5, None), TableRow(3, 3, 4, 5, None), TableRow(4, 4, 1, 5, None)]
    assert ctx.nothing_left(level, level[0], 1, whole=True) is True, "four clear with three to play for: through"
    in_hand = [level[0], TableRow(2, 2, 6, 3, None), *level[2:]]
    assert ctx.nothing_left(in_hand, in_hand[0], 1, whole=True) is False, "the 2nd has three matches left, not one"


def test_the_qualifying_places_of_a_group_are_open_after_one_match() -> None:
    nxt = "Promotion - CAF Champions League (Play Offs: Quarter-finals)"
    group = table([3, 3, 0, 0], {1: nxt, 2: nxt}, played=1)
    for rank in (1, 2, 3, 4):
        assert ctx.nothing_left(group, group[rank - 1], 5, whole=True) is False
    last = table([13, 12, 4, 1], {1: nxt, 2: nxt}, played=5)
    assert ctx.nothing_left(last, last[0], 1, whole=True) is False, "both are through, and the group's first place is still to be played for"
    assert ctx.nothing_left(last, last[2], 1, whole=True) is True, "out"
    over = table([15, 9, 4, 1], {1: nxt, 2: nxt}, played=5)
    assert ctx.nothing_left(over, over[0], 1, whole=True) is True and ctx.nothing_left(over, over[1], 1, whole=True) is True, (
        "first and second, whatever the last match brings")


def test_in_the_places_of_the_next_phase_a_side_still_plays_for_its_position_ia352() -> None:
    """IA-352: a liguilla's places, the cuadrangulares', a play-off's. A side that can no longer leave them still plays for its position
    in them - who it meets, the second leg at home, the tie-break on the table, the head of a group: that is not «nothing left», and it
    is no fight for a place it already has. Nothing is told of it until its position is final."""
    nxt = "Promotion - Liga MX (Clausura - Play Offs: Quarter-finals)"
    #          1   2   3   4   5   6   7   8   9  10  11  12
    points = [38, 31, 30, 29, 28, 27, 26, 25, 15, 14, 12, 10]
    rows = table(points, dict.fromkeys(range(1, 9), nxt), played=16)

    def read(rank: int) -> tuple[bool | None, str]:
        st = ctx.stakes(rows, rows[rank - 1].team_id, 1, whole=True)
        assert st is not None and st.zone == ("playoff" if rank <= 8 else None)
        return st.settled, st.pressure

    assert ctx.nothing_left(rows, rows[2], 1, whole=True) is True, "the 3rd cannot leave the places nor reach the first"
    assert read(3) == (False, "unknown"), "… and can still be 2nd or 4th: not settled, and it fights for no place it already has"
    assert read(8) == (False, "unknown") and read(2) == (False, "unknown")
    assert read(1) == (True, "settled"), "seven clear with three to play for: its position is final"
    assert read(9) == (True, "settled"), "ten from the 8th: out, whatever happens"
    assert ctx.position_final(rows, rows[0], 1) and not ctx.position_final(rows, rows[2], 1)
    over = table([38, 34, 30, 26, 22, 18, 14, 10, 6, 5, 4, 1], dict.fromkeys(range(1, 9), nxt), played=16)
    assert all(ctx.stakes(over, over[rank - 1].team_id, 1, whole=True).settled for rank in range(1, 9)), "every position final"  # type: ignore[union-attr]
    # the reading tells nothing of what the 3rd plays for: no fact of its pressure (IA-368: its zone, which it is in, is told)
    from fbi.api.services import reading

    st = ctx.stakes(rows, rows[2].team_id, 1, whole=True)
    assert st is not None
    r = reading.Reading()
    reading.context(r, {"fixture": {"home": {"name": "A"}, "away": {"name": "B"}}, "stakes": {"home": st.as_json(), "away": {}}})
    told = [f for f in r.sections["context"] if f.code.startswith("stakes_")]
    assert [(f.code, f.params.get("zone")) for f in told] == [("stakes_zone", "playoff")], \
        "IA-368: only its zone, the next phase's places - nothing of what it plays for"
    # a zone that is no next phase of the competition is as before: a side that cannot leave its continental places is settled in them
    europe = table([80, 70, 69, 68, 50, 49, 48, 47, 30, 29, 28, 27], dict.fromkeys(range(1, 5), UCL) | {11: DOWN, 12: DOWN}, played=37)
    st = ctx.stakes(europe, europe[2].team_id, 1, whole=True)
    assert st is not None and (st.zone, st.settled, st.pressure) == ("europe", True, "settled"), "the 3rd may end 2nd or 4th: the same place"


def test_the_own_group_of_a_table_that_holds_two_under_one_name() -> None:
    final = "Promotion - Primera A (Clausura - Play Offs: Final)"
    # Colombia, Clausura 2026 quadrangulars as the provider filed them on 10-dic-2026: two groups of four, every rank twice
    rows = [TableRow(1, 1, 11, 6, final), TableRow(2, 1, 11, 6, final), TableRow(3, 2, 9, 6, None), TableRow(4, 2, 9, 6, None),
            TableRow(5, 3, 7, 6, None), TableRow(6, 3, 6, 6, None), TableRow(7, 4, 5, 6, None), TableRow(8, 4, 4, 6, None)]
    a, b = (1, 4, 5, 7), (2, 3, 6, 8)
    pairs = [(h, w) for g in (a, b) for h in g for w in g if h != w]
    assert [r.team_id for r in ctx.own_group(rows, 6, pairs)] == [2, 3, 6, 8]
    assert [r.team_id for r in ctx.own_group(rows, 1, pairs)] == [1, 4, 5, 7]
    assert ctx.own_group(rows, 6, []) == [], "who plays whom is not known: no table to read"
    assert ctx.own_group(rows, 6, [*pairs, (1, 2)]) == [], "a match joins the two groups (their final under the same label): not read"
    assert ctx.own_group(rows, 6, pairs[:3]) == [], "a side none of the known matches joins to another is no group"
    assert ctx.own_group(rows, 3, [(2, 3)]) == [], "two sides of a group of four: a row for the first and the second, none for the rest"
    plain = table([9, 6, 3, 0], {1: final})
    assert ctx.own_group(plain, 101, []) == plain, "a table whose ranks do not repeat is read as it is"
    mine = ctx.own_group(rows, 8, pairs)
    st = ctx.stakes(mine, 8, 1, whole=True)
    assert st is not None and st.rank == 4 and st.gap_up == 7, "seven points behind its own group's first, not the other's"
    assert st.settled is True and st.pressure == "settled"


# ── a closed season, replayed round by round ─────────────────────────────────────────────────────────────────────────────────────────

def _premier_league() -> tuple[list[tuple[int, int, int, int, int]], list[int]]:
    """The 380 matches of the Premier League 2025-26 as production held them (``tests/fixtures/scenarios``, read-only export of
    16-nov-2026) - (round, home, away, goals, goals) - and its final table, first to last."""
    import json
    from pathlib import Path

    doc = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "scenarios" / "premier_league_2025.json").read_text(encoding="utf-8"))
    played = [(int(str(rd).rsplit(" - ", 1)[1]), int(h), int(a), int(gh), int(ga)) for _i, rd, h, a, _ko, gh, ga in doc["matches"]]
    return played, [int(team) for _rank, team in sorted(doc["final"]["Premier League"])]


def _table_after(matches: list[tuple[int, int, int, int, int]], rounds: int, words: Mapping[int, str | None]) -> list[TableRow]:
    """The table once every match of the first ``rounds`` rounds is played: points, goal difference, goals for."""
    tally: dict[int, list[int]] = {}
    for rd, h, a, gh, ga in matches:
        for team in (h, a):
            tally.setdefault(team, [0, 0, 0, 0])
        if rd <= rounds:
            for team, gf, against in ((h, gh, ga), (a, ga, gh)):
                t = tally[team]
                t[0] += 3 if gf > against else 1 if gf == against else 0
                t[1] += gf - against
                t[2] += gf
                t[3] += 1
    order = sorted(tally, key=lambda team: (-tally[team][0], -tally[team][1], -tally[team][2], team))
    return [TableRow(team, i + 1, tally[team][0], tally[team][3], words.get(i + 1)) for i, team in enumerate(order)]


def test_a_closed_season_replayed_round_by_round_calls_nothing_settled_that_then_changed() -> None:
    """Every side of the Premier League 2025-26 after each of its last eighteen rounds: whenever «nothing can change» is said, the
    side ended the season in the zone it was in, and the first place did not change hands for it. The rule deployed until IA-347, on
    the same tables, is counted beside it."""
    matches, final = _premier_league()
    words = {1: UCL, 2: UCL, 3: UCL, 4: UCL, 5: UEL, 6: UECL, 18: DOWN, 19: DOWN, 20: DOWN}
    last = {team: rank for rank, team in enumerate(final, 1)}
    said = false = before = false_before = 0
    for rounds in range(20, 38):
        rows = _table_after(matches, rounds, words)
        assert {r.played for r in rows} == {rounds}, "the export holds every match of every round"
        for me in rows:
            held = words.get(me.rank) == words.get(last[me.team_id]) and (me.rank == 1) == (last[me.team_id] == 1)
            if ctx.nothing_left(rows, me, 38 - rounds, whole=True):
                said += 1
                false += not held
            # the rule before: the nearest DESCRIBED zone on each side, each measured with the side's own matches left
            above = [r for r in rows if r.rank < me.rank and r.description and r.description != me.description]
            below = [r for r in rows if r.rank > me.rank and r.description and r.description != me.description]
            gain = 3 * (38 - rounds)
            if (not above or above[-1].points - me.points > gain) and (not below or me.points - below[0].points > gain):
                before += 1
                false_before += not held
    assert (said, false) == (27, 0), "said 27 times, and never of a side whose zone, or whose first place, then changed"
    assert (before, false_before) == (49, 4), (
        "the rule before said it 49 times and four were false: after round 34 of the leader and of the second, level on 73 points - "
        "the title changed hands - and after rounds 33 and 34 of the 18th, which stayed up")
