"""OPS-033 (audit of 18-nov-2026, H-LIM-06 and H-LIM-07): what goes into the backend image, and what the code that runs in it may ask of the tree.

* The tests and the documents stay out of the image: nothing in it reads them, except a command that loads the provider's catalogues.
* ``scripts/`` holds the owner's tools. The two pieces of it the worker imports are named here; new production code goes in ``fbi``.
* Every library the code imports by name is asked for by name in ``pyproject.toml``, and every library asked for is used."""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

BACKEND = Path(__file__).resolve().parents[2]
RUNS = ("src/fbi", "apps", "migrations")
"""What the API, the worker and the messenger are made of."""
CATALOGUES = "docs/api-football/catalogues"
READS_THE_TREE = {
    "scripts/load_bet_catalogue.py": CATALOGUES,         # inside the container
    "scripts/shadow_registry.py": "",                    # the rest, on a checkout: they write documents or look at the tests
    "scripts/consumers_map.py": "",
    "scripts/ci_part.py": "",
    "scripts/extract_contract_fixtures.py": "",
    "scripts/intelligence_contracts.py": "",
    "scripts/api_shapes.py": "",
}
"""The commands that build a path into ``docs`` or ``tests``."""
FROM_SCRIPTS = {"scripts.capture_odds", "scripts.ia_outcome_cal_fit"}
"""What ``apps`` and ``src`` import from ``scripts`` today. It may only get shorter."""
NAMES = {"PIL": "pillow", "argon2": "argon2-cffi", "dotenv": "python-dotenv", "yaml": "pyyaml", "sentry_sdk": "sentry-sdk", "psycopg_pool": "psycopg-pool",
         "pydantic_settings": "pydantic-settings", "pydantic_core": "pydantic-core", "sklearn": "scikit-learn"}
"""The libraries whose module is not called like them."""
NOT_IMPORTED = {"uvicorn", "tzdata"}
"""Asked for and never imported: the server that runs the API, from the command line, and the time zones ``zoneinfo`` reads."""


def ignored(path: str) -> bool:
    """Whether ``docker build`` leaves ``path`` out: the last pattern of ``.dockerignore`` that names it, or a folder above it, decides."""
    parts = path.split("/")
    above = ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]
    out = False
    for raw in (BACKEND / ".dockerignore").read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        keep, pattern = line.startswith("!"), line.lstrip("!").strip("/")
        anywhere = pattern.startswith("**/")
        for one in above:
            name = one.rsplit("/", 1)[-1] if anywhere else one
            if (anywhere or one.count("/") == pattern.count("/")) and fnmatchcase(name, pattern.removeprefix("**/")):
                out = not keep
    return out


@dataclass(frozen=True)
class Module:
    imports: frozenset[str]
    paths: tuple[str, ...]
    """What it builds into ``docs`` or ``tests``."""


@cache
def modules(root: str) -> Mapping[str, Module]:
    found = {}
    for path in sorted((BACKEND / root).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found[path.relative_to(BACKEND).as_posix()] = Module(frozenset(imported(tree)), tuple(into_the_tree(tree)))
    return found


def imports_of(*roots: str) -> set[str]:
    return {name for root in roots for module in modules(root).values() for name in module.imports}


def imported(tree: ast.Module) -> Iterator[str]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module


def into_the_tree(tree: ast.Module) -> list[str]:
    """The paths a module builds into ``docs`` or ``tests``: ``ROOT / "docs" / "x"``."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            parts: list[str] = []
            at: ast.expr = node
            while isinstance(at, ast.BinOp) and isinstance(at.op, ast.Div):
                parts.insert(0, at.right.value if isinstance(at.right, ast.Constant) and isinstance(at.right.value, str) else "?")
                at = at.left
            whole = "/".join(parts)
            if whole.split("/")[0] in ("docs", "tests"):
                found.append(whole)
    return found


@pytest.mark.parametrize("path", ["tests/unit/test_sides.py", "tests/snapshots/client_api_shapes.json", "docs/owner/RUNNING.md", "docs/RUNNING.md", "deploy/vps/README.md", ".env",
                                  "src/fbi/__pycache__/x.pyc", "data/raw/a.json"])
def test_it_is_not_in_the_image(path: str) -> None:
    assert ignored(path)


@pytest.mark.parametrize("path", ["src/fbi/api/app.py", "apps/worker/scheduler.py", "scripts/capture_odds.py", "config/sources/x.yaml", "migrations/versions/0001_x.py", "alembic.ini",
                                  "pyproject.toml", "constraints.txt", f"{CATALOGUES}/bets_prematch.json"])
def test_it_is_in_the_image(path: str) -> None:
    assert not ignored(path)


def test_what_runs_builds_no_path_into_the_tests_or_the_documents() -> None:
    assert {name: module.paths for root in RUNS for name, module in modules(root).items() if module.paths} == {}


def test_the_commands_that_do_are_the_ones_named_here() -> None:
    found = {name: module.paths for name, module in modules("scripts").items() if module.paths}
    assert found.keys() == READS_THE_TREE.keys()
    for name, allowed in READS_THE_TREE.items():
        assert not allowed or (max(found[name], key=len) == allowed and any((BACKEND / allowed).glob("*.json")) and not ignored(allowed))


def test_production_code_does_not_move_into_scripts() -> None:
    assert {name for name in imports_of("src/fbi", "apps") if re.match(r"scripts(\.|$)", name)} == FROM_SCRIPTS


def test_the_libraries_asked_for_are_the_ones_imported() -> None:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    base = {canonicalize_name(Requirement(text).name) for text in project["dependencies"]}
    extras = {name: {canonicalize_name(Requirement(text).name) for text in asked} for name, asked in project["optional-dependencies"].items()}
    ours = {"fbi", "apps", "scripts", "migrations", "tests"}
    used = {canonicalize_name(NAMES.get(top, top)) for name in imports_of(*RUNS, "scripts")
            if (top := name.split(".")[0]) not in ours and top not in sys.stdlib_module_names}
    assert used - base - extras["analytics"] - extras["lab"] - extras["ml"] == set(), "imported by name and not asked for in pyproject.toml"
    assert base - used - NOT_IMPORTED == set(), "asked for in pyproject.toml and imported nowhere"
