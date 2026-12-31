"""The list of matches as the product shows it (lámina P01 of the list of matches; IA-231): each match with PrediGol's result forecast as its
own page shows it and whether its Picks tab shows a reader a pick now.

Nothing is computed or decided here; the two marks COMPOSE what two pages already answer:

* ``forecast`` - the newest set of the result forecast (1X2) the match page reads (``fbi.api.services.forecast``): the same store, version and
  moment, the probabilities untouched and the page's own label («estimación preliminar» while no champion calibrator was applied). Nothing
  while readers do not see the forecast (``FBI_FORECAST_USERS=0``) and nothing for a match without the three outcomes;
* ``has_pick`` - the board of the Picks page as a reader gets it (``fbi.api.services.product.picks_board``, never the owner's preview): the
  picks RECOMMENDED at the best price now of the matches still to be played, and the ones taken before the kick-off of today's («solo verde»,
  UX-002). A pick in evaluation, downgraded, rejected or without value now is not a pick of the list either.

It lives apart from ``fbi.api.services.matches`` because the board reads the user layer's records, and ``matches`` is read by the console's
analyst and by the readers' AI, which may not reach that layer (``tests/unit/test_user_layer_isolation.py``). ``matches.list_matches`` stays
what it was for them: the list without the two marks.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any, Final, Literal, cast

import structlog

from fbi.api.cache import STALE_PRICE, shared
from fbi.api.contracts.matches import ListForecast, MatchSummary
from fbi.api.envelope import Envelope
from fbi.api.repositories import Conn
from fbi.api.repositories import fixtures as repo
from fbi.api.services import forecast as forecast_service
from fbi.api.services import matches, product

log = structlog.get_logger(__name__)

PICKS_WINDOW_HOURS: Final = 168
"""How far ahead the Picks tab of a match looks for its picks (the widest window of ``GET /picks``; the web asks the match's own with it):
the list marks the same matches."""


def with_pick(conn: Conn) -> frozenset[int]:
    """The matches whose Picks tab shows a reader a pick now: the picks and the started picks of the board a reader gets. The board keeps its
    own answer 30 seconds, so the list asks it at most twice a minute whatever is read."""
    board = product.picks_board(conn, include_shadow=False, competition_id=None, market=None, min_odds=None, max_odds=None,
                                hours=PICKS_WINDOW_HOURS).data
    return frozenset(p.fixture_id for p in board.picks) | frozenset(p.fixture_id for p in board.started)


def list_forecast(found: forecast_service.ResultForecast) -> ListForecast:
    return ListForecast(home=found.home, draw=found.draw, away=found.away, calibration=cast(Any, found.calibration), known_at=found.known_at)


def _or_none[T](conn: Conn, mark: str, read: Callable[[], T], none: T) -> T:
    """A mark, or ``none`` when it cannot be read: the list of matches must answer whatever a mark does (as ``/home`` with its featured
    analyses, ``fbi.api.services.featured``). The failure is logged, never hidden, and the read runs in its own savepoint so that a
    statement that failed does not leave the request's transaction unusable for the other mark."""
    try:
        with conn.transaction():
            return read()
    except Exception:
        log.warning("match_list.mark_failed", mark=mark, exc_info=True)
        return none


def forecasts_of(conn: Conn, fixture_ids: list[int], at: datetime) -> dict[int, ListForecast]:
    return {fid: list_forecast(f) for fid, f in forecast_service.result_forecasts(conn, fixture_ids, at=at).items()}


def marks(conn: Conn, fixture_ids: list[int], at: datetime) -> tuple[dict[int, ListForecast], frozenset[int]]:
    """The two marks of a page of matches (``matches.Marks``): the forecast of the ones that have one, and the ones with a pick."""
    no_forecast: dict[int, ListForecast] = {}
    no_pick: frozenset[int] = frozenset()
    return (_or_none(conn, "forecast", lambda: forecasts_of(conn, fixture_ids, at), no_forecast),
            _or_none(conn, "has_pick", lambda: with_pick(conn), no_pick))


@shared(15, stale=STALE_PRICE)
def list_matches(
    conn: Conn, flt: repo.FixtureFilter, *, limit: int, offset: int, order: Literal["asc", "desc"]
) -> Envelope[list[MatchSummary]]:
    """``GET /matches``: the page of ``matches.page`` with the two marks. Kept 15 seconds, as the list was."""
    return matches.page(conn, flt, limit=limit, offset=offset, order=order, marks=marks)
