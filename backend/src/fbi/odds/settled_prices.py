"""What stays of the prices of the matches already played (BE-156; the owner, 28 Dec 2026: the last price of each house before the kick-off, «y que quede así»).

A match is read some thirty times in the three days before it and every reading is stored, so of each price there are 5.4 rows on average. On that day the two series of prices were 12.4
of the 58 GB of the database, and every GB counts twice: in it and in the copy each deployment restores to prove. What takes the room is not the houses, it is the readings.

WHAT STAYS of a match that is over, in ``market.odds_quotes`` and ``market.odds_snapshots``: the last price before the kick-off of each house, market, line and selection, and every price
a pick or a decision was taken at. With EVERY house: the market's own probability needs the whole list of at least three of them (``fbi.families.versus``, ``fbi.countcal.market``,
``fbi.familydecisions.outcomes``), and the best two of a line rarely are of the same one. Of a match that is not over (postponed, suspended), everything.

WHAT GOES: how each price moved in those three days. It stays in the provider's own answers (RAW, 1 GB, never deleted): ``scripts.extract_odds_quotes`` can write it again.
``market.market_consensus`` is not touched (2 GB): the memory kept of each match tells its first reading of the week, and the experiment EXP-E2, which is still counting its matches,
needs the one before the line-ups.

WHEN: on the 2nd of each month, the month that already has another whole one behind it. So the current month and the one before are always whole - what is measured with a price some hours
before the kick-off looks back four weeks - and the copy of the 1st, which is kept for a year, has everything that goes. ``settled_before`` is the one rule, and the reader of an old match
(``fbi.odds.quote_current``) asks it too.

HOW. The two series are partitioned by month and an old month is written by nobody, so nothing is deleted row by row (that would leave the files as big and write some 5 GB of log):
what stays is copied to a new table, checked against the old one, and takes its place in one short step; the old one is dropped with it, and the disk is free at once.

Run by the owner of the tables (``scripts.db_maintenance prices``): the worker may not create one. Never while the copies of the day are made (``COPIES``). Nothing here asks the
provider.
"""

from __future__ import annotations

import os
import time as clock
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import partial
from typing import Any, Final

import psycopg
from psycopg import sql
from psycopg.rows import tuple_row

OVER: Final = ("finished", "cancelled")
"""The matches whose prices are reduced; the ones of any other keep every row."""
COPIES: Final = (time(2, 50), time(5, 35))
"""The hours (UTC) in which the copies of the day are made and proven: nothing this big is written in them (Seguridad, 28 Dec 2026)."""
LOCK: Final = 0x1B156
CHUNK: Final = 400
"""Matches copied by each statement."""
SWAP_TRIES: Final = 12
SWAP_PAUSE: Final = 10.0
"""Seconds between two tries of the change of table: it needs a moment without readers, and never makes them wait more than its ``lock_timeout``."""


@dataclass(frozen=True, slots=True)
class Series:
    """A series of prices partitioned by month of ``captured_at``."""

    name: str
    key: tuple[str, ...]
    """What a price is of; with ``captured_at``, the primary key."""
    cited: str
    """The rows of it a pick or a decision was taken at: a SELECT of the key and ``captured_at``, for the matches ``%(ids)s``."""


QUOTES: Final = Series(
    "odds_quotes", ("fixture_id", "bookmaker_id", "definition_id", "selection", "line"),
    """SELECT DISTINCT ON (d.id, q.definition_id) q.fixture_id, q.bookmaker_id, q.definition_id, q.selection, q.line, q.captured_at
         FROM intel.decisions d JOIN market.market_definitions m ON m.market_key = d.market_key AND m.scope = 'prematch'
         JOIN market.odds_quotes q ON q.fixture_id = ANY(%(ids)s) AND q.fixture_id = d.fixture_id AND q.bookmaker_id = d.bookmaker_id AND q.definition_id = m.id AND q.selection = d.selection
                                  AND q.line = d.line AND q.odds_decimal = d.odds AND q.captured_at <= d.known_at
        WHERE d.fixture_id = ANY(%(ids)s) AND d.odds IS NOT NULL
        ORDER BY d.id, q.definition_id, q.captured_at DESC""")
SNAPSHOTS: Final = Series(
    "odds_snapshots", ("fixture_id", "bookmaker_id", "market_key", "selection", "line"),
    """SELECT p.fixture_id, p.bookmaker_id, p.market_key, p.selection, p.line, p.odds_captured_at AS captured_at FROM picks.picks p
        WHERE p.fixture_id = ANY(%(ids)s) AND p.odds_captured_at IS NOT NULL""")
SERIES: Final = (QUOTES, SNAPSHOTS)

Say = Callable[[str], None]

SWITCH: Final = "FBI_ODDS_SETTLED"


def on() -> bool:
    """The owner's word (``FBI_ODDS_SETTLED=last``): without it the clean-up only says what it would do. Taking it back stops the next one; what went is in RAW."""
    return os.environ.get(SWITCH, "off").strip().lower() == "last"


def copies_left(now: datetime) -> timedelta:
    """How long until the copies of the day are over; nothing when they are not being made."""
    here = now.astimezone(UTC)
    begins, ends = (datetime.combine(here.date(), at, UTC) for at in COPIES)
    return ends - here if begins <= here < ends else timedelta(0)


def _alone(conn: psycopg.Connection[Any]) -> None:
    """Each step is a transaction of its own: in a connection that opens one with the first query, none of them would be final until the last, and the locks of all would be held."""
    if not conn.autocommit:
        raise ValueError("the prices are reduced step by step: the connection has to be in autocommit")


def _month(day: date) -> date:
    return day.replace(day=1)


def _next(month: date) -> date:
    return _month(month + timedelta(days=32))


def settled_before(now: datetime) -> date:
    """The first day of the oldest month that is still whole: the one before the current one, and from the 2nd on, when the copy of the 1st is already made. A price captured before
    it, or a match kicked off before it, is of a settled month."""
    yesterday = (now.astimezone(UTC) - timedelta(days=1)).date()
    return _month(_month(yesterday) - timedelta(days=1))


def in_the_copy(copy: str, month: date) -> bool:
    """Whether a copy of the database, told by its name (``predigol-20270101T041657Z``), was made once the month was over, and so holds every row of it (OPS-042)."""
    try:
        made = datetime.strptime(copy, "predigol-%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
    except ValueError:
        return False
    return made.date() >= _next(month)


def is_settled(kickoff_at: datetime, now: datetime) -> bool:
    """Whether the prices of a match with this kick-off may have been reduced to the last ones."""
    return kickoff_at.astimezone(UTC).date() < settled_before(now)


@dataclass(frozen=True, slots=True)
class MonthReport:
    table: str
    rows: int
    kept: int
    bytes_before: int
    bytes_after: int
    seconds: float
    done: bool

    def says(self) -> str:
        freed = (self.bytes_before - self.bytes_after) / 1e9
        return (f"{self.table}: {self.rows:,} rows, {self.kept:,} stay ({100 * self.kept / max(self.rows, 1):.1f} %), "
                f"{freed:.2f} GB {'freed' if self.done else 'would be freed'} in {self.seconds:.0f} s")


class NotTheSameError(RuntimeError):
    """What would stay is not what the rule says: nothing was changed."""


def months(conn: psycopg.Connection[Any], series: Series, *, now: datetime) -> list[date]:
    """The settled months of a series that hold rows nobody needs any more, oldest first. A month already reduced has one row of nearly every price, so it is told by its record."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid WHERE i.inhparent = %s::regclass", (f"market.{series.name}",))
        found = {str(r[0]) for r in cur.fetchall()}
        cur.execute("SELECT subject FROM audit.storage_cleanups WHERE kind = 'retention' AND verified AND details ->> 'rule' = 'settled_prices'")
        done = {str(r[0]) for r in cur.fetchall()}
    limit = settled_before(now)
    out = []
    for name in sorted(found):
        tail = name.removeprefix(f"{series.name}_")
        if not (len(tail) == 7 and tail[:4].isdigit() and tail[4] == "_" and tail[5:].isdigit()):
            continue  # the default partition
        month = date(int(tail[:4]), int(tail[5:]), 1)
        if month < limit and f"market.{name}" not in done:
            out.append(month)
    return out


def _on(left: str, right: str, columns: tuple[str, ...]) -> sql.Composed:
    return sql.SQL(" AND ").join(sql.SQL("{l}.{c} = {r}.{c}").format(l=sql.SQL(left), r=sql.SQL(right), c=sql.Identifier(c)) for c in columns)


def _kept_sql(series: Series, part: sql.Identifier, columns: Sequence[str]) -> sql.Composed:
    """The rows of a month that stay, for the matches ``%(ids)s``: of a match that is over, the last one of each price before the kick-off - unless one of the months that follow holds
    a later one - and the cited ones; of any other, all. A row at or after the kick-off (none on 28 Dec 2026) is not a price of before it."""
    key = sql.SQL(", ").join(sql.SQL("q.{}").format(sql.Identifier(c)) for c in series.key)
    return sql.SQL("""
        WITH cited AS MATERIALIZED ({who}), later AS MATERIALIZED (
            SELECT DISTINCT {key} FROM {whole} q JOIN core.fixtures f ON f.id = q.fixture_id
             WHERE q.fixture_id = ANY(%(ids)s) AND q.captured_at >= %(end)s AND q.captured_at < %(reach)s AND q.captured_at < f.kickoff_at)
        SELECT {columns} FROM (
            SELECT q.*, f.kickoff_at, f.status_group = ANY(%(over)s) AS over, lead(q.captured_at) OVER (PARTITION BY {key} ORDER BY q.captured_at) AS following
              FROM {part} q JOIN core.fixtures f ON f.id = q.fixture_id WHERE q.fixture_id = ANY(%(ids)s)) q
          LEFT JOIN later l ON {same}
         WHERE NOT q.over
            OR (q.captured_at < q.kickoff_at AND (q.following IS NULL OR q.following >= q.kickoff_at) AND l.fixture_id IS NULL)
            OR EXISTS (SELECT 1 FROM cited c WHERE {cited})
         ORDER BY {key}, q.captured_at""").format(
        who=sql.SQL(series.cited), part=part, whole=sql.Identifier("market", series.name), same=_on("l", "q", series.key), cited=_on("c", "q", (*series.key, "captured_at")),
        key=key, columns=sql.SQL(", ").join(sql.SQL("q.{}").format(sql.Identifier(c)) for c in columns))


def _whole_sql(series: Series, old: sql.Identifier, new: sql.Identifier, columns: Sequence[str]) -> sql.Composed:
    """How many copied rows ARE one of the month's, whole. All of them, or the copy is not one."""
    alike = sql.SQL(" AND ").join(sql.SQL("n.{c} IS NOT DISTINCT FROM o.{c}").format(c=sql.Identifier(c)) for c in columns)
    return sql.SQL("SELECT count(*) FROM {new} n JOIN {old} o ON {same} WHERE n.fixture_id = ANY(%(ids)s) AND o.fixture_id = ANY(%(ids)s) AND {alike}").format(
        new=new, old=old, same=_on("n", "o", (*series.key, "captured_at")), alike=alike)


def _lost_sql(series: Series, old: sql.Identifier, new: sql.Identifier) -> sql.Composed:
    """How many prices of the month's matches would be left without their last word before the kick-off, here or in the months that follow. None, or the rule was not followed. It is
    asked another way than ``_kept_sql`` does: the newest moment of each price, looked for in the copy."""
    key = sql.SQL(", ").join(sql.SQL("q.{}").format(sql.Identifier(c)) for c in series.key)
    return sql.SQL("""
        SELECT count(*) FROM (SELECT {key}, max(q.captured_at) AS said FROM {old} q JOIN core.fixtures f ON f.id = q.fixture_id
                               WHERE q.fixture_id = ANY(%(ids)s) AND q.captured_at < f.kickoff_at GROUP BY {key}) o
          LEFT JOIN {new} n ON n.fixture_id = ANY(%(ids)s) AND {here} AND n.captured_at = o.said
          LEFT JOIN (SELECT DISTINCT {key} FROM {whole} q JOIN core.fixtures f ON f.id = q.fixture_id
                      WHERE q.fixture_id = ANY(%(ids)s) AND q.captured_at >= %(end)s AND q.captured_at < f.kickoff_at) l ON {then}
         WHERE n.fixture_id IS NULL AND l.fixture_id IS NULL""").format(
        key=key, old=old, new=new, whole=sql.Identifier("market", series.name), here=_on("n", "o", series.key), then=_on("l", "o", series.key))


def _one(conn: psycopg.Connection[Any], query: sql.Composed | sql.SQL | str, params: Any = None) -> Any:
    row = conn.cursor(row_factory=tuple_row).execute(query, params).fetchone()
    return row[0] if row else None


def _all(conn: psycopg.Connection[Any], query: sql.Composed | sql.SQL | str, params: Any = None) -> list[tuple[Any, ...]]:
    return conn.cursor(row_factory=tuple_row).execute(query, params).fetchall()


@dataclass(frozen=True, slots=True)
class _Part:
    """A month of a series, as the catalog has it. Its bounds are read, never written again: they were set in whatever time zone the session that made it was in."""

    series: Series
    name: str
    bounds: str
    """``FOR VALUES FROM (…) TO (…)``."""
    holds: str
    """The same as a condition on a row."""
    end: datetime

    @property
    def table(self) -> sql.Identifier:
        return sql.Identifier("market", self.name)

    @property
    def copy(self) -> sql.Identifier:
        return sql.Identifier("market", f"{self.name}_kept")

    @property
    def gone(self) -> sql.Identifier:
        return sql.Identifier("market", f"{self.name}_gone")


def _part(conn: psycopg.Connection[Any], series: Series, month: date) -> _Part:
    name = f"{series.name}_{month:%Y_%m}"
    bounds, holds, end = _all(conn, """
        SELECT pg_get_expr(c.relpartbound, c.oid), pg_get_partition_constraintdef(c.oid),
               (regexp_match(pg_get_expr(c.relpartbound, c.oid), 'TO \\(''([^'']+)''\\)'))[1]::timestamptz
          FROM pg_class c WHERE c.oid = %s::regclass""", (f"market.{name}",))[0]
    return _Part(series, name, str(bounds), str(holds), end)


def _copy(conn: psycopg.Connection[Any], part: _Part, *, say: Say) -> tuple[int, int]:
    """What stays of the month, in a table of its own and checked. (rows of the month, rows that stay.)"""
    series = part.series
    conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(part.copy))
    conn.execute(sql.SQL("CREATE TABLE {} (LIKE {} INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING INDEXES INCLUDING COMMENTS)").format(part.copy, part.table))
    conn.execute(sql.SQL("ALTER TABLE {} ADD CONSTRAINT the_month CHECK ({})").format(part.copy, sql.SQL(part.holds)))
    columns = [str(r[0]) for r in _all(conn, "SELECT column_name FROM information_schema.columns WHERE table_schema = 'market' AND table_name = %s ORDER BY ordinal_position", (part.name,))]
    ids = [int(r[0]) for r in _all(conn, sql.SQL("SELECT DISTINCT fixture_id FROM {} ORDER BY 1").format(part.table))]
    names = sql.SQL(", ").join(map(sql.Identifier, columns))
    kept, query = 0, sql.SQL("INSERT INTO {} ({}) ").format(part.copy, names) + _kept_sql(series, part.table, columns)
    whole, lost = _whole_sql(series, part.table, part.copy, columns), _lost_sql(series, part.table, part.copy)
    for i in range(0, len(ids), CHUNK):
        some: dict[str, Any] = {"ids": ids[i:i + CHUNK], "end": part.end}
        n = conn.execute(query, some | {"over": list(OVER), "reach": part.end + timedelta(days=62)}).rowcount
        same, missing = _one(conn, whole, some), _one(conn, lost, some)
        if same != n or missing:
            raise NotTheSameError(f"market.{part.name}: {n - same} of the {n} rows copied are not the month's, and {missing} prices lose their last word")
        kept += n
        say(f"market.{part.name}: {min(i + CHUNK, len(ids)):,} of {len(ids):,} matches, {kept:,} rows stay")
    if _one(conn, sql.SQL("SELECT count(*) FROM {}").format(part.copy)) != kept:
        raise NotTheSameError(f"market.{part.name}: the copy does not hold the {kept} rows written")
    return int(_one(conn, sql.SQL("SELECT count(*) FROM {}").format(part.table))), kept


def _size(conn: psycopg.Connection[Any], table: sql.Identifier) -> int:
    return int(_one(conn, "SELECT pg_total_relation_size(%s::regclass)", (table.as_string(conn),)) or 0)


def _patiently(conn: psycopg.Connection[Any], what: str, step: Callable[[], object], *, say: Say) -> None:
    """One short step that needs a moment without readers: it waits 4 seconds for it at most, so nobody is kept waiting longer, and tries again later."""
    for attempt in range(1, SWAP_TRIES + 1):
        try:
            with conn.transaction():
                conn.execute("SET LOCAL lock_timeout = '4s'")
                step()
            return
        except (psycopg.errors.LockNotAvailable, psycopg.errors.DeadlockDetected):
            say(f"{what}: somebody is using it (try {attempt} of {SWAP_TRIES})")
            clock.sleep(SWAP_PAUSE)
    raise TimeoutError(f"{what}: no quiet moment in {SWAP_TRIES} tries. What was there is still there; the next run begins again")


def _keep_the_links(conn: psycopg.Connection[Any], part: _Part, *, say: Say) -> None:
    """The month's foreign keys on the copy: added without looking (an instant) and then checked without stopping anybody. Attaching finds them made and does not read the rows."""
    for name, definition in _all(conn, "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = %s::regclass AND contype = 'f' ORDER BY conname", (f"market.{part.name}",)):
        add = sql.SQL("ALTER TABLE {} ADD CONSTRAINT {} {} NOT VALID").format(part.copy, sql.Identifier(str(name)), sql.SQL(str(definition)))
        _patiently(conn, f"market.{part.name}", partial(conn.execute, add), say=say)
        with conn.transaction():
            conn.execute(sql.SQL("ALTER TABLE {} VALIDATE CONSTRAINT {}").format(part.copy, sql.Identifier(str(name))))


def _change_places(conn: psycopg.Connection[Any], part: _Part, *, rows: int) -> None:
    """The copy in the place of the month: an instant, whole or not at all. Nobody may have written the month since it was copied."""
    parent = sql.Identifier("market", part.series.name)
    conn.execute(sql.SQL("LOCK TABLE {} IN SHARE MODE").format(part.table))
    if _one(conn, sql.SQL("SELECT count(*) FROM {}").format(part.table)) != rows:
        raise NotTheSameError(f"market.{part.name}: somebody wrote it while it was being copied")
    conn.execute(sql.SQL("ALTER TABLE {} DETACH PARTITION {}").format(parent, part.table))
    conn.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(part.table, sql.Identifier(f"{part.name}_gone")))
    conn.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(part.copy, sql.Identifier(part.name)))
    conn.execute(sql.SQL("ALTER TABLE {} ATTACH PARTITION {} {}").format(parent, part.table, sql.SQL(part.bounds)))
    conn.execute(sql.SQL("ALTER TABLE {} DROP CONSTRAINT the_month").format(part.table))


def _drop_the_old(conn: psycopg.Connection[Any], part: _Part) -> None:
    """The month as it was goes, and the disk with it; its indexes leave their names to the ones of the copy."""
    shape = "regexp_replace(indexdef, '^CREATE (UNIQUE )?INDEX \\S+ ON \\S+ ', '')"
    names = {str(r[1]): str(r[0]) for r in _all(conn, f"SELECT indexname, {shape} FROM pg_indexes WHERE schemaname = 'market' AND tablename = %s", (f"{part.name}_gone",))}
    conn.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(part.gone))
    for name, looks in _all(conn, f"SELECT indexname, {shape} FROM pg_indexes WHERE schemaname = 'market' AND tablename = %s", (part.name,)):
        if names.get(str(looks), str(name)) != str(name):
            conn.execute(sql.SQL("ALTER INDEX {} RENAME TO {}").format(sql.Identifier("market", str(name)), sql.Identifier(names[str(looks)])))


def sweep(conn: psycopg.Connection[Any], *, say: Say = print) -> list[str]:
    """The old tables a run left behind because it was cut short between the change of table and the drop: the month is written down as done in the change itself, so no
    run would look at it again, and gigabytes would stay with it (OPS-042). Only of a month whose new table is in its place."""
    _alone(conn)
    left = []
    for series in SERIES:
        for (name,) in _all(conn, """
                SELECT left(g.relname, -5) FROM pg_class g JOIN pg_class c ON c.relnamespace = g.relnamespace AND c.relname = left(g.relname, -5)
                  JOIN pg_inherits i ON i.inhrelid = c.oid AND i.inhparent = %s::regclass
                 WHERE g.relnamespace = 'market'::regnamespace AND g.relkind = 'r' AND NOT g.relispartition AND g.relname ~ %s ORDER BY 1""",
                (f"market.{series.name}", f"^{series.name}_[0-9]{{4}}_[0-9]{{2}}_gone$")):
            part = _part(conn, series, date(int(name[-7:-3]), int(name[-2:]), 1))
            _patiently(conn, f"market.{part.name}", partial(_drop_the_old, conn, part), say=say)
            left.append(f"market.{part.name}_gone")
    return left


def reduce_month(conn: psycopg.Connection[Any], series: Series, month: date, *, confirm: bool, backup: str = "", version: str = "", say: Say = print) -> MonthReport:
    """One month of one series. Without ``confirm`` what stays is copied, checked and measured, and nothing is left behind; with it, the copy takes the place of the month.
    ``conn`` in autocommit."""
    _alone(conn)
    began = clock.monotonic()
    part = _part(conn, series, month)
    if confirm:
        _patiently(conn, f"market.{part.name}", lambda: _drop_the_old(conn, part), say=say)  # what a run that was cut short left behind
    with conn.transaction(force_rollback=not confirm):
        conn.execute("SET LOCAL statement_timeout = '30min'")
        conn.execute("SET LOCAL work_mem = '128MB'")
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        conn.execute(sql.SQL("LOCK TABLE {} IN SHARE MODE").format(part.table))
        rows, kept = _copy(conn, part, say=say)
        conn.execute(sql.SQL("ANALYZE {}").format(part.copy))
        before, after = _size(conn, part.table), _size(conn, part.copy)
    if confirm:
        _keep_the_links(conn, part, say=say)

        def change() -> None:
            _change_places(conn, part, rows=rows)
            conn.execute(
                "INSERT INTO audit.storage_cleanups (kind, subject, rows, bytes, backup_label, verified, details, code_version) "
                "VALUES ('retention', %s, %s, %s, %s, true, jsonb_build_object('rule', 'settled_prices', 'kept', %s::bigint), %s)",
                (f"market.{part.name}", rows - kept, max(before - after, 0), backup, kept, version))

        _patiently(conn, f"market.{part.name}", change, say=say)
        _patiently(conn, f"market.{part.name}", lambda: _drop_the_old(conn, part), say=say)
    return MonthReport(f"market.{part.name}", rows, kept, before, after, clock.monotonic() - began, confirm)
