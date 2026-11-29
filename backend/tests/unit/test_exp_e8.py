"""EXP-E8's counter (RP-9.8): it counts the matches researched since the signature, plugs into the launcher, and has no runner."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.ai import exp_e8, research_yield
from fbi.research import exp_conditions, exp_protocol

SIGNED = date(2026, 11, 26)


def test_it_is_the_protocols_sample_and_plugs_into_the_launcher_without_a_runner() -> None:
    assert exp_e8.KEY == "EXP-E8" and exp_e8.REQUIRED == 300 and "300 partidos por criterio" in exp_protocol.E8.min_sample
    assert "fbi.ai.exp_e8" in exp_conditions.PLUGINS
    exp_conditions.unregister("EXP-E8")
    try:
        spec = exp_e8.register()
        assert spec.required == 300 and spec.run is None, "no verdict can be made of the counters of one criterion"
    finally:
        exp_conditions.unregister("EXP-E8")


def test_only_the_researched_matches_count_and_the_window_starts_on_the_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}
    rows = [research_yield.Match(1, "A", Decimal("0.5"), 3, 4, 1), research_yield.Match(2, "B"), research_yield.Match(3, "C", facts=2)]

    def read(conn: object, *, since: datetime, until: datetime) -> list[research_yield.Match]:
        seen.update(since=since, until=until)
        return rows

    monkeypatch.setattr(research_yield, "read", read)
    monkeypatch.setattr(exp_e8, "now", lambda: datetime(2026, 12, 1, tzinfo=UTC))
    assert exp_e8.count(None, SIGNED) == 2  # type: ignore[arg-type]
    assert seen == {"since": datetime(2026, 11, 26, tzinfo=UTC), "until": datetime(2026, 12, 1, tzinfo=UTC)}
