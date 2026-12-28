"""The reader's link with PrediGol's bot in Telegram (UX-537).

* ``GET /me/telegram`` - whether there is a bot, whether their chat is linked and whether their notices go there; and what PrediGol's group is for them (UX-538).
* ``POST /me/telegram/link`` - a new one-use link, ten minutes: the address is shown once and the previous one stops working. The owner's asks for his password and
  his code first (SEG-043): the readers' questions arrive in his chat, and what is answered from it is PrediGol's word.
* ``PUT /me/telegram/notices`` - the notices of their devices, in the chat too or not.
* ``DELETE /me/telegram`` - unlinked: the chat is forgotten.

The reader's own setting, as their devices are: outside the gates, so a limited reader still reaches a person. What the bot says is another module's, which is
the one that calls Telegram (fbi.api.routers.telegram_bot).
"""

from __future__ import annotations

from typing import Annotated, Any

import psycopg
from fastapi import APIRouter, Depends, Request, Response

from fbi.api.contracts.telegram import (
    TelegramGroup,
    TelegramLink,
    TelegramLinkIn,
    TelegramNoticesIn,
    TelegramState,
)
from fbi.api.deps import get_db
from fbi.api.errors import ApiError
from fbi.api.security import App, client_ip, same_site_only
from fbi.auth import service as auth_service
from fbi.auth import store
from fbi.auth.totp import qr_svg_data_uri
from fbi.core.clock import now
from fbi.customer import community, telegram
from fbi.customer.db import CustomerError, write_connection

router = APIRouter(prefix="/me/telegram", tags=["telegram"], dependencies=[Depends(same_site_only)])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]


def _refused(exc: CustomerError) -> ApiError:
    return ApiError(exc.status, exc.code, str(exc))


def _state(conn: psycopg.Connection[Any], who: App) -> TelegramState:
    s = telegram.state(conn, who.user_id)
    g = community.place_of(conn, who.user_id, email=who.email, super_admin=who.is_super_admin, at=now())
    return TelegramState(bot=s.bot, linked_at=s.linked_at, notices=s.notices, stopped=s.blocked, group=None if g is None else TelegramGroup(state=g.state, url=g.url),
                         identity=who.is_super_admin)


@router.get("", response_model=TelegramState)
def my_telegram(conn: Db, principal: App) -> TelegramState:
    return _state(conn, principal)


@router.post("/link", response_model=TelegramLink, status_code=201)
def link(request: Request, conn: Db, principal: App, body: TelegramLinkIn | None = None) -> TelegramLink:
    """404 ``telegram_off`` while there is no bot; 422 ``identity_required`` when the owner's password and code are not there (a wrong one counts, as at sign-in)."""
    if principal.is_super_admin and telegram.bot(conn) is not None:
        if body is None or not body.password:
            raise ApiError(422, "identity_required", "the owner's password and code")
        auth_service.reauthenticate(principal, password=body.password, code=body.code, ip=client_ip(request), action="user.telegram_link")
    at = now()
    try:
        code = telegram.new_code(principal.user_id, at=at)
    except CustomerError as exc:
        raise _refused(exc) from exc
    url = f"https://t.me/{telegram.bot(conn)}?start={code}"
    return TelegramLink(url=url, qr_svg=qr_svg_data_uri(url), expires_at=at + telegram.CODE_LIVES)


@router.put("/notices", response_model=TelegramState)
def notices(body: TelegramNoticesIn, conn: Db, principal: App) -> TelegramState:
    """409 ``not_linked`` without a chat."""
    try:
        telegram.set_notices(principal.user_id, body.on)
    except CustomerError as exc:
        raise _refused(exc) from exc
    return _state(conn, principal)


@router.delete("", status_code=204)
def unlink(request: Request, principal: App) -> Response:
    if telegram.unlink(principal.user_id):
        with write_connection() as conn:
            store.record_event(conn, "user.telegram_unlinked", actor_user_id=principal.user_id, target_user_id=principal.user_id, ip=client_ip(request))
    return Response(status_code=204)
