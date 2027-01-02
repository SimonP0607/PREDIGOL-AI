"""IA-724 on a real database: a selection is read with what was known of it twenty hours before its match and with what became of it; every test that waits for a sample can be read; and the
Monday job asks both with a connection of its own, before it makes the report and without holding it back."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from scripts import forward_tests, learning_report

from fbi.chronicle import learning_job as job
from fbi.core.calendar import day_start
from fbi.research import pick_risks as pr
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import (  # noqa: F401  (the fixture and the data)
    AT,
    KO,
    World,
    world,
)

pytestmark = pytest.mark.integration

PRICED = AT - timedelta(hours=1)
SAID = {"1X2": ("0", {"Home": 0.52, "Draw": 0.26, "Away": 0.22}), "OU": ("2.5", {"Over": 0.53, "Under": 0.47})}


def packet(**changes: Any) -> dict[str, Any]:
    side = {"rest_days": 3.0, "next_match": {"days_after": 9.0}}
    selection = {"market": "1X2", "selection": "Home", "line": 0, "movement": -0.02, "overround": 1.09, "dispersion": 0.004}
    return {"quality": {"competition_score": {"class": "SHADOW"}}, "dossier": {"context": {"derby": True}, "teams": {"home": {"all": {"n_stats": 10}}, "away": {"all": {"n_stats": 6}}}},
            "absences": {"home": {"key_out": 0, "players": [{"type": "Questionable"}]}, "away": {"key_out": 1, "players": [{"type": "Missing Fixture"}]}}, "schedule": {"home": side, "away": side},
            "market": {"selections": [selection, {**selection, "market": "OU", "selection": "Over", "line": 3.5, "movement": -0.5}]},
            "models": {"poisson": {"selections": [{"market": "1X2", "selection": "Home", "line": 0, "p": 0.50}]}, "elo_ologit": {"selections": [{"market": "1X2", "selection": "Home", "line": 0, "p": 0.54}]}},
            "evidence": [{"origin": "web:x", "status": "RUMOR"}, {"origin": "web:y", "status": "RUMOR"}, {"origin": "web:z", "status": "CONFIRMED"}, {"origin": "provider", "status": "CONFIRMED"}], **changes}


def keep(db: psycopg.Connection[Any], fid: int, content: dict[str, Any], *, at: datetime = AT, missing: tuple[str, ...] = ("lineups", "h2h")) -> None:
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, %s, %s)",
               (fid, at, at, f"{at:%d%H%M}".ljust(64, "0"), Jsonb(content), list(missing)))


def over(db: psycopg.Connection[Any], fid: int, home: int, away: int) -> None:
    db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (fid,))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)", (fid, home, away, KO + timedelta(hours=2)))


def figured(w: World, kickoff: datetime = KO) -> int:
    """A match with its figure calibrated, made a day before with the houses of an hour earlier."""
    fid = w.fixture(kickoff)
    w.predict_all(fid, "dixon_coles")
    for market, (line, said) in SAID.items():
        w.consensus(fid, market, line, said, as_of=PRICED)
    w.write(fid)
    return fid


def as_written(db: psycopg.Connection[Any]) -> None:
    """Written when it says it was known: the clock of the database is today's."""
    db.execute("SELECT set_config('fbi.models_maintenance', 'on', true)")
    db.execute("UPDATE models.match_forecasts SET created_at = known_at")


@pytest.fixture()
def champions(world: World) -> World:  # noqa: F811
    for market in ("1X2", "OU"):
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": 0.0, "c": 1.0})
    return world


def found_in(db: psycopg.Connection[Any]) -> dict[tuple[int, str], pr.Row]:
    return {(r.fixture_id, r.market): r for r in pr.read(db, since=KO - timedelta(days=1), until=KO + timedelta(days=1))}


def test_a_selection_is_read_with_what_was_known_a_day_before_and_with_what_became_of_it(champions: World) -> None:
    db = champions.db
    fid = figured(champions)
    keep(db, fid, packet())
    keep(db, fid, packet(absences=None), at=KO - timedelta(hours=10), missing=())
    champions.consensus(fid, "1X2", "0", {"Home": 0.49, "Draw": 0.27, "Away": 0.24}, as_of=KO - timedelta(hours=3))
    champions.write(fid, KO - timedelta(hours=2, minutes=30))
    as_written(db)
    over(db, fid, 2, 0)
    found = found_in(db)
    assert set(found) == {(fid, "1X2"), (fid, "OU")}
    home = found[fid, "1X2"]
    assert home.moved == pytest.approx(100 * 2.0 * (0.49 - 0.52)) and home.counted == pytest.approx(0.3 * 2.0, abs=0.02) and home.missed == pytest.approx(48, abs=0.1), "the houses of later, not our figure of later"
    assert {k for k, v in home.risks.items() if v and k != pr.CONTROL} == {"data_grade", "few_stats", "season_start", "few_houses", "high_margin", "price_rising", "models_apart", "rival_absence", "rumours",
                                                                            "gaps", "doubts", "short_rest", "long_odds"}
    assert home.risks["houses_apart"] is False and home.risks["cup"] is False and home.risks["old_figure"] is False and home.risks["next_match"] is False and home.risks["league_missing"] is None
    goals = found[fid, "OU"]
    assert goals.moved is None and goals.missed < 0 and goals.risks["own_absence"] is True and goals.risks["price_rising"] is None, "nobody asked the houses of it again, and 3.5 is another line"


def test_the_close_is_the_last_hour_s_where_somebody_asked_then(champions: World) -> None:
    db = champions.db
    fid = figured(champions)
    keep(db, fid, packet())
    champions.consensus(fid, "1X2", "0", {"Home": 0.49, "Draw": 0.27, "Away": 0.24}, as_of=KO - timedelta(hours=3))
    db.execute("INSERT INTO market.near_close_consensus (fixture_id, market_key, selection, line, devig_method, p_fair, n_bookmakers, minutes_to_ko, newest_minutes_to_ko, version, computed_at) "
               "VALUES (%s, '1X2', 'Home', 0, 'shin', 0.56, 8, 20, 5, 'test', %s)", (fid, KO + timedelta(hours=3)))
    as_written(db)
    over(db, fid, 0, 1)
    home = found_in(db)[fid, "1X2"]
    assert home.moved == pytest.approx(100 * 2.0 * (0.56 - 0.52)) and home.missed == pytest.approx(-52, abs=0.1)


def test_what_nobody_had_read_by_then_or_was_figured_later_is_not_asked(champions: World) -> None:
    db = champions.db
    unread, late, unplayed = figured(champions), figured(champions, AT + timedelta(hours=19)), figured(champions)
    keep(db, unread, packet(), at=KO - timedelta(hours=19))
    keep(db, late, packet(), at=AT - timedelta(hours=2))
    keep(db, unplayed, packet())
    as_written(db)
    for fid in (unread, late):
        over(db, fid, 1, 0)
    assert found_in(db) == {}


# ── the tests that wait, and the Monday job ───────────────────────────────────────────────────────

NOW = datetime(2026, 10, 5, 12, 15, tzinfo=UTC)
OPENED: list[dict[str, Any]] = []
"""How the last connection was asked for."""


@pytest.fixture()
def one_connection(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> psycopg.Connection[Any]:
    """The connection the job opens for itself is this one, whose work is undone."""

    class Same:
        def __enter__(self) -> psycopg.Connection[Any]:
            db.row_factory = dict_row
            return db

        def __exit__(self, *_: object) -> None:
            return None

    def connect(_url: str, **given: Any) -> Same:
        OPENED[:] = [given]
        return Same()

    monkeypatch.setattr(psycopg, "connect", connect)
    return db


def test_every_test_that_waits_can_be_read(db: psycopg.Connection[Any], seed: Seed) -> None:
    db.row_factory = dict_row
    rows, failed = forward_tests.asked(db, NOW, [])
    assert failed == [] and [r["protocol"] for r in rows] == [t.protocol for t in forward_tests.TESTS] and {(r["state"], r["have"], r["looks"]) for r in rows} == {("en_marcha", 0, 0)}


def test_the_matches_are_asked_first_with_a_connection_that_can_only_read(one_connection: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    measured, failed = learning_report.asked(NOW)
    (opened,) = OPENED
    assert failed == [] and len(measured.tests) == len(forward_tests.TESTS) == 9 and measured.risks is None and "default_transaction_read_only=on" in opened["options"] and opened["autocommit"] is True
    monkeypatch.setattr(pr, "due", lambda _week, _earlier: 1)
    asked: list[datetime] = []

    def read(_conn: Any, *, until: datetime) -> list[pr.Row]:
        asked.append(until)
        return []

    monkeypatch.setattr(pr, "read", read)
    measured, failed = learning_report.asked(NOW)
    assert measured.risks is not None and measured.risks["look"] == 1 and measured.risks["valid"] is False and asked == [day_start(date(2026, 10, 4))], "until the end of Saturday"
    made = job.make(one_connection, at=NOW, code_version="test", measured=measured)
    assert len(made.content["tests"]) == len(forward_tests.TESTS) + 2 and made.content["risks"] == measured.risks and made.content["conclusions"] == []
    assert learning_report.asked(NOW) == (job.Measured(), []), "once the report is made nobody is asked again"


def test_a_month_that_is_not_over_is_not_looked_at(one_connection: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pr, "read", lambda _conn, *, until: pytest.fail("a part of a month"))
    far = datetime.now(UTC) + timedelta(days=400)
    monkeypatch.setattr(pr, "due", lambda _week, _earlier: 1)
    assert learning_report.asked(far)[0].risks is None


def test_what_cannot_be_read_is_named_and_the_rest_goes_on(one_connection: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: Any, **__: Any) -> Any:
        raise psycopg.errors.QueryCanceled("too long")

    monkeypatch.setattr(pr, "due", lambda _week, _earlier: 1)
    monkeypatch.setattr(pr, "read", broken)
    measured, failed = learning_report.asked(NOW)
    assert failed == ["SA-IA724-RIESGOS: QueryCanceled"] and len(measured.tests) == len(forward_tests.TESTS) == 9 and measured.risks is None
    monkeypatch.setattr(psycopg, "connect", broken)
    assert learning_report.asked(NOW) == (job.Measured([], None), ["nothing could be asked: QueryCanceled"])
