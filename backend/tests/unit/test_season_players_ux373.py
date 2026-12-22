"""UX-373 (lámina J01): the table of a season's players and the best rated of a round, without a database: which season its sheets tell, how
a man's sheets and the season's count make one player, what the filters keep, how a column orders - a figure not measured last, a short
sample after the rest in a share or a mean -, the figures of a row and the places."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.contracts.common import TeamRef
from fbi.api.problem import ApiError
from fbi.api.services import player_highlights as ph
from fbi.api.services import season_players as sp
from fbi.knowledge.season_leaders import Tally

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)
NOTHING = sp.Sum(0.0, 0, 0)


def player(pid: int, *, minutes: int = 900, matches: int = 10, team: int = 1, position: Any = "Attacker", nationality: str | None = "Colombia",
           on_target: tuple[int, int] = (0, 0), **sums: sp.Sum) -> sp.SeasonPlayer:
    given = dict.fromkeys((*(m for m, _ in sp.COUNTS), sp.RATING), NOTHING) | sums
    return sp.SeasonPlayer(id=pid, name=f"J{pid:02d}", photo_url=None, position=position, nationality=nationality,
                           team=TeamRef(id=team, name=f"Club {team}", provider_team_id=900 + team), matches=matches, minutes=minutes,
                           sums=given, on_target=on_target)


def ids(players: list[sp.SeasonPlayer]) -> list[int | None]:
    return [p.id for p in players]


@pytest.mark.parametrize(("raw", "expected"), [("F", "Attacker"), ("Attacker", "Attacker"), ("forward", "Attacker"), ("G", "Goalkeeper"),
                                               (" d ", "Defender"), ("Midfielder", "Midfielder"), (None, None), ("", None), ("Coach", None)])
def test_the_position_as_a_letter_or_a_word(raw: str | None, expected: str | None) -> None:
    assert sp.position_of(raw) == expected


def test_the_filters_keep_a_team_a_position_and_a_nationality() -> None:
    found = [player(1), player(2, team=2), player(3, position="Goalkeeper"), player(4, nationality="Norway"), player(5, position=None, nationality=None)]
    assert ids(sp.kept(found)) == [1, 2, 3, 4, 5]
    assert ids(sp.kept(found, team_id=2)) == [2]
    assert ids(sp.kept(found, position="Goalkeeper")) == [3]
    assert ids(sp.kept(found, nationality="Norway", team_id=1)) == [4]


def test_a_column_puts_the_highest_first_and_not_measured_last() -> None:
    goals = {1: sp.Sum(3, 10, 900), 2: sp.Sum(7, 10, 900), 3: NOTHING, 4: sp.Sum(0, 10, 900), 5: sp.Sum(3, 8, 700)}
    found = [player(i, minutes=s.minutes or 500, goals=s) for i, s in goals.items()]
    assert ids(sp.ordered(found, "goals")) == [2, 5, 1, 4, 3], "at 3 goals fewer minutes first; a 0 before what nobody measured"
    assert ids(sp.ordered([player(1, minutes=300), player(2, minutes=900), player(3, minutes=900)], "minutes")) == [2, 3, 1]


def test_a_short_sample_goes_after_the_rest_in_a_share_and_in_a_mean() -> None:
    found = [player(1, minutes=30, on_target=(1, 1), rating=sp.Sum(9.4, 1, 30)), player(2, on_target=(4, 10), rating=sp.Sum(71.0, 10, 900)),
             player(3, on_target=(6, 10), rating=sp.Sum(68.0, 10, 900)), player(4, minutes=900)]
    assert ids(sp.ordered(found, "shots_on_target_pct")) == [3, 2, 1, 4], "one shot on target is 100 %, and does not top the table"
    assert ids(sp.ordered(found, "rating")) == [2, 3, 1, 4]


def test_a_row_says_a_zero_where_it_is_measured_and_nothing_where_it_is_not() -> None:
    p = player(1, minutes=449, on_target=(5, 12), goals=sp.Sum(0, 9, 810), shots_total=sp.Sum(12, 9, 810), rating=sp.Sum(64.35, 9, 810))
    row = sp.row_of(p)
    assert (row.goals, row.assists, row.shots_total, row.shots_on_target_pct, row.rating) == (0, None, 12, 41.7, 7.15)
    assert row.short_sample is True and sp.row_of(player(2, minutes=450)).short_sample is False
    assert sp.on_target_pct(player(3, on_target=(3, 2))) == 100.0, "the provider writes more on target than shots now and then"


def match(n: int, *, told: bool = True, finished: bool = True, round_: str = "Regular Season - 1", at: datetime | None = None) -> sp.Match:
    return sp.Match(n, round_, at or T0 + timedelta(days=n), (1, 2), finished, told)


def test_a_season_is_told_by_the_share_of_its_finished_matches_with_player_statistics() -> None:
    now = T0 + timedelta(days=60)
    assert sp.told_share([], cup=False, now=now) == 0.0
    assert sp.told_share([match(n, told=n <= 3) for n in range(1, 11)], cup=False, now=now) == 0.3, "three matches in ten are no season"
    assert sp.told_share([match(1), match(2), match(3, finished=False, told=False)], cup=False, now=now) == 1.0
    late = [match(1), match(2, told=False, at=now - timedelta(hours=5))]
    assert sp.told_share(late, cup=False, now=now) == 1.0, "a sheet still on its way says nothing"
    assert sp.told_share(late, cup=False, now=now + timedelta(days=1)) == 0.5


def test_the_qualifying_rounds_of_a_cup_do_not_count_against_it() -> None:
    """The Europa League of 2026: 7 matches of its 80 qualifying ones have player statistics, and all of the ones after."""
    now = T0 + timedelta(days=90)
    season = [match(n, told=n == 1, round_="1st Qualifying Round") for n in range(1, 9)] + [match(n, round_="League Stage - 1") for n in range(20, 30)]
    assert sp.told_share(season, cup=True, now=now) == 1.0
    assert sp.told_share(season, cup=False, now=now) == 11 / 18
    assert sp.told_share(season[:8], cup=True, now=now) == 1 / 8, "a cup that has only played those is measured by them"


def sheets(player_id: int, provider_id: int, *, name: str = "R. Szendrei", matches: int = 10, minutes: int = 900, goals: int | None = None,
           shots: int = 0, team: int = 1, teams: list[int] | None = None, last: int = 10) -> dict[str, Any]:
    """A row of ``SUMS_SQL``: the goals and the shots measured in every match, the rest in none."""
    row: dict[str, Any] = {"player_id": player_id, "provider_id": provider_id, "name": name, "photo_url": f"https://media.example/{provider_id}.png",
                           "position": "M", "nationality": "Hungary", "team_id": team, "team_name": f"Club {team}", "team_provider_id": 900 + team,
                           "team_logo": None, "teams": teams or [team], "last_at": T0 + timedelta(days=last), "matches": matches, "minutes": minutes,
                           "both_on": 0, "both_shots": shots}
    for m in (*(m for m, _ in sp.COUNTS), sp.RATING):
        row |= {m: None, f"{m}_matches": 0, f"{m}_minutes": 0}
    return row | {"goals": goals, "goals_matches": matches, "goals_minutes": minutes, "shots_total": shots, "shots_total_matches": matches,
                  "shots_total_minutes": minutes}


def test_the_goals_are_the_seasons_count_and_the_rest_is_the_sheets() -> None:
    row, tally = sheets(1, 70, goals=9, shots=30), Tally(70, {70}, goals=10, yellows=2)
    got = sp.from_sheets([row], tally, {"goals", "yellow_cards"}, whole={1})
    assert dict(got.counted) == {"goals": 10, "yellow_cards": 2} and sp.total_of(got, "goals") == 10 and sp.total_of(got, "shots_total") == 30
    assert got.sums["goals"] == sp.Sum(10, 10, 900), "every match of his team has its sheet: the rate is the count's"
    assert sp.total_of(got, "assists") is None, "the season records none"
    partly = sp.from_sheets([row], tally, {"goals"}, whole=set())
    assert sp.total_of(partly, "goals") == 10 and partly.sums["goals"] == sp.Sum(9, 10, 900), "ten goals, and nine in the minutes there are"
    nobody = sp.from_sheets([sheets(2, 71, goals=None)], None, {"goals"}, whole={1})
    assert sp.total_of(nobody, "goals") == 0 and nobody.counted == {"goals": 0}, "none of the count's goals is his"
    unknown = sp.from_sheets([row], None, set(), whole={1})
    assert sp.total_of(unknown, "goals") == 9 and unknown.counted == {}, "a season without its scorers whole: the sheets'"


def test_a_man_the_provider_gives_two_numbers_is_one_player() -> None:
    first = sheets(1, 70, goals=8, shots=20, matches=9, minutes=800, last=8)
    second = sheets(2, 71, goals=4, shots=11, matches=5, minutes=430, last=12, team=3, teams=[1, 3])
    got = sp.from_sheets([second, first], Tally(70, {70, 71}, goals=12), {"goals"}, whole={1, 3})
    assert (got.id, got.matches, got.minutes, got.on_target) == (1, 14, 1230, (0, 31)), "his page is the one of the count's number"
    assert got.team is not None and got.team.id == 3 and got.sums["shots_total"] == sp.Sum(31, 14, 1230)
    assert got.sums["goals"] == sp.Sum(12, 14, 1230) and sp.total_of(got, "goals") == 12
    assert sp.from_sheets([second, first], Tally(99, {70, 71, 99}, goals=12), {"goals"}, whole={1}).id == 1, "without a sheet of that number, the one with most minutes"


def rated(pid: int, rating: float, *, side: str = "home", position: str | None = "Attacker", minutes: int = 90, score: tuple[int | None, int | None] = (2, 0),
          **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(("goals", "assists", "shots_total", "shots_on", "passes_key", "saves", "photo_url", "home_logo", "away_logo"))
    out.update(player_id=pid, name=f"J{pid:02d}", position=position, team_side=side, minutes=minutes, rating=rating, fixture_id=70, kickoff_at=T0,
               goals_home=score[0], goals_away=score[1], home_id=1, home_name="Local", home_provider_id=901, away_id=2, away_name="Visitante",
               away_provider_id=902)
    out.update(given)
    return out


def test_the_best_rated_share_a_place_and_name_their_match() -> None:
    got = ph.entries_of([rated(1, 9.1, goals=2), rated(2, 8.4, side="away"), rated(3, 8.4), rated(4, 8.0)])
    assert [(e.rank, e.player_id, e.team.name) for e in got] == [(1, 1, "Local"), (2, 2, "Visitante"), (2, 3, "Local"), (4, 4, "Local")]
    assert (got[0].home.name, got[0].goals_home, got[0].goals_away, got[0].away.name) == ("Local", 2, 0, "Visitante")
    assert got[0].goals == 2 and got[0].assists is None, "what the provider did not write is not a 0"


def test_a_clean_sheet_is_a_goalkeepers_whose_rival_did_not_score() -> None:
    def clean(**given: Any) -> bool:
        return ph.entries_of([rated(1, 7.0, **{"position": "Goalkeeper", **given})])[0].clean_sheet

    assert clean() and clean(position="G", minutes=60)
    assert not clean(side="away"), "his side let two in"
    assert not clean(position="Defender") and not clean(minutes=59) and not clean(score=(None, None))


@pytest.mark.parametrize("service", [sp, ph])
def test_the_routes_are_closed_while_profiles_is_off(service: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_PROFILES", "0")
    with pytest.raises(ApiError) as e:
        service.public(None, 1)
    assert e.value.status == 404
