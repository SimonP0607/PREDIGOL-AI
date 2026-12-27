"""The registry of sources (IA-062) and its policy (IA-063), from the command line.

    python -m scripts.ia_sources_load load                 # after a deploy: the pinned directory and exclusion list (idempotent)
    python -m scripts.ia_sources_load load --dry-run       # what it would load, without writing
    python -m scripts.ia_sources_load status               # versions in force, counts per state, signatures, switches
    python -m scripts.ia_sources_load check-url https://www.marca.com/futbol/...   # what the policy says of one page
    python -m scripts.ia_sources_load tiers                # the tier the directory implies vs ai.sources (tiers-v1): a report
    python -m scripts.ia_sources_load shadow --days 14     # what the policy blocked or would have blocked (ai.source_policy_log)
    python -m scripts.ia_sources_load sign --source bra-agencia-brasil-esportes --reason "..." --confirm-owner
    python -m scripts.ia_sources_load sign --revoke --source ... --reason "..." --confirm-owner
    python -m scripts.ia_sources_load sign-exclusion --reason "..." --confirm-owner
    python -m scripts.ia_sources_load clubs                # IA-397: the club sites of the directory that ai.sources would get (a plan)
    python -m scripts.ia_sources_load clubs --apply --confirm-owner    # write them (the owner's decision of 15-dic-2026)
    python -m scripts.ia_sources_load clubs --revert --confirm-owner   # undo exactly what --apply wrote
    python -m scripts.ia_sources_load clubs --supplement [--apply | --revert] [--confirm-owner]   # IA-570: the lots of sites found one by one
    python -m scripts.ia_sources_load outlets [--apply | --revert] [--confirm-owner]   # IA-595: what the other sites are (press, fans, tipsters...)

``load`` and the two ``sign`` commands write only to the append-only tables of migration 0139; ``sign`` refuses without ``--confirm-owner``
(only the owner moves a source to authorised). ``clubs`` and ``outlets``, with ``--apply`` or ``--revert``, are the only ones that write
``ai.sources``, and refuse without ``--confirm-owner``: the verified official sites of the clubs of the directory in force go in as ``club``
(IA-397, ``fbi.ai.club_sources``) - with ``--supplement``, the ones of the lots the directory does not have (IA-570) -, and the rest of the
directory and of what was read site by site with what each one is (IA-595, ``fbi.ai.outlet_sources``). A domain already there keeps its tier. Every other command opens the database read-only. Nothing here
calls a model, Exa or a web page. Exit 0; 1 when a check fails (a file that is not the pinned one, a source not in the registry); 2 when it
cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from psycopg.rows import tuple_row

from fbi.ai import club_sources, outlet_sources
from fbi.ai import source_policy as policy
from fbi.ai import source_registry as registry

OK, NO, CANNOT = 0, 1, 2
WRITES = ("load", "sign", "sign-exclusion", "clubs", "outlets")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_sources_load", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("load", "status", "check-url", "tiers", "shadow", "sign", "sign-exclusion", "clubs", "outlets"))
    ap.add_argument("url", nargs="?", help="check-url: the page")
    ap.add_argument("--dry-run", action="store_true", help="load: read and check the files, write nothing")
    ap.add_argument("--source", action="append", default=[], help="sign: a source id (repeatable)")
    ap.add_argument("--revoke", action="store_true", help="sign: take the authorisation back")
    ap.add_argument("--reason", default="", help="sign: why (3 to 500 characters)")
    ap.add_argument("--confirm-owner", action="store_true", help="sign, clubs, outlets: I am the owner and I sign it")
    ap.add_argument("--apply", action="store_true", help="clubs, outlets: write the plan (with --confirm-owner)")
    ap.add_argument("--revert", action="store_true", help="clubs, outlets: undo what --apply wrote (with --confirm-owner)")
    ap.add_argument("--supplement", action="store_true", help="clubs: the lots of official sites the directory does not have (IA-570)")
    ap.add_argument("--days", type=int, default=14, help="shadow: the window (default 14)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def _code_version() -> str | None:
    import os

    return os.environ.get("FBI_CODE_VERSION")


def cmd_load(conn: psycopg.Connection[Any] | None, args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    try:
        directory = registry.bundled_directory()
        rules = registry.bundled_exclusion()
    except (OSError, registry.RegistryError) as exc:
        return {"error": str(exc)}, NO
    planned = {"directory": {"version": registry.DIRECTORY.version, "file": registry.DIRECTORY.file, **directory.counts()},
               "exclusion": {"version": registry.EXCLUSION.version, "file": registry.EXCLUSION.file, **registry.exclusion_counts(rules)}}
    if args.dry_run or conn is None:
        return {"dry_run": True, "planned": planned}, OK
    done = [registry.load_directory(conn, directory, at=at, file_name=registry.DIRECTORY.file, code_version=_code_version()),
            registry.load_exclusion(conn, rules, version=registry.EXCLUSION.version, sha256=registry.EXCLUSION.sha256, at=at,
                                    file_name=registry.EXCLUSION.file, code_version=_code_version())]
    conn.commit()
    return {"loaded": [{"kind": d.kind, "version": d.version, "created": d.created, "rows": d.rows, "counts": d.counts} for d in done],
            "note": "a version already loaded writes nothing (created = false)"}, OK


def _state_counts(conn: psycopg.Connection[Any], version: str) -> dict[str, int]:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT state, count(*) FROM ai.source_registry WHERE version = %s GROUP BY 1 ORDER BY 1", (version,))
        return {str(s): int(n) for s, n in cur.fetchall()}


def cmd_status(conn: psycopg.Connection[Any], _args: argparse.Namespace, _at: datetime) -> tuple[dict[str, Any], int]:
    dir_v, excl_v = registry.current_versions(conn)
    signed = sorted(registry.signed_sources(conn))
    loaded = policy.load(conn)
    pending_signature = sorted(s.source_id for s in (loaded.by_domain.values() if loaded else ())
                               if s.state == "verificada_autorizada" and s.source_id not in signed)
    out: dict[str, Any] = {
        "directory": {"version": dir_v, "states": _state_counts(conn, dir_v) if dir_v else None},
        "exclusion": {"version": excl_v},
        "policy": {"origin": None if loaded is None else loaded.origin, "version": None if loaded is None else loaded.version,
                   "FBI_SOURCE_POLICY": policy.policy_mode(), "FBI_SOURCE_EXCLUSION": policy.exclusion_mode()},
        "signed": signed, "authorised_without_signature": pending_signature,
        "pinned": {"directory": registry.DIRECTORY.version, "exclusion": registry.EXCLUSION.version},
    }
    if excl_v:
        with conn.cursor(row_factory=tuple_row) as cur:
            cur.execute("SELECT action, count(*) FROM ai.domain_rules WHERE version = %s GROUP BY 1 ORDER BY 1", (excl_v,))
            out["exclusion"]["actions"] = {str(a): int(n) for a, n in cur.fetchall()}
            cur.execute("SELECT count(*) FROM ai.source_signoffs WHERE decision = 'exclusion_list' AND registry_version = %s", (excl_v,))
            row = cur.fetchone()
            out["exclusion"]["signed_by_owner"] = bool(row and row[0])
    behind = [k for k, v, p in (("directory", dir_v, registry.DIRECTORY.version), ("exclusion", excl_v, registry.EXCLUSION.version))
              if v != p]
    out["load_needed"] = behind
    return out, OK


def cmd_check_url(conn: psycopg.Connection[Any] | None, args: argparse.Namespace, _at: datetime) -> tuple[dict[str, Any], int]:
    if not args.url:
        return {"error": "check-url needs a URL"}, CANNOT
    loaded = policy.load(conn)
    if loaded is None:
        return {"error": "no registry could be read: nothing would reach a model"}, NO
    st = loaded.standing(args.url)
    return {"url": args.url, "host": st.host, "domain": st.domain, "state": st.state, "source_id": st.source_id, "signed": st.signed,
            "ai_reserved": st.ai_reserved, "rule_class": st.rule_class, "rule_action": st.rule_action, "hard": st.hard_reason,
            "can_fetch": asdict(policy.can_fetch(st)), "can_extract": asdict(policy.can_extract(st)), "can_store": policy.can_store(st),
            "can_publish": {k: asdict(policy.can_publish(st, k)) for k in ("lesiones", "alineaciones", "sanciones", "rumores")},
            "strict_mode": policy.policy_mode(), "exclusion_mode": policy.exclusion_mode(),
            "registry": loaded.version}, OK


def cmd_tiers(conn: psycopg.Connection[Any], _args: argparse.Namespace, _at: datetime) -> tuple[dict[str, Any], int]:
    loaded = policy.load(conn)
    if loaded is None:
        return {"error": "no registry"}, NO
    dir_v, _ = registry.current_versions(conn)
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT domain, tier FROM ai.sources ORDER BY domain")
        tiers = {str(d): str(t) for d, t in cur.fetchall()}
        cur.execute("SELECT source_id, record FROM ai.source_registry WHERE version = %s", (dir_v,))
        records = {str(i): dict(r) for i, r in cur.fetchall()}
    full = {d: registry.source_of(records[s.source_id]) if s.source_id in records else s for d, s in loaded.by_domain.items()}
    rows = []
    for domain, tier in tiers.items():
        src = full.get(domain)
        rows.append((domain, tier, None if src is None else registry.derived_tier(src), None if src is None else src.state))
    in_dir = [r for r in rows if r[2] is not None]
    changes = [r for r in in_dir if r[1] != r[2]]
    return {"ai_sources": len(rows), "in_directory": len(in_dir), "not_in_directory": len(rows) - len(in_dir), "same_tier": len(in_dir) - len(changes),
            "changes": Counter(f"{a}->{b}" for _, a, b, _ in changes), "change_list": [list(r) for r in changes],
            "note": "a report only: ai.sources is not changed; a change of tier needs the owner's signed list (AD-C01)"}, OK


def cmd_shadow(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    since = at - timedelta(days=max(1, args.days))
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT path, outcome, hard, split_part(reason, ':', 1), state, count(*), count(DISTINCT url) FROM ai.source_policy_log "
                    "WHERE at >= %s GROUP BY 1, 2, 3, 4, 5 ORDER BY 6 DESC", (since,))
        groups = [{"path": p, "outcome": o, "hard": h, "reason": r, "state": s, "rows": int(n), "urls": int(u)}
                  for p, o, h, r, s, n, u in cur.fetchall()]
        cur.execute("SELECT domain, count(*) FROM ai.source_policy_log WHERE at >= %s AND outcome = 'blocked' GROUP BY 1 ORDER BY 2 DESC LIMIT 20",
                    (since,))
        top_blocked = [[d, int(n)] for d, n in cur.fetchall()]
    return {"since": since.isoformat(), "groups": groups, "top_blocked_domains": top_blocked}, OK


def cmd_sign(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    if not args.confirm_owner:
        return {"error": "only the owner signs: add --confirm-owner"}, NO
    dir_v, excl_v = registry.current_versions(conn)
    try:
        if args.command == "sign-exclusion":
            if not excl_v:
                return {"error": "no exclusion list loaded"}, NO
            registry.sign_exclusion(conn, version=excl_v, at=at, reason=args.reason)
            conn.commit()
            return {"signed": "exclusion_list", "version": excl_v}, OK
        if not dir_v:
            return {"error": "no directory loaded"}, NO
        n = registry.sign(conn, source_ids=args.source, decision="revoke" if args.revoke else "authorize", version=dir_v, at=at,
                          reason=args.reason)
    except (registry.RegistryError, psycopg.errors.CheckViolation) as exc:
        conn.rollback()
        return {"error": str(exc).splitlines()[0]}, NO
    conn.commit()
    return {"signed": n, "decision": "revoke" if args.revoke else "authorize", "version": dir_v}, OK


def cmd_supplement(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    """IA-570: the official sites of the lots (``source_registry.CLUB_SITES``) into ``ai.sources`` as ``club``. Without ``--apply``, the plan
    only (nothing is written). ``--revert`` takes back the lots' sites and nothing of the directory's."""
    if args.revert:
        if not args.confirm_owner:
            return {"error": "only the owner undoes it: add --confirm-owner"}, NO
        done = club_sources.revert_supplement(conn)
        conn.commit()
        return {"version": club_sources.VERSION, "reverted": done}, OK
    try:
        sites = club_sources.supplement_sites()
    except (OSError, registry.RegistryError) as exc:
        return {"error": str(exc)}, NO
    p = club_sources.plan_supplement(conn, sites)
    out: dict[str, Any] = {"version": club_sources.VERSION, "lots": [pin.version for pin in registry.CLUB_SITES], "club_sites": len(sites),
                           "planned": p.counts(), "other_tier": [list(x) for x in p.other_tier], "name": [[s.domain, s.name] for s in p.name],
                           "insert": [[s.domain, s.name] for s in p.insert]}
    if not args.apply:
        return {**out, "dry_run": True}, OK
    if not args.confirm_owner:
        return {**out, "error": "only the owner signs it: add --confirm-owner"}, NO
    out["done"] = club_sources.apply(conn, p, at=at, note=club_sources.SUPPLEMENT_NOTE)
    conn.commit()
    return out, OK


def cmd_clubs(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    """IA-397: the verified official sites of the clubs of the directory in force into ``ai.sources`` as ``club``. Without ``--apply``, the
    plan only (nothing is written). ``--supplement``: the lots of IA-570 instead."""
    if args.supplement:
        return cmd_supplement(conn, args, at)
    dir_v, _ = registry.current_versions(conn)
    if not dir_v:
        return {"error": "no directory loaded: run `load` first"}, NO
    if args.revert:
        if not args.confirm_owner:
            return {"error": "only the owner undoes it: add --confirm-owner"}, NO
        done = club_sources.revert(conn)
        conn.commit()
        return {"version": club_sources.VERSION, "reverted": done}, OK
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT record FROM ai.source_registry WHERE version = %s ORDER BY source_id", (dir_v,))
        sources = [registry.source_of(dict(r)) for (r,) in cur.fetchall()]
    sites, shared = club_sources.directory_sites(sources)
    known, _ = club_sources.directory_sites(sources, verified_only=False)
    p = club_sources.plan(conn, sites, shared=shared, known=known)
    out: dict[str, Any] = {"version": club_sources.VERSION, "directory": dir_v, "club_sites": len(sites), "planned": p.counts(),
                           "other_tier": [list(x) for x in p.other_tier], "shared": p.shared, "unnamed": p.unnamed,
                           "name": [[s.domain, s.name] for s in p.name],
                           "insert": [[s.domain, s.name] for s in p.insert]}
    if not args.apply:
        return {**out, "dry_run": True}, OK
    if not args.confirm_owner:
        return {**out, "error": "only the owner signs it: add --confirm-owner"}, NO
    out["done"] = club_sources.apply(conn, p, at=at)
    conn.commit()
    return out, OK


def cmd_outlets(conn: psycopg.Connection[Any], args: argparse.Namespace, at: datetime) -> tuple[dict[str, Any], int]:
    """IA-595: what each site is - the directory's checked sources and the lots read site by site - into ``ai.sources``. Without ``--apply``, the plan
    only (nothing is written)."""
    if args.revert:
        if not args.confirm_owner:
            return {"error": "only the owner undoes it: add --confirm-owner"}, NO
        done = outlet_sources.revert(conn)
        conn.commit()
        return {"version": outlet_sources.VERSION, "reverted": done}, OK
    dir_v, _ = registry.current_versions(conn)
    if not dir_v:
        return {"error": "no directory loaded: run `load` first"}, NO
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT record FROM ai.source_registry WHERE version = %s ORDER BY source_id", (dir_v,))
        sources = [registry.source_of(dict(r)) for (r,) in cur.fetchall()]
    try:
        known, mixed = outlet_sources.outlets(sources)
    except (OSError, registry.RegistryError) as exc:
        return {"error": str(exc)}, NO
    p = outlet_sources.plan(conn, known, mixed=mixed)
    out: dict[str, Any] = {"version": outlet_sources.VERSION, "directory": dir_v, "lots": [pin.version for pin in registry.OUTLETS], "outlets": len(known),
                           "planned": p.counts(), "by_tier": dict(Counter(o.tier for o in p.insert)), "other_tier": [list(x) for x in p.other_tier],
                           "mixed": p.mixed, "name": [[o.domain, o.name] for o in p.name], "insert": [[o.domain, o.tier, o.name] for o in p.insert]}
    if not args.apply:
        return {**out, "dry_run": True}, OK
    if not args.confirm_owner:
        return {**out, "error": "only the owner signs it: add --confirm-owner"}, NO
    out["done"] = outlet_sources.apply(conn, p, at=at)
    conn.commit()
    return out, OK


COMMANDS = {"load": cmd_load, "status": cmd_status, "check-url": cmd_check_url, "tiers": cmd_tiers, "shadow": cmd_shadow,
            "sign": cmd_sign, "sign-exclusion": cmd_sign, "clubs": cmd_clubs, "outlets": cmd_outlets}


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    at = datetime.now(UTC)
    from fbi.core.config import settings as platform

    try:
        conn = psycopg.connect(args.dsn or platform.database.psycopg_url, options="-c TimeZone=UTC -c statement_timeout=60000")
    except psycopg.Error as exc:
        if (args.command == "load" and args.dry_run) or args.command == "check-url":
            conn = None
        else:
            print(json.dumps({"error": f"database: {type(exc).__name__}"}))
            return CANNOT
    try:
        if conn is not None and (args.command not in WRITES or (args.command in ("clubs", "outlets") and not (args.apply or args.revert))):
            conn.read_only = True
        result, code = COMMANDS[args.command](conn, args, at)  # type: ignore[arg-type]
    finally:
        if conn is not None:
            conn.close()
    print(json.dumps(result, ensure_ascii=False, indent=None if args.as_json else 2, default=str))
    return code


if __name__ == "__main__":
    sys.exit(main())
