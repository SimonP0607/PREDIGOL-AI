"""SEG-033 and SEG-037: diag-measure, a script of a session beside production instead of inside it, and with the LAB if it asks for it.

Two things are held here. What can be asked: every word of a question is matched whole against a closed form, and nothing in it can become an option of docker. And what
happens with it: the program runs for real on both sides of a real socket, with a stand-in for docker that keeps its containers in a folder. That the container itself keeps
its promises (no network, no privilege, no disk, no accounts) is tried on the server by `predigolctl diag verify`, with a script of the account.
"""

from __future__ import annotations

import getpass
import http.server
import importlib.machinery
import importlib.util
import io
import itertools
import json
import os
import shutil
import signal
import socket
import socketserver
import subprocess
import sys
import tarfile
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType

import pytest

BIN = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin"
SCRIPT = BIN / "diag-measure"
SECRET = "palabra-que-nadie-debe-ver"  # by its shape, a plain word

DOCKER = r'''
import json, os, pathlib, sys, time
home = pathlib.Path(os.environ["FAKE_DOCKER"]); verb, args = sys.argv[1], sys.argv[2:]
with open(home / "calls", "a") as fh: fh.write(json.dumps(sys.argv[1:]) + "\n")
box = lambda name: home / f"{name}.json"
def state(path):
    c = json.loads(path.read_text())
    if c["State"]["Running"] and time.time() >= c["until"]:
        c["State"] |= {"Running": False, "Status": "exited", "FinishedAt": "2026-12-23T14:00:09.123Z"}; path.write_text(json.dumps(c))
    return c
if verb == "ps": print("\n".join(p.stem for p in sorted(home.glob("predigol-measure-*.json"))))
elif verb == "inspect" and args[-1] == "predigol-worker":
    if (home / "no-worker").exists(): sys.exit(1)
    print(json.dumps({"image": "sha256:0123456789abcdef", "env": json.loads((home / "env").read_text())}))
elif verb == "inspect": print(json.dumps([state(box(n)) for n in args if box(n).exists()]))
elif verb == "run":
    if (home / "broken").exists(): print("no space left on device", file=sys.stderr); sys.exit(125)
    name = args[args.index("--name") + 1]; words = args[args.index("python") + 1:]; words = words[2:] if words[0] == "-c" else words[1:]
    lasts = float(words[words.index("lasts") + 1]) if "lasts" in words else 0
    code = int(words[words.index("ends") + 1]) if "ends" in words else 0
    box(name).write_text(json.dumps({"Name": "/" + name, "until": time.time() + lasts, "State": {"Running": True, "Status": "running", "ExitCode": code, "OOMKilled": False}}))
    (home / f"{name}.log").write_text("\n".join(["first", *words, os.environ["FAKE_SECRET"], "last"]) + "\n")
elif verb == "logs":
    lines = (home / f"{args[-1]}.log").read_text().splitlines()
    print("\n".join(lines[-int(args[1]):] if args[0] == "--tail" else lines))
elif verb == "wait":
    while box(args[0]).exists() and state(box(args[0]))["State"]["Running"]: time.sleep(0.02)
elif verb == "rm": box(args[-1]).unlink(missing_ok=True)
elif verb == "kill":
    if not box(args[0]).exists() or not state(box(args[0]))["State"]["Running"]: sys.exit(1)
    c = json.loads(box(args[0]).read_text()); c["until"] = 0; c["State"]["ExitCode"] = 137; box(args[0]).write_text(json.dumps(c))
'''


# bin/lab.sh, as serve meets it
LAB = """#!/usr/bin/env bash
echo "$*" >> "@fake@/lab"
[[ ! -e "@fake@/lab.closed" ]] || { echo "el laboratorio está cerrado"; exit 1; }
mkdir "$3"
[[ ! -e "@fake@/lab.broken" ]] || { echo "la puerta no se abrió"; echo "por esto" >&2; exit 1; }
echo '{"calls": 12, "usd": "0.4312"}' > "$3/spent.json"
"""


@pytest.fixture(scope="module")
def dm() -> ModuleType:
    loader = importlib.machinery.SourceFileLoader("diag_measure", str(SCRIPT))
    spec = importlib.util.spec_from_loader("diag_measure", loader)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["diag_measure"] = module  # dataclasses look their module up
    loader.exec_module(module)
    return module


# --- what can be asked --------------------------------------------------------------------------------------------------------------------


def test_what_can_be_asked(dm: ModuleType) -> None:
    q = dm.understand(["run", "--minutes", "90", "ia525", "sub/measure525.py", "2026-12-23", "a=b,c"])
    assert (q.verb, q.name, q.file, q.words, q.minutes) == ("run", "ia525", "sub/measure525.py", ("2026-12-23", "a=b,c"), 90)
    assert dm.understand(["start", "ia525", "x.py"]).minutes == dm.MINUTES <= dm.MAX_MINUTES
    assert dm.understand(["run", "-", "x.py"]).brings_folder and dm.understand(["put", "ia525"]).brings_folder
    assert not dm.understand(["run", "ia525", "x.py"]).brings_folder
    assert dm.understand(["out", "ia525-20261223T142501Z-9f3a", "--tail", "50"]).tail == 50
    q = dm.understand(["run", "--minutes", "5", "-m", "scripts.venue_geo", "status", "--limit", "3"])
    assert (q.file, q.words, q.minutes, q.brings_folder) == ("-m scripts.venue_geo", ("status", "--limit", "3"), 5, False), "a script of the package needs no folder"
    assert not q.lab, "the LAB only when it is asked for"
    for words in (["--lab", "--minutes", "60", "-", "x.py"], ["--minutes", "60", "--lab", "-", "x.py"], ["--lab", "--minutes", "60", "-m", "scripts.ia_narrator"]):
        q = dm.understand(["start", *words, "--lab"])
        assert (q.lab, q.minutes, q.words) == (True, 60, ("--lab",)), "and after the script, it is a word of the script's"


@pytest.mark.parametrize(
    "words",
    [
        [], ["serve"], ["bash"], ["put"], ["put", "a", "b"], ["ps", "x"], ["run", "ia525"], ["run", "ia525", "x.py", *["w"] * 60],
        # a name is a name: neither a path nor an option of docker
        ["put", "../x"], ["put", "a/b"], ["put", "/etc/x"], ["put", "."], ["put", ""], ["put", "A"], ["put", "a" * 41], ["put", "a\n"], ["rm", "x,readonly=false"],
        ["run", "--lab"], ["run", "--lab", "ia525"], ["put", "--lab", "ia525"], ["run", "--labo", "ia525", "x.py"],
        ["run", "--privileged", "x.py"], ["run", "--minutes", "0", "a", "x.py"], ["run", "--minutes", "121", "a", "x.py"], ["run", "--minutes"], ["start", "--minutes", "5"],
        # the script is a .py of the folder
        ["run", "a", "/etc/x.py"], ["run", "a", "../x.py"], ["run", "a", "b/../../x.py"], ["run", "a", "-c"], ["run", "a", "--network=host.py"], ["run", "a", "x.sh"], ["run", "a", "x.py\n"],
        ["run", "a", "x.py", "$(id)"], ["run", "a", "x.py", "a;b"], ["run", "a", "x.py", 'a"b'], ["run", "a", "x.py", "a\nb"], ["run", "a", "x.py", ""], ["run", "a", "x.py", "w" * 201],
        # and of the package, only what is in scripts/
        ["run", "-m"], ["run", "-m", "fbi.api.main"], ["run", "-m", "scripts"], ["run", "-m", "scripts.a.b"], ["run", "-m", "scripts.../x"], ["run", "-m", "http.server"], ["run", "-m", "scripts.x", "a;b"], ["put", "-m"],
        ["out", "a"], ["out", "../../etc/passwd"], ["out", "a-20261223T142501Z-9f3a/../b"], ["out", "a-20261223T142501Z-9f3a", "--tail", "-1"],
        ["stop", "predigol-postgres"], ["stop", "--all"],
    ],
)  # fmt: skip
def test_what_cannot(dm: ModuleType, words: list[str]) -> None:
    with pytest.raises(dm.RefusedError):
        dm.understand(words)


@pytest.mark.parametrize("line", [b"", b"hola\n", b'["ps"]', b'{"a": 1}\n', b"[1, 2]\n", b'[["ps"]]\n', b"\xff\xfe\n", b"null\n"])
def test_a_question_is_a_list_of_words(dm: ModuleType, line: bytes) -> None:
    with pytest.raises(dm.RefusedError):
        dm.words_of(line)


# --- the container ------------------------------------------------------------------------------------------------------------------------


@pytest.fixture
def order(dm: ModuleType, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    monkeypatch.setattr(dm, "ACCOUNT", getpass.getuser())
    asked = dm.understand(["run", "ia525", "x.py", "--privileged", "--network=host"])
    made: list[str] = dm.container_of("ia525-20261223T142501Z-9f3a", Path("/f/ia525.tgz"), asked, "sha256:abc", {"FBI_X": "on"})
    return made


def test_the_words_of_a_question_come_after_everything_docker_reads(dm: ModuleType, order: list[str]) -> None:
    at = order.index("sha256:abc")
    assert order[at:] == ["sha256:abc", "--kill-after=10", str(dm.MINUTES * 60), "python", "-c", dm.START, "x.py", "--privileged", "--network=host"]
    assert order[at - 2 : at] == ["--entrypoint", "timeout"], "the program is the time limit, and Python its child"


def test_the_container_has_nothing_it_could_do_harm_with(order: list[str]) -> None:
    options = order[: order.index("sha256:abc")]
    pairs = set(itertools.pairwise(options))
    assert {("--network", "none"), ("--cap-drop", "ALL"), ("--security-opt", "no-new-privileges"), ("--pull", "never"), ("--cpus", "1")} <= pairs
    assert "--read-only" in options and not {"--privileged", "--volume", "-v", "--device", "--cap-add", "--pid", "--userns", "--env-file"} & set(options)
    assert ("--user", f"{os.getuid()}:{os.getgid()}") in pairs, "the account itself, by its numbers"
    assert options[options.index("--memory") + 1] == options[options.index("--memory-swap") + 1], "and no swap"
    mounts = [b for a, b in pairs if a == "--mount"]
    assert {m.split(",")[1] for m in mounts} == {
        "src=/f/ia525.tgz", "src=/run/predigol-diag", "src=/var/lib/predigol-diag/pgpass", "src=/var/lib/predigol-diag-measure/results", "src=/srv/predigol/raw"}  # fmt: skip
    assert all(m.startswith("type=bind,") and m.endswith(",readonly") for m in mounts)
    env = {b.split("=", 1)[0]: b.split("=", 1)[1] for a, b in pairs if a == "--env"}
    assert env["FBI_X"] == "on" and env["FBI_DATABASE_URL"] == "postgresql+psycopg://predigol_readonly@/fbi?host=/run/predigol-diag"


def test_with_the_lab_it_has_one_more_folder_and_still_no_network(dm: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dm, "ACCOUNT", getpass.getuser())
    job, gate = "ia525-20261223T142501Z-9f3a", Path("/g/ia525-20261223T142501Z-9f3a")

    def of(*words: str, gate: Path | None) -> tuple[list[str], set[tuple[str, str]]]:
        folder = None if words[0] == "-m" else Path("/f/ia525.tgz")
        made = dm.container_of(job, folder, dm.understand(["run", *words]), "sha256:abc", {"FBI_X": "on"}, gate)
        return made[made.index("sha256:abc") :], {pair for pair in itertools.pairwise(made[: made.index("sha256:abc")]) if pair[0].startswith("--")}

    program, with_it = of("ia525", "x.py", gate=gate)
    plain, without = of("ia525", "x.py", gate=None)
    assert program == plain and not without - with_it, "all that it cannot do, it still cannot"
    assert {b for a, b in with_it - without if a in ("--env", "--mount")} == {
        f"type=bind,src={gate},dst=/gate,readonly", "FBI_AI_BASE_URL_ANTHROPIC=http://127.0.0.1:8787", "FBI_AI_LEDGER=gate"}  # fmt: skip
    assert of("-m", "scripts.ia_narrator", "7", gate=gate)[0][3:] == ["python", "-c", dm.START, "-m", "scripts.ia_narrator", "7"]
    assert of("-m", "scripts.ia_narrator", "7", gate=None)[0][3:] == ["python", "-m", "scripts.ia_narrator", "7"]


def test_the_script_finds_claude_at_an_address_of_its_own_container(dm: ModuleType, tmp_path: Path) -> None:
    """What START leaves behind it: whoever speaks to that port speaks to the gate's socket, both ways, and at once when there is nobody there."""
    gate = Path(f"/tmp/lab-gate-{os.getpid()}-{time.monotonic_ns()}")  # a socket's path is short
    gate.mkdir()
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]

    class Claude(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            asked = self.rfile.read(int(self.headers["content-length"]))
            if self.path == "/cae":  # it goes without answering
                return
            answer = f"{self.path} {len(asked)} ".encode() + bytes(500_000)
            self.send_response(200)
            self.send_header("content-length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        def log_message(self, *_: object) -> None:
            pass

    claude = socketserver.ThreadingUnixStreamServer(str(gate / "claude.sock"), Claude)
    threading.Thread(target=claude.serve_forever, daemon=True).start()
    (tmp_path / "x.py").write_text(f"""
import concurrent.futures, os, sys, time, urllib.request
def ask(n, path="/v1/messages"):
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:{port}" + path, data=bytes(300_000 + n)), timeout=20) as answer: said = answer.read()
    return said[:20].decode().split()[:2], len(said)
with concurrent.futures.ThreadPoolExecutor(8) as many: print(sys.argv[1:], [one for one in many.map(ask, range(8))])
for path in ("/cae", "/v1/messages"):
    began = time.monotonic()
    try: print("answered", ask(0, path))
    except OSError as exc: print("nobody", "at once" if time.monotonic() - began < 10 else "late")
    if path == "/cae": os.unlink("{gate}/claude.sock")
""")
    start = dm.START.replace("/folder.tgz", str(tmp_path / "none.tgz")).replace("/gate", str(gate)).replace("8787", str(port))
    with open(tmp_path / "said", "w") as said:
        script = subprocess.Popen([sys.executable, "-c", start, str(tmp_path / "x.py"), "dos palabras", "7"], stdout=said, stderr=said, start_new_session=True)
        try:
            assert script.wait(60) == 0, (tmp_path / "said").read_text()
        finally:
            os.killpg(script.pid, signal.SIGKILL)  # what is left of it ends with its container; here, by hand
    claude.shutdown()
    claude.server_close()
    shutil.rmtree(gate)
    first, *others = (tmp_path / "said").read_text().splitlines()
    assert first.startswith("['dos palabras', '7'] ") and first.count("'/v1/messages'") == 8 and all(f"'{300_000 + n}'" in first for n in range(8)), first
    assert others == ["nobody at once"] * 2, "neither when the gate goes half way nor when it is not there does it wait"


def test_of_the_settings_only_the_plain_words_go(dm: ModuleType, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "app.env").write_text(f"SOME_TOKEN={SECRET}\n")
    monkeypatch.setattr(dm, "SANITIZE", str(BIN / "diag-sanitize"))
    monkeypatch.setenv("PREDIGOL_DIAG_SECRET_FILES", str(tmp_path / "app.env"))
    monkeypatch.setenv("PREDIGOL_DIAG_SALT_FILE", str(tmp_path / "salt"))
    plain = {"FBI_AI_MODE": "shadow", "FBI_CALENDAR_FACTS": "on", "FBI_AI_BUDGET_USD": "12.5", "FBI_AI_MODEL": "model-name-4-5", "FBI_REVIEW_V2": "sample", "FBI_LEAGUES": "a,b,c"}
    keys = {"FBI_APIFOOTBALL_KEY": "word", "FBI_TELEGRAM_BOT_TOKEN": "123:abc", "FBI_SYNTHETIC_PASSWORD": "short"}
    out = {
        "FBI_DATABASE_URL": "postgresql://u:p@h/d", "FBI_TELEGRAM_CHAT_ID": "12345", "FBI_OWNER_EMAIL": "name", "FBI_SYNTHETIC_USER": "robot", "FBI_ALERT_CHANNEL": "canal",
        "FBI_SOMETHING": "Mixed", "FBI_LONG_NUMBER": "123456", "FBI_PHRASE": "two words", "FBI_ODD": SECRET, "FBI_EMPTY": "",
        "POSTGRES_PASSWORD": "x", "EXA_API_KEY": "x", "PATH": "/usr/bin"}  # fmt: skip
    env = [f"{k}={v}" for k, v in (plain | keys | out).items()]
    assert dm.plain_settings(env) == plain | dict.fromkeys(keys, "not-here")


def test_root_reads_the_plain_words_for_the_snapshot_of_the_settings(dm: ModuleType, server: Path) -> None:
    """`settings` (bin/diag-snapshot.sh): what is a plain word, a line each; not even that a key exists, and nothing at all when the worker does not answer."""
    env = ["FBI_NEWS_FEED=1", "FBI_AI_MODE=shadow", f"FBI_AI_KEY={SECRET}", f"FBI_ODD={SECRET}", "FBI_OWNER_EMAIL=name", "PATH=/usr/bin"]
    (server / "docker" / "env").write_text(json.dumps(env))
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "settings"], capture_output=True, text=True, timeout=30, check=False)
    assert (done.returncode, done.stdout) == (0, "FBI_AI_MODE=shadow\nFBI_NEWS_FEED=1\n"), done.stderr
    (server / "docker" / "env").unlink()
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "settings"], capture_output=True, text=True, timeout=30, check=False)
    assert done.returncode == 1 and done.stdout == ""


# --- both sides, for real -----------------------------------------------------------------------------------------------------------------

Ask = Callable[..., tuple[int, str, str]]


@pytest.fixture
def server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """The socket of the account, with somebody in the place of systemd: a `serve` for each connection."""
    stubs, fake = tmp_path / "stubs", tmp_path / "docker"
    stubs.mkdir()
    fake.mkdir()
    (stubs / "docker").write_text(f"#!{sys.executable}\n{DOCKER}")
    (stubs / "docker").chmod(0o755)
    (fake / "env").write_text(json.dumps(["FBI_AI_MODE=shadow", f"FBI_AI_KEY={SECRET}", "FBI_AI_MODEL_FINAL=anthropic:claude-opus-5-5", "FBI_AI_MODEL_BULK=otro:modelo"]))
    (stubs / "lab.sh").write_text(LAB.replace("@fake@", str(fake)))
    (stubs / "lab.sh").chmod(0o755)
    (tmp_path / "secrets.env").write_text(f"SOME_TOKEN={SECRET}\n")
    (tmp_path / "state").mkdir()
    path = f"/tmp/diag-measure-{os.getpid()}-{time.monotonic_ns()}"  # a socket's path is short, and pytest's folders are not
    for name, value in {
        "PATH": f"{stubs}:{os.environ['PATH']}", "FAKE_DOCKER": str(fake), "FAKE_SECRET": SECRET, "PREDIGOL_MEASURE_SOCKET": path, "PREDIGOL_MEASURE_ACCOUNT": getpass.getuser(),
        "PREDIGOL_MEASURE_DIR": str(tmp_path / "measure"), "PREDIGOL_MEASURE_FREE_MB": "1", "PREDIGOL_MEASURE_WAIT": "20", "PREDIGOL_STATE_DIR": str(tmp_path / "state"),
        "PREDIGOL_DIAG_SANITIZE": str(BIN / "diag-sanitize"), "PREDIGOL_DIAG_SECRET_FILES": str(tmp_path / "secrets.env"), "PREDIGOL_DIAG_SALT_FILE": str(tmp_path / "salt"),
        "PREDIGOL_MEASURE_LAB": str(stubs / "lab.sh"),
    }.items():  # fmt: skip
        monkeypatch.setenv(name, value)
    door = socket.socket(socket.AF_UNIX)
    door.bind(path)
    door.listen(20)
    serving: list[subprocess.Popen[bytes]] = []

    def accept() -> None:
        while True:
            try:
                connection, _ = door.accept()
            except OSError:
                return
            with connection, open(tmp_path / "journal", "ab") as journal:
                serving.append(subprocess.Popen([sys.executable, "-I", str(SCRIPT), "serve"], stdin=connection.fileno(), stdout=connection.fileno(), stderr=journal))

    threading.Thread(target=accept, daemon=True).start()
    yield tmp_path
    door.shutdown(socket.SHUT_RDWR)
    door.close()
    Path(path).unlink()
    for one in serving:
        one.kill()
        one.wait()


@pytest.fixture
def ask(server: Path) -> Ask:
    def _ask(*words: str, folder: bytes = b"") -> tuple[int, str, str]:
        done = subprocess.run([sys.executable, "-I", str(SCRIPT), "ask", *words], input=folder, capture_output=True, timeout=60, check=False)
        return done.returncode, done.stdout.decode(), done.stderr.decode()

    return _ask


def tgz(**files: str) -> bytes:
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        for name, text in files.items():
            info = tarfile.TarInfo(f"{name}.py")
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text.encode()))
    return raw.getvalue()


def calls(server: Path, verb: str) -> list[list[str]]:
    return [c for c in map(json.loads, (server / "docker" / "calls").read_text().splitlines()) if c[0] == verb]


def test_a_script_with_its_folder_runs_and_its_result_comes_back(ask: Ask, server: Path) -> None:
    code, out, err = ask("run", "-", "x.py", "ab12" * 16, folder=tgz(x="print(1)"))
    assert (code, out.splitlines()) == (0, ["first", "x.py", "ab12" * 16, "<masked>", "last"]), "what it printed, a hash too, and the server's secrets masked by their value"
    assert "ended with 0" in err and err.startswith("measure: once-")
    assert len(calls(server, "rm")) == 1, "its container is gone"
    assert not list((server / "measure" / "folders").iterdir()), "and so is a folder that came with the question"
    assert SECRET not in (server / "journal").read_text()


def test_a_script_of_the_package_runs_where_production_keeps_it(ask: Ask, server: Path) -> None:
    code, out, err = ask("run", "-m", "scripts.venue_geo", "status")
    assert code == 0 and out.splitlines()[1:3] == ["scripts.venue_geo", "status"], (out, err)
    assert err.startswith("measure: venue_geo-")
    [order] = calls(server, "run")
    assert order[order.index("--workdir") + 1] == "/app" and order[-3:] == ["-m", "scripts.venue_geo", "status"]
    assert not [x for x in order if "folder.tgz" in x], "nothing came with it"
    assert ("--network", "none") in set(itertools.pairwise(order)) and "predigol_readonly" in " ".join(order), "and it can only look"


def test_a_folder_that_stays(ask: Ask, server: Path) -> None:
    assert ask("run", "ia525", "x.py")[0] == 1, "it is not there yet"
    assert ask("put", "ia525", folder=tgz(x="1"))[0] == 0
    for _ in range(2):
        assert ask("run", "ia525", "x.py")[0] == 0
    code, out, err = ask("ps")
    assert code == 0 and "folders kept: ia525" in err and out.count("ended with 0") == 2
    assert ask("rm", "ia525")[0] == 0 and ask("rm", "ia525")[0] == 1
    assert ask("run", "ia525", "x.py")[0] == 1


def test_the_exit_of_the_script_is_the_answer(ask: Ask) -> None:
    code, out, err = ask("run", "-", "x.py", "ends", "3", folder=tgz(x="1"))
    assert code == 1 and "ended with 3" in err and out.startswith("first\n")
    assert "ended with 124 (out of time)" in ask("run", "-", "x.py", "ends", "124", folder=tgz(x="1"))[2]


def test_without_waiting(ask: Ask, server: Path) -> None:
    ask("put", "ia525", folder=tgz(x="1"))
    job = ask("start", "ia525", "x.py", "lasts", "300")[1].strip()
    assert "running" in ask("ps")[1]
    code, out, err = ask("out", job, "--tail", "2")
    assert (code, out, err) == (0, "<masked>\nlast\n", "measure: still running\n")
    assert ask("stop", job)[0] == 0
    for _ in range(100):  # the one that started it collects it
        if (server / "measure" / "results" / f"{job}.txt").exists():
            break
        time.sleep(0.05)
    code, out, err = ask("out", job)
    assert code == 0 and "ended with 137 (stopped)" in err and out.startswith("first\n") and SECRET not in out
    assert ask("out", job, "--tail", "1")[1] == "last\n"
    assert ask("stop", job)[0] == 1 and ask("out", "ia525-20261223T142501Z-9f3a")[0] == 1


def test_what_a_dead_server_left_running_is_collected_by_the_next_question(ask: Ask, server: Path) -> None:
    ask("put", "ia525", folder=tgz(x="1"))
    job = ask("start", "ia525", "x.py", "lasts", "300")[1].strip()
    subprocess.run(["pkill", "-KILL", "-f", f"{SCRIPT} serve"], check=False)
    box = server / "docker" / f"predigol-measure-{job}.json"
    box.write_text(json.dumps(json.loads(box.read_text()) | {"until": 0}))
    assert "ended with 0" in ask("ps")[1] and not box.exists()


def test_when_one_more_does_not_start(ask: Ask, server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ask("put", "ia525", folder=tgz(x="1"))
    for _ in range(3):
        assert ask("start", "ia525", "x.py", "lasts", "300")[0] == 0
    assert "3 are running already" in ask("start", "ia525", "x.py")[2]
    for box in (server / "docker").glob("predigol-measure-*.json"):
        box.unlink()
    lock = server / "state" / "deploy.lock"
    with subprocess.Popen(["flock", str(lock), "sleep", "30"]) as deploy:
        while not lock.exists():
            time.sleep(0.01)
        time.sleep(0.2)
        assert "a deploy is changing the server" in ask("start", "ia525", "x.py")[2]
        subprocess.run(["pkill", "-P", str(deploy.pid)], check=False)
    monkeypatch.setenv("PREDIGOL_MEASURE_FREE_MB", "99999999")
    assert "MB available" in ask("start", "ia525", "x.py")[2]
    monkeypatch.setenv("PREDIGOL_MEASURE_FREE_MB", "1")
    (server / "docker" / "broken").touch()
    code, out, err = ask("run", "-", "x.py", folder=tgz(x="1"))
    assert (code, out) == (1, "") and "docker did not start it" in err and "no space" not in err, "why is for the journal"
    assert "no space left" in (server / "journal").read_text()
    assert [p.name for p in (server / "measure" / "folders").iterdir()] == ["ia525.tgz"]


def test_a_folder_that_is_not_one_is_not_kept(ask: Ask, server: Path) -> None:
    for folder, why in ((b"", "no folder came"), (b"hello", "must be a tar.gz"), (b"\x1f\x8b" + bytes(41 << 20), "over 40 MB")):
        code, _, err = ask("put", "ia525", folder=folder)
        assert code == 64 and why in err
    assert not list((server / "measure" / "folders").iterdir())


def gates(server: Path) -> tuple[list[str], list[str]]:
    """The gates that were asked to go, and the folders that are left of them."""
    told = [c[-1] for c in calls(server, "kill") if c[1:3] == ["--signal", "TERM"]]
    return told, [p.name for p in (server / "measure" / "gates").iterdir()]


def test_with_the_lab_it_asks_claude_and_says_what_it_cost(ask: Ask, server: Path) -> None:
    code, out, err = ask("run", "--lab", "--minutes", "60", "-", "x.py", "b", "30", folder=tgz(x="1"))
    assert code == 0 and out.splitlines()[:4] == ["first", "x.py", "b", "30"], (out, err)
    job = err.removeprefix("measure: ").split()[0]
    assert err.rstrip().endswith("; Claude: calls 12, USD 0.4312") and "; Claude: calls 12, USD 0.4312" in ask("ps")[1]
    gate = server / "measure" / "gates" / job
    assert (server / "docker" / "lab").read_text() == f"gate {job} {gate} 60\n"
    [order] = calls(server, "run")
    assert {f"type=bind,src={gate},dst=/gate,readonly", "FBI_AI_LEDGER=gate", "FBI_AI_MODEL_FINAL=anthropic:claude-opus-5-5", "FBI_AI_KEY=not-here"} <= set(order)
    assert not [x for x in order if "FBI_AI_MODEL_BULK" in x], "only a model of Claude"
    assert gates(server) == ([f"predigol-lab-gate-{job}"], []), "its gate goes with it"
    ask("run", "-", "x.py", folder=tgz(x="1"))
    assert not [x for x in calls(server, "run")[1] if x.startswith(("type=bind", "FBI_AI")) and ("gate" in x or "MODEL" in x)], "and without --lab there is nothing of that"


def test_when_there_is_no_lab_nothing_starts(ask: Ask, server: Path) -> None:
    (server / "docker" / "lab.closed").touch()
    code, out, err = ask("run", "--lab", "-", "x.py", folder=tgz(x="1"))
    assert (code, out) == (1, "") and "el laboratorio está cerrado" in err
    (server / "docker" / "lab.closed").unlink()
    (server / "docker" / "lab.broken").touch()
    code, out, err = ask("run", "--lab", "-", "x.py", folder=tgz(x="1"))
    assert (code, out) == (1, "") and "la puerta no se abrió" in err and "por esto" not in err and "por esto" in (server / "journal").read_text()
    (server / "docker" / "lab.broken").unlink()
    assert not calls(server, "run") and not list((server / "measure" / "folders").iterdir()) and gates(server)[1] == []
    (server / "docker" / "broken").touch()
    assert "docker did not start it" in ask("run", "--lab", "-", "x.py", folder=tgz(x="1"))[2]
    told, left = gates(server)
    assert len(told) == 2 and left == [], "a gate without a measurement goes"


def test_one_at_a_time_with_the_lab_and_its_gate_goes_when_it_is_stopped(ask: Ask, server: Path) -> None:
    ask("put", "ia525", folder=tgz(x="1"))
    job = ask("start", "--lab", "ia525", "x.py", "lasts", "300")[1].strip()
    assert f"there is one with the LAB already: {job}" in ask("start", "--lab", "ia525", "x.py")[2]
    assert ask("run", "ia525", "x.py")[0] == 0 and gates(server) == ([], [job]), "the others go on, and leave it alone"
    assert ask("stop", job)[0] == 0
    for _ in range(100):
        if gates(server)[1] == []:
            break
        time.sleep(0.05)
    assert gates(server) == ([f"predigol-lab-gate-{job}"], [])
    (server / "measure" / "gates" / "ia525-20261223T142501Z-9f3a").mkdir()  # of a server that died half way
    ask("ps")
    assert gates(server) == ([f"predigol-lab-gate-{job}", "predigol-lab-gate-ia525-20261223T142501Z-9f3a"], [])


def test_without_the_sanitizer_nothing_is_shown(ask: Ask, server: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ask("put", "ia525", folder=tgz(x="1"))
    job = ask("start", "ia525", "x.py", "lasts", "300")[1].strip()
    monkeypatch.setenv("PREDIGOL_DIAG_SANITIZE", "/bin/false")
    code, out, err = ask("out", job)
    assert (code, out) == (1, "") and "the sanitizer failed" in err
    code, out, _ = ask("start", "ia525", "x.py")
    assert (code, out) == (1, ""), "and nothing starts: the settings go through it too"


def test_what_is_old_goes(ask: Ask, server: Path) -> None:
    ask("put", "old", folder=tgz(x="1"))
    ask("put", "new", folder=tgz(x="1"))
    ask("run", "old", "x.py")
    long_ago = time.time() - 8 * 86400
    for path in [*(server / "measure" / "folders").glob("old*"), *(server / "measure" / "results").iterdir()]:
        os.utime(path, (long_ago, long_ago))
    _, out, err = ask("ps")
    assert (out, err) == ("", "measure: folders kept: new\n") and not list((server / "measure" / "results").iterdir())


def test_the_door_asks_again_what_the_client_asked(server: Path) -> None:
    """Whoever has the account's key speaks to the socket without the program that keeps the forms: root's side matches them all again."""
    for words in (["run", "--privileged", "x.py"], ["put", "../x"], ["stop", "predigol-postgres"], ["serve"], "ps", {"a": 1}):
        with socket.socket(socket.AF_UNIX) as raw:
            raw.connect(os.environ["PREDIGOL_MEASURE_SOCKET"])
            raw.sendall(json.dumps(words).encode() + b"\n")
            raw.shutdown(socket.SHUT_WR)
            assert json.loads(raw.makefile("rb").readline())["code"] == 64
    assert not (server / "docker" / "calls").exists(), "docker was not asked anything"


def test_a_server_without_measurements_says_so(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    done = subprocess.run([sys.executable, "-I", str(SCRIPT), "ask", "ps"], env=os.environ | {"PREDIGOL_MEASURE_SOCKET": str(tmp_path / "no")}, capture_output=True, text=True, check=False)
    assert done.returncode == 1 and "it is not open on this server" in done.stderr
