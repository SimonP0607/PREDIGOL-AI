"""OPS-038: the backup counts the rows of the key tables in the dump's own snapshot (deploy/vps/bin/backup.sh, dump_and_count).

On 27 Dec 2026 a good copy failed its restore test for one row: core.fixture_events lost it between the count made before the dump and the dump itself,
and gained others before the count made after it, so the copy was below both. Here the real script runs against a real server, through a stand-in for
docker that only changes where the database is, and the database changes exactly there: after the count and before pg_dump starts."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from tests.integration.conftest import ADMIN_URL, _dsn
from tests.unit._vps_sandbox import BIN, Sandbox, tools_present


def _psql_major() -> int:
    if not shutil.which("psql"):
        return 0
    found = re.search(r"\) (\d+)", subprocess.run(["psql", "--version"], capture_output=True, text=True, check=False).stdout)
    return int(found.group(1)) if found else 0


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not (tools_present() and shutil.which("pg_dump") and shutil.which("pg_restore") and _psql_major() >= 16),
                       reason="bash, jq, flock, sha256sum, pg_dump, pg_restore and a psql of PostgreSQL 16 are needed"),
]
SCRATCH = "fbi_test_ops038"
DOCKER = """#!__PY__
# docker compose ... exec -T postgres PROG ARGS...: PROG runs here (the wrappers beside this file), against the scratch database
import os, sys
tail = sys.argv[sys.argv.index("exec") + 1:]
tail = [a for a in tail if a != "-T"]
os.execv(os.path.join(os.path.dirname(os.path.abspath(__file__)), tail[1]), tail[1:])
"""
WRAPPER = """#!/usr/bin/env bash
# PROG as inside the container: "-U fbi -d fbi" is the scratch database, and /backups is the folder of the copies
args=(); while [[ $# -gt 0 ]]; do
  case "$1" in
    -U) shift 2 ;;
    -d) args+=(-d "$OPS038_DSN"); shift 2 ;;
    *) args+=("${1//\\/backups\\//$PREDIGOL_DATA/backups/db/}"); shift ;;
  esac
done
__BEFORE__
exec __REAL__ "${args[@]}"
"""
# What happens in the match's minutes while the copy starts: one event annulled, three more told.
MEANWHILE = """if [[ "${args[*]}" == *--snapshot=* ]]; then
  psql -d x -v ON_ERROR_STOP=1 -qc "DELETE FROM core.fixture_events WHERE id = 1" -c "INSERT INTO core.fixture_events VALUES (101), (102), (103)" || exit 9
fi"""


@pytest.fixture
def scratch(migrated_database: str) -> Iterator[str]:
    """A database with the key tables of the script and nothing else: what is measured is the script, not the schema."""
    tables = re.search(r"KEY_TABLES=\(([^)]*)\)", (BIN / "backup.sh").read_text(encoding="utf-8"))
    assert tables is not None
    names = tables.group(1).split()
    drop = f'DROP DATABASE IF EXISTS "{SCRATCH}" WITH (FORCE)'
    with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
        admin.execute(drop)
        admin.execute(f'CREATE DATABASE "{SCRATCH}"')
    dsn = _dsn(SCRATCH)
    try:
        with psycopg.connect(dsn, autocommit=True) as conn:
            conn.execute("CREATE TABLE public.alembic_version (version_num text)")
            conn.execute("INSERT INTO public.alembic_version VALUES ('0208')")
            for schema in sorted({name.split(".")[0] for name in names}):
                conn.execute(f'CREATE SCHEMA "{schema}"')
            for name in names:
                conn.execute(f"CREATE TABLE {name} (id bigint PRIMARY KEY)")
            conn.execute("INSERT INTO core.fixture_events SELECT generate_series(1, 100)")
        yield dsn
    finally:
        with psycopg.connect(ADMIN_URL, autocommit=True) as admin:
            admin.execute(drop)


def _host(root: Path, dsn: str, *, dump: str = MEANWHILE) -> Sandbox:
    sb = Sandbox(root)
    sb.set_env(BACKUP_RCLONE_REMOTE=None, BACKUP_AGE_RECIPIENT=None)
    sb.extra_env["OPS038_DSN"] = dsn
    (sb.stubs / "docker").write_text(DOCKER.replace("__PY__", sys.executable))
    for name in ("psql", "pg_dump", "pg_restore"):
        path = sb.stubs / name
        path.write_text(WRAPPER.replace("__BEFORE__", dump if name == "pg_dump" else "").replace("__REAL__", str(shutil.which(name))))
        path.chmod(0o755)
    return sb


def _rows(dump: Path) -> int:
    told = subprocess.run(["pg_restore", "--data-only", "--schema=core", "--table=fixture_events", "--file=-", str(dump)], capture_output=True, text=True, check=True)
    return sum(1 for line in told.stdout.splitlines() if line.strip().isdigit())


def test_the_manifest_says_what_the_copy_holds_while_the_database_changes(tmp_path: Path, scratch: str) -> None:
    sb = _host(tmp_path, scratch)
    result = sb.run("backup.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    dump = next(sb.backups.glob("predigol-*.dump"))
    manifest = json.loads(dump.with_suffix(".json").read_text(encoding="utf-8"))
    with psycopg.connect(scratch) as conn:
        now = conn.execute("SELECT count(*) FROM core.fixture_events").fetchone()
        idle = conn.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = %s AND state LIKE 'idle in transaction%%'", (SCRATCH,)).fetchone()
    assert now == (102,), "the database did change after the count"
    assert _rows(dump) == 100
    assert manifest["counts_before"]["core.fixture_events"] == manifest["counts_after"]["core.fixture_events"] == 100
    assert manifest["alembic_revision"] == "0208" and set(manifest["catalog"]["schemas"]) >= {"core", "market", "picks", "raw", "auth"}
    assert idle == (0,), "the session that counted does not stay open"


def test_a_pg_dump_that_fails_fails_the_backup(tmp_path: Path, scratch: str) -> None:
    sb = _host(tmp_path, scratch, dump='[[ "${args[*]}" == *--snapshot=* ]] && { echo "pg_dump: error: no room" >&2; exit 1; }')
    result = sb.run("backup.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "pg_dump: error: no room" in result.stderr and "backup FAILED" in result.stdout
    assert not list(sb.backups.iterdir())
