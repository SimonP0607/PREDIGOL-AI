"""OPS-034 and OPS-035: who reads the page waits for the API and the web, and never for the worker (deploy/vps/bin/predigolctl; the switches have it in test_switches.py).

One `compose up` stops everybody it is going to replace, and starts nobody until the last one has stopped. The worker may take its whole minute to, and the front door waits
45 seconds: 100 answers of error between 02:53 and 02:55 of 24-dec-2026. Measured with a real Docker and a worker that takes 20 seconds to stop: the API is away 20.7 seconds
with one `up`, 0.6 when it goes first."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")
EVERYBODY = ["-d", "--no-build", "--remove-orphans"]


def ups(sb: Sandbox, order: str = "up") -> list[list[str]]:
    done = sb.run("predigolctl", order)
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


def test_a_rollback_too(tmp_path: Path) -> None:
    """OPS-035: and it is when the page is broken that the minute without an API costs the most."""
    sb = Sandbox(tmp_path)
    sb.set_docker(pg={"status": "running", "image": "x"}, images={"predigol-backend:be1": "x", "predigol-web:we1": "x"})
    sb.state.mkdir(parents=True, exist_ok=True)
    (sb.state / "deploys.log").write_text("2026-12-25T00:00:00Z\tbe2\twe2\tbe1\twe1\n")
    assert ups(sb, "rollback") == [["-d", "--no-build", "--no-deps", "api", "web"], EVERYBODY]
    assert "PREDIGOL_VERSION=be1\nPREDIGOL_WEB_VERSION=we1\n" in (sb.state / "versions.env").read_text()


def test_a_release_too_with_its_database_ready_and_before_it_looks_whether_all_is_well() -> None:
    """OPS-035. (A whole release does not fit in this sandbox: the chain of every release runs it for real.)"""
    release = re.search(r"^cmd_deploy\(\) \{$(.*?)^\}$", (BIN / "predigolctl").read_text(encoding="utf-8"), flags=re.M | re.S)
    assert release
    steps = [line.strip() for line in release[1].splitlines() if line.strip() and not line.lstrip().startswith("#")]
    first = steps.index("readers_first")
    assert steps[first + 1] == "compose up -d --remove-orphans" and steps[first + 2].startswith("if ! wait_healthy")
    before = "\n".join(steps[:first])
    assert all(done in before for done in ("compose build api web", "wait_healthy postgres", "alembic upgrade head", "apply_grants", "media_folder")), "everything the new ones need is there"
