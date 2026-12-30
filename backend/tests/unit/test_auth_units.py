"""Passwords, tokens, roles and the sign-in throttle - without a database."""

from __future__ import annotations

import time

import pytest

from fbi.auth import passwords, service, tokens
from fbi.auth.roles import Permission, Role, permissions_for
from fbi.auth.throttle import FailureWindow


def test_a_password_hash_is_argon2id_and_verifies_only_the_right_password() -> None:
    h = passwords.hash_password("correct horse battery")
    assert h.startswith("$argon2id$") and "correct horse" not in h
    assert passwords.verify_password(h, "correct horse battery")
    assert not passwords.verify_password(h, "correct horse battery ")
    assert not passwords.verify_password("not-a-hash", "anything")
    assert not passwords.needs_rehash(h)


def test_two_hashes_of_one_password_differ() -> None:
    assert passwords.hash_password("same password 1") != passwords.hash_password("same password 1")


@pytest.mark.parametrize(("pw", "problem"), [
    ("short1A", "password_too_short"),
    (" leading-space-pw", "password_edge_whitespace"),
    ("aaaaaaaaaaaa", "password_too_simple"),
    ("someone@example.com", "password_is_email"),
    ("x" * 129, "password_too_long"),
])
def test_weak_passwords_are_refused_with_a_code(pw: str, problem: str) -> None:
    assert problem in passwords.password_problems(pw, email="someone@example.com")


def test_a_reasonable_password_passes() -> None:
    assert passwords.password_problems("Tr4ck-the-line-2026", email="a@b.co") == []


@pytest.mark.parametrize("pw", ["Campo de 90m\u00b2\u00b3 verde", "\u2460\u2461 Tr4ck-the-line", "Clave \u0661\u0662\u0663 del estadio"])
def test_a_password_with_digits_that_are_no_numbers_is_a_password(pw: str) -> None:
    """SEG-046: «²³» one after the other was a server error when somebody chose it."""
    assert passwords.password_problems(pw, email="a@b.co") == []


def test_a_run_of_digits_is_one_whatever_they_are_written_in() -> None:
    assert "password_too_simple" in passwords.password_problems("\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u0660\u0661\u0662", email="a@b.co")


def test_tokens_are_random_and_stored_only_as_their_hash() -> None:
    a, b = tokens.new_token(), tokens.new_token()
    assert a != b and tokens.looks_like_token(a)
    assert tokens.token_id(a) != a and len(tokens.token_id(a)) == 64
    assert not tokens.looks_like_token("short") and not tokens.looks_like_token(None)
    assert not tokens.looks_like_token("x" * 40 + "'; DROP TABLE")


def test_a_user_reaches_the_product_and_nothing_else() -> None:
    assert permissions_for("USER") == frozenset({Permission.APP})
    assert permissions_for("SUPER_ADMIN") == frozenset(Permission)
    assert permissions_for("SOMETHING_NEW") == frozenset()
    assert {r.value for r in Role} == {"SUPER_ADMIN", "USER"}


def test_only_failures_count_towards_the_throttle() -> None:
    t = [0.0]
    w = FailureWindow(max_failures=3, window_s=60, clock=lambda: t[0])
    for _ in range(3):
        assert not w.blocked("a@b.co")
        w.fail("a@b.co")
    assert w.blocked("a@b.co") and w.retry_after("a@b.co") > 0
    assert not w.blocked("other@b.co")
    t[0] = 61.0
    assert not w.blocked("a@b.co")
    w.fail("a@b.co")
    w.clear("a@b.co")
    assert not w.blocked("a@b.co")


def test_asking_about_a_client_never_keeps_it_in_memory() -> None:
    """Every client that tried to sign in stayed in the per-client window for good (third review of A1): a stream of
    new addresses could fill a worker's memory. Asking keeps nothing; a failure is kept only while it counts."""
    t = [0.0]
    w = FailureWindow(max_failures=3, window_s=60, clock=lambda: t[0])
    for i in range(5000):
        assert not w.blocked(f"203.0.113.{i}") and w.retry_after(f"203.0.113.{i}") == 0
    assert w.keys() == 0
    w.fail("198.51.100.1")
    assert w.keys() == 1
    t[0] = 61.0
    assert not w.blocked("198.51.100.1") and w.keys() == 0, "its failure aged out: the client is forgotten"


def test_the_clients_whose_failures_aged_out_are_dropped_as_failures_go_on() -> None:
    t = [0.0]
    w = FailureWindow(max_failures=3, window_s=60, clock=lambda: t[0])
    for i in range(500):
        w.fail(f"client-{i}")
    assert w.keys() == 500
    t[0] = 120.0
    for _ in range(FailureWindow.PRUNE_EVERY):
        w.fail("one-more")
    assert w.keys() == 1, "the 500 whose failures aged out are gone, without anybody asking about them"


def test_a_streak_locks_by_the_rule_of_the_account_and_the_lock_doubles_by_blocks() -> None:
    """The rule every address follows, with or without an account (plan UX, A1; R12): failures 5-9 lock for 15
    minutes, from the 10th for 30, doubling by blocks of 5 up to the cap."""
    from fbi.auth.throttle import lock_minutes

    rule = {"threshold": 5, "minutes": 15, "max_minutes": 40}
    assert [lock_minutes(n, **rule) for n in range(1, 5)] == [0, 0, 0, 0]
    assert [lock_minutes(n, **rule) for n in range(5, 10)] == [15] * 5
    assert [lock_minutes(n, **rule) for n in range(10, 15)] == [30] * 5
    assert lock_minutes(15, **rule) == 40, "60 by the doubling, 40 by the cap"
    assert lock_minutes(10_000, threshold=5, minutes=15, max_minutes=1440) == 1440


def test_the_wait_runs_from_the_last_failure_in_whole_seconds_rounded_up() -> None:
    from datetime import UTC, datetime, timedelta

    from fbi.auth.throttle import wait_seconds

    rule = {"threshold": 5, "minutes": 15, "max_minutes": 1440}
    last = datetime(2026, 10, 25, 12, tzinfo=UTC)
    assert wait_seconds(5, last, last + timedelta(seconds=0.4), **rule) == 15 * 60  # 899.6 s left: said 900
    assert wait_seconds(5, last, last + timedelta(minutes=1), **rule) == 14 * 60 + 1
    assert wait_seconds(5, last, last + timedelta(minutes=15), **rule) == 0, "the lock has passed"
    assert wait_seconds(4, last, last, **rule) == 0, "below the threshold nothing waits"
    assert wait_seconds(5, None, last, **rule) == 0


@pytest.mark.parametrize(("address", "ok"), [
    ("ana@example.com", True), ("ana.b+news@mail.example.co.uk", True), ("ñandú@correo.example", True),
    ("ana@example", False), ("ana@.com", False), ("ana@example..com", False), ("ana@example.com.", False),
    ("ana@@example.com", False), ("ana b@example.com", False), ("@example.com", False), ("", False),
])
def test_an_address_has_one_at_and_no_empty_part(address: str, ok: bool) -> None:
    assert bool(service.EMAIL_RE.match(address)) is ok


def test_an_address_is_read_once_however_long_it_is() -> None:
    """SEG-030: the old pattern tried every dot again for each one it had passed (the square of the length)."""
    started = time.perf_counter()
    assert service.EMAIL_RE.match("!@!." + "!." * 200_000 + "@") is None
    assert time.perf_counter() - started < 1.0
