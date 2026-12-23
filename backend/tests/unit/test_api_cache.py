"""fbi.api.cache: one computation per key while fresh, separate keys per argument, off by default."""

from __future__ import annotations

import threading
import time
from typing import Any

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
