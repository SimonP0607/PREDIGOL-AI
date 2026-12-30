"""BE-152: what is asked of the source to know every season of the players' careers (``fbi.ingestion.careers``), without a database."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from apps.worker import scheduler

from fbi.ingestion import careers
from fbi.ingestion.backfill import KIND_ORDER
from fbi.ingestion.careers import (
    FIGURES,
    TOGETHER,
    awake,
    last_finished,
    pages_after,
    rows_of,
    units_of,
)
from fbi.providers.lanes import DEFAULT_LANES, LANE_OF_JOB


@pytest.mark.parametrize(("day", "season"), [("2026-12-28", 2025), ("2027-01-02", 2025), ("2027-07-31", 2025), ("2027-08-01", 2026), ("2027-12-31", 2026)])
def test_only_the_seasons_every_competition_has_finished(day: str, season: int) -> None:
    assert last_finished(datetime.fromisoformat(day).replace(tzinfo=UTC)) == season


def test_a_club_is_asked_whole_for_three_of_ours_and_a_man_alone_for_fewer() -> None:
    missing = [(p, 529, 2024, False) for p in (1, 2, 3, 4)] + [(5, 40, 2025, False), (6, 40, 2025, False)] + [(7, 41, 2024, False)]
    units = units_of(missing, newest=2025)
    assert [(u.key, u.season) for u in units] == [("player:5", 2025), ("player:6", 2025), ("team:529", 2024), ("player:7", 2024)], "the newest season first, and in it the clubs"
    assert units[2].params == {"team": 529, "season": 2024, "page": 1} and units[3].params == {"id": 7, "season": 2024}
    assert [u.priority for u in units] == [99, 99, 196, 199] and TOGETHER == 3


def test_a_man_with_two_clubs_in_a_season_is_asked_once() -> None:
    assert [u.key for u in units_of([(5, 40, 2023, False), (5, 41, 2023, False)], newest=2025)] == ["player:5"]


def test_a_club_that_was_asked_before_a_man_was_known_is_not_asked_again() -> None:
    late = [(p, 529, 2024, True) for p in (8, 9, 10, 11)]
    assert {u.key for u in units_of(late, newest=2025)} == {"player:8", "player:9", "player:10", "player:11"}


def entry(pid: int, *stats: dict[str, Any]) -> dict[str, Any]:
    return {"player": {"id": pid, "name": f"J{pid}"}, "statistics": list(stats)}


def stat(team: int, league: int, season: int, apps: int | None, goals: int | None = 0, rating: str | None = "7.123456", minutes: int | None = 900) -> dict[str, Any]:
    return {"team": {"id": team, "name": "Club"}, "league": {"id": league, "season": season, "name": "Liga"},
            "games": {"appearences": apps, "lineups": apps, "minutes": minutes, "rating": rating, "position": "Attacker"},
            "goals": {"total": goals, "assists": 1, "conceded": None, "saves": None}, "cards": {"yellow": 2, "red": 0}, "penalty": {"scored": 1}}


def test_a_row_for_each_club_and_competition_he_played_in() -> None:
    got = rows_of({"response": [entry(154, stat(529, 140, 2016, 34, 37), stat(529, 2, 2016, 9, 11, rating=None), stat(529, 143, 2016, 0, 0, minutes=0)), entry(0, stat(1, 1, 2016, 3))]})
    assert set(got) == {(154, 2016, 529, 140), (154, 2016, 529, 2)}, "a season on the bench says nothing, nor does nobody"
    league = dict(zip(FIGURES, got[154, 2016, 529, 140], strict=True))
    assert (league["appearances"], league["goals"], league["assists"], league["yellow_cards"], league["penalties_scored"]) == (34, 37, 1, 2, 1)
    assert league["goals_conceded"] is None and league["rating"] is not None and got[154, 2016, 529, 2][-1] is None


def test_a_figure_that_cannot_be_is_not_recorded_and_the_others_stay() -> None:
    """BE-157: 29 Dec 2026, three pages of a club lost for a player with -8, -13 and -5 minutes."""
    said = {"response": [entry(1408, stat(161, 81, 2021, 1, minutes=-13)), entry(123, stat(161, 81, 2021, 0, minutes=-8)), entry(9, stat(161, 81, 2021, 30, -1, "11.2", 2700))]}
    got = rows_of(said)
    assert set(got) == {(1408, 2021, 161, 81), (9, 2021, 161, 81)}, "no matches and minutes that cannot be: he did not play"
    one, nine = (dict(zip(FIGURES, got[p, 2021, 161, 81], strict=True)) for p in (1408, 9))
    assert one["appearances"] == 1 and one["minutes"] is None and one["assists"] == 1
    assert nine["minutes"] == 2700 and nine["goals"] is None and nine["rating"] is None and nine["appearances"] == 30


def test_the_other_pages_of_a_club() -> None:
    assert list(pages_after({"paging": {"current": 1, "total": 3}})) == [2, 3]
    assert list(pages_after({"paging": {"current": 1, "total": 1}})) == [] and list(pages_after({"paging": {"total": True}})) == [] and list(pages_after({})) == []


def test_it_waits_while_the_server_makes_its_copies() -> None:
    night = datetime(2026, 12, 29, 4, 17, tzinfo=UTC)
    assert not awake(night) and awake(night.replace(hour=3)) and awake(night.replace(hour=5))


def test_it_is_off_by_default_and_last_in_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_PLAYER_CAREERS", raising=False)
    assert careers.enabled() is False
    monkeypatch.setenv("FBI_PLAYER_CAREERS", "1")
    assert careers.enabled() is True
    lane = DEFAULT_LANES[-1]
    assert LANE_OF_JOB[careers.KIND] == lane.name == "carreras" and not lane.vital and lane.quiet
    assert lane.ceiling == (1 - careers.FLOOR / 60_000) * 60_000 and lane.pause_at == 0.75, "its lane and its floor say the same of a day of 60,000"
    assert KIND_ORDER[-1] == careers.KIND and careers.KIND in scheduler.WORKER_JOB_TYPES
