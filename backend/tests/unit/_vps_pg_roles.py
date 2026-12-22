"""A stand-in `docker` for the scripts that give the database's roles their passwords (bin/rotate-db-passwords.sh, bin/db-roles.sh): it does with a verifier and a
password what PostgreSQL does, so that a test can say who signs in with what. Its state is the sandbox's docker.json:

  roles        role -> its verifier, or None (a role without a password); a role that is not there does not exist
  born         the passwords the containers were created with
  and what to simulate: live, cannot_count, names, trusts, sick, sick_with_new, refuses_transactions, ignores_roles, garbles_roles, old_still_works, signal/signal_at
"""

from __future__ import annotations

import sys

from tests.unit._vps_sandbox import Sandbox

ROLES = {
    "postgres": "POSTGRES_ADMIN_PASSWORD",
    "fbi": "POSTGRES_PASSWORD",
    "predigol_worker": "POSTGRES_WORKER_PASSWORD",
    "predigol_api": "POSTGRES_API_PASSWORD",
    "predigol_messenger": "POSTGRES_MESSENGER_PASSWORD",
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
LINE = {"postgres": "POSTGRES_ADMIN_PASSWORD", "fbi": "POSTGRES_PASSWORD", "predigol_worker": "POSTGRES_WORKER_PASSWORD", "predigol_api": "POSTGRES_API_PASSWORD",
        "predigol_messenger": "POSTGRES_MESSENGER_PASSWORD"}
USES = {"api": "predigol_api", "worker": "predigol_worker", "messenger": "predigol_messenger"}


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
    if "$roles$" in sql:  # db/roles.sql: a role that is missing is created, without a password
        state["roles_sql"] = state.get("roles_sql", 0) + 1
        if state.get("roles_sql_fails"):
            sys.stderr.write("ERROR:  the role predigol_worker does not exist\n")
            leave(3)
        for role in re.findall(r"CREATE ROLE (\w+) LOGIN", sql):
            state["roles"].setdefault(role, None)
        leave(0)
    lines = sql.splitlines()
    if len(lines) == 1:
        role, value = re.fullmatch(r"ALTER ROLE (\w+) PASSWORD '([^']+)';", lines[0]).groups()
        state.setdefault("given_to_roles", []).append({role: value})
        if role not in state.get("ignores_roles", []):
            state["roles"][role] = value
        leave(0)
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
    if role in state.get("trusts", []) or old_too or accepts(state["roles"].get(role), password):
        leave(0, "1")
    sys.stderr.write('FATAL:  password authentication failed for user "%s"\n' % role)
    leave(2)
sys.stderr.write("the stand-in docker does not know %s\n" % args)
leave(9)
"""
)


def install(sb: Sandbox) -> None:
    """The stand-in in the sandbox's PATH, and a server whose roles have the passwords of predigol.env."""
    path = sb.stubs / "docker"
    path.write_text(DOCKER.replace("__PY__", sys.executable))
    path.chmod(0o755)
    sb.set_env(**BEFORE, HC_PING_HEALTH="https://ping.invalid/x")
    sb.set_docker(
        born=BEFORE,
        roles={
            role: scram["verifier"](BEFORE[name], role.encode().ljust(18, b"."))
            for role, name in ROLES.items()
        },
    )
