"""SEG-035: what a session writes by hand on the server, without a console of root (deploy/vps/tasks.conf, bin/task.sh and the `task` of bin/predigol-switch).

What the list may hold; a run, for real, on a folder that plays the server, with stand-ins for docker, systemd and curl; and what the key of the sessions can ask for.
"""

from __future__ import annotations

import json
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
BACKEND = KIT.parents[1]
ROWS = [line.split(None, 3) for line in (KIT / "tasks.conf").read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]
PASSWORD, LAB = "clave-inventada-de-la-base-0001", "clave-inventada-del-laboratorio-0001"

# --- the list -------------------------------------------------------------------------------------------------------------------------------


def test_a_line_of_the_list_is_a_script_of_the_package_its_minutes_its_key_and_a_reason() -> None:
    assert len({row[0] for row in ROWS}) == len(ROWS) > 0
    for script, minutes, key, what in ROWS:
        source = (BACKEND / "scripts" / f"{script}.py").read_text(encoding="utf-8")
        assert "if __name__ ==" in source, script
        assert 1 <= int(minutes) <= 120 and key in ("-", "lab") and len(what) > 8, script
        assert key != "lab" or re.search(r"\bLAB\b", source), f"{script}: why the key of the LAB?"


def test_no_script_of_the_list_is_about_the_accounts_the_readers_or_the_server() -> None:
    names = {row[0] for row in ROWS}
    others = {"accounts", "create_user", "loadtest_accounts", "legal_texts", "email_test", "qa_messenger", "vapid_keys", "synthetic_journey", "db_maintenance", "inplay_cleanup",
              "raw_transfer", "backup", "migration", "search_index", "pipeline", "notify"}  # fmt: skip
    assert not names & others
    for name in names:
        assert not re.search(r"\b(?:auth|customer)\.[a-z_]+", (BACKEND / "scripts" / f"{name}.py").read_text(encoding="utf-8")), name


# --- a run, for real, on a folder that plays the server -------------------------------------------------------------------------------------------

pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")

DOCKER = r'''#!@python@ -I
"""Docker as task.sh meets it: the container of a script says what it was told, and ends as the test wants."""
import json, os, pathlib, sys, time
home = pathlib.Path("@home@")
args = sys.argv[1:]
with open(home / "calls", "a") as fh: fh.write(json.dumps(args) + "\n")
if "run" in args and "task" in args:
    if (home / "hangs").exists():
        (home / "running").touch()
        while not (home / "gone").exists(): time.sleep(0.02)
        sys.exit(143)
    print("hecho: 3 filas"); print("huella", "ab12" * 16); print("la base es postgresql://predigol_worker:@password@@postgres:5432/fbi"); print("la clave es", os.environ["FBI_AI_KEY_ANTHROPIC_LAB"] if "FBI_AI_KEY_ANTHROPIC_LAB" in args else "ninguna")
    sys.exit(int((home / "code").read_text()) if (home / "code").exists() else 0)
if args[:2] == ["rm", "-f"] and (home / "running").exists(): (home / "gone").touch()
'''
STUBS = {
    "systemctl": """case "$*" in
      *is-active*) [[ -e "@home@/unit" ]] && echo active || { echo inactive; exit 3; } ;;
      stop*) kill -TERM "$(cat "@home@/unit")"; for _ in $(seq 200); do [[ -e "@home@/unit" ]] || exit 0; @sleep@ 0.05; done; exit 1 ;; esac""",
    # what systemd does with a run: a process of its own, that ends with all of its children when it is stopped
    "systemd-run": """
    for a in "$@"; do shift; [[ "$a" != -- ]] || break; done
    [[ ! -e "@home@/no.unit" ]] || exit 1
    [[ ! -e "@home@/dies" ]] || exit 0
    touch "@home@/unit"
    ( setsid "$@" < /dev/null > "@home@/journal" 2>&1 & echo $! > "@home@/unit"; wait $!; rm -f "@home@/unit" ) > /dev/null 2>&1 &""",
    "pgrep": '[[ -e "@home@/moving" ]]',
    "curl": """cat > /dev/null; case "$*" in *text=*) echo "${*#*text=}" >> "@home@/told" ;; esac""",
    "sleep": "exec @sleep@ 0.05",
}
WHY = "Lo decidió el dueño el 23-dic, para la prueba"


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    home = tmp_path / "home"
    fill = {"home": str(home), "python": sys.executable, "sleep": shutil.which("sleep") or "/usr/bin/sleep", "password": PASSWORD}
    for name, text in {"docker": DOCKER, **{name: f"#!/usr/bin/env bash\n{body}\n" for name, body in STUBS.items()}}.items():
        for token, value in fill.items():
            text = text.replace(f"@{token}@", value)
        (box.stubs / name).write_text(text)
        (box.stubs / name).chmod(0o755)
    settings = tmp_path / "app.env"
    settings.write_text(f"FBI_AI_KEY_ANTHROPIC_LAB={LAB}\n")
    box.set_env(PREDIGOL_DATA=str(box.data), PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1", POSTGRES_WORKER_PASSWORD=PASSWORD)
    box.extra_env.update(TASK_UID=str(tmp_path.stat().st_uid), TASK_WAIT="30", TASK_FREE_MB="0", PREDIGOL_DIAG_SECRET_FILES=f"{box.env_file}:{settings}",
                         PREDIGOL_DIAG_SALT_FILE=str(tmp_path / "salt"))  # fmt: skip
    return box


Order = Callable[..., tuple[int, str]]


@pytest.fixture
def task(sb: Sandbox) -> Order:
    def order(*args: str, **env: str) -> tuple[int, str]:
        done = sb.run("task.sh", *args, **env)
        assert PASSWORD not in done.stdout + done.stderr and LAB not in done.stdout + done.stderr
        return done.returncode, done.stdout + done.stderr

    return order


def _home(sb: Sandbox) -> Path:
    return sb.root / "home"


def _told(sb: Sandbox) -> str:
    told = _home(sb) / "told"
    return told.read_text() if told.exists() else ""


def _runs(sb: Sandbox) -> list[list[str]]:
    calls = _home(sb) / "calls"
    return [c for c in map(json.loads, calls.read_text().splitlines() if calls.exists() else []) if "run" in c]


def _book(sb: Sandbox) -> list[dict[str, object]]:
    book = sb.state / "tasks.jsonl"
    return [json.loads(line) for line in book.read_text().splitlines()] if book.exists() else []


def test_a_script_runs_in_its_own_container_and_stays_written(sb: Sandbox, task: Order) -> None:
    phrase = "FIRMO la prueba, «con comillas», $HOME y `id`; --y más"
    code, said = task("run", "ia_protocols", "sign", "--key", "AD-K02", "--reason", phrase, "", "--confirm-owner", "--why", WHY)
    assert code == 0, said
    assert "hecho: 3 filas" in said and "huella " + "ab12" * 16 in said, "what was asked for comes whole, and without the secrets of the server"
    [call] = _runs(sb)
    options, words = call[: call.index("task")], call[call.index("task") :]
    assert words == ["task", "--kill-after=10", "600", "python", "-m", "scripts.ia_protocols", "sign", "--key", "AD-K02", "--reason", phrase, "", "--confirm-owner"], "as they were said"
    assert {"--rm", "--no-deps", "-T"} <= set(options) and options[-2:] == ["--entrypoint", "timeout"], "and no key of the LAB, which it does not need"
    # it stays written from the moment it starts; one that ends well is not told, the weekly summary counts it (OPS-039)
    first, last = _book(sb)
    assert (first["ended"], first["code"]) == ("", None) and first["job"] == last["job"] and last["ended"]
    assert (last["script"], last["words"], last["why"], last["code"]) == ("ia_protocols", ["sign", "--key", "AD-K02", "--reason", phrase, "", "--confirm-owner"], WHY, 0)
    assert not _told(sb)
    kept = sb.state / "task" / f"{last['job']}.txt"
    assert kept.stat().st_mode & 0o777 == 0o600 and PASSWORD not in kept.read_text() and not list(kept.parent.glob("*.raw"))
    assert task("out", str(last["job"]), "1") == (0, "la clave es ninguna\n") and "bien  ia_protocols sign" in task("status")[1]


def test_the_key_of_the_lab_is_only_for_who_the_list_says_and_never_in_an_argument(sb: Sandbox, task: Order) -> None:
    code, said = task("run", "ia_probe", "status", "--why", WHY)
    assert code == 0 and "la clave es <masked>" in said, "it had it, and it is not shown"
    [call] = _runs(sb)
    assert call[call.index("-e") + 1] == "FBI_AI_KEY_ANTHROPIC_LAB" and LAB not in json.dumps(call)


@pytest.mark.parametrize(("code", "how"), [(1, "MAL: salida 1"), (124, "NO ACABÓ: se le terminó el tiempo"), (137, "PARADA antes de acabar")])
def test_a_script_that_ends_badly_says_so(sb: Sandbox, task: Order, code: int, how: str) -> None:
    (_home(sb) / "code").write_text(str(code))
    rc, said = task("run", "venue_geo", "link", "--apply", "--why", WHY)
    assert rc == 3 and f"el guion terminó con {code}" in said and "hecho: 3 filas" in said
    assert _book(sb)[-1]["code"] == code and f"Una tarea del servidor falló: {WHY[0].lower() + WHY[1:]}. Díselo a Seguridad.\nvenue_geo link --apply: {how}\n" in _told(sb)


@pytest.mark.parametrize(("words", "says"), [
    (["create_user", "x"], "No está en la lista"), (["accounts"], "No está en la lista"), (["../venue_geo"], "No está en la lista"), (["venue_geo.py"], "No está en la lista"), (["MINUTES"], "No está"),
    (["venue_geo", "load", "--snapshot", "/etc/passwd"], "solo puede ser de /task"), (["venue_geo", "load", "--snapshot=/proc/self/environ"], "solo puede ser de /task"),
    (["venue_geo", "load", "--snapshot", "/task/../etc/passwd"], "solo puede ser de /task"), (["venue_geo", "load", "--snapshot", "../../proc/self/environ"], "solo puede ser de /task"),
    (["ia_protocols", "list", "--dsn", "x"], "--dsn no se admite"), (["ia_protocols", "list", "--ds=x"], "--dsn no se admite"), (["ia_protocols", "list", "--d", "x"], "--dsn no se admite"),
    (["venue_geo", "a\nb"], "no es texto"), (["venue_geo", "x" * 601], "demasiado larga"), (["venue_geo", *["x"] * 61], "demasiadas palabras"),
])  # fmt: skip
def test_what_is_not_run(sb: Sandbox, task: Order, words: list[str], says: str) -> None:
    code, said = task("run", *words, "--why", WHY)
    assert code == 1 and says in said and not _runs(sb) and not _book(sb) and not _told(sb), said


@pytest.mark.parametrize("why", [[], ["--why"], ["--why", "corto"], ["--why", "x" * 301], ["--why", "una\nlínea de más"]])
def test_nothing_runs_without_a_reason(sb: Sandbox, task: Order, why: list[str]) -> None:
    code, said = task("run", "venue_geo", "status", *why)
    assert code == 1 and "Falta el motivo" in said and not _runs(sb)


def test_an_option_that_only_looks_like_the_forbidden_one_goes(sb: Sandbox, task: Order) -> None:
    assert task("run", "venue_geo", "load", "--snapshot", "/task/wd.json", "--dem", "--days=14", "--note", "córners/tarjetas: y/o 3..5", "--why", WHY)[0] == 0
    assert _runs(sb)[0][-6:] == ["--snapshot", "/task/wd.json", "--dem", "--days=14", "--note", "córners/tarjetas: y/o 3..5"]


@pytest.mark.parametrize(("trouble", "env", "says"), [("moving", {}, "un despliegue está cambiando los servicios"), (None, {"TASK_FREE_MB": "99999999"}, "hacen falta 99999999"), ("no.unit", {}, "No se pudo empezar"), ("dies", {}, "No llegó a correr")])
def test_when_it_cannot_be_done_now_nothing_runs(sb: Sandbox, task: Order, trouble: str | None, env: dict[str, str], says: str) -> None:
    if trouble:
        (_home(sb) / trouble).touch()
    code, said = task("run", "venue_geo", "status", "--why", WHY, **env)
    assert code == 1 and says in said and not _runs(sb)


def test_one_at_a_time_it_goes_on_without_the_connection_and_it_can_be_ended(sb: Sandbox, task: Order) -> None:
    (_home(sb) / "hangs").touch()
    code, said = task("run", "venue_geo", "fetch", "--out", "/task/wd.json", "--why", WHY, TASK_WAIT="0")
    assert code == 5 and "Sigue en marcha" in said
    until = time.time() + 10
    while not (_home(sb) / "running").exists() and time.time() < until:
        time.sleep(0.02)
    assert task("run", "venue_geo", "status", "--why", WHY) == (1, "Ya hay una tarea en marcha: task status\n")
    assert "En marcha:" in task("status")[1] and "sin terminar  venue_geo fetch" in task("log")[1] and not _told(sb)
    code, said = task("stop")
    assert code == 0 and "PARADA  venue_geo fetch" in said, said
    assert _book(sb)[-1]["code"] == 143, "it is never taken for a good end"
    assert not _told(sb), "whoever stops it knows"
    calls = (_home(sb) / "calls").read_text()
    assert calls.count('["rm", "-f", "predigol-task"]') == 2 and "pg_terminate_backend" in calls, "nothing of it is left, in docker or in the database"
    assert task("stop") == (1, "No hay ninguna tarea en marcha\n") and "En marcha" not in task("status")[1]


def test_without_the_sanitizer_nothing_is_kept(sb: Sandbox, task: Order) -> None:
    code, said = task("run", "venue_geo", "status", "--why", WHY, PREDIGOL_DIAG_SECRET_FILES="/nowhere")
    assert code == 0 and "hecho: 3 filas" not in said and "no se pudo limpiar lo que imprimió" in said


def test_the_last_fifty_are_kept(sb: Sandbox, task: Order) -> None:
    folder = sb.state / "task"
    folder.mkdir(parents=True)
    for n in range(60):
        (folder / f"venue_geo-20261201T0000{n:02d}Z.txt").write_text("x\n")
    (folder / "venue_geo-20261130T000000Z.raw").write_text("a restart of the server cut this one\n")
    assert task("run", "venue_geo", "status", "--why", WHY)[0] == 0
    assert len(list(folder.glob("*.txt"))) == 50 and not list(folder.glob("*.raw"))
    assert "No queda nada" in "".join(task("out", f"venue_geo-20261201T0000{n:02d}Z")[1] for n in range(60))


def test_the_folder_of_the_files(sb: Sandbox, task: Order, tmp_path: Path) -> None:
    def send(name: str, body: bytes) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(["bash", str(BIN / "task.sh"), "put", name], input=body, env=sb.env(), capture_output=True, timeout=30, check=False)

    body = b'{"query_version": "x"}\n'
    done = send("wd_1.json", body)
    print_of = subprocess.run(["sha256sum"], input=body, capture_output=True, check=True).stdout.split()[0].decode()
    assert done.returncode == 0 and f"/task/wd_1.json  {len(body)} bytes  sha256 {print_of}" in done.stdout.decode()
    kept = sb.data / "tasks" / "wd_1.json"
    assert kept.read_bytes() == body and kept.stat().st_mode & 0o777 == 0o600 and not list((sb.state / "task").glob(".put*"))
    assert print_of in task("files")[1] and task("get", "wd_1.json") == (0, body.decode())
    for name in ("../x", ".oculto", "a/b", "", "a b", "x" * 90):
        assert send(name, body).returncode in (1, 2)
        assert task("get", name)[0] in (1, 2) and task("rm", name)[0] in (1, 2)
    assert send("vacio.json", b"").returncode == 1 and not (sb.data / "tasks" / "vacio.json").exists()
    # a script could leave a link in the folder: root does not follow it, neither to read nor to write
    (tmp_path / "ajeno").write_text("de otro\n")
    (sb.data / "tasks" / "enlace").symlink_to(tmp_path / "ajeno")
    assert task("get", "enlace")[0] == 1 and task("rm", "enlace")[0] == 1
    assert send("enlace", body).returncode == 0 and (tmp_path / "ajeno").read_text() == "de otro\n" and not (sb.data / "tasks" / "enlace").is_symlink()
    assert task("rm", "wd_1.json")[0] == 0 and not kept.exists()


# --- what the key of the sessions can ask for -----------------------------------------------------------------------------------------------------


@pytest.fixture
def door(tmp_path: Path) -> Callable[[str], tuple[int, list[str], str, str]]:
    """The program of the key, with stand-ins for what it calls: its exit, the arguments it handed over, what it said and what it wrote to the journal."""
    (tmp_path / "task").write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{tmp_path}/argv"\n')
    (tmp_path / "logger").write_text(f'#!/usr/bin/env bash\necho "$*" >> "{tmp_path}/journal"\n')
    text = (BIN / "predigol-switch").read_text(encoding="utf-8")
    text = text.replace("TASK=/opt/predigol/backend/deploy/vps/bin/task.sh", f"TASK={tmp_path}/task").replace("LOGGER=/usr/bin/logger", f"LOGGER={tmp_path}/logger")
    (tmp_path / "door").write_text(text)
    for name in ("task", "logger", "door"):
        (tmp_path / name).chmod(0o755)

    def ask(order: str) -> tuple[int, list[str], str, str]:
        for name in ("argv", "journal"):
            (tmp_path / name).unlink(missing_ok=True)
        done = subprocess.run([str(tmp_path / "door")], env={"SSH_ORIGINAL_COMMAND": order, "SSH_CONNECTION": "192.0.2.7 1 192.0.2.1 22"}, capture_output=True, text=True, timeout=30, check=False)
        argv, journal = tmp_path / "argv", tmp_path / "journal"
        return done.returncode, argv.read_text().splitlines() if argv.exists() else [], done.stdout + done.stderr, journal.read_text() if journal.exists() else ""

    return ask


JOB = "venue_geo-20261223T172835Z"


@pytest.mark.parametrize(("order", "argv"), [
    ("task list", ["list"]), ("task status", ["status"]), ("task stop", ["stop"]), ("task files", ["files"]), ("task log", ["log"]), ("task log 50", ["log", "50"]),
    (f"task out {JOB}", ["out", JOB]), (f"task out {JOB} 5000", ["out", JOB, "5000"]), ("task put wd_1.json", ["put", "wd_1.json"]), ("task get plan.json", ["get", "plan.json"]), ("task rm wd_1.json", ["rm", "wd_1.json"]),
    ("task run venue_geo link --apply --why Lo dijo el dueño", ["run", "venue_geo", "link", "--apply", "--why", "Lo dijo el dueño"]),
    ("task run ia_protocols sign --reason 'FIRMO $(id) `id` \"AD-K02\"' --confirm-owner --why \"Lo dijo el dueño\"",
     ["run", "ia_protocols", "sign", "--reason", 'FIRMO $(id) `id` "AD-K02"', "--confirm-owner", "--why", "Lo dijo el dueño"]),
    ("task run venue_geo decide 17 accept --note '' --why Lo dijo el dueño; $(rm -rf /) --why otra", ["run", "venue_geo", "decide", "17", "accept", "--note", "", "--why", "Lo dijo el dueño; $(rm -rf /) --why otra"]),
])  # fmt: skip
def test_what_the_key_can_ask_for(door: Callable[[str], tuple[int, list[str], str, str]], order: str, argv: list[str]) -> None:
    code, handed, _, journal = door(order)
    assert (code, handed) == (0, argv) and "ALLOWED" in journal and "from=192.0.2.7" in journal


@pytest.mark.parametrize("order", [
    "task", "task work x 1 - y z", "task bash", "task run", "task run --why nada de nada", "task run venue_geo", "task run venue_geo link --apply", "task run venue_geo --why", "task run ../x --why porque sí",
    "task run VENUE --why porque sí", "task run 'venue_geo --why porque sí", "task list x", "task status --why porque sí", "task stop now", "task files /etc", "task log 0", "task log 5000", "task out", "task out venue_geo",
    f"task out {JOB} x", f"task out ../{JOB}", "task put", "task put ../x", "task put a b", "task get /etc/passwd", "task get .x", "task rm a/b", "tasks list", "task run venue_geo " + "x " * 70 + "--why porque sí",
    "task run venue_geo " + "x" * 6000 + " --why porque sí", "task run venue_geo a\nb --why porque sí",
])  # fmt: skip
def test_what_it_cannot(door: Callable[[str], tuple[int, list[str], str, str]], order: str) -> None:
    code, handed, said, journal = door(order)
    assert (code, handed) == (2, []) and "order refused" in said and "REJECTED" in journal


def test_the_pieces_say_the_same_of_each_other() -> None:
    gate, ctl, script = (((BIN / name).read_text(encoding="utf-8")) for name in ("predigol-switch", "predigolctl", "task.sh"))
    assert "TASK=/opt/predigol/backend/deploy/vps/bin/task.sh" in gate and 'task) shift; exec "$BIN/task.sh" "$@" ;;' in ctl
    assert "UNIT=predigol-task" in script and "container_name: predigol-task" in (KIT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "|task|" in (BIN / "rotate-db-passwords.sh").read_text(encoding="utf-8"), "the passwords of the database do not change under one"
    assert signal.SIGTERM + 128 == 143


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_the_script_is_clean_for_shellcheck() -> None:
    done = subprocess.run(["shellcheck", "-S", "warning", "-x", "-P", str(KIT), str(BIN / "task.sh")], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout
