"""One number of the houses on the whole page of a match (IA-714), on a real database: the analysis, Mercados and the pick say the same of who wins and of the 2.5 goals once the prices
have moved after the last capture. The chronicle's story and the hash of the reading stay with the packet, and so does the analysis of a match that began."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest

from fbi.api.audits import one_account as oa
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import market_probs, reading
from fbi.market import in_force
from fbi.picks.ideas import job
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture)
from tests.integration.test_pick_ideas_db_ia635 import Match, match, packet  # noqa: F401

pytestmark = pytest.mark.integration

LATER = AT + timedelta(minutes=30)
MOVED = {("1X2", "Home"): ("2.40", "2.42", "2.45"), ("1X2", "Draw"): ("3.30", "3.35", "3.40"), ("1X2", "Away"): ("2.95", "3.00", "3.05"),
         ("OU", "Over"): ("2.05", "2.06", "2.08"), ("OU", "Under"): ("1.78", "1.80", "1.82")}
CAPTURED = (("1X2", "Home", 0.0, 0.484), ("1X2", "Draw", 0.0, 0.265), ("1X2", "Away", 0.0, 0.251), ("OU", "Over", 2.5, 0.561), ("OU", "Under", 2.5, 0.439))
"""What the houses gave at the capture the packet was built with."""


@pytest.fixture()
def priced(match: Match, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(reading.USERS_SWITCH, "1")
    monkeypatch.setenv(job.SWITCH, "on")
    block = {"observed": True, "selections": [{"market": m, "selection": s, "line": line, "p_fair": p, "opening_p_fair": p, "n_bookmakers": 3} for m, s, line, p in CAPTURED]}
    match.packet({**packet(), "market": block}, AT - timedelta(minutes=10))
    return match


def analysis(m: Match, at: datetime) -> dict[str, tuple[dict[str, Any], str]]:
    found = reading.match_reading(m.db, m.fid, preview=False, at=at).data
    assert found is not None
    return {f.code: (dict(f.params), f.ref) for s in found.sections if s.key == "market" for f in s.facts}


def mercados(m: Match, at: datetime) -> dict[tuple[str, str], int]:
    """What the Mercados tab writes that the houses give, of the result and of the 2.5 goals."""
    told = market_probs.build(m.db, m.fid, at=at, quotes=in_force.unify(m.houses.book(None, m.fid).quotes))
    return {(x.unit, s.selection): s.implied.pct for x in told.markets.items for s in x.selections if x.unit in ("1X2", "OU") and not isinstance(s.implied, Missing)}


def test_the_analysis_says_the_number_of_mercados_once_the_houses_moved(priced: Match) -> None:
    assert analysis(priced, AT)["market_favourite"][0]["probability"] == pytest.approx(0.484, abs=0.01)
    priced.houses.odds |= MOVED
    told, seen = analysis(priced, LATER), mercados(priced, LATER)
    favourite, ref = told["market_favourite"]
    assert ref == "prices:1X2" and (favourite["outcome"], favourite["bookmakers"]) == ("home", 3)
    assert round(100 * favourite["probability"]) == seen["1X2", "Home"] < 48
    assert told["market_total"][0]["outcome"] == "under" and round(100 * told["market_total"][0]["probability"]) == seen["OU", "Under"]
    assert told["market_moved"][0]["opening"] == 0.484 and told["market_moved"][0]["now"] == favourite["probability"]


def test_what_the_chronicle_is_written_from_does_not_move_with_the_prices(priced: Match) -> None:
    before = reading.reading_basis(priced.db, priced.fid, at=LATER)
    priced.houses.odds |= MOVED
    after = reading.reading_basis(priced.db, priced.fid, at=LATER)
    assert before.hash == after.hash and reading.story_hash(priced.db, before) == reading.story_hash(priced.db, after)


def test_it_stays_with_its_packet_before_those_prices_were_asked_and_once_the_match_began(priced: Match) -> None:
    priced.houses.odds |= MOVED
    priced.houses.asked_at = LATER + timedelta(minutes=5)
    assert analysis(priced, LATER)["market_favourite"] == ({"outcome": "home", "team": "Manchester United", "probability": 0.484, "bookmakers": 3}, "packet:market.1X2")
    priced.houses.asked_at = LATER - timedelta(minutes=5)
    assert analysis(priced, LATER)["market_favourite"][1] == "prices:1X2"
    assert analysis(priced, KO + timedelta(minutes=1))["market_favourite"][1] == "packet:market.1X2", "the page of a match that began is the one of before it"


def test_the_review_finds_the_analysis_and_the_pick_alike_when_the_houses_moved(priced: Match) -> None:
    priced.run(AT)
    priced.houses.odds |= MOVED
    priced.run(LATER)
    found = oa.look(priced.db, at=LATER, clock=lambda: 0.0, fixture_ids=[priced.fid])
    assert found.checked["houses"] >= 1 and not [oa.told(d) for d in found.differences if d.what == "houses"]
