"""BE-127 and UX-373: the leaders of a competition season from what its players add up to - without a database: the places, the minimum
minutes, the order of the lists, the total beside a rate and the switch. How each sheet is read is checked against a database
(``tests/integration/test_season_players_ux373.py``)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fbi.api.contracts.common import TeamRef
from fbi.api.problem import ApiError
from fbi.api.services import player_leaders as svc
from fbi.api.services import season_players as sp


def player(pid: int, metric: str = "shots_total", total: float = 0.0, matches: int = 0, minutes: int = 0) -> sp.SeasonPlayer:
    nothing = sp.Sum(0.0, 0, 0)
    sums = dict.fromkeys((*(m for m, _ in sp.COUNTS), sp.RATING), nothing)
    sums[metric] = sp.Sum(total, matches, minutes)
    return sp.SeasonPlayer(id=pid, name=f"J{pid:02d}", photo_url=f"https://media.example/{pid}.png", position="Attacker", nationality="Colombia",
                           team=TeamRef(id=1, name="Club 1", provider_team_id=901), matches=matches, minutes=minutes, sums=sums, on_target=(0, 0))


def players(spec: dict[int, tuple[float, int, int]], metric: str = "shots_total") -> list[sp.SeasonPlayer]:
    return [player(pid, metric, *given) for pid, given in spec.items()]


def test_equal_values_share_a_place_and_fewer_minutes_go_first() -> None:
    found = players({1: (10, 5, 450), 2: (12, 6, 540), 3: (10, 4, 360), 4: (7, 8, 720), 5: (10, 5, 450)})
    got = svc.ranked(found, "shots_total", "total", min_minutes=0, limit=10)
    assert [(e.rank, e.player_id) for e in got] == [(1, 2), (2, 3), (2, 1), (2, 5), (5, 4)]
    assert [e.player_id for e in svc.ranked(found, "shots_total", "total", min_minutes=0, limit=2)] == [2, 3]


def test_a_rate_needs_the_minimum_minutes_and_says_the_total_behind_it() -> None:
    got = svc.ranked(players({1: (3, 1, 90), 2: (10, 6, 540), 3: (5, 5, 449)}), "shots_total", "per90", min_minutes=450, limit=10)
    assert [(e.player_id, e.value, e.total) for e in got] == [(2, 1.667, 10)], "the substitute with 90 minutes does not top the list"
    assert got[0].photo_url == "https://media.example/2.png"


def test_a_mean_has_no_total_and_who_is_not_measured_has_no_place() -> None:
    got = svc.ranked(players({1: (36.5, 5, 450), 2: (0, 0, 0)}, "rating"), "rating", "mean", min_minutes=450, limit=10)
    assert [(e.player_id, e.value, e.total) for e in got] == [(1, 7.3, None)]
    assert svc.ranked(players({1: (0, 6, 540), 2: (0, 0, 540)}, "goals"), "goals", "total", min_minutes=0, limit=10) == [], "a 0 leads nothing"


def test_a_total_is_the_seasons_count_and_a_rate_is_of_the_minutes_there_are() -> None:
    """IA-503: the goals of every match, sheet or no sheet; one with no sheet at all has his place and no minutes."""
    ten = replace(player(1, "goals", 9, 9, 810), counted={"goals": 10})
    alone = replace(player(2, "goals"), id=None, counted={"goals": 10, "assists": 0})
    total = svc.ranked([alone, ten, player(3, "goals", 4, 5, 450)], "goals", "total", min_minutes=0, limit=10)
    assert [(e.rank, e.player_id, e.value, e.matches_with_data, e.minutes_with_data) for e in total] == [
        (1, 1, 10.0, 9, 810), (1, None, 10.0, None, None), (3, 3, 4.0, 5, 450)]
    rate = svc.ranked([alone, ten], "goals", "per90", min_minutes=450, limit=10)
    assert [(e.player_id, e.value, e.total) for e in rate] == [(1, 1.0, 9)]
    assert svc.ranked([alone, ten], "shots_total", "total", min_minutes=0, limit=10) == []


def test_the_lists_in_order() -> None:
    lists = svc.lists_of([], 10)
    counts = ["goals", "assists", "shots_total", "shots_on_target", "passes_key", "dribbles_success", "yellow_cards"]
    assert [(x.metric, x.mode, x.min_minutes) for x in lists] == [
        *((m, mode, minimum) for m in counts for mode, minimum in (("total", 0), ("per90", 450))), ("rating", "mean", 450)]
    assert all(x.entries == [] for x in lists)


def test_the_route_is_closed_while_profiles_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_PROFILES", "0")
    with pytest.raises(ApiError) as e:
        svc.public(None, 1)  # type: ignore[arg-type]
    assert e.value.status == 404
