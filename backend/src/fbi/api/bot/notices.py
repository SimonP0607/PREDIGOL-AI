"""🔔 Mis avisos (UX-605): which phones get them, turning them on, a test one, what to look at when they do not arrive, and how much the reader is told.

The notices go to a phone or a computer and never to this chat (UX-594). The bot turns nothing on: a phone gives its permission itself, and what one is told of is chosen in
the profile. It sends the reader's own test (``push.send_test``) and reads how it went, so that it never says that one left when it did not."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Final, Literal

from fbi.api.bot import person
from fbi.api.bot.turn import LINK_PAGE, Turn, does, points, press, steps, who
from fbi.auth import store as accounts
from fbi.customer import push, telegram
from fbi.customer.bot_say import e
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging import push_texts
from fbi.messaging.clock import hour

PAGE: Final = "/profile#notifications"
RECENT: Final = timedelta(hours=1)
Phone = Literal["iphone", "android", "computer"]
HOW: Final[dict[str, tuple[str, ...]]] = {"iphone": ("on_iphone_1", "on_iphone_2", "on_iphone_3", "on_iphone_4"), "android": ("on_android_1", "on_android_2", "on_android_3"),
                                          "computer": ("on_computer_1", "on_computer_2", "on_computer_3")}
CHECK: Final[dict[str, tuple[str, ...]]] = {"iphone": ("ck_iphone_1", "ck_iphone_2", "ck_iphone_3"), "android": ("ck_android_1", "ck_android_2", "ck_android_3"),
                                            "computer": ("ck_computer_1", "ck_computer_2", "ck_computer_3")}


def _kind(device: push.Device) -> Phone:
    return "iphone" if device.system == "ios" else "android" if device.system == "android" else "computer"


def _names(turn: Turn, devices: list[push.Device]) -> list[str]:
    return list(dict.fromkeys(push.device_name(d.family, d.system, turn.locale) for d in devices))


@does("n", "n0", "n1", door="notices")  # the last two, in a chat of before 31 Dec 2026, moved the notices here and away
def _notices(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    devices = push.state(turn.conn, r.user_id).devices
    unlink = [turn.key("k_unlink", "x")]
    if not devices:
        turn.say(f"{turn.bold('n_none')}\n{turn.said('n_none_how')}", [turn.key("k_nt_on", "n.a", main=True)], [turn.key("k_n_mails", "f:faq:emails")], unlink, [turn.back])
        return
    turn.say(f"{turn.bold('n_there')}\n{points([e(x) for x in _names(turn, devices)])}\n\n{_how_much(turn, r)}",
             [turn.key("k_n_test", "n.t"), turn.key("k_n_missing", "n.q")], [turn.key("k_n_another", "n.a"), turn.key("k_n_which", page=PAGE)], [turn.key("k_n_mails", "f:faq:emails")],
             unlink, [turn.back])


def _how_much(turn: Turn, r: telegram.Reader) -> str:
    """«Te avisamos lo importante. De 11:00 pm a 7:00 am, solo si un partido ya había empezado.»"""
    mine, form = push.choices(turn.conn, r.user_id), turn.form()

    def at(moment: time) -> str:
        return hour(datetime.combine(turn.at.date(), moment), form)

    quiet = turn.said("n_any_hour") if mine.quiet.start == mine.quiet.end else turn.said("n_quiet", start=at(mine.quiet.start), end=at(mine.quiet.end))
    return f"{turn.said(f'n_level_{mine.level}')} {quiet}"


# ── turning them on ─────────────────────────────────────────────────────────

@does("n.a", door="notices")
def _turn_on(turn: Turn, phone: str) -> None:
    if phone not in HOW:
        turn.say(turn.said("ac_which"), [turn.key("k_iphone", "n.a:iphone"), turn.key("k_android", "n.a:android")], [turn.key("k_computer", "n.a:computer")], [turn.back])
        return
    turn.say(f"{turn.bold(f'on_{phone}')}\n{steps(turn, *HOW[phone])}\n\n{turn.said('on_then')}", [turn.key("k_n_open", page=PAGE, main=True)],
             [turn.key("k_n_done", f"n.ok:{phone}"), turn.key("k_n_cannot", f"n.no:{phone}")])


@does("n.ok", door="notices")
def _is_on(turn: Turn, phone: str) -> None:
    """«Ya está»: it is looked at, and one is sent for them to see it."""
    r, phone = who(turn), phone if phone in HOW else "android"
    if r is None:
        return
    devices = push.state(turn.conn, r.user_id).devices
    new = next((d for d in devices if _kind(d) == phone), devices[0] if devices else None)
    if new is None:
        turn.say(f"{turn.bold('n_not_yet')}\n{turn.said('n_not_yet_how')}", [turn.key("k_n_open", page=PAGE, main=True)], [turn.key("k_n_done", f"n.ok:{phone}"), turn.key("k_n_cannot", f"n.no:{phone}")])
        return
    sent, title = _send(turn, r) == "sent", turn.bold("n_is_on", device=push.device_name(new.family, new.system, turn.locale))
    if sent:
        turn.say(f"{title}\n{turn.said('n_saw')}", [turn.key("k_n_which", page=PAGE)], [turn.key("k_n_not", "n.x"), turn.back])
    else:
        turn.say(title, [turn.key("k_n_which", page=PAGE)], [turn.back])


@does("n.no", door="notices")
def _cannot(turn: Turn, phone: str) -> None:
    """What usually stops it, by phone; and a person, who gets what they tried."""
    name = phone if phone in HOW else "android"
    turn.say(f"{turn.bold('n_cannot')}\n{points([turn.said(f'no_{name}_1'), turn.said(f'no_{name}_2')])}", [turn.key("k_n_again", f"n.a:{name}")], [turn.key("k_n_still_off", f"n.z:off,{name}")], [turn.back])


# ── one that does not arrive ────────────────────────────────────────────────

def _send(turn: Turn, r: telegram.Reader) -> Literal["sent", "no_device", "too_many", "off"]:
    w = push_texts.test_notice(turn.locale)
    try:
        push.send_test(r.user_id, title=w.title, body=w.body, at=turn.at)
    except CustomerError as exc:
        return "no_device" if exc.code == "no_device" else "too_many" if exc.code == "too_many_tests" else "off"
    return "sent"


@does("n.t", door="notices")
def _test(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    sent = _send(turn, r)
    if sent == "sent":
        where = turn.joined(_names(turn, push.state(turn.conn, r.user_id).devices))
        turn.say(f"{turn.bold('n_sent', device=where)}\n{turn.said('n_sent_ask')}", [turn.key("k_n_yes", "n.y"), turn.key("k_n_not", "n.x")], [turn.back])
    elif sent == "no_device":
        turn.say(f"{turn.bold('n_none')}\n{turn.said('n_none_how')}", [turn.key("k_nt_on", "n.a", main=True)], [turn.back])
    else:
        turn.say(turn.said("n_tests_over" if sent == "too_many" else "n_off"), [turn.key("k_n_check", "n.x")], [turn.key("k_person", "w")], [turn.back])


@does("n.y")
def _arrived(turn: Turn, _: str) -> None:
    turn.say(turn.said("n_fine"), [turn.key("k_n_which", page=PAGE)], [turn.back])


@does("n.q", door="notices")
def missing(turn: Turn, _: str) -> None:
    """«No me llegan»: one is sent now, and it is asked whether it was seen."""
    _test(turn, "")


STATE_SQL: Final = "SELECT status FROM customer.push_notices WHERE user_id = %s AND category = 'test' AND created_at > %s ORDER BY id DESC LIMIT 1"


@does("n.x", door="notices")
def _did_not(turn: Turn, _: str) -> None:
    """«No llegó»: whether it left here and, if it did, what keeps the phone from showing it."""
    r = who(turn)
    if r is None:
        return
    devices = push.state(turn.conn, r.user_id).devices
    if not devices:
        press(turn, "n.a")
        return
    row = turn.conn.execute(STATE_SQL, (r.user_id, turn.at - RECENT)).fetchone()
    phone = _kind(devices[0])
    if row is not None and row[0] == "queued":
        turn.say(turn.said("n_on_its_way"), [turn.key("k_n_yes", "n.y"), turn.key("k_n_not", "n.x")], [turn.back])
        return
    if row is not None and row[0] != "sent":
        turn.say(f"{turn.bold('n_refused')}\n{turn.said('n_refused_how')}", [turn.key("k_nt_on", f"n.a:{phone}", main=True)], [turn.key("k_person", "w")], [turn.back])
        return
    title = turn.bold(f"ck_{phone}") if row is not None else turn.bold("ck_none")
    turn.say(f"{title}\n{steps(turn, *CHECK[phone])}", [turn.key("k_n_more", "n.t")], [turn.key("k_n_still", f"n.z:{'sent' if row is not None else 'none'},{phone}")], [turn.back])


TRIED: Final[dict[str, tuple[str, ...]]] = {"sent": ("notice_sent", "notice_checked"), "none": ("notice_checked",), "off": ("notice_off",)}


@does("n.z", door="notices")
def _still(turn: Turn, rest: str) -> None:
    """«Sigue sin llegar»: a person, told of what was already tried, so that nobody begins again."""
    how, _, phone = rest.partition(",")
    r = who(turn)
    if r is None or how not in TRIED:
        press(turn, "n")
        return
    text = turn.t["n_told_off" if how == "off" else "n_told"]
    if not person.already(turn, r, text):
        person.new_question(turn, r, text, category="technical", context={"tried": TRIED[how], "device": "desktop" if phone == "computer" else "phone"})


@does("x", door="account")
def _unlink(turn: Turn, _: str) -> None:
    if who(turn) is not None:
        turn.say(turn.said("unlink"), [turn.key("k_unlink_yes", "x1"), turn.key("k_no", "m")])


@does("x1")
def _unlinked(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    telegram.unlink(r.user_id)
    with write_connection() as conn:
        accounts.record_event(conn, "user.telegram_unlinked", actor_user_id=r.user_id, target_user_id=r.user_id)
    turn.say(turn.said("unlinked"), [turn.key("k_link", page=LINK_PAGE)], [turn.key("k_help", "h")])
