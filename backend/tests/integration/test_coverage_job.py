"""PM-02-03: the nightly recalculation of the availability matrix on a real database - the facts of each match (rule 1: both teams),
the cells graded by ``coverage-levels-v1``, the season before inherited (rule 2), the one-match competitions pooled (rule 3), a level
lowered only on the second miss (rule 4), the provider's «no» (rule 5), the history of changes, and a second pass that changes nothing."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from itertools import count
from typing import cast

import psycopg
import pytest

import fbi.coverage.job as job
from fbi.coverage import depth, levels
from fbi.odds.quote_taxonomy import sync_definitions

pytestmark = pytest.mark.integration
NOW = datetime(2026, 11, 22, 8, 0, tzinfo=UTC)  # a Sunday: the full pass
_ids = count(900_000)


@pytest.fixture()
def conn(migrated_database: str) -> Iterator[psycopg.Connection]:
    with psycopg.connect(migrated_database) as c:
        for t in ("analytics.coverage_cells", "analytics.market_availability", "analytics.coverage_fixture_facts",
                  "analytics.coverage_changes"):
            c.execute(f"DELETE FROM {t}")
        c.execute("UPDATE core.competitions SET is_tracked = false")
        c.commit()
        yield c


def one(c: psycopg.Connection, sql: str, params: tuple[object, ...] | None = None) -> int:
    row = c.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


def payload(c: psycopg.Connection) -> str:
    h = f"cov-{next(_ids)}"
    run = one(c, "INSERT INTO raw.ingestion_runs (job_name, job_type, status) VALUES ('t', 't', 'completed') RETURNING id")
    c.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, fetched_at, http_status, file_path, bytes) "
              "VALUES (%s, %s, '/x', now(), 200, 'x', 1)", (h, run))
    return h


def competition(c: psycopg.Connection, league: int, kind: str = "domestic_league") -> int:
    return one(c, "INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type, is_tracked) "
                  "VALUES (%s, %s, 'league', 'club', %s, true) RETURNING id", (league, f"L{league}", kind))


def season(c: psycopg.Connection, comp: int, year: int) -> int:
    return one(c, "INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, %s) RETURNING id", (comp, year))


def teams(c: psycopg.Connection) -> tuple[int, int]:
    a = one(c, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'A') RETURNING id", (next(_ids),))
    b = one(c, "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'B') RETURNING id", (next(_ids),))
    return a, b


SINCE_EVER = datetime(2026, 9, 1, tzinfo=UTC)
"""When the matches of a competition followed since before the odds window were stored."""


def match(c: psycopg.Connection, cs: int, kickoff: datetime, *, corners: tuple[int | None, int | None] = (5, 4),
          events: bool = True, lineups: bool = True, books: int = 0, h: str, stored: datetime = SINCE_EVER) -> int:
    home, away = teams(c)
    fid = one(c, "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                 "status_short, status_group, created_at) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished', %s) RETURNING id",
              (next(_ids), cs, home, away, kickoff, stored))
    c.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away) "
              "VALUES (%s, 1, 0, 0, 0)", (fid,))
    for side, value in zip(("home", "away"), corners, strict=True):
        c.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, corners, shots, yellow_cards, payload_hash, "
                  "fetched_at) VALUES (%s, %s, 'api-football', %s, 10, 2, %s, now())", (fid, side, value, h))
    if events:
        c.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, event_type, payload_hash, fetched_at) "
                  "VALUES (%s, 'api-football', 0, 10, 'home', 'Goal', %s, now())", (fid, h))
    if lineups:
        for side in ("home", "away"):
            c.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) "
                      "VALUES (%s, %s, 'api-football', %s, now())",
                      (fid, side, h))
    for b in range(books):
        book = one(c, "INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, 'b') "
                      "ON CONFLICT (provider_bookmaker_id) DO UPDATE SET name = EXCLUDED.name RETURNING id", (7000 + b,))
        for sel in ("Home", "Draw", "Away"):
            c.execute("INSERT INTO market.final_prematch_odds (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, "
                      "provider_update_at, minutes_to_ko, fetched_at, payload_hash) "
                      "VALUES (%s, %s, '1X2', %s, 0, 2.5, %s, 10, %s, %s)",
                      (fid, book, sel, kickoff - timedelta(hours=1), kickoff - timedelta(minutes=30), h))
    return fid


def cell(c: psycopg.Connection, cs: int, datum: str) -> tuple[object, ...]:
    row = c.execute("SELECT level, measured_level, missed, provisional, reason, n_finished, n_with_data, pooled_seasons, declared_flag "
                    "FROM analytics.coverage_cells WHERE competition_season_id = %s AND datum = %s", (cs, datum)).fetchone()
    assert row is not None, (cs, datum)
    return tuple(row)


def market(c: psycopg.Connection, cs: int, key: str) -> tuple[object, ...]:
    row = c.execute("SELECT level, n_window, n_priced, median_books, n_settleable, reason FROM analytics.market_availability "
                    "WHERE competition_season_id = %s AND market_key = %s", (cs, key)).fetchone()
    assert row is not None, (cs, key)
    return tuple(row)


def test_a_full_pass_grades_every_cell_inherits_and_then_changes_nothing(conn: psycopg.Connection) -> None:
    c = conn
    sync_definitions(c)
    h = payload(c)
    comp = competition(c, 990001)
    old, new = season(c, comp, 2025), season(c, comp, 2026)
    # last season: 40 matches before the odds window, corners for both teams in 39 (one has a side missing: not a zero, not there)
    for i in range(40):
        match(c, old, datetime(2025, 3, 1, tzinfo=UTC) + timedelta(days=i), corners=(5, None) if i == 0 else (5, 4), h=h)
    # this season: 6 matches in the window, priced by 6 houses: short of sample, the season before is inherited, provisional
    for i in range(6):
        match(c, new, datetime(2026, 10, 10, tzinfo=UTC) + timedelta(days=i), books=6, h=h)
    c.execute("INSERT INTO raw.league_coverage (provider_league_id, season, events, lineups, statistics_fixtures, statistics_players, "
              "odds, payload_hash, observed_at) VALUES (990001, 2026, true, true, true, false, true, %s, now())", (h,))
    c.commit()

    r = job.run_pass(c, now=NOW)
    assert r.full and r.stopped is None and r.graded == 2
    assert r.cells == 2 * 10 and r.markets == 2 * 9

    assert cell(c, old, "corners")[:7] == ("A", "A", False, False, None, 40, 39)
    assert cell(c, old, "events")[0] == "A"
    assert cell(c, old, "xg")[:2] == ("D", "D")              # nobody sent xG
    assert cell(c, old, "player_stats")[0] == "D"
    # rule 2: six matches inherit the season before, provisional
    assert cell(c, new, "corners")[:5] == ("A", "A", False, True, "heredado")
    # rule 5: the provider says it does not deliver player statistics and none arrived: D, not inherited
    assert cell(c, new, "player_stats")[:5] == ("D", "D", False, False, "no_entregado")
    assert cell(c, new, "player_stats")[8] is False
    # markets: the season before has no odds window; this one 6 matches, all priced by 6 houses: short of sample
    assert market(c, old, "1X2")[0:3] == ("MI", 0, 0) and market(c, old, "1X2")[5] == "sin_ventana"
    lvl, n_window, n_priced, books, settleable, _ = market(c, new, "1X2")
    assert (n_window, n_priced, float(str(books)), settleable) == (6, 6, 6.0, 6)
    assert lvl == "MI"
    assert market(c, new, "corners")[1:3] == (6, 0)          # nothing priced on corners

    changes = one(c, "SELECT count(*) FROM analytics.coverage_changes WHERE reason = 'primera_medida'")
    assert changes == 2 * 19
    facts = one(c, "SELECT count(*) FROM analytics.coverage_fixture_facts")
    assert facts == 46
    # idempotent: the same data again changes no level and appends nothing
    r2 = job.run_pass(c, now=NOW + timedelta(minutes=5))
    assert r2.changes == 0 and r2.odds_facts == 0
    assert one(c, "SELECT count(*) FROM analytics.coverage_changes") == changes
    assert cell(c, old, "corners")[:7] == ("A", "A", False, False, None, 40, 39)


def test_a_level_goes_down_only_on_the_second_miss_and_the_incremental_pass_takes_recent_competitions(conn: psycopg.Connection) -> None:
    c = conn
    h = payload(c)
    comp = competition(c, 990002)
    cs = season(c, comp, 2026)
    ids = [match(c, cs, datetime(2026, 9, 1, tzinfo=UTC) + timedelta(days=i), h=h) for i in range(12)]
    c.commit()
    job.run_pass(c, now=NOW, full=True)
    assert cell(c, cs, "corners")[:3] == ("B", "B", False)  # 12 of 12, below 30 matches
    # the corners disappear from 8 of them (a correction of the provider): measured D
    c.execute("UPDATE core.fixture_team_stats SET corners = NULL WHERE fixture_id = ANY(%s)", (ids[:8],))
    c.commit()
    job.run_pass(c, now=NOW + timedelta(days=1), full=True)
    assert cell(c, cs, "corners")[:3] == ("B", "D", True)   # first miss: kept
    job.run_pass(c, now=NOW + timedelta(days=2), full=True)
    assert cell(c, cs, "corners")[:3] == ("D", "D", False)  # second: lowered
    reasons = [r[0] for r in c.execute("SELECT reason FROM analytics.coverage_changes WHERE competition_season_id = %s "
                                       "AND subject = 'corners' AND kind = 'datum' ORDER BY id", (cs,)).fetchall()]
    assert reasons == ["primera_medida", "incumple_una_vez", "baja"]

    # incremental: no match finished in the last 48 h - nothing in scope
    r = job.run_pass(c, now=NOW + timedelta(days=30), full=False)
    assert r.seasons == 0 and r.graded == 0
    # a new match two hours ago brings the competition back
    match(c, cs, NOW + timedelta(days=30, hours=-2), h=h)
    c.commit()
    r = job.run_pass(c, now=NOW + timedelta(days=30), full=False)
    assert r.seasons == 1 and r.graded == 1 and r.facts >= 1
    assert cell(c, cs, "corners")[5] == 13


def test_a_one_match_competition_pools_its_last_five_editions(conn: psycopg.Connection) -> None:
    c = conn
    h = payload(c)
    comp = competition(c, 990003, "domestic_cup")
    seasons = [season(c, comp, y) for y in range(2020, 2027)]
    for y, cs in zip(range(2020, 2027), seasons, strict=True):
        for leg in range(2):
            match(c, cs, datetime(y, 8, 1 + leg * 7, tzinfo=UTC), h=h)
    c.commit()
    r = job.run_pass(c, now=NOW, full=True)
    assert r.graded == 5                                      # the last five editions
    n, k, pooled = cell(c, seasons[-1], "corners")[5:8]
    assert (n, k, pooled) == (10, 10, 5)                      # 2 matches x 5 editions
    assert cell(c, seasons[-1], "corners")[0] == "B"
    assert cell(c, seasons[-5], "corners")[7] == 1            # the oldest kept edition pools only itself


def test_the_switch_and_the_full_day() -> None:
    assert job.mode({}) == "on"
    assert job.mode({job.SWITCH: "0"}) == "off"
    assert job.mode({job.SWITCH: "off"}) == "off"
    assert job.is_full_day(NOW) and not job.is_full_day(NOW + timedelta(days=1))


def test_a_short_season_does_not_inherit_the_providers_no_of_the_season_before(conn: psycopg.Connection) -> None:
    """Regression (BE-092, 23-nov-2026): the Sudamericana 2026 - 5 matches in the odds window, all priced, its odds flag «yes» - came out
    ``D`` («heredado») in the nine markets, where it is short of sample. The season before had no match in PrediGol's odds window and its
    flag said «no», so rule 5 made it ``D`` («no_entregado») - a level the provider declared, not one measured - and rule 2 handed it on.
    Rule 2 inherits only what the season before measured: the short season is ``MI``. The same holds for a datum. Since BE-138 that
    season before is not ``D`` either: here three matches of it fall in the window, unpriced, for the provider's «no» to say so."""
    c = conn
    sync_definitions(c)
    h = payload(c)
    comp = competition(c, 990011, "continental")
    old, new = season(c, comp, 2025), season(c, comp, 2026)
    for i in range(30):                           # 2025: played before the odds window, no corners sent; three put off into it, unpriced
        match(c, old, datetime(2025, 4, 1, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h)
    for i in range(3):
        match(c, old, datetime(2026, 10, 7, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h)
    for i in range(5):                            # 2026: 5 matches in the window, priced by 6 houses, corners for both teams
        match(c, new, datetime(2026, 10, 20, tzinfo=UTC) + timedelta(days=i), books=6, h=h)
    for year, odds, stats in ((2025, False, False), (2026, True, True)):
        c.execute("INSERT INTO raw.league_coverage (provider_league_id, season, events, lineups, statistics_fixtures, "
                  "statistics_players, odds, payload_hash, observed_at) VALUES (990011, %s, true, true, %s, false, %s, %s, now())",
                  (year, stats, odds, h))
    c.commit()

    job.run_pass(c, now=NOW)
    # the season before: three matches in the window without a price and the provider's «no» -> D, from the flag
    assert market(c, old, "1X2")[:3] == ("D", 3, 0) and market(c, old, "1X2")[5] == "no_entregado"
    # this season: short of sample, nothing measured to inherit -> MI, not the D of 2025
    assert market(c, new, "1X2")[:3] == ("MI", 5, 5) and market(c, new, "1X2")[5] == "muestra_insuficiente"
    for key in ("OU", "BTTS", "AH", "goals_half", "corners", "cards", "shots", "players"):   # the nine, as in production
        assert market(c, new, key)[0] == "MI", key
    # what production holds (the D inherited before this fix) comes down by rule 4: kept on the first recalculation, MI on the second
    c.execute("UPDATE analytics.market_availability SET level = 'D', measured_level = 'D', provisional = true, reason = 'heredado', "
              "missed = false WHERE competition_season_id = %s AND market_key = '1X2'", (new,))
    c.commit()
    job.run_pass(c, now=NOW + timedelta(minutes=1), full=True)
    assert market(c, new, "1X2")[0] == "D"
    job.run_pass(c, now=NOW + timedelta(minutes=2), full=True)
    assert market(c, new, "1X2")[0] == "MI"
    # a datum the season before MEASURED as D (33 matches, no corners) is still inherited, provisional (rule 2 unchanged)
    assert cell(c, old, "corners")[:5] == ("D", "D", False, False, None)
    assert cell(c, new, "corners")[:5] == ("D", "D", False, True, "heredado")
    # a datum whose level the season before took from the flag (4 matches, none sent, «no») is not inherited
    comp2 = competition(c, 990012, "continental")
    old2, new2 = season(c, comp2, 2025), season(c, comp2, 2026)
    for i in range(4):                            # 2025: 4 matches, no corners, flag «no» -> D no_entregado
        match(c, old2, datetime(2025, 4, 1, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h)
    for i in range(5):                            # 2026: 5 matches with corners, flag «yes» -> short of sample
        match(c, new2, datetime(2026, 10, 20, tzinfo=UTC) + timedelta(days=i), h=h)
    for year, stats in ((2025, False), (2026, True)):
        c.execute("INSERT INTO raw.league_coverage (provider_league_id, season, events, lineups, statistics_fixtures, "
                  "statistics_players, odds, payload_hash, observed_at) VALUES (990012, %s, true, true, %s, false, true, %s, now())",
                  (year, stats, h))
    c.commit()
    job.run_pass(c, now=NOW + timedelta(minutes=5), full=True)
    assert cell(c, old2, "corners")[:5] == ("D", "D", False, False, "no_entregado")
    assert cell(c, new2, "corners")[:5] == ("MI", "MI", False, False, "muestra_insuficiente")


def summary(c: psycopg.Connection, cs: int) -> str:
    """What the directory of competitions writes of a season (``fbi.api.services.availability``)."""
    data, markets = ({str(key): cast(levels.Level, level) for key, level in c.execute(sql, (cs,)).fetchall()} for sql in (
        "SELECT datum, level FROM analytics.coverage_cells WHERE competition_season_id = %s",
        "SELECT market_key, level FROM analytics.market_availability WHERE competition_season_id = %s"))
    return levels.summary_level(data, markets).label


def test_a_season_that_ended_before_the_odds_window_is_not_graded_by_the_providers_no(conn: psycopg.Connection) -> None:
    """Regression (BE-138, 24-dic-2026): the World Cup of 2026, with every fact of its matches, was ``D`` in the directory of competitions,
    and so were the Copa América, the Euro and 17 more. None of their matches falls in PrediGol's odds window (it opened on 5-oct-2026),
    the provider's flag says «no» of odds once a season is over, and rule 5 took it for a measure. The plan says ``B*``: the summary is made
    with the match data alone."""
    c = conn
    sync_definitions(c)
    h = payload(c)
    cup, league = competition(c, 990031, "international"), competition(c, 990032)
    ended, unpriced = season(c, cup, 2026), season(c, league, 2026)
    for i in range(40):                           # over by July, everything sent
        match(c, ended, datetime(2026, 6, 1, tzinfo=UTC) + timedelta(days=i), h=h)
    for i in range(4):                            # four matches in the window and no price of any
        match(c, unpriced, datetime(2026, 10, 10, tzinfo=UTC) + timedelta(days=i), h=h)
    for number in (990031, 990032):
        c.execute("INSERT INTO raw.league_coverage (provider_league_id, season, events, lineups, statistics_fixtures, statistics_players, "
                  "odds, payload_hash, observed_at) VALUES (%s, 2026, true, true, true, true, false, %s, now())", (number, h))
    c.commit()

    job.run_pass(c, now=NOW)
    for key in levels.MARKETS:
        assert market(c, ended, key)[:3] == ("MI", 0, 0) and market(c, ended, key)[5] == "sin_ventana", key
        assert market(c, unpriced, key)[:3] == ("D", 4, 0) and market(c, unpriced, key)[5] == "no_entregado", key
    assert summary(c, ended) == "B*"
    assert depth.competition_levels(c)[990031] == "B", "and the reference asks for its teams as deep as for any B"
    # what production holds (the D of the flag) goes by rule 4: kept on the first recalculation, gone on the second
    c.execute("UPDATE analytics.market_availability SET level = 'D', measured_level = 'D', reason = 'no_entregado', missed = false "
              "WHERE competition_season_id = %s", (ended,))
    c.commit()
    assert summary(c, ended) == "D"
    job.run_pass(c, now=NOW + timedelta(minutes=1), full=True)
    assert market(c, ended, "1X2")[0] == "D"
    job.run_pass(c, now=NOW + timedelta(minutes=2), full=True)
    assert market(c, ended, "1X2")[0] == "MI" and market(c, ended, "1X2")[5] == "sin_ventana" and summary(c, ended) == "B*"
    # with a level measured the season before, rule 2 gives that one, provisional: the «no» does not take it away either
    comp = competition(c, 990033)
    measured, early = season(c, comp, 2025), season(c, comp, 2026)
    for i in range(10):
        match(c, measured, datetime(2026, 10, 8, tzinfo=UTC) + timedelta(days=i), books=6, h=h)
        match(c, early, datetime(2026, 9, 1, tzinfo=UTC) + timedelta(days=i), h=h)
    c.execute("INSERT INTO raw.league_coverage (provider_league_id, season, events, lineups, statistics_fixtures, statistics_players, "
              "odds, payload_hash, observed_at) VALUES (990033, 2026, true, true, true, true, false, %s, now())", (h,))
    c.commit()
    job.run_pass(c, now=NOW + timedelta(minutes=3), full=True)
    assert market(c, measured, "1X2")[:3] == ("B", 10, 10)
    assert market(c, early, "1X2")[:3] == ("B", 0, 0) and market(c, early, "1X2")[5] == "heredado"


def test_a_sunday_without_room_hands_the_full_pass_to_the_next_nights(conn: psycopg.Connection) -> None:
    """Regression (BE-094, 22-nov-2026): the Sunday's full pass found no room in the worker's memory three times (aborted
    ``sin_margen_de_memoria``) and the nights after it were incremental, so 120 of the 272 seasons of annex B waited a whole week without
    a cell. A full pass is now due every night of the week until one completes."""
    c = conn
    c.execute("DELETE FROM raw.ingestion_runs WHERE job_type = %s", (job.JOB,))
    sunday, monday, tuesday = NOW, NOW + timedelta(days=1), NOW + timedelta(days=2)
    assert job.full_due(c, sunday)
    # the Sunday: three attempts with no room, and an incremental pass on Monday - the full one is still due
    for at in (sunday, sunday + timedelta(minutes=40), sunday + timedelta(hours=3, minutes=20)):
        c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, params) VALUES (%s, %s, 'aborted', %s, "
                  "'{\"skipped\": \"sin_margen_de_memoria\"}')", (job.JOB, job.JOB, at))
    c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, params) VALUES (%s, %s, 'completed', %s, "
              "'{\"full\": null, \"only\": null, \"report\": {\"full\": false, \"stopped\": null}}')", (job.JOB, job.JOB, monday))
    # a manual pass of a few competitions (--only) and a full one stopped by its time budget do not count either
    c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, params) VALUES (%s, %s, 'completed', %s, "
              "'{\"full\": true, \"only\": [7], \"report\": {\"full\": true, \"stopped\": null}}')", (job.JOB, job.JOB, monday))
    c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, params) VALUES (%s, %s, 'completed', %s, "
              "'{\"full\": null, \"only\": null, \"report\": {\"full\": true, \"stopped\": \"tiempo_agotado\"}}')",
              (job.JOB, job.JOB, monday + timedelta(hours=1)))
    c.commit()
    assert job.full_due(c, tuesday)
    r = job.run_pass(c, now=tuesday)
    assert r.full
    # once one completes, the rest of the week is incremental again; the next Sunday is full whatever the week did
    c.execute("INSERT INTO raw.ingestion_runs (job_name, job_type, status, started_at, params) VALUES (%s, %s, 'completed', %s, "
              "'{\"full\": null, \"only\": null, \"report\": {\"full\": true, \"stopped\": null}}')", (job.JOB, job.JOB, tuesday))
    c.commit()
    assert not job.full_due(c, tuesday + timedelta(days=1))
    assert not job.run_pass(c, now=tuesday + timedelta(days=1)).full
    assert job.full_due(c, sunday + timedelta(days=7))
    c.execute("DELETE FROM raw.ingestion_runs WHERE job_type = %s", (job.JOB,))
    c.commit()


# Añadir al final de backend/tests/integration/test_coverage_job.py (BE-117)


def test_the_incremental_pass_takes_a_tracked_competition_never_graded(conn: psycopg.Connection) -> None:
    """BE-117 (28-nov-2026): six competitions tracked on a Friday had no match in the last 48 h and waited for the Sunday's full pass
    without a level. A tracked competition with finished matches and no cell is in the scope of every night's pass, once."""
    c = conn
    h = payload(c)
    comp = competition(c, 990021)
    cs = season(c, comp, 2026)
    for i in range(12):
        match(c, cs, datetime(2026, 9, 1, tzinfo=UTC) + timedelta(days=i), h=h)
    c.commit()
    monday = NOW + timedelta(days=1)
    r = job.run_pass(c, now=monday, full=False)
    assert not r.full and r.seasons == 1 and r.graded == 1 and r.facts == 12
    assert cell(c, cs, "corners")[:2] == ("B", "B")
    # graded now, and still no recent match: out of the incremental scope again
    r = job.run_pass(c, now=monday + timedelta(days=1), full=False)
    assert r.seasons == 0 and r.facts == 0


def test_the_incremental_pass_measures_again_a_match_whose_detail_arrived_later(conn: psycopg.Connection) -> None:
    """BE-117: the history of a competition just tracked is stored after its matches were measured empty. The night's pass reads again
    the matches whose detail was stored after their measure, however old they are; the others it leaves alone."""
    c = conn
    h = payload(c)
    comp = competition(c, 990022)
    cs = season(c, comp, 2026)
    old = [match(c, cs, datetime(2026, 9, 1, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h) for i in range(12)]
    before = NOW - timedelta(days=1)
    for table in ("core.fixture_team_stats", "core.fixture_events", "core.fixture_lineups"):
        c.execute(f"UPDATE {table} SET fetched_at = %s WHERE fixture_id = ANY(%s)", (before, old))
    c.commit()
    job.run_pass(c, now=NOW, full=True)
    assert cell(c, cs, "corners")[5:7] == (12, 0)
    # a match two hours before the next night's pass keeps the competition in the incremental scope
    tuesday = NOW + timedelta(days=2)
    recent = match(c, cs, tuesday - timedelta(hours=2), h=h)
    for table in ("core.fixture_team_stats", "core.fixture_events", "core.fixture_lineups"):
        c.execute(f"UPDATE {table} SET fetched_at = %s WHERE fixture_id = %s", (tuesday - timedelta(hours=1), recent))
    c.commit()
    r = job.run_pass(c, now=tuesday, full=False)
    assert r.facts == 1                                       # only the new match: nothing arrived for the old ones
    assert cell(c, cs, "corners")[5:7] == (13, 1)
    # the corners of the old matches arrive (a history load): the next night reads them again
    c.execute("UPDATE core.fixture_team_stats SET corners = 5, fetched_at = %s WHERE fixture_id = ANY(%s)",
              (tuesday + timedelta(hours=6), old))
    c.commit()
    wednesday = tuesday + timedelta(days=1)
    r = job.run_pass(c, now=wednesday, full=False)
    assert r.facts == 13                                      # the twelve that arrived late and the one of this week
    assert cell(c, cs, "corners")[6] == 13
    measured = one(c, "SELECT count(*) FROM analytics.coverage_fixture_facts WHERE fixture_id = ANY(%s) AND measured_at = %s",
                   (old, wednesday))
    assert measured == 12
    # and once read, they are left alone again
    r = job.run_pass(c, now=wednesday + timedelta(minutes=5), full=False)
    assert r.facts == 1


def test_a_competition_with_no_recent_match_is_read_again_when_the_detail_of_a_week_old_match_arrives_late(conn: psycopg.Connection) -> None:
    """BE-118 (2-dic-2026): five matches of 29-nov had their detail stored 14 to 74 minutes after the 30-nov pass measured them; their
    competitions had no match in the last 48 h, so the incremental pass never took them and the facts stayed stale for days."""
    c = conn
    h = payload(c)
    comp = competition(c, 990023)
    cs = season(c, comp, 2026)
    monday = NOW + timedelta(days=1)
    week = [match(c, cs, monday - timedelta(days=3, hours=i), corners=(None, None), h=h) for i in range(12)]
    before = monday - timedelta(days=2)
    for table in ("core.fixture_team_stats", "core.fixture_events", "core.fixture_lineups"):
        c.execute(f"UPDATE {table} SET fetched_at = %s WHERE fixture_id = ANY(%s)", (before, week))
    c.commit()
    job.run_pass(c, now=monday - timedelta(days=2), full=True)
    # nothing new for the competition: out of the scope of the night's pass
    r = job.run_pass(c, now=monday, full=False)
    assert r.seasons == 0 and r.facts == 0
    # the corners of those matches arrive after the measure: the competition is in scope again, only for them
    c.execute("UPDATE core.fixture_team_stats SET corners = 5, fetched_at = %s WHERE fixture_id = ANY(%s)", (monday - timedelta(hours=20), week))
    c.commit()
    r = job.run_pass(c, now=monday, full=False)
    assert r.seasons == 1 and r.facts == 12
    # and once read, it is left alone again
    r = job.run_pass(c, now=monday + timedelta(days=1), full=False)
    assert r.seasons == 0 and r.facts == 0


def test_a_house_that_only_prices_the_corners_of_the_first_half_is_not_a_house_of_the_corners(conn: psycopg.Connection) -> None:
    """BE-144: the first half's total is read since then under the same family; the matrix grades the corners with the rule of the match."""
    c = conn
    definitions = sync_definitions(c)
    h = payload(c)
    kickoff = NOW - timedelta(days=1)
    fid = match(c, season(c, competition(c, 990024), 2026), kickoff, h=h)
    at = kickoff - timedelta(hours=3)
    read = one(c, "INSERT INTO market.odds_extractions (payload_hash, extractor_version, provider_fixture_id, fixture_id, fetched_at, captured_at, "
                  "stamped_by, status) VALUES (%s, 'qx-1/tax-v2', 1, %s, %s, %s, 'fetch', 'ok') RETURNING id", (h, fid, at, at))
    for house, bets in ((7101, (45, 77)), (7102, (45,)), (7103, (77,)), (7104, (77,))):
        book = one(c, "INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (%s, 'b') RETURNING id", (house,))
        for bet in bets:
            c.execute("INSERT INTO market.odds_quotes (fixture_id, bookmaker_id, definition_id, selection, line, odds_decimal, captured_at, "
                      "minutes_to_ko, extraction_id) VALUES (%s, %s, %s, 'Over', 4.5, 1.9, %s, 180, %s)", (fid, book, definitions[bet], at, read))
    assert job.measure_books(c, [fid])[fid]["corners"] == 2, "the two that price the corners of the match"


def test_a_competition_followed_later_is_not_graded_by_the_matches_played_before(conn: psycopg.Connection) -> None:
    """IA-623 (28-dic-2026): the 43 competitions followed since the 27th came out ``D`` in every market - «0 of 111 matches priced» - for matches of
    before anybody looked, and a ``D`` asked the reference for the least (squad and coach). Their window opens the day they are followed."""
    c, h = conn, payload(conn)
    followed = datetime(2026, 11, 19, 22, 0, tzinfo=UTC)
    late, ever = competition(c, 990_623), competition(c, 990_624)
    new, old = season(c, late, 2026), season(c, ever, 2026)
    for i in range(35):  # since 10-oct, unpriced, with events and line-ups and no statistics of the teams
        match(c, new, datetime(2026, 10, 10, 15, 0, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h, stored=followed)
        match(c, old, datetime(2026, 10, 10, 15, 0, tzinfo=UTC) + timedelta(days=i), corners=(None, None), h=h)
    for i in range(2):  # and two once it is followed, priced
        match(c, new, datetime(2026, 11, 20, 15, 0, tzinfo=UTC) + timedelta(days=i), corners=(None, None), books=5, h=h, stored=followed)
    c.commit()
    job.run_pass(c, now=NOW, full=True)
    level, n_window, n_priced, books, _, reason = market(c, new, "1X2")
    assert (level, n_window, n_priced, float(str(books)), reason) == ("MI", 2, 2, 5.0, "muestra_insuficiente")
    assert summary(c, new) == "C*" and depth.build(c, prio={990_623: "P3", 990_624: "P3"}).by_league == {990_623: "media", 990_624: "minima"}
    assert market(c, old, "1X2")[:3] == ("D", 35, 0), "one followed since ever, and never priced, is D as before"
    opened = c.execute("SELECT DISTINCT window_start, window_days FROM analytics.market_availability WHERE competition_season_id = %s", (new,)).fetchall()
    assert opened == [(followed.date(), 2)]

    # one graded D before the rule: the second pass that misses it lowers it, as rule 4 asks
    c.execute("UPDATE analytics.market_availability SET level = 'D', missed = false WHERE competition_season_id = %s", (new,))
    c.commit()
    job.run_pass(c, now=NOW, full=True)
    assert market(c, new, "1X2")[0] == "D"
    job.run_pass(c, now=NOW, full=True)
    assert market(c, new, "1X2")[0] == "MI"
