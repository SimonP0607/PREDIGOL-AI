"""IA-072: ``scripts/ia_rules.py`` - ``check`` and ``show`` need no database; ``load --dry-run`` plans without writing."""

from __future__ import annotations

import json

import pytest
from scripts import ia_rules

from fbi.competitions import rules as rl


def _run(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, object]]:
    code = ia_rules.main([*argv, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_check_validates_the_repository_files(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = _run(capsys, "check")
    leagues = sum(1 for c in rl.load_coverage().competitions if c.type == "league")
    assert code == 0 and out["valid"] is True and out["leagues"] == leagues >= 104  # IA-494: every league followed


def test_show_answers_coded_with_the_rules_or_not_coded_with_the_reason(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = _run(capsys, "show", "--league", "239", "--season", "2026")
    assert code == 0 and out["status"] == "coded" and out["rules"]["league_id"] == 239  # type: ignore[index]
    code, out = _run(capsys, "show", "--league", "197", "--season", "2026")
    assert code == 0 and out["status"] == "reglamento_no_codificado" and out["reason"] == "no_official_source_read"
    code, _ = _run(capsys, "show")
    assert code == 2


def test_load_dry_run_plans_every_file_and_writes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    code, out = _run(capsys, "load", "--dry-run")
    assert code == 0 and out["dry_run"] is True
    planned = out["planned"]
    assert isinstance(planned, list)
    assert len(planned) == sum(1 for f in rl.load_files() if f.rules.state != "shadow") > 90  # a shadow version is not loaded (IA-149)
