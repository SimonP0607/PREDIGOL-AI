"""Saving a pick, building a parlay, and the user's history - USER_PICK_HISTORY_SPEC.

* A saved pick is a SNAPSHOT: the best price we showed for that selection when the user
  saved it (bookmaker, instant, the market's fair probability, and - when it was one of
  PrediGol's picks - the model's numbers). The user may add the price they actually got at
  their own bookmaker; settlement and profit use that price when given, ours otherwise.
  A pick can be removed until its match starts; after that it is history.
* A user's parlay is validated before it is stored: 2 to 20 legs, no quarter lines (a half-won
  leg has no clean meaning inside a parlay), no leg whose current best price is an outlier (more
  than 25% above its fair price: one book's stale or mistaken quote), every match still to start. A
  team appearing in two legs is allowed with a warning: two matches of one team share its news.
  Several selections of ONE match are one bet (IA-726): they share its goals, so neither their
  chances nor their prices are multiplied (``MarketPolicy.same_match``), and two that cannot both
  come in, or that say the same thing twice, are refused. A selection that is already in others of
  the user's open parlays is allowed, and its reader is told (``repeated``).
* A parlay being built is also MEASURED (no AI call - everything is already stored): the combined odds,
  the probability every leg wins by the de-vigged market (the best estimate there is, and the one shown as
  "estimated"), the PrediGol model's own estimate where it has one (labelled evaluation: no model has beaten
  the market yet), the expected value at the market's probability, a risk label, and dependence warnings -
  two legs from one competition's matchday share its environment (with the measured correlation when there
  is one), legs whose combined probability is tiny.
* History groups four kinds of record - PrediGol's picks (the daily set), the user's picks,
  PrediGol's parlays, the user's parlays - over today, the last 7 days, the last 30 days or
  everything, by the day the match kicks off in the user's own time zone.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Literal
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.parlays.engine import GateConfig
from fbi.picks.settlement import market_outcome

MIN_LEGS, MAX_LEGS = 2, 20
"""Twenty is as many as the houses take (IA-726; ten until then)."""
CORE_MARKETS = frozenset({"1X2", "OU", "BTTS", "AH", "DC"})
"""The five markets settled on the score; any other market key is a market of the catalogue (``MarketPolicy``)."""
SNAPSHOT_LOOKBACK = timedelta(hours=36)
OUTLIER_EDGE = GateConfig().max_price_edge
"""A best price more than this above its fair price (best_odds x p_fair - 1) is an outlier: one book's stale or mistaken quote.
The value gate refuses it (``fbi.parlays.engine``) and the Cuotas page flags it (``fbi.api.services.product.OUTLIER_EDGE``);
a user's parlay never takes it as a leg either."""
Period = Literal["today", "7d", "30d", "all"]


class RecordError(ValueError):
    """A request the rules refuse; ``code`` is stable for the API and the UI."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def valid_selection(market_key: str, selection: str, line: Decimal) -> bool:
    try:
        market_outcome(market_key, selection, line, 0, 0)
    except ValueError:
        return False
    return True


def quarter_line(line: Decimal) -> bool:
    return abs(line * 4) % 2 == 1


def outlier_price(price: dict[str, Any]) -> bool:
    """The best price of a consensus row (``PRICE_SQL``) is an outlier: more than ``OUTLIER_EDGE`` above its fair price."""
    if price.get("best_odds") is None or price.get("p_fair") is None:
        return False
    return Decimal(price["best_odds"]) * Decimal(price["p_fair"]) - 1 > OUTLIER_EDGE


FIXTURE_SQL = """
SELECT f.id, f.kickoff_at, f.status_group, f.home_team_id, f.away_team_id, cs.competition_id
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = %s
"""

PRICE_SQL = """
SELECT m.best_odds, b.name AS bookmaker, m.as_of, m.p_fair, m.n_bookmakers
  FROM market.market_consensus m LEFT JOIN market.bookmakers b ON b.id = m.best_bookmaker_id
 WHERE m.fixture_id = %(fixture)s AND m.market_key = %(market)s AND m.selection = %(selection)s
   AND m.line = %(line)s AND m.devig_method = 'shin' AND m.as_of <= %(at)s AND m.as_of >= %(since)s
 ORDER BY m.as_of DESC LIMIT 1
"""

PICK_SQL = """
SELECT p.id, p.status, p.p_calibrated, p.p_calibrated_lo, p.ev, m.name AS model
  FROM picks.picks p JOIN models.model_versions v ON v.id = p.model_version_id
  JOIN models.model_registry m ON m.id = v.model_id
 WHERE p.id = %(pick)s AND p.fixture_id = %(fixture)s AND p.market_key = %(market)s AND p.selection = %(selection)s
   AND p.line = %(line)s
"""


def _snapshot(conn: psycopg.Connection[Any], *, fixture_id: int, market_key: str, selection: str, line: Decimal,
              at: datetime, measured: bool = False) -> dict[str, Any] | None:
    """The best price of a selection of the five as the reader's screens show it (UX-501): the newest of the capture's consensus and the book
    of current prices (``fbi.market.core_now``), which Cuotas and Mercados read. ``measured``: the caller also reads the fair
    probability, so a book without one (fewer than three houses) leaves both to the consensus: a price and a probability of two
    different hours would invent a value."""
    from fbi.market.core_now import best_now

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PRICE_SQL, {"fixture": fixture_id, "market": market_key, "selection": selection, "line": line,
                                "at": at, "since": at - SNAPSHOT_LOOKBACK})
        kept = cur.fetchone()
    now_ = best_now(conn, [(fixture_id, market_key)]).get((fixture_id, market_key, selection, line))
    if now_ is None or now_.read_at > at or (kept is not None and (
            kept["as_of"] >= now_.read_at or (measured and now_.p_fair is None))):
        return kept
    return {"best_odds": now_.odds, "bookmaker": now_.bookmaker, "as_of": now_.read_at, "p_fair": now_.p_fair,
            "n_bookmakers": now_.books}


def _fixture(conn: psycopg.Connection[Any], fixture_id: int, at: datetime) -> dict[str, Any]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURE_SQL, (fixture_id,))
        f = cur.fetchone()
    if f is None:
        raise RecordError("unknown_fixture", f"fixture {fixture_id} does not exist")
    if f["kickoff_at"] <= at or f["status_group"] != "scheduled":
        raise RecordError("started", "the match has started: only a match still to be played can be saved")
    return f


def save_pick(conn: psycopg.Connection[Any], *, user_id: int, fixture_id: int, market_key: str, selection: str,
              line: Decimal, at: datetime, pick_id: int | None = None, user_odds: Decimal | None = None,
              allow_shadow: bool = False) -> dict[str, Any]:
    if not valid_selection(market_key, selection, line):
        raise RecordError("invalid_selection", f"{market_key} {selection} {line} is not a selection we settle")
    _fixture(conn, fixture_id, at)
    price = _snapshot(conn, fixture_id=fixture_id, market_key=market_key, selection=selection, line=line, at=at)
    pick = None
    if pick_id is not None:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(PICK_SQL, {"pick": pick_id, "fixture": fixture_id, "market": market_key,
                                   "selection": selection, "line": line})
            pick = cur.fetchone()
        if pick is None or (pick["status"] not in ("qualified", "published") and not allow_shadow):
            raise RecordError("unknown_pick", "that PrediGol pick is not one this account can see")
    snapshot: dict[str, Any] = {
        "saved_at": at.isoformat(),
        "price": None if price is None else {"odds": str(price["best_odds"]), "bookmaker": price["bookmaker"],
                                             "as_of": price["as_of"].isoformat(),
                                             "p_fair": None if price["p_fair"] is None else str(price["p_fair"]),
                                             "n_bookmakers": price["n_bookmakers"]},
        "pick": None if pick is None else {"id": pick["id"], "status": pick["status"], "model": pick["model"],
                                           "p_model": str(pick["p_calibrated"]), "p_low": str(pick["p_calibrated_lo"]),
                                           "ev": str(pick["ev"])},
    }
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "INSERT INTO picks.user_picks (user_id, fixture_id, market_key, selection, line, origin, pick_id, odds, "
            "bookmaker, price_at, user_odds, snapshot, saved_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, "
            "%s, %s) ON CONFLICT (user_id, fixture_id, market_key, selection, line) DO NOTHING RETURNING id",
            (user_id, fixture_id, market_key, selection, line, "predigol_pick" if pick else "market",
             pick["id"] if pick else None, price["best_odds"] if price else None,
             price["bookmaker"] if price else None, price["as_of"] if price else None, user_odds, Jsonb(snapshot),
             at))
        row = cur.fetchone()
    if row is None:
        raise RecordError("already_saved", "this selection is already in your picks")
    return {"id": int(row["id"]), "snapshot": snapshot}


def remove_pick(conn: psycopg.Connection[Any], *, user_id: int, record_id: int, at: datetime) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM picks.user_picks u USING core.fixtures f WHERE u.id = %s AND u.user_id = %s "
                    "AND f.id = u.fixture_id AND f.kickoff_at > %s AND u.status = 'PENDING'", (record_id, user_id, at))
        if cur.rowcount == 0:
            raise RecordError("not_removable", "only your own pick, before its match starts, can be removed")


def set_user_odds(conn: psycopg.Connection[Any], *, user_id: int, record_id: int, user_odds: Decimal | None,
                  at: datetime) -> None:
    """The price the user says they got at their own bookmaker - until the match starts; after
    that the record is history and its price is what it settles at."""
    with conn.cursor() as cur:
        cur.execute("UPDATE picks.user_picks u SET user_odds = %s FROM core.fixtures f WHERE u.id = %s "
                    "AND u.user_id = %s AND f.id = u.fixture_id AND f.kickoff_at > %s AND u.status = 'PENDING'",
                    (user_odds, record_id, user_id, at))
        if cur.rowcount == 0:
            raise RecordError("not_editable", "only your own pick, before its match starts, can be changed")


def remove_parlay(conn: psycopg.Connection[Any], *, user_id: int, record_id: int, at: datetime) -> None:
    """Only before its first match starts: after that a parlay is history."""
    with conn.cursor() as cur:
        cur.execute("DELETE FROM picks.user_parlays p WHERE p.id = %s AND p.user_id = %s AND p.status = 'READY' "
                    "AND NOT EXISTS (SELECT 1 FROM picks.user_parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id "
                    "WHERE l.user_parlay_id = p.id AND f.kickoff_at <= %s)", (record_id, user_id, at))
        if cur.rowcount == 0:
            raise RecordError("not_removable", "only your own parlay, before its first match starts, can be removed")


@dataclass
class LegIn:
    fixture_id: int
    market_key: str
    selection: str
    line: Decimal
    odds: Decimal | None = None
    odds_captured_at: datetime | None = None
    """When the odds the user saw were captured (tz-aware). Only meaningful with ``odds``; without it the price
    taken is the newest one (``_snapshot``) and its own time is stored."""


@dataclass
class Validation:
    ok: bool
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    legs: list[dict[str, Any]] = field(default_factory=list)
    combined_odds: Decimal | None = None
    fair_probability: Decimal | None = None
    """Every leg wins, by the de-vigged market (legs of different matches treated as independent)."""
    model_probability: Decimal | None = None
    """The same by the figures PrediGol writes beside each price, where every leg has one (IA-725)."""
    expected_value: Decimal | None = None
    """combined odds x fair probability - 1: what the market's own view says the parlay is worth."""
    risk: str | None = None
    correlation: dict[str, Any] = field(default_factory=dict)
    estimated_probability: Decimal | None = None
    """Every leg wins by the figure the page writes beside its price (the houses' where it writes none), adjusted for the
    measured dependence of legs of the same competition and day - never a blind product of dependent legs."""
    dependency: dict[str, Any] = field(default_factory=dict)
    """low / medium / high and why: legs sharing a team, legs of the same competition and day, measured dependence."""
    together: list[dict[str, Any]] = field(default_factory=list)
    """The legs of one match, as the one bet they are (IA-726): what the two or more pay and how likely they are, neither of them multiplied."""


Beside = Callable[[str, str, Decimal, Decimal | None], float | None]
"""What the page writes beside a price of one match: (market, selection, line, best price now) -> PrediGol's figure, or None where the price is shown alone."""


@dataclass(frozen=True, slots=True)
class SameMatch:
    """Several selections of one match as one bet (IA-726), or why they cannot be one."""

    problem: str | None = None
    """``contradictory``: they cannot all come in; ``repeated``: one of them already holds the other; ``unmeasured``: nobody knows how often they come in together."""
    between: tuple[int, int] = (0, 1)
    """Which two, by their place among the ones of the match."""
    p: float | None = None
    multiplied: float = 1.0
    """What multiplying their figures would say."""
    odds: Decimal | None = None
    """What a house pays for all of them; None when one has no price."""
    sold_by: str | None = None
    """The house whose price it is; None: an estimate, from the price of each and how they go together."""
    measured: bool = True
    """False: how two of them go together was never measured, and they are counted as if they did not touch."""


Judge = Callable[[psycopg.Connection[Any], int, Beside, Sequence["LegIn"], Sequence[float | None], Sequence[Decimal | None]], SameMatch]
"""(the match, what its page writes beside each price, its legs, the figure and the price of each) -> what they are as one bet."""


@dataclass(frozen=True)
class MarketPolicy:
    """Whether Mi parlay takes the markets of the catalogue beyond the five (plan EA, EA-501; ``FBI_PARLAY_MARKETS_V2``) and the
    catalogue's state of a provider bet (IA-070). Built by the API layer, which reads the switch and the catalogue; without one,
    only the five are taken - as before."""

    enabled: bool = False
    state_of: Callable[[int], str] | None = None
    beside: Callable[[psycopg.Connection[Any], int, datetime], Beside] | None = None
    """IA-725: the figures the page writes beside the prices of a match. What PrediGol says of a leg is the number the reader had beside the price they
    chose; until then it was the one of the method of before, and for over 2.5 of a match the page said 74 % and the parlay added up 45 %."""
    same_match: Judge | None = None
    """IA-726: what several selections of one match are as one bet. Without it a match has one leg, as before."""


def _catalogue_leg(conn: psycopg.Connection[Any], leg: LegIn, f: dict[str, Any], at: datetime,
                   policy: MarketPolicy | None) -> tuple[str | None, dict[str, Any] | None]:
    """A leg on a market of the catalogue: the reason it is refused (or None) and its price now - best price, house, time, the
    houses that price it and its implied probability - from the prices in force (the Mercados tab's own reading)."""
    from fbi.market.eligibility import spec_for_key, verdict
    from fbi.market.in_force import book, implied, key_of, unify
    from fbi.market.rules import rule_for
    from fbi.market.settle_coverage import SeasonCoverage
    from fbi.picks.count_settlement import settle_numbers

    spec = spec_for_key(leg.market_key)
    if spec is None or rule_for(spec) is None:
        return "invalid_selection", None
    rule = rule_for(spec)
    assert rule is not None
    try:
        settle_numbers(rule, spec.kind, spec.subject, leg.selection, leg.line, dict.fromkeys(rule.columns, 0))
    except ValueError:
        return "invalid_selection", None
    current = book(conn, leg.fixture_id)
    quotes = [q for q in unify(current.quotes if current else []) if key_of(q) == leg.market_key]
    mine = [q for q in quotes if q.selection == leg.selection and q.line == leg.line]
    state = policy.state_of(spec.bet_id) if policy and policy.state_of else "en_calibracion"
    v = verdict(spec, line=leg.line, books=len({q.bookmaker_id for q in mine}), state=state,
                started=f["kickoff_at"] <= at, switch_on=bool(policy and policy.enabled),
                covered=SeasonCoverage.of_fixture(conn, leg.fixture_id).covered)
    if not v.allowed:
        return ("invalid_selection" if v.reason in ("interruptor_apagado", "sin_regla", "no_ofrecer", "sin_cobertura")
                else "quarter_line" if v.reason == "linea_de_cuarto" else "market_not_priced"), None
    if not mine:
        # ``verdict`` takes a core market read through its catalogue key (``result_1x2.FT.match``) without counting houses; with no
        # house pricing the selection there is no best price: refused like any unpriced market (BE-110; it was ``max()`` of nothing, a 500).
        return "market_not_priced", None
    top = max(mine, key=lambda q: (q.odds, -q.bookmaker_id))
    fair = implied(quotes).get((leg.selection, leg.line))
    return None, {"best_odds": top.odds, "bookmaker": top.bookmaker, "as_of": top.since,
                  "p_fair": None if fair is None else Decimal(str(round(fair[0], 6))), "n_bookmakers": len(mine),
                  "rule_key": rule.key, "settles_with": "estadisticas" if rule.family not in ("goals", "goals_half") else "marcador"}


def validate_parlay(conn: psycopg.Connection[Any], legs: list[LegIn], *, at: datetime,
                    policy: MarketPolicy | None = None) -> Validation:
    v = Validation(ok=True)
    if not MIN_LEGS <= len(legs) <= MAX_LEGS:
        v.errors.append({"code": "leg_count", "min": MIN_LEGS, "max": MAX_LEGS, "got": len(legs)})
    fixtures: dict[int, int] = {}
    teams: dict[int, int] = {}
    figures: dict[int, Beside] = {}
    of_one: dict[int, list[int]] = {}
    odds_product = Decimal(1)
    all_priced = True
    for n, leg in enumerate(legs, start=1):
        entry: dict[str, Any] = {"leg": n, "fixture_id": leg.fixture_id, "market_key": leg.market_key,
                                 "selection": leg.selection, "line": str(leg.line)}
        core = leg.market_key in CORE_MARKETS
        if core and not valid_selection(leg.market_key, leg.selection, leg.line):
            v.errors.append({"code": "invalid_selection", "leg": n})
        if quarter_line(leg.line):
            v.errors.append({"code": "quarter_line", "leg": n})
        try:
            f = _fixture(conn, leg.fixture_id, at)
        except RecordError as exc:
            v.errors.append({"code": exc.code, "leg": n})
            v.legs.append(entry)
            continue
        catalogue_price: dict[str, Any] | None = None
        if not core:
            refused, catalogue_price = _catalogue_leg(conn, leg, f, at, policy)
            if refused is not None and refused != "quarter_line":
                v.errors.append({"code": refused, "leg": n})
            if catalogue_price is not None:
                entry.update({"rule_key": catalogue_price["rule_key"], "settles_with": catalogue_price["settles_with"]})
        if leg.fixture_id in fixtures and (policy is None or policy.same_match is None):
            v.errors.append({"code": "same_fixture", "leg": n, "with": fixtures[leg.fixture_id]})
        fixtures.setdefault(leg.fixture_id, n)
        of_one.setdefault(leg.fixture_id, []).append(n)
        for team in (f["home_team_id"], f["away_team_id"]):
            if team in teams and legs[teams[team] - 1].fixture_id != leg.fixture_id:
                v.warnings.append({"code": "shared_team", "leg": n, "with": teams[team]})
            teams.setdefault(team, n)
        price = (_snapshot(conn, fixture_id=leg.fixture_id, market_key=leg.market_key, selection=leg.selection,
                           line=leg.line, at=at, measured=True) if core else catalogue_price)
        if price is not None and outlier_price(price):
            # Judged on the newest price (the one we would show now), whatever odds the request brings.
            v.errors.append({"code": "outlier_price", "leg": n})
        odds = leg.odds if leg.odds is not None else (Decimal(price["best_odds"]) if price else None)
        # The exact odds kept and when they were captured (plan CUOTAS, phase 6): the ones the user was shown (with
        # their own time, never later than now) or, without any, the newest price and its own time.
        source: str | None
        if leg.odds is not None:
            source = "shown"
            captured_at = leg.odds_captured_at
            if captured_at is not None and captured_at > at:
                v.errors.append({"code": "odds_time_in_future", "leg": n})
        else:
            source = "current" if price else None
            captured_at = price["as_of"] if price else None
        entry.update({"odds": None if odds is None else str(odds), "odds_source": source,
                      "odds_captured_at": None if captured_at is None else captured_at.isoformat(),
                      "kickoff_at": f["kickoff_at"].isoformat(),
                      "price": None if price is None else {"odds": str(price["best_odds"]),
                                                           "bookmaker": price["bookmaker"],
                                                           "as_of": price["as_of"].isoformat()}})
        if odds is None:
            all_priced = False
            v.warnings.append({"code": "no_price", "leg": n})
        else:
            odds_product *= odds
        entry["p_fair"] = None if price is None or price.get("p_fair") is None else str(price["p_fair"])
        told = None
        if policy is not None and policy.beside is not None:
            if leg.fixture_id not in figures:
                figures[leg.fixture_id] = policy.beside(conn, leg.fixture_id, at)
            told = figures[leg.fixture_id](leg.market_key, leg.selection, leg.line, None if price is None else Decimal(price["best_odds"]))
        entry["p_model"] = None if told is None else str(round(told, 6))
        entry["competition_id"] = f.get("competition_id")
        v.legs.append(entry)
    if policy is not None and policy.same_match is not None and not v.errors:
        for fixture_id, ns in of_one.items():
            if len(ns) > 1:
                _as_one(conn, v, [legs[n - 1] for n in ns], ns, policy.same_match, figures.get(fixture_id, _nothing))
    for group in v.together:
        odds_product *= _factor(v, group) or Decimal(1)
    v.ok = not v.errors
    v.combined_odds = odds_product.quantize(Decimal("0.001")) if all_priced and legs else None
    _measure(conn, v)
    return v


def _nothing(market: str, selection: str, line: Decimal, odds: Decimal | None) -> None:
    """A match whose page writes no figure."""
    return None


def _factor(v: Validation, group: Mapping[str, Any]) -> Decimal | None:
    """What the prices of the legs of one match, multiplied, have to be multiplied by to be what they pay as one bet; None when one has no price."""
    if group["odds"] is None:
        return None
    return Decimal(group["odds"]) / math.prod((Decimal(v.legs[n - 1]["odds"]) for n in group["legs"]), start=Decimal(1))


def _as_one(conn: psycopg.Connection[Any], v: Validation, legs: Sequence[LegIn], ns: Sequence[int], judge: Judge, told: Beside) -> None:
    """The legs of one match (IA-726): what they are as one bet, or what stops them."""
    entries = [v.legs[n - 1] for n in ns]
    odds = [None if e.get("odds") is None else Decimal(e["odds"]) for e in entries]
    found = judge(conn, legs[0].fixture_id, told, legs, [None if (p := e.get("p_model") or e.get("p_fair")) is None else float(p) for e in entries], odds)
    if found.problem is not None:
        a, b = sorted(found.between)
        v.errors.append({"code": f"{found.problem}_same_match", "leg": ns[b], "with": ns[a]})
        return
    product = math.prod((o for o in odds if o is not None), start=Decimal(1))
    priced = found.odds is not None and None not in odds
    v.together.append({
        "legs": list(ns), "odds": str(found.odds) if priced else None, "sold_by": found.sold_by if priced else None,
        "multiplied_odds": str(product.quantize(Decimal("0.01"))) if priced else None,
        "p": None if found.p is None else str(round(found.p, 6)), "multiplied_p": str(round(found.multiplied, 6)), "measured": found.measured})


def _measure(conn: psycopg.Connection[Any], v: Validation) -> None:
    """Probabilities, value, risk and dependence of a parlay being built - from stored numbers only."""
    from fbi.parlays import correlation
    from fbi.parlays.engine import risk_of
    from fbi.picks.daily import product_day

    legs = [leg for leg in v.legs if "kickoff_at" in leg]
    if not legs or len(legs) != len(v.legs):
        return
    lift = Decimal(1)
    for group in v.together:  # the legs of one match come in together more often, or less, than multiplying them says (IA-726)
        if group["p"] is not None and Decimal(group["multiplied_p"]) > 0:
            lift *= Decimal(group["p"]) / Decimal(group["multiplied_p"])
    if all(leg.get("p_fair") for leg in legs):
        fair = Decimal(1)
        for leg in legs:
            fair *= Decimal(leg["p_fair"])
        fair *= lift
        v.fair_probability = fair.quantize(Decimal("0.000001"))
        v.risk = risk_of(fair)
        if v.combined_odds is not None:
            v.expected_value = (v.combined_odds * fair - 1).quantize(Decimal("0.0001"))
    if all(leg.get("p_model") for leg in legs):
        model = Decimal(1)
        for leg in legs:
            model *= Decimal(leg["p_model"])
        v.model_probability = (model * lift).quantize(Decimal("0.000001"))
    estimates = correlation.latest(conn)
    groups: dict[tuple[Any, Any], list[int]] = {}
    again = {n for group in v.together for n in group["legs"][1:]}
    for leg in legs:
        if int(leg["leg"]) in again:  # of one match, one: how the rest go with it is already counted
            continue
        day = product_day(datetime.fromisoformat(leg["kickoff_at"]))
        groups.setdefault((leg.get("competition_id"), day), []).append(int(leg["leg"]))
    clusters = [ids for (comp, _), ids in groups.items() if comp is not None and len(ids) >= 2]
    pairs: list[tuple[int, int, float]] = []
    significant = False
    for ids in clusters:
        markets = {correlation.market_of(v.legs[i - 1]["market_key"], v.legs[i - 1]["selection"]) for i in ids}
        measured = [estimates[m] for m in markets if m is not None and m in estimates]
        is_significant = bool(measured and abs(measured[0].rho) > 1.96 * measured[0].se)
        significant = significant or is_significant
        v.warnings.append({"code": "same_competition_day", "legs": ids,
                           "rho": None if not measured else measured[0].rho, "significant": is_significant})
        if measured:
            rho = float(measured[0].rho)
            pairs += [(a - 1, b - 1, rho) for n, a in enumerate(ids) for b in ids[n + 1:]]
    v.correlation = {"clusters": clusters, "independent": not clusters}
    shared = [w for w in v.warnings if w.get("code") == "shared_team"]
    reasons = []
    if shared:
        reasons.append("shared_team")
    if significant:
        reasons.append("measured_dependence")
    if clusters:
        reasons.append("same_competition_day")
    level = "high" if shared or significant else "medium" if clusters else "low"
    v.dependency = {"level": level, "reasons": reasons}
    probs: list[float] = []
    for leg in legs:
        p = leg.get("p_model") or leg.get("p_fair")
        if p is None:
            probs = []
            break
        probs.append(float(p))
    if probs:
        from fbi.parlays.correlation import joint_probability

        v.estimated_probability = Decimal(str(round(joint_probability(probs, pairs) * float(lift), 6)))
        for leg, p in zip(legs, probs, strict=True):
            leg["p_used"] = str(round(p, 6))
            leg["fair_odds"] = str(round(1 / p, 3)) if p > 0 else None
    if v.fair_probability is not None and v.fair_probability < Decimal("0.02"):
        v.warnings.append({"code": "very_unlikely", "probability": str(v.fair_probability)})
    for leg in legs:
        leg.pop("competition_id", None)


REPEATED_IN = 2
"""From this many of the user's other open parlays on, a selection is told to be in them: with the one being built, three."""

REPEATED_SQL = """
SELECT l.fixture_id, l.market_key, l.selection, l.line, count(DISTINCT p.id) AS parlays
  FROM picks.user_parlays p JOIN picks.user_parlay_legs l ON l.user_parlay_id = p.id
 WHERE p.user_id = %(user)s AND p.status IN ('READY', 'ACTIVE') AND l.fixture_id = ANY(%(fixtures)s)
 GROUP BY l.fixture_id, l.market_key, l.selection, l.line HAVING count(DISTINCT p.id) >= %(least)s
"""


def repeated(conn: psycopg.Connection[Any], *, user_id: int, legs: Sequence[LegIn]) -> dict[str, Any] | None:
    """The selection of a parlay being built that is already in the most of its user's open ones (IA-729), as a warning: if it fails, all of them are lost with it. One and no more is told.
    It is the mistake in building parlays that came back in the owner's own, who asked to look for them (2 January 2027)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(REPEATED_SQL, {"user": user_id, "fixtures": [leg.fixture_id for leg in legs], "least": REPEATED_IN})
        held = {(r["fixture_id"], r["market_key"], r["selection"], r["line"]): int(r["parlays"]) for r in cur.fetchall()}
    found = [(held[key], -n) for n, leg in enumerate(legs, start=1) if (key := (leg.fixture_id, leg.market_key, leg.selection, leg.line)) in held]
    if not found:
        return None
    parlays, n = max(found)
    return {"code": "repeated_selection", "leg": -n, "parlays": parlays}


def create_parlay(conn: psycopg.Connection[Any], *, user_id: int, name: str | None, legs: list[LegIn],
                  at: datetime, policy: MarketPolicy | None = None) -> dict[str, Any]:
    v = validate_parlay(conn, legs, at=at, policy=policy)
    if not v.ok:
        raise RecordError("invalid_parlay", "the parlay breaks a rule: " + ", ".join(e["code"] for e in v.errors))
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("INSERT INTO picks.user_parlays (user_id, name, created_at, combined_odds, validation, status) "
                    "VALUES (%s, %s, %s, %s, %s, 'READY') RETURNING id",
                    (user_id, name, at, v.combined_odds, Jsonb({"warnings": v.warnings})))
        row = cur.fetchone()
        assert row is not None
        parlay_id = int(row["id"])
        for group in v.together:  # settled with them: the legs of one match are one bet (fbi.picks.product_settlement.one_bet)
            factor = _factor(v, group)
            for n in group["legs"]:
                v.legs[n - 1]["together"] = {**group, "factor": None if factor is None else str(factor)}
        for n, (leg, entry) in enumerate(zip(legs, v.legs, strict=True), start=1):
            cur.execute("INSERT INTO picks.user_parlay_legs (user_parlay_id, leg_no, fixture_id, market_key, selection, "
                        "line, odds, snapshot) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (parlay_id, n, leg.fixture_id, leg.market_key, leg.selection, leg.line,
                         Decimal(entry["odds"]) if entry.get("odds") else None, Jsonb(entry)))
    return {"id": parlay_id, "combined_odds": v.combined_odds, "warnings": v.warnings, **({"together": v.together} if v.together else {})}


# ── history ──────────────────────────────────────────────────────────────────

GROUP_SQL: dict[str, str] = {
    "predigol_picks": """
        SELECT i.status, i.profit_units AS profit, i.odds, f.kickoff_at
          FROM picks.daily_set_items i JOIN picks.daily_sets s ON s.id = i.set_id
          JOIN core.fixtures f ON f.id = i.fixture_id
         WHERE s.source = ANY(%(sources)s) AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s""",
    "my_picks": """
        SELECT u.status, u.profit_units AS profit, COALESCE(u.user_odds, u.odds) AS odds, f.kickoff_at
          FROM picks.user_picks u JOIN core.fixtures f ON f.id = u.fixture_id
         WHERE u.user_id = %(user)s AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s""",
    "predigol_parlays": """
        SELECT CASE p.status WHEN 'WON' THEN 'WIN' WHEN 'LOST' THEN 'LOSS' WHEN 'PARTIAL_VOID' THEN 'WIN'
                    WHEN 'VOID' THEN 'VOID' ELSE 'PENDING' END AS status,
               p.profit_units AS profit, p.combined_odds AS odds, p.window_from AS kickoff_at
          FROM picks.parlays p
         WHERE p.source = ANY(%(sources)s) AND p.status NOT IN ('BUILDING')
           AND EXISTS (SELECT 1 FROM picks.parlay_legs l WHERE l.parlay_id = p.id)
           AND (SELECT min(f.kickoff_at) FROM picks.parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
                 WHERE l.parlay_id = p.id) >= %(since)s
           AND (SELECT min(f.kickoff_at) FROM picks.parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
                 WHERE l.parlay_id = p.id) < %(until)s""",
    "my_parlays": """
        SELECT CASE p.status WHEN 'WON' THEN 'WIN' WHEN 'LOST' THEN 'LOSS' WHEN 'PARTIAL_VOID' THEN 'WIN'
                    WHEN 'VOID' THEN 'VOID' ELSE 'PENDING' END AS status,
               p.profit_units AS profit, p.combined_odds AS odds, p.created_at AS kickoff_at
          FROM picks.user_parlays p
         WHERE p.user_id = %(user)s
           AND (SELECT min(f.kickoff_at) FROM picks.user_parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
                 WHERE l.user_parlay_id = p.id) >= %(since)s
           AND (SELECT min(f.kickoff_at) FROM picks.user_parlay_legs l JOIN core.fixtures f ON f.id = l.fixture_id
                 WHERE l.user_parlay_id = p.id) < %(until)s""",
}


@dataclass
class GroupStats:
    total: int = 0
    pending: int = 0
    won: int = 0
    lost: int = 0
    push: int = 0
    void: int = 0
    staked: Decimal = Decimal(0)
    profit: Decimal = Decimal(0)
    priced: int = 0
    """Settled records with a price, the ones profit is counted over."""
    spread: Decimal = Decimal(0)
    """What each stake paid over one, added up: what the margin of the ROI is made of."""

    @property
    def hit_rate(self) -> float | None:
        decided = self.won + self.lost
        return self.won / decided if decided else None

    @property
    def roi(self) -> float | None:
        return float(self.profit / self.staked) if self.staked else None


def period_bounds(period: Period, *, at: datetime, tz: str) -> tuple[datetime, datetime]:
    zone = ZoneInfo(tz)
    local_midnight = at.astimezone(zone).replace(hour=0, minute=0, second=0, microsecond=0)
    until = local_midnight + timedelta(days=1)
    days = {"today": 1, "7d": 7, "30d": 30}.get(period)
    since = local_midnight - timedelta(days=days - 1) if days else datetime(2000, 1, 1, tzinfo=zone)
    return since, until


def history(conn: psycopg.Connection[Any], *, user_id: int, period: Period, tz: str, at: datetime,
            include_evaluation: bool) -> dict[str, GroupStats]:
    since, until = period_bounds(period, at=at, tz=tz)
    # The evaluation records are their own superset view (qualified picks are in it too): the
    # preview shows them alone, as the board does, never added to the qualified ones.
    sources = ["evaluation"] if include_evaluation else ["qualified"]
    out: dict[str, GroupStats] = {}
    for group, sql in GROUP_SQL.items():
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, {"user": user_id, "since": since, "until": until, "sources": sources})
            out[group] = counted(cur.fetchall())
    return out


def spread_of(odds: Decimal | None) -> Decimal:
    """The variance of one unit at a fair price: what it pays over one. A record without its price counts as one at 2.00."""
    return max(Decimal(odds) - 1, Decimal(0)) if odds is not None else Decimal(1)


def counted(rows: Iterable[Mapping[str, Any]]) -> GroupStats:
    """Records (``status``, ``profit``, ``odds``) counted: how each ended and what one unit on each made."""
    stats = GroupStats()
    for r in rows:
        stats.total += 1
        status = str(r["status"])
        if status == "PENDING":
            stats.pending += 1
            continue
        if status in ("WIN", "HALF_WIN"):
            stats.won += 1
        elif status in ("LOSS", "HALF_LOSS"):
            stats.lost += 1
        elif status == "PUSH":
            stats.push += 1
        else:
            stats.void += 1
        if r["profit"] is not None:
            stats.priced += 1
            stats.profit += Decimal(r["profit"])
            if status != "VOID":
                stats.staked += Decimal(1)
                stats.spread += spread_of(r["odds"])
    return stats
