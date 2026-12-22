"""SEG-022: a release that changes the Caddyfile changes the front door (deploy/vps/bin/front-door.sh).

The compose file mounts ONE file and a checkout puts another in its place, so the container kept seeing the old one: a rule merged and "deployed" protected nothing until
somebody recreated Caddy by hand. The script runs for real against a stand-in `docker` that keeps what Caddy was given.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.unit._vps_sandbox import BIN, Sandbox, tools_present

KIT = BIN.parent
pytestmark = pytest.mark.skipif(not tools_present(), reason="bash, jq, flock and sha256sum are needed")

DOCKER = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$HOME/docker.calls"
[[ "$*" == "exec -i predigol-caddy caddy reload --config - --adapter caddyfile" ]] || { echo "not asked for: $*" >&2; exit 9; }
cat > "$HOME/given"
if [[ -e "$HOME/refuses" ]]; then
  echo '{"level":"info","msg":"using config from stdin"}' >&2
  echo '{"level":"error","msg":"adapting config using caddyfile: unrecognized directive: reverse_prox, at -:86"}' >&2
  exit 1
fi
echo '{"level":"info","msg":"adapted config to JSON","adapter":"caddyfile"}' >&2
"""


@pytest.fixture
def sb(tmp_path: Path) -> Sandbox:
    box = Sandbox(tmp_path)
    stub = box.stubs / "docker"
    stub.write_text(DOCKER)
    stub.chmod(0o755)
    return box


def test_caddy_is_given_the_file_of_the_checkout_and_nothing_is_restarted(sb: Sandbox) -> None:
    result = sb.run("front-door.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    home = sb.root / "home"
    assert (home / "given").read_bytes() == (KIT / "Caddyfile").read_bytes()
    assert (home / "docker.calls").read_text().splitlines() == ["exec -i predigol-caddy caddy reload --config - --adapter caddyfile"]
    assert "Caddy reads the Caddyfile of the checkout" in result.stdout


def test_a_file_that_is_not_valid_is_told_and_the_front_door_goes_on(sb: Sandbox) -> None:
    (sb.root / "home" / "refuses").touch()
    result = sb.run("front-door.sh")
    assert result.returncode == 1
    assert "goes on with the one it had" in result.stdout and "unrecognized directive: reverse_prox" in result.stdout


def test_a_deploy_applies_it_once_everything_is_healthy_and_a_failure_does_not_stop_it() -> None:
    text = (BIN / "predigolctl").read_text(encoding="utf-8")
    body = text[text.index("cmd_deploy() {") : text.index("cmd_rollback() {")]
    applied = body.index('"$BIN/front-door.sh" || true')
    assert body.index('wait_healthy "api web caddy" 300') < applied < body.index('record_versions "$new_be" "$new_web"')
    assert 'front-door) shift; exec "$BIN/front-door.sh" "$@" ;;' in text


@pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck is not installed")
def test_the_script_is_clean_for_shellcheck() -> None:
    done = subprocess.run(["shellcheck", "-x", "-P", str(KIT), str(BIN / "front-door.sh")], capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout
