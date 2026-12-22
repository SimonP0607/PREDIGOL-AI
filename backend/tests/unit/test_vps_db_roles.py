"""SEG-020: the messenger signs in to the database as itself (deploy/vps/bin/db-roles.sh), and not as the API with everything the API may do.

The role reaches a server that already exists with the deploy that needs it: created by the superuser, with a password made on the server, before the grants that name
it and before the containers that use it. PostgreSQL is not restarted for that.
"""

from __future__ import annotations

import json
import re
import shutil
import stat
import subprocess
from pathlib import Path
from subprocess import CompletedProcess

import pytest
import yaml

from tests.unit._vps_pg_roles import BEFORE, ROLES, install, scram
from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

pytestmark = pytest.mark.skipif(
    not (tools_present() and shutil.which("openssl")),
    reason="bash, jq, flock, sha256sum and openssl are needed",
)
KIT = BIN.parent
ROLE, LINE = "predigol_messenger", "POSTGRES_MESSENGER_PASSWORD"


def _line(sb: Sandbox) -> str | None:
    found = re.findall(rf"^{LINE}=(.*)$", sb.env_file.read_text(), flags=re.M)
    assert len(found) <= 1
    return found[0] if found else None


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    """A server born before the role existed: no line in predigol.env, no role in the database."""
    box = Sandbox(tmp_path)
    install(box)
    box.set_env(**{LINE: None})
    state = box.docker()
    del state["roles"][ROLE]
    box.set_docker(**state)
    return box


def _run(sb: Sandbox, *args: str) -> CompletedProcess[str]:
    result = sb.run("db-roles.sh", *args)
    state = sb.docker()
    words = [_line(sb), state["roles"].get(ROLE), *BEFORE.values()]
    for word in filter(None, words):
        assert word not in result.stdout + result.stderr, "a secret was printed"
        assert word not in json.dumps(state.get("argv", [])), "a secret travelled on a command line"
    return result


def test_a_server_born_before_the_role_gets_it_with_a_password_nobody_saw(sb: Sandbox) -> None:
    others = dict(sb.docker()["roles"])
    file = sb.env_file.read_text()
    result = _run(sb)
    assert result.returncode == 0, result.stdout + result.stderr
    password = _line(sb)
    assert password and re.fullmatch("[0-9a-f]{48}", password)
    roles = sb.docker()["roles"]
    assert scram["accepts"](roles.pop(ROLE), password)
    assert roles == others, "the roles the server was born with are not this script's business"
    assert sb.env_file.read_text() == file + f"{LINE}={password}\n"
    assert stat.S_IMODE(sb.env_file.stat().st_mode) == 0o600
    assert "ups" not in sb.docker(), "nothing is restarted"


def test_the_second_time_it_changes_nothing(sb: Sandbox) -> None:
    assert _run(sb).returncode == 0
    file, roles = sb.env_file.read_bytes(), sb.docker()["roles"]
    result = _run(sb)
    assert result.returncode == 0 and "comes in with its password" in result.stdout
    assert sb.env_file.read_bytes() == file and sb.docker()["roles"] == roles


@pytest.mark.parametrize("line", ["", "made-by-install-sh"])
def test_a_new_server_has_the_line_already_empty_or_not(sb: Sandbox, line: str) -> None:
    sb.set_env(**{LINE: line})
    assert _run(sb).returncode == 0
    assert _line(sb) == line if line else len(_line(sb) or "") == 48
    assert scram["accepts"](sb.docker()["roles"][ROLE], _line(sb))


def test_after_a_recovery_to_before_the_role_the_database_gets_it_again(sb: Sandbox) -> None:
    assert _run(sb).returncode == 0
    password, state = _line(sb), sb.docker()
    del state["roles"][ROLE]
    sb.set_docker(**state)
    assert _run(sb).returncode == 0
    assert _line(sb) == password and scram["accepts"](sb.docker()["roles"][ROLE], password)


@pytest.mark.parametrize(
    ("state", "message"),
    [
        ({"roles_sql_fails": True}, "db/roles.sql could not be applied"),
        ({"ignores_roles": [ROLE]}, f"{ROLE} does not come in with the password"),
    ],
)
def test_a_role_that_cannot_be_used_is_a_failure(sb: Sandbox, state: dict, message: str) -> None:
    sb.set_docker(**{**sb.docker(), **state})
    result = _run(sb)
    assert result.returncode == 1 and message in result.stdout, result.stdout + result.stderr


def test_check_only_says_what_is_missing_and_touches_nothing(sb: Sandbox) -> None:
    file, before = sb.env_file.read_bytes(), sb.docker()["roles"]
    result = _run(sb, "--check-only")
    assert result.returncode == 1 and f"{LINE} is empty" in result.stdout
    assert sb.env_file.read_bytes() == file and sb.docker()["roles"] == before
    assert _run(sb).returncode == 0
    assert _run(sb, "--check-only").returncode == 0
    assert _run(sb, "--nope").returncode == 2


# ---- what the rest of the kit says about the role -----------------------------------------------------------------------------------


def test_the_messenger_signs_in_as_itself_and_postgresql_is_not_restarted_for_it() -> None:
    services = yaml.safe_load((KIT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    url = services["messenger"]["environment"]["FBI_DATABASE_URL"]
    assert url == f"postgresql+psycopg://{ROLE}:${{{LINE}}}@postgres:5432/fbi"
    for name, service in services.items():
        if name != "messenger":
            assert "MESSENGER_PASSWORD" not in json.dumps(service), (
                f"{name}: only the messenger has its password; in postgres it would restart the database"
            )


def test_a_deploy_makes_the_role_after_the_database_is_up_and_before_what_needs_it() -> None:
    text = (BIN / "predigolctl").read_text(encoding="utf-8")
    body = text[
        text.index("cmd_deploy() {") : text.index("record_versions", text.index("cmd_deploy() {"))
    ]
    up = body.index("wait_healthy postgres 300")
    made = body.index('"$BIN/db-roles.sh"')
    fresh = body.index(f"unset {LINE}")
    grants, start = body.index("apply_grants"), body.index("compose up -d --remove-orphans")
    assert up < made < fresh < body.index("alembic upgrade head") < grants < start
    imported = (BIN / "import.sh").read_text(encoding="utf-8")
    assert imported.index("db-roles.sh") < imported.index("\napply_grants")


def test_a_recovery_to_before_the_role_makes_it_again_with_what_it_may_do() -> None:
    script = (BIN / "pitr.sh").read_text(encoding="utf-8")
    body = script[script.index("cmd_recover() {") : script.index('case "${1:-}" in\n  init)')]
    opened, started = (
        body.index("recover: database open"),
        body.index("compose up -d --no-build > /dev/null"),
    )
    made = body.index('"$KIT/bin/db-roles.sh" || log ')
    fresh = body.index(f"unset {LINE}")
    given = body.index('rotate-db-passwords.sh" --from-file')
    grants = body.index("apply_grants || log ")
    assert opened < made < fresh < given < grants < started, "told if it fails, and the recovery goes on"


def test_every_role_that_signs_in_has_its_line_in_the_example_and_in_a_new_server() -> None:
    lib = (BIN / "db_roles_lib.sh").read_text(encoding="utf-8")
    assert dict(re.findall(r"\[(\w+)\]=(POSTGRES_\w+)", lib)) == ROLES
    example = (KIT / "predigol.env.example").read_text(encoding="utf-8")
    generated = re.search(
        r"^for name in (POSTGRES_.*); do$", (BIN / "install.sh").read_text(), flags=re.M
    )
    assert generated and set(generated[1].split()) == set(ROLES.values())
    assert all(f"\n{name}=\n" in example for name in ROLES.values())


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
@pytest.mark.parametrize("script", ["db-roles.sh", "db_roles_lib.sh"])
def test_the_scripts_are_clean_for_shellcheck(script: str) -> None:
    done = subprocess.run(
        ["shellcheck", "-x", "-P", str(KIT), str(BIN / script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout
