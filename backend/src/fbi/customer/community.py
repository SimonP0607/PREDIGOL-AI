"""PrediGol's group in Telegram (UX-538): who may be in it, how one enters, what the bot takes out and what it answers there.

WHO. The readers with an active membership - paid or given by the owner, its three days of grace included - and him: his decision of 27 Dec 2026. A trial is not one
yet. Whoever he adds or lets in by hand is his guest, and the bot leaves them alone.

HOW. The group's link asks to join. The bot looks at the membership and opens the door, or says in private what is missing and keeps the request. The messenger
(fbi.messaging.community) opens it later if the membership comes, and takes out in silence whoever no longer has one.

WHOM HE PUTS OUT. The account is out (``customer.telegram_group_put_out``), whatever Telegram it links next, until he lets them back: in Telegram, from the list of who was
taken out; by adding them himself; or with the button their question to him brings (UX-564).

WHAT IT KEEPS. The group, its topics and its link; of each person who asked, the number of their chat and whether they are in (``customer.telegram_group_members``); and the
accounts he put out. Never their name nor what anybody writes there.

WHAT IT TAKES OUT. Links that are not PrediGol's, also behind a button, phone numbers, e-mails, contacts and what is brought from a channel: whoever wrote it is told in private. And
Telegram's own lines «X joined» and «X was removed»: who comes and who goes is not told to the others.

WHAT IT ANSWERS. Only in its topic of help: when a team plays (fbi.customer.bot_teams) and the page's own answers. What is of an account (its picks, its membership, a
payment) goes to the private chat:
``answer`` returns an ``Ask`` and fbi.api.bot answers it there.

Nothing here calls Telegram: ``answer`` takes one update and returns what to say and to do.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb

from fbi.customer import bot_help as help_
from fbi.customer import bot_teams, membership, telegram
from fbi.customer import community_texts as texts
from fbi.customer.bot_say import Do, Key, Say, b, e
from fbi.customer.bot_texts import words
from fbi.messaging.clock import Locale

RIGHTS: Final = ("can_manage_topics", "can_delete_messages", "can_restrict_members", "can_invite_users", "can_pin_messages", "can_change_info")
"""What the bot needs as an administrator: the topics, taking a message out, taking a person out, the door, the pinned rules and the group's description."""
WAITS: Final = timedelta(days=30)
"""How long a request of somebody without an account is kept."""
START: Final = "grupo"
"""``t.me/<bot>?start=grupo``: the page's way to the group for who is not in it."""
State = Literal["asked", "in", "out", "banned"]
Update = Mapping[str, Any]


@dataclass(frozen=True, slots=True)
class Ask:
    """What somebody asked in the group that is theirs alone: the bot answers it in their private chat."""

    chat_id: int
    text: str


@dataclass(frozen=True, slots=True)
class Group:
    chat_id: int
    invite_link: str | None
    topics: Mapping[str, int]
    rules_id: int | None
    ready_at: datetime | None
    """When it was prepared: until then it is offered to nobody."""
    tried_at: datetime | None
    missing: tuple[str, ...]
    """What Telegram says is not there yet, as the owner was told."""
    told: bool
    """The owner knows it is ready."""

    @property
    def inner(self) -> str:
        """The group's number as an address of Telegram writes it."""
        return str(self.chat_id).removeprefix("-100").removeprefix("-")

    @property
    def url(self) -> str:
        """The way in for who is already a member: the message with the rules."""
        return f"https://t.me/c/{self.inner}/{self.topics['news']}/{self.rules_id}" if self.rules_id is not None else f"https://t.me/c/{self.inner}/1"


# ── the group ─────────────────────────────────────────────────────────────────────────

def group(conn: psycopg.Connection[Any]) -> Group | None:
    row = conn.execute("SELECT chat_id, invite_link, topics, rules_id, ready_at, tried_at, missing, told FROM customer.telegram_group").fetchone()
    if row is None:
        return None
    return Group(int(row[0]), row[1], {str(k): int(v) for k, v in row[2].items()}, None if row[3] is None else int(row[3]), row[4], row[5], tuple(row[6]), bool(row[7]))


def open_group(conn: psycopg.Connection[Any]) -> Group | None:
    """The group once it can be offered: prepared, and with a bot to look after it."""
    found = group(conn) if telegram.token() is not None else None
    return found if found is not None and found.ready_at is not None and found.invite_link is not None else None


def _new_group(conn: psycopg.Connection[Any], chat_id: int, *, at: datetime, tried_at: datetime | None) -> None:
    """The group the owner made; one that was never ready gives it its place. The same one, with other permissions, is looked at again: what was made in it stays."""
    before = group(conn)
    if before is not None and before.chat_id == chat_id:
        conn.execute("UPDATE customer.telegram_group SET ready_at = NULL, tried_at = %s WHERE chat_id = %s", (tried_at, chat_id))
        return
    _forget_group(conn)
    conn.execute("INSERT INTO customer.telegram_group (chat_id, added_at, tried_at) VALUES (%s, %s, %s)", (chat_id, at, tried_at))


def _forget_group(conn: psycopg.Connection[Any]) -> None:
    conn.execute("DELETE FROM customer.telegram_group")
    conn.execute("DELETE FROM customer.telegram_group_members")


def look_again(conn: psycopg.Connection[Any]) -> None:
    """The owner says that what was missing is there: the messenger prepares the group on its next turn."""
    conn.execute("UPDATE customer.telegram_group SET tried_at = NULL, missing = '{}' WHERE ready_at IS NULL")


def prepared(conn: psycopg.Connection[Any], chat_id: int, *, topics: Mapping[str, int] | None = None, invite_link: str | None = None, rules_id: int | None = None,
             missing: Sequence[str] | None = None, ready_at: datetime | None = None, tried_at: datetime | None = None, told: bool | None = None) -> None:
    """What the messenger has done so far: each step is kept as it is done, so that trying again never makes a topic twice."""
    conn.execute("""
        UPDATE customer.telegram_group
           SET topics = COALESCE(%s, topics), invite_link = COALESCE(%s, invite_link), rules_id = COALESCE(%s, rules_id), missing = COALESCE(%s, missing),
               ready_at = COALESCE(%s, ready_at), tried_at = COALESCE(%s, tried_at), told = COALESCE(%s, told)
         WHERE chat_id = %s
    """, (None if topics is None else Jsonb(dict(topics)), invite_link, rules_id, None if missing is None else list(missing), ready_at, tried_at, told, chat_id))


# ── who may be in it ──────────────────────────────────────────────────────────────────

def may_be_in(m: membership.Membership) -> bool:
    """An active membership, its three days of grace included; not a trial. The owner's account never ends."""
    return m.state == "exempt" or (m.state in ("active", "renewed", "expiring", "grace") and m.kind != "trial")


def _allowed(conn: psycopg.Connection[Any], r: telegram.Reader, at: datetime) -> bool:
    return not is_put_out(conn, r.user_id) and may_be_in(membership.of(conn, r.user_id, email=r.email, super_admin=r.super_admin, at=at))


def is_put_out(conn: psycopg.Connection[Any], user_id: int) -> bool:
    return conn.execute("SELECT 1 FROM customer.telegram_group_put_out WHERE user_id = %s", (user_id,)).fetchone() is not None


def put_out(conn: psycopg.Connection[Any], user_id: int, chat_id: int, *, at: datetime) -> None:
    """The owner put this chat out: its account stays out with any other."""
    conn.execute("INSERT INTO customer.telegram_group_put_out (user_id, chat_id, since) VALUES (%s, %s, %s) ON CONFLICT (user_id) DO UPDATE SET chat_id = EXCLUDED.chat_id",
                 (user_id, chat_id, at))


def _let_back(conn: psycopg.Connection[Any], chat_id: int, r: telegram.Reader | None) -> None:
    """The owner let this chat back, or added it himself: whose account it was when he put it out, and whose it is now."""
    conn.execute("DELETE FROM customer.telegram_group_put_out WHERE chat_id = %s OR user_id = %s", (chat_id, None if r is None else r.user_id))


def let_back(conn: psycopg.Connection[Any], user_id: int, *, at: datetime) -> int | None:
    """The owner lets an account back: the chat Telegram still keeps out, for whoever holds the key to lift it there too. None: it was not out."""
    row = conn.execute("DELETE FROM customer.telegram_group_put_out WHERE user_id = %s RETURNING chat_id", (user_id,)).fetchone()
    if row is None:
        return None
    mark(conn, int(row[0]), None, at=at)
    return int(row[0])


def state_of(conn: psycopg.Connection[Any], chat_id: int) -> State | None:
    row = conn.execute("SELECT state FROM customer.telegram_group_members WHERE chat_id = %s", (chat_id,)).fetchone()
    return row[0] if row else None


def mark(conn: psycopg.Connection[Any], chat_id: int, state: State | None, *, at: datetime) -> None:
    """Where a person is with the group; None forgets them."""
    if state is None:
        conn.execute("DELETE FROM customer.telegram_group_members WHERE chat_id = %s", (chat_id,))
        return
    conn.execute("INSERT INTO customer.telegram_group_members (chat_id, state, since) VALUES (%s, %s, %s) "
                 "ON CONFLICT (chat_id) DO UPDATE SET state = EXCLUDED.state, since = EXCLUDED.since", (chat_id, state, at))


@dataclass(frozen=True, slots=True)
class Place:
    """What the group is for a reader: already in it (``in``), free to enter (``open``), for later (``members_only``) or closed: the owner put them out (``put_out``)."""

    state: Literal["in", "open", "members_only", "put_out"]
    url: str | None


def place_of(conn: psycopg.Connection[Any], user_id: int, *, email: str, super_admin: bool, at: datetime) -> Place | None:
    """None while there is no group to offer."""
    g = open_group(conn)
    if g is None:
        return None
    if super_admin:
        return Place("in", g.url)
    row = conn.execute("SELECT m.state FROM customer.telegram_links l JOIN customer.telegram_group_members m ON m.chat_id = l.chat_id WHERE l.user_id = %s",
                       (user_id,)).fetchone()
    if row is not None and row[0] == "in":
        return Place("in", g.url)
    if (row is not None and row[0] == "banned") or is_put_out(conn, user_id):
        return Place("put_out", None)
    if not may_be_in(membership.of(conn, user_id, email=email, super_admin=super_admin, at=at)):
        return Place("members_only", None)
    return Place("open", g.invite_link)


# ── what arrives ──────────────────────────────────────────────────────────────────────

def _map(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _id(value: object) -> int | None:
    found = _map(value).get("id")
    return found if isinstance(found, int) and not isinstance(found, bool) else None


MESSAGES: Final = ("message", "edited_message")


def _of(update: Update) -> tuple[str, Mapping[str, Any]]:
    """What an update is, and its body."""
    for name in ("my_chat_member", "chat_member", "chat_join_request", *MESSAGES):
        if isinstance(update.get(name), Mapping):
            return name, update[name]
    return "", {}


def is_of_a_group(update: Update) -> bool:
    """Whether an update is of a group and not of a private chat: this module's, and not the conversation's."""
    return _map(_of(update)[1].get("chat")).get("type") in ("group", "supergroup")


def answer(conn: psycopg.Connection[Any], update: Update, *, at: datetime) -> list[Say | Do | Ask]:
    name, body = _of(update)
    if name == "my_chat_member":
        return _the_bot(conn, body, at)
    g = group(conn)
    chat_id = _id(body.get("chat"))
    moved = body.get("migrate_to_chat_id")
    if g is not None and g.chat_id == chat_id and isinstance(moved, int):
        # turning on the topics made another chat of it: the same group, with another number
        conn.execute("UPDATE customer.telegram_group SET chat_id = %s, tried_at = NULL WHERE chat_id = %s", (moved, chat_id))
        return []
    if g is None or g.chat_id != chat_id:
        return []
    if name == "chat_join_request":
        return _wants_in(conn, g, body, at)
    if name == "chat_member":
        return _somebody(conn, g, body, at)
    return _message(conn, g, body, at, edited=name == "edited_message")


def _the_bot(conn: psycopg.Connection[Any], change: Mapping[str, Any], at: datetime) -> list[Say | Do | Ask]:
    """The bot was put in a group, made its administrator or taken out."""
    chat_id, who, status = _id(change.get("chat")), _id(change.get("from")), _map(change.get("new_chat_member")).get("status")
    if chat_id is None:
        return []
    g, owner = group(conn), telegram.owner_chat(conn)
    mine = g is not None and g.chat_id == chat_id
    if status in ("left", "kicked"):
        if not mine:
            return []
        _forget_group(conn)
        return [] if owner is None else [Say(owner, e(words(_locale(conn, owner))["g_gone"]))]
    if not mine and (owner is None or who != owner):
        return [Say(chat_id, e(texts.FOREIGN)), Do("leaveChat", {"chat_id": chat_id})]
    if g is not None and not mine and g.ready_at is not None:
        # a second group, by mistake or to try it: the one there is, with everybody in it, is not lost for that
        return [Do("leaveChat", {"chat_id": chat_id}), *([Say(owner, e(words(_locale(conn, owner))["g_only_one"]))] if owner is not None else [])]
    # added first and made an administrator afterwards: what is missing is not said before he has had the time to do it
    _new_group(conn, chat_id, at=at, tried_at=None if status == "administrator" else at)
    return []


def _locale(conn: psycopg.Connection[Any], chat_id: int, code: object = None) -> Locale:
    """The language of a person's private chat: their account's or, without one, what Telegram says."""
    r = telegram.reader_of(conn, chat_id)
    if r is not None:
        return "en" if r.language == "en" else "es"
    return "en" if isinstance(code, str) and not code.lower().startswith("es") else "es"


def _wants_in(conn: psycopg.Connection[Any], g: Group, request: Mapping[str, Any], at: datetime) -> list[Say | Do | Ask]:
    """Somebody asked to join: in, if they may; if not, what is missing, in private - Telegram lets the bot write to them for a few minutes."""
    who = _map(request.get("from"))
    person, private = _id(who), request.get("user_chat_id")
    if person is None or not isinstance(private, int):
        return []
    r = telegram.reader_of(conn, person)
    t = words(_locale(conn, person, who.get("language_code")))
    banned = state_of(conn, person) == "banned"
    if banned and r is not None:
        put_out(conn, r.user_id, person, at=at)  # he put out a chat that was nobody's then
    if banned or (r is not None and is_put_out(conn, r.user_id)):
        return [stays_out(g, person), no_way_in(private, t)]
    mark(conn, person, "asked", at=at)
    if r is None:
        name = str(who.get("first_name") or "").split(" ")[0]
        said = t["g_visitor"].replace(", {name}", f", {name}" if name else "")
        return [Say(private, e(said), [[Key(t["k_link"], page="/help#telegram", main=True)]])]
    if not _allowed(conn, r, at):
        return [Say(private, e(t["g_need"]), [[Key(t["k_renew"], page="/profile#membership", main=True)]])]
    return [lets_in(g, person, words("en" if r.language == "en" else "es"))]


def stays_out(g: Group, person: int) -> Do:
    return Do("declineChatJoinRequest", {"chat_id": g.chat_id, "user_id": person})


def no_way_in(chat_id: int, t: Mapping[str, str]) -> Say:
    """What whoever the owner put out is told, with the way to write to him."""
    return Say(chat_id, e(t["g_banned"]), [[Key(t["k_person"], data="w")]])


def lacks(t: Mapping[str, str], missing: Sequence[str]) -> str:
    """What the owner has to turn on in Telegram for the group to work."""
    if "topics" in missing:
        return e(t["g_no_topics"])
    return e(t["g_no_rights"].format(what=", ".join(t[f"r_{name}"] for name in missing)))


def lets_in(g: Group, person: int, t: Mapping[str, str], *, otherwise: Say | None = None) -> Do:
    """The door opens, and whoever was waiting is told. That they are in is written when Telegram says so (``_somebody``)."""
    return Do("approveChatJoinRequest", {"chat_id": g.chat_id, "user_id": person}, then=Say(person, e(t["g_inside"]), [[Key(t["k_g_go"], link=g.url)]]), otherwise=otherwise)


IN: Final = frozenset({"member", "administrator", "creator"})


def is_in(member: Mapping[str, Any]) -> bool:
    """Whether somebody is in the group, as Telegram describes a member."""
    return member.get("status") in IN or (member.get("status") == "restricted" and member.get("is_member") is True)


def _somebody(conn: psycopg.Connection[Any], g: Group, change: Mapping[str, Any], at: datetime) -> list[Say | Do | Ask]:
    """Somebody came, left or was put out."""
    before, after = _map(change.get("old_chat_member")), _map(change.get("new_chat_member"))
    who = _map(after.get("user"))
    person, by = _id(who), _id(change.get("from"))
    if person is None or who.get("is_bot") is True or person == telegram.owner_chat(conn):
        return []
    was, r = state_of(conn, person), telegram.reader_of(conn, person)
    if is_in(after) and not is_in(before):
        by_hand = by is not None and by != person and by != telegram.bot_id()
        if by_hand:  # the owner added them, or let them in himself: his guest
            mark(conn, person, None, at=at)
            _let_back(conn, person, r)
            return []
        out = r is not None and is_put_out(conn, r.user_id)
        if not out and (was == "asked" or (r is not None and _allowed(conn, r, at))):
            mark(conn, person, "in", at=at)
            return []
        # by a link that does not ask: the rule is the same for everybody
        t = words("en" if r is not None and r.language == "en" else "es")
        need = None if r is None else no_way_in(person, t) if out else Say(person, e(t["g_need"]), [[Key(t["k_renew"], page="/profile#membership", main=True)]])
        return [Do("unbanChatMember", {"chat_id": g.chat_id, "user_id": person}, then=need)]
    if not is_in(after):
        if after.get("status") == "kicked":
            mark(conn, person, "banned", at=at)
            if r is not None:
                put_out(conn, r.user_id, person, at=at)
        elif before.get("status") == "kicked":
            mark(conn, person, None, at=at)
            _let_back(conn, person, None)
        elif was == "in":
            mark(conn, person, None, at=at)
    return []


# ── what is written in it ─────────────────────────────────────────────────────────────

def _ours() -> tuple[str, ...]:
    own = urlsplit(os.environ.get("FBI_WEB_BASE_URL", "")).hostname
    return ("predigolai.com", *([own] if own else []))


MISREAD: Final = re.compile(r"[\\\x00-\x20\x7f]")
"""What a browser reads in an address in another way than Python: «https://evil.example\\@predigolai.com» opens evil.example (SEG-043)."""


def _elsewhere(address: str) -> bool:
    """Whether a link leads out of PrediGol. One that cannot be read, or that may be read in two ways, does."""
    if MISREAD.search(address):
        return True
    try:
        host = (urlsplit(address if "://" in address else f"https://{address}").hostname or "").lower().rstrip(".")
    except ValueError:
        return True
    return not any(host == own or host.endswith(f".{own}") for own in _ours())


def _piece(text: str, entity: Mapping[str, Any]) -> str:
    """The part of a message an entity marks: Telegram measures it in units of UTF-16."""
    raw, start, length = text.encode("utf-16-le"), entity.get("offset"), entity.get("length")
    if not isinstance(start, int) or not isinstance(length, int):
        return ""
    return raw[2 * start:2 * (start + length)].decode("utf-16-le", errors="ignore")


def promotes(message: Mapping[str, Any]) -> bool:
    """Whether a message brings what the rules leave out: a link that is not PrediGol's, a phone number, an e-mail, a contact or something of a channel."""
    if "contact" in message or _map(message.get("forward_origin")).get("type") == "channel":
        return True
    if "reply_markup" in message or _map(_map(message.get("story")).get("chat")).get("type") == "channel":
        return True  # a person's message has no buttons: these come from another bot, with their links in them
    for words_, marks in (("text", "entities"), ("caption", "caption_entities")):
        text = message.get(words_)
        for entity in message.get(marks) or ():
            kind = _map(entity).get("type")
            if kind in ("phone_number", "email"):
                return True
            if kind == "text_link" and _elsewhere(str(entity.get("url") or "")):
                return True
            if kind == "url" and _elsewhere(_piece(str(text or ""), entity)):
                return True
    return False


SERVICE: Final = ("new_chat_members", "left_chat_member", "pinned_message")
"""Telegram's own lines that are taken out. Those of a topic (made, renamed, closed) cannot be."""
REPORT: Final = re.compile(r"^/reportar(?:@\w+)?(?:\s|$)", re.IGNORECASE)


def who_reports(update: Update) -> int | None:
    """Who tells of a message with «/reportar», if this is one: how often one person may is the API's to say (fbi.api.routers.telegram_bot)."""
    name, body = _of(update)
    text = body.get("text")
    return _id(body.get("from")) if name == "message" and is_of_a_group(update) and isinstance(text, str) and REPORT.match(text) else None


def _answered(message: Mapping[str, Any]) -> Mapping[str, Any]:
    """The message this one replies to. In a topic every message «replies» to the line that made it: that one is not an answer."""
    quoted = _map(message.get("reply_to_message"))
    return {} if "forum_topic_created" in quoted else quoted


def _message(conn: psycopg.Connection[Any], g: Group, message: Mapping[str, Any], at: datetime, *, edited: bool) -> list[Say | Do | Ask]:
    number, who = message.get("message_id"), _map(message.get("from"))
    if not isinstance(number, int):
        return []
    out = Do("deleteMessage", {"chat_id": g.chat_id, "message_id": number})
    if any(name in message for name in SERVICE):
        return [out]
    person, as_chat, owner = _id(who), _map(message.get("sender_chat")), telegram.owner_chat(conn)
    if message.get("is_automatic_forward") is True or as_chat.get("id") == g.chat_id or (person is not None and person == owner):
        return []  # the owner's, or an administrator's who writes as the group
    if as_chat:  # a channel that speaks as if it were a person
        return [out]
    if person is None or who.get("is_bot") is True:
        return []
    t = words(_locale(conn, person, who.get("language_code")))
    if promotes(message):
        return [Do("deleteMessage", out.params, then=Say(person, e(t["g_taken_out"])))]
    text = message.get("text")
    if edited or not isinstance(text, str) or not text.strip():
        return []
    if REPORT.match(text):
        return [out, *_report(conn, g, message, person, who, t, owner)]
    thread = g.topics.get("help")
    if thread is not None and message.get("message_thread_id") == thread and not text.startswith("/"):
        return _question(conn, g, message, person, thread, text.strip(), at)
    return []


def _report(conn: psycopg.Connection[Any], g: Group, message: Mapping[str, Any], person: int, who: Mapping[str, Any], t: Mapping[str, str],
            owner: int | None) -> list[Say | Do | Ask]:
    """«/reportar» as an answer to a message: the owner gets the way to it, and whoever told is thanked in private."""
    quoted = _answered(message)
    about = quoted.get("message_id")
    if not isinstance(about, int):
        return [Say(person, e(t["g_how_to_tell"]))]
    if owner is None:
        return []
    said = words(_locale(conn, owner))
    thread = message.get("message_thread_id")
    where = f"https://t.me/c/{g.inner}/{thread}/{about}" if isinstance(thread, int) else f"https://t.me/c/{g.inner}/{about}"
    author = str(_map(quoted.get("from")).get("first_name") or "—")
    told = said["g_report"].format(who=str(who.get("first_name") or "—"), author=author)
    name = conn.execute("SELECT display_name FROM auth.users WHERE role = 'SUPER_ADMIN' AND status = 'active' ORDER BY id LIMIT 1").fetchone()
    return [Say(owner, e(told), [[Key(said["k_g_see"], link=where)]]),
            Say(person, e(t["g_told"].format(owner=str(name[0]).split()[0] if name else "PrediGol")))]


OF_AN_ACCOUNT: Final = re.compile(
    r"\b(mi|mis|my)\b.*\b(cuenta|membresia|suscripcion|prueba|pagos?|picks?|parlays?|partidos|equipos|contrasena|clave|codigo|correo|acceso|"
    r"account|membership|trial|payments?|matches|teams|password|code|email)\b|\b(pague|transferi|consigne|renove|i paid|i renewed)\b|\bme (cobraron|suspendieron|bloquearon)\b")
"""What is somebody's own and is not talked about in front of the others."""
GENERAL_ANSWER: Final = {"nopicks": "faq:no_pick", "pay": "faq:renew"}
"""What the page settles step by step and here has one answer that serves everybody. Not being able to sign in does not: it is seen in private."""
A_QUESTION: Final = re.compile(
    r"\?|\b(como|cuando|donde|cual|cuanto|por ?que|que (es|son|significa|hago)|alguien sabe|ayuda|necesito|quiero|quisiera|how|when|where|which|why|what|help|i need)\b|"
    r"\b(no|ya no) (me|puedo|se|logro|deja|funciona|aparecen?|salen?|cargan?|llegan?|veo|encuentro)\b")
"""What asks for something. The rest of what is written there is people talking."""


ZONE: Final = "America/Bogota"
"""The hour of the group: everybody reads the same one."""


def _plays(conn: psycopg.Connection[Any], q: bot_teams.Question, at: datetime) -> tuple[str, Sequence[Sequence[Key]]] | None:
    """When a team plays, for everybody to read; None when nobody is called so."""
    found, rival = bot_teams.about(conn, q, user_id=None, zone=ZONE, at=at)
    if not found:
        return None
    t = words("es")
    card = bot_teams.card(conn, found[0], t, locale="es", zone=ZoneInfo(ZONE), zone_name=ZONE, form="12h", at=at, q=q, rival=rival)
    see = [[Key(t["k_see_match"], page=f"/matches/{card.match_id}")]] if card.match_id is not None else []
    return "\n".join([b(card.title), *(e(line) for line in card.lines)]), see


def _question(conn: psycopg.Connection[Any], g: Group, message: Mapping[str, Any], person: int, thread: int, text: str, at: datetime) -> list[Say | Do | Ask]:
    """A question in the topic of help. One person answering another is a conversation: the bot keeps out of it, unless somebody may hurt themselves."""
    asked = text[:300]
    hurt = help_.hurt(asked, "es")
    quoted = _answered(message)
    if quoted and _map(quoted.get("from")).get("is_bot") is not True and (hurt is None or hurt.kind != "crisis"):
        return []
    bot, plain = telegram.bot(conn), help_.fold(text)
    chat = [[Key(texts.K_PRIVATE, link=f"https://t.me/{bot}")]] if bot else []

    def reply(html: str, keys: Sequence[Sequence[Key]] = ()) -> Say:
        return Say(g.chat_id, html, keys, thread=thread, reply_to=int(message["message_id"]), quiet=True)

    if hurt is not None and hurt.kind == "crisis":
        return [reply(e(help_.crisis("es")), [[Key(words("es")["k_responsible"], page="/legal/responsible-gaming")], *chat])]
    about = None if hurt else bot_teams.asked(asked)
    said = None if about is None else _plays(conn, about, at)
    if said is not None:
        return [reply(*said)]
    found = hurt or help_.ask(asked, "es", reach=texts.REACH)
    if found.kind in ("greeting", "menu", "thanks", "bye"):
        return []
    if found.kind == "blocked":
        return [reply(e(help_.blocked("es")))]
    general = help_.answer("es", GENERAL_ANSWER.get(found.flow or "", ""))
    if ((found.kind == "flow" and general is None) or OF_AN_ACCOUNT.search(plain)) and telegram.reader_of(conn, person) is not None:
        return [Ask(person, text), reply(e(texts.IN_PRIVATE), chat)]
    if hurt is None and A_QUESTION.search(plain) is None:
        return []
    a = general or next(iter(found.answers), None)
    if a is not None:
        return [reply(f"{b(a.title)}\n{e(a.text.replace('{reach}', texts.REACH))}", [[Key(a.open or words("es")["k_page"], page=a.page)]])]
    return [reply(e(texts.NOT_FOUND), chat)]
