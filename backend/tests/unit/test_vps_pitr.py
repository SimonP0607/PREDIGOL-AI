"""bin/pitr.sh restore: a throwaway server at a chosen minute. It must wait for - and tell the owner about - ITS container
(predigol-pitr-restore), not the one `pitr test` uses."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import Sandbox, tools_present

pytestmark = pytest.mark.skipif(
    not tools_present(), reason="bash, jq, flock and sha256sum are needed"
)

PG = {"status": "running", "health": "healthy", "image": "predigol-postgres:stand-in"}
RESTORE = ["--stanza=predigol", "restore", "--archive-mode=off", "--target-action=promote"]


def _pgbackrest_calls(sb: Sandbox) -> list[list[str]]:
    """What pgbackrest was asked inside the throwaway container: the script `docker run` was given, run for real with recorders."""
    log = sb.root / "pgbackrest-argv.log"
    return [json.loads(ln) for ln in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    box.set_env(PITR_S3_BUCKET="bucket", PITR_S3_PATH="/pitr")
    box.set_docker(pg=PG)
    return box


def test_restore_starts_its_own_container_and_waits_for_that_one(sb: Sandbox) -> None:
    result = sb.run("pitr.sh", "restore", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 0, result.stdout + result.stderr
    state = sb.docker()
    assert list(state["boxes"]) == ["predigol-pitr-restore"], "not the container of `pitr test`"
    run = state["runs"][0]
    assert run[run.index("--name") + 1] == "predigol-pitr-restore"
    assert "127.0.0.1:55432:5432" in run
    assert "predigol-pitr-restore-data:/var/lib/postgresql/data" in " ".join(run)
    assert run[-3:] == ["sh", "--type=time", "--target=2026-10-25 12:00:00+00"], (
        "the options are arguments of the inner shell, not words of its script"
    )
    assert "docker exec -it -u postgres predigol-pitr-restore psql" in result.stdout
    assert (
        "docker rm -f predigol-pitr-restore && docker volume rm predigol-pitr-restore-data"
        in result.stdout
    )


def test_a_time_target_has_a_space_in_it_and_reaches_pgbackrest_as_one_argument(
    sb: Sandbox,
) -> None:
    """Pasted into the container's script it became two words, and pgbackrest answered "command does not allow parameters"."""
    result = sb.run("pitr.sh", "restore", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _pgbackrest_calls(sb) == [[*RESTORE, "--type=time", "--target=2026-10-25 12:00:00+00"]]


def test_restore_to_a_named_restore_point(sb: Sandbox) -> None:
    result = sb.run("pitr.sh", "restore", "--name", "before-the-mistake")
    assert result.returncode == 0, result.stdout + result.stderr
    assert _pgbackrest_calls(sb) == [[*RESTORE, "--type=name", "--target=before-the-mistake"]]


def test_a_restore_that_dies_names_the_container_to_read_the_log_of(sb: Sandbox) -> None:
    sb.set_docker(pg=PG, throwaway_crashes=True)
    result = sb.run("pitr.sh", "restore", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 1
    assert "restore did not finish: docker logs predigol-pitr-restore" in result.stdout


def test_restore_without_a_target_prints_the_usage(sb: Sandbox) -> None:
    result = sb.run("pitr.sh", "restore")
    assert result.returncode == 2 and "usage: pitr.sh restore" in result.stderr
    assert "runs" not in sb.docker()


def test_without_a_bucket_pitr_is_not_configured(sb: Sandbox) -> None:
    sb.set_env(PITR_S3_BUCKET="")
    result = sb.run("pitr.sh", "restore", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 3 and "not configured" in result.stdout


# ---- backup: full when it is asked for ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "has_a_full", "today", "asked"),
    [
        (["full"], True, "2026-12-22T21:00:00Z", "full"),  # README: "predigolctl pitr backup full"
        ([], True, "2026-12-22T21:00:00Z", "diff"),
        ([], False, "2026-12-22T21:00:00Z", "full"),
        ([], True, "2026-12-27T10:33:00Z", "full"),  # Sunday, the timer's
    ],
)
def test_the_copy_is_full_when_it_is_asked_for_and_not_a_differential_one(
    sb: Sandbox, args: list[str], has_a_full: bool, today: str, asked: str
) -> None:
    sb.set_docker(pg=PG, pitr={"stanza": True, "backups": [{"type": "full"}] if has_a_full else []})
    result = sb.run("pitr.sh", "backup", *args, FAKE_NOW=today)
    assert result.returncode == 0, result.stdout + result.stderr
    assert sb.docker()["pitr"]["asked"] == [f"--type={asked}"]
    assert f"pitr: {asked} backup done" in result.stdout


# ---- recover: a failure half way says where everything is -------------------------------------------------------------------


def test_a_recovery_that_stops_half_way_says_where_the_old_data_is_and_how_to_go_back(
    sb: Sandbox,
) -> None:
    pgdata = sb.data / "pgdata"
    pgdata.mkdir(parents=True)
    (pgdata / "PG_VERSION").write_text("16\n")
    sb.set_docker(pg=PG, pgbackrest_fails=True)
    result = sb.run("pitr.sh", "recover", "--confirm", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 1, result.stdout + result.stderr
    aside = next(sb.data.glob("pgdata.before-recover-*"))
    assert (aside / "PG_VERSION").read_text() == "16\n", "nothing was deleted"
    assert "recover FAILED (exit 1). Nothing was deleted." in result.stdout
    assert f"rm -rf {pgdata} && mv {aside} {pgdata} && predigolctl up" in result.stdout


def test_a_failed_recovery_with_no_old_data_does_not_invent_a_folder_to_go_back_to(
    sb: Sandbox,
) -> None:
    sb.set_docker(pg=PG, pgbackrest_fails=True)
    result = sb.run("pitr.sh", "recover", "--confirm", "--name", "before-the-mistake")
    assert result.returncode == 1 and "recover FAILED" in result.stdout
    assert "to go back to it" not in result.stdout
    assert _pgbackrest_calls(sb) == [
        [*RESTORE[:2], "--type=name", "--target=before-the-mistake", "--target-action=promote"]
    ]


def test_recover_asks_for_the_confirmation_and_touches_nothing_without_it(sb: Sandbox) -> None:
    result = sb.run("pitr.sh", "recover", "--time", "2026-10-25 12:00:00+00")
    assert result.returncode == 2 and "add --confirm" in result.stdout
    assert "runs" not in sb.docker()
