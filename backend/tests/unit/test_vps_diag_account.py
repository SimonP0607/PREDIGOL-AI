"""SEG-025: the diagnostic account, predigol-diag, as it is opened and closed (deploy/vps/bin/diag-account.sh).

The programs it runs have their own suites (tests/vps_shell/test_diag_shell.sh, test_diag_snapshot.sh, test_diag_sanitize.py) and what its database login may read is in
tests/integration/test_db_roles.py. Here, the opening itself runs for real on a folder that plays the server's root, with stand-ins for the programs that would change the
machine: what it refuses before it makes anything, that root's way in is never touched, and that what the pieces say of each other is the same everywhere.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
UNITS = ("predigol-diag-pg.socket", "predigol-diag-pg.service", "predigol-diag-measure.socket", "predigol-diag-measure@.service",
         "predigol-diag-snapshot.service", "predigol-diag-snapshot.timer")
PROGRAMS = (("predigol-diag-shell", "predigol-diag-shell"), ("diag-sanitize", "predigol-diag-sanitize"), ("diag-pg-proxy.sh", "predigol-diag-pg-proxy"),
            ("diag-measure", "predigol-diag-measure"))
STARTED = "predigol-diag-pg.socket predigol-diag-measure.socket predigol-diag-snapshot.timer"
pytestmark = pytest.mark.skipif(not tools_present() or shutil.which("ssh-keygen") is None, reason="bash, jq, flock, sha256sum and ssh-keygen are needed")

STUBS = {
    "docker": """
    case "$*" in
      *"SELECT 1 FROM pg_roles"*) [[ ! -e "$HOME/role" ]] || echo 1 ;;
      "ps "*) echo 0123456789ab; exit ;;
      "rm "*) exit ;;
      *"-U postgres"*) cat > "$HOME/sql.last"; cat "$HOME/sql.last" >> "$HOME/sql"; ! grep -q 'set create true' "$HOME/sql.last" || touch "$HOME/role" ;;
      *) cat > /dev/null ;;
    esac""",
    # what sshd does with a user: root as always, unless the test makes the new file change it
    "sshd": """
    if [[ "$1" == -t ]]; then [[ ! -e "$HOME/sshd.bad" ]]; exit; fi
    echo "permitrootlogin without-password"
    [[ ! -e "$HOME/sshd.touches.root" || ! -e "$DIAG_ROOT/etc/ssh/sshd_config.d/60-predigol-diag.conf" ]] || echo "permittty no" """,
    "id": '[[ "$*" == "-u" ]] && { echo 0; exit; }; [[ -e "$HOME/user" ]] && echo "uid=990(predigol-diag)"',
    "useradd": 'touch "$HOME/user"',
    "usermod": "", "systemctl": "", "chown": "", "pkill": "", "psql": "", "runuser": "",
}


def _key(folder: Path, name: str, kind: str = "ed25519") -> Path:
    subprocess.run(["ssh-keygen", "-q", "-t", kind, "-N", "", "-C", name, "-f", str(folder / name)], check=True, timeout=60)
    return folder / f"{name}.pub"


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    root = tmp_path / "root"
    for folder in ("etc/ssh/sshd_config.d", "etc/systemd/system", "usr/local/bin", "var/lib", "root/.ssh"):
        (root / folder).mkdir(parents=True)
    box.extra_env["DIAG_ROOT"] = str(root)
    for name, body in STUBS.items():
        stub = box.stubs / name
        stub.write_text(f"#!/usr/bin/env bash\nprintf '%s\\n' \"{name} $*\" >> \"$HOME/calls\"\n{body.strip()}\n")
        stub.chmod(0o755)
    (root / "root/.ssh/authorized_keys").write_text(_key(tmp_path, "dueno").read_text())
    return box


def _root(sb: Sandbox) -> Path:
    return Path(sb.extra_env["DIAG_ROOT"])


def _calls(sb: Sandbox) -> str:
    calls = sb.root / "home" / "calls"
    return calls.read_text() if calls.exists() else ""


def test_it_opens_with_a_key_that_runs_one_program(sb: Sandbox, tmp_path: Path) -> None:
    public = _key(tmp_path, "sesiones")
    done = sb.run("diag-account.sh", "on", str(public))
    assert done.returncode == 0, done.stdout + done.stderr
    root = _root(sb)
    assert (root / "etc/ssh/predigol-diag.keys").read_text() == f'restrict,command="/usr/local/bin/predigol-diag-shell" {public.read_text().strip()}\n'
    for source, installed in PROGRAMS:
        assert (root / "usr/local/bin" / installed).read_bytes() == (BIN / source).read_bytes()
    assert {path.name for path in (root / "etc/systemd/system").iterdir()} == set(UNITS)
    assert "Match User predigol-diag" in (root / "etc/ssh/sshd_config.d/60-predigol-diag.conf").read_text()
    calls = _calls(sb)
    assert "usermod -p *" in calls and "systemctl reload ssh" in calls and f"systemctl enable --now {STARTED}" in calls
    # its password: made here, in its own file, and PostgreSQL is given a verifier and never the password
    secret = (root / "var/lib/predigol-diag/pgpass").read_text().strip()
    assert re.fullmatch(r"/run/predigol-diag:5432:fbi:predigol_readonly:[0-9a-f]{48}", secret)
    sql = (sb.root / "home/sql").read_text()
    assert "SCRAM-SHA-256$4096:" in sql and secret.rsplit(":", 1)[1] not in sql + done.stdout + done.stderr + calls
    # and again, with nothing to do: the same key, the same password
    again = sb.run("diag-account.sh", "on")
    assert again.returncode == 0, again.stdout + again.stderr
    assert (root / "var/lib/predigol-diag/pgpass").read_text().strip() == secret
    assert (root / "etc/ssh/predigol-diag.keys").read_text().count("\n") == 1


@pytest.mark.parametrize(("what", "says"), [
    ("root", "that key already opens root"),
    ("rsa", "not an ed25519 PUBLIC key"),
    ("options", "not an ed25519 PUBLIC key"),
    ("private", "exactly one public key"),
    ("two", "exactly one public key"),
    ("junk", "not an ed25519 PUBLIC key"),
    ("none", "it has no key yet"),
])
def test_a_key_that_will_not_do_is_refused_before_anything_is_made(sb: Sandbox, tmp_path: Path, what: str, says: str) -> None:
    good = _key(tmp_path, "sesiones").read_text()
    offered = tmp_path / "offered.pub"
    offered.write_text({"root": (tmp_path / "dueno.pub").read_text(), "options": 'command="/bin/bash" ' + good, "private": (tmp_path / "sesiones").read_text(),
                        "two": good + good, "junk": "ssh-ed25519 $(touch /tmp/x)\n", "none": "", "rsa": ""}[what])
    if what == "rsa":
        offered = _key(tmp_path, "vieja", "rsa")
    done = sb.run("diag-account.sh", "on", *([] if what == "none" else [str(offered)]))
    assert done.returncode == 1 and says in done.stdout, done.stdout + done.stderr
    root = _root(sb)
    assert not list((root / "etc/ssh/sshd_config.d").iterdir()) and not (root / "etc/ssh/predigol-diag.keys").exists() and not list((root / "usr/local/bin").iterdir())
    assert "useradd" not in _calls(sb) and "systemctl" not in _calls(sb)


@pytest.mark.parametrize("trouble", ["sshd.touches.root", "sshd.bad"])
def test_the_file_for_sshd_goes_if_it_would_change_anything_for_root(sb: Sandbox, tmp_path: Path, trouble: str) -> None:
    (sb.root / "home" / trouble).touch()
    done = sb.run("diag-account.sh", "on", str(_key(tmp_path, "sesiones")))
    assert done.returncode == 1 and "treat root differently" in done.stdout, done.stdout + done.stderr
    assert not list((_root(sb) / "etc/ssh/sshd_config.d").iterdir())
    assert "systemctl reload ssh" not in _calls(sb)


def test_it_closes_at_once_and_opens_again_with_the_same_file(sb: Sandbox, tmp_path: Path) -> None:
    public = _key(tmp_path, "sesiones")
    assert sb.run("diag-account.sh", "on", str(public)).returncode == 0
    done = sb.run("diag-account.sh", "off")
    assert done.returncode == 0, done.stdout + done.stderr
    root = _root(sb)
    assert not (root / "etc/ssh/predigol-diag.keys").exists() and (root / "etc/ssh/predigol-diag.keys.off").exists()
    calls = _calls(sb)
    assert "ALTER ROLE predigol_readonly NOLOGIN" in calls and "pkill -KILL -u predigol-diag" in calls
    assert f"systemctl disable --now {STARTED}" in calls and "systemctl stop predigol-diag-pg.service predigol-diag-measure@*.service" in calls
    assert "docker ps --quiet --filter label=predigol.measure --all" in calls and "docker rm --force 0123456789ab" in calls, "what it was measuring ends with it"
    assert sb.run("diag-account.sh", "on").returncode == 1, "without a key it stays closed"
    assert sb.run("diag-account.sh", "on", str(public)).returncode == 0
    assert (sb.root / "home/sql").read_text().count("ALTER ROLE predigol_readonly WITH LOGIN") == 2, "its database login opens again"


def test_its_status_does_not_speak_of_a_snapshot_nobody_took(sb: Sandbox, tmp_path: Path) -> None:
    closed = sb.run("diag-account.sh", "status")
    assert closed.returncode == 0 and "user: does not exist" in closed.stdout and "none yet" in closed.stdout, closed.stdout + closed.stderr
    assert "min ago" not in closed.stdout, "production said «the last one 0 min ago» with the account closed (23-dic-2026)"
    assert sb.run("diag-account.sh", "on", str(_key(tmp_path, "sesiones"))).returncode == 0
    taken = _root(sb) / "var/lib/predigol-diag/snapshots/status.txt"
    taken.parent.mkdir(exist_ok=True)
    taken.write_text("a snapshot\n")
    os.utime(taken, (time.time() - 7 * 60 - 5,) * 2)
    assert "the last one 7 min ago" in sb.run("diag-account.sh", "status").stdout


def test_the_pieces_say_the_same_of_each_other() -> None:
    account = (BIN / "diag-account.sh").read_text(encoding="utf-8")
    shell = (BIN / "predigol-diag-shell").read_text(encoding="utf-8")
    snapshot = (BIN / "diag-snapshot.sh").read_text(encoding="utf-8")
    measure = (BIN / "diag-measure").read_text(encoding="utf-8")
    socket, service, asking, answering = ((KIT / "systemd" / "diag" / name).read_text(encoding="utf-8") for name in UNITS[:4])

    def constant(text: str, name: str) -> str:
        found = re.search(rf"^{name}=\"?([^\s\"]+)", text, re.M)
        assert found, name
        return found[1]

    home, run = constant(account, "HOME_DIR"), constant(account, "SOCKET_DIR")
    assert constant(shell, "DIAG_DIR") == home and f"DIAG_DIR=\"${{PREDIGOL_DIAG_DIR:-{home}}}\"" in snapshot
    assert constant(shell, "PGPASS") == f"{home}/pgpass" and constant(account, "PGPASS") == "$HOME_DIR/pgpass"
    assert constant(shell, "PG_HOST") == run and f"ListenStream={run}/.s.PGSQL.5432" in socket
    assert "SocketGroup=predigol-diag" in socket and "SocketMode=0660" in socket
    assert constant(shell, "SANITIZE") == "/usr/local/bin/predigol-diag-sanitize"
    assert constant(shell, "PG_USER") == constant(account, "ROLE") == "predigol_readonly"
    # the measurements (SEG-033): the same folder, the same socket, the same login and the same programs in the four places that name them
    assert constant(shell, "MEASURE") == "/usr/local/bin/predigol-diag-measure" and "ExecStart=/usr/local/bin/predigol-diag-measure serve" in answering
    assert 'SOCKET = os.environ.get("PREDIGOL_MEASURE_SOCKET", "/run/predigol-diag-measure/ask")' in measure and "ListenStream=/run/predigol-diag-measure/ask" in asking
    assert "SocketGroup=predigol-diag" in asking and "SocketMode=0660" in asking and "Accept=yes" in asking
    assert '"/var/lib/predigol-diag-measure"' in measure and "StateDirectory=predigol-diag-measure" in answering
    assert '--find "$R/var/lib/predigol-diag-measure/results"' in account
    assert f'PG_DIR = "{run}"' in measure and f'PGPASS = "{home}/pgpass"' in measure and "predigol_readonly@/fbi" in measure
    assert 'LABEL = "predigol.measure"' in measure and "--filter label=predigol.measure" in account
    assert 'SANITIZE = os.environ.get("PREDIGOL_DIAG_SANITIZE", "/usr/local/bin/predigol-diag-sanitize")' in measure
    assert "ExecStart=/usr/local/bin/predigol-diag-pg-proxy run" in service and "DynamicUser=yes" in service
    assert 'diag) shift; exec "$BIN/diag-account.sh" "$@" ;;' in (BIN / "predigolctl").read_text(encoding="utf-8")
    # the file for sshd names this account and nobody else, and gives the rest of the file back
    dropin = account.split("<<'CONF'\n", 1)[1].split("\nCONF\n", 1)[0].splitlines()
    assert [line for line in dropin if line.startswith("Match")] == ["Match User predigol-diag", "Match all"] and dropin[-1] == "Match all"


def test_nothing_of_the_account_stops_with_docker_and_verify_notices_what_has_stopped() -> None:
    """With Docker down is when what the account reads matters most: a unit that Requires docker.service does not run then, and its timer dies without a word."""
    units = {unit: (KIT / "systemd" / "diag" / unit).read_text(encoding="utf-8") for unit in UNITS}
    assert not [unit for unit, text in units.items() if re.search(r"^(Requires|BindsTo|Requisite|PartOf)=.*docker", text, re.MULTILINE)]
    verify = (BIN / "diag-account.sh").read_text(encoding="utf-8").split("\ncmd_verify() {", 1)[1]
    assert """for unit in "${STARTED[@]}"; do check "$unit is running" 'systemctl is-active --quiet "$unit"'; done""" in verify  # one by one: with several, one is enough for it
    assert "snapshots/status.txt" in verify


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_the_scripts_are_clean_for_shellcheck() -> None:
    names = ("diag-account.sh", "diag-snapshot.sh", "predigol-diag-shell", "diag-pg-proxy.sh")
    done = subprocess.run(["shellcheck", "-S", "warning", "-x", "-P", str(KIT), *(str(BIN / name) for name in names)], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout
