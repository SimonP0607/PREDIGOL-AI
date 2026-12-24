"""Which side of a match a man was on (plan F3, ``fbi.people.sides``): when a list of a match is the other way round - by the statistics of the same
match or by the other matches of its men (``sides-v2``, BE-136) - and how the statistics and the sheets are put together into the team a man was in.
The mistake being corrected is the provider's: it gives each team of a match the players of the other."""

from __future__ import annotations

import random
from datetime import UTC, date, datetime, timedelta

import pytest

from fbi.people import sides
from fbi.people.player_history import MatchRow, placed_matches
from fbi.people.sides import Verdict, Witness, judge

DAY = date(2026, 3, 1)
HOME_TEAM, AWAY_TEAM = 10, 20


def row(man: int, side: str, match: int = 1) -> MatchRow:
    return (man, match, DAY, side, HOME_TEAM, AWAY_TEAM)


def team_of(result: list[tuple[int, int, date, int]], man: int, match: int = 1) -> int | None:
    found = [team for m, f, _, team in result if (m, f) == (man, match)]
    return found[0] if found else None


def test_the_version_and_the_thresholds_of_the_rule_are_the_ones_the_data_was_measured_with() -> None:
    # 404 of 274,813 sheets are crossed, on all but one of their men; nothing lies between 10 % and 90 % of disagreement (production, 22 Oct 2026)
    assert (sides.VERSION, sides.MIN_MEN, sides.APART_PERCENT) == ("sides-v1", 5, 80)
    assert (sides.TURNED_VERSION, sides.VETO_MEN) == ("sides-v2", 3)


@pytest.mark.parametrize(("men", "apart", "crossed"), [
    (22, 22, True), (22, 21, True), (22, 18, True), (20, 16, True), (20, 15, False), (10, 8, True), (10, 7, False),
    (5, 5, True), (5, 4, True), (5, 3, False), (5, 0, False),
    (4, 4, False), (1, 1, False), (0, 0, False),   # too few men in the statistics to say anything
])
def test_a_sheet_is_crossed_when_enough_of_its_men_are_in_the_statistics_on_the_other_side(men: int, apart: int, crossed: bool) -> None:
    assert sides.is_crossed(men, apart) is crossed


def test_the_other_side_of_a_match() -> None:
    assert (sides.other("home"), sides.other("away")) == ("away", "home")
    assert sides.SIDES == ("home", "away")
    with pytest.raises(KeyError):
        sides.other("neutral")


def test_a_sheet_and_statistics_that_agree_place_every_man_on_his_side() -> None:
    sheet = [row(1, "home"), row(2, "away")]
    statistics = [row(1, "home"), row(2, "away")]
    result, nowhere = placed_matches(sheet, statistics)
    assert nowhere == 0 and team_of(result, 1) == HOME_TEAM and team_of(result, 2) == AWAY_TEAM and len(result) == 2


def test_the_statistics_win_over_the_sheet_for_a_man_they_name() -> None:
    result, nowhere = placed_matches([row(1, "home")], [row(1, "away")])
    assert nowhere == 0 and result == [(1, 1, DAY, AWAY_TEAM)]


def test_a_man_only_the_sheet_names_is_on_the_side_of_his_sheet_and_one_only_the_statistics_name_is_where_they_say() -> None:
    result, nowhere = placed_matches([row(1, "home")], [row(2, "away")])
    assert nowhere == 0 and sorted(result) == [(1, 1, DAY, HOME_TEAM), (2, 1, DAY, AWAY_TEAM)]


def test_a_man_in_both_sheets_and_not_in_the_statistics_is_nowhere() -> None:
    sheet = [row(1, "home"), row(1, "away"), row(2, "home")]
    result, nowhere = placed_matches(sheet, [])
    assert nowhere == 1 and result == [(2, 1, DAY, HOME_TEAM)]
    # ...but the statistics place him when they name him
    result, nowhere = placed_matches(sheet, [row(1, "away")])
    assert nowhere == 0 and sorted(result) == [(1, 1, DAY, AWAY_TEAM), (2, 1, DAY, HOME_TEAM)]


def test_a_match_with_no_statistics_is_read_from_its_sheet() -> None:
    sheet = [row(n, "home") for n in range(1, 12)] + [row(n, "away") for n in range(12, 23)]
    result, nowhere = placed_matches(sheet, [])
    assert nowhere == 0 and all(team_of(result, n) == (HOME_TEAM if n < 12 else AWAY_TEAM) for n in range(1, 23))


def test_the_same_man_in_two_matches_is_placed_in_each_by_its_own_facts() -> None:
    sheet = [row(1, "away", match=1), row(1, "away", match=2)]
    result, nowhere = placed_matches(sheet, [row(1, "home", match=2)])
    # match 1: only his sheet, which says away; match 2: the statistics say home
    assert nowhere == 0 and sorted(result) == [(1, 1, DAY, AWAY_TEAM), (1, 2, DAY, HOME_TEAM)]


def test_the_result_does_not_depend_on_the_order_of_the_rows() -> None:
    rng = random.Random(2026)
    for _ in range(200):
        sheet = [row(rng.randrange(1, 30), rng.choice(sides.SIDES), rng.randrange(1, 4)) for _ in range(rng.randrange(0, 40))]
        statistics = [row(rng.randrange(1, 30), rng.choice(sides.SIDES), rng.randrange(1, 4)) for _ in range(rng.randrange(0, 25))]
        expected = placed_matches(sheet, statistics)
        shuffled_sheet, shuffled_statistics = sheet[:], statistics[:]
        rng.shuffle(shuffled_sheet)
        rng.shuffle(shuffled_statistics)
        assert placed_matches(shuffled_sheet, shuffled_statistics) == expected


def test_whatever_the_sheets_say_the_statistics_decide_the_men_they_name() -> None:
    rng = random.Random(7)
    for _ in range(200):
        sheet = [row(rng.randrange(1, 30), rng.choice(sides.SIDES)) for _ in range(rng.randrange(0, 40))]
        by_stats = {rng.randrange(1, 30): rng.choice(sides.SIDES) for _ in range(rng.randrange(0, 20))}
        result, _ = placed_matches(sheet, [row(m, s) for m, s in by_stats.items()])
        for man, side in by_stats.items():
            assert team_of(result, man) == (HOME_TEAM if side == "home" else AWAY_TEAM)


# ── sides-v2: what the other matches of its men say of a list ─────────────────────────────────────────────────────────────

KICKOFF = datetime(2026, 2, 4, 20, 0, tzinfo=UTC)


def men(side: str, n: int, *, before: bool | None = None, after: bool | None = None, days: int = 4) -> list[Witness]:
    """``n`` men a list puts on ``side``, whose other matches say all the same; the next one ``days`` after."""
    return [Witness(side, before, after, None if after is None else KICKOFF + timedelta(days=days)) for _ in range(n)]


def test_a_list_whose_men_played_their_last_match_for_the_rival_is_the_other_way_round_since_the_kick_off() -> None:
    """Manchester City - Newcastle, 4-feb-2026: the statistics put the men of each in the block of the other (production, 24-dic-2026: 0 and 20
    with a witness on the home side, 0 and 19 on the other)."""
    found = judge([*men("home", 20, before=True), *men("away", 19, before=True), *men("away", 1)], KICKOFF)
    assert found == Verdict(39, 39, True, KICKOFF)


def test_a_list_whose_men_are_where_they_play_is_as_it_should_be() -> None:
    found = judge([*men("home", 20, before=False), *men("away", 17, before=False), *men("away", 3, before=True)], KICKOFF)
    assert found == Verdict(40, 3, False, KICKOFF), "three men who changed clubs say nothing of the list"


def test_the_matches_before_decide_alone_when_they_are_enough() -> None:
    # five men with a match before are enough; what forty say later is not looked at
    later = men("away", 40, after=False)
    assert judge([*men("home", 5, before=True), *later], KICKOFF) == Verdict(5, 5, True, KICKOFF)
    assert judge([*men("home", 5, before=False), *men("away", 40, after=True)], KICKOFF) == Verdict(5, 0, False, KICKOFF)


@pytest.mark.parametrize(("apart", "own", "turned"), [(5, 0, True), (4, 1, True), (4, 0, None), (8, 2, True), (7, 3, False), (0, 0, None)])
def test_it_takes_five_men_with_a_witness_and_four_in_five_of_them(apart: int, own: int, turned: bool | None) -> None:
    found = judge([*men("home", apart, before=True), *men("home", own, before=False), *men("away", 11)], KICKOFF)
    assert (None if found is None else found.turned) is turned


def test_the_men_of_one_side_who_say_it_is_right_stop_the_whole_list() -> None:
    # both blocks carry the away team's men: the home one is wrong and the away one is right, which is not a list the other way round
    assert judge([*men("home", 20, before=True), *men("away", 3, before=False)], KICKOFF) == Verdict(23, 20, False, KICKOFF)
    # one or two men of the other side who changed clubs do not
    assert judge([*men("home", 20, before=True), *men("away", 2, before=False)], KICKOFF) == Verdict(22, 20, True, KICKOFF)


def test_without_enough_matches_before_the_ones_after_complete_it_and_say_since_when_it_is_known() -> None:
    first, second = KICKOFF + timedelta(days=3), KICKOFF + timedelta(days=10)
    witnesses = [*men("home", 2, before=True), *men("home", 2, after=True, days=3), *men("away", 3, after=True, days=10), *men("away", 9)]
    found = judge(witnesses, KICKOFF)
    assert found == Verdict(7, 7, True, second), "four men after the first match later; the fifth came with the second"
    assert judge([*witnesses, *men("home", 1, after=True, days=3)], KICKOFF) == Verdict(8, 8, True, first)


def test_it_is_known_since_the_last_time_it_became_true() -> None:
    # five say so on the third day, four who say otherwise come on the fifth and twenty more on the ninth
    witnesses = [*men("home", 5, after=True, days=3), *men("home", 4, after=False, days=5), *men("home", 20, after=True, days=9)]
    assert judge(witnesses, KICKOFF) == Verdict(29, 25, True, KICKOFF + timedelta(days=9))
    assert judge(witnesses[:9], KICKOFF) == Verdict(9, 5, False, KICKOFF + timedelta(days=5)), "and so is the answer that it is as it should be"


def test_the_verdict_does_not_depend_on_the_order_of_the_men() -> None:
    rng = random.Random(136)
    for _ in range(300):
        witnesses = [Witness(rng.choice(sides.SIDES), rng.choice((None, None, True, False)), *(
            (rng.choice((True, True, False)), KICKOFF + timedelta(days=rng.randrange(1, 5))) if rng.random() < 0.7 else (None, None)))
            for _ in range(rng.randrange(0, 30))]
        expected = judge(witnesses, KICKOFF)
        rng.shuffle(witnesses)
        assert judge(witnesses, KICKOFF) == expected
        if expected is not None:
            assert expected.known_from >= KICKOFF and expected.men >= sides.MIN_MEN
            assert not expected.turned or sides.is_crossed(expected.men, expected.apart)
