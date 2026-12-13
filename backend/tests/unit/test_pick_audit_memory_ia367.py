"""IA-367: the daily audit of the shadow picks keeps running sums per match, not one entry per pick - the same figures with memory
that grows with the matches. The reference below is the group as it was before IA-367 (one list entry per pick and measure)."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

import pytest

from fbi.research.pick_audit import AuditedPick, Group, Obs, mean_se, null_se


@dataclass
class ListGroup:
    """``Group`` before IA-367, kept here as the reference."""

    n: int = 0
    profits: Obs = field(default_factory=list)
    odds: list[float] = field(default_factory=list)
    claimed: Obs = field(default_factory=list)
    ev_pick: Obs = field(default_factory=list)
    ev_close: Obs = field(default_factory=list)
    movement: Obs = field(default_factory=list)
    luck: Obs = field(default_factory=list)
    sd_close: Obs = field(default_factory=list)
    clv: Obs = field(default_factory=list)
    fixtures: set[int] = field(default_factory=set)

    def add(self, p: AuditedPick) -> None:
        self.n += 1
        self.fixtures.add(p.fixture_id)
        self.profits.append((p.fixture_id, p.profit))
        self.odds.append(p.odds)
        self.claimed.append((p.fixture_id, p.claimed_ev))
        if p.ev_pick is not None:
            self.ev_pick.append((p.fixture_id, p.ev_pick))
        if p.ev_close is not None:
            self.ev_close.append((p.fixture_id, p.ev_close))
            self.luck.append((p.fixture_id, p.profit - p.ev_close))
            if p.ev_pick is not None:
                self.movement.append((p.fixture_id, p.ev_close - p.ev_pick))
        if p.var_close is not None:
            self.sd_close.append((p.fixture_id, math.sqrt(max(p.var_close, 0.0))))
        if p.clv is not None:
            self.clv.append((p.fixture_id, p.clv))

    def summary(self) -> dict[str, Any]:
        roi, roi_se = mean_se(self.profits)
        evp, evp_se = mean_se(self.ev_pick)
        evc, evc_se = mean_se(self.ev_close)
        mov, mov_se = mean_se(self.movement)
        luck, luck_se = mean_se(self.luck)
        luck_null = null_se(self.sd_close)
        clv, clv_se = mean_se(self.clv)
        claimed, _ = mean_se(self.claimed)
        return {"n": self.n, "fixtures": len(self.fixtures),
                "mean_odds": None if not self.odds else round(sum(self.odds) / len(self.odds), 3),
                "profit_units": round(sum(v for _, v in self.profits), 2), "roi": roi, "roi_se": roi_se,
                "claimed_ev": claimed, "n_with_pick_price": len(self.ev_pick), "ev_at_pick": evp,
                "ev_at_pick_se": evp_se, "n_with_close": len(self.ev_close), "ev_at_close": evc,
                "ev_at_close_se": evc_se, "movement": mov, "movement_se": mov_se, "luck": luck, "luck_se": luck_se,
                "luck_se_if_close_right": luck_null,
                "luck_z": None if luck is None or not luck_null else luck / luck_null,
                "clv": clv, "clv_se": clv_se}


def _picks(n: int, fixtures: int, seed: int) -> list[AuditedPick]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        odds = rng.uniform(1.2, 8.0)
        won = rng.random() < 1 / odds
        p_close = None if rng.random() < 0.2 else min(0.95, max(0.02, 1 / odds + rng.uniform(-0.05, 0.05)))
        p_pick = None if rng.random() < 0.1 else min(0.95, max(0.02, 1 / odds + rng.uniform(-0.05, 0.05)))
        ev_close = None if p_close is None else p_close * odds - 1
        ev_pick = None if p_pick is None else p_pick * odds - 1
        var = None if p_close is None or ev_close is None else p_close * (odds - 1) ** 2 + (1 - p_close) - ev_close ** 2
        out.append(AuditedPick(i, rng.randrange(fixtures), "1X2", rng.choice(["poisson", "dixon_coles"]), "top_league", odds,
                               0.0, odds - 1 if won else -1.0, rng.uniform(0.0, 0.3), ev_pick, ev_close, var,
                               None if p_close is None else rng.uniform(-0.1, 0.1), None))
    return out


@pytest.mark.parametrize(("n", "fixtures", "seed"), [(1, 1, 1), (2, 1, 2), (3, 2, 3), (500, 40, 4), (20_000, 900, 5)])
def test_the_sums_per_match_give_the_figures_of_one_entry_per_pick(n: int, fixtures: int, seed: int) -> None:
    new, old = Group(), ListGroup()
    for p in _picks(n, fixtures, seed):
        new.add(p)
        old.add(p)
    got, want = new.summary(), old.summary()
    assert got.keys() == want.keys()
    for key, value in want.items():
        assert got[key] == (value if value is None or isinstance(value, int) else pytest.approx(value, rel=1e-9, abs=1e-12)), key


def test_a_groups_memory_grows_with_the_matches_not_with_the_picks() -> None:
    g = Group()
    for p in _picks(50_000, 12, 6):
        g.add(p)
    assert g.n == 50_000 and len(g.fixtures) == 12
    for measure in (g.profits, g.claimed, g.ev_pick, g.ev_close, g.movement, g.luck, g.clv):
        assert len(measure.by) <= 12
    assert len(g.sd_close.by) <= 12
