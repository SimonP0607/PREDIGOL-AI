"""What the last match day of a league came to (UX-625), who won its last final (UX-629) and how its season ends (UX-635). Read only."""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Path

from fbi.api.contracts.champion import ChampionOut
from fbi.api.contracts.round_recap import RoundRecapOut
from fbi.api.contracts.season_outlook import SeasonOutlookOut
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope
from fbi.api.services import champion, season_outlook
from fbi.api.services import round_recap as svc

router = APIRouter(tags=["competitions"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


@router.get("/competitions/{competition_id}/round-recap", response_model=Envelope[RoundRecapOut | None])
def get_round_recap(conn: Db, competition_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[RoundRecapOut | None]:
    """The last match day of the competition that is over: its matches with the forecast each had, the clubs that went up and down in the
    table with it, who leads, and the eleven best rated. ``data`` is null without one: no numbered round over yet, or a month since the
    last."""
    return svc.public(conn, competition_id)


@router.get("/competitions/{competition_id}/champion", response_model=Envelope[ChampionOut | None])
def get_champion(conn: Db, competition_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[ChampionOut | None]:
    """Who won the last final of the competition that gave a title, how, and the forecast each of its matches had. ``data`` is null where its
    title is not decided by a final, while the final is being played, and once the competition is played again after it."""
    return champion.public(conn, competition_id)


@router.get("/competitions/{competition_id}/season-outlook", response_model=Envelope[SeasonOutlookOut | None])
def get_season_outlook(conn: Db, competition_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[SeasonOutlookOut | None]:
    """How the season being played ends: of every club, in how many of a hundred seasons played out from here it ends in each line of the table
    (champion, each cup, relegation...), between which points, and the same with each result of its next match; the race for the title day by day,
    and the measure of it all. ``data`` is null where nothing can be said: no figures yet, or the season is over."""
    return season_outlook.public(conn, competition_id)
