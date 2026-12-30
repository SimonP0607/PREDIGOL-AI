"""OPS-005 - when a deploy may take the chain's restore-tested dump as its pre-deploy backup (deploy/vps/bin/reuse-dump.sh).

Every condition that fails means «make your own dump», as the deploy always did: the script can only remove a dump that
adds nothing, never one that protects.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin"
SCRIPT = BIN / "reuse-dump.sh"
NAME = "predigol-20261111T163354Z-auto-fa598f6"
STARTED = int(datetime(2026, 11, 11, 16, 33, 54, tzinfo=UTC).timestamp())
REV = "0134_period_annulment"


def _world(tmp_path: Path, *, result: dict[str, object] | None = None, manifest: dict[str, object] | None = None,
           body: bytes = b"a dump") -> tuple[Path, Path]:
    backups = tmp_path / "db"
    backups.mkdir()
    (backups / f"{NAME}.dump").write_bytes(body)
    described = {"bytes": len(b"a dump"), "sha256": hashlib.sha256(b"a dump").hexdigest(), "alembic_revision": REV}
    (backups / f"{NAME}.json").write_text(json.dumps({**described, **(manifest or {})}))
    tested = {"dump": NAME, "tested_at": "2026-11-11T17:19:00Z", "seconds": 1609, "passed": True, "failures": []}
    state = tmp_path / "restore-test.json"
    state.write_text(json.dumps({**tested, **(result or {})}))
    return backups, state


def _ask(backups: Path, state: Path, *, current: str = REV, head: str = REV, max_min: str = "120",
         minutes_later: int = 66) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["bash", str(SCRIPT), str(backups), str(state), current, head, max_min,
                           str(STARTED + minutes_later * 60)], capture_output=True, text=True, check=False, timeout=30)


def test_the_chains_proved_dump_of_the_same_schema_and_minutes_old_is_the_pre_deploy_backup(tmp_path: Path) -> None:
    out = _ask(*_world(tmp_path))
    assert out.returncode == 0 and out.stdout.strip() == NAME


@pytest.mark.parametrize(("result", "why"), [
    ({"passed": False, "failures": ["picks: 3 rows fewer"]}, "did not pass"),
    ({"passed": True, "failures": ["one"]}, "did not pass"),
    ({"passed": None, "skipped": "not enough disk"}, "did not pass"),
    ({"dump": "predigol-20261111T150110Z-auto-de1e29d"}, "no longer on the disk"),
    ({"dump": "../../etc/passwd"}, "names no dump"),
    ({"tested_at": "2026-11-11T16:00:00Z"}, "older than the dump"),
])
def test_a_restore_test_that_does_not_prove_this_dump_means_a_dump_of_its_own(
        tmp_path: Path, result: dict[str, object], why: str) -> None:
    out = _ask(*_world(tmp_path, result=result))
    assert out.returncode == 1 and why in out.stdout


def test_with_a_migration_the_proven_dump_is_good_and_not_enough(tmp_path: Path) -> None:
    """OPS-044: 3 and not 1. The deploy adds to it what was written since, from the continuous copy; whoever only asks for a yes takes it as a no."""
    out = _ask(*_world(tmp_path), head="0135_next")
    assert out.returncode == 3 and f"a migration is pending ({REV} -> 0135_next); {NAME} is proven, and 66 minutes old" in out.stdout


@pytest.mark.parametrize("applied", [False, True])
@pytest.mark.parametrize(("spoil", "why"), [({"body": b"A dump"}, "sha256"), ({"body": b"a du"}, "size"), ({"result": {"passed": False}}, "did not pass")])
def test_a_dump_that_is_not_good_is_no_better_with_a_migration(tmp_path: Path, spoil: dict, why: str, applied: bool) -> None:
    out = _ask(*_world(tmp_path, **spoil), current="0135_next" if applied else REV, head="0135_next")
    assert out.returncode == 1 and why in out.stdout
    late = tmp_path / "late"
    late.mkdir()
    assert _ask(*_world(late), head="0135_next", minutes_later=1561).returncode == 1


def test_the_first_release_after_a_migration_has_a_proven_dump_too(tmp_path: Path) -> None:
    """OPS-048: the dump is of before the migration, and all it lacks is what was written since: 3, as with one that is pending."""
    backups, state = _world(tmp_path)
    out = _ask(backups, state, current="0135_next", head="0135_next")
    assert out.returncode == 3 and f"{NAME} is proven, and 66 minutes old; it is of before the last change of the schema ({REV} -> 0135_next)" in out.stdout
    assert _ask(backups, state, current="0135", head="0135").returncode == 3, "the database keeps the number alone"
    both = _ask(backups, state, current="0135_next", head="0136_other")
    assert both.returncode == 3 and "a migration is pending (0135_next -> 0136_other)" in both.stdout and "before the last change" in both.stdout
    assert _ask(backups, state, current="0135_next", head="0135_next", minutes_later=1561).returncode == 1, "too old is too old"


@pytest.mark.parametrize("current", ["0133_before", "0134_the_same_number", "latest", "135", "01350_x"])
def test_a_database_that_did_not_go_forward_from_the_dump_gets_its_own(tmp_path: Path, current: str) -> None:
    out = _ask(*_world(tmp_path), current=current, head=current)
    assert out.returncode == 1 and "moved to revision" in out.stdout


@pytest.mark.parametrize(("current", "head"), [("", REV), (REV, ""), ("", "")])
def test_a_revision_that_could_not_be_read_is_never_a_yes(tmp_path: Path, current: str, head: str) -> None:
    out = _ask(*_world(tmp_path), current=current, head=head)
    assert out.returncode == 1 and "could not be read" in out.stdout


def test_past_the_callers_limit_the_dump_of_the_last_night_needs_the_continuous_copy(tmp_path: Path) -> None:
    backups, state = _world(tmp_path)
    assert _ask(backups, state, minutes_later=120).returncode == 0
    late = _ask(backups, state, minutes_later=121)
    assert late.returncode == 3 and f"{NAME} is proven, and 121 minutes old; more than the 120 that are enough by themselves" in late.stdout
    assert _ask(backups, state, max_min="60", minutes_later=66).returncode == 3
    assert _ask(backups, state, minutes_later=1560).returncode == 3, "26 hours: the one of the last night, with room"
    both = _ask(backups, state, minutes_later=900, current="0135_next", head="0135_next")
    assert both.returncode == 3 and "enough by themselves; it is of before the last change of the schema" in both.stdout


def test_a_dump_of_before_the_last_night_is_not_reused(tmp_path: Path) -> None:
    backups, state = _world(tmp_path)
    old = _ask(backups, state, minutes_later=1561)
    assert old.returncode == 1 and "1561 minutes old (more than 1560)" in old.stdout
    assert _ask(backups, state, max_min="2000", minutes_later=1561).returncode == 0, "unless whoever asks says so"
    assert _ask(backups, state, minutes_later=-5).returncode == 1, "a dump dated in the future is not trusted"


@pytest.mark.parametrize("max_min", ["0", "", "soon", "-5"])
def test_the_reuse_can_be_switched_off_and_a_bad_limit_never_reuses(tmp_path: Path, max_min: str) -> None:
    assert _ask(*_world(tmp_path), max_min=max_min).returncode == 1


def test_a_file_that_is_not_the_one_that_was_tested_is_not_reused(tmp_path: Path) -> None:
    truncated = _ask(*_world(tmp_path, body=b"a du"))
    assert truncated.returncode == 1 and "size" in truncated.stdout
    other = tmp_path / "other"
    other.mkdir()
    changed = _ask(*_world(other, body=b"A dump"))
    assert changed.returncode == 1 and "sha256" in changed.stdout


def test_without_a_restore_test_on_record_the_deploy_makes_its_dump(tmp_path: Path) -> None:
    backups, state = _world(tmp_path)
    state.unlink()
    out = _ask(backups, state)
    assert out.returncode == 1 and "no restore test" in out.stdout


CTL = (BIN / "predigolctl").read_text(encoding="utf-8")
STEP = CTL[CTL.index("    local current head reused moment"):CTL.index("  compose up -d postgres\n  wait_healthy postgres 300")]


def _deploys(tmp_path: Path, judge: int, mark: int) -> tuple[list[str], str]:
    """The very lines of predigolctl that take the pre-deploy copy, with a judge and a continuous copy that answer what the test says: what was called, and the log."""
    kit = tmp_path / "bin"
    kit.mkdir()
    calls = tmp_path / "calls"
    calls.write_text("")
    for name, said, status in (("reuse-dump.sh", "said by the judge", judge), ("pitr.sh", "", mark), ("backup.sh", "", 0)):
        (kit / name).write_text(f'#!/usr/bin/env bash\necho "{name} $*" >> {calls}\necho "{said}"\nexit {status}\n')
        (kit / name).chmod(0o755)
    harness = (f"set -Eeuo pipefail\nBIN={kit}; DB_BACKUPS=/db; STATE=/state; new_be=abc123abc123\n"
               "log() { echo \"$*\"; }; psql_q() { echo 0213; }; ops() { echo '0214 (head)'; }\n"
               "step() {\n" + STEP.rsplit("  fi\n", 1)[0] + "}\nstep; echo went on\n")
    out = subprocess.run(["bash", "-c", harness], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0 and out.stdout.endswith("went on\n"), out.stdout + out.stderr
    return [line.split()[0] for line in calls.read_text().splitlines()], out.stdout + calls.read_text()


@pytest.mark.parametrize(("judge", "mark", "asked", "says"), [
    (0, 0, ["reuse-dump.sh"], "pre-deploy backup: reusing said by the judge"),
    (3, 0, ["reuse-dump.sh", "pitr.sh"], "what was written since is in the continuous copy, up to the moment pre-deploy-abc123abc123-"),
    (3, 1, ["reuse-dump.sh", "pitr.sh", "backup.sh"], "pre-deploy backup: a dump of its own"),
    (3, 3, ["reuse-dump.sh", "pitr.sh", "backup.sh"], "pre-deploy backup: a dump of its own"),  # (no continuous copy on this server)
    (1, 0, ["reuse-dump.sh", "backup.sh"], "pre-deploy backup: a dump of its own"),
    (127, 0, ["reuse-dump.sh", "backup.sh"], "pre-deploy backup: a dump of its own"),
])
def test_a_second_dump_is_made_unless_the_continuous_copy_has_the_rest(tmp_path: Path, judge: int, mark: int, asked: list[str], says: str) -> None:
    calls, log = _deploys(tmp_path, judge, mark)
    assert calls == asked and says in log, log


def test_each_try_marks_a_moment_of_its_own(tmp_path: Path) -> None:
    """A recovery by a name stops at the first moment that has it: tried twice with the same name, what was written between the two would be lost."""
    _, log = _deploys(tmp_path, 3, 0)
    assert re.search(r"pitr\.sh mark pre-deploy-abc123abc123-\d{8}T\d{6}Z$", log, flags=re.M), log
    assert len("pre-deploy-abc123abc123-20261228T070000Z") <= 60, "pitr.sh mark takes no more"


def test_the_deploy_asks_before_its_dump_and_still_makes_one_on_any_no() -> None:
    ctl = (BIN / "predigolctl").read_text(encoding="utf-8")
    ask = ctl.index('"$BIN/reuse-dump.sh"')
    own = ctl.index('"$BIN/backup.sh" --label "pre-deploy-$new_be"')
    migrate = ctl.index("ops alembic upgrade head")
    assert ask < own < migrate, "the question, then the deploy's own dump on a no, both before any migration"
    assert "PREDEPLOY_REUSE_MAX_MIN:-120" in ctl
    block = ctl[ask:own]
    assert "else" in block and "reusing" in block, "a yes is logged with the dump's name; a no falls through to backup.sh"


def test_the_backup_tells_the_rotation_which_dump_is_proved() -> None:
    backup = (BIN / "backup.sh").read_text(encoding="utf-8")
    assert "restore-test.json" in backup and '"$proved" "$testing")"' in backup
