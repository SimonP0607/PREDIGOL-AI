"""The readers' notices on their devices over HTTP (plan UX, B7 and section 34).

* ``GET /me/push`` - whether notices can be offered (FBI_PUSH and PrediGol's VAPID key, P12), the key the browser subscribes
  with, the reader's devices, how much they are told (UX-594), of which of their teams, and their quiet hours.
* ``POST /me/push/devices`` - a browser the reader allowed (a known push service only): 201.
* ``POST /me/push/devices/stop`` - this browser (its address, in the body: never in an address a log keeps) or another of
  the list (its id) stops: 204.
* ``PUT /me/push/level``, ``/me/push/categories``, ``/me/push/quiet`` and ``/me/push/teams/{team_id}`` - how much, what, at what hours and what of
  one team.
* ``GET /me/push/check`` - what «¿No te llegan los avisos?» looks at.
* ``POST /me/push/test`` - «Así se verán tus avisos» on the reader's devices, now (3 a day).
* ``GET`` / ``PUT`` / ``DELETE /me/match-alerts/{fixture_id}`` - the bell of a match: «avísame N minutos antes», its goals, or nothing of it.
* ``GET /admin/product/push`` - the owner's view: live devices and a week of notices, counts only.

The devices and categories are the reader's own settings: never behind the gates (a limited reader is still told their
membership ends). The bell is on a match's page: the product's gates.
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Query, Response
from psycopg.rows import dict_row

from fbi.api.contracts.push import (
    Inbox,
    InboxFilter,
    InboxItem,
    InboxMatch,
    InboxReadIn,
    InboxSide,
    InboxUnread,
    MatchAlert,
    MatchAlertIn,
    PushCategories,
    PushCategoriesIn,
    PushCategoryCount,
    PushCheck,
    PushDevice,
    PushFamilyCount,
    PushLevelIn,
    PushOverview,
    PushQuietIn,
    PushState,
    PushSubscribeIn,
    PushTeam,
    PushTeamIn,
    PushTestOut,
    PushUnsubscribeIn,
)
from fbi.api.deps import get_db
from fbi.api.errors import ApiError
from fbi.api.security import App, same_site_only
from fbi.core.clock import now
from fbi.customer import push
from fbi.customer.db import CustomerError
from fbi.messaging import push_texts

router = APIRouter(prefix="/me/push", tags=["push"], dependencies=[Depends(same_site_only)])
alerts_router = APIRouter(prefix="/me/match-alerts", tags=["push"], dependencies=[Depends(same_site_only)])
inbox_router = APIRouter(prefix="/me/inbox", tags=["inbox"], dependencies=[Depends(same_site_only)])
admin_router = APIRouter(prefix="/product", tags=["push"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


def _refused(exc: CustomerError) -> ApiError:
    return ApiError(exc.status, exc.code, str(exc))


def _device(d: push.Device) -> PushDevice:
    return PushDevice(id=d.id, family=d.family, system=d.system, installed=d.installed,  # type: ignore[arg-type]
                      created_at=d.created_at, last_ok_at=d.last_ok_at)


def _team(t: push.TeamChoice) -> PushTeam:
    return PushTeam(team_id=t.team_id, mode=t.mode, topics=list(t.topics))  # type: ignore[arg-type]


def _state(conn: psycopg.Connection[Any], user_id: int) -> PushState:
    s = push.state(conn, user_id)
    return PushState(available=s.available, public_key=s.public_key, devices=[_device(d) for d in s.devices], level=s.choices.level,
                     categories=PushCategories(**s.choices.shown()), teams=[_team(t) for t in s.teams],
                     quiet_start=s.choices.quiet.start.strftime("%H:%M"), quiet_end=s.choices.quiet.end.strftime("%H:%M"))


@router.get("", response_model=PushState)
def get_push(conn: Db, principal: App) -> PushState:
    return _state(conn, principal.user_id)


@router.post("/devices", response_model=PushDevice, status_code=201)
def subscribe(body: PushSubscribeIn, principal: App) -> PushDevice:
    """422 ``unknown_push_service`` or ``bad_key``; 404 ``push_off``."""
    try:
        d = push.subscribe(principal.user_id, endpoint=body.endpoint, device_key=body.keys.p256dh,
                           auth_secret=body.keys.auth, family=body.family, system=body.system, installed=body.installed,
                           at=now())
    except CustomerError as exc:
        raise _refused(exc) from exc
    return _device(d)


@router.post("/devices/stop", status_code=204, response_class=Response)
def unsubscribe(body: PushUnsubscribeIn, principal: App) -> Response:
    try:
        push.unsubscribe(principal.user_id, at=now(), endpoint=body.endpoint, device_id=body.device_id)
    except CustomerError as exc:
        raise _refused(exc) from exc
    return Response(status_code=204)


@router.put("/categories", response_model=PushCategories)
def put_categories(body: PushCategoriesIn, principal: App) -> PushCategories:
    values = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        return PushCategories(**push.set_categories(principal.user_id, values))
    except CustomerError as exc:
        raise _refused(exc) from exc


@router.put("/level", response_model=PushState)
def put_level(body: PushLevelIn, conn: Db, principal: App) -> PushState:
    """«Lo importante», «Todo» or «Elijo yo», which starts from what the reader had."""
    push.set_level(principal.user_id, body.level)
    return _state(conn, principal.user_id)


@router.put("/quiet", response_model=PushState)
def put_quiet(body: PushQuietIn, conn: Db, principal: App) -> PushState:
    push.set_quiet(principal.user_id, body.start, body.end)
    return _state(conn, principal.user_id)


@router.put("/teams/{team_id}", response_model=PushTeam)
def put_team(team_id: int, body: PushTeamIn, principal: App) -> PushTeam:
    """404 ``not_followed``."""
    try:
        return _team(push.set_team(principal.user_id, team_id, body.mode, body.topics))
    except CustomerError as exc:
        raise _refused(exc) from exc


@router.get("/check", response_model=PushCheck)
def check(conn: Db, principal: App) -> PushCheck:
    s, last, at = push.state(conn, principal.user_id), push.last_notice(conn, principal.user_id), now()
    quiet = s.choices.quiet
    return PushCheck(devices=len(s.devices), last_title=last.title if last else None, last_at=last.at if last else None, last_arrived=last.arrived if last else None,
                     teams=len(s.teams), teams_muted=sum(t.mode == "none" for t in s.teams),
                     quiet_now=push.quiet_until(at, principal.timezone, quiet) is not None, quiet_start=quiet.start.strftime("%H:%M"), quiet_end=quiet.end.strftime("%H:%M"))


@router.post("/test", response_model=PushTestOut, status_code=201)
def send_test(principal: App) -> PushTestOut:
    """409 ``no_device``, 429 ``too_many_tests``, 404 ``push_off``."""
    w = push_texts.test_notice(push_texts.locale_of(principal.language))
    try:
        return PushTestOut(id=push.send_test(principal.user_id, title=w.title, body=w.body, at=now()))
    except CustomerError as exc:
        raise _refused(exc) from exc


def _alert(a: push.Alert) -> MatchAlert:
    return MatchAlert(fixture_id=a.fixture_id, on=a.on, minutes_before=a.minutes_before, kickoff_at=a.kickoff_at, goals=a.goals, more=a.more, muted=a.muted)


@alerts_router.get("/{fixture_id}", response_model=MatchAlert)
def get_alert(fixture_id: int, conn: Db, principal: App) -> MatchAlert:
    try:
        return _alert(push.alert(conn, principal.user_id, fixture_id))
    except CustomerError as exc:
        raise _refused(exc) from exc


@alerts_router.put("/{fixture_id}", response_model=MatchAlert)
def put_alert(fixture_id: int, body: MatchAlertIn, principal: App) -> MatchAlert:
    """404 ``not_found`` or ``push_off``; 422 ``match_started``, ``too_far``, ``too_many_alerts``."""
    try:
        return _alert(push.set_alert(principal.user_id, fixture_id, minutes_before=body.minutes_before, goals=body.goals, more=body.more, muted=body.muted, at=now()))
    except CustomerError as exc:
        raise _refused(exc) from exc


@alerts_router.delete("/{fixture_id}", status_code=204, response_class=Response)
def delete_alert(fixture_id: int, principal: App) -> Response:
    push.clear_alert(principal.user_id, fixture_id)
    return Response(status_code=204)


OVERVIEW_SQL = """
SELECT family, system, count(*) AS devices FROM customer.push_subscriptions WHERE revoked_at IS NULL
 GROUP BY family, system ORDER BY count(*) DESC, family, system
"""
NOTICES_SQL = """
SELECT category, count(*) FILTER (WHERE status = 'sent') AS sent, count(*) FILTER (WHERE status = 'dropped') AS dropped
  FROM customer.push_notices WHERE created_at > now() - interval '7 days' GROUP BY category ORDER BY category
"""


@admin_router.get("/push", response_model=PushOverview)
def get_overview(conn: Db) -> PushOverview:
    families = conn.execute(OVERVIEW_SQL).fetchall()
    notices = conn.execute(NOTICES_SQL).fetchall()
    readers = conn.execute("SELECT count(DISTINCT user_id) FROM customer.push_subscriptions WHERE revoked_at IS NULL"
                           ).fetchone()
    gone = conn.execute("SELECT count(*) FROM customer.push_subscriptions WHERE revoked_reason = 'gone' "
                        "AND revoked_at > now() - interval '7 days'").fetchone()
    return PushOverview(
        available=push.available(), readers=int(readers[0]) if readers else 0,
        devices=[PushFamilyCount(family=f, system=s, devices=int(n)) for f, s, n in families],
        notices=[PushCategoryCount(category=c, sent=int(s), dropped=int(d)) for c, s, d in notices],
        gone=int(gone[0]) if gone else 0)


# ── «Avisos»: the reader's inbox (plan maestro UX/UI 2026, decision 1; BE-041) ───────────────────────────────────────


def _inbox_open() -> None:
    if not push.inbox_on():
        raise ApiError(404, "not_found", "not found")


MATCHES_SQL = """
SELECT f.id, f.status_group, f.status_short, f.kickoff_at, th.id AS home_id, th.name AS home, th.logo_url AS home_logo, th.is_national AS home_national,
       ta.id AS away_id, ta.name AS away, ta.logo_url AS away_logo, ta.is_national AS away_national,
       coalesce(r.goals_home, s.goals_home) AS goals_home, coalesce(r.goals_away, s.goals_away) AS goals_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN LATERAL (SELECT x.goals_home, x.goals_away FROM core.fixture_live_states x WHERE x.fixture_id = f.id ORDER BY x.observed_at DESC LIMIT 1) s ON true
 WHERE f.id = ANY(%s) ORDER BY f.id
"""


def _matches(conn: psycopg.Connection[Any], fixtures: list[int]) -> list[InboxMatch]:
    """The matches of a page of notices, as they stand now."""
    if not fixtures:
        return []
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(MATCHES_SQL, (fixtures,)).fetchall()

    def side(r: dict[str, Any], which: str) -> InboxSide:
        return InboxSide(id=r[f"{which}_id"], name=r[which], logo_url=r[f"{which}_logo"], is_national=bool(r[f"{which}_national"]))

    return [InboxMatch(fixture_id=r["id"], home=side(r, "home"), away=side(r, "away"), status_group=r["status_group"], status_short=r["status_short"],
                       kickoff_at=r["kickoff_at"], goals_home=r["goals_home"], goals_away=r["goals_away"]) for r in rows]


@inbox_router.get("", response_model=Inbox)
def get_inbox(conn: Db, principal: App, kind: Annotated[InboxFilter, Query(alias="filter")] = "all",
              limit: Annotated[int, Query(ge=1, le=50)] = 30,
              offset: Annotated[int, Query(ge=0, le=2000)] = 0) -> Inbox:
    """AVISOS: the notices PrediGol decided for this reader in the last 30 days - sent to a device or not -, newest first,
    never one of a category they had switched off. Behind ``FBI_INBOX`` (404 while it is off)."""
    _inbox_open()
    found = push.inbox(conn, principal.user_id, at=now(), kind=kind, limit=limit, offset=offset)
    items = [InboxItem(id=r["id"], category=r["category"], title=r["title"], body=r["body"], url=r["url"], at=r["at"],
                       outcome=push_texts.outcome_of(r["title"]) if r["category"] == "result" else None,
                       read=r["read_at"] is not None, match_id=r["fixture_id"], moment=r["moment"], line=r["line"]) for r in found["items"]]
    more = offset + limit < found["total"]
    return Inbox(items=items, matches=_matches(conn, sorted({i.match_id for i in items if i.match_id is not None})), total=found["total"], unread=found["unread"],
                 next_offset=offset + limit if more else None)


@inbox_router.get("/unread", response_model=InboxUnread)
def get_inbox_unread(conn: Db, principal: App) -> InboxUnread:
    """The bell's figure: how many notices of the last 30 days the reader has not read."""
    _inbox_open()
    return InboxUnread(unread=push.inbox_unread(conn, principal.user_id, at=now()))


@inbox_router.post("/read", response_model=InboxUnread)
def read_inbox(body: InboxReadIn, conn: Db, principal: App) -> InboxUnread:
    """Mark notices read - the ones named, or all - and answer what is left unread. Only the reader's own."""
    _inbox_open()
    push.inbox_read(principal.user_id, at=now(), ids=body.ids)
    conn.rollback()  # a fresh snapshot: written by another connection
    return InboxUnread(unread=push.inbox_unread(conn, principal.user_id, at=now()))
