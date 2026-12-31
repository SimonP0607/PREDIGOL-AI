"""What Security asked for of the readers' bot (UX-564), through its webhook, the messenger's jobs and a real database, with a Telegram made of memory.

* Whoever the owner put out of the group is out with their account: another Telegram does not bring them back, whether they ask before or after linking it, by a link that does
  not ask, or when the messenger looks at who is in. They are told once, with the way to write to him; the page says the same.
* He lets them back in Telegram, by adding them, or with the button that their question brings him. A new password does not; anonymising the account forgets it.
* A question that does not reach his chat with the bot is told by his other one: once, with what came after it, and never one he has there.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.core.clock import FrozenClock, set_clock
from fbi.customer import community, privacy, support, telegram
from fbi.customer import telegram as readers
from fbi.messaging import notices
from fbi.notify.service import Draft
from tests.integration.helpers import scalar
from tests.integration.test_telegram_group_ux538 import (  # noqa: F401  (the group's fixtures)
    BOT,
    GROUP,
    LINK,
    FakeGroup,
    asks,
    cycle,
    give,
    group,
    member,
    moves,
    ready,
    run,
    state,
)
from tests.integration.test_telegram_readers_ux537 import (  # noqa: F401  (the bot's fixtures and its Telegram)
    AT,
    LAURA,
    NOBODY,
    OTHER,
    OWNER,
    READER,
    SIMON,
    FakeTelegram,
    client,
    database,
    keys,
    link,
    one,
    pressed,
    tg,
    told,
    uid,
    wrote,
)

pytestmark = pytest.mark.integration

NEW = 888888
"""The other Telegram of whoever was put out."""
CLOSED = "Ya no puedes entrar al grupo. Si crees que es un error, escríbenos."
PERSON = {"💬 Hablar con una persona": "w"}


@pytest.fixture()
def out(member: FakeGroup, database: str) -> Iterator[FakeGroup]:  # noqa: F811
    """Laura was in the group with her membership and the owner put her out. Then she linked another Telegram to the same account."""
    told(moves(LAURA, "member", "kicked", by=SIMON))
    c = client(READER)
    assert c.get("/api/v1/me/telegram").json()["group"] == {"state": "put_out", "url": None}
    assert c.delete("/api/v1/me/telegram").status_code == 204
    member.calls.clear()
    yield member
    with psycopg.connect(database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.telegram_group_put_out")


def is_out(database: str) -> bool:  # noqa: F811
    with psycopg.connect(database) as conn:
        return community.is_put_out(conn, uid(database, READER))


def refused(fake: FakeGroup, chat: int) -> dict[str, Any]:
    """The door stayed closed, and they were told why."""
    assert fake.did("approveChatJoinRequest") == []
    [message] = fake.said(chat)
    assert message["text"] == CLOSED and keys(message) == PERSON
    return message


# ── the account is what is out ────────────────────────────────────────────────────────

def test_another_telegram_does_not_bring_them_back(out: FakeGroup, database: str) -> None:  # noqa: F811
    menu = link(out, READER, NEW)
    assert "👥 El grupo" not in keys(menu)
    told(asks(NEW))
    assert out.did("declineChatJoinRequest") == [{"chat_id": GROUP, "user_id": NEW}] and state(database, NEW) is None
    refused(out, NEW)
    told(wrote(NEW, "/grupo"))
    refused(out, NEW)
    told(moves(NEW, "left", "member"))
    assert out.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": NEW}], "by a link that does not ask"
    refused(out, NEW)
    assert client(READER).get("/api/v1/me/telegram").json()["group"] == {"state": "put_out", "url": None}
    assert run(database, out, cycle, AT).went == 0 and out.said(NEW) == [], "and it is not said again every five minutes"


def test_nor_asking_before_linking_it(out: FakeGroup, database: str) -> None:  # noqa: F811
    told(asks(NEW))
    assert "conecta tu cuenta y te abro la puerta" in out.said(NEW)[0]["text"] and state(database, NEW) == "asked", "nobody knows yet whose it is"
    assert client(READER).post("/api/v1/me/telegram/link").status_code == 201
    r = client(READER).post("/api/v1/me/telegram/link")
    told(wrote(NEW, f"/start {r.json()['url'].split('start=')[1]}"))
    hello, closed = out.said(NEW)
    assert hello["text"].startswith("<b>¡Hola, Laura!") and closed["text"] == CLOSED and keys(closed) == PERSON
    assert out.did("declineChatJoinRequest") == [{"chat_id": GROUP, "user_id": NEW}] and out.did("approveChatJoinRequest") == [] and state(database, NEW) is None


def test_the_messenger_does_not_open_either_and_takes_out_whoever_is_in(out: FakeGroup, database: str) -> None:  # noqa: F811
    link(out, READER, NEW)
    with psycopg.connect(database) as conn:
        community.mark(conn, NEW, "asked", at=AT)
        conn.commit()
    out.fails["declineChatJoinRequest"] = 500
    run(database, out, cycle, AT)
    assert state(database, NEW) == "asked" and out.said(NEW) == [], "Telegram did not answer: tried again"
    out.fails.clear()
    out.calls.clear()
    assert run(database, out, cycle, AT).came == 0 and out.did("declineChatJoinRequest") == [{"chat_id": GROUP, "user_id": NEW}] and state(database, NEW) is None
    refused(out, NEW)
    # that Telegram was in with another account, and is now this one's
    with psycopg.connect(database) as conn:
        community.mark(conn, NEW, "in", at=AT)
        conn.commit()
    assert run(database, out, cycle, AT).went == 1 and out.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": NEW}] and state(database, NEW) is None
    refused(out, NEW)


def test_a_guest_he_puts_out_takes_it_to_the_account_they_link(ready: FakeGroup, database: str) -> None:  # noqa: F811
    told(moves(LAURA, "left", "member", by=SIMON))
    told(moves(LAURA, "member", "kicked", by=SIMON))
    assert not is_out(database), "nobody's account yet"
    give(database, READER)
    link(ready, READER, LAURA)
    told(asks(LAURA))
    assert is_out(database)
    client(READER).delete("/api/v1/me/telegram")
    link(ready, READER, NEW)
    ready.calls.clear()
    told(asks(NEW))
    refused(ready, NEW)


# ── he lets them back ─────────────────────────────────────────────────────────────────

def test_he_lets_them_back_in_telegram(out: FakeGroup, database: str) -> None:  # noqa: F811
    link(out, READER, NEW)
    told(moves(LAURA, "kicked", "left", by=SIMON))
    assert not is_out(database)
    told(asks(NEW))
    assert out.did("approveChatJoinRequest") == [{"chat_id": GROUP, "user_id": NEW}], "the one he put out was the other chat; the account is the same"


def test_he_adds_them_himself(out: FakeGroup, database: str) -> None:  # noqa: F811
    link(out, READER, NEW)
    told(moves(NEW, "left", "member", by=SIMON))
    assert not is_out(database) and state(database, NEW) is None and run(database, out, cycle, AT).went == 0, "his guest"


def test_he_lets_them_back_with_the_button_of_their_question(out: FakeGroup, database: str) -> None:  # noqa: F811
    me = uid(database, READER)
    link(out, READER, NEW)
    told(wrote(NEW, "¿Por qué me sacaron?", to=one(out, pressed(NEW, "w"))))
    [card], _ = out.said(SIMON), out.said(NEW)
    assert "Está fuera del grupo." in card["text"] and keys(card)["Dejarle volver al grupo"] == f"u2:{me}"
    # it is only his
    assert "¿En qué te ayudo?" in one(out, pressed(NEW, f"u2:{me}"))["text"] and is_out(database)
    # Telegram does not answer: he presses it again
    out.fails["unbanChatMember"] = 500
    again = one(out, pressed(SIMON, f"u2:{me}"))
    assert again["text"] == "Telegram no me contestó. Toca el botón otra vez en un momento." and keys(again) == {"Dejarle volver al grupo": f"u2:{me}"}
    assert out.said(NEW) == []
    out.fails.clear()
    out.calls.clear()
    with psycopg.connect(database) as conn:
        community.put_out(conn, me, LAURA, at=AT)
        conn.commit()
    assert one(out, pressed(SIMON, f"u2:{me}"))["text"] == "Listo ✅ Ya puede volver al grupo."
    assert out.did("unbanChatMember") == [{"chat_id": GROUP, "user_id": LAURA, "only_if_banned": True}], "the chat Telegram kept out"
    [back] = out.said(NEW)
    assert back["text"] == "Ya puedes volver al grupo." and keys(back) == {"Volver al grupo": LINK} and not is_out(database)
    told(asks(NEW))
    assert len(out.did("approveChatJoinRequest")) == 1
    # and pressed once more there is nothing else to do
    assert one(out, pressed(SIMON, f"u2:{me}"))["text"] == "Listo ✅ Ya puede volver al grupo."


def test_a_new_password_keeps_them_out_and_anonymising_forgets_it(out: FakeGroup, database: str) -> None:  # noqa: F811
    me = uid(database, READER)
    with psycopg.connect(database) as conn:
        assert privacy.export(conn, me)["telegram_group_put_out_since"].startswith("2026-11-07") and privacy.export(conn, me)["telegram"] is None, "with no Telegram linked too"
        assert privacy.export(conn, uid(database, OTHER))["telegram_group_put_out_since"] is None
        readers.forget(conn, me)  # recovered, or disabled
        assert community.is_put_out(conn, me)
        readers.erase(conn, me)
        assert not community.is_put_out(conn, me)


# ── the questions ─────────────────────────────────────────────────────────────────────

def drafts(database: str, at: datetime = AT) -> list[Draft]:  # noqa: F811
    with psycopg.connect(database) as conn:
        return [d for d in notices.collect(conn, at=at, sending=True, provider=True) if d.kind == "ticket_new"]


def write_them(database: str, at: datetime) -> int:  # noqa: F811
    with psycopg.connect(database) as conn:
        done = notices.write(conn, [d for d in notices.collect(conn, at=at, sending=True, provider=True) if d.kind == "ticket_new"])
        conn.commit()
        return done


def asked(fake: FakeTelegram, chat: int, text: str) -> int:
    """A question, and its number."""
    told(wrote(chat, text, to=one(fake, pressed(chat, "w.n"))))
    return int(fake.said(chat)[-1]["text"].split("pregunta ")[1].split(".")[0].split(" ")[0])


def test_a_question_that_does_not_reach_his_chat_is_told_by_his_other_bot(tg: FakeTelegram, database: str) -> None:  # noqa: F811
    link(tg, READER, LAURA)
    link(tg, OWNER, SIMON)
    soon, later = AT + timedelta(minutes=1), AT + timedelta(minutes=3)
    asked(tg, LAURA, "Una sugerencia zzq-564")
    assert len(tg.said(SIMON)) == 1 and drafts(database, later) == [], "he has it there"
    tg.refuses[SIMON] = 500
    number = asked(tg, LAURA, "Otra sugerencia zzq-565")
    assert drafts(database, soon) == [], "it may still be on its way"
    [draft] = drafts(database, later)
    assert draft.title == "Un lector te escribió por Telegram"
    assert draft.body == "Su mensaje no llegó a tu chat: está en la consola. Le prometimos respuesta en menos de 24 horas."
    assert "zzq" not in str(draft.payload) and "Laura" not in str(draft.payload)
    assert write_them(database, later) == 1 and drafts(database, later) == [], "told once"
    # one more line of the same question, that does not arrive either
    set_clock(FrozenClock(later))
    told(wrote(LAURA, "¿Me leyeron?", to=one(tg, pressed(LAURA, f"t2:{number}"))))
    set_clock(FrozenClock(AT))
    [more] = drafts(database, later + timedelta(minutes=3))
    assert more.title == "Un lector te escribió por Telegram" and more.dedup_key != draft.dedup_key
    # he opens what waits for him, and now he has them there
    tg.refuses.clear()
    tg.calls.clear()
    told(pressed(SIMON, "o"))
    assert len(tg.said(SIMON)) == 2 and drafts(database, later + timedelta(minutes=3)) == []


def test_several_are_one_notice_and_an_answered_one_is_none(tg: FakeTelegram, database: str) -> None:  # noqa: F811
    link(tg, READER, LAURA)
    link(tg, OTHER, NOBODY)
    link(tg, OWNER, SIMON)
    tg.refuses[SIMON] = 500
    first, _ = asked(tg, LAURA, "Una sugerencia"), asked(tg, NOBODY, "Otra sugerencia")
    [draft] = drafts(database, AT + timedelta(minutes=3))
    assert (draft.title, draft.payload["count"]) == ("2 lectores te escribieron por Telegram", 2)
    assert draft.body == "Sus mensajes no llegaron a tu chat: están en la consola. Les prometimos respuesta en menos de 24 horas."
    support.answer(first, body="Gracias, lo miramos.", status="answered", now=AT, mail=False)
    [left] = drafts(database, AT + timedelta(minutes=3))
    assert left.payload["count"] == 1


def test_who_cannot_get_in_is_said_as_such(tg: FakeTelegram, database: str) -> None:  # noqa: F811
    """And at once, when he has no chat with the bot: there is nothing to wait for."""
    link(tg, READER, LAURA)
    asked(tg, LAURA, "No puedo entrar a mi cuenta desde el computador, me rechaza la contraseña")
    [draft] = drafts(database)
    assert (draft.title, draft.body) == ("Un lector te escribió por Telegram", "No puede entrar a su cuenta: respóndele hoy mismo.")


def test_the_mark_never_goes_back(tg: FakeTelegram, database: str) -> None:  # noqa: F811
    link(tg, READER, LAURA)
    number = asked(tg, LAURA, "Una sugerencia")
    with psycopg.connect(database) as conn:
        support.owner_has(conn, number, 50)
        support.owner_has(conn, number, 20)
        support.owner_has(conn, number, 0)
        assert scalar(conn.execute("SELECT owner_has FROM customer.support_tickets WHERE id = %s", (number,))) == 50
        assert telegram.owner_chat(conn) is None
