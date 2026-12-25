"""OPS-034: who reads the page waits for the API and the web, and never for the worker (deploy/vps/bin/predigolctl; the switches have it in test_switches.py).

One `compose up` stops everybody it is going to replace, and starts nobody until the last one has stopped. The worker may take its whole minute to, and the front door waits
45 seconds: 100 answers of error between 02:53 and 02:55 of 24-dec-2026. Measured with a real Docker and a worker that takes 20 seconds to stop: the API is away 20.7 seconds
with one `up`, 0.6 when it goes first."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.unit._vps_sandbox import Sandbox, tools_present

pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")
EVERYBODY = ["-d", "--no-build", "--remove-orphans"]


def ups(sb: Sandbox) -> list[list[str]]:
    done = sb.run("predigolctl", "up")
    assert done.returncode == 0, done.stdout + done.stderr
    return [up["args"] for up in sb.docker().get("ups", [])]


def test_the_api_and_the_web_go_first_and_by_themselves(tmp_path: Path) -> None:
    sb = Sandbox(tmp_path)
    sb.set_docker(pg={"status": "running", "image": "x"})
    assert ups(sb) == [["-d", "--no-build", "--no-deps", "api", "web"], EVERYBODY]


@pytest.mark.parametrize("database", [{}, {"pg": {"status": "exited", "image": "x"}}])
def test_a_server_that_starts_from_nothing_has_its_database_before_anybody(tmp_path: Path, database: dict[str, object]) -> None:
    sb = Sandbox(tmp_path)
    sb.set_docker(**database)
    assert ups(sb) == [EVERYBODY]
