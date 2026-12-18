"""BE-127: the leaders of a competition season the provider does not list, from the sheets read with the rule of BE-125 - without a
database: the sums, the places, the minimum minutes, the order of the lists and the switch."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.problem import ApiError
from fbi.api.services import player_leaders as svc

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)
FIRST = {"passes_total": T0, "shots_total": T0, "shots_on": T0, "passes_key": T0, "dribbles_success": T0}


def row(fixture: int, player: int, *, side: str = "home", minutes: int = 90, rating: float | None = None, team: int = 1, **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(svc.COLUMNS)
    out.update(fixture_id=fixture, team_side=side, kickoff_at=T0 + timedelta(days=fixture), player_id=player, player_name=f"Jugador {player}",
               minutes=minutes, rating=rating, team_id=team, team_name=f"Club {team}", team_provider_id=900 + team, team_logo=None)
    out.update(given)
    return out


def test_the_sums_read_each_sheet_with_the_rule() -> None:
    rows = [row(1, 1, passes_total=20, shots_total=3, shots_on=None, rating=7.0), row(1, 2, passes_total=30, shots_total=None, rating=6.5),
            row(2, 1, passes_total=25, shots_total=None, shots_on=2, team=2, rating=8.0),
            row(3, 3, side="away", shots_total=None, passes_total=None)]
    got = svc.tallies(rows, FIRST)
    assert got[1].total["shots_total"] == 3 and got[1].matches["shots_total"] == 2 and got[1].minutes["shots_total"] == 180
    assert got[1].total["shots_on_target"] == 2 and got[1].matches["shots_on_target"] == 2, "the NULL of the first match is a 0"
    assert got[2].total["shots_total"] == 0 and got[2].matches["shots_total"] == 1
    assert got[3].matches["shots_total"] == 0, "a sheet without detail measures nothing"
    assert got[1].total["rating"] == 15.0 and got[1].matches["rating"] == 2
    assert got[1].team is not None and got[1].team.name == "Club 2", "the team of his latest appearance"


def test_the_first_match_of_a_counter_holds_for_the_leaders() -> None:
    got = svc.tallies([row(1, 1, passes_total=20, passes_key=None), row(5, 1, passes_total=20, passes_key=None)],
                      {"passes_total": T0, "passes_key": T0 + timedelta(days=3)})
    assert got[1].matches["passes_key"] == 1, "before the season's first key pass the NULL is not measured"


def _players(spec: dict[int, tuple[float, int, int]], metric: str = "shots_total") -> dict[int, svc.Tally]:
    out = {}
    for pid, (total, matches, minutes) in spec.items():
        t = svc.Tally(f"J{pid:02d}")
        t.total[metric], t.matches[metric], t.minutes[metric] = total, matches, minutes
        out[pid] = t
    return out


def test_equal_values_share_a_place_and_fewer_minutes_go_first() -> None:
    players = _players({1: (10, 5, 450), 2: (12, 6, 540), 3: (10, 4, 360), 4: (7, 8, 720), 5: (10, 5, 450)})
    got = svc.ranked(players, "shots_total", "total", min_minutes=0, limit=10)
    assert [(e.rank, e.player_id) for e in got] == [(1, 2), (2, 3), (2, 1), (2, 5), (5, 4)]
    assert [e.player_id for e in svc.ranked(players, "shots_total", "total", min_minutes=0, limit=2)] == [2, 3]


def test_a_rate_needs_the_minimum_minutes() -> None:
    players = _players({1: (3, 1, 90), 2: (10, 6, 540), 3: (5, 5, 449)})
    got = svc.ranked(players, "shots_total", "per90", min_minutes=450, limit=10)
    assert [(e.player_id, e.value) for e in got] == [(2, 1.667)], "the substitute with 90 minutes does not top the list"


def test_the_lists_in_order() -> None:
    lists = svc.lists_of({}, 10)
    assert [(x.metric, x.mode, x.min_minutes) for x in lists] == [
        ("shots_total", "total", 0), ("shots_total", "per90", 450), ("shots_on_target", "total", 0), ("shots_on_target", "per90", 450),
        ("passes_key", "total", 0), ("passes_key", "per90", 450), ("dribbles_success", "total", 0), ("dribbles_success", "per90", 450),
        ("rating", "mean", 450)]
    assert all(x.entries == [] for x in lists)


def test_the_route_is_closed_while_profiles_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_PROFILES", "0")
    with pytest.raises(ApiError) as e:
        svc.public(None, 1)  # type: ignore[arg-type]
    assert e.value.status == 404
