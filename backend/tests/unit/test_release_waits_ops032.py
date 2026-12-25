"""What a deploy waits for (deploy/release/templates/server/quiet.sh, heavy_check): a heavy job that is about to start, and not a report of half a minute (OPS-032)."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[2] / "deploy"
QUIET = KIT / "release" / "templates" / "server" / "quiet.sh"
TIMERS = {path.name for path in (KIT / "vps" / "systemd").glob("*.timer")}
LIGHT = {"predigol-health.timer", "predigol-raw-sync.timer", "predigol-storage.timer", "predigol-weekly-summary.timer"}


def heavy(tmp_path: Path, next_runs: dict[str, datetime]) -> tuple[int, str]:
    """heavy_check on a server where those timers elapse then, and nothing runs."""
    (tmp_path / "next").mkdir()
    for timer, at in next_runs.items():
        (tmp_path / "next" / timer).write_text(at.strftime("%a %Y-%m-%d %H:%M:%S UTC"))
    stub = tmp_path / "systemctl"
    stub.write_text(f"""#!/bin/bash
case "$*" in
  list-unit-files*) for f in {tmp_path}/next/*; do echo "$(basename "$f") enabled enabled"; done ;;
  *NextElapseUSecRealtime*) cat "{tmp_path}/next/${{!#}}" ;;
  *ActiveState*) echo inactive ;;
esac
""")
    stub.chmod(0o755)
    done = subprocess.run(["bash", "-c", f'. "{QUIET}"; heavy_check'], env=os.environ | {"PATH": f"{tmp_path}:{os.environ['PATH']}"}, capture_output=True, text=True, timeout=60, check=False)
    return done.returncode, done.stdout + done.stderr


def soon(minutes: int = 20) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutes)


def test_the_light_ones_are_timers_of_the_kit() -> None:
    assert LIGHT < TIMERS


@pytest.mark.parametrize("timer", sorted(LIGHT))
def test_a_light_job_that_is_about_to_start_makes_nobody_wait(tmp_path: Path, timer: str) -> None:
    code, said = heavy(tmp_path, {timer: soon()})
    assert code == 0 and "quiet: no heavy job" in said, said


@pytest.mark.parametrize("timer", [*sorted(TIMERS - LIGHT), "predigol-one-that-is-new.timer"])
def test_any_other_does_until_it_has_run(tmp_path: Path, timer: str) -> None:
    code, said = heavy(tmp_path, {timer: soon(), "predigol-storage.timer": soon()})
    assert code == 2 and f"not quiet: {timer} elapses" in said and "storage" not in said, said


def test_one_that_starts_later_makes_nobody_wait(tmp_path: Path) -> None:
    assert heavy(tmp_path, {"predigol-backup.timer": soon(90)})[0] == 0
