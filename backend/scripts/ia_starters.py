"""What each man who starts a match is said to do, read by the owner and learnt from matches already played (sixth axis, IA-584, ``starters-v1``).

    python -m scripts.ia_starters show 9262                      # a match: what was said of each man who starts and, once played, what he did. Read only
    python -m scripts.ia_starters show 9262 --now                # the same, computed now and stored nowhere
    python -m scripts.ia_starters score --days 14                # what was said against what happened, line by line. Read only
    python -m scripts.ia_starters export OUT.jsonl.gz [--since ISO] [--until ISO]
        one line per finished match: the men with minutes, their counts and who the official sheet had starting. Read only, a day at a time
    python -m scripts.ia_starters walk MATCHES.jsonl.gz... --walks DIR --out ROWS.npz
        LAB, on a computer: every start of the last year as it would have been said before it was played, without the correction
    python -m scripts.ia_starters learn ROWS.npz --at 2026-12-28 --out fbi/familylevel/starters.json
        LAB: the dispersion, the part of each position and the correction of each line, and how well each was said week by week

``--walks`` are the walk-forwards of ``scripts.ia_reader_lines walk``: what each side was said to count before each match. ``walk`` goes through the matches in
order and says each start with what was known of the man then: the same parts, weights and holds as ``fbi.familylevel.starters`` (a test holds the two equal).
``learn`` corrects each week with what the weeks before it taught, by the module's own function, and measures the lines on the weeks from ``--judged-from``: the
test is the one of a reader's line (IA-571). What it writes is what production starts from; from then on each week learns from what was stored.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
import psycopg
from numpy.typing import NDArray

from fbi.core.config import settings
from fbi.familylevel import starters, starters_job
from fbi.familylevel.starters import LINES, POSITIONS, STATS, Curve, Line, Said, Stat

Array = NDArray[np.float64]
OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
HOLD: Final[Mapping[str, float]] = {"goals": 21.6, "assists": 32.4, "shots_on": 38.7, "fouls": 60.0, "cards": 58.8}
"""The counts of a team that hold a man's part to his position's: chosen on October to December 2026 among 5 to 40 matches' worth of each count."""
START_PART: Final[Mapping[str, tuple[float, float, float, float, float]]] = {
    "goals": (0.0005, 0.035, 0.08, 0.2, 0.07), "assists": (0.003, 0.06, 0.1, 0.12, 0.07), "shots_on": (0.001, 0.035, 0.085, 0.2, 0.08),
    "fouls": (0.01, 0.09, 0.11, 0.12, 0.09), "cards": (0.03, 0.1, 0.11, 0.07, 0.09)}
"""Where the part of each position begins the walk, worth 200 matches: it is learnt on the way."""
TEAM_COUNT: Final[Mapping[str, tuple[str, ...]]] = {"goals": ("goals_1h", "goals_2h"), "assists": ("goals_1h", "goals_2h"), "shots_on": ("shots_on_target_ft",),
                                                    "fouls": ("fouls_ft",), "cards": ("cards_lines_ft",)}
OVER_DISPERSED: Final = ("shots_on", "fouls")
COLUMNS: Final = ("stat", "mean", "count", "position", "past", "day", "competition", "fixture", "man")
BAND: Final = 1000
"""The starts a stretch of five points needs to be judged."""
LEAGUE: Final = 400
"""The starts a competition needs to be judged on its own."""
APART: Final = 3.6
"""How many sampling errors, and at least two points, a competition is off by before a line is not said there."""
NAMES: Final[Mapping[tuple[str, float], str]] = {
    ("goals", 0.5): "marca", ("goals", 1.5): "marca dos o más", ("assists", 0.5): "da una asistencia", ("shots_on", 0.5): "1 tiro al arco o más",
    ("shots_on", 1.5): "2 tiros al arco o más", ("shots_on", 2.5): "3 tiros al arco o más", ("fouls", 0.5): "1 falta o más", ("fouls", 1.5): "2 faltas o más",
    ("fouls", 2.5): "3 faltas o más", ("fouls", 3.5): "4 faltas o más", ("cards", 0.5): "ve una tarjeta"}

EXPORT_SQL: Final = """
SELECT f.id, cs.competition_id, f.kickoff_at,
       jsonb_agg(jsonb_build_array(left(s.team_side, 1), s.provider_player_id, coalesce(p.is_starter, NOT coalesce(s.is_substitute, false)),
                                   coalesce(nullif(upper(left(btrim(coalesce(p.position, '')), 1)), ''), '?'), s.minutes, coalesce(s.goals, 0), coalesce(s.assists, 0),
                                   coalesce(s.shots_on, 0), coalesce(s.fouls_committed, 0), coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0), p.is_starter IS NOT NULL))
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.fixture_player_stats s ON s.fixture_id = f.id AND s.source = 'api-football' AND s.provider_player_id > 0 AND s.minutes > 0
  LEFT JOIN core.fixture_lineup_players p ON p.fixture_id = f.id AND p.team_side = s.team_side AND p.source = s.source AND p.provider_player_id = s.provider_player_id
 WHERE c.is_tracked AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
 GROUP BY f.id, cs.competition_id, f.kickoff_at ORDER BY f.kickoff_at, f.id
"""
NAMES_SQL: Final = """
SELECT p.provider_player_id, max(p.player_name) FROM core.fixture_lineup_players p WHERE p.fixture_id = %(f)s AND p.source = 'api-football' GROUP BY 1
"""
MATCH_SQL: Final = """
SELECT h.name, a.name, f.kickoff_at, r.goals_home, r.goals_away
  FROM core.fixtures f JOIN core.teams h ON h.id = f.home_team_id JOIN core.teams a ON a.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = %(f)s
"""
STORED_SQL: Final = """
SELECT DISTINCT ON (s.provider_player_id, s.stat) s.provider_player_id, s.side, s.position, s.stat, s.mean, s.p_over, s.known_at
  FROM intel.starter_forecasts s WHERE s.fixture_id = %(f)s AND s.version = %(version)s ORDER BY s.provider_player_id, s.stat, s.known_at DESC
"""
DID_SQL: Final = """
SELECT s.provider_player_id, coalesce(s.goals, 0), coalesce(s.assists, 0), coalesce(s.shots_on, 0), coalesce(s.fouls_committed, 0),
       coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0)
  FROM core.fixture_player_stats s JOIN core.fixtures f ON f.id = s.fixture_id AND f.status_group = 'finished'
 WHERE s.fixture_id = %(f)s AND s.source = 'api-football' AND s.minutes > 0
"""


def connect(dsn: str | None) -> psycopg.Connection[Any]:
    return psycopg.connect(dsn or settings.database.psycopg_url, autocommit=True, options=READ_ONLY)


def pct(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",")


# ── the walk (LAB) ──────────────────────────────────────────────────────────────────────────────────────────────

def matches(paths: Sequence[str]) -> Iterator[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.startswith("{")]
    yield from sorted(rows, key=lambda d: (d["k"], d["f"]))


class _Man:
    """What a man has been until his last match, each count weighed as ``starters.weight`` does: halved every ``HALF_LIFE_DAYS``."""

    __slots__ = ("at", "his", "minutes", "side", "starts")

    def __init__(self) -> None:
        self.at = 0.0
        self.his = [0.0] * len(STATS)
        self.side = [0.0] * len(STATS)
        self.minutes = self.starts = 0.0

    def until(self, day: float) -> None:
        if self.at:
            f = 0.5 ** ((day - self.at) / starters.HALF_LIFE_DAYS)
            self.his = [x * f for x in self.his]
            self.side = [x * f for x in self.side]
            self.minutes *= f
            self.starts *= f
        self.at = day


def walk_rows(every: Iterator[Mapping[str, Any]], sides: Mapping[str, Mapping[int, tuple[float, float]]], *, start: float,
              hold: Mapping[str, float] = HOLD) -> tuple[list[tuple[float, ...]], dict[str, dict[str, float]]]:
    """Every start from ``start`` (days) on as it would have been said, one row a count (``COLUMNS``), and the part of each position at the end of the walk."""
    men: dict[int, _Man] = defaultdict(_Man)
    positions: dict[int, str] = {}
    base = {s: {p: [START_PART[s][i] * 200.0 * hold[s], 200.0 * hold[s]] for i, p in enumerate(POSITIONS)} for s in STATS}
    out: list[tuple[float, ...]] = []
    for d in every:
        if len(d["men"]) < starters.MIN_MEN:
            continue
        day = datetime.fromisoformat(d["k"]).timestamp() / 86400.0
        brings = {s: s not in starters.SHOWN_BY_SOMEONE or any(m[5 + i] > 0 for m in d["men"]) for i, s in enumerate(STATS)}
        total: dict[str, list[int]] = {"h": [0] * len(STATS), "a": [0] * len(STATS)}
        for m in d["men"]:
            for i in range(len(STATS)):
                total[m[0]][i] += m[5 + i]
        for side, man, starts, position, minutes, *rest in d["men"]:
            counts, on_sheet = rest[:len(STATS)], bool(rest[len(STATS)])
            position = position if position in POSITIONS[:4] else positions.get(man, "?")
            positions[man] = position
            p = men[man]
            p.until(day)
            if starts and on_sheet and day >= start:
                usual = starters.USUAL_MINUTES_KEEPER if position == "G" else starters.USUAL_MINUTES
                expected = (p.minutes + starters.MINUTES_HOLD * usual) / (p.starts + starters.MINUTES_HOLD)
                for i, s in enumerate(STATS):
                    said = sides[s].get(d["f"])
                    if said is None or not brings[s]:
                        continue
                    part = (p.his[i] + hold[s] * base[s][position][0] / base[s][position][1]) / (p.side[i] + hold[s])
                    out.append((i, said[0 if side == "h" else 1] * part * expected / 90.0, counts[i], POSITIONS.index(position), p.starts, day, d["c"], d["f"], man))
            for i, s in enumerate(STATS):
                if brings[s]:
                    theirs = total[side][i] * minutes / 90.0
                    p.his[i] += counts[i]
                    p.side[i] += theirs
                    b = base[s][position]
                    b[0], b[1] = b[0] * 0.99999 + counts[i], b[1] * 0.99999 + theirs
            if starts:
                p.minutes += minutes
                p.starts += 1.0
    return out, {s: {p: round(b[0] / b[1], 6) for p, b in of.items()} for s, of in base.items()}


def side_means(folder: Path) -> dict[str, dict[int, tuple[float, float]]]:
    """What each side was said to count, off the walk-forwards of the families; the goals are those of the two halves."""
    from scripts.ia_reader_lines import Walk

    read = {name: {r.fixture_id: (r.mu_home, r.mu_away) for r in Walk.read(folder / f"walk_{name}.pkl").rows} for name in {n for of in TEAM_COUNT.values() for n in of}}
    out: dict[str, dict[int, tuple[float, float]]] = {}
    for stat, names in TEAM_COUNT.items():
        first = read[names[0]]
        out[stat] = {f: (sum(read[n][f][0] for n in names), sum(read[n][f][1] for n in names)) for f in first if all(f in read[n] for n in names)}
    return out


# ── what is learnt (LAB) ────────────────────────────────────────────────────────────────────────────────────────

def day_of(iso: str) -> float:
    at = datetime.fromisoformat(iso)
    return (at if at.tzinfo else at.replace(tzinfo=UTC)).timestamp() / 86400.0


def _said(x: Array, at: float, since: float) -> Said:
    k = (x[:, 5] >= since) & (x[:, 5] < at - 0.2)
    return Said(x[k, 1], x[k, 3], x[k, 6], at - x[k, 5], x[k, 2])


def week_by_week(x: Array, line: float, how: Stat, *, first: float, last: float) -> Array:
    """The chance of passing a line as it would have been said each week, with the correction the weeks before it taught."""
    q = starters.over(x[:, 1], how.phi, line)
    for monday in np.arange(first, last + 7.0, 7.0):
        week = (x[:, 5] >= monday) & (x[:, 5] < monday + 7.0)
        said = _said(x, monday, monday - starters.LEAGUE_DAYS)
        if not week.any() or int((said.days <= starters.LEARN_DAYS).sum()) <= 2000:
            continue
        q[week] = starters.learnt(line, how, said, Line(), kept=0.0, kept_leagues=0.0).of(q[week], x[week, 3], x[week, 6])
    return q


def judged(q: Array, y: Array, competition: Array) -> dict[str, Any]:
    """How well a line was said: in all, in its worst stretch of five points, for the tenth of the starts it gave most to, and where it was off."""
    worst = 0.0
    for b in range(20):
        k = (q >= b / 20) & (q < (b + 1) / 20)
        if int(k.sum()) >= BAND:
            worst = max(worst, abs(float(q[k].mean() - y[k].mean())))
    out: list[int] = []
    n_leagues = 0
    for c in np.unique(competition):
        k = competition == c
        n = int(k.sum())
        if n < LEAGUE:
            continue
        n_leagues += 1
        off = abs(float(y[k].mean() - q[k].mean()))
        if off > 0.02 and off > APART * math.sqrt(max(float((q[k] * (1 - q[k])).mean()), 1e-9) / n):
            out.append(int(c))
    said, happened = float(q.mean()), float(y.mean())
    top = np.argsort(-q)[:max(1, len(q) // 10)]
    fine = len(q) >= 3000 and abs(said - happened) <= min(0.015, 0.5 * min(happened, 1 - happened)) and worst <= 0.02
    return {"starts": len(q), "said": round(said, 4), "happened": round(happened, 4), "worst_stretch": round(worst, 4), "top_said": round(float(q[top].mean()), 4),
            "top_happened": round(float(y[top].mean()), 4), "competitions": n_leagues, "left_out": out, "passes": fine}


def learn(rows: Array, base: Mapping[str, Mapping[str, float]], *, at: float, tuned_until: float, judged_from: float) -> dict[str, Any]:
    """The measurement file: what is said with, and how well it said the weeks from ``judged_from``."""
    stats: dict[str, Any] = {}
    first = float(rows[:, 5].min())
    for i, s in enumerate(STATS):
        x = rows[rows[:, 0] == i]
        x = x[np.argsort(x[:, 5], kind="stable")]
        early = x[x[:, 5] < tuned_until]
        mu = np.maximum(early[:, 1], 1e-6)
        phi = max(0.0, float(((early[:, 2] - mu) ** 2 - mu).sum() / (mu**2).sum())) if s in OVER_DISPERSED else 0.0
        how = Stat(HOLD[s], phi, dict(base[s]))
        lines: dict[str, Any] = {}
        for line in LINES[s]:
            q = week_by_week(x, line, how, first=first + 30.0, last=at - 7.0)
            k = x[:, 5] >= judged_from
            now = starters.learnt(line, how, _said(x, at, at - starters.LEAGUE_DAYS), Line(), kept=0.0, kept_leagues=0.0)
            lines[str(line)] = {"measured": judged(q[k], (x[k, 2] > line).astype(float), x[k, 6]), **starters.line_as_json(now)}
        stats[s] = {"hold": HOLD[s], "phi": round(phi, 6), "base": dict(base[s]), "lines": lines}
    last = rows[rows[:, 0] == 0]
    return {"version": starters.VERSION, "at": datetime.fromtimestamp(at * 86400.0, UTC).isoformat(), "from": datetime.fromtimestamp(first * 86400.0, UTC).date().isoformat(),
            "judged_from": datetime.fromtimestamp(judged_from * 86400.0, UTC).date().isoformat(), "starts": int((last[:, 5] >= judged_from).sum()),
            "matches": len(np.unique(last[last[:, 5] >= judged_from, 7])), "stats": stats}


# ── what was said (read only) ───────────────────────────────────────────────────────────────────────────────────

def show(conn: psycopg.Connection[Any], fixture_id: int, *, now: bool) -> int:
    m = conn.execute(MATCH_SQL, {"f": fixture_id}).fetchone()
    if m is None:
        print(f"no existe el partido {fixture_id}")
        return CANNOT
    names = {int(p): str(n) for p, n in conn.execute(NAMES_SQL, {"f": fixture_id}).fetchall()}
    said: dict[int, dict[str, Any]] = defaultdict(dict)
    if now:
        at = datetime.now(UTC)
        found = starters_job.matches_of(conn, [fixture_id])
        at = min(at, found[fixture_id].kickoff - timedelta(minutes=1))
        men = starters_job.starting(conn, found, at)
        if fixture_id not in men:
            print("sin las dos alineaciones oficiales")
            return CANNOT
        rows = starters_job.rows_of(found[fixture_id], men[fixture_id], sides=starters_job.side_counts(conn, [fixture_id], at)[fixture_id],
                                    past=starters_job.past_of(conn, {n for x in men[fixture_id] for n in x.numbers}, at), known=starters.load(),
                                    shown=starters_job.shown_in(conn, {found[fixture_id].competition}, at).get(found[fixture_id].competition, frozenset()))
        for r in rows:
            said[int(r["man"])] |= {"side": r["side"], "position": r["position"], r["stat"]: json.loads(r["p_over"])}
    else:
        for man, side, position, stat, _, over, known_at in conn.execute(STORED_SQL, {"f": fixture_id, "version": starters.VERSION}).fetchall():
            said[int(man)] |= {"side": side, "position": position, "known_at": known_at, stat: over}
    did = {int(r[0]): dict(zip(STATS, r[1:], strict=True)) for r in conn.execute(DID_SQL, {"f": fixture_id}).fetchall()}
    score = "" if m[3] is None else f" {m[3]}-{m[4]}"
    print(f"{m[0]}{score} {m[1]} · {m[2]:%d-%m-%Y %H:%M} UTC · {len(said)} titulares")
    for man, x in sorted(said.items(), key=lambda kv: (kv[1]["side"] != "home", -float(kv[1].get("goals", {}).get("0.5", 0)))):
        parts = [f"{NAMES[(s, ln)]} {pct(float(x[s][str(ln)]))} %" for s in STATS if s in x for ln in LINES[s] if str(ln) in x[s]]
        done = "" if man not in did else " | hizo: " + ", ".join(f"{s} {n}" for s, n in did[man].items() if n) if did.get(man) else ""
        print(f"  {'local' if x['side'] == 'home' else 'visita'} {names.get(man, man)} ({x['position']}): {' · '.join(parts)}{done}")
    return OK


def score(conn: psycopg.Connection[Any], *, days: int, as_json: bool) -> int:
    now = datetime.now(UTC)
    got = starters_job.said_and_done(conn, since=now - timedelta(days=days), until=now - starters_job.WAIT)
    out: dict[str, Any] = {}
    for s in STATS:
        for line in LINES[s]:
            rows = [r for r in got.get(s, []) if line in r[6]]
            if rows:
                out[f"{s}:{line}"] = judged(np.array([r[6][line] for r in rows]), np.array([float(r[7] > line) for r in rows]), np.array([float(r[3]) for r in rows]))
    if as_json:
        print(json.dumps({"version": starters.VERSION, "days": days, "lines": out}, ensure_ascii=False))
        return OK
    print(f"Titulares: lo dicho y lo ocurrido, {days} días ({starters.VERSION})")
    if not out:
        print("   todavía no hay partidos jugados con lo dicho guardado")
    for key, r in out.items():
        stat, ln = key.split(":")
        print(f"   {NAMES[(stat, float(ln))]}: dicho {pct(r['said'])} %, ocurrió {pct(r['happened'])} % ({r['starts']} titulares; peor tramo {pct(r['worst_stretch'])} puntos)")
    return OK


def export(conn: psycopg.Connection[Any], out: Path, *, since: datetime, until: datetime) -> int:
    n = 0
    with gzip.open(out, "wt", encoding="utf-8") as f:
        day = since
        while day < until:
            for r in conn.execute(EXPORT_SQL, {"since": day, "until": min(day + timedelta(days=1), until)}).fetchall():
                f.write(json.dumps({"f": int(r[0]), "c": int(r[1]), "k": r[2].isoformat(), "men": r[3]}, separators=(",", ":")) + "\n")
                n += 1
            day += timedelta(days=1)
    print(f"{n} partidos en {out}")
    return OK


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_starters", description=(__doc__ or "").split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dsn", help="the database (default: the process's own)")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("show")
    p.add_argument("fixture", type=int)
    p.add_argument("--now", action="store_true", help="compute it now instead of reading what was stored")
    p = sub.add_parser("score")
    p.add_argument("--days", type=int, default=14)
    p.add_argument("--json", action="store_true", dest="as_json")
    p = sub.add_parser("export")
    p.add_argument("out", type=Path)
    p.add_argument("--since", default="2025-06-01T00:00:00+00:00")
    p.add_argument("--until")
    p = sub.add_parser("walk")
    p.add_argument("matches", nargs="+")
    p.add_argument("--walks", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--start", default="2025-12-22")
    p = sub.add_parser("learn")
    p.add_argument("rows", type=Path)
    p.add_argument("--at", required=True, help="the Monday the correction is for")
    p.add_argument("--tuned-until", default="2026-09-01")
    p.add_argument("--judged-from", default="2026-10-01")
    p.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    if args.command == "walk":
        rows, base = walk_rows(matches(args.matches), side_means(args.walks), start=day_of(args.start))
        np.savez_compressed(args.out, rows=np.array(rows, dtype=float), base=json.dumps(base))
        print(f"{len(rows)} filas en {args.out}")
        return OK
    if args.command == "learn":
        kept = np.load(args.rows)
        body = learn(kept["rows"], json.loads(str(kept["base"])), at=day_of(args.at), tuned_until=day_of(args.tuned_until), judged_from=day_of(args.judged_from))
        starters.parse(body)
        args.out.write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        for s, m in body["stats"].items():
            for line, x in m["lines"].items():
                r = x["measured"]
                print(f"{NAMES[(s, float(line))]}: dicho {pct(r['said'])}, ocurrió {pct(r['happened'])}, peor tramo {pct(r['worst_stretch'])}, {'pasa' if r['passes'] else 'NO PASA'}"
                      f"{'' if not r['left_out'] else ', fuera en ' + str(r['left_out'])}")
        return OK
    with connect(args.dsn) as conn:
        if args.command == "show":
            return show(conn, args.fixture, now=args.now)
        if args.command == "score":
            return score(conn, days=args.days, as_json=args.as_json)
        until = datetime.fromisoformat(args.until) if args.until else datetime.now(UTC)
        return export(conn, args.out, since=datetime.fromisoformat(args.since), until=until)


__all__ = ["COLUMNS", "HOLD", "Curve", "export", "judged", "learn", "main", "matches", "score", "show", "side_means", "walk_rows", "week_by_week"]


if __name__ == "__main__":
    sys.exit(main())
