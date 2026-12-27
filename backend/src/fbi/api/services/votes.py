"""«¿Quién gana?» (UX-527): a match's vote as one reader has it.

* Before they vote nothing of the others is told; once they voted, or the match started, how the readers, PrediGol and the houses see it.
* The readers' share from ``READERS_NEEDED`` votes on. PrediGol's is the forecast of the match's own page (``forecast.result_forecasts``);
  the houses', their prices in force without the margin (``fbi.market.in_force``), and never to who chose «solo fútbol».
* The duel: the finished matches the reader voted in and PrediGol had a forecast of when they started. Its call is its likeliest result, the
  first of two equal ones, as the page says.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, cast

from fbi.api.contracts.votes import (
    MatchVote,
    VoteDuel,
    VoteReaders,
    VoteSplit,
    VoteViews,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_one
from fbi.api.services.forecast import ResultForecast, result_forecasts
from fbi.api.switches import wellbeing_on
from fbi.customer import votes as store
from fbi.customer import wellbeing
from fbi.customer.votes import CHOICES, Choice
from fbi.market.in_force import book, implied, unify

READERS_NEEDED: Final = 20
COMPARED_NEEDED: Final = 10
RESULT_BET: Final = 1
"""The full-time result, among the houses' bets."""

MATCH_SQL: Final = """
SELECT f.kickoff_at, f.status_group, f.status_short, r.reg_goals_home, r.reg_goals_away
  FROM core.fixtures f LEFT JOIN core.fixture_results r ON r.fixture_id = f.id WHERE f.id = %(id)s
"""


def _split(of: Mapping[Any, float | int]) -> VoteSplit | None:
    whole = sum(of.values())
    if whole <= 0 or any(c not in of for c in CHOICES):
        return None
    home, draw, away = (round(float(of[c]) / float(whole), 4) for c in CHOICES)
    return VoteSplit(home=home, draw=draw, away=away)


def _forecast_split(f: ResultForecast | None) -> VoteSplit | None:
    return None if f is None else VoteSplit(home=float(f.home), draw=float(f.draw), away=float(f.away))


def call_of(f: ResultForecast) -> Choice:
    """PrediGol's likeliest result, the first of two equal ones."""
    said: dict[Choice, Decimal] = {"home": f.home, "draw": f.draw, "away": f.away}
    return max(CHOICES, key=lambda c: said[c])


def houses_split(conn: Conn, fixture_id: int) -> VoteSplit | None:
    prices = book(conn, fixture_id)
    result = [q for q in unify(prices.quotes) if q.bet_id == RESULT_BET and q.period == "FT" and q.subject == "match"] if prices else []
    shares = implied(result)
    return _split({cast(Choice, selection.lower()): share[0] for (selection, _line), share in shares.items()})


def duel(conn: Conn, user_id: int) -> VoteDuel:
    done = store.played(conn, user_id)
    said = result_forecasts(conn, [p.fixture_id for p in done])
    both = [(p, call_of(f)) for p in done if (f := said.get(p.fixture_id)) is not None and f.known_at <= p.kickoff_at]
    return VoteDuel(votes=store.total_of(conn, user_id), compared=len(both), reader=sum(p.choice == p.result for p, _ in both),
                    predigol=sum(call == p.result for p, call in both), needed=COMPARED_NEEDED)


def of_match(conn: Conn, user_id: int, fixture_id: int, at: datetime) -> Envelope[MatchVote]:
    row = fetch_one(conn, MATCH_SQL, {"id": fixture_id})
    if row is None:
        raise ApiError(404, "not_found", "no such match")
    kickoff: datetime | None = row["kickoff_at"]
    is_open = row["status_group"] == "scheduled" and kickoff is not None and kickoff > at
    mine = store.mine(conn, user_id, fixture_id)
    finished = row["status_short"] in ("FT", "AET", "PEN") and row["reg_goals_home"] is not None and row["reg_goals_away"] is not None
    views, call = None, None
    if mine is not None or not is_open:
        counted = store.counts(conn, fixture_id)
        total = sum(counted.values())
        # once it started, the last one before: a forecast is not made again in play, and one that were would not be what it said
        said = result_forecasts(conn, [fixture_id], at=at if is_open or kickoff is None else kickoff).get(fixture_id)
        no_prices = wellbeing_on() and wellbeing.read(conn, user_id).active(at)
        views = VoteViews(
            readers=VoteReaders(total=total, split=_split(counted) if total >= READERS_NEEDED else None, needed=READERS_NEEDED),
            predigol=_forecast_split(said), houses=houses_split(conn, fixture_id) if is_open and not no_prices else None)
        call = call_of(said) if finished and said is not None else None
    return ok(MatchVote(fixture_id=fixture_id, open=is_open, mine=mine, views=views, predigol=call,
                        result=store.outcome(int(row["reg_goals_home"]), int(row["reg_goals_away"])) if finished else None,
                        duel=duel(conn, user_id)))


__all__ = ["COMPARED_NEEDED", "READERS_NEEDED", "call_of", "duel", "houses_split", "of_match"]
