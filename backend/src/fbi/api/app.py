"""Application factory for the product API."""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from fbi.api import cache, errors, warm
from fbi.api.limits import BodyLimit, SlidingWindow
from fbi.api.routers import (
    account,
    admin_customers,
    admin_support,
    admin_users,
    ai_layer,
    analyst,
    announcements,
    auth,
    availability,
    calendar_feed,
    center,
    challenge,
    club_memory,
    competition_format,
    customer,
    events,
    evolution,
    exchanges,
    expected_table,
    explain,
    explorer,
    favorites,
    feedback,
    football,
    forecast,
    guides,
    idea_picks,
    intelligence,
    knowledge,
    learning_report,
    market,
    match_account,
    match_calendar,
    membership,
    messaging,
    monitoring,
    news,
    news_moderation,
    odds_explorer,
    payment_requests,
    period_stats,
    personal,
    player_leaders,
    player_matches,
    pools,
    postmatch,
    product,
    push,
    reader_odds,
    reading,
    records,
    referee_block,
    referees,
    round_recap,
    schedule_difficulty,
    share,
    starters,
    stats,
    streaks,
    support,
    system,
    team_needs,
    telegram,
    telegram_bot,
    today,
    transparency,
    truth,
    votes,
    wellbeing,
)
from fbi.api.security import (
    SAFE_METHODS,
    allowed_origins,
    client_ip,
    consent_required,
    membership_required,
    observe_principal,
    require_admin,
    require_app,
    same_site_only,
    wellbeing_required,
)
from fbi.api.services.ops import VERSION
from fbi.auth import crypto, throttle
from fbi.auth.service import Principal, record_admin_write
from fbi.auth.settings import session_settings
from fbi.core import sentry
from fbi.core.config import settings
from fbi.core.logging import configure, error_summary, error_trace
from fbi.core.turns import take_short_turns

log = structlog.get_logger("api")

AUTH_STEP_PATHS = frozenset({"/api/v1/auth/login", "/api/v1/auth/mfa/verify",
                             "/api/v1/auth/mfa/enroll/confirm", "/api/v1/auth/password/required",
                             # plan UX, A7: the one-use links and the requests for one
                             "/api/v1/auth/activate", "/api/v1/auth/activate/check", "/api/v1/auth/activate/renew",
                             "/api/v1/auth/password/forgot", "/api/v1/auth/password/reset",
                             "/api/v1/auth/password/reset/check", "/api/v1/auth/unlock",
                             "/api/v1/auth/unlock/request",
                             # and those of a change of address (UX-544)
                             "/api/v1/auth/email-change", "/api/v1/auth/email-change/check", "/api/v1/auth/email-change/keep"})
PEOPLE_BEHIND_ONE_ADDRESS = 5
"""How many readers may each be asking for all that one may, at the same moment and from one address - a house, an office, a mobile network - before it
is asked to wait. Until SEG-050 they all shared what one may ask."""
SELF_AUDITED = ("/api/v1/admin/users",)
"""Account management records its own, more precise events (user.created, password.reset, ...)."""


def _flag(name: str, *, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        configure(settings.runtime.log_level)
        take_short_turns()  # a reader does not wait behind an answer of the console that is being computed (BE-163)
        keeper = warm.start()  # the heavy admin reads are computed in the background, not by the first reader (AP-A06)
        try:
            yield
        finally:
            if keeper is not None:
                keeper.set()

    # A deployment closes the interactive docs and the schema (FBI_API_DOCS=0): they list every route,
    # admin ones included. Locally they stay open.
    docs = _flag("FBI_API_DOCS", default=True)
    # The second factor's secrets cannot be stored or checked without the key: a production API refuses to start
    # without it rather than lock the owner out at the first sign-in.
    if settings.runtime.env == "production" and not crypto.key_available():
        raise RuntimeError("FBI_AUTH_SECRET_KEY must be set (32 random bytes, base64) in production")
    # Nor with a session cookie that could travel in the clear or be set from another host of the domain (SEG-028, H-AUT-08):
    # the defaults suit http://localhost, and a deployment that forgot to change them would say nothing.
    cookie = session_settings()
    if settings.runtime.env == "production" and not (cookie.cookie_secure and cookie.cookie_name.startswith("__Host-")):
        raise RuntimeError("FBI_SESSION_COOKIE_SECURE=1 and a __Host- FBI_SESSION_COOKIE_NAME are required in production")
    app = FastAPI(
        title="Football Intelligence Platform",
        version=VERSION,
        docs_url="/docs" if docs else None,
        openapi_url="/openapi.json" if docs else None,
        redoc_url=None,
        lifespan=lifespan,
        description=(
            "Read-only product API. Every list answers ok | empty | insufficient_data | "
            "not_available with a reason; nothing is filled in to look complete."
        ),
    )
    errors.install(app)

    # Registered BEFORE the CORS middleware, so it sits inside it: an
    # unexpected error becomes a JSON 500 that still carries the CORS headers.
    # Otherwise the browser reports a CORS failure and hides the real status.
    @app.middleware("http")
    async def _contain(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        try:
            return await call_next(request)
        except Exception as exc:
            rid = errors.request_id(request)
            # The detail of the error, under the request id the client gets (plan UX, A1): its type, the first line
            # of its message and its frames, each through the filter of personal data and credentials - never the
            # lines where libraries put the data, nor a frame's values. The client gets the request id only.
            try:
                message, trace = error_summary(exc), error_trace(exc)
            except Exception:
                # The summary must never become an error of its own: the server would log the original error's
                # messages unfiltered (third review of A1). The type and the request id are kept.
                message, trace = "(no summary: summarising the error failed)", ""
            log.error("api.unhandled", request_id=rid, method=request.method, path=request.url.path,
                      error=exc.__class__.__name__, message=message, trace=trace)
            # To Sentry too, when it is on (plan UX, A2): the same error under the same request id, with the
            # account's pseudonym - the event takes the filter of fbi.core.sentry before it leaves.
            principal = getattr(request.state, "principal", None)
            sentry.capture_exception(
                exc, request_id=rid, path=request.url.path, method=request.method,
                user=crypto.observability_id(principal.user_id) if isinstance(principal, Principal) else None)
            return JSONResponse(errors.body("internal", "internal error; see the server log for this request id", rid),
                                status_code=500)

    app.add_middleware(
        CORSMiddleware,
        # Explicit origins only - never "*" - because the session cookie travels with credentials.
        allow_origins=allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["accept", "content-type", "x-request-id", "x-requested-with"],
        expose_headers=["x-request-id"],
        max_age=600,
    )

    most = int(os.environ.get("FBI_API_RATE_LIMIT", "240"))
    limiter = SlidingWindow(per_window=most, window_s=60.0)
    """One reader - their session - or, without one, one connection. Somebody who reads with a will asks for 50 to 170 in a minute (measured, Dec 2026)."""
    network = SlidingWindow(per_window=most * PEOPLE_BEHIND_ONE_ADDRESS, window_s=60.0)
    """Everything that comes from one address, whoever it is: a session that is made up gives no more than this (SEG-050)."""
    login_limiter = SlidingWindow(per_window=int(os.environ.get("FBI_API_LOGIN_RATE_LIMIT", "20")), window_s=60.0)
    """Sign-in and second-factor attempts per address per minute, before any password is hashed."""

    @app.middleware("http")
    async def _context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id", "")
        rid = rid if rid.isalnum() and len(rid) <= 32 else uuid.uuid4().hex[:12]
        request.state.request_id = rid
        # Every log line written while this request is served carries its id (plan UX, A2); the account's id joins
        # once it is known (fbi.api.security.observe_principal).
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=rid)
        client = throttle.connection(client_ip(request))
        path = request.url.path
        session = request.cookies.get(session_settings().cookie_name)
        reader = f"s:{hashlib.sha256(session.encode()).hexdigest()[:24]}" if session else client
        limited = request.method != "OPTIONS" and not (network.allow(client) and limiter.allow(reader))
        if not limited and request.method == "POST" and path in AUTH_STEP_PATHS:
            limited = not login_limiter.allow(client)
        if limited:
            return JSONResponse(
                {"status": "error", "error": {"code": "rate_limited", "message": "too many requests"},
                 "request_id": rid},
                status_code=429, headers={"retry-after": "10", "x-request-id": rid},
            )
        started = time.monotonic()
        with cache.noting() as refreshing:
            response = await call_next(request)
        elapsed_ms = int((time.monotonic() - started) * 1000)
        principal = getattr(request.state, "principal", None)
        if (request.method not in SAFE_METHODS and path.startswith("/api/v1/admin/")
                and not path.startswith(SELF_AUDITED) and isinstance(principal, Principal)):
            try:
                await run_in_threadpool(record_admin_write, principal.user_id, method=request.method, path=path,
                                        status=response.status_code, ip=client_ip(request), request_id=rid)
            except Exception as exc:  # the action happened; a missing audit row is logged, never a 500
                log.error("api.admin_audit_failed", request_id=rid, error=exc.__class__.__name__)
        response.headers["x-request-id"] = rid
        response.headers["x-content-type-options"] = "nosniff"
        response.headers["referrer-policy"] = "no-referrer"
        response.headers["cache-control"] = share.cache_control(request.url.path, response.status_code)
        if refreshing:  # the answer there was, while another is made: the page asks again in a moment (UX-609)
            response.headers[cache.REFRESHING] = "1"
        log.info("api.request", method=request.method, path=calendar_feed.redact(request.url.path), status=response.status_code,
                 ms=elapsed_ms, request_id=rid)
        return response

    # Three tiers, decided here and nowhere else (see fbi.api.security):
    #   public  - health, sign-in, sign-out, and the one-use links of an account (plan UX, A7)
    #   app     - the product, for any signed-in account (and, once FBI_CONSENT_GATE is on, its current consents)
    #   admin   - /api/v1/admin/*, SUPER_ADMIN only
    # The provider's signed webhook (plan UX, A5) is public too: its signature is its authentication.
    # The way to reach PrediGol without signing in (plan UX, A14) is public too: data the owner publishes.
    # The one-click leaving of the weekly summary (B8) is public too: its signed link is its authentication.
    for r in (system.router, auth.public_router, auth.session_router, account.router, customer.public_router,
              messaging.webhook_router, support.public_router, messaging.unsubscribe_router):
        app.include_router(r, prefix="/api/v1")
    # The browser's error reports (plan UX, A2): public - an error can happen before signing in - but same-site.
    app.include_router(monitoring.router, prefix="/api/v1", dependencies=[Depends(same_site_only)])
    app.include_router(announcements.router, prefix="/api/v1", dependencies=[Depends(same_site_only)])
    app.include_router(announcements.bot_router, prefix="/api/v1")  # Telegram's own call: its secret is the key
    app.include_router(telegram_bot.router, prefix="/api/v1")  # and that of the readers' bot (UX-537)
    # A reader's calendar link (PM-14-06): a calendar app carries no session - the secret in the path is the key (FBI_CALENDAR_FEED, off).
    app.include_router(calendar_feed.public_router, prefix="/api/v1")
    # The picture of a shared match (PM-14-09; DM-12): whoever draws the preview of a link carries no session (FBI_SHARE_CARD, off).
    app.include_router(share.public_router, prefix="/api/v1")
    # What the link of a «polla» says to who has no account yet (UX-563): the group, its competition and how many are in it, and nobody's name.
    app.include_router(pools.public_router, prefix="/api/v1")
    app_tier = [Depends(same_site_only), Depends(require_app), Depends(observe_principal)]
    # The account itself, its membership and the reader's rights (consents, export, privacy requests, notification
    # preferences) and their questions to PrediGol (A14): never behind the gates - a limited reader still sees why, how
    # to renew, and reaches Ayuda. Novedades read (B6) is the reader's own state, like a dismissed hint; so are the reader's
    # devices and categories of notices (B7) - a limited reader is still told their membership ends.
    for r in (auth.router, customer.router, messaging.router, membership.router, payment_requests.router, favorites.router, guides.router,
              support.router, feedback.updates_router, push.router, push.inbox_router, calendar_feed.router, wellbeing.router,
              telegram.router):
        app.include_router(r, prefix="/api/v1", dependencies=app_tier)
    # The product's own analytics (A6), behind the consent gate only: a reader who has not accepted the processing is
    # not measured; a limited one is (what they open while limited is part of renewing). What the reader's own use orders
    # and suggests (B2) reads what is measured: the same gate. The survey and «¿Te sirvió?» (B6) are measurement too.
    measured_tier = [*app_tier, Depends(consent_required)]
    for r in (events.router, personal.router, feedback.router):
        app.include_router(r, prefix="/api/v1", dependencies=measured_tier)
    # The product, behind the consent gate (plan UX, A4; FBI_CONSENT_GATE, born off: fbi.customer.consents) and the
    # membership's (A8; FBI_MEMBERSHIP_ENFORCE, born off: fbi.customer.membership). «Explícame» (B9) explains the product:
    # the same gates.
    product_tier = [*measured_tier, Depends(membership_required), Depends(wellbeing_required)]
    for r in (product.router, records.router, football.router, market.router, center.router,
              ai_layer.router, forecast.router, match_calendar.router, knowledge.router, postmatch.router,
              reading.router, today.router, news.router, transparency.router, push.alerts_router, explain.router,
              odds_explorer.router, stats.router, availability.router, period_stats.router, starters.router, exchanges.router, reader_odds.router,
              referee_block.router, schedule_difficulty.router, expected_table.router, competition_format.router, round_recap.router,
              player_matches.router, player_leaders.router, streaks.router, challenge.router, votes.router,
              team_needs.router, pools.router):
        app.include_router(r, prefix="/api/v1", dependencies=product_tier)
    admin_tier = [Depends(same_site_only), Depends(require_admin), Depends(observe_principal)]
    for r in (system.admin_router, football.admin_router, market.admin_router,
              center.admin_router, explorer.router, analyst.router, admin_users.router, truth.router,
              evolution.router, ai_layer.admin_router, intelligence.router, referees.router,
              monitoring.admin_router, announcements.admin_router, admin_customers.router, admin_customers.audit_router, customer.admin_router, messaging.admin_router, events.admin_router,
              membership.admin_router, membership.coupons_router, payment_requests.admin_router, support.admin_router, admin_support.router, feedback.admin_router, push.admin_router,
              news.admin_router, odds_explorer.admin_router, news_moderation.router, stats.admin_router, availability.admin_router, idea_picks.admin_router, match_account.admin_router, club_memory.admin_router, learning_report.admin_router):
        app.include_router(r, prefix="/api/v1/admin", dependencies=admin_tier)
    # The original unversioned health endpoint stays where monitors expect it.
    app.add_api_route("/health", system.get_health, methods=["GET"], include_in_schema=False)
    # Outermost: a body over the limit is refused before anything reads it.
    app.add_middleware(BodyLimit, max_bytes=int(os.environ.get("FBI_API_MAX_BODY_BYTES", str(256 * 1024))))
    return app
