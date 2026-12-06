"""SEG-009 (H-AUT-01 of the audit of 18 Nov 2026): the Argon2 work of one API process is bounded.

Each verification takes 64 MiB at once and argon2-cffi releases the GIL: 40 sign-ins sent together measured 2.4 GiB
in one process, more than the API container may use. Every hash and verification now runs on one of
FBI_AUTH_HASH_CONCURRENCY slots, and a caller that gets none within FBI_AUTH_HASH_WAIT_SECONDS is refused
(HashingBusyError) before anything is hashed.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest

from fbi.auth import passwords
from fbi.auth.settings import reset as reset_auth_settings


class CountingHasher:
    """Stands for argon2's PasswordHasher: records how many calls run at the same moment."""

    def __init__(self, seconds: float = 0.03) -> None:
        self.seconds = seconds
        self.running = 0
        self.peak = 0
        self.calls = 0
        self._lock = threading.Lock()

    def _work(self) -> None:
        with self._lock:
            self.calls += 1
            self.running += 1
            self.peak = max(self.peak, self.running)
        time.sleep(self.seconds)
        with self._lock:
            self.running -= 1

    def verify(self, password_hash: str, password: str) -> bool:
        self._work()
        return password_hash == f"hash:{password}"

    def hash(self, password: str) -> str:
        self._work()
        return f"hash:{password}"


@pytest.fixture()
def slots(monkeypatch: pytest.MonkeyPatch) -> Iterator[CountingHasher]:
    monkeypatch.setenv("FBI_AUTH_HASH_CONCURRENCY", "2")
    monkeypatch.setenv("FBI_AUTH_HASH_WAIT_SECONDS", "10")
    reset_auth_settings()
    passwords._dummy_hash.cache_clear()
    fake = CountingHasher()
    monkeypatch.setattr(passwords, "_HASHER", fake)
    yield fake
    passwords._dummy_hash.cache_clear()
    monkeypatch.undo()
    reset_auth_settings()


def test_no_more_verifications_run_at_once_than_the_process_has_slots(slots: CountingHasher) -> None:
    with ThreadPoolExecutor(max_workers=24) as pool:
        results = list(pool.map(lambda i: passwords.verify_password("hash:right", "right" if i % 2 else "wrong"),
                                range(24)))
    assert results.count(True) == 12 and results.count(False) == 12
    assert slots.calls == 24
    assert slots.peak == 2, f"{slots.peak} Argon2 calls ran at once with 2 slots"


def test_hashing_and_the_time_burnt_for_unknown_addresses_share_the_same_slots(slots: CountingHasher) -> None:
    def mixed(i: int) -> None:
        if i % 3 == 0:
            passwords.hash_password("x" * 20)
        elif i % 3 == 1:
            passwords.burn_verification_time("whatever")
        else:
            passwords.verify_password("hash:a", "b")

    with ThreadPoolExecutor(max_workers=18) as pool:
        list(pool.map(mixed, range(18)))
    assert slots.peak == 2


def test_a_caller_that_gets_no_slot_in_time_is_refused_before_anything_is_hashed(
        slots: CountingHasher, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_AUTH_HASH_CONCURRENCY", "1")
    reset_auth_settings()
    taken, release = threading.Event(), threading.Event()

    def hold() -> None:
        with passwords.hashing_slot():
            taken.set()
            release.wait(5)

    holder = threading.Thread(target=hold)
    holder.start()
    try:
        assert taken.wait(5)
        started = time.monotonic()
        with pytest.raises(passwords.HashingBusyError), passwords.hashing_slot(wait_seconds=0.2):
            pytest.fail("the block runs only with a slot")
        assert time.monotonic() - started < 2
        before = slots.calls
        monkeypatch.setenv("FBI_AUTH_HASH_WAIT_SECONDS", "0.2")
        reset_auth_settings()
        with pytest.raises(passwords.HashingBusyError):
            passwords.verify_password("hash:a", "a")
        assert slots.calls == before, "nothing was verified"
    finally:
        release.set()
        holder.join()
    assert passwords.verify_password("hash:a", "a"), "the slot is given back"


def test_a_thread_holding_a_slot_takes_no_second_one(slots: CountingHasher, monkeypatch: pytest.MonkeyPatch) -> None:
    """The sign-in takes its slot before the database and verifies inside it: with one slot it must not wait for
    itself."""
    monkeypatch.setenv("FBI_AUTH_HASH_CONCURRENCY", "1")
    monkeypatch.setenv("FBI_AUTH_HASH_WAIT_SECONDS", "0.2")
    reset_auth_settings()
    with passwords.hashing_slot():
        assert passwords.verify_password("hash:a", "a")
        passwords.burn_verification_time("b")
        assert passwords.hash_password("c") == "hash:c"
    assert passwords.verify_password("hash:a", "a")


def test_the_slots_bound_real_argon2_work(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the real hasher: twelve verifications through two slots never overlap more than two at a time (each
    takes its 64 MiB only while it runs). The wait is long: on a busy machine (CI, pytest-xdist) twelve real
    verifications through two slots can take longer than the default three seconds."""
    monkeypatch.setenv("FBI_AUTH_HASH_CONCURRENCY", "2")
    monkeypatch.setenv("FBI_AUTH_HASH_WAIT_SECONDS", "30")
    reset_auth_settings()
    stored = passwords.hash_password("Offside-pass-2026")
    real = passwords._HASHER
    running, peak, lock = [0], [0], threading.Lock()

    class Watching:
        def verify(self, h: str, p: str) -> bool:
            with lock:
                running[0] += 1
                peak[0] = max(peak[0], running[0])
            try:
                return real.verify(h, p)
            finally:
                with lock:
                    running[0] -= 1

    monkeypatch.setattr(passwords, "_HASHER", Watching())
    try:
        with ThreadPoolExecutor(max_workers=12) as pool:
            ok = list(pool.map(lambda _: passwords.verify_password(stored, "Offside-pass-2026"), range(12)))
    finally:
        monkeypatch.undo()
        reset_auth_settings()
    assert all(ok) and peak[0] <= 2
