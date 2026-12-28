"""SEG-034: the switches of the application, changed without a console of root (deploy/vps/switches.conf, bin/switch-words, bin/switch.sh and bin/predigol-switch).

What the list may hold; what is written in app.env, on real files; the change itself, for real, on a folder that plays the server, with stand-ins for docker, systemd and curl;
and what the key of the sessions can ask for. And SEG-038: a key of a provider (deploy/vps/secrets.conf), changed in the same way and never seen.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
BACKEND = KIT.parents[1]
LIST = KIT / "switches.conf"
SECRET = "no-se-dice-nunca"


def _load() -> ModuleType:
    loader = importlib.machinery.SourceFileLoader("switch_words", str(BIN / "switch-words"))
    spec = importlib.util.spec_from_loader("switch_words", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["switch_words"] = module
    loader.exec_module(module)
    return module


sw = _load()
KNOWN = sw.read_list(LIST)

# --- the list -------------------------------------------------------------------------------------------------------------------------------


def test_every_switch_of_the_list_is_one_that_the_code_reads() -> None:
    code = "\n".join(path.read_text(encoding="utf-8") for folder in ("src", "apps", "scripts") for path in (BACKEND / folder).rglob("*.py"))
    assert not [name for name in KNOWN if not re.search(rf"\b{name}\b", code)]


def test_the_list_holds_nothing_that_is_not_a_switch_of_the_sessions() -> None:
    assert "FBI_PICKS_SOURCE" not in KNOWN, "which picks a reader gets is the owner's alone"
    assert not [n for n in KNOWN if re.search(r"KEY|TOKEN|SECRET|PASS|URL|DSN|CHAT|_ID$|USER_(?!NARRATIVE)|EMAIL_(?!V2)|MEMBERSHIP|AUTH|CONSENT|PRIVACY|LEGAL", n)]
    # words that wait for a decision of the owner, or for a protocol that is not over
    for name, word in {
        "FBI_AI_MODE": "enforce", "FBI_PICK_DISPLAY_PROB": "on", "FBI_SHARED_ELIGIBILITY": "on", "FBI_PLAYER_MARKETS": "on", "FBI_DECISION_GROUPS": "propose",
        "FBI_CHRONICLE_V4": "on", "FBI_USER_NARRATIVE_VERSION": "v4", "FBI_REVIEW_V2": "off", "FBI_MATRIX_ODDS": "on",
    }.items():  # fmt: skip
        assert not KNOWN[name].takes(word), f"{name}={word}"
    # pages that wait for the owner: their line comes with his decision
    waiting = {"FBI_MATCH_INTELLIGENCE", "FBI_NEWS_V2", "FBI_PROB_BY_COMPETITION", "FBI_READER_ODDS", "FBI_STAKES", "FBI_TREND_BUILDER"}
    assert not waiting & set(KNOWN)


def test_money_goes_as_far_as_the_owner_said() -> None:
    top = {name: switch.may.stop - 1 for name, switch in KNOWN.items() if isinstance(switch.may, range)}
    assert top == {"FBI_AI_EXA_MONTHLY_BUDGET_USD": 100, "FBI_AI_MAX_WEB_FIRST": 300, "FBI_AI_MAX_WEB_PRE": 60}
    assert KNOWN["FBI_AI_MONTHLY_BUDGET_USD"].may == ("185", "200")


def test_off_goes_to_off_and_never_to_something_that_only_a_set_may_do() -> None:
    for name, switch in KNOWN.items():
        if isinstance(switch.may, range):
            continue
        assert not {"on", "1"} & set(switch.back) or name == "FBI_REVIEW_V2", name
        for closed in {"off", "0"} & set(switch.may):
            assert switch.back[0] == closed, name


@pytest.mark.parametrize("line", [
    "FBI_X", "FBI_X off,on", "FBI_X off,on on,shadow", "FBI_X off,ON off", "FBI_X off;on off", "OTRA_X off,on off", "FBI_X off,on off\nFBI_X off,on off", "FBI_X 0..9 10", "FBI_X off,,on off", "# nothing",
])  # fmt: skip
def test_a_list_that_is_not_right_is_refused_whole(tmp_path: Path, line: str) -> None:
    (tmp_path / "l").write_text(line + "\n")
    with pytest.raises(sw.RefusedError):
        sw.read_list(tmp_path / "l")


# --- what is written ------------------------------------------------------------------------------------------------------------------------

SETTINGS = f"""# the settings of the application
FBI_AUTH_SECRET_KEY={SECRET}
FBI_HOME_LINES=shadow
FBI_AI_EXA_MONTHLY_BUDGET_USD=100
FBI_DAY_PICKS_RULE={SECRET}

FBI_EMAIL_V2="1"
#FBI_STATS_V2=on
FBI_TELEGRAM_BOT_TOKEN=1:{SECRET}
"""


@pytest.fixture
def settings(tmp_path: Path) -> Path:
    file = tmp_path / "app.env"
    file.write_text(SETTINGS)
    file.chmod(0o640)
    return file


def _words(what: str, file: Path, *args: str) -> subprocess.CompletedProcess[str]:
    done = subprocess.run([sys.executable, "-I", str(BIN / "switch-words"), what, str(LIST), str(file), *args], capture_output=True, text=True, timeout=30, check=False)
    assert SECRET not in done.stdout + done.stderr
    return done


def test_a_word_is_changed_in_its_place_and_nothing_else_moves(settings: Path) -> None:
    done = _words("write", settings, "FBI_HOME_LINES=on", "FBI_STATS_V2=on", "FBI_EMAIL_V2=1")
    assert (done.returncode, done.stdout) == (0, "FBI_HOME_LINES\tshadow\ton\nFBI_STATS_V2\tabsent\ton\n"), done.stderr
    assert settings.read_text() == SETTINGS.replace("FBI_HOME_LINES=shadow", "FBI_HOME_LINES=on") + "FBI_STATS_V2=on\n", "a comment is not a definition: the new one goes at the end"
    assert settings.stat().st_mode & 0o777 == 0o640 and [p.name for p in settings.parent.iterdir()] == ["app.env"]


def test_a_value_that_is_not_one_of_its_words_is_changed_and_never_said(settings: Path) -> None:
    done = _words("plan", settings, "FBI_DAY_PICKS_RULE=argued")
    assert done.stdout == "FBI_DAY_PICKS_RULE\t(another value)\targued\n" and settings.read_text() == SETTINGS, "a plan writes nothing"
    assert "FBI_DAY_PICKS_RULE\t(another value)\tlegacy,argued\tlegacy\n" in _words("list", settings).stdout
    assert _words("list", settings, "FBI_HOME_LINES").stdout == "FBI_HOME_LINES\tshadow\toff,shadow,on\toff,shadow\n"


def test_there_is_nothing_to_change_when_it_is_already_so(settings: Path) -> None:
    done = _words("write", settings, "FBI_HOME_LINES=shadow", "FBI_EMAIL_V2=1")
    assert (done.returncode, done.stdout) == (4, "") and settings.read_text() == SETTINGS


@pytest.mark.parametrize(("words", "says"), [
    (["FBI_PICKS_SOURCE=intelligence"], "the owner's alone"), (["FBI_AI_MODE=enforce"], "FBI_AI_MODE can be shadow"), (["FBI_HOME_LINES=1"], "can be off,shadow,on"), (["FBI_HOME_LINES"], "can be"),
    (["FBI_AUTH_SECRET_KEY=x"], "is not one of the switches"), (["FBI_HOME_LINES=on", "FBI_HOME_LINES=off"], "asked twice"), ([], "no switch is named"), (["FBI_AI_EXA_MONTHLY_BUDGET_USD=101"], "0..100"),
    (["FBI_AI_EXA_MONTHLY_BUDGET_USD=-1"], "0..100"), (["FBI_AI_EXA_MONTHLY_BUDGET_USD=007"], "0..100"), (["FBI_HOME_LINES=on\nFBI_PICKS_SOURCE=x"], "can be"), (["PATH=/tmp"], "that is not one"),
    (["FBI_HOME_LINES =on"], "that is not one"), (["=on"], "that is not one"),
])  # fmt: skip
def test_what_is_not_in_the_list_is_refused(settings: Path, words: list[str], says: str) -> None:
    done = _words("write", settings, *words)
    assert done.returncode == 3 and says in done.stderr, done.stderr
    assert settings.read_text() == SETTINGS


def test_back_goes_only_where_the_list_says(settings: Path) -> None:
    assert _words("plan", settings, "--back", "FBI_HOME_LINES").stdout == "FBI_HOME_LINES\tshadow\toff\n"
    assert _words("plan", settings, "--back", "FBI_AI_EXA_MONTHLY_BUDGET_USD=60").stdout == "FBI_AI_EXA_MONTHLY_BUDGET_USD\t100\t60\n"
    assert _words("plan", settings, "--back", "FBI_AI_EXA_MONTHLY_BUDGET_USD").stdout == "FBI_AI_EXA_MONTHLY_BUDGET_USD\t100\t0\n"
    assert _words("plan", settings, "--back", "FBI_DAY_PICKS_RULE").stdout == "FBI_DAY_PICKS_RULE\t(another value)\tlegacy\n"
    for word in ("FBI_HOME_LINES=on", "FBI_STATS_V2=on", "FBI_DAY_PICKS_RULE=argued"):
        done = _words("write", settings, "--back", word)
        assert done.returncode == 3 and "goes back at once to" in done.stderr
    settings.write_text(SETTINGS.replace("BUDGET_USD=100", "BUDGET_USD=40"))
    assert _words("plan", settings, "--back", "FBI_AI_EXA_MONTHLY_BUDGET_USD=60").returncode == 3, "a higher number is not a way back"


@pytest.mark.parametrize("file", [
    "FBI_HOME_LINES=on\nFBI_HOME_LINES=off\n", "export FBI_HOME_LINES=on\n", " FBI_HOME_LINES=on\n", "FBI_HOME_LINES = on\n", "FBI_HOME_LINES=on\r\n", "\ufeffFBI_HOME_LINES=on\n", "FBI_HOME_LINES=on\x00\n",
])  # fmt: skip
def test_a_file_that_does_not_say_one_thing_is_not_touched(tmp_path: Path, file: str) -> None:
    path = tmp_path / "app.env"
    path.write_bytes(file.encode())
    assert _words("write", path, "FBI_HOME_LINES=shadow").returncode == 3
    assert path.read_bytes() == file.encode()


# --- the change, for real, on a folder that plays the server --------------------------------------------------------------------------------

pytestmark = pytest.mark.skipif(not tools_present() or shutil.which("ssh-keygen") is None, reason="bash, jq, flock, sha256sum and ssh-keygen are needed")

DOCKER = r'''#!@python@ -I
"""Docker as switch.sh meets it: the settings a service started with are the ones that were in app.env then."""
import hashlib, json, pathlib, sys
home, settings = pathlib.Path("@home@"), pathlib.Path("@settings@")
args = sys.argv[1:]
with open(home / "calls", "a") as fh: fh.write("docker " + " ".join(args) + "\n")
state = json.loads((home / "docker.json").read_text())
flag = lambda name: (home / name).exists()
now = dict(l.split("=", 1) for l in settings.read_text().splitlines() if "=" in l and not l.startswith("#"))
if args[0] == "compose":
    if "config" in args:
        for service in ("api", "caddy", "messenger", "postgres", "web", "worker"):
            reads = service in ("api", "worker", "messenger") or (service == "web" and flag("web.reads"))
            if not (flag("no.hashes") and service == "worker"): print(service, hashlib.sha256((service + (settings.read_text() if reads else "")).encode()).hexdigest())
    elif "up" in args:
        if flag("no.up"): sys.exit(1)
        for service in args[args.index("--no-deps") + 1:]:
            state["predigol-" + service] = {"env": now, "starts": state["predigol-" + service]["starts"] + 1}
        (home / "docker.json").write_text(json.dumps(state))
elif args[0] == "inspect":
    for name in (a for a in args[1:] if a.startswith("predigol-")):
        sick = flag("sick") and state[name]["env"].get("FBI_HOME_LINES") == "on"
        if "Health" in args[2]: print("starting" if sick else "healthy")
        elif "StartedAt" in args[2]: print("/" + name, "running false", state[name]["starts"], 0)
        else: print("restarting true" if sick else "running false")
        if flag("restless"): state[name]["starts"] += 1
    (home / "docker.json").write_text(json.dumps(state))
elif args[0] == "exec" and "printenv" in args:
    value = "" if flag("forgets") and args[1] == "predigol-worker" else state[args[1]]["env"].get(args[-1])
    if value is None: sys.exit(1)
    print(value)
elif args[0] == "exec" and flag("busy"): print("4242:777")
elif args[0] == "logs": print('{"level": "error"}')
'''
STUBS = {
    "systemctl": 'case "$*" in *list-units*) [[ ! -e "@home@/chain" ]] || echo "auto-1-chain.service loaded active running" ;; *is-active*) [[ -e "@home@/unit" ]] && echo active || { echo inactive; exit 3; } ;; esac',
    # what systemd does with the change: a process of its own, with its lines in the file it is told
    "systemd-run": """
    for a in "$@"; do shift; case "$a" in StandardOutput=append:*) log="${a#*append:}" ;; --) break ;; esac; done
    touch "@home@/unit"; ( "$@" >> "$log" 2>&1; rm -f "@home@/unit" ) & if [[ -e "@home@/slow" ]]; then exit 0; fi; wait; exit 0""",
    "pgrep": 'n=$(cat "@home@/moving" 2> /dev/null || echo 0); if [[ "$*" == *step_deploy* && $n -gt 0 ]]; then echo $((n - 1)) > "@home@/moving"; echo 1; else exit 1; fi',
    # Telegram, the front door, and a provider that is asked whether it takes a key (it is told on stdin which one, and answers what the test left written)
    "curl": """echo "curl $*" >> "@home@/calls"
    case "$*" in
      *text=*) cat > "@home@/bot"; echo "${*#*text=}" >> "@home@/told" ;;
      *http_code*) cat >> "@home@/asked"; echo '{"response": {"subscription": {"active": true}}}' > "$(sed 's/.* -o \\([^ ]*\\) .*/\\1/' <<< "$*")"
        if [[ -e "@home@/answers" ]]; then head -n 1 "@home@/answers" | tr -d '\\n'; sed -i 1d "@home@/answers"; else printf 200; fi ;;
      *) [[ ! -e "@home@/door.down" ]] && echo '{"status": "ok"}' ;; esac""",
    "sleep": 'exec @sleep@ 0.05',
}


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    home, root = tmp_path / "home", tmp_path / "root"
    home.mkdir(exist_ok=True)
    for folder in ("run", "root/.ssh", "usr/local/sbin", "etc/ssh"):
        (root / folder).mkdir(parents=True)
    file = tmp_path / "app.env"
    file.write_text(SETTINGS)
    file.chmod(0o600)
    fill: dict[str, str] = {"home": str(home), "settings": str(file), "python": sys.executable, "sleep": shutil.which("sleep") or "/usr/bin/sleep"}
    env = dict(line.split("=", 1) for line in SETTINGS.splitlines() if "=" in line and not line.startswith("#"))
    (home / "docker.json").write_text(json.dumps({f"predigol-{s}": {"env": env, "starts": 1} for s in ("api", "worker", "messenger")}))
    for name, text in {"docker": DOCKER, **{name: f"#!/usr/bin/env bash\n{body}\n" for name, body in STUBS.items()}}.items():
        body, stub = text, box.stubs / name
        for token, value in fill.items():
            body = body.replace(f"@{token}@", value)
        stub.write_text(body)
        stub.chmod(0o755)
    (root / "root/.ssh/authorized_keys").write_text("# the keys\nssh-ed25519 AAAAdueno dueno\n")
    box.set_env(PREDIGOL_DATA=str(box.data), PREDIGOL_DOMAIN="predigol.example", PREDIGOL_ALERT_BOT_TOKEN="1:x", PREDIGOL_ALERT_CHAT_ID="1")
    box.extra_env.update(SWITCH_ROOT=str(root), SWITCH_SETTLE="0", SWITCH_HEALTHY="1", SWITCH_WAIT="30", SWITCH_QUIET_TRIES="3")
    return box


Change = Callable[..., tuple[int, str]]
WHY = "Cada resultado lleva una línea que lo cuenta"


@pytest.fixture
def switch(sb: Sandbox) -> Change:
    def order(*args: str, **env: str) -> tuple[int, str]:
        done = sb.run("switch.sh", *args, **env)
        assert SECRET not in done.stdout + done.stderr
        return done.returncode, done.stdout + done.stderr

    return order


def _home(sb: Sandbox) -> Path:
    return sb.root / "home"


def _told(sb: Sandbox) -> str:
    told = _home(sb) / "told"
    return told.read_text() if told.exists() else ""


def _file(sb: Sandbox) -> str:
    return (sb.root / "app.env").read_text()


def _starts(sb: Sandbox) -> list[int]:
    return [c["starts"] for c in json.loads((_home(sb) / "docker.json").read_text()).values()]


def test_a_switch_is_changed_and_the_services_that_read_it_start_again_with_it(sb: Sandbox, switch: Change) -> None:
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 0, said
    assert "FBI_HOME_LINES: shadow -> on" in said and "Arrancan de nuevo: api messenger worker" in said and "Bien." in said
    assert _file(sb) == SETTINGS.replace("FBI_HOME_LINES=shadow", "FBI_HOME_LINES=on") and _starts(sb) == [2, 2, 2]
    calls = (_home(sb) / "calls").read_text()
    ups = re.findall(r" up (.*)", calls)
    assert ups == ["-d --no-build --no-deps api", "-d --no-build --no-deps messenger worker"], "with the version that runs, nobody else, and the API without waiting for the worker (OPS-034)"
    # the owner knows, it stays written, and no copy of the settings is left anywhere
    assert _told(sb).endswith("Encendido: " + WHY[0].lower() + WHY[1:] + "\nFBI_HOME_LINES: shadow → on\n"), "the reason is the news, and the name goes under it (OPS-039)"
    row = json.loads((sb.state / "switches.jsonl").read_text())
    assert (row["words"], row["why"], row["result"], row["code"]) == ([{"name": "FBI_HOME_LINES", "from": "shadow", "to": "on"}], WHY, "ok", 0)
    assert not [p for p in sb.root.rglob("*") if p.is_file() and p.name != "app.env" and SECRET in p.read_text(errors="replace") and p.name != "docker.json"]
    assert not (sb.state / "deploy.lock.switch").exists()
    code, said = switch("status")
    assert code == 0 and "hecho  FBI_HOME_LINES shadow -> on  (set) " + WHY in said
    assert switch("set", "FBI_HOME_LINES=on", "--why", WHY) == (0, "Ya está así: nada que cambiar\n") and _starts(sb) == [2, 2, 2]


@pytest.mark.parametrize("trouble", ["sick", "door.down", "restless", "no.up"])
def test_if_the_services_are_not_well_everything_goes_back(sb: Sandbox, switch: Change, trouble: str) -> None:
    (_home(sb) / trouble).touch()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 3 and "No quedó bien" in said, said
    assert _file(sb) == SETTINGS
    if trouble == "sick":
        assert "todo está como antes" in said and _starts(sb) == [3, 3, 3], "started with the new word, and again with the old one"
    assert ("se deshizo solo. Todo sigue como antes. Díselo a Seguridad." if "todo está como antes" in said else "no se pudo deshacer del todo. Díselo a Seguridad ahora.") in _told(sb)
    assert json.loads((sb.state / "switches.jsonl").read_text())["result"] == "reverted" and not (Path(sb.extra_env["SWITCH_ROOT"]) / "run/predigol-switch").exists()


@pytest.mark.parametrize(("before", "order", "tells"), [
    ("shadow", ("set", "FBI_HOME_LINES=on"), "Encendido: "), ("on", ("off", "FBI_HOME_LINES"), "Apagado: "), ("on", ("set", "FBI_HOME_LINES=shadow"), "Apagado: "),
    ("off", ("set", "FBI_HOME_LINES=shadow"), None), ("shadow", ("off", "FBI_HOME_LINES"), None),
])  # fmt: skip
def test_the_owner_is_told_what_a_reader_sees_and_not_what_is_only_measured(sb: Sandbox, switch: Change, before: str, order: tuple[str, str], tells: str | None) -> None:
    """OPS-039: «no mandarlo si queda en shadow: ningún lector ve nada distinto» (UX, 27-dec-2026). It stays written all the same."""
    settings = sb.root / "app.env"
    settings.write_text(settings.read_text().replace("FBI_HOME_LINES=shadow", f"FBI_HOME_LINES={before}"))
    code, said = switch(*order, "--why", WHY)
    assert code == 0, said
    told = _told(sb)
    assert (tells in told) if tells else not told, told
    assert json.loads((sb.state / "switches.jsonl").read_text())["result"] == "ok"


@pytest.mark.parametrize("why", [
    "El dueno dijo si con 7 de 10 el 23-dic-2026. IA-538", "IA-572: ya dice cuándo no hay ninguna noticia nueva", "Lo decidió el dueño: las imágenes salen de la página", "Se ven los dos bloques nuevos (#1207)",
    "FBI_HOME_LINES encendido para los lectores",
])  # fmt: skip
def test_what_the_owner_is_going_to_read_is_asked_for_before_anything_moves(sb: Sandbox, switch: Change, why: str) -> None:
    """The first two are of 24 and 27 Dec 2026, as he got them: who had decided it and under which code, and not what changed (OPS-039)."""
    before = (sb.root / "app.env").read_text()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", why)
    assert code == 1 and "ese motivo lo lee el dueño en su teléfono" in said and (sb.root / "app.env").read_text() == before and _starts(sb) == [1, 1, 1] and not _told(sb), said
    # what he is not told may say it as it likes, and nobody waits for words to take something back
    assert switch("set", "FBI_COUNT_EVAL=shadow", "--why", why)[0] == 0 and not _told(sb)
    assert switch("off", "FBI_HOME_LINES", "--why", why)[0] == 0


def test_if_somebody_else_would_move_nothing_starts(sb: Sandbox, switch: Change) -> None:
    (_home(sb) / "web.reads").touch()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 3 and "Movería también web" in said and _file(sb) == SETTINGS and _starts(sb) == [1, 1, 1]


@pytest.mark.parametrize(("trouble", "says"), [("chain", "hay un despliegue en marcha"), ("busy", "no se ha quedado tranquilo"), ("no.hashes", "no pude leer")])
def test_a_set_that_cannot_be_done_now_changes_nothing(sb: Sandbox, switch: Change, trouble: str, says: str) -> None:
    (_home(sb) / trouble).touch()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 1 and says in said, said
    assert _file(sb) == SETTINGS and _starts(sb) == [1, 1, 1] and not _told(sb) and not (sb.state / "switches.jsonl").exists()
    assert "no se hizo" in switch("status")[1]


def test_there_is_one_change_at_a_time(sb: Sandbox, switch: Change) -> None:
    (_home(sb) / "unit").touch()
    for order in ("set", "off"):
        code, said = switch(order, "FBI_HOME_LINES=off", "--why", WHY)
        assert code == 1 and "Ya se está haciendo un cambio" in said and _file(sb) == SETTINGS
    assert switch("try", "FBI_HOME_LINES=on")[1].endswith("Ahora no: se está haciendo otro cambio\n")


def test_a_service_that_does_not_have_the_word_is_said(sb: Sandbox, switch: Change) -> None:
    (_home(sb) / "forgets").touch()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 4 and "MIRAR: worker no tiene FBI_HOME_LINES=on" in said and "FBI_HOME_LINES=on" in _file(sb)
    assert "con algo que mirar" in switch("log")[1]


def test_off_is_done_at_once_also_while_a_release_makes_its_copy(sb: Sandbox, switch: Change) -> None:
    (_home(sb) / "chain").touch()
    (_home(sb) / "busy").touch()
    (_home(sb) / "moving").write_text("4")
    code, said = switch("off", "FBI_HOME_LINES", "FBI_AI_EXA_MONTHLY_BUDGET_USD=20", "--why", WHY)
    assert code == 0 and "espero a que acabe" in said, said
    assert _file(sb) == SETTINGS.replace("=shadow", "=off", 1).replace("BUDGET_USD=100", "BUDGET_USD=20") and _starts(sb) == [2, 2, 2]


def test_off_goes_only_where_the_list_says(sb: Sandbox, switch: Change) -> None:
    code, said = switch("off", "FBI_HOME_LINES=on", "--why", WHY)
    assert code == 1 and "goes back at once to off or shadow" in said and _file(sb) == SETTINGS


@pytest.mark.parametrize("why", [[], ["--why"], ["--why", "corto"], ["--why", "x" * 301], ["--why", "una\nlínea de más"]])
def test_there_is_no_change_without_a_reason(sb: Sandbox, switch: Change, why: list[str]) -> None:
    code, said = switch("set", "FBI_HOME_LINES=on", *why)
    assert code == 1 and "Falta el motivo" in said and _file(sb) == SETTINGS


def test_it_goes_on_when_the_connection_does_not_wait(sb: Sandbox, switch: Change) -> None:
    (_home(sb) / "slow").touch()
    code, said = switch("set", "FBI_HOME_LINES=on", "--why", WHY, SWITCH_WAIT="0")
    assert code == 5 and "Sigue en marcha" in said
    for _ in range(200):
        if not (_home(sb) / "unit").exists():
            break
        assert "Ya se está haciendo un cambio" in (again := switch("set", "FBI_STATS_V2=on", "--why", WHY)[1]) or not (_home(sb) / "unit").exists(), again
    assert "FBI_HOME_LINES=on" in _file(sb) and "FBI_HOME_LINES shadow -> on" in switch("log")[1]


def test_try_says_what_would_change_and_changes_nothing(sb: Sandbox, switch: Change) -> None:
    assert switch("try", "FBI_HOME_LINES=on") == (0, "Cambiaría: FBI_HOME_LINES: shadow -> on\nNo hay ningún despliegue en marcha: se puede hacer ahora\n")
    (_home(sb) / "chain").touch()
    assert switch("try", "FBI_HOME_LINES=on")[0] == 1
    assert switch("try", "FBI_HOME_LINES=shadow") == (0, "Ya está así: nada que cambiar\n")
    assert switch("try", "FBI_PICKS_SOURCE=x")[0] == 1 and _file(sb) == SETTINGS and _starts(sb) == [1, 1, 1]
    code, said = switch("list")
    assert code == 0 and re.search(r"FBI_DAY_PICKS_RULE +\(otro valor\) +legacy,argued +legacy", said) and re.search(r"FBI_STATS_V2 +\(no está\) +off,on +off", said)


def test_a_release_waits_for_a_switch_and_not_for_another_release(sb: Sandbox) -> None:
    """lib.sh, exclusive: the lock is the same one, and only a switch leaves its mark."""
    script = f'set -Eeuo pipefail; . "{BIN}/lib.sh"; exclusive deploy; echo mine'
    sb.state.mkdir(parents=True, exist_ok=True)
    hold = subprocess.Popen(["flock", str(sb.state / "deploy.lock"), "bash", "-c", "echo held; exec sleep 1.5"], stdout=subprocess.PIPE, text=True)
    assert hold.stdout is not None and hold.stdout.readline() == "held\n"
    done = subprocess.run(["bash", "-c", script], env=sb.env(), capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 1 and "another deploy is running" in done.stdout
    (sb.state / "deploy.lock.switch").touch()
    done = subprocess.run(["bash", "-c", script], env=sb.env(), capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 0 and done.stdout.endswith("waiting for it\nmine\n"), done.stdout + done.stderr
    hold.wait(timeout=10)


# --- the key of the sessions ------------------------------------------------------------------------------------------------------------------


def _key(folder: Path, name: str) -> Path:
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(folder / name)], check=True, timeout=60)
    return folder / f"{name}.pub"


def test_the_key_runs_one_program_and_can_be_taken_away(sb: Sandbox, switch: Change, tmp_path: Path) -> None:
    root = Path(sb.extra_env["SWITCH_ROOT"])
    keys, before = root / "root/.ssh/authorized_keys", (root / "root/.ssh/authorized_keys").read_text()
    public, other = _key(tmp_path, "interruptores"), _key(tmp_path, "otra")
    assert "Cerrada" in switch("key", "status")[1]
    code, said = switch("key", "on", str(public))
    assert code == 0, said
    line = f'restrict,command="/usr/local/sbin/predigol-switch" {public.read_text()}'
    assert keys.read_text() == before + line and keys.stat().st_mode & 0o777 == 0o600
    assert (root / "usr/local/sbin/predigol-switch").read_bytes() == (BIN / "predigol-switch").read_bytes()
    assert switch("key", "on", str(other))[0] == 0 and keys.read_text() == before + line.replace(public.read_text(), other.read_text()), "one key, and the last one"
    assert "Abierta: SHA256:" in switch("key", "status")[1]
    assert switch("key", "off")[0] == 0 and keys.read_text() == before
    assert switch("key", "off")[0] == 1


def test_a_key_that_already_opens_something_is_refused(sb: Sandbox, switch: Change, tmp_path: Path) -> None:
    root = Path(sb.extra_env["SWITCH_ROOT"])
    public = _key(tmp_path, "sesiones")
    for file in (root / "root/.ssh/authorized_keys", root / "etc/ssh/predigol-diag.keys"):
        file.write_text(f'restrict,command="/usr/local/bin/predigol-diag-shell" {public.read_text()}')
        code, said = switch("key", "on", str(public))
        assert code == 1 and "ya abre otra cosa" in said
        file.write_text("# none\n")
    (tmp_path / "mala.pub").write_text(f'command="/bin/sh" {public.read_text()}')
    assert switch("key", "on", str(tmp_path / "mala.pub"))[0] == 1 and switch("key", "on", str(tmp_path / "sesiones"))[0] == 1


@pytest.fixture
def door(tmp_path: Path) -> Callable[[str], tuple[int, list[str], str, str]]:
    """The program of the key, with stand-ins for what it calls: its exit, the arguments it handed over, what it said and what it wrote to the journal."""
    (tmp_path / "ctl").write_text(f'#!/usr/bin/env bash\nprintf "%s\\n" "$@" > "{tmp_path}/argv"\n')
    (tmp_path / "logger").write_text(f'#!/usr/bin/env bash\necho "$*" >> "{tmp_path}/journal"\n')
    text = (BIN / "predigol-switch").read_text(encoding="utf-8")
    text = text.replace("CTL=/opt/predigol/backend/deploy/vps/bin/switch.sh", f"CTL={tmp_path}/ctl").replace("LOGGER=/usr/bin/logger", f"LOGGER={tmp_path}/logger")
    (tmp_path / "door").write_text(text)
    for name in ("ctl", "logger", "door"):
        (tmp_path / name).chmod(0o755)

    def ask(order: str) -> tuple[int, list[str], str, str]:
        for name in ("argv", "journal"):
            (tmp_path / name).unlink(missing_ok=True)
        done = subprocess.run([str(tmp_path / "door")], env={"SSH_ORIGINAL_COMMAND": order, "SSH_CONNECTION": "192.0.2.7 1 192.0.2.1 22", "BASH_ENV": "/dev/null"},
                              capture_output=True, text=True, timeout=30, check=False)  # fmt: skip
        argv, journal = tmp_path / "argv", tmp_path / "journal"
        return done.returncode, argv.read_text().splitlines() if argv.exists() else [], done.stdout + done.stderr, journal.read_text() if journal.exists() else ""

    return ask


@pytest.mark.parametrize(("order", "argv"), [
    ("list", ["list"]), ("list FBI_HOME_LINES", ["list", "FBI_HOME_LINES"]), ("status", ["status"]), ("log", ["log"]), ("log 50", ["log", "50"]),
    ("try FBI_HOME_LINES=on FBI_STATS_V2=off", ["try", "FBI_HOME_LINES=on", "FBI_STATS_V2=off"]),
    ("set FBI_HOME_LINES=on --why Lo dijo el dueño", ["set", "FBI_HOME_LINES=on", "--why", "Lo dijo el dueño"]),
    ('set FBI_HOME_LINES=on --why "Lo dijo el dueño"', ["set", "FBI_HOME_LINES=on", "--why", "Lo dijo el dueño"]),
    ("off FBI_HOME_LINES --why una línea sale mal; $(rm -rf /) `id` --why otra", ["off", "FBI_HOME_LINES", "--why", "una línea sale mal; $(rm -rf /) `id` --why otra"]),
    ("off FBI_AI_EXA_MONTHLY_BUDGET_USD=20 --why se gasta de más", ["off", "FBI_AI_EXA_MONTHLY_BUDGET_USD=20", "--why", "se gasta de más"]),
])  # fmt: skip
def test_what_the_key_can_ask_for(door: Callable[[str], tuple[int, list[str], str, str]], order: str, argv: list[str]) -> None:
    code, handed, _, journal = door(order)
    assert (code, handed) == (0, argv) and "ALLOWED" in journal and "from=192.0.2.7" in journal


@pytest.mark.parametrize("order", [
    "key on /tmp/k.pub", "key off", "run set x FBI_HOME_LINES=on", "bash", "sh -c id", "list; id", "list $(id)", "list /etc/passwd", "status x", "log 0", "log 9999", "log -1",
    "set FBI_HOME_LINES=on", "set FBI_HOME_LINES=on --why", "set FBI_HOME_LINES=ON --why porque sí", "set FBI_HOME_LINES --why porque sí", "set fbi_home_lines=on --why porque sí",
    "set --why porque sí FBI_HOME_LINES=on", "set FBI_HOME_LINES=on;id --why porque sí", "set FBI_HOME_LINES=on --dry --why porque sí", "off FBI_HOME_LINES", "off --all --why porque sí",
    "try FBI_HOME_LINES=on --why no se pide", "list --why nada", "--why nada", "set FBI_X=" + "a" * 1200, "list\nid", "status\tx", "list " + "FBI_HOME_LINES " * 13, "./switch.sh list", "set FBI_A=../x --why porque sí",
])  # fmt: skip
def test_what_it_cannot(door: Callable[[str], tuple[int, list[str], str, str]], order: str) -> None:
    code, handed, said, journal = door(order)
    assert (code, handed) == (2, []) and "order refused" in said and "REJECTED" in journal


def test_without_an_order_it_says_what_it_can_do(door: Callable[[str], tuple[int, list[str], str, str]]) -> None:
    for order in ("", "help"):
        code, handed, said, _ = door(order)
        assert code == 0 and not handed and "set NAME=VALUE" in said


def test_the_pieces_say_the_same_of_each_other() -> None:
    script, gate, ctl = (((BIN / name).read_text(encoding="utf-8")) for name in ("switch.sh", "predigol-switch", "predigolctl"))
    assert "GATE=/usr/local/sbin/predigol-switch" in script and 'command="/usr/local/sbin/predigol-switch"' in gate
    assert "CTL=/opt/predigol/backend/deploy/vps/bin/switch.sh" in gate and 'switch) shift; exec "$BIN/switch.sh" "$@" ;;' in ctl
    assert (KIT.parent / "release/templates/server/quiet.sh").is_file(), "`set` looks at the server with the eyes of a release"


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_the_scripts_are_clean_for_shellcheck() -> None:
    done = subprocess.run(["shellcheck", "-S", "warning", "-x", "-P", str(KIT), str(BIN / "switch.sh"), str(BIN / "predigol-switch")], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout


# --- a key of a provider (SEG-038) -------------------------------------------------------------------------------------------------------------------

KEYS = {row[0]: row[1:] for row in (line.split() for line in (KIT / "secrets.conf").read_text(encoding="utf-8").splitlines()) if row and row[0] != "#"}
# made up, and in two pieces: written whole, a scanner takes them for real ones
NEW = {"FBI_APIFOOTBALL_KEY": "ab12" * 8, "FBI_AI_KEY_ANTHROPIC": "sk-" + "ant-" + "a" * 90, "FBI_AI_KEY_ANTHROPIC_LAB": "sk-" + "ant-" + "b" * 90, "EXA_API_KEY": "01234567" + "-89ab" * 3 + "-0123456789ab",
       "FBI_THEODDSAPI_KEY": "cd34" * 8, "FBI_RESEND_API_KEY": "re" + "_" + "c" * 30, "FBI_TELEGRAM_BOT_TOKEN": "7654321" + ":" + "d" * 35,
       "FBI_TELEGRAM_READERS_TOKEN": "7654322" + ":" + "e" * 35}  # fmt: skip
GOOD = {"apifootball": "200", "anthropic": "200", "exa": "400", "theoddsapi": "200", "resend": "422", "telegram": "200"}


def _secret(sb: Sandbox, name: str, key: str, **env: str) -> tuple[int, str]:
    done = subprocess.run(["bash", str(BIN / "switch.sh"), "secret", "set", name], input=key + "\n", env=sb.env(**env), capture_output=True, text=True, timeout=60, check=False)
    assert len(key) < 8 or key not in done.stdout + done.stderr
    return done.returncode, done.stdout + done.stderr


def test_the_keys_that_can_be_changed_are_the_ones_a_provider_gives() -> None:
    assert set(KEYS) == set(NEW)
    script = (BIN / "switch.sh").read_text(encoding="utf-8")
    for name, (shape, how, where) in KEYS.items():
        assert re.fullmatch(shape, NEW[name]) and not re.fullmatch(shape, NEW[name][: len(NEW[name]) // 2]) and not re.fullmatch(shape, NEW[name] + "$(id)"), name
        assert f"    {how}) code=" in script and where.startswith("https://"), name
    example = (KIT / "app.env.example").read_text(encoding="utf-8")
    assert not [name for name in KEYS if not re.search(rf"^#? ?{name}=", example, re.M)]
    assert not set(KEYS) & set(KNOWN), "a key is never a word of the sessions"


@pytest.mark.parametrize("name", sorted(NEW))
def test_a_key_is_tried_put_in_place_and_never_seen(sb: Sandbox, name: str) -> None:
    how, key = KEYS[name][1], NEW[name]
    (_home(sb) / "answers").write_text(GOOD[how] + "\n")
    code, said = _secret(sb, name, key)
    assert code == 0 and "El proveedor la acepta" in said and said.endswith(f"Hecho. Ahora desactiva la anterior en {KEYS[name][2]}\n"), said
    assert f"\n{name}={key}\n" in _file(sb) and _starts(sb) == [2, 2, 2]
    assert key in (_home(sb) / "asked").read_text(), "the provider was asked"
    assert "La clave nueva de" in _told(sb) and f"ya funciona. Desactiva la anterior.\n{name}\n" in _told(sb)
    # nowhere else: neither an argument, nor what stays written, nor what is told
    seen = [p for p in sb.root.rglob("*") if p.is_file() and key in p.read_text(errors="replace")]
    assert {p.name for p in seen} <= {"app.env", "asked", "docker.json", "bot"}, seen
    assert key not in (_home(sb) / "calls").read_text() and not (Path(sb.extra_env["SWITCH_ROOT"]) / "run/predigol-switch").exists()
    row = json.loads((sb.state / "switches.jsonl").read_text())
    assert (row["how"], row["words"], row["result"], row["code"]) == ("secret", [{"name": name, "from": "(una clave)", "to": "la nueva"}], "ok", 0)
    listed = {line.split()[0]: line for line in sb.run("switch.sh", "secret", "list").stdout.splitlines()[1:]}
    assert set(listed) == set(NEW) and row["ended"] in listed[name] and key not in "".join(listed.values())


def test_the_bot_tells_it_with_its_new_key(sb: Sandbox) -> None:
    """The old one died when the owner made the new one: with it, nobody would know."""
    sb.set_env(PREDIGOL_ALERT_BOT_TOKEN="", PREDIGOL_ALERT_CHAT_ID="")  # as production: the notices go out with the application's bot
    settings = sb.root / "app.env"
    settings.write_text(settings.read_text() + "FBI_TELEGRAM_CHAT_ID=77\n")
    assert _secret(sb, "FBI_TELEGRAM_BOT_TOKEN", NEW["FBI_TELEGRAM_BOT_TOKEN"])[0] == 0
    assert NEW["FBI_TELEGRAM_BOT_TOKEN"] in (_home(sb) / "bot").read_text() and "La clave nueva de tu bot de avisos ya funciona." in _told(sb)


@pytest.mark.parametrize(("name", "key", "answers", "says"), [
    ("FBI_AUTH_SECRET_KEY", "x" * 40, "", "no es una de las claves"), ("FBI_HOME_LINES", "on", "", "no es una de las claves"), ("FBI_APIFOOTBALL_KEY", "", "", "no tiene la forma"),
    ("FBI_APIFOOTBALL_KEY", "corta", "", "no tiene la forma"), ("FBI_APIFOOTBALL_KEY", "zz" * 16, "", "no tiene la forma"), ("FBI_AI_KEY_ANTHROPIC", "ab12" * 8, "", "no tiene la forma"),
    ("FBI_AI_KEY_ANTHROPIC", NEW["FBI_AI_KEY_ANTHROPIC"], "401\n401\n401\n", "no acepta esa clave"), ("EXA_API_KEY", NEW["EXA_API_KEY"], "401\n401\n401\n", "no acepta esa clave"),
    ("FBI_RESEND_API_KEY", NEW["FBI_RESEND_API_KEY"], "000\n503\n000\n", "no contesta"),
])  # fmt: skip
def test_a_key_that_will_not_do_changes_nothing(sb: Sandbox, name: str, key: str, answers: str, says: str) -> None:
    (_home(sb) / "answers").write_text(answers)
    code, said = _secret(sb, name, key)
    assert code == 1 and says in said, said
    assert _file(sb) == SETTINGS and _starts(sb) == [1, 1, 1] and not _told(sb) and not (Path(sb.extra_env["SWITCH_ROOT"]) / "run/predigol-switch").exists()


def test_the_key_of_one_bot_is_not_put_in_the_place_of_the_others(sb: Sandbox) -> None:
    """SEG-043: the two are made in the same page, and the bot of the owner's notices would begin to answer the readers."""
    settings = sb.root / "app.env"
    settings.write_text(settings.read_text().replace(f"FBI_TELEGRAM_BOT_TOKEN=1:{SECRET}", f"FBI_TELEGRAM_BOT_TOKEN={NEW['FBI_TELEGRAM_BOT_TOKEN']}"))
    before = _file(sb)
    code, said = _secret(sb, "FBI_TELEGRAM_READERS_TOKEN", NEW["FBI_TELEGRAM_BOT_TOKEN"])
    assert code == 1 and "Esa es la clave de otro bot, el de FBI_TELEGRAM_BOT_TOKEN" in said and _file(sb) == before and not (_home(sb) / "asked").exists(), said
    assert _secret(sb, "FBI_TELEGRAM_READERS_TOKEN", NEW["FBI_TELEGRAM_READERS_TOKEN"])[0] == 0


def test_one_that_was_made_a_moment_ago_is_tried_again(sb: Sandbox) -> None:
    (_home(sb) / "answers").write_text("401\n000\n200\n")
    assert _secret(sb, "FBI_AI_KEY_ANTHROPIC", NEW["FBI_AI_KEY_ANTHROPIC"])[0] == 0
    (_home(sb) / "answers").write_text("200\n")
    code, said = _secret(sb, "FBI_AI_KEY_ANTHROPIC", NEW["FBI_AI_KEY_ANTHROPIC"])
    assert code == 1 and "Es la misma que ya hay" in said


def test_a_provider_that_says_200_to_anything_is_listened_to(sb: Sandbox) -> None:
    stub = sb.stubs / "curl"
    stub.write_text(stub.read_text().replace('"active": true', '"active": false'))
    code, said = _secret(sb, "FBI_APIFOOTBALL_KEY", NEW["FBI_APIFOOTBALL_KEY"])
    assert code == 1 and "no acepta esa clave" in said and _file(sb) == SETTINGS


@pytest.mark.parametrize(("trouble", "says"), [("unit", "Ya se está haciendo un cambio"), ("chain", "hay un despliegue en marcha"), ("busy", "a mitad de un trabajo largo")])
def test_what_could_stop_it_is_looked_at_before_the_owner_makes_the_new_one(sb: Sandbox, trouble: str, says: str) -> None:
    (_home(sb) / trouble).touch()
    code, said = _secret(sb, "FBI_APIFOOTBALL_KEY", NEW["FBI_APIFOOTBALL_KEY"])
    assert code == 1 and says in said and not (_home(sb) / "asked").exists() and _file(sb) == SETTINGS


@pytest.mark.parametrize("trouble", ["restless", "no.up"])
def test_if_the_services_are_not_well_the_key_of_before_goes_back(sb: Sandbox, trouble: str) -> None:
    (_home(sb) / trouble).touch()
    code, said = _secret(sb, "FBI_TELEGRAM_BOT_TOKEN", NEW["FBI_TELEGRAM_BOT_TOKEN"])
    assert code == 3 and "Sigue puesta la clave de antes" in said and _file(sb) == SETTINGS, said
    assert "Un cambio no quedó bien y " in _told(sb) and not (Path(sb.extra_env["SWITCH_ROOT"]) / "run/predigol-switch").exists()


def test_a_service_that_does_not_have_the_new_key_is_said(sb: Sandbox) -> None:
    (_home(sb) / "forgets").touch()
    code, said = _secret(sb, "FBI_APIFOOTBALL_KEY", NEW["FBI_APIFOOTBALL_KEY"])
    assert code == 4 and "MIRAR: worker no tiene FBI_APIFOOTBALL_KEY=la nueva" in said


def test_the_key_of_the_sessions_does_not_change_a_key(sb: Sandbox, switch: Change, door: Callable[[str], tuple[int, list[str], str, str]]) -> None:
    for order in ("secret list", "secret set FBI_APIFOOTBALL_KEY", "secret set FBI_APIFOOTBALL_KEY --why porque sí", "run secret x FBI_APIFOOTBALL_KEY"):
        code, handed, _, journal = door(order)
        assert (code, handed) == (2, []) and "REJECTED" in journal
    for how in ("set", "off"):
        code, said = switch(how, "FBI_APIFOOTBALL_KEY=ab12", "--why", WHY)
        assert code == 1 and "is not one of the switches" in said and _file(sb) == SETTINGS


def test_a_file_with_the_key_twice_is_not_touched(tmp_path: Path) -> None:
    file = tmp_path / "app.env"
    file.write_text("EXA_API_KEY=a\nEXA_API_KEY=b\n")
    order = [sys.executable, "-I", str(BIN / "switch-words"), "secret", str(KIT / "secrets.conf"), str(file), "EXA_API_KEY"]
    for key, says in ((NEW["EXA_API_KEY"], "defined twice"), ("otra", "does not look like")):
        done = subprocess.run(order, input=key + "\n", capture_output=True, text=True, timeout=30, check=False)
        assert done.returncode == 3 and says in done.stderr and key not in done.stdout + done.stderr
    assert file.read_text() == "EXA_API_KEY=a\nEXA_API_KEY=b\n"
