"""The cards, the yellow cards and the shots with the level of their competition, in a real database (sixth axis, IA-575,
``family-league-v2``).

The pure parts are in tests/unit/test_family_league_ia575.py. Here: one pass measures and records the week of the three counts, writes
their markets under a version and models of its own beside the ones already there, and a second one writes nothing; the level of a
recorded week moves the means of its competition alone; and the board of prices gives a reader the lines of these counts from this
version and never from the one with the week's level alone."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.services import reader_lines
from fbi.families.fit import Dispersion
from fbi.familylevel import job, league, level, own, pairs
from fbi.market import reader_lines as rl

from .knowledge_world import World
from .test_families_forecast import AT, catalogue, played, small_window, stored, upcoming, w  # noqa: F401  (the world and its fixtures)
from .test_family_own_ia567 import KEYS as SHOTS_KEYS
from .test_family_own_ia567 import shooting

pytestmark = pytest.mark.integration

BLOCK = level.block_start(AT)
CARDS, YELLOW, SHOTS = league.SPECS
KEYS = (*SHOTS_KEYS, *((f"{count}_{kind}", n, line) for count in ("CARDS", "YELLOW") for kind, n, line in (
    ("OU", 2, True), ("OU_HOME", 2, True), ("OU_AWAY", 2, True), ("1X2", 3, False), ("DC", 3, False))))


def league_pass(db: psycopg.Connection[Any], ids: list[int], at: Any = AT) -> job.PassReport:
    return own.run_pass(db, now=at, code_version="test", commit=False, fixture_ids=ids, specs=league.SPECS, edition=league.EDITION)


def test_one_pass_states_the_three_counts_beside_the_others_and_a_second_one_nothing(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    shooting(w)
    fid = upcoming(w)
    own.run_pass(db, now=AT, code_version="test", commit=False, fixture_ids=[fid])
    alone = stored(db, fid, own.VERSION)
    report = league_pass(db, [fid])
    assert report.version == league.VERSION and not report.failed and set(report.specs) == set(league.COUNTS)
    shots = report.specs["shots_ft"]
    assert shots.measured and shots.markets_written == 42 and len(shots.leagues) == 1, report.summary()
    rows = stored(db, fid, league.VERSION)
    assert {(r[5], r[8]) for r in rows if r[5] == "SHOTS"} == {("SHOTS", "family-shots_ft-league")}
    assert Counter(r[0] for r in rows if r[5] == "SHOTS") == Counter(r[0] for r in alone if r[5] == "SHOTS"), "the same markets, under another name"
    assert stored(db, fid, own.VERSION) == alone, "and the ones of the owner's sheet are not touched"
    (kept,) = db.execute("SELECT v.hyperparameters FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id "
                         "WHERE r.name = 'family-shots_ft-league'").fetchall()
    assert kept[0]["own_version"] == league.VERSION and len(kept[0]["leagues"]) == 1 and kept[0]["league_hold"] == 60.0
    (described,) = db.execute("SELECT description FROM models.model_registry WHERE name = 'family-shots_ft-league'").fetchall()
    assert described[0].startswith("Shots | Stated with the mean of each side multiplied by") and "IA-575, IA-580, family-league-v2" in described[0]
    assert "pair_slope" not in kept[0], "the past meetings say nothing of the shots"
    again = league_pass(db, [fid], AT + timedelta(hours=1))
    assert again.rows_written == 0 and not again.specs["shots_ft"].measured and stored(db, fid, league.VERSION) == rows


def test_the_level_of_a_competition_moves_the_cards_of_its_matches_and_a_reader_gets_them_from_here(
        db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    catalogue(db, KEYS)
    played(w)
    fid = upcoming(w)
    ((competition,),) = db.execute("SELECT cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id "
                                   "WHERE f.id = %s", (fid,)).fetchall()
    for spec in league.SPECS:
        flat = level.WeekLevel(BLOCK, {spec.measures[0]: level.Factor(1.0, 1.0, 1500)})
        own.record(db, spec, own.Week(flat, Dispersion(0.0, 0.0, 0.0), 5000, {int(competition): level.League(1.2, 60, 1.6), 987_654: level.League(0.5, 60, 0.2)}),
                   code_version="test", edition=league.EDITION)
    report = league_pass(db, [fid])
    assert not report.failed and not report.specs["cards_lines_ft"].measured, report.summary()
    ((cards, version),) = db.execute("SELECT v.hyperparameters, v.version FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id "
                                     "WHERE r.name = 'family-cards_lines_ft-league'").fetchall()
    assert cards["pair_slope"] == pairs.SLOPE["cards_lines_ft"] and ",pairs=0.18@" in version, "the cards say they were stated with the past meetings"
    loaded, targets = own.history_of(db, CARDS, AT), own.targets_of(db, [fid])
    (plain,) = own.stated(CARDS, loaded, targets, at=AT, week=level.WeekLevel(BLOCK, {}), dispersion=Dispersion(0.0, 0.0, 0.0),
                          available=frozenset({"CARDS_OU"}), report=job.SpecReport(), referees=job.referees_of(db, [fid], AT))
    said = {(r[0], r[1], r[2]): float(r[3]) for r in stored(db, fid, league.VERSION)}
    before = {(m.market_key, Decimal(str(m.line)), s): p for m in plain.markets for s, p in m.outcomes}
    overs = [k for k in before if k[2] == "Over"]
    assert overs and all(said[k] >= before[k] - 1e-6 for k in overs) and max(said[k] - before[k] for k in overs) > 0.03, "a fifth more cards"
    met = pairs.Meetings(loaded["cards_lines_ft"], at=AT)
    k = met.factor("cards_lines_ft", w.team[0], w.team[1], 1.2 * (plain.mean_home + plain.mean_away))
    (both,) = own.stated(CARDS, loaded, targets, at=AT, week=level.WeekLevel(BLOCK, {}), dispersion=Dispersion(0.0, 0.0, 0.0), available=frozenset({"CARDS_OU"}),
                         report=job.SpecReport(), referees=job.referees_of(db, [fid], AT), leagues={int(competition): level.League(1.2, 60, 1.6)}, meetings=met)
    assert k != 1.0 and both.mean_home == pytest.approx(plain.mean_home * 1.2 * k)
    assert {(m.market_key, Decimal(str(m.line)), s): round(p, 6) for m in both.markets for s, p in m.outcomes} == {
        key: pytest.approx(p, abs=1e-6) for key, p in said.items() if key[0] == "CARDS_OU"}, "what is stored is that: the league and the past meetings"

    class Open(rl.Gate):
        def allows(self, unit: str, line: Decimal) -> bool:
            return True

    found = reader_lines.read(db, fid, at=AT + timedelta(hours=1), stated=[], gate=Open())
    assert found is not None
    line = next(k[1] for k in sorted(overs) if 0.2 < said[k] < 0.8)
    told = found.figure("CARDS_OU", "Over", line)
    assert told is not None and told.p == pytest.approx(said[("CARDS_OU", line, "Over")], abs=1e-6)
    other = upcoming(w, home=2, away=3, when=timedelta(days=2))
    own.run_pass(db, now=AT, code_version="test", commit=False, fixture_ids=[other])
    nothing = reader_lines.read(db, other, at=AT + timedelta(hours=1), stated=[], gate=Open())
    assert nothing is not None and nothing.figure("SHOTS_OU", "Over", Decimal("25.5")) is None, (
        "the shots with the week's level alone are the owner's sheet's: a reader's were measured with the competition's in")
