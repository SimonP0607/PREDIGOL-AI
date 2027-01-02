"""Settling what the product shows: daily-set items, PrediGol's parlays, a user's picks and parlays.

Every single settles exactly as a pick does (``fbi.picks.settlement``: the regulation score,
quarter lines as two halves, a cancelled match void, a match with no official result 72 h after
the kick-off it was taken for void), at the price FROZEN on the record - the price at selection for PrediGol's
items, and for a user's pick the price they say they got, or else the price we showed when
they saved it. Profit is per unit staked.

A parlay follows its legs. Each settled leg multiplies the stake: a win by its odds, a half win by
(odds + 1) / 2 (half the stake wins at the odds, half comes back), a void or a push by 1, a half loss by 1/2
(half the stake is lost, half comes back) and a loss by 0. The profit is the product minus the stake, so:

  LOST          a leg lost outright (whatever the others are still doing) - or every leg is settled and the
                product is below 1 (a half loss that the winners do not cover): the loss can be a fraction
  WON           every leg won
  PARTIAL_VOID  every leg is settled, the product is above 1 and at least one leg was void, pushed or half won
                or lost: it pays by the factors above (the name is historical: it also covers half lines)
  VOID          every leg void or pushed, or the factors cancel out exactly: the stake comes back
  ACTIVE        none of the above yet, and a leg has kicked off

Until settle-v4 (parlay-settle-v2) a half win paid at the full odds and a half loss lost the whole parlay.

No provider request; idempotent - this pass never settles a settled record again. When the provider CORRECTS the
result of a match, ``fbi.picks.resettlement`` revisits what was settled on it (with the same rules, and a trail).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.picks import settlement
from fbi.picks.engine import TAKEN_KICKOFF

ONE = Decimal(1)


CORE: Final = frozenset({"1X2", "OU", "BTTS", "AH", "DC"})


def settle_single(r: dict[str, Any], odds: Decimal | None, *, at: datetime | None = None) -> settlement.Settlement:
    state = settlement.MatchState(r["status_short"], r["reg_goals_home"], r["reg_goals_away"],
                                  r.get("et_goals_home"), r.get("et_goals_away"),
                                  r.get("ft_goals_home"), r.get("ft_goals_away"), r.get("taken_kickoff"))
    if r["market_key"] not in CORE:
        # a leg of Mi parlay on another market of the catalogue (plan EA, EA-502): settled by its IA-070 rule
        from fbi.picks.rule_settlement import settle_by_rule

        return settle_by_rule(r["market_key"], r["selection"], Decimal(r["line"]), odds or Decimal("2"), ONE, state,
                              r.get("outcome"), at=at)
    return settlement.settle(r["market_key"], r["selection"], Decimal(r["line"]), odds or Decimal("2"), ONE, state,
                             at=at)


ZERO = Decimal(0)
HALF = Decimal("0.5")
FINAL_LEG = ("WIN", "HALF_WIN", "VOID", "PUSH", "HALF_LOSS", "LOSS")
PARLAY_RULE_VERSION = "parlay-settle-v2"


def leg_factor(status: str, odds: Decimal | None) -> Decimal | None:
    """What one settled leg does to a parlay's stake; None when the leg pays but its price is not known."""
    if status in ("VOID", "PUSH"):
        return ONE
    if status == "LOSS":
        return ZERO
    if status == "HALF_LOSS":
        return HALF
    if odds is None:
        return None
    if status == "WIN":
        return odds
    if status == "HALF_WIN":
        return (odds + ONE) / 2
    raise ValueError(f"not a settled leg status: {status!r}")


def parlay_outcome(legs: list[tuple[str, Decimal | None]]) -> tuple[str, Decimal | None] | None:
    """(status, profit per unit) once a parlay is decided, else None. ``legs``: (STATUS, odds).

    A leg lost outright decides the parlay at once; otherwise it waits for every leg. A leg that pays but has no price
    leaves the profit unknown (None) - it is never guessed - and the status then follows the legs alone."""
    statuses = [s for s, _ in legs]
    if "LOSS" in statuses:
        return "LOST", Decimal(-1)
    if any(s not in FINAL_LEG for s in statuses):
        return None
    if all(s in ("VOID", "PUSH") for s in statuses):
        return "VOID", Decimal(0)
    factors = [leg_factor(s, o) for s, o in legs]
    plain = all(s == "WIN" for s in statuses)
    if any(f is None for f in factors):
        # The profit cannot be known. Without a half loss every leg returns at least its stake: it is a win of some kind.
        if "HALF_LOSS" in statuses:
            return None
        return ("WON" if plain else "PARTIAL_VOID"), None
    product = math.prod((f for f in factors if f is not None), start=ONE)
    profit = (product - ONE).quantize(Decimal("0.0001"))
    if plain:
        return "WON", profit
    if profit > 0:
        return "PARTIAL_VOID", profit
    return ("LOST", profit) if profit < 0 else ("VOID", Decimal(0))


def one_bet(legs: Sequence[tuple[str, Decimal | None]], together: Sequence[Mapping[str, Any] | None] | None) -> list[tuple[str, Decimal | None]]:
    """The legs of a reader's parlay, each with what it pays IN it. Several of one match are one bet (IA-726) and its price is not theirs multiplied: ``factor`` is what the product has to be
    multiplied by (``fbi.userdata.records.create_parlay`` keeps it with each of them), and each carries an equal part of it. One that is given back leaves the bet: of two, the other pays its
    own price; of more, the ones that stay go on being corrected, in the part that is theirs. ``together``: what each leg keeps of it, None for the one of a match of its own."""
    out: list[tuple[str, Decimal | None]] = []
    for (status, odds), group in zip(legs, together or [None] * len(legs), strict=True):
        factor = None if group is None else group.get("factor")
        if group is None or factor is None or odds is None:
            out.append((status, odds))
            continue
        of_one = [int(n) for n in group["legs"]]
        stay = sum(legs[n - 1][0] not in ("VOID", "PUSH") for n in of_one)
        part = Decimal(stay - 1) / ((len(of_one) - 1) * stay) if stay > 1 else ZERO
        out.append((status, odds * Decimal(factor) ** part))
    return out


@dataclass
class ProductSettlementReport:
    items: int = 0
    parlay_legs: int = 0
    parlays: int = 0
    user_picks: int = 0
    user_parlay_legs: int = 0
    user_parlays: int = 0
    activated: int = 0
    sets_settled: int = 0
    pending_review: dict[str, int] = field(default_factory=dict)
    by_fixture: dict[int, int] = field(default_factory=dict)
    """Singles settled (items, legs, user picks, user legs) per fixture: what the latency record counts."""


_ONLY = " AND (%(fixtures)s::bigint[] IS NULL OR {a}.fixture_id = ANY(%(fixtures)s))"
"""Optionally only some fixtures: the fast path settles the matches that just ended."""

SINGLES: dict[str, tuple[str, str, str]] = {
    # name: (select, key columns for the update, odds expression)
    "items": ("""
        SELECT i.set_id AS k1, i.rank AS k2, i.fixture_id, i.market_key, i.selection, i.line, i.odds AS price,
               f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home, r.et_goals_away,
               r.ft_goals_home, r.ft_goals_away, """ + TAKEN_KICKOFF.format(since="i.selected_at") + """ AS taken_kickoff
          FROM picks.daily_set_items i JOIN core.fixtures f ON f.id = i.fixture_id
          LEFT JOIN core.fixture_results r ON r.fixture_id = i.fixture_id
         WHERE i.status = 'PENDING' AND """ + TAKEN_KICKOFF.format(since="i.selected_at") + """ <= %(at)s"""
              + _ONLY.format(a="i"),
              "UPDATE picks.daily_set_items SET status = %s, profit_units = %s, settled_at = %s "
              "WHERE set_id = %s AND rank = %s AND status = 'PENDING'", "price"),
    "parlay_legs": ("""
        SELECT l.parlay_id AS k1, l.leg_no AS k2, l.fixture_id, l.market_key, l.selection, l.line, l.odds AS price,
               f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home, r.et_goals_away,
               r.ft_goals_home, r.ft_goals_away, """ + TAKEN_KICKOFF.format(since="pp.created_at") + """ AS taken_kickoff
          FROM picks.parlay_legs l JOIN picks.parlays pp ON pp.id = l.parlay_id
          JOIN core.fixtures f ON f.id = l.fixture_id
          LEFT JOIN core.fixture_results r ON r.fixture_id = l.fixture_id
         WHERE l.status = 'PENDING' AND """ + TAKEN_KICKOFF.format(since="pp.created_at") + """ <= %(at)s"""
                    + _ONLY.format(a="l"),
                    "UPDATE picks.parlay_legs SET status = %s, settled_at = %s WHERE parlay_id = %s AND leg_no = %s "
                    "AND status = 'PENDING'", "price"),
    "user_picks": ("""
        SELECT u.id AS k1, NULL::int AS k2, u.fixture_id, u.market_key, u.selection, u.line,
               COALESCE(u.user_odds, u.odds) AS price, f.status_short, r.reg_goals_home, r.reg_goals_away,
               r.et_goals_home, r.et_goals_away, r.ft_goals_home, r.ft_goals_away,
               """ + TAKEN_KICKOFF.format(since="u.saved_at") + """ AS taken_kickoff
          FROM picks.user_picks u JOIN core.fixtures f ON f.id = u.fixture_id
          LEFT JOIN core.fixture_results r ON r.fixture_id = u.fixture_id
         WHERE u.status = 'PENDING' AND """ + TAKEN_KICKOFF.format(since="u.saved_at") + """ <= %(at)s"""
                   + _ONLY.format(a="u"),
                   "UPDATE picks.user_picks SET status = %s, profit_units = %s, settled_at = %s "
                   "WHERE id = %s AND status = 'PENDING'", "price"),
    "user_parlay_legs": ("""
        SELECT l.user_parlay_id AS k1, l.leg_no AS k2, l.fixture_id, l.market_key, l.selection, l.line,
               l.odds AS price, f.status_short, r.reg_goals_home, r.reg_goals_away, r.et_goals_home,
               r.et_goals_away, r.ft_goals_home, r.ft_goals_away,
               """ + TAKEN_KICKOFF.format(since="up.created_at") + """ AS taken_kickoff,
               CASE WHEN l.market_key IN ('1X2', 'OU', 'BTTS', 'AH', 'DC') THEN NULL ELSE
                    (SELECT to_jsonb(o.*) FROM market.fixture_outcomes o WHERE o.fixture_id = l.fixture_id) END AS outcome
          FROM picks.user_parlay_legs l JOIN picks.user_parlays up ON up.id = l.user_parlay_id
          JOIN core.fixtures f ON f.id = l.fixture_id
          LEFT JOIN core.fixture_results r ON r.fixture_id = l.fixture_id
         WHERE l.status = 'PENDING' AND """ + TAKEN_KICKOFF.format(since="up.created_at") + """ <= %(at)s"""
                         + _ONLY.format(a="l"),
                         "UPDATE picks.user_parlay_legs SET status = %s, settled_at = %s WHERE user_parlay_id = %s "
                         "AND leg_no = %s AND status = 'PENDING'", "price"),
}

TOGETHER: Final = "jsonb_agg(l.snapshot->'together' ORDER BY l.leg_no) AS together"
"""Of a reader's parlay: what each leg keeps of the others of its match (``one_bet``)."""

PARLAYS: dict[str, tuple[str, str, str]] = {
    "parlays": ("""
        SELECT p.id, p.status, min(f.kickoff_at) AS first_kickoff, NULL AS together,
               array_agg(l.status ORDER BY l.leg_no) AS statuses, array_agg(l.odds ORDER BY l.leg_no) AS odds
          FROM picks.parlays p JOIN picks.parlay_legs l ON l.parlay_id = p.id JOIN core.fixtures f ON f.id = l.fixture_id
         WHERE p.status IN ('READY', 'ACTIVE') GROUP BY p.id, p.status""",
                "UPDATE picks.parlays SET status = %s, profit_units = %s, settled_at = %s WHERE id = %s "
                "AND status IN ('READY', 'ACTIVE')",
                "UPDATE picks.parlays SET status = 'ACTIVE' WHERE id = %s AND status = 'READY'"),
    "user_parlays": (f"""
        SELECT p.id, p.status, min(f.kickoff_at) AS first_kickoff, {TOGETHER},
               array_agg(l.status ORDER BY l.leg_no) AS statuses, array_agg(l.odds ORDER BY l.leg_no) AS odds
          FROM picks.user_parlays p JOIN picks.user_parlay_legs l ON l.user_parlay_id = p.id
          JOIN core.fixtures f ON f.id = l.fixture_id
         WHERE p.status IN ('READY', 'ACTIVE') GROUP BY p.id, p.status""",
                     "UPDATE picks.user_parlays SET status = %s, profit_units = %s, settled_at = %s WHERE id = %s "
                     "AND status IN ('READY', 'ACTIVE')",
                     "UPDATE picks.user_parlays SET status = 'ACTIVE' WHERE id = %s AND status = 'READY'"),
}


def settle_products(conn: psycopg.Connection[Any], *, at: datetime,
                    fixture_ids: list[int] | None = None) -> ProductSettlementReport:
    """Settle what the product shows. ``fixture_ids``: only the singles on those matches (the fast path);
    parlays and day sets are always looked at, since a leg settled on any pass may decide them.
    Every write is guarded by the record's own status, so two passes never settle one thing twice."""
    report = ProductSettlementReport()
    for name, (select, update, _) in SINGLES.items():
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(select, {"at": at, "fixtures": fixture_ids})
            rows = list(cur.fetchall())
        settled = 0
        with conn.cursor() as cur:
            for r in rows:
                price = Decimal(r["price"]) if r["price"] is not None else None
                result = settle_single(r, price, at=at)
                if not result.is_final:
                    if result.review_reason:
                        report.pending_review[name] = report.pending_review.get(name, 0) + 1
                    continue
                status = result.status.value.upper()
                profit = result.profit_units if price is not None else None
                if r["k2"] is None:
                    cur.execute(update, (status, profit, at, r["k1"]))
                elif "profit_units" in update:
                    cur.execute(update, (status, profit, at, r["k1"], r["k2"]))
                else:
                    cur.execute(update, (status, at, r["k1"], r["k2"]))
                done = max(cur.rowcount, 0)
                settled += done
                if done:
                    fid = int(r["fixture_id"])
                    report.by_fixture[fid] = report.by_fixture.get(fid, 0) + done
        setattr(report, name, settled)
    for name, (select, final, activate) in PARLAYS.items():
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(select)
            rows = list(cur.fetchall())
        done = 0
        with conn.cursor() as cur:
            for r in rows:
                legs = one_bet([(str(s), Decimal(o) if o is not None else None) for s, o in zip(r["statuses"], r["odds"],
                                                                                                strict=True)], r["together"])
                outcome = parlay_outcome(legs)
                if outcome is not None:
                    cur.execute(final, (outcome[0], outcome[1], at, r["id"]))
                    done += max(cur.rowcount, 0)
                elif all(s in FINAL_LEG for s, _ in legs):
                    # Every leg is settled but the profit cannot be known (a half loss and a leg with no price):
                    # it is counted, never guessed.
                    report.pending_review[name] = report.pending_review.get(name, 0) + 1
                elif r["status"] == "READY" and r["first_kickoff"] <= at:
                    cur.execute(activate, (r["id"],))
                    report.activated += max(cur.rowcount, 0)
        setattr(report, name, done)
    with conn.cursor() as cur:
        cur.execute("UPDATE picks.daily_sets s SET status = 'SETTLED', updated_at = %s WHERE s.status = 'COMPLETE' "
                    "AND NOT EXISTS (SELECT 1 FROM picks.daily_set_items i WHERE i.set_id = s.id AND i.status = "
                    "'PENDING')", (at,))
        report.sets_settled = max(cur.rowcount, 0)
    return report
