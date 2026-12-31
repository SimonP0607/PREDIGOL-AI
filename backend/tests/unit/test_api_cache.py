"""fbi.api.cache: one computation per key while fresh, separate keys per argument, off by default."""

from __future__ import annotations

import threading
import time
from typing import Any, ClassVar

import pytest

from fbi.api import cache


@pytest.fixture(autouse=True)
def _clean() -> Any:
    cache.clear()
    yield
    cache.clear()


def counted(seconds: float) -> tuple[Any, list[int]]:
    calls: list[int] = []

    @cache.shared(seconds)
    def board(conn: object, *, include_shadow: bool, hours: int = 72) -> tuple[bool, int, int]:
        calls.append(1)
        time.sleep(0.05)
        return include_shadow, hours, len(calls)

    return board, calls


def test_off_unless_turned_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_API_CACHE", raising=False)
    board, calls = counted(30)
    board(object(), include_shadow=False)
    board(object(), include_shadow=False)
    assert len(calls) == 2


def test_one_computation_per_key_and_never_across_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    board, calls = counted(30)
    first = board(object(), include_shadow=False)
    assert board(object(), include_shadow=False) == first  # another connection, same answer
    assert len(calls) == 1
    shadow = board(object(), include_shadow=True)  # a SUPER_ADMIN's preview is its own entry
    assert shadow[0] is True and len(calls) == 2
    board(object(), include_shadow=False, hours=24)
    assert len(calls) == 3


def test_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    board, calls = counted(0.1)
    board(object(), include_shadow=False)
    time.sleep(0.15)
    board(object(), include_shadow=False)
    assert len(calls) == 2


def test_concurrent_readers_wait_for_one_computation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    board, calls = counted(30)
    threads = [threading.Thread(target=board, args=(object(),), kwargs={"include_shadow": False}) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(calls) == 1


def test_recompute_replaces_the_kept_answer_and_readers_find_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """The keeper (fbi.api.warm) renews an answer before it expires: the next reader gets the new one without computing."""
    monkeypatch.setenv("FBI_API_CACHE", "1")
    board, calls = counted(30)
    first = board(object(), include_shadow=False)
    renewed = cache.recompute(board, object(), include_shadow=False)
    assert renewed != first and len(calls) == 2
    assert board(object(), include_shadow=False) == renewed and len(calls) == 2  # a hit, nothing computed


def test_recompute_without_the_cache_only_computes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_API_CACHE", raising=False)
    board, calls = counted(30)
    assert cache.recompute(board, object(), include_shadow=False)[2] == 1 and len(calls) == 1
    board(object(), include_shadow=False)
    assert len(calls) == 2  # nothing was kept


def test_kept_while_its_matches_are_the_same(monkeypatch: pytest.MonkeyPatch) -> None:
    """UX-389: a count of finished matches is kept by what it is made of, one answer per key, for as long as the answer says."""
    calls: list[str] = []

    def answer(key: str, mark: object, seconds: float = 30) -> str:
        def compute() -> str:
            calls.append(key)
            return f"{key} {len(calls)}"
        return cache.kept("club", key, mark, lambda _: seconds, compute)

    monkeypatch.delenv("FBI_API_CACHE", raising=False)
    assert (answer("off", 1), answer("off", 1)) == ("off 1", "off 2")
    monkeypatch.setenv("FBI_API_CACHE", "1")
    calls.clear()
    assert (answer("a", {7}), answer("a", {7}), answer("b", {7})) == ("a 1", "a 1", "b 2")
    assert (answer("a", {7, 8}), answer("a", {7, 8})) == ("a 3", "a 3"), "another match, another count"
    assert answer("a", {7}) == "a 4", "the new one took its place"
    answer("c", 1, seconds=0.05)
    time.sleep(0.1)
    assert answer("c", 1, seconds=0.05) == "c 6"


def test_kept_is_computed_once_for_many_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    calls: list[int] = []

    def compute() -> int:
        calls.append(1)
        time.sleep(0.05)
        return len(calls)

    readers = [threading.Thread(target=lambda: cache.kept("season", 1, 5, lambda _: 30, compute)) for _ in range(6)]
    for r in readers:
        r.start()
    for r in readers:
        r.join()
    assert calls == [1]


# ── An answer given at once while another is made (UX-609) ──────────────────────────────────────────────────────────────────────────


class Aside:
    """The connection an answer is computed with aside."""

    made: ClassVar[list[Aside]] = []

    def __init__(self) -> None:
        self.closed = self.rolled_back = False
        Aside.made.append(self)

    def rollback(self) -> None:
        self.rolled_back = True

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def aside(monkeypatch: pytest.MonkeyPatch) -> list[Aside]:
    monkeypatch.setenv("FBI_API_CACHE", "1")
    monkeypatch.setattr("fbi.api.deps.read_only_connection", Aside)
    Aside.made = []
    return Aside.made


def until(done: Any) -> None:
    limit = time.monotonic() + 5
    while not done() and time.monotonic() < limit:
        time.sleep(0.01)
    assert done()


def test_an_expired_answer_is_given_at_once_while_another_is_made(aside: list[Aside]) -> None:
    given: list[object] = []

    @cache.shared(0.05, stale=30)
    def today(conn: object) -> int:
        given.append(conn)
        time.sleep(0.2 if len(given) > 1 else 0)
        return len(given)

    reader = object()
    assert today(reader) == 1
    time.sleep(0.08)
    with cache.noting() as refreshing:
        started = time.monotonic()
        assert [today(reader) for _ in range(5)] == [1] * 5
        assert time.monotonic() - started < 0.15, "nobody waits for the one that is being made"
    assert refreshing == [f"{__name__}.test_an_expired_answer_is_given_at_once_while_another_is_made.<locals>.today"] * 5
    until(lambda: aside and aside[0].closed)
    assert given[1:] == aside, "one alone, and with its own connection"
    assert aside[0].rolled_back
    with cache.noting() as refreshing:
        assert today(reader) in (2, 3)
    assert len(given) <= 3


def test_past_its_time_or_the_first_time_it_is_computed_as_before(aside: list[Aside]) -> None:
    calls: list[int] = []

    @cache.shared(0.02, stale=0.02)
    def today(conn: object) -> int:
        calls.append(1)
        return len(calls)

    with cache.noting() as refreshing:
        assert today(object()) == 1
        time.sleep(0.08)
        assert today(object()) == 2
    assert refreshing == [] and aside == []


def test_a_new_answer_is_never_made_of_old_parts(aside: list[Aside]) -> None:
    calls: list[int] = []

    @cache.shared(0.03, stale=30)
    def part(conn: object) -> int:
        calls.append(1)
        return len(calls)

    @cache.shared(0.03)
    def whole(conn: object) -> str:
        return f"made of {part(conn)}"

    assert whole(object()) == "made of 1"
    time.sleep(0.06)
    assert whole(object()) == "made of 2", "the part that had expired is computed too"
    time.sleep(0.06)
    assert part(object()) == 2, "asked for on its own, the one there was"
    until(lambda: aside and aside[0].closed)


def test_who_does_not_ask_twice_always_gets_the_newest(aside: list[Aside]) -> None:
    calls: list[int] = []

    @cache.shared(0.02, stale=30)
    def table(conn: object) -> int:
        calls.append(1)
        return len(calls)

    assert table(object()) == 1
    time.sleep(0.05)
    with cache.up_to_date(), cache.noting() as refreshing:
        assert table(object()) == 2
    assert refreshing == [] and aside == []


def test_one_that_cannot_be_made_leaves_the_one_there_was(aside: list[Aside]) -> None:
    calls: list[int] = []

    @cache.shared(0.02, stale=30)
    def today(conn: object) -> int:
        calls.append(1)
        if len(calls) > 1:
            raise RuntimeError("the database is not there")
        return 1

    today(object())
    time.sleep(0.05)
    assert today(object()) == 1
    until(lambda: aside and aside[0].closed)
    time.sleep(0.05)
    assert [today(object()) for _ in range(5)] == [1] * 5
    time.sleep(0.05)
    assert len(calls) == 2, "not tried again with every reader"


def test_what_is_kept_longer_says_how_much_longer() -> None:
    assert cache.STALE_PRICE < cache.STALE_DAY < cache.STALE_LONG


def test_the_response_says_that_another_is_being_made(aside: list[Aside]) -> None:
    from fastapi.testclient import TestClient

    from fbi.api.app import create_app

    calls: list[int] = []

    @cache.shared(0.05, stale=30)
    def board(conn: object) -> int:
        calls.append(1)
        return len(calls)

    app = create_app()

    @app.get("/probe")
    def probe() -> dict[str, int]:  # like the product's routes: not async, in a thread of its own
        return {"n": board(object())}

    with TestClient(app) as client:
        first = client.get("/probe")
        assert first.json() == {"n": 1} and cache.REFRESHING not in first.headers
        time.sleep(0.08)
        again = client.get("/probe")
        assert again.json() == {"n": 1} and again.headers[cache.REFRESHING] == "1"
        until(lambda: aside and aside[0].closed)
        new = client.get("/probe")
        assert new.json()["n"] >= 2
