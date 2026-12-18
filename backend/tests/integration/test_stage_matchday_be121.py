"""PM-05-08 (BE-121): the competition page's «Jornada X de Y», against the real schema.

The world of ``test_competition_phases_db`` (six sides; the Apertura's 5 rounds played and its final; the Clausura's first 3 rounds
played and its round 4 to come, with round 5 not published yet), plus the season before with both stages whole. The Clausura says
nothing while its calendar is published in parts, and «Jornada 4 de 5» once it is whole; the Apertura, over, says «5 de 5»; with
``FBI_MATCH_IMPORTANCE_FACTS`` off no table says anything.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import psycopg
import pytest

from fbi.api.services import center
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_competition_phases_db import CLAUSURA, NOW, WEEK, build, rr

BEFORE = 2025


@pytest.fixture()
def clock() -> Iterator[None]:
    set_clock(FrozenClock(NOW))
    yield
    set_clock(SystemClock())


def sides(db: psycopg.Connection) -> list[int]:
    with db.cursor() as cur:
        cur.execute("SELECT id FROM core.teams WHERE provider_team_id BETWEEN 992391 AND 992396 ORDER BY provider_team_id")
        return [int(r[0]) for r in cur.fetchall()]


def fixture(db: psycopg.Connection, provider_id: int, cs: int, home: int, away: int, ko: datetime, label: str, done: bool) -> None:
    db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, round, "
               "status_short, status_group) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
               (provider_id, cs, home, away, ko, label, "FT" if done else "NS", "finished" if done else "scheduled"))


def season_before(db: psycopg.Connection, competition: int) -> None:
    """The season before: the same six sides, an Apertura and a Clausura of 5 rounds each, all played."""
    with db.cursor() as cur:
        cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, %s, false) RETURNING id",
                    (competition, BEFORE))
        cs = scalar(cur)
    team = sides(db)
    n = 99238000
    for phase, start in (("Apertura", datetime(2025, 1, 17, 20, tzinfo=UTC)), ("Clausura", datetime(2025, 7, 25, 20, tzinfo=UTC))):
        for r, pairs in enumerate(rr(list(range(6))), 1):
            for h, a in pairs:
                n += 1
                fixture(db, n, cs, team[h], team[a], start + (r - 1) * WEEK, f"{phase} - {r}", True)


def current_round(db: psycopg.Connection, seed: Seed, cs: int, rounds: list[str]) -> None:
    db.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, params, fetched_at, http_status, file_path, bytes) "
               "VALUES ('be121-current-round', %s, '/fixtures/rounds', '{}', %s, 200, 'x', 1)", (seed.run_id, NOW))
    db.execute("INSERT INTO core.season_current_round (competition_season_id, observed_at, rounds, payload_hash, normalizer_version) "
               "VALUES (%s, %s, %s, 'be121-current-round', 'test')", (cs, NOW, rounds))


def clausura_round_five(db: psycopg.Connection, cs: int) -> None:
    team = sides(db)
    for i, (h, a) in enumerate(rr(list(range(6)))[4]):
        fixture(db, 99239900 + i, cs, team[h], team[a], CLAUSURA + 4 * WEEK, "Clausura - 5", False)


def matchdays(db: psycopg.Connection, competition: int) -> dict[str, tuple[int, int, str] | None]:
    t = center.competition_table(db, competition).data
    assert t is not None
    return {x.label: None if x.matchday is None else (x.matchday.current, x.matchday.total, x.matchday.basis) for x in t.tables}


def test_jornada_x_de_y_only_with_the_whole_calendar_of_the_stage(db: psycopg.Connection, seed: Seed, clock: None,
                                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_MATCH_IMPORTANCE_FACTS", "1")
    ids = build(db)
    season_before(db, ids["competition"])
    current_round(db, seed, ids["cs"], ["Clausura - 4"])
    assert matchdays(db, ids["competition"]) == {"Apertura": (5, 5, "stage_finished"), "Clausura": None}, (
        "the Clausura's round 5 is not on the calendar yet: 4 of its 5 rounds published, so no «de Y»")
    clausura_round_five(db, ids["cs"])
    assert matchdays(db, ids["competition"]) == {"Apertura": (5, 5, "stage_finished"), "Clausura": (4, 5, "current_round")}


def test_with_the_importance_facts_off_no_table_says_its_match_day(db: psycopg.Connection, seed: Seed, clock: None,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_MATCH_IMPORTANCE_FACTS", raising=False)
    ids = build(db)
    season_before(db, ids["competition"])
    current_round(db, seed, ids["cs"], ["Clausura - 4"])
    clausura_round_five(db, ids["cs"])
    assert matchdays(db, ids["competition"]) == {"Apertura": None, "Clausura": None}


def test_a_match_s_own_tables_leave_it_null(db: psycopg.Connection, seed: Seed, clock: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_MATCH_IMPORTANCE_FACTS", "1")
    ids = build(db)
    season_before(db, ids["competition"])
    current_round(db, seed, ids["cs"], ["Clausura - 4"])
    clausura_round_five(db, ids["cs"])
    body = center.match_center(db, ids["clausura_match"]).data
    assert body is not None and body.standings_tables and all(t.matchday is None for t in body.standings_tables)


def test_x_follows_the_newest_current_round_the_provider_gave(db: psycopg.Connection, seed: Seed, clock: None,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """X is the provider's current round as stored, not a count of the results: the newest row of ``core.season_current_round``."""
    monkeypatch.setenv("FBI_MATCH_IMPORTANCE_FACTS", "1")
    ids = build(db)
    season_before(db, ids["competition"])
    clausura_round_five(db, ids["cs"])
    current_round(db, seed, ids["cs"], ["Clausura - 4"])
    db.execute("INSERT INTO core.season_current_round (competition_season_id, observed_at, rounds, payload_hash, normalizer_version) "
               "VALUES (%s, %s, %s, 'be121-current-round', 'test')", (ids["cs"], NOW + timedelta(days=3), ["Clausura - 5"]))
    assert matchdays(db, ids["competition"])["Clausura"] == (5, 5, "current_round")
