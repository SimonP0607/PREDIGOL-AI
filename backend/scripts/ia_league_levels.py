"""How well the figures with no price do, league by league (IA-617, AD-B15): the measurement of ``outcome-cal-v2`` and the leagues that stay quiet.

    python -m scripts.ia_league_levels export OUT.npz                      # every finished match of the followed leagues since July 2022 (read-only)
    python -m scripts.ia_league_levels walk IN.npz OUT.pkl --from D --to D  # what each model would have said of each match the Monday of its week
    python -m scripts.ia_league_levels judge IN.npz WALK.pkl --from D --to D [--table T.json] [--write AT]

``export`` is the only one that reads the database. ``walk`` refits the production models every week with what was known by then: goals with the
time-weighted Poisson of ``fbi.models.goals``, one league at a time, and who wins with the Elo of every match and its ordered logit. ``judge`` corrects what
they said week by week with the calibrators as production fits them - ``fbi.research.outcome_cal`` (v1) and ``fbi.outcomecal.levels`` (v2) -, gives the
verdict of AD-B15 and tells each league apart; ``--write AT`` puts the leagues that are off, of either version, in ``fbi/outcomecal/leagues.json``, which is
what keeps a figure from being said in them. A year that judges is never the one a shape was chosen on: AD-B15 says which is which. Who wins is judged
where it is said, in the matches of a league (``levels.LEAGUES_ONLY``, IA-619).
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from fbi.features.elo import EloBook
from fbi.market import reader_lines as rl
from fbi.models.elo_ologit import OLogitObs, fit_ologit
from fbi.models.goals import GoalObs, fit_goal_model
from fbi.outcomecal import levels, store
from fbi.research import outcome_cal as oc
from fbi.research import protocol
from fbi.research.seal_b03 import DAY_TZ, MAX_ECE, ece, interval

Rows = NDArray[np.int64]
SINCE: Final = datetime(2022, 7, 1, tzinfo=UTC)
WEEK: Final = 7 * 86400
SETTLE: Final = int(oc.SETTLE.total_seconds())
LEAD: Final = 5
"""Weeks said before the first one judged: the calibrators need their 28 days."""
XI: Final = 0.002
PENALTY: Final = 1.0
HISTORY: Final = 730 * 86400
MIN_MATCHES: Final = 100
MAX_TEAMS: Final = 250
MIN_RATED: Final = 10
OLOGIT_SINCE: Final = int(datetime(2023, 7, 1, tzinfo=UTC).timestamp())
FID, KICK, COMP, HOME, AWAY, GH, GA, NEUTRAL = 0, 1, 2, 4, 5, 6, 7, 10
MARKETS: Final = tuple(t.market for t in store.TARGETS_LEVELS)
FIRST_BATCH: Final = 14
"""The tier of the 43 leagues of IA-604's first batch: AD-B15 asks for their calibration apart."""


def export(args: argparse.Namespace) -> int:
    import psycopg

    from fbi.core.config import settings
    from fbi.features.data import load_matches
    from fbi.predictions.spec import current_spec

    with psycopg.connect(settings.database.psycopg_url, options="-c default_transaction_read_only=on") as conn:
        ids = [int(r[0]) for r in conn.execute("SELECT id FROM core.competitions WHERE is_tracked").fetchall()]
        found = [m for m in load_matches(conn, competition_ids=ids) if m.kickoff_at >= SINCE and m.has_result]
        rows = np.array([[m.fixture_id, int(m.kickoff_at.timestamp()), m.competition_id, m.season, m.home_team_id, m.away_team_id, m.settle_home,
                          m.settle_away, -1, -1, int(m.is_neutral)] for m in found], dtype=np.int64)
        comps = [dict(zip(("id", "liga", "name", "country", "tier", "type"), r, strict=True)) for r in conn.execute(
            "SELECT id, provider_league_id, name, country, tier, competition_type FROM core.competitions WHERE is_tracked").fetchall()]
        spec = current_spec(conn)
        conn.rollback()
    if spec is None:
        raise SystemExit("no models in production: there is nothing to measure")
    meta = {"comps": comps, "spec": {"competition_ids": list(spec.competition_ids)}}
    np.savez_compressed(args.out, rows=rows, meta=np.array(json.dumps(meta, ensure_ascii=False)))
    print(f"{len(rows)} matches of {len(comps)} competitions", file=sys.stderr)
    return 0


def load(path: str) -> tuple[Rows, dict[str, Any]]:
    z = np.load(path, allow_pickle=False)
    rows: Rows = z["rows"]
    return rows[np.lexsort((rows[:, FID], rows[:, KICK]))], json.loads(str(z["meta"]))


def stamp_of(day: date) -> int:
    return int(datetime.combine(day, time(0), UTC).timestamp())


def mondays(first: date, last: date, *, lead: int = 0) -> Iterator[int]:
    """The Monday that opens each week between two days, both in; ``lead`` weeks before the first too."""
    day = first - timedelta(days=first.weekday() + 7 * lead)
    while day <= last:
        yield stamp_of(day)
        day += timedelta(days=7)


# -- what the models would have said ----------------------------------------------------------------------------------------------------------------


def goals_of(rows: Rows, weeks: Sequence[int]) -> dict[int, dict[str, dict[str, float]]]:
    """One league: the goals model of each week, and what it says of the week's matches."""
    out: dict[int, dict[str, dict[str, float]]] = {}
    for cut in weeks:
        due = rows[(rows[:, KICK] >= cut) & (rows[:, KICK] < cut + WEEK)]
        past = rows[(rows[:, KICK] <= cut - SETTLE) & (rows[:, KICK] >= cut - HISTORY)]
        if not len(due) or len(past) < MIN_MATCHES or len({*past[:, HOME].tolist(), *past[:, AWAY].tolist()}) > MAX_TEAMS:
            continue
        weight = np.exp(-XI * (cut - past[:, KICK]) / 86400)
        model = fit_goal_model([GoalObs(int(r[HOME]), int(r[AWAY]), int(r[GH]), int(r[GA]), weight=float(w), neutral=bool(r[NEUTRAL]))
                                for r, w in zip(past, weight, strict=True)], kind="poisson", xi=XI, penalty=PENALTY, with_covariance=False)
        if not model.converged:
            continue
        for r in due:
            home, away = int(r[HOME]), int(r[AWAY])
            if not (model.knows(home) and model.knows(away)):
                continue
            m, _, _ = model.score_matrix(home, away, neutral=bool(r[NEUTRAL]))
            i, j = np.indices(m.shape)
            m = m / m.sum()
            over, both = float(m[i + j > 2.5].sum()), float(m[(i > 0) & (j > 0)].sum())
            out[int(r[FID])] = {"OU": {"Over": over, "Under": 1.0 - over}, "BTTS": {"Yes": both, "No": 1.0 - both},
                                "1X2": {"Home": float(m[i > j].sum()), "Draw": float(m[i == j].sum()), "Away": float(m[i < j].sum())}}
    return out


def elo_of(rows: Rows, weeks: Sequence[int], fitted_on: set[int]) -> dict[int, dict[str, float]]:
    """Every match in its order: the Elo before it, and who wins with the ordered logit of its week."""
    book, played = EloBook(), defaultdict[int, int](int)
    before: dict[int, tuple[float, int]] = {}
    for r in rows:
        home, away = int(r[HOME]), int(r[AWAY])
        before[int(r[FID])] = (book.rating(home) - book.rating(away), min(played[home], played[away]))
        book.update(home, away, int(r[GH]), int(r[GA]), neutral=bool(r[NEUTRAL]))
        played[home] += 1
        played[away] += 1
    base = rows[(rows[:, KICK] >= OLOGIT_SINCE) & np.isin(rows[:, COMP], sorted(fitted_on))]
    out: dict[int, dict[str, float]] = {}
    for cut in weeks:
        model = fit_ologit([OLogitObs(before[int(r[FID])][0], bool(r[NEUTRAL]), 2 if r[GH] > r[GA] else 1 if r[GH] == r[GA] else 0)
                            for r in base[base[:, KICK] <= cut - SETTLE]])
        for r in rows[(rows[:, KICK] >= cut) & (rows[:, KICK] < cut + WEEK)]:
            gap, known = before[int(r[FID])]
            if known >= MIN_RATED:
                out[int(r[FID])] = dict(zip(("Home", "Draw", "Away"), (float(p) for p in model.predict(gap, neutral=bool(r[NEUTRAL]))), strict=True))
    return out


def walk(args: argparse.Namespace) -> int:
    rows, meta = load(args.data)
    weeks = list(mondays(args.first, args.last, lead=LEAD))
    leagues = [rows[rows[:, COMP] == c] for c in np.unique(rows[rows[:, KICK] >= weeks[0], COMP])]
    leagues.sort(key=len, reverse=True)
    goals: dict[int, dict[str, dict[str, float]]] = {}
    with ProcessPoolExecutor(args.jobs) as pool:
        for found in pool.map(goals_of, leagues, [weeks] * len(leagues)):
            goals.update(found)
    elo = elo_of(rows, weeks, {int(c) for c in meta["spec"]["competition_ids"]})
    Path(args.out).write_bytes(pickle.dumps({"goals": goals, "elo": elo}))
    print(f"{len(goals)} matches with goals, {len(elo)} with Elo, {len(weeks)} weeks", file=sys.stderr)
    return 0


# -- what the calibrators would have made of it -------------------------------------------------------------------------------------------------------


def outcome_of(market: str, row: NDArray[np.int64]) -> str:
    home, away = int(row[GH]), int(row[GA])
    if market == "OU":
        return "Over" if home + away > 2 else "Under"
    if market == "BTTS":
        return "Yes" if home > 0 and away > 0 else "No"
    return "Home" if home > away else "Draw" if home == away else "Away"


def seen_by(rows: Rows, market: str, cut: int) -> dict[int, dict[str, int]]:
    """How often each outcome happened in each league in the days a level is read from (``levels.SEEN_SQL``)."""
    past = rows[(rows[:, KICK] < cut - SETTLE) & (rows[:, KICK] >= cut - levels.DAYS * 86400)]
    out: dict[int, dict[str, int]] = {}
    for r in past:
        of = out.setdefault(int(r[COMP]), {})
        o = outcome_of(market, r)
        of[o] = of.get(o, 0) + 1
    return out


class Said:
    """What was said of the matches of a market by each figure, aligned with what happened."""

    def __init__(self, market: str) -> None:
        self.market = market
        self.rows: list[NDArray[np.int64]] = []
        self.figures: dict[str, list[Mapping[str, float]]] = defaultdict(list)

    def add(self, row: NDArray[np.int64], figures: Mapping[str, Mapping[str, float]]) -> None:
        self.rows.append(row)
        for name, p in figures.items():
            self.figures[name].append(p)

    def within(self, competitions: set[int]) -> Said:
        """The same, of the matches of these competitions alone."""
        out = Said(self.market)
        for i, r in enumerate(self.rows):
            if int(r[COMP]) in competitions:
                out.add(r, {name: figures[i] for name, figures in self.figures.items()})
        return out


def corrected(rows: Rows, said: Mapping[str, Mapping[int, Any]], market: str, first: date, last: date) -> Said:
    """Week by week, the model's own figure (``raw``), ``outcome-cal-v1``'s (``v1``; not in who wins), ``outcome-cal-v2``'s (``v2``) and the league's own
    frequency (``level``), each with what was known on Monday."""
    t = store.target(market, 2.5 if market == "OU" else 0.0, store.VERSION_LEVELS)
    two = market == "1X2"
    known = [r for r in rows if int(r[FID]) in said["goals"] and (not two or int(r[FID]) in said["elo"])]
    kicks = np.array([int(r[KICK]) for r in known])
    out = Said(market)

    def models(fid: int) -> tuple[dict[str, float], ...]:
        return (said["elo"][fid], said["goals"][fid]["1X2"]) if two else (said["goals"][fid][market],)

    begin, end = stamp_of(first), stamp_of(last + timedelta(days=1))
    for cut in mondays(first, last):
        at = datetime.fromtimestamp(cut, UTC)
        train = [known[i] for i in np.flatnonzero((kicks < cut - SETTLE) & (kicks >= cut - int(oc.WINDOW.total_seconds())))]
        due = [known[i] for i in np.flatnonzero((kicks >= max(cut, begin)) & (kicks < min(cut + WEEK, end)))]
        if not due:
            continue
        level = levels.levels_of(market, seen_by(rows, market, cut))
        days = {int(r[FID]): datetime.fromtimestamp(int(r[KICK]), DAY_TZ).date() for r in train}
        fitted = levels.fit_one(t, [levels.Match(int(r[FID]), int(r[COMP]), days[int(r[FID])],
                                                 tuple(levels.log_odds(market, p) for p in models(int(r[FID]))), outcome_of(market, r)) for r in train],
                                level, known_at=at)
        old = None if two else oc.fit([oc.Obs(int(r[FID]), market, t.line, at, days[int(r[FID])], days[int(r[FID])], t.hours, "poisson", False,
                                              outcome_of(market, r), models(int(r[FID]))[0]) for r in train], t.spec)
        if fitted.weights is None or (old is None and not two):
            continue
        for r in due:
            own = models(int(r[FID]))
            here = level.of(int(r[COMP]))
            figures: dict[str, Mapping[str, float]] = {
                "raw": own[0], "v2": levels.say(market, fitted.weights, here, [levels.log_odds(market, p) for p in own]),
                "level": levels.say(market, levels.Weights((0.0,) * len(here), 1.0, (0.0,)), here, [here])}
            if old is not None:
                figures["v1"] = oc.apply(old, t.spec, own[0])
            out.add(r, figures)
    return out


def loss(figures: Sequence[Mapping[str, float]], happened: Sequence[str]) -> NDArray[np.float64]:
    return np.array([-math.log(max(p[o], 1e-9)) for p, o in zip(figures, happened, strict=True)])


def thousandths(diff: NDArray[np.float64], days: Sequence[date], at: NDArray[np.int64], seed: int) -> list[float]:
    """The mean of a paired difference and its 95 % interval by whole days, in thousandths."""
    i = interval([float(diff[k]) for k in at], [days[k] for k in at], seed=seed)
    return [] if i is None else [round(1000 * v, 2) for v in (i.mean, i.low, i.high)]


def by_league(said: Said, name: str) -> dict[int, dict[str, Any]]:
    """Each league with what a figure said of its matches, what happened and whether it is off (``rl.out_of_step``, any outcome)."""
    where: dict[int, list[int]] = defaultdict(list)
    for i, r in enumerate(said.rows):
        where[int(r[COMP])].append(i)
    out: dict[int, dict[str, Any]] = {}
    for c, idx in where.items():
        figures = [said.figures[name][i] for i in idx]
        happened = [outcome_of(said.market, said.rows[i]) for i in idx]
        told: dict[str, Any] = {}
        off = False
        for s in figures[0]:
            expected = sum(p[s] for p in figures)
            error = math.sqrt(sum(p[s] * (1.0 - p[s]) for p in figures))
            seen = happened.count(s)
            off = off or rl.out_of_step(len(idx), round(seen / expected, 4), round(error / expected, 4))
            told[s] = {"said": round(expected / len(idx), 4), "happened": round(seen / len(idx), 4), "error": round(error / len(idx), 4)}
        out[c] = {"matches": len(idx), "off": off, "outcomes": told}
    return out


def verdict(said: Said, *, first_batch: set[int], seed: int) -> dict[str, Any]:
    """AD-B15 on a market: the three conditions, and the same numbers in the leagues of the first batch and in the others."""
    happened = [outcome_of(said.market, r) for r in said.rows]
    days = [datetime.fromtimestamp(int(r[KICK]), DAY_TZ).date() for r in said.rows]
    today = "raw" if said.market == "1X2" else "v1"
    diff = loss(said.figures["v2"], happened) - loss(said.figures[today], happened)
    beside = loss(said.figures["v2"], happened) - loss(said.figures["level"], happened)
    batch = np.array([int(r[COMP]) in first_batch for r in said.rows])
    out: dict[str, Any] = {}
    for name, keep in (("all", np.ones(len(batch), dtype=bool)), ("first_batch", batch), ("others", ~batch)):
        at = np.flatnonzero(keep)
        if not len(at):
            continue
        out[name] = {"matches": len(at), "against_today": thousandths(diff, days, at, seed),
                     "against_the_frequency": thousandths(beside, days, at, seed),
                     "ece": {s: round(ece([float(happened[i] == s) for i in at], [said.figures["v2"][i][s] for i in at]), 4)
                             for s in said.figures["v2"][0]}}
        for version in ("v2", today):
            leagues = {c: v for c, v in by_league(said, version).items() if v["matches"] >= rl.LEAGUE_LIMITS["matches"] and
                       (name == "all" or (c in first_batch) == (name == "first_batch"))}
            out[name][f"leagues_off_{version}"] = [sum(v["off"] for v in leagues.values()), len(leagues)]
    whole = out["all"]
    out["PASA"] = bool(whole["against_today"][2] < 0 and max(whole["ece"].values()) <= MAX_ECE
                       and max(out.get("first_batch", whole)["ece"].values()) <= MAX_ECE
                       and whole["leagues_off_v2"][0] <= 0.05 * whole["leagues_off_v2"][1])
    return out


def judge(args: argparse.Namespace) -> int:
    rows, meta = load(args.data)
    said = pickle.loads(Path(args.walk).read_bytes())
    comps = {int(c["id"]): c for c in meta["comps"]}
    batch = {i for i, c in comps.items() if c["tier"] == FIRST_BATCH}
    p = protocol.require(store.PROTOCOL_LEVELS)
    report: dict[str, Any] = {"protocol": protocol.stamp(p.key), "window": [args.first.isoformat(), args.last.isoformat()], "markets": {}}
    table: dict[int, dict[str, Any]] = {}
    quiet: list[dict[str, Any]] = []
    of_a_league = {i for i, c in comps.items() if levels.is_league(int(c["liga"]))}
    for market in MARKETS:
        found = corrected(rows, said, market, args.first, args.last)
        if market in levels.LEAGUES_ONLY:
            found = found.within(of_a_league)
        report["markets"][market] = verdict(found, first_batch=batch, seed=p.seed)
        line = store.target(market, 2.5 if market == "OU" else 0.0, store.VERSION_LEVELS).line
        for version, name in ((store.VERSION, "v1"), (store.VERSION_LEVELS, "v2")):
            if name not in found.figures:
                continue
            for c, v in by_league(found, name).items():
                table.setdefault(c, {"league": comps[c]["liga"], "name": comps[c]["name"], "country": comps[c]["country"],
                                     "first_batch": c in batch}).setdefault(market, {})[name] = v
                if v["off"]:
                    quiet.append({"version": version, "market": market, "line": line, "competition": c, "league": comps[c]["liga"],
                                  "matches": v["matches"], "outcomes": v["outcomes"]})
    print(json.dumps(report, ensure_ascii=False, indent=1))
    if args.table:
        Path(args.table).write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")
    if args.write:
        quiet.sort(key=lambda q: (q["version"], q["market"], q["competition"]))
        levels.FILE.write_text(json.dumps({"measured_at": args.write, "window": report["window"], "limits": dict(rl.LEAGUE_LIMITS), "quiet": quiet},
                                          ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ia_league_levels", description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    e = sub.add_parser("export", help="the matches, from the database (read-only)")
    e.add_argument("out")
    w = sub.add_parser("walk", help="what the models would have said each Monday")
    w.add_argument("data")
    w.add_argument("out")
    w.add_argument("--jobs", type=int, default=2)
    j = sub.add_parser("judge", help="AD-B15's verdict and each league apart")
    j.add_argument("data")
    j.add_argument("walk")
    j.add_argument("--table", help="also write each league's numbers here")
    j.add_argument("--write", metavar="AT", help="write the leagues that are off, measured at this moment")
    for p in (w, j):
        p.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
        p.add_argument("--to", dest="last", type=date.fromisoformat, required=True)
    args = parser.parse_args(argv)
    commands: dict[str, Callable[[argparse.Namespace], int]] = {"export": export, "walk": walk, "judge": judge}
    return commands[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
