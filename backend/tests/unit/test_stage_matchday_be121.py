"""PM-05-08 (BE-121): «Jornada X de Y» of a league stage, said only with the stage's whole calendar (``fbi.ai.context.whole_calendar``,
IA-347), and the field of the competition page that carries it. Pure: no database (the page's wiring is in
``tests/integration/test_stage_matchday_be121.py``)."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from fbi.ai import context as ctx
from fbi.api.contracts.center import StageMatchday, StandingsTable
from fbi.api.services import stage_matchday as md
from fbi.api.services.stage_matchday import Matchday, stage_matchdays, stage_size


def round_robin(sides: int) -> list[list[tuple[int, int]]]:
    """One cycle of a round-robin (the circle method): ``sides - 1`` match days for an even number of sides, ``sides`` for an odd one
    (each side rests once)."""
    t: list[int] = list(range(1, sides + 1)) + ([0] if sides % 2 else [])
    days = []
    for _ in range(len(t) - 1):
        days.append([(t[i], t[-1 - i]) for i in range(len(t) // 2) if t[i] and t[-1 - i]])
        t = [t[0], t[-1], *t[1:-1]]
    return days


def calendar(stage: str, sides: int, rounds: int, *, now: bool, played: int, first_side: int = 0) -> list[dict[str, Any]]:
    """``rounds`` match days of a stage of ``sides`` sides (its round-robin repeated as needed); the first ``played`` days finished."""
    days = [d for _ in range(6) for d in round_robin(sides)][:rounds]
    return [{"now": now, "round": f"{stage} - {n}", "home_team_id": first_side + h, "away_team_id": first_side + a,
             "status_group": "finished" if n <= played else "scheduled"}
            for n, pairs in enumerate(days, 1) for h, a in pairs]


def test_a_whole_calendar_says_the_current_round_of_its_stage() -> None:
    cal = calendar("Regular Season", 20, 38, now=True, played=16) + calendar("Regular Season", 20, 38, now=False, played=38)
    assert stage_matchdays(cal, ["Regular Season - 17"]) == {"Regular Season": Matchday(17, 38, "current_round")}


def test_a_calendar_published_in_parts_says_nothing() -> None:
    """The UAE's Division 1 on 11-dic-2026: 16 of the 30 rounds of 16 sides on the provider's calendar."""
    cal = calendar("Regular Season", 16, 16, now=True, played=12) + calendar("Regular Season", 16, 30, now=False, played=30)
    assert stage_matchdays(cal, ["Regular Season - 13"]) == {}


def test_a_stage_the_season_before_did_not_have_is_not_known_to_be_whole() -> None:
    cal = calendar("League Stage", 36, 8, now=True, played=6)
    assert stage_matchdays(cal, ["League Stage - 7"]) == {}


def test_a_finished_stage_says_its_last_match_day_while_another_stage_is_played() -> None:
    cal = calendar("Apertura", 6, 5, now=True, played=5) + calendar("Apertura", 6, 5, now=False, played=5)
    assert stage_matchdays(cal, ["Apertura - Final"]) == {"Apertura": Matchday(5, 5, "stage_finished")}


def test_an_unfinished_stage_whose_current_round_is_elsewhere_says_nothing() -> None:
    """X is never guessed from the results: the provider's current round is of another stage and a match of this one is still to play."""
    cal = calendar("Clausura", 6, 5, now=True, played=3) + calendar("Clausura", 6, 5, now=False, played=5)
    assert stage_matchdays(cal, ["Copa - 1"]) == {}
    assert stage_matchdays(cal, []) == {}


def test_the_groups_of_one_stage_share_its_match_day() -> None:
    cal = (calendar("Group Stage", 4, 3, now=True, played=2) + calendar("Group Stage", 4, 3, now=True, played=2, first_side=10)
           + calendar("Group Stage", 4, 3, now=False, played=3) + calendar("Group Stage", 4, 3, now=False, played=3, first_side=10))
    assert stage_matchdays(cal, ["Group Stage - 3"]) == {"Group Stage": Matchday(3, 3, "current_round")}


def test_an_odd_number_of_sides_counts_its_rest_days() -> None:
    cal = calendar("Regular Season", 5, 10, now=True, played=1) + calendar("Regular Season", 5, 10, now=False, played=10)
    assert stage_matchdays(cal, ["Regular Season - 2"]) == {"Regular Season": Matchday(2, 10, "current_round")}


def test_a_current_round_beyond_the_calendar_is_not_said() -> None:
    cal = calendar("Apertura", 6, 5, now=True, played=5) + calendar("Apertura", 6, 5, now=False, played=5)
    assert stage_matchdays(cal, ["Apertura - 7"]) == {}


def test_a_match_without_a_round_label_belongs_to_no_stage() -> None:
    cal = calendar("Apertura", 6, 5, now=True, played=2) + calendar("Apertura", 6, 5, now=False, played=5)
    cal.append({"now": True, "round": None, "home_team_id": 1, "away_team_id": 2, "status_group": "scheduled"})
    assert stage_matchdays(cal, ["Apertura - 3"]) == {"Apertura": Matchday(3, 5, "current_round")}


def test_the_stage_size_is_its_highest_match_day_and_its_sides() -> None:
    assert stage_size(calendar("Apertura", 6, 5, now=True, played=0)) == (5, 6)
    assert stage_size([]) == (None, 0)
    assert stage_size([{"round": "Final", "home_team_id": 1, "away_team_id": 2}]) == (None, 2)


def test_the_whole_calendar_rule_is_the_chronicle_s_not_a_copy() -> None:
    assert vars(md)["whole_calendar"] is ctx.whole_calendar


def test_the_table_field_is_optional_and_null_unless_given() -> None:
    base: dict[str, Any] = {"key": "Apertura", "label": "Apertura", "stage": "Apertura", "stages": ["Apertura"], "phase": "Apertura",
                            "kind": "full", "method": "label", "agreement": "6/6", "is_current": True, "rows": []}
    assert StandingsTable(**base).matchday is None
    given = StandingsTable(**base, matchday=StageMatchday(current=4, total=5, basis="current_round"))
    assert given.matchday is not None and (given.matchday.current, given.matchday.total) == (4, 5)
    with pytest.raises(ValidationError):
        StageMatchday(current=0, total=5, basis="current_round")
