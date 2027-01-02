"""⭐ Mi membresía (UX-605): until when it goes, and what became of a payment. Nothing is paid here nor any receipt taken: it is done in the profile, and a person looks at it."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any, Final

from psycopg.rows import dict_row

from fbi.api.bot import group
from fbi.api.bot.turn import Turn, does, member, member_words, money, points, press, prices, who
from fbi.auth import signup
from fbi.customer import membership, payment_requests
from fbi.customer.bot_say import Key, b, e
from fbi.messaging.templates import DECISION_REASONS

PAGE: Final = "/profile#membership"
ENDS: Final = ("expiring", "grace", "expired")
BEGINS: Final = ("trial", "none")
RECENT: Final = timedelta(days=45)
"""An answer to a payment older than this is no news: what is told is that there is none waiting."""
PAYMENTS_SQL: Final = "SELECT amount, currency, recorded_at FROM customer.payments WHERE user_id = %s ORDER BY recorded_at DESC, id DESC LIMIT 7"
SHOWN: Final = 6


def last_request(turn: Turn, user_id: int) -> dict[str, Any] | None:
    """The payment they told about last, when it still says something: it waits, or it was answered not long ago."""
    found = payment_requests.mine(turn.conn, user_id)["requests"]
    for r in found:
        if r["status"] == "submitted" or (r["status"] in ("approved", "rejected") and r["decided_at"] is not None and r["decided_at"] > turn.at - RECENT):
            return dict(r)
    return None


def waits(turn: Turn, user_id: int) -> bool:
    """Whether a payment of theirs is being looked at: whoever has paid is told so before anything else."""
    last = last_request(turn, user_id)
    return last is not None and last["status"] == "submitted"


@does("s", door="membership")
def _membership(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    state, paid = member(turn, r).state, waits(turn, r.user_id)
    pays = state in (*ENDS, *BEGINS)
    if state == "exempt":
        turn.say(b(member_words(turn, r)), [turn.key("k_s_price", "f:faq:price")], group.keys(turn, r), [turn.back])
        return
    blocks = [b(member_words(turn, r)), *([turn.said("s_waits")] if paid else []), *([turn.said("pay_there")] if pays and not paid else [])]
    after = [turn.key("k_s_trial", "f:faq:trial")] if state == "trial" else [turn.key("k_s_stop", "f:faq:cancel")] if state in ("active", "renewed", "expiring", "grace") else []
    turn.say("\n\n".join(blocks), [turn.key("k_renew" if state in ENDS else "k_s_start", page=PAGE, main=True)] if pays and not paid else [],
             [turn.key("k_s_pay", "s.p", main=paid), turn.key("k_s_paid", "s.h")], [turn.key("k_s_price", "f:faq:price"), turn.key("k_s_how", "f:faq:how_pay")],
             [*after, *group.keys(turn, r)], [turn.back])


@does("s.p", door="membership")
def payment(turn: Turn, _: str) -> None:
    """What became of their payment: it is looked for, and never asked for again."""
    r = who(turn)
    if r is None:
        return
    last, person = last_request(turn, r.user_id), [turn.key("k_person", "w")]
    if last is None:
        turn.say(f"{turn.bold('s_none')}\n{turn.said('s_none_how')}", [turn.key("k_s_tell", page=PAGE, main=True)], person, [turn.back])
    elif last["status"] == "submitted":
        by = turn.day(last["due_at"])
        turn.say(f"{turn.bold('s_waiting')}\n{turn.said('s_waiting_how', when=turn.when(last['created_at']), by=by)}\n\n{turn.bold('s_not_again')}",
                 [turn.key("k_s_see", page=PAGE)], person, [turn.back])
    elif last["status"] == "approved":
        turn.say(f"{turn.bold('s_paid')}\n{e(member_words(turn, r))}", [turn.key("k_see_membership", page=PAGE)], [turn.back])
    else:
        reason = DECISION_REASONS.get(str(last["decision_code"]), DECISION_REASONS["other"])[turn.locale]
        turn.say(f"{turn.bold('s_refused', day=turn.date(last['created_at']))}\n{e(reason[:1].upper() + reason[1:])}. {turn.said('s_refused_how')}",
                 [turn.key("k_s_again", page=PAGE, main=True)], person, [turn.back])


@does("s.h", door="membership")
def _payments(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    with turn.conn.cursor(row_factory=dict_row) as cur:
        paid = cur.execute(PAYMENTS_SQL, (r.user_id,)).fetchall()
    if not paid:
        turn.say(turn.said("s_no_payments"), [turn.key("k_s_pay", "s.p")], [turn.back])
        return

    def much(p: dict[str, Any]) -> str:
        return money({"currency": p["currency"], "amount": format(Decimal(p["amount"]).normalize(), "f")})

    lines = [turn.said("s_one_payment", amount=much(p), day=turn.date(p["recorded_at"])) for p in paid[:SHOWN]]
    turn.say(f"{turn.bold('s_payments')}\n{points(lines)}", [turn.key("k_see_membership", page=PAGE)], [turn.back])


@does("s.q", door="membership")
def _price(turn: Turn, _: str) -> None:
    price(turn)


def price(turn: Turn) -> None:
    """What it costs, in one line. Without a price of the owner's it is not guessed: the help says where it is."""
    turn.door = "membership"
    if not membership.prices():
        press(turn, "f:faq:price")
        return
    how: list[Key] = [turn.key("k_s_how", "f:faq:how_pay"), turn.key("k_s_includes", "f:faq:price")]
    r = turn.reader
    begin = turn.key("k_register", page="/register") if r is None else turn.key("k_renew" if member(turn, r).state in ENDS else "k_see_membership", page=PAGE)
    turn.say(f"{turn.bold('s_price', price=prices(turn))}\n{turn.said('s_price_how')}", how, [begin] if r is not None or signup.is_open() else [], [turn.back])
