"""IA-492 to IA-495 (the owner's first axis, 21-dic-2026): the criteria the regulations use while a season is played, the tables of a league
phase and of each group, the check of a rulebook against the provider's own table, the official order of level clubs a reader gets, the
seasons the provider opens and the readings with a date."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from fbi.competitions import card as cd
from fbi.competitions import ranking as rk
from fbi.competitions import review_calendar as rc
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_tables as st
from fbi.competitions import season_watch as sw
from fbi.competitions import sheet as sh
from fbi.competitions import standing_order as so
from fbi.competitions import table_check as tc
from fbi.competitions.confederation import continent

A, B, C, D = 1, 2, 3, 4
R = rk.Result


def order(results: list[rk.Result], ranking: dict[str, Any], **kw: Any) -> list[int]:
    kw.setdefault("complete", False)
    return rk.rank(results, rl.Ranking.model_validate(ranking), legs=2, **kw).order()


# ── the criteria of a season being played (IA-492) ───────────────────────────────────────────────────────────────────────────


def test_of_two_clubs_level_on_points_the_one_that_dropped_fewer_goes_first() -> None:
    # A: 2 played, 4 points (2 dropped); B: 3 played, 4 points (5 dropped) and a far better goal difference
    results = [R(A, C, 1, 0), R(D, A, 0, 0), R(B, C, 9, 0), R(B, D, 0, 0), R(C, B, 1, 0)]
    assert order(results, {"tiebreakers": ["goal_difference"], "in_progress": ["points_lost_fewer", "goal_difference"]})[:2] == [A, B]
    assert order(results, {"tiebreakers": ["goal_difference"]}) [:2] == [B, A], "the final list does not know it"
    # a sanction takes points away; it does not drop them on the pitch
    table = rk.rank(results, rl.Ranking.model_validate({"tiebreakers": ["points_lost_fewer"]}), complete=False, adjustments={A: -3, B: -3})
    assert table.order().index(A) < table.order().index(B)


def test_only_one_head_to_head_criterion_waits_in_portugal() -> None:
    ranking = {"tiebreakers": ["h2h_points", {"criterion": "h2h_goal_difference", "when": "h2h_complete"}, "goal_difference"]}
    drew = [R(A, B, 1, 1), R(A, C, 5, 0), R(B, C, 1, 0)]
    assert order(drew, ranking)[:2] == [A, B], "level between them: the whole table's goal difference"
    lost = [R(A, B, 0, 1), R(A, C, 9, 0), R(D, B, 1, 0), R(D, C, 1, 0)]
    assert order(lost, ranking) == [D, B, A, C], "the points between them count from the first match"
    both = [R(A, B, 2, 0), R(B, A, 1, 0), R(A, C, 0, 9), R(B, C, 0, 0), R(D, A, 0, 1)]  # one win each; A by the goals between them
    assert [t for t in order(both, ranking) if t in (A, B)] == [A, B]


def test_russia_leaves_the_head_to_head_out_while_a_pair_has_played_more_than_another() -> None:
    ranking = {"tiebreakers": ["h2h_points", "h2h_wins", "goal_difference"], "h2h": {"requires_equal_played": True}}
    # A, B and C on 6 points, one match each pair: A won both, B beat C; C has by far the best goal difference
    once = [R(A, B, 1, 0), R(A, C, 1, 0), R(B, C, 1, 0), R(B, D, 1, 0), R(C, D, 9, 0), R(D, C, 0, 9)]
    assert order(once, ranking) == [A, B, C, D]
    # on 7 points with A and B having met twice and the others once: the goal difference, whatever they did among themselves
    twice = [R(A, B, 1, 0), R(B, A, 0, 0), R(B, C, 4, 0), R(A, C, 0, 0), R(A, D, 0, 0), R(D, A, 0, 0), R(B, D, 1, 0), R(C, D, 9, 0), R(D, C, 0, 9)]
    assert order(twice, ranking) == [C, B, A, D]
    assert order(twice, {"tiebreakers": ranking["tiebreakers"]}) == [A, B, C, D], "without the condition, by the matches between them"


def test_the_head_to_head_waits_for_both_matches_in_spain_italy_and_turkey() -> None:
    for league in (140, 141, 135, 139, 203, 204):
        answer = rl.rules_for(league, 2026)
        assert isinstance(answer, rl.Coded)
        ranking = next(p.ranking for _t, p in answer.rules.phases() if p.ranking is not None)
        one = [R(A, B, 1, 0), R(B, C, 9, 0), R(A, C, 0, 0), R(D, A, 1, 0), R(D, C, 3, 0), R(B, D, 0, 0)]
        table = rk.rank(one, ranking, complete=False, legs=2)
        assert table.place_of(A).row.points == table.place_of(B).row.points == 4
        assert table.order().index(B) < table.order().index(A), f"{league}: B by goal difference though A won the match between them"
        both = [*one, R(B, A, 0, 0), R(C, A, 0, 0), R(C, B, 0, 0)]
        final = rk.rank(both, ranking, complete=False, legs=2)
        assert final.place_of(A).row.points == final.place_of(B).row.points + 0 and final.order().index(A) < final.order().index(B), league


# ── the tables of a league phase and of each group ───────────────────────────────────────────────────────────────────────────


def match(fixture: int, label: str, home: int, away: int, goals: tuple[int, int] | None = (1, 0), season: int = 2026, status: str = "FT") -> st.Match:
    return st.Match(season=season, fixture=fixture, round=label, status=status if goals is not None else "NS", home=home, away=away,
                    home_goals=None if goals is None else goals[0], away_goals=None if goals is None else goals[1])


def rules_of(league: int, season: int) -> rl.CompetitionRules:
    answer = rl.rules_for(league, season)
    assert isinstance(answer, rl.Coded), (league, season)
    return answer.rules


def test_the_league_phase_of_the_champions_league_has_its_table() -> None:
    ms = [match(1, "League Stage - 1", 10, 11, (3, 0)), match(2, "League Stage - 1", 12, 13, (1, 0))]
    reading = st.compute(rules_of(2, 2026), 2026, ms)
    assert [t.key for t in reading.phases] == ["season.league_phase"] and reading.phases[0].order()[:2] == [10, 12]


def libertadores(goals: dict[tuple[int, int], tuple[int, int]]) -> list[st.Match]:
    out, fixture = [], 0
    for g in range(8):
        clubs = [100 * g + n for n in (1, 2, 3, 4)]
        for h in clubs:
            for a in clubs:
                if h != a:
                    fixture += 1
                    out.append(match(fixture, "Group Stage - 1", h, a, goals.get((h, a), (1, 0) if h < a else (0, 1)), season=2027))
    return out


def test_every_group_of_the_libertadores_has_its_table_and_the_head_to_head_decides() -> None:
    rules = rules_of(13, 2027)
    # 1 and 2 end level: each beats 3 and 4 twice, and one match each between them, the second by more goals
    ms = libertadores({(1, 2): (1, 0), (2, 1): (3, 0)})
    reading = st.compute(rules, 2027, ms)
    groups = [t for t in reading.phases if t.key.startswith("season.group_stage")]
    assert len(groups) == 8 and all(len(t.rows) == 4 for t in groups), "eight groups, told by who plays whom"
    first = next(t for t in groups if 1 in t.order())
    assert first.order() == [2, 1, 3, 4] and first.rows[0]["decided_by"] == "h2h_goal_difference"
    named = st.compute(rules, 2027, ms, compositions={f"Group {i}": [100 * i + n for n in (1, 2, 3, 4)] for i in range(8)})
    assert {t.key for t in named.phases} >= {"season.group_stage:Group 0", "season.group_stage:Group 7"}


def test_a_group_nobody_can_tell_gives_no_table() -> None:
    phase = rules_of(13, 2027).phase("season.group_stage")[1]
    assert st.groups_of(phase, [match(1, "Group Stage - 1", 1, 2, season=2027)]) == {}, "one pairing is not a group of four"


def test_the_final_table_of_serbia_breaks_ties_by_the_preliminary_phase() -> None:
    rules = rules_of(286, 2026)
    ms = [match(1, "Regular Season - 1", 1, 3, (4, 0)), match(2, "Regular Season - 1", 2, 4, (1, 0))]
    reading = st.compute(rules, 2026, ms)
    assert reading.table("season.preliminary").order()[:2] == [1, 2] == reading.table("final").order()[:2]
    level = st.compute(rules, 2026, [match(1, "Regular Season - 1", 1, 3, (1, 0)), match(2, "Regular Season - 1", 2, 4, (1, 0))])
    assert level.table("final").rows[0]["shared_with"] == [2], "level in the first phase: level in the last"


def test_a_sanction_counts_in_the_tables_that_add_its_phase_up() -> None:
    rules = rules_of(179, 2026)
    ms = [match(1, "Regular Season - 1", 1, 2, (1, 0)), match(2, "Regular Season - 1", 3, 4, (1, 0))]
    phase = st.compute(rules, 2026, ms).phases[0].key
    decisions = {2026: st.Decisions.model_validate({
        "schema": "competition-decisions/1", "league_id": 179, "season": 2026, "adjustments": [{
            "team": 1, "points": -2, "phase": phase, "source": "https://example.org/x", "decided_on": "2026-10-01",
            "evidence": "a decision of the disciplinary body, read on its page"}]})}
    reading = st.compute(rules, 2026, ms, decisions=decisions)
    assert {r["team"]: r["points"] for r in reading.table("final").rows}[1] == 1


def test_the_decisions_files_of_ia492_hold() -> None:
    for league, team, points in ((204, 6342, -2), (383, 6181, -9), (44, 15409, -3)):
        found = st.load_decisions(league)[2026].adjustments
        assert {a.team for a in found} == {team} and sum(a.points for a in found) == points
        assert isinstance(rl.rules_for(league, 2026), rl.Coded)


def test_the_repechaje_of_the_primera_b_does_not_count_and_its_final_does() -> None:
    """IA-492: the provider files the final of tournament II as «Final» and the Repechaje as «Clausura - Final»; the year's table counted
    the second and left the first out."""
    rules = rules_of(240, 2026)
    assert rules.version == 2
    ms = [match(1, "Clausura - 1", 1460, 1461, (0, 0)), match(2, "Clausura - 1", 1459, 1129, (0, 0)),
          match(3, "Final", 1460, 1461, (0, 2)), match(4, "Final", 1461, 1460, (1, 1)),
          match(5, "Clausura - Final", 1129, 1459, (1, 0)), match(6, "Clausura - Final", 1459, 1129, (2, 0))]
    reading = st.compute(rules, 2026, ms)
    points = {r["team"]: (r["points"], r["played"]) for r in reading.table("reclasificacion").rows}
    assert points == {1461: (5, 3), 1460: (2, 3), 1459: (1, 1), 1129: (1, 1)}
    assert reading.champions["torneo_ii"]["team"] == 1461 and reading.champions["ascenso"]["team"] == 1459


# ── a league that splits, and what decides its title (IA-492) ────────────────────────────────────────────────────────────────


def scotland(*, split: bool = True) -> list[st.Match]:
    """Twelve clubs, each beating every one below it in the first 33 matches; then, in the split, club 7 wins all its matches and club 6
    loses all of its own: 60 points to 54, and still 7th and 6th."""
    out: list[st.Match] = []

    def add(label: str, home: int, away: int) -> None:
        winner = min(home, away)
        if label.startswith("Championship"):
            winner = home + away - 6 if 6 in (home, away) else winner
        elif label.startswith("Relegation"):
            winner = 7 if 7 in (home, away) else winner
        out.append(match(len(out) + 1, label, home, away, (1, 0) if winner == home else (0, 1)))

    for n in range(3):
        for h in range(1, 13):
            for a in range(h + 1, 13):
                add(f"Regular Season - {n + 1}", h, a)
    if split:
        for h in range(1, 13):
            for a in range(h + 1, 13):
                if (h <= 6) == (a <= 6):
                    add("Championship Group - 34" if h <= 6 else "Relegation Group - 34", h, a)
    return out


def test_after_the_split_each_half_is_ranked_on_the_whole_season_and_keeps_its_places() -> None:
    rules = rules_of(179, 2026)
    assert rules.version == 2
    reading = st.compute(rules, 2026, scotland())
    halves = [t for t in reading.phases if t.key.startswith("season.split")]
    assert [(t.rows[0]["played"], len(t.rows)) for t in halves] == [(38, 6), (38, 6)], "33 matches carried and five of its own"
    final = reading.table("final")
    points = {r["team"]: r["points"] for r in final.rows}
    assert points[7] == 60 > points[6] == 54 and final.order() == list(range(1, 13)), "6 keeps the 6th place and 7 the 7th (C16)"
    assert final.complete and [(z["kind"], z["teams"], z["state"]) for z in final.zones] == [
        ("champion", [1], "definitivo"), ("relegation_playoff", [11], "definitivo"), ("relegation", [12], "definitivo")]
    assert reading.champions["season"] == {"team": 1, "decided_by": "table", "reason": None}
    before = st.compute(rules, 2026, scotland(split=False))
    assert before.table("final").order() == list(range(1, 13)) and not before.table("final").complete
    assert before.champions["season"]["team"] is None


def test_the_winner_of_a_relegation_play_off_is_not_the_champion() -> None:
    ties = [match(901, "Final", 11, 40, (0, 2)), match(902, "Final", 40, 11, (1, 0))]
    assert st.compute(rules_of(179, 2026), 2026, [*scotland(), *ties]).champions["season"]["team"] == 1
    germany = st.compute(rules_of(78, 2026), 2026, [match(1, "Regular Season - 1", A, B), *ties])
    assert germany.champions["season"]["team"] is None and "league" in germany.champions["season"]["reason"]
    mls = st.compute(rules_of(253, 2026), 2026, [match(1, "Regular Season - 1", A, B), match(2, "Final", A, B, (2, 0))])
    assert "not decided" not in str(mls.champions), "the MLS title is its last match, whoever won the Supporters' Shield"


def test_a_sanction_of_the_regular_season_goes_with_the_club_into_its_group() -> None:
    decisions = {2026: st.Decisions.model_validate({
        "schema": "competition-decisions/1", "league_id": 179, "season": 2026, "adjustments": [{
            "team": 8, "points": -60, "phase": "season.first_stage", "source": "https://example.org/x", "decided_on": "2026-10-01",
            "evidence": "a decision of the disciplinary body, read on its page"}]})}
    reading = st.compute(rules_of(179, 2026), 2026, scotland(), decisions=decisions)
    low = next(t for t in reading.phases if t.key.startswith("season.split") and 8 in t.order())
    assert low.order()[-1] == 8 and next(r["points"] for r in low.rows if r["team"] == 8) == 36 + 12 - 60
    assert reading.table("final").order()[-1] == 8


def test_a_criterion_can_count_only_the_matches_before_the_split_or_only_those_after() -> None:
    first = [R(A, B, 1, 0), R(A, C, 0, 1), R(B, C, 5, 0)]
    after = [R(B, A, 1, 0), R(C, A, 0, 1), R(C, B, 1, 0)]
    scopes = {"earlier": first, "own": after}

    def ranked(*tiebreakers: Any) -> list[int]:
        ranking = rl.Ranking.model_validate({"tiebreakers": list(tiebreakers)})
        return rk.rank([*first, *after], ranking, complete=True, members=[A, B, C], scopes=scopes).order()

    assert {r.points for r in rk.rows_of([*first, *after], rk.THREE_ONE_ZERO).values()} == {6}
    assert ranked("goal_difference") == [B, A, C], "over the six matches: B +4, A 0, C -4"
    assert ranked({"criterion": "points", "matches": "earlier"}, {"criterion": "wins", "matches": "own"}, "goal_difference") == [B, A, C], (
        "one win each before and after: the third criterion")
    assert ranked({"criterion": "goals_for", "matches": "own"}, {"criterion": "goals_for", "matches": "earlier"}) == [B, A, C]
    later = [R(B, A, 1, 0), R(C, A, 0, 1), R(C, B, 3, 0)]
    assert rk.rank([*first, *later], rl.Ranking.model_validate({"tiebreakers": [{"criterion": "goal_difference", "matches": "own"}]}), complete=True,
                   members=[A, B, C], scopes={"earlier": first, "own": later}).order() == [C, A, B], "C +2 after the split, though B is +2 in all"
    without = rk.rank([*first, *after], rl.Ranking.model_validate({"tiebreakers": [{"criterion": "goal_difference", "matches": "earlier"}]}),
                      complete=True, members=[A, B, C])
    assert without.open_ties == [(A, B, C)], "the matches of the phase not given: left open, never computed on the others"
    with pytest.raises(ValueError, match="needs the phases it carries"):
        rl.Phase.model_validate({"key": "league", "name": "League", "format": "league", "rounds": ["R*"], "schedule": "double_round_robin",
                                 "ranking": {"tiebreakers": [{"criterion": "goal_difference", "matches": "earlier"}]}})


def test_bulgaria_breaks_the_ties_of_its_last_group_on_the_first_phase_alone() -> None:
    group = rules_of(172, 2026).phase("season.relegation_group")[1]
    assert group.carries == ("regular",) and group.ranking is not None
    assert {t.matches for t in group.ranking.tiebreakers if t.criterion in ("h2h_points", "goal_difference", "goals_for")} == {"earlier"}
    czech = rules_of(345, 2026).phase("season.nadstavba")[1].ranking
    assert czech is not None and (czech.tiebreakers[0].criterion, czech.tiebreakers[0].matches) == ("points", "earlier")
    ecuador = rules_of(242, 2027).phase("serie_a.cuadrangular")[1].ranking
    assert ecuador is not None and [t.matches for t in ecuador.tiebreakers if t.criterion == "h2h_points"] == ["own"]


def test_every_split_league_carries_its_regular_season_under_the_providers_labels() -> None:
    """The labels are those of the provider's 2025/26 seasons, read in the database on 22-dec-2026."""
    for league, labels in {119: ("Championship Group - 23", "Relegation Group - 32", "Final"), 120: ("Promotion Group - 23", "Relegation Group - 23"),
                           172: ("Championship Group - 31", "Conference League Group - 31", "Relegation Group - 31", "Final - Playoffs", "Relegation - Final"),
                           179: ("Championship Group - 34", "Relegation Group - 38", "Quarter-finals", "Semi-finals", "Final"),
                           207: ("Championship Group - 34", "Relegation Group - 34", "Final"), 218: ("Championship Group - 23", "Semi-finals", "Final"),
                           233: ("Championship Group - 1", "Relegation Group - 13"), 286: ("Championship Group - 31", "Relegation Group - 31"),
                           318: ("Championship Group - 27", "Relegation Group - 27"), 332: ("Championship Group - 1", "Relegation Group - 10"),
                           345: ("Championship Group - 1", "Relegation Group - 5", "Semi-finals", "Final", "Relegation - Final"),
                           383: ("Championship Group - 27", "Relegation Group - 33")}.items():
        rules = rules_of(league, 2026)
        for label in labels:
            found = rules.phase_of_round(label)
            assert found is not None, (league, label)
            assert (found[1].knockout is not None) != ("Group" in label), (league, label)
            assert found[1].knockout is not None or found[1].carries, f"{league}: {label} is ranked without the regular season"


def test_the_play_offs_of_the_leagues_have_the_providers_labels() -> None:
    """The same, for the leagues with no split: the round labels of the play-offs of 2025/26, and how many matches each tie has."""
    for league, labels in {
        43: {"Quarter-finals": 1, "Final": 1}, 44: {"Final": 1}, 50: {"North Promotion Play-offs - Final": 1}, 51: {"South Promotion Play-offs - Semi-finals": 1},
        58: {"Isthmian Play-offs - Final": 1}, 59: {"Northern Play-offs - Final": 1}, 60: {"Southern South Play-offs - Final": 1},
        931: {"Southern Central Play-offs - Final": 1}, 61: {"Final": 2}, 62: {"Promotion - Playoffs": 1, "Final": 2}, 78: {"Final": 2}, 79: {"Final": 2},
        88: {"Semi-finals": 1, "Final": 1}, 89: {"Semi-finals": 2, "Final": 2}, 94: {"Final": 2}, 95: {"Final": 2},
        136: {"Quarter-finals": 1, "Semi-finals": 2, "Final": 2, "Relegation Play-offs - Final": 2}, 141: {"Semi-finals": 2, "Final": 2},
        180: {"Semi-finals": 2, "Final": 2}, 183: {"Semi-finals": 2, "Final": 2}, 188: {"Quarter-finals": 1, "Semi-finals": 2, "Final": 1},
        204: {"Quarter-finals": 1, "Semi-finals": 2, "Final": 1}, 235: {"Final": 2}, 305: {"Final": 1}, 333: {"Final": 2}, 506: {"Final": 2},
        2: {"Round of 32": 2}, 3: {"Round of 32": 2}, 848: {"Round of 32": 2},
    }.items():
        rules = rules_of(league, 2026)
        for label, legs in labels.items():
            found = rules.phase_of_round(label)
            assert found is not None and found[1].knockout is not None, (league, label)
            assert found[1].knockout.legs == legs, (league, label)


# ── groups with a club that left, and the point of a shoot-out ───────────────────────────────────────────────────────────────


def test_a_group_whose_club_withdrew_is_ranked_without_it() -> None:
    rules = rules_of(1132, 2026)
    phase = rules.phase("season.group_stage")[1]
    assert (phase.groups, phase.group_size, phase.withdrawn) == (5, 4, 1)
    ms: list[st.Match] = []
    for g in range(5):
        clubs = [10 * g + n for n in (1, 2, 3, 4)]
        for i, h in enumerate(clubs):
            for a in clubs[i + 1:]:
                gone = 44 in (h, a)
                ms.append(match(len(ms) + 1, "Group Stage", h, a, None if gone else (1, 0)))
                if gone:
                    ms[-1] = replace(ms[-1], status="CANC")
    reading = st.compute(rules, 2026, ms)
    groups = [t for t in reading.phases if t.key.startswith("season.group_stage")]
    assert sorted(len(t.rows) for t in groups) == [3, 4, 4, 4, 4] and all(t.complete for t in groups)
    assert all(44 not in t.order() for t in groups)
    assert not st.compute(rules, 2026, [m for m in ms if m.home < 30]).phases, "a group missing: none is guessed"
    with pytest.raises(ValueError, match="withdrawn clubs"):
        rl.Phase.model_validate({"key": "x1", "name": "League", "format": "league", "rounds": ["R*"], "schedule": "double_round_robin",
                                 "withdrawn": 1, "ranking": {"tiebreakers": ["goal_difference"]}})


def test_the_winner_of_the_penalties_takes_one_more_point_where_the_rules_say_so() -> None:
    shoot = replace(match(1, "Group North - 1", A, B, (1, 1), status="PEN"), pen_home=5, pen_away=4)
    trophy, league = rules_of(46, 2026), rules_of(39, 2026)
    assert trophy.points.shootout == 1 == rules_of(185, 2026).points.shootout and league.points.shootout == 0
    given = rk.rows_of([shoot.result()], trophy.points)
    assert (given[A].points, given[B].points, given[A].wins, given[A].draws) == (2, 1, 0, 1), "one more point, and still a draw"
    assert {r.points for r in rk.rows_of([shoot.result()], league.points).values()} == {1}
    won = replace(match(1, "Group North - 1", A, B, (2, 1), status="FT"), pen_home=None, pen_away=None)
    assert rk.rows_of([won.result()], trophy.points)[A].points == 3
    tables, skipped = sc.tables_of(trophy, [sc.Fixture(1, "Group North - 1", A, B)])
    assert tables == [] and skipped[0].reason == "punto_de_penaltis_no_soportado", "the scenarios do not know that point: they say so"


def test_the_two_legs_of_a_tie_under_two_labels_are_one_tie() -> None:
    rules = rules_of(263, 2026)
    legs = [match(1, "Clausura - Play Offs", A, B), match(2, "Clausura - Final", B, A)]
    found = tc.calendar(rules, 2026, legs)
    assert found.pairings == 1 and found.holds


# ── what is at stake in a league that has split (scenarios) ──────────────────────────────────────────────────────────────────


def fixtures_of(ms: list[st.Match]) -> list[sc.Fixture]:
    return [sc.Fixture(m.fixture, m.round, m.home, m.away, m.home_goals, m.away_goals) for m in ms]


def test_the_scenarios_of_a_split_league_are_read_half_by_half() -> None:
    rules = rules_of(179, 2026)
    ms = scotland()
    left = [replace(m, status="NS", home_goals=None, away_goals=None) if m.round == "Relegation Group - 34" and {m.home, m.away} & {11, 12} else m for m in ms]
    tables, _skipped = sc.tables_of(rules, fixtures_of(left))
    halves = {t.group: t for t in tables if t.key.startswith("table.final:")}
    assert len(halves) == 2 and not any(t.key == "table.final" for t in tables)
    top = next(t for t in halves.values() if 1 in t.members)
    low = next(t for t in halves.values() if 12 in t.members)
    assert [(z.kind, z.from_, z.to) for z in top.zones] == [("champion", 1, 1)]
    assert [(z.kind, z.from_, z.to) for z in low.zones] == [("relegation_playoff", 5, 5), ("relegation", 6, 6)], "11th and 12th: 5th and 6th of their half"
    assert low.matches_per_team == 38 and set(low.members) == set(range(7, 13))
    reading = sc.evaluate(rl.rules_for(179, 2026), fixtures_of(left), at=datetime(2027, 5, 1, tzinfo=UTC), sims=0, include_closed=True)
    row = next(r for t in reading["tables"] if t["key"] == low.key for r in t["teams"] if r["team"] == 7)
    assert row["puntos"] == 45 + 3 * 3 and row["puesto"] == 1, "its 33 matches and three of the split"
    before, _ = sc.tables_of(rules, fixtures_of(scotland(split=False)))
    assert [t.key for t in before] == ["season.first_stage", "table.final"], "no split on the calendar yet: the table of the twelve"


def test_a_zone_nobody_can_miss_is_no_objective() -> None:
    """IA-496: Bulgaria sends places 1-4, 5-8 and 9-14 of its fourteen clubs to three groups: «among the first 14» is nothing to play for."""
    regular = rules_of(172, 2026).phase("season.regular")[1]
    assert regular.ranking is not None and [(z.from_, z.to) for z in regular.zones] == [(1, 4), (5, 8), (9, 14)]
    spec = sc.TableSpec("k", "n", "phase", None, tuple(range(1, 15)), (), regular.ranking, regular.zones, 2, 26)
    assert [o.within for o in sc.objectives_of(spec)] == [4, 8]
    down = sc.TableSpec("k", "n", "phase", None, (A, B), (), regular.ranking, (rl.Zone.model_validate({"kind": "relegation", "from": 1, "to": 2}),), 2, 2)
    assert sc.objectives_of(down) == [], "nor is one nobody can avoid"


def test_a_sanction_counts_in_the_scenarios_of_its_phase() -> None:
    rules = rl.rules_for(39, 2026)
    ms = [sc.Fixture(1, "Regular Season - 1", A, B, 1, 0), sc.Fixture(2, "Regular Season - 2", B, A)]
    at = datetime(2026, 12, 22, tzinfo=UTC)
    for sanctions, points in (({}, 3), ({"season.league": {A: -2}}, 1), ({"season.other": {A: -2}}, 3)):
        spec = sc.TableSpec("k", "n", "phase", None, (A, B), tuple(ms), rules_of(39, 2026).phase("season.league")[1].ranking or rl.Ranking.model_validate(
            {"tiebreakers": ["goal_difference"]}), (), 2, 2, phases=("season.league",))
        assert sc.read_table(spec, rk.THREE_ONE_ZERO, adjustments=sc._adjusted(spec, None, sanctions))["teams"][0]["puntos"] == points
    assert isinstance(rules, rl.Coded) and at.year == 2026


# ── a rulebook against the provider's own table (IA-494) ─────────────────────────────────────────────────────────────────────


def provider(rows: list[tuple[int, int, int, int, int]]) -> dict[str, list[dict[str, Any]]]:
    """(team, points, played, goals for, goals against), in the provider's order."""
    return {"League": [{"team": t, "rank": i, "points": p, "played": n, "goals_for": gf, "goals_against": ga, "snapshot_at": "2026-12-21T22:00"}
                       for i, (t, p, n, gf, ga) in enumerate(rows, start=1)]}


HUNGARY = [match(1, "Regular Season - 1", A, B, (1, 0)), match(2, "Regular Season - 2", B, A, (3, 3)), match(3, "Regular Season - 3", C, D, (1, 0)),
           match(4, "Regular Season - 4", A, C, (0, 1)), match(5, "Regular Season - 5", D, B, (0, 1))]
"""NB I: C 6 points (2 wins), A 4 (1 win, 1 draw, +0), B 4 (1 win, 1 draw, +0), D 0."""


def test_the_check_tells_a_sanction_from_a_tie_break() -> None:
    rules = rules_of(271, 2026)
    fine = provider([(C, 6, 2, 2, 0), (A, 4, 3, 4, 4), (B, 4, 3, 4, 4), (D, 0, 2, 0, 2)])
    checks = tc.check(rules, 2026, HUNGARY, fine)
    assert len(checks) == 1 and checks[0].agrees and not checks[0].differences
    docked = provider([(C, 6, 2, 2, 0), (B, 4, 3, 4, 4), (A, 1, 3, 4, 4), (D, 0, 2, 0, 2)])
    (found,) = tc.check(rules, 2026, HUNGARY, docked)
    assert [d["team"] for d in found.wrong_points] == [A] and not found.wrong_order
    other = provider([(C, 6, 2, 2, 0), (B, 4, 3, 4, 4), (A, 4, 3, 4, 4), (D, 0, 2, 0, 2)])
    (turned,) = tc.check(rules, 2026, HUNGARY, other)
    assert turned.wrong_order == (not turned.agrees)


def test_a_table_some_hours_behind_is_compared_on_the_matches_it_counts() -> None:
    rules = rules_of(271, 2026)
    before = provider([(A, 4, 2, 4, 3), (C, 3, 1, 1, 0), (B, 1, 2, 3, 4), (D, 0, 1, 0, 1)])  # without the last two matches
    (found,) = tc.check(rules, 2026, HUNGARY, before)
    assert found.behind == 2 and found.agrees and not found.differences
    far = provider([(A, 3, 1, 1, 0), (B, 0, 1, 0, 1), (C, 0, 0, 0, 0), (D, 0, 0, 0, 0)])  # two matches behind: another scope of the same clubs
    assert tc.check(rules, 2026, HUNGARY, far) == []


def test_clubs_our_rules_leave_level_are_one_place() -> None:
    rules = rules_of(39, 2026)
    ms = [match(1, "Regular Season - 1", A, B, (1, 0)), match(2, "Regular Season - 1", C, D, (1, 0))]
    for rows in ([(A, 3, 1, 1, 0), (C, 3, 1, 1, 0), (B, 0, 1, 0, 1), (D, 0, 1, 0, 1)], [(C, 3, 1, 1, 0), (A, 3, 1, 1, 0), (D, 0, 1, 0, 1), (B, 0, 1, 0, 1)]):
        (found,) = tc.check(rules, 2026, ms, provider(rows))
        assert found.agrees and found.shared == 4


def test_the_calendar_of_a_cup_is_checked_by_its_rounds_and_its_legs() -> None:
    rules = rules_of(13, 2027)
    ms = [match(1, "Qualification Round 1", 1, 2, season=2027), match(2, "Qualification Round 1", 2, 1, season=2027),
          match(3, "Qualification Round 1", 3, 4, season=2027), match(4, "Qualification Round 2", 1, 5, season=2027),
          match(5, "Qualification Round 2", 5, 1, None, season=2027), match(6, "Qualification Round 2", 3, 6, season=2027)]
    found = tc.calendar(rules, 2027, ms)
    assert found.pairings == 4 and not found.uncovered
    assert [(x["round"], x["matches"], x["legs"]) for x in found.legs] == [("Qualification Round 1", 1, 2)], (
        "3 went on after one match of two; the ties still to be finished are not said")
    assert tc.calendar(rules, 2027, [match(9, "Super Final", 1, 2, season=2027)]).uncovered == (("Super Final", 1),)
    twice = [match(i, "Final", 1, 2, season=2027) for i in (1, 2)]
    assert tc.calendar(rules, 2027, twice).legs[0]["legs"] == 1
    assert tc.calendar(rules, 2027, [twice[0], replace(twice[1], status="CANC")]).holds, "a match called off is not one of the tie's"


def test_a_replay_and_a_best_of_three_are_not_wrong_legs() -> None:
    fa = rules_of(45, 2026)
    assert tc.calendar(fa, 2026, [match(1, "4th Round Qualifying", 1, 2, (1, 1)), match(2, "4th Round Qualifying", 2, 1)]).holds
    mls = rules_of(253, 2026)
    series = [match(1, "Round of 16", 1, 2), match(2, "Round of 16", 2, 1, (0, 1)), match(3, "Quarter-finals", 1, 3)]
    assert tc.calendar(mls, 2026, series).legs == ()


# ── the official order a reader gets (IA-495) ────────────────────────────────────────────────────────────────────────────────

HUNGARY_LEVEL = [match(1, "Regular Season - 1", A, C, (1, 0)), match(2, "Regular Season - 2", C, A, (1, 0)), match(3, "Regular Season - 3", B, D, (5, 5)),
                 match(4, "Regular Season - 4", D, B, (5, 5)), match(5, "Regular Season - 5", B, C, (2, 2)), match(6, "Regular Season - 6", D, A, (6, 0))]
"""A: 3 points with a win and -6; B: 3 points with three draws and 0. The provider puts B first; Hungary, A."""


def rows_of(ms: list[st.Match]) -> list[dict[str, Any]]:
    table = rk.rows_of([m.result() for m in ms], rk.THREE_ONE_ZERO)
    by_goals = sorted(table.values(), key=lambda r: (-r.points, -r.goal_difference, -r.goals_for, r.team))
    return [{"team": r.team, "rank": i, "points": r.points, "played": r.played, "goals_for": r.goals_for, "goals_against": r.goals_against,
             "snapshot_at": "x"} for i, r in enumerate(by_goals, start=1)]


def test_the_places_are_the_regulations_where_the_provider_orders_otherwise() -> None:
    rules = rules_of(271, 2026)
    assert rules.provider_order is not None
    given = {"NB I": rows_of(HUNGARY_LEVEL)}
    places = so.official(rules, 2026, HUNGARY_LEVEL, given)["NB I"]
    assert places[A] < places[B], "more wins first"
    assert sorted(places.values()) == [1, 2, 3, 4]
    wrong = [{**r, "points": r["points"] + (3 if r["team"] == A else 0)} for r in given["NB I"]]
    assert so.official(rules, 2026, HUNGARY_LEVEL, {"NB I": wrong}) == {}, "figures that are not the results': the table is served as it comes"


def test_the_words_belong_to_the_place_and_the_figures_to_the_club() -> None:
    rows = [{"group_key": "L", "team_id": 7, "rank": 1, "description": "Champions League", "points": 9},
            {"group_key": "L", "team_id": 8, "rank": 2, "description": None, "points": 9}]
    moved = so.apply(rows, {("L", 7): so.Place(2, None), ("L", 8): so.Place(1, "Champions League")})
    assert [(r["team_id"], r["rank"], r["description"], r["points"]) for r in moved] == [(8, 1, "Champions League", 9), (7, 2, None, 9)]
    assert so.apply(rows, {}) == rows and rows[0]["rank"] == 1, "nothing to change: the same rows, and the given ones are not touched"


def test_only_a_season_whose_official_order_was_read_is_put_in_order(monkeypatch: pytest.MonkeyPatch) -> None:
    marked = {f.rules.league_id for f in rl.load_files() if f.rules.provider_order is not None and f.rules.state == "coded"}
    assert marked == {271, 235, 95, 94, 303, 506, 318}  # IA-499: Cyprus, the first two of its clubs level since the 15th round
    monkeypatch.setattr(st, "switch_on", lambda: True)
    assert so.rulebook(271, 2026) is not None and so.rulebook(39, 2026) is None and so.rulebook(271, 2025) is None and so.rulebook(None, 2026) is None
    monkeypatch.setattr(st, "switch_on", lambda: False)
    assert so.rulebook(271, 2026) is None


# ── the seasons, the rulebooks and the dates of the morning watch (IA-494) ───────────────────────────────────────────────────

TODAY = date(2027, 1, 10)


def season_row(league: int, season: int = 2027, *, start: date | None = date(2027, 1, 24), seen: date | None = date(2026, 12, 1), ahead: int = 0,
               end: date | None = date(2027, 12, 5)) -> dict[str, Any]:
    return {"id": league, "name": "N", "country": "X", "season": season, "start_date": start, "end_date": end, "first_kickoff": None,
            "last_kickoff": None, "ahead": ahead, "first_seen": None if seen is None else datetime(seen.year, seen.month, seen.day, 5, tzinfo=UTC)}


def none_reviewed(_key: tuple[int, int]) -> bool:
    return False


def test_a_season_the_provider_opens_is_said_that_day_and_again_when_it_is_near() -> None:
    opened = sw.seasons([season_row(128, start=date(2027, 8, 1), seen=TODAY)], today=TODAY, zones_reviewed=none_reviewed)
    assert [(w.finding, w.league_id) for w in opened] == [("season_open", 128)]
    assert "reglamento" in opened[0].detail and "zonas" in opened[0].detail and "01-08-2027" in opened[0].detail
    assert sw.seasons([season_row(128, start=date(2027, 8, 1))], today=TODAY, zones_reviewed=none_reviewed) == [], "far away and already said"
    near = sw.seasons([season_row(128)], today=TODAY, zones_reviewed=none_reviewed)
    assert [w.finding for w in near] == ["starts_soon"]
    assert sw.seasons([season_row(13, start=date(2027, 2, 3))], today=TODAY, zones_reviewed=none_reviewed) == [], "its rulebook is written"
    assert sw.seasons([season_row(128, end=date(2027, 1, 2))], today=TODAY, zones_reviewed=none_reviewed) == [], "over"


def test_a_season_already_played_out_is_not_one_that_opens() -> None:
    over = {**season_row(129, 2026, start=date(2026, 2, 13), seen=TODAY, end=date(2027, 1, 31)), "last_kickoff": datetime(2026, 12, 6, tzinfo=UTC)}
    assert sw.seasons([over], today=TODAY, zones_reviewed=none_reviewed) == [], "the provider's closing day is later than its last match"
    just = {**over, "last_kickoff": datetime(2027, 1, 7, tzinfo=UTC)}
    assert sw.seasons([just], today=TODAY, zones_reviewed=none_reviewed) == [], "its last match was three days ago: nothing opens"
    playing = {**over, "last_kickoff": datetime(2027, 1, 20, tzinfo=UTC), "ahead": 3}
    assert [w.finding for w in sw.seasons([playing], today=TODAY, zones_reviewed=none_reviewed)] == ["season_open"]


def test_a_season_that_is_over_is_not_asked_for_when_the_next_one_is_written() -> None:
    lib = rl.library()
    for league, season, asked in ((242, 2026, False), (16, 2026, False), (128, 2027, True)):
        row = {"provider_league_id": league, "name": "N", "country": "X", "competition_type": "domestic_league", "season": season, "next_days": 0}
        found = {w.finding for w in cd.watch([cd.card_of(row, today=TODAY, zones_reviewed=none_reviewed)], today=TODAY, library=lib)}
        assert ("season_not_covered" in found) is asked, league


def test_a_competition_with_no_published_regulation_is_not_asked_for_every_morning() -> None:
    assert sw.seasons([season_row(197, 2026, start=date(2026, 8, 22))], today=TODAY, zones_reviewed=lambda _k: True) == []
    cup = sw.seasons([season_row(528, 2027)], today=TODAY, zones_reviewed=none_reviewed)
    assert cup == [], "a trophy of one match never had a rulebook"
    assert sw.seasons([season_row(12, 2027)], today=TODAY, zones_reviewed=none_reviewed)[0].finding == "starts_soon", "a continental cup of clubs"


def test_the_findings_of_a_rulebook_name_the_club_and_the_place() -> None:
    rules = rules_of(39, 2026)
    ms = [match(1, "Regular Season - 1", A, B, (2, 0)), match(2, "Regular Season - 1", C, D, (1, 0))]
    rows = provider([(C, 3, 1, 1, 0), (A, 3, 1, 2, 0), (D, 0, 1, 0, 1), (B, -3, 1, 0, 2)])
    checks = tc.check(rules, 2026, ms, rows)
    items = sw.tables(39, "Premier League", "England", 9, rules, checks, tc.calendar(rules, 2026, ms), {B: "Bees"})
    assert [w.finding for w in items] == ["points_differ"] and "Bees: -3 puntos" in items[0].detail
    turned = tc.check(rules, 2026, ms, provider([(C, 3, 1, 1, 0), (A, 3, 1, 2, 0), (D, 0, 1, 0, 1), (B, 0, 1, 0, 2)]))
    said = sw.tables(39, "Premier League", "England", 9, rules, turned, tc.calendar(rules, 2026, ms), {A: "Ants", C: "Cats"})
    assert [w.finding for w in said] == ["order_differs"] and "Cats en el proveedor, Ants por el reglamento" in said[0].detail
    known = rules.model_copy(update={"provider_order": rules_of(271, 2026).provider_order})
    assert sw.tables(39, "Premier League", "England", 9, known, turned, tc.calendar(rules, 2026, ms), {}) == [], "already known: not repeated"


def test_a_shadow_rulebook_whose_table_agrees_is_ready() -> None:
    rules = rules_of(39, 2026).model_copy(update={"state": "shadow", "pending": "x"})
    ms = [match(1, "Regular Season - 1", A, B, (2, 0))]
    checks = tc.check(rules, 2026, ms, provider([(A, 3, 1, 2, 0), (B, 0, 1, 0, 2)]))
    assert [w.finding for w in sw.tables(39, "N", "X", 0, rules, checks, tc.calendar(rules, 2026, ms), {})] == ["shadow_ready"]
    ms = [match(1, "Regular Season - 1", A, B, (2, 0)), match(2, "Regular Season - 1", C, D, (1, 0))]
    turned = tc.check(rules, 2026, ms, provider([(C, 3, 1, 1, 0), (A, 3, 1, 2, 0), (D, 0, 1, 0, 1), (B, 0, 1, 0, 2)]))
    assert turned[0].wrong_order and sw.tables(39, "N", "X", 0, rules, turned, tc.calendar(rules, 2026, ms), {}) == [], "in shadow for that very reason"


def result_row(league: int, played_on: date, *, status: str = "ABD", last: date = date(2027, 5, 30), home: str = "Ants", away: str = "Bees") -> dict[str, Any]:
    return {"id": league, "name": "N", "country": "X", "season": 2026, "status": status, "home": home, "away": away, "ahead": 4,
            "kickoff_at": datetime(played_on.year, played_on.month, played_on.day, 18, tzinfo=UTC),
            "last_kickoff": datetime(last.year, last.month, last.day, 18, tzinfo=UTC)}


def test_a_match_that_never_got_its_result_is_said_for_a_week_and_when_its_season_ends() -> None:
    fresh = sw.results([result_row(333, date(2027, 1, 5)), result_row(333, date(2027, 1, 6), status="INT", home="Cats"),
                        result_row(99, date(2026, 12, 6)), result_row(667, date(2027, 1, 5))], today=TODAY)
    assert [(w.finding, w.league_id) for w in fresh] == [("result_missing", 333)], "one line per season; the old one waits; friendlies never"
    assert "Ants - Bees del 05-01-2027 (abandonado); Cats - Bees del 06-01-2027 (interrumpido): ver qué decidió la liga" in fresh[0].detail
    assert sw.results([result_row(333, date(2027, 1, 8))], today=TODAY) == [], "two days later it can still be decided"
    night = {**result_row(265, date(2026, 8, 31), status="INT", last=date(2027, 1, 3)), "kickoff_at": datetime(2026, 8, 31, tzinfo=UTC)}
    ended = sw.results([night], today=TODAY)
    assert [w.league_id for w in ended] == [265], "its final table is one match short"
    assert "del 30-08-2026" in ended[0].detail, "the day it was played in Colombia, not in UTC"
    assert sw.results([result_row(265, date(2026, 8, 31), status="INT", last=date(2026, 12, 6))], today=TODAY) == [], "said and over"


def test_a_match_written_again_under_another_number_is_not_counted_twice() -> None:
    at = datetime(2026, 12, 22, tzinfo=UTC)
    left, again = sc.Fixture(1, "Regular Season - 12", A, B, None, None), sc.Fixture(2, "Regular Season - 12", A, B, 3, 2)
    other, back = sc.Fixture(3, "Regular Season - 30", A, B, None, None), sc.Fixture(4, "Regular Season - 4", B, A, 0, 1)
    days = {1: datetime(2026, 10, 31, tzinfo=UTC), 2: datetime(2026, 11, 24, tzinfo=UTC), 3: datetime(2027, 3, 6, tzinfo=UTC),
            4: datetime(2026, 8, 30, tzinfo=UTC)}
    assert store.left_behind([left, again, other, back], days, at) == {1}, "Rangers - Aberdeen, played on 24-nov"
    assert store.left_behind([left, other, back], days, at) == set(), "alone, it is a match without a result, not one written twice"
    assert store.left_behind([left, again], days, datetime(2026, 11, 1, tzinfo=UTC)) == set(), "a best-of-three has the same clubs at the same ground"


def test_the_message_has_the_dated_readings_first_and_no_season_twice() -> None:
    cal = rc.Calendar.model_validate({"schema": rc.SCHEMA, "written_on": "2026-12-22", "reviews": [
        {"id": "x", "since": "2027-01-05", "before": "2027-01-08", "leagues": [128], "title": "Argentina 2027", "read": "El reglamento de la temporada 2027."},
        {"id": "y", "since": "2027-02-05", "before": "2027-02-08", "leagues": [239], "title": "Colombia 2027", "read": "El reglamento de la temporada 2027."}]})
    due = sw.calendar(cal, today=TODAY)
    assert [w.name for w in due] == ["Argentina 2027"] and "se necesitaba antes del 08-01-2027" in due[0].detail
    own = [cd.WatchItem(128, "LPF", "Argentina", "zones_unread", "5 partidos", 5), cd.WatchItem(128, "LPF", "Argentina", "season_not_covered", "", 5),
           cd.WatchItem(39, "Premier", "England", "entry_due", "", 9)]
    season = sw.seasons([season_row(128)], today=TODAY, zones_reviewed=none_reviewed)
    together = sw.merge(own, season, due)
    assert sorted(w.finding for w in together) == ["entry_due", "review_planned", "starts_soon"]
    text = cd.text_watch(together).splitlines()
    assert text[1].startswith("· Argentina 2027: lectura programada") and text[-1].endswith("ficha vencida"), text
    assert set(cd.FINDING_NAMES) == set(cd.FINDING_ORDER), "every finding has its words and its place"


def test_the_card_says_what_decides_a_tie_and_which_phase_is_carried() -> None:
    def text(league: int) -> str:
        row = {"provider_league_id": league, "name": "N", "country": "X", "competition_type": "domestic_league", "season": 2026}
        return cd.card_of(row, today=TODAY, zones_reviewed=none_reviewed).text()

    scotland_card = text(179)
    assert "2 partido(s) por cruce, un empate lo decide: el marcador global, el tiempo extra, los penaltis" in scotland_card
    assert "con los puntos de: Matches 1 to 33" in scotland_card
    assert "y 1 más al que gana los penaltis tras un empate" in text(46) and "un empate lo decide: no publicado" in text(43)
    assert set(cd.LEVEL_WORDS) == {x for f in rl.load_files() for _t, p in f.rules.phases() if p.knockout for x in p.knockout.level}


# ── the calendar of readings and the continent ───────────────────────────────────────────────────────────────────────────────


def test_every_competition_followed_has_a_dated_reading() -> None:
    """The owner, 21-dic-2026: «no nos podemos quedar sin esa información»."""
    cal = rc.read()
    listed = {e.league_id for e in sh.loaded().sheets.competitions}
    dated = {i for r in cal.reviews if r.done is None for i in r.leagues} | {i for r in cal.reviews for i in r.leagues}
    assert dated <= listed, "only competitions PrediGol follows"
    assert listed - dated == {10, 667}, "the friendlies have nothing to read"
    for league in (13, 11, 253, 128, 239, 71):
        assert any(r.since <= date(2027, 3, 31) for r in cal.reviews if league in r.leagues), league


@pytest.mark.parametrize(("change", "words"), [
    ({"before": "2027-01-01"}, "needed before"), ({"done": "2027-01-06"}, "says its result"), ({"leagues": [1, 1]}, "listed twice"),
    ({"where": ["http://x"]}, "https")])
def test_a_reading_that_does_not_hold_is_refused(change: dict[str, Any], words: str, tmp_path: Path) -> None:
    import yaml

    review = {"id": "x", "since": "2027-01-05", "before": "2027-01-08", "leagues": [128], "title": "Argentina 2027",
              "read": "El reglamento de la temporada 2027.", **change}
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump({"schema": rc.SCHEMA, "written_on": "2026-12-22", "reviews": [review]}), encoding="utf-8")
    with pytest.raises(rc.CalendarError, match=words):
        rc.read(path)


def test_a_reading_is_asked_for_until_it_is_done() -> None:
    r = rc.Review(id="x", since=date(2027, 1, 5), before=date(2027, 1, 8), leagues=(1,), title="Título", read="Leer el reglamento nuevo.")
    assert [r.due(date(2027, 1, d)) for d in (4, 5, 9)] == [False, True, True] and [r.late(date(2027, 1, d)) for d in (8, 9)] == [False, True]
    done = r.model_copy(update={"done": date(2027, 1, 7), "result": "v2 escrita"})
    assert not done.due(date(2027, 1, 9)) and not done.late(date(2027, 1, 9))


def test_every_competition_has_its_continent() -> None:
    assert (continent("Colombia"), continent("Australia"), continent("Israel"), continent("Turkey"), continent("Mexico"), continent("Panama")) == (
        "América del Sur", "Oceanía", "Asia", "Europa", "América del Norte", "América Central y el Caribe")
    assert (continent("World", "UEFA"), continent("World", "FIFA"), continent("World"), continent("Atlantis")) == ("Europa", "Mundial", None, None)
    for e in sh.loaded().sheets.competitions:
        sheet = sh.sheet_of({"provider_league_id": e.league_id, "name": e.name, "country": e.country, "competition_type": "x"}, today=TODAY)
        assert sheet.continent is not None and sheet.as_json()["continent"] == sheet.continent, e.league_id
