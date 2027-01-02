"""The examination of the finals (``scripts.lab_season_finals``, IA-699): how a league that splits and a phase of knock-outs are read off the matches that were
played, that what it says of a finished season is what happened, and that the rule passes what comes true and fails what promises too much."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from scripts import lab_season_finals as lab
from scripts import lab_season_outlook as base

from fbi.competitions import after_the_table
from fbi.competitions import season_finals as sf

CLUBS = list(range(1, 11))
FIRST = datetime(2026, 1, 10, 20, tzinfo=UTC)


def rows_of(listed: list[tuple[str, int, int, int, int]], *, league: int = 999, cs: int = 7, start: datetime = FIRST) -> list[dict[str, str]]:
    """The matches as ``lab_season_outlook dump`` writes them, one a day."""
    return [{"league": str(league), "gender": "men", "cs": str(cs), "season": "2025", "id": str(1000 * cs + i), "round": label, "ko": str(int((start + timedelta(days=i)).timestamp())),
             "home": str(h), "away": str(a), "neutral": "0", "status": "FT", "gh": str(gh), "ga": str(ga), "fh": "", "fa": "", "ph": "", "pa": ""}
            for i, (label, h, a, gh, ga) in enumerate(listed)]


def everybody(clubs: list[int], legs: int, label: str) -> list[tuple[str, int, int, int, int]]:
    """Each two clubs, at both grounds with two legs; the lower number always wins 1-0."""
    pairs = [(a, b) for a in clubs for b in clubs if a < b]
    both = [(h, a) for h, a in pairs] + ([(a, h) for h, a in pairs] if legs == 2 else [])
    return [(f"{label} - {i // (len(clubs) // 2) + 1}", h, a, int(h < a), int(h > a)) for i, (h, a) in enumerate(both)]


def provider(cs: int, tables: dict[str, dict[int, int]]) -> list[dict[str, str]]:
    return [{"cs": str(cs), "grp": name, "team": str(t), "points": str(p), "played": "0", "rank": str(k)}
            for name, rows in tables.items() for k, (t, p) in enumerate(sorted(rows.items(), key=lambda x: -x[1]), 1)]


@pytest.mark.parametrize(("carried", "of"), [("all", lambda p: p), ("half_up", lambda p: -(-p // 2)), ("half_down", lambda p: p // 2)])
def test_a_league_that_split_is_read_off_its_matches_and_its_last_tables(carried: sf.Carried, of: Any) -> None:
    regular = [(label, h, a, *((1, 1) if (h, a) in ((1, 2), (7, 8)) else (gh, ga))) for label, h, a, gh, ga in everybody(CLUBS, 2, "Regular Season")]
    listed = [*regular, *everybody([1, 2, 3, 4, 5, 6], 1, "Championship Round"), *everybody([7, 8, 9, 10], 2, "Relegation Round")]
    first = {c: 6 * (10 - c) for c in CLUBS} | {1: 52, 2: 49, 7: 16, 8: 13}  # a draw in each group: an odd number of points to halve
    ends = {"Championship": {c: of(first[c]) + 3 * (6 - c) for c in range(1, 7)}, "Relegation": {c: of(first[c]) + 6 * (10 - c) for c in range(7, 11)}}
    [split] = lab.splits(rows_of(listed), provider(7, ends))
    assert split.whole and split.ended == {c: c for c in CLUBS} and len(split.matches) == 15 + 12
    assert split.groups == (sf.Group(1, 6, 1, carried, goals=carried != "half_up"), sf.Group(7, 10, 2, carried, goals=carried != "half_up"))
    happened = lab.truth(split)
    assert happened[("top", 1)].tolist() == [1] + [0] * 9 and happened[("bottom", 2)].tolist() == [0] * 8 + [1, 1]
    assert lab.splits(rows_of(listed), provider(7, {"Championship": ends["Championship"]}))[0].whole is False, "a group without its last table is left out"


def title(listed: list[tuple[str, int, int, int, int]], **extra: str) -> list[lab.Knockout]:
    """A season of league 262 (Mexico): a table of ten clubs twice, and what came after it."""
    rows = rows_of([*everybody(CLUBS, 2, "Clausura"), *listed], league=262)
    rows[-1] |= extra
    return lab.knockouts(rows, [])


LIGUILLA = [("Clausura - Semi-finals", 4, 1, 0, 2), ("Clausura - Semi-finals", 1, 4, 1, 0), ("Clausura - Semi-finals", 3, 2, 1, 0), ("Clausura - Semi-finals", 2, 3, 0, 0)]


def test_a_phase_of_knock_outs_is_read_off_its_matches() -> None:
    [season] = title([*LIGUILLA, ("Clausura - Final", 3, 1, 2, 1), ("Clausura - Final", 1, 3, 2, 0)])
    assert season.rounds == (sf.Ties((1, 2, 3, 4), 2, "seeds", "better"), sf.Ties((), 2, "seeds", "extra_time")) and not season.promotion
    assert season.won == {1: 1.0, 3: 0.0} and season.begins == datetime.fromtimestamp(int(rows_of(everybody(CLUBS, 2, "Clausura"))[-1]["ko"]), UTC) + timedelta(days=1)
    [shared] = title([*LIGUILLA, ("Clausura - Final", 3, 1, 1, 0), ("Clausura - Final", 1, 3, 1, 0)])
    assert shared.won == {1: 0.5, 3: 0.5}, "level, and who won the penalties is not in the file"
    [known] = title([*LIGUILLA, ("Clausura - Final", 3, 1, 1, 0), ("Clausura - Final", 1, 3, 1, 0)], ph="3", pa="4")
    assert known.won == {1: 0.0, 3: 1.0}
    assert title([("Clausura - Final", 3, 1, 1, 0)])[0].rounds == (sf.Ties((1, 2), 1, "seeds", "extra_time"),)
    assert title([]) == [] and title([("Clausura - Play Offs", 3, 1, 1, 0), ("Clausura - Play Offs", 1, 2, 1, 0), ("Clausura - Play Offs", 2, 3, 1, 0)]) == [], "three clubs in a ring"


def test_what_is_said_of_a_finished_season_gets_closer_to_what_happened() -> None:
    rows = rows_of([*everybody(CLUBS, 2, "Clausura"), *LIGUILLA, ("Clausura - Final", 3, 1, 0, 1), ("Clausura - Final", 1, 3, 2, 0)], league=262)
    before = [r for cs, days in ((5, 400), (6, 200)) for r in rows_of(everybody(CLUBS, 2, "Apertura"), league=262, cs=cs, start=FIRST - timedelta(days=days))]
    leagues = base.Leagues([*before, *rows])
    [season] = [k for k in lab.knockouts([*before, *rows], []) if k.table.cs == 7]
    said = lab.examine_knockout(leagues, season, sims=300)
    assert [r["moment"] for r in said] == list(lab.UNTIL_THE_END)
    first, last = (r["model"][("won", 1)] for r in (said[0], said[-1]))
    assert first.sum() == pytest.approx(1) and last.sum() == pytest.approx(1) and last[0] == max(last) and not last[4:].any(), "only who finished in the first four"


def made(rng: np.random.Generator, *, seasons: int = 130, too_sure: float = 1.0, split: bool = True) -> list[dict[str, Any]]:
    """What a calculation would say of ``seasons`` finals of ten clubs; ``too_sure`` above 1 promises more than what happens."""
    lines = [("top", k) for k in lab.TOP] + [("bottom", k) for k in lab.BOTTOM] if split else [("won", 1)]
    out = []
    for t in range(seasons):
        for moment in lab.MOMENTS if split else lab.UNTIL_THE_END:
            real = {k: 1 / (1 + np.exp(-rng.normal(-1.5, 2.0, size=10))) for k in lines}
            out.append({"table": (t, "x", 1), "season": t, "league": t % 30, "moment": moment, "happened": {k: (rng.random(10) < p).astype(float) for k, p in real.items()},
                        "model": {k: 1 / (1 + np.exp(-too_sure * np.log(p / (1 - p)))) for k, p in real.items()}, "equal": {k: np.full(10, float(np.mean(p))) for k, p in real.items()},
                        **({"inside": rng.random(10) < 0.82} if split else {})})
    return out


@pytest.mark.parametrize("split", [True, False])
def test_the_rule_passes_what_comes_true_and_fails_what_promises_too_much(split: bool) -> None:
    check = lab.failures if split else lab.failures_knockout
    assert check(made(np.random.default_rng(4), split=split)) == []
    wrong = check(made(np.random.default_rng(4), split=split, too_sure=2.2))
    assert any("distance" in f or " to " in f for f in wrong)
    worse = check([r | {"model": r["equal"], "equal": r["model"]} for r in made(np.random.default_rng(4), split=split)])
    assert any("better than with every club equal" in f for f in worse)


def test_a_year_of_finals_is_a_small_sample() -> None:
    """Three failures are a no; one or two, a doubt and another year."""
    assert [lab.verdict_of("split", "2027", 20, ["x"] * n) for n in range(4)] == ["passes", "in doubt", "in doubt", "does not pass"]
    assert [lab.verdict_of("knockout", "2027-28", 40, ["x"] * n) for n in range(3)] == ["passes", "in doubt", "does not pass"]
    assert [lab.verdict_of("split", "past", 123, ["x"] * n) for n in range(2)] == ["passes", "does not pass"]
    assert lab.verdict_of("split", "2027", 14, []) == lab.verdict_of("knockout", "2027", 17, []) == "too few seasons"


def test_the_next_look_is_registered_before_any_of_its_finals_was_played() -> None:
    from fbi.competitions import review_calendar as rc
    from fbi.research import protocol as proto

    p = proto.require(lab.KEY)
    assert (p.registered_on, p.seed) == ("2026-12-31", base.SEED) and "05:00 UTC del 1-ene-2027" in p.data
    assert lab.SAMPLES["past"][1] == lab.SAMPLES["2027"][0] == base.NEXT_SINCE and p.min_sample.startswith(f"{lab.ENOUGH['split']} temporadas") and f"{lab.ENOUGH['knockout']} torneos" in p.min_sample
    [due] = [r for r in rc.read().reviews if r.id == "finales-de-2027"]
    assert due.since.isoformat() == "2028-01-15" and "15-ene-2028" in p.stopping and lab.KEY in due.read and "--sample 2027" in due.read


def test_every_league_that_is_told_was_examined_or_plays_the_same_way() -> None:
    """What is told of a title or of a promotion comes from leagues of the examination, but for the ones whose play-off was not in the matches of these years."""
    told = {league for spec in after_the_table.loaded().finals for league in spec.leagues}
    assert told - set(lab.PLAYED_AFTER) == {145, 297}, "Belgium's play-off is new in 2026/27; Thailand's second division has no season with its play-off in the file"
