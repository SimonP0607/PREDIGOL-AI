"""OPS-046: a release that waits for a detached unit of a plan says which one it is and since when.

On 30-dic-2026 a release waited for two units of Intelligence that were waiting for that same release, and all its log said was «running = 2». The block of the precheck
is run as it is written, with a systemd that answers what the test says."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

PRECHECK = Path(__file__).resolve().parents[2] / "deploy" / "release" / "templates" / "server" / "step_precheck.sh"
SINCE = "Wed 2026-12-30 14:52:00 CET"


def _said(tmp_path: Path, units: list[str], *, ignore: str = "") -> list[str]:
    text = PRECHECK.read_text(encoding="utf-8")
    block = re.search(r"^RUNNING_UNITS=.*?^verdict [^\n]*detached units of the plans[^\n]*\n", text, flags=re.S | re.M)
    assert block, "the part of the detached units was not found in the precheck"
    verdict = re.search(r"^verdict\(\) \{.*?\}\n", text, flags=re.S | re.M)
    assert verdict, "and what says OK or NOT OK neither"
    (tmp_path / "units").write_text("".join(f"{unit} loaded active running /bin/bash x.sh\n" for unit in units), encoding="utf-8")
    fake = tmp_path / "systemctl"
    fake.write_text(f'#!/bin/sh\ncase "$1" in list-units) cat "{tmp_path}/units" ;; show) echo "{SINCE}" ;; esac\n', encoding="utf-8")
    fake.chmod(0o755)
    script = 'BAD=0\ngood() { echo "OK: $*"; }\nbad() { BAD=$((BAD + 1)); echo "NOT OK: $*"; }\n' + verdict.group(0) + block.group(0)
    done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, check=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin", "IGNORE_UNITS": ignore})
    assert done.stderr == ""
    return done.stdout.splitlines()


def test_each_unit_a_release_waits_for_is_named(tmp_path: Path) -> None:
    said = _said(tmp_path, ["ia-noche.service", "ux-carga.service"])
    assert said[:2] == [f"running: ia-noche.service, since {SINCE}", f"running: ux-carga.service, since {SINCE}"]
    assert said[2].startswith("NOT OK: detached units of the plans") and "= 2, expected 0" in said[2] and len(said) == 3


def test_who_only_watches_and_the_release_itself_are_not_waited_for(tmp_path: Path) -> None:
    said = _said(tmp_path, ["ia-p03-followups.service", "sec-s3-lockwatch.service", "auto-1-chain.service"], ignore="auto-1-chain.service")
    assert len(said) == 1 and said[0].startswith("OK: detached units of the plans")
    assert _said(tmp_path, []) == said


def test_the_line_is_one_a_release_waits_for() -> None:
    """The words of the line are the ones chain.sh and ci_precheck.sh know as «somebody else is working»."""
    chain = (PRECHECK.parent / "chain.sh").read_text(encoding="utf-8")
    waitable = re.search(r"WAITABLE='([^']+)'", chain)
    assert waitable and re.search(waitable.group(1), "NOT OK: detached units of the plans (s0-, sec-, ux, ia-, f11-) running = 2, expected 0")
