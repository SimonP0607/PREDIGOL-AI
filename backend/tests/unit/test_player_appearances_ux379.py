"""UX-379: who played in a match without the provider's sheet of players, how long, and what each match tells of a man - without a
database."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services import player_appearances as pa
from fbi.knowledge import events as ev
from fbi.knowledge import season_leaders as sl

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)
HOME, AWAY, BENCH = 10, 20, 30


def line(kind: str, minute: int, player: int | None = None, other: int | None = None, side: str = "home", name: str | None = "x",
         detail: str | None = None) -> ev.RawEvent:
    what = {"sub": ("subst", "Substitution 1"), "goal": ("Goal", "Normal Goal"), "own": ("Goal", "Own Goal"), "pen": ("Goal", "Penalty"),
            "yellow": ("Card", "Yellow Card"), "red": ("Card", "Red Card")}[kind]
    return ev.RawEvent(seq=0, minute=minute, extra_minute=None, side=side, event_type=what[0], detail=detail or what[1],
                       player_id=player, player_name=name if player else None, assist_id=other, assist_name="y" if other else None)


def in_order(events: Iterable[ev.RawEvent]) -> list[ev.RawEvent]:
    return [replace(e, seq=i) for i, e in enumerate(events)]


def minutes(player: int, started: bool, *events: ev.RawEvent, length: int = 90) -> int | None:
    return pa.minutes_of(player, started, ev.normalize(in_order(events), extra_time=length == 120), length)


@pytest.mark.parametrize(("player", "started", "expected"), [
    (HOME, True, 63), (BENCH, False, 27), (AWAY, True, 90), (99, False, None)])
def test_the_minutes_are_the_clocks(player: int, started: bool, expected: int | None) -> None:
    """Off at 63, on at 63, the whole match, and the bench until the end."""
    assert minutes(player, started, line("sub", 63, HOME, BENCH)) == expected


def test_the_minutes_of_a_red_card_of_extra_time_and_of_who_comes_on_and_goes_off() -> None:
    sub = line("sub", 60, HOME, BENCH)
    assert minutes(AWAY, True, sub, line("red", 71, AWAY)) == 71
    assert minutes(BENCH, False, sub, line("red", 71, BENCH)) == 11
    assert minutes(BENCH, False, sub, line("sub", 80, BENCH, 31)) == 20
    assert minutes(BENCH, False, sub, length=120) == 60 and minutes(AWAY, True, sub, length=120) == 120
    assert minutes(BENCH, False, line("sub", 90, HOME, BENCH)) == 1, "he came on: he played"
    assert minutes(99, False, sub, line("red", 71, 99)) is None, "sent off from the bench"


def test_a_substitution_written_the_other_way_round_brings_on_the_man_of_the_bench() -> None:
    swapped = line("sub", 63, BENCH, HOME)
    assert (minutes(BENCH, False, swapped), minutes(HOME, True, swapped)) == (27, 63)


def test_without_a_substitution_nobody_knows_who_came_on_nor_who_stayed() -> None:
    assert minutes(HOME, True, line("goal", 10, HOME)) is None and minutes(BENCH, False) is None


def row(fixture: int = 1, *, side: str = "home", score: tuple[int | None, int | None] = (2, 1), player: int = HOME, sheet: bool = False,
        started: bool = True, minutes: int | None = None, day: int = 0, **given: Any) -> dict[str, Any]:
    return {"fixture_id": fixture, "team_side": side, "provider_player_id": player, "started": started, "minutes": minutes, "rating": None,
            "sheet": sheet, "detail": sheet, "kickoff_at": T0 + timedelta(days=day), "status_short": "FT", "home_team_id": 1, "away_team_id": 2,
            "goals_home": score[0], "goals_away": score[1], "cs_id": 5, **dict.fromkeys(pa.FIGURES), **given}


def told(*events: ev.RawEvent, sheets: tuple[sl.SheetLine, ...] = (), fixture: int = 1) -> pa.Sources:
    return pa.Sources({fixture: in_order(events)}, {fixture: list(sheets)})


def figures(r: dict[str, Any], sources: pa.Sources, given: tuple[str, ...] = pa.FIGURES) -> dict[str, int | None]:
    a = pa.Appearance(fixture_id=1, player=int(r["provider_player_id"]), side=str(r["team_side"]), kickoff_at=T0, started=True, minutes=90,
                      sheet=bool(r["sheet"]), rating=None, figures={f: r[f] for f in pa.FIGURES}, cs_id=5, row=r)
    return dict(pa._told(a, sources, given).figures)


def test_the_match_tells_his_goals_whatever_his_sheet_says() -> None:
    match = told(line("goal", 9, HOME, 11), line("pen", 50, HOME), line("goal", 70, AWAY, side="away"), line("yellow", 80, HOME))
    want = {"goals": 2, "penalties_scored": 1, "assists": 0, "yellow_cards": 1, "red_cards": 0}
    assert figures(row(), match) == want
    assert figures(row(sheet=True, minutes=90, goals=1, assists=None, yellow_cards=0), match) == want, "nine goals on the sheets and ten in the list"
    assert figures(row(player=11), match) == {**want, "goals": 0, "penalties_scored": 0, "assists": 1, "yellow_cards": 0}
    assert figures(row(player=AWAY, side="away"), match)["goals"] == 1


def test_a_figure_nobody_records_is_not_a_zero() -> None:
    match = told(line("goal", 9, HOME), line("goal", 50, None))
    assert figures(row(), match)["goals"] == 1, "the goal he is named for is his"
    assert figures(row(player=11), match)["goals"] is None, "one of the goals of his side has no scorer"
    assert figures(row(player=11), told(line("goal", 9, HOME), line("goal", 50, HOME)), given=("goals",)) == {
        "goals": 0, "penalties_scored": None, "assists": None, "yellow_cards": None, "red_cards": None}
    thin = row(sheet=True, minutes=90, player=11, detail=False)
    assert figures(thin, told(line("goal", 9, HOME), line("goal", 50, HOME)))["assists"] is None, "a sheet of minutes only"
    assert figures(row(score=(None, None)), match) == dict.fromkeys(pa.FIGURES), "before the result is stored"


def test_what_the_match_does_not_settle_stays_as_his_sheet_has_it() -> None:
    nobody = told(line("goal", 9, None), line("goal", 50, None))
    mine = row(sheet=True, minutes=90, goals=1, yellow_cards=1, red_cards=0)
    assert figures(mine, nobody) == {"goals": 1, "penalties_scored": None, "assists": 0, "yellow_cards": 1, "red_cards": 0}
    others = told(line("goal", 9, 11), line("goal", 50, 11), line("yellow", 60, 12))
    assert (figures(mine, others)["goals"], figures(mine, others)["yellow_cards"]) == (0, 0), "both goals have their scorer, and the cards their man"


def test_the_count_of_a_club_is_not_its_rivals() -> None:
    """He scored for the rival before he signed: those goals are not the club's."""
    rows = [row(1, side="home", score=(1, 2)), row(1, side="home", score=(1, 2), player=12)]
    match = told(line("goal", 9, HOME), line("goal", 20, 77, side="away"), line("own", 30, HOME, side="away"))
    season = pa.count_side(rows, match)
    assert (season.matches, season.goals, season.unnamed) == (1, 1, 0) and pa.of_man(season, HOME)["goals"] == 1
    assert pa.of_man(season, 77) == dict.fromkeys(pa.FIGURES, 0)


def test_the_sum_of_some_appearances() -> None:
    def one(day: int, minutes: int, started: bool, rating: float | None, **given: int | None) -> pa.Appearance:
        return pa.Appearance(fixture_id=day, player=HOME, side="home", kickoff_at=T0 + timedelta(days=day), started=started, minutes=minutes,
                             sheet=False, rating=rating, figures={**dict.fromkeys(pa.FIGURES), **given}, cs_id=5, row={})

    s = pa.summed([one(3, 90, True, None, goals=2), one(2, 20, False, 7.0, goals=0), one(1, 70, True, 8.0)])
    assert (s.apps, s.starts, s.minutes, s.rating, s.last_played) == (3, 2, 180, 7.5, T0 + timedelta(days=3))
    assert s.figures["goals"] == 2 and s.figures["assists"] is None
