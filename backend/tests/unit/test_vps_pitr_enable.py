"""Point-in-time recovery switched on (deploy/vps/bin/pitr-enable.sh): the token is proven before anything changes, PostgreSQL is
restarted ONCE with the new settings, and whatever fails puts predigol.env back exactly as it was."""

from __future__ import annotations

import fcntl
import os
import shutil
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path
from subprocess import CompletedProcess

import pytest
import yaml

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

pytestmark = pytest.mark.skipif(
    not tools_present(), reason="bash, jq, flock and sha256sum are needed"
)

KEY_ID = "fake-pitr-access-key-id-abcdef"
SECRET = "fake-pitr-secret-access-key-0123456789"
ACCOUNT = "0123456789abcdef0123456789abcdef"
CIPHER = "stand-in-cipher-pass"
AGE_KEY = "AGE-SECRET-KEY-1QQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQQ"  # a private key found in the file: it is named, never echoed
PITR_KEYS = (
    "PITR_S3_BUCKET",
    "PITR_S3_ENDPOINT",
    "PITR_S3_PORT",
    "PITR_S3_REGION",
    "PITR_S3_KEY",
    "PITR_S3_KEY_SECRET",
    "PITR_S3_PATH",
    "PITR_S3_URI_STYLE",
    "PITR_S3_VERIFY_TLS",
    "PITR_S3_CA_FILE",
)


def _dump(sb: Sandbox, *, verified_hours_ago: float | None = 2.0) -> None:
    """The newest nightly dump, with (or without) the verdict that its copy off the server was checked."""
    sb.backups.mkdir(parents=True, exist_ok=True)
    manifest = '{"name": "predigol-20261025T041900Z"'
    if verified_hours_ago is not None:
        at = datetime.now(UTC) - timedelta(hours=verified_hours_ago)
        manifest += f', "offsite": {{"verified_at": "{at.strftime("%Y-%m-%dT%H:%M:%SZ")}"}}'
    (sb.backups / "predigol-20261025T041900Z.json").write_text(manifest + "}")


def _pg(**fields: str) -> dict[str, str]:
    return {
        "status": "running",
        "health": "healthy",
        "image": "predigol-postgres:stand-in",
    } | fields


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    """The server as S2a leaves it: PITR off (the keys exist and are empty), the cipher pass generated, a healthy PostgreSQL,
    no match in play, the newest dump copied off the server and checked."""
    box = Sandbox(
        tmp_path,
        extra_env={
            "PITR_ENABLE_MIN_FREE_GB": "0",
            "PITR_ENABLE_POLL": "0.05",
            "PITR_ENABLE_WAIT": "1",
        },
    )
    box.set_env(
        PITR_S3_BUCKET="",
        PITR_S3_ENDPOINT="",
        PITR_S3_REGION="auto",
        PITR_S3_KEY="",
        PITR_S3_KEY_SECRET="",
        PITR_CIPHER_PASS=CIPHER,
        PITR_RETENTION_FULL="4",
    )
    box.set_docker(pg=_pg(), live=0)
    _dump(box)
    _r2_env(box)
    return box


def _r2_env(
    sb: Sandbox, *, mode: int = 0o600, text: str | bytes | None = None, **values: str
) -> Path:
    """/root/r2.env as the owner's copy of it: the first token's keys (used by r2-setup.sh) and the PITR token's."""
    fields = {
        "R2_ACCOUNT_ID": ACCOUNT,
        "R2_BUCKET": "bucket",
        "R2_ACCESS_KEY_ID": "fake-copias-id",
        "R2_SECRET_ACCESS_KEY": "fake-copias-secret-value",
        "R2_PITR_ACCESS_KEY_ID": KEY_ID,
        "R2_PITR_SECRET_ACCESS_KEY": SECRET,
    } | values
    path = sb.root / "r2.env"
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(
            text if text is not None else "".join(f"{k}={v}\n" for k, v in fields.items())
        )
    path.chmod(mode)
    return path


def _run(sb: Sandbox, *args: str, **extra: str) -> CompletedProcess[str]:
    """pitr-enable.sh on /root/r2.env (or with `args` as given); no run may print a credential, whatever happens."""
    result = sb.run("pitr-enable.sh", *(args or (str(sb.root / "r2.env"),)), **extra)
    for text in (result.stdout, result.stderr):
        assert SECRET not in text and KEY_ID not in text and AGE_KEY not in text
    return result


def _conf(sb: Sandbox) -> dict[str, str]:
    lines = sb.env_file.read_text().splitlines()
    return dict(ln.split("=", 1) for ln in lines if "=" in ln)


def _before_files(sb: Sandbox) -> list[Path]:
    return sorted(sb.env_file.parent.glob("predigol.env.before-pitr-*"))


def _ups(sb: Sandbox) -> list[dict]:
    return sb.docker().get("ups", [])


def _untouched(sb: Sandbox, before: bytes) -> None:
    """Nothing changed: the same file, no backup of it, no restart, nothing asked of the bucket."""
    assert sb.env_file.read_bytes() == before
    assert _before_files(sb) == []
    assert _ups(sb) == []
    assert sb.docker().get("pitr", {}).get("calls", []) == []


# ---- the whole run ----------------------------------------------------------------------------------------------------


def test_it_proves_the_token_sets_the_keys_restarts_postgres_once_and_creates_the_stanza(
    sb: Sandbox,
) -> None:
    before = sb.env_file.read_text()
    result = _run(sb)
    assert result.returncode == 0, result.stdout + result.stderr
    conf = _conf(sb)
    assert conf["PITR_S3_BUCKET"] == "bucket"
    assert conf["PITR_S3_ENDPOINT"] == f"{ACCOUNT}.r2.cloudflarestorage.com"
    assert (conf["PITR_S3_PORT"], conf["PITR_S3_REGION"]) == ("443", "auto")
    assert (conf["PITR_S3_KEY"], conf["PITR_S3_KEY_SECRET"]) == (KEY_ID, SECRET)
    assert (conf["PITR_S3_PATH"], conf["PITR_S3_URI_STYLE"], conf["PITR_S3_VERIFY_TLS"]) == (
        "/pitr",
        "path",
        "y",
    )
    assert conf["PITR_S3_CA_FILE"] == ""
    # nothing else in the file moved, and the file is still private
    assert conf["PITR_CIPHER_PASS"] == CIPHER and conf["BACKUP_RCLONE_REMOTE"] == "r2:bucket"
    assert stat.S_IMODE(os.stat(sb.env_file).st_mode) == 0o600
    assert not list(sb.env_file.parent.glob("predigol.env.new.*"))
    # the file as it was is kept, under a dated name
    kept = _before_files(sb)
    assert len(kept) == 1 and kept[0].read_text() == before
    # PostgreSQL was recreated once, and the stanza made and checked
    assert [up["args"] for up in _ups(sb)] == [["-d", "postgres"]]
    assert sb.docker()["pitr"]["calls"] == ["info", "stanza-create", "check"]
    # its own change of predigol.env is the new baseline, not a surprise the owner is told of
    assert (sb.state / "config.sha256").is_file() and "config-baseline: taken" in result.stdout


def test_compose_gets_the_new_values_not_the_old_empty_ones_that_lib_sh_had_exported(
    sb: Sandbox,
) -> None:
    """compose lets a variable of the environment win over --env-file, even an empty one: lib.sh exports every name the file
    holds, so a script that edits the file and runs `compose up` would start PostgreSQL with PITR still off."""
    assert _run(sb).returncode == 0
    env = _ups(sb)[0]["env"]
    assert env["PITR_S3_BUCKET"] == "bucket" and env["PITR_S3_KEY"] == KEY_ID
    assert env["PITR_S3_KEY_SECRET"] == SECRET and env["PITR_S3_PATH"] == "/pitr"


def test_the_token_is_exercised_only_under_pitr_probe_and_travels_in_the_environment(
    sb: Sandbox,
) -> None:
    assert _run(sb).returncode == 0
    calls = sb.rclone_calls()
    assert [c[0] for c in calls] == ["copyto", "copyto", "deletefile"]
    assert all(any("PITRTOKEN:bucket/pitr/_probe/pitr-enable-" in a for a in c) for c in calls)
    assert not any(SECRET in a or KEY_ID in a for c in calls for a in c), "never on a command line"
    assert [p for p in (sb.bucket / "pitr").rglob("*") if p.is_file()] == []


def test_the_tokens_remote_is_told_not_to_head_after_an_upload_because_the_real_r2_rejects_it() -> (
    None
):
    # Seen on the real bucket (2026-10-26): rclone 1.60.1 asks HEAD <object>?versionId=... after each upload, R2 answers 501.
    # The runs above only pass because the stand-in rclone fails an upload to a remote that lacks this; this names the reason.
    script = (BIN / "pitr-enable.sh").read_text()
    assert "RCLONE_CONFIG_PITRTOKEN_NO_HEAD=true" in script


def test_check_only_proves_the_token_and_changes_nothing(sb: Sandbox) -> None:
    before = sb.env_file.read_bytes()
    result = _run(sb, str(sb.root / "r2.env"), "--check-only")
    assert result.returncode == 0 and "--check-only, predigol.env untouched" in result.stdout
    _untouched(sb, before)
    assert [c[0] for c in sb.rclone_calls()] == ["copyto", "copyto", "deletefile"]


def test_a_file_written_on_windows_works_and_leaves_no_carriage_return_in_the_env(
    sb: Sandbox,
) -> None:
    fields = (
        f"R2_ACCOUNT_ID={ACCOUNT}\r\nR2_BUCKET=bucket\r\nR2_PITR_ACCESS_KEY_ID={KEY_ID}\r\n"
        f"R2_PITR_SECRET_ACCESS_KEY={SECRET}\r\n"
    )
    _r2_env(sb, text=b"\xef\xbb\xbf" + fields.encode())
    result = _run(sb)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "\r" not in sb.env_file.read_text()
    assert _conf(sb)["PITR_S3_KEY"] == KEY_ID and _conf(sb)["PITR_S3_BUCKET"] == "bucket"


def test_an_endpoint_given_in_the_file_wins_and_a_rehearsals_ca_file_is_passed_on(
    sb: Sandbox,
) -> None:
    _r2_env(sb, R2_ENDPOINT="https://s3.rehearsal.test:9443/", R2_PITR_CA_FILE="/etc/ca.crt")
    assert _run(sb).returncode == 0
    conf = _conf(sb)
    assert conf["PITR_S3_ENDPOINT"] == "s3.rehearsal.test:9443"
    assert conf["PITR_S3_CA_FILE"] == "/etc/ca.crt"


# ---- the checks that come first: nothing is changed, nothing is asked of the bucket ---------------------------------------


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        ("already on", "PITR is already on"),
        ("no cipher pass", "PITR_CIPHER_PASS is empty"),
        ("container stopped", "container is not running"),
        ("no container", "container is not running"),
        ("match in play", "2 match(es) in play"),
        ("cannot count", "could not count the matches in play"),
        ("dump not copied", "no verified copy off the server from the last 26 h"),
        ("dump copy old", "no verified copy off the server from the last 26 h"),
        ("no dump", "no verified copy off the server from the last 26 h"),
        ("disk", "GB free"),
    ],
)
def test_it_refuses_and_changes_nothing(sb: Sandbox, setup: str, message: str) -> None:
    extra: dict[str, str] = {}
    if setup == "already on":
        sb.set_env(PITR_S3_BUCKET="somewhere")
    elif setup == "no cipher pass":
        sb.set_env(PITR_CIPHER_PASS="")
    elif setup == "container stopped":
        sb.set_docker(pg=_pg(status="exited", health=""))
    elif setup == "no container":
        sb.set_docker()
    elif setup == "match in play":
        sb.set_docker(pg=_pg(), live=2)
    elif setup == "cannot count":
        sb.set_docker(pg=_pg(), psql_fails=True)
    elif setup == "dump not copied":
        _dump(sb, verified_hours_ago=None)
    elif setup == "dump copy old":
        _dump(sb, verified_hours_ago=40)
    elif setup == "no dump":
        for manifest in sb.backups.glob("predigol-*.json"):
            manifest.unlink()
    else:
        extra["PITR_ENABLE_MIN_FREE_GB"] = "999999999"
    before = sb.env_file.read_bytes()
    result = _run(sb, **extra)
    assert result.returncode == 1 and message in result.stdout, result.stdout + result.stderr
    _untouched(sb, before)
    assert sb.rclone_calls() == [], "not even a probe object reached the bucket"


def test_the_copy_counts_even_when_the_newest_dump_on_the_disk_is_a_deploys(sb: Sandbox) -> None:
    """SEG-013: the net under the restart is a copy off the server from the last 26 h. The newest dump HERE is nearly always a deploy's, which
    never leaves the server (SEG-005): asking for ITS copy refused every time, however many copies R2 had."""
    _dump(sb, verified_hours_ago=None)
    at = datetime.now(UTC) - timedelta(hours=9)
    sb.state.mkdir(parents=True, exist_ok=True)
    (sb.state / "offsite.json").write_text(f'{{"verified_at": "{at.strftime("%Y-%m-%dT%H:%M:%SZ")}"}}')
    result = _run(sb)
    assert result.returncode == 0, result.stdout + result.stderr
    assert len(_ups(sb)) == 1


def test_while_a_match_is_in_play_a_reason_can_override_and_it_is_written_down(
    sb: Sandbox,
) -> None:
    sb.set_docker(pg=_pg(), live=2)
    result = _run(sb, PITR_ALLOW_LIVE="no users yet, the match is only a test league")
    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        "2 match(es) in play - going on because PITR_ALLOW_LIVE says: no users yet, the match is only a test league"
        in result.stdout
    )
    assert len(_ups(sb)) == 1


@pytest.mark.parametrize(
    ("problem", "message"),
    [
        ("missing file", "not found"),
        ("mode", "must be chmod 600"),
        ("private key", "age PRIVATE key"),
        ("no secret", "R2_PITR_SECRET_ACCESS_KEY is missing"),
        ("no key id", "R2_PITR_ACCESS_KEY_ID is missing"),
        ("bad bucket", "not a valid bucket name"),
        ("bad account", "32-character account id"),
    ],
)
def test_a_wrong_r2_env_is_a_usage_error_and_changes_nothing(
    sb: Sandbox, problem: str, message: str
) -> None:
    path = sb.root / "r2.env"
    if problem == "missing file":
        path.unlink()
    elif problem == "mode":
        path.chmod(0o644)
    elif problem == "private key":
        path.write_text(path.read_text() + f"AGE={AGE_KEY}\n")
    elif problem == "no secret":
        _r2_env(sb, R2_PITR_SECRET_ACCESS_KEY="")
    elif problem == "no key id":
        _r2_env(sb, R2_PITR_ACCESS_KEY_ID="")
    elif problem == "bad bucket":
        _r2_env(sb, R2_BUCKET="Bad_Bucket")
    else:
        _r2_env(sb, R2_ACCOUNT_ID="not-an-account")
    before = sb.env_file.read_bytes()
    result = _run(sb)
    assert result.returncode == 2 and message in result.stderr, result.stdout + result.stderr
    _untouched(sb, before)
    assert sb.rclone_calls() == []


@pytest.mark.parametrize(
    "args", [[], ["--revert", "/root/r2.env"], ["--revert", "--check-only"], ["--nope"]]
)
def test_the_wrong_arguments_print_the_usage(sb: Sandbox, args: list[str]) -> None:
    result = sb.run("pitr-enable.sh", *args)
    assert result.returncode == 2 and "usage:" in result.stderr


def test_a_deploy_in_progress_holds_it_off_for_both_modes(sb: Sandbox) -> None:
    sb.state.mkdir(parents=True, exist_ok=True)
    before = sb.env_file.read_bytes()
    with open(sb.state / "deploy.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for args in ((str(sb.root / "r2.env"),), ("--revert",)):
            result = _run(sb, *args)
            assert result.returncode == 1 and "another deploy is running" in result.stdout
    _untouched(sb, before)


# ---- the token ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("stub_env", "message"),
    [
        ({"RCLONE_STUB_DENY_PUT": "pitr/"}, "cannot write under pitr/ (nothing was changed)"),
        ({"RCLONE_STUB_LOCKED": "pitr/"}, "cannot delete under pitr/"),
        ({"RCLONE_STUB_TRUNCATE_MATCH": "pitr-enable-"}, "did not come back byte for byte"),
    ],
)
def test_a_token_that_cannot_do_pgbackrests_work_changes_nothing(
    sb: Sandbox, stub_env: dict[str, str], message: str
) -> None:
    before = sb.env_file.read_bytes()
    result = _run(sb, **stub_env)
    assert result.returncode == 1 and message in result.stdout, result.stdout + result.stderr
    _untouched(sb, before)


def test_a_probe_that_cannot_be_deleted_is_named_so_the_owner_can_find_it(sb: Sandbox) -> None:
    result = _run(sb, RCLONE_STUB_LOCKED="pitr/")
    assert "the probe object pitr/_probe/pitr-enable-" in result.stdout


# ---- a failure after the change: everything goes back -----------------------------------------------------------------------


def test_a_postgres_that_does_not_come_back_healthy_gets_the_old_settings_and_a_second_restart(
    sb: Sandbox,
) -> None:
    sb.set_docker(pg=_pg(), live=0, unhealthy_with_pitr=True)
    before = sb.env_file.read_bytes()
    result = _run(sb)
    assert result.returncode == 1 and "FAILED at the restart of PostgreSQL" in result.stdout
    assert sb.env_file.read_bytes() == before, "the file is back byte for byte"
    ups = _ups(sb)
    assert [up["env"]["PITR_S3_BUCKET"] for up in ups] == ["bucket", ""]
    assert sb.docker()["pg"]["health"] == "healthy"
    assert "NOT healthy after the rollback" not in result.stdout
    assert sb.docker().get("pitr", {}).get("calls", []) == [], "init never ran"
    assert len(_before_files(sb)) == 1, "the dated copy stays, as a record"


def test_a_wal_that_does_not_reach_the_bucket_gets_the_old_settings_and_a_second_restart(
    sb: Sandbox,
) -> None:
    sb.set_docker(pg=_pg(), live=0, pitr_check_fails=True)
    before = sb.env_file.read_bytes()
    result = _run(sb)
    assert result.returncode == 1 and "FAILED at pitr init" in result.stdout
    assert sb.env_file.read_bytes() == before
    assert [up["env"]["PITR_S3_BUCKET"] for up in _ups(sb)] == ["bucket", ""]
    assert sb.docker()["pg"]["env"]["PITR_S3_BUCKET"] == ""


def test_a_write_that_fails_half_way_puts_the_file_back_and_never_touches_postgres(
    sb: Sandbox, tmp_path: Path
) -> None:
    """A full disk while predigol.env is rewritten: the file must not keep half a PITR (the next deploy would start with it)."""
    stub = tmp_path / "awkstub" / "awk"
    stub.parent.mkdir()
    stub.write_text(
        '#!/usr/bin/env bash\n[[ "${K:-}" == PITR_S3_KEY ]] && { echo "awk: write error" >&2; exit 2; }\n'
        f'exec {shutil.which("awk")} "$@"\n'
    )
    stub.chmod(0o755)
    before = sb.env_file.read_bytes()
    result = _run(sb, PATH=f"{stub.parent}:{sb.stubs}:{os.environ['PATH']}")
    assert result.returncode == 1 and "FAILED while writing" in result.stdout
    assert sb.env_file.read_bytes() == before
    assert not list(sb.env_file.parent.glob("predigol.env.new.*"))
    assert _ups(sb) == [], "PostgreSQL was never touched"


# ---- going back -----------------------------------------------------------------------------------------------------------


def test_revert_puts_only_the_pitr_keys_back_and_restarts_postgres_without_touching_the_bucket(
    sb: Sandbox,
) -> None:
    assert _run(sb).returncode == 0
    sb.set_env(BACKUP_KEEP_DAILY="9")  # a later edit that has nothing to do with PITR
    calls_before = len(sb.rclone_calls())
    result = _run(sb, "--revert")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "WAL archiving is off again" in result.stdout
    conf = _conf(sb)
    assert all(conf[k] == "" for k in ("PITR_S3_BUCKET", "PITR_S3_KEY", "PITR_S3_KEY_SECRET"))
    assert conf["BACKUP_KEEP_DAILY"] == "9" and conf["PITR_CIPHER_PASS"] == CIPHER
    assert [up["env"]["PITR_S3_BUCKET"] for up in _ups(sb)] == ["bucket", ""]
    assert len(sb.rclone_calls()) == calls_before, "the repository in the bucket was not touched"
    assert len(_before_files(sb)) == 1
    assert "config-baseline: taken" in result.stdout


def test_revert_without_a_dated_copy_has_nothing_to_go_back_to(sb: Sandbox) -> None:
    result = _run(sb, "--revert")
    assert result.returncode == 1 and "no " in result.stdout and "before-pitr" in result.stdout
    assert _ups(sb) == []


def test_revert_takes_the_newest_copy_by_its_name_not_by_its_modification_time(
    sb: Sandbox,
) -> None:
    older = sb.env_file.parent / "predigol.env.before-pitr-20260101T000000Z"
    newer = sb.env_file.parent / "predigol.env.before-pitr-20270101T000000Z"
    older.write_text("PITR_S3_BUCKET=first\n")
    newer.write_text("PITR_S3_BUCKET=second\n")
    now = datetime.now(UTC).timestamp()
    os.utime(older, (now, now))  # touched last, named first
    os.utime(newer, (now - 1000, now - 1000))
    assert _run(sb, "--revert").returncode == 0
    assert _conf(sb)["PITR_S3_BUCKET"] == "second"


def test_a_container_that_keeps_the_old_settings_is_a_failure_not_a_success(sb: Sandbox) -> None:
    """If compose leaves the container alone the new settings are not running: it must be said, and the file put back."""
    sb.set_docker(pg=_pg(), live=0, ignores_up=True)
    before = sb.env_file.read_bytes()
    result = _run(sb)
    assert result.returncode == 1 and "did not take the settings of predigol.env" in result.stdout
    assert sb.env_file.read_bytes() == before


# ---- docker-compose.yml ---------------------------------------------------------------------------------------------------


def test_postgres_publishes_no_port_and_only_caddy_faces_the_world() -> None:
    """SEG-005: the loopback port of the old S2b design is NOT part of this change: merged before the planned restart, the next
    automatic deploy would recreate PostgreSQL unannounced. It comes back, if the access redesign (S4) needs it, with its own
    planned restart."""
    services = yaml.safe_load((BIN.parent / "docker-compose.yml").read_text())["services"]
    published = {
        name: [str(p) for p in svc["ports"]] for name, svc in services.items() if svc.get("ports")
    }
    assert "postgres" not in published
    assert set(published) == {"caddy"}
