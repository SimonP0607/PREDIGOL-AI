"""UX-625, «Así quedó la fecha»: which match day is told, when it is over, the eleven it leaves and the one that comes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services import round_recap as svc

SATURDAY = datetime(2026, 12, 26, 15, 0, tzinfo=UTC)
AT = SATURDAY + timedelta(days=3)


def _m(i: int, day: int = 17, *, days: float = 0, group: str = "finished", stage: str = "Regular Season", score: tuple[int, int] | None = (1, 0)) -> dict[str, Any]:
    told = score if group == "finished" else None
    return {"id": i, "round": f"{stage} - {day}", "kickoff_at": SATURDAY + timedelta(days=days), "status_group": group,
            "goals_home": told[0] if told else None, "goals_away": told[1] if told else None}


def test_a_match_day_is_over_when_none_of_its_days_is_left_to_play() -> None:
    told = svc.over([_m(1), _m(2), _m(3, days=1), _m(4, days=2)])
    assert told is not None
    assert (told.number, len(told.played), told.moved, told.last_at) == (17, 4, 0, SATURDAY + timedelta(days=2))
    for left in ("scheduled", "live"):
        assert svc.over([_m(1), _m(2), _m(3), _m(4, days=2, group=left)]) is None, left
    assert svc.over([_m(1), _m(2), _m(3), _m(4, days=2, score=None)]) is None, "finished, and nobody has said how: the table would be wrong"


@pytest.mark.parametrize("other", [
    _m(4, days=30, group="scheduled"),        # put off to another month
    _m(4, days=0, group="postponed"),         # put off, and nobody knows until when
    _m(4, days=0, group="cancelled"),
])
def test_one_put_off_is_not_waited_for_and_is_counted(other: dict[str, Any]) -> None:
    told = svc.over([_m(1), _m(2), _m(3), other])
    assert told is not None and (len(told.played), told.moved) == (3, 1)


def test_one_brought_forward_counts_and_one_played_weeks_later_does_not_move_its_match_day() -> None:
    early = svc.over([_m(1, days=-20), _m(2), _m(3), _m(4)])
    assert early is not None and [r["id"] for r in early.played] == [1, 2, 3, 4] and early.moved == 0
    late = svc.over([_m(1), _m(2), _m(3), _m(4, days=25)])
    assert late is not None and late.last_at == SATURDAY and late.moved == 1


def test_no_number_too_few_or_most_of_it_not_played_is_no_match_day() -> None:
    cup = [{**_m(i), "round": "Quarter-finals"} for i in range(1, 5)]
    assert svc.over(cup) is None and svc.over([]) is None
    assert svc.over([_m(1), _m(2)]) is None
    assert svc.over([*(_m(i) for i in range(1, 6)), *(_m(i, group="postponed") for i in range(6, 11))]) is None, "half of it"


def test_the_last_one_over_is_told_while_the_next_is_being_played_and_for_a_month() -> None:
    rows = [*(_m(i, 16, days=-7) for i in range(1, 5)), *(_m(i, 17) for i in range(5, 9)), _m(9, 18, days=2), _m(10, 18, days=2),
            _m(11, 18, days=3, group="live"), _m(12, 18, days=3, group="scheduled")]
    told = svc.last_over(rows, at=AT)
    assert told is not None and told.number == 17
    assert svc.last_over(rows, at=SATURDAY + timedelta(days=30)) is not None
    assert svc.last_over(rows, at=SATURDAY + timedelta(days=31)) is None
    assert svc.last_over([], at=AT) is None


def test_the_one_that_comes_is_the_next_and_not_one_put_off() -> None:
    rows = [*(_m(i, 17) for i in range(1, 5)), _m(5, 12, days=4, group="scheduled"), _m(6, 18, days=6, group="scheduled"),
            _m(7, 18, days=7, group="scheduled"), _m(8, 19, days=13, group="scheduled")]
    told = svc.last_over(rows, at=AT)
    assert told is not None
    after = svc.coming(rows, told, at=AT)
    assert after is not None and (after.matchday, after.matches, after.first_at) == (18, 2, SATURDAY + timedelta(days=6))
    group = [*(_m(i, 20) for i in range(1, 5)), _m(5, 1, days=6, group="scheduled", stage="Quadrangular")]
    first = svc.coming(group, svc.last_over(group, at=AT), at=AT)  # type: ignore[arg-type]
    assert first is not None and (first.round, first.matchday) == ("Quadrangular - 1", 1), "another stage begins at one"
    assert svc.coming(group[:4], svc.last_over(group[:4], at=AT), at=AT) is None  # type: ignore[arg-type]


def _p(i: int, position: str, rating: float, *, minutes: int = 90, fixture: int = 1) -> dict[str, Any]:
    return {"player_id": i, "name": f"P{i}", "photo_url": None, "position": position, "rating": rating, "minutes": minutes, "goals": None,
            "assists": None, "fixture_id": fixture, "team_id": 1, "team_name": "Club", "provider_team_id": 9, "logo_url": None}


def _rated(*players: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(players, key=lambda r: -r["rating"])


def _squad(defenders: int, midfielders: int, forwards: int, *, forward: float = 7.0) -> list[dict[str, Any]]:
    return _rated(_p(1, "Goalkeeper", 7.5), _p(2, "G", 7.2), *(_p(10 + i, "Defender", 7.4 - i / 100) for i in range(defenders)),
                  *(_p(20 + i, "M", 7.6 - i / 100) for i in range(midfielders)), *(_p(30 + i, "Attacker", forward - i / 100) for i in range(forwards)))


def test_the_eleven_is_the_shape_that_adds_up_the_most() -> None:
    many = svc.best_eleven(_squad(6, 6, 4, forward=6.0), 1)
    assert many is not None and many.formation == "4-5-1", "midfielders better than the forwards: as many of them as a shape has"
    assert [p.player_id for p in many.players] == [1, 10, 11, 12, 13, 20, 21, 22, 23, 24, 30]
    front = svc.best_eleven(_squad(6, 6, 4, forward=9.0), 1)
    assert front is not None and front.formation == "3-4-3" and {p.position for p in front.players[-3:]} == {"Attacker"}
    assert all(len(e.players) == 11 for e in (many, front))


def test_nobody_enters_for_a_few_minutes_and_no_eleven_without_the_ratings() -> None:
    late = svc.best_eleven(_rated(*_squad(4, 4, 3), _p(99, "Attacker", 9.9, minutes=59)), 1)
    assert late is not None and 99 not in {p.player_id for p in late.players}
    assert svc.best_eleven(_squad(4, 4, 3), 2) is None, "half of its matches have none"
    assert svc.best_eleven([p for p in _squad(4, 4, 3) if p["position"] not in ("G", "Goalkeeper")], 1) is None
    assert svc.best_eleven(_squad(2, 4, 3), 1) is None and svc.best_eleven([], 1) is None
