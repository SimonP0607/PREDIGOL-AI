"""IA-391 in a real database: each row of the tables the API serves (``/competitions/{id}/standings`` and the match page's
``standings_tables``) carries the zone the reading tells of that side - the zone of the packet's own stakes - and, with FBI_CONTEXT_PLACES
on, its place; none in a season whose zones nobody read against its rules.

The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import context as ctx
from fbi.api.services import center
from tests.integration.conftest import Seed
from tests.integration.test_next_phase_secured_ia376 import built, league_phase

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("places", ["on", "shadow"])
def test_every_row_carries_the_zone_of_its_sides_own_stakes(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch,
                                                            places: str) -> None:
    """The league phase of IA-376: six sides, the first four worded as the Conference League's knock-out places, one round to play."""
    monkeypatch.setenv(ctx.PLACES_SWITCH, places)
    lg, games, ko = league_phase(db, 99969 if places == "on" else 99968)
    body = center.competition_table(db, lg.comp).data
    assert body is not None and len(body.tables) == 1
    rows = {r.team_id: r for r in body.tables[0].rows}
    assert body.tables[0].zones_reviewed is True, "read with the season's rules: a row with no zone is in none"
    assert [r.zone for r in sorted(rows.values(), key=lambda r: r.rank)] == ["playoff"] * 4 + [None, None]
    assert [r.place for r in sorted(rows.values(), key=lambda r: r.rank)] == (["playoff"] * 4 if places == "on" else [None] * 4) + [None] * 2
    assert {r.team_id: (r.zone, r.place) for r in body.rows} == {t: (r.zone, r.place) for t, r in rows.items()}, \
        "the flattened rows say the same"
    told = 0
    for (home, away), fid in games.items():
        packet = built(db, fid, ko).content
        page = center.match_center(db, fid).data
        assert page is not None
        page_rows = {r.team_id: r for t in page.standings_tables for r in t.rows}
        assert all(t.zones_reviewed for t in page.standings_tables)
        for side, n in (("home", home), ("away", away)):
            team, stakes = lg.team[n], packet["stakes"][side]
            assert rows[team].rank == stakes["rank"]
            zone = stakes["zone"] if stakes["zone"] in ctx.ZONE_KINDS else None
            place = (stakes.get("places") or {}).get("place") if places == "on" and zone is not None else None
            assert (rows[team].zone, rows[team].place) == (zone, place), (side, stakes)
            assert (page_rows[team].zone, page_rows[team].place) == (zone, place), "the match page's table, the same"
            told += 1
    assert told == 6


def test_a_season_nobody_reviewed_gives_no_zone(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-375: the tests read every season as reviewed (``tests/conftest.py``); the rule itself is put back here."""
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    lg, games, _ko = league_phase(db, 99967)
    body = center.competition_table(db, lg.comp).data
    assert body is not None
    assert all(r.zone is None and r.place is None for t in body.tables for r in t.rows)
    assert not any(t.zones_reviewed for t in body.tables), "not read: the provider's words are all there is"
    assert all(r.description for r in body.tables[0].rows if r.rank <= 4), "the provider's words are still there"
    page = center.match_center(db, next(iter(games.values()))).data
    assert page is not None and all(r.zone is None for t in page.standings_tables for r in t.rows)
    assert not any(t.zones_reviewed for t in page.standings_tables)


def test_a_table_no_stage_maps_gives_no_zone(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    """The Eerste Divisie files four period tables beside its season's: a period's first is worded «Promotion - Eredivisie (Promotion)»
    and goes to the play-off. The packet never reads a side's stakes from such a table, nor does a row of it get a zone."""
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    lg, _games, ko = league_phase(db, 99966)
    with db.cursor() as cur:
        for n in range(1, 7):
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                        'losses, goals_for, goals_against, "group", description) '
                        "VALUES (%s, %s, %s, %s, %s, 2, 0, 0, 0, 0, 0, 'Period 1', %s)",
                        (lg.cs, lg.team[n], ko - timedelta(days=2), n, 7 - n, "Promotion - Conference League (Promotion)" if n == 1 else None))
    body = center.competition_table(db, lg.comp).data
    assert body is not None and len(body.tables) == 2
    period = next(t for t in body.tables if t.label == "Period 1")
    season = next(t for t in body.tables if t.label != "Period 1")
    assert period.stage is None or period.kind not in center.ZONED_TABLES, (period.kind, period.stage)
    assert all(r.zone is None and r.place is None for r in period.rows) and not period.zones_reviewed, "a period's table: no zone"
    assert season.zones_reviewed
    assert [r.zone for r in sorted(season.rows, key=lambda r: r.rank)] == ["playoff"] * 4 + [None, None], "the season's table: its zones"
