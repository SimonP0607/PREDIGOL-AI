"""Pre-registered hypotheses of the parlay laboratory and their prospective evaluation (``parlay-lab-patterns-v1``): pure, no fbi import.

WHY THIS EXISTS. The laboratory draws hundreds of combinations a day from the same few dozen matches, so what it finds can be luck, or the same
result counted many times. Looking at the settled combinations and describing the group that happened to do best is not research: with enough groups
one always looks good. The scientific ladder of the plan is therefore enforced by the code:

  1. observation          a figure on a small sample: not even a hypothesis;
  2. hypothesis           written BEFORE its data exists (a row of ``ai.parlay_lab_hypotheses``, append-only, with the group, the baseline, the
                          metric and the expected direction): the registration moment is stored and only combinations known AFTER it count;
  3. prospective test     the comparison of the group against its baseline on those combinations only;
  4. enough sample        the unit of the sample is the CLUSTER, not the combination: two combinations that share a selection are the same bet
                          looked at twice, so the clusters are the connected components of the combinations over their shared selections;
  5. promote or discard   NEVER done here: even a hypothesis that passes everything is reported as ``sustentada`` and goes to the owner.

WHAT THE FIGURES ARE. For each settled combination a value (``hit_rate``: 1 if it paid, 0 if not; ``optimism``: its joint probability minus that;
``roi``: its hypothetical profit per nominal unit). The difference of the means of the group and of its baseline is estimated with a bootstrap that
resamples whole clusters (seeded: the same data gives the same answer), with a two-sided p-value and a 95 % interval. The p-values of all the
hypotheses evaluated together are adjusted (Benjamini-Hochberg) because looking at many at once makes some look good by chance.

THE RUNG. ``registrada`` (nothing settled yet) < ``observacion`` (fewer than ``MIN_CLUSTERS_OBSERVATION`` clusters per side) < ``exploratoria``
(more, but fewer than ``MIN_CLUSTERS_TEST`` or days than ``MIN_DAYS``) < ``sustentada`` / ``no_sustentada`` (enough clusters and days: the adjusted
p-value under ``ALPHA`` and the interval away from zero, or not). ``sustentada`` is a statement about this sample; it changes nothing by itself.
"""

from __future__ import annotations

import random
import zlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

VERSION: Final = "parlay-lab-patterns-v1"
METRICS: Final = ("hit_rate", "optimism", "roi")
DIRECTIONS: Final = ("greater", "less", "different")
MIN_CLUSTERS_OBSERVATION: Final = 30
"""Fewer independent clusters than this on a side and the comparison is only an observation."""
MIN_CLUSTERS_TEST: Final = 200
"""Independent clusters needed on each side before a comparison can be called sustained or not."""
MIN_DAYS: Final = 28
"""Distinct days of settled prospective data needed (a month): a few good days are not a finding."""
ALPHA: Final = 0.05
BOOTSTRAP: Final = 1000
SEED: Final = 20261202
DECIDED: Final = ("won", "lost", "partial_void")


@dataclass(frozen=True)
class Hypothesis:
    key: str
    title: str
    statement: str
    metric: str
    group: Mapping[str, Any]
    baseline: Mapping[str, Any]
    direction: str
    registered_at: datetime

    def definition(self) -> dict[str, Any]:
        return {"key": self.key, "metric": self.metric, "group": dict(self.group), "baseline": dict(self.baseline), "direction": self.direction}


def matches(row: Mapping[str, Any], flt: Mapping[str, Any]) -> bool:
    """Is the combination inside the filter? Keys: any column of the row (equality), ``<column>_gte`` / ``<column>_lte``, ``has_market`` (one of its
    selections is in that market) and ``lacks_market``. An empty filter matches everything."""
    for k, want in flt.items():
        if k == "has_market":
            if want not in (row.get("markets") or ()):
                return False
        elif k == "lacks_market":
            if want in (row.get("markets") or ()):
                return False
        elif k.endswith("_gte"):
            v = row.get(k[:-4])
            if v is None or v < want:
                return False
        elif k.endswith("_lte"):
            v = row.get(k[:-4])
            if v is None or v > want:
                return False
        elif row.get(k) != want:
            return False
    return True


def value(row: Mapping[str, Any], metric: str) -> float | None:
    """The value of one SETTLED combination for the metric, or ``None`` when it does not count (pending, void, or no joint probability)."""
    if row.get("result") not in DECIDED or row.get("profit_units") is None:
        return None
    profit = float(row["profit_units"])
    hit = 1.0 if profit > 0 else 0.0
    if metric == "hit_rate":
        return hit
    if metric == "roi":
        return profit
    if metric == "optimism":
        return None if row.get("p_joint") is None else float(row["p_joint"]) - hit
    raise ValueError(f"unknown metric {metric!r}")


def clusters(rows: Sequence[Mapping[str, Any]]) -> dict[int, int]:
    """Connected components of the combinations over their shared selections (``pick_ids``): ``{combination id: cluster number}``. Two combinations
    that share one selection are one cluster: their results are not independent."""
    parent: dict[int, int] = {}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    owner: dict[int, int] = {}
    ids = [int(r["id"]) for r in rows]
    for i in ids:
        parent[i] = i
    for r in rows:
        i = int(r["id"])
        for pick in r.get("pick_ids") or ():
            if pick in owner:
                a, b = find(i), find(owner[pick])
                if a != b:
                    parent[a] = b
            else:
                owner[pick] = i
    roots: dict[int, int] = {}
    return {i: roots.setdefault(find(i), len(roots)) for i in ids}


def benjamini_hochberg(p_values: Sequence[float | None]) -> list[float | None]:
    """The adjusted p-values (q) of the ones that have a p; ``None`` stays ``None``."""
    idx = sorted((i for i, p in enumerate(p_values) if p is not None), key=lambda i: float(p_values[i]))  # type: ignore[arg-type]
    m = len(idx)
    out: list[float | None] = [None] * len(p_values)
    running = 1.0
    for rank in range(m, 0, -1):
        i = idx[rank - 1]
        running = min(running, float(p_values[i]) * m / rank)  # type: ignore[arg-type]
        out[i] = round(min(1.0, running), 4)
    return out


def _r(x: float | None, nd: int = 4) -> float | None:
    return None if x is None else round(x, nd)


def evaluate(h: Hypothesis, rows: Iterable[Mapping[str, Any]], *, rng_seed: int = SEED) -> dict[str, Any]:
    """The prospective comparison of one hypothesis (without the multiple-comparison adjustment, which needs all of them: ``evaluate_all``)."""
    prospective = [r for r in rows if r.get("known_at") is not None and r["known_at"] >= h.registered_at]
    base = {"key": h.key, "title": h.title, "statement": h.statement, "metric": h.metric, "direction": h.direction, "group_filter": dict(h.group),
            "baseline_filter": dict(h.baseline), "registered_at": h.registered_at.isoformat(), "version": VERSION}
    in_g = [r for r in prospective if matches(r, h.group)]
    in_b = [r for r in prospective if matches(r, h.baseline) and not matches(r, h.group)]
    vals: dict[int, float] = {}
    for r in in_g + in_b:
        v = value(r, h.metric)
        if v is not None:
            vals[int(r["id"])] = v
    g_ids = {int(r["id"]) for r in in_g if int(r["id"]) in vals}
    b_ids = {int(r["id"]) for r in in_b if int(r["id"]) in vals}
    comp = clusters([r for r in in_g + in_b if int(r["id"]) in vals])
    per_cluster: dict[int, list[float]] = {}  # cluster -> [sum_g, n_g, sum_b, n_b]
    for i, v in vals.items():
        acc = per_cluster.setdefault(comp[i], [0.0, 0.0, 0.0, 0.0])
        if i in g_ids:
            acc[0] += v
            acc[1] += 1
        else:
            acc[2] += v
            acc[3] += 1
    clusters_g = sum(1 for a in per_cluster.values() if a[1] > 0)
    clusters_b = sum(1 for a in per_cluster.values() if a[3] > 0)
    days = len({r.get("day") for r in in_g + in_b if int(r["id"]) in vals and r.get("day") is not None})
    n_g, n_b = len(g_ids), len(b_ids)
    out: dict[str, Any] = {**base, "n_group": n_g, "n_baseline": n_b, "clusters_group": clusters_g, "clusters_baseline": clusters_b, "days": days,
                           "mean_group": None, "mean_baseline": None, "difference": None, "ci95": None, "p_value": None, "q_value": None,
                           "direction_observed": None, "matches_expected_direction": None}
    if n_g == 0 or n_b == 0:
        out["rung"] = "registrada" if not vals else "observacion"
        out["reason"] = "sin_combinaciones_liquidadas_posteriores_al_registro" if not vals else "falta_un_lado_de_la_comparacion"
        return out
    sg, sb = sum(a[0] for a in per_cluster.values()), sum(a[2] for a in per_cluster.values())
    mean_g, mean_b = sg / n_g, sb / n_b
    diff = mean_g - mean_b
    out.update(mean_group=_r(mean_g), mean_baseline=_r(mean_b), difference=_r(diff))
    out["direction_observed"] = "greater" if diff > 0 else "less" if diff < 0 else "equal"
    out["matches_expected_direction"] = True if h.direction == "different" and diff != 0 else (out["direction_observed"] == h.direction)
    cl = list(per_cluster.values())
    rng = random.Random(rng_seed + zlib.crc32(h.key.encode()))
    diffs: list[float] = []
    for _ in range(BOOTSTRAP):
        a0 = a1 = b0 = b1 = 0.0
        for _j in range(len(cl)):
            c = cl[rng.randrange(len(cl))]
            a0 += c[0]
            a1 += c[1]
            b0 += c[2]
            b1 += c[3]
        if a1 > 0 and b1 > 0:
            diffs.append(a0 / a1 - b0 / b1)
    if len(diffs) >= BOOTSTRAP // 2:
        diffs.sort()
        lo, hi = diffs[int(0.025 * len(diffs))], diffs[min(len(diffs) - 1, int(0.975 * len(diffs)))]
        below, above = sum(1 for d in diffs if d <= 0), sum(1 for d in diffs if d >= 0)
        p = min(1.0, 2 * (min(below, above) + 1) / (len(diffs) + 1))
        out.update(ci95=(_r(lo), _r(hi)), p_value=_r(p))
    few = min(clusters_g, clusters_b)
    if few < MIN_CLUSTERS_OBSERVATION:
        out["rung"], out["reason"] = "observacion", "menos_de_30_grupos_independientes_en_un_lado"
    elif few < MIN_CLUSTERS_TEST or days < MIN_DAYS:
        out["rung"], out["reason"] = "exploratoria", "muestra_o_dias_insuficientes_para_decidir"
    else:
        out["rung"], out["reason"] = "pendiente_de_ajuste", "muestra_suficiente"
    return out


def evaluate_all(hypotheses: Sequence[Hypothesis], rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """All of them, with the adjusted p-values over the ones that have enough sample to be decided, and the final rung of those."""
    results = [evaluate(h, rows) for h in hypotheses]
    qs = benjamini_hochberg([r["p_value"] if r["rung"] == "pendiente_de_ajuste" else None for r in results])
    for r, q in zip(results, qs, strict=True):
        if r["rung"] != "pendiente_de_ajuste":
            continue
        r["q_value"] = q
        ci = r["ci95"]
        clear = ci is not None and (ci[0] > 0 or ci[1] < 0)
        r["rung"] = "sustentada" if q is not None and q < ALPHA and clear and r["matches_expected_direction"] else "no_sustentada"
        r["reason"] = "supera_el_ajuste_por_comparaciones_multiples" if r["rung"] == "sustentada" else "no_supera_el_ajuste_o_el_intervalo_toca_cero"
    counts: dict[str, int] = {}
    for r in results:
        counts[r["rung"]] = counts.get(r["rung"], 0) + 1
    return {"version": VERSION, "hypotheses": results, "by_rung": counts, "compared": len(results),
            "thresholds": {"clusters_observation": MIN_CLUSTERS_OBSERVATION, "clusters_test": MIN_CLUSTERS_TEST, "days": MIN_DAYS, "alpha": ALPHA,
                           "bootstrap": BOOTSTRAP, "adjustment": "benjamini_hochberg"},
            "caution": ("Solo cuentan las combinaciones conocidas después del registro de cada hipótesis. La unidad de la muestra es el grupo de "
                        "combinaciones que comparten selecciones, no la combinación. «Sustentada» describe esta muestra; no cambia ningún modelo, "
                        "ninguna decisión ni ningún producto: lo decide el dueño.")}


__all__ = ["ALPHA", "BOOTSTRAP", "DECIDED", "DIRECTIONS", "METRICS", "MIN_CLUSTERS_OBSERVATION", "MIN_CLUSTERS_TEST", "MIN_DAYS", "SEED", "VERSION",
           "Hypothesis", "benjamini_hochberg", "clusters", "evaluate", "evaluate_all", "matches", "value"]
