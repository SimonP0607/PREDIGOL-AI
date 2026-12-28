"""The calibrators fitted on every outcome that AD-B11 and AD-B14 passed (IA-408, IA-475): the day's fit, the owner's signature and their
state. SHADOW.

    python -m scripts.ia_outcome_cal_fit fit                 # today's fit of each target, as a dry run: prints, writes nothing
    python -m scripts.ia_outcome_cal_fit fit --write         # the same, written (only while FBI_OUTCOME_CAL is shadow, the default)
    python -m scripts.ia_outcome_cal_fit status              # per target: its newest fit and its role
    python -m scripts.ia_outcome_cal_fit sign --market OU --line 2.5 --role CHAMPION --signed-by "Simon" --signature "..." --confirm-owner
    ... --version outcome-cal-v2                             # IA-617 (AD-B15): the same three orders on the fits with the level of each league

``fit`` and ``status`` read through a read-only connection unless ``--write`` is given. ``sign`` is the owner's: it needs
``--confirm-owner``, and a CHAMPION needs a fit with the verdict PASA (the database refuses it too). The worker writes the day's fit on its
own (``outcome_cal_fit``, 05:15 UTC). The targets of branch D (AD-B14: the total corners at 9.5 and the away team's yellow cards at
2.5) are settled by the match's count, which ``day_counts`` reads through the families' door (``scripts.ia_outcome_cal.read_counts``),
for this script and for the worker. 0 provider requests; 0 AI; nothing reaches a reader.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from typing import Any

import psycopg

from fbi.core.config import settings
from fbi.core.version import code_version
from fbi.outcomecal import levels, store
from fbi.research import outcome_cal
from scripts.ia_outcome_cal import read_counts


def _connect(*, write: bool) -> psycopg.Connection[Any]:
    conn = psycopg.connect(settings.database.psycopg_url)
    conn.read_only = not write
    return conn


def day_counts(conn: psycopg.Connection[Any], *, at: datetime) -> dict[str, dict[int, outcome_cal.Counts]]:
    """IA-475: the counts that settle the targets of branch D for ``at``'s fit (reading only), by settlement measure: the finished matches
    of its training window (``fbi.outcomecal.store.counts_since``), as known at the start of its Bogotá day."""
    known_at = store.known_at_of(at)
    since = store.counts_since(known_at)
    return {m: read_counts(conn, m, since=since, until=known_at) for m in store.count_measures()}


def cmd_fit(args: argparse.Namespace) -> int:
    if args.write and store.mode() != "shadow":
        raise SystemExit(f"{store.SWITCH} is off: nothing is written")
    at = datetime.now(UTC)
    if args.version == store.VERSION_LEVELS:
        return _fit_levels(at, write=args.write)
    with _connect(write=args.write) as conn:
        fitted = store.fit_day(conn, at=at, counts=day_counts(conn, at=at))
        written = store.save(conn, fitted, fitted_at=at, code_version=code_version()) if args.write else 0
        if args.write:
            conn.commit()
    print(json.dumps({"known_at": store.known_at_of(at).isoformat(), "written": written,
                      "fits": [{"target": f"{f.target.branch}:{f.target.market}@{f.target.line:g}", "n": None if f.fit is None else f.fit.n,
                                "days": None if f.fit is None else f.fit.days, "params": f.params()} for f in fitted]},
                     ensure_ascii=False, indent=1))
    return 0


def _fit_levels(at: datetime, *, write: bool) -> int:
    with _connect(write=write) as conn:
        fitted = levels.fit_day(conn, at=at)
        written = levels.save(conn, fitted, fitted_at=at, code_version=code_version()) if write else 0
        if write:
            conn.commit()
    fits = [{"target": f"{f.target.market}@{f.target.line:g}", "n": len(f.matches), "leagues": len(f.levels.by_competition),
             **{k: v for k, v in f.params().items() if k != "levels"}} for f in fitted]
    print(json.dumps({"known_at": store.known_at_of(at).isoformat(), "version": levels.VERSION, "written": written, "fits": fits}, indent=1))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    with _connect(write=False) as conn:
        print(json.dumps(store.status(conn, version=args.version), ensure_ascii=False, indent=1, default=str))
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    if not args.confirm_owner:
        raise SystemExit("the signature is the owner's: add --confirm-owner")
    with _connect(write=True) as conn:
        sid = store.sign(conn, market=args.market, line=args.line, role=args.role, signed_by=args.signed_by, signature=args.signature,
                         at=datetime.now(UTC), version=args.version)
        conn.commit()
    print(json.dumps({"signature": sid, "version": args.version, "market": args.market, "line": args.line, "role": args.role}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia_outcome_cal_fit", description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fit")
    p.add_argument("--write", action="store_true")
    p.set_defaults(fn=cmd_fit)
    p = sub.add_parser("status")
    p.set_defaults(fn=cmd_status)
    p = sub.add_parser("sign")
    p.add_argument("--market", required=True, choices=sorted({t.market for ts in store.BY_VERSION.values() for t in ts}))
    p.add_argument("--line", type=float, required=True)
    p.add_argument("--role", choices=(store.CHAMPION, store.RETIRED), required=True)
    p.add_argument("--signed-by", required=True)
    p.add_argument("--signature", required=True)
    p.add_argument("--confirm-owner", action="store_true")
    p.set_defaults(fn=cmd_sign)
    for p in sub.choices.values():
        p.add_argument("--version", choices=sorted(store.BY_VERSION), default=store.VERSION)
    args = parser.parse_args(argv)
    return int(args.fn(args))


if __name__ == "__main__":
    raise SystemExit(main())
