"""Rachas (UX-522): what counts as a run, from how many it is told, which one goes first and what goes without saying."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from fbi.statmath import streaks as s

START = datetime(2026, 12, 20, 20, 0, tzinfo=UTC)
NONE: dict[s.Key, float] = {}


def played(*scores: str, first: str | None = "0-0", corners: int | None = 9) -> list[s.Played]:
    """The matches of a team, the newest first, as «scored-conceded»; with «/a-b» the half-time score and with «@n» the corners."""
    out = []
    for i, text in enumerate(scores):
        text, _, n = text.partition("@")
        full, _, half = text.partition("/")
        a, b = (int(x) for x in full.split("-"))
        ht = half or first
        h = [int(x) for x in ht.split("-")] if ht else [None, None]
        out.append(s.Played(fixture_id=100 + i, kickoff_at=START - timedelta(days=7 * i), home=i % 2 == 0, rival_id=900 + i, competition_id=1,
                            scored=a, conceded=b, scored_first=h[0], conceded_first=h[1], corners=int(n) if n else corners))
    return out


def told(matches: list[s.Played], rates: dict[s.Key, float] | None = None) -> dict[s.Key, int]:
    return {r.key: r.count for r in s.runs(matches, rates or NONE)}


def test_a_run_goes_back_from_the_last_match_to_the_first_that_broke_it() -> None:
    run = s.run_of(s.BY_KEY["over_25"], played("3-1", "2-2", "0-3", "4-1", "2-1", "1-0", "3-2"))
    assert (run.count, run.open_ended, run.last) == (5, False, "1011111")
    assert s.run_of(s.BY_KEY["wins"], played("0-0", "2-0", "2-0")).count == 0, "the last match decides"
    whole = s.run_of(s.BY_KEY["unbeaten"], played(*["1-1"] * 12))
    assert (whole.count, whole.open_ended, whole.last) == (12, True, "1" * 10), "all that was read: it may be longer"


def test_every_kind_reads_the_match_from_the_side_of_the_team() -> None:
    m = played("2-1/1-0@11")[0]
    yes = {k.key for k in s.KINDS if k.happened(m)}
    assert yes == {"wins", "unbeaten", "over_25", "btts", "scoring", "conceding", "scores_first_half", "goal_first_half", "corners_over_95"}
    m = played("0-1/0-1@9")[0]
    assert {k.key for k in s.KINDS if k.happened(m)} == {"winless", "losses", "under_25", "scoreless", "conceding", "goal_first_half",
                                                         "corners_under_95"}
    m = played("0-0/0-0")[0]
    assert {k.key for k in s.KINDS if k.happened(m)} == {"unbeaten", "winless", "under_25", "scoreless", "clean_sheets", "corners_under_95"}


def test_what_is_not_known_ends_a_run_and_breaks_none() -> None:
    matches = [*played("1-0/1-0", "2-0/1-0", first=None, corners=None), *played("3-0/2-0", "1-0/1-0")]
    assert s.run_of(s.BY_KEY["scores_first_half"], matches).count == 4
    gap = [matches[0], *played("1-0", first=None), *matches[1:]]
    run = s.run_of(s.BY_KEY["scores_first_half"], gap)
    assert (run.count, run.last) == (1, "111-1"), "nobody can say it went on"
    assert s.run_of(s.BY_KEY["corners_over_95"], matches).last == "00--"
    assert s.ended([*played("1-0", first=None), *matches], NONE) is None or s.ended([*played("1-0", first=None), *matches], NONE).key != "scores_first_half"  # type: ignore[union-attr]


@pytest.mark.parametrize("kind", s.KINDS, ids=lambda k: k.key)
def test_a_run_is_told_from_the_number_that_is_seldom_seen(kind: s.Kind) -> None:
    """With four for everything, three teams in four had one. From its own number, a team of an ordinary league has each less than once in ten."""
    assert 0.01 < kind.typical ** kind.least < 0.10
    assert kind.least >= 3


def test_the_one_least_seen_in_its_league_goes_first() -> None:
    matches = played("3-1", "2-1", "4-2", "3-2", "2-1", "0-1")
    run = s.runs(matches, NONE)
    assert run[0].key == "wins" and {r.key for r in run} >= {"wins", "over_25", "btts"}
    high = {"wins": 0.45, "over_25": 0.30, "btts": 0.60}
    assert s.runs(matches, high)[0].key == "over_25", "in a league of few goals, five with three or more is the odd thing"  # type: ignore[arg-type]


def test_what_goes_without_saying_is_not_said() -> None:
    won = told(played(*["2-0"] * 8, "0-3"))
    assert won["wins"] == 8 and "unbeaten" not in won and "scoring" not in won
    longer = told(played(*["2-0"] * 4, *["1-1"] * 4, "0-3"))
    assert longer["wins"] == 4 and longer["unbeaten"] == 8, "a longer one says something more"


def test_a_run_ends_with_the_match_that_broke_it() -> None:
    over = s.ended(played("1-2", *["3-0", "2-1"] * 3, "2-1", "0-1"), NONE)
    assert over is not None and (over.key, over.count) == ("wins", 7)
    assert s.ended(played("2-1", *["3-0", "2-1"] * 3), NONE) is None
    assert s.ended(played("1-2", "1-0", "0-1"), NONE) is None, "two in a row were not a run"
    assert s.ended([], NONE) is None and s.ended(played("1-0"), NONE) is None


def test_the_frequencies_of_a_league_are_seen_from_a_team() -> None:
    season = s.Season(matches=100, draws=26, over_25=55, btts=52, sides_scoring=150, halves=100, half_with_goal=70, sides_scoring_first=92,
                      cornered=20, corners_over=9)
    r = s.rates_of(season)
    assert r["wins"] == r["losses"] == pytest.approx(0.37) and r["unbeaten"] == r["winless"] == pytest.approx(0.63)
    assert (r["over_25"], r["under_25"]) == pytest.approx((0.55, 0.45)) and r["btts"] == 0.52
    assert r["scoring"] == r["conceding"] == 0.75 and r["clean_sheets"] == r["scoreless"] == 0.25
    assert (r["goal_first_half"], r["scores_first_half"]) == pytest.approx((0.70, 0.46))
    assert "corners_over_95" not in r, "twenty matches with their corners are too few to say how often"
    assert s.rates_of(s.Season(**{**dict.fromkeys(("matches", "draws", "over_25", "btts", "sides_scoring", "halves", "half_with_goal",
                                                   "sides_scoring_first", "cornered", "corners_over"), 0)})) == {}
