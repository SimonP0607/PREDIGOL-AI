"""CI-027 - a pull request that only touches the web runs the backend's tests that read the web.

The Backend CI starts with a change of ``backend/``. On 24 Dec 2026 a pull request of the web renamed a label of the console: it was green, and the
next merge found ``main`` red, because ``test_ia_fase3_docs`` compares the guide with that label (CI-026). The job ``backend-reads`` of ``web.yml``
picks those tests by the way they open a file of the web; this file holds that pattern to the tests there are."""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKFLOW = (HERE.parents[2] / ".github" / "workflows" / "web.yml").read_text(encoding="utf-8")
JOB = WORKFLOW.split("\n  backend-reads:\n", 1)[1].split("\n  image:\n", 1)[0]
PATTERN = re.search(r"grep -rlE '([^']+)' tests/unit --include='\*\.py'", JOB)
# How a test of today opens a file of the web: a path that goes through the folder ``web`` of the repository.
OPENS = re.compile(r"""/ "web"|/ "web/|['"]web['"] /""")


def test_the_job_runs_every_unit_test_that_opens_a_file_of_the_web() -> None:
    assert PATTERN is not None
    texts = {path.name: path.read_text(encoding="utf-8") for path in HERE.glob("test_*.py")}
    picked = {name for name, text in texts.items() if re.search(PATTERN[1], text)}
    assert {"test_ia_fase3_docs.py", "test_flow.py", "test_reading_codes.py", "test_market_links.py", "test_docs_match_code.py"} <= picked
    assert {name for name, text in texts.items() if OPENS.search(text)} <= picked, "a test that opens a file of the web and the job does not run"


def test_the_job_starts_with_a_change_of_the_web_and_needs_no_database() -> None:
    assert "paths:\n      - 'web/**'" in WORKFLOW.split("\njobs:\n", 1)[0]
    assert "working-directory: backend" in JOB and "services:" not in JOB and "FBI_DATABASE_URL" not in JOB
    assert not re.search(r"continue-on-error|\|\| true", JOB), "it has to be able to stop a merge"
