"""Which of the risks of a pick weigh, asked again every month of matches nobody had seen (IA-724; the owner's ninth axis, 1 January 2027: «Cuál es el riesgo de cada pick, entender ese
riesgo, medir también, ir calibrando el volumen de los riesgos, qué riesgo pesa más que otro»). Protocol ``SA-IA724-RIESGOS``. Reading only.

The twenty-two, with their cuts, are the ones written before looking at the matches of 24 October 2026 to 1 January 2027 (``docs/owner/IA_722_UNIDADES_Y_RIESGO.md``): nothing is chosen
again here. Of each one, the selections that have it are set beside the ones that do not, market by market, three ways:

    takes    what their price ends up worth at the close, in every hundred staked, beyond what the unit of a pick counts already (``stake-v2``: the price itself, a twentieth of what the page
             sees over the houses, and who is out on one side alone). A risk that takes nothing here is one the unit needs to know no more of.
    moves    how much of that worth changes until the match. Where it changes more, what the houses say is less to be trusted, and there a pick carries half a unit at most.
    misses   how far what was said is from what happened. It is told and does not decide: in six months it sees a difference of four points, and no less.

WHO IS ASKED. Not the picks, that are a couple of hundred a month: every selection their rule could take by its figure and its price twenty hours before its match, one of each match and
market (``candidates``). The reasons of a pick are judged apart (``units_forward``).

IT IS LOOKED AT SIX TIMES AND NO MORE (``MONTHS``), by the first report of each month, over everything since ``SINCE``, and each pays for the others (``LEVEL``). What a look answers stays
answered. It changes no unit: another rule is another version, with its own protocol.

A CONTROL THAT MUST SAY NOTHING goes with them: the parity of the number of the match. If it speaks, the sums are wrong and nothing is told.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final, Literal

import numpy as np
import psycopg
from numpy.typing import NDArray
from psycopg.rows import dict_row
from scipy.special import stdtrit

from fbi.core.calendar import local_day
from fbi.research.exp_protocol import holm
from fbi.research.pattern_search import contrast, student_two_sided_p

VERSION: Final = "pick-risks-v1"
PROTOCOL: Final = "SA-IA724-RIESGOS"
PAGE: Final = "forecast-v1"
SINCE: Final = datetime(2027, 1, 3, 5, tzinfo=UTC)
"""The first kick-off it reads: midnight in Bogotá of the day after it was registered."""
MONTHS: Final = ((2027, 2), (2027, 3), (2027, 4), (2027, 5), (2027, 6), (2027, 7))
"""The months whose first report looks."""
LEVEL: Final = 0.005
"""What each look spends, in each of the two questions that decide, once Holm has paid for every risk asked: half a point and not the five sixths of one that five per cent in six looks would
allow, because with whole days of the matches of before the errors come out a little short and the six together were wrong more than they said."""
LEAST: Final = 60
"""The selections a risk needs on each of its two sides."""
LEAST_DAYS: Final = 10
SMALL: Final = 1.0
"""Of every hundred staked. A risk that takes less than this for sure does not weigh: the steps of a unit are two apart."""
SURE: Final = 0.995
LEAD: Final = timedelta(hours=20)
"""A pick is given a median of 37 hours before its match."""
BACK: Final = timedelta(days=60)
"""How far back a league is looked at for how it had been going."""
LATE: Final = timedelta(hours=3)
"""After its kick-off, until a match is over."""
LOWEST, HIGHEST = 1.30, 3.00
HOUSES: Final = 3
OF_OURS, WHO_IS_OUT = 0.05, 0.3
"""What ``stake-v2`` counts of our difference and of who is out, said here again: this package does not import the picks' (a test holds them equal)."""
NOT_A_GAP: Final = frozenset({"lineups", "market", "models", "elo"})
CONTROL: Final = "control:numero"

Risk = Literal["data_grade", "few_stats", "season_start", "old_figure", "few_houses", "houses_apart", "high_margin", "price_rising", "over_houses", "models_apart", "league_missing",
               "own_absence", "rival_absence", "rumours", "gaps", "doubts", "next_match", "short_rest", "cup", "low_league", "long_odds", "league_losing"]
RISKS: Final[tuple[Risk, ...]] = ("data_grade", "few_stats", "season_start", "old_figure", "few_houses", "houses_apart", "high_margin", "price_rising", "over_houses", "models_apart",
                                  "league_missing", "own_absence", "rival_absence", "rumours", "gaps", "doubts", "next_match", "short_rest", "cup", "low_league", "long_odds", "league_losing")
"""In the order of his list: the data, how old they are, the houses, our figure, the news, what contradicts itself, what is missing, the line-ups, the competition, the price and what had been paid."""
COUNTED: Final[Mapping[Risk, Literal["valor", "tope"]]] = {
    "over_houses": "valor", "own_absence": "valor", "rival_absence": "valor", "few_houses": "tope", "gaps": "tope", "cup": "tope", "low_league": "tope", "long_odds": "tope"}
"""How ``stake-v2`` counts each: in what a pick is worth, or as something that keeps it at half a unit. The rest it does not count."""
Takes = Literal["quita", "suma", "no_pesa", "sin_respuesta"]
"""It takes value the unit did not count, it adds some, it takes less than one in a hundred for sure, or the matches do not say yet."""

Side = Literal["home", "away"]
SIDES: Final[tuple[Side, Side]] = ("home", "away")
Key = tuple[str, str]
"""(market, selection)"""
Array = NDArray[np.float64]

FIGURES_SQL: Final = """
SELECT DISTINCT ON (m.fixture_id, m.market_key, m.selection) m.fixture_id, f.kickoff_at, cs.competition_id, m.market_key, m.selection, m.line, m.p::float8 AS page, m.p_market_used::float8 AS houses,
       m.created_at AS made_at, m.market_as_of AS priced_at, k.best_odds::float8 AS odds, k.n_bookmakers AS books, r.reg_goals_home AS gh, r.reg_goals_away AS ga
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN models.match_forecasts m ON m.fixture_id = f.id
  LEFT JOIN market.market_consensus k ON k.fixture_id = m.fixture_id AND k.market_key = m.market_key AND k.selection = m.selection AND k.line = m.line AND k.as_of = m.market_as_of
                                     AND k.devig_method = 'shin'
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
   AND m.version = %(page)s AND m.calibration = 'CALIBRATED' AND m.p_market_used IS NOT NULL AND m.created_at <= f.kickoff_at - %(lead)s::interval
   AND (m.market_key IN ('1X2', 'BTTS') OR (m.market_key = 'OU' AND m.line = 2.5))
 ORDER BY m.fixture_id, m.market_key, m.selection, m.created_at DESC, m.id DESC
"""
"""Of each selection, the last calibrated figure of the page written by a time before its match, with what the houses said and the best price of the capture it was made with."""
CLOSE_SQL: Final = """
SELECT c.fixture_id, c.market_key, c.selection,
       COALESCE((SELECT n.p_fair FROM market.near_close_consensus n WHERE n.fixture_id = c.fixture_id AND n.market_key = c.market_key AND n.selection = c.selection AND n.line = c.line
                    AND n.devig_method = 'shin' LIMIT 1),
                (SELECT k.p_fair FROM market.market_consensus k WHERE k.fixture_id = c.fixture_id AND k.market_key = c.market_key AND k.selection = c.selection AND k.line = c.line
                    AND k.devig_method = 'shin' AND k.as_of > c.priced_at AND k.as_of <= f.kickoff_at ORDER BY k.as_of DESC LIMIT 1))::float8 AS p
  FROM unnest(%(fixtures)s::bigint[], %(markets)s::text[], %(selections)s::text[], %(lines)s::numeric[], %(priced)s::timestamptz[]) AS c (fixture_id, market_key, selection, line, priced_at)
  JOIN core.fixtures f ON f.id = c.fixture_id
"""
"""What the houses said together in the last hour or, where nobody asked them then, the last time they were asked before the match and after the price was taken."""
FACTS_SQL: Final = """
SELECT f.id AS fixture_id, c.tier, c.competition_type = 'domestic_league' AS league, p.missing, x.quality#>>'{competition_score,class}' AS data_class, x.dossier->'context' AS context,
       x.dossier#>'{teams,home,all,n_stats}' AS home_stats, x.dossier#>'{teams,away,all,n_stats}' AS away_stats, x.absences, x.schedule,
       (SELECT jsonb_agg(jsonb_build_array(s->'market', s->'selection', s->'movement', s->'overround', s->'dispersion'))
          FROM jsonb_array_elements(CASE WHEN jsonb_typeof(x.market->'selections') = 'array' THEN x.market->'selections' END) s
         WHERE s->>'market' IN ('1X2', 'BTTS') OR (s->>'market' = 'OU' AND (s->>'line')::numeric = 2.5)) AS prices,
       (SELECT jsonb_agg(jsonb_build_array(s->'market', s->'selection', s->'p'))
          FROM jsonb_each(CASE WHEN jsonb_typeof(x.models) = 'object' THEN x.models END) o,
               jsonb_array_elements(CASE WHEN jsonb_typeof(o.value->'selections') = 'array' THEN o.value->'selections' END) s
         WHERE s->>'market' IN ('1X2', 'BTTS') OR (s->>'market' = 'OU' AND (s->>'line')::numeric = 2.5)) AS models,
       (SELECT jsonb_object_agg(e.status, e.n) FROM (SELECT v->>'status' AS status, count(*) AS n
          FROM jsonb_array_elements(CASE WHEN jsonb_typeof(x.evidence) = 'array' THEN x.evidence END) v WHERE v->>'origin' LIKE 'web%%' AND v->>'status' IS NOT NULL GROUP BY 1) e) AS news,
       least(h.n, a.n) AS played
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  JOIN LATERAL (SELECT y.missing, y.content FROM ai.match_packets y WHERE y.fixture_id = f.id AND y.as_of <= f.kickoff_at - %(lead)s::interval ORDER BY y.as_of DESC, y.id DESC LIMIT 1) p ON true
  CROSS JOIN LATERAL jsonb_to_record(p.content) AS x (quality jsonb, dossier jsonb, absences jsonb, schedule jsonb, market jsonb, models jsonb, evidence jsonb)
  CROSS JOIN LATERAL (SELECT count(*) AS n FROM core.fixtures o WHERE o.competition_season_id = f.competition_season_id AND f.home_team_id IN (o.home_team_id, o.away_team_id)
                         AND o.status_group = 'finished' AND o.kickoff_at < f.kickoff_at) h
  CROSS JOIN LATERAL (SELECT count(*) AS n FROM core.fixtures o WHERE o.competition_season_id = f.competition_season_id AND f.away_team_id IN (o.home_team_id, o.away_team_id)
                         AND o.status_group = 'finished' AND o.kickoff_at < f.kickoff_at) a
 WHERE f.id = ANY(%(ids)s::bigint[])
"""
"""What was known of each match by then, out of the packet its reading was made from."""


@dataclass(frozen=True, slots=True)
class Said:
    """A selection as it was said at a time before its match, and whether it came true."""

    fixture_id: int
    kickoff: datetime
    league: int
    market: str
    selection: str
    line: float
    page: float
    houses: float
    made_at: datetime
    priced_at: datetime | None
    odds: float | None
    books: int
    won: bool

    @property
    def key(self) -> Key:
        return self.market, self.selection


@dataclass(frozen=True, slots=True)
class Row:
    """A selection the picks' rule could have taken, with which risks it had and what became of it."""

    fixture_id: int
    day: date
    market: str
    moved: float | None
    """What its price was worth at the close less what it was worth when taken, in every hundred staked; None when nobody asked the houses again."""
    counted: float
    """Of that, what the unit of a pick says beforehand."""
    missed: float
    """What happened less what was said, in points."""
    risks: Mapping[str, bool | None]

    @property
    def beyond(self) -> float | None:
        return None if self.moved is None else self.moved - self.counted


# ── who is asked ───────────────────────────────────────────────────────────────────────────

def came_true(market: str, selection: str, home: int, away: int) -> bool:
    if market == "1X2":
        return {"Home": home > away, "Draw": home == away, "Away": away > home}[selection]
    if market == "OU":
        return (home + away > 2.5) == (selection == "Over")
    return (home > 0 and away > 0) == (selection == "Yes")


def said(rows: Iterable[Mapping[str, Any]]) -> list[Said]:
    return [Said(int(r["fixture_id"]), r["kickoff_at"], int(r["competition_id"]), str(r["market_key"]), str(r["selection"]), float(r["line"]), float(r["page"]), float(r["houses"]), r["made_at"],
                 r["priced_at"], None if r["odds"] is None else float(r["odds"]), int(r["books"] or 0), came_true(str(r["market_key"]), str(r["selection"]), int(r["gh"]), int(r["ga"]))) for r in rows]


def _sides(market: str) -> int:
    return 3 if market == "1X2" else 2


def candidates(found: Iterable[Said]) -> list[Said]:
    """Of each match and market, the likeliest selection the rule of the picks could take by its figure and its price: a side to win with 45 per cent or more and ten points over the other;
    more or fewer than 2.5 goals and both to score, or not, with half or more; paid between 1.30 and 3.00 by three houses or more, at no less than our figure asks. Pure."""
    markets: dict[tuple[int, str], dict[str, Said]] = defaultdict(dict)
    for s in found:
        markets[s.fixture_id, s.market][s.selection] = s
    out = []
    for (_, market), by in sorted(markets.items()):
        last = max((s.priced_at for s in by.values() if s.priced_at is not None), default=None)
        together = {k: s for k, s in by.items() if s.priced_at == last and last is not None}
        if len(together) < _sides(market):
            continue
        fit = [s for k, s in together.items() if k != "Draw" and s.odds is not None and s.books >= HOUSES and LOWEST <= s.odds <= HIGHEST and s.page * s.odds >= 1
               and (s.page >= 0.45 and s.page - together["Away" if k == "Home" else "Home"].page >= 0.10 if market == "1X2" else s.page >= 0.5)]
        if fit:
            out.append(max(fit, key=lambda s: s.page))
    return out


class History:
    """How each league had been going: of the likeliest thing of each market of its matches, what happened less what was said, and what it paid."""

    def __init__(self, last: Iterable[Said]) -> None:
        likeliest: dict[tuple[int, str], Said] = {}
        for s in last:
            held = likeliest.get((s.fixture_id, s.market))
            if held is None or s.page > held.page:
                likeliest[s.fixture_id, s.market] = s
        self._by: dict[int, list[Said]] = defaultdict(list)
        for s in likeliest.values():
            self._by[s.league].append(s)

    def before(self, c: Said) -> tuple[float | None, float | None]:
        """(how far its figures had been from what happened, what its market had been paying) in the sixty days before ``c`` was looked at; None under thirty of them."""
        known = [s for s in self._by[c.league] if c.kickoff - BACK <= s.kickoff < c.kickoff - LEAD - LATE]
        missed = [s.won - s.page for s in known]
        paid = [(s.odds - 1 if s.won else -1.0) for s in known if s.market == c.market and s.odds is not None]
        return (float(np.mean(missed)) if len(missed) >= 30 else None), (float(np.mean(paid)) if len(paid) >= 30 else None)


# ── which risks a selection has ─────────────────────────────────────────────────────────────

def _obj(x: Any) -> Mapping[str, Any]:
    return x if isinstance(x, Mapping) else {}


def _number(x: Any) -> float | None:
    return None if x is None or isinstance(x, (bool, str, Mapping, list)) else float(x)


def _apart(x: float | None, low: float, high: float) -> bool | None:
    """In the upper third of the study, or in the lower one; None in between."""
    return None if x is None else True if x >= high - 1e-9 else False if x <= low + 1e-9 else None


def _any(values: Iterable[float | None], holds: Callable[[float], bool]) -> bool | None:
    known = [v for v in values if v is not None]
    return any(holds(v) for v in known) if known else None


def _mine(c: Said) -> tuple[Side, ...]:
    """Whose news bear on a selection: its own side's, or both where it is about the goals."""
    return ("home", "away") if c.market != "1X2" else ("home",) if c.selection == "Home" else ("away",)


def _weighty(facts: Mapping[str, Any]) -> dict[Side, float | None]:
    """How many men who weigh each side has out for certain; None where nobody knows."""
    absences = _obj(facts.get("absences"))
    return {s: _number(_obj(absences.get(s)).get("key_out")) for s in SIDES}


def who_is_out(c: Said, facts: Mapping[str, Any]) -> Literal[-1, 0, 1]:
    """-1 when the side of a selection is the only one with a man who weighs out, 1 when the rival is; 0 otherwise, and where the selection is no side's. Pure."""
    out = _weighty(facts)
    if c.market != "1X2" or None in out.values():
        return 0
    mine, other = (out["home"], out["away"]) if c.selection == "Home" else (out["away"], out["home"])
    return -1 if mine and not other else 1 if other and not mine else 0


def risks_of(c: Said, facts: Mapping[str, Any], history: tuple[float | None, float | None]) -> dict[str, bool | None]:
    """Each risk of a selection: whether it has it, or None when that cannot be told or it falls between the two sides. ``facts``: a row of ``FACTS_SQL``. Pure."""
    mine, out = _mine(c), _weighty(facts)
    absences, schedule, context, news = (_obj(facts.get(k)) for k in ("absences", "schedule", "context", "news"))
    doubts = [str(_obj(m).get("type") or "").lower().startswith("question") for s in mine for m in _obj(absences.get(s)).get("players") or ()]
    quotes = {(str(x[0]), str(x[1])): x[2:] for x in facts.get("prices") or ()}
    movement, margin, spread = (_number(v) for v in quotes.get(c.key, (None, None, None)))
    models = [p for x in facts.get("models") or () if (str(x[0]), str(x[1])) == c.key and (p := _number(x[2])) is not None]
    stats = [n for k in ("home_stats", "away_stats") if (n := _number(facts.get(k))) is not None]
    tier, league, over = facts.get("tier"), bool(facts.get("league")), c.page - c.houses
    return {
        "data_grade": None if not facts.get("data_class") else facts["data_class"] != "MODEL_READY",
        "few_stats": min(stats) < 8 if len(stats) == 2 else None,
        "season_start": None if not league or facts.get("played") is None else int(facts["played"]) < 8,
        "old_figure": c.kickoff - LEAD - c.made_at > timedelta(hours=12),
        "few_houses": True if c.books <= 5 else False if c.books >= 8 else None,
        "houses_apart": _apart(spread, 0.007, 0.010),
        "high_margin": _apart(margin, 1.069, 1.080),
        "price_rising": None if movement is None else movement <= -0.015,
        "over_houses": True if over >= 0.03 else False if over < 0.015 else None,
        "models_apart": _apart(max(models) - min(models), 0.003, 0.023) if len(models) >= 2 else None,
        "league_missing": None if history[0] is None else history[0] <= -0.03,
        "own_absence": _any((out[s] for s in mine), lambda n: n >= 1),
        "rival_absence": None if c.market != "1X2" or None in out.values() else who_is_out(c, facts) == 1,
        "rumours": int(news.get("CONTRADICTORY") or 0) > 0 or int(news.get("RUMOR") or 0) > int(news.get("CONFIRMED") or 0) + int(news.get("PROBABLE") or 0),
        "gaps": bool({str(m) for m in facts.get("missing") or ()} - NOT_A_GAP),
        "doubts": any(doubts),
        "next_match": _any((_number(_obj(_obj(schedule.get(s)).get("next_match")).get("days_after")) for s in mine), lambda d: d <= 4),
        "short_rest": _any((_number(_obj(schedule.get(s)).get("rest_days")) for s in mine), lambda d: d <= 3),
        "cup": not league or any(bool(context.get(k)) for k in ("cup", "knockout", "final")),
        "low_league": None if tier is None else True if int(tier) >= 10 else False if int(tier) <= 5 else None,
        "long_odds": (c.odds or 0) >= 1.80,
        "league_losing": None if history[1] is None else history[1] < 0,
        CONTROL: c.fixture_id % 2 == 0,
    }


def row(c: Said, close: float | None, facts: Mapping[str, Any], history: tuple[float | None, float | None]) -> Row:
    """A selection with its risks and what became of it. ``close``: what the houses said of it at the end. Pure."""
    odds = c.odds or 0.0
    counted = 100 * OF_OURS * odds * (c.page - c.houses) + WHO_IS_OUT * odds * who_is_out(c, facts)
    return Row(c.fixture_id, local_day(c.kickoff), c.market, None if close is None else 100 * odds * (close - c.houses), counted, 100 * (c.won - c.page), risks_of(c, facts, history))


# ── reading ──────────────────────────────────────────────────────────────────────────────

WEEK: Final = timedelta(days=7)
MATCHES, ASKED = 60, 500


def _weeks(conn: psycopg.Connection[Any], since: datetime, until: datetime, lead: timedelta) -> Iterator[list[Said]]:
    """A week of matches at a time: the figures of months are too many for one statement, and for one list."""
    at = since
    while at < until:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(FIGURES_SQL, {"since": at, "until": min(at + WEEK, until), "page": PAGE, "lead": lead})
            yield said(cur.fetchall())
        at += WEEK


def _closing(conn: psycopg.Connection[Any], asked: Sequence[Said]) -> dict[tuple[int, str, str], float]:
    out: dict[tuple[int, str, str], float] = {}
    for i in range(0, len(asked), ASKED):
        some = asked[i:i + ASKED]
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(CLOSE_SQL, {"fixtures": [c.fixture_id for c in some], "markets": [c.market for c in some], "selections": [c.selection for c in some], "lines": [c.line for c in some],
                                    "priced": [c.priced_at for c in some]})
            out |= {(int(r["fixture_id"]), str(r["market_key"]), str(r["selection"])): float(r["p"]) for r in cur.fetchall() if r["p"] is not None}
    return out


def _facts(conn: psycopg.Connection[Any], ids: Sequence[int]) -> dict[int, dict[str, Any]]:
    out: dict[int, dict[str, Any]] = {}
    for i in range(0, len(ids), MATCHES):
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(FACTS_SQL, {"ids": list(ids[i:i + MATCHES]), "lead": LEAD})
            out |= {int(r["fixture_id"]): r for r in cur.fetchall()}
    return out


def read(conn: psycopg.Connection[Any], *, since: datetime = SINCE, until: datetime) -> list[Row]:
    """Every selection asked, with its risks and what became of it, in the order of the matches. One without a packet by then is not asked: nobody knows what was known of it."""
    chosen = [c for week in _weeks(conn, since, until, LEAD) for c in candidates(week)]
    history, close = History(s for week in _weeks(conn, since - BACK, until, timedelta(0)) for s in week), _closing(conn, chosen)
    facts = _facts(conn, sorted({c.fixture_id for c in chosen}))
    out = [(c, row(c, close.get((c.fixture_id, c.market, c.selection)), facts[c.fixture_id], history.before(c))) for c in chosen if c.fixture_id in facts]
    return [r for _, r in sorted(out, key=lambda x: (x[0].kickoff, x[0].fixture_id, x[0].market))]


# ── the sums ───────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Gap:
    """The selections with a risk beside the ones without it: how much more they have of something, with its error by whole days."""

    n: int
    n_rest: int
    days: int
    """Of the side with fewer of them."""
    value: float
    error: float

    @property
    def p(self) -> float:
        return student_two_sided_p(self.value / self.error, max(1, self.days - 1))

    def ends(self, sure: float = 0.975) -> tuple[float, float]:
        reach = float(stdtrit(max(1, self.days - 1), sure)) * self.error
        return self.value - reach, self.value + reach


def _codes(values: Sequence[Any]) -> NDArray[np.int64]:
    return np.unique(np.array([str(v) for v in values]), return_inverse=True)[1].astype(np.int64)


def gap(rows: Sequence[tuple[Row, float, bool]], *, times: bool = False) -> Gap | None:
    """``rows``: each selection with what is asked of it and whether it has the risk. Market by market, so that a risk that is more of one of them is not taken for it; with ``times``, the
    logarithm of how many times as much. None when a side has too few. Pure."""
    member = np.array([m for _, _, m in rows], dtype=bool)
    if min(int(member.sum()), int((~member).sum())) < LEAST:
        return None
    values, clusters, strata = np.array([x for _, x, _ in rows], dtype=np.float64), _codes([r.day for r, _, _ in rows]), _codes([r.market for r, _, _ in rows])
    if times:
        level = np.bincount(strata, weights=values) / np.bincount(strata)
        if (level <= 0).any():
            return None
        values = values / level[strata]
        a, b = float(values[member].mean()), float(values[~member].mean())
        if min(a, b) <= 0:
            return None
        found = contrast(np.where(member, values / a, values / b), clusters, member)
        value = math.log(a / b)
    else:
        found = contrast(values, clusters, member, strata)
        value = 0.0 if found is None else found.delta
    if found is None or (days := min(found.matches, found.matches_rest)) < LEAST_DAYS:
        return None
    return Gap(found.n, found.n_rest, days, value, found.se)


def _asked(rows: Sequence[Row], risk: str, of: Callable[[Row], float | None]) -> list[tuple[Row, float, bool]]:
    return [(r, x, has) for r in rows if (has := r.risks.get(risk)) is not None and (x := of(r)) is not None]


def _told(g: Gap | None, *, times: bool = False) -> list[float] | None:
    if g is None:
        return None
    low, high = g.ends()
    return [round(math.exp(x), 2) if times else round(x, 2) for x in (g.value, low, high)]


# ── the looks ────────────────────────────────────────────────────────────────────────────

def due(week: date, earlier: Iterable[Mapping[str, Any]]) -> int | None:
    """Which look the report of a Monday makes: the one of its month, when no report of that month has made it. None: none. ``earlier``: the reports of before."""
    month = (week.year, week.month)
    if month not in MONTHS:
        return None
    number = MONTHS.index(month) + 1
    return None if any((r.get("risks") or {}).get("look") == number for r in earlier) else number


def answered(earlier: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """What the looks of before answered for good: the risks that take or add, and the ones where the houses move more."""
    out: dict[str, dict[str, Any]] = defaultdict(dict)
    for made in (r.get("risks") for r in earlier):
        for r in made["rows"] if made and made["valid"] else ():
            if r["answer"] in ("quita", "suma"):
                out[r["key"]].setdefault("answer", r["answer"])
            if r["less_sure"]:
                out[r["key"]]["less_sure"] = True
    return dict(out)


def look(rows: Sequence[Row], *, number: int, until: datetime, earlier: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """The look of a month over every selection since the first. Pure."""
    before = answered(earlier)
    with_close = [r for r in rows if r.moved is not None]
    size = {k: gap(_asked(with_close, k, lambda r: abs(r.moved or 0.0)), times=True) for k in (*RISKS, CONTROL)}
    takes, misses = ({k: gap(_asked(some, k, of)) for k in (*RISKS, CONTROL)} for some, of in ((with_close, lambda r: r.beyond), (rows, lambda r: r.missed)))
    p_takes, p_moves = (holm({k: g.p for k in RISKS if (g := found[k]) is not None}) for found in (takes, size))
    out = []
    for k in RISKS:
        t, m, held = takes[k], size[k], before.get(k, {})
        answer: Takes = "sin_respuesta"
        if t is not None:
            answer = ("quita" if t.value < 0 else "suma") if p_takes[k] < LEVEL else "no_pesa" if t.ends(SURE)[0] > -SMALL else "sin_respuesta"
        less_sure = bool(held.get("less_sure")) or (m is not None and p_moves[k] < LEVEL and m.value > 0)
        sides = _asked(rows, k, lambda _: 0.0)
        out.append({"key": k, "with": sum(1 for *_, has in sides if has), "without": sum(1 for *_, has in sides if not has), "answer": held.get("answer", answer), "less_sure": less_sure,
                    "takes": _told(t), "moves": _told(m, times=True), "misses": _told(misses[k])})
    spoke = [g for g in (takes[CONTROL], size[CONTROL]) if g is None or g.p < 0.001]
    return {"version": VERSION, "protocol": PROTOCOL, "look": number, "of": len(MONTHS), "until": until.isoformat(), "selections": len(rows), "matches": len({r.fixture_id for r in rows}),
            "days": len({r.day for r in rows}), "valid": not spoke, "rows": out}


def progress(rows: Sequence[Row]) -> dict[str, int]:
    """How many there are, and nothing of how they go."""
    return {"selections": len(rows), "matches": len({r.fixture_id for r in rows}), "days": len({r.day for r in rows}), "with_close": sum(r.moved is not None for r in rows)}


__all__ = ["CONTROL", "COUNTED", "LEVEL", "MONTHS", "PROTOCOL", "RISKS", "SINCE", "VERSION", "Gap", "History", "Row", "Said", "answered", "came_true", "candidates", "due", "gap", "look", "progress",
           "read", "risks_of", "row", "said", "who_is_out"]
