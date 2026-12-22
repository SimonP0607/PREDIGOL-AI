"""IA-379 in a real database: the packet of a match of a reviewed season tells its table's zones while the provider words the table as the
review read it, and only its positions once the words change - with one line in the log, with the words it carries now, for whoever reads
it again. The transaction is rolled back."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
import structlog
from structlog.testing import LogCapture

from fbi.ai import context as ctx
from fbi.ai import packet as packets
from fbi.ai import reviewed_words
from fbi.api.services import story as story_service
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_packet_settled_ia347 import DOWN, TITLE
from tests.integration.test_table_moves_ia354 import built, last_round

pytestmark = pytest.mark.integration

LEAGUE = 99979
GROUP = "Regular Season"


@pytest.fixture()
def lines(monkeypatch: pytest.MonkeyPatch) -> LogCapture:
    """The packet's log lines, on a logger of its own: ``capture_logs`` works on structlog's global configuration, and a logger another test
    of the same pytest-xdist worker used before is cached with the old one, so it saw nothing (CI, 22-dic-2026)."""
    capture = LogCapture()
    monkeypatch.setattr(packets, "log",
                        structlog.wrap_logger(structlog.PrintLogger(), processors=[capture], wrapper_class=structlog.BoundLogger))
    return capture


def test_a_reviewed_season_tells_its_zones_only_while_its_table_is_worded_as_the_review_read_it(
        db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch, lines: LogCapture) -> None:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)  # the rules production reads
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)
    monkeypatch.setitem(ctx.REVIEWED_ZONES, (LEAGUE, 2026), "Liga (test)")
    monkeypatch.setitem(reviewed_words.REVIEWED_WORDS, (LEAGUE, 2026), {GROUP: ((1, TITLE), (6, DOWN))})
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    _lg, games, ko = last_round(db, LEAGUE)

    # worded as the review read it: the zones, as IA-375 tells them
    same = built(db, games[(5, 4)], ko)
    assert same.content["stakes"]["home"]["zone"] == "relegation", "the last, in the relegation zone"
    assert (same.content["stakes"]["away"]["zone_below"], same.content["stakes"]["away"]["gap_down"]) == ("relegation", 1)
    assert [x for x in lines.entries if x["event"] == "ai.packet.zones_words_changed"] == []

    # the provider words the last place otherwise: positions, no zone, and the new words written down once
    monkeypatch.setitem(reviewed_words.REVIEWED_WORDS, (LEAGUE, 2026), {GROUP: ((1, TITLE), (6, "Relegation - Liga B (Play-out)"))})
    packets._CHANGED_TOLD.clear()
    lines.entries.clear()
    other = built(db, games[(5, 4)], ko)
    built(db, games[(5, 4)], ko)
    for side in ("home", "away"):
        st = other.content["stakes"][side]
        assert st is not None and isinstance(st.get("rank"), int), f"{side}: its position is told"
        assert (st.get("zone"), st.get("zone_above"), st.get("zone_below")) == (None, None, None), f"{side}: no zone"
        assert st.get("gap_up") is None and st.get("gap_down") is None, f"{side}: no distance to a zone"
        assert st.get("pressure") not in ctx.ZONE_KINDS, f"{side}: no fight for a zone"
    assert story_service.move_facts(other.content) == [], "nothing the match would change in a zone"
    changed = [x for x in lines.entries if x["event"] == "ai.packet.zones_words_changed"]
    assert len(changed) == 1, "once a day per table and wording, not per packet"
    assert (changed[0]["league"], changed[0]["season"], changed[0]["table"]) == (LEAGUE, 2026, GROUP)
    assert changed[0]["words"] == [f"1: {TITLE}", f"6: {DOWN}"], "the words the table carries now, for whoever reads it again"
    assert [x for x in lines.entries if x["event"] == "ai.packet.zones_unreviewed"] == [], "a reviewed season, not one nobody read"
