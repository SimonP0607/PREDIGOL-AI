"""The life of the picks of a match that changes at random every hour, and how it ends (IA-635, IA-636), on a real database: whatever a look finds, what it keeps is
accepted; no more than two picks stand at once, and never two of one family; a pick changed for another says which; the owner's three views answer at every step; and
once the match is over each pick has its result and each reason what became of it."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import pytest

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.services import idea_board, idea_picks
from fbi.odds.quote_current import market_key
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import choose, counts, criteria, job, reasons, store
from fbi.picks.ideas.prices import Board, bets_of
from fbi.picks.ideas.sheet import Sheet
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import Match, match  # noqa: F401  (the fixture)
from tests.unit.idea_matches import board_of, price, sheet_of
from tests.unit.test_pick_ideas_at_random_ia635 import board_at_random, match_at_random

pytestmark = pytest.mark.integration

LEANS = ("home", "open", "corners+", "away", "closed", "cards+", "shots+", "corners-")


def looked(match: Match, sheet: Sheet, board: Board, at: datetime) -> job.Look:  # noqa: F811
    """What a look at the match of the database finds: this sheet and these prices, each with the stable key its market has in the catalogue."""
    packet = int(scalar(match.db.execute("SELECT max(id) FROM ai.match_packets")))
    sheet = replace(sheet, fixture_id=match.fid, kickoff_at=KO, at=at, data_at=at - timedelta(minutes=40), packet_id=packet)
    board = Board({k: replace(p, key=market_key(bets_of(p.market)[0], "FT", "match")) if p.market in counts.UNITS else p for k, p in board.prices.items()}, board.expects)
    return job.Look(sheet, board, choose.decide((*reasons.readings(sheet), *counts.readings(sheet)), sheet, board, at=at))


def keep(match: Match, seen: job.Look, report: job.Report, at: datetime) -> None:  # noqa: F811
    job._keep(match.db, seen, store.held(match.db, match.fid), report, at=at, code_version="test")


def look_at_random(r: random.Random, match: Match, lean: str, at: datetime) -> job.Look:  # noqa: F811
    """Another state of the same match, leaning the same way most of the times."""
    while (found := match_at_random(r))[1] != lean and r.random() < 0.9:
        pass
    return looked(match, found[0], board_at_random(r, lean, at=at), at)


def counted_by_the_match(r: random.Random, match: Match) -> None:  # noqa: F811
    payload = scalar(match.db.execute("SELECT hash FROM raw.ingestion_payloads LIMIT 1"))
    for side in ("home", "away"):
        on_target = r.randint(0, 8)
        match.db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, shots, shots_on_target, corners, yellow_cards, red_cards, expected_goals, payload_hash, "
                         "fetched_at) VALUES (%s, %s, 'api-football', %s, %s, %s, %s, 0, %s, %s, %s)",
                         (match.fid, side, on_target + r.randint(2, 14), on_target, r.randint(0, 11), r.randint(0, 5), round(r.uniform(0.2, 3), 2), payload, KO + timedelta(hours=2)))


@pytest.mark.parametrize("case", range(len(LEANS)))
def test_whatever_happens_to_a_match_its_picks_can_be_kept_shown_and_settled(match: Match, case: int) -> None:  # noqa: F811
    r, report = random.Random(case), job.Report()
    for hour in range(25):
        at = AT + timedelta(hours=hour)
        keep(match, look_at_random(r, match, LEANS[case], at), report, at)
        now_ = [h for h in store.held(match.db, match.fid) if h.stands]
        assert len(now_) <= cat.PER_MATCH and len({h.family for h in now_}) == len(now_)
        moment = at + timedelta(minutes=5)
        sheet = idea_picks.build(match.db, moment=moment, fixture_id=match.fid)
        assert {p.id for p in sheet.picks.items if p.stands in ("a_la_espera", "confirmado")} == {h.id for h in now_}
        board = idea_board.board(match.db, moment=moment, started_from=AT, competition_id=None, market=None, min_odds=None, max_odds=None, hours=48, fixture_id=match.fid).data
        assert {p.pick_id for p in board.picks} == {h.id for h in now_} and all(p.why is not None and p.why.full is not None for p in board.picks)
        assert all(idea_board.explanation(match.db, h.id, moment=moment) is not None for h in now_)
        changed = [p for p in sheet.picks.items if p.stands == "cambiado"]
        assert all(isinstance(p.replaced_by, int) and p.replaced_by in {q.id for q in sheet.picks.items} for p in changed)
    picks, events = match.rows("idea_picks"), Counter(e["event"] for e in match.rows("idea_pick_events"))
    assert report.unbacked == [] and report.given >= 1, report
    assert events["publicado"] == len(picks) and sum(events.values()) > events["publicado"], "and something happened to them"
    match.ends(r.randint(0, 4), r.randint(0, 4))
    counted_by_the_match(r, match)
    done = match.settle(KO + timedelta(hours=8))
    assert (done.settled, done.graded) == (len(picks), len(picks)), "each has its result, and each reason what became of it"
    over = idea_picks.build(match.db, moment=KO + timedelta(hours=9), fixture_id=match.fid)
    assert all(p.result.score is not None for p in over.picks.items if not isinstance(p.result, Missing)) and len(over.picks.items) == report.given
    asked = criteria.of(match.db, since=AT - timedelta(days=1), at=KO + timedelta(hours=9))
    assert {k: asked[k]["wrong"] for k in ("repeated", "answers", "reasons")} == {"repeated": [], "answers": [], "reasons": []}, "what the owner closes the axis with"


# ── what they found ──────────────────────────────────────────────────────────────────────────────

def takes_the_corners(side: str) -> Callable[[dict[str, Any]], None]:
    def change(c: dict[str, Any]) -> None:
        for team, block in c["dossier"]["teams"].items():
            made, allowed = (7.2, 3.1) if team == side else (3.4, 6.8)
            for of in ("all", "home", "away"):
                block[of] |= {"corners": made, "corners_against": allowed}
    return change


def test_one_that_is_only_studied_takes_nobody_s_place(match: Match) -> None:  # noqa: F811
    """A side's corners, given; an hour later the reading is the other side's, which pays 4,60 and is only studied: the first is withdrawn, and not changed for it."""
    report, who = job.Report(), counts.WHO
    keep(match, looked(match, sheet_of(takes_the_corners("home")), board_of(price(who, "Home", odds=1.86, page=0.56), price(who, "Away", odds=4.6, page=0.23)), AT), report, AT)
    then = AT + timedelta(hours=1)
    other = board_of(price(who, "Home", odds=1.86, page=0.56, at=then), price(who, "Away", odds=4.6, page=0.23, at=then))
    keep(match, looked(match, sheet_of(takes_the_corners("away")), other, then), report, then)
    given = {(p["idea"], p["scope"]): p["id"] for p in match.rows("idea_picks")}
    assert set(given) == {("mas_corners:home", "pick"), ("mas_corners:away", "estudio")}
    last = match.rows("idea_pick_events")[-1]
    assert (last["pick_id"], last["event"], last["replaced_by"]) == (given["mas_corners:home", "pick"], "retirado", None)
