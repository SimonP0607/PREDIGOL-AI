"""IA-375 in a real database: the packet of a match of a league season nobody read against its rules carries each side's position and
no zone - not in the stakes the reading and the chronicle read, not in what the match would change - and the same match, once its season is
read, carries the provider's zones as before.

The transaction is rolled back."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.ai import context as ctx
from fbi.api.services import story as story_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_table_moves_ia354 import built, last_round

pytestmark = pytest.mark.integration

LEAGUE = 99975


def test_a_season_nobody_reviewed_tells_positions_and_no_zone(db: psycopg.Connection[Any], seed: Seed,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)  # the rule production reads
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = last_round(db, LEAGUE)
    assert not ctx.zones_reviewed((LEAGUE, 2026))
    low = built(db, games[(5, 4)], ko)
    stakes = low.content["stakes"]
    for side in ("home", "away"):
        st = stakes[side]
        assert st is not None and isinstance(st.get("rank"), int), f"{side}: its position is told"
        assert (st.get("zone"), st.get("zone_above"), st.get("zone_below")) == (None, None, None), f"{side}: no zone"
        assert st.get("gap_up") is None and st.get("gap_down") is None, f"{side}: no distance to a zone"
        assert st.get("pressure") not in ctx.ZONE_KINDS, f"{side}: no fight for a zone"
    assert story_service.move_facts(low.content) == [], "nothing the match would change in a zone"
    names = {side: low.content["fixture"][side]["name"] for side in ("home", "away")}
    facts = (*story_service.reading_facts(low.content), *story_service.rank_facts(low.content))
    inp = un.NarrativeInput(fixture_id=1, packet_id=1, data_at=ko, story_hash="a" * 64, home=names["home"], away=names["away"],
                            competition="-", facts=tuple(facts), news=(), caps={"summary": 2, "home": 3, "away": 3})
    told = [s["text"] for s in un.code_told(inp)["es"]]
    assert told == [f"En la tabla, {names['home']} es 6.º y {names['away']} es 5.º."], (
        "the last and the 5th: their positions (IA-632: in one sentence), and not «en zona de descenso» nor a margin over it")

    # read against its rules, the same season tells its zones as before
    monkeypatch.setitem(ctx.REVIEWED_ZONES, (LEAGUE, 2026), "Liga (test)")
    again = built(db, games[(5, 4)], ko)
    assert again.content["stakes"]["home"]["zone"] == "relegation", "the last, in the relegation zone"
    assert (again.content["stakes"]["away"]["zone_below"], again.content["stakes"]["away"]["gap_down"]) == ("relegation", 1)
    assert [f.params["zone"] for f in story_service.move_facts(again.content)] == [None, "relegation"], (
        "IA-354's climb out of the relegation zone and fall into it are back")
