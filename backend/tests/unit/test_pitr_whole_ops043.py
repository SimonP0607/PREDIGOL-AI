"""OPS-043 - the continuous copy, whole or not (deploy/vps/bin/pitr.sh whole, mark; restore and recover by a name; the monitor's question).

With its queue full pgBackRest drops the segments it holds and answers that they are archived. Rehearsed on 28-dec-2026 with the real programs and a store that was
stopped: PostgreSQL said that all was archived, `pgbackrest check` passed, and 7 of 26 segments were not there. The monitor called it well. And a moment with a name could
only be reached until the next copy: by the name alone pgBackRest starts from the latest one ("recovery ended before configured recovery target was reached").
"""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present
from tests.unit.test_vps_pitr import PG, RESTORE, _pgbackrest_calls

pytestmark = pytest.mark.skipif(
    not tools_present(), reason="bash, jq, flock and sha256sum are needed"
)

COPY = "20261227-033431F_20261228-033142D"
FROM = "00000001000000A6000000FD"  # the last but two of its "log": the way goes on in the next one
FOLDER = "archive/predigol/16-1/"


def _segments(first: str, count: int) -> list[str]:
    n = int(first[8:16], 16) * 256 + int(first[16:], 16)
    return [f"{first[:8]}{(n + i) // 256:08X}{(n + i) % 256:08X}" for i in range(count)]


def _repo(segments: list[str]) -> dict[str, list[str]]:
    folders: dict[str, list[str]] = {}
    for wal in segments:
        folders.setdefault(FOLDER + wal[:16], []).append(f"{wal}-{'0' * 40}.zst")
    return folders


def _server(
    sb: Sandbox,
    *,
    kept: list[str] | None,
    last: str = "",
    moment: str = "",
    start: str = FROM,
    **more: object,
) -> None:
    """A live database and its repository: the segments that are there (None: it does not answer), the last one PostgreSQL calls archived and where the moment falls."""
    pitr: dict = {
        "stanza": True,
        "archive": [{"id": "16-1", "database": {"id": 1}}],
        "backups": [
            {
                "label": "20261227-033431F",
                "type": "full",
                "error": False,
                "database": {"id": 1},
                "archive": {"start": "00000001000000A300000001"},
            },
            {
                "label": COPY,
                "type": "diff",
                "error": False,
                "database": {"id": 1},
                "archive": {"start": start},
            },
        ],
    }
    if kept is not None:
        pitr["repo"] = _repo(kept)
    answers = [["last_archived_wal", last], ["pg_create_restore_point", moment]]
    sb.set_docker(pg=PG, pitr=pitr, answers=answers, **more)


def _tested(sb: Sandbox, days: float = 5, passed: bool | None = True) -> None:
    sb.state.mkdir(parents=True, exist_ok=True)
    at = (datetime.now(UTC) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    (sb.state / "pitr-test.json").write_text(json.dumps({"tested_at": at, "passed": passed}))


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    box.set_env(PITR_S3_BUCKET="bucket", PITR_S3_PATH="/pitr", PITR_MARK_SECS="0")
    return box


# ---- whole -----------------------------------------------------------------------------------------------------------------


def test_every_segment_is_there_and_the_way_goes_on_in_the_next_folder(sb: Sandbox) -> None:
    way = _segments(FROM, 6)
    assert way[-1] == "00000001000000A700000002"
    _server(
        sb, kept=[*_segments("00000001000000A6000000F0", 13), *way], last=way[-1]
    )  # (and older ones, which nobody counts)
    result = sb.run("pitr.sh", "whole")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"everything from the copy {COPY} to {way[-1]} is there (6 segments)" in result.stdout


@pytest.mark.parametrize("gone", [0, 2, 3, 5])
def test_one_that_was_dropped_is_a_hole_wherever_it_is(sb: Sandbox, gone: int) -> None:
    way = _segments(FROM, 6)
    _server(sb, kept=[wal for i, wal in enumerate(way) if i != gone], last=way[-1])
    result = sb.run("pitr.sh", "whole")
    assert (
        result.returncode == 1
        and f"a HOLE - 5 of the 6 segments from the copy {COPY}" in result.stdout
    )


def test_a_whole_folder_that_is_missing_is_a_hole_too(sb: Sandbox) -> None:
    way = _segments(FROM, 6)
    _server(sb, kept=[wal for wal in way if wal[:16].endswith("A6")], last=way[-1])
    assert "a HOLE - 3 of the 6" in sb.run("pitr.sh", "whole").stdout


def test_a_repository_that_does_not_answer_has_no_hole_that_anybody_has_seen(sb: Sandbox) -> None:
    _server(sb, kept=None, last=_segments(FROM, 6)[-1])
    result = sb.run("pitr.sh", "whole")
    assert (
        result.returncode == 4
        and "does not answer" in result.stdout
        and "HOLE" not in result.stdout
    )
    sb.set_docker(
        pg=PG, pitr={}, answers=[["last_archived_wal", FROM]]
    )  # nor one with no copy in it
    assert sb.run("pitr.sh", "whole").returncode == 4


def test_nor_when_it_answers_for_one_folder_and_not_for_the_other(sb: Sandbox) -> None:
    way = _segments(FROM, 6)
    _server(sb, kept=way, last=way[-1])
    state = sb.docker()
    state["pitr"]["repo_fails"] = [FOLDER + way[0][:16]]
    sb.set_docker(**state)
    result = sb.run("pitr.sh", "whole")
    assert result.returncode == 4 and "HOLE" not in result.stdout, result.stdout


def test_names_of_digits_alone_are_compared_as_names(sb: Sandbox) -> None:
    """As numbers, 000000100000010000000001 and the ones that follow it are the same number."""
    start = "000000100000010000000001"
    way = _segments(start, 5)
    assert all(wal.isdigit() for wal in way)
    _server(
        sb,
        kept=[way[0], *way[2:], *_segments("000000100000010000000006", 3)],
        last=way[-1],
        start=start,
    )
    assert "a HOLE - 4 of the 5" in sb.run("pitr.sh", "whole").stdout
    _server(sb, kept=[*way, *_segments("000000100000010000000006", 3)], last=way[-1], start=start)
    assert sb.run("pitr.sh", "whole").returncode == 0


def test_right_after_a_copy_the_last_one_archived_may_be_older_than_it(sb: Sandbox) -> None:
    _server(sb, kept=[FROM], last="00000001000000A5000000F0")
    assert sb.run("pitr.sh", "whole").returncode == 0


# ---- a moment with a name --------------------------------------------------------------------------------------------------


def _moments(sb: Sandbox) -> list[dict]:
    path = sb.state / "pitr-moments.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_a_moment_is_said_to_be_safe_when_everything_up_to_it_was_seen(sb: Sandbox) -> None:
    way = _segments(FROM, 6)
    _tested(sb)
    _server(sb, kept=way, moment=way[-1])
    result = sb.run("pitr.sh", "mark", "before-0214")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"before-0214 is off this server: the copy {COPY} and everything up to {way[-1]} (6 segments)"
        in result.stdout
    )
    state = sb.docker()
    assert state["asked_sql"] == ["SELECT pg_walfile_name(pg_create_restore_point('before-0214'))"]
    assert state["pitr"]["calls"] == ["info", "check", "repo-ls", "repo-ls"], (
        "the segment in use is closed and sent before anybody looks"
    )
    [moment] = _moments(sb)
    assert (moment["name"], moment["set"], moment["wal"]) == ("before-0214", COPY, way[-1])


@pytest.mark.parametrize(
    ("days", "passed", "missing", "more", "why"),
    [
        (46, True, None, {}, "no restore of the continuous copy has passed in 45 days"),
        (5, False, None, {}, "no restore of the continuous copy has passed in 45 days"),
        (
            5,
            None,
            None,
            {},
            "no restore of the continuous copy has passed in 45 days",
        ),  # (skipped: it did not fit)
        (5, True, 3, {}, "the repository has 5 of the 6 segments"),
        (
            5,
            True,
            None,
            {"pitr_check_fails": True},
            "the journal does not reach the repository: ERROR: [082]",
        ),
    ],
)
def test_with_any_doubt_it_says_no_and_writes_nothing_down(
    sb: Sandbox, days: float, passed: bool | None, missing: int | None, more: dict, why: str
) -> None:
    way = _segments(FROM, 6)
    _tested(sb, days, passed)
    _server(sb, kept=[wal for i, wal in enumerate(way) if i != missing], moment=way[-1], **more)
    result = sb.run("pitr.sh", "mark", "before-0214")
    assert result.returncode == 1 and why in result.stdout, result.stdout + result.stderr
    assert _moments(sb) == []


def test_without_a_copy_or_on_another_timeline_there_is_nowhere_to_start_from(sb: Sandbox) -> None:
    _tested(sb)
    sb.set_docker(pg=PG, pitr={"stanza": True}, answers=[["pg_create_restore_point", FROM]])
    result = sb.run("pitr.sh", "mark", "x")
    assert result.returncode == 1 and "does not say which copy to start from" in result.stdout
    _server(sb, kept=[FROM], moment="00000002000000A6000000FE")
    result = sb.run("pitr.sh", "mark", "x")
    assert result.returncode == 1 and "does not follow from the copy" in result.stdout


@pytest.mark.parametrize(
    "name", ["", "x'); DROP TABLE auth.users; --", "with a space", "a" * 61, "ñ"]
)
def test_a_name_that_is_not_a_plain_word_never_reaches_the_database(sb: Sandbox, name: str) -> None:
    _tested(sb)
    _server(sb, kept=[FROM], moment=FROM)
    result = sb.run("pitr.sh", "mark", name)
    assert result.returncode == 2 and "usage: pitr.sh mark" in result.stderr
    assert "asked_sql" not in sb.docker()


# ---- going back to it ------------------------------------------------------------------------------------------------------


def _wrote(sb: Sandbox, *moments: tuple[str, str]) -> None:
    sb.state.mkdir(parents=True, exist_ok=True)
    (sb.state / "pitr-moments.jsonl").write_text(
        "".join(json.dumps({"name": n, "set": s}) + "\n" for n, s in moments)
    )


def test_a_named_moment_starts_from_the_copy_it_follows_from(sb: Sandbox) -> None:
    sb.set_docker(pg=PG)
    _wrote(
        sb,
        ("before-0214", "20261220-033000F"),
        ("another", "20261221-033000D"),
        ("before-0214", COPY),
    )
    result = sb.run("pitr.sh", "restore", "--name", "before-0214")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _pgbackrest_calls(sb) == [
        [*RESTORE, "--type=name", "--target=before-0214", f"--set={COPY}"]
    ], "the last time that it was marked"


def test_the_recovery_of_the_server_does_too(sb: Sandbox) -> None:
    sb.set_docker(
        pg=PG, pgbackrest_fails=True
    )  # (it stops there: what matters is what it was asked)
    _wrote(sb, ("before-0214", COPY))
    sb.run("pitr.sh", "recover", "--confirm", "--name", "before-0214")
    assert _pgbackrest_calls(sb) == [
        [
            *RESTORE[:2],
            "--type=name",
            "--target=before-0214",
            f"--set={COPY}",
            "--target-action=promote",
        ]
    ]


def test_a_recovery_that_does_not_fit_is_not_begun(sb: Sandbox) -> None:
    """The folder of the database that is here stays, moved aside: the new one needs its room besides. It stopped the site first and found out later."""
    pgdata = sb.data / "pgdata"
    pgdata.mkdir(parents=True)
    (pgdata / "PG_VERSION").write_text("16\n")
    sb.set_docker(pg=PG, database_bytes=10**17)
    result = sb.run("pitr.sh", "recover", "--confirm", "--time", "2026-12-28 07:00:00+00")
    assert result.returncode == 1 and "GB needed: nothing was touched" in result.stdout, (
        result.stdout + result.stderr
    )
    assert (pgdata / "PG_VERSION").exists() and not list(sb.data.glob("pgdata.before-recover-*"))
    assert sb.docker()["pg"]["status"] == "running" and "runs" not in sb.docker()


# ---- the monitor -----------------------------------------------------------------------------------------------------------

HEALTH = (BIN / "healthcheck.sh").read_text(encoding="utf-8")
BLOCK = HEALTH[
    HEALTH.index('  arch="$(psql_q ') : HEALTH.index(
        '  if [[ -r "$STATE/pitr-backup.json" ]]; then'
    )
]


def _monitor(
    tmp_path: Path,
    whole: int,
    *,
    failed_since: str = "failed",
    stats: str = "100 false",
    deploying: int = 0,
    copy: str = COPY,
) -> list[str]:
    """The very lines of healthcheck.sh about the journal, with a pitr.sh that answers `whole`, and what PostgreSQL says of its archive."""
    kit = tmp_path / "kit" / "bin"
    kit.mkdir(parents=True, exist_ok=True)
    (kit / "pitr.sh").write_text(
        f'#!/usr/bin/env bash\necho "asked $*" >> {tmp_path}/said\nexit {whole}\n'
    )
    (kit / "pitr.sh").chmod(0o755)
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    (state / "pitr-info.json").write_text(
        json.dumps(
            [
                {
                    "backup": [
                        {"label": "older"},
                        {"label": copy, "timestamp": {"start": 1766892702, "stop": 1766893152}},
                    ]
                }
            ]
        )
    )
    said = tmp_path / "said"
    said.write_text("")
    harness = (
        f"set -Euo pipefail\nKIT={tmp_path}/kit; STATE={state}; DEPLOYING={deploying}\n"
        f'say() {{ echo "$*" >> {said}; }}; problem() {{ echo "PROBLEM $*" >> {said}; }}; warning() {{ echo "warning $*" >> {said}; }}\n'
        f'alert_set() {{ echo "ALERT $1 $2 $3" >> {said}; }}; systemctl() {{ echo "systemctl $*" >> {said}; }}\n'
        f'psql_q() {{ case "$1" in *"last_failed_time >= to_timestamp(1766892702)"*"stats_reset >= to_timestamp(1766892702)"*) echo "{failed_since}" ;; *) echo "{stats}" ;; esac; }}\n'
    )
    done = subprocess.run(
        ["bash", "-c", harness + BLOCK], capture_output=True, text=True, timeout=30, check=False
    )
    assert done.returncode == 0 and not done.stderr, done.stderr
    return said.read_text().splitlines()


def test_the_monitor_sees_the_hole_that_postgresql_does_not_and_starts_one_new_copy(
    tmp_path: Path,
) -> None:
    first = _monitor(tmp_path, 1)
    assert "ok   WAL archived 100s ago" in first, "what it went by until now"
    assert [line for line in first if line.startswith("ALERT")] == [
        "ALERT pitr.wal SEV1 la copia continua falló tanto rato que le falta un trozo; ya empezó una nueva, que lo arregla"
    ]
    assert first[-1] == "systemctl start --no-block predigol-pitr.service"
    second = _monitor(tmp_path, 1)
    assert any(line.startswith("ALERT pitr.wal SEV1") for line in second), (
        "it stays open until the new copy is there"
    )
    assert not any("systemctl" in line for line in second), (
        "and a copy that fails is not started again every five minutes"
    )
    assert _monitor(tmp_path, 1, copy="the-next-one")[-1].startswith("systemctl start"), (
        "another hole, after another copy"
    )


def test_whole_again_or_no_answer_raise_nothing(tmp_path: Path) -> None:
    assert f"ok   the continuous copy has everything since {COPY}" in _monitor(tmp_path, 0)
    blind = _monitor(tmp_path, 4)
    assert any(line.startswith("warning the continuous copy: no way to see now") for line in blind)
    assert not any(line.startswith(("ALERT", "PROBLEM", "systemctl")) for line in blind)


@pytest.mark.parametrize("quiet", [{"failed_since": ""}, {"deploying": 1}])
def test_the_repository_is_not_asked_when_nothing_failed_since_the_newest_copy(
    tmp_path: Path, quiet: dict
) -> None:
    said = _monitor(tmp_path, 1, **quiet)
    assert not any(line.startswith("asked") or "HOLE" in line for line in said)


def test_after_a_power_cut_postgresql_forgets_what_failed_and_the_repository_is_asked_until_it_answers(tmp_path: Path) -> None:
    """OPS-045: its counters start again from nothing. A hole of before the cut would be there and nobody would look for it."""
    cut = "reset 1766979379"
    assert any("HOLE" in line for line in _monitor(tmp_path, 1, failed_since=cut))
    assert "asked whole" in _monitor(tmp_path, 4, failed_since=cut), "no answer: it is asked again"
    assert f"ok   the continuous copy has everything since {COPY}" in _monitor(tmp_path, 0, failed_since=cut)
    assert not any(line.startswith("asked") for line in _monitor(tmp_path, 1, failed_since=cut)), "all was there: once is enough"
    assert "asked whole" in _monitor(tmp_path, 0, failed_since="reset 1766990000"), "until the next cut"
    assert "asked whole" in _monitor(tmp_path, 0), "or until something fails"


def test_while_it_is_still_failing_the_alert_is_the_one_that_says_so(tmp_path: Path) -> None:
    said = _monitor(tmp_path, 1, stats="4000 true")
    assert [line for line in said if line.startswith("ALERT")] == [
        "ALERT pitr.wal SEV1 la copia continua está fallando: si algo se rompe ahora, se pierde lo que pase desde este momento"
    ]
    assert not any(line.startswith(("asked", "systemctl")) for line in said)
