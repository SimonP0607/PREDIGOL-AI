"""Plan EA against a real database: the nightly pass reads a competition season (``fbi.stats.data``), writes its documents
(``analytics.stat_documents``, revision 0167) and C-13 / C-14 read them back (``fbi.api.services.stats_profile``, ``market_probs``)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.market_probs import MarketProbs
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.contracts.intelligence.stats_profile import StatsProfile
from fbi.api.problem import ApiError
from fbi.api.services import market_probs, stats_profile
from fbi.stats import data as sd
from fbi.stats import job

from .conftest import Seed

T0 = datetime(2034, 2, 1, 18, tzinfo=UTC)


def _league(db: psycopg.Connection[Any], seed: Seed, teams: int = 10) -> tuple[int, list[int], int]:
    cur = db.cursor()
    cur.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                "VALUES (987001, 'Liga EA', 'Colombia', 'league', 'club', 'domestic_league', true) RETURNING id")
    comp = cur.fetchone()[0]  # type: ignore[index]
    cur.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2034, true) RETURNING id", (comp,))
    cs = cur.fetchone()[0]  # type: ignore[index]
    ids = []
    for i in range(teams):
        cur.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (987100 + i, f"Club EA {i}"))
        ids.append(cur.fetchone()[0])  # type: ignore[index]
    k = 0
    for h in range(teams):
        for a in range(teams):
            if h == a:
                continue
            k += 1
            ko = T0 + timedelta(days=k)
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, "
                        "status_short, status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                        (9871000 + k, cs, ids[h], ids[a], ko))
            fid = cur.fetchone()[0]  # type: ignore[index]
            cur.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away, settled_at) "
                        "VALUES (%s, 2, 1, 1, 0, %s)", (fid, ko + timedelta(hours=2)))
            for side, corners, xg in (("home", 6, 1.7), ("away", 3, 0.8)):
                cur.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, shots, shots_on_target, corners, fouls, "
                            "yellow_cards, red_cards, saves, possession_pct, passes, passes_accurate, expected_goals, payload_hash, "
                            "fetched_at) VALUES (%s, %s, 'api-football', 12, 5, %s, 11, 2, 0, 3, 50, 400, 320, %s, %s, %s)",
                            (fid, side, corners, xg, seed.payload_hash, ko + timedelta(hours=3)))
            for seq, (minute, extra, side, kind, detail) in enumerate(
                    ((20, None, "home", "Goal", "Normal Goal"), (55, None, "away", "Goal", "Normal Goal"),
                     (90, 4, "home", "Goal", "Normal Goal"), (30, None, "away", "Card", "Yellow Card"))):
                cur.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, extra_minute, team_side, event_type, "
                            "detail, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, %s)",
                            (fid, seq, minute, extra, side, kind, detail, seed.payload_hash, ko + timedelta(hours=3)))
    cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                "VALUES (9879999, %s, %s, %s, %s) RETURNING id", (cs, ids[0], ids[1], T0 + timedelta(days=200)))
    upcoming = cur.fetchone()[0]  # type: ignore[index]
    return cs, ids, upcoming


def _season(db: psycopg.Connection[Any], cs: int) -> sd.Season:
    found = [s for s in sd.seasons(db, min_matches=job.MIN_MATCHES) if s.id == cs]
    assert found, "the season with 90 finished matches is a season the pass reads"
    return found[0]


def test_the_pass_reads_a_season_and_writes_its_documents(db: psycopg.Connection[Any], seed: Seed) -> None:
    cs, _ids, _ = _league(db, seed)
    data = sd.load_season(db, _season(db, cs))
    assert len(data.matches) == 90
    m = data.matches[0]
    assert m.numbers["corners_ft_home"] == 6 and m.team_stats["home"]["xg"] == pytest.approx(1.7)
    assert m.events is not None and len(m.events) == 4
    written = job.write_season(db, data, None, T0 + timedelta(days=120))
    rows = db.execute("SELECT kind, count(*) FROM analytics.stat_documents WHERE competition_season_id = %s GROUP BY 1",
                      (cs,)).fetchall()
    counts = dict(rows)
    assert counts["league"] == 1 and counts["team"] == written - 1
    league = db.execute("SELECT doc FROM analytics.stat_documents WHERE kind = 'league' AND entity_id = %s", (cs,)).fetchone()
    cover = {c["key"]: c for c in league[0]["coverage"]}  # type: ignore[index]
    assert cover["xg_for"]["publishable"] is True and cover["fouls"]["share"] == 1.0


def test_a_second_pass_replaces_the_first_and_prunes_what_it_no_longer_writes(db: psycopg.Connection[Any], seed: Seed) -> None:
    cs, _ids, _ = _league(db, seed)
    data = sd.load_season(db, _season(db, cs))
    job.write_season(db, data, None, T0 + timedelta(days=120))
    db.execute("INSERT INTO analytics.stat_documents (kind, entity_id, competition_season_id, scope, context, calc_version, sample, doc, "
               "computed_at) VALUES ('team', 1, %s, 'u20', 'home', 'team-agg-v1', 1, '{}', %s)", (cs, T0))
    job.write_season(db, data, None, T0 + timedelta(days=121))
    left = db.execute("SELECT count(*) FROM analytics.stat_documents WHERE competition_season_id = %s AND computed_at < %s",
                      (cs, T0 + timedelta(days=121))).fetchone()
    assert left == (0,)


def test_c13_reads_the_documents_back(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    cs, ids, upcoming = _league(db, seed)
    job.write_season(db, sd.load_season(db, _season(db, cs)), 7, T0 + timedelta(days=120))
    at = T0 + timedelta(days=120, hours=1)
    answer = stats_profile.build_team(db, ids[0], scope="u5", context="home", at=at)
    e = answer.entities[0]
    assert e.competition.competition_season_id == cs and e.scope == "u5" and e.context == "home"
    assert e.available_scopes == ["u5", "season"], "nine home matches: no scope of ten or twenty"
    assert not isinstance(e.team, Missing) and e.team.record.matches == 5
    assert e.audit.run_id == 7
    public = to_public(answer, StatsProfile)
    assert "audit" not in public.model_dump()["entities"][0]
    preview = stats_profile.build_preview(db, upcoming, scope="season", at=at)
    assert [x.role for x in preview.entities] == ["local", "visitante"]
    assert [x.context for x in preview.entities] == ["home", "away"]
    compare = stats_profile.build_compare(db, "equipo", ids[0], ids[1], at=at)
    assert len(compare.entities) == 2
    with pytest.raises(ApiError):
        stats_profile.build_team(db, ids[0], scope="u10", context="home", at=at)
    monkeypatch.setenv("FBI_STATS_V2", "0")
    with pytest.raises(ApiError):
        stats_profile.public_team(db, ids[0])


def test_c14_answers_a_match_without_prices(db: psycopg.Connection[Any], seed: Seed) -> None:
    _cs, ids, upcoming = _league(db, seed)
    answer = market_probs.build(db, upcoming, at=T0 + timedelta(days=150))
    assert answer.markets.items == [] and answer.markets.missing_reason == "sin_datos"
    assert to_public(answer, MarketProbs).home.id == ids[0]


def test_a_document_that_did_not_change_is_not_rewritten(db: psycopg.Connection[Any], seed: Seed) -> None:
    """BE-050: the second pass over the same matches keeps each document's stored value and only moves its time."""
    cs, _ids, _ = _league(db, seed)
    data = sd.load_season(db, _season(db, cs))
    job.write_season(db, data, None, T0 + timedelta(days=120))
    before = db.execute("SELECT count(*), sum(pg_column_size(doc)) FROM analytics.stat_documents WHERE competition_season_id = %s "
                        "AND kind = 'team'", (cs,)).fetchone()
    job.write_season(db, data, None, T0 + timedelta(days=121))
    after = db.execute("SELECT count(*), sum(pg_column_size(doc)), min(computed_at) FROM analytics.stat_documents "
                       "WHERE competition_season_id = %s AND kind = 'team'", (cs,)).fetchone()
    assert after is not None and before is not None
    assert after[:2] == before[:2] and after[2] == T0 + timedelta(days=121)


class _Held:
    """The pass commits season by season: here its commits stay in the test's transaction."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def __getattr__(self, name: str) -> Any:
        return getattr(self._conn, name)

    def commit(self) -> None:
        pass


def test_a_season_that_is_over_is_computed_again_when_its_documents_are_behind(db: psycopg.Connection[Any], seed: Seed) -> None:
    """BE-142: the pass went only through the current seasons, so the documents of one that ended kept the rules of its last night."""
    cs, _ids, _ = _league(db, seed)
    written = T0 + timedelta(days=120)
    job.write_season(db, sd.load_season(db, _season(db, cs)), None, written)
    db.execute("UPDATE core.competition_seasons SET is_current = false WHERE id = %s", (cs,))
    assert cs not in job.behind(db), "its documents are of these rules and nothing of its matches came after them"
    assert cs not in {s.id for s in sd.seasons(db, min_matches=job.MIN_MATCHES)}
    held: Any = _Held(db)
    assert job.run_pass(held, now=written + timedelta(days=1)).errors == []
    assert db.execute("SELECT DISTINCT computed_at FROM analytics.stat_documents WHERE competition_season_id = %s", (cs,)).fetchall() == [(written,)]

    match = db.execute("SELECT min(id) FROM core.fixtures WHERE competition_season_id = %s", (cs,)).fetchone()[0]  # type: ignore[index]
    late = written + timedelta(hours=1)
    for what, params in (
            ("UPDATE analytics.stat_documents SET calc_version = 'team-agg-v0' WHERE kind = 'team' AND competition_season_id = %s", (cs,)),
            ("UPDATE core.fixture_results SET settled_at = %s WHERE fixture_id = %s", (late, match)),
            ("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version, built_at) "
             "VALUES (%s, 'api-football', 'statistics', 'matches', 22, 22, %s, 'sides-v2', %s)", (match, T0, late)),
            ("INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason, repaired_at) "
             "VALUES ('fixture_teams_reassigned', 'core.fixtures', %s, 9871001, 'home_team_id/away_team_id', '1 v 2', '2 v 1', 'the press', %s)", (match, late))):
        with db.transaction(force_rollback=True):
            db.execute(what, params)
            assert cs in job.behind(db), what
    db.execute("UPDATE analytics.stat_documents SET calc_version = 'team-agg-v0' WHERE kind = 'team' AND competition_season_id = %s", (cs,))
    again = written + timedelta(days=2)
    assert job.run_pass(held, now=again).errors == []
    assert db.execute("SELECT DISTINCT computed_at FROM analytics.stat_documents WHERE competition_season_id = %s", (cs,)).fetchall() == [(again,)]
    assert cs not in job.behind(db), "once: the next night it is up to date"
    short = job.run_pass(held, now=again + timedelta(hours=1), only={cs})
    assert (short.seasons, short.errors) == (1, []), "a short pass computes the season of a match that has just ended, current or not"


def test_the_seasons_that_are_over_come_after_the_current_ones(db: psycopg.Connection[Any], seed: Seed) -> None:
    over, ids, _ = _league(db, seed)
    comp = db.execute("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (over,)).fetchone()[0]  # type: ignore[index]
    db.execute("UPDATE core.competition_seasons SET is_current = false WHERE id = %s", (over,))
    now = db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2035, true) RETURNING id",
                     (comp,)).fetchone()[0]  # type: ignore[index]
    for k in range(job.MIN_MATCHES):
        fid = db.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
                         "status_group) VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id",
                         (9875000 + k, now, ids[k % 5], ids[5 + k % 5], T0 + timedelta(days=300 + k))).fetchone()[0]  # type: ignore[index]
        db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 0, %s)", (fid, T0 + timedelta(days=301 + k)))
    mine = [s.id for s in sd.seasons(db, min_matches=job.MIN_MATCHES, also={over}) if s.id in (over, now)]
    assert mine == [now, over], "a pass that runs out of time leaves the ones that are over, not the ones being played"
