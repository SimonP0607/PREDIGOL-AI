"""The examination of «Cómo termina la temporada» (``scripts.lab_season_outlook``, IA-696): which closed tables it takes and as what sample, what
«it came true» is when clubs end level, and that the rule passes what is said well and fails what promises too much."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from scripts import lab_season_outlook as lab

CLUBS = list(range(1, 9))


def season(cs: int = 7, *, first: datetime = datetime(2026, 1, 10, 20, tzinfo=UTC), phase: str = "Regular Season", legs: int = 2) -> list[dict[str, str]]:
    """Eight clubs, all against all ``legs`` times: 28 matches a leg; the lower number wins 1-0 at home and they draw when it travels."""
    ring = CLUBS[1:]
    out: list[dict[str, str]] = []
    for r in range(7 * legs):
        turn = [1, *(ring[(k + r) % 7] for k in range(7))]
        for i in range(4):
            h, a = (turn[i], turn[7 - i]) if (r // 7) % 2 == 0 else (turn[7 - i], turn[i])
            out.append({"league": "39", "gender": "men", "cs": str(cs), "season": "2025", "id": str(1000 * cs + len(out)), "round": f"{phase} - {r + 1}",
                        "ko": str(int((first + timedelta(days=7 * r)).timestamp())), "home": str(h), "away": str(a), "neutral": "0", "status": "FT",
                        "gh": "1" if h < a else "0", "ga": "0"})
    return out


def table(cs: int, matches: list[dict[str, str]], *, taken: int = 0) -> list[dict[str, str]]:
    """The provider's last table of those matches, with ``taken`` points less for the first club."""
    points = dict.fromkeys(CLUBS, 0)
    for m in matches:
        h, a = int(m["home"]), int(m["away"])
        points[h] += 3 if m["gh"] == "1" else 1
        points[a] += 0 if m["gh"] == "1" else 1
    points[1] -= taken
    return [{"cs": str(cs), "grp": "Liga", "team": str(t), "points": str(p), "played": str(len(matches) // 4)} for t, p in points.items()]


def test_it_takes_the_whole_tables_from_zero_and_says_of_which_sample_each_is() -> None:
    rows = season()
    [one] = lab.closed_tables(rows, table(7, rows))
    assert (one.league, one.cs, one.phase, len(one.matches), one.clubs, one.agrees, one.sample) == (39, 7, "Regular Season", 56, CLUBS, True, "first")
    assert lab.closed_tables(rows, table(7, rows, taken=3))[0].sample == "second", "a sanction: its points are not the ones of its results"
    assert lab.closed_tables(rows, [])[0].sample == "first", "no table of the provider, and a phase that starts from zero"
    assert lab.closed_tables(season(phase="Championship Round"), [])[0].sample is None, "a phase that may start with points"
    old, new = season(first=datetime(2024, 8, 10, tzinfo=UTC)), season(first=datetime(2026, 11, 10, tzinfo=UTC))
    assert lab.closed_tables(old, table(7, old))[0].sample == "tuning"
    assert [lab.closed_tables(new, table(7, new, taken=n))[0].sample for n in (0, 3)] == ["next", "next"], "closed in 2027: nobody had seen it"


@pytest.mark.parametrize("change", ["one to play", "a knock-out", "not the same matches", "few matches"])
def test_it_leaves_out_what_is_not_a_whole_table(change: str) -> None:
    rows = season()
    if change == "one to play":
        rows[-1] |= {"status": "NS", "gh": "", "ga": ""}
    elif change == "a knock-out":
        rows = [r | {"round": "Play-offs - 1"} for r in rows]
    elif change == "not the same matches":
        rows = rows[:-1]
    else:
        rows = season(legs=1) + [r | {"id": r["id"] + "9", "round": "Regular Season - 99"} for r in season(legs=1)[:4]]
    assert lab.closed_tables(rows, []) == []


def test_clubs_that_end_level_share_the_line() -> None:
    final = np.array([[30, 10, 20], [25, 5, 9], [25, 5, 9], [20, 0, 9], [10, -5, 9], [8, -5, 9], [7, -5, 9], [1, -5, 9]])
    said = lab.truth(final)
    assert said[("top", 1)].tolist() == [1, 0, 0, 0, 0, 0, 0, 0] and said[("top", 2)].tolist() == [1, 0.5, 0.5, 0, 0, 0, 0, 0]
    assert said[("bottom", 1)].tolist() == [0, 0, 0, 0, 0, 0, 0, 1] and ("top", 6) not in said and ("bottom", 3) not in said


def rows_of(rng: np.random.Generator, *, too_sure: float = 1.0, tables: int = 150) -> list[dict[str, Any]]:
    """What a calculation would say of ``tables`` tables of ten clubs at the six moments; ``too_sure`` above 1 promises more than what happens."""
    out = []
    lines = [("top", k) for k in (1, 2, 3, 4)] + [("bottom", k) for k in (1, 2, 3)]
    for t in range(tables):
        for moment in lab.MOMENTS:
            real = {k: 1 / (1 + np.exp(-rng.normal(-1.5, 2.0, size=10))) for k in lines}
            out.append({"table": (t, "x", 1), "season": t, "league": t % 40, "sample": "first", "moment": moment,
                        "happened": {k: (rng.random(10) < p).astype(float) for k, p in real.items()},
                        "model": {k: 1 / (1 + np.exp(-too_sure * np.log(p / (1 - p)))) for k, p in real.items()},
                        "equal": {k: np.full(10, float(np.mean(p))) for k, p in real.items()},
                        "inside": rng.random(10) < 0.82})
    return out


def test_the_rule_passes_what_comes_true_and_fails_what_promises_too_much() -> None:
    assert lab.failures(rows_of(np.random.default_rng(4))) == []
    wrong = lab.failures(rows_of(np.random.default_rng(4), too_sure=2.2))
    assert any(f.startswith("top, 70 to 80") or f.startswith("bottom, 70 to 80") or f.startswith("top, 80 to 90") for f in wrong), wrong
    assert any("distance" in f for f in wrong)
    worse = [r | {"model": r["equal"], "equal": r["model"]} for r in rows_of(np.random.default_rng(4))]
    assert any("better than with every club equal" in f for f in lab.failures(worse))


def test_what_it_writes_is_what_the_page_reads() -> None:
    from fbi.competitions import season_outlook as so
    from fbi.competitions import season_strengths as ss

    made, kept = lab.record_of(rows_of(np.random.default_rng(4))), so.record()
    assert set(made) <= set(kept) and made["moments_pct_played"] == kept["moments_pct_played"] == [0, 10, 25, 50, 75, 90]
    assert {k: set(v[0]) for k, v in made["bands"].items()} == {k: set(v[0]) for k, v in kept["bands"].items()}
    assert kept["model"] == ss.VERSION and kept["settings"] == {"men": ss.MEN.tag, "women": ss.WOMEN.tag}, "the numbers examined are the ones that run"


def test_the_next_look_is_registered_before_any_of_its_tables_closed() -> None:
    from fbi.competitions import review_calendar as rc
    from fbi.research import protocol as proto

    p = proto.require(lab.KEY)
    assert (p.registered_on, p.seed) == ("2026-12-31", lab.SEED) and "05:00 UTC del 1-ene-2027" in p.data
    assert datetime(2027, 1, 1, 5, tzinfo=UTC) == lab.NEXT_SINCE and p.min_sample.startswith(f"{lab.ENOUGH_TABLES} tablas")
    [due] = [r for r in rc.read().reviews if r.id == "como-termina-la-temporada-2027"]
    assert due.since.isoformat() == "2027-06-15" and "15-jun-2027" in p.stopping and lab.KEY in due.read and "--sample next" in due.read


def test_one_failure_alone_is_a_doubt_in_the_next_look_and_a_no_in_the_others() -> None:
    assert [lab.verdict_of("next", 120, ["x"] * n) for n in (0, 1, 2)] == ["passes", "in doubt", "does not pass"]
    assert [lab.verdict_of("both", 292, ["x"] * n) for n in (0, 1)] == ["passes", "does not pass"]
    assert lab.verdict_of("next", 99, []) == "too few tables"
