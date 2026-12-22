"""SEG-020: every step of the messenger's loop runs in CI with the messenger's own user of the database (``tests/integration/as_the_messenger.py``)."""

from __future__ import annotations

import ast
from pathlib import Path

from tests.integration.as_the_messenger import JOBS

RUNNER = Path(__file__).resolve().parents[2] / "src" / "fbi" / "messaging" / "runner.py"


def _steps() -> set[tuple[str, str]]:
    """What the start of a cycle and a tick call with the loop's connection: (module, function)."""
    tree = ast.parse(RUNNER.read_text(encoding="utf-8"))
    names: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("fbi."):
            names.update({alias.asname or alias.name: f"{node.module}.{alias.name}" for alias in node.names})
    found: set[tuple[str, str]] = set()
    for function in tree.body:
        if not isinstance(function, ast.FunctionDef) or function.name not in ("start_of_cycle", "tick"):
            continue
        for call in ast.walk(function):
            if not (isinstance(call, ast.Call) and call.args and isinstance(call.args[0], ast.Name) and call.args[0].id == "conn"):
                continue
            if isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
                found.add((names[call.func.value.id], call.func.attr))
            elif isinstance(call.func, ast.Name):
                module, _, name = names[call.func.id].rpartition(".")
                found.add((module, name))
    return found


def test_every_step_of_the_loop_runs_with_the_messengers_own_permissions_in_ci() -> None:
    steps = _steps()
    assert len(steps) >= 16, "the reading of runner.py found too little: look at it"
    listed = {(module, job) for module, jobs in JOBS.items() for job in jobs}
    assert steps - listed == set(), "add them to tests/integration/as_the_messenger.py, and what they need to the messenger's block of grants.sql"
    assert listed - steps == set(), "the loop no longer calls these"
