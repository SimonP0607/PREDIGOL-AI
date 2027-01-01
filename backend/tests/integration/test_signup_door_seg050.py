"""The door of the registration, for who shares a network and against who wants it shut (SEG-050), over HTTP against the migrated database.

* Nobody is left out for sharing a network: forms that are sent back open no account and fill nothing; past sixty an hour the connection waits.
* Nobody alone fills the day: of one connection, a third of what fits and ten that nobody has confirmed; another connection goes on.
* None of it says which addresses have an account.
* One mailbox, one account, however it is written; the owner's may open as many as he wants.
* When the confirmation e-mails come back the door closes by itself, and the owner knows; one connection alone cannot make it close.
* Two forms at once for the last place: one gets in."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.auth import mailbox, recovery, service, signup, store, throttle
from tests.integration.test_signup import (  # noqa: F401 - the fixtures are of that file
    CHOSEN,
    DOMAIN,
    PASSWORD,
    SAME_SITE,
    database,
    deliver,
    error,
    form,
    fresh,
    link_of,
    one,
    rows,
    user,
)

HERE, THERE = "198.51.100.7", "203.0.113.9"


def from_(ip: str) -> TestClient:
    from fbi.api.app import create_app

    return TestClient(create_app(), headers=dict(SAME_SITE), client=(ip, 50000))


@pytest.fixture(autouse=True)
def _the_door_is_clean(fresh: str) -> None:  # noqa: F811
    with psycopg.connect(fresh) as conn:
        conn.execute("DELETE FROM audit.notifications WHERE dedup_key LIKE 'outbox_failing:signup:%'")


def enter(c: TestClient, n: int | str, **changes: Any) -> Any:
    return c.post("/api/v1/auth/signup", json=form(**({"email": f"n{n}@{DOMAIN}", "nickname": f"Nick{n}x"} | changes)))


def opened(dsn: str, n: int, *, ip: str, hours: float = 1, confirmed: bool = False, back: bool = False) -> None:
    """An account opened a while ago, as ``register`` leaves it."""
    with psycopg.connect(dsn) as conn:
        at = datetime.now(UTC) - timedelta(hours=hours)
        row = conn.execute("INSERT INTO auth.users (email, display_name, password_hash, role, status, origin, created_at, email_verified_at, first_name, last_name, "
                           "phone_e164) VALUES (%s, %s, '$argon2id$none', 'USER', %s, 'signup', %s, %s, 'Ana', 'Ruiz', '+573001234567') RETURNING id",
                           (f"old{n}@{DOMAIN}", f"Old{n}", "active" if confirmed else "pending", at, at if confirmed else None)).fetchone()
        assert row is not None
        conn.execute("INSERT INTO auth.audit_events (at, action, target_user_id, ip, detail) VALUES (%s, 'user.registered', %s, %s, '{}')", (at, row[0], ip))
        if back:
            conn.execute("INSERT INTO customer.preferences (user_id, email_status, email_status_at) VALUES (%s, 'bounced', now())", (row[0],))


def told(dsn: str) -> list[str]:
    return [str(r["title"]) for r in rows(dsn, "SELECT title FROM audit.notifications WHERE dedup_key LIKE 'outbox_failing:signup:%%' ORDER BY id")]


# ── who shares a network ──────────────────────────────────────────────────────────────

def test_the_forms_that_are_sent_back_fill_nothing_and_past_sixty_the_connection_waits(fresh: str) -> None:  # noqa: F811
    c = from_(HERE)
    for n in range(20):
        assert enter(c, n, password="short").status_code == 422
    assert enter(c, "in").status_code == 202, "twenty weak passwords of the same network take nobody's place"
    taken = enter(c, "other", nickname="NICKINX")
    assert taken.status_code == 409 and error(taken) == "display_name_taken"
    for n in range(38):
        assert enter(c, n, phone="1").status_code == 422
    last = enter(c, "late")
    assert last.status_code == 429 and error(last) == "too_many_attempts" and 0 < int(last.headers["retry-after"]) <= 3601
    assert enter(from_(THERE), "there").status_code == 202, "and it is that connection's, not everybody's"


def test_ten_that_nobody_confirmed_stop_a_connection_and_one_that_is_confirmed_opens_it(fresh: str) -> None:  # noqa: F811
    c = from_(HERE)
    for n in range(signup.WAITING_MOST - 1):
        opened(fresh, n, ip=HERE, hours=20 - n)
    assert enter(c, "last").status_code == 202
    link = link_of(next(m for m in deliver(fresh) if m.to == f"nlast@{DOMAIN}"))
    full = enter(c, "more")
    assert full.status_code == 429 and error(full) == "too_many_attempts"
    assert int(full.headers["retry-after"]) == 1800, "the oldest is a day old in four hours, but one that confirms makes room before"
    assert enter(from_(THERE), "there").status_code == 202
    assert rows(fresh, "SELECT 1 FROM auth.users WHERE email = %s", (f"nmore@{DOMAIN}",)) == []
    assert c.post("/api/v1/auth/verify", json={"token": link, "password": CHOSEN}).status_code == 200
    assert enter(from_(HERE), "more").status_code == 202, "who has just arrived confirms in a minute, and leaves the place"


def test_one_connection_opens_a_third_of_the_day_at_most_even_when_all_are_confirmed(fresh: str) -> None:  # noqa: F811
    assert (signup.daily_cap(), signup.share()) == (72, 24)
    for n in range(23):
        opened(fresh, n, ip=HERE, confirmed=True)
    opened(fresh, 99, ip=HERE, hours=25, confirmed=True)
    assert enter(from_(HERE), "in").status_code == 202, "the one of yesterday does not count"
    full = enter(from_(HERE), "out")
    assert full.status_code == 429 and 22 * 3600 < int(full.headers["retry-after"]) < 24 * 3600
    assert enter(from_(THERE), "there").status_code == 202


def test_an_ipv6_line_is_one_connection_whatever_it_chooses_for_the_last_half() -> None:
    line = {throttle.connection(ip) for ip in ("2001:db8:1:2::1", "2001:db8:1:2:ffff:1:2:3", "2001:DB8:1:2:0:0:0:9")}
    assert line == {"2001:db8:1:2::/64"}
    assert throttle.connection("2001:db8:1:3::1") not in line
    assert throttle.connection("::ffff:203.0.113.9") == throttle.connection("203.0.113.9") == "203.0.113.9"
    assert throttle.connection("203.0.113.10") == "203.0.113.10" and throttle.connection(None) == "unknown" and throttle.connection("testclient") == "testclient"
    assert recovery.client_key("2001:db8:1:2::1") == recovery.client_key("2001:db8:1:2::2") != recovery.client_key("2001:db8:1:3::1")


def test_a_link_may_be_asked_for_thirty_times_an_hour_and_forty_five_a_day(monkeypatch: pytest.MonkeyPatch, fresh: str) -> None:  # noqa: F811
    at = [1000.0]
    for name in ("REQUESTS", "REQUESTS_DAY"):
        window: throttle.FailureWindow = getattr(recovery, name)
        monkeypatch.setattr(window, "_clock", lambda: at[0])

    def asks() -> int:
        try:
            recovery.accept_request(HERE)
        except service.AuthError as exc:
            assert exc.code == "too_many_attempts" and exc.retry_after
            return int(exc.retry_after)
        return 0

    assert [asks() for _ in range(30)] == [0] * 30
    assert 3590 < asks() <= 3601
    at[0] += 3601
    assert [asks() for _ in range(15)] == [0] * 15
    assert 22 * 3600 < asks() < 24 * 3600, "half of the day's e-mails are the others'"
    recovery.accept_request(THERE)
    at[0] += 86_400
    assert asks() == 0
    recovery.reset_all()


# ── and none of it says who has an account ────────────────────────────────────────────

def test_a_form_counts_the_same_whatever_its_address_has(fresh: str) -> None:  # noqa: F811
    """Whoever counts their own places would learn from the ones that are not spent which addresses are new."""
    service.create_user_unattended(email=f"vieja@{DOMAIN}", display_name="Vieja", role="USER", password=PASSWORD, language="es", timezone="America/Bogota")
    service.create_user_unattended(email=f"fuera@{DOMAIN}", display_name="Fuera", role="USER", password=PASSWORD, language="es", timezone="America/Bogota")
    with psycopg.connect(fresh) as conn:
        conn.execute("UPDATE auth.users SET status = 'disabled' WHERE email = %s", (f"fuera@{DOMAIN}",))
    c, seen = from_(HERE), []

    def counted() -> tuple[int, int]:
        with psycopg.connect(fresh) as conn:
            mine = [f for f in signup.last_day(conn, datetime.now(UTC)) if f.connection == HERE]
        return len(mine), sum(not f.confirmed for f in mine)

    for n, address in enumerate((f"nueva@{DOMAIN}", f"nueva@{DOMAIN}", f"nueva@{DOMAIN}", f"nueva@{DOMAIN}", f"vieja@{DOMAIN}", f"fuera@{DOMAIN}")):
        r = enter(c, n, email=address)  # a new one; the same again until its links of the hour are over; one with an account; one that is disabled
        assert r.status_code == 202, (address, r.text)
        seen.append(counted())
    assert seen == [(n, n) for n in range(1, 7)]
    assert sorted({m.to for m in deliver(fresh)}) == [f"nueva@{DOMAIN}", f"vieja@{DOMAIN}"], "the disabled one is told nothing"
    c.post("/api/v1/auth/verify/resend", json={"email": f"nueva@{DOMAIN}"})
    assert counted() == (6, 6), "the button for another link is not a form"


# ── one mailbox, one account ──────────────────────────────────────────────────────────

@pytest.mark.parametrize(("address", "reaches"), [
    ("maria@gmail.com", "maria@gmail.com"), ("m.a.r.i.a@gmail.com", "maria@gmail.com"), ("maria+2@gmail.com", "maria@gmail.com"), ("m.aria+x+y@googlemail.com", "maria@gmail.com"),
    ("maria+2@outlook.com", "maria@outlook.com"), ("m.aria@outlook.com", "m.aria@outlook.com"), ("+x@gmail.com", "+x@gmail.com"), ("maria@gmail.com.co", "maria@gmail.com.co"),
])
def test_the_mailbox_an_address_reaches(address: str, reaches: str) -> None:
    assert mailbox.of(address) == reaches and mailbox.of(reaches) == reaches
    assert address.rpartition("@")[2] in mailbox.houses(reaches)


def test_another_spelling_of_a_mailbox_is_the_account_it_has(fresh: str) -> None:  # noqa: F811
    c = from_(HERE)
    first = enter(c, 1, email="maria.p@gmail.com", nickname="Maria10")
    link = link_of(deliver(fresh)[0])
    # waiting to be confirmed: the same mailbox gets a new link, and the page says the same
    again = enter(c, 2, email="mariap+2@gmail.com", nickname="Maria11")
    sent = deliver(fresh)
    assert [m.to for m in sent] == ["maria.p@gmail.com"] and link_of(sent[0]) != link
    assert (again.status_code, again.json()) == (first.status_code, first.json()) and again.status_code == 202
    assert c.post("/api/v1/auth/verify", json={"token": link_of(sent[0]), "password": CHOSEN}).status_code == 200
    # confirmed: no second trial, and who holds the mailbox is told they have an account
    for n, address in enumerate(("m.ariap@gmail.com", "mariap+otra@googlemail.com")):
        assert enter(from_(HERE), f"x{n}", email=address).status_code == 202
    assert [(m.to, m.subject) for m in deliver(fresh)] == [("maria.p@gmail.com", "Ya tienes una cuenta en PrediGol")]
    assert [r["email"] for r in rows(fresh, "SELECT email FROM auth.users WHERE email LIKE '%%mail.com'")] == ["maria.p@gmail.com"]
    assert len(rows(fresh, "SELECT 1 FROM customer.membership_periods WHERE kind = 'trial'")) == 1
    # another house with the same name is another person, and so is a longer name
    for n, address in enumerate(("maria.p@outlook.com", "mariap@outlook.com", "mariapq@gmail.com")):
        assert enter(from_(THERE), f"y{n}", email=address).status_code == 202
        assert rows(fresh, "SELECT 1 FROM auth.users WHERE email = %s", (address,))


def test_the_button_for_another_link_knows_the_mailbox_too(fresh: str) -> None:  # noqa: F811
    c = from_(HERE)
    enter(c, 1, email="maria.p@gmail.com", nickname="Maria10")
    deliver(fresh)
    assert c.post("/api/v1/auth/verify/resend", json={"email": "mariap+2@gmail.com"}).status_code == 202
    assert [m.to for m in deliver(fresh)] == ["maria.p@gmail.com"]


def test_the_owner_tries_the_door_with_his_own_mailbox_as_often_as_he_wants(fresh: str) -> None:  # noqa: F811
    with psycopg.connect(fresh) as conn:
        conn.execute("INSERT INTO auth.users (email, display_name, password_hash, role, status) VALUES ('dueno.p@gmail.com', 'Dueno', '$argon2id$none', 'SUPER_ADMIN', 'active')")
    try:
        for n in (1, 2):
            assert enter(from_(HERE), n, email=f"duenop+prueba{n}@gmail.com").status_code == 202
        assert sorted(m.to for m in deliver(fresh)) == ["duenop+prueba1@gmail.com", "duenop+prueba2@gmail.com"]
    finally:
        with psycopg.connect(fresh) as conn:
            conn.execute("UPDATE auth.users SET role = 'USER' WHERE email = 'dueno.p@gmail.com'")


# ── the door closes by itself ─────────────────────────────────────────────────────────

def test_it_closes_when_the_confirmation_e_mails_come_back_and_the_owner_knows_once(fresh: str) -> None:  # noqa: F811
    for n in range(signup.BACK_MOST - 1):
        opened(fresh, n, ip=f"192.0.2.{n}", back=True)
    for n in range(50, 58):
        opened(fresh, n, ip=f"192.0.2.{n}", confirmed=True)
    assert enter(from_(HERE), "in").status_code == 202
    opened(fresh, 40, ip="192.0.2.40", back=True)
    for n in range(2):
        shut = enter(from_(HERE), f"out{n}")
        assert shut.status_code == 503 and error(shut) == "signup_paused"
    known = enter(from_(HERE), "known", email=f"nin@{DOMAIN}")
    assert (known.status_code, error(known)) == (503, "signup_paused"), "and it does not say who is already in"
    with psycopg.connect(fresh) as conn:
        assert signup.places(conn, datetime.now(UTC)) == 0, "the console reads the same"
        assert signup.places(conn, datetime.now(UTC) + timedelta(hours=24)) > 0, "a day later it is open again, and nobody had to do it"
    assert told(fresh) == ["El registro se cerró solo por unas horas"]
    body = str(one(fresh, "SELECT body FROM audit.notifications WHERE dedup_key LIKE 'outbox_failing:signup:back:%%'")["body"])
    assert body.startswith("10 de los 19 correos de confirmación") and "@" not in body


def test_one_connection_alone_does_not_close_it_nor_do_a_few_among_many(fresh: str) -> None:  # noqa: F811
    for n in range(14):
        opened(fresh, n, ip=HERE, back=True)
    assert enter(from_(THERE), "in").status_code == 202
    assert enter(from_(HERE), "out").status_code == 429, "it stops itself"
    forms = [signup.Form(f"c{n}", datetime.now(UTC), True, n >= 12, n < 12) for n in range(120)]
    assert signup.come_back(forms) == 0 and signup.come_back(forms[:119]) == 12, "one in ten of a day with many is no alarm"


def test_the_owner_knows_when_no_more_fit(fresh: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(signup.DAILY_CAP_ENV, "1")
    assert enter(from_(HERE), 1).status_code == 202 and told(fresh) == []
    for n in (2, 3):
        assert enter(from_(THERE), n).status_code == 503
    assert told(fresh) == ["Por ahora no caben más cuentas nuevas"]


def test_two_forms_at_once_for_the_last_place_and_one_gets_in(fresh: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(signup.DAILY_CAP_ENV, "3")
    count: Callable[..., list[signup.Form]] = signup.last_day

    def slowly(conn: Any, at: datetime) -> list[signup.Form]:
        found = count(conn, at)
        conn.execute("SELECT pg_sleep(0.05)")  # long enough for the other one to have counted too
        return found

    monkeypatch.setattr(signup, "last_day", slowly)
    clients = [from_(f"192.0.2.{n}") for n in range(6)]
    with ThreadPoolExecutor(6) as pool:
        answers = sorted(r.status_code for r in pool.map(lambda nc: enter(nc[1], nc[0]), enumerate(clients)))
    assert answers == [202] * 3 + [503] * 3
    assert one(fresh, "SELECT count(*) AS n FROM auth.users WHERE origin = 'signup'")["n"] == 3


def test_what_is_looked_at_of_the_others_is_only_the_ones_that_begin_alike(fresh: str) -> None:  # noqa: F811
    with psycopg.connect(fresh) as conn:
        conn.execute("INSERT INTO auth.users (email, display_name, password_hash, role, status) SELECT e, e, '$argon2id$none', 'USER', 'active' "
                     "FROM unnest(ARRAY['ana@gmail.com', 'maria@googlemail.com', 'mario@gmail.com', 'maria@gmail.co']) e")
        found = store.addresses_from(conn, mailbox.houses("maria@gmail.com"), "m")
        assert [r["email"] for r in found] == ["maria@googlemail.com", "mario@gmail.com"]
        conn.rollback()
