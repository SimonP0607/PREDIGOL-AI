"""The owner's picks in evaluation, born from the reading of their match (IA-635; his eighth decision, 28-dic-2026: «Se reemplazan en su vista por los nuevos apenas
estén»). Only while ``FBI_PICK_IDEAS`` is ``on`` and only for his preview: a reader's board does not come here.

They are served in the shapes of the board of before - the card, the pick already started, the set of the day - so that the page shows them today; the contract with
everything they carry (the ten answers, their life, what is studied over 3,00) is C-19, for the design of their own card. What changes with them, in his nine
decisions: one figure, the page's (1 and 6); the ones that stand and no other, in the order of their reasons and not of their value (2); the five with most behind
them on the front.

The figure and the price are those of the last look of the worker, a quarter of an hour old at most (``intel.idea_pick_now``). Read only.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final, Literal, cast

from fbi.api.contracts.product import (
    CompetitionBadge,
    PickArgument,
    PickArguments,
    PickCard,
    PickNews,
    PicksBoard,
    PickWhy,
    StartedPick,
    TeamBadge,
)
from fbi.api.contracts.records import DailyItem, DailySet
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import Conn, Row, fetch_all
from fbi.api.repositories import product as repo
from fbi.api.services import price_now
from fbi.core import side_names
from fbi.core.said_here import said_here
from fbi.parlays.engine import Reject
from fbi.picks.daily import DAY_TZ, day_bounds
from fbi.picks.ideas.catalogue import BY_NAME, COUNTS_VERSION, FRONT, VERSION

Q6: Final = Decimal("0.000001")
TOP_WINDOW: Final = timedelta(hours=24)
FIRST_ID: Final = 1_000_000_000_000
"""The ids of these picks start here (migration 0215): below it, a pick of ``picks.picks``."""
LEVELS: Final[Mapping[str, Literal["confirmada", "probable", "rumor", "contradictoria"]]] = {
    "CONFIRMED": "confirmada", "PROBABLE": "probable", "RUMOR": "rumor", "CONTRADICTORY": "contradictoria"}
STAGES: Final[tuple[tuple[timedelta, Literal["T-24h", "T-12h", "T-6h", "T-3h"]], ...]] = (
    (timedelta(hours=4, minutes=30), "T-3h"), (timedelta(hours=9), "T-6h"), (timedelta(hours=18), "T-12h"))


def ours(pick_id: int) -> bool:
    """Whether an id is of one of these picks."""
    return pick_id >= FIRST_ID


def _dec(x: Any) -> Decimal:
    return Decimal(str(x))


def _marks(r: Row) -> side_names.Marks:
    return side_names.marks(str(r["home_name"]), str(r["away_name"]), national=bool(r.get("home_is_national")))


def apart(r: Mapping[str, Any]) -> bool:
    """Whether a pick is of a corner, a card or a shot (IA-636): in evaluation in its match and in the list, and never among the five of the front nor in the set of the
    day - it is measured apart, and one house alone may price it."""
    return BY_NAME[str(r["idea"])].apart


def market_key(r: Mapping[str, Any]) -> str:
    """The market as the page names it: one of the five by its own key, and any other by the stable one of the prices («corners_over_under.FT.match»)."""
    return str(r["content"]["pick"]["key"]) if apart(r) else str(r["market_key"])


def told(text: str, of: side_names.Marks, *, spanish: bool) -> str:
    """A sentence as a reader is told it: the sides by the name of their page and, in Spanish, the words of football of Colombia."""
    text = side_names.told(text, of, spanish=spanish)
    return said_here(text) if spanish else text


def why(r: Row, *, match: bool) -> PickWhy:
    """The reason of most weight for its card and, in the answer of one match, the whole justification."""
    kept, of = r["content"], _marks(r)
    first = kept["reasons"][0]
    full = PickArguments(data_at=kept["times"]["data_at"], sentences=[
        PickArgument(es=told(s["es"], of, spanish=True), en=told(s["en"], of, spanish=False), refs=list(s["refs"]), side="against" if s["role"] == "against" else "for")
        for s in kept["text"]]) if match else None
    return PickWhy(verdict="explicable", es=told(first["es"], of, spanish=True), en=told(first["en"], of, spanish=False), facts=[str(x["ref"]) for x in kept["reasons"]],
                   against=bool(kept["against"]), has_full=True, full=full)


def news(r: Row) -> list[PickNews]:
    """The news that touch the pick: a man out of the other side speaks for it, one of its own is a risk, and the rest is context."""
    kept, of = r["content"], _marks(r)
    side = kept["idea"]["side"]
    out = []
    for i, n in enumerate(kept["news"], start=1):
        against = n["assertion"] in ("out", "doubtful") and side is not None
        relation = "contexto" if not against or n["side"] is None else "riesgo" if n["side"] == side else "confirma"
        out.append(PickNews(evidence_id=i, relation=cast(Any, relation), level=LEVELS[n["status"]], side=n["side"], kind=str(n["kind"]),
                            claim=told(n["es"], of, spanish=True), source=n["outlet"]))
    return sorted(out, key=lambda n: ("riesgo", "confirma", "contexto").index(n.relation))


def _badges(r: Row) -> dict[str, Any]:
    return {"competition": CompetitionBadge(id=int(r["competition_id"]), name=r["competition_name"], country=r["competition_country"], logo_url=r["competition_logo"],
                                            flag_url=r["competition_flag"]),
            "home": TeamBadge(id=int(r["home_team_id"]), name=r["home_name"], logo_url=r["home_logo"]),
            "away": TeamBadge(id=int(r["away_team_id"]), name=r["away_name"], logo_url=r["away_logo"])}


def card(r: Row, moment: datetime, *, match: bool) -> PickCard:
    """A pick that stands, with the figure and the price of the last look at it."""
    looked = bool(r["looked"])
    page = _dec(r["now_page"] if looked and r["now_page"] is not None else r["p_page"])
    houses = r["now_houses"] if looked else r["p_houses"]
    price, by, at = (r["now_odds"], r["now_bookmaker"], r["now_price_at"]) if looked else (r["odds"], r["bookmaker"], r["price_at"])
    takes = price is not None and _dec(price) >= _dec(r["min_odds"])
    return PickCard(
        pick_id=int(r["pick_id"]), fixture_id=int(r["fixture_id"]), kickoff_at=r["kickoff_at"], **_badges(r), market_key=market_key(r), selection=r["selection"],
        line=_dec(r["line"]), status="shadow", model=COUNTS_VERSION if apart(r) else VERSION, best_odds=None if price is None else _dec(price), bookmaker=by, price_at=at, p_model=page,
        p_market=None if houses is None else _dec(houses), fair_odds=None if not houses else (1 / _dec(houses)).quantize(Decimal("0.001"), ROUND_HALF_UP),
        edge=None if houses is None else page - _dec(houses), ev=None if price is None else (_dec(price) * page - 1).quantize(Q6, ROUND_HALF_UP),
        freshness="none" if at is None else price_now.freshness(at, moment), value_now=takes,
        value_reason=None if takes else str(Reject.NO_PRICE if price is None else Reject.NON_POSITIVE_EV),
        why=why(r, match=match), news=news(r), user_status="EVALUATION", status_reason="evaluation", context_pending=False)


def started(conn: Conn, *, moment: datetime, since: datetime, fixture_id: int | None = None) -> list[StartedPick]:
    """The picks that stood when their match started, as they were taken, with what the match is doing and how each ended."""
    from fbi.api.services.product import started_pick

    out = []
    for r in repo.idea_started(conn, now=moment, since=since, fixture_id=fixture_id):
        page, houses, taken = _dec(r["p_model"]), _dec(r["p_market"]), _dec(r["odds_taken"])
        row = {**r, "market_key": market_key(r), "pick_status": "shadow", "model": COUNTS_VERSION if apart(r) else VERSION, "fair_odds": (1 / houses).quantize(Decimal("0.001"), ROUND_HALF_UP), "edge": page - houses,
               "ev": (taken * page - 1).quantize(Q6, ROUND_HALF_UP), "evaluations": 1, "review_reason": None, "near_close_odds": None, "line_value": None}
        out.append(started_pick(row, moment).model_copy(update={"why": why(r, match=fixture_id is not None)}))
    return out


def board(conn: Conn, *, moment: datetime, started_from: datetime, competition_id: int | None, market: str | None, min_odds: Decimal | None, max_odds: Decimal | None,
          hours: int, fixture_id: int | None) -> Envelope[PicksBoard]:
    rows = repo.idea_picks(conn, now=moment, until=moment + timedelta(hours=hours), fixture_id=fixture_id)
    every = [card(r, moment, match=fixture_id is not None) for r in sorted(rows, key=apart)]  # the counts after the others, each in the order of their reasons

    def asked(p: PickCard | StartedPick) -> bool:
        return (competition_id is None or p.competition.id == competition_id) and (market is None or p.market_key == market)

    shown = [p for p in every if asked(p) and (min_odds is None or (p.best_odds is not None and p.best_odds >= min_odds))
             and (max_odds is None or (p.best_odds is not None and p.best_odds <= max_odds))]
    top = [p for p in shown if p.model == VERSION and p.kickoff_at <= moment + TOP_WINDOW][:FRONT]
    body = PicksBoard(
        source="shadow_preview", top=top, picks=shown, competitions=sorted({p.competition.id: p.competition for p in every}.values(), key=lambda c: c.name),
        markets=sorted({p.market_key for p in every if p.model == VERSION}), window_hours=hours, reason="no_shadow_picks" if not every else "no_picks_match_filters" if not shown else None,
        started=[p for p in started(conn, moment=moment, since=started_from, fixture_id=fixture_id) if asked(p)])
    return ok(body, count=len(shown), data_as_of=max((p.price_at for p in shown if p.price_at is not None), default=None))


def _stage(before: timedelta) -> Literal["T-24h", "T-12h", "T-6h", "T-3h"]:
    return next((name for limit, name in STAGES if before <= limit), "T-24h")


def day_set(conn: Conn, day: date, *, moment: datetime) -> DailySet | None:
    """The five of the day with most behind them, the ones of matches already started among them; None on a day without one."""
    from fbi.api.services.records import MATCH_COLS, MATCH_JOINS, match_of

    start, end = day_bounds(day)
    rows = fetch_all(conn, DAY_SQL.format(cols=MATCH_COLS, joins=MATCH_JOINS.format(alias="p")), {"start": start, "end": end, "front": FRONT, "version": VERSION})
    if not rows:
        return None
    asked = {i: ((int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]), _dec(r["line"])), _dec(r["odds"])) for i, r in enumerate(rows)
             if r["result"] is None and price_now.has_price_now(r.get("m_status_short"), r["m_kickoff_at"], moment)}
    prices = price_now.read(conn, asked, at=moment)
    items = [_item(i, r, prices.get(i), match_of(r, moment)) for i, r in enumerate(rows)]
    status: Literal["BUILDING", "COMPLETE", "SETTLED"] = "SETTLED" if all(r["result"] is not None for r in rows) else "BUILDING"
    return DailySet(id=FIRST_ID + day.toordinal(), day=day, timezone=str(DAY_TZ), source="evaluation", rule_version=VERSION, status=status, items=items)


def _item(i: int, r: Row, now_: Any, match: Any) -> DailyItem:
    page = _dec(r["p_page"])
    named = {**r, "home_name": match.home.name, "away_name": match.away.name}
    return DailyItem(
        rank=i + 1, pick_id=int(r["pick_id"]), match=match, market_key=r["market_key"], selection=r["selection"], line=_dec(r["line"]),
        stage=_stage(r["m_kickoff_at"] - r["known_at"]), selected_at=r["known_at"], odds=_dec(r["odds"]), bookmaker=r["bookmaker"], price_at=r["price_at"], p_model=page,
        p_low=page, p_market=page if r["p_houses"] is None else _dec(r["p_houses"]), ev=(_dec(r["odds"]) * page - 1).quantize(Q6, ROUND_HALF_UP), model=VERSION,
        status=cast(Any, "PENDING" if r["result"] is None else str(r["result"]).upper()), profit_units=r["profit_units"], settled_at=r["settled_at"],
        user_status="EVALUATION", status_reason="evaluation", context_pending=False, price_now=now_, why=why(named, match=False))


DAY_SQL: Final = """
SELECT p.id AS pick_id, p.fixture_id, p.market_key, p.selection, p.line, p.known_at, p.odds, p.bookmaker, p.price_at, p.p_page, p.p_houses, p.content,
       th.is_national AS home_is_national, pr.status AS result, pr.profit_units, pr.settled_at, {cols}
  FROM intel.idea_picks p
{joins}
  JOIN LATERAL (SELECT x.event FROM intel.idea_pick_events x WHERE x.pick_id = p.id AND x.at < f.kickoff_at ORDER BY x.at DESC, x.id DESC LIMIT 1) e ON true
  LEFT JOIN LATERAL (SELECT x.status, x.profit_units, x.settled_at FROM intel.idea_pick_results x WHERE x.pick_id = p.id
                      ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) pr ON true
 WHERE p.scope = 'pick' AND p.version = %(version)s AND e.event IN ('publicado', 'confirmado') AND f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s
 ORDER BY p.strength DESC, f.kickoff_at, p.id LIMIT %(front)s
"""
