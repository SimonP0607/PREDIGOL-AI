"""SEG-037: the LAB opens and closes with an order, without a console of root (deploy/vps/bin/lab.sh and the `lab` of bin/predigol-switch).

What an opening is, who knows of it, and that without one there is no gate. What the gate itself lets through is in test_lab_gate.py, and how a measurement asks for it in
test_diag_measure.py.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fbi.ai import lab_gate
from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
KEY, PASSWORD = "clave-inventada-del-laboratorio-0001", "clave-inventada-de-la-base-0001"
JOB = "once-20261223T183000Z-9f3a"
WHY = "Muestra de la crónica v4 antes de fusionar"
pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")

DOCKER = r'''#!@python@ -I
"""Docker as lab.sh meets it: the gate leaves its socket in the folder it was given."""
import json, os, pathlib, socket, sys, time
home = pathlib.Path("@home@")
args = sys.argv[1:]
with open(home / "calls", "a") as fh: fh.write(json.dumps(args) + "\n")
if "run" in args and "lab-gate" in args:
    if (home / "no.start").exists(): print("no hay sitio: por esto", file=sys.stderr); sys.exit(1)
    if not (home / "mute").exists() and not (home / "dies").exists():
        os.chdir(args[args.index("--volume") + 1].split(":")[0]); socket.socket(socket.AF_UNIX).bind("claude.sock")
    (home / "key").write_text(os.environ.get("FBI_AI_KEY_ANTHROPIC_LAB", "") if "FBI_AI_KEY_ANTHROPIC_LAB" in args else "ninguna")
elif "psql" in args: print("12 llamadas, 0.43 USD")
elif args[0] == "ps":
    if (home / "busy").exists(): print("0123456789ab")
elif args[0] == "kill":
    if not (home / "slow").exists(): (home / "busy").unlink()
elif args[0] == "logs":
    print("Traceback: por esto", flush=True)
    if not (home / "dies").exists(): time.sleep(60)
'''
Order = Callable[..., tuple[int, str, str]]


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    home = tmp_path / "home"
    for name, text in {"docker": DOCKER, "curl": '#!/usr/bin/env bash\ncat > /dev/null\ncase "$*" in *text=*) echo "${*#*text=}" >> "@home@/told" ;; esac\n'}.items():
        (box.stubs / name).write_text(text.replace("@home@", str(home)).replace("@python@", sys.executable))
        (box.stubs / name).chmod(0o755)
    (tmp_path / "app.env").write_text(f"FBI_AI_KEY_ANTHROPIC_LAB={KEY}\n")
    box.set_env(PREDIGOL_DATA=str(box.data), PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1", POSTGRES_WORKER_PASSWORD=PASSWORD)
    box.extra_env.update(LAB_UID=str(os.getuid()), LAB_GID=str(os.getgid()), LAB_READY="1", LAB_LAST="2")
    return box


@pytest.fixture
def lab(sb: Sandbox) -> Order:
    def order(*args: str) -> tuple[int, str, str]:
        done = sb.run("lab.sh", *args)
        assert KEY not in done.stdout + done.stderr and PASSWORD not in done.stdout + done.stderr
        return done.returncode, done.stdout, done.stderr

    return order


def _home(sb: Sandbox) -> Path:
    return sb.root / "home"


def _told(sb: Sandbox) -> list[str]:
    told = _home(sb) / "told"
    return told.read_text().splitlines() if told.exists() else []


def _calls(sb: Sandbox, word: str) -> list[list[str]]:
    calls = _home(sb) / "calls"
    return [c for c in map(json.loads, calls.read_text().splitlines() if calls.exists() else []) if word in c]


def _book(sb: Sandbox) -> list[dict[str, object]]:
    return [json.loads(line) for line in (sb.state / "lab.jsonl").read_text().splitlines()]


def test_it_opens_for_so_much_and_for_so_long_and_the_owner_knows(sb: Sandbox, lab: Order, tmp_path: Path) -> None:
    assert lab("status")[1].startswith("Cerrado")
    code, said, _ = lab("open", "--usd", "3", "--hours", "6", "--why", WHY)
    assert code == 0 and "hasta 3 USD" in said, said
    [opening] = _book(sb)
    began, until = (datetime.fromisoformat(str(opening[k])) for k in ("at", "until"))
    assert opening["order"] == "open" and opening["usd"] == 3 and opening["why"] == WHY
    assert until - began == timedelta(hours=6) and abs(datetime.now(UTC) - began) < timedelta(minutes=1)
    colombia = (until - timedelta(hours=5)).strftime("%d-%m a las %H:%M")
    [opened, why] = _told(sb)
    assert colombia in said and re.search(r"Se abrió una prueba con IA, hasta (mañana a )?las? \d{1,2}:\d\d [ap]\. m\. y 3 dólares como mucho\.$", opened) and why == WHY.rstrip(".") + "."
    code, said, _ = lab("status")
    assert code == 0 and "Abierto" in said and "Van 12 llamadas, 0.43 USD" in said and WHY in said
    asked = _calls(sb, "psql")[-1]
    assert f"agent = '{lab_gate.AGENT}' AND at >= '{opening['at']}'" in " ".join(asked) and "SET default_transaction_read_only = on" in asked
    code, said, _ = lab("open", "--usd", "20", "--why", WHY)
    assert code == 1 and "Ya está abierto" in said and len(_book(sb)) == 1, "what was allowed does not change without a new line that says so"
    (_home(sb) / "busy").touch()
    code, said, _ = lab("close")
    assert code == 0 and said == "Cerrado: 12 llamadas, 0.43 USD\n" and _told(sb)[2].endswith("La prueba con IA terminó: 12 llamadas, 0.43 USD.")
    [ended] = _calls(sb, "kill")
    assert ended == ["kill", "--signal", "TERM", "0123456789ab"], "the gate that was open writes its last call and goes"
    assert lab("close")[0] == 1 and lab("status")[1].startswith("Cerrado") and [b["order"] for b in _book(sb)] == ["open", "close"]
    for name in ("busy", "slow"):
        (_home(sb) / name).touch()
    assert lab("open", "--usd", "1", "--why", WHY)[0] == 0
    assert lab("close")[1] == "Cerrado: 12 llamadas, 0.43 USD, y una llamada que no ha acabado\n"
    assert datetime.fromisoformat(str(_book(sb)[2]["until"])) - datetime.fromisoformat(str(_book(sb)[2]["at"])) == timedelta(hours=24)


def test_it_lasts_what_was_asked_whatever_second_it_opens_in(sb: Sandbox, lab: Order) -> None:
    """SEG-048: the clock was read twice, and in between the second could change: 5 h 59 min 59 s, and this file red once in a while (28 Dec 2026). Here it changes every time."""
    (sb.stubs / "date").write_text(
        f'#!/usr/bin/env bash\nn=$(( $(cat "{_home(sb)}/looks" 2> /dev/null || echo 0) + 1 )); echo "$n" > "{_home(sb)}/looks"\n'
        'case " $* " in *" -d +"*) exec "$REAL_DATE" "$@" ;; *" -d "*) exec "$REAL_DATE" "$@" ;; esac\nexec "$REAL_DATE" -d "@$(( $("$REAL_DATE" +%s) + n ))" "$@"\n'
    )
    assert lab("open", "--usd", "1", "--hours", "6", "--why", WHY)[0] == 0
    [opening] = _book(sb)
    assert datetime.fromisoformat(str(opening["until"])) - datetime.fromisoformat(str(opening["at"])) == timedelta(hours=6)


@pytest.mark.parametrize("words", [
    ["--why", WHY], ["--usd", "0", "--why", WHY], ["--usd", "21", "--why", WHY], ["--usd", "2.5", "--why", WHY], ["--usd", "-1", "--why", WHY], ["--usd", "3$(id)", "--why", WHY],
    ["--usd", "3", "--hours", "0", "--why", WHY], ["--usd", "3", "--hours", "73", "--why", WHY], ["--usd", "3", "--hours", "x", "--why", WHY],
    ["--usd", "3"], ["--usd", "3", "--why"], ["--usd", "3", "--why", "corto"], ["--usd", "3", "--why", "a\nb" * 10], ["--usd", "3", "--why", "x" * 301], ["--usd"], ["3", "--why", WHY], [],
])  # fmt: skip
def test_what_is_not_an_opening(sb: Sandbox, lab: Order, words: list[str]) -> None:
    assert lab("open", *words)[0] in (1, 2)
    assert not (sb.state / "lab.jsonl").exists() and _told(sb) == []


def test_without_a_key_it_does_not_open(sb: Sandbox, lab: Order, tmp_path: Path) -> None:
    (tmp_path / "app.env").write_text("FBI_AI_KEY_ANTHROPIC_LAB=\n")
    code, said, _ = lab("open", "--usd", "3", "--why", WHY)
    assert code == 1 and "no tiene clave" in said and not (sb.state / "lab.jsonl").exists()


def _gate(lab: Order, folder: Path, minutes: str = "60") -> tuple[int, str, str]:
    folder.parent.mkdir(exist_ok=True)
    return lab("gate", folder.name, str(folder), minutes)


def test_the_gate_of_a_measurement_has_the_key_and_what_is_left(sb: Sandbox, lab: Order, tmp_path: Path) -> None:
    folder = tmp_path / "gates" / JOB
    code, said, _ = _gate(lab, folder)
    assert code == 1 and "el laboratorio está cerrado" in said and "lab open" in said and not folder.exists() and not _calls(sb, "run")
    lab("open", "--usd", "3", "--why", WHY)
    assert _gate(lab, folder)[0] == 0
    [order] = _calls(sb, "run")
    at = order.index("lab-gate")
    assert order[order.index("--name") + 1] == f"predigol-lab-gate-{JOB}" and order[order.index("--volume") + 1] == f"{folder}:/gate" and {"--rm", "--detach", "--no-deps"} <= set(order)
    assert order[at - 2 : at] == ["--entrypoint", "timeout"]
    assert order[at + 1 :] == ["--kill-after=320", "3720", "python", "-m", "fbi.ai.lab_gate", "--socket", "/gate/claude.sock", "--since", _book(sb)[0]["at"], "--usd", "3"]
    assert (_home(sb) / "key").read_text() == KEY and KEY not in " ".join(order), "in its environment, and never in an argument"
    assert folder.stat().st_mode & 0o777 == 0o771, "whoever measures goes through the folder, and leaves nothing in it"
    (sb.state / "lab.jsonl").write_text(json.dumps(_book(sb)[0] | {"until": "2026-12-23T00:00:00Z"}) + "\n")
    other = folder.with_name("once-20261223T193000Z-9f3a")
    assert "el laboratorio está cerrado" in _gate(lab, other)[1] and lab("status")[1].startswith("Cerrado"), "its time is over"


@pytest.mark.parametrize("trouble", ["no.start", "mute", "dies"])
def test_a_gate_that_does_not_open_leaves_nothing_behind(sb: Sandbox, lab: Order, tmp_path: Path, trouble: str) -> None:
    lab("open", "--usd", "3", "--why", WHY)
    (_home(sb) / trouble).touch()
    sb.extra_env["LAB_READY"] = "2" if trouble == "mute" else "600"  # one that has died is not waited for
    code, said, why = _gate(lab, tmp_path / "gates" / JOB)
    assert code == 1 and said == "la puerta del laboratorio no se abrió (lo dice el diario del servidor)\n" and "por esto" in why
    assert _calls(sb, "rm") == [["rm", "--force", f"predigol-lab-gate-{JOB}"]]


@pytest.mark.parametrize("words", [[JOB], [JOB, "/x"], ["--privileged", "/x/--privileged", "60"], [JOB, "relativa/" + JOB, "60"], [JOB, "/x/otro", "60"], [JOB, "/x/" + JOB, "0"], [JOB, "/x/" + JOB, "6000"],
                                   ["a:b", "/x/a:b", "60"]])  # fmt: skip
def test_what_is_not_a_measurement(sb: Sandbox, lab: Order, words: list[str]) -> None:
    lab("open", "--usd", "3", "--why", WHY)
    assert lab("gate", *words)[0] == 2 and not _calls(sb, "run")


# --- what the key of the sessions can ask for -----------------------------------------------------------------------------------------------------


@pytest.fixture
def door(tmp_path: Path) -> Callable[[str], tuple[int, list[str], str, str]]:
    """The program of the key, with stand-ins for what it calls: its exit, the arguments it handed over, what it said and what it wrote to the journal."""
    (tmp_path / "lab").write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{tmp_path}/argv"\n')
    (tmp_path / "logger").write_text(f'#!/usr/bin/env bash\necho "$*" >> "{tmp_path}/journal"\n')
    text = (BIN / "predigol-switch").read_text(encoding="utf-8")
    text = text.replace("LAB=/opt/predigol/backend/deploy/vps/bin/lab.sh", f"LAB={tmp_path}/lab").replace("LOGGER=/usr/bin/logger", f"LOGGER={tmp_path}/logger")
    (tmp_path / "door").write_text(text)
    for name in ("lab", "logger", "door"):
        (tmp_path / name).chmod(0o755)

    def ask(order: str) -> tuple[int, list[str], str, str]:
        for name in ("argv", "journal"):
            (tmp_path / name).unlink(missing_ok=True)
        done = subprocess.run([str(tmp_path / "door")], env={"SSH_ORIGINAL_COMMAND": order, "SSH_CONNECTION": "192.0.2.7 1 192.0.2.1 22"}, capture_output=True, text=True, timeout=30, check=False)
        argv, journal = tmp_path / "argv", tmp_path / "journal"
        return done.returncode, argv.read_text().splitlines() if argv.exists() else [], done.stdout + done.stderr, journal.read_text() if journal.exists() else ""

    return ask


@pytest.mark.parametrize(("order", "argv"), [
    ("lab status", ["status"]), ("lab close", ["close"]),
    ("lab open --usd 3 --why Muestra de la v4", ["open", "--usd", "3", "--why", "Muestra de la v4"]),
    ("lab open --hours 6 --usd 20 --why 'Muestra; $(id) --why más'", ["open", "--hours", "6", "--usd", "20", "--why", "Muestra; $(id) --why más"]),
])  # fmt: skip
def test_what_the_key_can_ask_for(door: Callable[[str], tuple[int, list[str], str, str]], order: str, argv: list[str]) -> None:
    code, handed, _, journal = door(order)
    assert (code, handed) == (0, argv) and "ALLOWED" in journal and "from=192.0.2.7" in journal


@pytest.mark.parametrize("order", [
    "lab", "lab gate once-20261223T183000Z-9f3a /x 60", "lab gate a /a 60 --why porque sí", "lab open", "lab open --usd 3", "lab open --usd 3 --why", "lab open --why porque sí", "lab open --usd --why porque sí",
    "lab open --usd 300 --why porque sí", "lab open --usd 3 --hours 6 --usd 9 --why porque sí", "lab open --usd $(id) --why porque sí", "lab open --usd 2.5 --why porque sí", "lab close now", "lab status --why porque sí",
    "lab close --why porque sí", "labs status", "lab key on", "lab open --usd 3\nid --why porque sí",
])  # fmt: skip
def test_what_it_cannot(door: Callable[[str], tuple[int, list[str], str, str]], order: str) -> None:
    code, handed, said, journal = door(order)
    assert (code, handed) == (2, []) and "order refused" in said and "REJECTED" in journal


def test_the_pieces_say_the_same_of_each_other() -> None:
    gate, ctl, script, measure = (((BIN / name).read_text(encoding="utf-8")) for name in ("predigol-switch", "predigolctl", "lab.sh", "diag-measure"))
    compose = (KIT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "LAB=/opt/predigol/backend/deploy/vps/bin/lab.sh" in gate and 'lab) shift; exec "$BIN/lab.sh" "$@" ;;' in ctl
    assert '"PREDIGOL_MEASURE_LAB", "/opt/predigol/backend/deploy/vps/bin/lab.sh"' in measure
    assert "GATE=predigol-lab-gate-" in script and 'GATE = "predigol-lab-gate-"' in measure and "container_name: predigol-lab-gate" in compose
    assert f"agent = '{lab_gate.AGENT}'" in script and "python -m fbi.ai.lab_gate" in script
    assert "|lab-gate)" in (BIN / "rotate-db-passwords.sh").read_text(encoding="utf-8"), "the passwords of the database do not change under it"
    waits = re.search(r"--kill-after=(\d+)", script)
    assert waits is not None and int(waits[1]) > lab_gate.TIMEOUT_S, "it has time to end the call that is on its way"


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_the_script_is_clean_for_shellcheck() -> None:
    done = subprocess.run(["shellcheck", "-S", "warning", "-x", "-P", str(KIT), str(BIN / "lab.sh"), str(BIN / "predigol-switch")], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout
