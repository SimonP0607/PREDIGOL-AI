"""PrediGol's group in Telegram (UX-538), through the bot's webhook, the messenger's jobs and a real database, with a Telegram made of memory.

* The owner makes it with one button; the messenger prepares it - the topics, the permissions, the link that asks to join, the rules pinned - and tells him what is missing.
  Trying again makes nothing twice. A bot put in another group leaves it.
* Only who has an active membership is in it: the door opens, waits or says what is missing; whoever's membership ended is taken out by day and told, and told again when it
  is back. The owner's guests are his. Unlinking the account leaves the group.
* What the rules leave out is taken out and explained in private; the lines «X joined» and «X was removed» never stay.
* The bot answers in the topic of help, with the page's answers; what is of an account goes to the private chat.
* Each day: the matches, a vote that closes when its match begins, the challenge, how many arrived and what is new; once each, without a sound, and never a pick or a price.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psycopg
import pytest

from fbi.api.routers import announcements as announcements_api
from fbi.api.routers import telegram_bot
from fbi.core.clock import FrozenClock, set_clock
from fbi.customer import community, membership, privacy, telegram, updates
from fbi.customer import community_texts as texts
from fbi.messaging import community as jobs
from tests.integration import as_the_messenger
from tests.integration.conftest import XDIST_WORKER
from tests.integration.helpers import forget_memberships, scalar
from tests.integration.test_picks_notice_ux521 import World
from tests.integration.test_telegram_readers_ux537 import (  # noqa: F401  (the bot's fixtures and its Telegram)
    ANOTHER,
    AT,
    LAURA,
    NOBODY,
    OWNER,
    READER,
    SIMON,
    FakeTelegram,
    client,
    database,
    keys,
    link,
    one,
    picks,
    pressed,
    tg,
    told,
    uid,
    wrote,
)

pytestmark = pytest.mark.integration

GROUP = -1001234567890
INNER = "1234567890"
BOT = 7654321
LINK = "https://t.me/+AbCdEf123456"
MORNING = datetime(2026, 11, 7, 13, 40, tzinfo=UTC)
"""Saturday, 8:40 in Bogotá."""


def _as(job: Callable[..., Any]) -> Callable[..., Any]:
    return as_the_messenger.as_the_messenger(job) if XDIST_WORKER else job


tick, cycle = _as(jobs.tick), _as(jobs.cycle)


class FakeGroup(FakeTelegram):
    """A group of Telegram: what it has, and who is in it."""

    def __init__(self) -> None:
        super().__init__()
        self.forum, self.rights = True, set(community.RIGHTS)
        self.fails: dict[str, int] = {}
        self.number = 100
        self.inside: set[int] = set()
        self.votes = (3, 1, 6)
        self.anybody_adds = True
        """As a group is born: its members may add people."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        method, body = request.url.path.rsplit("/", 1)[-1], json.loads(request.content or b"{}")
        status = self.fails.get(method, 0) or (self.refuses.get(body.get("chat_id", 0), 0) if method == "sendMessage" else 0)
        self.calls.append((method, body))
        if status:
            return httpx.Response(status, json={"ok": False, "error_code": status, "description": "refused"})
        self.number += 1
        result: Any = True
        if method == "getMe":
            result = {"username": "PrediGolBot"}
        elif method == "getChat":
            result = {"id": GROUP, "type": "supergroup", "permissions": {"can_send_messages": True, "can_invite_users": self.anybody_adds}, **({"is_forum": True} if self.forum else {})}
        elif method == "setChatPermissions":
            self.anybody_adds = body["permissions"]["can_invite_users"]
        elif method == "getChatMember" and body["user_id"] == BOT:
            result = {"status": "administrator", **{name: name in self.rights for name in community.RIGHTS}}
        elif method == "getChatMember":
            result = {"status": "member" if body["user_id"] in self.inside else "left"}
        elif method == "getForumTopicIconStickers":
            result = [{"emoji": "📣", "custom_emoji_id": "i-news"}, {"emoji": "⚽️", "custom_emoji_id": "i-ball"}]
        elif method == "createForumTopic":
            result = {"message_thread_id": self.number, "name": body["name"]}
        elif method == "createChatInviteLink":
            result = {"invite_link": LINK, "creates_join_request": True}
        elif method in ("sendMessage", "sendPoll"):
            result = {"message_id": self.number}
        elif method == "stopPoll":
            result = {"options": [{"text": "x", "voter_count": n} for n in self.votes]}
        return httpx.Response(200, json={"ok": True, "result": result})

    def did(self, *methods: str) -> list[dict[str, Any]]:
        """The calls of these methods since the last look, in their order."""
        mine = [b for m, b in self.calls if m in methods]
        self.calls = [(m, b) for m, b in self.calls if m not in methods]
        return mine


@pytest.fixture()
def group(tg: FakeTelegram, database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeGroup]:  # noqa: F811
    """Telegram with a group to be made, the owner's account linked and nobody in it."""
    fake = FakeGroup()
    monkeypatch.setattr(telegram_bot, "TRANSPORT", httpx.MockTransport(fake))
    monkeypatch.setattr(announcements_api, "TELEGRAM_TRANSPORT", httpx.MockTransport(fake))
    with psycopg.connect(database, autocommit=True) as conn:
        for table in ("telegram_group_posts", "telegram_group_members", "telegram_group_put_out", "telegram_group"):
            conn.execute(f"DELETE FROM customer.{table}")
        forget_memberships(conn)
    link(fake, OWNER, SIMON)
    yield fake
    with psycopg.connect(database, autocommit=True) as conn:
        for table in ("telegram_group_posts", "telegram_group_members", "telegram_group_put_out", "telegram_group"):
            conn.execute(f"DELETE FROM customer.{table}")
        forget_memberships(conn)


def run(database: str, fake: FakeGroup, job: Callable[..., Any], at: datetime) -> Any:  # noqa: F811
    """A turn of the messenger."""
    with psycopg.connect(database) as conn:
        done = job(conn, at=at, transport=httpx.MockTransport(fake))
        conn.commit()
        return done


def put_in(chat: int, by: int, status: str = "administrator", kind: str = "supergroup") -> dict[str, Any]:
    """The bot's own place in a group changes."""
    return {"update_id": 1, "my_chat_member": {"chat": {"id": chat, "type": kind, "title": "PrediGol · Comunidad"}, "from": {"id": by},
                                               "old_chat_member": {"status": "left", "user": {"id": BOT, "is_bot": True}},
                                               "new_chat_member": {"status": status, "user": {"id": BOT, "is_bot": True}}}}


def asks(person: int, name: str = "Andrés Ruiz", language: str = "es") -> dict[str, Any]:
    return {"update_id": 1, "chat_join_request": {"chat": {"id": GROUP, "type": "supergroup"}, "from": {"id": person, "first_name": name, "language_code": language},
                                                  "user_chat_id": person, "date": 1, "invite_link": {"invite_link": LINK}}}


def moves(person: int, before: str, after: str, by: int | None = None) -> dict[str, Any]:
    user = {"id": person, "is_bot": False, "first_name": "Andrés"}
    return {"update_id": 1, "chat_member": {"chat": {"id": GROUP, "type": "supergroup"}, "from": {"id": by or person},
                                            "old_chat_member": {"status": before, "user": user}, "new_chat_member": {"status": after, "user": user}}}


def says(person: int, text: str | None, *, thread: int | None = None, number: int = 900, edited: bool = False, **more: Any) -> dict[str, Any]:
    """A message in the group."""
    message = {"message_id": number, "chat": {"id": GROUP, "type": "supergroup"}, "from": {"id": person, "is_bot": False, "first_name": "Laura", "language_code": "es"}, **more}
    if text is not None:
        message["text"] = text
    if thread is not None:
        message.update(message_thread_id=thread, is_topic_message=True)
    return {"update_id": 1, "edited_message" if edited else "message": message}


def a_link(text: str, url: str) -> dict[str, Any]:
    """The entity of a link as Telegram marks it, in units of UTF-16."""
    start = text.index(url)
    return {"type": "url", "offset": len(text[:start].encode("utf-16-le")) // 2, "length": len(url.encode("utf-16-le")) // 2}


@pytest.fixture()
def ready(group: FakeGroup, database: str) -> FakeGroup:  # noqa: F811
    """The group made by the owner and prepared, the day before."""
    before = AT - timedelta(days=1)
    set_clock(FrozenClock(before))
    assert told(put_in(GROUP, SIMON)) == 204
    run(database, group, tick, before)
    set_clock(FrozenClock(AT))
    group.calls.clear()
    return group


def topics(database: str) -> dict[str, int]:  # noqa: F811
    with psycopg.connect(database) as conn:
        found = community.group(conn)
        assert found is not None
        return dict(found.topics)


def give(database: str, email: str, *, days: int = 30, at: datetime = AT) -> None:  # noqa: F811
    membership.grant_courtesy(uid(database, OWNER), uid(database, email), days=days, reason="prueba", at=at)


def state(database: str, person: int) -> str | None:  # noqa: F811
    with psycopg.connect(database) as conn:
        return community.state_of(conn, person)


# ── the owner makes it ───────────────────────────────────────────────────────────────

def test_the_owner_makes_it_with_a_button_and_the_messenger_prepares_it(group: FakeGroup, database: str) -> None:  # noqa: F811
    assert keys(one(group, wrote(SIMON, "/membresia")))["👥 Crear el grupo"] == "u"
    how = one(group, pressed(SIMON, "u"))
    [[button]] = how["reply_markup"]["keyboard"]
    wanted = button["request_chat"]
    assert button["text"] == "Crear el grupo" and wanted["chat_is_forum"] is True and wanted["chat_is_channel"] is False
    mine, his = wanted["bot_administrator_rights"], wanted["user_administrator_rights"]
    assert {name for name, on in mine.items() if on} == {"can_manage_chat", *community.RIGHTS}, "only what it needs"
    assert all(his[name] for name, on in mine.items() if on), "Telegram asks that the owner's hold the bot's"
    assert mine["can_promote_members"] is False
    going = one(group, wrote(SIMON, None, chat_shared={"request_id": 1, "chat_id": GROUP}))
    assert going["text"].startswith("Perfecto. Lo preparo") and going["reply_markup"] == {"remove_keyboard": True}
    assert told(put_in(GROUP, SIMON)) == 204
    assert keys(one(group, wrote(SIMON, "/membresia")))["👥 El grupo"] == "u"
    group.calls.clear()
    assert run(database, group, tick, AT) == 0
    assert [c["name"] for c in group.did("createForumTopic")] == ["Anuncios", "Partidos de hoy", "El reto del día", "Ayuda"]
    assert group.did("editGeneralForumTopic")[0]["name"] == "Charla"
    [may] = group.did("setChatPermissions")
    assert may["permissions"]["can_send_messages"] and not may["permissions"]["can_invite_users"] and not may["permissions"]["can_send_polls"]
    [door] = group.did("createChatInviteLink")
    assert door["creates_join_request"] is True, "whoever has the link still asks"
    made = topics(database)
    [rules, ready] = group.did("sendMessage")
    assert rules["message_thread_id"] == made["news"] and rules["text"] == texts.RULES and keys(rules) == {"Escribirle al bot": "https://t.me/PrediGolBot"}
    assert len(group.did("pinChatMessage")) == 1
    assert [c["message_thread_id"] for c in group.did("closeForumTopic")] == [made["news"], made["today"]], "where only PrediGol writes"
    assert ready["chat_id"] == SIMON and ready["text"].startswith("El grupo quedó listo ✅") and ready["text"].endswith(LINK)
    run(database, group, tick, AT + timedelta(seconds=15))
    assert not group.did("createForumTopic", "createChatInviteLink", "pinChatMessage"), "once"
    counted = one(group, pressed(SIMON, "u"))
    assert counted["text"] == "Todavía no ha entrado nadie al grupo." and keys(counted)["Ir al grupo"].startswith(f"https://t.me/c/{INNER}/")


def test_what_is_missing_is_told_once_and_nothing_is_made_twice(group: FakeGroup, database: str) -> None:  # noqa: F811
    group.forum = False
    told(put_in(GROUP, SIMON))
    run(database, group, tick, AT)
    [lacks] = group.said(SIMON)
    assert "le faltan los temas" in lacks["text"] and keys(lacks) == {"Ya está": "u1"}
    run(database, group, tick, AT + timedelta(minutes=1))
    assert not group.did("getChat", "getChatMember")[2:], "not every fifteen seconds"
    run(database, group, tick, AT + timedelta(minutes=6))
    assert group.said(SIMON) == [], "said once"
    group.forum, group.rights = True, set(community.RIGHTS) - {"can_pin_messages", "can_manage_topics"}
    assert "Lo reviso" in one(group, pressed(SIMON, "u1"))["text"]
    run(database, group, tick, AT + timedelta(minutes=7))
    [lacks] = group.said(SIMON)
    assert "me falta permiso para: gestionar los temas, anclar mensajes" in lacks["text"]
    assert lacks["text"] == one(group, pressed(SIMON, "u"))["text"]
    group.rights = set(community.RIGHTS)
    told(put_in(GROUP, SIMON))
    group.fails["createChatInviteLink"] = 500
    run(database, group, tick, AT + timedelta(minutes=8))
    assert len(group.did("createForumTopic")) == 4 and group.said(SIMON) == []
    group.fails.clear()
    run(database, group, tick, AT + timedelta(minutes=14))
    assert group.did("createForumTopic") == [], "the topics made before are the ones it has"
    assert group.said(SIMON)[0]["text"].startswith("El grupo quedó listo ✅")
    group.calls.clear()
    told(put_in(GROUP, SIMON))  # another permission changes: it is looked at again, in silence
    run(database, group, tick, AT + timedelta(minutes=15))
    assert group.did("getChat") and not group.did("createForumTopic", "createChatInviteLink", "sendMessage")


def test_it_is_not_ready_while_anybody_may_add_people(group: FakeGroup, database: str) -> None:  # noqa: F811
    """Whoever is added by hand is the owner's guest: with the permissions a group is born with, a member's friend would be one (SEG-043)."""
    group.fails["setChatPermissions"] = 429
    told(put_in(GROUP, SIMON))
    run(database, group, tick, AT)
    with psycopg.connect(database) as conn:
        assert community.open_group(conn) is None, "offered to nobody"
    assert group.said(SIMON) == [] and group.did("createChatInviteLink") == []
    group.fails.clear()
    run(database, group, tick, AT + timedelta(minutes=6))
    assert group.said(SIMON)[0]["text"].startswith("El grupo quedó listo ✅") and len(group.did("createForumTopic")) == 4, "the topics, once"
    # looked at again with nothing to change, which Telegram refuses: it is closed all the same
    group.fails["setChatPermissions"] = 400
    told(put_in(GROUP, SIMON))
    run(database, group, tick, AT + timedelta(minutes=7))
    with psycopg.connect(database) as conn:
        assert community.open_group(conn) is not None


def test_it_leaves_a_group_that_is_not_predigols(group: FakeGroup, database: str) -> None:  # noqa: F811
    assert told(put_in(-100777, NOBODY)) == 204
    [bye] = group.said(-100777)
    assert bye["text"].startswith("Solo trabajo en el grupo de PrediGol") and group.did("leaveChat") == [{"chat_id": -100777}]
    with psycopg.connect(database) as conn:
        assert community.group(conn) is None
    assert told(says(NOBODY, "hola")) == 204 and group.said(GROUP) == [], "nor answers in one"


def test_a_second_group_never_takes_the_place_of_the_one_with_everybody_in_it(ready: FakeGroup, database: str) -> None:  # noqa: F811
    told(put_in(-100888, SIMON))
    assert ready.did("leaveChat") == [{"chat_id": -100888}] and "Ya tienes un grupo de PrediGol" in ready.said(SIMON)[0]["text"]
    with psycopg.connect(database) as conn:
        found = community.group(conn)
    assert found is not None and found.chat_id == GROUP and found.ready_at is not None


def test_turning_on_the_topics_changes_its_number_and_taking_the_bot_out_is_told(group: FakeGroup, database: str) -> None:  # noqa: F811
    told(put_in(-55, SIMON, status="member", kind="group"))
    run(database, group, tick, AT + timedelta(minutes=1))
    assert group.did("getChat") == [], "added first, made administrator afterwards: it is given some minutes"
    told({"update_id": 1, "message": {"message_id": 5, "chat": {"id": -55, "type": "group"}, "from": {"id": SIMON}, "migrate_to_chat_id": GROUP}})
    run(database, group, tick, AT + timedelta(minutes=1))
    assert group.did("getChat")[0] == {"chat_id": GROUP}
    group.calls.clear()
    told(put_in(GROUP, SIMON, status="kicked"))
    assert "Me sacaste del grupo" in group.said(SIMON)[0]["text"]
    with psycopg.connect(database) as conn:
        assert community.group(conn) is None


# ── the door ─────────────────────────────────────────────────────────────────────────

def test_who_has_a_membership_goes_in_and_who_has_not_is_told_what_is_missing(ready: FakeGroup, database: str) -> None:  # noqa: F811
    told(asks(NOBODY))
    [hello] = ready.said(NOBODY)
    assert hello["text"].startswith("¡Hola, Andrés! Pediste entrar al grupo de PrediGol.") and keys(hello) == {"Conectar mi cuenta": "/profile#notifications"}
    assert ready.did("approveChatJoinRequest") == [] and state(database, NOBODY) == "asked"
    told(asks(LAURA))
    ready.said(LAURA)
    link(ready, READER, LAURA)
    assert "👥 El grupo" not in keys(one(ready, pressed(LAURA, "s"))) and ready.did("approveChatJoinRequest") == [], "an account without a membership waits"
    need = one(ready, wrote(LAURA, "/start grupo"))
    assert need["text"].startswith("Todavía no tienes una membresía. El grupo es para quienes tienen la membresía activa.") and keys(need)["Renovar"] == "/profile#membership"
    give(database, READER)
    assert run(database, ready, cycle, AT).came == 1
    assert ready.did("approveChatJoinRequest") == [{"chat_id": GROUP, "user_id": LAURA}], "the membership came: the door opens by itself"
    [inside] = ready.said(LAURA)
    assert inside["text"].startswith("Listo ✅ Ya estás dentro del grupo.") and keys(inside)["Ir al grupo"].startswith(f"https://t.me/c/{INNER}/")
    told(moves(LAURA, "left", "member", by=BOT))
    assert state(database, LAURA) == "in"
    assert one(ready, wrote(LAURA, "/grupo"))["text"] == "Ya estás en el grupo."


def test_who_asked_before_linking_goes_in_when_they_link(ready: FakeGroup, database: str) -> None:  # noqa: F811
    give(database, READER)
    told(asks(LAURA))
    ready.said(LAURA)
    r = client(READER).post("/api/v1/me/telegram/link")
    told(wrote(LAURA, f"/start {r.json()['url'].split('start=')[1]}"))
    [menu, inside] = ready.said(LAURA)
    assert "ya está conectado a tu cuenta" in menu["text"] and "Ya estás dentro" in inside["text"]
    assert keys(one(ready, pressed(LAURA, "s")))["👥 El grupo"] == "u"
    assert ready.did("approveChatJoinRequest") == [{"chat_id": GROUP, "user_id": LAURA}]
    assert "Ya estás dentro" in one(ready, pressed(LAURA, "u"))["text"], "Telegram has not said yet that they are in"
    ready.fails["approveChatJoinRequest"] = 400
    assert keys(one(ready, pressed(LAURA, "u")))["Entrar al grupo"] == LINK, "they took their request back: they may ask again"


def test_with_a_membership_it_is_one_tap(ready: FakeGroup, database: str) -> None:  # noqa: F811
    give(database, READER)
    link(ready, READER, LAURA)
    offer = one(ready, pressed(LAURA, "u"))
    assert "hablar de fútbol" in offer["text"] and keys(offer)["Entrar al grupo"] == LINK
    told(asks(LAURA))
    assert ready.did("approveChatJoinRequest") == [{"chat_id": GROUP, "user_id": LAURA}] and "Ya estás dentro" in ready.said(LAURA)[0]["text"]
    ready.fails["approveChatJoinRequest"] = 500
    told(asks(LAURA))
    assert ready.said(LAURA) == [] and state(database, LAURA) == "asked", "nothing is said that did not happen: the messenger opens it later"


@pytest.mark.parametrize("kind", ["trial", "none", "ended"])
def test_a_trial_or_an_ended_membership_does_not_open_it(ready: FakeGroup, database: str, kind: str) -> None:  # noqa: F811
    link(ready, READER, LAURA)
    with psycopg.connect(database, autocommit=True) as conn:
        if kind == "trial":
            membership.start_trial(conn, uid(database, READER), at=AT, days=20)
    if kind == "ended":
        give(database, READER, days=5, at=AT - timedelta(days=9))
    told(asks(LAURA))
    [need] = ready.said(LAURA)
    assert need["text"] == "El grupo es para quienes tienen la membresía activa. En cuanto la tengas, te abro la puerta." and ready.did("approveChatJoinRequest") == []
    assert client(READER).get("/api/v1/me/telegram").json()["group"] == {"state": "members_only", "url": None}


def test_when_the_membership_ends_they_leave_by_day_and_come_back_with_it(ready: FakeGroup, database: str) -> None:  # noqa: F811
    give(database, READER, days=10)
    link(ready, READER, LAURA)
    told(asks(LAURA))
    told(moves(LAURA, "left", "member", by=BOT))
    ready.calls.clear()
    end = AT + timedelta(days=10)
    assert run(database, ready, cycle, end + timedelta(days=2, hours=23)).went == 0, "its three days of grace"
    night = end + timedelta(days=3, hours=16)  # 2 in the morning in Bogotá
    assert run(database, ready, cycle, night).went == 0 and ready.did("unbanChatMember") == [], "not at night"
    morning = end + timedelta(days=4)
    assert run(database, ready, cycle, morning).went == 1
    assert ready.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": LAURA}], "out of the group and free to come back"
    [bye] = ready.said(LAURA)
    assert bye["text"] == "Tu membresía terminó y saliste del grupo. Cuando la renueves te escribo para que vuelvas." and keys(bye)["Renovar"] == "/profile#membership"
    told(moves(LAURA, "member", "left", by=BOT))
    assert state(database, LAURA) == "out"
    run(database, ready, cycle, morning + timedelta(minutes=5))
    assert ready.said(LAURA) == [], "told once"
    give(database, READER, at=morning + timedelta(hours=1))
    run(database, ready, cycle, morning + timedelta(hours=2))
    [back] = ready.said(LAURA)
    assert "ya puedes volver al grupo" in back["text"] and keys(back)["Volver al grupo"] == LINK and state(database, LAURA) is None


def test_the_owners_guests_and_whom_he_puts_out_are_his(ready: FakeGroup, database: str) -> None:  # noqa: F811
    told(moves(NOBODY, "left", "member", by=SIMON))
    assert state(database, NOBODY) is None and run(database, ready, cycle, AT).went == 0, "he added them"
    told(asks(ANOTHER))
    told(moves(ANOTHER, "left", "member", by=SIMON))
    assert state(database, ANOTHER) is None, "he let them in himself"
    told(moves(777, "left", "member"))
    assert ready.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": 777}], "by another link, without a membership"
    give(database, READER)
    link(ready, READER, LAURA)
    told(moves(LAURA, "left", "member"))
    assert state(database, LAURA) == "in"
    told(moves(LAURA, "member", "kicked", by=SIMON))
    ready.calls.clear()
    told(asks(LAURA))
    assert ready.did("declineChatJoinRequest") == [{"chat_id": GROUP, "user_id": LAURA}] and "Ya no puedes entrar al grupo" in ready.said(LAURA)[0]["text"]
    assert client(READER).get("/api/v1/me/telegram").json()["group"]["state"] == "put_out"
    told(moves(LAURA, "kicked", "left", by=SIMON))
    told(asks(LAURA))
    assert len(ready.did("approveChatJoinRequest")) == 1, "he forgave them"


def test_an_account_that_goes_leaves_the_group_at_any_hour(ready: FakeGroup, database: str) -> None:  # noqa: F811
    give(database, READER)
    link(ready, READER, LAURA)
    told(asks(LAURA))
    told(moves(LAURA, "left", "member", by=BOT))
    ready.calls.clear()
    assert client(READER).delete("/api/v1/me/telegram").status_code == 204
    night = AT + timedelta(hours=16)
    assert run(database, ready, cycle, night).went == 1 and ready.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": LAURA}]
    assert ready.said(LAURA) == [] and state(database, LAURA) is None, "a chat that is nobody's is not written to, and nothing is kept of it"
    told(asks(777))
    assert state(database, 777) == "asked"
    run(database, ready, cycle, AT + timedelta(days=31))
    assert ready.did("declineChatJoinRequest") == [{"chat_id": GROUP, "user_id": 777}] and state(database, 777) is None, "a request of nobody is not kept for ever"


# ── what is written in it ────────────────────────────────────────────────────────────

@pytest.fixture()
def member(ready: FakeGroup, database: str) -> FakeGroup:  # noqa: F811
    give(database, READER)
    link(ready, READER, LAURA)
    told(moves(LAURA, "left", "member"))
    ready.calls.clear()
    return ready


def test_links_phones_and_promotions_are_taken_out_and_explained(member: FakeGroup) -> None:
    said = "🔥🔥 Mira esto: apuestas-seguras.example/gratis"
    for number, update in enumerate([says(LAURA, said, entities=[a_link(said, "apuestas-seguras.example/gratis")]),
                                     says(LAURA, "aquí", entities=[{"type": "text_link", "offset": 0, "length": 4, "url": "https://t.me/otro_grupo"}]),
                                     says(LAURA, "https://predigolai.com.evil.example", entities=[{"type": "url", "offset": 0, "length": 35}]),
                                     says(LAURA, "https://predigolai.com@evil.example", entities=[{"type": "url", "offset": 0, "length": 35}]),
                                     says(LAURA, "aquí", entities=[{"type": "text_link", "offset": 0, "length": 4, "url": "https://evil.example\\@predigolai.com/x"}]),
                                     says(LAURA, "mira", via_bot={"id": 9, "is_bot": True}, reply_markup={"inline_keyboard": [[{"text": "Entra al VIP", "url": "https://evil.example"}]]}),
                                     says(LAURA, None, story={"chat": {"id": -100999, "type": "channel"}, "id": 1}),
                                     says(LAURA, "llámame +57 300 000 0000", entities=[{"type": "phone_number", "offset": 8, "length": 16}]),
                                     says(LAURA, None, contact={"phone_number": "+573000000000"}),
                                     says(LAURA, "picks fijos", forward_origin={"type": "channel", "chat": {"id": -100999}}),
                                     says(LAURA, None, caption="x.example", photo=[{}], caption_entities=[{"type": "url", "offset": 0, "length": 9}]),
                                     says(LAURA, said, entities=[a_link(said, "apuestas-seguras.example/gratis")], edited=True)]):
        assert told(update) == 204
        assert member.did("deleteMessage") == [{"chat_id": GROUP, "message_id": 900}], number
        [why] = member.said(LAURA)
        assert why["text"] == "Quité tu mensaje del grupo: ahí no van enlaces, teléfonos ni promociones. Los enlaces de PrediGol sí."


def test_what_may_stay_stays_and_telegrams_own_lines_do_not(member: FakeGroup) -> None:
    ours = "miren https://predigolai.com/matches y https://www.predigolai.com/reto"
    for update in (says(LAURA, "¡Qué golazo! 3-0 y faltan 20 minutos"), says(LAURA, ours, entities=[a_link(ours, "https://predigolai.com/matches"), a_link(ours, "https://www.predigolai.com/reto")]),
                   says(LAURA, "@andres mira", entities=[{"type": "mention", "offset": 0, "length": 7}]), says(LAURA, None, photo=[{}]),
                   says(SIMON, "https://otro.example", entities=[{"type": "url", "offset": 0, "length": 20}]),
                   says(1087968824, "del grupo", sender_chat={"id": GROUP, "type": "supergroup"}), says(LAURA, None, forum_topic_created={"name": "x"})):
        assert told(update) == 204
    assert member.calls == [], "football, PrediGol's links and what the owner writes"
    for line in ({"new_chat_members": [{"id": LAURA}]}, {"left_chat_member": {"id": LAURA}}, {"pinned_message": {"message_id": 1}}):
        told(says(LAURA, None, **line))
        assert member.did("deleteMessage") == [{"chat_id": GROUP, "message_id": 900}], line
    told(says(136817688, "¡Únete!", sender_chat={"id": -100999, "type": "channel"}))
    assert len(member.did("deleteMessage")) == 1 and member.calls == [], "a channel that speaks as if it were a person has nobody to be told"


def test_a_message_is_reported_to_the_owner(member: FakeGroup) -> None:
    told(says(LAURA, "/reportar@PrediGolBot", thread=7, number=31, reply_to_message={"message_id": 30, "from": {"id": 777, "first_name": "Pepe"}, "text": "insulto"}))
    assert member.did("deleteMessage") == [{"chat_id": GROUP, "message_id": 31}], "nobody sees who told"
    [card], [thanks] = member.said(SIMON), member.said(LAURA)
    assert card["text"] == "⚠️ Laura avisó de un mensaje de Pepe en el grupo." and keys(card) == {"Ver el mensaje": f"https://t.me/c/{INNER}/7/30"}
    assert thanks["text"] == "Gracias por avisar. Ya lo sabe Simón."
    told(says(LAURA, "/reportar", thread=7, reply_to_message={"message_id": 7, "from": {"id": BOT, "is_bot": True}, "forum_topic_created": {"name": "Charla"}}))
    assert "respóndele con /reportar" in member.said(LAURA)[0]["text"] and member.said(SIMON) == []


def test_one_person_does_not_fill_the_owners_phone_with_reports(member: FakeGroup) -> None:
    for number in range(20):
        told(says(LAURA, "/reportar", thread=7, number=100 + number, reply_to_message={"message_id": 30, "from": {"id": 777, "first_name": "Pepe"}}))
    assert len(member.said(SIMON)) == len(member.said(LAURA)) == 3 and len(member.did("deleteMessage")) == 20, "three in ten minutes; none stays in the group"


# ── the topic of help ────────────────────────────────────────────────────────────────

def test_it_answers_in_the_topic_of_help_and_what_is_theirs_in_private(member: FakeGroup, database: str) -> None:  # noqa: F811
    help_ = topics(database)["help"]
    told(says(LAURA, "¿por qué no me llegan los avisos en el iphone?", thread=help_, number=41))
    [found] = member.said(GROUP)
    assert found["message_thread_id"] == help_ and found["reply_parameters"]["message_id"] == 41 and found["disable_notification"] is True
    assert "iPhone" in found["text"] and next(iter(keys(found).values())).startswith("/")
    told(says(LAURA, "¿hasta cuándo va mi membresía?", thread=help_))
    [mine], [there] = member.said(LAURA), member.said(GROUP)
    assert mine["text"].startswith("<b>Tu membresía va hasta el") and there["text"] == "Eso te lo respondo en privado."
    assert keys(there) == {"Abrir el chat": "https://t.me/PrediGolBot"} and "2026" not in there["text"], "nobody else reads it"
    for text, title in (("¿por qué hoy no hay picks?", "no hay picks"), ("¿cómo puedo renovar?", "renuevo")):
        told(says(LAURA, text, thread=help_))
        assert title in member.said(GROUP)[0]["text"] and member.said(LAURA) == [], "one answer serves everybody"
    told(says(LAURA, "no puedo entrar", thread=help_))
    assert member.said(GROUP)[0]["text"] == "Eso te lo respondo en privado." and "¿Qué te pasa?" in member.said(LAURA)[0]["text"]
    told(says(LAURA, "¿qué es el xkcd qwerty?", thread=help_))
    assert member.said(GROUP)[0]["text"].startswith("No encontré eso en la ayuda.")
    told(says(LAURA, "dime a qué apuesto hoy", thread=help_))
    assert "apuesta" in member.said(GROUP)[0]["text"].lower()
    for quiet in (says(LAURA, "hola a todos", thread=help_), says(LAURA, "gracias", thread=help_), says(LAURA, "a mí me pasó igual ayer", thread=help_),
                  says(LAURA, "¿qué es una cuota?"), says(LAURA, "¿qué es una cuota?", thread=topics(database)["challenge"]),
                  says(LAURA, "¿qué es una cuota?", thread=help_, reply_to_message={"message_id": 3, "from": {"id": 777, "is_bot": False}})):
        told(quiet)
    assert member.said(GROUP) == [], "greetings, conversations and the other topics are the people's"


def test_who_is_being_hurt_is_answered_in_the_group_too(member: FakeGroup, database: str) -> None:  # noqa: F811
    help_ = topics(database)["help"]
    told(says(LAURA, "no puedo parar de apostar, cuando juega nacional", thread=help_))  # it asks nothing, and names a team
    assert "Siento que el juego me está haciendo daño" in member.said(GROUP)[0]["text"]
    to_somebody: dict[str, Any] = {"reply_to_message": {"message_id": 3, "from": {"id": 777, "is_bot": False}}}
    for more in ({}, to_somebody):  # said to somebody else, too
        told(says(LAURA, "perdí todo y ya no quiero vivir", thread=help_, **more))
        [now] = member.said(GROUP)
        assert "Llama ahora a la Línea 106" in now["text"] and "123" in now["text"] and now["message_thread_id"] == help_
        assert keys(now) == {"Juego responsable": "/legal/responsible-gaming", "Abrir el chat": "https://t.me/PrediGolBot"} and member.said(LAURA) == []


# ── the day ──────────────────────────────────────────────────────────────────────────

def written(fake: FakeGroup) -> list[dict[str, Any]]:
    return fake.did("sendMessage", "sendPoll")


def test_each_morning_the_matches_a_vote_and_the_challenge_once(ready: FakeGroup, picks: World, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setattr(updates, "catalog", tuple)
    first, second = picks.pick(MORNING + timedelta(hours=8)), picks.pick(MORNING + timedelta(minutes=40))
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE core.competitions SET is_tracked = true WHERE id IN (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (picks.seed.season_id,))
    assert run(database, ready, tick, MORNING - timedelta(minutes=20)) == 0 and written(ready) == [], "not before half past eight"
    assert run(database, ready, tick, MORNING) == 2
    [day, vote] = written(ready)
    made = topics(database)
    assert day["text"] == ("<b>Hoy juegan</b> · sábado 7 · hora de Colombia\n\n9:20\u00a0am  Junior \u2013 Santa Fe\n4:40\u00a0pm  Genk \u2013 Westerlo")
    assert keys(day) == {"Ver los partidos": "/matches"} and day["message_thread_id"] == vote["message_thread_id"] == made["today"]
    assert vote["question"] == "¿Quién gana? Genk \u2013 Westerlo, a las 4:40\u00a0pm", "one that can still be answered"
    assert [o["text"] for o in vote["options"]] == ["Genk", "Empate", "Westerlo"] and vote["is_anonymous"] is True
    assert day["disable_notification"] is vote["disable_notification"] is True
    said = day["text"] + json.dumps(vote)
    assert not [s for s in ("2.30", "2,30", "0.5", "1X2", "Home", "pick") if s in said], "never a pick, a price nor a probability"
    assert run(database, ready, tick, MORNING + timedelta(minutes=5)) == 0 and written(ready) == [], "once"
    # the challenge, if there is one that day
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.daily_challenges")
        conn.execute("INSERT INTO core.players (provider_player_id, name) VALUES (7738001, 'Escondido') ON CONFLICT DO NOTHING")
        who = scalar(conn.execute("SELECT id FROM core.players WHERE provider_player_id = 7738001"))
        conn.execute("INSERT INTO customer.daily_challenges (day, player_id, clues) VALUES ('2026-11-07', %s, '{}')", (who,))
    try:
        run(database, ready, tick, MORNING + timedelta(minutes=40))
        [challenge] = written(ready)
        assert challenge["message_thread_id"] == made["challenge"] and keys(challenge) == {"Jugar": "/reto"} and "Escondido" not in challenge["text"]
    finally:
        with psycopg.connect(database, autocommit=True) as conn:
            conn.execute("DELETE FROM customer.daily_challenges")
            conn.execute("DELETE FROM core.players WHERE provider_player_id = 7738001")
    # the vote closes when its match begins, and the next morning says how it ended
    run(database, ready, tick, MORNING + timedelta(hours=7, minutes=59))
    assert ready.did("stopPoll") == []
    run(database, ready, tick, MORNING + timedelta(hours=8))
    assert len(ready.did("stopPoll")) == 1
    run(database, ready, tick, MORNING + timedelta(hours=8, minutes=1))
    assert ready.did("stopPoll") == []
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = ANY(%s)", ([first, second],))
        conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 0, 2)", (first,))
    picks.pick(MORNING + timedelta(days=1, hours=5))
    run(database, ready, tick, MORNING + timedelta(days=1))
    after = written(ready)[0]["text"]
    assert "<b>La votación de ayer:</b> Genk 0\u20132 Westerlo. Acertó el 60 % de ustedes." in after


@pytest.mark.parametrize(("votes_", "hits"), [((3, 1, 3), "Acertaron 3 de 7."), ((4, 1, 1), "Acertó 1 de 6."), ((4, 1, 0), "Nadie lo vio venir."), ((0, 0, 0), None)])
def test_few_votes_are_said_with_their_number(ready: FakeGroup, picks: World, database: str, votes_: tuple[int, int, int], hits: str | None) -> None:  # noqa: F811
    fixture = picks.pick(AT - timedelta(hours=20))
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fixture,))
        conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away) VALUES (%s, 0, 2)", (fixture,))
        conn.execute("INSERT INTO customer.telegram_group_posts (day, kind, written_at, message_id, fixture_id, closes_at, closed_at, votes) "
                     "VALUES ('2026-11-06', 'vote', %s, 5, %s, %s, %s, %s)", (AT, fixture, AT, AT, list(votes_)))
        said = jobs.yesterdays_vote(conn, jobs.day_of(AT))
    assert said == (None if hits is None else f"<b>La votación de ayer:</b> Genk 0\u20132 Westerlo. {hits}")


def test_a_day_without_matches_says_nothing_and_a_telegram_that_is_down_is_tried_again(ready: FakeGroup, picks: World, database: str) -> None:  # noqa: F811
    assert run(database, ready, tick, MORNING) == 0 and written(ready) == []
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.telegram_group_posts")
        conn.execute("UPDATE core.competitions SET is_tracked = true WHERE id IN (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (picks.seed.season_id,))
    picks.pick(MORNING + timedelta(minutes=30))
    ready.fails["sendMessage"] = 502
    assert run(database, ready, tick, MORNING) == 0
    ready.fails["sendMessage"] = 403
    ready.did("sendMessage")
    assert run(database, ready, tick, MORNING + timedelta(seconds=15)) == 0 and len(written(ready)) == 1, "tried again"
    ready.fails.clear()
    assert run(database, ready, tick, MORNING + timedelta(seconds=30)) == 0 and written(ready) == [], "refused for good: not every fifteen seconds"


def test_one_message_that_cannot_be_made_does_not_stop_the_others(ready: FakeGroup, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    def broken(*_: Any) -> None:
        raise RuntimeError("zzq")

    def news(_: Any, g: community.Group, __: Any) -> jobs.Post:
        return jobs.Post("sendMessage", {"chat_id": g.chat_id, "text": "x"})

    monkeypatch.setattr(jobs, "EACH_DAY", tuple((kind, since, until, {"today": broken, "vote": news}.get(kind, make)) for kind, since, until, make in jobs.EACH_DAY))
    with pytest.raises(RuntimeError):
        run(database, ready, tick, MORNING)
    assert len(written(ready)) == 1, "the vote left all the same"
    assert run(database, ready, tick, MORNING + timedelta(seconds=15)) == 0, "and the ledger has it once, not every fifteen seconds"


def test_one_welcome_for_all_and_what_is_new(ready: FakeGroup, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    evening = AT + timedelta(hours=8, minutes=5)  # 18:05 in Bogotá
    entries = (updates.Update("2026-11-07-segunda", "b", "La segunda <novedad>", "b"), updates.Update("2026-11-07-aviso", "c", "Un aviso", "c", kind="notice"),
               updates.Update("2026-11-06-primera", "a", "La primera", "a"), updates.Update("2026-11-01-vieja", "z", "Vieja", "z"))
    monkeypatch.setattr(updates, "catalog", lambda: entries)
    assert run(database, ready, tick, evening) == 1
    [news] = written(ready)
    assert news["text"] == "<b>Nuevo en PrediGol</b>\n• La primera\n• La segunda &lt;novedad&gt;" and keys(news) == {"Ver qué cambió": "/updates"}
    assert news["message_thread_id"] == topics(database)["news"], "nobody arrived: no welcome"
    with psycopg.connect(database, autocommit=True) as conn:
        for person in (1, 2, 3):
            community.mark(conn, person, "in", at=evening + timedelta(hours=1))
        community.mark(conn, 4, "in", at=evening - timedelta(days=3))
    assert run(database, ready, tick, evening + timedelta(days=1)) == 1
    [welcome] = written(ready)
    assert welcome["text"] == "Hoy llegaron 3 personas al grupo. ¡Bienvenidas! 👋 Cuéntennos de qué equipo son." and "message_thread_id" not in welcome
    monkeypatch.setattr(updates, "catalog", lambda: (updates.Update("2026-11-09-tercera", "d", "La tercera", "d"), *entries))
    run(database, ready, tick, evening + timedelta(days=2))
    assert written(ready)[0]["text"] == "<b>Nuevo en PrediGol</b>\nLa tercera", "only what had not been told"


def test_on_fridays_it_says_who_predigol_is(ready: FakeGroup, picks: World, database: str) -> None:  # noqa: F811
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("UPDATE core.competitions SET is_tracked = true WHERE id IN (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (picks.seed.season_id,))
        friday = MORNING + timedelta(days=6)
        picks.pick(friday + timedelta(hours=5))
        said = jobs.today_message(conn, friday)
        picks.pick(friday - timedelta(days=1) + timedelta(hours=5))
        thursday = jobs.today_message(conn, friday - timedelta(days=1))
    assert said is not None and said.endswith(texts.RESPONSIBLE) and thursday is not None and texts.RESPONSIBLE not in thursday


# ── the page and the account ─────────────────────────────────────────────────────────

def test_the_profile_says_what_the_group_is_for_each_one(ready: FakeGroup, database: str) -> None:  # noqa: F811
    c = client(READER)
    assert c.get("/api/v1/me/telegram").json()["group"] == {"state": "members_only", "url": None}
    give(database, READER)
    assert c.get("/api/v1/me/telegram").json()["group"] == {"state": "open", "url": LINK}
    link(ready, READER, LAURA)
    told(moves(LAURA, "left", "member"))
    inside = c.get("/api/v1/me/telegram").json()["group"]
    assert inside["state"] == "in" and inside["url"].startswith(f"https://t.me/c/{INNER}/")
    assert client(OWNER).get("/api/v1/me/telegram").json()["group"]["state"] == "in"


def test_the_export_tells_it_and_an_anonymised_account_leaves_it(member: FakeGroup, database: str) -> None:  # noqa: F811
    me = uid(database, READER)
    with psycopg.connect(database) as conn:
        [row] = telegram.export_rows(conn, me)
        assert row["group_state"] == "in" and row["group_since"] is not None
        assert "telegram" in json.dumps(privacy.export(conn, me), default=str)
    with psycopg.connect(database, autocommit=True) as conn:
        telegram.forget(conn, me)
    assert run(database, member, cycle, AT).went == 1 and state(database, LAURA) is None


def test_a_communique_of_the_owner_goes_to_its_topic(ready: FakeGroup, database: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.delenv("FBI_TELEGRAM_CHANNEL_ID", raising=False)
    owner, today = client(OWNER), datetime.now(UTC)
    assert owner.get("/api/v1/admin/announcements").json()["telegram_configured"] is True
    made = owner.post("/api/v1/admin/announcements", json={"kind": "general", "title_es": "Hoy a las 8", "title_en": "Tonight at 8", "body_es": "Charla & preguntas.", "body_en": "Live.",
                                                           "starts_at": today.isoformat(), "ends_at": (today + timedelta(days=1)).isoformat(), "to_banner": False, "to_updates": False,
                                                           "to_telegram": True, "to_email": False, "critical": False})
    assert made.status_code == 201, made.text
    seen = owner.post(f"/api/v1/admin/announcements/{made.json()['id']}/preview").json()
    assert seen["destinations"]["telegram"]["configured"] is True
    done = owner.post(f"/api/v1/admin/announcements/{made.json()['id']}/publish", json={"code": seen["code"], "phrase": "PUBLICAR"})
    assert done.json()["telegram"] == "sent"
    [post] = ready.said(GROUP)
    assert post["text"] == "<b>Hoy a las 8</b>\n\nCharla &amp; preguntas." and post["message_thread_id"] == topics(database)["news"] and "disable_notification" not in post
