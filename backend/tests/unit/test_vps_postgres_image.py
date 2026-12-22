"""The database's image (deploy/vps/postgres/Dockerfile) is fixed by version and digest, and somebody watches for new releases (SEG-014).

Regression (22 Dec 2026): `FROM postgres:16-alpine` looked up to date and was not. The image is rebuilt only when its folder changes, so
the server had gone on with the 16.15 of September for forty days after 16.16 fixed 52 security problems, and nothing said so."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
DOCKERFILE = ROOT / "backend" / "deploy" / "vps" / "postgres" / "Dockerfile"
MINIMUM = 16  # 16.16 (12 Nov 2026); a lower minor release would bring those 52 problems back


def test_the_base_image_is_fixed_by_version_and_digest_and_has_the_security_fixes() -> None:
    bases = [ln for ln in DOCKERFILE.read_text(encoding="utf-8").splitlines() if ln.startswith("FROM ")]
    assert len(bases) == 1
    found = re.fullmatch(r"FROM postgres:16\.(\d+)-alpine@sha256:[0-9a-f]{64}", bases[0])
    assert found is not None, f"version and digest, not a floating tag: {bases[0]}"
    assert int(found.group(1)) >= MINIMUM


def test_dependabot_proposes_the_next_release_but_never_a_new_major_version() -> None:
    config = yaml.safe_load((ROOT / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    docker = [u for u in config["updates"] if u["package-ecosystem"] == "docker"]
    assert [u["directory"] for u in docker] == ["/backend/deploy/vps/postgres"]
    ignored = {i["dependency-name"]: i["update-types"] for i in docker[0]["ignore"]}
    assert ignored == {"postgres": ["version-update:semver-major"]}, "17 or 18 needs the data migrated"
