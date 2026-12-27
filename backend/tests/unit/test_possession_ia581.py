"""How much of the ball each side of a match will have (sixth axis, IA-581, ``possession-v1``): what is said, from what, and what is not."""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from fbi.api.services import market_sheet
from fbi.market import possession
from fbi.market.possession import Ball, Shared, ball

AT = datetime(2026, 12, 27, 12, tzinfo=UTC)
KEEPS = {1: 0.5, 2: 0.2, 3: 0.0, 4: -0.2, 5: -0.5}
"""How much each of five teams keeps the ball, on the scale of the statement; the ground is worth 0.1."""


def season(n: int = 200, *, noise: float = 0.0, days: int = 400) -> list[Shared]:
    rng = np.random.default_rng(3)
    pairs = [(h, a) for h in KEEPS for a in KEEPS if h != a]
    out = []
    for i in range(n):
        h, a = pairs[i % len(pairs)]
        z = 0.1 + KEEPS[h] - KEEPS[a] + noise * float(rng.normal())
        out.append(Shared(AT - timedelta(days=days) + timedelta(days=days / n) * i - timedelta(hours=6), h, a, 100 / (1 + math.exp(-z))))
    return out


def test_the_strengths_of_the_matches_already_played_are_found() -> None:
    said = ball(season(), 1, 5, at=AT)
    assert said is not None and said.expected == pytest.approx(100 / (1 + math.exp(-1.1)), abs=2.0), "held a little to nought"
    away = ball(season(), 5, 1, at=AT)
    assert away is not None and said.expected + away.expected == pytest.approx(100 * (1 / (1 + math.exp(-1.1)) + 1 / (1 + math.exp(0.9))), abs=2.5)
    assert said.width == 0.36 and said.seen >= 60


def test_the_chances_of_a_match_add_up_and_fall_with_the_line() -> None:
    said = Ball(0.4, 0.36, 30)
    overs = [said.over(line) for line in possession.LINES]
    assert overs == sorted(overs, reverse=True) and said.over(said.expected) == pytest.approx(0.5)
    home, level, away = said.more
    assert home + level + away == pytest.approx(1.0) and home > 0.8 > away and 0.0 < level < 0.05
    low, high = said.between()
    assert said.over(low) == pytest.approx(0.9, abs=1e-6) and said.over(high) == pytest.approx(0.1, abs=1e-6)


def test_a_team_seen_a_few_times_is_said_with_more_doubt() -> None:
    played = season()
    new = [Shared(AT - timedelta(days=10 * i + 5), 9, 3, 50.0) for i in range(3)]
    said = ball([*played, *new], 9, 1, at=AT)
    assert said is not None and said.seen == 3 and said.width == possession.SPREAD[0][1] == 0.459
    assert [next(w for under, w in possession.SPREAD if n < under) for n in (3, 4, 7, 8, 14, 15, 400)] == [0.459, 0.382, 0.382, 0.358, 0.358, 0.36, 0.36]


def test_nothing_is_said_of_too_few_matches_of_a_team_nobody_saw_or_of_what_was_not_known() -> None:
    assert ball(season(29), 1, 2, at=AT) is None and ball(season(), 1, 77, at=AT) is None
    played = season()
    later = [replace(m, kickoff_at=AT - timedelta(hours=2), home_share=90.0) for m in played[:50]]
    wrong = [replace(m, home_share=100.0) for m in played[:50]]
    assert ball([*played, *later, *wrong], 1, 2, at=AT) == ball(played, 1, 2, at=AT), "neither what is not over yet nor a share nobody has"
    old = [replace(m, kickoff_at=m.kickoff_at - timedelta(days=700)) for m in played]
    assert ball(old, 1, 2, at=AT) is None


def test_the_newer_matches_count_for_more() -> None:
    played = season()
    turned = [replace(m, home_share=100 - m.home_share) if i < 100 else m for i, m in enumerate(played)]
    last = [replace(m, home_share=100 - m.home_share) if i >= 100 else m for i, m in enumerate(played)]
    said, other = ball(turned, 1, 5, at=AT), ball(last, 1, 5, at=AT)
    assert said is not None and other is not None and said.expected > 55 > 45 > other.expected


def test_the_sheet_says_it_in_points_of_a_hundred_with_its_measured_error() -> None:
    told = market_sheet._ball_json(Ball(0.4, 0.36, 30))
    assert told is not None and told["home_pct"] == 59.9 and told["error_pts"] == 1.0 and told["error_n"] == 21759
    assert told["over"]["59.5"] == pytest.approx(51.8, abs=0.2) and told["more"]["home"] > 80 and told["between_pct"][0] < 59.9 < told["between_pct"][1]
    assert market_sheet._ball_json(None) is None
