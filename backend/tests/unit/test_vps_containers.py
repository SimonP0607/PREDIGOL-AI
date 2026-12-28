"""What a container of production may do, what it can reach and which secrets it holds (SEG-015; the audit of 18 Nov 2026).

Measured on the server on 22 Dec 2026: every container started with Docker's fourteen default capabilities within reach and without
``no-new-privileges``; the web app and Caddy - the two that take the Internet's requests - could open a connection to PostgreSQL; and the API
held every key of app.env, the ones of API-Football, Exa and Anthropic included. None of them needs any of it.

The rest is held here so that a new service starts with the least too: only Caddy publishes ports, nobody gets the Docker socket, and an image
that is not built here is fixed by version and digest. (``2-alpine`` looked up to date and was not: a deploy does not download again an image
the server already has, so Caddy went on with the one of the first day.)"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
COMPOSE = yaml.safe_load((ROOT / "backend" / "deploy" / "vps" / "docker-compose.yml").read_text(encoding="utf-8"))
SERVICES: dict[str, dict[str, Any]] = COMPOSE["services"]
FACING_THE_INTERNET = ("caddy", "media", "web")


def _networks(name: str) -> set[str]:
    return set(SERVICES[name].get("networks") or ["default"])


@pytest.mark.parametrize("name", sorted(set(SERVICES) - {"postgres"}))
def test_a_container_keeps_no_capability_and_cannot_gain_one(name: str) -> None:
    service = SERVICES[name]
    assert service.get("cap_drop") == ["ALL"], f"{name}: a service of the application drops every capability"
    assert service.get("security_opt") == ["no-new-privileges:true"], name
    # Caddy listens on 80 and 443: the one capability it needs, and nobody else needs any
    assert service.get("cap_add", []) == (["NET_BIND_SERVICE"] if name == "caddy" else []), name


def test_no_container_is_privileged_or_holds_the_docker_socket() -> None:
    for name, service in SERVICES.items():
        assert not service.get("privileged"), name
        assert {service.get(k) for k in ("network_mode", "pid", "ipc", "userns_mode")} == {None}, f"{name} shares nothing with the host"
        assert not [v for v in service.get("volumes", []) if "docker.sock" in str(v)], name


def test_the_containers_that_face_the_internet_cannot_reach_the_database() -> None:
    assert _networks("postgres") == {"default"}, "the database's own definition does not change: a deploy would restart it"
    for name in FACING_THE_INTERNET:
        assert _networks(name) == {"front"}, f"of the other containers, {name} reaches the API alone"
    assert _networks("api") == {"default", "front"}, "the one door between the two networks"
    for name in set(SERVICES) - {"api", *FACING_THE_INTERNET}:
        assert _networks(name) == {"default"}, f"{name} is not reachable from the front"
    assert COMPOSE["networks"] == {"front": {}}


def test_only_the_front_door_publishes_ports() -> None:
    assert {n: s["ports"] for n, s in SERVICES.items() if "ports" in s} == {"caddy": ["80:80", "443:443", "443:443/udp"]}


SECRET = re.compile(r"^#? ?((?:FBI|EXA)_[A-Z_]*(?:KEY|TOKEN|SECRET|PASSWORD|DSN)(?:_[A-Z]+)*)=", re.M)
"""The settings of app.env.example that hold a secret, by their name."""
USES = {
    # answers the Internet: the second factor's key, the signatures of what Resend and the bot send it, the channel it posts to, the readers' bot,
    # which it answers with (UX-537), the public key of the notices (it derives it from the private one) and Sentry's addresses
    "api": {"FBI_AUTH_SECRET_KEY", "FBI_RESEND_WEBHOOK_SECRET", "FBI_TELEGRAM_BOT_TOKEN", "FBI_TELEGRAM_WEBHOOK_SECRET", "FBI_TELEGRAM_READERS_TOKEN",
            "FBI_VAPID_PRIVATE_KEY", "FBI_SENTRY_DSN", "FBI_SENTRY_WEB_DSN"},
    # sends to the readers: Resend, the devices' notices, the same ones in their Telegram, the unsubscribe links it signs
    "messenger": {"FBI_AUTH_SECRET_KEY", "FBI_RESEND_API_KEY", "FBI_TELEGRAM_READERS_TOKEN", "FBI_VAPID_PRIVATE_KEY", "FBI_SENTRY_DSN", "FBI_SENTRY_WEB_DSN"},
    # the scripts that a session runs by hand (SEG-035): none; bin/task.sh hands the LAB's key to the ones that tasks.conf says
    "task": {"FBI_SENTRY_DSN", "FBI_SENTRY_WEB_DSN"},
    # the gate of the LAB (SEG-037): none either; bin/lab.sh hands it the LAB's key
    "lab-gate": {"FBI_SENTRY_DSN", "FBI_SENTRY_WEB_DSN"},
}
"""The secrets each container may receive from app.env. A new one is handed to every container unless its line in docker-compose.yml says
otherwise: whoever adds it writes here who uses it, or blanks it there."""


@pytest.mark.parametrize("name", sorted(USES))
def test_a_container_gets_only_the_secrets_it_uses(name: str) -> None:
    known = set(SECRET.findall((ROOT / "backend" / "deploy" / "vps" / "app.env.example").read_text(encoding="utf-8")))
    assert {"FBI_APIFOOTBALL_KEY", "FBI_THEODDSAPI_KEY", "FBI_AI_KEY_ANTHROPIC", "FBI_AI_KEY_ANTHROPIC_LAB", "EXA_API_KEY", "FBI_AUTH_SECRET_KEY"} <= known
    environment = SERVICES[name]["environment"]
    blanked = {k: v for k, v in environment.items() if k in known}
    assert set(blanked.values()) == {"not-here"}, blanked
    assert set(blanked) == known - USES[name], f"{name}: say who uses each secret, here or in docker-compose.yml"


def test_who_reads_what_others_write_does_not_hold_the_readers_bot() -> None:
    """SEG-043: the worker has the other secrets because it uses them; with this one it could write to every reader as PrediGol."""
    holders = {n for n, s in SERVICES.items() if "env_file" in s and s["environment"].get("FBI_TELEGRAM_READERS_TOKEN") != "not-here"}
    assert holders == {"api", "messenger", "ops"}, holders


def test_an_image_that_is_not_built_here_is_fixed_by_version_and_digest() -> None:
    foreign = {n: s["image"] for n, s in SERVICES.items() if not s["image"].startswith("predigol-")}
    assert set(foreign) == {"caddy", "media"} and foreign["media"] == foreign["caddy"], "the same Caddy, moved forward together"
    for name, image in foreign.items():
        assert re.fullmatch(r"[a-z/]+:\d+\.\d+\.\d+-alpine@sha256:[0-9a-f]{64}", image), f"{name}: version and digest, not {image}"


def test_who_reads_the_images_has_nothing_else_to_read() -> None:
    """SEG-039: a file server follows a link wherever it leads (tried: Caddy gave out the /etc/passwd that a link in the folder pointed to), and the worker, which writes that folder,
    is the program that reads the most from outside. In the container that reads it there is no key, no certificate and nowhere to write; in the front door's, there was."""
    media = SERVICES["media"]
    assert media["user"] == "65534:65534" and media["read_only"] is True
    assert media["volumes"] == ["${PREDIGOL_DATA:-/srv/predigol}/media/files:/srv/media:ro"], "the pictures, and not the book that is beside them"
    assert not {"env_file", "environment", "ports", "depends_on", "build"} & set(media)
    assert media["command"] == ["caddy", "file-server", "--root", "/srv/media", "--listen", ":8080"], "no list of what there is (--browse) and no configuration to change"
    assert not [name for name, service in SERVICES.items() for v in service.get("volumes", []) if "/media" in str(v) and name not in ("worker", "media")]
    assert "${PREDIGOL_DATA:-/srv/predigol}/media:/app/data/media" in SERVICES["worker"]["volumes"] and SERVICES["worker"]["environment"]["FBI_MEDIA_DIR"] == "/app/data/media"


def test_the_folder_of_the_images_is_the_workers_before_docker_mounts_it() -> None:
    kit = ROOT / "backend" / "deploy" / "vps" / "bin"
    deploy = (kit / "predigolctl").read_text(encoding="utf-8").split("cmd_deploy()", 1)[1]
    assert deploy.index("\n  media_folder\n") < deploy.index("compose up -d --remove-orphans")
    assert 'media_folder() { install -d -m 0755 -o 1000 -g 1000 "$PREDIGOL_DATA/media" "$PREDIGOL_DATA/media/files"; }' in (kit / "lib.sh").read_text(encoding="utf-8")
    assert 'install -d -m 0755 -o 1000 -g 1000 "$DATA/media" "$DATA/media/files"' in (kit / "install.sh").read_text(encoding="utf-8")


def test_dependabot_proposes_the_next_version_of_those_images() -> None:
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    compose = [u for u in config["updates"] if u["package-ecosystem"] == "docker-compose"]
    assert [u["directory"] for u in compose] == ["/backend/deploy/vps"]
    assert {i["dependency-name"]: i["update-types"] for i in compose[0]["ignore"]} == {"caddy": ["version-update:semver-major"]}
