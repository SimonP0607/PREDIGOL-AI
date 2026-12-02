"""The synthetic examples UX asked for (the canvas of the explanations, three variants), kept as JSON beside the owner's guide and checked here so
they cannot drift from the real code: each one is BUILT by the real explanation (``pick-explanation-v1``) and the real basic chronicle
(``basic-chronicle-v1``) from invented inputs, and labelled as synthetic. Regenerate with ``FBI_UPDATE_EXAMPLES=1``."""

from __future__ import annotations

import json
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from fbi.chronicle import basic_chronicle as bc
from fbi.chronicle import pick_explanation as pe

from .test_basic_chronicle import match as basic_match
from .test_basic_chronicle import team as basic_team
from .test_chronicle_plan_v2 import HOME_WIN, plan
from .test_pick_explanation import DECIDED, pick

DIR = Path(__file__).resolve().parents[2] / "docs" / "owner" / "ejemplos_explicaciones"
LABEL = ("SINTÉTICO: datos inventados para el lienzo de diseño; no es un pick, un partido ni una cifra reales. "
         "SYNTHETIC: invented data for the design canvas; not a real pick, match or figure.")


def variants() -> dict[str, dict[str, Any]]:
    chronicle = {lang: c.as_json() for lang, c in bc.both(basic_match()).items()}
    poor = {lang: c.as_json() for lang, c in bc.both(basic_match(home=bc.TeamIn("home", "Alfa"), away=basic_team("away", "Beta"), market=None)).items()}
    made: dict[str, dict[str, Any]] = {}
    for name, e, basic in (
        ("explicable", pe.explain(pick(p_calibrated=HOME_WIN.p, houses=6, data_cutoff=DECIDED - timedelta(hours=1)), plan()), chronicle),
        ("en_conflicto", pe.explain(pick(p_calibrated=(HOME_WIN.p or 0.0) + 0.12), plan(), reviews=[pe.ReviewIn("rules", "DOWNGRADE", DECIDED + timedelta(hours=1), "price moved")]),
         chronicle),
        ("sin_respaldo", pe.explain(pick(), plan(stats=())), poor),
    ):
        made[name] = {"synthetic": True, "label": LABEL, "verdict_expected": name, "explanation": e.as_json(), "basic_chronicle": basic}
    return made


def test_the_three_examples_are_what_the_real_code_builds() -> None:
    made = variants()
    assert {k: v["explanation"]["verdict"] for k, v in made.items()} == {"explicable": "explicable", "en_conflicto": "en_conflicto",
                                                                        "sin_respaldo": "sin_respaldo"}
    for name, body in made.items():
        path = DIR / f"{name}.json"
        text = json.dumps(body, ensure_ascii=False, indent=2, sort_keys=True, default=str) + "\n"
        if os.environ.get("FBI_UPDATE_EXAMPLES") == "1":
            DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        assert path.read_text(encoding="utf-8") == text, f"{path.name} drifted: regenerate with FBI_UPDATE_EXAMPLES=1"
        assert body["synthetic"] is True
