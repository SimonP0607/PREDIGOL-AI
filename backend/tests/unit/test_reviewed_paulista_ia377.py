"""IA-377: the Campeonato Paulista Série A1 of 2027, reviewed against its regulations before it starts (10-ene-2027). The Federação
Paulista de Futebol (25-nov-2026): one table of 16, eight matches each, the best eight to the quarter-finals, the last two down to the
A2. The provider's words of its table (29-nov-2026) are those: «Promotion - Paulista (Play Offs: Quarter-finals)» from the 1st to the
8th, «Relegation - Paulista A2 (First stage)» on the 15th and the 16th. Pure."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from fbi.ai import context as ctx

QF = "Promotion - Paulista (Play Offs: Quarter-finals)"
DOWN = "Relegation - Paulista A2 (First stage)"
WORDS = {**dict.fromkeys(range(1, 9), QF), 15: DOWN, 16: DOWN}
POINTS = [16, 15, 13, 12, 12, 11, 10, 9, 8, 8, 7, 6, 6, 5, 3, 1]
"""Seven rounds of eight played."""


@pytest.fixture(autouse=True)
def _production_rule(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    yield


def _table() -> list[ctx.TableRow]:
    return [ctx.TableRow(i + 1, i + 1, p, 7, WORDS.get(i + 1)) for i, p in enumerate(POINTS)]


def test_the_season_is_reviewed_and_its_words_read_as_its_regulations_say() -> None:
    assert ctx.zones_reviewed((475, 2027)) and not ctx.zones_reviewed((475, 2026)), "2027 only: the next season is read again"
    zones = ctx.table_zones(WORDS.values())
    kinds = {rank: ctx.zone_kind(WORDS.get(rank), rank, table=zones) for rank in range(1, 17)}
    assert {r for r, k in kinds.items() if k == "playoff"} == set(range(1, 9)), "the quarter-finals: the league's own next phase"
    assert {r for r, k in kinds.items() if k == "relegation"} == {15, 16}, "the last two go down to the A2"
    assert all(kinds[r] is None for r in range(9, 15))


def test_a_side_is_told_its_distance_to_the_quarter_finals_and_its_margin_over_the_drop() -> None:
    ninth = ctx.stakes(_table(), 9, 1, whole=True)
    assert ninth is not None and (ninth.zone, ninth.zone_above, ninth.gap_up) == (None, "playoff", 1), "a point off the 8th"
    fourteenth = ctx.stakes(_table(), 14, 1, whole=True)
    assert fourteenth is not None and (fourteenth.zone_below, fourteenth.gap_down) == ("relegation", 2), "two points over the 15th"
    third = ctx.stakes(_table(), 3, 1, whole=True)
    assert third is not None and third.zone == "playoff"
