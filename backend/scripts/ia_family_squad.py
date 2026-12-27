"""What is missing from a side does to its corners, its cards and its shots, learnt and judged on matches already played (IA-578): it writes
``fbi/familylevel/squad.json``.

    python -m scripts.ia_family_squad export OUT.jsonl.gz [--since ISO] [--dsn DSN]
        one line per finished match: the minutes and the shots of every man, its two official sheets and the absences known before it.
        Reading only: a connection that cannot write, a day at a time
    python -m scripts.ia_family_squad measure MATCHES.jsonl.gz --walks DIR [--out FILE] [--measured-at ISO]
        LAB, on a computer: learns the numbers of each count and judges them on matches they had not seen
    python -m scripts.ia_family_squad lines MATCHES.jsonl.gz --walks DIR [--file FILE]
        every line a reader is given, on the matches whose sheets are known, as it is said without them and with them

WHAT IS LEARNT. ``--walks`` are the walk-forwards of ``scripts.ia_reader_lines walk``: what each match was said to give, with the level of the
week and of the competition on, before it was played. What the side gave is that mean times exp(sum of b x), x being what is missing from the
side and from its rival (``fbi.familylevel.squad``) as it was known before the match, seen by the same functions production uses.

HOW IT IS JUDGED. The matches are cut into ``BLOCKS`` stretches of time; each is said with what the others taught, and the gain is that of
the likelihood of the count of each side over the same mean with nothing in it but one level for all, in thousandths a match. Then once
more looking ahead only: learnt on the first half, judged on the second. A count and a way of knowing are used when the gain is more than
``Z`` sampling errors and the second half gains too.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from collections import defaultdict, deque
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
import psycopg
from numpy.typing import NDArray

from fbi.core.config import settings
from fbi.familylevel import match_job, squad
from fbi.familylevel.squad import BASES, Basis, Missing, Squads, Usual
from fbi.market import reader_lines as rl
from scripts import ia_reader_lines as board

Array = NDArray[np.float64]

READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
KNOWN_AFTER: Final = timedelta(hours=3)
"""A match counts for the next ones of its teams once it has ended."""
LIST_AT: Final = 24.0
"""Hours before the match at which the list of absences is read: what a reader who looks the day before would have been told with."""
BLOCKS: Final = 6
RIDGE: Final = 5.0
Z: Final = 2.0
OWN: Final[Mapping[Basis, tuple[str, ...]]] = {"sheet": ("minutes_out", "shots_out", "minutes_seated", "shots_seated"), "list": ("minutes_out", "shots_out")}
RIVAL: Final[Mapping[Basis, tuple[str, ...]]] = {"sheet": ("minutes_out", "minutes_seated"), "list": ("minutes_out",)}
"""The parts of each side that are learnt from: of the side itself its minutes and its shots, of its rival its minutes."""

EXPORT_SQL: Final = """
SELECT f.id, cs.competition_id, f.kickoff_at, f.home_team_id, f.away_team_id,
       (SELECT jsonb_object_agg(side, men) FROM (
           SELECT s.team_side AS side, jsonb_object_agg(s.provider_player_id::text, jsonb_build_array(coalesce(s.minutes, 0), coalesce(s.shots_total, 0))) AS men
             FROM core.fixture_player_stats s WHERE s.fixture_id = f.id AND s.source = 'api-football' AND s.provider_player_id > 0 GROUP BY 1) x),
       (SELECT jsonb_object_agg(side, men) FROM (
           SELECT p.team_side AS side, jsonb_object_agg(p.provider_player_id::text, p.is_starter) AS men
             FROM core.fixture_lineup_players p WHERE p.fixture_id = f.id AND p.source = 'api-football' AND p.provider_player_id > 0 GROUP BY 1) x),
       (SELECT jsonb_agg(jsonb_build_array(o.provider_player_id, o.status = 'LISTED' AND lower(btrim(coalesce(o.absence_type, ''))) = 'missing fixture',
                                           round(extract(epoch FROM f.kickoff_at - o.observed_at) / 3600.0, 1)) ORDER BY o.observed_at)
          FROM core.player_availability_obs o WHERE o.fixture_id = f.id AND o.source = 'api-football' AND o.observed_at < f.kickoff_at)
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
 ORDER BY f.kickoff_at, f.id
"""
"""Of every finished match: who played and how much, its sheets, and what the provider had said by each moment of who would miss it."""


# ── the matches ─────────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Played:
    """One finished match as it was exported. The sides are ``home`` and ``away``."""

    fixture_id: int
    kickoff: datetime
    teams: Mapping[str, int]
    men: Mapping[str, Mapping[int, tuple[int, int]]]
    sheets: Mapping[str, Mapping[int, bool]]
    absent: Sequence[tuple[int, bool, float]]
    """(man, whether the answer said he would miss the match, hours before it), the oldest answer first."""

    @classmethod
    def of(cls, d: Mapping[str, Any]) -> Played:
        return cls(int(d["f"]), datetime.fromisoformat(d["k"]), {"home": int(d["h"]), "away": int(d["a"])},
                   {s: {int(p): (int(v[0]), int(v[1])) for p, v in men.items()} for s, men in (d.get("men") or {}).items()},
                   {s: {int(p): bool(v) for p, v in men.items()} for s, men in (d.get("sheets") or {}).items()},
                   [(int(p), bool(out), float(hours)) for p, out, hours in d.get("absent") or ()])

    def out_at(self, hours: float) -> set[int]:
        """The men who were out in the newest answer about each by ``hours`` before the match."""
        last = {man: out for man, out, before in self.absent if before >= hours}
        return {man for man, out in last.items() if out}


def read(path: Path) -> list[Played]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return sorted((Played.of(json.loads(line)) for line in f if line.startswith("{")), key=lambda m: (m.kickoff, m.fixture_id))


def known(matches: Iterable[Played], wanted: set[int], *, list_at: float = LIST_AT) -> dict[int, dict[Basis, Squads]]:
    """Who was known to be missing from each of the ``wanted`` matches, each way, with what its teams had been before it."""
    past: dict[int, deque[tuple[datetime, Mapping[int, tuple[int, int]]]]] = defaultdict(lambda: deque(maxlen=squad.WINDOW + 5))
    waiting: deque[Played] = deque()
    out: dict[int, dict[Basis, Squads]] = {}
    for m in matches:
        while waiting and waiting[0].kickoff + KNOWN_AFTER <= m.kickoff:
            done = waiting.popleft()
            for side, team in done.teams.items():
                if done.men.get(side):
                    past[team].appendleft((done.kickoff, done.men[side]))
        if m.fixture_id in wanted:
            since = m.kickoff - timedelta(days=squad.WINDOW_DAYS)
            home, away = (squad.usual(men for at, men in past[m.teams[s]] if at >= since) for s in ("home", "away"))
            sheet = squad.squads(home, away, sheets=m.sheets)
            told = squad.squads(home, away, absent=m.out_at(list_at))
            out[m.fixture_id] = {s.basis: s for s in (sheet, told) if s is not None}
        waiting.append(m)
    return out


# ── what is learnt ──────────────────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Sample:
    """A side of a match per row, the home sides first: what was said it would give, what it gave and what was missing."""

    fixture: NDArray[np.int64]
    at: Array
    said: Array
    gave: Array
    x: Array
    names: tuple[str, ...]
    """The columns of ``x``: ``own <part>``, ``rival <part>``."""

    @property
    def matches(self) -> int:
        return self.said.size // 2


def sample(walk: board.Walk, who: Mapping[int, Mapping[Basis, Squads]], basis: Basis) -> Sample:
    rows = [(r, who[r.fixture_id][basis]) for r in walk.rows if walk.inside(r) and basis in who.get(r.fixture_id, {})]

    def side(own: Sequence[Missing], rival: Sequence[Missing]) -> Array:
        return np.array([[*(getattr(o, n) for n in OWN[basis]), *(getattr(r, n) for n in RIVAL[basis])] for o, r in zip(own, rival, strict=True)], dtype=float)

    home, away = [s.home for _, s in rows], [s.away for _, s in rows]
    at = np.array([r.kickoff_at.timestamp() for r, _ in rows])
    fixture = np.array([r.fixture_id for r, _ in rows])
    return Sample(np.concatenate([fixture, fixture]), np.concatenate([at, at]),
                  np.array([r.mu_home for r, _ in rows] + [r.mu_away for r, _ in rows]),
                  np.array([float(r.y_home) for r, _ in rows] + [float(r.y_away) for r, _ in rows]),
                  np.concatenate([side(home, away), side(away, home)]) if rows else np.zeros((0, len(OWN[basis]) + len(RIVAL[basis]))),
                  (*(f"own {n}" for n in OWN[basis]), *(f"rival {n}" for n in RIVAL[basis])))


def learn(x: Array, said: Array, gave: Array, *, levels: int = 1) -> tuple[Array, Array]:
    """The numbers at which what was given is the likeliest, a count around ``said`` times exp(x b), held to nought by ``RIDGE``; and the
    inverse of the curvature there. The first ``levels`` columns of ``x`` are the level of everything, or of each side: they are not held."""
    b = np.zeros(x.shape[1])
    hold = np.diag([0.0] * levels + [RIDGE] * (x.shape[1] - levels))
    for _ in range(60):
        mean = said * np.exp(x @ b)
        curve = (x * mean[:, None]).T @ x + hold
        step = np.linalg.solve(curve, x.T @ (gave - mean) - hold @ b)
        b = b + step
        if float(np.abs(step).max()) < 1e-10:
            break
    return b, np.linalg.inv(curve)


def likelihood(mean: Array, gave: Array) -> Array:
    return np.asarray(gave * np.log(mean) - mean)


@dataclass(frozen=True, slots=True)
class Learnt:
    b: Array
    """The level for all, or one per side, and then one number per column."""
    error: Array
    blocks: NDArray[np.int64]
    by_block: tuple[Array, ...]
    """What each block was judged with: learnt on the others."""
    gain: float
    gain_error: float
    ahead: float
    ahead_error: float
    """The gain, in thousandths a match, judged across blocks and looking ahead only."""

    @property
    def used(self) -> bool:
        return self.gain > Z * self.gain_error and self.ahead > 0


def measure_one(s: Sample, *, by_side: bool = False) -> Learnt:
    """What the columns of a sample say of its count. ``by_side``: with a level for the home sides and another for the away ones, in what is said
    with the columns and in what it is judged against."""
    home = (np.arange(s.said.size) < s.matches).astype(float)
    ones = np.column_stack([home, 1.0 - home]) if by_side else np.ones((s.said.size, 1))
    levels = ones.shape[1]
    x = np.column_stack([ones, s.x])
    spread = max(1.0, float(((s.gave - s.said) ** 2 / s.said).mean()))
    """How much more the counts vary than a Poisson's do: a gain is read in those units."""
    order = np.argsort(np.argsort(s.at, kind="stable"), kind="stable")
    blocks = order * BLOCKS // s.at.size

    def gain(train: NDArray[np.bool_], judged: NDArray[np.bool_]) -> tuple[Array, Array]:
        b, _ = learn(x[train], s.said[train], s.gave[train], levels=levels)
        level, _ = learn(ones[train], s.said[train], s.gave[train], levels=levels)
        with_it = s.said[judged] * np.exp(x[judged] @ b)
        without = s.said[judged] * np.exp(ones[judged] @ level)
        return b, (likelihood(with_it, s.gave[judged]) - likelihood(without, s.gave[judged])) / spread

    each, taught = np.zeros(s.at.size), []
    for k in range(BLOCKS):
        b, each[blocks == k] = gain(blocks != k, blocks == k)
        taught.append(b)
    late = blocks >= BLOCKS // 2
    _, ahead = gain(~late, late)
    b, inverse = learn(x, s.said, s.gave, levels=levels)
    return Learnt(b, np.sqrt(np.diag(inverse) * spread), blocks, tuple(taught), 2000 * float(each.mean()), 2000 * float(each.std()) / math.sqrt(each.size),
                  2000 * float(ahead.mean()), 2000 * float(ahead.std()) / math.sqrt(ahead.size))


def entry(s: Sample, found: Learnt, basis: Basis) -> dict[str, Any]:
    """One count and one way of knowing, as the file keeps it."""
    own, rival = OWN[basis], RIVAL[basis]
    weight = s.said / s.said.sum()
    usual = (weight[:, None] * s.x).sum(axis=0)
    """What is missing on an average match, each side weighing what it was said to give: there the factor is one."""
    factor = np.exp((s.x - usual) @ found.b[1:])
    low, high = np.quantile(factor, [0.005, 0.995])

    def part(values: Array, names: Sequence[str], start: int) -> dict[str, float]:
        return {n: round(float(values[start + i]), 4) for i, n in enumerate(names)}

    return {"used": found.used, "matches": s.matches, "gain": round(found.gain, 2), "gain_error": round(found.gain_error, 2), "ahead": round(found.ahead, 2),
            "ahead_error": round(found.ahead_error, 2), "own": part(found.b, own, 1), "rival": part(found.b, rival, 1 + len(own)),
            "own_error": part(found.error, own, 1), "rival_error": part(found.error, rival, 1 + len(own)),
            "own_usual": part(usual, own, 0), "rival_usual": part(usual, rival, len(own)), "limits": [round(float(low), 4), round(float(high), 4)]}


def measure(matches: Sequence[Played], walks: Path, *, measured_at: datetime) -> dict[str, Any]:
    kept = {key: board.Walk.read(walks / f"walk_{key}.pkl") for key in match_job.READ_FROM}
    who = known(matches, {r.fixture_id for w in kept.values() for r in w.rows if w.inside(r)})
    counts: dict[str, dict[str, Any]] = {}
    seen: list[float] = []
    for key, walk in kept.items():
        counts[key] = {}
        for basis in BASES:
            s = sample(walk, who, basis)
            if s.matches < 1000:
                print(f"{key} {basis}: {s.matches} matches, nothing is learnt", file=sys.stderr)
                continue
            found = measure_one(s)
            counts[key][basis] = entry(s, found, basis)
            seen += [float(s.at.min()), float(s.at.max())]
            print(f"{key:20} {basis:6} {s.matches:6} matches: {found.gain:+.2f} (error {found.gain_error:.2f}), looking ahead {found.ahead:+.2f} "
                  f"({found.ahead_error:.2f}) {'used' if found.used else 'NOT used'} · "
                  + " · ".join(f"{n} {b:+.2f} ({e:.2f})" for n, b, e in zip(s.names, found.b[1:], found.error[1:], strict=True)), file=sys.stderr)
    return {"version": squad.VERSION, "measured_at": measured_at.isoformat(), "from": datetime.fromtimestamp(min(seen), UTC).date().isoformat(),
            "to": datetime.fromtimestamp(max(seen), UTC).date().isoformat(), "window": squad.WINDOW, "window_days": squad.WINDOW_DAYS,
            "list_hours_before": LIST_AT, "counts": counts}


# ── the lines ───────────────────────────────────────────────────────────────────────────────────────────────────

def restated(walk: board.Walk, s: Sample, found: Learnt, *, on: bool) -> board.Walk:
    """The walk on the matches of the sample alone, each said with what the OTHER blocks taught (``on``), or as it was."""
    usual = (s.said[:, None] * s.x).sum(axis=0) / s.said.sum()
    b = np.array([found.by_block[k][1:] for k in found.blocks])
    factor = np.exp(((s.x - usual) * b).sum(axis=1)) if on else np.ones(s.said.size)
    half = s.matches
    by = {int(f): (float(factor[i]), float(factor[i + half])) for i, f in enumerate(s.fixture[:half])}
    rows = [replace(r, mu_home=r.mu_home * by[r.fixture_id][0], mu_away=r.mu_away * by[r.fixture_id][1]) for r in walk.rows if r.fixture_id in by]
    return replace(walk, rows=rows)


def lines(matches: Sequence[Played], walks: Path, gate: Mapping[str, Any]) -> list[str]:
    """Each line a reader is given of the counts, on the matches whose sheets are known: said without them and with them, against what happened."""
    out = []
    stated = {(str(r["unit"]), float(r["line"])): r for r in gate["lines"]}
    kept = {key: board.Walk.read(walks / f"walk_{key}.pkl") for key in match_job.READ_FROM}
    who = known(matches, {r.fixture_id for w in kept.values() for r in w.rows if w.inside(r)})
    for key, walk in kept.items():
        prefix = board.COUNTS[key]
        asked = {side: sorted({ln for (unit, ln), r in stated.items() if unit == f"{prefix}_OU{tail}" and ln % 1 == 0.5})
                 for side, tail in (("total", ""), ("side", "_HOME"))}
        for basis in BASES:
            s = sample(walk, who, basis)
            if s.matches < 1000:
                continue
            found = measure_one(s)
            said = {on: {(r["unit"], r["line"]): r for r in board.count_rows(restated(walk, s, found, on=on), asked, {})} for on in (False, True)}
            for at in sorted(said[True]):
                if at not in stated or not stated[at]["passes"]:
                    continue
                for selection, m in said[True][at]["selections"].items():
                    was = said[False][at]["selections"][selection]
                    out.append(f"{basis}\t{at[0]}\t{at[1]}\t{selection}\t{m['matches']}\t{was['said'] - was['happened']:+.4f}\t{m['said'] - m['happened']:+.4f}"
                               f"\t{was['bands']:.4f}\t{m['bands']:.4f}\t{'' if rl.passes(m) else 'OFF'}\t{'' if rl.passes(was) else 'off without it'}")
    return out


# ── the commands ────────────────────────────────────────────────────────────────────────────────────────────────

def export(path: Path, *, since: datetime, until: datetime, dsn: str | None = None) -> int:
    n = 0
    with psycopg.connect(dsn or settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn, gzip.open(path, "wt", encoding="utf-8") as f:
        day = since
        while day < until:
            for fid, competition, kickoff, home, away, men, sheets, absent in conn.execute(EXPORT_SQL, {"since": day, "until": min(day + timedelta(days=1), until)}):
                f.write(json.dumps({"f": fid, "c": competition, "k": kickoff.isoformat(), "h": home, "a": away, "men": men, "sheets": sheets,
                                    "absent": None if absent is None else [[p, out, float(h)] for p, out, h in absent]}, separators=(",", ":")) + "\n")
                n += 1
            day += timedelta(days=1)
    return n


def when(text: str) -> datetime:
    at = datetime.fromisoformat(text)
    return at if at.tzinfo else at.replace(tzinfo=UTC)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_family_squad", description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    ex = sub.add_parser("export")
    ex.add_argument("out", type=Path)
    ex.add_argument("--since", type=when, default=datetime.now(UTC) - timedelta(days=540))
    ex.add_argument("--dsn")
    for name in ("measure", "lines"):
        p = sub.add_parser(name)
        p.add_argument("matches", type=Path)
        p.add_argument("--walks", type=Path, required=True)
        if name == "measure":
            p.add_argument("--out", type=Path, default=squad.FILE)
            p.add_argument("--measured-at", type=when, default=datetime.now(UTC))
        else:
            p.add_argument("--file", type=Path, default=rl.FILE)
    args = ap.parse_args(argv)
    if args.command == "export":
        print(f"{export(args.out, since=args.since, until=datetime.now(UTC), dsn=args.dsn)} matches", file=sys.stderr)
        return 0
    matches = read(args.matches)
    print(f"{len(matches)} matches", file=sys.stderr)
    if args.command == "measure":
        body = measure(matches, args.walks, measured_at=args.measured_at)
        squad.parse(body)
        args.out.write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    print("\n".join(["por\tmercado\tlínea\tresultado\tpartidos\tantes\tahora\ttramos antes\ttramos ahora\tpasa\tpasaba",
                     *lines(matches, args.walks, json.loads(args.file.read_text(encoding="utf-8")))]))
    return 0


__all__ = ["Learnt", "Played", "Sample", "Usual", "entry", "export", "known", "learn", "lines", "main", "measure", "measure_one", "read", "restated", "sample"]


if __name__ == "__main__":
    raise SystemExit(main())
