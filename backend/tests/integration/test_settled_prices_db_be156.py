"""The prices of the matches already played, reduced to the ones that say something (BE-156), on PostgreSQL: March 2025, written here and dropped here."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from scripts import db_maintenance

from fbi.odds import settled_prices as sp
from fbi.odds.quote_current import read_in_force
from fbi.odds.quote_taxonomy import sync_definitions
from tests.integration.conftest import Seed

NOW = datetime(2025, 5, 2, tzinfo=UTC)
MARCH = date(2025, 3, 1)
KO1, KO2, KO3 = datetime(2025, 3, 10, 18, tzinfo=UTC), datetime(2025, 4, 1, 12, tzinfo=UTC), datetime(2025, 3, 20, 18, tzinfo=UTC)
H = timedelta(hours=1)


class World:
    """Three matches (played in March, played on 1 April, put off) and two houses, with their prices in the partitions of the two months."""

    def __init__(self, conn: psycopg.Connection[Any], owner: psycopg.Connection[Any], seed: Seed) -> None:
        self.c, self.owner, self.seed = conn, owner, seed
        self.houses = (seed.bookmaker_id, self.one("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (156, 'Casa B') RETURNING id"))
        self.goals = sync_definitions(conn, names={})[5]
        for series in ("odds_quotes", "odds_snapshots"):
            for month, following in (("2025_03", "2025_04"), ("2025_04", "2025_05")):
                conn.execute(f"CREATE TABLE market.{series}_{month} PARTITION OF market.{series} FOR VALUES FROM ('{month.replace('_', '-')}-01') TO ('{following.replace('_', '-')}-01')")
        self.read = self.one("INSERT INTO market.odds_extractions (payload_hash, extractor_version, provider_fixture_id, fetched_at, stamped_by, status) "
                             "VALUES (%s, 'qx-test', 1, %s, 'fetch', 'ok') RETURNING id", seed.payload_hash, KO1)
        self.m1, self.m2, self.m3 = (self.match(n, ko, how) for n, ko, how in ((1561, KO1, "finished"), (1562, KO2, "finished"), (1563, KO3, "postponed")))
        conn.commit()

    def one(self, query: str, *args: Any) -> Any:
        return self.c.execute(query, args).fetchall()[0][0]

    def match(self, n: int, kickoff: datetime, how: str) -> int:
        short = {"finished": "FT", "postponed": "PST"}[how]
        fid: int = self.one("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id", n, self.seed.season_id, self.seed.home_team_id, self.seed.away_team_id, kickoff, short, how)
        return fid

    def quote(self, fid: int, house: int, side: str, odds: str, at: datetime) -> None:
        self.c.execute("INSERT INTO market.odds_quotes (fixture_id, bookmaker_id, definition_id, selection, line, odds_decimal, captured_at, minutes_to_ko, extraction_id) "
                       "VALUES (%s, %s, %s, %s, 2.5, %s, %s, 0, %s)", (fid, self.houses[house], self.goals, side, odds, at, self.read))

    def snapshot(self, fid: int, house: int, side: str, odds: str, at: datetime) -> None:
        self.c.execute("INSERT INTO market.odds_snapshots (fixture_id, bookmaker_id, market_key, selection, line, odds_decimal, captured_at, minutes_to_ko, source, payload_hash) "
                       "VALUES (%s, %s, 'OU', %s, 2.5, %s, %s, 0, 'prematch', %s)", (fid, self.houses[house], side, odds, at, self.seed.payload_hash))

    def rows(self, series: str) -> list[tuple[int, int, str, str, datetime]]:
        found = self.c.execute(f"SELECT fixture_id, bookmaker_id, selection, odds_decimal, captured_at FROM market.{series} WHERE fixture_id = ANY(%s) ORDER BY 1, 2, 3, 5",
                               ([self.m1, self.m2, self.m3],)).fetchall()
        self.c.rollback()
        return sorted((f, self.houses.index(b), s, str(o), at) for f, b, s, o, at in found)

    def decide(self, fid: int, house: int, odds: str, known: datetime, kickoff: datetime) -> None:
        self.c.execute("INSERT INTO intel.decisions (decision_version, known_at, checkpoint, fixture_id, kickoff_at, market_key, selection, line, model_name, odds, bookmaker_id, "
                       "p_model, p_cal, p_market, filters, state, context_status, input_hash) VALUES ('decision-be156', %s, 'T-24h', %s, %s, 'OU', 'Over', 2.5, "
                       "'dixon_coles', %s, %s, 0.60, 0.60, 0.50, '[]', 'INVESTIGACION', 'PENDING', 'be156')", (known, fid, kickoff, odds, self.houses[house]))


@pytest.fixture()
def w(migrated_database: str, seed: Seed) -> Iterator[World]:
    with psycopg.connect(migrated_database) as conn, psycopg.connect(migrated_database, autocommit=True) as owner:
        world = World(conn, owner, seed)
        try:
            yield world
        finally:
            conn.rollback()
            conn.execute("SET session_replication_role = replica")  # the decisions are append-only, for everybody but a test that cleans up after itself
            conn.execute("DELETE FROM intel.decisions WHERE decision_version = 'decision-be156'")
            conn.execute("SET session_replication_role = origin")
            for series in ("odds_quotes", "odds_snapshots"):
                for tail in ("2025_03", "2025_04", "2025_03_kept", "2025_03_gone"):
                    conn.execute(f"DROP TABLE IF EXISTS market.{series}_{tail}")
            conn.execute("DELETE FROM core.fixtures WHERE provider_fixture_id BETWEEN 1561 AND 1563")
            conn.execute("DELETE FROM market.odds_extractions WHERE id = %s", (world.read,))
            conn.execute("DELETE FROM market.bookmakers WHERE provider_bookmaker_id = 156")
            conn.execute("DELETE FROM audit.storage_cleanups WHERE details ->> 'rule' = 'settled_prices'")
            conn.commit()


def _prices(w: World, put: Any) -> None:
    """The same story in either series: every house, line and side read several times."""
    for hours, over, under in ((48, "1.90", "1.95"), (24, "1.85", "2.00"), (3, "1.80", "2.05")):
        for house in (0, 1):
            put(w.m1, house, "Over", over, KO1 - hours * H)
            put(w.m1, house, "Under", under, KO1 - hours * H)
    put(w.m1, 1, "Over", "9.00", KO1 + H)  # not a price of before the match
    put(w.m2, 0, "Over", "2.10", KO2 - 48 * H)  # March; its last word came in April
    put(w.m2, 0, "Over", "2.20", KO2 - 3 * H)
    put(w.m2, 1, "Over", "2.30", KO2 - 48 * H)
    put(w.m2, 1, "Over", "2.35", KO2 - 24 * H)  # this house said nothing in April: March holds its last word
    put(w.m3, 0, "Over", "1.70", KO3 - 48 * H)  # put off: it may be played yet
    put(w.m3, 0, "Over", "1.75", KO3 - 3 * H)
    w.c.commit()


KEPT = [(1, 0, "Over", "1.800", KO1 - 3 * H), (1, 0, "Under", "2.050", KO1 - 3 * H), (1, 1, "Over", "1.800", KO1 - 3 * H), (1, 1, "Under", "2.050", KO1 - 3 * H),
        (2, 0, "Over", "2.200", KO2 - 3 * H), (2, 1, "Over", "2.350", KO2 - 24 * H),
        (3, 0, "Over", "1.700", KO3 - 48 * H), (3, 0, "Over", "1.750", KO3 - 3 * H)]


def _kept(w: World, *more: tuple[int, int, str, str, datetime]) -> list[tuple[int, int, str, str, datetime]]:
    ids = {1: w.m1, 2: w.m2, 3: w.m3}
    return sorted((ids[m], h, s, o, at) for m, h, s, o, at in [*KEPT, *more])


@pytest.mark.parametrize("series", sp.SERIES, ids=lambda s: s.name)
def test_of_a_match_that_is_over_the_last_price_of_every_house_stays(w: World, series: sp.Series) -> None:
    _prices(w, w.quote if series is sp.QUOTES else w.snapshot)
    before = w.rows(series.name)
    assert sp.months(w.owner, series, now=NOW) == [MARCH] and len(before) == 19

    said = sp.reduce_month(w.owner, series, MARCH, confirm=False, say=lambda _: None)
    assert (said.rows, said.kept, said.done) == (18, 7, False) and "would be freed" in said.says()
    assert w.rows(series.name) == before and sp.months(w.owner, series, now=NOW) == [MARCH], "a rehearsal leaves nothing behind"

    done = sp.reduce_month(w.owner, series, MARCH, confirm=True, backup="predigol-test", version="test", say=lambda _: None)
    assert (done.rows, done.kept, done.done) == (18, 7, True)
    assert w.rows(series.name) == _kept(w)
    assert sp.months(w.owner, series, now=NOW) == [], "done once"
    [(subject, rows, details, backup)] = w.c.execute("SELECT subject, rows, details, backup_label FROM audit.storage_cleanups WHERE details ->> 'rule' = 'settled_prices'").fetchall()
    assert (subject, rows, details["kept"], backup) == (f"market.{series.name}_2025_03", 11, 7, "predigol-test")


def test_the_month_is_the_same_table_for_everybody(w: World) -> None:
    """Its bounds, its links, its indexes with their names, and nothing left beside it."""
    _prices(w, w.quote)
    shape = ("SELECT c.conname, c.convalidated, pg_get_constraintdef(c.oid) FROM pg_constraint c WHERE c.conrelid = 'market.odds_quotes_2025_03'::regclass AND contype IN ('f', 'c', 'p') ORDER BY 1, 3")
    looks = "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'market' AND tablename = 'odds_quotes_2025_03' ORDER BY 1"
    bounds = "SELECT pg_get_expr(relpartbound, oid) FROM pg_class WHERE oid = 'market.odds_quotes_2025_03'::regclass"
    hung = ("SELECT count(*) FROM pg_inherits i JOIN pg_class x ON x.oid = i.inhrelid JOIN pg_index n ON n.indexrelid = x.oid WHERE n.indrelid = 'market.odds_quotes_2025_03'::regclass")
    was = [w.owner.execute(q).fetchall() for q in (shape, looks, bounds, hung)]
    sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None)
    now = [w.owner.execute(q).fetchall() for q in (shape, looks, bounds, hung)]
    assert [(v, d) for _, v, d in now[0]] == [(v, d) for _, v, d in was[0]] and now[1:] == was[1:]
    assert w.c.execute("SELECT count(*) FROM pg_class WHERE relname ~ '2025_03_(kept|gone)'").fetchone() == (0,)
    w.quote(w.m1, 0, "Over", "1.77", KO1 - 2 * H)  # the month still takes a row, and still refuses one of a match that does not exist
    with pytest.raises(psycopg.errors.ForeignKeyViolation), w.c.transaction():
        w.quote(-1, 0, "Over", "1.77", KO1 - 2 * H)


def test_it_refuses_a_connection_that_would_hold_everything_until_the_end(w: World) -> None:
    with pytest.raises(ValueError, match="autocommit"):
        sp.reduce_month(w.c, sp.QUOTES, MARCH, confirm=True)


def test_the_price_a_decision_was_taken_at_stays(w: World) -> None:
    _prices(w, w.quote)
    w.c.execute("UPDATE market.market_definitions SET market_key = 'OU' WHERE id = %s", (w.goals,))
    w.decide(w.m1, 0, "1.85", KO1 - 20 * H, KO1)
    w.c.commit()
    sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None)
    assert w.rows("odds_quotes") == _kept(w, (1, 0, "Over", "1.850", KO1 - 24 * H)), "the one it took, with its moment: not the other house's, nor the other side's"


def test_a_month_written_while_it_is_copied_is_left_alone(w: World, monkeypatch: pytest.MonkeyPatch) -> None:
    _prices(w, w.quote)
    links = sp._keep_the_links

    def and_somebody_writes(conn: Any, part: Any, *, say: Any) -> None:
        links(conn, part, say=say)
        w.quote(w.m1, 0, "Over", "1.79", KO1 - H)
        w.c.commit()

    monkeypatch.setattr(sp, "_keep_the_links", and_somebody_writes)
    with pytest.raises(sp.NotTheSameError, match="somebody wrote it"):
        sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None)
    assert len(w.rows("odds_quotes")) == 20, "every row is there, the new one too"
    monkeypatch.setattr(sp, "_keep_the_links", links)
    assert sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None).kept == 7, "the next run begins again, over what the other one left"
    assert (w.m1, 0, "Over", "1.790", KO1 - H) in w.rows("odds_quotes")


def test_the_old_table_of_a_run_that_was_cut_short_goes_with_the_next(w: World, migrated_database: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
                                                                      capsys: pytest.CaptureFixture[str]) -> None:
    """OPS-042: the change writes the month down as done, so between it and the drop nothing else would ever look for what is left."""
    _prices(w, w.quote)
    drop, seen = sp._drop_the_old, []

    def the_server_goes_off(conn: Any, part: Any) -> None:
        seen.append(part.name)
        if len(seen) == 2:
            raise KeyboardInterrupt
        drop(conn, part)

    monkeypatch.setattr(sp, "_drop_the_old", the_server_goes_off)
    with pytest.raises(KeyboardInterrupt):
        sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None)
    monkeypatch.setattr(sp, "_drop_the_old", drop)
    names = "SELECT indexname FROM pg_indexes WHERE schemaname = 'market' AND tablename = 'odds_quotes_2025_03' ORDER BY 1"
    assert sp.months(w.owner, sp.QUOTES, now=NOW) == [] and w.rows("odds_quotes") == _kept(w)
    w.owner.execute("CREATE TABLE market.odds_quotes_2025_02_gone (id bigint)")  # nothing in its place: it is nobody's leftover, and it stays
    monkeypatch.setattr(db_maintenance, "clock_now", lambda: NOW)
    monkeypatch.setenv("FBI_ODDS_SETTLED", "last")
    (tmp_path / "predigol-x.json").write_text(json.dumps({"created_at": datetime.now(UTC).isoformat()}))
    (tmp_path / "predigol-x.dump").touch()
    try:
        assert db_maintenance.cmd_prices(confirm=False, backups=tmp_path, url=migrated_database) == 0
        assert w.owner.execute("SELECT to_regclass('market.odds_quotes_2025_03_gone') IS NOT NULL").fetchone() == (True,), "a rehearsal touches nothing"
        capsys.readouterr()
        assert db_maintenance.cmd_prices(confirm=True, backups=tmp_path, year_copy="predigol-20250401T041900Z", url=migrated_database) == 0
        assert "market.odds_quotes_2025_03_gone, left by a run that was cut short, is gone" in capsys.readouterr().out
        assert w.owner.execute("SELECT to_regclass('market.odds_quotes_2025_03_gone'), to_regclass('market.odds_quotes_2025_02_gone') IS NOT NULL").fetchone() == (None, True)
    finally:
        w.owner.execute("DROP TABLE market.odds_quotes_2025_02_gone")
    assert w.rows("odds_quotes") == _kept(w)
    assert not [r for r in w.owner.execute(names).fetchall() if "kept" in str(r[0])], "its indexes have the names of always"


def test_a_reader_is_never_kept_waiting(w: World, migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> None:
    _prices(w, w.quote)
    monkeypatch.setattr(sp, "SWAP_TRIES", 2)
    monkeypatch.setattr(sp, "SWAP_PAUSE", 0.0)
    links = sp._keep_the_links
    said: list[str] = []
    with psycopg.connect(migrated_database) as reader:

        def and_somebody_reads(conn: Any, part: Any, *, say: Any) -> None:
            links(conn, part, say=say)
            reader.execute("SELECT count(*) FROM market.odds_quotes WHERE fixture_id = %s", (w.m1,))

        monkeypatch.setattr(sp, "_keep_the_links", and_somebody_reads)
        with pytest.raises(TimeoutError, match="no quiet moment"):
            sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=said.append)
    assert len([s for s in said if "somebody is using it" in s]) == 2 and len(w.rows("odds_quotes")) == 19


def test_the_page_of_an_old_match_shows_the_same_book(w: World) -> None:
    """``read_in_force`` before and after: the prices of the answer in force, and of each the provider's last word; a line withdrawn the day before does not come back."""

    def body(name: str, at: datetime, stamped: str) -> int:
        w.c.execute("INSERT INTO raw.ingestion_payloads (hash, run_id, endpoint, fetched_at, http_status, file_path, bytes) VALUES (%s, %s, '/odds', %s, 200, 'x', 1)", (name, w.seed.run_id, at))
        if stamped == "fetch":
            w.c.execute("INSERT INTO market.odds_asks (provider_fixture_id, asked_at, minutes_to_ko, results, payload_hash) VALUES (1561, %s, %s, 1, %s)",
                        (at, int((KO1 - at).total_seconds() // 60), name))
        return int(w.one("INSERT INTO market.odds_extractions (payload_hash, extractor_version, provider_fixture_id, fixture_id, fetched_at, captured_at, stamped_by, status) "
                         "VALUES (%s, 'qx-test', 1561, %s, %s, %s, %s, 'ok') RETURNING id", name, w.m1, at, at, stamped))

    def says(extraction: int, at: datetime, house: int, side: str, line: str, odds: str) -> None:
        w.c.execute("INSERT INTO market.odds_quotes (fixture_id, bookmaker_id, definition_id, selection, line, odds_decimal, captured_at, minutes_to_ko, extraction_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s)", (w.m1, w.houses[house], w.goals, side, line, odds, at, extraction))

    day_before, seen, last = KO1 - 24 * H, KO1 - 3 * H, KO1 - H / 2
    old, force, final = body("be156-a", day_before, "fetch"), body("be156-b", seen, "fetch"), body("be156-c", last, "provider_update")
    for side, a, b, c in (("Over", "1.90", "1.80", "1.75"), ("Under", "1.95", "2.05", "2.10")):
        says(old, day_before, 0, side, "2.5", a)
        says(old, day_before, 0, side, "3.5", "3.00")
        says(force, seen, 0, side, "2.5", b)
        says(final, last, 0, side, "2.5", c)
    says(force, seen, 1, "Over", "2.5", "1.83")  # the other house left before the end
    w.c.commit()

    def shown() -> list[tuple[int, str, str, str]]:
        book = read_in_force(w.owner, w.m1)
        assert book is not None
        return sorted((w.houses.index(q.bookmaker_id), q.selection, str(q.line), str(q.odds)) for q in book.quotes)

    try:
        before = shown()
        assert before == [(0, "Over", "2.50", "1.750"), (0, "Under", "2.50", "2.100"), (1, "Over", "2.50", "1.830")]
        sp.reduce_month(w.owner, sp.QUOTES, MARCH, confirm=True, say=lambda _: None)
        assert w.one("SELECT count(*) FROM market.odds_quotes WHERE fixture_id = %s", w.m1) == 5 and shown() == before
    finally:
        w.c.rollback()
        w.c.execute("DELETE FROM market.odds_quotes WHERE extraction_id = ANY(%s)", ([old, force, final],))
        w.c.execute("DELETE FROM market.odds_asks WHERE provider_fixture_id = 1561")
        w.c.execute("DELETE FROM market.odds_extractions WHERE id = ANY(%s)", ([old, force, final],))
        w.c.execute("DELETE FROM raw.ingestion_payloads WHERE hash LIKE 'be156-%%'", ())
        w.c.commit()


def test_the_maintenance_asks_for_the_owners_word_and_a_copy_of_today(w: World, migrated_database: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _prices(w, w.quote)
    at = {"now": NOW}
    waited: list[float] = []
    monkeypatch.setattr(db_maintenance, "clock_now", lambda: at["now"])
    monkeypatch.setattr("scripts.db_maintenance.time.sleep", waited.append)

    def run(*, confirm: bool, year_copy: str = "predigol-20250401T041900Z") -> tuple[int, str]:
        code = db_maintenance.cmd_prices(confirm=confirm, backups=tmp_path, year_copy=year_copy, url=migrated_database)
        said = capsys.readouterr()
        return code, said.out + said.err

    monkeypatch.delenv("FBI_ODDS_SETTLED", raising=False)
    assert run(confirm=True) == (0, "prices: FBI_ODDS_SETTLED is not «last»: nothing to do\n"), "every night, without his word"
    code, said = run(confirm=False)
    assert code == 0 and "18 rows, 7 stay (38.9 %)" in said and "would be freed" in said and "a rehearsal, nothing removed" in said
    monkeypatch.setenv("FBI_ODDS_SETTLED", "last")
    code, said = run(confirm=True)
    assert code == 1 and "no verified backup" in said and len(w.rows("odds_quotes")) == 19
    (tmp_path / "predigol-x.json").write_text(json.dumps({"created_at": datetime.now(UTC).isoformat()}))
    (tmp_path / "predigol-x.dump").touch()
    for copy in ("", "predigol-20250301T041900Z"):  # none, or one of when March was beginning: what goes would be in no copy that lasts (OPS-042)
        code, said = run(confirm=True, year_copy=copy)
        assert code == 1 and "REFUSED - 2025-03: not in a copy kept for a year" in said and len(w.rows("odds_quotes")) == 19
    at["now"] = NOW.replace(hour=3, minute=0)
    code, said = run(confirm=True)
    assert code == 0 and "the copies of the day are being made" in said and waited == [] and len(w.rows("odds_quotes")) == 19
    at["now"] = NOW.replace(hour=5, minute=31)
    code, said = run(confirm=True)
    assert waited == [240.0], "the timer comes before the copies are over: it waits for them"
    assert code == 0 and "GB freed" in said and w.rows("odds_quotes") == _kept(w)
    waited.clear()
    assert run(confirm=True) == (0, "prices: no month to reduce\n") and waited == [], "a month is done once, and the next night has nothing to wait for"
