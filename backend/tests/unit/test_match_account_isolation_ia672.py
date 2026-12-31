"""What came of a match never goes back to what is said before one (the owner's rule five of 31-dic-2026: «nada de lo que pasó después del saque entra en una cifra de antes»).

The seal, the account and the memory they leave (``intel.match_seals``, ``intel.match_accounts``, ``intel.match_account_looks``, ``intel.club_sheets``, ``intel.learning_reports``) and
the modules that make them are named here file by file, each with why. A new reader fails until somebody decides it, here, in the open.

What the memory of a club leaves for the chronicle of a match (C-22, IA-673) is one: it reads the accounts of matches that kicked off before that one, for the owner alone, and nothing
that states a probability or picks a selection reads it (``test_club_sheets_db_ia673.py`` proves the first part, the lists below the second)."""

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
    "chronicle/club_sheet_job.py": "the nightly pass that makes the memory of each club: the only writer of intel.club_sheets",
    "api/services/club_memory.py": "that memory served to the owner (C-21) and what it leaves for the chronicle of a match (C-22), to nobody else",
    "chronicle/learning_job.py": "the pass of each Monday: the only writer of intel.learning_reports",
    "api/services/learning_report.py": "that report served to the owner (C-23), and to nobody else",
    "scripts/match_seal.py": "the owner's command: take, look and coverage",
    "scripts/match_account.py": "the owner's command: make, look, coverage and the unexpected of a week",
    "scripts/club_sheets.py": "the owner's command: make, look and coverage",
    "scripts/learning_report.py": "the owner's command: make and look",
    "scripts/aftermath_criteria.py": "the owner's command: what the eighth axis is closed with, read only",
}
IMPORT_THEM = {
    "fbi.api.services.aftermath": {
        "chronicle/seal_job.py": "keeps the seal",
        "chronicle/account_job.py": "keeps the account",
        "api/services/match_account.py": "serves it",
        "scripts/match_account.py": "counts the unexpected of a week on both sides",
        "chronicle/club_sheet_job.py": "the fingerprint of a sheet, made as the one of a seal",
        "api/services/club_memory.py": "the words of the memory of a club",
        "chronicle/learning_job.py": "makes the report of the week from the accounts",
        "api/services/learning_report.py": "the words of the report",
        "scripts/learning_report.py": "the message the owner gets",
        "scripts/aftermath_criteria.py": "asks whether what was kept holds",
    },
    "fbi.chronicle.seal_job": {
        "apps/worker/scheduler.py": "asks whether a match wants its seal and starts the process that takes it",
        "scripts/match_seal.py": "that process",
    },
    "fbi.chronicle.account_job": {
        "apps/worker/scheduler.py": "asks whether a match wants its account and starts the process that makes it",
        "scripts/match_account.py": "that process",
    },
    "fbi.api.services.match_account": {
        "api/routers/match_account.py": "the route of the owner",
        "scripts/aftermath_criteria.py": "reads every sentence as he would",
    },
    "fbi.chronicle.club_sheet_job": {
        "apps/worker/scheduler.py": "starts the process that makes the sheets, once a day",
        "scripts/club_sheets.py": "that process",
    },
    "fbi.api.services.club_memory": {
        "api/routers/club_memory.py": "the two routes of the owner",
        "scripts/club_sheets.py": "reads a sheet as he does",
        "scripts/aftermath_criteria.py": "reads the sentences of the matches to come",
    },
    "fbi.chronicle.learning_job": {
        "apps/worker/scheduler.py": "starts the process that makes the report, on Mondays",
        "scripts/learning_report.py": "that process",
        "scripts/aftermath_criteria.py": "the day the first match was sealed",
    },
    "fbi.api.services.learning_report": {
        "api/routers/learning_report.py": "the route of the owner",
        "scripts/aftermath_criteria.py": "reads the sentences of each Monday",
    },
    "fbi.stats.club_sheet": {
        "chronicle/club_sheet_job.py": "makes the sheets",
        "scripts/club_sheets.py": "its version and the matches it needs, for the coverage",
        "scripts/aftermath_criteria.py": "asks every tendency for its sample and its proof",
    },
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
    assert writes_of(SRC / "chronicle" / "club_sheet_job.py") == {"intel.club_sheets"} and not writes_of(SRC / "api" / "services" / "club_memory.py")
    assert writes_of(SRC / "chronicle" / "learning_job.py") == {"intel.learning_reports"} and not writes_of(SRC / "api" / "services" / "learning_report.py")


def test_no_language_model_judges_a_match() -> None:
    """His ninth rule: the account is made by code, at no cost."""
    passes = [SRC / "chronicle" / f"{name}_job.py" for name in ("seal", "account", "club_sheet", "learning")]
    served = [SRC / "api" / "services" / f"{name}.py" for name in ("match_account", "club_memory", "learning_report")]
    for p in (*python_files(SRC / "api" / "services" / "aftermath"), *passes, *served, *(SRC / "stats").glob("club_*.py")):
        names = imports_of(p)
        assert not [n for n in names if n.startswith(("fbi.ai", "anthropic", "fbi.providers", "fbi.analyst", "fbi.narrator"))], rel(p)
