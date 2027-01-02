"""Whether what the units of the picks rest on holds in matches nobody has seen (IA-722; the owner's ninth axis, 1 January 2027). Reading only, and three questions, each with its protocol.

    prices    SA-IA722-PRECIO     does a price that pays more than the houses say together go on leaving what it says? It is what ``stake-v2`` (``fbi.picks.ideas.units``) is made of, and it
                                  was found looking back: here it is asked of every selection of the matches to come, picks or not, because the picks alone would take years to say it.
    reasons   SA-IA722-RAZONES    of the picks: do the houses end up saying more of what we saw over them than the twentieth they say in general? If they do, a pick's reasons know something
                                  the price does not yet, and our difference deserves to weigh more in them.
    shares    SA-IA722-UNITS      of the picks: does sharing out 1, 0,5 and 0,25 leave, of every hundred staked, no less than one unit for each? It is asked of the unit each one is worth by
                                  itself, before the limits of its match, its competition and its day: a limit says nothing of a pick, and only makes the answer harder to hear.

A verdict publishes nothing: units for a reader are the owner's word (D8). What may be looked at before the day is HOW MANY there are (``progress``), never how they go."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.core.calendar import local_day

VERSION: Final = "units-forward-v1"
PRICES: Final = "SA-IA722-PRECIO"
REASONS: Final = "SA-IA722-RAZONES"
SHARES: Final = "SA-IA722-UNITS"
PAGE: Final = "forecast-v1"
DRAWS: Final = 2000
LOWEST, HIGHEST = 1.30, 3.00
LEAST_HOUSES: Final = 3
PRICES_ASKED: Final = (25_000, 50_000)
"""The selections of the first look, and of the one widening."""
PRICES_DAYS: Final = 60
IN_GENERAL: Final = 0.05
"""What the houses end up saying of our difference, in every selection: a twentieth."""
REASONS_ASKED: Final = (200, 400)
SHARES_ASKED: Final = (400, 800)
NOT_WORSE: Final = -4.0
"""The lower end of what sharing out leaves over one unit for each, in every hundred staked, may not reach this. The falls are told and do not decide: with units it always falls fewer, because
less is staked; with the same staked in all it falls as much or a little more, because it is staked in fewer picks."""
SEEDS: Final[Mapping[str, int]] = {PRICES: 20270103, REASONS: 20270104, SHARES: 20270105}

Verdict = Literal["pasa", "no_pasa", "inconcluso", "sin_muestra"]

PRICES_SQL: Final = """
SELECT DISTINCT ON (m.fixture_id, m.market_key, m.selection) m.fixture_id, f.kickoff_at, m.market_key, m.selection, m.p::float8 AS page, m.p_market_used::float8 AS houses,
       k.best_odds::float8 AS odds, k.n_bookmakers AS books, r.reg_goals_home AS gh, r.reg_goals_away AS ga
  FROM models.match_forecasts m
  JOIN core.fixtures f ON f.id = m.fixture_id
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN market.market_consensus k ON k.fixture_id = m.fixture_id AND k.market_key = m.market_key AND k.selection = m.selection AND k.line = m.line AND k.as_of = m.market_as_of
                                AND k.devig_method = 'shin'
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND m.version = %(page)s AND m.calibration = 'CALIBRATED' AND m.p_market_used IS NOT NULL AND m.known_at <= f.kickoff_at - interval '2 hours'
   AND (m.market_key IN ('1X2', 'BTTS') OR (m.market_key = 'OU' AND m.line = 2.5))
 ORDER BY m.fixture_id, m.market_key, m.selection, m.known_at DESC, m.id DESC
"""
"""Of each selection the page has a calibrated figure for, the last one made two hours or more before its match, with what the houses gave it then and the best price of that same moment."""
PICKS_SQL: Final = """
SELECT p.id, p.kickoff_at, p.p_page::float8 AS page, p.p_houses::float8 AS houses, (p.content->'stake'->>'units')::float8 AS units,
       (p.content->'stake'->>'weighed')::float8 AS weighed,
       jsonb_array_length(p.content->'layers_for') >= 3 AND jsonb_array_length(p.content->'layers_against') = 0 AS clear, res.status, res.profit_units::float8 AS each,
       res.closing_fair::float8 AS closing
  FROM intel.idea_picks p
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units, x.closing_fair FROM intel.idea_pick_results x WHERE x.pick_id = p.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) res ON true
 WHERE p.scope = 'pick' AND p.content->'stake'->>'rule' = %(rule)s AND p.content->'stake'->>'units' IS NOT NULL
 ORDER BY p.kickoff_at, p.id
"""


@dataclass(frozen=True, slots=True)
class Priced:
    """A selection with its price, what the houses and the page gave it at that moment, and whether it came true."""

    fixture_id: int
    day: date
    market: str
    page: float
    houses: float
    odds: float
    won: bool

    @property
    def over_houses(self) -> float:
        """What its price pays over what the houses say together."""
        return self.odds * self.houses - 1

    @property
    def profit(self) -> float:
        return self.odds - 1 if self.won else -1.0


@dataclass(frozen=True, slots=True)
class Given:
    """A pick with its unit whose match is over."""

    pick_id: int
    day: date
    page: float
    houses: float
    closing: float | None
    units: float
    """As it was given: held to the limits of its match, its competition and its day."""
    weighed: float
    """What it is worth by itself."""
    each: float
    """What one whole unit left."""
    clear: bool = False
    """Reasons of three layers or more, and nothing against it."""


def came_true(market: str, selection: str, home: int, away: int) -> bool:
    if market == "1X2":
        return {"Home": home > away, "Draw": home == away, "Away": away > home}[selection]
    if market == "OU":
        return (home + away > Decimal("2.5")) == (selection == "Over")
    return (home > 0 and away > 0) == (selection == "Yes")


def priced(rows: Iterable[Mapping[str, Any]]) -> list[Priced]:
    """The ones between 1,30 and 3,00 that three houses or more price. Pure."""
    return [Priced(int(r["fixture_id"]), local_day(r["kickoff_at"]), str(r["market_key"]), float(r["page"]), float(r["houses"]), float(r["odds"]),
                   came_true(str(r["market_key"]), str(r["selection"]), int(r["gh"]), int(r["ga"])))
            for r in rows if r["odds"] is not None and LOWEST <= float(r["odds"]) <= HIGHEST and int(r["books"] or 0) >= LEAST_HOUSES and 0 < float(r["houses"]) < 1]


def given(rows: Iterable[Mapping[str, Any]]) -> list[Given]:
    return [Given(int(r["id"]), local_day(r["kickoff_at"]), float(r["page"]), float(r["houses"]), None if r["closing"] is None else float(r["closing"]), float(r["units"]), float(r["weighed"]),
                  float(r["each"]), bool(r["clear"])) for r in rows if r["each"] is not None and r["status"] not in (None, "void", "pending") and r["houses"] is not None]


def read_prices(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> list[Priced]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PRICES_SQL, {"since": since, "until": until, "page": PAGE})
        return priced(cur.fetchall())


def read_picks(conn: psycopg.Connection[Any], *, rule: str) -> list[Given]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PICKS_SQL, {"rule": rule})
        return given(cur.fetchall())


# ── the sums ───────────────────────────────────────────────────────────────────────────────

def _solve(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float] | None:
    """Three equations by Cramer's rule; None when they say nothing. ``a``: the six different numbers of a symmetric matrix."""
    s00, s01, s02, s11, s12, s22 = a
    c00, c01, c02 = s11 * s22 - s12 * s12, s02 * s12 - s01 * s22, s01 * s12 - s02 * s11
    det = s00 * c00 + s01 * c01 + s02 * c02
    if abs(det) < 1e-18:
        return None
    c11, c12, c22 = s00 * s22 - s02 * s02, s01 * s02 - s00 * s12, s00 * s11 - s01 * s01
    return ((c00 * b[0] + c01 * b[1] + c02 * b[2]) / det, (c01 * b[0] + c11 * b[1] + c12 * b[2]) / det, (c02 * b[0] + c12 * b[1] + c22 * b[2]) / det)


def _ends(found: list[float]) -> tuple[float, float]:
    found.sort()
    return found[int(0.025 * len(found))], found[max(0, int(0.975 * len(found)) - 1)]


def worth(rows: Sequence[Priced], *, seed: int, draws: int = DRAWS) -> dict[str, dict[str, float]]:
    """What a selection leaves = a + b · (what its price pays over the houses) + c · (what the page sees over them, at that price), each match-day drawn whole again for the interval. ``b`` is 1
    when the houses are right; ``c``, when the page is."""
    days: dict[date, list[float]] = defaultdict(lambda: [0.0] * 9)
    for r in rows:
        x1, x2, y = r.over_houses, r.odds * (r.page - r.houses), r.profit
        w = 1 / (r.odds ** 2 * r.houses * (1 - r.houses))
        for i, v in enumerate((w, w * x1, w * x2, w * x1 * x1, w * x1 * x2, w * x2 * x2, w * y, w * x1 * y, w * x2 * y)):
            days[r.day][i] += v
    each, rng = list(days.values()), random.Random(seed)

    def fit(some: Iterable[list[float]]) -> tuple[float, float, float] | None:
        total = [sum(v) for v in zip(*some, strict=True)]
        return _solve(total[:6], total[6:])

    point = fit(each)
    if point is None or len(each) < 2:
        raise ValueError("these selections say nothing of their price")
    again = [s for _ in range(draws) if (s := fit(rng.choices(each, k=len(each)))) is not None]
    return {name: {"value": round(point[i], 3), "low": round(low, 3), "high": round(high, 3)} for i, name in enumerate(("a", "price", "ours")) for low, high in (_ends([s[i] for s in again]),)}


def share(rows: Sequence[Given], *, seed: int, draws: int = DRAWS) -> tuple[float, float, float]:
    """How much of what we saw over the houses they ended up saying, with its interval by days: 1 is all of it."""
    days: dict[date, list[float]] = defaultdict(lambda: [0.0, 0.0])
    for r in rows:
        if r.closing is not None:
            days[r.day][0] += (r.page - r.houses) * (r.closing - r.houses)
            days[r.day][1] += (r.page - r.houses) ** 2
    return _ratio(list(days.values()), seed=seed, draws=draws)


def _ratio(each: list[list[float]], *, seed: int, draws: int) -> tuple[float, float, float]:
    top, bottom = (sum(d[i] for d in each) for i in (0, 1))
    if bottom <= 0 or len(each) < 2:
        raise ValueError("these picks say nothing of it")
    rng, again = random.Random(seed), []
    for _ in range(draws):
        drawn = rng.choices(each, k=len(each))
        if (b := sum(d[1] for d in drawn)) > 0:
            again.append(sum(d[0] for d in drawn) / b)
    low, high = _ends(again)
    return top / bottom, low, high


def fall(results: Iterable[float]) -> float:
    """The most that was lost from a high, one result after another."""
    at = top = worst = 0.0
    for x in results:
        at += x
        top = max(top, at)
        worst = max(worst, top - at)
    return worst


def _less(rows: Sequence[Given], unit: Callable[[Given], float], *, seed: int, draws: int) -> tuple[float, float, float]:
    """What is left of every hundred staked with a unit for each pick, less what one unit for each leaves, with its interval by days."""
    days: dict[date, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for r in rows:
        d, u = days[r.day], unit(r)
        d[0] += u * r.each
        d[1] += u
        d[2] += r.each
        d[3] += 1
    each, rng = list(days.values()), random.Random(seed)

    def less(some: Sequence[list[float]]) -> float | None:
        mine, out, flat, n = (sum(d[i] for d in some) for i in range(4))
        return None if out <= 0 or n <= 0 else 100 * (mine / out - flat / n)

    point = less(each)
    if point is None or len(each) < 2:
        raise ValueError("these picks say nothing of it")
    low, high = _ends([x for _ in range(draws) if (x := less(rng.choices(each, k=len(each)))) is not None])
    return round(point, 2), round(low, 2), round(high, 2)


def _way(rows: Sequence[Given], unit: Callable[[Given], float]) -> dict[str, float]:
    """How a way of sharing out went: what was staked, what it left, the deepest fall, and the same fall had as much been staked as with one unit for each."""
    results, staked = [unit(r) * r.each for r in rows], sum(unit(r) for r in rows)
    deep = fall(results)
    return {"staked": round(staked, 2), "profit": round(sum(results), 2), "fall": round(deep, 2), "fall_same_staked": round(deep * len(rows) / staked, 2) if staked else 0.0}


def sharing(rows: Sequence[Given], *, seed: int, draws: int = DRAWS) -> dict[str, Any]:
    """``difference``: of the unit each is worth by itself, which decides. ``given``: of the one it was given with, limits and all. And how each way went, ``one`` being one unit for each."""
    point, low, high = _less(rows, lambda r: r.weighed, seed=seed, draws=draws)
    given_ = _less(rows, lambda r: r.units, seed=seed, draws=draws) if any(r.units for r in rows) else None
    return {"difference": point, "low": low, "high": high, "given": given_,
            "ways": {"weighed": _way(rows, lambda r: r.weighed), "units": _way(rows, lambda r: r.units), "one": _way(rows, lambda _: 1.0)}}


# ── how many there are, and the verdicts ─────────────────────────────────────────────────────────

def whole_days(rows: Sequence[Priced], asked: int) -> list[Priced] | None:
    """The selections of the first day on which there are as many as asked and days enough, and of the ones before it: the same whenever it is looked at. None: not yet. Pure."""
    days: dict[date, list[Priced]] = defaultdict(list)
    for r in rows:
        days[r.day].append(r)
    out: list[Priced] = []
    for n, day in enumerate(sorted(days), start=1):
        out += days[day]
        if n >= PRICES_DAYS and len(out) >= asked:
            return out
    return None


def progress(prices: Sequence[Priced], picks: Sequence[Given]) -> dict[str, dict[str, int]]:
    """How many there are, and nothing of how they go."""
    return {PRICES: {"selections": len(prices), "days": len({p.day for p in prices}), "asked": PRICES_ASKED[0], "asked_days": PRICES_DAYS},
            REASONS: {"picks": sum(p.closing is not None for p in picks), "asked": REASONS_ASKED[0]}, SHARES: {"picks": len(picks), "asked": SHARES_ASKED[0]}}


def judge_prices(rows: Sequence[Priced], *, widened: bool = False, draws: int = DRAWS) -> dict[str, Any]:
    """SA-IA722-PRECIO. Pure."""
    out: dict[str, Any] = {"version": VERSION, "protocol": PRICES, "selections": len(rows), "days": len({r.day for r in rows})}
    sample = whole_days(rows, PRICES_ASKED[widened])
    if sample is None:
        return {**out, "verdict": "sin_muestra"}
    out |= {"selections": len(sample), "days": len({r.day for r in sample}), "until": max(r.day for r in sample).isoformat()}
    told = worth(sample, seed=SEEDS[PRICES], draws=draws)
    verdict: Verdict = "pasa" if told["price"]["low"] > 0 else "no_pasa" if told["price"]["high"] < 0.5 else "inconcluso"
    return {**out, "verdict": verdict, **told, "by_price": by(sample, lambda r: "1" if r.over_houses >= 0 else "0.5" if r.over_houses >= -0.02 else "0.25")}


def by(rows: Sequence[Priced], key: Callable[[Priced], str]) -> dict[str, dict[str, float | int]]:
    """What is left of every hundred staked, by how much the price pays over the houses. Told beside the verdict: it does not decide."""
    groups: dict[str, list[Priced]] = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    return {k: {"selections": len(v), "left": round(100 * sum(r.profit for r in v) / len(v), 1)} for k, v in sorted(groups.items(), reverse=True)}


def _said(rows: Sequence[Given]) -> float | None:
    bottom = sum((r.page - r.houses) ** 2 for r in rows)
    return round(sum((r.page - r.houses) * ((r.closing or r.houses) - r.houses) for r in rows) / bottom, 3) if bottom else None


def _by_reasons(rows: Sequence[Given], told: Callable[[Sequence[Given]], float | None]) -> dict[str, dict[str, float | int | None]]:
    """The ones with reasons of three layers or more and nothing against, and the others. Told beside the verdict: it does not decide."""
    groups = {"clear": [r for r in rows if r.clear], "others": [r for r in rows if not r.clear]}
    return {k: {"picks": len(v), "told": told(v) if v else None} for k, v in groups.items()}


def judge_reasons(rows: Sequence[Given], *, widened: bool = False, draws: int = DRAWS) -> dict[str, Any]:
    """SA-IA722-RAZONES, of the first picks with a closing price, in the order of their matches. Pure."""
    whole, asked = [r for r in rows if r.closing is not None], REASONS_ASKED[widened]
    out: dict[str, Any] = {"version": VERSION, "protocol": REASONS, "picks": len(whole)}
    if len(whole) < asked:
        return {**out, "verdict": "sin_muestra"}
    value, low, high = share(whole[:asked], seed=SEEDS[REASONS], draws=draws)
    verdict: Verdict = "pasa" if low > IN_GENERAL else "no_pasa" if high < IN_GENERAL or value <= IN_GENERAL else "inconcluso"
    return {**out, "picks": asked, "verdict": verdict, "share": round(value, 3), "low": round(low, 3), "high": round(high, 3), "by_reasons": _by_reasons(whole[:asked], _said)}


def judge_shares(rows: Sequence[Given], *, widened: bool = False, draws: int = DRAWS) -> dict[str, Any]:
    """SA-IA722-UNITS, of the first picks, in the order of their matches. Pure."""
    asked = SHARES_ASKED[widened]
    out: dict[str, Any] = {"version": VERSION, "protocol": SHARES, "picks": len(rows)}
    if len(rows) < asked:
        return {**out, "verdict": "sin_muestra"}
    told = sharing(rows[:asked], seed=SEEDS[SHARES], draws=draws)
    verdict: Verdict = "pasa" if told["low"] > NOT_WORSE else "no_pasa" if told["high"] < 0 else "inconcluso"
    return {**out, "picks": asked, "verdict": verdict, **told, "by_reasons": _by_reasons(rows[:asked], lambda v: round(100 * sum(r.each for r in v) / len(v), 1))}
