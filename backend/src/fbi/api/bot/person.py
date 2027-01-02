"""A person, at one tap (UX-537, UX-605): what a reader writes becomes a question of the inbox (fbi.customer.support), with the same promise of an answer as on the page.

The owner, if he linked his own Telegram, reads it there - with what they already tried and how their account is - and answers by replying to it; the answer goes back
to the reader's chat, and all of it stays in the console.

NO MEMORY. Telegram quotes the message a reader replies to: whether it is a new question or which one it is about is read from the bot's own words. A question is
the reader's own or it does not exist."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Final

import psycopg

from fbi.api.bot.texts import EN, ES, words
from fbi.api.bot.turn import LINK_PAGE, Turn, does, ids, member_words, points, press, who
from fbi.customer import bot_help as help_
from fbi.customer import community, contact, push, support, telegram
from fbi.customer.bot_say import Key, Say, b, e
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging.clock import Locale

ACCESS: Final = re.compile(r"\b(entrar|ingresar|acced\w*|contrasena|clave|codigo|iniciar sesion|log ?in|sign ?in|password|code)\b")
PAYMENT: Final = re.compile(r"\b(pag\w*|membresi\w*|renov\w*|vencid\w*|cobr\w*|suscripcion|cupon\w*|pay\w*|paid|membership|renew\w*|expired|charg\w*|coupon\w*)\b")
OPEN_SHOWN: Final = 3
NUMBER: Final = re.compile(r"(?:pregunta|question) (\d{1,12})\b", re.IGNORECASE)
"""How the bot names a question in its own messages. What a person wrote, or is called, may say the same: it is read with ``_number_in``."""
CARD: Final = "💬"


def owner_name(conn: psycopg.Connection[Any]) -> str:
    row = conn.execute("SELECT display_name FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' ORDER BY id LIMIT 1").fetchone()
    return str(row[0]).split()[0] if row else "PrediGol"


@does("w", door="person")
def _person(turn: Turn, _: str) -> None:
    """The reader's questions that are open, or the way to ask one."""
    r = turn.reader
    if r is None:
        number = contact.whatsapp()
        turn.say(turn.said("link_first"), [turn.key("k_link", page=LINK_PAGE, main=True)], [turn.key("k_whatsapp", link=f"https://wa.me/{number}")] if number else [])
        return
    if r.super_admin:
        turn.say(turn.said("o_you"), [turn.key("k_o_open", "o")])
        return
    waiting = [x for x in support.tickets_of(turn.conn, r.user_id) if x.status != "closed"][:OPEN_SHOWN] if support.support_on() else []
    if not waiting:
        _ask(turn, "")
        return
    first = waiting[0]
    lines = [turn.bold("pr_open" if len(waiting) == 1 else "pr_open_n", n=first.id, many=len(waiting), day=turn.day(first.opened_at))]
    if len(waiting) == 1:
        lines.append(turn.said("pr_waits", when=_promise(turn, first)) if first.waiting else turn.said("pr_answered"))
    else:  # each one was promised its own hour
        lines += [f"• {turn.said('pr_one_waits' if x.waiting else 'pr_one_answered', n=x.id, day=turn.day(x.opened_at), when=_promise(turn, x))}" for x in waiting]
    more = [[turn.key("k_pr_more", f"t2:{x.id}", n=x.id), turn.key("k_pr_done", f"t1:{x.id}", n=x.id)] for x in waiting] if len(waiting) > 1 else [
        [turn.key("k_pr_more_1", f"t2:{first.id}"), turn.key("k_pr_done_1", f"t1:{first.id}")]]
    turn.say("\n".join(lines), *more, [turn.key("k_pr_new", "w.n")], [turn.back])


@does("w.n", door="person")
def _ask(turn: Turn, _: str) -> None:
    """The box to write a question in."""
    r = who(turn)
    if r is None:
        return
    if not support.support_on():
        _no_tickets(turn)
        return
    turn.say(f"{turn.said('ask', owner=owner_name(turn.conn))}\n\n{turn.said('ask_warn')}", ask=turn.t["ask_hint"])


def _promise(turn: Turn, x: support.Ticket) -> str:
    """Until when its first answer was promised: «hoy», «mañana antes del mediodía», «el sábado 2 de enero antes de las 4:10 pm»."""
    due = x.respond_by
    assert due is not None
    local = due.astimezone(support.BOGOTA)
    if support.RULES[x.category].target is None:
        name = "pr_by_day" if local.time() == support.SAME_DAY_BY else "pr_by_noon"
        return turn.t[name].format(day=turn.day(due))
    return turn.t["pr_by_hour"].format(when=turn.when(due))


def can_send(turn: Turn, text: str) -> bool:
    """Whether what a reader wrote may go to a person as it is: they are linked, there is somebody to read it, and it fits in one message."""
    return turn.reader is not None and not turn.reader.super_admin and support.support_on() and len(text) <= support.MAX_TEXT


def offer_to_send(turn: Turn, text: str) -> None:
    """Something only a person can look at: it is sent with one tap, as they wrote it."""
    turn.door = turn.door or "person"
    if not can_send(turn, text):
        _person(turn, "")
        return
    ask = f"{e(turn.t['send_it'].format(owner=owner_name(turn.conn)))} {e(turn.t['ask_warn'])}"
    turn.say(f"{ask}\n\n«{e(text)}»", [turn.key("k_send", "w1", main=True)], [turn.key("k_rewrite", "w")])


def written_in(quoted: str) -> str:
    """What a reader wrote, as the bot repeated it between «» in the message of the button: nobody but the bot writes there."""
    start, end = quoted.find("«"), quoted.rfind("»")
    return quoted[start + 1:end].strip() if 0 <= start < end else ""


@does("w1", door="person")
def _sent_as_written(turn: Turn, _: str) -> None:
    """«Sí, enviarlo»: the question is what the bot quoted."""
    r, text = who(turn), written_in(turn.quoted)
    if r is None:
        return
    if not text or r.super_admin:
        _person(turn, "")
        return
    if not already(turn, r, text):
        new_question(turn, r, text)


def already(turn: Turn, r: telegram.Reader, text: str) -> bool:
    """Whether they sent exactly this and it is open: a button pressed twice sends one question, not two."""
    waiting = support.asked_already(turn.conn, r.user_id, text)
    if waiting is not None:
        turn.say(turn.said("got_already", n=waiting), [turn.back])
    return waiting is not None


def _no_tickets(turn: Turn) -> None:
    number = contact.whatsapp()
    turn.say(e(turn.t["off"]), [Key(turn.t["k_whatsapp"], link=f"https://wa.me/{number}")] if number else [])


def _category(text: str) -> support.Category:
    said = help_.fold(text)
    return "access" if ACCESS.search(said) else "account" if PAYMENT.search(said) else "technical"


def _refused(turn: Turn, exc: CustomerError) -> None:
    name = {"too_many_open": "too_many", "too_many_tickets": "too_many", "invalid_message": "too_long", "ticket_closed": "closed", "thread_full": "closed"}.get(exc.code)
    if name is None:
        _no_tickets(turn)
    else:
        turn.say(turn.said(name), [turn.back])


def _number_in(quoted: str) -> int | None:
    """Which question a message of the bot is about: the last one it names. The words of whoever asks and their name come before it, and may name another - and the
    owner's answer went to whoever they said (SEG-043)."""
    named = NUMBER.findall(quoted)
    return int(named[-1]) if named else None


def _is_prompt(quoted: str) -> bool:
    """Whether the message a reader answers is the bot's «Escríbeme tu pregunta», in either language and whoever reads it."""
    return any(re.match(re.escape(t["ask"]).replace(re.escape("{owner}"), ".{1,80}"), quoted) for t in (ES, EN))


def _is_offer(quoted: str) -> bool:
    """Whether it is one of the two messages that repeat what the reader wrote: what they say in there names no question of the inbox."""
    return any(quoted.startswith(t[name].partition("{")[0]) for t in (ES, EN) for name in ("send_it", "nothing_of"))


def replied(turn: Turn, quoted: str, text: str) -> bool:
    """A message that answers one of the bot's: a new question, one more line of a question, or the owner's answer to it. False: it is none of them."""
    r = turn.reader
    if r is None or _is_offer(quoted):
        return False
    number = _number_in(quoted)
    if r.super_admin and number is not None and quoted.startswith(CARD):
        _owner_answers(turn, number, text)
        return True
    if _is_prompt(quoted):
        turn.door = "person"
        new_question(turn, r, text)
        return True
    if number is not None:
        _more(turn, r, number, text)
        return True
    return False


def new_question(turn: Turn, r: telegram.Reader, text: str, *, category: support.Category | None = None, context: Mapping[str, object] | None = None,
                 thanks: str | None = None) -> None:
    """A question for a person, with what the bot knows of it (``context``: the match a mistake is in, what was already tried). ``thanks``: what is said first, when it is
    not a question but something they tell."""
    about = category or _category(text)
    try:
        ticket = support.open_ticket(r.user_id, about, text, context or {}, now=turn.at, channel="telegram")
    except CustomerError as exc:
        _refused(turn, exc)
        return
    answers = turn.said("pr_we_answer", when=_promise(turn, ticket))
    said = f"{turn.said('got', n=ticket.id)} {answers}" if thanks is None else f"{turn.bold(thanks)}\n{answers}\n\n{turn.said('got_match', n=ticket.id)}"
    turn.say(said, [turn.key("k_pr_more_1", f"t2:{ticket.id}")], [turn.back])
    _tell_owner(turn, ticket.id)


def _more(turn: Turn, r: telegram.Reader, ticket_id: int, text: str) -> None:
    try:
        support.reply(r.user_id, ticket_id, text, now=turn.at, channel="telegram")
    except CustomerError as exc:
        _refused(turn, exc)
        return
    turn.say(e(turn.t["added"].format(n=ticket_id)))
    _tell_owner(turn, ticket_id)


@does("t2", door="person")
def _one_more_line(turn: Turn, rest: str) -> None:
    if who(turn) is not None and (number := next(iter(ids(rest)), None)) is not None:
        turn.say(turn.said("reply", n=number), ask=turn.t["ask_hint"])


@does("t1")
def _solved(turn: Turn, rest: str) -> None:
    r, number = who(turn), next(iter(ids(rest)), None)
    if r is None or number is None:
        return
    try:
        support.close(r.user_id, number, now=turn.at)
    except CustomerError as exc:
        _refused(turn, exc)
        return
    turn.say(f"{turn.said('solved', n=number)}\n\n{turn.said('pr_how')}", [turn.key(f"k_pr_how_{score}", f"t3:{number},{score}") for score in (5, 3, 1)], [turn.back])


@does("t3")
def _rated(turn: Turn, rest: str) -> None:
    """How easy it was, once the question is closed: it is the same answer the page asks for."""
    r, said = who(turn), ids(rest)
    if r is None or len(said) != 2:
        return
    try:
        support.rate(r.user_id, said[0], said[1])
    except CustomerError as exc:
        if exc.code != "already_rated":
            _refused(turn, exc)
            return
    turn.say(turn.said("pr_rated"), [turn.back])


# ── the owner ─────────────────────────────────────────────────────────────────────────

def _card(turn: Turn, ticket: support.Ticket, locale: Locale) -> tuple[str, list[list[Key]]]:
    """A question as the owner reads it: who asks, what they wrote, what their membership is, and how to answer."""
    t = words(locale)
    mine = [m for m in ticket.messages if m.author == "customer"]
    name = (ticket.display_name or "").strip() or "—"
    row = turn.conn.execute("SELECT email, timezone, language FROM auth.users WHERE id = %s", (ticket.user_id,)).fetchone()
    reader = telegram.Reader(ticket.user_id, str(row[0]) if row else "", name, False, locale, str(row[1]) if row else "America/Bogota")
    about = Turn(turn.conn, turn.chat, turn.at, reader, locale)
    paid = turn.conn.execute("SELECT 1 FROM customer.payment_requests WHERE user_id = %s AND status = 'submitted' LIMIT 1", (ticket.user_id,)).fetchone()
    out = community.is_put_out(turn.conn, ticket.user_id)
    devices = list(dict.fromkeys(push.device_name(d.family, d.system, locale) for d in push.state(turn.conn, ticket.user_id).devices))
    context = ticket.context or {}
    match, tried = context.get("match_id"), [str(x) for x in context.get("tried") or ()]
    subject = t["o_about_notices" if any(x.startswith("notice") for x in tried) else f"o_about_{ticket.category}"]
    how = [" ".join([*([f"{e(about.joined(devices))}."] if devices else []), e(member_words(about, reader, theirs=True))]), *([e(t["o_paid"])] if paid else []),
           *([e(t["o_put_out"])] if out else [])]
    # its number goes at the end: what a person wrote, or is called, may name another (``_number_in``)
    html = "\n\n".join([f"{b(t['o_card'].format(name=name, about=subject))}\n«{e(mine[-1].body if mine else '')}»",
                        *([f"{b(t['o_tried'])}\n{points([e(t[f'o_tried_{x}']) for x in tried])}"] if tried else []), "\n".join(how),
                        f"{e(t['question'].format(n=ticket.id))}. {e(t['o_reply'])}"])
    return html, [[Key(t["k_o_user"], page=f"/admin/customers/{ticket.user_id}"),
                   Key(t["k_o_paid"], page="/admin/payments") if paid else Key(t["k_o_console"], page="/admin/support")],
                  *([[Key(t["k_see_match"], page=f"/matches/{match}")]] if isinstance(match, int) else []),
                  *([[Key(t["k_g_let_back"], data=f"u2:{ticket.user_id}")]] if out else [])]


def _up_to(ticket: support.Ticket) -> tuple[int, int]:
    """The question a message brings to the owner, and the last thing asked in it: once it is in his chat, his other bot has nothing to tell him (UX-564)."""
    return ticket.id, max((m.id for m in ticket.messages if m.author == "customer"), default=0)


def _tell_owner(turn: Turn, ticket_id: int) -> None:
    """The question in the owner's chat with this bot, if he linked his. Without it, or if it does not arrive, his own bot tells him there is one
    (fbi.messaging.notices)."""
    chat = telegram.owner_chat(turn.conn)
    if chat is None:
        return
    owner = telegram.reader_of(turn.conn, chat)
    locale: Locale = "en" if owner is not None and owner.language == "en" else "es"
    with write_connection() as conn:  # what the ticket holds now: this turn's connection began before it was written
        ticket = support.owner_ticket(conn, ticket_id)
        html, keys = _card(Turn(conn, chat, turn.at, owner, locale), ticket, locale)
    turn.out.append(Say(chat, html, keys, question=_up_to(ticket)))


def asked_by_chat(ticket: support.Ticket) -> bool:
    """Whether its answer goes to the reader's chat: they asked it here."""
    return any(m.channel == "telegram" and m.author == "customer" for m in ticket.messages)


def _from_telegram(turn: Turn) -> list[support.Ticket]:
    waiting = support.inbox(turn.conn, status="waiting", limit=50)
    return [x for x in waiting if x.kind == "support" and asked_by_chat(x)]


def waiting(turn: Turn) -> int:
    return len(_from_telegram(turn))


@does("o")
def _waiting(turn: Turn, _: str) -> None:
    """The owner's questions still to answer, the first five, each one to be replied to."""
    r = who(turn)
    if r is None:
        return
    if not r.super_admin:
        press(turn, "m")
        return
    found = _from_telegram(turn)
    if not found:
        turn.say(e(turn.t["o_none"]), [Key(turn.t["k_o_console"], page="/admin/support")])
        return
    for ticket in found[:5]:
        html, keys = _card(turn, ticket, turn.locale)
        turn.out.append(Say(turn.chat, html, keys, question=_up_to(ticket)))


def asked_here(conn: psycopg.Connection[Any], ticket_id: int) -> bool:
    """Whether the answer to a question goes to Telegram: it was asked there, and the reader's chat is still open."""
    row = conn.execute("SELECT t.user_id FROM customer.support_tickets t WHERE t.id = %s AND EXISTS (SELECT 1 FROM customer.ticket_messages m "
                       "WHERE m.ticket_id = t.id AND m.author = 'customer' AND m.channel = 'telegram')", (ticket_id,)).fetchone()
    return row is not None and telegram.chat_of(conn, int(row[0])) is not None


def answer_card(conn: psycopg.Connection[Any], ticket: support.Ticket, body: str) -> Say | None:
    """What the reader gets of an answer to a question they asked here; None when they have no chat to get it in."""
    chat = telegram.chat_of(conn, ticket.user_id)
    if chat is None or not asked_by_chat(ticket):
        return None
    reader = telegram.reader_of(conn, chat)
    t = words("en" if reader is not None and reader.language == "en" else "es")
    html = f"{b(t['answer'].format(owner=owner_name(conn)))} {e(body)}\n\n<i>{e(t['question'].format(n=ticket.id))}</i>"
    return Say(chat, html, [[Key(t["k_solved"], data=f"t1:{ticket.id}"), Key(t["k_reply"], data=f"t2:{ticket.id}")]], ticket=ticket.id)


def _owner_answers(turn: Turn, ticket_id: int, text: str) -> None:
    """The owner replied to a question: it is written in the inbox and goes to the reader's chat. Whoever is not the owner never gets here (``_replied``)."""
    try:
        ticket = support.answer(ticket_id, body=text, status="answered", channel="telegram", now=turn.at)
    except CustomerError as exc:
        turn.say(e(turn.t["o_closed"] if exc.code in ("ticket_closed", "thread_full", "not_found", "privacy_request") else turn.t["too_long"]),
                 [Key(turn.t["k_o_console"], page="/admin/support")])
        return
    kept = Say(turn.chat, e(turn.t["o_kept"]))
    with write_connection() as conn:
        said = answer_card(conn, ticket, text.strip())
        if said is None:
            support.tell_by_mail(conn, ticket)
    turn.out.append(kept if said is None else replace(said, then=Say(turn.chat, e(turn.t["o_sent"])), otherwise=kept))
