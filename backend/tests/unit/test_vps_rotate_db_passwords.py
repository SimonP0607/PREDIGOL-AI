"""SEG-017: new passwords for the four roles of the database (deploy/vps/bin/rotate-db-passwords.sh).

Nothing changes before its checks pass, the database gets verifiers and never a password, nobody sees or types one, and whatever fails puts the roles and
predigol.env back exactly as they were. The script runs for real against a stand-in `docker` that does with a verifier and a password what PostgreSQL does.
"""

from __future__ import annotations

import base64
import fcntl
import hashlib
import hmac
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
from pathlib import Path
from subprocess import CompletedProcess

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

pytestmark = pytest.mark.skipif(
    not (tools_present() and shutil.which("openssl")),
    reason="bash, jq, flock, sha256sum and openssl are needed",
)

ROLES = {
    "postgres": "POSTGRES_ADMIN_PASSWORD",
    "fbi": "POSTGRES_PASSWORD",
    "predigol_worker": "POSTGRES_WORKER_PASSWORD",
    "predigol_api": "POSTGRES_API_PASSWORD",
}
BEFORE = {name: f"stand-in-old-{role.replace('_', '-')}" for role, name in ROLES.items()}

# The server's side of SCRAM-SHA-256 (RFC 5802, 5803 and 7677): the verifier keeps H(ClientKey) and ServerKey; a password is good when it gives both.
SCRAM = r"""
import base64, hashlib, hmac, re

def keys(password, salt, rounds):
    salted = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    client = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
    return hashlib.sha256(client).digest(), hmac.new(salted, b"Server Key", hashlib.sha256).digest()

def accepts(verifier, password):
    found = re.fullmatch(r"SCRAM-SHA-256\$(\d+):([^$]+)\$([^:]+):(.+)", verifier or "")
    if not found:
        return False
    rounds, salt, stored, server = found.groups()
    return keys(password, base64.b64decode(salt), int(rounds)) == (base64.b64decode(stored), base64.b64decode(server))

def verifier(password, salt, rounds=4096):
    stored, server = (base64.b64encode(k).decode() for k in keys(password, salt, rounds))
    return "SCRAM-SHA-256$%d:%s$%s:%s" % (rounds, base64.b64encode(salt).decode(), stored, server)
"""
scram: dict = {}
exec(SCRAM, scram)

DOCKER = (
    "#!__PY__\nimport json, os, signal, sys\n"
    + SCRAM
    + r"""
STATE = os.environ["DOCKER_STUB_STATE"]
with open(STATE) as fh:
    state = json.load(fh)
args = sys.argv[1:]
state.setdefault("argv", []).append(args)
LINE = {"postgres": "POSTGRES_ADMIN_PASSWORD", "fbi": "POSTGRES_PASSWORD", "predigol_worker": "POSTGRES_WORKER_PASSWORD", "predigol_api": "POSTGRES_API_PASSWORD"}
USES = {"api": "predigol_api", "worker": "predigol_worker", "messenger": "predigol_api"}


def leave(code=0, out=None):
    with open(STATE, "w") as fh:
        json.dump(state, fh)
    if out is not None:
        print(out)
    sys.exit(code)


def file_values(path):
    with open(path) as fh:
        return dict(ln.rstrip("\n").split("=", 1) for ln in fh if "=" in ln)


if args[0] == "compose" and "exec" in args:  # psql_q: the matches in play
    leave(1) if state.get("cannot_count") else leave(0, state.get("live", 0))
if args[0] == "compose" and "up" in args:
    # compose reads --env-file, but a variable that is SET in the caller's environment wins over it, even an empty one.
    values = file_values(args[args.index("--env-file") + 1])
    given = {name: os.environ.get(name, values.get(name, "")) for name in LINE.values()}
    services = [a for a in args[args.index("up") + 1:] if not a.startswith("-")]
    state.setdefault("ups", []).append({"services": services, "flags": [a for a in args[args.index("up") + 1:] if a.startswith("-")], "given": given})
    for service in services:
        state.setdefault("containers", {})[service] = given
    if state.get("signal_at") in services:
        name = state.pop("signal")
        state.pop("signal_at")
        os.kill(os.getppid(), getattr(signal, name))
    leave(0)
if args[0] == "ps":
    leave(0, "\n".join(state.get("names", ["predigol-api", "predigol-worker", "predigol-postgres", "predigol-web"])))
if args[0] == "inspect":
    service = args[-1].removeprefix("predigol-")
    has = state.get("containers", {}).get(service, state["born"])
    sick = service in state.get("sick", []) or (service in state.get("sick_with_new", []) and has != state["born"])
    if service in USES:  # it is healthy when the password it was created with signs in
        sick = sick or not accepts(state["roles"][USES[service]], has[LINE[USES[service]]])
    leave(0, "running " + ("unhealthy" if sick else "healthy"))
if args[:3] == ["exec", "-i", "predigol-postgres"] and args[3] == "psql":  # the operator's way in: SQL on stdin
    sql = sys.stdin.read()
    if sql.startswith("SELECT rolname, rolpassword FROM pg_authid"):
        leave(0, "\n".join("%s|%s" % (role, value or "") for role, value in state["roles"].items()))
    lines = sql.splitlines()
    assert lines[0] == "BEGIN;" and lines[-1] == "COMMIT;", sql
    state["transactions"] = state.get("transactions", 0) + 1
    changes = dict(re.fullmatch(r"ALTER ROLE (\w+) PASSWORD '([^']+)';", ln).groups() for ln in lines[1:-1])
    if state["transactions"] in state.get("refuses_transactions", []):
        sys.stderr.write("ERROR:  permission denied\n")
        leave(3)
    first = state["transactions"] == 1
    lost = state.get("ignores_roles", []) if first else []
    state["roles"].update({role: value for role, value in changes.items() if role not in lost})
    if first:
        state["roles"].update({role: verifier("not what was asked", b"0123456789abcdef") for role in state.get("garbles_roles", [])})
    state.setdefault("given_to_roles", []).append(changes)
    leave(0)
if args[:3] == ["exec", "-i", "predigol-postgres"] and args[3] == "sh":  # one sign-in over the network, the password on stdin
    role, password = args[-1], sys.stdin.read().rstrip("\n")
    old_too = role in state.get("old_still_works", []) and state.get("transactions") and password == state["born"][LINE[role]]
    if role in state.get("trusts", []) or old_too or accepts(state["roles"][role], password):
        leave(0, "1")
    sys.stderr.write('FATAL:  password authentication failed for user "%s"\n' % role)
    leave(2)
sys.stderr.write("the stand-in docker does not know %s\n" % args)
leave(9)
"""
)


def _config(sb: Sandbox) -> dict[str, str]:
    lines = sb.env_file.read_text().splitlines()
    return dict(ln.split("=", 1) for ln in lines if "=" in ln)


def _passwords(sb: Sandbox) -> dict[str, str]:
    return {role: _config(sb)[name] for role, name in ROLES.items()}


def _set(sb: Sandbox, **state: object) -> None:
    sb.set_docker(**{**sb.docker(), **state})


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    """The server on an ordinary day: the four roles have the passwords of predigol.env, nothing is running and no match is in play."""
    box = Sandbox(tmp_path, extra_env={"ROTATE_WAIT": "1", "ROTATE_POLL": "0.05"})
    stub = box.stubs / "docker"
    stub.write_text(DOCKER.replace("__PY__", sys.executable))
    stub.chmod(0o755)
    box.set_env(**BEFORE, HC_PING_HEALTH="https://ping.invalid/x")
    box.set_docker(
        born=BEFORE,
        roles={
            role: scram["verifier"](BEFORE[name], role.encode().ljust(16, b"."))
            for role, name in ROLES.items()
        },
    )
    box.before = (box.env_file.read_bytes(), dict(box.docker()["roles"]))  # type: ignore[attr-defined]
    return box


def _run(sb: Sandbox, *args: str, **extra: str) -> CompletedProcess[str]:
    """The script, on the sandbox. Whatever happens, no password and no verifier may be printed or travel on a command line."""
    result = sb.run("rotate-db-passwords.sh", *args, **extra)
    state = sb.docker()
    words = [*BEFORE.values(), *_passwords(sb).values(), *filter(None, state["roles"].values())]
    words += [value for given in state.get("given_to_roles", []) for value in given.values()]
    words += [value for up in state.get("ups", []) for value in up["given"].values()]
    argv = json.dumps(state.get("argv", []))
    log = sb.state / "rotate-db-passwords.log"
    said = result.stdout + result.stderr + (log.read_text() if log.exists() else "")
    for word in filter(None, words):
        assert word not in said, "a secret was printed"
        assert word not in argv, "a secret travelled on a command line"
    return result


def _leftovers(sb: Sandbox) -> list[str]:
    return sorted(
        p.name for p in sb.env_file.parent.glob(sb.env_file.name + ".*") if p != sb.env_file
    )


def _untouched(sb: Sandbox) -> None:
    file, roles = sb.before  # type: ignore[attr-defined]
    state = sb.docker()
    assert sb.env_file.read_bytes() == file and _leftovers(sb) == []
    assert state["roles"] == roles
    assert "ups" not in state and "transactions" not in state


def _put_back(sb: Sandbox) -> None:
    """After a failure: the verifiers and the file, byte for byte, and every service running with what they say."""
    file, roles = sb.before  # type: ignore[attr-defined]
    state = sb.docker()
    assert state["roles"] == roles, "the very same verifiers, not others of the same passwords"
    assert sb.env_file.read_bytes() == file
    assert stat.S_IMODE(os.stat(sb.env_file).st_mode) == 0o600
    assert _leftovers(sb) == []
    for service, given in state.get("containers", {}).items():
        assert given == BEFORE, f"{service} still runs with a password that is gone"


# ---- the stand-in itself --------------------------------------------------------------------------------------------------


def test_the_stand_in_judges_a_password_as_the_standard_says() -> None:
    """RFC 7677, section 3: the only published exchange of SCRAM-SHA-256 (user "user", password "pencil")."""
    salt = base64.b64decode("W22ZaJ0SNY7soEsUEjb6gQ==")
    verifier = scram["verifier"]("pencil", salt)
    server_key = base64.b64decode(verifier.rsplit(":", 1)[1])
    nonce = "rOprNGfwEbeRWgbNEkqO%hvYDpWUa2RaTCAfuxFIlj)hNlF$k0"
    exchange = f"n=user,r=rOprNGfwEbeRWgbNEkqO,r={nonce},s=W22ZaJ0SNY7soEsUEjb6gQ==,i=4096,c=biws,r={nonce}"
    signature = hmac.new(server_key, exchange.encode(), hashlib.sha256).digest()
    assert base64.b64encode(signature).decode() == "6rriTRBi23WpRR/wtup+mMhUZUn/dB5nLTJRsjl95G4="
    assert scram["accepts"](verifier, "pencil")
    assert not scram["accepts"](verifier, "pencil ") and not scram["accepts"]("md5abc", "pencil")


# ---- the whole run --------------------------------------------------------------------------------------------------------


def test_the_four_new_passwords_come_in_the_old_ones_do_not_and_every_service_has_its_own(
    sb: Sandbox,
) -> None:
    result = _run(sb)
    assert result.returncode == 0, result.stdout + result.stderr
    state, new = sb.docker(), _passwords(sb)
    assert len(set(new.values())) == 4 and all(
        re.fullmatch("[0-9a-f]{48}", p) for p in new.values()
    )
    for role, name in ROLES.items():
        assert scram["accepts"](state["roles"][role], new[role])
        assert not scram["accepts"](state["roles"][role], BEFORE[name])
    assert state["transactions"] == 1, "the four roles at once, or none"
    # PostgreSQL first, then who signs in; each from the file as it is now, not from what the script had read when it started
    assert [up["services"] for up in state["ups"]] == [["postgres"], ["api", "worker", "messenger"]]
    for up in state["ups"]:
        assert up["given"] == {name: new[role] for role, name in ROLES.items()}
        assert {"--no-build", "--no-deps"} <= set(up["flags"])
    assert "DONE" in result.stdout and "secrets-export" in result.stdout


def test_only_four_lines_of_the_file_move_and_no_copy_of_it_stays(sb: Sandbox) -> None:
    before = sb.env_file.read_text().splitlines()
    assert _run(sb).returncode == 0
    after = sb.env_file.read_text().splitlines()
    moved = [(a, b) for a, b in zip(before, after, strict=True) if a != b]
    assert sorted(a.split("=")[0] for a, _ in moved) == sorted(ROLES.values())
    assert all(a.split("=")[0] == b.split("=")[0] for a, b in moved)
    assert stat.S_IMODE(os.stat(sb.env_file).st_mode) == 0o600
    # a dated copy would keep the other secrets of the file, which are alive, beside four dead passwords
    assert _leftovers(sb) == []
    assert (sb.state / "config.sha256").is_file(), (
        "the alert config.drift must not take a planned change for a surprise"
    )


def test_check_only_proves_the_way_in_and_touches_nothing(sb: Sandbox) -> None:
    result = _run(sb, "--check-only")
    assert result.returncode == 0 and "nothing was touched" in result.stdout, result.stdout
    _untouched(sb)


def test_keep_postgres_leaves_its_restart_to_the_script_that_comes_next(sb: Sandbox) -> None:
    """Point-in-time recovery needs its own restart of PostgreSQL: together they are one cut, not two."""
    result = _run(sb, "--keep-postgres")
    assert result.returncode == 0, result.stdout + result.stderr
    assert [up["services"] for up in sb.docker()["ups"]] == [["api", "worker", "messenger"]]
    assert "PostgreSQL still has to be recreated" in result.stdout


# ---- the checks: nothing is changed --------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "message"),
    [
        ({"live": 2}, "2 match(es) in play"),
        ({"cannot_count": True}, "could not count the matches in play"),
        (
            {"names": ["predigol-api", "predigol-ops-run-1a2b3c"]},
            "one-off command is using the database",
        ),
        (
            {"names": ["predigol-api", "predigol-experiments"]},
            "one-off command is using the database",
        ),
        ({"trusts": ["fbi"]}, "lets fbi in with any password"),
    ],
)
def test_it_refuses_and_changes_nothing(sb: Sandbox, state: dict, message: str) -> None:
    _set(sb, **state)
    result = _run(sb)
    assert result.returncode == 1 and message in result.stdout, result.stdout + result.stderr
    _untouched(sb)


def test_it_refuses_when_a_line_of_the_file_is_empty(sb: Sandbox) -> None:
    sb.set_env(POSTGRES_WORKER_PASSWORD="")
    result = _run(sb)
    assert result.returncode == 1 and "POSTGRES_WORKER_PASSWORD is empty" in result.stdout
    assert "ups" not in sb.docker() and "transactions" not in sb.docker()


def test_it_refuses_when_the_file_and_the_database_do_not_agree(sb: Sandbox) -> None:
    """The passwords of the file are what it goes back to if something fails: with one that does not work there is no way back."""
    sb.set_env(POSTGRES_API_PASSWORD="another-one")
    result = _run(sb)
    assert result.returncode == 1 and "the file and the database do not agree" in result.stdout
    assert "ups" not in sb.docker() and "transactions" not in sb.docker()


@pytest.mark.parametrize("value", [None, "md5d8578edf8458ce06fbc5bb76a58c5ca4"])
def test_it_refuses_when_a_role_has_no_scram_password(sb: Sandbox, value: str | None) -> None:
    _set(sb, roles={**sb.docker()["roles"], "predigol_api": value})
    result = _run(sb)
    assert result.returncode == 1 and "predigol_api has no SCRAM password" in result.stdout
    assert "ups" not in sb.docker() and "transactions" not in sb.docker()


def test_a_deploy_in_progress_holds_it_off(sb: Sandbox) -> None:
    sb.state.mkdir(parents=True, exist_ok=True)
    with open(sb.state / "deploy.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = _run(sb)
    assert result.returncode == 1 and "another deploy is running" in result.stdout
    _untouched(sb)


def test_a_reason_can_override_the_matches_and_it_is_written_down(sb: Sandbox) -> None:
    _set(sb, live=1)
    result = _run(sb, ROTATE_ALLOW_LIVE="the password is on a public page")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ROTATE_ALLOW_LIVE says: the password is on a public page" in result.stdout


@pytest.mark.parametrize(
    "args",
    [["--nope"], ["predigol_worker"], ["--check-only", "x"], ["--from-file", "--check-only"]],
)
def test_the_wrong_arguments_print_the_usage(sb: Sandbox, args: list[str]) -> None:
    result = _run(sb, *args)
    assert result.returncode == 2 and "usage:" in result.stderr
    _untouched(sb)


# ---- a failure after the first change: everything goes back ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "step"),
    [
        ({"refuses_transactions": [1]}, "the roles"),
        # a database that takes no change at all: the roles are as they were, and nobody is called for that
        ({"refuses_transactions": [1, 2]}, "the roles"),
        ({"sick_with_new": ["postgres"]}, "the restart of PostgreSQL"),
        ({"sick_with_new": ["worker"]}, "the restart of the API, the worker and the messenger"),
        # the database said yes and changed nothing: the API cannot sign in with what the file says now
        (
            {"ignores_roles": ["predigol_api"]},
            "the restart of the API, the worker and the messenger",
        ),
        # no service signs in as fbi (it is for migrations and one-off commands): only the proof can see this one
        ({"ignores_roles": ["fbi"]}, "the proof"),
        ({"garbles_roles": ["fbi"]}, "the proof"),
        ({"old_still_works": ["predigol_worker"]}, "the proof"),
    ],
)
def test_a_failure_puts_the_roles_the_file_and_the_services_back(
    sb: Sandbox, state: dict, step: str
) -> None:
    _set(sb, **state)
    result = _run(sb)
    assert result.returncode == 1 and f"FAILED at {step}: putting everything back" in result.stdout
    assert result.stdout.count("back to the passwords of before") == 1, "done once, by one shell"
    assert " NOT " not in result.stdout and "DONE" not in result.stdout
    _put_back(sb)


def test_a_write_that_fails_half_way_puts_everything_back(sb: Sandbox, tmp_path: Path) -> None:
    """A full disk while the third line is written: two roles of the file would have the new password and two the old one."""
    stub = tmp_path / "awkstub" / "awk"
    stub.parent.mkdir()
    stub.write_text(
        '#!/usr/bin/env bash\n[[ "${K:-}" == POSTGRES_WORKER_PASSWORD ]] && { echo "awk: write error" >&2; exit 2; }\n'
        f'exec {shutil.which("awk")} "$@"\n'
    )
    stub.chmod(0o755)
    result = _run(sb, PATH=f"{stub.parent}:{sb.stubs}:{os.environ['PATH']}")
    assert result.returncode == 1 and "FAILED at predigol.env" in result.stdout, result.stdout
    _put_back(sb)


@pytest.mark.parametrize("name", ["SIGTERM", "SIGINT", "SIGHUP"])
def test_a_run_that_is_cut_short_puts_everything_back(sb: Sandbox, name: str) -> None:
    """The SSH session that drops, a Ctrl-C, a shutdown: the change is half done and nobody is there to finish it."""
    if signal.getsignal(getattr(signal, name)) is signal.SIG_IGN:
        pytest.skip(
            f"{name} is ignored here (nohup): a shell cannot catch what it was born ignoring"
        )
    _set(sb, signal=name, signal_at="postgres")
    result = _run(sb)
    assert result.returncode == 1 and "FAILED at the restart of PostgreSQL" in result.stdout
    _put_back(sb)


def test_a_terminal_that_goes_away_does_not_stop_it_and_the_log_says_how_it_ended(
    sb: Sandbox,
) -> None:
    """`ssh server script`, and the connection drops: without this the first line it wrote afterwards would have killed it, half way and in silence."""
    run = subprocess.Popen(
        ["bash", str(BIN / "rotate-db-passwords.sh")],
        env=sb.env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    assert run.stdout is not None
    run.stdout.close()
    assert run.wait(timeout=120) == 0
    state, new = sb.docker(), _passwords(sb)
    assert all(scram["accepts"](state["roles"][role], new[role]) for role in ROLES)
    log = (sb.state / "rotate-db-passwords.log").read_text()
    assert "DONE" in log and not any(word in log for word in [*BEFORE.values(), *new.values()])


def test_with_keep_postgres_a_failure_does_not_restart_it_either(sb: Sandbox) -> None:
    _set(sb, sick_with_new=["api"])
    result = _run(sb, "--keep-postgres")
    assert result.returncode == 1
    assert all("postgres" not in up["services"] for up in sb.docker()["ups"])
    _put_back(sb)


def test_when_even_going_back_fails_it_says_so_and_the_copy_of_the_file_stays(sb: Sandbox) -> None:
    _set(sb, sick=["worker"])  # sick with the new password and with the old one
    result = _run(sb)
    assert result.returncode == 1
    assert "a service is NOT healthy after going back: look at it now" in result.stdout
    file, roles = sb.before  # type: ignore[attr-defined]
    assert sb.docker()["roles"] == roles and sb.env_file.read_bytes() == file
    kept = _leftovers(sb)
    assert len(kept) == 1 and kept[0].startswith("predigol.env.before-rotate-")
    assert stat.S_IMODE(os.stat(sb.env_file.parent / kept[0]).st_mode) == 0o600


def test_roles_that_cannot_be_put_back_are_told_with_the_name_of_the_copy(sb: Sandbox) -> None:
    _set(sb, sick_with_new=["postgres"], refuses_transactions=[2])
    result = _run(sb)
    assert result.returncode == 1 and "the roles could NOT be put back" in result.stdout
    assert re.search(r"predigol\.env\.before-rotate-\d{8}T\d{6}Z has the passwords", result.stdout)
    assert len(_leftovers(sb)) == 1, "the only place left with the passwords the roles had"


# ---- after a recovery to a moment before a rotation --------------------------------------------------------------------------------


def _roles_of_another_day(sb: Sandbox, *roles: str) -> dict[str, str]:
    """What a point-in-time recovery does: these roles are back with the password they had then, and predigol.env has the one of now."""
    now = dict(sb.docker()["roles"])
    then = {
        role: scram["verifier"]("the-password-of-another-day", b"0123456789abcdef")
        for role in roles
    }
    _set(sb, roles={**now, **then})
    return {**now, **then}


def test_from_file_gives_the_roles_what_the_file_says_and_restarts_nothing(sb: Sandbox) -> None:
    _roles_of_another_day(sb, "predigol_worker", "predigol_api")
    file = sb.env_file.read_bytes()
    result = _run(sb, "--from-file")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "of predigol.env: predigol_worker predigol_api. The four" in result.stdout
    roles = sb.docker()["roles"]
    assert all(scram["accepts"](roles[role], BEFORE[name]) for role, name in ROLES.items())
    assert sb.env_file.read_bytes() == file and _leftovers(sb) == []
    assert "ups" not in sb.docker(), "the services have the file's passwords already"


def test_from_file_with_everything_in_order_touches_nothing(sb: Sandbox) -> None:
    result = _run(sb, "--from-file")
    assert result.returncode == 0 and "nothing was touched" in result.stdout
    _untouched(sb)


@pytest.mark.parametrize(
    ("state", "message"),
    [
        ({"refuses_transactions": [1]}, "the database did not take them"),
        ({"ignores_roles": ["predigol_api"]}, "predigol_api still does not come in"),
    ],
)
def test_from_file_that_does_not_work_is_a_failure(sb: Sandbox, state: dict, message: str) -> None:
    roles = _roles_of_another_day(sb, "predigol_api")
    _set(sb, **state)
    result = _run(sb, "--from-file")
    assert result.returncode == 1 and message in result.stdout and "DONE" not in result.stdout
    assert sb.docker()["roles"]["predigol_api"] == roles["predigol_api"]


def test_from_file_waits_for_a_deploy_unless_the_recovery_that_calls_it_holds_the_lock(
    sb: Sandbox,
) -> None:
    _roles_of_another_day(sb, "fbi")
    sb.state.mkdir(parents=True, exist_ok=True)
    with open(sb.state / "deploy.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert _run(sb, "--from-file").returncode == 1
        assert _run(sb, "--from-file", ROTATE_LOCK_HELD="1").returncode == 0


def test_a_recovery_gives_the_roles_the_files_passwords_before_the_services_start() -> None:
    script = (BIN / "pitr.sh").read_text(encoding="utf-8")
    body = script[script.index("cmd_recover() {") : script.index('case "${1:-}" in\n  init)')]
    opened = body.index("recover: database open")
    given = body.index('ROTATE_LOCK_HELD=1 "$KIT/bin/rotate-db-passwords.sh" --from-file')
    started = body.index("compose up -d --no-build > /dev/null")
    assert opened < given < started
    assert "|| log " in body[given:started], "told, and the recovery goes on"


# ---- the shared helper ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["plain", r"a\tb&c/d", "x=y=z", "$HOME `id` 'q' \"d\"", ""])
def test_a_line_of_the_file_takes_any_value_as_it_is(sb: Sandbox, value: str) -> None:
    sb.env_file.write_text("A=1\nPITR_S3_KEY=old\n#PITR_S3_KEY=no\nPITR_S3_KEY_SECRET=other\n")
    sb.env_file.chmod(0o600)
    script = f'. "{BIN}/lib.sh"; set_env_line PITR_S3_KEY "$VALUE"; set_env_line NEW_ONE "$VALUE"'
    done = subprocess.run(
        ["bash", "-c", script],
        env=sb.env(VALUE=value),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert sb.env_file.read_text() == (
        f"A=1\nPITR_S3_KEY={value}\n#PITR_S3_KEY=no\nPITR_S3_KEY_SECRET=other\nNEW_ONE={value}\n"
    )
    assert stat.S_IMODE(os.stat(sb.env_file).st_mode) == 0o600 and _leftovers(sb) == []


def test_it_is_a_command_of_predigolctl_and_shellcheck_reads_it() -> None:
    script = BIN / "rotate-db-passwords.sh"
    assert script.stat().st_mode & 0o111, "git mode 100755"
    ctl = (BIN / "predigolctl").read_text(encoding="utf-8")
    assert 'rotate-db-passwords) shift; exec "$BIN/rotate-db-passwords.sh" "$@" ;;' in ctl
    if shutil.which("shellcheck"):
        done = subprocess.run(
            ["shellcheck", "-x", "-P", str(BIN.parent), str(script)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        assert done.returncode == 0, done.stdout
