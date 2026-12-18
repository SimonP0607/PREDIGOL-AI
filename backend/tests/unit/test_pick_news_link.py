"""IA-276 (second audit, C-21): what a piece of news says to a pick - it confirms it, it is a risk, or it is context. Pure."""

from __future__ import annotations

from typing import Any

from fbi.api.services.pick_why import linked
from fbi.picks import news_link as nl


def test_an_absence_is_a_risk_for_its_side_and_confirms_the_other() -> None:
    assert nl.relation("1X2", "Home", news_side="home", kind="injury") == "riesgo"
    assert nl.relation("1X2", "Home", news_side="away", kind="suspension") == "confirma"
    assert nl.relation("DC", "X2", news_side="away", kind="doubtful") == "riesgo"
    assert nl.relation("AH", "Away", news_side="home", kind="injury") == "confirma"


def test_what_backs_no_side_or_is_no_absence_is_context() -> None:
    assert nl.relation("1X2", "Draw", news_side="home", kind="injury") == "contexto"
    assert nl.relation("OU", "Over", news_side="home", kind="injury") == "contexto"
    assert nl.relation("1X2", "Home", news_side="home", kind="lineup") == "contexto"
    assert nl.relation("1X2", "Home", news_side=None, kind="injury") == "contexto"


def test_the_card_lists_risks_first_with_their_level() -> None:
    # SEG-010: lines of the provider (PrediGol's own wording); a web line goes through ``shown_claim`` (tests/unit/test_seg010_pick_news_text.py)
    items: list[dict[str, Any]] = [{"id": 1, "side": "away", "kind": "injury", "status": "CONFIRMED", "claim": "baja visitante", "source_name": "Marca",
              "origin": "provider"},
             {"id": 2, "side": "home", "kind": "doubtful", "status": "PROBABLE", "claim": "duda local", "source_name": None, "origin": "provider"},
             {"id": 3, "side": None, "kind": "coach", "status": "RUMOR", "claim": "el técnico", "source_name": "x", "origin": "provider"}]
    got = linked("1X2", "Home", items)
    assert [(n["evidence_id"], n["relation"], n["level"]) for n in got] == [(2, "riesgo", "probable"), (1, "confirma", "confirmada"),
                                                                            (3, "contexto", "rumor")]
    assert linked("1X2", "Home", []) == [], "no news: «sin noticias»"
