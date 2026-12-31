"""One message of a private chat being answered (UX-605): who writes, in what language, and what every door of the bot needs to answer.

A DOOR is one of the eleven of the menu, a module of this package. ``does`` says which one a button opens: its name («s.p», the payment of the membership) and, after
a colon, what it is about («g.v:1234», where match 1234 is shown). A button lives as long as the message it is under, in a chat nobody clears: a name never changes its
meaning, and one that is no longer known opens the menu.

NO MEMORY. What the bot needs to know it reads again each time: from the account, from the button, or from its own message, which Telegram quotes."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal, get_args
from zoneinfo import ZoneInfo

import psycopg

from fbi.api.bot.texts import words
from fbi.auth.email_change import masked
from fbi.customer import bot_teams, consents, membership, push, telegram, wellbeing
from fbi.customer.bot_say import Do, Key, Say, b, e
from fbi.messaging import push_texts
from fbi.messaging.clock import Locale, TimeFormat, hour, time_format_of
from fbi.messaging.templates import long_date

DASH: Final = "\u2013"
Door = Literal["account", "membership", "football", "picks", "odds", "learn", "games", "notices", "trouble", "care", "person", "unknown"]
"""What a question is about, as it is counted (``fbi.api.bot.counts``): the eleven doors, and the ones nobody understood."""
DOORS: Final[tuple[Door, ...]] = get_args(Door)


@dataclass(slots=True)
class Turn:
    """One update being answered: the connection it reads with, the chat, its reader if any, and the language."""

    conn: psycopg.Connection[Any]
    chat: int
    at: datetime
    reader: telegram.Reader | None
    locale: Locale
    out: list[Say | Do] = field(default_factory=list)
    quoted: str = ""
    """The message of the bot the button is under: what a reader wrote travels in it, between «»."""
    door: Door | None = None
    """What it ended being about; None for the menu and what is not a question."""

    @property
    def t(self) -> Mapping[str, str]:
        return words(self.locale)

    def say(self, html: str, *rows: Sequence[Key], ask: str | None = None, chat: int | None = None) -> None:
        self.out.append(Say(chat or self.chat, html, [r for r in rows if r], ask))

    def key(self, name: str, data: str | None = None, /, *, page: str | None = None, link: str | None = None, main: bool = False, **fill: object) -> Key:
        return Key(self.t[name].format(**fill), data=data, page=page, link=link, main=main)

    def said(self, name: str, /, **fill: object) -> str:
        """One of the bot's sentences, ready for Telegram: what fills it is a name or a figure, and is escaped with it."""
        return e(self.t[name].format(**fill))

    def bold(self, name: str, /, **fill: object) -> str:
        return b(self.t[name].format(**fill))

    @property
    def back(self) -> Key:
        return self.key("k_menu", "m")

    # ── the reader's hours ──────────────────────────────────────────────────

    @property
    def zone(self) -> ZoneInfo:
        return push.zone_of(self.reader.timezone if self.reader else None)

    def form(self) -> TimeFormat:
        if self.reader is None:
            return time_format_of(None)
        row = self.conn.execute("SELECT time_format FROM customer.preferences WHERE user_id = %s", (self.reader.user_id,)).fetchone()
        return time_format_of(row[0] if row else None)

    def day(self, moment: datetime) -> str:
        """«hoy», «mañana», «ayer», «el sábado 23 de enero»."""
        return bot_teams.day_words(moment.astimezone(self.zone), self.at.astimezone(self.zone), self.locale)

    def when(self, moment: datetime) -> str:
        """«hoy a las 8:20 pm», «mañana a la 1:00 pm»."""
        return f"{self.day(moment)} {push_texts.at_words(moment, str(self.zone), self.form(), self.locale)}"

    def clock(self, moment: datetime) -> str:
        return hour(moment.astimezone(self.zone), self.form())

    def date(self, moment: datetime) -> str:
        """«14 de febrero», with its year when it is not this one."""
        day = moment.astimezone(self.zone).date()
        said = long_date(day.isoformat(), self.locale)
        return said if day.year != self.at.astimezone(self.zone).year else said.rsplit(" de " if self.locale == "es" else " ", 1)[0]

    def points(self, n: int) -> str:
        """«1 punto», «36 puntos»."""
        return self.t["points_1"] if n == 1 else self.t["points"].format(n=n)

    def joined(self, parts: Sequence[str]) -> str:
        """«a», «a y b», «a, b y c»."""
        last = " y " if self.locale == "es" else " and "
        return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])}{last}{parts[-1]}"


MENU: Final = "m"
Does = Callable[[Turn, str], None]
DOES: Final[dict[str, Does]] = {}
DOOR_OF: Final[dict[str, Door]] = {}


def does(*names: str, door: Door | None = None) -> Callable[[Does], Does]:
    """What the buttons of these names do, and the door they are counted in (none: they only lead to others)."""
    def keep(what: Does) -> Does:
        for name in names:
            if name in DOES:
                raise ValueError(f"two things for the button {name!r}")
            DOES[name] = what
            if door is not None:
                DOOR_OF[name] = door
        return what
    return keep


def press(turn: Turn, data: str) -> None:
    """Does what a button says. The menu, if nobody knows it any more or what it was about is gone: a button always answers."""
    name, _, rest = data.partition(":")
    before = len(turn.out)
    if name in DOES:
        turn.door = DOOR_OF.get(name, turn.door)
        DOES[name](turn, rest)
    if len(turn.out) == before and name != MENU:
        DOES[MENU](turn, "")


def ids(text: str) -> list[int]:
    """The ids a button carries. Whoever sends one by hand writes what they like: «²» is a digit for Python and not a number, and some numbers are no id."""
    return [int(i) for i in text.split(",") if i.isdecimal() and len(i) < 19]


def steps(turn: Turn, *names: str, **fill: object) -> str:
    """«1. Abre… 2. Toca…», one line each."""
    return "\n".join(f"{n}. {turn.said(name, **fill)}" for n, name in enumerate(names, start=1))


def points(lines: Sequence[str]) -> str:
    """One point a line, already escaped."""
    return "\n".join(f"• {line}" for line in lines)


# ── who asks ────────────────────────────────────────────────────────────────

def who(turn: Turn) -> telegram.Reader | None:
    """The reader, or the way to link the account."""
    if turn.reader is None:
        turn.say(turn.said("link_first"), [turn.key("k_link", page=LINK_PAGE, main=True)], [turn.back])
    return turn.reader


LINK_PAGE: Final = "/help#telegram"
"""Where an account is linked: the card of «Ayuda»."""


def first_name(reader: telegram.Reader) -> str:
    return reader.name.split()[0] if reader.name.split() else reader.name


def account(reader: telegram.Reader) -> str:
    return masked(reader.email)


def member(turn: Turn, r: telegram.Reader) -> membership.Membership:
    return membership.of(turn.conn, r.user_id, email=r.email, super_admin=r.super_admin, at=turn.at)


def member_words(turn: Turn, r: telegram.Reader, *, theirs: bool = False) -> str:
    """Until when their membership goes, said to the reader; ``theirs``, to the owner who reads about them."""
    m = member(turn, r)
    zone = push.zone_of(r.timezone)

    def day(moment: datetime | None) -> str:
        return "" if moment is None else long_date(moment.astimezone(zone).date().isoformat(), turn.locale)

    name = "active" if m.state == "renewed" else m.state
    return turn.t[f"{'om' if theirs else 'm'}_{name}"].format(end=day(m.ends_at), grace=day(m.grace_until))


def may_see(turn: Turn, *, quiet: bool = False) -> bool:
    """What the page asks before showing football: the legal texts accepted and a membership that covers it. ``quiet``: without saying it."""
    r = turn.reader
    if r is None:
        return False
    if consents.gate_enabled() and not consents.exempt(r.email, super_admin=r.super_admin) and consents.due(turn.conn, r.user_id):
        if not quiet:
            turn.say(turn.said("gate"), [turn.key("k_open", page="/home", main=True)])
        return False
    if member(turn, r).limited:
        if not quiet:
            turn.say(f"{e(member_words(turn, r))} {turn.said('limited')}", [turn.key("k_renew", page="/profile#membership", main=True)], [turn.back])
        return False
    return True


def football_only(turn: Turn) -> bool:
    """Whether the reader asked not to be shown odds, picks or parlays: «Solo fútbol» or a pause (PM-14-07)."""
    return turn.reader is not None and wellbeing.enabled() and wellbeing.read(turn.conn, turn.reader.user_id).active(turn.at)


def paused_until(turn: Turn) -> datetime | None:
    """Until when they are in a pause, which nobody can shorten."""
    mine = wellbeing.read(turn.conn, turn.reader.user_id) if turn.reader is not None and wellbeing.enabled() else None
    return mine.paused_until if mine is not None and mine.paused(turn.at) else None


def no_prices(turn: Turn) -> bool:
    """Says so instead of answering, when they did. In a pause, without a way to undo it: with whom to talk."""
    if not football_only(turn):
        return False
    until = paused_until(turn)
    if until is not None:
        turn.say(turn.said("paused_only", date=turn.date(until)), [turn.key("k_cu_talk", "cu.t")], [turn.key("k_d_football", "g"), turn.back])
        return True
    turn.say(turn.said("football_only"), [turn.key("k_profile", page="/profile#wellbeing")], [turn.key("k_d_football", "g"), turn.back])
    return True


def money(p: Mapping[str, str]) -> str:
    """«$ 150.000», «US$ 20»: its two parts never on two lines."""
    amount = p["amount"]
    if p["currency"] == "COP" and amount.isdigit():
        return f"$\u00a0{int(amount):,}".replace(",", ".")
    return f"{'US$' if p['currency'] == 'USD' else p['currency']}\u00a0{amount}"


def prices(turn: Turn) -> str:
    return (" o " if turn.locale == "es" else " or ").join(money(p) for p in membership.prices())
