"""E0: where did the shadow picks' returns come from? Price, edge or luck.

Every settled shadow pick is set against the market's own view of it just before kick-off:
the de-vigged consensus (Shin) for the same selection and line, the last one captured before
the match. With the price the pick took (o), its push probability (u) and that closing
probability (p, conditional on the bet settling):

    claimed EV        = the model's own EV when the pick was made
    EV at the pick    = q (1 - u) o + u - 1     q the market's fair probability THEN (stored on
                                                the pick): the price paid against the market
    EV at the close   = p (1 - u) o + u - 1     what the bet was worth by the market's last view
    movement          = EV at the close - EV at the pick: did the market move to the pick
                        (an informed bet) or away from it?
    luck              = realised return - EV at the close

so that realised = EV at the pick + movement + luck. A realised return well below zero with
an EV at the close near zero is bad luck; with the EV at the close itself well below zero,
the picks were bets the market priced correctly and the model did not - adverse selection,
the "finding value on longshots" pattern (``docs/research/MODEL_RESEARCH_V2_2026.md``
section 2). Standard errors are of the mean per pick (flat one-unit stakes) and CLUSTERED
BY MATCH: several picks on one match (its handicap lines, its totals) win and lose
together, and treating them as independent would shrink the error bars.

Luck gets a second error, the one that answers "could this be luck?": the spread realised
returns WOULD have if the closing prices were exactly right - per pick the variance of its
return under p, summed per match as if its picks were perfectly correlated (an upper bound:
covariances never exceed the product of the deviations). Unlike the empirical error it does
not collapse to zero on a small group whose picks happened to share a result (twelve
longshots, all lost). Quarter lines (half wins, half losses) are treated as whole ones there:
an approximation of their spread, not of their returns.

"The close" is the last consensus WE captured before kick-off, not necessarily the market's
final price (the report gives how long before kick-off it was, as a median).

Read only. No threshold is changed here: this is a diagnosis of the inputs, not a fix.

IA-367 (13-dic-2026): MEMORY. The daily monitor read every settled pick at once (568.495 on 13-dic-2026) and each group kept one
entry per pick and per measure - about 2,2 GiB a run, the worker's daily peak against its 3 GiB limit. The rows are now read in
batches through a server-side cursor, and each group keeps running sums per match (``Clustered``, ``PerMatch``): its memory grows
with the matches, not with the picks. The figures are the same: the clustered error is the same sum of each match's deviations
(its sum minus its count times the mean), up to rounding in the last digits.
"""

from __future__ import annotations

import math
from array import array
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from fbi.catalog.segments import CompetitionFacts, segment_of
from fbi.market import closing_value

ODDS_BUCKETS: tuple[tuple[float, float], ...] = ((1.0, 1.6), (1.6, 2.2), (2.2, 3.0), (3.0, 5.0), (5.0, math.inf))

AUDIT_SQL = """
WITH settled AS (
    SELECT p.id, p.fixture_id, p.market_key, p.selection, p.line, p.market_odds, p.p_calibrated, p.p_push, p.ev,
           p.p_market_fair, p.created_at, r.result_status, r.profit_units, f.kickoff_at, c.name AS competition,
           c.competition_type, c.entity_scope, c.tier, m.name AS model
      FROM picks.picks p
      JOIN picks.pick_results r ON r.pick_id = p.id AND r.result_status <> 'pending'
      JOIN core.fixtures f ON f.id = p.fixture_id
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
      JOIN models.model_versions v ON v.id = p.model_version_id
      JOIN models.model_registry m ON m.id = v.model_id
     WHERE r.profit_units IS NOT NULL
), close AS (
    SELECT DISTINCT ON (s.id) s.id, mc.p_fair AS p_close, mc.as_of AS close_at, mc.n_bookmakers
      FROM settled s
      JOIN market.market_consensus mc ON mc.fixture_id = s.fixture_id AND mc.market_key = s.market_key
                                     AND mc.selection = s.selection AND mc.line = s.line
     WHERE mc.devig_method = 'shin' AND mc.as_of < s.kickoff_at
     ORDER BY s.id, mc.as_of DESC
)
SELECT s.*, c.p_close, c.close_at, c.n_bookmakers FROM settled s LEFT JOIN close c ON c.id = s.id ORDER BY s.id
"""


@dataclass(frozen=True, slots=True)
class AuditedPick:
    pick_id: int
    fixture_id: int
    market_key: str
    model: str
    segment: str
    odds: float
    push: float
    profit: float
    claimed_ev: float
    ev_pick: float | None
    ev_close: float | None
    var_close: float | None
    """The variance of this pick's return if the closing probability were the truth."""
    clv: float | None
    minutes_before: float | None


Obs = list[tuple[int, float]]
"""(cluster - the fixture id, value)."""


def mean_se(xs: Obs) -> tuple[float | None, float | None]:
    """The mean and its standard error, clustered: the variance of the mean is the sum over
    clusters of their summed deviations squared, over n squared, with the small-sample
    correction C / (C - 1). With one observation per cluster it is the ordinary error."""
    if not xs:
        return None, None
    n = len(xs)
    mean = sum(v for _, v in xs) / n
    clusters: dict[int, float] = defaultdict(float)
    for c, v in xs:
        clusters[c] += v - mean
    k = len(clusters)
    if k < 2:
        return mean, None
    var = sum(d * d for d in clusters.values()) / (n * n) * k / (k - 1)
    return mean, math.sqrt(var)


def null_se(sds: list[tuple[int, float]]) -> float | None:
    """The standard error of a mean return if the closing prices were right: per match the
    picks' standard deviations ADDED (perfect correlation, the upper bound), the matches
    independent."""
    if not sds:
        return None
    per_match: dict[int, float] = defaultdict(float)
    for c, sd in sds:
        per_match[c] += sd
    return math.sqrt(sum(v * v for v in per_match.values())) / len(sds)


@dataclass
class Clustered:
    """IA-367: what ``mean_se`` needs, kept as running sums - the number of observations, their sum and, per cluster (match), the
    sum and the count of its observations. A cluster's summed deviation from the mean is its sum minus its count times the mean."""

    n: int = 0
    total: float = 0.0
    by: dict[int, list[float]] = field(default_factory=dict)

    def add(self, cluster: int, value: float) -> None:
        self.n += 1
        self.total += value
        c = self.by.get(cluster)
        if c is None:
            self.by[cluster] = [value, 1.0]
        else:
            c[0] += value
            c[1] += 1.0

    def __len__(self) -> int:
        return self.n

    def mean_se(self) -> tuple[float | None, float | None]:
        """``mean_se`` of the same observations."""
        if not self.n:
            return None, None
        mean = self.total / self.n
        k = len(self.by)
        if k < 2:
            return mean, None
        var = sum((s - m * mean) ** 2 for s, m in self.by.values()) / (self.n * self.n) * k / (k - 1)
        return mean, math.sqrt(var)


@dataclass
class PerMatch:
    """IA-367: what ``null_se`` needs - the number of observations and, per match, the sum of its picks' standard deviations."""

    n: int = 0
    by: dict[int, float] = field(default_factory=lambda: defaultdict(float))

    def add(self, cluster: int, sd: float) -> None:
        self.n += 1
        self.by[cluster] += sd

    def null_se(self) -> float | None:
        """``null_se`` of the same observations."""
        if not self.n:
            return None
        return math.sqrt(sum(v * v for v in self.by.values())) / self.n


@dataclass
class Group:
    """One group of the audit (all picks, an odds band, a market, a segment, a model). IA-367: running sums per match, not one
    entry per pick (see the module's docstring)."""

    n: int = 0
    profits: Clustered = field(default_factory=Clustered)
    odds_total: float = 0.0
    claimed: Clustered = field(default_factory=Clustered)
    ev_pick: Clustered = field(default_factory=Clustered)
    ev_close: Clustered = field(default_factory=Clustered)
    movement: Clustered = field(default_factory=Clustered)
    luck: Clustered = field(default_factory=Clustered)
    sd_close: PerMatch = field(default_factory=PerMatch)
    clv: Clustered = field(default_factory=Clustered)
    fixtures: set[int] = field(default_factory=set)

    def add(self, p: AuditedPick) -> None:
        self.n += 1
        self.fixtures.add(p.fixture_id)
        self.profits.add(p.fixture_id, p.profit)
        self.odds_total += p.odds
        self.claimed.add(p.fixture_id, p.claimed_ev)
        if p.ev_pick is not None:
            self.ev_pick.add(p.fixture_id, p.ev_pick)
        if p.ev_close is not None:
            self.ev_close.add(p.fixture_id, p.ev_close)
            self.luck.add(p.fixture_id, p.profit - p.ev_close)
            if p.ev_pick is not None:
                self.movement.add(p.fixture_id, p.ev_close - p.ev_pick)
        if p.var_close is not None:
            self.sd_close.add(p.fixture_id, math.sqrt(max(p.var_close, 0.0)))
        if p.clv is not None:
            self.clv.add(p.fixture_id, p.clv)

    def summary(self) -> dict[str, Any]:
        roi, roi_se = self.profits.mean_se()
        evp, evp_se = self.ev_pick.mean_se()
        evc, evc_se = self.ev_close.mean_se()
        mov, mov_se = self.movement.mean_se()
        luck, luck_se = self.luck.mean_se()
        luck_null = self.sd_close.null_se()
        clv, clv_se = self.clv.mean_se()
        claimed, _ = self.claimed.mean_se()
        return {"n": self.n, "fixtures": len(self.fixtures),
                "mean_odds": None if not self.n else round(self.odds_total / self.n, 3),
                "profit_units": round(self.profits.total, 2), "roi": roi, "roi_se": roi_se,
                "claimed_ev": claimed, "n_with_pick_price": len(self.ev_pick), "ev_at_pick": evp,
                "ev_at_pick_se": evp_se, "n_with_close": len(self.ev_close), "ev_at_close": evc,
                "ev_at_close_se": evc_se, "movement": mov, "movement_se": mov_se, "luck": luck, "luck_se": luck_se,
                "luck_se_if_close_right": luck_null,
                "luck_z": None if luck is None or not luck_null else luck / luck_null,
                "clv": clv, "clv_se": clv_se}


def bucket_of(odds: float) -> str:
    for lo, hi in ODDS_BUCKETS:
        if lo <= odds < hi:
            return f"{lo:.1f}-{hi:.1f}" if math.isfinite(hi) else f"{lo:.1f}+"
    return "other"


def audited(rows: list[dict[str, Any]]) -> list[AuditedPick]:
    out = []
    for r in rows:
        o = float(r["market_odds"])
        u = float(r["p_push"] or 0)
        p_close = None if r["p_close"] is None else float(r["p_close"])
        p_pick = None if r["p_market_fair"] is None else float(r["p_market_fair"])
        ev_close = None if p_close is None else p_close * (1 - u) * o + u - 1
        ev_pick = None if p_pick is None else p_pick * (1 - u) * o + u - 1
        var_close = (None if p_close is None or ev_close is None else
                     p_close * (1 - u) * (o - 1) ** 2 + (1 - p_close) * (1 - u) - ev_close ** 2)
        clv = None if p_close is None else closing_value.clv(o, p_close)
        minutes = None if r["close_at"] is None else (r["kickoff_at"] - r["close_at"]).total_seconds() / 60
        seg = segment_of(CompetitionFacts(str(r["competition"]), r["competition_type"], r["entity_scope"],
                                          None if r["tier"] is None else int(r["tier"]))).value
        out.append(AuditedPick(int(r["id"]), int(r["fixture_id"]), str(r["market_key"]), str(r["model"]), seg, o,
                               u, float(r["profit_units"]), float(r["ev"]), ev_pick, ev_close, var_close, clv,
                               minutes))
    return out


@dataclass
class AuditResult:
    at: datetime
    picks: list[AuditedPick]
    """IA-367: empty from the daily audit (``audit_picks``), which no longer keeps the picks; the figures below are what it gives."""
    overall: dict[str, Any]
    by_odds: dict[str, dict[str, Any]]
    by_market: dict[str, dict[str, Any]]
    by_segment: dict[str, dict[str, Any]]
    by_model: dict[str, dict[str, Any]]
    median_minutes_before: float | None

    def as_json(self) -> dict[str, Any]:
        return {"at": self.at.isoformat(), "overall": self.overall, "by_odds": self.by_odds,
                "by_market": self.by_market, "by_segment": self.by_segment, "by_model": self.by_model,
                "median_close_minutes_before_kickoff": self.median_minutes_before,
                "method": "EV at the pick / at the close = q*(1-push)*odds + push - 1 with q the Shin consensus "
                          "stored on the pick / the last one captured before kick-off; movement = EV at the close - "
                          "EV at the pick; luck = realised - EV at the close; SE of the mean per pick, clustered by "
                          "match; luck_se_if_close_right = the spread of luck if the closing prices were right "
                          "(picks on one match perfectly correlated, an upper bound)"}


BATCH: int = 5_000
"""IA-367: the settled picks read at a time (a server-side cursor): what one batch costs in memory, not the whole table."""


def audit_picks(conn: psycopg.Connection[Any], *, at: datetime) -> AuditResult:
    """The audit of every settled shadow pick (see the module's docstring). IA-367: read in batches and summed per match."""
    overall = Group()
    groups: dict[str, dict[str, Group]] = {k: defaultdict(Group) for k in ("odds", "market", "segment", "model")}
    minutes = array("d")
    # a server-side cursor lives in a transaction: a block of its own (a savepoint inside the caller's), whatever the connection's mode
    with conn.transaction(), conn.cursor(name="pick_audit", row_factory=dict_row) as cur:
        cur.itersize = BATCH
        cur.execute(AUDIT_SQL)
        while rows := cur.fetchmany(BATCH):
            for p in audited(rows):
                overall.add(p)
                groups["odds"][bucket_of(p.odds)].add(p)
                groups["market"][p.market_key].add(p)
                groups["segment"][p.segment].add(p)
                groups["model"][p.model].add(p)
                if p.minutes_before is not None:
                    minutes.append(p.minutes_before)
    ordered = sorted(minutes)
    median = ordered[len(ordered) // 2] if ordered else None
    order = [bucket_of((lo + min(hi, lo + 1)) / 2) for lo, hi in ODDS_BUCKETS]
    return AuditResult(
        at, [], overall.summary(),
        {k: groups["odds"][k].summary() for k in order if k in groups["odds"]},
        {k: g.summary() for k, g in sorted(groups["market"].items())},
        {k: g.summary() for k, g in sorted(groups["segment"].items())},
        {k: g.summary() for k, g in sorted(groups["model"].items())}, median)
