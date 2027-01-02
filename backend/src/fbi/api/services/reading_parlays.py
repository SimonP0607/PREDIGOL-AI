"""The parlays born from the readings of their matches, as the pages already draw a parlay (IA-726): the ones given for a day, how they went, and the one a person asks for.

Only while ``FBI_PARLAY_IDEAS`` and ``FBI_PICK_IDEAS`` are on, and only in the owner's preview: whoever calls asks first (``switches.parlay_ideas_on``). Nothing is worked out again here of a given
parlay: it is told as it was kept, and the one drawn at random beside it is told to nobody.

The builder chooses from what every match offered at its last look (``intel.parlay_pool``), a quarter of an hour old for a match about to start and four hours at most for one of tomorrow. So it
asks the page's figures of no match again, and says the same ones.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final, cast

from fbi.api.contracts.builder import (
    BuilderFilters,
    BuilderFunnel,
    BuilderHouse,
    BuilderLeg,
    BuilderOption,
    BuilderReading,
    BuildReason,
    BuiltParlay,
)
from fbi.api.contracts.product import CompetitionBadge, PickWhy
from fbi.api.contracts.records import (
    MatchRef,
    ParlayElsewhere,
    ParlayReading,
    ParlayRecord,
    ParlayRecordLeg,
)
from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.services.idea_board import told
from fbi.core import side_names
from fbi.parlays import engine
from fbi.parlays.builder import Filters
from fbi.picks.parlays import build, rules, store
from fbi.picks.parlays.build import Asked, Built
from fbi.picks.parlays.pool import Match
from fbi.userdata.records import GroupStats

Q3, Q4, Q6, Q8 = (Decimal(1).scaleb(-n) for n in (3, 4, 6, 8))
KIND: Final[Mapping[str, str]] = {"del_dia": "daily", "del_partido": "daily", "varios_dias": "multiday"}
FRONT: Final[Mapping[str, tuple[str, ...]]] = {"daily": ("cinco", "dos"), "multiday": ("veinte", "doscientos")}
"""Which of a day's goes where there is room for one."""
ENDED: Final[Mapping[str, str]] = {"won": "WON", "lost": "LOST", "void": "VOID", "partial_void": "PARTIAL_VOID"}
BY_NAME: Final = {s.name: s for s in rules.SIZES}
USUAL: Final = (4.5, 6.0)
"""What a parlay pays when nobody says how much: about five."""
ANY: Final = (1.2, 1000.0)
ABOUT: Final = (0.92, 1.12)
"""How far from the odds asked for the ones of the parlay may be."""
UP_TO: Final = 0.8
"""And from a limit that may not be passed."""
STAKE: Final = 0.01

GIVEN_SQL: Final = """
SELECT g.*, b.name AS bookmaker, last.status AS result, last.profit_units, last.legs AS result_legs, last.settled_at
  FROM intel.given_parlays g JOIN market.bookmakers b ON b.id = g.bookmaker_id
  LEFT JOIN LATERAL (SELECT x.* FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.day = %(day)s AND g.arm = 'armado'
 ORDER BY g.id
"""
LEGS_SQL: Final = """
SELECT l.*, th.is_national AS home_is_national, {cols}
  FROM intel.given_parlay_legs l{joins}
 WHERE l.parlay_id = ANY(%(ids)s) ORDER BY l.parlay_id, l.leg_no
"""
NOW_SQL: Final = "SELECT fixture_id, content->'ideas' AS ideas FROM intel.parlay_pool WHERE fixture_id = ANY(%(ids)s)"
"""What the reading of a match holds at its last look: a row is there only while the match is still to be played."""
MATCHES_SQL: Final = "SELECT p.fixture_id, th.is_national AS home_is_national, {cols} FROM unnest(%(ids)s::bigint[]) AS p(fixture_id){joins}"
TALLY_SQL: Final = """
SELECT CASE last.status WHEN 'won' THEN 'WIN' WHEN 'partial_void' THEN 'WIN' WHEN 'lost' THEN 'LOSS' WHEN 'void' THEN 'VOID' ELSE 'PENDING' END AS status, last.profit_units AS profit, g.odds
  FROM intel.given_parlays g
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.arm = 'armado' AND g.first_kickoff_at >= %(since)s AND g.first_kickoff_at < %(until)s
"""


def _dec(x: Any) -> Decimal:
    return Decimal(str(x))


def _why(r: Row, content: Mapping[str, Any]) -> PickWhy | None:
    """The reason of most weight of the idea a selection says, as the card of a pick tells its own."""
    if not content["reasons"]:
        return None
    first, of = content["reasons"][0], side_names.marks(str(r["m_home_name"]), str(r["m_away_name"]), national=bool(r["home_is_national"]))
    return PickWhy(verdict="explicable", es=told(first["es"], of, spanish=True), en=told(first["en"], of, spanish=False), facts=[x["ref"] for x in content["reasons"]],
                   against=content["against"] is not None)


# ── the ones given ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def _holds(r: Row, ideas: Mapping[int, Mapping[str, Any]]) -> str | None:
    """Whether the reading of a match still to be played goes on holding what a selection says."""
    if r["idea"] is None or int(r["fixture_id"]) not in ideas:
        return None
    idea = ideas[int(r["fixture_id"])].get(r["idea"])
    return "gone" if idea is None else "waits" if idea["waits_for"] else "holds"


def _leg(r: Row, status: str, match: MatchRef, now_: str | None) -> ParlayRecordLeg:
    page, houses, odds = _dec(r["p_page"]), _dec(r["p_houses"]), _dec(r["odds"])
    return ParlayRecordLeg(
        leg_no=int(r["leg_no"]), pick_id=r["idea_pick_id"], match=match, market_key=str(r["market_key"]), selection=str(r["selection"]), line=_dec(r["line"]), odds=odds,
        bookmaker=r["bookmaker"], p_model=page, p_low=None, p_market=houses, ev=(odds * page - 1).quantize(Q6, ROUND_HALF_UP), status=cast(Any, status), reading_now=cast(Any, now_),
        why_short=_why(r, r["content"]))


def _reading(g: Row, names: Mapping[int, str]) -> ParlayReading:
    kept = g["content"]
    others = sorted(((names.get(int(h)), _dec(o)) for h, o in (kept.get("elsewhere") or {}).items()), key=lambda x: (-x[1], x[0] or ""))
    return ParlayReading(
        size=g["size"], bookmaker=g["bookmaker"], one_in=max(1, round(1 / float(g["p_page"]))), p_market=_dec(g["p_houses"]), hardest_leg=kept.get("hardest"),
        falls_by_one=None if kept.get("falls_by_one") is None else _dec(kept["falls_by_one"]), multiplied=None if kept.get("multiplied") is None else _dec(kept["multiplied"]),
        units=_dec(g["units"]), elsewhere=[ParlayElsewhere(bookmaker=name, odds=odds) for name, odds in others if name is not None])


def of_the_day(conn: Conn, day: date, *, moment: datetime) -> list[ParlayRecord]:
    """The parlays given for a day, the shortest first, each as it was given and as it goes."""
    from fbi.api.services.records import MATCH_COLS, MATCH_JOINS, match_of, progress_of

    given = sorted(fetch_all(conn, GIVEN_SQL, {"day": day}), key=lambda g: [s.name for s in rules.SIZES].index(g["size"]))
    if not given:
        return []
    rows: dict[int, list[Row]] = defaultdict(list)
    for r in fetch_all(conn, LEGS_SQL.format(cols=MATCH_COLS, joins=MATCH_JOINS.format(alias="l")), {"ids": [g["id"] for g in given]}):
        rows[int(r["parlay_id"])].append(r)
    ahead = {int(r["fixture_id"]) for legs in rows.values() for r in legs if r["m_kickoff_at"] > moment}
    ideas = {int(r["fixture_id"]): r["ideas"] for r in fetch_all(conn, NOW_SQL, {"ids": sorted(ahead)})}
    names = store.names(conn, sorted({int(h) for g in given for h in g["content"].get("elsewhere") or {}}))
    out = []
    for g in given:
        ended = {int(x["no"]): str(x["status"]).upper() for x in g["result_legs"] or ()}
        legs = [_leg({**r, "bookmaker": g["bookmaker"]}, ended.get(int(r["leg_no"]), "PENDING"), match_of(r, moment), _holds(r, ideas)) for r in rows[int(g["id"])]]
        status = ENDED.get(str(g["result"]), "ACTIVE" if g["first_kickoff_at"] <= moment else "READY")
        size, statuses = BY_NAME[str(g["size"])], [str(x.status) for x in legs]
        out.append(ParlayRecord(
            id=int(g["id"]), kind=cast(Any, KIND[str(g["kind"])]), day=g["day"], source="evaluation", rule_version=g["version"], status=cast(Any, status), min_legs=size.least,
            max_legs=size.most, window_from=g["known_at"], window_to=g["last_kickoff_at"], combined_odds=_dec(g["odds"]), p_all_low=_dec(g["p_page"]), expected_log_growth=None,
            ready_at=g["known_at"], settled_at=g["settled_at"] if status in ENDED.values() else None, profit_units=g["profit_units"], legs=legs, progress=progress_of(status, statuses),
            legs_pending=statuses.count("PENDING"), reading=_reading(g, names)))
    return out


def front(found: Sequence[ParlayRecord], kind: str) -> ParlayRecord | None:
    """The one of a day, or of several, where a page has room for one."""
    by_size = {p.reading.size: p for p in found if p.reading is not None}
    return next((by_size[name] for name in FRONT[kind] if name in by_size), None)


def tally(conn: Conn, *, since: datetime, until: datetime) -> GroupStats:
    """How the ones of a stretch of time ended, one unit each: what «Cómo vas» puts beside the owner's own."""
    from fbi.userdata.records import counted

    return counted(fetch_all(conn, TALLY_SQL, {"since": since, "until": until}))


# ── the one a person asks for ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def asked_of(f: Filters) -> list[Asked]:
    """What the filters look for. Without odds asked for, one that pays about five; and if none does, whatever can be put together with that many selections."""
    if f.total_odds is not None:
        totals = [(float(f.total_odds) * ABOUT[0], float(f.total_odds) * ABOUT[1])]
    elif f.max_total_odds is not None:
        totals = [(float(f.max_total_odds) * UP_TO, float(f.max_total_odds))]
    else:
        totals = [USUAL, ANY]
    return [Asked(max(1.01, low), high, f.min_legs, f.max_legs, max(f.min_odds or rules.OWN_LOWEST, rules.LOWEST), f.max_odds or rules.OWN_HIGHEST, frozenset(f.markets), f.reasoned)
            for low, high in totals]


def _growth(p: float, odds: float) -> Decimal:
    """Of a stake of a hundredth, how much it is expected to grow."""
    return _dec(round(p * math.log1p(STAKE * (odds - 1)) + (1 - p) * math.log1p(-STAKE), 8))


def _built_leg(leg: build.Leg, r: Row, house: str, match: MatchRef) -> BuilderLeg:
    o, odds = leg.offer, leg.odds
    idea = None if o.idea is None else leg.match.ideas[o.idea]
    page, houses = _dec(round(o.page, 6)), _dec(round(o.houses, 6))
    return BuilderLeg(
        pick_id=None, fixture_id=leg.match.fixture_id, kickoff_at=match.kickoff_at, competition=match.competition, home=match.home, away=match.away, market_key=o.market,
        selection=o.selection, line=o.line, odds=odds, bookmaker=house, price_at=o.asked_at, n_bookmakers=o.books, p_model=page, p_low=None, p_high=None, p_market=houses,
        fair_odds=(1 / houses).quantize(Q3, ROUND_HALF_UP), edge=page - houses, price_edge=(odds * houses - 1).quantize(Q4, ROUND_HALF_UP), ev=(odds * page - 1).quantize(Q6, ROUND_HALF_UP),
        growth=_growth(o.page, float(odds)), why=None if idea is None else _why(r, {"reasons": idea.reasons, "against": idea.against}))


def _options(matches: Sequence[Match], badges: Mapping[int, CompetitionBadge], asked: Asked, least: int) -> list[BuilderOption]:
    """What each competition has of what is looked for, and whether a parlay can be made with it alone."""
    found: dict[int, tuple[int, int]] = {}
    for m in matches:
        n = sum(1 for o in build.wanted(m, asked) if any(asked.odds_from <= x <= asked.odds_to for x in o.paid.values()))
        if n:
            selections, those = found.get(m.competition_id, (0, 0))
            found[m.competition_id] = (selections + n, those + 1)
    out = [BuilderOption(competition=badges[c], selections=n, matches=k, buildable=k >= least, reason=None if k >= least else "too_few_legs") for c, (n, k) in found.items() if c in badges]
    return sorted(out, key=lambda o: (not o.buildable, -o.selections, o.competition.name))


def _houses(conn: Conn, matches: Sequence[Match], least: int) -> list[BuilderHouse]:
    """The houses a parlay can be asked for in: the ones with a price in as many matches as it has to have."""
    priced = Counter(h for m in matches for h in {h for o in m.offers for h in o.paid})
    names = store.names(conn, sorted(h for h, n in priced.items() if n >= least))
    return sorted((BuilderHouse(id=h, name=name, matches=priced[h]) for h, name in names.items()), key=lambda x: (-x.matches, x.name))


def _reason(among: Sequence[Match], everything: Sequence[Match], f: Filters) -> BuildReason:
    if not everything:
        return "no_candidates"
    return "no_match" if not among else "too_few_legs" if len(among) < f.min_legs else "total_odds_cap"


def built(conn: Conn, f: Filters, *, moment: datetime) -> BuiltParlay:
    """The parlay that reaches what was asked for and loses least, in the house asked for or in the one that leaves most."""
    from fbi.api.services.records import MATCH_COLS, MATCH_JOINS, match_of

    everything = store.read_pool(conn, after=moment, until=moment + timedelta(hours=f.hours), looked_since=moment - rules.LOOKED_WITHIN)
    tries = asked_of(f)
    among = [m for m in everything if (not f.competitions or m.competition_id in f.competitions) and build.wanted(m, tries[0])]
    houses = None if f.bookmaker_id is None else [f.bookmaker_id]
    b: Built | None = next((got for asked in tries if (got := build.build(among, asked, houses=houses)) is not None), None)
    rows = {int(r["fixture_id"]): r for r in fetch_all(conn, MATCHES_SQL.format(cols=MATCH_COLS, joins=MATCH_JOINS.format(alias="p")), {"ids": [m.fixture_id for m in everything]})}
    refs = {fid: match_of(r, moment) for fid, r in rows.items()}
    badges = {m.competition_id: refs[m.fixture_id].competition for m in everything if m.fixture_id in refs}
    offered = [o for m in everything for o in m.offers]
    wanted: Iterable[Any] = [o for m in among for o in build.wanted(m, tries[0])]
    legs: list[BuilderLeg] = []
    reading = None
    if b is not None:
        house = store.names(conn, [b.house]).get(b.house, str(b.house))
        legs = [_built_leg(leg, rows[leg.match.fixture_id], house, refs[leg.match.fixture_id]) for leg in b.legs]
        reading = BuilderReading(
            bookmaker_id=b.house, bookmaker=house, one_in=max(1, round(1 / b.page)), hardest=build.hardest(b.legs), falls_by_one=_dec(round(build.falls_by_one([x.offer.page for x in b.legs]), 4)),
            with_reasons=sum(1 for x in b.legs if x.offer.idea is not None), units=build.units(b.odds, b.keeps))
    page = None if b is None else _dec(round(b.page, 8))
    return BuiltParlay(
        status="ok" if b is not None else "no_valid_parlay", reason=None if b is not None else _reason(among, everything, f), source="shadow_preview", rule_version=rules.VERSION,
        parlay_rule=rules.VERSION,
        filters=BuilderFilters(hours=f.hours, min_legs=f.min_legs, max_legs=f.max_legs, markets=list(f.markets), competition_ids=list(f.competitions), min_odds=f.min_odds, max_odds=f.max_odds,
                               max_total_odds=f.max_total_odds, total_odds=f.total_odds, bookmaker_id=f.bookmaker_id, reasoned=f.reasoned),
        legs=legs, combined_odds=None if b is None else b.odds, p_all_low=page, p_all_market=None if b is None else _dec(round(b.houses, 6)).quantize(Q6),
        expected_log_growth=None if b is None else _growth(b.page, float(b.odds)), risk=None if page is None else engine.risk_of(page), correlated_pairs=0,
        funnel=BuilderFunnel(passing=len(offered), risk=len(offered), reviewed=sum(1 for o in offered if o.idea is not None), matching=len(list(wanted)), combinable=len(list(wanted)),
                             matches=len(among)),
        competitions=_options(everything, badges, tries[0], f.min_legs), markets=sorted({o.market for o in offered}), prices_as_of=min((x.price_at for x in legs), default=None),
        generated_at=moment, reading=reading, houses=_houses(conn, everything, f.min_legs))


__all__ = ["asked_of", "built", "front", "of_the_day", "tally"]
