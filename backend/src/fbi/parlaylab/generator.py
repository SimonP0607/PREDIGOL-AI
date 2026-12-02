"""The generator of the parlay laboratory (``parlay-lab-v1``): pure, deterministic, with a hard budget.

From the selections that have a probability and a price (the pool) it draws combinations of 2 to 5 legs, stratified by number of legs, by the
combined odds, by structure (distinct matches or two legs on one match) and by scope (one product day or several). Not every combination is built
(the pool of a busy day has millions): each stratum gets a quota and the draw is seeded, so the same pool, the same wave and the same code give the same
combinations. A combination is never altered after it is drawn; a new price is a new combination.

Dependence is never assumed away. Two legs on one match, or a team in two legs, are marked and their joint probability is NOT computed (``None``);
the legs of distinct matches between distinct teams are treated as independent and the product is said to be an assumption. ``eligible`` says
whether the combination would pass the structural rules of the product's parlay (distinct matches, no team twice, every leg priced by at least three
books, an interval not wider than 40 points, a price no higher than 3.00, positive expected value at that price, no quarter line); it is not a
recommendation and says nothing of the Intelligence review. Exploratory combinations (``eligible`` false) are kept and counted apart.
"""

from __future__ import annotations

import hashlib
import math
import random
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Final, Literal

VERSION: Final = "parlay-lab-v1"
N_LEGS: Final = (2, 3, 4, 5)
LEG_SHARE: Final = {2: 0.35, 3: 0.35, 4: 0.20, 5: 0.10}
"""Share of a wave's budget per number of legs."""
BANDS: Final = (("lt2_5", Decimal(0), Decimal("2.5")), ("2_5_to_5", Decimal("2.5"), Decimal(5)), ("5_to_10", Decimal(5), Decimal(10)),
                ("10_to_25", Decimal(10), Decimal(25)), ("ge25", Decimal(25), Decimal(10) ** 9))
"""Bands of the combined odds, as ``[low, high)``."""
ELIGIBLE_POOL_SHARE: Final = 1 / 3
"""Share of the distinct-match budget drawn only from the legs that pass every structural rule: without it the combinations that would qualify
are a sliver of a random draw and the laboratory would learn almost nothing about them."""
SAME_MATCH_SHARE: Final = 0.10
"""Share of the budget given to combinations with two legs on one match (exploratory; their joint probability is not computed)."""
MAX_ODDS_LEG: Final = Decimal("3.00")
MIN_BOOKMAKERS: Final = 3
MAX_INTERVAL: Final = Decimal("0.40")
ATTEMPTS_PER_COMBO: Final = 30

Structure = Literal["distinct", "same_match"]
Scope = Literal["same_day", "multiday"]


@dataclass(frozen=True, slots=True)
class PoolLeg:
    """One selection of the pool, as it is at the moment of the wave."""

    pick_id: int
    fixture_id: int
    kickoff_at: datetime
    day: str
    """The product day of the kick-off (``YYYY-MM-DD``)."""
    home_team_id: int
    away_team_id: int
    competition_id: int | None
    market_key: str
    selection: str
    line: Decimal
    odds: Decimal
    p_model: Decimal
    p_low: Decimal | None
    p_high: Decimal | None
    p_market: Decimal | None
    n_bookmakers: int | None
    price_at: datetime | None
    bookmaker: str | None = None
    model: str | None = None

    @property
    def key(self) -> tuple[int, str, str, Decimal]:
        return (self.fixture_id, self.market_key, self.selection, self.line)

    @property
    def ev(self) -> Decimal:
        return self.p_model * self.odds - 1

    def passes_rules(self) -> list[str]:
        """The product's structural rules this leg breaks (empty: none)."""
        out: list[str] = []
        if (self.n_bookmakers or 0) < MIN_BOOKMAKERS:
            out.append("pocas_casas")
        if self.p_low is None or self.p_high is None or self.p_high - self.p_low > MAX_INTERVAL:
            out.append("intervalo_ancho_o_sin_medir")
        if self.odds > MAX_ODDS_LEG:
            out.append("cuota_sobre_el_tope")
        if self.ev <= 0:
            out.append("sin_valor_al_precio")
        if self.line % Decimal("0.5") != 0:
            out.append("linea_de_cuarto")
        return out


@dataclass(frozen=True, slots=True)
class Combo:
    key: str
    """Reproducible id: the hash of the version, the legs and their odds."""
    legs: tuple[PoolLeg, ...]
    n_legs: int
    structure: Structure
    scope: Scope
    band: str
    combined_odds: Decimal
    p_joint: Decimal | None
    p_joint_low: Decimal | None
    p_joint_method: Literal["product_independent", "not_computed"]
    ev: Decimal | None
    eligible: bool
    exploratory_reasons: tuple[str, ...]
    dependence: tuple[dict[str, object], ...]
    stratum: str
    """Why it was drawn: the stratum whose quota it filled."""


@dataclass(frozen=True, slots=True)
class Budget:
    max_combos: int = 1000
    max_pool: int = 800
    max_seconds: float = 15.0


@dataclass
class WaveReport:
    pool_size: int = 0
    pool_used: int = 0
    fixtures: int = 0
    attempts: int = 0
    combos: int = 0
    eligible: int = 0
    by_stratum: dict[str, int] = field(default_factory=dict)
    stopped_by: str = "quota"
    seconds: float = 0.0


def band_of(odds: Decimal) -> str:
    for name, low, high in BANDS:
        if low <= odds < high:
            return name
    return BANDS[-1][0]


def combo_key(legs: Sequence[PoolLeg]) -> str:
    parts = sorted(f"{x.fixture_id}|{x.market_key}|{x.selection}|{x.line}|{x.odds}" for x in legs)
    return hashlib.sha256((VERSION + "#" + "#".join(parts)).encode()).hexdigest()[:40]


def seed_of(wave: str, stratum: str) -> int:
    return int(hashlib.sha256(f"{VERSION}|{wave}|{stratum}".encode()).hexdigest()[:15], 16)


def dependence_of(legs: Sequence[PoolLeg]) -> tuple[dict[str, object], ...]:
    """What ties the legs together, by pair. Distinct matches between distinct teams are marked ``assumed_independent``: nobody measured it here."""
    out: list[dict[str, object]] = []
    for i, a in enumerate(legs):
        for b in legs[i + 1:]:
            if a.fixture_id == b.fixture_id:
                out.append({"pair": [i + 1, j_no(legs, b)], "kind": "same_match", "markets": sorted({a.market_key, b.market_key})})
            elif {a.home_team_id, a.away_team_id} & {b.home_team_id, b.away_team_id}:
                out.append({"pair": [i + 1, j_no(legs, b)], "kind": "shared_team"})
            elif a.competition_id is not None and a.competition_id == b.competition_id and a.day == b.day:
                out.append({"pair": [i + 1, j_no(legs, b)], "kind": "same_competition_day"})
    if not out:
        out.append({"kind": "assumed_independent"})
    return tuple(out)


def j_no(legs: Sequence[PoolLeg], leg: PoolLeg) -> int:
    for n, x in enumerate(legs, 1):
        if x is leg:
            return n
    raise ValueError("leg not in legs")


def build(legs: Sequence[PoolLeg], *, structure: Structure, stratum: str) -> Combo:
    odds = math.prod((x.odds for x in legs), start=Decimal(1)).quantize(Decimal("0.0001"))
    days = {x.day for x in legs}
    teams: Counter[int] = Counter()
    for x in legs:
        teams.update({x.home_team_id, x.away_team_id})
    dep = dependence_of(legs)
    reasons: list[str] = []
    if structure == "same_match":
        reasons.append("dos_patas_del_mismo_partido")
    if any(d.get("kind") == "shared_team" for d in dep):
        reasons.append("equipo_repetido")
    for x in legs:
        reasons.extend(f"pata:{r}" for r in x.passes_rules())
    reasons = sorted(set(reasons))
    independent = structure == "distinct" and not any(d.get("kind") == "shared_team" for d in dep)
    p_joint = math.prod((x.p_model for x in legs), start=Decimal(1)).quantize(Decimal("0.00000001")) if independent else None
    p_low = None
    if independent and all(x.p_low is not None for x in legs):
        p_low = math.prod((x.p_low for x in legs if x.p_low is not None), start=Decimal(1)).quantize(Decimal("0.00000001"))
    ev = (p_joint * odds - 1).quantize(Decimal("0.000001")) if p_joint is not None else None
    return Combo(key=combo_key(legs), legs=tuple(sorted(legs, key=lambda x: (x.kickoff_at, x.fixture_id, x.market_key, x.selection))),
                 n_legs=len(legs), structure=structure, scope="same_day" if len(days) == 1 else "multiday", band=band_of(odds),
                 combined_odds=odds, p_joint=p_joint, p_joint_low=p_low,
                 p_joint_method="product_independent" if independent else "not_computed", ev=ev, eligible=not reasons,
                 exploratory_reasons=tuple(reasons), dependence=dep, stratum=stratum)


def strata(budget: Budget) -> list[tuple[str, int, Structure, str | None, int, bool]]:
    """(name, n_legs, structure, band or None, quota, only legs that pass every rule) for every stratum of a wave."""
    out: list[tuple[str, int, Structure, str | None, int, bool]] = []
    distinct_total = int(budget.max_combos * (1 - SAME_MATCH_SHARE))
    for kind, only_good, weight in (("d", False, 1 - ELIGIBLE_POOL_SHARE), ("e", True, ELIGIBLE_POOL_SHARE)):
        for n in N_LEGS:
            share = int(distinct_total * weight * LEG_SHARE[n])
            per_band = max(1, share // len(BANDS))
            for name, _, _ in BANDS:
                out.append((f"{kind}{n}:{name}", n, "distinct", name, per_band, only_good))
    same_total = budget.max_combos - distinct_total
    for n, part in ((2, 0.6), (3, 0.4)):
        out.append((f"s{n}:any", n, "same_match", None, max(1, int(same_total * part)), False))
    return out


def generate(pool: Sequence[PoolLeg], *, wave: str, budget: Budget | None = None, clock: Callable[[], float] = time.monotonic) -> tuple[list[Combo], WaveReport]:
    """The combinations of one wave and what the draw did. Deterministic given the pool (as a set), the wave name and the budget; stops at the
    time budget, so a slow machine draws fewer, never different ones for the strata it finished."""
    budget = budget or Budget()
    started = clock()
    report = WaveReport(pool_size=len(pool))
    rows = sorted({x.key: x for x in pool}.values(), key=lambda x: (x.kickoff_at, x.fixture_id, x.market_key, x.selection, x.line))
    if len(rows) > budget.max_pool:
        rng = random.Random(seed_of(wave, "pool"))
        rows = sorted(rng.sample(rows, budget.max_pool), key=lambda x: (x.kickoff_at, x.fixture_id, x.market_key, x.selection, x.line))
    report.pool_used = len(rows)
    report.fixtures = len({x.fixture_id for x in rows})
    seen: set[str] = set()
    out: list[Combo] = []
    by_fixture: dict[int, list[PoolLeg]] = {}
    for x in rows:
        by_fixture.setdefault(x.fixture_id, []).append(x)
    two_leg_fixtures = [f for f, v in by_fixture.items() if len(v) >= 2]
    good_by_fixture: dict[int, list[PoolLeg]] = {}
    for x in rows:
        if not x.passes_rules():
            good_by_fixture.setdefault(x.fixture_id, []).append(x)
    for name, n, structure, band, quota, only_good in strata(budget):
        if clock() - started > budget.max_seconds:
            report.stopped_by = "time"
            break
        rng = random.Random(seed_of(wave, name))
        got = 0
        attempts = 0
        while got < quota and attempts < quota * ATTEMPTS_PER_COMBO:
            attempts += 1
            if structure == "distinct":
                source = good_by_fixture if only_good else by_fixture
                if len(source) < n:
                    break
                fixtures = rng.sample(sorted(source), n)
                legs = [rng.choice(source[f]) for f in fixtures]
            else:
                if not two_leg_fixtures or report.fixtures < n - 1:
                    break
                f0 = rng.choice(two_leg_fixtures)
                legs = rng.sample(by_fixture[f0], 2)
                if n == 3:
                    others = [f for f in sorted(by_fixture) if f != f0]
                    if not others:
                        break
                    legs.append(rng.choice(by_fixture[rng.choice(others)]))
            combo = build(legs, structure=structure, stratum=name)
            if (band is not None and combo.band != band) or combo.key in seen:
                continue
            seen.add(combo.key)
            out.append(combo)
            got += 1
        report.attempts += attempts
        report.by_stratum[name] = got
    report.combos = len(out)
    report.eligible = sum(1 for c in out if c.eligible)
    report.seconds = round(clock() - started, 3)
    return out, report
