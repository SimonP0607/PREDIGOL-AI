"""What came of a match never goes back to what is said before one (the owner's rule five of 31-dic-2026: «nada de lo que pasó después del saque entra en una cifra de antes»).

The seal, the account and the memory they leave (``intel.match_seals``, ``intel.match_accounts``, ``intel.match_account_looks``, ``intel.club_sheets``, ``intel.learning_reports``) and
the modules that make them are named here file by file, each with why. A new reader fails until somebody decides it, here, in the open: the day the chronicle of the next match tells a
line of the memory of a club, that change adds its file with the reason and its own proof that what it tells was known before the kick-off."""

from __future__ import annotations

import re

import pytest

from .test_knowledge_isolation import (
    APPS,
    PREMATCH_FILES,
    PREMATCH_PACKAGES,
    SCRIPTS,
    SRC,
    imports_of,
    inside,
    python_files,
    rel,
    takes,
    writes_of,
)

TABLES = re.compile(r"\bintel\.(?:match_seals|match_accounts|match_account_looks|club_sheets|learning_reports)\b")
NAMES_THEM = {
    "chronicle/seal_job.py": "the pass that takes the seal: the only writer of intel.match_seals",
    "chronicle/account_job.py": "the pass that makes the account: the only writer of intel.match_accounts and of when each match was last looked at",
    "api/services/match_account.py": "the account served to the owner (C-20), and to nobody else",
    "scripts/match_seal.py": "the owner's command: take, look and coverage",
    "scripts/match_account.py": "the owner's command: make, look, coverage and the unexpected of a week",
}
IMPORT_THEM = {
    "fbi.api.services.aftermath": {
        "chronicle/seal_job.py": "keeps the seal",
        "chronicle/account_job.py": "keeps the account",
        "api/services/match_account.py": "serves it",
        "scripts/match_account.py": "counts the unexpected of a week on both sides",
    },
    "fbi.chronicle.seal_job": {
        "apps/worker/scheduler.py": "asks whether a match wants its seal and starts the process that takes it",
        "scripts/match_seal.py": "that process",
    },
    "fbi.chronicle.account_job": {
        "apps/worker/scheduler.py": "asks whether a match wants its account and starts the process that makes it",
        "scripts/match_account.py": "that process",
    },
    "fbi.api.services.match_account": {"api/routers/match_account.py": "the route of the owner"},
}


def test_only_the_listed_files_name_the_tables() -> None:
    naming = {rel(p) for p in python_files(SRC, SCRIPTS, APPS) if TABLES.search(p.read_text(encoding="utf-8")) and not inside(rel(p), "fbi.api.services.aftermath")}
    assert naming == set(NAMES_THEM), f"not listed: {sorted(naming - set(NAMES_THEM))}; listed and no longer so: {sorted(set(NAMES_THEM) - naming)}"


@pytest.mark.parametrize("module", sorted(IMPORT_THEM))
def test_only_the_listed_files_import_them(module: str) -> None:
    importing = {rel(p) for p in python_files(SRC, SCRIPTS, APPS) if takes(imports_of(p), module) and not inside(rel(p), module)}
    assert importing == set(IMPORT_THEM[module]), f"{module}: {sorted(importing ^ set(IMPORT_THEM[module]))}"


def test_nothing_said_before_a_match_is_among_them() -> None:
    allowed = set(NAMES_THEM) | {f for files in IMPORT_THEM.values() for f in files}
    assert not {f for f in allowed if f in PREMATCH_FILES or f.split("/")[0] in PREMATCH_PACKAGES}


def test_the_pure_part_writes_nothing_and_each_pass_writes_its_own_table() -> None:
    assert not set().union(*(writes_of(p) for p in python_files(SRC / "api" / "services" / "aftermath"))) and not writes_of(SRC / "api" / "services" / "match_account.py")
    assert writes_of(SRC / "chronicle" / "seal_job.py") == {"intel.match_seals"}
    assert writes_of(SRC / "chronicle" / "account_job.py") == {"intel.match_accounts", "intel.match_account_looks"}


def test_no_language_model_judges_a_match() -> None:
    """His ninth rule: the account is made by code, at no cost."""
    for p in (*python_files(SRC / "api" / "services" / "aftermath"), SRC / "chronicle" / "seal_job.py", SRC / "chronicle" / "account_job.py", SRC / "api" / "services" / "match_account.py"):
        names = imports_of(p)
        assert not [n for n in names if n.startswith(("fbi.ai", "anthropic", "fbi.providers", "fbi.analyst", "fbi.narrator"))], rel(p)
