"""The possession of a match read off the statistics of its competition (sixth axis, IA-581): the matches it is said from, on a real database."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import market_sheet

from .knowledge_world import World
from .test_families_forecast import AT, upcoming, w  # noqa: F401  (the world)

pytestmark = pytest.mark.integration


def test_it_reads_the_finished_matches_of_the_competition_whose_two_shares_add_up(db: psycopg.Connection[Any], w: World) -> None:  # noqa: F811
    pairs = [(h, a) for h in range(4) for a in range(4) if h != a]
    keeps = (12, 4, -4, -12)
    for i in range(60):
        home, away = pairs[i % len(pairs)]
        share = 52 + keeps[home] - keeps[away]
        fid = w.match(AT - timedelta(days=130 - 2 * i), home, away, goals=(1, 1), ht=(0, 0), settled=None)
        w.team_stats(fid, "home", possession_pct=share)
        w.team_stats(fid, "away", possession_pct=100 - share if i % 10 else 7)  # one in ten does not add up
    next_one, other = upcoming(w), upcoming(w, 3, 0)
    strong = market_sheet.ball_of(db, next_one, w.team[0], w.team[1], at=AT)
    weak = market_sheet.ball_of(db, other, w.team[3], w.team[0], at=AT)
    assert strong is not None and weak is not None and strong.expected > 56 > 44 > weak.expected
    assert strong.seen < 30, "the matches whose shares do not add up are not read"
    assert market_sheet.ball_of(db, next_one, w.team[0], w.team[1], at=AT - timedelta(days=100)) is None, "too few of them by then"
