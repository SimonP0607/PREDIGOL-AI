"""CI-023: the parts the CI splits the suite in are the suite - no test left out, none run twice - and the workflow runs every one of them."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from scripts import ci_part

WORKFLOW = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "backend.yml"


def _tests() -> dict[str, Any]:
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    assert isinstance(jobs, dict)
    return jobs


@pytest.mark.parametrize("parts", [1, 2, 4, 7])
def test_the_parts_together_are_the_suite(parts: int) -> None:
    split = ci_part.split(parts)
    assert len(split) == parts and all(split)
    assert sorted(f for p in split for f in p) == ci_part.files(), "every file once"
    assert split == ci_part.split(parts), "the same file always goes to the same part"


def test_every_test_of_the_repository_is_a_file_of_the_suite() -> None:
    found = {str(p.relative_to(ci_part.ROOT)) for p in ci_part.ROOT.rglob("*.py") if p.name.startswith("test_") or p.name.endswith("_test.py")}
    inside = {f for f in found if f.startswith("tests/")}
    assert inside == {str(f) for f in ci_part.files()}, "pytest would collect a file no part has"


def test_the_work_is_shared_out() -> None:
    load = [sum(ci_part.work(f) for f in p) for p in ci_part.split(4)]
    whole = sum(load)
    assert max(load) < 0.30 * whole and load[0] < min(load[1:]), "part 1 has less: it also runs the serial files"


def test_the_workflow_runs_every_part_and_says_so_in_one_check() -> None:
    jobs = _tests()
    parts = jobs["tests"]["strategy"]["matrix"]["part"]
    assert parts == list(range(1, len(parts) + 1)) and jobs["tests"]["strategy"]["fail-fast"] is False
    assert jobs["tests"]["env"]["PARTS"] == len(parts), "the script splits in as many parts as the workflow runs"
    steps = {s.get("name"): s for s in jobs["tests"]["steps"]}
    serial = next(s for n, s in steps.items() if n and "en serie" in n)
    assert serial["if"] == "matrix.part == 1" and "-m serial" in serial["run"]
    parallel = next(s for n, s in steps.items() if n and "4 procesos" in n)
    assert "scripts/ci_part.py" in parallel["run"] and '-m "not serial"' in parallel["run"] and "if" not in parallel
    whole = jobs["tests-all"]
    assert whole["name"] == "pytest (PostgreSQL 16)" and whole["needs"] == "tests" and whole["if"] == "always()"
    assert whole["steps"][0]["env"]["RESULT"] == "${{ needs.tests.result }}" and "success" in whole["steps"][0]["run"]


@pytest.mark.parametrize("argv", [[], ["1"], ["0", "4"], ["5", "4"], ["a", "4"], ["1", "4", "x"]])
def test_a_wrong_order_is_refused(argv: list[str]) -> None:
    assert ci_part.main(argv) == 2


def test_what_the_workflow_reads(capsys: pytest.CaptureFixture[str]) -> None:
    assert ci_part.main(["2", "4"]) == 0
    assert capsys.readouterr().out.splitlines() == [str(f) for f in ci_part.split(4)[1]]
