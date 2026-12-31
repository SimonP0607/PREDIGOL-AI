"""Today, for Home (plan UX, A9) in a real database: the matches around today with the likely result PrediGol forecast, labelled,
one line of the reading and the suggested leagues; and why the day has no published pick - from the published set's own funnel,
never from evaluation picks. The transaction is rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reading as reading_service
from fbi.api.services import today as service
from fbi.picks.daily import DAY_TZ
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)

pytestmark = pytest.mark.integration


def client(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, *, forecast: bool = True,
           reading: bool = True) -> TestClient:
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "1" if forecast else "0")
    monkeypatch.setenv(reading_service.USERS_SWITCH, "1" if reading else "0")
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def noon_today() -> datetime:
    """Noon of the product day (Bogotá) now: a match of «today» whatever the hour the test runs."""
    return datetime.combine(datetime.now(UTC).astimezone(DAY_TZ).date(), time(12, 0), tzinfo=DAY_TZ)


def other_competition(db: psycopg.Connection[Any], seed: Seed) -> int:
    comp = scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, "
                             "is_tracked) VALUES (999001, 'Liga de Prueba', 'league', 'club', 'domestic_league', true) "
                             "RETURNING id"))
    return int(scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2025) RETURNING id",
                                 (comp,))))


def test_the_matches_around_today_with_the_forecast_labelled_a_line_of_the_reading_and_the_suggested_leagues(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    now = datetime.now(UTC)
    upcoming = world.fixture(now + timedelta(hours=3))
    for model in ("poisson", "dixon_coles"):
        world.predict_all(upcoming, model)
    # IA-394: Home shows a calibrated forecast only - a champion that weighs the model and the market alike, the price the model's
    world.champion("1X2", "dixon_coles", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
    world.consensus(upcoming, "1X2", "0", {"Home": 0.50, "Draw": 0.26, "Away": 0.24}, as_of=now - timedelta(minutes=100))
    world.write(upcoming, at=now - timedelta(hours=1))
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s)",
               (upcoming, now - timedelta(hours=2), now - timedelta(hours=2), "b" * 64,
                Jsonb({"fixture": {"home": {"name": "Manchester United"}, "away": {"name": "Liverpool"}},
                       "stakes": {"away": {"rank": 1, "pressure": "title"}},
                       "schedule": {"calendar": {"complete": True},
                                    "home": {"rest_days": 3, "matches_last_14d": 4},
                                    "away": {"next_match": {"days_after": 3.5, "competition": "UEFA Champions League"}}},
                       "scenarios": {"table": {"after": {"draw": {"home": {"points": 30}, "away": {"points": 31}}}}}})))
    finished = world.fixture(now - timedelta(hours=20))
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (finished,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 2, 1)", (finished,))
    season = other_competition(db, seed)
    elsewhere = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
        "VALUES (9900001, %s, %s, %s, %s) RETURNING id",
        (season, seed.away_team_id, seed.home_team_id, now + timedelta(hours=5)))))

    r = client(db, monkeypatch).get("/api/v1/today")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    data = body["data"]
    matches = {m["fixture_id"]: m for m in data["matches"]["data"]}
    assert {upcoming, finished, elsewhere} <= set(matches)
    up = matches[upcoming]
    assert up["suggested"] is True, "the Premier League is one of the suggested leagues"
    said = up["forecast"]
    assert (said["outcome"], said["probability"], said["calibrated"]) == ("home", "0.500000", True)
    # the three outcomes of the same forecast, as the match's own page has them (UX-618)
    assert said["home"] == said["probability"] and sum(Decimal(said[side]) for side in ("home", "draw", "away")) == 1
    assert up["has_reading"] is True
    assert up["headline"]["code"] == "stakes_pressure" and up["headline"]["params"]["pressure"] == "title"
    assert up["headline"]["params"]["team"] == "Liverpool" and up["headline"]["ref"] == "packet:stakes.away"
    # Home's «Contexto»: what is at stake, the rest and the next match - never the table after each result (the reading's)
    assert [(f["code"], f["params"].get("side")) for f in up["context"]] == [
        ("stakes_pressure", "away"), ("rest_days", "home"), ("next_match", "away")]
    rest = up["context"][1]
    assert rest["params"] == {"side": "home", "team": "Manchester United", "days": 3.0, "matches_14d": 4, "at_most": False}
    assert rest["ref"] == "packet:schedule.home"
    done = matches[finished]
    assert (done["goals_home"], done["goals_away"], done["status"]) == (2, 1, "FT")
    assert done["context"] == [], "a match already played has no context to tell"
    other = matches[elsewhere]
    assert other["suggested"] is False and other["has_reading"] is False and other["forecast"] is None
    assert other["context"] == []
    assert "Premier League" in [c["name"] for c in data["suggested"]] and data["suggested_team"] == "Colombia"
    kickoffs = [m["kickoff_at"] for m in data["matches"]["data"]]
    assert kickoffs == sorted(kickoffs), "kick-off order: the reader's day is cut in the reader's zone"

    # the owner's switches: off, the forecast and the reading's line are gone from the list too
    hidden = client(db, monkeypatch, forecast=False, reading=False).get("/api/v1/today").json()["data"]
    up = next(m for m in hidden["matches"]["data"] if m["fixture_id"] == upcoming)
    assert up["forecast"] is None and up["headline"] is None and up["has_reading"] is False and up["context"] == []


def test_home_reads_the_newest_packet_of_each_match(db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    """One packet per match - the newest known - as the match's own reading takes it; read through the packets' index (UX
    A13: about 50 packets a match in production, and reading all of them took longer than the API allows)."""
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    now = datetime.now(UTC)
    upcoming = world.fixture(now + timedelta(hours=3))
    for n, (hours, pressure) in enumerate(((5, "title"), (1, "relegation"), (3, "europe"))):
        db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content) "
                   "VALUES (%s, 'packet-v8', %s, %s, %s, %s)",
                   (upcoming, now - timedelta(hours=hours), now - timedelta(hours=hours), f"{n}" * 64,
                    Jsonb({"fixture": {"home": {"name": "A"}, "away": {"name": "B"}},
                           "stakes": {"away": {"rank": 18, "pressure": pressure}}})))
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s)",
               (upcoming, now + timedelta(hours=1), now + timedelta(hours=1), "9" * 64,
                Jsonb({"fixture": {}, "stakes": {"away": {"rank": 1, "pressure": "promotion"}}})))  # not known yet
    data = client(db, monkeypatch).get("/api/v1/today").json()["data"]
    up = next(m for m in data["matches"]["data"] if m["fixture_id"] == upcoming)
    assert up["headline"]["params"]["pressure"] == "relegation", "the newest packet known now, not a later one"


def test_a_live_match_carries_its_stoppage_time_and_a_shootout_result_its_shootout(
        db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
        monkeypatch: pytest.MonkeyPatch) -> None:
    """Plan Inicio, 2.2: the row says «90+4'» and «Final (pen.)» with the shoot-out, from the same data every screen has."""
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    now = datetime.now(UTC)
    playing = world.fixture(now - timedelta(minutes=100))
    db.execute("UPDATE core.fixtures SET status_short = '2H', status_group = 'live' WHERE id = %s", (playing,))
    db.execute("INSERT INTO core.fixture_live_states (fixture_id, observed_at, status_short, elapsed, extra, goals_home, "
               "goals_away, payload_hash) VALUES (%s, %s, '2H', 90, 4, 1, 0, %s)",
               (playing, now - timedelta(seconds=30), seed.payload_hash))
    done = world.fixture(now - timedelta(hours=5))
    db.execute("UPDATE core.fixtures SET status_short = 'PEN', status_group = 'finished' WHERE id = %s", (done,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, et_goals_home, et_goals_away, "
               "pen_home, pen_away) VALUES (%s, 1, 1, 0, 0, 4, 3)", (done,))
    matches = {m["fixture_id"]: m for m in client(db, monkeypatch).get("/api/v1/today").json()["data"]["matches"]["data"]}
    assert (matches[playing]["elapsed"], matches[playing]["extra"]) == (90, 4)
    assert matches[playing]["pens_home"] is None
    assert (matches[done]["status"], matches[done]["pens_home"], matches[done]["pens_away"]) == ("PEN", 4, 3)
    assert matches[done]["extra"] is None


def test_a_weekend_of_matches_never_cuts_today_off(db: psycopg.Connection[Any], seed: Seed,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """Plan UX, A13's baseline (26 Oct 2026, 10:15 UTC): 607 matches of the followed competitions in the window on a Monday.
    The board, read in kick-off order, was once cut at 300 - the oldest results stayed and today's matches went."""
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    now = datetime.now(UTC)
    db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, "
               "kickoff_at, status_group, status_short) SELECT 9950000 + g, %s, %s, %s, %s - make_interval(mins => g), "
               "'finished', 'FT' FROM generate_series(1, 400) g",
               (seed.season_id, seed.home_team_id, seed.away_team_id, now - timedelta(hours=20)))
    upcoming = int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
        "VALUES (9950999, %s, %s, %s, %s) RETURNING id",
        (seed.season_id, seed.home_team_id, seed.away_team_id, now + timedelta(hours=3)))))
    data = client(db, monkeypatch).get("/api/v1/today").json()["data"]
    ids = [m["fixture_id"] for m in data["matches"]["data"]]
    assert upcoming in ids, "today's match is on the board, after the 400 results of yesterday"
    assert len(ids) >= 401


def test_a_day_without_published_picks_says_why_from_the_published_sets_funnel(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    world.fixture(noon_today())
    api = client(db, monkeypatch)
    no_pick = api.get("/api/v1/today").json()["data"]["no_pick"]
    assert no_pick["status"] == "ok"
    reason = no_pick["data"]
    assert reason["state"] == "none" and reason["reason"] == "no_qualified_candidates" and reason["matches"] >= 1
    assert reason["day"] == noon_today().date().isoformat()
    # the Picks page asks for the reason alone: the same answer, without the matches
    alone = api.get("/api/v1/today/no-pick")
    assert alone.status_code == 200 and alone.json()["status"] == "ok"
    assert alone.json()["data"] == reason


def test_a_day_without_matches_says_so(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db.execute("UPDATE core.competitions SET is_tracked = false")
    body = client(db, monkeypatch).get("/api/v1/today").json()["data"]
    assert body["matches"]["status"] == "empty" and body["matches"]["code"] == "no_matches"
    assert body["no_pick"]["data"]["state"] == "none" and body["no_pick"]["data"]["reason"] == "no_matches"


def test_the_furthest_stage_and_its_commonest_reason() -> None:
    from collections import Counter

    from fbi.picks.funnel import Stage
    stages = [Stage("data", 9, 7, Counter({"too_close_to_kickoff": 2})), Stage("market", 7, 5, Counter({"no_price": 2})),
              Stage("model", 5, 5), Stage("calibration", 5, 4, Counter({"no_interval": 1})),
              Stage("value", 4, 1, Counter({"non_positive_ev": 3})), Stage("risk", 1, 0, Counter({"odds_above_cap": 1})),
              Stage("context", 0, 0), Stage("selection", 0, 0)]
    assert service.deepest(stages) == ("risk", "odds_above_cap"), "the furthest stage anything entered"
    assert service.deepest([Stage("data", 0, 0)]) == (None, None)


INTELLIGENCE = ("picks", "intel", "models", "ai", "market", "core", "raw")
CHANGES_SQL = """
SELECT schemaname || '.' || relname AS t, n_tup_ins + n_tup_upd + n_tup_del AS n
  FROM pg_stat_xact_user_tables WHERE schemaname = ANY(%(s)s)
"""


def changes(db: psycopg.Connection[Any]) -> dict[str, int]:
    """What this transaction has inserted, updated or deleted so far in each table of PrediGol Intelligence and its data."""
    return {str(r[0]): int(r[1]) for r in db.execute(CHANGES_SQL, {"s": list(INTELLIGENCE)}).fetchall()}


def test_the_layer_for_readers_consumes_the_intelligence_and_never_alters_it(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """Plan UX, A9: Inicio, the day's reason and a match's reading read; not a row of a pick, a candidate, a decision, a
    forecast, a packet or the data changes while they answer (the rule that picks is the same before and after)."""
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    now = datetime.now(UTC)
    upcoming = world.fixture(now + timedelta(hours=3))
    for model in ("poisson", "dixon_coles"):
        world.predict_all(upcoming, model)
    world.write(upcoming, at=now - timedelta(hours=1))
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content) "
               "VALUES (%s, 'packet-v8', %s, %s, %s, %s)",
               (upcoming, now - timedelta(hours=2), now - timedelta(hours=2), "c" * 64,
                Jsonb({"fixture": {"home": {"name": "A"}, "away": {"name": "B"}}})))
    before = changes(db)
    assert before.get("ai.match_packets", 0) >= 1, "the transaction's own writes are counted"
    api = client(db, monkeypatch)
    for path in ("/api/v1/today", "/api/v1/today/no-pick", f"/api/v1/matches/{upcoming}/reading",
                 f"/api/v1/matches/{upcoming}/forecast"):
        assert api.get(path).status_code == 200, path
    after = changes(db)
    altered = {t: after[t] - before.get(t, 0) for t in after if after[t] != before.get(t, 0)}
    assert altered == {}, f"the reader's layer wrote to {altered}"
