"""SEG-021: the tests of the API run with the permissions the API has on the server, and that covers every connection it opens."""

from __future__ import annotations

import re
from pathlib import Path

from tests.integration.as_the_api import CONNECTS, GRANTS

SRC = Path(__file__).resolve().parents[2] / "src" / "fbi"
OPENS = re.compile(r"\bpsycopg\.connect\(|\bConnectionPool\(|\bConnection\.connect\(")


def test_every_module_of_the_api_that_opens_a_connection_is_known() -> None:
    """A new one would run its requests as the owner in the tests, and a permission it lacks would reach the readers."""
    found = {
        "fbi." + ".".join(path.relative_to(SRC).with_suffix("").parts)
        for part in ("api", "auth", "customer")
        for path in (SRC / part).rglob("*.py")
        if OPENS.search(path.read_text(encoding="utf-8"))
    }
    assert found == set(CONNECTS), "add it to CONNECTS in tests/integration/as_the_api.py"


def test_the_permissions_are_the_ones_the_deploy_applies() -> None:
    deploy = (GRANTS.parents[1] / "bin" / "lib.sh").read_text(encoding="utf-8")
    assert GRANTS.is_file() and '< "$KIT/db/grants.sql"' in deploy
