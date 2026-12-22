"""What a container of production may do, and what it can reach (SEG-015; the audit of 18 Nov 2026).

Measured on the server on 22 Dec 2026: every container started with Docker's fourteen default capabilities within reach and without
``no-new-privileges``, and the web app and Caddy - the two that take the Internet's requests - could open a connection to PostgreSQL. None of
them needs any of it. The rest is held by the same file so that a new service starts with the least too: only Caddy publishes ports, nobody
gets the Docker socket, and an image that is not built here is fixed by version and digest. (``2-alpine`` looked up to date and was not: a
deploy does not download again an image the server already has, so Caddy went on with the one of the first day.)"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
COMPOSE = yaml.safe_load((ROOT / "backend" / "deploy" / "vps" / "docker-compose.yml").read_text(encoding="utf-8"))
SERVICES: dict[str, dict[str, Any]] = COMPOSE["services"]
FACING_THE_INTERNET = ("caddy", "web")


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


def test_an_image_that_is_not_built_here_is_fixed_by_version_and_digest() -> None:
    foreign = {n: s["image"] for n, s in SERVICES.items() if not s["image"].startswith("predigol-")}
    assert set(foreign) == {"caddy"}
    for name, image in foreign.items():
        assert re.fullmatch(r"[a-z/]+:\d+\.\d+\.\d+-alpine@sha256:[0-9a-f]{64}", image), f"{name}: version and digest, not {image}"


def test_dependabot_proposes_the_next_version_of_those_images() -> None:
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    compose = [u for u in config["updates"] if u["package-ecosystem"] == "docker-compose"]
    assert [u["directory"] for u in compose] == ["/backend/deploy/vps"]
    assert {i["dependency-name"]: i["update-types"] for i in compose[0]["ignore"]} == {"caddy": ["version-update:semver-major"]}
