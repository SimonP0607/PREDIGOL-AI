"""What the past meetings of two teams say of their cards (sixth axis, IA-580): what was to be expected of a meeting, the excess of a pair held to
nought, the factor, what goes in the version of a week, and that only the cards carry it. The pass over a real database is in
tests/integration/test_family_league_ia575.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.families import versioning
from fbi.families.fit import OUTCOME_KNOWN_AFTER, Dispersion, Match
from fbi.familylevel import job, league, level, own, pairs

AT = datetime(2026, 12, 27, 12, tzinfo=UTC)
MONDAY = level.block_start(AT)
CARDS, YELLOW, SHOTS = league.SPECS
HOT, COLD = (1, 2), (3, 4)


def season(*, hot: int = 8, usual: int = 4, days: int = 700, last: datetime = AT) -> list[Match]:
    """Four teams that meet each other every four days, ``usual`` cards a match shared alike; those of ``HOT`` have ``hot``."""
    fixtures = [(1, 2), (3, 4), (1, 3), (2, 4), (1, 4), (2, 3)]
    out = []
    for i in range(days // 4):
        home, away = fixtures[i % 6] if i // 6 % 2 == 0 else fixtures[i % 6][::-1]
        cards = hot if {home, away} == set(HOT) else usual
        out.append(Match(i, last - timedelta(days=days) + timedelta(days=4 * i), home, away, cards // 2, cards - cards // 2))
    return out


def test_a_fixture_that_heats_up_has_an_excess_and_the_others_of_its_teams_have_not() -> None:
    known = pairs.Meetings({7: season()}, at=AT)
    excess, read = known.excess(*HOT)
    assert 25 <= read <= 30
    assert 1.5 < excess < 4.0, "twice the usual cards, less what its two teams give anyway, held to nought by six meetings"
    assert known.excess(2, 1) == (excess, read), "at either ground"
    assert known.excess(*COLD)[0] < 0.5, "its teams give the usual ones in theirs"
    calm = pairs.Meetings({7: season(hot=4)}, at=AT)
    assert calm.excess(*HOT)[0] == pytest.approx(0.0, abs=0.05) and calm.excess(1, 99) == (0.0, 0)


def test_the_older_meetings_count_for_less_and_a_few_are_held_to_nought() -> None:
    played = season(hot=4)
    met = [i for i, m in enumerate(played) if {m.home_id, m.away_id} == set(HOT)]

    def with_a_hot_one(i: int) -> float:
        heated = [Match(m.fixture_id, m.kickoff_at, m.home_id, m.away_id, m.home + 5, m.away + 5) if j == i else m for j, m in enumerate(played)]
        return pairs.Meetings({7: heated}, at=AT).excess(*HOT)[0]

    assert with_a_hot_one(met[-4]) > with_a_hot_one(met[4]) > 0.1
    few = pairs.Meetings({7: season(hot=4), 8: [Match(9000, AT - timedelta(days=30), 1, 2, 8, 8)]}, at=AT)
    assert few.excess(*HOT)[1] == pairs.Meetings({7: season(hot=4)}, at=AT).excess(*HOT)[1], "a competition with too few matches around it says nothing"


def test_nothing_learnt_after_the_moment_is_read() -> None:
    played = season()
    later = [Match(9001, AT - OUTCOME_KNOWN_AFTER / 2, 1, 2, 9, 9), Match(9002, AT + timedelta(days=1), 1, 2, 9, 9)]
    assert pairs.Meetings({7: [*played, *later]}, at=AT).excess(*HOT) == pairs.Meetings({7: played}, at=AT).excess(*HOT)


def test_a_fifth_of_the_excess_comes_back_shared_by_both_sides_and_only_in_the_cards() -> None:
    known = pairs.Meetings({7: season()}, at=AT)
    excess, _ = known.excess(*HOT)
    k = known.factor("cards_lines_ft", 1, 2, 4.0)
    assert k == pytest.approx((4.0 + 0.18 * excess) / 4.0) and k > 1.05
    assert known.factor("yellow_ft", 1, 2, 4.0) == pytest.approx((4.0 + 0.19 * excess) / 4.0)
    assert known.factor("shots_ft", 1, 2, 24.0) == known.factor("corners_ft", 1, 2, 9.5) == known.factor("cards_lines_ft", 1, 99, 4.0) == 1.0
    assert known.factor("cards_lines_ft", 1, 2, 0.5) == pairs.LIMITS[1], "never beyond what a pair was seen to do"
    assert pairs.SLOPE == {"cards_lines_ft": 0.18, "yellow_ft": 0.19} and set(pairs.SLOPE) < set(league.COUNTS)


def test_the_version_of_a_week_of_the_cards_says_so_and_the_one_of_the_shots_is_the_same() -> None:
    assert league.EDITION.spec(SHOTS, MONDAY) == job.spec_of(SHOTS, MONDAY) == own.OWN.spec(SHOTS, MONDAY)
    assert league.EDITION.spec(CARDS, MONDAY) == f"{job.spec_of(CARDS, MONDAY)},pairs=0.18" != own.OWN.spec(CARDS, MONDAY)
    week = own.Week(level.WeekLevel(MONDAY, {"cards_lines_ft": level.Factor(1.0, 1.0, 1500)}), Dispersion(0.0, 0.0, 0.0), 6000)
    hyper = own.hyper_of(CARDS, week, league.EDITION)
    assert (hyper["pair_slope"], hyper["pair_half_life_days"], hyper["pair_hold"], hyper["pair_history_days"], hyper["pair_around_days"]) == (0.18, 3650, 6.0, 1460, 180)
    assert not any(k.startswith("pair_") for k in {**own.hyper_of(SHOTS, week, league.EDITION), **own.hyper_of(CARDS, week)}), "the level alone, as before"
    assert versioning.version_string(league.EDITION.spec(YELLOW, MONDAY)).count("pairs=0.19") == 1


def test_a_match_is_stated_with_its_meetings_on_top_of_everything_else() -> None:
    history = {7: season(days=1000)}
    loaded: Any = {"cards_lines_ft": history}
    targets = {7: [(1, *HOT), (2, *COLD)]}
    how: dict[str, Any] = {"at": AT, "week": level.WeekLevel(MONDAY, {}), "dispersion": Dispersion(0.0, 0.0, 0.0), "available": frozenset({"CARDS_OU"})}
    plain = {s.fixture_id: s for s in own.stated(CARDS, loaded, targets, report=job.SpecReport(), **how)}
    known = pairs.Meetings(history, at=AT)
    moved = {s.fixture_id: s for s in own.stated(CARDS, loaded, targets, report=job.SpecReport(), meetings=known, **how)}
    total = plain[1].mean_home + plain[1].mean_away
    k = known.factor("cards_lines_ft", *HOT, total)
    assert k > 1.05 and (moved[1].mean_home, moved[1].mean_away) == pytest.approx((plain[1].mean_home * k, plain[1].mean_away * k))
    assert moved[1].digest != plain[1].digest and moved[2].mean_home == pytest.approx(plain[2].mean_home, rel=0.05)
