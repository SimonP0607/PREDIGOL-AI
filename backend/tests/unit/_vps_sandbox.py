"""A sandbox for the server's shell scripts (deploy/vps/bin): stand-ins for rclone, docker, age and date on PATH, so that
backup.sh, raw-sync.sh, r2-lock-check.sh, r2-setup.sh and prune.sh run for real - their own code, not a copy of it -
against a folder that plays the bucket and a JSON file that plays Docker.

The stand-in rclone knows what the scripts ask of it (copyto, copy, lsjson, lsf, deletefile, cat, config file) and applies the
rules R2 will apply: bucket locks by key prefix (a delete or an overwrite under one is refused, a new object is accepted), and
`--immutable`. It records every call, so a test can also say what was NEVER asked of the bucket (a delete).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

BIN = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "bin"
TOOLS = ("bash", "jq", "flock", "sha256sum")


def tools_present() -> bool:
    return all(shutil.which(t) for t in TOOLS)


RCLONE_STUB = """#!__PY__
import fnmatch, json, os, re, shutil, sys, time

ROOT = os.environ["RCLONE_STUB_ROOT"]
LOCKED = [p for p in os.environ.get("RCLONE_STUB_LOCKED", "").split(",") if p]
DENY_PUT = [p for p in os.environ.get("RCLONE_STUB_DENY_PUT", "").split(",") if p]
LOG = os.environ.get("RCLONE_STUB_LOG")
REFUSAL = os.environ.get("RCLONE_STUB_REFUSAL", "AccessDenied: the object is locked")
SHORT = bool(os.environ.get("RCLONE_STUB_SHORT_UPLOAD"))
TRUNCATE = os.environ.get("RCLONE_STUB_TRUNCATE_MATCH", "")
REMOTE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*):(.*)$", re.S)
VALUE_FLAGS = {"s3-chunk-size", "s3-upload-concurrency", "retries", "low-level-retries", "contimeout", "timeout", "count",
               "transfers", "checkers", "include", "exclude", "min-age", "min-size", "log-level", "stats", "log-file", "filter"}
flags, positional, args = {}, [], sys.argv[1:]
i = 0
while i < len(args):
    a = args[i]
    if a.startswith("--"):
        name = a[2:]
        if name in VALUE_FLAGS:
            flags.setdefault(name, []).append(args[i + 1])
            i += 2
        else:
            flags[name] = [True]
            i += 1
    else:
        positional.append(a)
        i += 1
if LOG:
    with open(LOG, "a") as fh:
        fh.write(json.dumps({"argv": sys.argv[1:]}) + "\\n")


def remote(path):  # the part after `name:` of a remote path (any remote name: r2:, PITRTOKEN:); None for a local path
    m = REMOTE.match(path)
    return m.group(2) if m else None


def real(path):
    rest = remote(path)
    return os.path.join(ROOT, rest) if rest is not None else path


def key(path):
    rest = remote(path)
    return rest.split("/", 1)[1] if rest and "/" in rest else ""


def locked(path):
    return remote(path) is not None and any(key(path).startswith(p) for p in LOCKED)


def denied(path):
    return remote(path) is not None and any(key(path).startswith(p) for p in DENY_PUT)


def die(msg, code=1):
    sys.stderr.write("ERROR : " + msg + "\\n")
    sys.exit(code)


def no_head(path):
    # What the real R2 does to rclone 1.60.x (Ubuntu 24.04 ships 1.60.1), seen on the real bucket on 2026-10-26: the answer to the PUT
    # carries a version id, rclone then asks HEAD <object>?versionId=..., R2 answers 501 NotImplemented, and rclone reports the
    # upload as failed although the object IS stored. `no_head` (in the remote's section of the config file, as
    # RCLONE_CONFIG_<NAME>_NO_HEAD, or --s3-no-head) makes rclone trust the 200 of the PUT instead.
    if "s3-no-head" in flags:
        return True
    name = REMOTE.match(path).group(1)
    env = os.environ.get("RCLONE_CONFIG_" + name.upper() + "_NO_HEAD")
    if env is not None:
        return env.strip().lower() == "true"
    conf, section = os.environ.get("RCLONE_CONFIG", ""), None
    if conf and os.path.isfile(conf):
        with open(conf) as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1]
                elif section == name:
                    k, _, v = line.partition("=")
                    if k.strip() == "no_head":
                        return v.strip().lower() == "true"
    return False


def put(src, dst):
    target = real(dst)
    src = real(src)
    size = os.path.getsize(src)
    if denied(dst):
        die("%s: AccessDenied: this token cannot write here" % dst)
    if os.path.exists(target):
        same = os.path.getsize(target) == size
        if "immutable" in flags and same:
            return "skipped"
        if "immutable" in flags:
            die("%s: immutable file modified" % dst)
        if locked(dst):
            die("%s: %s" % (dst, REFUSAL))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(src, target)
    if (SHORT and target.endswith(".age")) or (TRUNCATE and TRUNCATE in dst):
        with open(target, "r+b") as fh:
            fh.truncate(max(size - 1, 0))
    if remote(dst) is not None and not no_head(dst):
        die("%s: Failed to copy: NotImplemented: Not Implemented status code: 501, request id: , host id: "
            % os.path.basename(dst))
    return "copied"


cmd = positional[0]
rest = positional[1:]
if cmd == "config" and rest[:1] == ["file"]:
    print("Configuration file is stored at:")
    print(os.environ.get("RCLONE_CONFIG", "/nonexistent/rclone.conf"))
elif cmd == "copyto":
    put(rest[0], rest[1])
elif cmd == "copy":
    src, dst = rest
    if not os.path.isdir(src):
        die("directory not found", 3)
    excludes = flags.get("exclude", [])
    failed = 0
    for base, _, files in os.walk(src):
        for name in sorted(files):
            if any(fnmatch.fnmatch(name, pat) for pat in excludes):
                continue
            path = os.path.join(base, name)
            if "min-size" in flags and os.path.getsize(path) < 1:
                continue
            rel = os.path.relpath(path, src)
            try:
                outcome = put(path, dst.rstrip("/") + "/" + rel)
            except SystemExit:
                failed += 1  # like rclone: this file is reported, the others still go, the exit status says it
                continue
            if outcome == "copied" and flags.get("log-file"):
                with open(flags["log-file"][0], "a") as fh:
                    fh.write("INFO  : %s: Copied (new)\\n" % rel)
    if failed:
        sys.exit(1)
elif cmd == "lsjson":
    target = real(rest[0])
    if os.path.isfile(target):
        print(json.dumps([{"Name": os.path.basename(target), "Size": os.path.getsize(target), "IsDir": False}]))
    elif os.path.isdir(target):
        print(json.dumps([{"Name": n, "Size": os.path.getsize(os.path.join(target, n)), "IsDir": False}
                          for n in sorted(os.listdir(target)) if os.path.isfile(os.path.join(target, n))]))
    else:
        die("directory not found", 3)
elif cmd == "lsf":
    target = real(rest[0])
    if os.path.isfile(target):
        print(os.path.basename(target))
    elif os.path.isdir(target):
        includes = flags.get("include", ["*"])
        limit = None
        if "min-age" in flags:
            limit = time.time() - float(flags["min-age"][0].rstrip("d")) * 86400
        for n in sorted(os.listdir(target)):
            p = os.path.join(target, n)
            if os.path.isfile(p) and any(fnmatch.fnmatch(n, pat) for pat in includes) and (limit is None or os.path.getmtime(p) < limit):
                print(n)
    else:
        die("directory not found", 3)
elif cmd == "deletefile":
    target = real(rest[0])
    if not os.path.isfile(target):
        die("object not found", 4)
    if locked(rest[0]):
        die("%s: %s" % (rest[0], REFUSAL))
    os.remove(target)
elif cmd == "cat":
    target = real(rest[0])
    if not os.path.isfile(target):
        die("object not found", 3)
    with open(target, "rb") as fh:
        data = fh.read(int(flags["count"][0])) if "count" in flags else fh.read()
    sys.stdout.buffer.write(data)
else:
    die("the stand-in rclone does not know " + cmd, 9)
"""

DOCKER_STUB = """#!__PY__
import json, os, subprocess, sys

STATE = os.environ["DOCKER_STUB_STATE"]
with open(STATE) as fh:
    state = json.load(fh)
args = sys.argv[1:]


def save():
    with open(STATE, "w") as fh:
        json.dump(state, fh)


def run_inner(script, extra):
    # `docker run --entrypoint sh IMAGE -c SCRIPT ARG0 ARGS...`: the container's shell script, run here with the real sh. The programs it
    # calls are recorders (pgbackrest writes its argument list, one JSON line per call, to pgbackrest-argv.log beside docker.json).
    here = os.path.dirname(STATE)
    fake = os.path.join(here, "container-bin")
    os.makedirs(fake, exist_ok=True)
    bodies = {
        "predigol-entrypoint": "#!/bin/sh\\nexit 0\\n",
        "su-exec": "#!/bin/sh\\nshift\\nexec \\"$@\\"\\n",
        "postgres": "#!/bin/sh\\nexit 0\\n",
        "pgbackrest": "#!" + sys.executable + "\\nimport json, os, sys\\nwith open(" + repr(os.path.join(here, "pgbackrest-argv.log")) +
                      ", 'a') as fh:\\n    fh.write(json.dumps(sys.argv[1:]) + chr(10))\\nsys.exit(1 if os.environ.get('PGBACKREST_STUB_FAILS') else 0)\\n",
    }
    for name, body in bodies.items():
        path = os.path.join(fake, name)
        with open(path, "w") as fh:
            fh.write(body)
        os.chmod(path, 0o755)
    env = dict(os.environ, PATH=fake + os.pathsep + os.environ["PATH"])
    if state.get("pgbackrest_fails"):
        env["PGBACKREST_STUB_FAILS"] = "1"
    return subprocess.run(["sh", "-c", script, *extra], env=env, check=False).returncode


def env_file_values(path):
    values = {}
    with open(path) as fh:
        for line in fh:
            line = line.rstrip("\\n")
            if "=" in line and not line.lstrip().startswith("#"):
                name, value = line.split("=", 1)
                values[name] = value
    return values


if args[:1] == ["compose"]:
    if "up" in args:
        # What compose builds the container from: the --env-file, but a variable that is set in the caller's ENVIRONMENT wins
        # over it - even an empty one. A script that edits the file and then runs `compose up` therefore gets its OLD values
        # unless it unsets them first (lib.sh exports every name the file holds).
        file_values = env_file_values(args[args.index("--env-file") + 1])
        names = {k for k in set(file_values) | set(os.environ) if k.startswith("PITR_S3_")}
        effective = {k: os.environ[k] if k in os.environ else file_values.get(k, "") for k in sorted(names)}
        state.setdefault("ups", []).append({"args": args[args.index("up") + 1:], "env": effective})
        box = state.setdefault("pg", {"image": "predigol-postgres:stand-in"})
        box["status"] = "running"
        if not state.get("ignores_up"):  # (a compose that finds nothing to change leaves the container as it was)
            box["env"] = effective
        bad = state.get("unhealthy_with_pitr") and effective.get("PITR_S3_BUCKET")
        box["health"] = "unhealthy" if bad else "healthy"
        save()
        sys.exit(0)
    if "exec" not in args:
        sys.exit(0)
    tail = args[args.index("exec") + 1:]
    tail = [a for a in tail if a != "-T"]
    assert tail[0] == "postgres", tail
    prog, rest = tail[1], tail[2:]
    if prog == "psql":
        if state.get("psql_fails"):
            sys.exit(1)
        if "-c" not in rest:  # OPS-038: the one session of backup.sh, given on stdin, that counts and runs pg_dump in its own snapshot
            script = sys.stdin.read()
            state.setdefault("sessions", []).append(script)
            save()
            print(json.dumps(state.get("counts", {"core.fixtures": 10, "auth.users": 2})))
            sys.stdout.flush()
            dump = [ln for ln in script.splitlines() if ln.startswith("\\\\!")][0]
            if state.get("dump_fails"):  # pg_dump says no: the script ends with an error of its own, which is status 3 of psql
                sys.stderr.write("pg_dump: error: stand-in\\nERROR:  division by zero\\n")
                sys.exit(3)
            name = dump.split('--file="/backups/', 1)[1].split('"', 1)[0]
            with open(os.path.join(os.environ["PREDIGOL_DATA"], "backups", "db", name), "wb") as fh:
                fh.write(b"PGDMP-stand-in " + os.urandom(64))
            sys.exit(0)
        query = [rest[i + 1] for i, a in enumerate(rest) if a == "-c"][-1]
        if "alembic_version" in query:
            print("0093")
        elif "status_group = 'live'" in query:
            print(state.get("live", 0))
        elif "jsonb_build_object" in query and "catalog" in state:
            print(json.dumps(state["catalog"]))
        else:
            print("")
    elif prog == "pg_dump" and "--version" in rest:
        print("pg_dump (PostgreSQL) 16.15")
    elif prog == "pg_dump":
        sys.stderr.write("OPS-038: the dump starts from the session that counts, never by itself\\n")
        sys.exit(9)
    elif prog == "pg_restore":
        sys.exit(1 if os.environ.get("DOCKER_STUB_RESTORE_FAILS") else 0)
    sys.exit(0)

if args[:1] == ["inspect"]:  # state["pg"] = the database container, state["boxes"][name] = a throwaway one: {status, health, image}
    box = state.get("pg") if args[-1] == "predigol-postgres" else state.get("boxes", {}).get(args[-1])
    if box is None:
        sys.stderr.write("Error: No such object: %s\\n" % args[-1])
        sys.exit(1)
    out = args[args.index("-f") + 1]
    env_lines = "".join("%s=%s\\n" % kv for kv in sorted(box.get("env", {}).items()))
    out = out.replace("{{range .Config.Env}}{{println .}}{{end}}", env_lines)
    out = out.replace("{{if .State.Health}}{{.State.Health.Status}}{{end}}", box.get("health", ""))
    out = out.replace("{{.State.Status}}", box["status"]).replace("{{.Config.Image}}", box["image"])
    if "{{" in out:
        sys.stderr.write("the stand-in docker does not know the format %s\\n" % args)
        sys.exit(9)
    print(out)
elif args[:1] == ["exec"]:  # docker exec [-u USER] CONTAINER predigol-pitr info | stanza-create | check
    words = args[1:]
    while words and words[0].startswith("-"):
        words = words[2:] if words[0] in ("-u", "-e", "-w") else words[1:]
    container, prog, tail = words[0], words[1], words[2:]
    if prog == "psql" and container in state.get("boxes", {}):  # a throwaway server: promoted unless it never finishes recovering
        if state["boxes"][container]["status"] != "running":
            sys.stderr.write("Error response from daemon: container is not running\\n")
            sys.exit(1)
        print("f" if state["boxes"][container].get("promoted") else "t")
        sys.exit(0)
    if prog == "psql" and "database_bytes" in state and "pg_database_size" in tail[-1]:  # the live database, asked for its size
        print(state["database_bytes"])
        sys.exit(0)
    if prog == "psql":  # state["answers"] = [[a piece of the query, what the live database says to it], ...] (OPS-043)
        for piece, answer in state.get("answers", []):
            if piece in tail[-1]:
                state.setdefault("asked_sql", []).append(tail[-1])
                save()
                print(answer)
                sys.exit(0)
    if prog != "predigol-pitr":
        sys.stderr.write("the stand-in docker does not know %s\\n" % args)
        sys.exit(9)
    box = state.setdefault("pitr", {})
    box.setdefault("calls", []).append(tail[0])
    save()
    if tail[0] == "info":
        print(json.dumps([{"status": {"code": 0}, "backup": box.get("backups", []), "archive": box.get("archive", [])}] if box.get("stanza") else []))
    elif tail[0] == "repo-ls":  # pitr["repo"] = {a folder of the repository: [the files in it]}; without it nobody answers, nor for the ones of "repo_fails"
        if "repo" not in box or tail[1] in box.get("repo_fails", []):
            sys.stderr.write("ERROR: [103]: unable to find a valid repository\\n")
            sys.exit(103)
        print("\\n".join(box["repo"].get(tail[1], [])))
    elif tail[0] == "backup":
        box.setdefault("asked", []).append(tail[1])
        box.setdefault("backups", []).append({"type": tail[1].split("=", 1)[1]})
        save()
    elif tail[0] == "stanza-create":
        box["stanza"] = True
        save()
    elif tail[0] == "check" and state.get("pitr_check_fails"):
        sys.stderr.write("ERROR: [082]: WAL segment was not archived before the 60000ms timeout\\n")
        sys.exit(1)
elif args[:1] == ["run"]:  # pitr.sh test / restore (a detached, named throwaway server) and recover (a foreground one-off)
    code = 0
    if "--entrypoint" in args:
        inner = args[args.index("--entrypoint") + 1:]  # sh IMAGE -c SCRIPT [ARG0 ARGS...]
        if inner[0] == "sh" and len(inner) > 3 and inner[2] == "-c":
            code = run_inner(inner[3], inner[4:])
    state.setdefault("runs", []).append(args)
    if "--name" in args:
        crashes = bool(state.get("throwaway_crashes")) or code != 0  # it never finishes recovering: it is not running any more
        state.setdefault("boxes", {})[args[args.index("--name") + 1]] = {
            "status": "exited" if crashes else "running",
            "health": "",
            "image": "throwaway",
            "promoted": not crashes,
        }
        print("container-id")
    save()
    if "--name" not in args:
        sys.exit(code)
elif args[:2] == ["rm", "-f"]:
    state.get("boxes", {}).pop(args[2], None)
    state.setdefault("rm", []).append(args[2])
    save()
elif args[:2] == ["ps", "-a"]:
    if "-q" in args:
        volume = [a.split("=", 1)[1] for a in args if a.startswith("volume=")][0]
        print("\\n".join("c%d" % n for n, c in enumerate(state.get("containers", [])) if volume in state.get("uses", {}).get(c, [])))
    else:
        print("\\n".join(state.get("containers", [])))
elif args[:2] == ["image", "ls"]:
    repo = args[2]
    print("\\n".join(r.split(":", 1)[1] for r in state["images"] if r.split(":", 1)[0] == repo))
elif args[:2] == ["image", "inspect"]:
    print(state["images"][args[-1]])
elif args[:2] == ["image", "rm"]:
    if args[2] in state.get("busy", []):
        sys.stderr.write("conflict: image is being used\\n")
        sys.exit(1)
    state["images"].pop(args[2], None)
    state.setdefault("removed", []).append(args[2])
    save()
elif args[:2] == ["image", "prune"]:
    state.setdefault("calls", []).append("image prune")
    save()
    print("Total reclaimed space: " + ("1.2GB" if state.get("reclaim") else "0B"))
elif args[:2] == ["builder", "prune"]:
    state.setdefault("calls", []).append("builder prune " + " ".join(args[2:]))
    save()
    print("Total:\t" + ("3.4GB" if state.get("reclaim") else "0B"))
elif args[:2] == ["system", "df"]:
    print("Images 1GB (reclaimable 0B)")
elif args[:2] == ["volume", "inspect"]:
    name = args[-1]
    if name not in state.get("volumes", {}):
        sys.exit(1)
    print(state["volumes"][name].get("project", ""))
elif args[:2] == ["volume", "rm"]:
    for name in [a for a in args[2:] if not a.startswith("-")]:
        if name in state.get("volume_rm_fails", []):
            sys.stderr.write("Error response from daemon: unable to remove volume %s\\n" % name)
            sys.exit(1)
        state.get("volumes", {}).pop(name, None)
        state.setdefault("removed_volumes", []).append(name)
    save()
else:
    sys.stderr.write("the stand-in docker does not know %s\\n" % args)
    sys.exit(9)
"""

AGE_STUB = """#!/usr/bin/env bash
# Stand-in for age: [-r RECIPIENT] [-o OUT] [IN]. Not encryption; it has age's first line so that the scripts' checks see an
# age file. Like age it refuses a recipient that is not a public key, and reads stdin / writes stdout when given no file.
out=""; in=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    -r) case "$2" in age1*) ;; *) echo "age: error: malformed recipient" >&2; exit 1 ;; esac; shift 2 ;;
    -o) out="$2"; shift 2 ;;
    -d | -i) shift ;;
    *) in="$1"; shift ;;
  esac
done
emit() { echo "age-encryption.org/v1"; cat "${in:-/dev/stdin}"; }
if [[ -n "$out" ]]; then emit > "$out"; else emit; fi
"""

INSTALL_STUB = """#!/usr/bin/env bash
# install without -o / -g (the tests do not run as root; the scripts ask for the owner postgres has inside its container)
args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    -o | -g) shift 2 ;;
    *) args+=("$1"); shift ;;
  esac
done
exec "$REAL_INSTALL" "${args[@]}"
"""

DATE_STUB = """#!/usr/bin/env bash
# date, but "now" is FAKE_NOW when it is set (the scripts name a dump after the second it was taken).
if [[ -n "${FAKE_NOW:-}" ]]; then
  for a in "$@"; do [[ "$a" == -d ]] && exec "$REAL_DATE" "$@"; done
  exec "$REAL_DATE" -d "$FAKE_NOW" "$@"
fi
exec "$REAL_DATE" "$@"
"""


@dataclass
class Sandbox:
    root: Path
    extra_env: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.stubs = self.root / "stubs"
        self.data = self.root / "data"
        self.bucket_root = self.root / "bucket"
        self.env_file = self.root / "predigol.env"
        self.calls = self.root / "rclone-calls.log"
        self.docker_state = self.root / "docker.json"
        for d in (self.stubs, self.data, self.bucket_root / "bucket", self.root / "home"):
            d.mkdir(parents=True, exist_ok=True)
        py = sys.executable
        for name, body in (
            ("rclone", RCLONE_STUB),
            ("docker", DOCKER_STUB),
            ("age", AGE_STUB),
            ("date", DATE_STUB),
            ("install", INSTALL_STUB),
        ):
            path = self.stubs / name
            path.write_text(body.replace("__PY__", py))
            path.chmod(0o755)
        self.env_file.write_text(
            "PREDIGOL_DOMAIN=test.localhost\nBACKUP_RCLONE_REMOTE=r2:bucket\nBACKUP_AGE_RECIPIENT=age1stand-in\n"
            "RAW_RCLONE_REMOTE=r2:bucket/raw\nBACKUP_KEEP_DAILY=3\nBACKUP_KEEP_WEEKLY=2\n"
        )
        self.env_file.chmod(0o600)
        # The remote "r2" as bin/r2-setup.sh leaves it (no_head included: without it the real R2 makes rclone 1.60.x call every
        # upload a failure, and the stand-in rclone does the same). A test that wants another config writes its own.
        (self.root / "rclone.conf").write_text(
            "[r2]\ntype = s3\nprovider = Cloudflare\nenv_auth = false\naccess_key_id = stand-in-key\n"
            "secret_access_key = stand-in-secret\nendpoint = https://stand-in.invalid\nacl = private\n"
            "no_check_bucket = true\nno_head = true\n"
        )
        self.set_docker()

    @property
    def state(self) -> Path:
        return self.data / "state"

    @property
    def backups(self) -> Path:
        return self.data / "backups" / "db"

    @property
    def bucket(self) -> Path:
        return self.bucket_root / "bucket"

    def set_env(self, **values: str | None) -> None:
        """Rewrite NAME=value lines of the sandbox's predigol.env (None removes the line)."""
        lines = [
            ln for ln in self.env_file.read_text().splitlines() if ln.split("=", 1)[0] not in values
        ]
        lines += [f"{k}={v}" for k, v in values.items() if v is not None]
        self.env_file.write_text("\n".join(lines) + "\n")

    def set_docker(self, **state: object) -> None:
        self.docker_state.write_text(json.dumps(state))

    def docker(self) -> dict:
        return json.loads(self.docker_state.read_text())

    def rclone_calls(self) -> list[list[str]]:
        if not self.calls.exists():
            return []
        return [json.loads(ln)["argv"] for ln in self.calls.read_text().splitlines()]

    def env(self, **extra: str) -> dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("RCLONE_", "BACKUP_", "PITR_", "FAKE_", "DOCKER_"))
        }
        env.update(
            PATH=f"{self.stubs}:{env['PATH']}",
            HOME=str(self.root / "home"),
            PREDIGOL_ENV_FILE=str(self.env_file),
            PREDIGOL_APP_ENV_FILE=str(self.root / "app.env"),
            PREDIGOL_DATA=str(self.data),
            RCLONE_STUB_ROOT=str(self.bucket_root),
            RCLONE_STUB_LOG=str(self.calls),
            RCLONE_CONFIG=str(self.root / "rclone.conf"),
            DOCKER_STUB_STATE=str(self.docker_state),
            REAL_DATE=shutil.which("date") or "/usr/bin/date",
            REAL_INSTALL=shutil.which("install") or "/usr/bin/install",
        )
        env.update(self.extra_env)
        env.update(extra)
        return env

    def run(self, script: str, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(BIN / script), *args],
            env=self.env(**extra),
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
