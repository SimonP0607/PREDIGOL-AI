"""The owner's daily database maintenance on the server (predigol-maint.timer), run as the OWNER role (fbi):
what the least-privileged worker may not do, and the retention of operational leftovers.

    python -m scripts.db_maintenance partitions            # odds partitions three months ahead
    python -m scripts.db_maintenance retention             # dry run: what the policy would remove
    python -m scripts.db_maintenance retention --confirm   # remove it (only what is listed below)
    python -m scripts.db_maintenance search --confirm      # the names of the search box (core.search_entries), refreshed
    python -m scripts.db_maintenance prices                # rehearsal: what stays of the prices of the matches already played
    python -m scripts.db_maintenance prices --confirm      # keep only that (needs FBI_ODDS_SETTLED=last)
    python -m scripts.db_maintenance all --confirm

SEARCH refreshes the index the search box reads (``scripts.search_index``): only the owner of a materialized view may do it. Without it
a player, a club or a referee that arrives, and a name that is corrected, are not found: on 22-dec-2026 the index was of 24-nov and 33,000
names were missing (IA-502). Readers keep the previous rows until the new ones are ready; since IA-530 only the rows that changed are written.

RETENTION removes ONLY operational leftovers that nothing reads and that are not history (FASE 10), and what the privacy text says that is
not kept (section 7 of fbi/customer/texts/es/privacy.json; SEG-036, H-BD-10):

  auth.sessions            revoked or expired more than 90 days ago (the audit trail keeps every sign-in)
  auth.audit_events        the address (IP), the browser and any former e-mail address of an account that was erased, the same night; the history of
                           accesses older than 12 months; and of the other lines that old, the address and the browser: the line stays, with who and what.
                           Only with FBI_EVENTS_PURGE=on, the owner's word for the retention of the readers' data; without it, only counted
  raw.provider_minute_usage  per-minute request counters older than 35 days (the daily totals stay in
                           raw.provider_quota)

It never touches fixtures, results, statistics, features, models, predictions, picks,
near-close prices, RAW payloads or any other audit table. Every removal is counted first, recorded in
audit.storage_cleanups with the rows removed, and refused when the newest verified backup is older than 26 hours
(--backups DIR, default /backups as mounted in the ops container).

PRICES keeps, of the matches of a month that has another whole month behind it, the last price before the kick-off of every house, market and line
(``fbi.odds.settled_prices``, BE-156): each month of market.odds_quotes and market.odds_snapshots is copied without the other readings and the copy
takes its place. It is not part of ``all``: on the 2nd of a month it can take half an hour, and bin/maint.sh runs it apart, once the maintenance has
said that it is done. Only with FBI_ODDS_SETTLED=last, the owner's word, with a verified backup of that day, with every month it empties in a copy kept for a
year off the server (--year-copy, the one of the 1st), and once the copies of the day are over (05:35 UTC: the timer comes five minutes before, and it waits for them).

Exit status: 0 done (or nothing to do), 1 refused or failed, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

from fbi.auth.store import AUDIT_FAMILIES
from fbi.core.clock import now as clock_now
from fbi.core.clock import today
from fbi.core.config import settings
from fbi.core.version import code_version
from fbi.customer import events
from fbi.odds import settled_prices
from fbi.odds.partitions import ensure_partitions
from scripts import search_index


@dataclass(frozen=True)
class Rule:
    table: str
    where: str
    why: str
    blank: str | None = None
    """What an UPDATE sets: the line stays and loses only this. None: the line goes."""
    readers: bool = False
    """The readers' own data: it waits for the owner's switch of their retention (``fbi.customer.events.purge_mode``), as what the messenger deletes does."""


TRACE = "(ip IS NOT NULL OR detail ? 'user_agent')"
NO_TRACE = "ip = NULL, detail = detail - 'user_agent'"
ACCESSES = f"action LIKE ANY (ARRAY[{', '.join(repr(a) for a in AUDIT_FAMILIES['access'])}])"
YEAR_OLD = "at < now() - interval '12 months'"
FORMER = ("email IS NOT NULL AND email <> 'deleted-' || target_user_id || '@deleted.invalid' "
          "AND target_user_id IN (SELECT id FROM auth.users WHERE status = 'deleted') AND email NOT IN (SELECT email FROM auth.users)")
"""A line about an account that was erased with an address of its own that is not masked - and that is nobody else's now."""

RULES = (
    Rule("auth.sessions", "coalesce(revoked_at, expires_at) < now() - interval '90 days'",
         "sessions revoked or expired more than 90 days ago; the sign-in history is in auth.audit_events"),
    # whose address it is: who did it, or the account somebody tried to enter. (The console's own lines about that account carry the owner's.)
    Rule("auth.audit_events", f"{TRACE} AND coalesce(actor_user_id, target_user_id) IN (SELECT id FROM auth.users WHERE status = 'deleted')",
         "the address and the browser of an account that was erased", NO_TRACE, readers=True),
    # the address it had before the owner changed it (UX-544): the console masks only the last one (fbi.auth.anonymize)
    Rule("auth.audit_events", FORMER, "an address an erased account had before",
         "email = 'deleted-' || target_user_id || '@deleted.invalid'", readers=True),
    Rule("auth.audit_events", f"{YEAR_OLD} AND {ACCESSES}", "the history of accesses older than 12 months", readers=True),
    Rule("auth.audit_events", f"{YEAR_OLD} AND {TRACE}", "the address and the browser of any other line older than 12 months", NO_TRACE, readers=True),
    Rule("raw.provider_minute_usage", "minute < now() - interval '35 days'",
         "per-minute request counters older than 35 days; daily totals are kept"),
)
BACKUP_MAX_AGE = timedelta(hours=26)


def newest_backup(folder: Path) -> datetime | None:
    newest: datetime | None = None
    for manifest in folder.glob("predigol-*.json"):
        try:
            created = datetime.fromisoformat(json.loads(manifest.read_text())["created_at"].replace("Z", "+00:00"))
        except (OSError, ValueError, KeyError):
            continue
        if (manifest.with_suffix(".dump")).exists() and (newest is None or created > newest):
            newest = created
    return newest


def cmd_partitions(conn: psycopg.Connection) -> int:
    created = ensure_partitions(conn, today=today(), months_ahead=3)
    print(f"partitions: {', '.join(created) if created else 'all present (3 months ahead)'}")
    return 0


def _exists(conn: psycopg.Connection, table: str, column_sql: str) -> bool:
    row = conn.execute("SELECT to_regclass(%s)", (table,)).fetchone()
    if row is None or row[0] is None:
        return False
    try:
        conn.execute(f"SELECT 1 FROM {table} WHERE {column_sql} LIMIT 0")
    except psycopg.Error:
        conn.rollback()
        return False
    return True


def cmd_retention(conn: psycopg.Connection, *, confirm: bool, backups: Path) -> int:
    plan: list[tuple[Rule, int]] = []
    for rule in RULES:
        if not _exists(conn, rule.table, rule.where):
            print(f"retention: {rule.table} - not in this schema, skipped")
            continue
        found = conn.execute(f"SELECT count(*) FROM {rule.table} WHERE {rule.where}").fetchone()
        plan.append((rule, int(found[0]) if found else 0))
    waits = events.purge_mode() != "on"
    for rule, n in plan:
        print(f"retention: {rule.table}: {n} row(s) - {rule.why}{' (only counted: FBI_EVENTS_PURGE is not on)' if waits and rule.readers else ''}")
    plan = [(rule, n) for rule, n in plan if not (waits and rule.readers)]
    if not confirm:
        print("retention: dry run, nothing removed (add --confirm)")
        return 0
    if not any(n for _, n in plan):
        print("retention: nothing to remove")
        return 0
    newest = newest_backup(backups)
    if newest is None or datetime.now(UTC) - newest > BACKUP_MAX_AGE:
        print(f"retention: REFUSED - no verified backup in the last 26 h in {backups}", file=sys.stderr)
        return 1
    removed: list[str] = []
    with conn.transaction():
        for rule, _ in plan:
            cur = conn.execute(f"UPDATE {rule.table} SET {rule.blank} WHERE {rule.where}" if rule.blank else f"DELETE FROM {rule.table} WHERE {rule.where}")
            removed.append(f"{rule.table} {cur.rowcount}{' (blanked)' if rule.blank else ''}")
            conn.execute(
                "INSERT INTO audit.storage_cleanups (kind, subject, rows, backup_label, verified, details, "
                "code_version) VALUES ('retention', %s, %s, %s, true, %s, %s)",
                (rule.table, cur.rowcount, f"newest backup {newest.isoformat()}",
                 Jsonb({"where": rule.where, "why": rule.why, **({"blank": rule.blank} if rule.blank else {})}), code_version()))
    print(f"retention: removed {', '.join(removed)} (recorded in audit.storage_cleanups)")
    return 0


def cmd_search(conn: psycopg.Connection, *, confirm: bool) -> int:
    """The search index as of now (IA-502). A day it may not run (a calendar read is open) is said and left for the next one: 0."""
    rc = search_index.refresh(conn, apply=confirm, force=False)
    if rc == search_index.REFUSED:
        print("search: not refreshed today, the reason is above; the next maintenance tries again")
        return 0
    return rc


A_WHILE = timedelta(minutes=10)
"""How long the prices wait for the copies of the day to be over; asked for earlier than that, they are left for another time."""


def cmd_prices(*, confirm: bool, backups: Path, year_copy: str = "", url: str | None = None) -> int:
    """Without ``confirm``, the rehearsal: each month is copied, checked and measured, and nothing is left behind. ``year_copy``: the name of the newest copy kept for a
    year off the server, checked there."""
    if confirm and not settled_prices.on():
        print(f"prices: {settled_prices.SWITCH} is not «last»: nothing to do")
        return 0
    with psycopg.connect(url or settings.database.psycopg_url, autocommit=True, options="-c statement_timeout=600000") as conn:
        if confirm:
            for name in settled_prices.sweep(conn):
                print(f"prices: {name}, left by a run that was cut short, is gone")
        todo = [(series, month) for series in settled_prices.SERIES for month in settled_prices.months(conn, series, now=clock_now())]
        if not todo:
            print("prices: no month to reduce")
            return 0
        label = ""
        if confirm:
            newest = newest_backup(backups)
            if newest is None or datetime.now(UTC) - newest > BACKUP_MAX_AGE:
                print(f"prices: REFUSED - no verified backup in the last 26 h in {backups}", file=sys.stderr)
                return 1
            label = f"newest backup {newest.isoformat()}; {year_copy}, kept for a year"
            if missing := sorted({f"{month:%Y-%m}" for _, month in todo if not settled_prices.in_the_copy(year_copy, month)}):
                print(f"prices: REFUSED - {', '.join(missing)}: not in a copy kept for a year off the server (the newest: {year_copy or 'none'})", file=sys.stderr)
                return 1
            left = settled_prices.copies_left(clock_now())
            if left > A_WHILE:
                print(f"prices: not now, the copies of the day are being made: they are over in {left.total_seconds() / 60:.0f} minutes")
                return 0
            time.sleep(left.total_seconds())
        for series, month in todo:
            try:
                print(f"prices: {settled_prices.reduce_month(conn, series, month, confirm=confirm, backup=label, version=code_version()).says()}")
            except TimeoutError as busy:
                print(f"prices: {busy}")  # a month without a quiet moment is left for tomorrow
    if not confirm:
        print("prices: a rehearsal, nothing removed (add --confirm)")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="db_maintenance", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cmd", choices=("partitions", "retention", "search", "prices", "all"))
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--backups", type=Path, default=Path("/backups"))
    parser.add_argument("--year-copy", default="", metavar="NAME", help="the newest copy of the 1st of a month, checked off the server (prices)")
    args = parser.parse_args()
    if args.cmd == "prices":
        return cmd_prices(confirm=args.confirm, backups=args.backups, year_copy=args.year_copy)
    with psycopg.connect(settings.database.psycopg_url, options="-c statement_timeout=600000") as conn:
        rc = 0
        if args.cmd in ("partitions", "all"):
            rc |= cmd_partitions(conn)
        if args.cmd in ("retention", "all"):
            rc |= cmd_retention(conn, confirm=args.confirm, backups=args.backups)
        if args.cmd in ("search", "all"):  # the last one: the longest, and what fails here leaves the rest done
            conn.commit()
            rc |= cmd_search(conn, confirm=args.confirm)
    return rc


if __name__ == "__main__":
    sys.exit(main())
