"""OPS-045 - what the server does after it starts again, and above all after a power cut (deploy/vps/bin/post-boot.sh, logs-mend; the monitor's questions).

On 29 Dec 2026 the provider cut the machine short and started it on another host. All came back by itself, and four things were wrong: the owner was never told (the network took longer than
the server, and nobody tried again), he was told that the continuous copy had been stopped for over an hour (it had not), `docker logs` was blind for the worker and the database without an
error, and «your plan ran out» stayed open for hours after he renewed it. How he is told is in tests/vps_shell/test_alerts_lib.sh (24), the plan in test_alerts_checks.sh (11) and the copy in
test_pitr_whole_ops043.py.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

MEND = BIN / "logs-mend"
pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")


def _line(n: int, text: str = "algo") -> bytes:
    return json.dumps({"log": f"{text} {n}\n", "stream": "stdout", "time": f"2026-12-29T21:35:{n:02d}Z"}).encode() + b"\n"


def _docker_reads(log: bytes) -> list[str]:
    """As Docker's reader of json-file does: one value after another, skipping blanks, until something that is not JSON. No error for whoever asked."""
    text, at, seen = log.decode("utf-8", "replace"), 0, []
    while at < len(text):
        while at < len(text) and text[at] in " \t\r\n":
            at += 1
        if at == len(text):
            break
        try:
            value, at = json.JSONDecoder().raw_decode(text, at)
        except ValueError:
            break
        seen.append(value["log"].strip())
    return seen


def _mend(*files: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(MEND), *map(str, files)], capture_output=True, text=True, timeout=60, check=False)


CUTS = {
    "whole lines, zeros and whole lines (the worker, that day)": (_line(1) + _line(2) + bytes(1982), _line(3) + _line(4), ["algo 1", "algo 2", "algo 3", "algo 4"]),
    "a line cut in two": (_line(1) + _line(2)[:40] + bytes(500), _line(3), ["algo 1", "algo 3"]),
    "a line that lost its beginning": (_line(1) + bytes(500) + _line(2)[30:], _line(3), ["algo 1", "algo 3"]),
    "two holes": (_line(1) + bytes(64) + _line(2) + bytes(4096), _line(3), ["algo 1", "algo 2", "algo 3"]),
    "nothing but zeros before it": (bytes(4096), _line(3), ["algo 3"]),
}


@pytest.mark.parametrize("cut", CUTS)
def test_after_a_power_cut_the_whole_log_can_be_read_again(tmp_path: Path, cut: str) -> None:
    before, after, whole = CUTS[cut]
    log = tmp_path / "x-json.log"
    log.write_bytes(before + after)
    assert whole[-1] not in _docker_reads(log.read_bytes()), "what `docker logs` gave: what came before the cut, and no error"
    inode, size = log.stat().st_ino, log.stat().st_size
    done = _mend(log)
    assert done.returncode == 0 and "bytes in" in done.stdout, done.stderr
    assert _docker_reads(log.read_bytes()) == whole
    assert (log.stat().st_ino, log.stat().st_size) == (inode, size), "the same file: Docker has it open and writes at its end"
    assert _mend(log).stdout == "", "and the second time there is nothing to do"


def test_the_line_that_is_being_written_is_left_alone(tmp_path: Path) -> None:
    log = tmp_path / "x-json.log"
    log.write_bytes(_line(1) + bytes(100) + _line(2)[:30])
    _mend(log)
    with log.open("ab") as docker:
        docker.write(_line(2)[30:] + _line(3))
    assert _docker_reads(log.read_bytes()) == ["algo 1", "algo 2", "algo 3"]


def test_a_log_without_zeros_is_not_written_to_and_one_that_is_not_there_is_no_error(tmp_path: Path) -> None:
    log = tmp_path / "x-json.log"
    log.write_bytes(_line(1) + b"{torn, and not by a power cut\n" + _line(2))
    before = (log.read_bytes(), log.stat().st_mtime_ns)
    done = _mend(log, tmp_path / "x-json.log.1")
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert (log.read_bytes(), log.stat().st_mtime_ns) == before
    assert _mend().returncode == 2


def test_the_start_mends_the_logs_and_leaves_the_telling_to_the_monitor(sb_kit: tuple[Sandbox, Path], tmp_path: Path) -> None:
    sb, kit = sb_kit
    logs = tmp_path / "containers"
    logs.mkdir()
    for name in ("worker", "postgres"):
        (logs / f"{name}-json.log").write_bytes(_line(1) + bytes(50) + _line(2))
    (logs / "worker-json.log.1").write_bytes(_line(1) + bytes(50) + _line(2))
    done = subprocess.run(["bash", str(kit / "post-boot.sh")], env=sb.env(CONTAINERS=str(logs)), capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "monitor").read_text() == "POST_BOOT=1\n", "one pass, that knows whose it is"
    for log in logs.iterdir():
        assert _docker_reads(log.read_bytes()) == ["algo 1", "algo 2"], log.name
    assert "notify" not in (BIN / "post-boot.sh").read_text(encoding="utf-8")
    monitor = (BIN / "healthcheck.sh").read_text(encoding="utf-8")
    assert re.search(r'^check_db_hold .*\ncheck_restarted "\$\{#problems\[@\]\}" .*\n\nverdict=', monitor, flags=re.M), "the last question: by then it knows what did not come back"


@pytest.fixture
def sb_kit(tmp_path: Path) -> tuple[Sandbox, Path]:
    """post-boot.sh and what it needs, with a monitor that only writes down that it was called, and a Docker with two containers that are well."""
    sb = Sandbox(tmp_path)
    kit = tmp_path / "kit" / "bin"
    kit.mkdir(parents=True)
    for name in ("post-boot.sh", "lib.sh", "logs-mend"):
        shutil.copy2(BIN / name, kit / name)
    (kit / "healthcheck.sh").write_text(f'#!/usr/bin/env bash\necho "POST_BOOT=${{POST_BOOT:-}}" >> {tmp_path}/monitor\nexit 1\n')
    (kit / "healthcheck.sh").chmod(0o755)
    (sb.stubs / "docker").write_text(
        '#!/usr/bin/env bash\ncase "$*" in\n'
        '  "ps -aq --filter name=^predigol-") printf "worker\\npostgres\\n" ;;\n'
        '  "inspect -f {{.LogPath}} worker postgres") printf "%s\\n" "$CONTAINERS/worker-json.log" "$CONTAINERS/postgres-json.log" ;;\n'
        '  "inspect -f {{.State.Status}}"*) echo "running healthy" ;;\n'
        "  *) exit 1 ;;\nesac\n"
    )
    (sb.stubs / "docker").chmod(0o755)
    return sb, kit
