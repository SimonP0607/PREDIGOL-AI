"""What the match itself says of each of its counts, learnt and judged on matches already played (IA-582): it writes ``fbi/familylevel/cross.json``.

    python -m scripts.ia_family_cross export OUT.jsonl.gz [--since ISO] [--dsn DSN]
        one line per match: the ratings its two teams went into it with. Reading only: a connection that cannot write
    python -m scripts.ia_family_cross measure --walks DIR --strength FILE.jsonl.gz [--out FILE] [--measured-at ISO]
        LAB, on a computer: learns the numbers of each count, judges them on matches they had not seen, and leaves beside each walk what the match says
        of every one (``cross_<measure>.json``), which ``scripts.ia_reader_lines measure`` states the count with, as production does

WHAT IS LEARNT. ``--walks`` are the walk-forwards of ``scripts.ia_reader_lines walk``: what each match was said to give of each count, with the level of the
week and of the competition and the past meetings on, before it was played. What a side gave is that mean times exp(the level of its side + sum of b x), x being
the parts of ``fbi.familylevel.cross``: the same function production calls.

HOW IT IS JUDGED. As ``scripts.ia_family_squad``: stretches of time said with what the others taught, against the same mean with nothing but a level for each
side; and looking ahead only. The factor left beside a walk is the one the OTHER stretches teach: no match is judged with a number it helped to learn.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
import psycopg

from fbi.core.config import settings
from fbi.families import variants
from fbi.familylevel import cross
from scripts import ia_reader_lines as board
from scripts.ia_family_squad import READ_ONLY, Array, Learnt, Sample, measure_one, when

YEAR: Final = 365
"""The days the dispersions are compared on, with what the match says and without it."""

EXPORT_SQL: Final = """
SELECT h.fixture_id, h.rating_before, a.rating_before, h.expected_score
  FROM (SELECT max(e.run_id) AS run FROM features.elo_ratings e WHERE e.elo_version = %(version)s AND e.run_id IN (
            SELECT id FROM raw.ingestion_runs WHERE job_name = 'elo_refresh' AND status = 'completed' ORDER BY id DESC LIMIT 5)) last
  JOIN features.elo_ratings h ON h.run_id = last.run AND h.elo_version = %(version)s AND h.kickoff_at >= %(since)s
  JOIN core.fixtures f ON f.id = h.fixture_id AND f.home_team_id = h.team_id
  JOIN features.elo_ratings a ON a.run_id = h.run_id AND a.elo_version = h.elo_version AND a.team_id = f.away_team_id AND a.fixture_id = f.id
"""
"""Of every rated match of the newest whole run: the two ratings before it and the score they expected of the home side, its ground counted."""


def strengths(path: Path) -> dict[int, float]:
    """{match: how much stronger its home side was}: the log odds of the score that was expected of it."""
    out = {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            if line.startswith("{"):
                d = json.loads(line)
                d = d.get("d", d)
                out[int(d["f"])] = float(np.log(float(d["x"]) / (1.0 - float(d["x"]))))
    return out


@dataclass(frozen=True, slots=True)
class Known:
    """What was said of every match before it was played: how much stronger the home side was, and the means of each count."""

    stronger: Mapping[int, float]
    means: Mapping[str, Mapping[int, cross.Sides]]

    @classmethod
    def of(cls, walks: Mapping[str, board.Walk], stronger: Mapping[int, float]) -> Known:
        return cls(stronger, {k: {r.fixture_id: (r.mu_home, r.mu_away) for r in w.rows} for k, w in walks.items()})


def sample(walk: board.Walk, known: Known) -> Sample:
    """The matches of a walk with everything the count is read beside; the parts of a side per row, the home sides first."""
    other = cross.OTHER[walk.measure]
    rows = [r for r in walk.rows if walk.inside(r) and r.fixture_id in known.stronger and (other is None or r.fixture_id in known.means[other])]
    of = [cross.parts(known.stronger[r.fixture_id], (r.mu_home, r.mu_away), None if other is None else known.means[other][r.fixture_id]) for r in rows]
    names = tuple(of[0][0])
    at, fixture = np.array([r.kickoff_at.timestamp() for r in rows]), np.array([r.fixture_id for r in rows])
    return Sample(np.concatenate([fixture, fixture]), np.concatenate([at, at]), np.array([r.mu_home for r in rows] + [r.mu_away for r in rows]),
                  np.array([float(r.y_home) for r in rows] + [float(r.y_away) for r in rows]),
                  np.array([[p[n] for n in names] for side in (0, 1) for p in (x[side] for x in of)]), names)


def usual(s: Sample) -> Array:
    """The parts of an average match."""
    return np.asarray(s.x.mean(axis=0))


def factors(s: Sample, found: Learnt, limits: cross.Sides) -> dict[int, cross.Sides]:
    """What each match is multiplied by, as the OTHER stretches teach it."""
    b = np.array([found.by_block[k] for k in found.blocks])
    home = np.arange(s.said.size) < s.matches
    f = np.clip(np.exp(np.where(home, b[:, 0], b[:, 1]) + ((s.x - usual(s)) * b[:, 2:]).sum(axis=1)), *limits)
    return {int(i): (float(f[k]), float(f[k + s.matches])) for k, i in enumerate(s.fixture[:s.matches])}


def spread(walk: board.Walk, by: Mapping[int, cross.Sides]) -> tuple[float, float, float]:
    """What is left of each dispersion once the match is counted, over the last year."""
    was = [r for r in walk.rows if walk.inside(r) and r.fixture_id in by]
    now = [replace(r, mu_home=r.mu_home * by[r.fixture_id][0], mu_away=r.mu_away * by[r.fixture_id][1]) for r in was]
    a, b = (variants.spread_at(rows, at=walk.window.end, days=YEAR, minimum=1000) for rows in (was, now))
    if a is None or b is None:
        raise ValueError(f"{walk.measure}: fewer than a thousand matches in a year")
    home, away, total = (float(y / x) if x > 0 else 1.0 for x, y in ((getattr(a.dispersion, k), getattr(b.dispersion, k)) for k in ("home", "away", "total")))
    return home, away, total


def entry(s: Sample, found: Learnt, left: tuple[float, float, float], limits: cross.Sides, other: str | None) -> dict[str, Any]:
    """One count, as the file keeps it."""
    return {"used": found.used, "other": other, "matches": s.matches, "gain": round(found.gain, 2), "gain_error": round(found.gain_error, 2),
            "ahead": round(found.ahead, 2), "ahead_error": round(found.ahead_error, 2), "level": [round(float(x), 4) for x in found.b[:2]],
            "weights": {n: round(float(b), 4) for n, b in zip(s.names, found.b[2:], strict=True)},
            "weights_error": {n: round(float(e), 4) for n, e in zip(s.names, found.error[2:], strict=True)},
            "usual": {n: round(float(x), 4) for n, x in zip(s.names, usual(s), strict=True)},
            "limits": [round(x, 4) for x in limits], "spread": [round(x, 4) for x in left]}


def limits_of(s: Sample, found: Learnt) -> cross.Sides:
    home = np.arange(s.said.size) < s.matches
    low, high = np.quantile(np.exp(np.where(home, found.b[0], found.b[1]) + (s.x - usual(s)) @ found.b[2:]), [0.005, 0.995])
    return float(low), float(high)


def centred(s: Sample) -> Sample:
    return replace(s, x=s.x - usual(s))


def measure(walks: Path, stronger: Mapping[int, float], *, measured_at: datetime, write: bool = True) -> dict[str, Any]:
    kept = {key: board.Walk.read(walks / f"walk_{key}.pkl", with_cross=False) for key in cross.OTHER}
    known = Known.of(kept, stronger)
    counts: dict[str, dict[str, Any]] = {}
    seen: list[float] = []
    for key, walk in kept.items():
        s = sample(walk, known)
        found = measure_one(centred(s), by_side=True)
        limits = limits_of(s, found)
        by = factors(s, found, limits)
        left = spread(walk, by)
        counts[key] = entry(s, found, left, limits, cross.OTHER[key])
        seen += [float(s.at.min()), float(s.at.max())]
        if write:
            (walks / f"cross_{key}.json").write_text(json.dumps({"factors": {str(f): [round(h, 5), round(a, 5)] for f, (h, a) in sorted(by.items())}, "spread": left})
                                                     + "\n", encoding="utf-8")
        print(f"{key:20} {s.matches:6} matches: {found.gain:+.2f} (error {found.gain_error:.2f}), looking ahead {found.ahead:+.2f} ({found.ahead_error:.2f}) "
              f"{'used' if found.used else 'NOT used'} · level {found.b[0]:+.3f} {found.b[1]:+.3f} · "
              + " · ".join(f"{n} {b:+.3f} ({e:.3f})" for n, b, e in zip(s.names, found.b[2:], found.error[2:], strict=True))
              + f" · x{limits[0]:.2f} to x{limits[1]:.2f} · dispersions x{left[0]:.2f} x{left[1]:.2f} x{left[2]:.2f}", file=sys.stderr)
    return {"version": cross.VERSION, "measured_at": measured_at.isoformat(), "from": datetime.fromtimestamp(min(seen), UTC).date().isoformat(),
            "to": datetime.fromtimestamp(max(seen), UTC).date().isoformat(), "counts": counts}


def export(path: Path, *, since: datetime, dsn: str | None = None) -> int:
    n = 0
    with psycopg.connect(dsn or settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn, gzip.open(path, "wt", encoding="utf-8") as f:
        for fid, home, away, expected in conn.execute(EXPORT_SQL, {"since": since, "version": "elo-v2.0"}):
            f.write(json.dumps({"f": fid, "h": round(home, 1), "a": round(away, 1), "x": round(expected, 5)}, separators=(",", ":")) + "\n")
            n += 1
    return n


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_family_cross", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("out", type=Path)
    ex.add_argument("--since", type=when, default=datetime.now(UTC) - timedelta(days=570))
    ex.add_argument("--dsn")
    m = sub.add_parser("measure")
    m.add_argument("--walks", type=Path, required=True)
    m.add_argument("--strength", type=Path, required=True)
    m.add_argument("--out", type=Path, default=cross.FILE)
    m.add_argument("--measured-at", type=when, default=datetime.now(UTC))
    args = ap.parse_args(argv)
    if args.command == "export":
        print(f"{export(args.out, since=args.since, dsn=args.dsn)} matches", file=sys.stderr)
        return 0
    body = measure(args.walks, strengths(args.strength), measured_at=args.measured_at)
    cross.parse(body)
    args.out.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


__all__ = ["Known", "entry", "export", "factors", "main", "measure", "sample", "spread", "strengths"]


if __name__ == "__main__":
    raise SystemExit(main())
