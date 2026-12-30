"""The server's 5-minute health check (deploy/vps/bin/healthcheck.sh) raises an alarm only when it is true."""

from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fbi.core import match_state
from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin" / "healthcheck.sh"


def test_a_match_the_provider_left_interrupted_for_days_is_not_in_play() -> None:
    """Regression (22 Oct 2026): the in-play check counted every fixture whose stored group is 'live'. The provider leaves
    some matches at INT for days (Rayo Vallecano - Athletic on 10 Oct; two more by 22 Oct, one since 31 Aug), so the verdict
    read "2 matches in play, last in-play capture 27133s ago" - 'problem' - for days, while there was nothing to capture.
    An alarm that is always on hides the day it is true."""
    text = SCRIPT.read_text(encoding="utf-8")
    query = re.search(
        r'playing="\$\(psql_q "(SELECT count\(\*\) FROM core\.fixtures WHERE [^"]*)"', text
    )
    assert query is not None, "the in-play count is a query on core.fixtures"
    where = query.group(1)
    assert "status_group = 'live'" in where
    window = re.search(r"kickoff_at > now\(\) - interval '(\d+) minutes'", where)
    assert window is not None, "a stored in-play code only counts for a while after kick-off"
    assert int(window.group(1)) * 60 == match_state.LIVE_STALE_AFTER.total_seconds(), (
        "the same window the application believes (match_state.LIVE_STALE_AFTER), not another one"
    )


def test_a_match_whose_kick_off_is_still_to_come_is_not_in_play() -> None:
    """Regression (OPS-017, 24 Nov 2026): the provider left a Premier League match of 22 May 2027 at HT (core.fixtures 173871, updated
    20 Nov). The window had no end, so a future kick-off counted: "1 matches in play, last in-play capture 4566s ago" - 'problem' -
    from 03:25 UTC, when the night's last real match ended and the capture, which only follows kick-offs at or before now
    (fbi.odds.live_cadence.possibly_live_count), rightly went idle. The query itself runs on PostgreSQL in
    tests/integration/test_healthcheck_in_play_query.py."""
    where = in_play_query()
    assert "kickoff_at <= now()" in where, "a kick-off still to come is not being played, whatever its stored code"


def in_play_query() -> str:
    """The in-play count of healthcheck.sh, as the script runs it."""
    text = SCRIPT.read_text(encoding="utf-8")
    query = re.search(r'playing="\$\(psql_q "(SELECT count\(\*\) FROM core\.fixtures WHERE [^"]*)"', text)
    assert query is not None, "the in-play count is a query on core.fixtures"
    return query.group(1)


# ---- the copies off the server -----------------------------------------------------------------------------------------
# The block of healthcheck.sh that reads state/*.json and the manifests runs for real (its own text, not a copy of it) with
# say/problem/warning replaced by lines a test can read.

needs_tools = pytest.mark.skipif(
    not tools_present(), reason="bash, jq, flock and sha256sum are needed"
)


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def _ago(**delta: float) -> str:
    return (datetime.now(UTC) - timedelta(**delta)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _put(sb: Sandbox, name: str, data: dict) -> None:
    sb.state.mkdir(parents=True, exist_ok=True)
    (sb.state / name).write_text(json.dumps(data))


def _dump(sb: Sandbox, verified_ago: dict | None) -> None:
    sb.backups.mkdir(parents=True, exist_ok=True)
    manifest: dict = {"name": "predigol-20261025T041900Z"}
    if verified_ago is not None:
        manifest["offsite"] = {"verified_at": _ago(**verified_ago)}
    (sb.backups / "predigol-20261025T041900Z.json").write_text(json.dumps(manifest))


def _raw(sb: Sandbox, synced: dict, full: dict | None, empty: int = 0) -> None:
    state: dict = {
        "synced_at": _ago(**synced),
        "mode": "recent",
        "remote": "r2:bucket/raw",
        "seconds": 3,
        "copied": 10,
        "empty_recent_files": empty,
    }
    if full is not None:
        state["full_at"] = _ago(**full)
    _put(sb, "raw-sync.json", state)


def _offsite_verdict(sb: Sandbox) -> list[str]:
    text = SCRIPT.read_text(encoding="utf-8")
    block = text[
        text.index("# Off the server (only once configured") : text.index("# 7. The certificate")
    ]
    harness = (
        f"set -Euo pipefail\n. {BIN / 'lib.sh'}\n"
        'say() { echo "ok:      $*"; }\nproblem() { echo "PROBLEM: $*"; }\nwarning() { echo "warning: $*"; }\n'
        'alert_set() { echo "ALERT:   $1 $2 $3"; }\n' + block
    )
    result = subprocess.run(
        ["bash", "-c", harness],
        env=sb.env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.splitlines()


def _says(lines: list[str], kind: str, fragment: str) -> bool:
    return any(ln.startswith(kind) and fragment in ln for ln in lines)


def _alerts(lines: list[str], key_prefix: str = "") -> list[str]:
    """What the block asked alerts_lib.sh to raise: 'KEY SEV text', in the order it asked (only the keys that start with key_prefix)."""
    asked = [ln.removeprefix("ALERT:").strip() for ln in lines if ln.startswith("ALERT:")]
    return [a for a in asked if a.startswith(key_prefix)]


# Each verdict that is a PROBLEM (or a warning that deserves a message) also asks alerts_lib.sh for an alert: the owner hears of it once,
# with its key and severity (security plan S3). The alert is asserted with the verdict so that neither can change without the other.
OFFSITE_30H = "backup.offsite SEV2 la última copia de seguridad fuera del servidor tiene 30 horas"


@needs_tools
@pytest.mark.parametrize(
    ("verified", "kind", "fragment", "alerts"),
    [
        ({"hours": 2}, "ok:", "off-server copy 2 h old", []),
        (
            {"hours": 30},
            "PROBLEM",
            "the newest dump copied off the server is 30 h old",
            [OFFSITE_30H],
        ),
        (
            {"hours": 80},
            "PROBLEM",
            "the newest dump copied off the server is 80 h old",
            [
                "backup.offsite SEV2 la última copia de seguridad fuera del servidor tiene 80 horas",
                "backup.offsite SEV1 la última copia de seguridad fuera del servidor tiene más de 3 días",
            ],
        ),
        (
            None,
            "warning",
            "no dump has been copied off the server yet",
            ["backup.offsite SEV3 todavía no hay ninguna copia de seguridad comprobada fuera del servidor"],
        ),
    ],
)
def test_the_newest_verified_copy_off_the_server_must_be_under_26_hours_old(
    sb: Sandbox, verified: dict | None, kind: str, fragment: str, alerts: list[str]
) -> None:
    _dump(sb, verified)
    lines = _offsite_verdict(sb)
    assert _says(lines, kind, fragment)
    assert _alerts(lines) == alerts


def _deploys_dump(sb: Sandbox) -> None:
    """What this disk holds a few hours after the timer's dump: a deploy's, which never leaves the server (SEG-005)."""
    sb.backups.mkdir(parents=True, exist_ok=True)
    name = "predigol-20261025T114755Z-auto-8fb5aad"
    manifest = {"name": name, "offsite": {"skipped": "deploy dump", "at": _ago(hours=1)}}
    (sb.backups / f"{name}.json").write_text(json.dumps(manifest))


@needs_tools
@pytest.mark.parametrize(
    ("hours", "kind", "fragment", "alerts"),
    [
        (10, "ok:", "off-server copy 10 h old", []),
        (30, "PROBLEM", "the newest dump copied off the server is 30 h old", [OFFSITE_30H]),
    ],
)
def test_the_proof_of_the_copy_outlives_the_dump_it_came_from(
    sb: Sandbox, hours: int, kind: str, fragment: str, alerts: list[str]
) -> None:
    """Regression (SEG-013, 18-22 Dec 2026): with eight deploys a day the timer's dump rotated out within hours, and its manifest - the
    only place that said the copy had been checked in R2 - went with it. The monitor then told the owner, five times, that no copy had
    ever left the server while R2 had one of every night; and the day the copies did stop it would have said exactly the same."""
    _deploys_dump(sb)
    _put(sb, "offsite.json", {"dump": "predigol-20261025T041900Z", "verified_at": _ago(hours=hours)})
    lines = _offsite_verdict(sb)
    assert _says(lines, kind, fragment)
    assert _alerts(lines) == alerts


@needs_tools
@pytest.mark.parametrize(
    ("state", "manifests", "expected"),
    [
        ('{"verified_at": "2026-12-22T04:47:57Z"}', [], "2026-12-22T04:47:57Z"),
        (None, ['{"offsite": {"verified_at": "2026-12-21T04:47:27Z"}}'], "2026-12-21T04:47:27Z"),
        (
            '{"verified_at": "2026-12-20T04:47:30Z"}',
            ['{"offsite": {"verified_at": "2026-12-21T04:47:27Z"}}', '{"offsite": {"skipped": "x"}}'],
            "2026-12-21T04:47:27Z",
        ),
        ("{ half a file", ['{"offsite": {"verified_at": "2026-12-21T04:47:27Z"}}'], "2026-12-21T04:47:27Z"),
        (None, ["{ half a file", '{"offsite": {"verified_at": "2026-12-21T04:47:27Z"}}'], "2026-12-21T04:47:27Z"),
        ('{"verified_at": "yesterday"}', ['{"offsite": {"verified_at": "2026-12-21T04:47:27Z"}}'], "2026-12-21T04:47:27Z"),
        (None, ['{"offsite": {"skipped": "x"}}', "{}"], ""),
        (None, [], ""),
    ],
    ids=["state", "manifest", "the newest", "broken state", "broken manifest", "not a date", "never copied", "no dump"],
)
def test_the_newest_proof_wins_and_a_broken_file_never_hides_a_good_one(
    sb: Sandbox, state: str | None, manifests: list[str], expected: str
) -> None:
    sb.backups.mkdir(parents=True, exist_ok=True)
    sb.state.mkdir(parents=True, exist_ok=True)
    if state is not None:
        (sb.state / "offsite.json").write_text(state)
    for i, text in enumerate(manifests):
        (sb.backups / f"predigol-2026122{i}T041900Z.json").write_text(text)
    # (as its callers run it: an error or an unset variable inside would end the script)
    harness = f'set -Eeuo pipefail\n. {BIN / "lib.sh"}\nat="$(offsite_verified_at)"\necho "[$at]"\n'
    result = subprocess.run(
        ["bash", "-c", harness], env=sb.env(), capture_output=True, text=True, check=False, timeout=60
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == f"[{expected}]"


@needs_tools
@pytest.mark.parametrize(
    ("state", "kind", "fragment", "alerts"),
    [
        ({"passed": True, "checked_at": _ago(days=2)}, "ok:", "bucket locks proven 2 days ago", []),
        (
            {"passed": True, "checked_at": _ago(days=12)},
            "warning",
            "last proven 12 days ago",
            ["backup.locks SEV3 hace 12 días que no se comprueba el candado de las copias de fuera del servidor"],
        ),
        (
            {"passed": False, "checked_at": _ago(days=1)},
            "PROBLEM",
            "lock check FAILED",
            [
                "backup.locks SEV1 las copias de fuera del servidor se podrían borrar: "
                "su candado no respondió bien"
            ],
        ),
        (None, "warning", "have not been proven yet", []),
    ],
)
def test_the_bucket_locks_must_have_been_proven_in_the_last_ten_days(
    sb: Sandbox, state: dict | None, kind: str, fragment: str, alerts: list[str]
) -> None:
    _dump(sb, {"hours": 1})
    if state is not None:
        _put(sb, "lock-check.json", state)
    lines = _offsite_verdict(sb)
    assert _says(lines, kind, fragment)
    assert _alerts(lines) == alerts


@needs_tools
@pytest.mark.parametrize(
    ("synced", "kind", "fragment", "alerts"),
    [
        ({"minutes": 20}, "ok:", "RAW synced 20 min ago", []),
        ({"hours": 4}, "warning", "the RAW sync has not run for 4 h", []),
        (
            {"hours": 13},
            "PROBLEM",
            "last copied off the server 13 h ago",
            ["raw.sync SEV2 hace 13 horas que no se copian fuera del servidor los datos de los partidos"],
        ),
    ],
)
def test_the_raw_sync_must_have_run_in_the_last_hours(
    sb: Sandbox, synced: dict, kind: str, fragment: str, alerts: list[str]
) -> None:
    _raw(sb, synced, {"hours": 2})
    lines = _offsite_verdict(sb)
    assert _says(lines, kind, fragment)
    assert _alerts(lines, "raw.") == alerts


@needs_tools
@pytest.mark.parametrize(
    ("full", "kind", "fragment", "alerts"),
    [
        ({"hours": 5}, "ok:", "full RAW pass 5 h ago", []),
        ({"hours": 40}, "warning", "the last full RAW pass was 40 h ago", []),
        (
            {"days": 6},
            "PROBLEM",
            "the last full RAW pass was 6 days ago",
            ["raw.full SEV2 hace 6 días que no se repasa entera la copia de fuera del servidor de los datos de los partidos"],
        ),
        (None, "warning", "no full RAW pass has finished yet", []),
    ],
)
def test_the_daily_full_raw_pass_is_watched_because_the_hourly_one_does_not_look_everywhere(
    sb: Sandbox, full: dict | None, kind: str, fragment: str, alerts: list[str]
) -> None:
    _raw(sb, {"minutes": 10}, full)
    lines = _offsite_verdict(sb)
    assert _says(lines, kind, fragment)
    assert _alerts(lines, "raw.") == alerts


@needs_tools
def test_empty_raw_files_of_the_last_week_are_a_warning_and_none_is_silent(sb: Sandbox) -> None:
    _raw(sb, {"minutes": 10}, {"hours": 2}, empty=2)
    assert _says(_offsite_verdict(sb), "warning", "2 empty file(s) written to the RAW store")
    _raw(sb, {"minutes": 10}, {"hours": 2}, empty=0)
    assert not any("empty file" in ln for ln in _offsite_verdict(sb))


@needs_tools
def test_no_bucket_configured_is_a_warning_and_an_alert_not_silence(sb: Sandbox) -> None:
    """H-BAK-02 (SEG-005): with no off-server copy every dump lives on one disk; the monitor used to say "ok" about it."""
    sb.set_env(BACKUP_RCLONE_REMOTE=None, RAW_RCLONE_REMOTE=None)
    verdict = _offsite_verdict(sb)
    assert any("NO off-server copy is configured" in line for line in verdict), verdict
    assert [a.split(" ", 2)[:2] for a in _alerts(verdict)] == [["backup.offsite", "SEV2"]], verdict


@needs_tools
def test_a_healthy_bucket_raises_no_alert_at_all(sb: Sandbox) -> None:
    """The alerts of this block close by silence: a pass that raises nothing is what tells alerts_lib.sh 'recuperado'."""
    _dump(sb, {"hours": 2})
    _put(sb, "lock-check.json", {"passed": True, "checked_at": _ago(days=1)})
    _raw(sb, {"minutes": 10}, {"hours": 2})
    assert _alerts(_offsite_verdict(sb)) == []


# ---- what visitors got: server errors in the last five minutes, and a deploy that just ran ------------------------------
# A deploy (or a rollback) recreates the API: Caddy answers 502 for those seconds and they stay in the count of the last five minutes for the next
# five. Rehearsed on Staging on 26 Oct 2026: a rollback and a deploy within five minutes left 49 server errors, a SEV2 alert and an incident in the
# register after a deploy that had worked. Block 11 of healthcheck.sh runs for real over a Caddy log.


def _errors_verdict(
    sb: Sandbox, errors: int, deploy_ago: float | None, rollback: bool = False, torn: str = ""
) -> list[str]:
    text = SCRIPT.read_text(encoding="utf-8")
    block = text[text.index("# 11. What visitors got") : text.index("# 12. Disk forecast")]
    access = sb.data / "caddy" / "data" / "access.log"
    access.parent.mkdir(parents=True, exist_ok=True)
    now = time.time()
    rows = [{"ts": now - 30, "status": 502, "request": {"uri": "/api/v1/matches"}}] * errors
    rows += [{"ts": now - 20, "status": 200, "request": {"uri": "/"}}] * 30
    rows += [
        {"ts": now - 900, "status": 502, "request": {"uri": "/api/v1/old"}}
    ] * 40  # outside the window: never counted
    access.write_text(torn + "\n".join(json.dumps(r) for r in rows) + "\n")
    sb.state.mkdir(parents=True, exist_ok=True)
    deploys = sb.state / "deploys.log"
    deploys.unlink(missing_ok=True)
    if deploy_ago is not None:
        when = _ago(seconds=deploy_ago)
        deploys.write_text(
            f"{when}\told\tweb\t-\t-\trollback\n" if rollback else f"{when}\tnew\tweb\told\tweb\n"
        )
    harness = (
        f"set -Euo pipefail\n. {BIN / 'lib.sh'}\n. {BIN / 'alerts_checks.sh'}\n"
        'say() { echo "ok:      $*"; }\nproblem() { echo "PROBLEM: $*"; }\nwarning() { echo "warning: $*"; }\n'
        'alert_set() { echo "ALERT:   $1 $2 $3"; }\nalerts_hold() { echo "HOLD:    $*"; }\n' + block
    )
    result = subprocess.run(
        ["bash", "-c", harness],
        env=sb.env(),
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.splitlines()


@needs_tools
@pytest.mark.parametrize("torn", ["\0" * 700, '{"ts": 1798579981.06, "sta' + "\0" * 40 + "\n"])
def test_a_line_that_a_power_cut_broke_does_not_hide_the_errors_after_it(sb: Sandbox, torn: str) -> None:
    """OPS-045: jq stopped at it, and the count was 0 for as long as the line was among the last 20,000."""
    lines = _errors_verdict(sb, 26, None, torn=torn)
    assert any("la página dio 2" in line for line in lines), lines


ALERT_25 = "ALERT:   web.errors5xx SEV2 la página dio 25 errores en 5 minutos"
ALERT_60 = "ALERT:   web.errors5xx SEV2 la página dio 60 errores en 5 minutos"
GRACE = "(a deploy or a rollback finished in the last few minutes)"


@needs_tools
@pytest.mark.parametrize(
    ("errors", "deploy_ago", "rollback", "expected"),
    [
        (5, None, False, ["ok:      ok   5 server errors in 5 min"]),
        (
            25,
            None,
            False,
            ["warning: 25 server errors (5xx) in 5 min", ALERT_25],
        ),
        (60, None, False, ["PROBLEM: 60 server errors (5xx) in 5 min", ALERT_60]),
        # a deploy finished a minute ago: the 502 of its seconds are in the count - no problem, no alert, an open one stays as it is
        (
            60,
            60,
            False,
            [f"warning: 60 server errors (5xx) in 5 min {GRACE}", "HOLD:    web.errors5xx"],
        ),
        (
            25,
            60,
            False,
            [f"warning: 25 server errors (5xx) in 5 min {GRACE}", "HOLD:    web.errors5xx"],
        ),
        (5, 60, False, ["ok:      ok   5 server errors in 5 min"]),
        # a rollback writes its line right after starting the containers, and the API still needs its seconds
        (
            60,
            100,
            True,
            [f"warning: 60 server errors (5xx) in 5 min {GRACE}", "HOLD:    web.errors5xx"],
        ),
        # the window is over: the count is judged as always
        (60, 400, False, ["PROBLEM: 60 server errors (5xx) in 5 min", ALERT_60]),
    ],
    ids=[
        "calm",
        "25-errors",
        "60-errors",
        "60-errors-after-a-deploy",
        "25-errors-after-a-deploy",
        "calm-after-a-deploy",
        "60-errors-after-a-rollback",
        "60-errors-long-after-a-deploy",
    ],
)
def test_the_502_of_a_deploy_are_not_a_problem_but_the_same_errors_later_are(
    sb: Sandbox, errors: int, deploy_ago: float | None, rollback: bool, expected: list[str]
) -> None:
    assert _errors_verdict(sb, errors, deploy_ago, rollback) == expected


# ---- the disk -----------------------------------------------------------------------------------------------------------------
# SEG-024: a restore test holds the whole database once more for about an hour. Every deploy has one, and on 22 Dec 2026 the owner got three alarms (one "the disk is at
# 80 %", two "it reaches 90 % in 8 days") about a disk that was at half.

GB = 1024 * 1024
SIZE = 200 * GB


def _storage_report(state: Path, *, database: float, a_day: float, raw_a_day: float = 0.07, days: int = 20, emptied: tuple[int, float] = (0, 0)) -> None:
    """What bin/storage-report.sh keeps: a line a day, up to today, of a database that grows `a_day` GB (the first ones, of before the two weeks that count, at another pace)
    and that so many days ago gave some GB back (`emptied`)."""
    lines = []
    for ago in range(days, -1, -1):
        size = database - a_day * ago + (emptied[1] if ago >= emptied[0] else 0) if ago <= 14 else 1
        lines.append(json.dumps({"date": (datetime.now(UTC) - timedelta(days=ago)).strftime("%Y-%m-%d"), "used_bytes": 1, "db_bytes": int(size * GB * 1024),
                                 "raw_bytes": int((8 - raw_a_day * ago) * GB * 1024)}))
    (state / "storage").mkdir(parents=True, exist_ok=True)
    (state / "storage" / "history.jsonl").write_text("\n".join([*lines[:-1], '{"date":"2026-', lines[-1]]) + "\n")


def _disk_verdict(sb: Sandbox, tmp_path: Path, *, used: int, restoring: int = 0, box: str = "predigol-restore-test", history: list[int] | None = None,
                  database: int | None = None) -> list[str]:
    """Sections 5 and 12 of healthcheck.sh, with a disk of 200 GB that has `used` GB taken, `restoring` of them by a restore test, and a database of `database` GB (None: it
    does not answer)."""
    percent = -(-used * 100 // 200)
    stubs = tmp_path / "disk-stubs"
    stubs.mkdir(exist_ok=True)
    (stubs / "df").write_text(
        f"#!/usr/bin/env bash\necho 'Filesystem 1024-blocks Used Available Capacity Mounted on'\necho '/dev/sda1 {SIZE} {used * GB} {SIZE - used * GB} {percent}% /'\n")
    (stubs / "du").write_text(f"#!/usr/bin/env bash\n[[ \"$*\" == '-skx /volumes/restoring' ]] && echo '{restoring * GB}\t/volumes/restoring'\n")
    (stubs / "docker").write_text(
        f'#!/usr/bin/env bash\nif [[ {restoring} -gt 0 && "$1" == inspect && "${{!#}}" == {box} ]]; then echo /volumes/restoring\n'
        f'elif [[ "$*" == *pg_database_size* && -n "{database or ""}" ]]; then echo {(database or 0) * GB * 1024}; else echo "no such object" >&2; exit 1; fi\n')
    for stub in stubs.iterdir():
        stub.chmod(0o755)
    sb.state.mkdir(parents=True, exist_ok=True)
    kept = sb.state / "disk.history"
    if history is not None:
        days = [(datetime.now(UTC) - timedelta(days=len(history) - i)).strftime("%Y-%m-%d") for i in range(len(history))]
        kept.write_text("".join(f"{day} {gb * GB}\n" for day, gb in zip(days, history, strict=True)))
    text = SCRIPT.read_text(encoding="utf-8")
    block = (text[text.index("# 5. Disk.") : text.index("# 6. Backups: a dump younger")]
             + text[text.index("# 12. Disk forecast") : text.index("# 13. What the plan of section 20 adds")])
    harness = (
        f"set -Euo pipefail\n. {BIN / 'lib.sh'}\n"
        'say() { echo "ok:      $*"; }\nproblem() { echo "PROBLEM: $*"; }\nwarning() { echo "warning: $*"; }\n'
        'alert_set() { echo "ALERT:   $1 $2 $3"; }\n' + block
    )
    env = sb.env()
    env["PATH"] = f"{stubs}:{env['PATH']}"
    result = subprocess.run(["bash", "-c", harness], env=env, capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout.splitlines()


@needs_tools
@pytest.mark.parametrize("box", ["predigol-restore-test", "predigol-pitr-test"])
def test_a_restore_test_in_progress_is_not_a_full_disk_nor_a_disk_that_grows(sb: Sandbox, tmp_path: Path, box: str) -> None:
    lines = _disk_verdict(sb, tmp_path, used=165, restoring=57, box=box, history=[101, 102, 103, 104, 105, 106, 107])
    assert _alerts(lines) == []
    assert _says(lines, "ok:", "disk 83% (54% without the restore test that is running)")
    assert (sb.state / "disk.history").read_text().splitlines()[-1].endswith(f" {108 * GB}"), "nor does the day's sample carry it"


@needs_tools
def test_without_a_restore_test_the_same_disk_is_told(sb: Sandbox, tmp_path: Path) -> None:
    lines = _disk_verdict(sb, tmp_path, used=165, history=[101, 102, 103, 104, 105, 106, 107])
    assert _alerts(lines) == ["disk.usage SEV2 el disco del servidor va por el 83 %", "disk.forecast SEV2 a este ritmo, el disco del servidor llega al 90 % en unos 1 días (crece 9362 MB al día)"]


@needs_tools
@pytest.mark.parametrize("restoring", [0, 57])
def test_the_day_a_restore_test_does_not_fit_comes_before_the_disk_is_full_and_is_told(sb: Sandbox, tmp_path: Path, restoring: int) -> None:
    """OPS-034: at 65 % of the disk no release with a copy of its own could go out, and the forecast only looked at the 90 %, a month later."""
    pace = [101, 102, 103, 104, 105, 106, 107]  # 108 today: a GB a day, and 92 free. Without the storage report, all of it is the database
    lines = _disk_verdict(sb, tmp_path, used=108 + restoring, restoring=restoring, history=pace, database=80)
    assert _alerts(lines) == ["disk.forecast SEV2 el disco del servidor se queda corto: en unos 4 días ya no se podrán probar las copias de seguridad, y sin esa prueba no sale ningún cambio grande"]
    assert _says(lines, "warning", "no room for a restore test in about 4 days")
    lines = _disk_verdict(sb, tmp_path, used=108 + restoring, restoring=restoring, history=pace, database=95)
    assert _alerts(lines) == ["disk.forecast SEV2 el disco del servidor se quedó corto: ya no se pueden probar las copias de seguridad, y sin esa prueba no sale ningún cambio grande"]
    lines = _disk_verdict(sb, tmp_path, used=108 + restoring, restoring=restoring, history=pace, database=56)
    assert _alerts(lines) == [] and _says(lines, "warning", "no room for a restore test in about 16 days")
    _storage_report(sb.state, database=10, a_day=0)
    lines = _disk_verdict(sb, tmp_path, used=108 + restoring, restoring=restoring, history=pace, database=10)
    assert _alerts(lines) == [] and _says(lines, "ok:", "disk at 90% in about 72 days"), "the one that comes first"


@needs_tools
def test_what_a_restore_test_needs_grows_with_the_database_and_its_room_goes_twice_as_fast(sb: Sandbox, tmp_path: Path) -> None:
    """OPS-041: on 28 Dec 2026 the forecast said 70 days: it divided the room by what the disk grew that week, and the test needs more every day too."""
    flat = [98, 98, 98, 98, 99, 99, 99]  # two old copies went away that week: the disk alone says nothing, or little
    _storage_report(sb.state, database=58, a_day=0.4)
    lines = _disk_verdict(sb, tmp_path, used=100, history=flat, database=58)  # 100 free, 61 needed: 39 of room, and 0.87 less every day
    assert _alerts(lines) == [] and _says(lines, "ok:", "no room for a restore test in about 44 days")
    lines = _disk_verdict(sb, tmp_path, used=128, history=[129, 130, 131, 131, 130, 129, 129], database=58)
    assert _alerts(lines) == ["disk.forecast SEV2 el disco del servidor se queda corto: en unos 12 días ya no se podrán probar las copias de seguridad, y sin esa prueba no sale ningún cambio grande"], (
        "a week in which the disk went down is told all the same")
    for month_emptied in ((1, 7.3), (9, 3.1)):
        _storage_report(sb.state, database=58, a_day=0.4, emptied=month_emptied)
        lines = _disk_verdict(sb, tmp_path, used=100, history=flat, database=58)
        assert _says(lines, "ok:", "no room for a restore test in about 44 days"), "the night a month of prices is emptied (OPS-042) is not its pace"
    _storage_report(sb.state, database=58, a_day=0.4, days=5)
    lines = _disk_verdict(sb, tmp_path, used=128, history=[121, 122, 123, 124, 125, 126, 127], database=58)
    assert _says(lines, "warning", "no room for a restore test in about 5 days"), "five days of report are not a pace: twice what the disk grows"
    _storage_report(sb.state, database=58, a_day=-0.1, raw_a_day=0)
    lines = _disk_verdict(sb, tmp_path, used=128, history=[129, 130, 131, 131, 130, 129, 129], database=58)
    assert lines == ["ok:      ok   disk 64%"], "nothing grows: there is no day to tell"


@needs_tools
def test_a_disk_that_is_close_to_full_wakes_the_owner_up_whoever_fills_it(sb: Sandbox, tmp_path: Path) -> None:
    lines = _disk_verdict(sb, tmp_path, used=182, restoring=57)
    assert _alerts(lines) == ["disk.usage SEV1 el disco del servidor está casi lleno: queda el 9 %"]
    lines = _disk_verdict(sb, tmp_path, used=186, restoring=57)
    assert _says(lines, "PROBLEM", "disk 93% used (65% without the restore test that is running)")


@needs_tools
@pytest.mark.parametrize(("state", "says"), [("running", "ok:      ok   media running"), ("exited", "warning: media: exited (the pages"), ("", "warning: media: missing (the pages")])
def test_the_container_of_the_images_is_a_warning_and_wakes_nobody_up(sb: Sandbox, tmp_path: Path, state: str, says: str) -> None:
    stubs = tmp_path / "media-stubs"
    stubs.mkdir()
    (stubs / "docker").write_text(f'#!/usr/bin/env bash\n[[ "${{!#}}" == predigol-media && -n "{state}" ]] && echo "{state}" || exit 1\n')
    (stubs / "docker").chmod(0o755)
    text = SCRIPT.read_text(encoding="utf-8")
    harness = (
        f"set -Euo pipefail\n. {BIN / 'lib.sh'}\n"
        'say() { echo "ok:      $*"; }\nwarning() { echo "warning: $*"; }\nproblem() { echo "PROBLEM: $*"; }\nalert_unless_deploy() { echo "ALERT:   $1 $2 $3"; }\n'
        + text[text.index("# 1b. The container of the images") : text.index("# 2. Through the front door")]
    )
    env = sb.env()
    env["PATH"] = f"{stubs}:{env['PATH']}"
    result = subprocess.run(["bash", "-c", harness], env=env, capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(says) and result.stdout.count("\n") == 1
