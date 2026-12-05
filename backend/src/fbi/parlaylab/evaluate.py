"""The daily evaluation of the parlay laboratory (``parlay-lab-eval-v1``): pure, from settled combinations to indicators with their sample sizes.

Every figure carries ``n`` and, where it is an estimate, a 95 % interval. A group's sample is «suficiente» only with enough settled combinations, independent
clusters and days (``sample_status``, IA-272); otherwise it is ``muestra_insuficiente`` or ``exploratoria`` and is never described as a finding: early observations are not scientific evidence. The hypothetical return is per nominal
unit and does not change any decision (D8). Groups are looked at together, so the report states how many were compared and flags that, with so many,
some will look good by chance (``comparisons``); it ranks nothing and promotes nothing.

For each group:
  generated / settled / pending      counts (settled = a final result for every leg)
  won                                combinations whose every leg won, or that paid (half wins) - ``result`` in won / partial_void with profit > 0
  hit_rate (+ Wilson 95 %)           won / (won + lost), voids left out
  p_joint_mean, n_p                  the mean joint probability the generator gave, over the combinations that have one (``not_computed`` have none)
  optimism_pp                        100 * (p_joint_mean - hit_rate) over those same combinations: what the model said minus what happened
  market_joint_mean, market_optimism_pp  IA-290: the same for the product of the legs' de-vigged market probabilities (the reference a reader
                                     is told), over the combinations that have both; and ``low_joint_mean`` / ``low_optimism_pp`` for the
                                     generator's lower bound. On 5 Dec 2026 (2,585 settled): 2 legs - model 26.0 %, market 18.7 %, lower 12.6 %,
                                     won 16.7 %; 4 legs - 9.1 / 4.9 / 2.4 against 2.6 %. The model's joint probability is optimistic, more
                                     with every leg; the market's much less.
  brier                              mean squared error of p_joint against won / lost, over those combinations
  roi (+ 95 %)                       mean profit per unit over the settled ones (hypothetical), with the normal interval of the mean
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from fbi.parlaylab.patterns import clusters as components

VERSION: Final = "parlay-lab-eval-v1"
MIN_SETTLED: Final = 100
"""Fewer settled combinations than this and a group is only an observation."""
MIN_CLUSTERS_OBSERVATION: Final = 30
MIN_CLUSTERS: Final = 200
MIN_DAYS: Final = 30
"""IA-272 (second audit, C-25): the combinations share selections, so a group is «suficiente» only with ``MIN_SETTLED`` settled combinations AND
``MIN_CLUSTERS`` settled independent clusters (combinations that share a selection are one cluster, ``fbi.parlaylab.patterns.clusters``) AND
``MIN_DAYS`` distinct days with settled combinations - the same ladder as the pre-registered hypotheses (IA-260) and the days of
``parlay-acceptance-v1``. Under ``MIN_CLUSTERS_OBSERVATION`` clusters it is «muestra_insuficiente»; between, «exploratoria». A count of
combinations alone never makes a sample sufficient: 790 settled combinations over 14 clusters and one day are 14 observations, not 790."""
SAMPLE_STATES: Final = ("muestra_insuficiente", "exploratoria", "suficiente")
Z95: Final = 1.96
GROUP_KEYS: Final = ("n_legs", "structure", "scope", "band", "eligible")


def wilson(wins: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    if n <= 0:
        return None
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)


def _mean_ci(values: Sequence[float]) -> tuple[float, tuple[float, float] | None]:
    n = len(values)
    mean = sum(values) / n
    if n < 2:
        return mean, None
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    half = Z95 * math.sqrt(var / n)
    return mean, (mean - half, mean + half)


@dataclass(frozen=True)
class Group:
    key: tuple[tuple[str, Any], ...]
    generated: int
    settled: int
    won: int
    lost: int
    void: int
    hit_rate: float | None
    hit_rate_ci: tuple[float, float] | None
    n_p: int
    p_joint_mean: float | None
    optimism_pp: float | None
    brier: float | None
    roi: float | None
    roi_ci: tuple[float, float] | None
    mean_odds: float | None
    sample: str
    settled_clusters: int | None = None
    days_settled: int | None = None
    market_joint_mean: float | None = None
    market_optimism_pp: float | None = None
    n_market: int = 0
    low_joint_mean: float | None = None
    low_optimism_pp: float | None = None

    def as_json(self) -> dict[str, Any]:
        return {"key": dict(self.key), "generated": self.generated, "settled": self.settled, "pending": self.generated - self.settled, "won": self.won,
                "lost": self.lost, "void": self.void, "hit_rate": self.hit_rate, "hit_rate_ci95": self.hit_rate_ci, "n_with_p_joint": self.n_p,
                "p_joint_mean": self.p_joint_mean, "optimism_pp": self.optimism_pp, "brier": self.brier, "roi_per_unit": self.roi,
                "roi_ci95": self.roi_ci, "mean_combined_odds": self.mean_odds, "sample": self.sample,
                "settled_clusters": self.settled_clusters, "days_settled": self.days_settled,
                "n_with_market_joint": self.n_market, "market_joint_mean": self.market_joint_mean, "market_optimism_pp": self.market_optimism_pp,
                "low_joint_mean": self.low_joint_mean, "low_optimism_pp": self.low_optimism_pp}


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def sample_status(settled: int, settled_clusters: int | None, days: int | None) -> str:
    """The state of a sample (IA-272). Without the clusters or the days (rows that do not carry ``pick_ids`` / ``day``) it can never be «suficiente»."""
    if settled < MIN_SETTLED or settled_clusters is None or settled_clusters < MIN_CLUSTERS_OBSERVATION:
        return "muestra_insuficiente"
    if settled_clusters < MIN_CLUSTERS or days is None or days < MIN_DAYS:
        return "exploratoria"
    return "suficiente"


def effective(done: Sequence[Mapping[str, Any]]) -> tuple[int | None, int | None]:
    """Settled independent clusters and distinct days of the settled rows; ``None`` when the rows do not carry them."""
    if not done:
        return 0, 0
    clusters = len(set(components(done).values())) if all("pick_ids" in r and "id" in r for r in done) else None
    days = len({r["day"] for r in done}) if all(r.get("day") is not None for r in done) else None
    return clusters, days


def group(rows: Sequence[Mapping[str, Any]], key: tuple[tuple[str, Any], ...]) -> Group:
    """``rows``: one mapping per combination with ``result`` (None while pending), ``profit_units``, ``p_joint`` (None when not computed) and
    ``combined_odds``."""
    done = [r for r in rows if r.get("result") is not None]
    won = sum(1 for r in done if r["result"] in ("won", "partial_void") and float(r["profit_units"]) > 0)
    lost = sum(1 for r in done if r["result"] == "lost")
    void = len(done) - won - lost
    decided = won + lost
    hit = won / decided if decided else None
    with_p = [r for r in done if r.get("p_joint") is not None and r["result"] in ("won", "lost", "partial_void")]
    n_p = len(with_p)
    p_mean = sum(float(r["p_joint"]) for r in with_p) / n_p if n_p else None
    hit_p = sum(1 for r in with_p if float(r["profit_units"]) > 0) / n_p if n_p else None
    brier = sum((float(r["p_joint"]) - (1.0 if float(r["profit_units"]) > 0 else 0.0)) ** 2 for r in with_p) / n_p if n_p else None
    roi, roi_ci = _mean_ci([float(r["profit_units"]) for r in done]) if done else (None, None)
    odds = [float(r["combined_odds"]) for r in rows if r.get("combined_odds") is not None]
    n_clusters, n_days = effective(done)
    market_mean, market_opt, n_market = _reference(with_p, "p_market_joint")
    low_mean, low_opt, _ = _reference(with_p, "p_joint_low")
    return Group(key=key, generated=len(rows), settled=len(done), won=won, lost=lost, void=void, hit_rate=_r(hit),
                 hit_rate_ci=wilson(won, decided), n_p=n_p, p_joint_mean=_r(p_mean),
                 optimism_pp=None if p_mean is None or hit_p is None else round(100 * (p_mean - hit_p), 2), brier=_r(brier),
                 roi=_r(roi), roi_ci=None if roi_ci is None else (round(roi_ci[0], 4), round(roi_ci[1], 4)),
                 mean_odds=_r(sum(odds) / len(odds) if odds else None, 2),
                 sample=sample_status(len(done), n_clusters, n_days), settled_clusters=n_clusters, days_settled=n_days,
                 market_joint_mean=market_mean, market_optimism_pp=market_opt, n_market=n_market, low_joint_mean=low_mean,
                 low_optimism_pp=low_opt)


def _reference(rows: Sequence[Mapping[str, Any]], key: str) -> tuple[float | None, float | None, int]:
    """IA-290: the mean of a reference joint probability and what it says minus what happened, over the rows that have it."""
    have = [r for r in rows if r.get(key) is not None]
    if not have:
        return None, None, 0
    mean = sum(float(r[key]) for r in have) / len(have)
    hit = sum(1 for r in have if float(r["profit_units"]) > 0) / len(have)
    return _r(mean), round(100 * (mean - hit), 2), len(have)


def minimums() -> dict[str, int]:
    return {"settled": MIN_SETTLED, "clusters_observation": MIN_CLUSTERS_OBSERVATION, "clusters": MIN_CLUSTERS, "days": MIN_DAYS}


def summarize(rows: Iterable[Mapping[str, Any]], by: Sequence[str] = GROUP_KEYS) -> dict[str, Any]:
    """The overall figures and one group per combination of the ``by`` keys, with how many groups were compared."""
    rows = list(rows)
    buckets: dict[tuple[tuple[str, Any], ...], list[Mapping[str, Any]]] = {}
    for r in rows:
        buckets.setdefault(tuple((k, r.get(k)) for k in by), []).append(r)
    groups = sorted((group(v, k) for k, v in buckets.items()), key=lambda g: tuple(str(x[1]) for x in g.key))
    return {"version": VERSION, "min_settled": MIN_SETTLED, "minimums": minimums(), "overall": group(rows, (("all", True),)).as_json(),
            "groups": [g.as_json() for g in groups], "comparisons": len(groups),
            "caution": ("Con muchos grupos comparados algunos parecerán buenos por azar: un grupo con muestra insuficiente es solo una observación, "
                        "y ninguno se promueve ni se publica desde este informe.")}
