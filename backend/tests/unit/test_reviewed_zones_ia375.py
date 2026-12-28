"""IA-375: A TABLE'S ZONES ARE TOLD ONLY FOR A LEAGUE SEASON SOMEONE READ AGAINST ITS RULES.

The provider words each table's zones. The review of 13-dic-2026 (IA-363) found them wrong for that season, or confirmed by no source,
in twelve of the 51 leagues read that day. A season nobody read tells no zone - not the zone, not a distance to it, not a fight for it,
not a place - only each side's position, which is the provider's table itself.

The table is the Indian Super League's of 12-dic-2026 (IA-358's): (rank, points, played, words)."""

from __future__ import annotations

import pytest

from fbi.ai import context as ctx
from tests.unit.test_withheld_zones_ia358 import ISL, read, table


@pytest.fixture(autouse=True)
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests read the rule production reads (the tests' conftest reads every made-up league as reviewed)."""
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)


def test_every_season_the_code_mends_is_a_reviewed_season() -> None:
    assert set(ctx.WITHHELD_ZONES) | set(ctx.ZONE_PLACES) <= {k for k in (*ctx.WITHHELD_ZONES, *ctx.ZONE_PLACES) if ctx.zones_reviewed(k)}
    assert set(ctx.WITHHELD_ZONES) | set(ctx.ZONE_PLACES) <= set(ctx.REVIEWED_ZONES), "the list names every season read, mended or not"
    for (league, season), name in ctx.REVIEWED_ZONES.items():
        assert league > 0 and season in (2026, 2027) and name.strip() and "(" in name, (league, season, name)
    assert len(ctx.REVIEWED_ZONES) == 144 and len(set(ctx.REVIEWED_ZONES.values())) == 144, (
        "51 seasons read on 13-dic-2026, five on 14-dic (IA-375, IA-377, IA-382), 24 on 21-dic (IA-487), 63 on 27-dic (IA-605 to IA-607) and one on 28-dic (IA-618)")
    assert ctx.zones_reviewed((50, 2026)) and ctx.zones_reviewed((64, 2026)), "IA-382: the National League North and the Première Ligue"
    assert ctx.zones_reviewed((2, 2026)) and ctx.zones_reviewed((3, 2026)), "the league phase of the Champions League and the Europa League"
    assert ctx.zones_reviewed((475, 2027)) and not ctx.zones_reviewed((475, 2026)), "IA-377: the Paulistão of 2027, not of 2026"


def test_a_season_is_reviewed_by_its_league_and_its_season() -> None:
    assert ctx.zones_reviewed((39, 2026)), "the Premier League 2026-27"
    assert not ctx.zones_reviewed((39, 2027)), "its next season is read again: the zones change with the season"
    assert not ctx.zones_reviewed((207, 2027)), "a season nobody read (the Swiss Super League's next)"
    assert not ctx.zones_reviewed((0, 0)), "a match whose league or season is not known"
    assert ctx.zones_reviewed((219, 2026)) and ctx.zones_reviewed((323, 2026)), "seasons the code mends were read"


def test_a_season_nobody_reviewed_tells_only_each_sides_position() -> None:
    before, after = table(), ctx.without_zones(table(), ctx.ZONE_KINDS)
    assert [(r.team_id, r.rank, r.points, r.played) for r in after] == [(r.team_id, r.rank, r.points, r.played) for r in before], (
        "the provider's table itself: positions, points and matches")
    assert all(r.description is None for r in after), "no word of a zone is left"
    assert read(5, before).zone == "playoff" and read(13, before).zone == "relegation", "what the provider's words say"
    for rank, _points, _played, _words in ISL:
        st = ctx.stakes(after, rank, 17, with_places=True, uefa=False, confederation="AFC")
        assert st is not None and st.rank == rank, f"{rank}.º: the side's position is read"
        assert (st.zone, st.zone_above, st.zone_below, st.gap_up, st.gap_down) == (None, None, None, None, None), f"{rank}.º"
        assert st.pressure not in ctx.ZONE_KINDS, f"{rank}.º: no fight for a zone"
        assert st.places is None or (st.places.place, st.places.place_above, st.places.place_below) == (None, None, None), (
            f"{rank}.º: no place")


def test_the_kinds_withheld_are_every_kind_a_table_names() -> None:
    worded = {ctx.zone_kind(words, rank, table=ctx.table_zones(w for _, _, _, w in ISL)) for rank, _, _, words in ISL if words}
    assert worded <= ctx.ZONE_KINDS and {"playoff", "relegation"} <= worded
    assert sorted(ctx.ZONE_KINDS) == ["europe", "playoff", "promotion", "relegation", "title"]
