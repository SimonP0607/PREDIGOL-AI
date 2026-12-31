"""The study of what goes on in a club (``scripts/ia_club_lines.py``, SA-IA671-CLUB): what is put on purpose in invented leagues has to come back, and chance has to come back as nothing."""

from __future__ import annotations

import csv
import gzip
from dataclasses import replace
from pathlib import Path

import pytest
from scripts import ia_club_lines as study

from fbi.stats import club_history as history
from fbi.stats import club_lines as cl


def line(distance: float, later: float, *, club: int = 1, stands: bool = True, matches: int = 10) -> study.Line:
    return study.Line("6m", "xg_for", club, 10, distance, stands, later, matches, "men", 1, 100.0)


def test_what_remains_is_on_the_side_it_was_and_weighs_the_matches_after() -> None:
    found = study.remains([line(0.4, 0.2), line(-0.4, -0.4, club=2), line(0.4, -0.1, club=3, matches=5), line(9.0, 9.0, club=4, stands=False)])
    assert (found["lines"], found["marked"], found["clubs"]) == (4, 3, 3) and found["R"] == pytest.approx((10 * 0.2 + 10 * 0.4 - 5 * 0.1) / (0.4 * 25), abs=1e-3)
    assert found["low"] <= found["R"] <= found["high"] and study.remains([line(1.0, 1.0, stands=False)]) == {"lines": 1, "marked": 0, "clubs": 0}


def test_the_sums_give_back_what_was_put_there() -> None:
    """In the invented leagues only how good a club is goes on: its chances remain, and its corners and the parity of its goals do not."""
    data, days = study.invented(10)
    found = study.told(study.all_lines(data, days, ("6m",), before_the_split=True, workers=1))
    assert all(found[k]["R"] > 0.7 for k in ("xg_for", "xg_against")) and found["points"]["low"] > 0.3
    assert found["even_goals"]["low"] < 0 < found["even_goals"]["high"] and found["corners_high"]["low"] < 0.3
    assert set(found) <= {s.key for s in (*cl.FIXED, cl.POINTS, cl.EVEN)} | set(cl.MANY) | {cl.ABSENCE}


def test_a_cut_knows_nothing_of_what_came_after() -> None:
    """What was seen at a cut is the same when the rest of the season is played another way."""
    changed = 19_800.0
    data, days = study.invented(1)
    other = {key: (gender, [m if m.day < changed else replace(m, goals=(9, 0), chances=(9.0, 0.0)) for m in matches]) for key, (gender, matches) in data.items()}

    def seen(given: dict[tuple[int, int], tuple[str, list[history.Played]]]) -> dict[tuple[int, int, str], tuple[float, bool]]:
        lines = study.all_lines(given, days, ("none",), before_the_split=True, workers=1)
        return {(x.club, x.cut, x.key): (x.distance, x.stands_out) for x in lines if x.day < changed}

    one, two = seen(data), seen(other)
    both = one.keys() & two.keys()
    assert len(both) > 0.8 * len(one) > 100 and all(one[k] == two[k] for k in both)


def test_the_files_are_read_as_the_pass_reads_the_tables(tmp_path: Path) -> None:
    head = ["fixture", "league", "season", "kind", "gender", "ko", "home", "away", "neutral", "gh", "ga", "hh", "ha", "ch", "ca", "yh", "ya", "rh", "ra", "xh", "xa", "kh", "ka", "g1s"]
    rows = [[1, 5, 2026, "domestic_league", "men", 864000, 1, 2, 0, 2, 1, 1, 0, 6, 3, 1, 2, "", 1, 1.7, 0.6, 7, "", "home"],
            [2, 5, 2026, "domestic_league", "men", 950400, 2, 1, 0, 0, 0, "", "", "", "", "", "", "", "", "", "", "", "", ""],
            [3, 9, 2026, "cup", "men", 1036800, 1, 3, 0, 1, 0, 0, 0, 1, 1, 0, 0, "", "", "", "", "", "", "home"]]
    with gzip.open(tmp_path / "matches.csv.gz", "wt", newline="") as fh:
        csv.writer(fh).writerows([head, *rows])
    with gzip.open(tmp_path / "elevens.csv.gz", "wt", newline="") as fh:
        csv.writer(fh).writerows([["fixture_id", "s", "men"], [1, "h", " ".join(str(i) for i in range(1, 12))]])
    data, days = study.load(tmp_path)
    (first, second), = [ms for _, ms in data.values()]
    assert first.cards == (1.0, 3.0) and first.reds == (0, 1) and first.coaches == (7, None) and len(first.starters[0]) == 11 and first.starters[1] == frozenset()
    assert (second.half, second.corners, second.cards, second.chances, second.first, second.reds) == (None,) * 6
    assert set(data) == {(5, 2026)} and days == {1: [10.0, 11.0, 12.0], 2: [10.0, 11.0], 3: [12.0]}, "a cup has no line, and the days of its matches count for the rest"
