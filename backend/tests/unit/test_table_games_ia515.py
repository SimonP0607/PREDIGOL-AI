"""IA-515 (the owner's second axis, «entender qué se juega en cada partido», 5.1): POINTS WITH THE MATCHES THEY WERE WON IN, WRITTEN BY THE
CODE. The packet keeps the matches played by the very clubs each distance of the stakes is measured to (``ctx.Stakes.games``), the story
keeps the differences as facts only the code tells (``story.games_facts``, ``played_facts``, ``left_facts``) and the code writes them: next
to a distance (``job.side_table``), of the two sides of the match (``job.played_told``) and, in the run-in of a stage, the matches each side
has left (``job.left_told``). Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ai import context as ctx
from fbi.ai import packet, views
from fbi.api.services import reading, story
from fbi.competitions import round_words
from fbi.narrative import job as un

from .test_table_moves_ia354 import AWAY, HOME, SECOND, TOP
from .test_user_narrative import BY_MODEL, inp

#         1   2   3   4   5   6   7   8   9  10
POINTS = [30, 28, 27, 25, 19, 18, 17, 12, 11, 5]
"""``TOP``: the leader, the 2nd and the 3rd abroad, the 9th and the 10th down."""
TEN = [10] * 10


def table(points: list[int], words: dict[int, str], played: list[int]) -> list[ctx.TableRow]:
    """A table by its points, best first: the team of id k is k-th and has played ``played[k - 1]`` matches."""
    return [ctx.TableRow(i + 1, i + 1, p, n, words.get(i + 1)) for i, (p, n) in enumerate(zip(points, played, strict=True))]


def with_played(played: dict[int, int], base: int = 10) -> list[int]:
    return [played.get(rank, base) for rank in range(1, 11)]


def content(tb: list[ctx.TableRow], home: int, away: int, *, left: tuple[int, int] = (10, 10), whole: bool = False,
            matches: tuple[int, int] = (18, 18), label: str = "Regular Season - 9", moves: bool = True) -> dict[str, Any]:
    """The blocks of a packet the story reads for the table of a match, made as ``PacketBuilder._standings`` makes them."""
    by = {r.team_id: r for r in tb}
    out: dict[str, Any] = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}, "round": label}, "stakes": {}, "standings": {},
                           "table_games": {"version": packet.TABLE_GAMES}}
    if moves:
        out["table_moves"] = {"version": packet.TABLE_MOVES, "basis": "this_match_alone", "group": "Liga"}
    for side, me, other, n, total in (("home", home, away, left[0], matches[0]), ("away", away, home, left[1], matches[1])):
        st = ctx.stakes(tb, me, n, whole=whole)
        assert st is not None
        out["stakes"][side] = st.as_json()
        out["standings"][side] = {"rank": by[me].rank, "points": by[me].points, "played": by[me].played, "group": "Liga",
                                  "stage": "league", "teams": len(tb)}
        out["table_games"][side] = {**st.games(other), "matches": total if whole else None, "three": True}
        if moves:
            out["table_moves"][side] = ctx.after_match(tb, me, other, n)
    return out


def lines(c: dict[str, Any], lang: str = "es", **changes: Any) -> list[str]:
    whole = story.story_facts(c, [], [])
    out = un.code_told(inp(home=HOME, away=AWAY, facts=whole.facts, **changes))
    assert len(out["es"]) == len(out["en"]) and all(x["by"] == un.BY_CODE for x in out["es"] + out["en"])
    assert [x["refs"] for x in out["es"]] == [x["refs"] for x in out["en"]]
    return [str(x["text"]) for x in out[lang]]


def games(c: dict[str, Any]) -> dict[str, dict[str, Any]]:
    facts = story.games_facts(c)
    assert all(f.code == story.GAMES_CODE and f.section == f.params["side"] and f.ref == f"P:table_games.{f.params['side']}" for f in facts)
    return {f.section: {k: v for k, v in f.params.items() if k not in ("side", "team")} for f in facts}


# ── the rows a distance is measured to ──────────────────────────────────────────────────────


def test_the_stakes_keep_the_rows_their_distances_are_measured_to_and_say_nothing_new_to_a_reader() -> None:
    tb = table(POINTS, TOP, with_played({1: 11, 3: 10, 4: 9, 9: 8}))
    fourth = ctx.stakes(tb, 4, 10)
    assert fourth is not None and fourth.gap_up == 2 and fourth.gap_down == 14
    # the 4th has played 9: the last club abroad (the 3rd) 10, the first of the relegation zone (the 9th) 8, the leader 11
    assert fourth.games() == {"played": 9, "above": 1, "below": -1, "leader": 2, "second": None, "rival": []}
    assert fourth.games(rival=3)["rival"] == ["above"] and fourth.games(rival=1)["rival"] == ["leader"]
    leader = ctx.stakes(tb, 1, 10)
    assert leader is not None and leader.games(rival=2) == {"played": 11, "above": None, "below": -1, "leader": None, "second": -1,
                                                           "rival": ["below", "second"]}
    # nothing of it is in the block every reader of the packet is given, and two readings of the same table are still equal
    assert set(fourth.as_json()) == {"rank", "zone", "gap_up", "gap_down", "zone_above", "zone_below", "remaining", "max_gain", "settled",
                                     "pressure", "rule"}
    assert fourth == ctx.stakes(table(POINTS, TOP, TEN), 4, 10)
    bare = ctx.stakes(table(POINTS, {}, with_played({2: 9})), 2, 10)  # a table the provider words in no way: the leader's row alone
    assert bare is not None and bare.games() == {"played": 9, "above": None, "below": None, "leader": 1, "second": None, "rival": []}


def test_the_block_is_one_only_code_reads() -> None:
    assert "table_games" in views.CODE_BLOCKS and "table_games" in reading.PACKET_BLOCKS
    c = content(table(POINTS, TOP, with_played({4: 9})), 4, 8)
    assert "table_games" not in views.model_view(c) and "table_games" not in views.review_view(c)
    for code in (story.GAMES_CODE, story.PLAYED_CODE, story.LEFT_CODE):
        assert code in story.CODE_ONLY and code in un.NOT_SENT and code in un.TABLE_CODES


def test_the_new_facts_are_part_of_the_story_and_ask_no_model_for_anything() -> None:
    c = content(table(POINTS, TOP, with_played({4: 9})), 4, 8)
    whole, before = story.story_facts(c, [], []), story.story_facts({k: v for k, v in c.items() if k != "table_games"}, [], [])
    assert [f.code for f in whole.facts].count(story.GAMES_CODE) == 1 and story.GAMES_CODE not in [f.code for f in before.facts]
    assert whole.hash != before.hash, "the chronicle is written again..."
    assert whole.unranked == before.unranked, "... by the code alone: what a model was sent is what it was"


# ── next to a distance ──────────────────────────────────────────────────────────────────────


def test_a_distance_to_the_zone_above_and_a_margin_over_the_one_below_say_the_matches_played() -> None:
    # the 4th has a game in hand on the 3rd, the last club abroad; the 8th has played one more than the 9th, the first one down
    c = content(table(POINTS, TOP, with_played({4: 9, 9: 9})), 4, 8)
    assert games(c) == {"home": {"above": 1, "leader": 1, "rival": []}, "away": {"below": -1, "rival": []}}
    assert lines(c)[:2] == [f"{HOME} es 4.º en la tabla, a 2 puntos de las plazas internacionales con un partido menos.",
                            f"{AWAY} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso y un partido más."]
    assert lines(c, "en")[:2] == [f"{HOME} is 4th in the table, 2 points off the international places with a game in hand.",
                                  f"{AWAY} is 8th in the table, 1 point clear of the relegation zone having played a game more."]
    # two matches, and the other way round
    c = content(table(POINTS, TOP, with_played({3: 8, 8: 8})), 4, 8)
    assert lines(c)[:2] == [f"{HOME} es 4.º en la tabla, a 2 puntos de las plazas internacionales con 2 partidos más.",
                            f"{AWAY} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso y 2 partidos menos."]
    assert lines(c, "en")[:2] == [f"{HOME} is 4th in the table, 2 points off the international places having played 2 games more.",
                                  f"{AWAY} is 8th in the table, 1 point clear of the relegation zone with 2 games in hand."]
    # a second division, with the zone's own words
    second = table([30, 28, 27, 26, 24, 18, 17, 12, 11, 5], SECOND, with_played({5: 9}))
    assert lines(content(second, 5, 6))[0] == f"{HOME} es 5.º en la tabla, a 2 puntos de la zona de ascenso con un partido menos."


def test_the_same_matches_say_nothing_and_a_distance_that_is_not_told_has_no_note() -> None:
    same = content(table(POINTS, TOP, TEN), 4, 8)
    assert games(same) == {} and lines(same)[:2] == [f"{HOME} es 4.º en la tabla, a 2 puntos de las plazas internacionales.",
                                                      f"{AWAY} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso."]
    # the 5th is 8 points off the places abroad and 8 clear of the relegation zone (more than ``NEAR_MARGIN``): only the first is told,
    # so only the matches of the club that marks it - the 9th has played one fewer and no sentence says so
    c = content(table(POINTS, TOP, with_played({9: 9})), 5, 6)
    assert games(c)["home"] == {"below": -1, "rival": []}
    assert lines(c)[0] == f"{HOME} es 5.º en la tabla, a 8 puntos de las plazas internacionales."
    # more than ``MAX_GAMES`` matches apart is no game in hand: a table that does not read as one
    far = content(table(POINTS, TOP, with_played({4: 1})), 4, 8)
    assert games(far) == {} and lines(far)[0] == f"{HOME} es 4.º en la tabla, a 2 puntos de las plazas internacionales."


def test_the_leader_and_the_second() -> None:
    c = content(table(POINTS, TOP, with_played({1: 11})), 2, 5)
    assert lines(c)[0] == f"{HOME} es 2.º, en plazas internacionales, a 2 puntos del líder con un partido menos."
    assert lines(c, "en")[0] == f"{HOME} is 2nd, in the international places, 2 points behind the leader with a game in hand."
    # the leader's own sentence tells no lead here (``FBI_CONTEXT_PLACES`` off: no ``lead``), so no matches either
    assert lines(content(table(POINTS, TOP, with_played({1: 11})), 1, 5))[0] == f"{HOME} es líder de la tabla."


def test_level_on_points_says_but() -> None:
    level = table([30, 28, 27, 27, 19, 18, 17, 12, 11, 5], TOP, with_played({3: 11}))
    c = content(level, 4, 5)
    assert lines(c)[0] == f"{HOME} es 4.º en la tabla, igualado a puntos con las plazas internacionales pero con un partido menos."
    assert lines(c, "en")[0] == f"{HOME} is 4th in the table, level on points with the international places but with a game in hand."
    assert un.games_note(-1) == ("un partido más", "having played a game more") and un.games_note(3) == ("3 partidos menos", "with 3 games in hand")


def test_nothing_is_added_to_a_side_with_nothing_left() -> None:
    c = content(table(POINTS, TOP, with_played({6: 16}, base=17)), 5, 6, left=(1, 2), whole=True)
    assert lines(c)[:2] == [f"{HOME} es 5.º en la tabla y ya no se juega nada en ella.",
                            f"{AWAY} es 6.º en la tabla y ya no se juega nada en ella."]


# ── the two sides of the match ──────────────────────────────────────────────────────────────


def played(c: dict[str, Any]) -> dict[str, Any] | None:
    facts = story.played_facts(c)
    assert len(facts) <= 1 and all(f.code == story.PLAYED_CODE and f.section == f.params["side"] for f in facts)
    assert all(f.ref == f"P:standings.{f.params['side']}.played" for f in facts)
    return dict(facts[0].params) if facts else None


def test_two_sides_that_have_not_played_the_same_matches() -> None:
    # the 6th has 18 points in 8 matches, the 5th 21 in 10: three points and two matches behind
    c = content(table([30, 28, 27, 25, 21, 18, 17, 12, 11, 5], TOP, with_played({6: 8})), 5, 6)
    assert played(c) == {"side": "away", "team": AWAY, "rival": HOME, "games": 2, "gap": 3}
    assert lines(c) == [f"{HOME} es 5.º en la tabla, a 6 puntos de las plazas internacionales.",
                        f"{AWAY} es 6.º en la tabla, a 9 puntos de las plazas internacionales con 2 partidos menos.",
                        f"{AWAY} tiene 3 puntos menos que {HOME} y ha jugado 2 partidos menos."]
    assert lines(c, "en")[-1] == f"{AWAY} have 3 points fewer than {HOME} and have played 2 games fewer."
    one = content(table(POINTS, TOP, with_played({6: 9})), 6, 5)
    assert played(one) == {"side": "home", "team": HOME, "rival": AWAY, "games": 1, "gap": 1}
    assert lines(one)[-1] == f"{HOME} tiene 1 punto menos que {AWAY} y ha jugado un partido menos."
    assert lines(one, "en")[-1] == f"{HOME} have 1 point fewer than {AWAY} and have played a game fewer."
    level = content(table([30, 28, 27, 25, 19, 19, 17, 12, 11, 5], TOP, with_played({6: 9})), 5, 6)
    assert lines(level)[-1] == f"{AWAY} y {HOME} están igualados a puntos, y {AWAY} ha jugado un partido menos."
    assert lines(level, "en")[-1] == f"{AWAY} and {HOME} are level on points, and {AWAY} have played a game fewer."


@pytest.mark.parametrize(("points", "fewer", "why"), [
    ([30, 28, 27, 25, 23, 18, 17, 12, 11, 5], {6: 9}, "five points behind with one match in hand: it cannot reach the other side with it"),
    ([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], {5: 9}, "the side ahead on points has also played fewer: the table reads as it is"),
    ([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], {}, "the same matches"),
    ([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], {6: 1}, "nine matches apart: more than ``MAX_GAMES``, a table that does not read as one"),
])
def test_what_is_not_told_of_the_two_sides(points: list[int], fewer: dict[int, int], why: str) -> None:
    assert played(content(table(points, TOP, with_played(fewer)), 5, 6)) is None, why


def test_nothing_of_the_two_sides_without_the_arithmetic_of_the_match_or_out_of_one_table() -> None:
    c = content(table(POINTS, TOP, with_played({6: 9})), 5, 6)
    assert played(c) is not None
    assert played({k: v for k, v in c.items() if k != "table_moves"}) is None
    assert played({**c, "standings": {**c["standings"], "away": {**c["standings"]["away"], "group": "Otro grupo"}}}) is None
    assert played({**c, "standings": {**c["standings"], "home": {k: v for k, v in c["standings"]["home"].items() if k != "played"}}}) is None
    assert played({**c, "standings": {**c["standings"], "away": {**c["standings"]["away"], "played": 0, "points": 0}}}) is None


def test_the_matches_of_the_two_sides_are_told_once() -> None:
    # the club that marks the zone's line is the other side: the side's own sentence leaves the match in hand to the one of the two sides, which
    # says it with the point between them (IA-589: «… tiene 1 punto más que …, que está en zona de descenso» said both places again)
    c = content(table(POINTS, TOP, with_played({9: 9})), 8, 9)
    assert games(c) == {"away": {"above": 1, "leader": 1, "rival": []}}, "the 8th's margin over the 9th carries no note"
    assert lines(c) == [f"{HOME} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso.",
                        f"{AWAY} es 9.º, en zona de descenso.",
                        f"{HOME} caería a la zona de descenso si pierde.",
                        f"{un.OTHERS_AS_TODAY[0]}{AWAY} saldría de la zona de descenso si gana.",
                        f"{AWAY} tiene 1 punto menos que {HOME} y ha jugado un partido menos."]
    assert lines(c, "en")[-1] == f"{AWAY} have 1 point fewer than {HOME} and have played a game fewer."
    # … unless that sentence is not told (the side ahead has the match in hand): then the margin says it
    ahead = content(table(POINTS, TOP, with_played({8: 9})), 8, 9)
    assert played(ahead) is None
    assert lines(ahead)[0] == f"{HOME} es 8.º en la tabla, con 1 punto de margen sobre la zona de descenso y un partido menos."
    # the leader is named by the side's own sentence («del líder»): told there, and not again
    top = content(table(POINTS, TOP, with_played({1: 11})), 2, 1)
    assert played(top) == {"side": "home", "team": HOME, "rival": AWAY, "games": 1, "gap": 2}
    assert games(top)["home"] == {"leader": 1, "rival": ["leader"]}
    told = lines(top)
    assert told[0] == f"{HOME} es 2.º, en plazas internacionales, a 2 puntos del líder con un partido menos."
    assert not any("ha jugado" in x for x in told)


# ── the matches left ────────────────────────────────────────────────────────────────────────


def left(c: dict[str, Any]) -> list[int]:
    facts = story.left_facts(c)
    assert all(f.code == story.LEFT_CODE and f.ref == f"P:stakes.{f.params['side']}.remaining" for f in facts)
    return [int(f.params["remaining"]) for f in facts]


def test_the_matches_left_in_the_run_in() -> None:
    tb = table(POINTS, TOP, [15] * 10)
    same = content(tb, 5, 6, left=(4, 4), whole=True)
    assert left(same) == [4, 4]
    assert lines(same)[-1] == "A los dos equipos les quedan 4 partidos en la fase regular, contando este."
    assert lines(same, "en")[-1] == "Both sides have 4 matches left in the regular season, this one included."
    other = content(tb, 5, 6, left=(3, 4), whole=True)
    assert lines(other)[-1] == f"A {HOME} le quedan 3 partidos en la fase regular, contando este, y a {AWAY}, 4."
    assert lines(other, "en")[-1] == f"{HOME} have 3 matches left in the regular season, this one included, and {AWAY} 4."
    last = content(table(POINTS, TOP, [17] * 10), 5, 6, left=(2, 1), whole=True)
    assert lines(last)[-1] == f"Es el último partido de {AWAY} en la fase regular; a {HOME} le quedan 2, contando este."
    assert lines(last, "en")[-1] == f"It is {AWAY}'s last match of the regular season; {HOME} have 2 left, this one included."
    # a league phase of eight: told from its second half
    phase = content(tb, 5, 6, left=(4, 4), whole=True, matches=(8, 8), label="League Stage - 5")
    assert lines(phase)[-1] == "A los dos equipos les quedan 4 partidos en la fase de liga, contando este."


def test_one_match_left_for_both_is_the_last_match_of_the_stage() -> None:
    c = content(table(POINTS, TOP, [17] * 10), 5, 6, left=(1, 1), whole=True)
    assert left(c) == [] and [f.code for f in story.last_facts(c)] == [story.LAST_CODE] * 2
    assert lines(c)[-1] == "Es el último partido de los dos equipos en la fase regular."


@pytest.mark.parametrize(("changes", "why"), [
    ({"left": (6, 6)}, "six left: the run-in starts at ``LEFT_MAX``"),
    ({"left": (5, 6)}, "one of the two sides is not in it yet"),
    ({"left": (4, 4), "matches": (6, 6)}, "four left of a group of six: not its second half"),
    ({"left": (4, 4), "whole": False}, "a calendar not known to be the whole stage"),
    ({"left": (4, 4), "label": "Championship Round - 3"}, "a stage whose words are not known"),
    ({"left": (4, 4), "label": "Quarter-finals"}, "no match day"),
])
def test_what_is_not_told_of_the_matches_left(changes: dict[str, Any], why: str) -> None:
    kw: dict[str, Any] = {"whole": True, **changes}
    assert left(content(table(POINTS, TOP, [15] * 10), 5, 6, **kw)) == [], why


def test_a_league_that_is_the_competition_itself_is_told_as_the_league() -> None:
    same = content(table(POINTS, TOP, [15] * 10), 5, 6, left=(4, 4), whole=True)
    assert lines(same, league_itself=True)[-1] == "A los dos equipos les quedan 4 partidos en la liga, contando este."
    assert lines(same, "en", league_itself=True)[-1] == "Both sides have 4 matches left in the league season, this one included."
    last = content(table(POINTS, TOP, [17] * 10), 5, 6, left=(1, 1), whole=True)
    assert lines(last, league_itself=True)[-1] == "Es el último partido de los dos equipos en la liga."
    # only the provider's «Regular Season»: a league phase keeps its own words
    phase = content(table(POINTS, TOP, [15] * 10), 5, 6, left=(4, 4), whole=True, matches=(8, 8), label="League Stage - 5")
    assert lines(phase, league_itself=True)[-1] == "A los dos equipos les quedan 4 partidos en la fase de liga, contando este."


@pytest.mark.parametrize(("league", "label", "itself", "why"), [
    (39, "Regular Season - 20", True, "the Premier League: one league, its first place the champion"),
    (40, "Regular Season - 20", True, "the Championship: its promotion play-offs come after the league that gives the title"),
    (78, "Regular Season - 20", True, "the Bundesliga: its relegation play-off too"),
    (262, "Clausura - 3", False, "the Liga MX: two tournaments, each decided by its liguilla"),
    (253, "Regular Season - 3", False, "the MLS: the title is the MLS Cup's"),
    (239, "Clausura - 3", False, "Colombia: the title is decided after the first phase"),
    (179, "Regular Season - 3", False, "Scotland: the league splits, and the title is the championship group's"),
    (2, "League Stage - 7", False, "the Champions League: a league phase before the knock-out"),
    (39, "Final", False, "a label the rules do not have"),
    (999999, "Regular Season - 3", False, "a competition without a rulebook"),
])
def test_which_match_days_are_of_the_league_itself(league: int, label: str, itself: bool, why: str) -> None:
    assert round_words.league_itself(league, 2026, label) is itself, why
    assert round_words.league_itself(None, 2026, label) is False and round_words.league_itself(league, 2026, None) is False


def test_a_version_whose_model_tells_the_table_writes_nothing() -> None:
    c = content(table(POINTS, TOP, with_played({6: 14}, base=15)), 5, 6, left=(4, 5), whole=True)
    facts = story.story_facts(c, [], []).facts
    assert un.left_told(inp(home=HOME, away=AWAY, facts=facts)) is not None
    assert un.played_told(inp(home=HOME, away=AWAY, facts=facts)) is not None
    assert un.left_told(inp(home=HOME, away=AWAY, facts=facts, version=BY_MODEL)) is None
    assert un.played_told(inp(home=HOME, away=AWAY, facts=facts, version=BY_MODEL)) is None
