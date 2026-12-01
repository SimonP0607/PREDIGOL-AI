"""``scripts.ia_analysis`` (IA-249): the report counts what the table holds and decides nothing; the sheet is the same analyses every time."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from scripts import ia_analysis as script

from fbi.chronicle import analysis

AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def sentence(text: str, *facts: str) -> dict[str, Any]:
    return {"text": text, "facts": list(facts), "by": "modelo"}


def content(es_facts: list[str], en_facts: list[str]) -> dict[str, Any]:
    empty: dict[str, list[dict[str, Any]]] = {c: [] for c in analysis.SECTIONS}
    return {"content": {"es": empty | {analysis.MATTERS: [sentence("Texto.", *es_facts)]},
                        "en": empty | {analysis.MATTERS: [sentence("Text.", *en_facts)]}}}


def row(i: int, status: str = "complete", *, facts: tuple[list[str], list[str]] = (["a"], ["a"]), cost: str = "0.02", **kw: Any) -> dict[str, Any]:
    base = {"id": i, "fixture_id": 100 + i, "created_at": AT, "research_level": "A", "status": status,
            "content": None if status == "failed" else content(*facts), "incomplete": [], "dropped": [], "metrics": {"reasons": {}, "check": []},
            "calls": 3, "cost_usd": Decimal(cost), "error": None}
    return base | kw


def test_the_report_counts_attempts_the_complete_share_the_drops_the_parity_and_the_cost() -> None:
    rows = [row(1), row(2),
            row(3, "incomplete", incomplete=["por_que_importa: no sentence stood"], dropped=[{"where": "es.x[0]"}], metrics={"reasons": {"claim": 2}, "check": ["x"]}),
            row(4, facts=(["a"], ["b"])), row(5, "failed", cost="0.01")]
    s = script.summarize(rows)
    assert (s["attempts"], s["matches"], s["by_status"]) == (5, 5, {"complete": 3, "failed": 1, "incomplete": 1})
    assert s["complete_share"] == 0.6 and s["small_sample"] is True and s["target"] == "0.98"
    assert s["sentences_dropped"] == 1 and s["dropped_reasons"] == {"claim": 2} and s["incomplete_sections"] == {"por_que_importa": 1}
    assert s["parity"] == {"checked": 4, "equal": 3}, "the failed attempt has no analysis to compare"
    assert s["check_problems"] == 1 and s["calls"] == 15 and s["cost_usd"] == "0.09" and s["cost_per_analysis_usd"] == "0.0225", "all the spend, the failed attempt's too, over the analyses that were made"
    assert "complete 60.0 %" in script.render(s) and "few attempts" in script.render(s)


def test_an_empty_window_reports_nothing_and_divides_by_nothing() -> None:
    s = script.summarize([])
    assert s["attempts"] == 0 and s["complete_share"] is None and s["cost_per_analysis_usd"] is None
    assert "-" in script.render(s)


def test_the_sheet_is_the_same_analyses_every_time_and_never_a_failed_attempt() -> None:
    rows = [row(i) for i in range(1, 40)] + [row(99, "failed")]
    first = [r["id"] for r in script.pick(rows, 10)]
    assert first == [r["id"] for r in script.pick(list(reversed(rows)), 10)] and 99 not in first and len(set(first)) == 10
    text = script.sheet_text(rows[0])
    assert text.startswith("#1  match 101  level A  complete") and "[por_que_importa]" in text and "Texto." in text
