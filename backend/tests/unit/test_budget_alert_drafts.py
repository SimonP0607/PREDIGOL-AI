"""The message of a budget alert (Plan Maestro IA, phase 0; in the owner's words since UX-603): production's month alert keeps the key it always had - one already
sent must not be sent again after the upgrade - while the LAB's and Exa's get their own, so each envelope alerts once, and say what it means that it is over."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from fbi.notify.service import at_once, budget_draft

MONTH = date(2026, 10, 1)


def alert(scope: str, kind: str, threshold: int, spent: float = 150.0, budget: float = 185.0) -> dict[str, object]:
    return {"month": MONTH, "scope": scope, "kind": kind, "threshold": threshold, "spent_usd": spent,
            "budget_usd": budget, "created_at": datetime(2026, 10, 17, 15, 0, tzinfo=UTC)}


def said(text: str) -> str:
    return text.replace("\u00a0", " ")


def test_the_month_alert_of_production_keeps_its_key_and_says_where_the_month_is_heading() -> None:
    d = budget_draft(alert("production", "month", 50, 93, 185), heading=Decimal(171))
    assert (d.kind, d.dedup_key, d.title) == ("ai_budget", "ai_budget:2026-10:50", "IA: vas en el 50 % del mes")
    assert said(d.body) == ("US$ 93 de US$ 185, y faltan 14 días. A este ritmo cerraría en US$ 171.\n\n"
                            "Al llegar al 100 % se deja de analizar hasta el 1 de noviembre.")
    assert d.payload["threshold"] == 50 and "scope" not in d.payload
    spent_all = budget_draft(alert("production", "month", 100, 185, 185), heading=Decimal(300))
    assert spent_all.dedup_key == "ai_budget:2026-10:100" and spent_all.title == "IA: se acabó el dinero del mes"
    assert said(spent_all.body) == "US$ 185 de US$ 185.\n\nNo se analiza ningún partido más hasta el 1 de noviembre.", "nothing is heading anywhere any more"


def test_every_envelope_and_kind_alerts_under_a_key_of_its_own() -> None:
    keys = {budget_draft(alert(s, k, 95)).dedup_key
            for s in ("production", "lab", "exa") for k in ("month",)} | {budget_draft(alert(s, "projection", 95)).dedup_key for s in ("lab", "exa")}
    assert len(keys) == 5, "five alerts of the same threshold are five notifications, never one swallowing another"
    assert budget_draft(alert("lab", "month", 70)).dedup_key == "ai_budget:2026-10:lab:month:70"


def test_an_envelope_that_is_over_says_which_one_and_that_the_rest_goes_on() -> None:
    lab = budget_draft(alert("lab", "month", 100, 15, 15))
    assert lab.title == "Se acabó el dinero de las pruebas del mes" and "Lo que ven tus lectores sigue igual." in lab.body
    exa = budget_draft(alert("exa", "month", 100, 35, 35))
    assert exa.title == "Se acabó el dinero de las búsquedas del mes" and said(exa.body) == "US$ 35 de US$ 35. Los partidos se analizan sin noticias nuevas hasta el 1 de noviembre."
    assert "Exa" not in exa.title + exa.body, "in his words, not in the name the system gives it"


def test_he_is_told_at_half_near_the_end_and_when_it_is_over_and_a_projection_never() -> None:
    """In between, what is spent is a line of his morning."""
    assert [t for t in (50, 70, 85, 95, 100) if at_once(alert("production", "month", t))] == [50, 85, 100]
    assert [t for t in (50, 70, 85, 95, 100) if at_once(alert("lab", "month", t))] == [100]
    assert not at_once(alert("production", "projection", 100)), "it is a forecast, and it cuts nothing"
