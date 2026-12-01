"""RP-6.3 against a real database: the cut by the rival's strength of every team of a real season, written by the real nightly pass, equals
an independent recomputation from the tables (results and stored Elo) - with ratings that cross during the season, a rival that becomes rated
half-way and one the Elo never saw; a run computed after the moment asked is never read; before the documents were written nothing is cut;
the report of the coming matches adds up; and everything runs in a read-only transaction."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import count
from typing import Any

import psycopg
import pytest
from scripts import ia_stats_cuts as script

from fbi.stats import cuts, cuts_report, job
from fbi.stats import data as sd
from fbi.stats import rival_strength as rs

from .conftest import Seed
from .helpers import scalar
from .test_stats_documents_db import T0, _league, _season

pytestmark = pytest.mark.integration

WRITTEN = T0 + timedelta(days=120)
"""When the nightly pass wrote the documents: the season's ninety matches are behind it."""
AT = WRITTEN + timedelta(hours=1)
_ids = count(988_000)


@dataclass(frozen=True)
class World:
    db: psycopg.Connection[Any]
    cs: int
    teams: list[int]
    past: int
    """A competition season of another year: where the old matches the ratings stand on were played."""
    dummy: int
    """The rival of those old matches; it is not a team of the season and the Elo never rates it."""
    outsider: int
    """A team of another league that a run can rate: it is not a team of the season either."""

    def run(self, computed: datetime) -> int:
        """A whole Elo run computed at ``computed``, still empty."""
        with self.db.cursor() as cur:
            cur.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status) VALUES ('elo', 'elo_refresh', 'completed') RETURNING id")
            return int(scalar(cur))

    def rate(self, run_id: int, computed: datetime, team: int, fixture: int, kickoff: datetime, rating: float) -> None:
        """The team's rating AFTER that match. What it was before is written as another number (the order upside down): going into a match a
        team has the rating its previous match left it with, and nothing here may read the column that says otherwise."""
        self.db.execute(
            "INSERT INTO features.elo_ratings (elo_version, run_id, team_id, fixture_id, kickoff_at, rating_before, rating_after, expected_score, "
            "actual_score, k_factor, margin_multiplier, computed_at) VALUES ('elo-v2.0', %s, %s, %s, %s, %s, %s, 0.5, 0.5, 20, 1, %s)",
            (run_id, team, fixture, kickoff, 3200.0 - rating, rating, computed))

    def old(self, run_id: int, computed: datetime, team: int, rating: float, n: int = 12, *, last: datetime = T0 - timedelta(days=2)) -> None:
        """``n`` rated matches of ``team`` before the season (one a week, the last at ``last``), all leaving it at ``rating``."""
        for k in range(n):
            kickoff = last - timedelta(days=7 * (n - 1 - k))
            with self.db.cursor() as cur:
                cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                            "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                            (next(_ids), self.past, team, self.dummy, kickoff))
                self.rate(run_id, computed, team, int(scalar(cur)), kickoff, rating)

    def played(self, team: int) -> list[tuple[int, datetime]]:
        """The team's matches of the season, oldest first."""
        return [(int(f), k) for f, k in self.db.execute(
            "SELECT id, kickoff_at FROM core.fixtures WHERE competition_season_id = %s AND %s IN (home_team_id, away_team_id) "
            "AND status_group = 'finished' ORDER BY kickoff_at", (self.cs, team)).fetchall()]

    def meetings(self, team: int, rival: int) -> list[tuple[int, datetime]]:
        """The two matches of the season between them, the first one first."""
        return [(f, k) for f, k in self.played(team) if (f, k) in self.played(rival)]

    def levels(self, computed: datetime, rating_of: dict[int, float]) -> int:
        """A run where every team in ``rating_of`` has twelve old matches at its level and never moves."""
        run_id = self.run(computed)
        for team, rating in rating_of.items():
            self.old(run_id, computed, team, rating)
        return run_id


@pytest.fixture
def world(db: psycopg.Connection[Any], seed: Seed) -> World:
    cs, teams, _upcoming = _league(db, seed)
    # The league of the statistics tests ends every match 2-1 for the home side. Here the results differ match by match - home wins, draws
    # and away wins - so that a third holds different figures according to exactly which matches are in it.
    finished = db.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'finished' ORDER BY kickoff_at",
                          (cs,)).fetchall()
    for n, (fixture,) in enumerate(finished):
        db.execute("UPDATE core.fixture_results SET goals_home = %s, goals_away = %s, ht_goals_home = 0, ht_goals_away = 0 WHERE fixture_id = %s",
                   (n % 4, (n * 7) % 5, fixture))
    job.write_season(db, sd.load_season(db, _season(db, cs)), 7, WRITTEN)
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) "
                    "VALUES (%s, 'Liga de antes', 'league', 'club', 'domestic_league') RETURNING id", (next(_ids),))
        cur.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2033) RETURNING id", (scalar(cur),))
        past = int(scalar(cur))
        cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'Rival de antes') RETURNING id", (next(_ids),))
        dummy = int(scalar(cur))
        cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'Club de otra liga') RETURNING id", (next(_ids),))
        outsider = int(scalar(cur))
    return World(db, cs, teams, past, dummy, outsider)


INDEPENDENT_SQL = """
WITH mine AS (
    SELECT f.id, f.kickoff_at,
           CASE WHEN f.home_team_id = %(team)s THEN f.away_team_id ELSE f.home_team_id END AS rival,
           CASE WHEN f.home_team_id = %(team)s THEN r.goals_home ELSE r.goals_away END AS scored,
           CASE WHEN f.home_team_id = %(team)s THEN r.goals_away ELSE r.goals_home END AS conceded
      FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
     WHERE f.competition_season_id = %(cs)s AND %(team)s IN (f.home_team_id, f.away_team_id) AND f.status_group = 'finished'
     ORDER BY f.kickoff_at DESC LIMIT %(last)s),
league AS (
    SELECT DISTINCT v.t AS team FROM core.fixtures f, LATERAL (VALUES (f.home_team_id), (f.away_team_id)) v(t)
     WHERE f.competition_season_id = %(cs)s),
going AS (
    SELECT m.id, l.team,
           (SELECT e.rating_after FROM features.elo_ratings e
             WHERE e.run_id = %(run)s AND e.team_id = l.team AND e.kickoff_at < m.kickoff_at AND e.fixture_id <> m.id
             ORDER BY e.kickoff_at DESC LIMIT 1) AS rating,
           (SELECT count(*) FROM features.elo_ratings e
             WHERE e.run_id = %(run)s AND e.team_id = l.team AND e.kickoff_at < m.kickoff_at AND e.fixture_id <> m.id) AS rated_matches
      FROM mine m CROSS JOIN league l)
SELECT m.rival, m.scored, m.conceded, g.rating, g.rated_matches,
       (SELECT count(*) FROM going o WHERE o.id = m.id AND o.rated_matches >= 10) AS rated_teams,
       (SELECT count(*) FROM going o WHERE o.id = m.id AND o.rated_matches >= 10 AND o.rating > g.rating) AS stronger
  FROM mine m JOIN going g ON g.id = m.id AND g.team = m.rival
"""
"""The same question asked of the tables with no help from the module: every league team going into each of the team's matches (a match is
never part of its own past: its own rating rows are not read for it)."""


def half_up(total: int, n: int) -> float:
    return float((Decimal(total) / Decimal(n)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))


def independent(w: World, team: int, run_id: int, last: int | None) -> tuple[dict[str, list[tuple[int, int, int]]], Counter[str]]:
    """(matches of each third as (rival, scored, conceded), matches left out by reason), recomputed in SQL and with its own arithmetic."""
    thirds: dict[str, list[tuple[int, int, int]]] = {"top": [], "mid": [], "bottom": []}
    left: Counter[str] = Counter()
    rows = w.db.execute(INDEPENDENT_SQL, {"team": team, "cs": w.cs, "run": run_id, "last": last}).fetchall()
    for rival, scored, conceded, rating, rated_matches, rated_teams, stronger in rows:
        if rating is None:
            left["rival_sin_fuerza"] += 1
        elif rated_matches < 10:
            left["rival_pocas_partidas"] += 1
        elif rated_teams < 8:
            left["pocos_equipos_con_fuerza"] += 1
        else:
            thirds[("top", "mid", "bottom")[stronger * 3 // rated_teams]].append((int(rival), int(scored), int(conceded)))
    return thirds, left


def same(got: cuts.TeamCuts, want: dict[str, list[tuple[int, int, int]]], where: object) -> None:
    """The three cuts hold exactly the matches of the independent recomputation: the sample and every figure the results give."""
    assert [c.name for c in got.rival_thirds] == list(cuts.RIVAL_THIRDS), where
    for cut, third in zip(got.rival_thirds, rs.THIRDS, strict=True):
        matches = want[third]
        assert cut.sample == len(matches), (where, third)
        if not matches:
            assert (cut.state, cut.reason, dict(cut.values)) == ("sin_datos", cuts.NO_MATCHES, {}), (where, third)
            continue
        n = len(matches)
        wins = sum(1 for _r, scored, conceded in matches if scored > conceded)
        draws = sum(1 for _r, scored, conceded in matches if scored == conceded)
        assert cut.state == ("ok" if n >= 3 else "insuficiente"), (where, third)
        assert {k: v for k, v in cut.values.items() if not k.startswith("xg")} == {
            "goals_for": half_up(sum(s for _r, s, _c in matches), n), "goals_against": half_up(sum(c for _r, _s, c in matches), n),
            "points": half_up(3 * wins + draws, n), "wins": float(wins), "draws": float(draws), "losses": float(n - wins - draws)}, (where, third)
        assert cut.values["xg_matches"] == float(n), "every match of this league reports its expected goals"


def moving_run(w: World, computed: datetime) -> int:
    """A run where the ratings cross during the season: the strong fall and the weak rise match after match; one team becomes rated
    half-way (six old matches), one the Elo never saw, and a team from outside the season is the strongest of all."""
    run_id = w.run(computed)
    for i, team in enumerate(w.teams):
        if i == 7:
            continue  # the Elo never saw it
        level = 1700.0 - 30 * i
        w.old(run_id, computed, team, level, 6 if i == 8 else 12)
        for m, (fixture, kickoff) in enumerate(w.played(team), start=1):
            w.rate(run_id, computed, team, fixture, kickoff, level + 8 * (i - 4.5) * m)
    w.old(run_id, computed, w.outsider, 3000.0)
    return run_id


def test_every_teams_cut_equals_an_independent_recomputation_from_the_tables(world: World) -> None:
    w = world
    run_id = moving_run(w, AT - timedelta(days=1))
    seen: Counter[str] = Counter()
    left_seen: Counter[str] = Counter()
    moved = 0
    for team in w.teams:
        for scope, last in (("season", None), ("u10", 10), ("u5", 5)):
            got = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, scope=scope, as_of=AT)
            want, left = independent(w, team, run_id, last)
            placed = sum(len(v) for v in want.values())
            split = got.rival_strength
            assert split.values == {"matches": float(placed + sum(left.values())), "placed": float(placed)} | \
                {third: float(len(want[third])) for third in rs.THIRDS} | {reason: float(n) for reason, n in left.items()}, (team, scope)
            assert split.basis == f"elo-v2.0:{run_id}" and split.sample == placed
            same(got, want, (team, scope))
            seen.update({third: len(want[third]) for third in rs.THIRDS})
            left_seen.update(left)
            if scope == "season":
                by_rival = {r: {t for t in rs.THIRDS if any(x[0] == r for x in want[t])} for r in w.teams}
                moved += sum(1 for thirds in by_rival.values() if len(thirds) == 2)
    assert min(seen.values()) > 30, f"the three thirds were exercised: {dict(seen)}"
    assert left_seen["rival_sin_fuerza"] > 10 and left_seen["rival_pocas_partidas"] > 3, dict(left_seen)
    assert moved > 5, "rivals that stood in one third for the first match and in another for the return"


def test_a_run_computed_after_the_moment_asked_is_never_read(world: World) -> None:
    w = world
    team, rival_strong, rival_weak = w.teams[5], w.teams[0], w.teams[9]

    nothing = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
    assert nothing.rival_thirds == () and (nothing.rival_strength.state, nothing.rival_strength.reason) == ("sin_datos", rs.NO_RUN)
    assert nothing.rival_strength.values == {"matches": 18.0, "placed": 0.0, "top": 0.0, "mid": 0.0, "bottom": 0.0, rs.NO_RUN: 18.0}
    assert nothing.home.sample == 9 and nothing.halves.sample == 18, "the other cuts do not depend on the strength"

    first = w.levels(AT - timedelta(days=1), {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    later = w.levels(AT + timedelta(hours=1), {t: 1500.0 + 30 * i for i, t in enumerate(w.teams)})  # computed after: the order reversed
    assert later > first
    now = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
    assert now.rival_strength.basis == f"elo-v2.0:{first}", "the newest run computed BY the moment asked, not the newest there is"
    want, left = independent(w, team, first, None)
    assert not left and [c.sample for c in now.rival_thirds] == [len(want[t]) for t in rs.THIRDS] == [8, 4, 6]
    assert rival_strong in {r for r, _s, _c in want["top"]} and rival_weak in {r for r, _s, _c in want["bottom"]}
    same(now, want, "the run computed by the moment asked")

    for at in (AT + timedelta(hours=2), None):
        after = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=at)
        want_later, _ = independent(w, team, later, None)
        assert after.rival_strength.basis == f"elo-v2.0:{later}", "one hour later, or with no cut-off, the newer run is the one in force"
        assert [c.sample for c in after.rival_thirds] == [len(want_later[t]) for t in rs.THIRDS] == [8, 4, 6]
        assert rival_weak in {r for r, _s, _c in want_later["top"]} and rival_strong in {r for r, _s, _c in want_later["bottom"]}, \
            "and in it the order is the other one"
        same(after, want_later, "the newer run")
        assert [dict(c.values) for c in after.rival_thirds] != [dict(c.values) for c in now.rival_thirds], "other rivals in each third, other figures"


def test_a_match_never_lends_its_result_to_the_strength_of_its_own_rival(world: World) -> None:
    w = world
    computed = AT - timedelta(days=1)
    run_id = w.levels(computed, {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    team, rival, other = w.teams[5], w.teams[9], w.teams[6]
    (first, first_kickoff), (second, second_kickoff) = w.meetings(team, rival)
    # The match was moved one hour between the Elo run and the nightly pass: the ratings kept it an hour before the kick-off the documents have.
    # In it the weakest side of the league became by far the strongest, and the team that met it dropped below the next one.
    w.rate(run_id, computed, rival, first, first_kickoff - timedelta(hours=1), 2500.0)
    w.rate(run_id, computed, team, first, first_kickoff - timedelta(hours=1), 1000.0)

    got = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
    want, left = independent(w, team, run_id, None)
    assert not left
    assert [r for r, _s, _c in want["bottom"]].count(rival) == 1 and [r for r, _s, _c in want["top"]].count(rival) == 1, \
        "the first match was played against the weakest side; only the return was played against the strongest"
    same(got, want, "the team that met it")
    by_clock = rs.load(w.db, competition_season_id=w.cs, at=AT)
    assert by_clock.place(rival, first_kickoff).third == "top" and by_clock.place(rival, first_kickoff, fixture_id=first).third == "bottom"
    assert by_clock.place(rival, second_kickoff, fixture_id=second).third == "top", "the return is named too, and the first result is behind it"

    theirs = cuts.read_team_cuts(w.db, team_id=other, competition_season_id=w.cs, as_of=AT)
    want_theirs, _ = independent(w, other, run_id, None)
    same(theirs, want_theirs, "for the rest of the league it is one more result")


def test_a_match_never_moves_the_league_its_own_rival_is_ranked_in(world: World) -> None:
    w = world
    computed = AT - timedelta(days=1)
    run_id = w.levels(computed, {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    team, rival = w.teams[1], w.teams[4]  # the rival is fifth of ten: the first of the middle third, one place under the strongest third
    (first, first_kickoff), _return = w.meetings(team, rival)
    # The ratings kept the match an hour before the kick-off the documents have, and in it the team itself fell to the bottom of the league:
    # read by the clock alone, its rival would climb one place - into the strongest third - for that very match.
    w.rate(run_id, computed, team, first, first_kickoff - timedelta(hours=1), 1000.0)
    league = rs.load(w.db, competition_season_id=w.cs, at=AT)
    assert (league.place(rival, first_kickoff).rank, league.place(rival, first_kickoff).third) == (4, "top")
    named = league.place(rival, first_kickoff, fixture_id=first)
    assert (named.rank, named.third) == (5, "mid")
    got = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
    want, left = independent(w, team, run_id, None)
    assert not left and [r for r, _s, _c in want["mid"]].count(rival) == 1 and [r for r, _s, _c in want["top"]].count(rival) == 1, \
        "the first match against the fifth of the league; the return, after the team's own fall, against the fourth"
    same(got, want, "the team whose own result must not move the league for its own match")


def test_a_match_that_kicks_off_at_the_same_moment_is_not_behind_it(world: World) -> None:
    w = world
    computed = AT - timedelta(days=1)
    run_id = w.levels(computed, {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    team, rival, neighbour = w.teams[1], w.teams[4], w.teams[3]  # the rival is fifth; the neighbour, fourth, is the last of the strongest third
    (first, first_kickoff), _return = w.meetings(team, rival)
    (elsewhere, _), _ = w.meetings(neighbour, w.teams[8])
    # On the same matchday, at the very same kick-off, the neighbour plays another match and falls to the bottom. Nobody knew that result
    # when the team's match began: the rival was still fifth.
    w.rate(run_id, computed, neighbour, elsewhere, first_kickoff, 1000.0)
    league = rs.load(w.db, competition_season_id=w.cs, at=AT)
    at_kickoff = league.place(rival, first_kickoff, fixture_id=first)
    assert (at_kickoff.rank, at_kickoff.third) == (5, "mid")
    assert league.place(rival, first_kickoff + timedelta(seconds=1), fixture_id=first).rank == 4, "one second later it is behind"
    got = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
    want, left = independent(w, team, run_id, None)
    assert not left and [r for r, _s, _c in want["mid"]].count(rival) == 1 and [r for r, _s, _c in want["top"]].count(rival) == 1
    same(got, want, "a result of the same kick-off is not known at that kick-off")


def test_with_only_a_run_computed_later_nothing_is_placed(world: World) -> None:
    w = world
    w.levels(AT + timedelta(minutes=1), {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    got = cuts.read_team_cuts(w.db, team_id=w.teams[2], competition_season_id=w.cs, as_of=AT)
    assert got.rival_thirds == () and (got.rival_strength.state, got.rival_strength.reason, got.rival_strength.basis) == ("sin_datos", rs.NO_RUN, None)
    assert len(cuts.read_team_cuts(w.db, team_id=w.teams[2], competition_season_id=w.cs, as_of=AT + timedelta(minutes=1)).rival_thirds) == 3


def test_before_the_documents_were_written_nothing_is_cut(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    w = world
    w.levels(T0 - timedelta(days=1), {t: 1700.0 - 30 * i for i, t in enumerate(w.teams)})
    load, asked = rs.load, []

    def counted(conn: psycopg.Connection[Any], **kw: Any) -> rs.LeagueStrength:
        asked.append(kw["at"])
        return load(conn, **kw)

    monkeypatch.setattr(rs, "load", counted)
    for team in w.teams[:4]:
        early = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=WRITTEN - timedelta(minutes=1))
        assert asked == [], "with no document in force there is nothing to split: the Elo is not even asked"
        split = early.rival_strength
        assert early.rival_thirds == (), "one minute before the pass wrote the document there is no series to split"
        assert (split.state, split.reason, split.sample, split.document_id, split.computed_at, dict(split.values), split.basis) == \
            ("sin_documento", "after_cutoff", 0, None, None, {}, None)
        on_time = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=WRITTEN)
        assert asked == [WRITTEN], "and when there is one, it is asked as known at the same moment"
        asked.clear()
        assert len(on_time.rival_thirds) == 3 and on_time.rival_strength.sample == 18
        assert all(c.document_id == on_time.halves.document_id and c.computed_at == WRITTEN for c in on_time.rival_thirds)


def test_the_strength_is_loaded_as_known_at_the_moment_and_can_be_shared_but_never_from_the_future(world: World) -> None:
    w = world
    computed = T0 - timedelta(days=1)
    run_id = w.run(computed)
    for i, team in enumerate(w.teams):
        w.old(run_id, computed, team, 1700.0 - 30 * i)
    late_fixture, late_kickoff = w.played(w.teams[0])[-1]
    w.rate(run_id, computed, w.teams[0], late_fixture, late_kickoff, 1111.0)  # a row that claims a kick-off after its own run: a guard's case
    w.old(run_id, computed, w.outsider, 3000.0)

    league = rs.load(w.db, competition_season_id=w.cs, at=AT)
    assert (league.competition_season_id, league.at, league.run, league.teams) == (w.cs, AT, ("elo-v2.0", run_id), frozenset(w.teams))
    assert set(league.histories) == set(w.teams), "the team from outside the season is not read"
    assert len(league.histories[w.teams[0]].ratings) == 13 and league.histories[w.teams[0]].ratings[-1] == 1111.0
    assert league.histories[w.teams[0]].position[late_fixture] == 12 and len(league.histories[w.teams[0]].position) == 13
    assert all(h.kickoffs == tuple(sorted(h.kickoffs)) for h in league.histories.values()), "oldest first"

    mid_season = rs.load(w.db, competition_season_id=w.cs, at=late_kickoff)
    assert mid_season.run == ("elo-v2.0", run_id) and len(mid_season.histories[w.teams[0]].ratings) == 12, \
        "a match that kicks off at the moment asked is not behind it"
    assert len(rs.load(w.db, competition_season_id=w.cs, at=late_kickoff + timedelta(seconds=1)).histories[w.teams[0]].ratings) == 13
    assert rs.load(w.db, competition_season_id=w.cs, at=T0 - timedelta(days=400)).run is None
    empty = rs.load(w.db, competition_season_id=-1, at=AT)
    assert (empty.run, empty.teams, dict(empty.histories)) == (("elo-v2.0", run_id), frozenset(), {})

    for team in w.teams[:3]:
        alone = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT)
        shared = cuts.read_team_cuts(w.db, team_id=team, competition_season_id=w.cs, as_of=AT, strength=league)
        assert shared == alone and len(shared.rival_thirds) == 3
    older = rs.load(w.db, competition_season_id=w.cs, at=AT - timedelta(hours=1))
    assert cuts.read_team_cuts(w.db, team_id=w.teams[0], competition_season_id=w.cs, as_of=AT, strength=older).rival_strength.sample == 18
    assert cuts.read_team_cuts(w.db, team_id=w.teams[0], competition_season_id=w.cs, as_of=None, strength=league).rival_strength.sample == 18
    for knows_more in (rs.load(w.db, competition_season_id=w.cs, at=AT + timedelta(seconds=1)), rs.load(w.db, competition_season_id=w.cs, at=None)):
        with pytest.raises(ValueError, match="knows more than the cut-off"):
            cuts.read_team_cuts(w.db, team_id=w.teams[0], competition_season_id=w.cs, as_of=AT, strength=knows_more)


def test_the_report_of_the_coming_matches_adds_up_and_only_reads(world: World) -> None:
    w = world
    run_id = moving_run(w, AT - timedelta(days=1))
    w.levels(AT + timedelta(hours=1), {t: 1500.0 + 30 * i for i, t in enumerate(w.teams)})  # computed after the moment asked: never read
    a, b, c = w.teams[0], w.teams[1], w.teams[2]
    db = w.db
    with db.cursor() as cur:  # the season's own coming match is a-b, eighty days ahead; a second one of a, and a postponed one that is not counted
        for home, away, days, group in ((a, c, 201, "scheduled"), (w.teams[3], w.teams[4], 202, "postponed")):
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                        "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'NS', %s)", (next(_ids), w.cs, home, away, T0 + timedelta(days=days), group))
    coming = [(a, b), (a, c)]

    def state() -> tuple[Any, ...]:
        return tuple(db.execute(q).fetchone() for q in (
            "SELECT count(*), max(computed_at) FROM analytics.stat_documents", "SELECT count(*), max(run_id) FROM features.elo_ratings",
            "SELECT count(*), max(id) FROM core.fixtures", "SELECT count(*), max(id) FROM raw.ingestion_runs"))

    before = state()
    db.execute("SET LOCAL transaction_read_only = on")
    r = cuts_report.report(db, at=AT, days=100, scope="season", min_sample=3)
    of = {t: cuts.read_team_cuts(db, team_id=t, competition_season_id=w.cs, as_of=AT) for t in (a, b, c)}
    one = cuts_report.one_team(db, team_id=a, competition_season_id=w.cs, at=AT, scope="season", min_sample=3)
    assert state() == before, "a read-only transaction, and nothing changed"

    assert (r["version"], r["cuts_version"], r["strength_version"]) == ("stats-cuts-report-v1", "stats-cuts-v2", "rival-strength-v1")
    assert (r["as_of"], r["days"], r["scope"], r["min_sample"], r["min_rated"], r["min_teams"]) == (AT.isoformat(), 100, "season", 3, 10, 8)
    assert (r["matches"], r["teams"], r["seasons"], r["seasons_without_strength_run"], r["elo_runs"]) == (2, 3, 1, 0, [f"elo-v2.0:{run_id}"]), \
        "a team that plays twice is one team; a postponed match is not a coming match; the run is the one computed by the moment asked"
    names = {t: cuts_report.named(x) for t, x in of.items()}
    for name in cuts_report.CUT_NAMES:
        assert r["cuts"][name] == dict(sorted(Counter(n[name].state for n in names.values()).items())), name
        assert sum(r["cuts"][name].values()) == 3
    usable = {t: cuts.available(list(n.values())) for t, n in names.items()}
    assert r["available_per_team"]["mean"] == round(sum(usable.values()) / 3, 3)
    assert r["available_per_match"]["mean"] == round(sum(usable[home] + usable[away] for home, away in coming) / 2, 3)
    assert r["available_per_team"]["distribution"] == {str(k): list(usable.values()).count(k) for k in range(7)} and min(usable.values()) >= 4
    split = r["rival_split"]
    assert split["series_matches"] == 54 and split["placed"] == sum(x.rival_strength.sample for x in of.values()) > 30
    assert split["placed_share"] == round(split["placed"] / 54, 4)
    assert split["by_third"] == {third: sum(int(x.rival_strength.values[third]) for x in of.values()) for third in rs.THIRDS}
    assert split["left_out"] == {"rival_pocas_partidas": sum(int(x.rival_strength.values.get("rival_pocas_partidas", 0)) for x in of.values()),
                                 "rival_sin_fuerza": 6}, "each of the three met twice the team the Elo never saw"
    assert split["by_state"] == {"ok": 3} and split["by_reason"] == {}
    assert sum(split["by_third"].values()) + sum(split["left_out"].values()) == 54

    assert (one["team_id"], one["competition_season_id"], one["as_of"], one["scope"]) == (a, w.cs, AT.isoformat(), "season")
    assert one["available"] == usable[a] and one["rival_strength"]["values"] == dict(of[a].rival_strength.values)
    assert one["cuts"]["rival_top"]["values"] == dict(of[a].rival_thirds[0].values) and one["cuts"]["rival_top"]["basis"] == f"elo-v2.0:{run_id}"
    said = script.render(r) + script.render_team(one)
    assert "Cortes disponibles (de 6 por equipo)" in said and "contra el tercio fuerte:" in said and "no es un pronóstico" in said
    assert f"corrida de fuerza elo-v2.0:{run_id}" in said and "el rival no tiene fuerza medida antes de ese partido: 6" in said

    last_five = cuts_report.one_team(db, team_id=a, competition_season_id=w.cs, at=AT, scope="u5", min_sample=3)
    assert last_five["scope"] == "u5" and last_five["rival_strength"]["values"]["matches"] == 5.0
    demanding = cuts_report.one_team(db, team_id=a, competition_season_id=w.cs, at=AT, scope="season", min_sample=10)
    assert (demanding["min_sample"], demanding["cuts"]["home"]["sample"], demanding["cuts"]["home"]["state"]) == (10, 9, "insuficiente")
    too_early = cuts_report.one_team(db, team_id=a, competition_season_id=w.cs, at=WRITTEN - timedelta(minutes=1), scope="season", min_sample=3)
    assert too_early["available"] == 0 and too_early["rival_strength"]["reason"] == "after_cutoff" and list(too_early["cuts"]) == ["home", "away", "halves"]

    quiet = cuts_report.report(db, at=AT, days=7, scope="season", min_sample=3)
    assert (quiet["matches"], quiet["teams"], quiet["seasons"], quiet["elo_runs"]) == (0, 0, 0, [])
    assert quiet["available_per_team"]["mean"] is None and quiet["available_per_match"]["mean"] is None
    assert quiet["rival_split"]["placed_share"] is None and "SIN DATO" in script.render(quiet)
    strict = cuts_report.report(db, at=AT, days=100, scope="u5", min_sample=4)
    assert strict["scope"] == "u5" and strict["min_sample"] == 4 and strict["rival_split"]["series_matches"] == 15
    last = {t: cuts_report.named(cuts.read_team_cuts(db, team_id=t, competition_season_id=w.cs, scope="u5", as_of=AT, min_sample=4)) for t in (a, b, c)}
    assert strict["cuts"] == {name: dict(sorted(Counter(n[name].state for n in last.values()).items())) for name in cuts_report.CUT_NAMES}
    loose = cuts_report.report(db, at=AT, days=100, scope="u5", min_sample=1)
    assert strict["cuts"] != r["cuts"] and loose["cuts"] != strict["cuts"], "another scope and another minimum are another report"
    early = cuts_report.report(db, at=WRITTEN - timedelta(minutes=1), days=100, scope="season", min_sample=3)
    assert early["teams"] == 3 and early["cuts"] == {name: {"sin_datos" if name == "halves" else "sin_documento": 3} for name in cuts_report.CUT_NAMES}, \
        "one minute before the pass wrote them no cut is read, and a third that was not cut says what the split says"
    assert early["available_per_team"]["mean"] == 0.0 and early["rival_split"]["by_reason"] == {"after_cutoff": 3}
    assert early["rival_split"]["by_state"] == {"sin_documento": 3}
    assert (early["rival_split"]["series_matches"], early["rival_split"]["placed_share"]) == (0, None)


def test_the_command_end_to_end(migrated_database: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["--dsn", migrated_database, "--days", "3", "--at", "2026-10-15T12:00:00+00:00", "--scope", "u10", "--min-sample", "5",
                        "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert (doc["version"], doc["as_of"], doc["days"], doc["scope"], doc["min_sample"]) == \
        ("stats-cuts-report-v1", "2026-10-15T12:00:00+00:00", 3, "u10", 5), "what it was asked for, not the defaults"
    assert script.main(["--dsn", migrated_database, "--json"]) == 0
    default = json.loads(capsys.readouterr().out)
    assert (default["days"], default["scope"], default["min_sample"]) == (7, "season", 3)
    assert script.main(["--dsn", migrated_database, "--at", "2026-10-15T12:00:00+00:00"]) == 0
    said = capsys.readouterr().out
    assert said.startswith("Cortes de las estadísticas · stats-cuts-report-v1 (stats-cuts-v2, rival-strength-v1) · momento 2026-10-15T12:00:00+00:00")
    assert script.main(["--dsn", migrated_database, "--team", "999001", "--season", "999002", "--at", "2026-10-15T12:00:00+00:00", "--json"]) == 0
    team = json.loads(capsys.readouterr().out)
    assert (team["team_id"], team["competition_season_id"], team["available"]) == (999001, 999002, 0)
    assert team["rival_strength"]["state"] == "sin_documento" and team["cuts"]["home"]["state"] == "sin_documento"
    assert script.main(["--dsn", migrated_database, "--team", "999001", "--season", "999002"]) == 0
    assert "Cortes del equipo 999001 en la competición-temporada 999002" in capsys.readouterr().out
    with psycopg.connect(migrated_database, options=script.READ_ONLY) as as_the_command, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        as_the_command.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at WHERE false")
