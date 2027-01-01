"""A league that splits, in a real database (IA-699): the days between the last match of its table and the first of its groups, when no match is left on the
calendar, still say how it ends; and once the provider lists the groups, the same table goes on with them. The transaction of each test is rolled back."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import psycopg
import pytest

from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions import season_outlook as so

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 20, 12, tzinfo=UTC)
CLUBS = list(range(69901, 69913))
COMP, NOW, BEFORE = 69901, 69902, 69901
LEAGUE, SIMS = 119, 200
"""Denmark: twelve clubs twice, and then six and six twice more."""


def rounds(clubs: Sequence[int], legs: int) -> list[list[tuple[int, int]]]:
    ring, n = list(clubs), len(clubs)
    out = []
    for leg in range(legs):
        for r in range(n - 1):
            turn = [ring[0], *(ring[1 + (k + r) % (n - 1)] for k in range(n - 1))]
            out.append([(turn[i], turn[-1 - i]) if (leg + r + i) % 2 == 0 else (turn[-1 - i], turn[i]) for i in range(n // 2)])
    return out


class World:
    def __init__(self, db: psycopg.Connection[Any]) -> None:
        self.db, self.next, self.rng = db, 69_900_000, np.random.default_rng(3)

    def add(self, cs: int, label: str, day: datetime, matches: Sequence[tuple[int, int]], *, played: bool) -> None:
        for h, a in matches:
            self.next += 1
            self.db.execute("INSERT INTO core.fixtures (id, provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, status_short, status_group, "
                            "created_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                            (self.next, self.next, cs, h, a, day, label, "FT" if played else "NS", "finished" if played else "scheduled", day - timedelta(days=90)))
            if played:
                self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)",
                                (self.next, int(self.rng.poisson(1.9 - (h - CLUBS[0]) * 0.09)), int(self.rng.poisson(1.6 - (a - CLUBS[0]) * 0.08)), day + timedelta(hours=2)))


@pytest.fixture
def league(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    """The season before, whole, and the 22 rounds of this one, the last of them three days ago."""
    monkeypatch.setenv(store.SWITCH, "shadow")
    db.execute("INSERT INTO core.competitions (id, provider_league_id, name, country, type, entity_scope, competition_type) "
               "VALUES (%s, %s, 'Superliga', 'Denmark', 'league', 'club', 'domestic_league')", (COMP, LEAGUE))
    for cs, year in ((BEFORE, 2025), (NOW, 2026)):
        db.execute("INSERT INTO core.competition_seasons (id, competition_id, season) VALUES (%s, %s, %s)", (cs, COMP, year))
    for t in CLUBS:
        db.execute("INSERT INTO core.teams (id, provider_team_id, name) VALUES (%s, %s, %s)", (t, t, f"Club {t}"))
    world = World(db)
    for cs, last in ((BEFORE, AT - timedelta(days=330)), (NOW, AT - timedelta(days=3))):
        every = rounds(CLUBS, 2)
        for r, matches in enumerate(every, 1):
            world.add(cs, f"Regular Season - {r}", last - timedelta(days=6 * (len(every) - r)), matches, played=True)
    yield world


def told(world: World) -> tuple[store.Prepared, dict[str, Any], dict[str, Any]]:
    prepared = store.prepare(world.db, LEAGUE, 2026, at=AT, sims=SIMS)
    assert prepared is not None
    outlook = store.compute(prepared)["outlook"]
    [table] = outlook["content"]["tables"]
    return prepared, outlook, table


def test_with_no_match_on_the_calendar_the_groups_are_the_ones_of_the_table(league: World) -> None:
    prepared, outlook, table = told(league)
    assert prepared.wanted == {} and prepared.finishing == set(CLUBS) and prepared.model["n_train"] == 264
    assert (outlook["sims"], outlook["content"]["without"], table["left"], table["has_split"]) == (SIMS, [], 0, False)
    champion = [z["kind"] for z in table["zones"]].index("champion")
    shares = [t["zones"][champion] for t in table["teams"]]
    assert sum(shares) == pytest.approx(1, abs=0.01) and shares[6:] == [0] * 6 and max(shares[:3]) > 0.3
    assert (LEAGUE, 2026) not in store.live_seasons(league.db, rl.library(), AT), "the step of the engine does not read it: ``last_word`` does"


def test_the_days_until_the_groups_are_listed_are_told_too(league: World) -> None:
    """The step of the engine reads the seasons with a match ahead: this one has none, and had figures a week ago."""
    eve = store.prepare(league.db, LEAGUE, 2026, at=AT - timedelta(days=5), sims=SIMS)
    assert eve is not None and store.write(league.db, store.compute(eve), code_version="test") is not None
    assert store.last_word(league.db, at=AT, sims=SIMS) == {"seasons": 1, "written": 1, "errors": []}
    row = so.newest(league.db, NOW)
    assert row is not None and (row["as_of"], row["sims"]) == (AT, SIMS) and row["content"]["tables"][0]["left"] == 0


def test_once_the_groups_are_listed_it_is_the_same_table(league: World) -> None:
    _, _, before = told(league)
    order = [t["team"] for t in before["teams"]]
    for name, clubs in (("Championship Round", order[:6]), ("Relegation Round", order[6:])):
        for r, matches in enumerate(rounds(clubs, 2), 1):
            league.add(NOW, f"{name} - {r}", AT + timedelta(days=7 * r), matches, played=False)
    prepared, _, table = told(league)
    assert len(prepared.wanted) == 60
    assert (table["key"], table["has_split"], table["left"]) == (before["key"], True, 60) and [t["team"] for t in table["teams"]] == order
    assert all(t["left"] == 10 and t["played"] == 22 and t["next"] is not None for t in table["teams"])
    lines = [z["kind"] for z in table["zones"]]
    assert lines == [z["kind"] for z in before["zones"]]
    for t in table["teams"][6:]:
        assert t["decided"][lines.index("champion")] == "out"
    assert sum(t["zones"][lines.index("relegation")] for t in table["teams"][6:]) == pytest.approx(2, abs=0.01)
