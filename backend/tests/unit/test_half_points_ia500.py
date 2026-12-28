"""IA-500: a league that starts its groups with half the points of the regular season (Romania; Austria until 2025/26): the table of each
group, what breaks its ties, what can be proved of it, and what the rulebook's card says.

``tests/fixtures/competitions/283_liga_i_2025.json`` is the SuperLiga of Romania 2025/26 as production holds it (22-dic-2026): every match
of the regular season and of the two groups, and the provider's three final tables."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.competitions import card as cd
from fbi.competitions import ranking as rk
from fbi.competitions import rules as rl
from fbi.competitions import scenario_replay as sr
from fbi.competitions import scenarios as sc
from fbi.competitions import season_tables as st

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "competitions" / "283_liga_i_2025.json"
SEASON: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
TEAM = {name: int(t) for t, name in SEASON["teams"].items()}
TABLES: dict[str, list[list[int]]] = SEASON["tables"]
"""The provider's: (team, rank, played, points, goals for, goals against)."""


def answer() -> rl.Coded:
    """The rulebook of 2026/27 on the season before, whose format was the same."""
    found = rl.rules_for(283, 2026)
    assert isinstance(found, rl.Coded)
    return replace(found, season=2025, file=replace(found.file, rules=found.rules.model_copy(update={"seasons": (2025,)})))


def matches(played: int | None = None) -> list[st.Match]:
    """Every match of the season, in the order they were played; those after the first ``played``, still to play."""
    return [st.Match(2025, i, str(r), "FT" if played is None or i < played else "NS", h, a, gh if played is None or i < played else None,
                     ga if played is None or i < played else None) for i, (r, h, a, gh, ga) in enumerate(SEASON["matches"])]


def computed(key: str, **kw: Any) -> list[dict[str, Any]]:
    return st.compute(answer().rules, 2025, matches(), **kw).table(key).rows


# ── the tables ───────────────────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("key", "label"), [("season.regular", "Superliga"), ("season.play_off", "Championship Round"),
                                            ("season.play_out", "Relegation Round")])
def test_the_final_tables_of_romania_are_the_providers_place_by_place(key: str, label: str) -> None:
    ours = [[r["team"], r["position"], r["played"], r["points"], r["goals_for"], r["goals_against"]] for r in computed(key)]
    assert ours == TABLES[label]


def test_the_first_two_criteria_break_the_ties_of_the_play_out() -> None:
    rows = {r["position"]: (SEASON["teams"][str(r["team"])], r["points"], r["decided_by"]) for r in computed("season.play_out")}
    # 42 points before the split against 32: 21 and 16, neither rounded; Csíkszereda had the better goal difference of the group
    assert [rows[4], rows[5]] == [("FC Botosani", 33, "points"), ("Csikszereda", 33, "points")]
    # 32 (16), 37 (18.5: 19) and 23 (11.5: 12): the club that was not rounded up first, then the points before the split
    assert [rows[6], rows[7], rows[8]] == [("Petrolul Ploiesti", 25, "exact_points"), ("Farul Constanta", 25, "points"),
                                           ("AFC Hermannstadt", 25, "points")]


def test_a_sanction_is_taken_before_the_half() -> None:
    """CFR Cluj lost eleven points on 9-dic-2026: 53 of the regular season would be 42, and 21 to start with instead of 27."""
    cluj = TEAM["CFR 1907 Cluj"]
    before = next(r for r in computed("season.play_off") if r["team"] == cluj)
    taken = st.Decisions.model_validate({"schema": "competition-decisions/1", "league_id": 283, "season": 2025, "adjustments": [
        {"team": cluj, "points": -11, "phase": "season.regular", "source": "https://www.frf.ro/", "decided_on": "2025-12-09",
         "evidence": "Eleven points by the club licensing commission, as in the season after."}]})
    after = next(r for r in computed("season.play_off", decisions={2025: taken}) if r["team"] == cluj)
    assert (before["points"], after["points"]) == (43, 43 - 27 + 21)
    # the points of the regular season that break a tie are those of its table, the sanction counted
    ranking = rl.Ranking.model_validate({"tiebreakers": [{"criterion": "points", "matches": "earlier"}]})
    earlier = [rk.Result(1, 3, 1, 0), rk.Result(1, 4, 0, 0), rk.Result(2, 3, 1, 0)]  # 1: four points; 2: three
    kw: dict[str, Any] = {"complete": True, "teams": (1, 2), "scopes": {"earlier": earlier, "own": []}}
    assert rk.rank([], ranking, **kw).order() == [1, 2]
    assert rk.rank([], ranking, scope_adjustments={"earlier": {1: -2}}, **kw).order() == [2, 1]


def test_a_sanction_of_the_regular_season_counts_in_the_points_that_break_a_tie() -> None:
    """The Czech rule (the points won before the split first), with a club docked three of them: ten and seven, both on ten at the end."""
    group = {"schedule": "single_round_robin", "rounds": ["Group - *"], "teams": 2, "matches_per_team": 1, "key": "group", "name": "Group"}
    order = {"tiebreakers": [{"criterion": "points", "matches": "earlier"}, "goal_difference", "lots"]}
    rules = rl.CompetitionRules.model_validate({
        "schema": "competition-rules/1", "league_id": 283, "competition": "Test", "country": "Test", "version": 1, "seasons": [2025],
        "sources": [{"publisher": "Test", "title": "Test", "url": "https://example.org/", "checked_at": "2026-12-22", "applies_to": "a test"}],
        "tournaments": [{"key": "season", "name": "Season", "phases": [
            {"key": "regular", "name": "Regular", "format": "league", "rounds": ["Regular - *"], "schedule": "double_round_robin", "teams": 4,
             "ranking": {"tiebreakers": ["goal_difference", "lots"]}},
            {**group, "format": "league", "carries": ["regular"], "ranking": order, "zones": [{"kind": "champion", "from": 1, "to": 1}]}]}]})
    # 1 and 2: ten points each in the regular season, 1 with the better goals; then 1 wins the group's match
    played = [("Regular - 1", 1, 3, 5, 0), ("Regular - 2", 1, 4, 5, 0), ("Regular - 3", 3, 1, 0, 5), ("Regular - 4", 4, 1, 0, 0),
              ("Regular - 1", 2, 3, 1, 0), ("Regular - 2", 2, 4, 1, 0), ("Regular - 3", 3, 2, 0, 1), ("Regular - 4", 4, 2, 0, 0),
              ("Group - 1", 1, 2, 1, 0)]
    ms = [st.Match(2025, i, r, "FT", h, a, gh, ga) for i, (r, h, a, gh, ga) in enumerate(played)]
    docked = st.Decisions.model_validate({"schema": "competition-decisions/1", "league_id": 283, "season": 2025, "adjustments": [
        {"team": 1, "points": -3, "phase": "season.regular", "source": "https://example.org/", "decided_on": "2025-12-09",
         "evidence": "Three points for a test of the tie-breakers."}]})
    assert st.compute(rules, 2025, ms).table("season.group").order() == [1, 2], "thirteen and ten"
    table = st.compute(rules, 2025, ms, decisions={2025: docked}).table("season.group")
    assert [(r["team"], r["points"], r["decided_by"]) for r in table.rows] == [(2, 10, "points"), (1, 10, "points")]
    got = sc.evaluate(replace(answer(), file=replace(answer().file, rules=rules)), [sc.Fixture(m.fixture, m.round, m.home, m.away, m.home_goals,
                      m.away_goals) for m in ms], at=datetime(2026, 5, 1, tzinfo=UTC), include_closed=True, sanctions={"season.regular": {1: -3}})
    assert {row["team"]: (row["puesto"], row["puntos"]) for t in got["tables"] for row in t["teams"]} == {2: (1, 10), 1: (2, 10)}


def test_austria_halved_down_and_kept_the_goals() -> None:
    """Until 2025/26: 32 matches a club at the end, every goal of the season, half of the points of the first 22, an odd one rounded down."""
    base = answer().rules
    half = rl.Halved(odd="down", matches=True)
    t = base.tournaments[0]
    rules = base.model_copy(update={"tournaments": (t.model_copy(update={"phases": tuple(
        p.model_copy(update={"halved": half}) if p.halved is not None else p for p in t.phases)}),)})
    first = {r["team"]: r for r in st.compute(rules, 2025, matches()).table("season.regular").rows}
    own = {r["team"]: r for r in computed("season.play_off")}
    for r in st.compute(rules, 2025, matches()).table("season.play_off").rows:
        before, group = first[r["team"]], own[r["team"]]
        assert r["played"] == 40 and r["goals_for"] == before["goals_for"] + group["goals_for"]
        assert r["points"] == before["points"] // 2 + group["points"] - -(-before["points"] // 2)


def test_the_half_of_an_odd_number_and_what_it_leaves() -> None:
    results = [rk.Result(1, 2, 1, 0), rk.Result(1, 2, 0, 0), rk.Result(3, 2, 1, 0)]  # 1: four points; 2: one; 3: three
    assert rk.halved(results, rl.Points(), (1, 2, 3), odd="up") == ({1: 2, 2: 1, 3: 2}, {1: 0.0, 2: -0.5, 3: -0.5})
    assert rk.halved(results, rl.Points(), (1, 2, 3), odd="down") == ({1: 2, 2: 0, 3: 1}, {1: 0.0, 2: 0.5, 3: 0.5})
    assert rk.halved(results, rl.Points(), (2,), odd="up", adjustments={2: -4}) == ({2: -1}, {2: -0.5}), "a club below zero"


# ── what can be proved ───────────────────────────────────────────────────────────────────────────────────────────────────────


def _played_on(i: int) -> datetime:
    return datetime(2025, 7, 1, 18, tzinfo=UTC) + timedelta(days=i // 8)


def test_nothing_proved_of_the_groups_was_false_in_2025_26() -> None:
    """One day in three of the season, what the engine calls decided against the provider's final tables. The whole season, day by day, on
    22-dic-2026: 218 claims, none false."""
    every = [sr.Match(sc.Fixture(i, str(r), h, a, gh, ga), _played_on(i)) for i, (r, h, a, gh, ga) in enumerate(SEASON["matches"])]
    final = {label: [(row[1], row[0]) for row in rows] for label, rows in TABLES.items()}
    got = sr.replay(answer(), every, final=final, step=3)
    assert (got["false_claims"], got["flips"], got["open_after_last_match"], got["season_closed"]) == (0, 0, 0, True), got["examples"]
    assert {"season.play_off", "season.play_out"} <= set(got["tables"]) and got["claims_checked"] > 100


def test_the_engine_counts_the_half_and_waits_for_the_last_match_before_it() -> None:
    at = datetime(2026, 3, 12, tzinfo=UTC)
    whole = [sc.Fixture(i, str(r), h, a, *((gh, ga) if i < 240 else (None, None))) for i, (r, h, a, gh, ga) in enumerate(SEASON["matches"])]
    reading = sc.evaluate(answer(), whole, at=at)
    points = {row["team"]: row["puntos"] for t in reading["tables"] if t["key"] == "season.play_off" for row in t["teams"]}
    assert points[TEAM["Universitatea Craiova"]] == 30 and points[TEAM["CFR 1907 Cluj"]] == 27, "60 and 53 before the split"
    docked = sc.evaluate(answer(), whole, at=at, sanctions={"season.regular": {TEAM["CFR 1907 Cluj"]: -11}})
    assert {row["team"]: row["puntos"] for t in docked["tables"] if t["key"] == "season.play_off" for row in t["teams"]}[
        TEAM["CFR 1907 Cluj"]] == 21
    # a match of the regular season put off beyond the split: nobody knows what its clubs start with
    pending = [replace(f, home_goals=None, away_goals=None) if f.id == 239 else f for f in whole]
    waits = sc.evaluate(answer(), pending, at=at)
    assert {(s["key"], s["reason"]) for s in waits["skipped"]} >= {("season.play_off", "puntos_de_partida_abiertos"),
                                                                   ("season.play_out", "puntos_de_partida_abiertos")}


# ── the rulebook ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_half_needs_the_phase_it_is_of_and_its_criterion_needs_the_half() -> None:
    phase: dict[str, Any] = {"key": "group", "name": "Group", "format": "league", "rounds": ["G*"], "schedule": "double_round_robin",
                             "ranking": {"tiebreakers": ["goal_difference"]}}
    with pytest.raises(ValueError, match="half the points of no phase"):
        rl.Phase.model_validate({**phase, "halved": {"odd": "up", "matches": False}})
    with pytest.raises(ValueError, match="only where the points carried are halved"):
        rl.Phase.model_validate({**phase, "carries": ["regular"], "ranking": {"tiebreakers": ["exact_points", "goal_difference"]}})
    rules = answer().rules
    table = rl.Table.model_validate({"key": "final", "name": "Final table", "kind": "aggregate", "counts": ["season.*"], "metric": "points",
                                     "ranking": {"tiebreakers": ["goal_difference"]}})
    with pytest.raises(ValueError, match="start with half their points"):
        rl.CompetitionRules.model_validate({**rules.model_dump(by_alias=True), "tables": [table.model_dump(by_alias=True)]})


def test_the_card_says_that_only_half_of_the_points_count() -> None:
    summary = cd.rules_summary(answer())
    assert summary is not None
    assert {p.phase: p.halved for p in summary.phases if p.carries} == {"Play-off": "up", "Play-out": "up"}
    assert cd.HALF_WORDS["up"] == "la mitad de los puntos, redondeada hacia arriba,"
    others = [f.path for f in rl.library().files if any(p.halved is not None for _t, p in f.rules.phases())]
    assert others == ["146_super_league_women/v1.yaml", "283_liga_i/v1.yaml", "310_superliga_albania/v1.yaml"], "IA-610: and Belgium's women and Albania"
    assert date(2026, 12, 22) == answer().rules.sources[0].checked_at
