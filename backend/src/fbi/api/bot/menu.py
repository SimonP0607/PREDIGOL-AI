"""The menu (UX-605): what is theirs first - until when their membership goes, what is missing, who of their teams plays today -, and then the eleven doors.

What is missing is said here and nowhere else: the bot never writes to remind anybody of it. Two things at most, the one that matters most first."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Final

from psycopg.rows import dict_row

from fbi.api.bot import group, person, plan
from fbi.api.bot.turn import (
    LINK_PAGE,
    Turn,
    account,
    does,
    first_name,
    football_only,
    member,
    member_words,
    paused_until,
    points,
    press,
    who,
)
from fbi.auth import account_mail, signup
from fbi.auth import store as accounts
from fbi.core import match_state
from fbi.customer import community, consents, contact, favorites, guides, push, support, telegram
from fbi.customer.bot_say import Key, e
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging import preferences, push_texts
from fbi.messaging.templates import DECISION_REASONS

LACKS_SHOWN: Final = 2
ANSWERED: Final = timedelta(days=7)
"""How long an answer given on the page is told of in the menu: whether they read it there is not known."""
DOORS: Final = (("k_d_account", "ac"), ("k_d_membership", "s"), ("k_d_football", "g"), ("k_d_picks", "p"), ("k_d_odds", "q"), ("k_d_learn", "l"), ("k_d_notices", "n"),
                ("k_d_games", "j"), ("k_d_trouble", "t"), ("k_d_care", "cu"))
PRICES: Final = frozenset({"p", "q"})
"""The doors of who wants to see odds and picks."""
TOPIC: Final = "tema-"
"""``t.me/<bot>?start=tema-avisos``: «Pregúntale al bot», from a page of PrediGol. No code of a link is written so (``telegram.CODE``)."""
TOPICS: Final = {"cuenta": "ac", "membresia": "s", "pago": "s.p", "partidos": "g", "picks": "p", "cuotas": "q", "aprender": "l", "avisos": "n", "juegos": "j", "falla": "t",
                 "cuidarme": "cu", "persona": "w", "pasos": "m.1"}


@dataclass(frozen=True, slots=True)
class Lack:
    """Something the reader has not done, or should know, and the button that settles it."""

    said: str
    key: Key
    to_do: bool = True
    """False: it is told, and is not a thing left to do."""


def lacks(turn: Turn, r: telegram.Reader) -> list[Lack]:
    """In the order they matter. What the first line of the menu says of the membership is not said again."""
    t, out = turn.t, []
    paid = plan.last_request(turn, r.user_id)
    if paid is not None and paid["status"] == "rejected":
        reason = DECISION_REASONS.get(str(paid["decision_code"]), DECISION_REASONS["other"])[turn.locale]
        out.append(Lack(t["la_paid"].format(day=turn.date(paid["created_at"]), reason=reason), turn.key("k_la_paid", "s.p", main=True), to_do=False))
    if support.support_on():
        for x in support.tickets_of(turn.conn, r.user_id):
            last = x.messages[-1] if x.messages else None
            if x.status == "answered" and last is not None and last.author == "owner" and last.at > turn.at - ANSWERED and not person.asked_by_chat(x):
                out.append(Lack(t["la_answer"].format(n=x.id), turn.key("k_la_answer", page=f"/help/messages/{x.id}", main=True), to_do=False))
                break
    if preferences.read(turn.conn, r.user_id).email_status != "ok":
        out.append(Lack(t["la_mail"], turn.key("k_la_mail", page="/profile#security", main=True), to_do=False))
    if consents.gate_enabled() and not consents.exempt(r.email, super_admin=r.super_admin) and consents.due(turn.conn, r.user_id):
        out.append(Lack(t["la_legal"], turn.key("k_la_legal", page="/home", main=True)))
    if paused_until(turn) is not None:  # whoever asked for a rest is not asked for more football
        return out[:LACKS_SHOWN]
    mine = favorites.chosen(turn.conn, r.user_id)
    if mine is None or not mine.teams:
        out.append(Lack(t["la_teams"], turn.key("k_follow", page="/profile/football", main=True)))
    if push.enabled() and not push.state(turn.conn, r.user_id).devices:
        out.append(Lack(t["la_notices"], turn.key("k_nt_on", "n.a", main=True)))
    return out[:LACKS_SHOWN]


TODAY_SQL: Final = """
SELECT f.kickoff_at, f.status_short, t.name, COALESCE(t.is_national, false) AS national
  FROM customer.favorites v
  JOIN core.teams t ON t.id = v.team_id
  JOIN core.fixtures f ON f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND (f.home_team_id = t.id OR f.away_team_id = t.id)
 WHERE v.user_id = %(user)s AND v.kind = 'team' AND (f.status_short = ANY(%(playing)s) OR (f.status_short = 'NS' AND f.kickoff_at > %(at)s))
 ORDER BY f.kickoff_at, t.name
"""


def _today(turn: Turn, r: telegram.Reader) -> str | None:
    """«Hoy juega Junior, a las 8:20 pm.»"""
    since, until = push.day_bounds(push.local_day(turn.at, r.timezone), r.timezone)
    with turn.conn.cursor(row_factory=dict_row) as cur:
        rows: list[dict[str, Any]] = cur.execute(TODAY_SQL, {"user": r.user_id, "since": since, "until": until, "at": turn.at, "playing": sorted(match_state.IN_PLAY)}).fetchall()
    if not rows:
        return None
    first = rows[0]
    team = push_texts.team(str(first["name"]), national=bool(first["national"]), locale=turn.locale)
    if first["status_short"] != "NS":
        return turn.said("td_now", team=team)
    at = push_texts.at_words(first["kickoff_at"], str(turn.zone), turn.form(), turn.locale)
    return turn.said("td_one", team=team, at=at) if len(rows) == 1 else turn.said("td_more", n=len(rows), team=team, at=at)


def doors(turn: Turn) -> list[list[Key]]:
    hidden = PRICES if football_only(turn) else frozenset[str]()
    keys = [turn.key(name, to) for name, to in DOORS if to not in hidden]
    return [keys[i:i + 2] for i in range(0, len(keys), 2)]


@does("m")
def _menu(turn: Turn, _: str) -> None:
    r = turn.reader
    if r is None:
        _visitor(turn)
        return
    found = lacks(turn, r)
    state = member(turn, r).state
    paid = plan.waits(turn, r.user_id)
    ended = state in ("expiring", "grace", "expired") and not paid
    # what the membership asks for goes first: without it there is little else
    first = turn.key("k_renew", page=plan.PAGE, main=True) if ended else turn.key("k_s_pay", "s.p", main=True) if paid else found[0].key if found else None
    plays = _today(turn, r) if state not in ("expired", "none", "suspended") else None
    asked = person.waiting(turn) if r.super_admin else 0
    last = turn.key("k_o_open_n", "o", n=asked) if asked else turn.key("k_o_open", "o") if r.super_admin else turn.key("k_person", "w")
    told, to_do = [e(x.said) for x in found if not x.to_do], [e(x.said) for x in found if x.to_do]
    how = e(member_words(turn, r)) + (f" {turn.said('s_waits')}" if paid else "")
    blocks = [f"{turn.bold('hello', name=first_name(r))}\n{how}", *told, *([f"{turn.bold('lacks')}\n{points(to_do)}"] if to_do else []),
              *([plays] if plays else []), turn.said("what")]
    turn.say("\n\n".join(blocks), [first] if first else [], *doors(turn), [last])


# ── somebody without an account ─────────────────────────────────────────────

def _visitor(turn: Turn) -> None:
    number = contact.whatsapp()
    turn.say("\n\n".join([turn.said("visitor"), turn.said("visitor_no"), turn.said("what")]),
             [turn.key("k_v_what", "f:faq:what_is"), turn.key("k_v_price", "s.q")], [turn.key("k_link", page=LINK_PAGE, main=True)],
             [turn.key("k_register", page="/register")] if signup.is_open() else [], [turn.key("k_v_in", "k:signin:start")],
             [turn.key("k_whatsapp", link=f"https://wa.me/{number}")] if number else [])


@does("v.s", door="learn")
def serious(turn: Turn, _: str) -> None:
    """«¿Esto es serio o es una estafa?»: what PrediGol does with their money - nothing - and what it does not promise."""
    turn.say(f"{turn.bold('v_serious')}\n{turn.said('v_serious_1')}\n\n{turn.said('v_serious_2')}\n\n{turn.said('v_serious_3')}",
             [turn.key("k_v_price", "s.q"), turn.key("k_s_includes", "f:faq:price")],
             [turn.key("k_v_register", page="/register", main=True)] if turn.reader is None and signup.is_open() else [turn.back])


# ── the first steps ─────────────────────────────────────────────────────────

def _done(turn: Turn, r: telegram.Reader) -> list[tuple[str, bool, Key | None]]:
    """The six first steps, which are done and the button of the ones that are not. A pick is known how to be read by who finished its guide on the page or saved one."""
    mine, extra = favorites.chosen(turn.conn, r.user_id), favorites.extras(turn.conn, r.user_id)
    read = any(g.guide == "picks" and g.status == "completed" for g in guides.progress(turn.conn, r.user_id)) or turn.conn.execute(
        "SELECT 1 FROM picks.user_picks WHERE user_id = %s LIMIT 1", (r.user_id,)).fetchone() is not None
    steps: list[tuple[str, bool, Key | None]] = [
        ("st_account", True, None), ("st_telegram", True, None),
        ("st_teams", mine is not None and bool(mine.teams), turn.key("k_follow", page="/profile/football")),
        ("st_houses", bool(extra.bookmakers or extra.exchanges), turn.key("k_st_houses", page="/profile/houses")),
        ("st_notices", bool(push.state(turn.conn, r.user_id).devices), turn.key("k_nt_on", "n.a")), ("st_read", read, turn.key("k_st_read", "l.1"))]
    return [s for s in steps if not (football_only(turn) and s[0] in ("st_houses", "st_read"))]


def _steps_said(turn: Turn, found: list[tuple[str, bool, Key | None]]) -> tuple[str, list[list[Key]]]:
    done = sum(ok for _, ok, _ in found)
    lines = "\n".join(f"{'✅' if ok else '▫️'} {turn.said(name)}" for name, ok, _ in found)
    return f"{turn.bold('st_title', n=done, of=len(found))}\n{lines}", [[k] for _, ok, k in found if not ok and k is not None]


@does("m.1")
def first_steps(turn: Turn, _: str) -> None:
    r = who(turn)
    if r is None:
        return
    said, keys = _steps_said(turn, _done(turn, r))
    turn.say(f"{said}\n\n{turn.said('st_next' if keys else 'st_all')}", *keys, [turn.back])


# ── the start ───────────────────────────────────────────────────────────────

def start(turn: Turn, code: str) -> None:
    """«/start», with what the link carried: the code that links an account, the group's door or a topic of the page."""
    if code == community.START:
        press(turn, "u")
    elif code.startswith(TOPIC):
        press(turn, TOPICS.get(code.removeprefix(TOPIC), "m"))
    elif code:
        _link(turn, code)
    else:
        press(turn, "m")


def _link(turn: Turn, code: str) -> None:
    try:
        linked = telegram.connect(code, turn.chat, at=turn.at)
    except CustomerError:  # the chat is another account's: it stays there until whoever holds it says otherwise
        turn.say(turn.said("code_other"), [turn.key("k_unlink", "x")], [turn.back])
        return
    if linked is None:
        turn.say(turn.said("code_late"), [turn.key("k_link", page=LINK_PAGE, main=True)])
        return
    turn.reader, turn.locale = linked, "en" if linked.language == "en" else "es"
    with write_connection() as conn:
        # An account that is linked is told by e-mail and on its devices: whoever did not do it finds out. The e-mail, because an account may have no device (SEG-043). And it
        # is kept in the trail, without the chat.
        account_mail.notify_change(conn, {"id": linked.user_id, "email": linked.email}, "telegram")
        accounts.record_event(conn, "user.telegram_linked", actor_user_id=linked.user_id, target_user_id=linked.user_id)
        push.queue(conn, user_id=linked.user_id, category="security", key=f"account:telegram:{int(turn.at.timestamp())}", at=turn.at, title=turn.t["push_linked"],
                   body=turn.t["push_linked_body"], url="/help", expires_at=turn.at + timedelta(days=1), zone=linked.timezone)
    said, keys = _steps_said(turn, _done(turn, linked))
    turn.say("\n\n".join([f"{turn.bold('hello', name=first_name(linked))}\n{turn.said('linked', account=account(linked))}", turn.said("linked_what"), said]),
             *keys, [turn.key("k_all", "m", main=not keys)])
    group.door(turn, linked)
