"""What fails on the server is told to the owner once (OPS-042). With `set -E` the ERR trap fires first inside the subshell of a pipeline or of a $(...), and then
again in the script: on 28 Dec 2026 PM saw the maintenance say twice that it had failed. (The maintenance itself: test_settled_prices_be156.py.)"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

TRAP = re.compile(r"trap '([^']*)' ERR")
SPEAKS = re.compile(r"\b(?:notify|say_it_failed)\b")


def _traps() -> list[tuple[str, str]]:
    return [(path.name, body) for path in sorted(BIN.glob("*.sh")) for text in [path.read_text(encoding="utf-8")] if re.search(r"^set -\w*E", text, re.M)
            for body in TRAP.findall(text) if SPEAKS.search(body)]


def test_the_scripts_that_tell_him_are_found() -> None:
    assert {name for name, _ in _traps()} >= {"backup.sh", "experiments-run.sh", "maint.sh", "pitr.sh", "research-run.sh"}


@pytest.mark.parametrize(("name", "body"), _traps(), ids=lambda v: v if v.endswith(".sh") else "")
def test_only_the_script_itself_speaks(name: str, body: str) -> None:
    assert "BASHPID" in body[:SPEAKS.search(body).start()], f"{name}: under `set -E` a subshell would say it too"  # type: ignore[union-attr]


@pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")
def test_a_copy_that_fails_inside_a_pipeline_is_told_once(tmp_path: Path) -> None:
    box = Sandbox(tmp_path)
    for name, body in (("sha256sum", "exit 1"), ("curl", f"said=\"$*\"; [[ \"$said\" != *text=* ]] || printf '%s\\n' \"${{said#*text=}}\" >> '{tmp_path}/told'")):
        (box.stubs / name).write_text(f"#!/usr/bin/env bash\n{body}\n")
        (box.stubs / name).chmod(0o755)
    box.set_env(PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1")
    done = box.run("backup.sh", FAKE_NOW="2026-12-28T04:19:00Z")
    assert done.returncode != 0 and done.stdout.count("backup FAILED") == 1, done.stdout + done.stderr
    assert (tmp_path / "told").read_text(encoding="utf-8").splitlines() == ["La copia de seguridad de hoy falló. En el servidor no hay otra. Díselo a Seguridad ahora."]
    assert not list(box.backups.glob("*.partial")), "and what it left half done is gone"
