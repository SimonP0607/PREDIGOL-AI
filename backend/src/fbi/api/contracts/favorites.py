"""A reader's favourite leagues, teams, players and markets, the houses they play at (BE-132), the welcome and the hints (plan
UX, A13 and 3.1): what the page reads and sends. The favourites order and filter what a reader is shown; they never change a pick, a probability, a state
or a price."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from fbi.api.contracts.common import Contract
from fbi.api.contracts.exchanges import ExchangeKey
from fbi.api.contracts.personal import FollowedMarketKey
from fbi.api.contracts.product import CompetitionBadge, TeamBadge

WelcomeStep = Literal["football", "houses", "about"]
Hint = Literal["picks", "match", "parlay", "my_picks"]


class PlayerBadge(Contract):
    id: int = Field(description="core.players id (the one the line-ups and the player's page carry).")
    name: str
    position: str | None
    team: str | None = Field(description="The club or national team of the player's latest line-up in a league PrediGol "
                                         "follows, to tell two players of one name apart; None when unknown.")


class BookmakerBadge(Contract):
    """A house of «Mis casas» (plan de correcciones UX, AP-P10; DM-08; BE-132)."""

    id: int = Field(description="PrediGol's id of the house (market.bookmakers): the one the match's catalogue («Mercados») "
                                "gives in ``books[].bookmaker_id``, and the one ``PUT /me/favorites`` takes.")
    provider_id: int = Field(description="API-Football's id of the house: the one Cuotas gives (``bookmakers[].id`` and "
                                         "the ``books`` of «Comparar casas»). It differs from ``id`` for most houses.")
    name: str
    recent: bool = Field(description="True when the house has a closing price in a match of the last 30 days. A house the "
                                     "reader keeps stays when it stops pricing: the page says «Sin cuotas en los últimos 30 "
                                     "días».")
    licensed: bool = Field(default=False, description="True when the house is in Coljuegos' list of authorised operators "
                                                      "(``fbi.api.licensed``): the page lists those apart, first (UX-568).")


class ExchangeBadge(Contract):
    """A prediction market or a betting exchange of «Mis casas y mercados» (UX-568)."""

    key: ExchangeKey
    name: str
    kind: Literal["prediction", "betting"] = Field(description="prediction: a prediction market. betting: an exchange where people "
                                                               "bet with each other.")


class FavoritesView(Contract):
    leagues: list[CompetitionBadge] = Field(description="The leagues the reader follows, in the order chosen.")
    teams: list[TeamBadge]
    players: list[PlayerBadge] = Field(description="The players the reader follows, in the order chosen (3.1).")
    markets: list[FollowedMarketKey] = Field(description="The markets the reader follows, in the order chosen (3.1).")
    catalog_markets: list[str] = Field(default_factory=list, description="The markets of a match's catalogue the reader "
                                       "follows (``corners_over_under.FT.match``: code, period, subject), in the order "
                                       "chosen (CUOTAS, BE-025). Apart from ``markets``, the five classic ones.")
    muted_teams: list[int] = Field(default_factory=list, description="The followed teams whose bell is off (decision 8): "
                                   "no line-up notice and out of the day's summary.")
    idle_teams: list[int] = Field(default_factory=list, description="The followed teams with no match of a league PrediGol "
                                  "follows in the window (AP-B06): followed all the same; Home says why they do not appear.")
    suggested: bool = Field(description="True while the reader has chosen none: these are the ones suggested for Colombia, "
                                        "labelled as suggested.")
    max_leagues: int
    max_teams: int
    max_players: int
    max_markets: int
    max_catalog_markets: int = Field(default=10, description="How many catalogue markets a reader may follow.")
    personalization: bool = Field(description="FBI_PERSONALIZATION: false gives every reader the common view (Home "
                                              "without «Hoy en tus ligas»).")
    bookmakers: list[BookmakerBadge] = Field(default_factory=list, description="«Mis casas» (BE-132): the houses the reader "
                                             "plays at, in the order chosen. Empty while FBI_MY_BOOKS is off (``my_books`` "
                                             "in ``/auth/me``).")
    max_bookmakers: int = Field(default=10, description="How many houses a reader may keep.")
    exchanges: list[ExchangeBadge] = Field(default_factory=list, description="The markets the reader uses beside their houses "
                                           "(UX-568), in the order chosen. Empty while FBI_MY_BOOKS or FBI_EXCHANGES is off; one "
                                           "the owner leaves out is kept and not named.")


class FavoritesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leagues: list[int] = Field(default_factory=list, max_length=50)
    teams: list[int] = Field(default_factory=list, max_length=50)
    players: list[int] | None = Field(default=None, max_length=50, description="Left out: the players the reader follows "
                                      "stay (a page from before 3.1 never clears them); [] clears them.")
    markets: list[FollowedMarketKey] | None = Field(default=None, max_length=10, description="Left out: the markets the reader "
                                            "follows stay; [] clears them.")
    catalog_markets: list[str] | None = Field(default=None, max_length=20, description="Left out: the catalogue markets "
                                              "the reader follows stay (a page from before BE-025 never clears them); "
                                              "[] clears them.")
    bookmakers: list[int] | None = Field(default=None, max_length=20, description="«Mis casas» (BE-132), PrediGol's ids of "
                                         "the houses: left out, the houses the reader keeps stay; [] clears them. A new one "
                                         "must have a closing price in a match of the last 30 days. Ignored while "
                                         "FBI_MY_BOOKS is off.")
    exchanges: list[ExchangeKey] | None = Field(default=None, max_length=10, description="The markets the reader uses (UX-568): left "
                                                "out, the ones they keep stay; [] clears them. Ignored while FBI_MY_BOOKS or "
                                                "FBI_EXCHANGES is off.")


class FavoriteOptions(Contract):
    leagues: list[CompetitionBadge] = Field(description="Every league PrediGol follows, by country and name.")
    teams: list[TeamBadge] = Field(description="Teams whose name matches the search (two letters or more; without accents "
                                               "or case), at most 20: the ones with matches of a league PrediGol follows "
                                               "first, then the rest (AP-B06).")
    idle_teams: list[int] = Field(default_factory=list, description="Among ``teams``, the ones with no match of a league "
                                  "PrediGol follows in the window: the page says «Todavía sin partidos que sigamos».")
    players: list[PlayerBadge] = Field(default_factory=list, description="Players who appeared in a line-up of those "
                                       "leagues whose name matches the search (three letters or more; without accents or "
                                       "case), at most 20.")
    bookmakers: list[BookmakerBadge] = Field(default_factory=list, description="«Mis casas» (BE-132): the houses with a "
                                             "closing price in a match of the last 30 days, by name, and the ones the reader "
                                             "keeps that no longer price (``recent`` false). Empty while FBI_MY_BOOKS is off.")
    exchanges: list[ExchangeBadge] = Field(default_factory=list, description="The markets a reader may keep beside their houses "
                                           "(UX-568). Empty while FBI_MY_BOOKS or FBI_EXCHANGES is off.")


class OnboardingState(Contract):
    welcome_due: bool
    welcome_steps: list[WelcomeStep] = Field(description="football: the favourites; houses: «Mis casas y mercados», and about: «Qué es PrediGol» - only for a "
                                                         "new account (an existing one sees the favourites alone).")
    onboarded_at: datetime | None
    hints_seen: list[str]


class HintIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hint: Hint


class TeamNotifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_id: int = Field(ge=1, le=2**31)
    notify: bool
