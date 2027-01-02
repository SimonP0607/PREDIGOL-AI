"""The product's screens in one request each: home, picks, parlays.

``preview=shadow`` lays unqualified shadow picks out exactly as a user would see
qualified ones, so the owner can review the design while no model has qualified. It
is refused (403) to every account without the shadow-preview permission, and every
answer says which source it was built from.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any, Literal

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.builder import BuiltParlay
from fbi.api.contracts.explanation import PickExplanation
from fbi.api.contracts.houses import PickHouses
from fbi.api.contracts.product import Home, Parlay, ParlayWhy, PicksBoard, StartedPick
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope, ok
from fbi.api.errors import ApiError
from fbi.api.security import App
from fbi.api.services import (
    explanation,
    featured,
    houses,
    parlay_states,
    parlay_why,
    product,
)
from fbi.auth.roles import Permission
from fbi.auth.service import Principal
from fbi.parlays import builder

router = APIRouter(tags=["product"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Preview = Annotated[Literal["shadow"] | None, Query(
    description="SUPER_ADMIN only: show unqualified shadow picks laid out as the product would. Never a user's view.")]
Market = Annotated[str | None, Query(max_length=10, pattern=r"^(1X2|OU|BTTS|AH|DC)$")]
MarketKey = Literal["1X2", "OU", "BTTS", "AH", "DC"]
MAX_COMPETITIONS = 40


def _shadow(preview: str | None, principal: Principal) -> bool:
    if preview is None:
        return False
    if not principal.can(Permission.SHADOW_PREVIEW):
        raise ApiError(403, "forbidden", "the shadow preview is for the Admin Console only")
    return True


@router.get("/home", response_model=Envelope[Home])
def get_home(conn: Db, principal: App, preview: Preview = None) -> Envelope[Home]:
    """Top picks with value now, the parlay of the day and the multi-day parlay, live matches with the most
    data, best prices against the market, and the next relevant fixtures. ``featured_analyses`` (contract C-12, AD-J09) only while
    FBI_MATCH_INTELLIGENCE is on: the published analyses Home features - never one in the shadow, the owner's preview included."""
    answer = product.home(conn, include_shadow=_shadow(preview, principal))
    shown = featured.for_home(conn, user_id=principal.user_id)
    if shown is None:
        return answer
    return answer.model_copy(update={"data": answer.data.model_copy(update={"featured_analyses": shown})})


@router.get("/picks", response_model=Envelope[PicksBoard])
def get_picks(
    conn: Db,
    principal: App,
    preview: Preview = None,
    competition_id: Annotated[int | None, Query(ge=1)] = None,
    market: Market = None,
    min_odds: Annotated[Decimal | None, Query(ge=1, le=1000)] = None,
    max_odds: Annotated[Decimal | None, Query(ge=1, le=1000)] = None,
    hours: Annotated[int, Query(ge=1, le=168)] = 72,
    fixture_id: Annotated[int | None, Query(ge=1)] = None,
) -> Envelope[PicksBoard]:
    """Qualified picks kicking off in the next ``hours``, re-priced at the best price available now; and, in
    ``started``, the pre-match picks of today's matches that already kicked off, as they were taken, with the
    match's state and the result. ``fixture_id``: one match only, whenever it kicks off or kicked off."""
    return product.picks_board(conn, include_shadow=_shadow(preview, principal), competition_id=competition_id,
                               market=market, min_odds=min_odds, max_odds=max_odds, hours=hours,
                               fixture_id=fixture_id)


@router.get("/picks/{pick_id}/explanation", response_model=Envelope[PickExplanation])
def get_pick_explanation(conn: Db, principal: App, pick_id: Annotated[int, Path(ge=1, le=2**62)],
                         preview: Preview = None) -> Envelope[PickExplanation]:
    """«¿Por qué PrediGol eligió este pick?» (plan UX, B3): a published pick in five layers - the conclusion, the context and
    data of the match's reading, the market, the risks and how picks are decided - with the state a reader is shown. 404 for a
    pick a reader may not see: a shadow pick is the owner's preview only, labelled EVALUATION, never a recommendation."""
    return explanation.pick_explanation(conn, pick_id, preview=_shadow(preview, principal))


@router.get("/picks/{pick_id}/houses", response_model=Envelope[PickHouses])
def get_pick_houses(conn: Db, principal: App, pick_id: Annotated[int, Path(ge=1, le=2**62)], preview: Preview = None) -> Envelope[PickHouses]:
    """What each house and each market pays now for a pick's selection («En las tuyas», UX-568): the same for every reader, and the page keeps the ones they
    chose. 404 for a pick a reader may not see; empty once its match starts."""
    return houses.of_pick(conn, pick_id, preview=_shadow(preview, principal))


@router.get("/picks/started", response_model=Envelope[list[StartedPick]])
def get_started_picks(conn: Db, principal: App, preview: Preview = None) -> Envelope[list[StartedPick]]:
    """Today's pre-match picks whose match already kicked off (Bogotá day, at least the last six hours), as they
    were taken, with the match's state and the result - unfiltered: the page filters and pages them."""
    return product.started_board(conn, include_shadow=_shadow(preview, principal))


@router.get("/parlays/build", response_model=Envelope[BuiltParlay])
def build_parlay(
    conn: Db,
    principal: App,
    preview: Preview = None,
    hours: Annotated[int, Query(ge=builder.MIN_HOURS, le=builder.MAX_HOURS)] = 24,
    min_legs: Annotated[int, Query(ge=builder.MIN_LEGS, le=builder.MAX_LEGS)] = 2,
    max_legs: Annotated[int, Query(ge=builder.MIN_LEGS, le=builder.MAX_LEGS)] = 4,
    market: Annotated[list[MarketKey] | None, Query(description="Repeat for several; none: every market.")] = None,
    competition_id: Annotated[list[int] | None, Query(description="Repeat for several; none: every competition.")]
    = None,
    min_odds: Annotated[Decimal | None, Query(ge=1, le=1000, description="Each leg's price at least this.")] = None,
    max_odds: Annotated[Decimal | None, Query(ge=1, le=1000, description="Each leg's price at most this.")] = None,
    max_total_odds: Annotated[Decimal | None, Query(gt=1, le=100000, description="The parlay's odds at most this.")]
    = None,
    total_odds: Annotated[Decimal | None, Query(gt=1, le=1000, description="IA-726: the parlay pays about this. Only in the builder of the readings.")] = None,
    bookmaker_id: Annotated[int | None, Query(ge=1, description="IA-726: made in this house; none: in the one that leaves most of it.")] = None,
    reasoned: Annotated[bool, Query(description="IA-726: only selections that say an idea the reading of their match holds.")] = False,
) -> Envelope[BuiltParlay]:
    """The automatic parlay builder: the parlay PrediGol builds for these filters with the rule of its own parlays
    (value gate at the current price, AI review, liquidity, independence, chosen by growth at the pessimistic
    probabilities), each leg with the numbers behind it - or ``no_valid_parlay`` and why. The filters only narrow
    what the rule chooses from. Nothing is stored: saving it is ``POST /me/parlays``.

    In the owner's preview, with FBI_PARLAY_IDEAS on (IA-726), it is the builder of the readings: from every selection of the matches' five markets, the combination that pays what was
    asked for and loses least, in one house, with the reasons of the ones whose match has a reading behind them."""
    if competition_id is not None and len(competition_id) > MAX_COMPETITIONS:
        raise ApiError(422, "invalid_filters", f"at most {MAX_COMPETITIONS} competitions")
    try:
        filters = builder.Filters.of(hours=hours, min_legs=min_legs, max_legs=max_legs, markets=market or (),
                                     competitions=competition_id or (), min_odds=min_odds, max_odds=max_odds,
                                     max_total_odds=max_total_odds, total_odds=total_odds, bookmaker_id=bookmaker_id, reasoned=reasoned)
    except builder.FilterError as exc:
        raise ApiError(422, "invalid_filters", str(exc)) from exc
    return product.built_parlay(conn, filters, include_shadow=_shadow(preview, principal))


@router.get("/parlays/{kind}/why", response_model=Envelope[ParlayWhy])
def get_parlay_why(conn: Db, principal: App, kind: Literal["daily", "multiday"], preview: Preview = None) -> Envelope[ParlayWhy]:
    """IA-278 «Por qué estas dos»: for the parlay this page shows, each leg's short why (the same sentence as its pick's card) and the
    combination in words - distinct matches treated as independent, how often all win together («1 de cada N») and that one miss loses it.
    Follows FBI_PICK_WHY: off - 404; shadow - the owner's preview only; on - readers."""
    return ok(parlay_why.parlay_why(conn, kind, include_shadow=_shadow(preview, principal)))


@router.get("/parlays/{kind}", response_model=Envelope[Parlay])
def get_parlay(conn: Db, principal: App, kind: Literal["daily", "multiday"], preview: Preview = None) -> Envelope[Parlay]:
    """Daily: five legs in the next 24 hours. Multi-day: six or seven legs in the next 48 hours. Every leg must
    pass the value gate; when not enough do, the answer is ``no_valid_parlay`` - never a padded parlay. ``state`` (contract C-04,
    AD-J05) only while FBI_MATCH_INTELLIGENCE is on and only for what a reader is shown: the state of the set and how it is built."""
    answer = product.parlay_board(conn, kind, include_shadow=_shadow(preview, principal))
    state = parlay_states.public_state(answer.data)
    if state is None:
        return answer
    return answer.model_copy(update={"data": answer.data.model_copy(update={"state": state})})
