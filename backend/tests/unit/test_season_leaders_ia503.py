"""IA-503: the scorers, assists and cards of a season counted from its matches (``fbi.knowledge.season_leaders``)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest

from fbi.knowledge import season_leaders as sl
from fbi.knowledge.events import RawEvent
from fbi.people.identity.names import names_agree

T0 = datetime(2026, 8, 1, 15, 0, tzinfo=UTC)
HOME, AWAY = 10, 20


def match(n: int, gh: int, ga: int, *, home: int = HOME, away: int = AWAY, extra_time: bool = False) -> sl.Match:
    return sl.Match(n, home, away, gh, ga, extra_time, T0 + timedelta(days=7 * n))


def goal(player: int | None, name: str | None, side: str = "home", detail: str = "Normal Goal", assist: tuple[int, str] | None = None,
         comments: str | None = None, minute: int = 20) -> tuple[str, str, int | None, str | None, str | None, tuple[int, str] | None, int]:
    return side, detail, player, name, comments, assist, minute


def listed(*goals: tuple[str, str, int | None, str | None, str | None, tuple[int, str] | None, int]) -> list[RawEvent]:
    return [RawEvent(seq=i, minute=m, extra_minute=None, side=side, event_type="Card" if "Card" in detail else "Goal", detail=detail,
                     comments=comments, player_id=pid, player_name=name, assist_id=assist[0] if assist else None,
                     assist_name=assist[1] if assist else None)
            for i, (side, detail, pid, name, comments, assist, m) in enumerate(goals)]


def places(season: sl.Season, kind: sl.Kind) -> list[tuple[int, object, int]]:
    return [(r.rank, r.tally.key, r.tally.value(kind)) for r in sl.rows(season, kind)]


def test_the_goals_come_from_the_events_when_they_give_the_score() -> None:
    """The sheet of the provider's list does not count: a goal more or less in it changes nothing."""
    season = sl.count(
        [match(1, 3, 0), match(2, 1, 1)],
        {1: listed(goal(7, "L. Messi", assist=(9, "L. Suarez")), goal(7, "L. Messi", detail="Penalty"), goal(None, "R. Celentano", detail="Own Goal")),
         2: listed(goal(9, "L. Suarez"), goal(30, "X", side="away"), goal(7, "L. Messi", detail="Missed Penalty", comments="Penalty Shootout"))},
        {1: [sl.SheetLine("home", 7, "Lionel Messi", 3)]})
    assert (season.matches, season.goals, season.unnamed, season.open_goals, season.assists) == (2, 5, 0, 3, 1)
    assert places(season, "topscorers") == [(1, 7, 2), (2, 9, 1), (2, 30, 1)], "an own goal and a kick of a shoot-out are nobody's goals"
    assert season.players[7].penalties == 1


def test_the_sheet_gives_the_goals_the_events_do_not_name() -> None:
    season = sl.count([match(1, 2, 0)], {1: listed(goal(None, None), goal(5, "J. Asprilla"))},
                      {1: [sl.SheetLine("home", 5, "J. Asprilla", 1), sl.SheetLine("home", 6, "V. Asseyi", 1, assists=1)]})
    assert season.unnamed == 0 and places(season, "topscorers") == [(1, 5, 1), (1, 6, 1)]
    assert season.players[6].assists == 1


@pytest.mark.parametrize(("events", "unnamed", "named"), [
    ([goal(5, "A"), goal(None, None)], 1, {5: 1}),  # a goal of nobody
    ([goal(5, "A")], 1, {5: 1}),  # a goal the list does not have
    ([goal(5, "A"), goal(6, "B"), goal(5, "A")], 2, {}),  # more goals than the score: which one is not a goal is not known
    ([], 2, {}),
])
def test_what_no_source_gives_whole_is_said(events: Sequence[object], unnamed: int, named: dict[int, int]) -> None:
    season = sl.count([match(1, 2, 0)], {1: listed(*events)}, {})  # type: ignore[arg-type]
    assert season.unnamed == unnamed and {k: t.goals for k, t in season.players.items() if t.goals} == named


def test_a_second_yellow_is_the_dismissal_and_no_yellow_more() -> None:
    season = sl.count([match(1, 0, 0)], {1: listed(
        goal(5, "A", detail="Yellow Card", minute=20), goal(5, "A", detail="Yellow Card", minute=70), goal(5, "A", detail="Red Card", minute=70),
        goal(6, "B", detail="Red Card", minute=80), goal(None, None, detail="Yellow Card", minute=85))}, {})
    a, b = season.players[5], season.players[6]
    assert (a.yellows, a.reds, a.second_yellows) == (1, 1, 1) and (b.yellows, b.reds, b.second_yellows) == (0, 1, 0)
    assert season.carded == 1 and len(season.players) == 2, "a coach is not a player"


def season_of(*, goals: int, unnamed: int = 0, open_goals: int = 0, assists: int = 0, matches: int = 100, carded: int = 0) -> sl.Season:
    return sl.Season(matches=matches, seen=matches, goals=goals, unnamed=unnamed, open_goals=open_goals, assists=assists, carded=carded)


@pytest.mark.parametrize(("season", "given"), [
    (season_of(goals=643, unnamed=1, open_goals=560, carded=98), {"topscorers", "topyellowcards", "topredcards"}),  # Primera B: no assists
    (season_of(goals=282, unnamed=12, open_goals=256, assists=173, carded=92), set(sl.KINDS)),  # 4 % unnamed: told, with how many
    (season_of(goals=420, unnamed=43, open_goals=346, assists=230, carded=70), set()),  # the Copa del Rey: 10 % of the goals of nobody
    (season_of(goals=330, unnamed=0, open_goals=300, assists=95, carded=78), {"topscorers"}),  # assists and cards of half the matches
    (sl.Season(matches=5, seen=0, goals=9), set()), (sl.Season(), set()),
])
def test_a_season_gives_only_the_lists_it_records(season: sl.Season, given: set[str]) -> None:
    assert {k for k in sl.KINDS if season.given(k)} == given
    assert all(sl.rows(season, k) == [] for k in sl.KINDS)


def test_equal_values_share_the_place_and_fewer_penalties_go_first() -> None:
    season = season_of(goals=10)
    for key, goals, penalties, name in ((1, 3, 2, "B"), (2, 3, 0, "Z"), (3, 1, 0, "A"), (4, 3, 2, "A"), (5, 0, 0, "N")):
        season.players[key] = sl.Tally(key, {key}, {name}, name=name, goals=goals, penalties=penalties)
    assert places(season, "topscorers") == [(1, 2, 3), (1, 4, 3), (1, 1, 3), (4, 3, 1)]
    assert len(sl.rows(season, "topscorers", limit=2)) == 2


# ── one man, two ids ────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("a", "b", "same"), [
    ("H. A. Benitez", "Hugo Adrián Benítez", True), ("Klauss", "João Klauss", True), ("Rhuan Silveira", "Rhuan da Silveira Castro", True),
    ("Teng Yi", "Yi Teng", True), ("Yacouba Silue", "D. Y. Silue", True), ("P.Tomasiak", "P. Tomasiak", True), ("S. Lora", "S. Lora", True),
    ("S. Clark", "H. Clark", False), ("J. P. Ibarguen", "Jhon Alexander Ibargüen Hurtado", False), ("Hugo Rojas", "Jorge Rojas", False),
    ("O. Samuels-Smith", "F. Sinclair-Smith", False), ("N. Schelotto", "Marcelo Torres", False), ("J.", "Jorge", False), (None, "A", False)])
def test_two_names_of_one_man(a: str | None, b: str | None, same: bool) -> None:
    assert names_agree(a, b) is same and names_agree(b, a) is same


def two_ids() -> sl.Season:
    """S. Lora: 1 goal with an id, 2 with the other, in different matches of one club."""
    return sl.count([match(1, 1, 0), match(2, 2, 0)], {1: listed(goal(100, "S. Lora")), 2: listed(goal(200, "S. Lora"), goal(200, "S. Lora"))}, {})


def test_two_ids_of_one_man_are_counted_together() -> None:
    season = two_ids()
    same = sl.doubles(season, {})
    assert same == {frozenset((100, 200))}
    kept = sl.unify(season, same, profiles={100}).players
    assert set(kept) == {100} and kept[100].goals == 3 and kept[100].ids == {100, 200}, "under the id that has a page"


def test_two_men_are_never_counted_together() -> None:
    season = two_ids()
    assert set(sl.unify(season, sl.doubles(season, {}), apart={frozenset((100, 200))}).players) == {100, 200}, "a line-up has both"
    # «Santos» fits Bruno and Igor, who are two: nobody is joined
    season = sl.count([match(1, 3, 0)], {1: listed(goal(1, "Santos"), goal(2, "Bruno Santos"), goal(3, "Igor Santos"))}, {})
    assert set(sl.unify(season, sl.doubles(season, {})).players) == {1, 2, 3}
    # what the players' table calls an id counts too
    season = sl.count([match(1, 2, 0)], {1: listed(goal(1, "J. Ibarguen"), goal(2, "J. P. Ibarguen"))}, {})
    assert sl.doubles(season, {}) and not sl.doubles(season, {1: ["Jhon Alexander Ibargüen Hurtado"]})


def test_a_match_with_both_sources_proves_an_id() -> None:
    """The events give the goal to an id and the sheet to another: one man each, the same goals, a surname in common."""
    season = sl.count([match(1, 1, 0), match(2, 1, 0)], {1: listed(goal(9, "D. Y. Silue")), 2: listed(goal(9, "D. Y. Silue"))},
                      {1: [sl.SheetLine("home", 8, "Yakuba Silue", 1)]})
    assert season.proven == {frozenset((8, 9))}
    season.players[8] = sl.Tally(8, {8}, {"Yakuba Silue"}, {HOME}, HOME, assists=2)
    kept = sl.unify(season, sl.doubles(season, {}), profiles={8}).players
    assert set(kept) == {8} and (kept[8].goals, kept[8].assists) == (2, 2)


def test_goals_the_events_give_to_the_id_of_a_namesake_go_to_the_man_of_the_sheet() -> None:
    """Hjalte Rasmussen's goals came with the id of Milan Rasmussen: both are of the club, and are two."""
    season = sl.count([match(1, 1, 0), match(2, 1, 0)], {1: listed(goal(63, "H. Rasmussen", detail="Penalty")), 2: listed(goal(63, "M. Rasmussen"))},
                      {1: [sl.SheetLine("home", 68, "Hjalte Boe Rasmussen", 1)]})
    kept = sl.unify(season, sl.doubles(season, {}), apart={frozenset((63, 68))}).players
    assert (kept[63].goals, kept[63].penalties, kept[68].goals, kept[68].penalties) == (1, 0, 1, 1)


def test_a_man_without_an_id_takes_the_one_of_his_squad() -> None:
    season = sl.count([match(1, 2, 1)], {1: listed(goal(0, "Elisabeth Terland"), goal(None, "J. Smith"), goal(4, "X", side="away"))}, {})
    squads = {HOME: {99: ["E. Terland"], 1: ["John Smith"], 2: ["James Smith"]}, AWAY: {77: ["Elisabeth Terland"]}}
    kept = sl.adopt(season, squads).players
    assert kept[99].goals == 1 and {k for k in kept if isinstance(k, str)} == {f"{HOME}|j smith"}, "two J. Smith: he stays without one"


@pytest.mark.parametrize(("stored", "read"), [("OcÃ©ane Aline AndrÃ©a Hurtré", "Océane Aline Andréa Hurtré"), ("Ákos Szendrei", "Ákos Szendrei")])
def test_a_name_with_its_accents_broken_is_compared_as_it_is_written(stored: str, read: str) -> None:
    assert sl._text(stored) == read
