"""OPS-052: what the server leaves for the owner's bot (deploy/vps/bin/owner-side.sh), run for real, with psql, against PostgreSQL. The copy, the disk and the failures of the
week in one row that is written over; nothing where the table is not there, and nothing but figures in it."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

import psycopg
import pytest
from psycopg.conninfo import conninfo_to_dict

BIN = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin"
NOW = datetime(2027, 1, 4, 12, 0, tzinfo=UTC)
TABLE = """
CREATE TABLE audit.owner_side (part TEXT PRIMARY KEY CHECK (part IN ('readers', 'server', 'quiet')), at TIMESTAMPTZ NOT NULL,
                               payload JSONB NOT NULL CHECK (jsonb_typeof(payload) = 'object'))
"""  # as migration 0218 of UX-603 makes it
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not all(shutil.which(x) for x in ("bash", "jq", "psql")), reason="bash, jq and psql are needed")]


def line(event: str, key: str, severity: str, *, days: float, minutes: int | None = None, text: str = "un texto 'con' \"comillas\" $(id) \\") -> str:
    at = (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return json.dumps({"at": at, "event": event, "incident": "INC-2027-001", "key": key, "severity": severity, "text": text, **({} if minutes is None else {"minutes": minutes})})


class Server:
    """A folder that plays the server: the real script beside a lib.sh that says where things are and answers what only a server knows."""

    def __init__(self, root: Path, dsn: str) -> None:
        self.bin, self.state = root / "bin", root / "state"
        for folder in (self.bin, self.state):
            folder.mkdir()
        for name in ("owner-side.sh", "weekly-summary.sh"):
            shutil.copy(BIN / name, self.bin / name)
        (self.bin / "lib.sh").write_text(f"""
STATE="{self.state}"; PREDIGOL_DATA="{root}"; DB_BACKUPS="{root}"
log() {{ printf '%s\\n' "$*"; }}
notify() {{ printf '%s\\n' "$*" >> "{root}/sent"; }}
when_co() {{ echo "el 20 de febrero a las 7:00 a. m."; }}
restore_tests_kb() {{ echo 0; }}
restore_days_left() {{ [[ -n "${{DAYS:-}}" ]] && echo "$DAYS"; }}
offsite_verified_at() {{ jq -r '.verified_at // empty' "$STATE/offsite.json" 2> /dev/null; }}
""")
        parts = conninfo_to_dict(dsn)
        password = f":{quote(str(parts['password']))}" if parts.get("password") else ""
        self.psql = f"psql postgresql://{quote(str(parts.get('user', 'postgres')))}{password}@{parts.get('host', '127.0.0.1')}:{parts.get('port', 5432)}/{parts['dbname']}"
        self.sent = root / "sent"

    def run(self, *args: str, script: str = "owner-side.sh", **env: str) -> subprocess.CompletedProcess[str]:
        said = {**os.environ, "OWNER_SIDE_NOW": str(int(NOW.timestamp())), "SUMMARY_NOW": str(int(NOW.timestamp())), "OWNER_SIDE_PSQL": self.psql, **env}
        return subprocess.run(["bash", str(self.bin / script), *args], env=said, capture_output=True, text=True, timeout=60, check=False)


@pytest.fixture
def db(migrated_database: str) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        was = conn.execute("SELECT to_regclass('audit.owner_side') IS NOT NULL").fetchone()
        if was == (False,):
            conn.execute(TABLE)
        conn.execute("DELETE FROM audit.owner_side")
        yield conn
        conn.execute("DELETE FROM audit.owner_side" if was == (True,) else "DROP TABLE IF EXISTS audit.owner_side")


@pytest.fixture
def server(tmp_path: Path, migrated_database: str) -> Server:
    return Server(tmp_path, migrated_database)


def left(db: psycopg.Connection[Any]) -> dict[str, Any] | None:
    row = db.execute("SELECT payload, now() - at < interval '1 minute' FROM audit.owner_side WHERE part = 'server'").fetchone()
    assert row is None or row[1] is True, "with the hour it was written at"
    return None if row is None else row[0]


def test_the_copy_the_disk_and_the_failures_of_the_week(server: Server, db: psycopg.Connection[Any]) -> None:
    (server.state / "offsite.json").write_text(json.dumps({"verified_at": "2027-01-04T04:49:48Z"}))
    (server.state / "incidents.jsonl").write_text("\n".join([
        line("open", "web.health", "SEV1", days=9), line("close", "web.health", "SEV1", days=9, minutes=900),  # of another week
        line("open", "web.health", "SEV1", days=3), line("close", "web.health", "SEV1", days=3, minutes=14),
        line("open", "disk.usage", "SEV2", days=2), line("update", "disk.usage", "SEV2", days=2), line("open", "raw.sync", "SEV3", days=2),
        line("open", "ssh.login", "SEV1", days=1), line("close", "ssh.login", "SEV1", days=1, minutes=60),  # somebody came in: that is no failure
        "torn", "[]", "7", '{"at": null, "key": 3}']))  # fmt: skip
    (server.state / "alerts.json").write_text(json.dumps({"disk.usage": {"sev": "SEV2", "text": "x"}, "raw.sync": {"sev": "SEV3"}, "ssh.login": {"sev": "SEV1"}}))
    done = server.run(DAYS="46")
    assert done.returncode == 0 and done.stdout + done.stderr == ""
    said = left(db)
    assert said is not None and 0 < said.pop("disk_pct") <= 100
    assert said == {"backup_at": "2027-01-04T04:49:48Z", "disk_until": "2027-02-19", "faults": 2, "longest_min": 14, "open": 1}
    (server.state / "alerts.json").write_text("{}")
    server.run(DAYS="46")
    assert db.execute("SELECT count(*), max((payload->>'open')::int) FROM audit.owner_side").fetchone() == (1, 0), "one row, written over"


def test_what_is_not_known_is_not_said(server: Server, db: psycopg.Connection[Any]) -> None:
    assert server.run().returncode == 0
    said = left(db)
    assert said is not None and {k: v for k, v in said.items() if k != "disk_pct"} == {"faults": 0, "open": 0}


def test_without_the_table_there_is_nothing_to_do(server: Server, db: psycopg.Connection[Any]) -> None:
    db.execute("ALTER TABLE audit.owner_side RENAME TO owner_side_away")
    try:
        done = server.run()
        assert (done.returncode, done.stdout, done.stderr) == (0, "", "") and not (server.state / "owner-side.json").exists()
    finally:
        db.execute("ALTER TABLE audit.owner_side_away RENAME TO owner_side")


def test_a_database_that_does_not_answer_is_a_line_in_the_log(server: Server, db: psycopg.Connection[Any]) -> None:
    done = server.run(OWNER_SIDE_PSQL="psql postgresql://nobody@127.0.0.1:1/none")
    assert done.returncode == 1 and done.stdout == "owner-side: the database did not take it; the next hour tries again\n"
    assert not (server.state / "owner-side.json").exists() and left(db) is None


def test_the_monday_summary_is_the_bots_while_the_row_is_recent(server: Server, db: psycopg.Connection[Any]) -> None:
    server.run(script="weekly-summary.sh")
    assert server.sent.read_text(encoding="utf-8").startswith("Resumen de la semana del servidor."), "until then, it goes on"
    server.sent.unlink()
    server.run()
    assert server.run(script="weekly-summary.sh").returncode == 0 and not server.sent.exists()
    old = time.time() - 4 * 3600
    os.utime(server.state / "owner-side.json", (old, old))
    server.run(script="weekly-summary.sh")
    assert server.sent.exists(), "and comes back if the row stops"


def test_the_monitor_runs_it_once_an_hour_and_whatever_it_answers_is_the_same(tmp_path: Path) -> None:
    """Its line of healthcheck.sh, run as that script runs (its own `set`): a name that is not there would end the monitor before it says how everything is."""
    monitor = (BIN / "healthcheck.sh").read_text(encoding="utf-8")
    [flags] = [x for x in monitor.splitlines() if x.startswith("set -")]
    [call] = [x for x in monitor.splitlines() if "owner-side.sh" in x]
    assert monitor.index(call) > monitor.index("alerts_end   #"), "after the alerts are told"
    (tmp_path / "monitor.sh").write_text(f'{flags}\nSTATE="{tmp_path}"\n{call}\necho verdict\n')
    (tmp_path / "owner-side.sh").write_text(f'#!/usr/bin/env bash\necho once >> "{tmp_path}/ran"\nexit 1\n')
    (tmp_path / "owner-side.sh").chmod(0o755)
    for _ in range(2):
        done = subprocess.run(["bash", str(tmp_path / "monitor.sh")], capture_output=True, text=True, timeout=20, check=False)
        assert (done.returncode, done.stdout, done.stderr) == (0, "verdict\n", "")
    assert (tmp_path / "ran").read_text() == "once\n"
    old = time.time() - 3600
    os.utime(tmp_path / "owner-side.at", (old, old))
    subprocess.run(["bash", str(tmp_path / "monitor.sh")], capture_output=True, timeout=20, check=False)
    assert (tmp_path / "ran").read_text() == "once\nonce\n" and os.access(BIN / "owner-side.sh", os.X_OK)
