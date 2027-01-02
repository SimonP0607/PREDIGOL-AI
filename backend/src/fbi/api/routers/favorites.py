"""A reader's favourite leagues, teams, players and markets, the welcome and the hints over HTTP (plan UX, A13 and 3.1).

* ``GET /me/favorites`` - the leagues and teams the reader follows, or the suggested ones for Colombia (labelled) while they
  have chosen none; and the players and markets they follow.
* ``PUT /me/favorites`` - they become exactly these: up to 10 leagues PrediGol follows, 20 teams PrediGol has a profile for, 20 players
  of their line-ups, 7 of the markets (the five PrediGol reads and Córners and Tarjetas) and 10 of a match's catalogue (422 beyond, never trimmed). Players and
  markets left out of the body stay as they were.
* ``GET /me/favorites/options`` - every league PrediGol follows, and the teams and players whose name matches a search (a
  team with no match of those leagues comes after the rest and is named in ``idle_teams``, AP-B06).
* «Mis casas» (BE-132; plan de correcciones UX, AP-P10; DM-08), behind FBI_MY_BOOKS: the three routes above also carry the houses
  the reader plays at (``bookmakers``, up to 10, each with PrediGol's id and the provider's) and the ones they may choose (a
  closing price in a match of the last 30 days, plus the ones they keep). Off, none is shown and a save leaves them as they are. With them,
  since UX-568 («Mis casas y mercados»), the prediction markets and the exchange the reader uses (``exchanges``), while FBI_EXCHANGES is on.
* ``GET /me/onboarding`` / ``POST /me/onboarding`` - whether the welcome is owed and its steps; done (or skipped), once.
* ``POST /me/hints`` - a first-visit hint dismissed: it never comes back.

None of these sits behind the consent or the membership gates: they are the reader's own choices, like the notification
preferences. The favourites never change a pick, a probability, a state or a price: every reader gets the same boards.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from typing import Annotated, Any, cast

import psycopg
from fastapi import APIRouter, Depends, Query

from fbi.api.cache import shared
from fbi.api.contracts.favorites import (
    BookmakerBadge,
    ExchangeBadge,
    FavoriteOptions,
    FavoritesIn,
    FavoritesView,
    HintIn,
    OnboardingState,
    PlayerBadge,
    TeamNotifyIn,
)
from fbi.api.contracts.product import CompetitionBadge, TeamBadge
from fbi.api.deps import get_db
from fbi.api.errors import ApiError
from fbi.api.licensed import licensed
from fbi.api.repositories.names import begins, holds
from fbi.api.security import App, same_site_only
from fbi.api.services.catalog_keys import catalog_key_ok
from fbi.api.switches import exchange_shown, exchanges_on, my_books_on
from fbi.auth.roles import Role
from fbi.auth.service import Principal
from fbi.core.clock import now
from fbi.customer import favorites
from fbi.customer.db import CustomerError
from fbi.providers.exchanges.base import KNOWN_AS

router = APIRouter(prefix="/me", tags=["favorites"], dependencies=[Depends(same_site_only)])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Search = Annotated[str | None, Query(max_length=40, description="Part of a team's name (two letters or more) or of a "
                                                                 "player's (three or more).")]

LEAGUES_SQL = """
SELECT id, name, country, logo_url, flag_url FROM core.competitions
 WHERE is_tracked AND (%(ids)s::bigint[] IS NULL OR id = ANY(%(ids)s))
 ORDER BY country NULLS LAST, name
"""

TEAMS_SQL = "SELECT id, name, logo_url FROM core.teams WHERE id = ANY(%s)"

SEARCH_SQL = f"""
SELECT t.id, t.name, t.logo_url, played.has_matches FROM core.teams t
 CROSS JOIN LATERAL (SELECT EXISTS (SELECT 1 FROM core.fixtures f
                                      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
                                      JOIN core.competitions c ON c.id = cs.competition_id
                                     WHERE c.is_tracked AND (f.home_team_id = t.id OR f.away_team_id = t.id)
                                       AND f.kickoff_at > now() - make_interval(days => %(days)s)) AS has_matches) played
 WHERE {holds("t.name", "raw")}
 ORDER BY played.has_matches DESC, {begins("t.name", "raw")} DESC, t.is_national DESC, t.name
 LIMIT %(limit)s
"""


PLAYERS_SQL = """
SELECT p.id, p.name, p.position, latest.team
  FROM core.players p
  LEFT JOIN LATERAL (
        SELECT t.name AS team
          FROM core.fixture_lineup_players_sided lp
          JOIN core.fixtures f ON f.id = lp.fixture_id
          JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
          JOIN core.competitions c ON c.id = cs.competition_id
          JOIN core.teams t ON t.id = CASE lp.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
         WHERE lp.provider_player_id = p.provider_player_id AND c.is_tracked
         ORDER BY f.kickoff_at DESC LIMIT 1) latest ON true
 WHERE p.id = ANY(%s)
"""
"""The reader's players, each with the team of its latest line-up (a player already followed shows even when it aged out)."""

PLAYER_SEARCH_SQL = """
WITH cand AS MATERIALIZED (
    SELECT p.id, p.provider_player_id, p.name, p.position,
           translate(lower(p.name), %(src)s, %(dst)s) LIKE %(prefix)s AS is_prefix
      FROM core.players p
     WHERE translate(lower(p.name), %(src)s, %(dst)s) LIKE %(pattern)s
     ORDER BY is_prefix DESC, p.name
)
SELECT c.id, c.name, c.position, latest.team
  FROM cand c
  CROSS JOIN LATERAL (
        SELECT t.name AS team
          FROM core.fixture_lineup_players_sided lp
          JOIN core.fixtures f ON f.id = lp.fixture_id
          JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
          JOIN core.competitions co ON co.id = cs.competition_id
          JOIN core.teams t ON t.id = CASE lp.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
         WHERE lp.provider_player_id = c.provider_player_id AND co.is_tracked
           AND f.kickoff_at > now() - make_interval(days => %(days)s)
         ORDER BY f.kickoff_at DESC LIMIT 1) latest
 LIMIT %(limit)s
"""
"""The fallback (the search index not loaded yet): the candidates by name are ordered first - prefix, then name - and the line-up
lookup runs only until the page is full (BE-090). It used to look up the line-ups of every player whose name matched before the
LIMIT: ``mar`` -> 6,000 players -> 10 s -> 500 in production."""

PLAYER_INDEX_SQL = """
WITH q AS (SELECT core.search_key(%(raw)s) AS k),
hit AS (
    SELECT e.entity_id, e.popularity, e.name_key LIKE q.k || '%%' AS is_prefix
      FROM core.search_entries e, q
     WHERE e.kind = 'player' AND q.k IS NOT NULL AND e.name_key LIKE '%%' || q.k || '%%'
),
best AS MATERIALIZED (
    SELECT DISTINCT ON (entity_id) entity_id, popularity, is_prefix FROM hit ORDER BY entity_id, is_prefix DESC, popularity DESC
),
ranked AS MATERIALIZED (
    SELECT p.id, p.provider_player_id, p.name, p.position, b.is_prefix, b.popularity
      FROM best b JOIN core.players p ON p.id = b.entity_id
     ORDER BY b.is_prefix DESC, b.popularity DESC, p.name
),
recent AS MATERIALIZED (
    SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id
      FROM core.fixtures f
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions co ON co.id = cs.competition_id
     WHERE co.is_tracked AND f.kickoff_at > now() - make_interval(days => %(days)s)
),
valid AS (
    SELECT r.id, r.name, r.position, r.is_prefix, r.popularity, latest.team_id
      FROM ranked r
      CROSS JOIN LATERAL (
            SELECT CASE lp.team_side WHEN 'home' THEN rc.home_team_id ELSE rc.away_team_id END AS team_id
              FROM core.fixture_lineup_players_sided lp
              JOIN recent rc ON rc.id = lp.fixture_id
             WHERE lp.provider_player_id = r.provider_player_id
             ORDER BY rc.kickoff_at DESC LIMIT 1) latest
     LIMIT %(limit)s
)
SELECT v.id, v.name, v.position, t.name AS team
  FROM valid v JOIN core.teams t ON t.id = v.team_id
 ORDER BY v.is_prefix DESC, v.popularity DESC, v.name
"""
"""The players by the search index (AD-I01) when it is loaded: the names by prefix and then popularity, only the ones that appeared
in a line-up of a league PrediGol follows (the same rule that lets a reader keep them: ``FOLLOWABLE_PLAYERS_SQL``), with the team
of their latest line-up. The line-up check stops at the first match and runs only until the page is full: 80-330 ms in production
where it took 10 s for ``mar`` (BE-090). BE-096: the fixtures of the window (the leagues PrediGol follows, the last ``days``) are read once
and each line-up is matched to them in memory - before, each player's whole career of line-ups went to the fixtures table one random
read at a time and the team of the latest one was computed again after the check (0.7-2.7 s the first time, 1.3 s for ``ronaldo`` against 0.22 s
now, measured on the production database). A player who debuted since the last refresh of the index shows once it is refreshed."""

INDEX_READY_SQL = """
SELECT c.relispopulated FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
 WHERE n.nspname = 'core' AND c.relname = 'search_entries' AND c.relkind = 'm'
"""


def _refused(exc: CustomerError) -> ApiError:
    return ApiError(exc.status, exc.code, str(exc))


def _leagues(conn: psycopg.Connection[Any], ids: Sequence[int] | None) -> list[CompetitionBadge]:
    rows = conn.execute(LEAGUES_SQL, {"ids": None if ids is None else list(ids)}).fetchall()
    badges = {int(r[0]): CompetitionBadge(id=int(r[0]), name=r[1], country=r[2], logo_url=r[3], flag_url=r[4])
              for r in rows}
    return list(badges.values()) if ids is None else [badges[i] for i in ids if i in badges]


def _teams(conn: psycopg.Connection[Any], ids: Sequence[int]) -> list[TeamBadge]:
    if not ids:
        return []
    badges = {int(r[0]): TeamBadge(id=int(r[0]), name=r[1], logo_url=r[2])
              for r in conn.execute(TEAMS_SQL, (list(ids),)).fetchall()}
    return [badges[i] for i in ids if i in badges]


def _players(conn: psycopg.Connection[Any], ids: Sequence[int]) -> list[PlayerBadge]:
    if not ids:
        return []
    badges = {int(r[0]): PlayerBadge(id=int(r[0]), name=r[1], position=r[2], team=r[3])
              for r in conn.execute(PLAYERS_SQL, (list(ids),)).fetchall()}
    return [badges[i] for i in ids if i in badges]


RECENT_BOOKS_SECONDS = 3600
"""The houses with a recent price change slowly (one closing price a match): read once an hour, 0.3 to 1.9 s."""


@shared(RECENT_BOOKS_SECONDS)
def recent_books(conn: psycopg.Connection[Any]) -> tuple[favorites.Bookmaker, ...]:
    """The houses a reader may choose (``fbi.customer.favorites.recent_bookmakers``), kept an hour."""
    return favorites.recent_bookmakers(conn, now=now())


def _bookmakers(conn: psycopg.Connection[Any], ids: Sequence[int]) -> list[BookmakerBadge]:
    """The reader's houses, in the order kept, each marked recent or not (BE-132)."""
    if not ids:
        return []
    known = favorites.bookmakers(conn, ids)
    recent = {b.id for b in recent_books(conn)}
    return [_badge(b, recent=b.id in recent) for b in (known[i] for i in ids if i in known)]


def _badge(b: favorites.Bookmaker, *, recent: bool) -> BookmakerBadge:
    return BookmakerBadge(id=b.id, provider_id=b.provider_id, name=b.name, recent=recent, licensed=licensed(b.name))


def _exchanges(keys: Iterable[str]) -> list[ExchangeBadge]:
    """The markets among these that readers are shown, with their names (UX-568); none while the houses or the markets are off."""
    if not my_books_on() or not exchanges_on():
        return []
    return [ExchangeBadge(key=cast(Any, k), name=KNOWN_AS[k][0], kind=KNOWN_AS[k][1]) for k in keys if exchange_shown(k)]


def favorites_view(conn: psycopg.Connection[Any], user_id: int) -> FavoritesView:
    mine = favorites.chosen(conn, user_id)
    shown = mine or favorites.suggested(conn)
    more = favorites.extras(conn, user_id)
    return FavoritesView(leagues=_leagues(conn, shown.leagues), teams=_teams(conn, shown.teams),
                         players=_players(conn, more.players), markets=list(more.markets),  # type: ignore[arg-type]
                         catalog_markets=list(more.catalog),
                         muted_teams=list(favorites.muted_teams(conn, user_id)) if mine is not None else [],
                         idle_teams=favorites.teams_without_matches(conn, shown.teams) if mine is not None else [],
                         suggested=mine is None, max_leagues=favorites.MAX_LEAGUES, max_teams=favorites.MAX_TEAMS,
                         max_players=favorites.MAX_PLAYERS, max_markets=favorites.MAX_MARKETS,
                         max_catalog_markets=favorites.MAX_CATALOG,
                         personalization=favorites.personalization_on(),
                         bookmakers=_bookmakers(conn, more.bookmakers) if my_books_on() else [],
                         max_bookmakers=favorites.MAX_BOOKMAKERS, exchanges=_exchanges(more.exchanges))


def onboarding_state(conn: psycopg.Connection[Any], principal: Principal) -> OnboardingState:
    prefs = favorites.preferences(conn, principal.user_id)
    reader = principal.role == Role.USER
    return OnboardingState(
        welcome_due=favorites.welcome_due(conn, principal.user_id, reader=reader),
        welcome_steps=list(favorites.welcome_steps(conn, principal.user_id, houses=my_books_on())),
        onboarded_at=prefs.onboarded_at,
        # the pages' first-visit hints only: the same list keeps the reader's dismissed suggestions and market order (B2)
        hints_seen=[h for h in prefs.hints_seen if h in favorites.HINTS])


@router.get("/favorites", response_model=FavoritesView)
def get_favorites(conn: Db, principal: App) -> FavoritesView:
    """TUS LIGAS Y EQUIPOS: what the reader follows - or, while they have chosen none, the suggested ones for Colombia."""
    return favorites_view(conn, principal.user_id)


def _kept(conn: psycopg.Connection[Any], user_id: int, asked: Sequence[str] | None, shown: Collection[str]) -> list[str] | None:
    """The markets a save asks for and, after them, the ones the reader keeps that the owner leaves out now: the page does not name those, so
    it cannot have meant to take them away."""
    if asked is None:
        return None
    return [*asked, *(e for e in favorites.extras(conn, user_id).exchanges if e not in shown and e not in asked)]


@router.put("/favorites", response_model=FavoritesView)
def put_favorites(body: FavoritesIn, conn: Db, principal: App) -> FavoritesView:
    """The reader's favourites become exactly these (idempotent): 422 ``too_many_leagues`` / ``too_many_teams`` /
    ``too_many_players`` / ``too_many_markets`` / ``too_many_catalog_markets`` / ``too_many_bookmakers`` beyond the limits,
    ``unknown_league`` / ``unknown_team`` / ``unknown_player`` / ``unknown_catalog_market`` for one PrediGol does not follow and
    ``unknown_bookmaker`` for a new house without a recent price, ``unknown_exchange`` for a market that is not shown. Players, markets,
    catalogue markets, houses and markets left out stay as they were; the houses also while FBI_MY_BOOKS is off, and the markets while
    FBI_EXCHANGES is."""
    books = body.bookmakers if my_books_on() else None
    valid = frozenset(b.id for b in recent_books(conn)) if books is not None else frozenset()
    shown = {e.key for e in _exchanges(KNOWN_AS)}
    try:
        favorites.replace(principal.user_id, body.leagues, body.teams, at=now(), players=body.players,
                          markets=body.markets, catalog=body.catalog_markets, catalog_valid=catalog_key_ok,
                          bookmakers=books, bookmaker_valid=valid,
                          exchanges=_kept(conn, principal.user_id, body.exchanges, shown) if shown else None, exchange_valid=shown)
    except CustomerError as exc:
        raise _refused(exc) from exc
    conn.rollback()  # a fresh snapshot: written by another connection
    return favorites_view(conn, principal.user_id)


@router.put("/favorites/team-bell", response_model=FavoritesView)
def put_team_notify(body: TeamNotifyIn, conn: Db, principal: App) -> FavoritesView:
    """A followed team's bell (decision 8): off, the reader gets no notice of it and its matches stay out of the day's summary. 404
    ``not_followed`` for a team the reader does not follow. Nothing else of the favourites changes. For the pages open since before
    UX-594: the new ones say what they want of each team in ``PUT /me/push/teams/{team_id}``."""
    try:
        favorites.set_team_notify(principal.user_id, body.team_id, body.notify)
    except CustomerError as exc:
        raise _refused(exc) from exc
    conn.rollback()  # a fresh snapshot: written by another connection
    return favorites_view(conn, principal.user_id)


def _player_rows(conn: psycopg.Connection[Any], raw: str, search: dict[str, Any]) -> Sequence[Sequence[Any]]:
    """The search index when it is loaded, the bounded line-up lookup when it is not."""
    ready = conn.execute(INDEX_READY_SQL).fetchone()
    if ready is not None and ready[0]:
        return conn.execute(PLAYER_INDEX_SQL, {"raw": raw.strip(), "limit": search["limit"],
                                               "days": search["days"]}).fetchall()
    return conn.execute(PLAYER_SEARCH_SQL, search).fetchall()


def _book_options(conn: psycopg.Connection[Any], user_id: int) -> list[BookmakerBadge]:
    """The houses a reader may choose, by name: the recent ones and the ones they keep that no longer price (BE-132)."""
    recent = recent_books(conn)
    kept = favorites.extras(conn, user_id).bookmakers
    stale = [b for b in favorites.bookmakers(conn, kept).values() if b.id not in {r.id for r in recent}]
    return sorted([_badge(b, recent=True) for b in recent] + [_badge(b, recent=False) for b in stale],
                  key=lambda b: (b.name.lower(), b.id))


@router.get("/favorites/options", response_model=FavoriteOptions)
def favorite_options(conn: Db, principal: App, q: Search = None) -> FavoriteOptions:
    """What can be followed: every league PrediGol follows, the teams of those leagues whose name matches ``q`` (two letters
    or more), the players of their line-ups (three or more) and, with FBI_MY_BOOKS, the houses (BE-132)."""
    folded = favorites.fold((q or "").strip())
    teams: list[TeamBadge] = []
    idle: list[int] = []
    players: list[PlayerBadge] = []
    if len(folded) >= 2:
        escaped = folded.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        search = {"raw": (q or "").strip(), "src": favorites.ACCENTS[0], "dst": favorites.ACCENTS[1], "pattern": f"%{escaped}%",
                  "prefix": f"{escaped}%", "days": favorites.TEAM_WINDOW_DAYS, "limit": favorites.SEARCH_LIMIT}
        rows = conn.execute(SEARCH_SQL, search).fetchall()
        teams = [TeamBadge(id=int(r[0]), name=r[1], logo_url=r[2]) for r in rows]
        idle = [int(r[0]) for r in rows if not r[3]]
        if len(folded) >= favorites.PLAYER_SEARCH_MIN:
            players = [PlayerBadge(id=int(r[0]), name=r[1], position=r[2], team=r[3])
                       for r in _player_rows(conn, q or "", search)]
    return FavoriteOptions(leagues=_leagues(conn, None), teams=teams, idle_teams=idle, players=players,
                           bookmakers=_book_options(conn, principal.user_id) if my_books_on() else [], exchanges=_exchanges(KNOWN_AS))


@router.get("/onboarding", response_model=OnboardingState)
def get_onboarding(conn: Db, principal: App) -> OnboardingState:
    """Whether the account still owes its welcome, its steps, and the hints already dismissed."""
    return onboarding_state(conn, principal)


@router.post("/onboarding", response_model=OnboardingState)
def complete_onboarding(conn: Db, principal: App) -> OnboardingState:
    """The welcome done or skipped: recorded once, never shown again."""
    favorites.complete(principal.user_id, at=now())
    conn.rollback()
    return onboarding_state(conn, principal)


@router.post("/hints", response_model=OnboardingState)
def dismiss_hint(body: HintIn, conn: Db, principal: App) -> OnboardingState:
    """A first-visit hint dismissed with a tap: it never comes back."""
    try:
        favorites.dismiss(principal.user_id, body.hint, at=now())
    except CustomerError as exc:
        raise _refused(exc) from exc
    conn.rollback()
    return onboarding_state(conn, principal)
