"""How a season ends where the table does not decide it all (IA-699): a league that splits is one table from the first match to the last, and what was said
before the split adds up; a title decided in knock-outs is told until they begin; a table that is over stays with what it decided; and a second team is
told that it cannot go up, and by no one else's place."""

from __future__ import annotations

import itertools
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from fbi.competitions import after_the_table
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_outlook as so
from fbi.competitions import season_strengths as ss

START = datetime(2026, 7, 20, 18, tzinfo=UTC)
CLUBS = list(range(1, 13))
SIMS = 600
Listed = tuple[str, int, int]


def round_robin(clubs: Sequence[int], legs: int, label: Callable[[int], str]) -> list[Listed]:
    """The matches of a league, round by round."""
    ring, out = list(clubs), list[Listed]()
    n = len(ring)
    for leg, r in itertools.product(range(legs), range(n - 1)):
        turn = [ring[0], *(ring[1 + (k + r) % (n - 1)] for k in range(n - 1))]
        for i in range(n // 2):
            h, a = turn[i], turn[-1 - i]
            out.append((label(leg * (n - 1) + r + 1), *((h, a) if (leg + r + i) % 2 == 0 else (a, h))))
    return out


def season(league: int, listed: Sequence[Listed], played: int, *, barred: Sequence[int] = (), goals: Callable[[int, int, int], tuple[int, int]] | None = None,
           sims: int = SIMS, provider: dict[str, list[sc.ProviderRow]] | None = None, year: int = 2026) -> dict[str, Any]:
    """What is said of a season of which ``played`` matches are over, a round every four days; the lower the number the better the club."""
    rng = np.random.default_rng(league)
    score = [goals(i, h, a) if goals is not None else (int(rng.poisson(1.9 - 0.06 * h + 0.03 * a)), int(rng.poisson(1.5 - 0.05 * a + 0.03 * h)))
             for i, (_, h, a) in enumerate(listed)]
    days = {label: START + timedelta(days=4 * k) for k, label in enumerate(dict.fromkeys(r for r, _, _ in listed))}
    fx = [sc.Fixture(i + 1, r, h, a, *(score[i] if i < played else ())) for i, (r, h, a) in enumerate(listed)]
    kickoffs = {f.id: days[str(f.round)] for f in fx}
    at = kickoffs[played] + timedelta(hours=12) if played else START - timedelta(days=1)
    before = [ss.Played(START - timedelta(days=40 + 3 * i), h, a, int(rng.poisson(1.9 - 0.06 * h)), int(rng.poisson(1.5 - 0.05 * a)))
              for i, (_, h, a) in enumerate(round_robin(CLUBS, 2, str))]
    train = (*before, *(ss.Played(kickoffs[f.id], f.home, f.away, int(f.home_goals or 0), int(f.away_goals or 0)) for f in fx if f.played))
    answer = rl.rules_for(league, year)
    assert isinstance(answer, rl.Coded)
    inputs = store.SeasonInputs(1, 1, fx, kickoffs, provider or {}, "men", (), frozenset(barred))
    after = after_the_table.every(answer.rules)
    prepared = store.Prepared(league, year, at, answer, inputs, (), sc.to_simulate(answer, fx, provider), ss.MEN, train, {}, {"model": ss.VERSION}, {}, sims,
                              sc.DEFAULT_SEED, "0" * 64, True, after, store.finishing(answer, inputs, after))
    outlook = store.compute(prepared)["outlook"]
    assert outlook["sims"] in (0, sims)
    return dict(outlook["content"])


def column(table: dict[str, Any], kind: str, by: str = "split", *, first: int | None = None) -> list[Any]:
    """The share of each club, by its number, in a line of the table."""
    [k] = [i for i, z in enumerate(table["zones"]) if (z["kind"], z["by"]) == (kind, by) and (first is None or z["first"] == first)]
    return [t["zones"][k] for t in sorted(table["teams"], key=lambda t: t["team"])]


def decided(table: dict[str, Any], kind: str, by: str = "split", *, first: int | None = None) -> list[Any]:
    [k] = [i for i, z in enumerate(table["zones"]) if (z["kind"], z["by"]) == (kind, by) and (first is None or z["first"] == first)]
    return [t["decided"][k] for t in sorted(table["teams"], key=lambda t: t["team"])]


FIRST = round_robin(CLUBS, 2, lambda r: f"Regular Season - {r}")


def danish(played: int, *, listed: bool = True, goals: Callable[[int, int, int], tuple[int, int]] | None = None) -> dict[str, Any]:
    """Denmark (119): twelve clubs twice, and then six and six twice more, with all their points."""
    def strong(i: int, h: int, a: int) -> tuple[int, int]:
        return (2, 0) if h < a else (0, 1)

    play = goals or strong
    top, low = [1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]
    second = [m for pair in itertools.zip_longest(round_robin(top, 2, lambda r: f"Championship Round - {r}"), round_robin(low, 2, lambda r: f"Relegation Round - {r}"))
              for m in pair if m is not None]
    content = season(119, [*FIRST, *(second if listed else [])], played, goals=play)
    [table] = content["tables"]
    assert content["without"] == [] and table["key"] == "season.grundspil"
    return dict(table)


@pytest.mark.parametrize("played", [0, 66, 120])
def test_before_the_split_every_simulated_table_makes_its_own_groups(played: int) -> None:
    table = danish(played)
    assert [(z["kind"], z["first"], z["last"], z["by"]) for z in table["zones"]] == [
        ("next_phase", 1, 6, "table"), ("next_phase", 7, 12, "table"), ("champion", 1, 1, "split"), ("playoff_place", 7, 8, "split"), ("relegation", 11, 12, "split")]
    assert not table["has_split"] and (table["played"], table["left"]) == (played, 132 - played), "the matches of the groups are not counted until there are groups"
    shares = np.array([t["zones"] for t in table["teams"]])
    assert np.allclose(shares.sum(axis=0), [6, 6, 1, 2, 2], atol=0.01)
    places = np.array([t["places"] for t in table["teams"]])
    assert np.allclose(places.sum(axis=0), 1, atol=0.01) and np.allclose(places.sum(axis=1), 1, atol=0.01)
    assert np.allclose(places[:, :6].sum(axis=1), shares[:, 0], atol=0.002), "a club ends in the places of its group"
    assert all(t["ends_with"]["high"] <= t["points"] + 3 * (t["left"] + 10) and t["ends_with"]["low"] >= t["points"] for t in table["teams"])
    assert all((t["place"] is None) == (played == 0) for t in table["teams"])


def test_what_is_settled_before_the_split_is_what_the_places_of_each_group_settle() -> None:
    table = danish(120)
    up, champion, relegation = decided(table, "next_phase", "table", first=1), decided(table, "champion"), decided(table, "relegation")
    assert up[0] == "in" and up[11] == "out"
    assert [c for c, u in zip(champion, up, strict=True) if u == "out"] == ["out"] * up.count("out"), "who cannot be in the first group cannot win the league"
    assert [r for r, u in zip(relegation, up, strict=True) if u == "in"] == ["out"] * up.count("in"), "and who is in it does not go down"
    assert champion[0] is None, "the title is not settled in the first phase, whatever the lead"


def test_between_the_last_match_of_the_table_and_the_groups_the_clubs_are_known() -> None:
    """The provider lists the groups some days later: until then they are the ones of the table."""
    waiting, listed = danish(132, listed=False), danish(132)
    assert not waiting["has_split"] and listed["has_split"]
    for table in (waiting, listed):
        assert decided(table, "next_phase", "table", first=1) == ["in"] * 6 + ["out"] * 6
        assert sum(column(table, "champion")) == pytest.approx(1, abs=0.01) and column(table, "champion")[6:] == [0] * 6
        assert decided(table, "relegation")[:6] == ["out"] * 6 and sum(column(table, "relegation")) == pytest.approx(2, abs=0.01)
    assert (waiting["left"], listed["left"]) == (0, 60) and all(t["next"] is None for t in waiting["teams"])
    assert np.allclose(column(waiting, "champion"), column(listed, "champion"), atol=0.06), "the same phase, drawn or listed"


def test_a_league_that_has_split_goes_on_in_the_same_table() -> None:
    table = danish(132 + 50)
    assert table["has_split"] and table["left"] == 10 and (table["played"], table["size"]) == (182, 12)
    assert [t["team"] for t in table["teams"]] == CLUBS and [t["place"] for t in table["teams"]] == list(range(1, 13))
    assert {t["played"] + t["left"] for t in table["teams"]} == {32}
    assert decided(table, "champion")[0] == "in" and column(table, "champion")[0] == 1
    assert decided(table, "relegation")[10:] == ["in", "in"] and decided(table, "playoff_place")[:6] == ["out"] * 6
    assert all(t["next"] is not None and len(t["next"]["win"] or t["next"]["loss"]) == 5 for t in table["teams"])
    places = np.array([t["places"] for t in table["teams"]])
    assert np.allclose(places.sum(axis=0), 1, atol=0.01) and not places[:6, 6:].any()


def test_a_season_that_is_over_says_how_it_ended() -> None:
    table = danish(192)
    assert table["left"] == 0 and all(t["next"] is None and t["left"] == 0 for t in table["teams"])
    assert column(table, "champion") == [1] + [0] * 11 and decided(table, "champion") == ["in"] + ["out"] * 11
    assert column(table, "relegation") == [0] * 10 + [1, 1] and decided(table, "relegation") == ["out"] * 10 + ["in"] * 2
    assert all(t["places"][t["place"] - 1] == 1 and t["ends_with"] == {"low": t["points"], "mid": t["points"], "high": t["points"]} for t in table["teams"])


def test_groups_that_play_with_zones_of_their_own_are_the_same_table_too() -> None:
    """Bulgaria (172): four, four and six, each with its zones."""
    clubs = list(range(1, 15))
    first = round_robin(clubs, 2, lambda r: f"Regular Season - {r}")
    groups = [round_robin(g, legs, lambda r, name=name: f"{name} - {r}")  # type: ignore[misc]
              for g, legs, name in ((clubs[:4], 2, "Championship Round"), (clubs[4:8], 2, "Conference League Round"), (clubs[8:], 1, "Relegation Round"))]
    listed = [*first, *(m for turn in itertools.zip_longest(*groups) for m in turn if m is not None)]

    def strong(_: int, h: int, a: int) -> tuple[int, int]:
        return (1, 0) if h < a else (0, 1)

    content = season(172, listed, len(first) + 12, goals=strong)
    [table] = content["tables"]
    assert content["without"] == [] and table["has_split"] and [t["place"] for t in table["teams"]] == list(range(1, 15))
    assert sum(column(table, "champion")[:4]) == pytest.approx(1, abs=0.01) and column(table, "champion")[4:] == [0] * 10
    assert sum(column(table, "playoff_place")[4:8]) == pytest.approx(1, abs=0.01) and sum(column(table, "relegation")[8:]) == pytest.approx(1, abs=0.01)
    assert sum(column(table, "relegation_playoff")[8:]) == pytest.approx(2, abs=0.01)


@pytest.mark.parametrize(("played", "told"), [(40, True), (96, True), (98, False)])
def test_a_title_of_knock_outs_is_told_until_they_begin(played: int, told: bool) -> None:
    """Honduras (234): sixteen matches each; the first two to the semi-finals, the next four to the round before them."""
    answer = rl.rules_for(234, 2026)
    assert isinstance(answer, rl.Coded)
    before = next(p.rounds[0] for t, p in answer.rules.phases() if (t.key, p.key) == ("apertura", "repechaje")).replace("*", "1")
    listed = [(f"Apertura - {k // 6 + 1}", h, a) for k, (_, h, a) in enumerate(round_robin(CLUBS, 2, str)[:96])]
    content = season(234, [*listed, (before, 6, 3), (before, 5, 4)], played, goals=lambda _, h, a: (1, 0) if h < a else (0, 1))
    table = next(t for t in content["tables"] if t["key"] == "apertura.clasificacion")
    assert table["zones"][-1] == {"kind": "champion", "target": None, "first": None, "last": None, "conditional": False, "by": "knockout"}
    champion = column(table, "champion", "knockout")
    if told:
        assert sum(champion) == pytest.approx(1, abs=0.01) and champion[0] > champion[6]
    else:
        assert champion == [None] * 6 + [0.0] * 6, "who did not play it is not the champion; of the others nothing is said"
    if played >= 96:
        assert decided(table, "champion", "knockout") == [None] * 6 + ["out"] * 6 and champion[6:] == [0] * 6
        assert decided(table, "next_phase", "table", first=1) == ["in"] * 2 + ["out"] * 10


def spanish(barred: Sequence[int]) -> dict[str, Any]:
    """Spain's second division (141) with its first 22 clubs, half of it played."""
    clubs = list(range(1, 23))
    rng = np.random.default_rng(8)

    def goals(_: int, h: int, a: int) -> tuple[int, int]:
        return int(rng.poisson(1.9 - 0.03 * h)), int(rng.poisson(1.5 - 0.03 * a))

    [table] = season(141, round_robin(clubs, 2, lambda r: f"Regular Season - {r}"), 231, barred=barred, goals=goals)["tables"]
    return dict(table)


def test_a_second_team_cannot_go_up_and_its_place_is_the_next_ones() -> None:
    plain, seconds = spanish(()), spanish((1, 3))
    direct, total = ("promotion", "table"), ("promotion", "knockout")
    assert sum(column(plain, *direct)) == pytest.approx(2, abs=0.01) == sum(column(seconds, *direct))
    assert sum(column(seconds, "playoff_place", "table")) == pytest.approx(4, abs=0.01) and sum(column(seconds, *total)) == pytest.approx(3, abs=0.01)
    for line in (direct, ("playoff_place", "table"), total):
        assert [column(seconds, *line)[i] for i in (0, 2)] == [0, 0] and [decided(seconds, *line)[i] for i in (0, 2)] == ["out", "out"]
    assert column(seconds, *total)[1] > column(plain, *total)[1] and column(plain, *total)[0] > 0
    assert column(seconds, "champion", "table") == column(plain, "champion", "table"), "it can finish first"
    assert [t["team"] for t in seconds["teams"] if t["second_team"]] == [t["team"] for t in seconds["teams"] if t["team"] in (1, 3)]
    assert all(d != "in" or not t["second_team"] for t in seconds["teams"] for d in t["decided"][1:3])


def test_the_lines_that_lead_up_say_the_same_thing_in_two_ways() -> None:
    """Who goes up is who finishes in the first two places, and one of the four of the play-off."""
    table = spanish(())
    direct, play_off, total = column(table, "promotion", "table"), column(table, "playoff_place", "table"), column(table, "promotion", "knockout")
    assert all(d - 1e-9 <= t <= d + p + 1e-3 for d, p, t in zip(direct, play_off, total, strict=True))
    assert table["zones"][-1]["target"] == "Primera División"


def test_the_third_of_the_serie_b_has_one_line_to_go_up() -> None:
    """Its regulation has two: the play-off, and straight up with more than fourteen points over the fourth. The second is in the first."""
    [table] = season(136, round_robin(list(range(1, 21)), 2, lambda r: f"Regular Season - {r}"), 190)["tables"]
    lines = [(z["kind"], z["first"], z["last"], z["by"]) for z in table["zones"] if z["kind"] in ("promotion", "playoff_place")]
    assert lines == [("promotion", 1, 2, "table"), ("playoff_place", 3, 8, "table"), ("promotion", None, None, "knockout")]


def test_the_same_season_says_the_same_and_a_result_moves_it() -> None:
    once, again = danish(66), danish(66)
    assert once == again
    later = danish(72)
    assert later != once and np.allclose(column(later, "champion"), column(once, "champion"), atol=0.35)


@pytest.mark.parametrize(("by", "seasons", "families"), [("split", 123, {"champion", "top", "bottom"}), ("knockout", 136, {"champion"})])
def test_each_line_has_its_own_examination(by: so.By, seasons: int, families: set[str]) -> None:
    record = so.record(by)
    assert (record["protocol"], record["verdict"], record["failures"], record["seasons"], record["model"]) == ("SA-IA699-FINALES", "passes", [], seasons, ss.VERSION)
    assert set(record["bands"]) == families
    for bands in record["bands"].values():
        for b in bands:
            assert b["from"] <= b["said"] <= b["to"]
            assert abs(b["said"] - b["happened"]) <= 5 or b["cases"] < 200, "what it says comes true"
    assert so.record() == so.record("table") and so.record()["protocol"] == "SA-IA696-TEMPORADA"
