"""Do the past meetings of two teams say anything of a count that the statistics of each do not (IA-580)? Learnt and judged on matches already played.

    python -m scripts.ia_family_pairs MEASURE --history CSV --walks DIR [--no-write]

LAB, on a computer with the histories exported by ``scripts.families export`` and the walk-forwards of ``scripts.ia_reader_lines walk``; nothing here reads
a database. For every match of the walk, said before it was played with the level of the week and of its competition on, it takes the ``excess`` of the
pair as it was known at the start of that week (``fbi.familylevel.pairs.Meetings``) and prints:

* the slope: how much of that excess comes back, over what was said, in all the matches and by the number of meetings;
* the gain looking ahead: the slope learnt on the matches before each month, tried on the month - the log loss of the total and of each side.

It leaves ``pairs_<MEASURE>.json`` beside the walk ({match: excess}): ``scripts.ia_reader_lines measure`` states the count with it, as production does.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Final

import numpy as np
from numpy.typing import NDArray

from fbi.families import forecast, variants
from fbi.families.fit import NO_DISPERSION, Match, prediction
from fbi.familylevel import pairs
from scripts import ia_reader_lines as board

Array = NDArray[np.float64]
MONTH, LATE = 30, 270
"""Days of a block of the test looking ahead, and how many of the last days are judged: the ones before teach the first of them."""
BY_MEETINGS: Final = ((1, 99), (1, 2), (3, 5), (6, 99))


def history(path: Path) -> dict[int, list[Match]]:
    out: dict[int, list[Match]] = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out[int(r["competition_id"])].append(Match(int(r["fixture_id"]), datetime.fromisoformat(r["kickoff_at"]), int(r["home_id"]), int(r["away_id"]),
                                                       int(r["home"]), int(r["away"])))
    return out


def excesses(walk: board.Walk, played: dict[int, list[Match]]) -> tuple[dict[int, float], dict[int, int]]:
    """{match: the excess of its pair}, and how many meetings say it, as known at the start of the week of each."""
    teams = {m.fixture_id: (m.home_id, m.away_id) for ms in played.values() for m in ms}
    excess: dict[int, float] = {}
    meetings: dict[int, int] = {}
    at, known = None, None
    for r in sorted(walk.rows, key=lambda r: r.kickoff_at):
        if r.fixture_id not in teams:
            continue
        block = variants.block_start(r.kickoff_at, walk.window)
        if block != at or known is None:
            at, since = block, block - pairs.HISTORY
            known = pairs.Meetings({c: [m for m in ms if since <= m.kickoff_at < block] for c, ms in played.items()}, at=block)
        excess[r.fixture_id], meetings[r.fixture_id] = known.excess(*teams[r.fixture_id])
    return excess, meetings


def slope(x: Array, y: Array) -> tuple[float, float]:
    """The regression of ``y`` on ``x`` and its error, whatever the variance of each match."""
    x, y = x - x.mean(), y - y.mean()
    b = float((x * y).sum() / (x * x).sum())
    return b, math.sqrt(float(((x * (y - b * x)) ** 2).sum())) / float((x * x).sum())


def report(walk: board.Walk, excess: dict[int, float], meetings: dict[int, int]) -> list[str]:
    rows = [r for r in walk.rows if walk.inside(r) and r.fixture_id in excess]
    x, n = np.array([excess[r.fixture_id] for r in rows]), np.array([meetings[r.fixture_id] for r in rows])
    home, away = np.array([r.mu_home for r in rows]), np.array([r.mu_away for r in rows])
    seen_home, seen_away = np.array([float(r.y_home) for r in rows]), np.array([float(r.y_away) for r in rows])
    missed = seen_home + seen_away - home - away
    ago = np.array([walk.ago(r) for r in rows])
    out = [f"{walk.measure}: {len(rows)} matches, {int((n > 0).sum())} with past meetings, {n.mean():.1f} of them on average"]
    for low, high in BY_MEETINGS:
        k = (n >= low) & (n <= high)
        b, error = slope(x[k], missed[k])
        out.append(f"  {low} to {high} meetings: {int(k.sum())} matches, slope {b:+.3f} (error {error:.3f}, {b / error:+.1f} of them)")
    factor = np.ones(len(rows))
    for before in range(LATE, 0, -MONTH):
        block, known = (ago < before) & (ago >= before - MONTH), (ago >= before) & (n > 0)
        b = float((x[known] * missed[known]).sum() / (x[known] ** 2).sum())
        factor[block] = np.clip(1 + b * x[block] / (home + away)[block], *pairs.LIMITS)
    spec = board.spec_of(walk.measure)
    spread = variants.spread_at(walk.levelled, at=walk.window.end, days=forecast.DISPERSION_DAYS, minimum=forecast.MIN_DISPERSION_MATCHES)
    dispersion = spread.dispersion if spec.over_dispersed and spread is not None else NO_DISPERSION
    total, sides = [], []
    for i in np.flatnonzero((ago < LATE) & (n > 0)):
        was, now = prediction(home[i], away[i], dispersion), prediction(home[i] * factor[i], away[i] * factor[i], dispersion)
        h, a = int(seen_home[i]), int(seen_away[i])
        total.append(math.log(now.pmf_total[h + a] / was.pmf_total[h + a]))
        sides.append(math.log(now.pmf_home[h] / was.pmf_home[h]) + math.log(now.pmf_away[a] / was.pmf_away[a]))
    for name, d in (("the total", np.array(total)), ("each side", np.array(sides))):
        out.append(f"  looking ahead, {d.size} matches: {name} {1000 * d.mean():+.2f} thousandths a match (error {1000 * d.std() / math.sqrt(d.size):.2f})")
    used = pairs.SLOPE.get(walk.measure, 0.0)
    every = np.clip(1 + used * x / (home + away), *pairs.LIMITS)
    low, high = np.quantile(every, [0.005, 0.995])
    out.append(f"  with the slope in use, {used:+.2f}: between x{every.min():.3f} and x{every.max():.3f}, 99 of 100 between x{low:.3f} and x{high:.3f}, x{every.mean():.4f} on average")
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_family_pairs", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("measure")
    ap.add_argument("--history", type=Path, required=True, help="the CSV of scripts.families export")
    ap.add_argument("--walks", type=Path, required=True)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args(argv)
    walk = board.Walk.read(args.walks / f"walk_{args.measure}.pkl", with_pairs=False, with_cross=False)
    excess, meetings = excesses(walk, history(args.history))
    print("\n".join(report(walk, excess, meetings)))
    if not args.no_write:
        (args.walks / f"pairs_{args.measure}.json").write_text(json.dumps({str(f): round(x, 5) for f, x in sorted(excess.items())}) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
