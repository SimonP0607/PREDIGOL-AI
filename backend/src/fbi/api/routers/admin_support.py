"""The owner's answer to a question (plan UX, A14; UX-537): written in the inbox, and told to the reader where they asked - in their Telegram if it was to
PrediGol's bot, by e-mail otherwise. Apart from the inbox (fbi.api.routers.support) because it calls Telegram, which no route of a reader may do."""

from __future__ import annotations

from fastapi import APIRouter

from fbi.api import bot
from fbi.api.contracts.support import AdminTicket, TicketAnswerIn
from fbi.api.errors import ApiError
from fbi.api.routers import telegram_bot
from fbi.api.routers.support import TicketId, admin_ticket
from fbi.customer import support
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging import telegram as wire

router = APIRouter(prefix="/support", tags=["admin"])


@router.post("/{ticket_id}/answer", response_model=AdminTicket)
def answer(body: TicketAnswerIn, ticket_id: TicketId) -> AdminTicket:
    """The owner's message on a support ticket with its new status: written here (the reader is told) or a note of what was said on WhatsApp or by e-mail
    (nobody is told)."""
    out = wire.from_env(telegram_bot.TRANSPORT) if body.channel == "web" else None
    try:
        with write_connection() as conn:
            there = out is not None and bot.asked_here(conn, ticket_id)
        ticket = support.answer(ticket_id, body=body.body, status=body.status, channel=body.channel, mail=not there)
        if out is not None and there:
            with write_connection() as conn:
                said = bot.answer_card(conn, ticket, body.body.strip())
                if said is None:  # they left the bot between one line and the next
                    support.tell_by_mail(conn, ticket)
            if said is not None:
                telegram_bot.deliver(out, said)
        return admin_ticket(ticket)
    except CustomerError as exc:
        raise ApiError(exc.status, exc.code, str(exc)) from exc
    finally:
        if out is not None:
            out.close()
