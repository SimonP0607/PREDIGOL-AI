"""IA-618, on a database: one snapshot more after the provider's table when that one counts nothing or leaves a club out - once, until something changes -
and what the page then shows."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.api.services import center
from fbi.competitions import table_read as tr
from fbi.ingestion import own_table as ot
from fbi.ingestion.details import apply_standings
from fbi.providers.api_football.details import StandingRef

pytestmark = pytest.mark.integration

SEASONS = json.loads((Path(__file__).parents[1] / "fixtures" / "competitions" / "ia618_seasons.json").read_text(encoding="utf-8"))["seasons"]
ASKED = datetime(2026, 12, 28, 4, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")


def number(row: Any) -> int:
    assert row is not None
    return int(row[0])


def stored(db: psycopg.Connection[Any], league: int, name: str, country: str) -> tuple[int, int]:
    """A season of ``league`` as production held it: its clubs, its matches and the provider's table, asked for at ``ASKED``."""
    x = SEASONS[f"{league}/2026"]
    comp = number(db.execute(
        "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) VALUES "
        "(%s, %s, %s, 'league', 'club', 'domestic_league', true) ON CONFLICT (provider_league_id) DO UPDATE SET name = EXCLUDED.name RETURNING id",
        (league, name, country)).fetchone())
    clubs = {int(k): number(db.execute(
        "INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) ON CONFLICT (provider_team_id) DO UPDATE SET name = EXCLUDED.name RETURNING id",
        (int(k), v)).fetchone()) for k, v in x["teams"].items()}
    cs = number(db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id", (comp,)).fetchone())
    for i, (fixture, round_, status, home, away, gh, ga, _ph, _pa) in enumerate(x["matches"]):
        over = gh is not None
        fid = number(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short, round) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (fixture, cs, clubs[home], clubs[away], ASKED + timedelta(hours=i - 200), "finished" if over else "scheduled", status, round_)).fetchone())
        if over:
            db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away) VALUES (%s, %s, %s, %s, %s)",
                       (fid, gh, ga, gh, ga))
    assert apply_standings(db, refs(league), fetched_at=ASKED, payload_hash="given") == sum(map(len, x["tables"].values()))
    return comp, cs


def refs(league: int) -> list[StandingRef]:
    return [StandingRef(league, 2026, team, rank, points, played, 0, 0, 0, scored, against, None, label)
            for label, rows in SEASONS[f"{league}/2026"]["tables"].items() for team, rank, played, points, scored, against in rows]


def snapshots(db: psycopg.Connection[Any], cs: int) -> list[tuple[Any, ...]]:
    return db.execute("SELECT snapshot_at, count(*), count(payload_hash) FROM core.standings WHERE competition_season_id = %s GROUP BY 1 ORDER BY 1", (cs,)).fetchall()


def test_a_table_that_counts_nothing_gets_one_from_its_matches_once(db: psycopg.Connection[Any]) -> None:
    comp, cs = stored(db, 380, "Premier League", "Hong-Kong")
    found = ot.complete(db, cs, league=380, season=2026, at=ASKED)
    assert found is not None and snapshots(db, cs) == [(ASKED, 11, 11), (ASKED + ot.AFTER, 11, 0)], "the provider's stays as it came; ours has no payload"
    assert ot.complete(db, cs, league=380, season=2026, at=ASKED + timedelta(hours=1)) is None and len(snapshots(db, cs)) == 2, "already told: nothing more"
    data = center.competition_table(db, comp).data
    assert data is not None and not data.computed and [(t.label, len(t.rows)) for t in data.tables] == [("Premier League", 11)]
    first, last = data.tables[0].rows[0], data.tables[0].rows[-1]
    assert (first.team, first.played, first.points, first.form) == ("Warriors", 10, 24, "LWWWL") and (last.team, last.points) == ("Kowloon City", 6)
    (repair,) = db.execute("SELECT entity, provider_ref, before_value, reason FROM audit.data_repairs WHERE rule = %s AND entity_id = %s", (ot.RULE, cs)).fetchall()
    assert repair[0] == "core.standings" and repair[2] == "no match counted" and "counts nothing" in repair[3]


def test_the_next_result_writes_it_again_and_the_provider_s_own_takes_over(db: psycopg.Connection[Any]) -> None:
    _comp, cs = stored(db, 380, "Premier League", "Hong-Kong")
    assert ot.complete(db, cs, league=380, season=2026, at=ASKED) is not None
    fid = number(db.execute("SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'scheduled' ORDER BY kickoff_at LIMIT 1", (cs,)).fetchone())
    db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away) VALUES (%s, 1, 0, 1, 0)", (fid,))
    later = ASKED + timedelta(days=4)
    again = ot.complete(db, cs, league=380, season=2026, at=later)
    assert again is not None and sum(r["played"] for r in again.rows) == 2 * 54 and [x[0] for x in snapshots(db, cs)] == [ASKED, ASKED + ot.AFTER, later + ot.AFTER]
    opened = [StandingRef(380, 2026, r["provider_team_id"], r["rank"], r["points"], r["played"], r["wins"], r["draws"], r["losses"], r["goals_for"],
                          r["goals_against"], None, "Premier League") for r in again.rows]
    assert apply_standings(db, opened, fetched_at=later + timedelta(days=1), payload_hash="opened") == 11
    assert ot.complete(db, cs, league=380, season=2026, at=later + timedelta(days=1)) is None
    assert snapshots(db, cs)[-1] == (later + timedelta(days=1), 11, 11), "the provider's, whole: the one everybody reads from then on"


def test_a_club_left_out_of_the_table_is_back_in_its_place(db: psycopg.Connection[Any]) -> None:
    comp, cs = stored(db, 202, "Ligue 1", "Tunisia")
    found = ot.complete(db, cs, league=202, season=2026, at=ASKED)
    assert found is not None and found.why == ("short",) and snapshots(db, cs) == [(ASKED, 15, 15), (ASKED + ot.AFTER, 16, 0)]
    data = center.competition_table(db, comp).data
    assert data is not None and [r.rank for r in data.tables[0].rows] == list(range(1, 17))
    assert (data.tables[0].rows[5].team, data.tables[0].rows[5].points, data.tables[0].rows[5].played) == ("US Monastirienne", 22, 12)


def test_the_points_a_committee_took_are_taken_and_the_watch_still_reads_the_provider_s(db: psycopg.Connection[Any]) -> None:
    comp, cs = stored(db, 494, "Super League 2", "Greece")
    found = ot.complete(db, cs, league=494, season=2026, at=ASKED)
    assert found is not None and found.why == ("decided",) and snapshots(db, cs) == [(ASKED, 16, 16), (ASKED + ot.AFTER, 16, 0)]
    data = center.competition_table(db, comp).data
    assert data is not None and (data.tables[0].rows[6].team, data.tables[0].rows[6].rank, data.tables[0].rows[6].points) == ("Panserraikos", 7, 27)
    (rows,) = tr.provider_tables(db, 494, 2026).values()
    assert [(r["rank"], r["points"]) for r in rows if r["team"] == 2099] == [(3, 31)], "what is compared with a rulebook is what the provider says"
    assert ot.complete(db, cs, league=494, season=2026, at=ASKED + timedelta(hours=1)) is None


def test_a_whole_table_is_left_as_it_is(db: psycopg.Connection[Any]) -> None:
    _comp, cs = stored(db, 370, "Primera Division", "El-Salvador")
    assert ot.complete(db, cs, league=370, season=2026, at=ASKED) is None and snapshots(db, cs) == [(ASKED, 12, 12)]
    assert not db.execute("SELECT 1 FROM audit.data_repairs WHERE rule = %s AND entity_id = %s", (ot.RULE, cs)).fetchall()


def test_the_script_says_which_seasons_and_writes_only_when_asked(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts import own_tables

    _comp, cs = stored(db, 380, "Premier League", "Hong-Kong")

    class Same:
        """The transaction of the test in place of a connection of the script's own."""

        def __enter__(self) -> Any:
            return self

        def __exit__(self, *_: object) -> None: ...

        read_only = False

        def commit(self) -> None: ...

        def __getattr__(self, name: str) -> Any:
            return getattr(db, name)

    def said(*args: str) -> tuple[dict[str, Any], int]:
        assert own_tables.main(["--league", "380", *args]) == 0
        lines = capsys.readouterr().out.splitlines()
        (head,) = [json.loads(x) for x in lines if x.startswith("{") and '"already_told"' in x]  # the log writes lines of its own
        return head, sum(x.startswith("   ") for x in lines)

    monkeypatch.setattr("scripts.own_tables.psycopg.connect", lambda *_a, **_k: Same())
    line, rows = said()
    assert (line["league"], line["why"], line["rows"], line["written"], rows) == (380, ["unopened"], 11, False, 11) and len(snapshots(db, cs)) == 1
    assert said("--apply")[0]["written"] is True and len(snapshots(db, cs)) == 2
    line, _ = said("--apply")
    assert (line["already_told"], line["written"]) == (True, False) and len(snapshots(db, cs)) == 2
