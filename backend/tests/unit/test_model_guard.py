"""Every entry point that trains or stores a model asks for a MODEL_READY dataset first (fbi.datasets.versions)."""

from __future__ import annotations

from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def test_training_entry_points_require_a_model_ready_dataset() -> None:
    text = (SCRIPTS / "run_backtest.py").read_text(encoding="utf-8")
    assert "DatasetNotModelReadyError" in text
    assert text.index("require_model_ready(") < text.index("ledger.open(\"backtest\""), "the guard must come before anything is stored"
