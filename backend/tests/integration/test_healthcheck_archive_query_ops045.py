"""OPS-045: what the server's health check asks PostgreSQL about the continuous copy (deploy/vps/bin/healthcheck.sh), run on PostgreSQL as the script runs it."""

from __future__ import annotations

import re
import time

import psycopg
import pytest

from tests.unit.test_vps_healthcheck import SCRIPT

pytestmark = pytest.mark.integration


def _query(name: str) -> str:
    found = re.search(rf'{name}="\$\(psql_q "([^"]+)"', SCRIPT.read_text(encoding="utf-8"))
    assert found, f"healthcheck.sh no longer asks for {name}"
    return found[1]


def test_a_server_whose_counters_began_a_moment_ago_has_not_been_an_hour_without_archiving(migrated_database: str) -> None:
    """After a power cut PostgreSQL has no `last_archived_time`: read as «never», it told the owner of 29 Dec 2026 that the copy had been stopped for over an hour."""
    with psycopg.connect(migrated_database) as c:

        def one(sql: str) -> tuple[object, ...]:
            row = c.execute(sql).fetchone()
            assert row is not None
            return row

        never, since, reset = one("SELECT last_archived_time IS NULL AND last_failed_time IS NULL, extract(epoch FROM now() - stats_reset)::int, extract(epoch FROM stats_reset)::bigint FROM pg_stat_archiver")
        if not never:
            pytest.skip("this PostgreSQL has archived something")
        assert one(_query("arch")) == (f"{since} false",)
        why = _query("why")
        assert one(why.replace("$copy_at", "0")) == (f"reset {reset}",), "the newest copy is older than the counters: what failed before them is forgotten"
        assert one(why.replace("$copy_at", str(int(time.time()) + 60))) == (None,), "and nothing to ask when the copy is newer"
