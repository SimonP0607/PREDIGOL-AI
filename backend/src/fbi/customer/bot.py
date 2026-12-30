"""PrediGol's bot for the readers in Telegram (UX-537): what it says to what it is told. Nothing here calls Telegram: ``answer`` takes one update of
its webhook and returns the messages to send (``Say``), which the API sends (fbi.api.routers.telegram_bot).

WHO. A private chat; what happens in PrediGol's group is ``fbi.customer.community``'s. ``fbi.customer.telegram`` says which reader a chat belongs to; without one the bot
tells what PrediGol is, answers from the help and offers to link the account. It never asks for a password, a code or a payment, and never signs anyone in.

WHAT IT SAYS. The day's picks (how many and of which matches: never what is recommended, its price nor its probability), the matches of what the reader
follows, when any team plays (fbi.customer.bot_teams), their membership, their notices, the help's own answers (fbi.customer.bot_help) and, when that is not
enough, a person: what they write becomes
a ticket of the inbox (fbi.customer.support), with the same promise of an answer as on the page. The owner, if he linked his own Telegram, reads the
question there and answers by replying to it; the answer goes back to the reader's chat, and all of it stays in the console.

NO MEMORY. Telegram quotes the message a reader replies to, so the bot knows what it had asked: whether it is a new question or which one it is about is read
from its own words, never kept. What a button does travels in the button (``Key.data``, at most 64 bytes) and is checked again: a ticket is the reader's own
or it does not exist.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.auth import account_mail, signup
from fbi.auth import store as accounts
from fbi.auth.email_change import masked
from fbi.core import calendar, match_state
from fbi.customer import bot_help as help_
from fbi.customer import (
    bot_teams,
    community,
    consents,
    contact,
    favorites,
    membership,
    push,
    support,
    telegram,
    wellbeing,
)
from fbi.customer.bot_say import Do, Key, Say, b, e
from fbi.customer.bot_texts import EN, ES, words
from fbi.customer.db import CustomerError, write_connection
from fbi.messaging import push_texts
from fbi.messaging.clock import Locale, TimeFormat, hour, time_format_of
from fbi.messaging.templates import long_date

DASH: Final = "\u2013"
MATCHES_SHOWN: Final = 8
MAX_ASKED: Final = 300
"""How much of a free message is looked for in the help: a question, not a letter."""
ACCESS: Final = re.compile(r"\b(entrar|ingresar|acced\w*|contrasena|clave|codigo|iniciar sesion|log ?in|sign ?in|password|code)\b")
PAYMENT: Final = re.compile(r"\b(pag\w*|membresi\w*|renov\w*|vencid\w*|cobr\w*|suscripcion|cupon\w*|pay\w*|paid|membership|renew\w*|expired|charg\w*|coupon\w*)\b")
PRICE: Final = re.compile(r"\b(cuanto (me )?(cuesta|vale|es|sale|cobran|cobra)|precios?|how much|price)\b")
WHY: Final = re.compile(r"\b(por ?que|como|que (es|son|significa)|donde|canal|a que hora|ganad\w*|acertad\w*|why|how|what (is|are|does|time)|where|channel|won)\b")
GROUP: Final = re.compile(r"\b(grupo|group|comunidad)\b")
MINE: Final = r"(membresia|suscripcion|prueba|acceso|membership|trial|access)"
OWN: Final = (
    ("p", re.compile(r"\b(hay|habra|dame|cuantos|cuales|muestrame|are there|any|show me)\b.*\bpicks?\b|\bpicks? (de |del |para )?(hoy|dia|today)\b|"
                     r"\btoday.{0,2}s picks\b|^(los |mis )?picks?$")),
    ("g", re.compile(r"\b(mis?|my) (partidos?|equipos?|match(es)?|teams?)\b|\bpartidos?\b.*\btengo\b|\bmatches\b.*\bi have\b")),
    ("d1", re.compile(r"\b(partidos?|juegos|futbol|juegan?|hay|matches|games|plays?|playing)\b.*\b(manana|tomorrow)\b")),
    ("d", re.compile(r"\b(partidos?|juegos|futbol|juegan?|matches|games|plays?|playing|football)\b.*\b(hoy|today|tonight)\b|\b(hoy|today)\b.*\b(partidos?|juegos|futbol|juegan?|matches|games)\b")),
    ("s", re.compile(rf"^(mi|my) {MINE}$|\bhasta cuando\b|"
                     rf"^(?=.*\b(cuando|when)\b)(?=.*\b(vence|termina|acaba|caduca|ends?|expires?)\b)(?=.*\b{MINE}\b)")),
)
"""What a reader asks in their own words that is a button of the menu: it is answered with what is theirs, not with the help's explanation. A question that
asks why or what is, the help answers."""
NOTICES: Final = frozenset({"faq:push", "faq:push_iphone"})
"""The help's answers about notices on a phone: here they have one more way to receive them."""


@dataclass(slots=True)
class Turn:
    """One update being answered: the connection it reads with, the chat, its reader if any, and the language."""

    conn: psycopg.Connection[Any]
    chat: int
    at: datetime
    reader: telegram.Reader | None
    locale: Locale
    out: list[Say | Do] = field(default_factory=list)

    @property
    def t(self) -> dict[str, str]:
        return words(self.locale)

    def say(self, html: str, *rows: Sequence[Key], ask: str | None = None, chat: int | None = None) -> None:
        self.out.append(Say(chat or self.chat, html, [r for r in rows if r], ask))

    def key(self, name: str, data: str | None = None, *, page: str | None = None, main: bool = False, **fill: object) -> Key:
        return Key(self.t[name].format(**fill), data=data, page=page, main=main)


# ── what arrives ──────────────────────────────────────────────────────────────────────

def _private(message: object) -> int | None:
    chat = message.get("chat") if isinstance(message, Mapping) else None
    if not isinstance(chat, Mapping) or chat.get("type") != "private" or not isinstance(chat.get("id"), int):
        return None
    return int(chat["id"])


def language_of(update: Mapping[str, Any]) -> Locale:
    """The language of whoever wrote, as Telegram says it: for who has not linked an account, which has its own."""
    pressed, message = update.get("callback_query"), update.get("message")
    who = pressed.get("from") if isinstance(pressed, Mapping) else message.get("from") if isinstance(message, Mapping) else None
    code = who.get("language_code") if isinstance(who, Mapping) else None
    return "en" if isinstance(code, str) and not code.lower().startswith("es") else "es"


def answer(update: Mapping[str, Any], *, at: datetime) -> list[Say | Do]:
    """What to say to one update, and what to do in the group. An update of another place, or that the bot does not know, has no answer."""
    if community.is_of_a_group(update):
        return _in_the_group(update, at)
    member = update.get("my_chat_member")
    if isinstance(member, Mapping):
        chat, now_ = _private(member), member.get("new_chat_member")
        if chat is not None and isinstance(now_, Mapping):
            with write_connection() as conn:
                telegram.stopped(conn, chat, at=at if now_.get("status") in ("kicked", "left") else None)
        return []
    pressed = update.get("callback_query")
    message = pressed.get("message") if isinstance(pressed, Mapping) else update.get("message")
    chat = _private(message)
    if chat is None or not isinstance(message, Mapping):
        return []
    with write_connection() as conn:
        reader = telegram.reader_of(conn, chat)
        turn = Turn(conn, chat, at, reader, language_of(update) if reader is None else push_texts.locale_of(reader.language))
        if isinstance(pressed, Mapping):
            _pressed(turn, str(pressed.get("data") or ""), message.get("text"))
        else:
            _written(turn, message)
        return turn.out


def _in_the_group(update: Mapping[str, Any], at: datetime) -> list[Say | Do]:
    """What happens in PrediGol's group. A question about an account is answered as if they had asked it in their private chat."""
    out: list[Say | Do] = []
    with write_connection() as conn:
        for found in community.answer(conn, update, at=at):
            if not isinstance(found, community.Ask):
                out.append(found)
                continue
            reader = telegram.reader_of(conn, found.chat_id)
            if reader is not None:
                turn = Turn(conn, found.chat_id, at, reader, push_texts.locale_of(reader.language))
                _asked(turn, found.text)
                out += turn.out
    return out


def _quoted(message: Mapping[str, Any]) -> str | None:
    """The bot's own message a reader answers, as Telegram quotes it: never one of theirs."""
    quoted = message.get("reply_to_message")
    who = quoted.get("from") if isinstance(quoted, Mapping) else None
    if not isinstance(quoted, Mapping) or not isinstance(who, Mapping) or not who.get("is_bot"):
        return None
    text = quoted.get("text")
    return text if isinstance(text, str) else None


COMMANDS: Final[dict[str, str]] = {"menu": "m", "picks": "p", "partidos": "g", "matches": "g", "membresia": "s", "membership": "s", "avisos": "n", "notices": "n",
                                   "ayuda": "h", "help": "h", "persona": "w", "person": "w", "grupo": "u", "group": "u"}


def _written(turn: Turn, message: Mapping[str, Any]) -> None:
    if "chat_shared" in message:  # the owner made the group with the button: Telegram tells about it apart (community)
        turn.out.append(Say(turn.chat, e(turn.t["g_making"]), clear=True))
        return
    text = message.get("text")
    if not isinstance(text, str) or not text.strip():
        if message.get("photo") or message.get("document"):
            turn.say(e(turn.t["photo"]), [turn.key("k_pay", page="/profile#membership")], [turn.key("k_person", "w")])
        else:
            turn.say(e(turn.t["only_text"]))
        return
    text = text.strip()
    if text.startswith("/"):
        word, _, rest = text[1:].partition(" ")
        name = word.split("@", 1)[0].lower()
        if name == "start":
            _start(turn, rest.strip())
        else:
            _pressed(turn, COMMANDS.get(name, "m"))
        return
    quoted = _quoted(message)
    if quoted is None or not _replied(turn, quoted, text):
        _asked(turn, text)


def _ids(text: str) -> list[int]:
    """The ids a button carries. Whoever sends one by hand writes what they like: «²» is a digit for Python and not a number, and some numbers are no id."""
    return [int(i) for i in text.split(",") if i.isdecimal() and len(i) < 19]


def _pressed(turn: Turn, data: str, said: object = None) -> None:
    """A button. ``said``: the message it is under, as Telegram gives it."""
    what, _, rest = data.partition(":")
    does = {"m": _menu, "p": _picks, "g": _matches, "d": _today, "d1": _tomorrow, "s": _membership, "n": _notices, "h": _help, "w": _person, "x": _unlink, "o": _waiting, "u": _group, "u1": _look_again}.get(what)
    if does is not None:
        does(turn)
    elif what == "n1" or what == "n0":
        _set_notices(turn, what == "n1")
    elif what == "x1":
        _unlinked(turn)
    elif what == "w1":
        _sent_as_written(turn, said)
    elif what in ("e", "ef") and _ids(rest):
        (_team if what == "e" else _follow_team)(turn, _ids(rest)[0])
    elif what == "eo":
        _which_team(turn, _ids(rest))
    elif what == "c":
        _topic(turn, rest)
    elif what == "f":
        _shown(turn, rest)
    elif what == "k":
        _step(turn, *(rest.split(":", 1) if ":" in rest else (rest, "start")))
    elif what == "no":
        _others(turn, rest)
    elif what == "ok":
        turn.say(e(turn.t["served"]), [turn.key("k_menu", "m")])
    elif what in ("t1", "t2") and rest.isdigit():
        _ticket_key(turn, int(rest), solved=what == "t1")
    elif what == "u2" and rest.isdigit():
        _let_back(turn, int(rest))
    else:
        _menu(turn)


# ── the start and the menu ────────────────────────────────────────────────────────────

def _first_name(reader: telegram.Reader) -> str:
    return reader.name.split()[0]


def _start(turn: Turn, code: str) -> None:
    if code == community.START:
        _group(turn)
        return
    if code:
        try:
            linked = telegram.connect(code, turn.chat, at=turn.at)
        except CustomerError:  # the chat is another account's: it stays there until whoever holds it says otherwise
            turn.say(e(turn.t["code_other"]), [turn.key("k_unlink", "x")], [turn.key("k_menu", "m")])
            return
        if linked is None:
            turn.say(e(turn.t["code_late"]), [turn.key("k_link", page="/profile#notifications", main=True)])
            return
        turn.reader, turn.locale = linked, "en" if linked.language == "en" else "es"
        with write_connection() as conn:
            # An account that is linked is told by e-mail and on its other devices: whoever did not do it finds out. The e-mail, because the notice also goes to
            # the chat that has just been linked, and to nobody else when the account has no device (SEG-043). And it is kept in the trail, without the chat.
            account_mail.notify_change(conn, {"id": linked.user_id, "email": linked.email}, "telegram")
            accounts.record_event(conn, "user.telegram_linked", actor_user_id=linked.user_id, target_user_id=linked.user_id)
            zone = linked.timezone
            push.queue(conn, user_id=linked.user_id, category="account", key=f"account:telegram:{int(turn.at.timestamp())}", at=turn.at,
                       title={"es": "Conectaste Telegram", "en": "You linked Telegram"}[turn.locale],
                       body={"es": "Si no fuiste tú, desconéctalo en tu perfil, en «Avisos y correos».",
                             "en": "If it was not you, unlink it in your profile, in «Notices and e-mails»."}[turn.locale],
                       url="/profile#notifications", expires_at=turn.at + timedelta(days=1), zone=zone)
        _menu(turn, linked=True)
        _door(turn, linked)
        return
    _menu(turn)


def _door(turn: Turn, r: telegram.Reader) -> None:
    """Whoever asked to join the group before linking their account goes in now, if they may."""
    g = community.open_group(turn.conn)
    if g is None or community.state_of(turn.conn, turn.chat) != "asked":
        return
    if community.is_put_out(turn.conn, r.user_id):  # the owner put this account out, with another Telegram (UX-564)
        community.mark(turn.conn, turn.chat, None, at=turn.at)
        turn.out += [community.stays_out(g, turn.chat), community.no_way_in(turn.chat, turn.t)]
    elif community.may_be_in(_membership_of(turn, r)):
        turn.out.append(community.lets_in(g, turn.chat, turn.t))


def _membership_of(turn: Turn, r: telegram.Reader) -> membership.Membership:
    return membership.of(turn.conn, r.user_id, email=r.email, super_admin=r.super_admin, at=turn.at)


def _group_key(turn: Turn, r: telegram.Reader) -> list[Key]:
    """The way to the group in the menu: whoever is in it, or may be, and the owner, who makes it."""
    if r.super_admin:
        return [turn.key("k_group" if community.group(turn.conn) is not None else "k_g_make", "u")]
    place = community.place_of(turn.conn, r.user_id, email=r.email, super_admin=False, at=turn.at)
    return [turn.key("k_group", "u")] if place is not None and place.state in ("in", "open") else []


def _menu(turn: Turn, *, linked: bool = False) -> None:
    t, r = turn.t, turn.reader
    if r is None:
        price = " o ".join(_money(p) for p in membership.prices()) if turn.locale == "es" else " or ".join(_money(p) for p in membership.prices())
        turn.say("\n\n".join([e(t["visitor"]), *([e(t["price"].format(price=price))] if price else []), e(t["visitor_link"])]),
                 [turn.key("k_link", page="/profile#notifications", main=True)], [turn.key("k_register", page="/register")] if signup.is_open() else [],
                 [turn.key("k_help", "h"), turn.key("k_person", "w")])
        return
    picks = _today_picks(turn) if _may_see(turn, quiet=True) else []
    ahead = [p for p in picks if p["kickoff_at"] > turn.at]
    asked = _open_from_telegram(turn) if r.super_admin else 0
    last = (turn.key("k_o_open_n", "o", n=asked) if asked else turn.key("k_o_open", "o")) if r.super_admin else turn.key("k_person", "w")
    turn.say(f"{b(t['linked' if linked else 'hello'].format(name=_first_name(r), account=masked(r.email)))}\n\n{e(_membership_words(turn))}\n\n{e(t['what'])}",
             [turn.key("k_picks_n", "p", main=True, n=len(ahead)) if ahead else turn.key("k_picks", "p")],
             [turn.key("k_matches", "g"), turn.key("k_membership", "s")], [turn.key("k_notices", "n"), turn.key("k_help", "h")], _group_key(turn, r), [last])


def _money(p: Mapping[str, str]) -> str:
    amount = p["amount"]
    return f"${int(amount):,}".replace(",", ".") if p["currency"] == "COP" and amount.isdigit() else f"{'US$' if p['currency'] == 'USD' else p['currency'] + ' '}{amount}"


def _who(turn: Turn) -> telegram.Reader | None:
    """The reader, or the way to link the account."""
    if turn.reader is None:
        turn.say(e(turn.t["link_first"]), [turn.key("k_link", page="/profile#notifications", main=True)], [turn.key("k_menu", "m")])
    return turn.reader


def _may_see(turn: Turn, *, quiet: bool = False) -> bool:
    """What the page asks before showing football: the legal texts accepted and a membership that covers it. ``quiet``: without saying it."""
    r = turn.reader
    if r is None:
        return False
    if consents.gate_enabled() and not consents.exempt(r.email, super_admin=r.super_admin) and consents.due(turn.conn, r.user_id):
        if not quiet:
            turn.say(e(turn.t["gate"]), [turn.key("k_open", page="/home", main=True)])
        return False
    if _membership_of(turn, r).limited:
        if not quiet:
            turn.say(f"{e(_membership_words(turn))} {e(turn.t['limited'])}", [turn.key("k_renew", page="/profile#membership", main=True)], [turn.key("k_menu", "m")])
        return False
    return True


# ── the day ───────────────────────────────────────────────────────────────────────────

PICKS_SQL: Final = """
SELECT f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national
  FROM picks.daily_shown d
  JOIN core.fixtures f ON f.id = d.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE d.day = %s ORDER BY f.kickoff_at, d.rank
"""
"""The matches of the picks the readers are shown today: which one it is, its price and its probability are not read."""


def _time_format(turn: Turn) -> TimeFormat:
    assert turn.reader is not None
    row = turn.conn.execute("SELECT time_format FROM customer.preferences WHERE user_id = %s", (turn.reader.user_id,)).fetchone()
    return time_format_of(row[0] if row else None)


def _today_picks(turn: Turn) -> list[dict[str, Any]]:
    assert turn.reader is not None
    if wellbeing.enabled() and wellbeing.read(turn.conn, turn.reader.user_id).active(turn.at):
        return []
    with turn.conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(PICKS_SQL, (calendar.local_day(turn.at),)).fetchall()


def _match(turn: Turn, m: Mapping[str, Any]) -> str:
    sides = [push_texts.team(str(m[s]), national=bool(m[f"{s}_national"]), locale=turn.locale) for s in ("home", "away")]
    return f" {DASH} ".join(sides)


def _picks(turn: Turn) -> None:
    r, t = _who(turn), turn.t
    if r is None or not _may_see(turn):
        return
    if wellbeing.enabled() and wellbeing.read(turn.conn, r.user_id).active(turn.at):
        turn.say(e(t["football_only"]), [turn.key("k_profile", page="/profile")], [turn.key("k_matches", "g"), turn.key("k_menu", "m")])
        return
    picks = _today_picks(turn)
    if not picks:
        turn.say(f"{b(t['picks_0'])}\n{e(t['picks_0_why'])}", [turn.key("k_why", "f:faq:no_pick"), turn.key("k_matches", "g")], [turn.key("k_menu", "m")])
        return
    ahead = [p for p in picks if p["kickoff_at"] > turn.at]
    see = [turn.key("k_see_picks", page="/picks", main=True)]
    if not ahead:
        turn.say(e(t["picks_past_1"] if len(picks) == 1 else t["picks_past"].format(n=len(picks))), see, [turn.key("k_menu", "m")])
        return
    zone, form = push.zone_of(r.timezone), _time_format(turn)
    lines = [f"{hour(p['kickoff_at'].astimezone(zone), form)}  {e(_match(turn, p))}" for p in ahead]
    turn.say("\n".join([b(t["picks_1"] if len(ahead) == 1 else t["picks_n"].format(n=len(ahead))), *lines]), see, [turn.key("k_menu", "m")])


MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_short, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national,
       r.goals_home, r.goals_away, count(*) OVER () AS total
  FROM core.fixtures f
  CROSS JOIN (SELECT ARRAY(SELECT team_id FROM customer.favorites WHERE user_id = %(u)s AND kind = 'team') AS teams,
                     ARRAY(SELECT league_id FROM customer.favorites WHERE user_id = %(u)s AND kind = 'league') AS leagues) mine
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND NOT f.status_short = ANY(%(off)s)
   AND (f.home_team_id = ANY(mine.teams) OR f.away_team_id = ANY(mine.teams) OR cs.competition_id = ANY(mine.leagues))
 ORDER BY {order} f.kickoff_at, f.id LIMIT %(limit)s
"""
"""The matches of what a reader follows between two moments: their teams' first when it is a day's list."""
OFF: Final = sorted(match_state.CANCELLED | match_state.ABANDONED | match_state.NOT_PLAYED)


def _matches_between(turn: Turn, user_id: int, since: datetime, until: datetime, limit: int, *, teams_first: bool) -> list[dict[str, Any]]:
    order = "(f.home_team_id = ANY(mine.teams) OR f.away_team_id = ANY(mine.teams)) DESC," if teams_first else ""
    with turn.conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(MATCHES_SQL.format(order=order), {"u": user_id, "since": since, "until": until, "off": OFF, "limit": limit}).fetchall()


def _matches(turn: Turn) -> None:
    r, t = _who(turn), turn.t
    if r is None or not _may_see(turn):
        return
    follows = turn.conn.execute("SELECT 1 FROM customer.favorites WHERE user_id = %s AND kind IN ('team', 'league') LIMIT 1", (r.user_id,)).fetchone()
    if follows is None:
        turn.say(e(t["follow"]), [turn.key("k_follow", page="/profile#football", main=True)], [turn.key("k_menu", "m")])
        return
    zone, form = push.zone_of(r.timezone), _time_format(turn)
    since, until = push.day_bounds(push.local_day(turn.at, r.timezone), r.timezone)
    today = _matches_between(turn, r.user_id, since, until, MATCHES_SHOWN, teams_first=True)
    see = [turn.key("k_see_matches", page="/matches")]
    if not today:
        after = _matches_between(turn, r.user_id, until, until + timedelta(days=14), 1, teams_first=False)
        lines = [e(t["matches_0"])]
        if after:
            local = after[0]["kickoff_at"].astimezone(zone)
            when = f"{long_date(local.date().isoformat(), turn.locale)}, {hour(local, form)}"
            lines.append(e(t["matches_next"].format(match=_match(turn, after[0]), when=when)))
        turn.say("\n".join(lines), see, [turn.key("k_menu", "m")])
        return
    lines = [b(t["matches"]), *(_line(turn, m, zone, form) for m in sorted(today, key=lambda m: (m["kickoff_at"], m["id"])))]
    if int(today[0]["total"]) > len(today):
        lines += ["", e(t["more"].format(n=int(today[0]["total"]) - len(today)))]
    turn.say("\n".join(lines), see, [turn.key("k_menu", "m")])


def _line(turn: Turn, m: Mapping[str, Any], zone: Any, form: TimeFormat) -> str:
    status, t = str(m["status_short"]), turn.t
    if status in match_state.FINISHED and m["goals_home"] is not None:
        home, away = _match(turn, m).split(f" {DASH} ", 1)
        return f"{e(home)} {m['goals_home']}{DASH}{m['goals_away']} {e(away)}, {t['over']}"
    if status in match_state.POSTPONED:
        return f"{e(_match(turn, m))}, {t['put_off']}"
    if status in match_state.IN_PLAY:
        return f"{e(_match(turn, m))}, {t['live']}"
    return f"{hour(m['kickoff_at'].astimezone(zone), form)}  {e(_match(turn, m))}"


def _today(turn: Turn) -> None:
    _day(turn, 0)


def _tomorrow(turn: Turn) -> None:
    _day(turn, 1)


def _day(turn: Turn, ahead: int) -> None:
    """What is played today - from now on - or tomorrow, whoever the reader follows: theirs first."""
    r, t = _who(turn), turn.t
    if r is None or not _may_see(turn):
        return
    zone, form = push.zone_of(r.timezone), _time_format(turn)
    since, until = push.day_bounds(push.local_day(turn.at, r.timezone) + timedelta(days=ahead), r.timezone)
    found = bot_teams.day_matches(turn.conn, since if ahead else turn.at, until, limit=MATCHES_SHOWN, user_id=r.user_id, playing=not ahead)
    see = [turn.key("k_see_matches", page="/matches", main=True)]
    name = "day_1" if ahead else "day"
    if not found:
        turn.say(e(t[f"{name}_0"]), see, [turn.key("k_menu", "m")])
        return
    lines = [b(t[name]), *(_line(turn, m, zone, form) for m in sorted(found, key=lambda m: (m["kickoff_at"], m["id"])))]
    if int(found[0]["total"]) > len(found):
        lines += ["", e(t["more"].format(n=int(found[0]["total"]) - len(found)))]
    turn.say("\n".join(lines), see, [turn.key("k_matches", "g"), turn.key("k_menu", "m")])


# ── when a team plays ─────────────────────────────────────────────────────────────────

def _plays(turn: Turn, q: bot_teams.Question) -> bool:
    """The answer to a question about a team. False when nobody is called so: the help may know what it is about."""
    r = turn.reader
    found, rival = bot_teams.about(turn.conn, q, user_id=r.user_id if r else None, zone=r.timezone if r else None, at=turn.at)
    if not found:
        return False
    if _who(turn) is not None and _may_see(turn):
        _say_team(turn, found[0], q=q, rival=rival, others=[] if rival else found[1:])
    return True


def _say_team(turn: Turn, who: bot_teams.Team, *, q: bot_teams.Question | None = None, rival: bot_teams.Team | None = None, others: Sequence[bot_teams.Team] = ()) -> None:
    r = turn.reader
    assert r is not None
    zone = push.zone_of(r.timezone)
    card = bot_teams.card(turn.conn, who, turn.t, locale=turn.locale, zone=zone, zone_name=str(zone), form=_time_format(turn), at=turn.at, q=q, rival=rival)
    mine = favorites.chosen(turn.conn, r.user_id)
    follow = [] if rival is not None or (mine is not None and who.id in mine.teams) else [turn.key("k_e_follow", f"ef:{who.id}")]
    turn.say("\n".join([b(card.title), *(e(line) for line in card.lines)]),
             [turn.key("k_see_match", page=f"/matches/{card.match_id}", main=True)] if card.match_id is not None else [], follow,
             [*([turn.key("k_e_other", f"eo:{','.join(str(x.id) for x in others)}")] if others else []), turn.key("k_menu", "m")])


def _team(turn: Turn, team_id: int) -> None:
    who = bot_teams.team(turn.conn, team_id)
    if who is None:
        _menu(turn)
    elif _who(turn) is not None and _may_see(turn):
        _say_team(turn, who)


def _which_team(turn: Turn, ids: Sequence[int]) -> None:
    """«No es ese»: the other teams with that name, each with its country."""
    found = [x for x in (bot_teams.team(turn.conn, i) for i in ids[:bot_teams.OTHERS]) if x is not None]
    if not found:
        _menu(turn)
        return
    turn.say(e(turn.t["e_which"]), *[[Key(bot_teams.of_country(x, turn.locale), data=f"e:{x.id}")] for x in found], [turn.key("k_menu", "m")])


def _follow_team(turn: Turn, team_id: int) -> None:
    """One more team in what the reader follows, with what they had - or with what was suggested to them, if they had not chosen."""
    r, who = _who(turn), bot_teams.team(turn.conn, team_id)
    if r is None or who is None:
        return
    mine = favorites.chosen(turn.conn, r.user_id) or favorites.suggested(turn.conn)
    try:
        favorites.replace(r.user_id, mine.leagues, [*mine.teams, who.id], at=turn.at)
    except CustomerError:
        turn.say(e(turn.t["e_too_many"]), [turn.key("k_follow", page="/profile#football")], [turn.key("k_menu", "m")])
        return
    turn.say(e(turn.t["e_followed_told" if r.notices else "e_followed"].format(team=bot_teams.called(who, turn.locale))), [turn.key("k_matches", "g"), turn.key("k_menu", "m")])


# ── the membership and the notices ────────────────────────────────────────────────────

def _membership_words(turn: Turn, *, theirs: bool = False) -> str:
    """Until when it goes, said to the reader; ``theirs``, to the owner who reads about them."""
    r = turn.reader
    assert r is not None
    m = _membership_of(turn, r)
    zone = push.zone_of(r.timezone)

    def day(moment: datetime | None) -> str:
        return "" if moment is None else long_date(moment.astimezone(zone).date().isoformat(), turn.locale)

    name = "active" if m.state == "renewed" else m.state
    return turn.t[f"{'om' if theirs else 'm'}_{name}"].format(end=day(m.ends_at), grace=day(m.grace_until))


def _membership(turn: Turn) -> None:
    r = _who(turn)
    if r is None:
        return
    state = _membership_of(turn, r).state
    renew = state in ("expiring", "grace", "expired", "none", "trial")
    turn.say("\n\n".join([e(_membership_words(turn)), *([e(turn.t["pay_there"])] if renew else [])]),
             [turn.key("k_renew" if renew else "k_see_membership", page="/profile#membership", main=renew)], [turn.key("k_menu", "m")])


def _notices(turn: Turn) -> None:
    r = _who(turn)
    if r is None:
        return
    turn.say(e(turn.t["n_on" if r.notices else "n_off"]), [turn.key("k_n_off", "n0") if r.notices else turn.key("k_n_on", "n1", main=True)],
             [turn.key("k_n_which", page="/profile#notifications")], [turn.key("k_unlink", "x")], [turn.key("k_menu", "m")])


def _set_notices(turn: Turn, on: bool) -> None:
    r = _who(turn)
    if r is None:
        return
    telegram.set_notices(r.user_id, on)
    turn.say(e(turn.t["n_now_on" if on else "n_now_off"]), [turn.key("k_menu", "m")])


def _unlink(turn: Turn) -> None:
    if _who(turn) is not None:
        turn.say(e(turn.t["unlink"]), [turn.key("k_unlink_yes", "x1"), turn.key("k_no", "m")])


def _unlinked(turn: Turn) -> None:
    r = _who(turn)
    if r is not None:
        telegram.unlink(r.user_id)
        with write_connection() as conn:
            accounts.record_event(conn, "user.telegram_unlinked", actor_user_id=r.user_id, target_user_id=r.user_id)
        turn.say(e(turn.t["unlinked"]), [turn.key("k_help", "h")])


# ── the group ─────────────────────────────────────────────────────────────────────────

def _group(turn: Turn) -> None:
    r, t = _who(turn), turn.t
    if r is None:
        return
    if r.super_admin:
        _owners_group(turn)
        return
    place = community.place_of(turn.conn, r.user_id, email=r.email, super_admin=False, at=turn.at)
    if place is None:
        _menu(turn)
    elif place.state == "in":
        turn.say(e(t["g_already"]), [Key(t["k_g_go"], link=place.url)], [turn.key("k_menu", "m")])
    elif place.state == "open":
        offer = Say(turn.chat, e(t["g_offer"]), [[Key(t["k_g_enter"], link=place.url, main=True)], [turn.key("k_menu", "m")]])
        g = community.open_group(turn.conn)
        waiting = g is not None and community.state_of(turn.conn, turn.chat) == "asked"
        # whoever had asked is let in without asking again
        turn.out.append(community.lets_in(g, turn.chat, t, otherwise=offer) if g is not None and waiting else offer)
    elif place.state == "put_out":
        turn.out.append(community.no_way_in(turn.chat, t))
    else:
        turn.say(f"{e(_membership_words(turn))} {e(t['g_need'])}", [turn.key("k_renew", page="/profile#membership", main=True)], [turn.key("k_menu", "m")])


def _owners_group(turn: Turn) -> None:
    """The owner's side: how it is made, what it still lacks, or who is in it."""
    g, t = community.group(turn.conn), turn.t
    if g is None:
        turn.out.append(Say(turn.chat, e(t["g_make"]), choose_group=t["k_g_choose"]))
        return
    if g.ready_at is None:
        html = lacks(t, g.missing) if g.missing else e(t["g_looking"])
        turn.say(html, [turn.key("k_g_done", "u1", main=True)] if g.missing else [], [turn.key("k_menu", "m")])
        return
    row = turn.conn.execute("SELECT count(*) FILTER (WHERE state = 'in'), count(*) FILTER (WHERE state = 'asked') FROM customer.telegram_group_members").fetchone()
    inside, waiting = (int(row[0]), int(row[1])) if row else (0, 0)
    lines = [e(t[f"g_state_{inside}" if inside < 2 else "g_state"].format(n=inside)), *([e(t["g_waiting"].format(n=waiting))] if waiting else [])]
    turn.say("\n".join(lines), [Key(t["k_g_go"], link=g.url)], [turn.key("k_menu", "m")])


def lacks(t: Mapping[str, str], missing: Sequence[str]) -> str:
    """What the owner has to turn on in Telegram for the group to work."""
    if "topics" in missing:
        return e(t["g_no_topics"])
    return e(t["g_no_rights"].format(what=", ".join(t[f"r_{name}"] for name in missing)))


def _look_again(turn: Turn) -> None:
    r = _who(turn)
    if r is None or not r.super_admin:
        _menu(turn)
        return
    community.look_again(turn.conn)
    turn.say(e(turn.t["g_looking"]))


def _let_back(turn: Turn, user_id: int) -> None:
    """The owner lets an account back into the group (UX-564): here and in Telegram, which keeps out the chat he put out. Then they are told, and so is he. Pressed again,
    when Telegram did not answer, it is tried again with the chat they have now."""
    r = _who(turn)
    if r is None or not r.super_admin:
        _menu(turn)
        return
    g, chat = community.open_group(turn.conn), telegram.chat_of(turn.conn, user_id)
    out = community.let_back(turn.conn, user_id, at=turn.at) or chat
    done = Say(turn.chat, e(turn.t["g_let_back"]), [[turn.key("k_menu", "m")]])
    if g is None or out is None:
        turn.out.append(done)
        return
    reader = None if chat is None else telegram.reader_of(turn.conn, chat)
    told = done
    if chat is not None and reader is not None:
        t = words(push_texts.locale_of(reader.language))
        way = [[Key(t["k_g_back"], link=g.invite_link, main=True)]] if community.may_be_in(_membership_of(turn, reader)) else []
        told = Say(chat, e(t["g_forgiven"]), way, then=done, otherwise=done)
    turn.out.append(Do("unbanChatMember", {"chat_id": g.chat_id, "user_id": out, "only_if_banned": True}, then=told,
                       otherwise=Say(turn.chat, e(turn.t["g_not_now"]), [[turn.key("k_g_let_back", f"u2:{user_id}")]])))


# ── the help ──────────────────────────────────────────────────────────────────────────

def _help(turn: Turn) -> None:
    keys = [Key(topic.label, data=f"c:{topic.id}") for topic in help_.topics(turn.locale)]
    turn.say(e(turn.t["help"]), *[keys[i:i + 2] for i in range(0, len(keys), 2)], [turn.key("k_person", "w")])


def _topic(turn: Turn, topic_id: str) -> None:
    topic = next((x for x in help_.topics(turn.locale) if x.id == topic_id), None)
    if topic is None:
        _help(turn)
        return
    found = [a for a in (help_.answer(turn.locale, i) for i in topic.answers) if a is not None]
    turn.say(e(topic.intro), *[[Key(a.title, data=f"f:{a.id}")] for a in found], [turn.key("k_topics", "h")])


def _says(turn: Turn, a: help_.Answer) -> str:
    return f"{b(a.title)}\n{e(a.text.replace('{reach}', turn.t['reach']))}"


def _shown(turn: Turn, answer_id: str, others: Sequence[help_.Answer] = ()) -> None:
    a = help_.answer(turn.locale, answer_id)
    if a is None:
        _help(turn)
        return
    rest, r, said, here = ",".join(o.id for o in others), turn.reader, _says(turn, a), []
    if answer_id in NOTICES:
        said += f"\n\n{e(turn.t['here_already' if r is not None and r.notices else 'here_too'])}"
        here = [] if r is not None and r.notices else [turn.key("k_n_on", "n1", main=True) if r else turn.key("k_link", page="/profile#notifications", main=True)]
    turn.say(said, here, [Key(a.open or turn.t["k_page"], page=a.page)], [turn.key("k_served", "ok"), turn.key("k_not", f"no:{rest}"[:64])])


def _others(turn: Turn, ids: str) -> None:
    """«No es eso»: the other answers that were found, if there were, and a person."""
    found = [a for a in (help_.answer(turn.locale, i) for i in ids.split(",")) if a is not None]
    if found:
        turn.say(e(turn.t["others"]), *[[Key(a.title, data=f"f:{a.id}")] for a in found], [turn.key("k_person", "w")])
    else:
        _none(turn)


def _none(turn: Turn, text: str | None = None) -> None:
    """Nothing in the help: three questions of it, and a person, who gets what they wrote without writing it again."""
    keys = [[Key(a.title, data=f"f:{a.id}")] for a in help_.suggested(turn.locale)]
    if text is None or not _can_send(turn, text):
        turn.say(f"{e(turn.t['nothing'])} {e(turn.t['suggest'])}", *keys, [turn.key("k_person", "w")])
        return
    owner = _owner_name(turn.conn)
    turn.say(f"{e(turn.t['nothing_of'].format(text=text))}\n\n{e(turn.t['suggest_or_send'].format(owner=owner))}", *keys, [turn.key("k_send_to", "w1", owner=owner)])


def _step(turn: Turn, flow: str, name: str) -> None:
    step = help_.step(turn.locale, flow, name)
    if step is None:
        _help(turn)
        return

    def leads(to: str) -> str:
        if to == "person":
            return "w"
        return f"k:{flow}:{to.removeprefix('step:')}" if to.startswith("step:") else f"c:{to.removeprefix('topic:')}" if to.startswith("topic:") else f"f:{to}"

    turn.say(e(step.ask), *[[Key(label, data=leads(to))] for label, to in step.options])


def _asked(turn: Turn, text: str) -> None:
    """A message in the reader's own words: the help's answer to it."""
    said = text[:MAX_ASKED]
    plain, hurt = help_.fold(said), help_.hurt(said, turn.locale)
    about = None if hurt else bot_teams.asked(said)
    if about is not None and _plays(turn, about):
        return
    own = None if hurt or WHY.search(plain) else next((data for data, words_ in OWN if words_.search(plain)), None)
    if own is not None:
        _pressed(turn, own)
        return
    if about is not None and about.sure:
        turn.say(e(turn.t["e_unknown"]), [turn.key("k_see_matches", page="/matches")], [turn.key("k_person", "w"), turn.key("k_menu", "m")])
        return
    if hurt is None and len(text) > MAX_ASKED:  # a letter, not a question of the help
        _offer_to_send(turn, text)
        return
    if hurt is None and PRICE.search(plain) and membership.prices():
        price = (" o " if turn.locale == "es" else " or ").join(_money(p) for p in membership.prices())
        turn.say(f"{e(turn.t['price'].format(price=price))} {e(turn.t['pay_there'])}", [turn.key("k_renew", page="/profile#membership")], [turn.key("k_menu", "m")])
        return
    found = hurt or help_.ask(said, turn.locale, reach=turn.t["reach"])
    if found.kind in ("greeting", "menu"):
        _menu(turn)
    elif found.kind == "thanks" or found.kind == "bye":
        turn.say(e(help_.talk(turn.locale, "thanks" if found.kind == "thanks" else "bye")))
    elif found.kind == "wish":
        turn.say(e(help_.talk(turn.locale, "wish")), [turn.key("k_menu", "m")])
    elif found.kind == "who":
        turn.say(e(help_.talk(turn.locale, "who")), [turn.key("k_help", "h"), turn.key("k_person", "w")])
    elif found.kind == "crisis":
        turn.say(e(help_.crisis(turn.locale)), [turn.key("k_responsible", page="/legal/responsible-gaming")], [turn.key("k_person", "w")])
    elif found.kind == "person":
        if found.tells:
            _offer_to_send(turn, text)
        else:
            _person(turn)
    elif found.answers and found.answers[0].id == "faq:telegram" and GROUP.search(plain):
        _group(turn)
    elif found.kind == "blocked":
        turn.say(e(help_.blocked(turn.locale)), [turn.key("k_picks", "p"), turn.key("k_responsible", page="/legal/responsible-gaming")])
    elif found.kind == "flow" and found.flow is not None:
        _step(turn, found.flow, "start")
    elif found.answers:
        _shown(turn, found.answers[0].id, found.answers[1:])
    elif (name := bot_teams.only_a_name(said)) is None or not _plays(turn, bot_teams.Question((name,))):
        _none(turn, text)


# ── a person ──────────────────────────────────────────────────────────────────────────

NUMBER: Final = re.compile(r"(?:pregunta|question) (\d{1,12})\b", re.IGNORECASE)
"""How the bot names a question in its own messages. What a person wrote, or is called, may say the same: it is read with ``_number_in``."""
CARD: Final = "💬"


def _owner_name(conn: psycopg.Connection[Any]) -> str:
    row = conn.execute("SELECT display_name FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' ORDER BY id LIMIT 1").fetchone()
    return str(row[0]).split()[0] if row else "PrediGol"


def _person(turn: Turn) -> None:
    r, t = turn.reader, turn.t
    if r is None:
        number = contact.whatsapp()
        turn.say(e(t["link_first"]), [turn.key("k_link", page="/profile#notifications", main=True)], [Key(t["k_whatsapp"], link=f"https://wa.me/{number}")] if number else [])
        return
    if r.super_admin:
        turn.say(e(t["o_you"]), [turn.key("k_o_open", "o")])
        return
    if not support.support_on():
        _no_tickets(turn)
        return
    turn.say(f"{e(t['ask'].format(owner=_owner_name(turn.conn)))}\n\n{e(t['ask_warn'])}", ask=t["ask_hint"])


def _can_send(turn: Turn, text: str) -> bool:
    """Whether what a reader wrote may go to a person as it is: they are linked, there is somebody to read it, and it fits in one message."""
    return turn.reader is not None and not turn.reader.super_admin and support.support_on() and len(text) <= support.MAX_TEXT


def _offer_to_send(turn: Turn, text: str) -> None:
    """Something only a person can look at: it is sent with one tap, as they wrote it."""
    if not _can_send(turn, text):
        _person(turn)
        return
    ask = f"{e(turn.t['send_it'].format(owner=_owner_name(turn.conn)))} {e(turn.t['ask_warn'])}"
    turn.say(f"{ask}\n\n«{e(text)}»", [turn.key("k_send", "w1", main=True)], [turn.key("k_rewrite", "w")])


def _sent_as_written(turn: Turn, said: object) -> None:
    """«Sí, enviarlo»: the question is what the bot quoted in the message of the button, which nobody but the bot writes."""
    r = _who(turn)
    if r is None:
        return
    text = said if isinstance(said, str) else ""
    start, end = text.find("«"), text.rfind("»")
    written = text[start + 1:end].strip() if 0 <= start < end else ""
    if not written or r.super_admin:
        _person(turn)
        return
    waiting = support.asked_already(turn.conn, r.user_id, written)
    if waiting is not None:  # pressed twice
        turn.say(e(turn.t["got_already"].format(n=waiting)))
        return
    _new_question(turn, r, written)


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
        turn.say(e(turn.t[name]), [turn.key("k_menu", "m")])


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


def _replied(turn: Turn, quoted: str, text: str) -> bool:
    """A message that answers one of the bot's: a new question, one more line of a question, or the owner's answer to it. False: it is none of them."""
    r = turn.reader
    if r is None or _is_offer(quoted):
        return False
    number = _number_in(quoted)
    if r.super_admin and number is not None and quoted.startswith(CARD):
        _owner_answers(turn, number, text)
        return True
    if _is_prompt(quoted):
        _new_question(turn, r, text)
        return True
    if number is not None:
        _more(turn, r, number, text)
        return True
    return False


def _new_question(turn: Turn, r: telegram.Reader, text: str) -> None:
    category = _category(text)
    try:
        ticket = support.open_ticket(r.user_id, category, text, {}, now=turn.at, channel="telegram")
    except CustomerError as exc:
        _refused(turn, exc)
        return
    due = support.respond_by(category, turn.at)
    promise = "by_24" if support.RULES[category].target is not None else "by_day" if push.local_day(due, "America/Bogota") == push.local_day(turn.at, "America/Bogota") else "by_noon"
    turn.say(f"{e(turn.t['got'].format(n=ticket.id))} {e(turn.t[promise])}")
    _tell_owner(turn, ticket.id)


def _more(turn: Turn, r: telegram.Reader, ticket_id: int, text: str) -> None:
    try:
        support.reply(r.user_id, ticket_id, text, now=turn.at, channel="telegram")
    except CustomerError as exc:
        _refused(turn, exc)
        return
    turn.say(e(turn.t["added"].format(n=ticket_id)))
    _tell_owner(turn, ticket_id)


def _ticket_key(turn: Turn, ticket_id: int, *, solved: bool) -> None:
    r = _who(turn)
    if r is None:
        return
    if not solved:
        turn.say(e(turn.t["reply"].format(n=ticket_id)), ask=turn.t["ask_hint"])
        return
    try:
        support.close(r.user_id, ticket_id, now=turn.at)
    except CustomerError as exc:
        _refused(turn, exc)
        return
    turn.say(e(turn.t["solved"].format(n=ticket_id)), [turn.key("k_menu", "m")])


# ── the owner ─────────────────────────────────────────────────────────────────────────

def _card(turn: Turn, ticket: support.Ticket, locale: Locale) -> tuple[str, list[list[Key]]]:
    """A question as the owner reads it: who asks, what they wrote, what their membership is, and how to answer."""
    t = words(locale)
    mine = [m for m in ticket.messages if m.author == "customer"]
    name = (ticket.display_name or "").strip() or "—"
    row = turn.conn.execute("SELECT email, timezone, language FROM auth.users WHERE id = %s", (ticket.user_id,)).fetchone()
    about = Turn(turn.conn, turn.chat, turn.at, telegram.Reader(ticket.user_id, str(row[0]) if row else "", name, False, locale, str(row[1]) if row else "America/Bogota", True), locale)
    paid = turn.conn.execute("SELECT 1 FROM customer.payment_requests WHERE user_id = %s AND status = 'submitted' LIMIT 1", (ticket.user_id,)).fetchone()
    out = community.is_put_out(turn.conn, ticket.user_id)
    what = [e(t["question"].format(n=ticket.id)), e(_membership_words(about, theirs=True)), *([e(t["o_paid"])] if paid else []), *([e(t["o_put_out"])] if out else [])]
    html = "\n\n".join([b(t["o_card"].format(name=name)), f"«{e(mine[-1].body if mine else '')}»", "\n".join(what), e(t["o_reply"])])
    return html, [[Key(t["k_o_user"], page=f"/admin/customers/{ticket.user_id}"),
                   Key(t["k_o_paid"], page="/admin/payments") if paid else Key(t["k_o_console"], page="/admin/support")],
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


def _from_telegram(turn: Turn) -> list[support.Ticket]:
    waiting = support.inbox(turn.conn, status="waiting", limit=50)
    return [x for x in waiting if x.kind == "support" and any(m.channel == "telegram" and m.author == "customer" for m in x.messages)]


def _open_from_telegram(turn: Turn) -> int:
    return len(_from_telegram(turn))


def _waiting(turn: Turn) -> None:
    """The owner's questions still to answer, the first five, each one to be replied to."""
    r = _who(turn)
    if r is None:
        return
    if not r.super_admin:
        _menu(turn)
        return
    waiting = _from_telegram(turn)
    if not waiting:
        turn.say(e(turn.t["o_none"]), [Key(turn.t["k_o_console"], page="/admin/support")])
        return
    for ticket in waiting[:5]:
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
    if chat is None or not any(m.channel == "telegram" and m.author == "customer" for m in ticket.messages):
        return None
    reader = telegram.reader_of(conn, chat)
    t = words("en" if reader is not None and reader.language == "en" else "es")
    html = f"{b(t['answer'].format(owner=_owner_name(conn)))} {e(body)}\n\n<i>{e(t['question'].format(n=ticket.id))}</i>"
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
