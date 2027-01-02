"""How a season ends (IA-696): the shares of every zone and of every place add up, they are the ones of the same seasons the reading kept, what
each result of the next match leaves is a part of the whole, a share is not a proof, a table nobody examined has no figure and says why, and the
examination that stands behind them is the one of the protocol."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest

from fbi.competitions import after_the_table
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_outlook as so
from fbi.competitions import season_strengths as ss
from tests.unit.test_scenarios_v2_ia082 import AT, coded, fixtures, make_rules, round_robin

CLUBS = list(range(1, 11))
ZONES: list[dict[str, Any]] = [{"kind": "champion", "from": 1, "to": 1}, {"kind": "continental", "from": 1, "to": 3, "conditional": True},
                               {"kind": "relegation", "last": 2}]
SIMS = 3000


def season(played: int, *, clubs: list[int] = CLUBS, **rules: Any) -> tuple[list[sc.TableRead], dict[str, Any], dict[int, datetime]]:
    """A league of ten in which the lower the number the better the club, cut after ``played`` matches, and its matches left played out."""
    rng = np.random.default_rng(1)
    pairs = round_robin(clubs)
    rng.shuffle(pairs)
    results = {i: (int(rng.poisson(1.9 - 0.12 * h + 0.08 * a)), int(rng.poisson(1.5 - 0.1 * a + 0.05 * h))) for i, (h, a) in enumerate(pairs)}
    fx = fixtures([(int(h), int(a)) for h, a in pairs], {i: r for i, r in results.items() if i < played})
    kickoffs = {f.id: AT + timedelta(days=f.id - played, hours=-1) for f in fx}
    drawn = {}
    for f in fx:
        if not f.played:
            drawn[f.id] = (rng.poisson(max(1.9 - 0.12 * f.home + 0.08 * f.away, 0.2), SIMS), rng.poisson(max(1.5 - 0.1 * f.away + 0.05 * f.home, 0.2), SIMS))
    reads: list[sc.TableRead] = []
    reading = sc.evaluate(coded(make_rules(len(clubs), ZONES, **rules)), fx, at=AT, drawn=drawn, sims=SIMS, each=reads.append)
    return reads, reading, kickoffs


def test_a_table_that_is_over_stays_with_what_it_decided() -> None:
    reads, reading, kickoffs = season(90)
    [table] = so.content_of(reads, reading["skipped"], kickoffs)["tables"]
    assert (table["played"], table["left"], table["has_split"]) == (90, 0, False) and [t["place"] for t in table["teams"]] == list(range(1, 11))
    for t in table["teams"]:
        assert t["places"][t["place"] - 1] == 1 and sum(t["places"]) == 1 and t["next"] is None
        assert t["zones"] == [float(t["place"] == 1), float(t["place"] <= 3), float(t["place"] >= 9)]
        assert t["decided"] == ["in" if z else "out" for z in t["zones"]]


def test_a_tie_that_no_criterion_breaks_is_shared() -> None:
    """Every match goalless: ten clubs level on everything, and the last criterion is the lots."""
    fx = [replace(f, home_goals=0, away_goals=0) for f in fixtures(round_robin(CLUBS), {})]
    reads: list[sc.TableRead] = []
    sc.evaluate(coded(make_rules(10, ZONES)), fx, at=AT, each=reads.append)
    [table] = so.content_of(reads, [], {f.id: AT for f in fx})["tables"]
    assert all(t["zones"][0] == pytest.approx(0.1, abs=0.04) and t["decided"][0] is None for t in table["teams"])
    assert sum(t["zones"][0] for t in table["teams"]) == pytest.approx(1)


@pytest.mark.parametrize("played", [0, 45, 84])
def test_the_shares_add_up_and_are_the_ones_of_the_reading(played: int) -> None:
    reads, reading, kickoffs = season(played)
    content = so.content_of(reads, reading["skipped"], kickoffs)
    [table] = content["tables"]
    assert content["without"] == [] and (table["played"], table["left"], table["size"]) == (played, 90 - played, 10)
    assert [(z["kind"], z["first"], z["last"], z["conditional"], z["by"]) for z in table["zones"]] == [
        ("champion", 1, 1, False, "table"), ("continental", 1, 3, True, "table"), ("relegation", 9, 10, False, "table")]
    assert [t["place"] is None for t in table["teams"]] == [played == 0] * 10, "before the first match nobody has a place"
    places = np.array([t["places"] for t in table["teams"]])
    assert np.allclose(places.sum(axis=1), 1, atol=0.002) and np.allclose(places.sum(axis=0), 1, atol=0.002)
    shares = np.array([t["zones"] for t in table["teams"]])
    assert np.allclose(shares.sum(axis=0), [1, 3, 2], atol=0.002)
    told = {row["team"]: {o["objetivo"]: o["probabilidad"] for o in row["objetivos"]} for row in reading["tables"][0]["teams"]}
    for t in table["teams"]:
        assert t["zones"][0] == pytest.approx(told[t["team"]]["titulo"], abs=1e-4)
        assert t["zones"][2] == pytest.approx(1 - told[t["team"]]["evitar_descenso"], abs=1e-4)
        assert t["points"] <= t["ends_with"]["low"] <= t["ends_with"]["mid"] <= t["ends_with"]["high"] <= t["points"] + 3 * t["left"]


def test_what_each_result_of_the_next_match_leaves_is_a_part_of_the_whole() -> None:
    reads, reading, kickoffs = season(45)
    [table] = so.content_of(reads, reading["skipped"], kickoffs)["tables"]
    sim, left = reads[0].sim, sorted((f for f in reads[0].spec.fixtures if not f.played), key=lambda f: kickoffs[f.id])
    better = 0
    for t in table["teams"]:
        nearest = next(f for f in left if t["team"] in (f.home, f.away))
        assert (t["next"]["fixture"], t["next"]["home"]) == (nearest.id, nearest.home == t["team"])
        home = t["next"]["home"]
        share = {"win": float(np.mean(sim.outcomes[nearest.id] == (0 if home else 2))), "draw": float(np.mean(sim.outcomes[nearest.id] == 1)),
                 "loss": float(np.mean(sim.outcomes[nearest.id] == (2 if home else 0)))}
        for z in range(3):
            assert sum(share[k] * t["next"][k][z] for k in so.RESULTS) == pytest.approx(t["zones"][z], abs=0.002)
        better += t["next"]["win"][0] >= t["next"]["loss"][0]
    assert better >= 9, "to win the next match does not take anybody away from the title"


def test_a_result_that_almost_never_happens_says_nothing() -> None:
    reads, _, kickoffs = season(84)
    read = reads[0]
    nearest = min((f for f in read.spec.fixtures if not f.played), key=lambda f: kickoffs[f.id])
    read.sim.outcomes[nearest.id][:] = 0
    read.sim.outcomes[nearest.id][: so.ENOUGH - 1] = 2
    rows = {t["team"]: t["next"] for t in so.of_table(read, kickoffs)["teams"]}
    assert rows[nearest.home]["loss"] is None and rows[nearest.home]["draw"] is None and rows[nearest.home]["win"] is not None
    assert rows[nearest.away]["win"] is None and rows[nearest.away]["loss"] is not None


def test_a_share_is_not_a_proof() -> None:
    """In every season played out and proved are two things: with six matches left most is decided in the seasons and not all of it is proved."""
    reads, reading, kickoffs = season(84)
    [table] = so.content_of(reads, reading["skipped"], kickoffs)["tables"]
    certain = 0
    for t in table["teams"]:
        for share, decided in zip(t["zones"], t["decided"], strict=True):
            assert (decided != "in" or share == 1.0) and (decided != "out" or share == 0.0)
            certain += decided is not None
    assert 0 < certain < 30
    early, r, k = season(0)
    assert all(d is None for t in so.content_of(early, r["skipped"], k)["tables"][0]["teams"] for d in t["decided"])


def test_a_table_nobody_examined_has_no_figure_and_says_why() -> None:
    small, reading, kickoffs = season(10, clubs=CLUBS[:6])
    content = so.content_of(small, reading["skipped"], kickoffs)
    assert content["tables"] == [] and [(w["key"], w["reason"]) for w in content["without"]] == [("season.league", "sin_medir")]
    [read], _, _ = season(45)
    assert so.why_not(read) is None
    assert so.why_not(replace(read, sim=sc.Simulation("calendario_incompleto"))) == "calendario_incompleto"
    whole = read.spec
    assert whole.matches_per_team is None and so.why_not(replace(read, spec=replace(whole, fixtures=whole.fixtures[1:]))) == "calendario_incompleto", "listed, not whole"
    assert so.why_not(replace(read, sim=sc.Simulation("desactivada"))) == so.why_not(replace(read, sim=sc.Simulation("sin_modelo"))) == "sin_historia"
    skipped = [{"key": "season.groups", "name": "Groups", "reason": "grupos_no_identificados"}]
    assert so.content_of([], skipped, {})["without"] == [{"key": "season.groups", "name": "Groups", "group": None, "reason": "sin_medir"}]


def test_a_match_for_the_title_between_two_level_clubs_is_not_a_zone() -> None:
    """Italy: «only when exactly two clubs are level on points for 1st». To finish first or second is not to play it."""
    zones = [{"kind": "champion", "from": 1, "to": 1}, {"kind": "title_playoff", "from": 1, "to": 2, "conditional": True},
             {"kind": "relegation_playoff", "from": 8, "to": 9, "conditional": True}, {"kind": "relegation", "last": 2}]
    [(_, phase)] = make_rules(10, zones).phases()
    assert [after_the_table.of_a_tie(z) for z in phase.zones] == [False, True, True, False]
    [(_, other)] = make_rules(10, [{"kind": "relegation_playoff", "from": 8, "to": 8, "target": "against the third of the division below"}]).phases()
    assert not after_the_table.of_a_tie(other.zones[0])


@pytest.mark.parametrize("legs", [1, 2])
def test_a_league_whose_calendar_is_not_whole_is_played_out_when_the_pairs_left_are_certain(legs: int) -> None:
    """Everybody meets everybody: with half the matches on the calendar, who plays the others follows. What is proved does not use them."""
    clubs = list(range(1, 13))
    pairs = round_robin(clubs, legs=legs)
    np.random.default_rng(2).shuffle(pairs)
    listed = len(pairs) // 2
    fx = fixtures([(int(h), int(a)) for h, a in pairs[:listed]], {i: (i % 3, i % 2) for i in range(20)})
    rules = make_rules(12, ZONES, schedule="double_round_robin" if legs == 2 else "single_round_robin", matches_per_team=legs * 11)
    wanted = sc.to_simulate(coded(rules), fx)
    below = {i: m for i, m in wanted.items() if i < 0}
    assert len(wanted) == len(pairs) - 20 and len(below) == len(pairs) - listed
    assert {m.venue for m in below.values()} == {legs == 2}
    missing = {(m.fixture.home, m.fixture.away) for m in below.values()}
    assert missing == ({(int(h), int(a)) for h, a in pairs[listed:]} if legs == 2 else {(min(p), max(p)) for p in pairs[listed:]})
    kickoffs = {f.id: AT + timedelta(days=f.id - 21) for f in fx}
    left = store.matches_left(wanted, kickoffs, at=AT)
    last = max(kickoffs.values())
    assert all(m.neutral == (m.fixture_id < 0 and legs == 1) for m in left) and all(m.kickoff_at > last for m in left if m.fixture_id < 0)
    rng = np.random.default_rng(3)
    drawn = {i: (rng.poisson(1.5, 400), rng.poisson(1.2, 400)) for i in wanted}
    reads: list[sc.TableRead] = []
    reading = sc.evaluate(coded(rules), fx, at=AT, drawn=drawn, sims=400, each=reads.append)
    [table] = so.content_of(reads, reading["skipped"], kickoffs)["tables"]
    assert table["left"] == len(wanted) and all(t["played"] + t["left"] == legs * 11 for t in table["teams"])
    assert all(d is None for t in table["teams"] for d in t["decided"])
    assert sc.off_calendar(reads[0].spec, sc.Board({}, (), (), {}, rules.points)) == (), "a whole calendar has nothing missing"


def test_a_calendar_that_says_something_else_is_not_completed() -> None:
    """A pair that meets twice in a league of one round (a derby round), or a regulation with more matches than the rounds give: not told."""
    clubs = list(range(1, 11))
    single = make_rules(10, ZONES, schedule="single_round_robin", matches_per_team=9)
    twice = [(1, 2), (2, 1), (3, 4)]
    assert sc.to_simulate(coded(single), fixtures([*twice, *((h, a) for h, a in round_robin(clubs, legs=1)[5:20])], {})) == {}
    derby = make_rules(10, ZONES, schedule="single_round_robin", matches_per_team=10)
    assert sc.to_simulate(coded(derby), fixtures(round_robin(clubs, legs=1)[:20], {})) == {}


def test_a_season_gone_by_is_worked_out_at_the_end_of_each_run_of_match_days() -> None:
    """Friday to Monday is one; a Wednesday is another; with football every day, one a week. And the eve of the first match."""
    def night(day: int) -> datetime:
        return datetime(2026, 8, day, 1, tzinfo=UTC)  # eight in the evening of the day before, in Bogotá

    friday = [night(d) for d in (15, 16, 17, 18)]
    got = so.moments([*friday, night(20), night(25)], until=datetime(2026, 8, 30, tzinfo=UTC))
    assert [m.astimezone(so.BOGOTA).strftime("%d %H:%M") for m in got] == ["13 23:59", "17 23:59", "19 23:59", "24 23:59"]
    every = so.moments([night(d) for d in range(2, 30)], until=datetime(2026, 8, 30, tzinfo=UTC))
    days = [m.astimezone(so.BOGOTA).day for m in every]
    assert days == [31, 7, 14, 21, 28]
    assert so.moments([], until=AT) == [] and so.moments([AT + timedelta(days=1)], until=AT) == []
    assert all(m < AT for m in so.moments([AT - timedelta(hours=5)], until=AT)), "today is the reading's own"


def test_the_examination_is_kept_band_by_band() -> None:
    record = so.record()
    assert (record["protocol"], record["model"], record["tables"], record["leagues"]) == ("SA-IA696-TEMPORADA", ss.VERSION, 292, 141)
    assert (record["sample"], record["verdict"], record["failures"]) == ("both", "passes", []), "as scripts.lab_season_outlook writes it"
    assert set(record["bands"]) == {"champion", "top", "bottom"}
    for bands in record["bands"].values():
        assert [(b["from"], b["to"]) for b in bands] == [(x, x + 10) for x in range(0, 100, 10)]
        for b in bands:
            assert b["from"] <= b["said"] <= b["to"] and b["cases"] > 100
            assert abs(b["said"] - b["happened"]) <= 5, "what it says comes true"
    assert all(76 <= share <= 92 for share in record["points_inside"].values())
