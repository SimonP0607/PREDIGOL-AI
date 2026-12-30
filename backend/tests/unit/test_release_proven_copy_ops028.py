"""OPS-028: a release that changes only code goes with the last copy of the database already proven to restore, and any other makes and tests its own.

The scripts of the package run here for real - ``step_backup.sh``, the part of ``chain.sh`` that checks what it did, the end of ``step_deploy.sh`` and the
line of ``build_kit.sh`` that says what a release changes - against a folder that plays the server; ``docker`` and ``predigolctl`` are stand-ins, and the
judge of the copy is the server's own (``deploy/vps/bin/reuse-dump.sh``)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
RELEASE = BACKEND / "deploy" / "release"
SERVER = RELEASE / "templates" / "server"
REL = "auto-0123abc"

pytestmark = pytest.mark.skipif(any(shutil.which(t) is None for t in ("bash", "jq", "sha256sum", "git")), reason="needs bash, jq, sha256sum and git")


@dataclass(frozen=True)
class World:
    root: Path
    kit: Path
    dump: str

    def script(self, text: str) -> str:
        """A piece of the package as build_kit.sh leaves it, with the server's folders in this one."""
        for was, now in (("/root/releases/__STAMP__", str(self.kit)), ("/srv/predigol", str(self.root / "srv")),
                         ("/opt/predigol/backend/deploy/vps/bin/pitr.sh", str(self.root / "bin" / "pitr.sh")), ("/opt/predigol/backend", str(BACKEND)),
                         ("/etc/predigol/predigol.env", str(self.root / "predigol.env")), ("__REL__", REL)):
            text = text.replace(was, now)
        return text

    def run(self, text: str) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}", "CALLS": str(self.root / "calls"), "SRV": str(self.root / "srv")}
        env.pop("PREDEPLOY_REUSE_MAX_MIN", None)
        return subprocess.run(["bash", "-c", self.script(text)], capture_output=True, text=True, check=False, timeout=60, env=env, cwd=self.kit)

    def calls(self) -> list[str]:
        asked = self.root / "calls"
        return asked.read_text(encoding="utf-8").splitlines() if asked.exists() else []


PREDIGOLCTL = """#!/usr/bin/env bash
echo "$* limit=${PREDEPLOY_REUSE_MAX_MIN:-none}" >> "$CALLS"
case "$1" in
  backup) echo "backup: predigol-20261222T200000Z-$3 at revision 0196" ;;
  restore-test) jq -n --arg d "predigol-20261222T200000Z-@REL@" '{dump: $d, tested_at: "2026-12-22T21:00:00Z", passed: true, failures: []}' > "$SRV/state/restore-test.json" ;;
esac
""".replace("@REL@", REL)


def world(tmp_path: Path, *, hours_old: float = 2, own_backup: object = (), release: dict[str, object] | None = None, tested: dict[str, object] | None = None,
          env_file: str = "", revision: str | None = "0196", body: bytes = b"a dump", whole: int = 0) -> World:
    began = datetime.now(UTC) - timedelta(hours=hours_old)
    dump = f"predigol-{began:%Y%m%dT%H%M%SZ}-auto-fedcba9"
    db, state, kit, stubs = tmp_path / "srv" / "backups" / "db", tmp_path / "srv" / "state", tmp_path / "kit", tmp_path / "bin"
    for folder in (db, state, kit, stubs):
        folder.mkdir(parents=True)
    (db / f"{dump}.dump").write_bytes(body)
    (db / f"{dump}.json").write_text(json.dumps({"bytes": 6, "sha256": hashlib.sha256(b"a dump").hexdigest(), "alembic_revision": "0196"}))
    result = {"dump": dump, "tested_at": f"{began + timedelta(minutes=70):%Y-%m-%dT%H:%M:%SZ}", "seconds": 2547, "passed": True, "failures": []}
    (state / "restore-test.json").write_text(json.dumps({**result, **(tested or {})}))
    facts = {"revision_before": "0196", "latest_migration": "0196", "own_backup": list(own_backup) if isinstance(own_backup, tuple | list) else own_backup}
    (kit / "RELEASE.json").write_text(json.dumps(facts if release is None else release))
    (tmp_path / "predigol.env").write_text(env_file)
    (stubs / "predigolctl").write_text(PREDIGOLCTL)
    (stubs / "pitr.sh").write_text(f'#!/usr/bin/env bash\necho "pitr $*" >> "$CALLS"\necho "pitr whole: said by the continuous copy"\nexit {whole}\n')
    (stubs / "docker").write_text("#!/usr/bin/env bash\n" + ("exit 1\n" if revision is None else f"echo {revision}\n"))
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    return World(tmp_path, kit, dump)


def backup(w: World) -> subprocess.CompletedProcess[str]:
    return w.run((SERVER / "step_backup.sh").read_text(encoding="utf-8"))


def chain_check(w: World) -> subprocess.CompletedProcess[str]:
    """What chain.sh asks of the backup before it lets the deploy begin."""
    text = (SERVER / "chain.sh").read_text(encoding="utf-8")
    block = text.split('"$D/step_backup.sh" < /dev/null', 1)[1].split("\n", 1)[1].split("# 3. the deploy", 1)[0]
    return w.run(f'set -uo pipefail\nD={w.kit}\nREL={REL}\nlog() {{ echo "LOG $*"; }}\nstop() {{ echo "STOP $*"; exit 1; }}\n(exit 0)\n{block}\necho GOES ON\n')


def deploy(w: World) -> list[str]:
    """How predigolctl deploy is called."""
    text = (SERVER / "step_deploy.sh").read_text(encoding="utf-8")
    w.run(f"set -Eeuo pipefail\nD={w.kit}\n" + text[text.index("# OPS-028"):])
    return w.calls()[-1:]


def test_a_release_of_only_code_goes_with_the_proven_copy(tmp_path: Path) -> None:
    w = world(tmp_path, hours_old=11.5)
    out = backup(w)
    assert out.returncode == 0 and w.dump in out.stdout, out.stdout + out.stderr
    assert w.calls() == [], "no copy and no restore test are made"
    assert (w.kit / "backup.reused").read_text().strip() == w.dump
    checked = chain_check(w)
    assert "GOES ON" in checked.stdout and f"no new backup: only code changes, and {w.dump}" in checked.stdout, checked.stdout + checked.stderr
    assert deploy(w) == ["deploy limit=720"], "predigolctl judges the same copy with the same limit"


@pytest.mark.parametrize(("case", "why"), [
    ({"own_backup": ("migrations/versions/0197_x.py",)}, "changes more than code: migrations/versions/0197_x.py"),
    ({"own_backup": ("deploy/vps/docker-compose.yml",)}, "changes more than code: deploy/vps/docker-compose.yml"),
    ({"release": {"revision_before": "0196", "latest_migration": "0196"}}, "does not say what the release changes"),  # a package of before
    ({"own_backup": "nothing"}, "does not say what the release changes"),
    ({"hours_old": 26.1}, "minutes old (more than 1560)"),
    ({"tested": {"passed": False, "failures": ["picks: 3 rows fewer"]}}, "did not pass"),
    ({"tested": {"dump": "predigol-20261201T000000Z-auto-aaaaaaa"}}, "no longer on the disk"),
    ({"body": b"other!"}, "sha256 is not its manifest's"),
    ({"revision": None}, "revision could not be read"),
    ({"revision": "0195"}, "moved to revision 0195"),
    ({"env_file": "PREDEPLOY_REUSE_MAX_MIN=0\n"}, "switched off"),
    ({"env_file": 'PREDEPLOY_REUSE_MAX_MIN="60"\n', "whole": 1}, "more than the 60"),
    ({"hours_old": 12.1, "whole": 4}, "more than the 720"),
])
def test_anything_else_makes_a_copy_of_its_own_and_tests_it(tmp_path: Path, case: dict[str, object], why: str) -> None:
    w = world(tmp_path, **case)  # type: ignore[arg-type]
    out = backup(w)
    assert out.returncode == 0 and "a copy of its own" in out.stdout and why in out.stdout, out.stdout + out.stderr
    assert [c.split(" limit")[0] for c in w.calls() if c != "pitr whole"] == [f"backup --label {REL}", "restore-test"] and not (w.kit / "backup.reused").exists()
    checked = chain_check(w)
    assert "GOES ON" in checked.stdout and "backup and restore test OK" in checked.stdout, checked.stdout + checked.stderr
    assert deploy(w) == ["deploy limit=none"], "the limit of always: the copy the chain has just made"


AFTER_ONE: dict[str, object] = {"revision_before": "0197", "latest_migration": "0197", "own_backup": []}
"""A release of only code, the first after the 0197: the last proven copy is of the 0196 (OPS-048)."""


def test_the_first_release_after_a_migration_goes_with_the_proven_copy_and_the_continuous_one(tmp_path: Path) -> None:
    w = world(tmp_path, revision="0197", release=AFTER_ONE)
    out = backup(w)
    assert out.returncode == 0 and "before the last change of the schema (0196 -> 0197), and what was written since is in the continuous copy" in out.stdout, out.stdout + out.stderr
    assert w.calls() == ["pitr whole"], "asked, and no copy nor restore test made"
    assert (w.kit / "backup.reused").read_text().strip() == w.dump
    checked = chain_check(w)
    assert "GOES ON" in checked.stdout and f"no new backup: only code changes, and {w.dump}" in checked.stdout, checked.stdout + checked.stderr
    assert deploy(w) == ["deploy limit=720"], "predigolctl judges the same copy, and marks the moment in the continuous one"


@pytest.mark.parametrize("whole", [1, 3, 4, 127])
def test_without_a_whole_continuous_copy_that_release_makes_its_own(tmp_path: Path, whole: int) -> None:
    w = world(tmp_path, revision="0197", release=AFTER_ONE, whole=whole)
    out = backup(w)
    assert out.returncode == 0 and "a copy of its own, with its restore test" in out.stdout, out.stdout + out.stderr
    assert [c.split(" limit")[0] for c in w.calls()] == ["pitr whole", f"backup --label {REL}", "restore-test"] and not (w.kit / "backup.reused").exists()
    assert deploy(w) == ["deploy limit=none"]


def test_past_twelve_hours_the_copy_of_the_night_still_does_with_the_continuous_one(tmp_path: Path) -> None:
    w = world(tmp_path, hours_old=20)
    out = backup(w)
    assert out.returncode == 0 and "more than the 720 that are enough by themselves, and what was written since is in the continuous copy" in out.stdout, out.stdout + out.stderr
    assert w.calls() == ["pitr whole"] and (w.kit / "backup.reused").read_text().strip() == w.dump and "GOES ON" in chain_check(w).stdout


def test_a_release_with_a_migration_never_goes_with_the_copy_of_before_the_last_one(tmp_path: Path) -> None:
    w = world(tmp_path, revision="0197", release={**AFTER_ONE, "latest_migration": "0198", "own_backup": ["migrations/versions/0198_x.py"]})
    out = backup(w)
    assert "changes more than code: migrations/versions/0198_x.py" in out.stdout and "pitr whole" not in w.calls(), out.stdout + out.stderr


def test_the_chain_does_not_take_the_word_of_the_step(tmp_path: Path) -> None:
    w = world(tmp_path)
    assert backup(w).returncode == 0
    (w.kit / "RELEASE.json").write_text(json.dumps({"revision_before": "0196", "latest_migration": "0197", "own_backup": ["migrations/versions/0197_x.py"]}))
    assert "STOP step_backup.sh went with an earlier copy and this release changes more than code" in chain_check(w).stdout
    (w.kit / "RELEASE.json").write_text(json.dumps({"revision_before": "0196", "latest_migration": "0196", "own_backup": []}))
    (w.kit / "backup.reused").write_text("predigol-20261201T000000Z-auto-aaaaaaa\n")
    assert "STOP the restore test on record did not pass, or it tested another dump" in chain_check(w).stdout
    (w.kit / "backup.reused").unlink()
    assert "STOP" in chain_check(w).stdout, "with no copy named, the one of this release is asked for"


@pytest.mark.parametrize(("changed", "listed"), [
    (("src/fbi/x.py", "config/a.yaml", "pyproject.toml", "deploy/release/build_kit.sh", "deploy/vps/README.md"), []),
    (("src/fbi/x.py", "migrations/versions/0197_x.py"), ["migrations/versions/0197_x.py"]),
    (("migrations/versions/0001_a.py",), ["migrations/versions/0001_a.py"]),  # one already applied that somebody touches
    (("deploy/vps/db/grants.sql", "deploy/vps/postgres/Dockerfile"), ["deploy/vps/db/grants.sql", "deploy/vps/postgres/Dockerfile"]),
    (("src/fbi/x.py", "deploy/vps/switches.conf", "deploy/vps/tasks.conf"), []),  # OPS-032: a word more in a closed list
    (("deploy/vps/secrets.conf", "deploy/vps/postgres/tasks.conf", "deploy/vps/tasks.conf"), ["deploy/vps/postgres/tasks.conf", "deploy/vps/secrets.conf"]),
])
def test_what_a_release_changes_besides_code(tmp_path: Path, changed: tuple[str, ...], listed: list[str]) -> None:
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True,
                              text=True).stdout.strip()

    git("init", "-q")
    for name in ("src/fbi/x.py", "migrations/versions/0001_a.py", "deploy/vps/README.md", "deploy/vps/db/grants.sql"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("was\n")
    git("add", ".")
    git("commit", "-q", "-m", "before")
    for name in changed:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("is\n")
    git("add", ".")
    git("commit", "-q", "-m", "after")
    line = re.search(r"^own_backup=.*$", (RELEASE / "build_kit.sh").read_text(encoding="utf-8"), re.M)
    assert line is not None
    out = subprocess.run(["bash", "-c", f'set -Eeuo pipefail\nbase_be=HEAD~1\nafter_ref=HEAD\n{line.group(0)}\necho "$own_backup"'], cwd=tmp_path, check=True,
                         capture_output=True, text=True).stdout
    assert json.loads(out) == listed


def test_the_package_says_what_it_changes() -> None:
    text = (RELEASE / "build_kit.sh").read_text(encoding="utf-8")
    assert '--argjson ob "$own_backup"' in text and "own_backup: $ob" in text
