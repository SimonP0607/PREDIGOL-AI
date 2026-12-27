"""El reto del día (UX-526), its rules: which clubs are told, what each miss opens, how a name is said, who comes first and the days in a row."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services.challenge_choice import (
    COLOMBIAN_LEAGUE,
    LEAGUES,
    WELL_KNOWN,
    fame,
    in_order,
)
from fbi.customer.challenge import Play, day_of, ends_at, streak
from fbi.statmath.player_path import (
    MAX_STOPS,
    TRIES,
    Stop,
    Streak,
    age_on,
    country_open,
    opens_at,
    path,
    same_name,
    spoken_name,
    stops_open,
)

DAY = date(2026, 12, 28)


def at(team: int, start: int | None, end: int | None, *, name: str | None = "", aside: bool = False, matches: int = 20) -> Streak:
    return Streak(team, f"Club {team}" if name == "" else name, aside, None if start is None else date(start, 7, 1),
                  None if end is None else date(end, 7, 1), matches)


def names(*streaks: Streak) -> list[tuple[str, int | None]]:
    return [(s.name, s.since) for s in path(streaks)]


def test_a_players_clubs_in_order_with_the_year_he_arrived() -> None:
    assert path([at(1, None, 2018), at(2, 2018, 2020), at(3, 2020, 2023), at(4, 2023, None)]) == (
        Stop(1, "Club 1", None), Stop(2, "Club 2", 2018), Stop(3, "Club 3", 2020), Stop(4, "Club 4", 2023))


def test_a_club_he_came_back_to_is_told_again_and_one_that_goes_on_only_once() -> None:
    assert names(at(1, 2016, 2018), at(2, 2018, 2019), at(1, 2019, 2021), at(3, 2021, None)) == [
        ("Club 1", 2016), ("Club 2", 2018), ("Club 1", 2019), ("Club 3", 2021)]
    assert names(at(1, 2015, 2016), at(1, 2016, 2018), at(2, 2018, 2019), at(3, 2019, 2021), at(4, 2021, None))[0] == ("Club 1", 2015)
    assert len(path([at(1, 2015, 2016), at(1, 2016, 2018), at(2, 2018, 2019), at(3, 2019, 2021), at(4, 2021, None)])) == 4


def test_a_national_side_a_reserve_side_and_a_hop_are_not_told() -> None:
    hop = Streak(9, "Paso", False, date(2020, 7, 1), date(2020, 8, 15), 0)
    played = Streak(9, "Paso", False, date(2020, 7, 1), date(2020, 8, 15), 3)
    rest = (at(3, 2021, 2023), at(4, 2023, None))
    told = names(at(8, 2014, 2016, aside=True), at(1, 2016, 2018), at(2, 2018, 2020), hop, *rest)
    assert told == [("Club 1", 2016), ("Club 2", 2018), ("Club 3", 2021), ("Club 4", 2023)]
    assert ("Paso", 2020) in names(at(1, 2016, 2018), at(2, 2018, 2020), played, *rest), "a club he played for is told, however short"


@pytest.mark.parametrize("streaks", [
    (),
    (at(1, 2016, 2018), at(2, 2018, 2020), at(3, 2020, 2021), at(4, 2021, 2023)),  # nobody knows where he is today
    (at(1, 2016, 2018), at(2, 2018, 2020), at(3, 2020, 2021), at(4, 2021, None, aside=True)),  # today at a reserve side
    (at(1, 2016, 2018), at(2, 2018, 2020), at(3, 2020, None)),  # too short: a miss would open nothing
    (at(1, 2016, 2018), at(2, 2018, 2020), at(1, 2020, 2021), at(2, 2021, None)),  # two clubs only
    (at(1, 2016, 2018), at(2, 2018, 2020, name=None), at(3, 2020, 2021), at(4, 2021, None)),  # a club without a name
    tuple(at(n, 2000 + n, 2001 + n if n < MAX_STOPS + 1 else None) for n in range(1, MAX_STOPS + 2)),  # too long to read
])
def test_a_story_that_is_not_one_for_the_game(streaks: tuple[Streak, ...]) -> None:
    assert path(streaks) == ()


@pytest.mark.parametrize("stops", range(4, MAX_STOPS + 1))
def test_every_miss_opens_something_and_the_last_one_his_club_today(stops: int) -> None:
    open_now = [stops_open(stops, m) for m in range(TRIES)]
    assert open_now[0] == 1 and open_now[1] == 1 and country_open(1) and not country_open(0), "the first miss opens the country"
    assert 1 < open_now[2] < open_now[3] == stops - 1 < open_now[4] == stops
    assert open_now[2] - 1 >= open_now[3] - open_now[2], "the larger half first"
    assert [opens_at(i, stops) for i in range(stops)] == sorted(opens_at(i, stops) for i in range(stops))
    assert opens_at(0, stops) == 0 and opens_at(stops - 1, stops) == 4


def test_his_age_on_the_day() -> None:
    assert age_on(date(1997, 1, 13), DAY) == 29 and age_on(date(1997, 12, 28), DAY) == 29 and age_on(date(1997, 12, 29), DAY) == 28


@pytest.mark.parametrize(("name", "first", "said"), [
    ("L. Díaz", "Luis Fernando", "Luis Díaz"), ("E. Martínez", "Damián Emiliano", "Emiliano Martínez"),
    ("Á. Di María", "Ángel Fabián", "Ángel Di María"), ("H. Son", "Heung-Min", "Heung-Min Son"), ("Vinícius Júnior", "Vinícius José", "Vinícius Júnior"),
    ("J. Rodríguez", None, "J. Rodríguez"), ("J. Rodríguez", "Marco", "J. Rodríguez"), ("K. Doe", "K.", "K. Doe"), ("Neymar", "Neymar", "Neymar"),
])
def test_a_name_as_it_is_said(name: str, first: str | None, said: str) -> None:
    assert spoken_name(name, first) == said


def test_the_same_name_is_the_same_whatever_its_accents() -> None:
    assert same_name("Luis Díaz", "luis diaz") and same_name("Heung-Min Son", "Heung Min Son")
    assert not same_name("Luis Díaz", "Luis Diez") and not same_name("", "") and not same_name("-", "-")


def man(n: int, **more: Any) -> dict[str, Any]:
    return {"id": n, "nationality": "Spain", "league": 140, "matches": 0, "stages": 0, "caps": 0, **more}


def test_the_leagues_are_the_first_group_of_the_picks_and_colombias() -> None:
    assert COLOMBIAN_LEAGUE in LEAGUES and {39, 140, 78, 61, 94, 135} <= set(LEAGUES)


def test_the_well_known_come_first_and_one_day_in_three_is_colombias() -> None:
    assert fame(man(1, stages=2)) > fame(man(2, caps=15, matches=30)) > fame(man(3, matches=100)) > fame(man(4))
    assert fame(man(1, matches=5000)) == fame(man(1, matches=200)), "a veteran of a small club is not a star"
    world = [man(n, caps=n) for n in range(1, WELL_KNOWN + 51)]
    ours = [man(1000 + n, nationality="Colombia") for n in range(5)] + [man(2000, league=COLOMBIAN_LEAGUE)]
    days = [DAY + timedelta(days=n) for n in range(3)]
    first = {day: in_order([*world, *ours], day) for day in days}
    assert sum(first[day][0]["id"] >= 1000 for day in days) == 1
    for day in days:
        order = [r["id"] for r in first[day]]
        assert sorted(order) == sorted(r["id"] for r in (*world, *ours)), "nobody is lost"
        known = [i for i in order if i < 1000]
        assert set(known[:WELL_KNOWN]) == set(range(51, WELL_KNOWN + 51)), "the least known only when nobody else can be"
    assert first[days[0]] != first[days[1]] and in_order([*ours, *world], days[0]) == first[days[0]], "the day decides, not the order they come in"


def test_the_day_is_colombias() -> None:
    assert day_of(datetime(2026, 12, 28, 4, 59, tzinfo=UTC)) == date(2026, 12, 27)
    assert day_of(datetime(2026, 12, 28, 5, 0, tzinfo=UTC)) == DAY
    assert ends_at(DAY) == datetime(2026, 12, 29, 5, 0, tzinfo=UTC)


def test_the_days_in_a_row() -> None:
    def ago(*days: int) -> list[date]:
        return [DAY - timedelta(days=d) for d in days]

    assert streak([], DAY) == 0 and streak(ago(0), DAY) == 1 and streak(ago(0, 1, 2, 4), DAY) == 3
    assert streak(ago(1, 2), DAY) == 2, "today's is still to play"
    assert streak(ago(2, 3), DAY) == 0


def test_a_solved_game_has_one_miss_less_than_tries() -> None:
    assert Play((5, 6, 7), True, True).misses == 2 and Play((5, 6), False, False).misses == 2 and Play().misses == 0
