"""Which kinds of line of a club go on in the matches that follow (``SA-IA671-CLUB``, IA-671 and IA-673; the owner's fourth decision of 31-dic-2026). Read only.

    python -m scripts.ia_club_lines simulate                                  # invented leagues with what goes on put there on purpose: the sums have to give it back
    python -m scripts.ia_club_lines export --out DIR [--since 2023-07-01]     # on the server: matches.csv.gz and elevens.csv.gz, and their md5
    python -m scripts.ia_club_lines explore --data DIR --out FILE.json        # cuts before 1-jul-2025: how much the season before should count
    python -m scripts.ia_club_lines confirm --data DIR --out FILE.json        # cuts since 1-jul-2025: the answer

It measures with the functions the sheet of a club is told with (``fbi.stats.club_lines``, ``fbi.stats.club_history``): what is proved is what is told. The protocol was registered before
the data were looked at (``fbi.research.protocol.SA_IA671``); the first confirmation, of 31 December 2026, is in ``docs/intelligence/IA_671_MEMORIA_DEL_CLUB.md`` and gave
``club_lines.PROVEN``. Another one needs matches that one did not see, and a version of the protocol that says which.

Of a cut the protocol leaves these to the code, fixed before looking: the table of the cut goes by points, goal difference and goals; a third is the whole number nearest to n/3; the
level of corners and cards is the league's of what was seen, and holds for what came after; a line weighs what the matches after it weigh.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Final, NamedTuple

import numpy as np

from fbi.chronicle import club_sheet_job
from fbi.stats import club_history as history
from fbi.stats import club_lines as cl

CUTS: Final = (10, 15, 20, 25)
AFTER, AFTER_LEAST = 10, 5
LINE_UPS: Final = 8
SPLIT: Final = datetime(2025, 7, 1, tzinfo=UTC).timestamp() / 86400
HALF_LIVES: Final[Mapping[str, float | None]] = {"none": None, "3m": 91.3, "6m": history.HALF_LIFE, "12m": 365.25}
ORDER_BY: Final = ("over_1_5", "over_2_5", "over_3_5", "both_score", "first_half_goal", "corners_high", "cards_high", "xg_for", "xg_against", "points")
SEED, DRAWS = 20261231, 2000
NAN: Final = float("nan")

MATCHES_SQL: Final = """
COPY (
WITH m AS (SELECT f.id, cs.competition_id, cs.season, c.competition_type, c.gender, f.kickoff_at, f.home_team_id, f.away_team_id, f.is_neutral, r.reg_goals_home, r.reg_goals_away,
                  r.ht_goals_home, r.ht_goals_away
             FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
             JOIN core.competitions c ON c.id = cs.competition_id
            WHERE f.status_group = 'finished' AND f.kickoff_at >= '{since}' AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL),
     g AS (SELECT DISTINCT ON (e.fixture_id) e.fixture_id, e.team_side
             FROM core.fixture_events_sided e JOIN m ON m.id = e.fixture_id WHERE e.event_type = 'Goal' AND e.detail <> 'Missed Penalty'
            ORDER BY e.fixture_id, e.minute, coalesce(e.extra_minute, 0), e.seq)
SELECT m.id AS fixture, m.competition_id AS league, m.season, m.competition_type AS kind, m.gender, extract(epoch FROM m.kickoff_at)::bigint AS ko, m.home_team_id AS home,
       m.away_team_id AS away, m.is_neutral::int AS neutral, m.reg_goals_home AS gh, m.reg_goals_away AS ga, m.ht_goals_home AS hh, m.ht_goals_away AS ha, sh.corners AS ch, sa.corners AS ca,
       sh.yellow_cards AS yh, sa.yellow_cards AS ya, sh.red_cards AS rh, sa.red_cards AS ra, sh.expected_goals AS xh, sa.expected_goals AS xa, lh.coach_id AS kh, la.coach_id AS ka,
       g.team_side AS g1s
  FROM m LEFT JOIN core.fixture_team_stats sh ON sh.fixture_id = m.id AND sh.team_side = 'home' AND sh.source = 'api-football'
  LEFT JOIN core.fixture_team_stats sa ON sa.fixture_id = m.id AND sa.team_side = 'away' AND sa.source = 'api-football'
  LEFT JOIN core.fixture_lineups_sided lh ON lh.fixture_id = m.id AND lh.team_side = 'home' AND lh.source = 'api-football'
  LEFT JOIN core.fixture_lineups_sided la ON la.fixture_id = m.id AND la.team_side = 'away' AND la.source = 'api-football'
  LEFT JOIN g ON g.fixture_id = m.id
 ORDER BY m.kickoff_at, m.id
) TO STDOUT WITH (FORMAT csv, HEADER true)
"""
ELEVENS_SQL: Final = """
COPY (
SELECT p.fixture_id, left(p.team_side, 1) AS s, string_agg(p.provider_player_id::text, ' ' ORDER BY p.provider_player_id) AS men
  FROM core.fixture_lineup_players_sided p JOIN core.fixtures f ON f.id = p.fixture_id
 WHERE f.status_group = 'finished' AND f.kickoff_at >= '{since}' AND p.source = 'api-football' AND p.is_starter AND p.team_side IN ('home', 'away') AND p.provider_player_id IS NOT NULL
 GROUP BY 1, 2 HAVING count(*) = 11 ORDER BY 1, 2
) TO STDOUT WITH (FORMAT csv, HEADER true)
"""
COACHES_SQL: Final = """
COPY (
SELECT c.id AS number, c.name, btrim(concat_ws(' ', c.firstname, c.lastname)) AS whole, c.birth_date AS born,
       (SELECT string_agg(DISTINCT l.coach_name, '|') FROM core.fixture_lineups l WHERE l.coach_id = c.id AND btrim(coalesce(l.coach_name, '')) <> '') AS written
  FROM core.coaches c ORDER BY c.id
) TO STDOUT WITH (FORMAT csv, HEADER true)
"""
"""How each coach is written, so that one man with two numbers is one here too, as in the sheets (IA-691)."""


class Line(NamedTuple):
    """A line of a club at a cut, and what it did afterwards."""

    weight: str
    key: str
    club: int
    cut: int
    distance: float
    stands_out: bool
    later: float
    matches: int
    gender: str
    league: int
    day: float


@dataclass(frozen=True)
class Task:
    league: int
    gender: str
    now: history.Season
    before: history.Season | None
    weights: tuple[str, ...]
    before_the_split: bool


# ── the data ──────────────────────────────────────────────────────────────────────────────────────

def _number(text: str) -> float | None:
    return float(text) if text else None


def _pair(a: str, b: str) -> tuple[float, float] | None:
    x, y = _number(a), _number(b)
    return None if x is None or y is None else (x, y)


def _id(text: str) -> int | None:
    return int(text) if text else None


def _who(folder: Path) -> dict[tuple[int, int], int]:
    """(club, number on its bench) -> the number that man goes by there. Without ``coaches.csv.gz`` - the export of 31 December has none - each number is a man."""
    if not (folder / "coaches.csv.gz").exists():
        return {}
    with gzip.open(folder / "coaches.csv.gz", "rt") as fh:
        known = [{**r, "born": date.fromisoformat(r["born"]) if r["born"] else None, "written": [x for x in r["written"].split("|") if x]} for r in csv.DictReader(fh)]
    with gzip.open(folder / "matches.csv.gz", "rt") as fh:
        rows = [{"home": int(r["home"]), "away": int(r["away"]), "kh": _id(r["kh"]), "ka": _id(r["ka"])} for r in csv.DictReader(fh)]
    return club_sheet_job.benches(rows, known)[0]


def load(folder: Path) -> tuple[dict[tuple[int, int], tuple[str, list[history.Played]]], dict[int, list[float]]]:
    """The matches of each domestic league and season, and the days each club played, any competition."""
    who = _who(folder)

    def coach(club: int, text: str) -> int | None:
        number = _id(text)
        return None if number is None else who.get((club, number), number)

    men: dict[tuple[int, str], frozenset[int]] = {}
    with gzip.open(folder / "elevens.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            men[(int(r["fixture_id"]), r["s"])] = frozenset(int(x) for x in r["men"].split())
    out: dict[tuple[int, int], tuple[str, list[history.Played]]] = {}
    days: list[tuple[int, int, float]] = []
    with gzip.open(folder / "matches.csv.gz", "rt") as fh:
        for r in csv.DictReader(fh):
            fixture, day, clubs = int(r["fixture"]), int(r["ko"]) / 86400, (int(r["home"]), int(r["away"]))
            days.append((*clubs, day))
            if r["kind"] != "domestic_league" or r["neutral"] == "1":
                continue
            half, yellow = _pair(r["hh"], r["ha"]), _pair(r["yh"], r["ya"])
            reds = (int(r["rh"] or 0), int(r["ra"] or 0))
            out.setdefault((int(r["league"]), int(r["season"])), (r["gender"], []))[1].append(history.Played(
                fixture, day, clubs, (int(r["gh"]), int(r["ga"])), None if half is None else (int(half[0]), int(half[1])), _pair(r["ch"], r["ca"]),
                None if yellow is None else (yellow[0] + reds[0], yellow[1] + reds[1]), _pair(r["xh"], r["xa"]), {"home": "home", "away": "away"}.get(r["g1s"]),  # type: ignore[arg-type]
                None if yellow is None else reds, (coach(clubs[0], r["kh"]), coach(clubs[1], r["ka"])), (men.get((fixture, "h"), frozenset()), men.get((fixture, "a"), frozenset()))))
    return out, history.days_of(days)


# ── the lines and what they did afterwards ────────────────────────────────────────────────────────

def _absences(s: history.Seen, after: cl.Sides, after_men: Sequence[frozenset[int]]) -> Iterable[tuple[cl.Seen, cl.After]]:
    """Each regular who missed enough matches, before and after the cut."""
    known, later = np.array([bool(x) for x in s.men]), np.array([bool(x) for x in after_men])
    if known.sum() < LINE_UPS or later.sum() < AFTER_LEAST:
        return
    starts: dict[int, int] = defaultdict(int)
    for x in s.men:
        for man in x:
            starts[man] += 1
    for man, times in starts.items():
        if times < cl.REGULAR * known.sum():
            continue
        found = cl.absent(cl.without(np.array([man in x for x in s.men]), known), s.club, s.league)
        then = None if found is None else cl.absent_later(cl.without(np.array([man in x for x in after_men]), later), after)
        if found is not None and then is not None:
            yield found, then


def lines_of(task: Task) -> list[Line]:
    """Every line of a league and season, at each cut."""
    out: list[Line] = []
    now = task.now
    if len(now.clubs) < history.MIN_CLUBS:
        return out
    for club in now.clubs:
        mine = now.rows_of(club)
        for cut in CUTS:
            if mine.size < cut + AFTER_LEAST:
                break
            when = float(now.sides.day[mine[cut - 1]])
            if task.before_the_split != (when < SPLIT):
                continue
            then = mine[cut:cut + AFTER]
            seen_so_far = now.until(when)
            thirds = cl.table(seen_so_far.sides)
            coming = cl.place(now.sides.take((now.sides.day > when) & (now.sides.day <= now.sides.day[then[-1]])), thirds)
            after, after_men = cl.place(now.sides.take(then), thirds), [now.men[i] for i in then]
            for name in task.weights:
                half_life = HALF_LIVES[name]
                s = history.seen(history.placed(seen_so_far), None if half_life is None else task.before, club, half_life or history.HALF_LIFE)

                def told(key: str, a: cl.Seen, b: cl.After, name: str = name, club: int = club, cut: int = cut, when: float = when) -> Line:
                    return Line(name, key, club, cut, a.distance, a.stands_out, b.distance, b.n, task.gender, task.league, when)

                for spec in cl.specs(s.league):
                    found = cl.seen(spec, s.club, s.league)
                    what = None if found is None else cl.later(spec, after, coming, s.club, s.league)
                    if found is not None and what is not None and np.isfinite(found.distance) and np.isfinite(what.distance):
                        out.append(told(spec.key, found, what))
                out += [told(cl.ABSENCE, a, b) for a, b in _absences(s, after, after_men)]
    return out


def all_lines(data: Mapping[tuple[int, int], tuple[str, list[history.Played]]], days: Mapping[int, Sequence[float]], weights: tuple[str, ...], *, before_the_split: bool,
              workers: int) -> list[Line]:
    built = {key: history.season(matches, days) for key, (_, matches) in data.items()}
    tasks = []
    for (league, season), now in sorted(built.items()):
        if (now.sides.day.min() >= SPLIT) if before_the_split else (now.sides.day.max() < SPLIT):
            continue
        old = built.get((league, season - 1))
        tasks.append(Task(league, data[(league, season)][0], now, None if old is None else history.placed(old), weights, before_the_split))
    if workers <= 1:
        return [line for task in tasks for line in lines_of(task)]
    with ProcessPoolExecutor(workers) as pool:
        return [line for part in pool.map(lines_of, tasks, chunksize=4) for line in part]


# ── how much remains ──────────────────────────────────────────────────────────────────────────────

def remains(lines: Sequence[Line]) -> dict[str, Any]:
    """R of the lines that stood out: what is still there afterwards, on the side it was, over what there was. Its 99 % interval draws whole clubs."""
    marked = [x for x in lines if x.stands_out]
    out: dict[str, Any] = {"lines": len(lines), "marked": len(marked), "clubs": len({x.club for x in marked})}
    if marked:
        place = {c: i for i, c in enumerate(sorted({x.club for x in marked}))}
        still, was = np.zeros(len(place)), np.zeros(len(place))
        for x in marked:
            still[place[x.club]] += x.matches * (1.0 if x.distance > 0 else -1.0) * x.later
            was[place[x.club]] += x.matches * abs(x.distance)
        draws = np.random.default_rng(SEED).multinomial(len(place), np.full(len(place), 1 / len(place)), size=DRAWS).astype(np.float64)
        rs = (draws @ still) / (draws @ was)
        out |= {"R": round(float(still.sum() / was.sum()), 3), "low": round(float(np.quantile(rs, 0.005)), 3), "high": round(float(np.quantile(rs, 0.995)), 3)}
    a, b = np.array([x.distance for x in lines]), np.array([x.later for x in lines])
    if a.size >= 30 and a.std() and b.std():
        out |= {"slope": round(float(((a - a.mean()) * (b - b.mean())).sum() / ((a - a.mean()) ** 2).sum()), 3), "correlation": round(float(np.corrcoef(a, b)[0, 1]), 3)}
    return out


def told(lines: Sequence[Line]) -> dict[str, dict[str, Any]]:
    of: dict[str, list[Line]] = defaultdict(list)
    for x in lines:
        of[x.key].append(x)
    return {key: remains(xs) for key, xs in sorted(of.items())}


def show(answer: Mapping[str, Mapping[str, Any]]) -> None:
    print(f"{'línea':20s} {'líneas':>7s} {'marcadas':>8s} {'clubes':>6s} {'R':>7s} {'bajo':>7s} {'alto':>7s} {'corr.':>6s}")
    for key, v in answer.items():
        print(f"{key:20s} {v['lines']:7d} {v['marked']:8d} {v['clubs']:6d} {v.get('R', NAN):7.3f} {v.get('low', NAN):7.3f} {v.get('high', NAN):7.3f} {v.get('correlation', NAN):6.3f}")


# ── invented leagues ──────────────────────────────────────────────────────────────────────────────

def invented(leagues: int, seasons: Sequence[int] = (2023, 2024), clubs: int = 18) -> tuple[dict[tuple[int, int], tuple[str, list[history.Played]]], dict[int, list[float]]]:
    """How good a club is goes on and everything else is chance: what a club makes and allows has to remain, and the goals of its matches being even has not."""
    rng = np.random.default_rng(5)
    data: dict[tuple[int, int], tuple[str, list[history.Played]]] = {}
    n = 0
    for league in range(leagues):
        ids = [1000 * (league + 1) + i for i in range(clubs)]
        attack, defence = rng.normal(0, 0.28, clubs), rng.normal(0, 0.28, clubs)
        for season in seasons:
            attack, defence = 0.7 * attack + rng.normal(0, 0.2, clubs), 0.7 * defence + rng.normal(0, 0.2, clubs)
            start, ring, rounds, matches = datetime(season, 8, 1, tzinfo=UTC).timestamp() / 86400, list(range(clubs)), [], []
            for _ in range(clubs - 1):
                rounds.append([(ring[i], ring[-1 - i]) for i in range(clubs // 2)])
                ring = [ring[0], ring[-1], *ring[1:-1]]
            for week, pairs in enumerate([*rounds, *([(b, a) for a, b in r] for r in rounds)]):
                for a, b in pairs:
                    n += 1
                    good = float(np.exp(0.45 + attack[a] - defence[b])), float(np.exp(0.15 + attack[b] - defence[a]))
                    goals = int(rng.poisson(good[0])), int(rng.poisson(good[1]))
                    first = None if sum(goals) == 0 else "home" if rng.random() < goals[0] / sum(goals) else "away"
                    matches.append(history.Played(n, start + 7 * week + float(rng.uniform(0, 0.4)), (ids[a], ids[b]), goals, (goals[0] // 2, goals[1] // 2),
                                                  (float(rng.poisson(5)), float(rng.poisson(5))), (float(rng.poisson(2)), float(rng.poisson(2))),
                                                  (good[0] * float(rng.gamma(9, 1 / 9)), good[1] * float(rng.gamma(9, 1 / 9))), first, (0, 0), (ids[a], ids[b])))  # type: ignore[arg-type]
            data[(league, season)] = ("men", matches)
    return data, history.days_of((*m.clubs, m.day) for _, ms in data.values() for m in ms)


# ── the four commands ─────────────────────────────────────────────────────────────────────────────

def export(out: Path, since: str) -> int:
    import psycopg

    from fbi.core.config import settings

    since = date.fromisoformat(since).isoformat()
    out.mkdir(parents=True, exist_ok=True)
    options = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=175000 -c work_mem=128MB"
    with psycopg.connect(settings.database.psycopg_url, options=options) as conn:
        for name, sql in (("matches", MATCHES_SQL), ("elevens", ELEVENS_SQL), ("coaches", COACHES_SQL)):
            path = out / f"{name}.csv.gz"
            with gzip.open(path, "wb", 6) as fh, conn.cursor() as cur, cur.copy(sql.replace("{since}", since)) as rows:
                for chunk in rows:
                    fh.write(bytes(chunk))
            print(path, hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest())
    return 0


def explore(folder: Path, out: Path, workers: int) -> int:
    lines = all_lines(*load(folder), tuple(HALF_LIVES), before_the_split=True, workers=workers)
    answer: dict[str, Any] = {}
    for name in HALF_LIVES:
        found = told([x for x in lines if x.weight == name])
        order = float(np.mean([found[k]["correlation"] for k in ORDER_BY]))
        answer[name] = {"order": round(order, 4), "lines": found}
        print(f"\n{name}: correlación media {order:.4f}")
        show(found)
    print("\nElegido:", max(answer, key=lambda k: float(answer[k]["order"])))
    out.write_text(json.dumps(answer, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def confirm(folder: Path, out: Path, workers: int, weight: str) -> int:
    lines = all_lines(*load(folder), (weight,), before_the_split=False, workers=workers)
    found = told(lines)
    sheets = {(x.club, x.league, x.day) for x in lines}
    print(f"Confirmación con {weight}: {len(lines)} líneas de {len(sheets)} hojas")
    show(found)
    out.write_text(json.dumps({"weight": weight, "sheets": len(sheets), "lines": found, "by_cut": {str(c): told([x for x in lines if x.cut == c]) for c in CUTS},
                               "by_gender": {g: told([x for x in lines if x.gender == g]) for g in ("men", "women")}}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("simulate", help="invented leagues: the sums have to give back what was put there").add_argument("--leagues", type=int, default=20)
    taken = sub.add_parser("export", help="on the server: the matches and the elevens, read only")
    taken.add_argument("--out", type=Path, required=True)
    taken.add_argument("--since", default="2023-07-01")
    for name in ("explore", "confirm"):
        p = sub.add_parser(name)
        p.add_argument("--data", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--workers", type=int, default=2)
        if name == "confirm":
            p.add_argument("--weight", choices=tuple(HALF_LIVES), default="6m")
    args = parser.parse_args(argv)
    if args.cmd == "simulate":
        show(told(all_lines(*invented(args.leagues), ("6m",), before_the_split=True, workers=1)))
        return 0
    if args.cmd == "export":
        return export(args.out, args.since)
    if args.cmd == "explore":
        return explore(args.data, args.out, args.workers)
    return confirm(args.data, args.out, args.workers, args.weight)


if __name__ == "__main__":
    sys.exit(main())
