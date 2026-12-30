"""OPS-049: the copy of the night is restored that same night, by its own unit (deploy/vps/bin/backup.sh). The script runs for real against the stand-ins of the kit
(``_vps_sandbox``) and a ``systemctl`` that writes down what it is asked."""

from __future__ import annotations

import fcntl
import re
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")
NIGHT = "2026-10-26 04:19:00 UTC"
ASKED = "start --no-block predigol-restore-test.service"


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def _systemd(sb: Sandbox, *, installed: bool = True, starts: bool = True) -> Path:
    asked = sb.root / "systemctl.calls"
    stub = sb.stubs / "systemctl"
    stub.write_text(f'#!/usr/bin/env bash\necho "$*" >> {asked}\ncase "$1" in cat) exit {0 if installed else 1} ;; start) exit {0 if starts else 1} ;; esac\n')
    stub.chmod(0o755)
    return asked


def _started(asked: Path) -> list[str]:
    return [line for line in asked.read_text().splitlines() if line.startswith("start")] if asked.exists() else []


def test_the_copy_of_the_night_starts_its_restore_test(sb: Sandbox) -> None:
    asked = _systemd(sb)
    out = sb.run("backup.sh", FAKE_NOW=NIGHT)
    assert out.returncode == 0, out.stdout + out.stderr
    assert _started(asked) == [ASKED] and "the restore test of predigol-20261026T041900Z has been started" in out.stdout
    assert out.stdout.index("off the server to") < out.stdout.index("has been started"), "after the copy is where it has to be"


def test_a_copy_with_a_name_does_not(sb: Sandbox) -> None:
    """Whoever asks for one says when it is tested: the chain of a release does it itself, right after."""
    asked = _systemd(sb)
    assert sb.run("backup.sh", "--label", "auto-0123abc", FAKE_NOW=NIGHT).returncode == 0
    assert _started(asked) == []


def test_a_test_that_runs_already_is_left_alone(sb: Sandbox) -> None:
    asked = _systemd(sb)
    lock = sb.data / "state" / "restore-test.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        out = sb.run("backup.sh", FAKE_NOW=NIGHT)
    assert out.returncode == 0 and _started(asked) == [] and "another one is running, not started" in out.stdout, out.stdout + out.stderr


@pytest.mark.parametrize(("installed", "starts", "says"), [(True, False, "could not be started"), (False, True, "")])
def test_the_copy_is_good_whatever_becomes_of_its_test(sb: Sandbox, installed: bool, starts: bool, says: str) -> None:
    asked = _systemd(sb, installed=installed, starts=starts)
    out = sb.run("backup.sh", FAKE_NOW=NIGHT)
    assert out.returncode == 0 and says in out.stdout, out.stdout + out.stderr
    assert (sb.backups / "predigol-20261026T041900Z.dump").exists() and _started(asked) == ([ASKED] if installed else [])


def test_the_monitor_speaks_after_three_nights_without_one() -> None:
    said = (BIN / "healthcheck.sh").read_text(encoding="utf-8")
    assert re.search(r"tested > 3 \* 86400 \)\); then warning \"no restore test in 3 days\"; alert_set restore\.test SEV2 \"hace más de 3 días", said)


def test_the_unit_it_starts_is_the_kits() -> None:
    unit = (BIN.parent / "systemd" / "predigol-restore-test.service").read_text(encoding="utf-8")
    assert "ExecStart=/opt/predigol/backend/deploy/vps/bin/restore-test.sh\n" in unit, "with no name: the newest, unless it has passed today"
