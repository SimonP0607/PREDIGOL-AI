"""Does the page hit more when its figure is renewed with the prices of now? (IA-715, protocol SA-IA715-HORA). Of each match played since the shadow version is written, the last
figure of ``forecast-v1`` before the kick-off and the last of ``forecast-v1-fresh``, against what happened. Reading only.

It follows SA-IA713-ULTIMA-HORA, that asked the same of five weeks already played, with its rule written before, and passed. This one confirms it in matches nobody has seen and with the
figure the product itself wrote, not one worked out again: that is why it asks for less, and says so in its rule. What decides is who wins, where the gain was; the 2.5 goals may not get
worse. A verdict publishes nothing: that is the owner's word.

The one thing looked at before its day is HOW MANY matches there are (``progress``), never how they go."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.core.calendar import DAY_TZ
from fbi.research.exp_protocol import day_bootstrap_ci

VERSION: Final = "fresh-figure-v1"
PROTOCOL: Final = "SA-IA715-HORA"
PAGE: Final = "forecast-v1"
FRESH: Final = "forecast-v1-fresh"
CALIBRATED: Final = "CALIBRATED"
"""As ``fbi.forecasting`` writes them, said here again as the other measures of the shadow versions do: this package does not import that one (a test holds them equal)."""
RESULT, GOALS = ("1X2", Decimal(0)), ("OU", Decimal("2.5"))
OUTCOMES: Final[Mapping[tuple[str, Decimal], frozenset[str]]] = {RESULT: frozenset(("Home", "Draw", "Away")), GOALS: frozenset(("Over", "Under"))}
MIN_MATCHES: Final = 400
MIN_DAYS: Final = 14
WIDENED: Final = 800
"""The one widening, when the first look is not conclusive."""
NOT_WORSE: Final = {RESULT: 2.0, GOALS: 4.0}
"""The upper end of the interval of each market may not reach this, in thousandths of loss a match."""
MOVED: Final = 0.015
SEED: Final = 20270102

Verdict = Literal["pasa", "no_pasa", "inconcluso", "sin_muestra"]

ROWS_SQL: Final = """
WITH f AS (
    SELECT fx.id, fx.kickoff_at, COALESCE(r.reg_goals_home, r.goals_home) AS gh, COALESCE(r.reg_goals_away, r.goals_away) AS ga
      FROM core.fixtures fx JOIN core.fixture_results r ON r.fixture_id = fx.id
     WHERE fx.status_group = 'finished' AND fx.kickoff_at >= %(since)s AND fx.kickoff_at < %(until)s
), last AS (
    SELECT f.*, mk.market_key, mk.line, v.version,
           (SELECT max(m.known_at) FROM models.match_forecasts m
             WHERE m.fixture_id = f.id AND m.version = v.version AND m.market_key = mk.market_key AND m.line = mk.line AND m.known_at < f.kickoff_at) AS said_at
      FROM f CROSS JOIN (VALUES ('1X2', 0::numeric), ('OU', 2.5::numeric)) AS mk (market_key, line) CROSS JOIN (VALUES (%(page)s), (%(fresh)s)) AS v (version)
)
SELECT l.id AS fixture_id, l.kickoff_at, l.gh, l.ga, l.market_key, l.line, l.version, m.selection, m.calibration, m.p::float8 AS p, m.p_market_used::float8 AS houses
  FROM last l JOIN models.match_forecasts m ON m.fixture_id = l.id AND m.version = l.version AND m.market_key = l.market_key AND m.line = l.line AND m.known_at = l.said_at
 WHERE l.gh IS NOT NULL AND l.ga IS NOT NULL
 ORDER BY l.id, l.market_key, l.version, m.selection
"""


@dataclass(frozen=True, slots=True)
class Pair:
    """One market of one match: what the page said last, what it would have said with the prices of now, and what happened."""

    fixture_id: int
    day: date
    market: tuple[str, Decimal]
    outcome: str
    page: Mapping[str, float]
    fresh: Mapping[str, float]
    fell: Mapping[str, float]
    """How far the houses came down on each outcome between one and the other."""

    @property
    def gain(self) -> float:
        """The loss with the prices of now less the loss of the page, in thousandths: under 0, it hits more."""
        return 1000 * (math.log(self.page[self.outcome]) - math.log(self.fresh[self.outcome]))


def happened(market: str, home: int, away: int) -> str:
    if market == "OU":
        return "Over" if home + away > 2.5 else "Under"
    return "Home" if home > away else "Away" if home < away else "Draw"


def pairs(rows: Iterable[Mapping[str, Any]]) -> list[Pair]:
    """The markets with the two figures whole and calibrated. Pure."""
    sets: dict[tuple[int, str, Decimal], dict[str, list[Mapping[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        sets[int(r["fixture_id"]), str(r["market_key"]), Decimal(r["line"])][str(r["version"])].append(r)
    out: list[Pair] = []
    for (fixture_id, market, line), by in sorted(sets.items()):
        page, fresh, outcomes = by.get(PAGE, []), by.get(FRESH, []), OUTCOMES[market, line]
        if any({str(r["selection"]) for r in s} != outcomes or any(r["calibration"] != CALIBRATED or r["houses"] is None for r in s) for s in (page, fresh)):
            continue
        one, two = ({str(r["selection"]): (float(r["p"]), float(r["houses"])) for r in s} for s in (page, fresh))
        out.append(Pair(fixture_id, page[0]["kickoff_at"].astimezone(DAY_TZ).date(), (market, line), happened(market, int(page[0]["gh"]), int(page[0]["ga"])),
                        {k: p for k, (p, _) in one.items()}, {k: p for k, (p, _) in two.items()}, {k: one[k][1] - two[k][1] for k in one}))
    return out


def read(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> list[Pair]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(ROWS_SQL, {"since": since, "until": until, "page": PAGE, "fresh": FRESH})
        return pairs(cur.fetchall())


def progress(found: Sequence[Pair]) -> dict[str, int]:
    """How many there are, and nothing of how they go."""
    mine = [p for p in found if p.market == RESULT]
    return {"matches": len(mine), "days": len({p.day for p in mine}), "asked_matches": MIN_MATCHES, "asked_days": MIN_DAYS}


def sample(found: Sequence[Pair], asked: int) -> list[Pair] | None:
    """The matches of the first day on which there are as many as asked, in days enough, and of the days before it: its protocol looks that day, and this is the same whenever it is looked
    at (IA-724). None: not yet. Pure."""
    out: list[Pair] = []
    for day in sorted({p.day for p in found if p.market == RESULT}):
        out = [p for p in found if p.day <= day]
        there = progress(out)
        if there["matches"] >= asked and there["days"] >= MIN_DAYS:
            return out
    return None


def judge(found: Sequence[Pair], *, widened: bool = False) -> dict[str, Any]:
    """The verdict of the protocol, and what is told beside it. Pure."""
    there = sample(found, WIDENED if widened else MIN_MATCHES)
    out: dict[str, Any] = {"version": VERSION, "protocol": PROTOCOL, **progress(found if there is None else there)}
    if there is None:
        return {**out, "verdict": "sin_muestra"}
    found = there
    told = {m: day_bootstrap_ci([p.gain for p in found if p.market == m], [p.day for p in found if p.market == m], seed=SEED) for m in (RESULT, GOALS)}
    out["gain"] = {m[0]: {"mean": round(a, 2), "low": round(b, 2), "high": round(c, 2)} for m, (a, b, c) in told.items()}
    mean, _, high = told[RESULT]
    worse = told[GOALS][2] >= NOT_WORSE[GOALS]
    verdict: Verdict = "no_pasa" if mean >= 0 else "pasa" if high < NOT_WORSE[RESULT] and not worse else "inconcluso"
    return {**out, "verdict": verdict, "moved": moved(found)}


def moved(found: Sequence[Pair]) -> dict[str, dict[str, float | int]]:
    """What each said, and what happened, where the houses came down or went up a point and a half or more after the page's last figure. Told beside the verdict: it does not decide."""
    out: dict[str, dict[str, float | int]] = {}
    for name, mine in (("fell", [(p, o) for p in found for o, d in p.fell.items() if d >= MOVED]), ("rose", [(p, o) for p in found for o, d in p.fell.items() if d <= -MOVED]),
                       ("still", [(p, o) for p in found for o, d in p.fell.items() if abs(d) < MOVED])):
        if mine:
            out[name] = {"selections": len(mine), "matches": len({p.fixture_id for p, _ in mine}), "page": round(100 * sum(p.page[o] for p, o in mine) / len(mine), 1),
                         "fresh": round(100 * sum(p.fresh[o] for p, o in mine) / len(mine), 1), "happened": round(100 * sum(p.outcome == o for p, o in mine) / len(mine), 1)}
    return out
