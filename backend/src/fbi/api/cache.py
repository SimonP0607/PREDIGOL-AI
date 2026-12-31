"""A short-lived memory of answers that are the same for every reader: the boards (Home, Picks, best prices, the
parlays, the day's matches), the catalogue and the search.

Why: the rehearsal of 7 Oct 2026 (real data, 100 -> 200 signed-in users) showed every reader recomputing the same
boards - the database's CPU, not the number of people, was the limit. With this, a board is computed once per
`seconds` per process and per set of arguments; the rest of the readers get that answer.

What is never kept here: anything personal (/me/*, the account, sessions), the live board and the match centre
(in-play data), and anything the reader writes. Keys are the arguments after the connection, so a SUPER_ADMIN's
shadow preview (include_shadow=True) is a different entry from what users see.

Off unless FBI_API_CACHE=1: the server's API turns it on (deploy/vps/docker-compose.yml); the worker, the scripts
and the tests, which call the same functions, always compute. One computation per key at a time: while one request
refreshes an entry, the others for the same key wait for it instead of all hitting the database.

NOBODY WAITS FOR A BOARD THAT WAS HERE A MOMENT AGO (UX-609). With few readers, most visits came after the answer had expired, and each one
paid for it: on 30-dic-2026, late in the evening, the day's matches took 0.9 to 3.3 s that way and 0.15 s when they were kept. An answer with
``stale`` seconds is given for that long after it expires, at once, while another is computed aside with a connection of its own; the
response says so (``REFRESHING``) and the page asks again two seconds later. Past that, or the first time, it is computed as before.
"""

from __future__ import annotations

import contextlib
import functools
import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from typing import Any, Final, ParamSpec, TypeVar

import psycopg
import structlog

P = ParamSpec("P")
R = TypeVar("R")

log = structlog.get_logger(__name__)

MAX_ENTRIES = 512
REFRESHING: Final = "x-predigol-refreshing"
"""The header of a response made with an answer that is being computed again: the page asks for it once more in a moment."""
STALE_PRICE: Final = 300.0
STALE_DAY: Final = 900.0
STALE_LONG: Final = 3600.0
"""For how long an expired answer is still given at once, by what it holds: prices and what is being played, five minutes; the day, fifteen; what a
result or a deploy changes, an hour. In every case it stays on the screen some two seconds: the page asks again."""
AT_ONCE: Final = 2
"""How many answers one process computes aside at the same time: the readers' own requests come first."""
AGAIN_AFTER_S: Final = 10.0
"""An answer that could not be computed aside is not tried again before this."""


def enabled() -> bool:
    return os.environ.get("FBI_API_CACHE", "0").strip().lower() in {"1", "true", "yes", "on"}


class _Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.entries: OrderedDict[tuple[str, str], tuple[float, Any]] = OrderedDict()
        self.key_locks: dict[tuple[str, str], threading.Lock] = {}
        self.refreshing: dict[tuple[str, str], float] = {}  # until when nobody else computes it aside

    def get(self, key: tuple[str, str]) -> tuple[bool, Any]:
        with self.lock:
            hit = self.entries.get(key)
            if hit is None or hit[0] < time.monotonic():
                return False, None
            self.entries.move_to_end(key)
            return True, hit[1]

    def recent(self, key: tuple[str, str], stale: float) -> tuple[bool, Any]:
        """The answer that expired less than ``stale`` seconds ago."""
        with self.lock:
            hit = self.entries.get(key)
            return (False, None) if hit is None or hit[0] + stale < time.monotonic() else (True, hit[1])

    def mine_to_refresh(self, key: tuple[str, str]) -> bool:
        """One at a time for each key; one whose thread was lost is taken again after five minutes."""
        with self.lock:
            now = time.monotonic()
            if self.refreshing.get(key, 0.0) > now:
                return False
            self.refreshing[key] = now + 300.0
            return True

    def refreshed(self, key: tuple[str, str], again_after: float = 0.0) -> None:
        with self.lock:
            self.refreshing.pop(key, None)
            if again_after:
                self.refreshing[key] = time.monotonic() + again_after

    def put(self, key: tuple[str, str], value: Any, seconds: float) -> None:
        with self.lock:
            self.entries[key] = (time.monotonic() + seconds, value)
            self.entries.move_to_end(key)
            while len(self.entries) > MAX_ENTRIES:
                old, _ = self.entries.popitem(last=False)
                self.key_locks.pop(old, None)

    def key_lock(self, key: tuple[str, str]) -> threading.Lock:
        with self.lock:
            lock = self.key_locks.get(key)
            if lock is None:
                lock = self.key_locks[key] = threading.Lock()
            return lock

    def clear(self) -> None:
        with self.lock:
            self.entries.clear()
            self.key_locks.clear()
            self.refreshing.clear()


_STORE = _Store()
_ASIDE = ThreadPoolExecutor(max_workers=AT_ONCE, thread_name_prefix="api-refresh")
_SAID: ContextVar[list[str] | None] = ContextVar("api_answers_refreshing", default=None)
_MAKING: ContextVar[bool] = ContextVar("api_answer_being_made", default=False)
"""While an answer is computed, the ones it is made of are computed too when they have expired: a new answer is never made of old parts."""


def clear() -> None:
    _STORE.clear()


@contextlib.contextmanager
def noting() -> Iterator[list[str]]:
    """While a request is served: the list it gives gets the name of each answer that is being computed again."""
    said: list[str] = []
    token = _SAID.set(said)
    try:
        yield said
    finally:
        _SAID.reset(token)


@contextlib.contextmanager
def up_to_date() -> Iterator[None]:
    """For whoever takes an answer and does not ask again two seconds later, as a page does - the analyst's tools, a message that is sent -: in here
    one that has expired is always computed."""
    token = _MAKING.set(True)
    try:
        yield
    finally:
        _MAKING.reset(token)


def _made[T](fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    with up_to_date():
        return fn(*args, **kwargs)


def _aside(key: tuple[str, str], compute: Callable[[psycopg.Connection[Any]], Any], seconds: float) -> None:
    """Computes an answer again with a connection of its own and keeps it. A failure is logged: whoever comes next gets the one there was."""
    from fbi.api.deps import read_only_connection  # here: the worker and the scripts only compute


    started = time.monotonic()
    try:
        with contextlib.closing(read_only_connection()) as conn, _STORE.key_lock(key):
            try:
                _STORE.put(key, compute(conn), seconds)
            finally:
                with contextlib.suppress(psycopg.Error):
                    conn.rollback()
    except Exception as exc:
        _STORE.refreshed(key, AGAIN_AFTER_S)
        log.warning("api.refresh_failed", answer=key[0], error=exc.__class__.__name__)
    else:
        _STORE.refreshed(key)
        log.info("api.refreshed", answer=key[0], ms=int((time.monotonic() - started) * 1000))


def recompute[T](fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Computes a `shared` function's answer now and keeps it (see `shared`). Without the cache on, it only computes."""
    again = getattr(fn, "recompute", None)
    if again is None or not enabled():
        return fn(*args, **kwargs)
    return again(*args, **kwargs)  # type: ignore[no-any-return]


def kept[T](name: str, key: object, mark: object, seconds: Callable[[T], float], compute: Callable[[], T]) -> T:
    """The answer to ``compute``, for what costs much to read and stays the same for days (UX-389): kept while ``mark`` is the same - the
    matches it is made of, read each time -, and no longer than ``seconds`` says of the answer itself. Another mark takes its place, so there
    is one answer per ``key``."""
    if not enabled():
        return compute()
    entry = (name, repr(key))
    found, value = _STORE.get(entry)
    if found and value[0] == mark:
        return value[1]  # type: ignore[no-any-return]
    with _STORE.key_lock(entry):
        found, value = _STORE.get(entry)  # another request may have just computed it
        if found and value[0] == mark:
            return value[1]  # type: ignore[no-any-return]
        answer = compute()
        _STORE.put(entry, (mark, answer), seconds(answer))
        return answer


def shared(seconds: float, *, stale: float = 0.0) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """For a service function whose FIRST argument is the database connection: the answer is kept `seconds`,
    keyed by the other arguments (their repr - dates, decimals and frozen dataclasses included). For `stale` seconds more it is given at once
    while another is computed aside (see the top of this file)."""

    def wrap(fn: Callable[P, R]) -> Callable[P, R]:
        name = f"{fn.__module__}.{fn.__qualname__}"

        @functools.wraps(fn)
        def inner(*args: P.args, **kwargs: P.kwargs) -> R:
            if not enabled():
                return fn(*args, **kwargs)
            key = (name, repr((args[1:], sorted(kwargs.items()))))
            found, value = _STORE.get(key)
            if found:
                return value  # type: ignore[no-any-return]
            if stale and not _MAKING.get():
                found, value = _STORE.recent(key, stale)
                if found:
                    said = _SAID.get()
                    if said is not None:
                        said.append(name)
                    if _STORE.mine_to_refresh(key):
                        _ASIDE.submit(_aside, key, lambda conn: _made(fn, conn, *args[1:], **kwargs), seconds)
                    return value  # type: ignore[no-any-return]
            with _STORE.key_lock(key):
                found, value = _STORE.get(key)  # another request may have just computed it
                if found:
                    return value  # type: ignore[no-any-return]
                value = _made(fn, *args, **kwargs)
                _STORE.put(key, value, seconds)
                return value

        def recompute(*args: P.args, **kwargs: P.kwargs) -> R:
            """Computes the answer now, keeps it `seconds` and returns it, whatever was kept before: what the
            keeper (``fbi.api.warm``) calls so a reader never pays for a heavy answer that was about to expire."""
            key = (name, repr((args[1:], sorted(kwargs.items()))))
            with _STORE.key_lock(key):
                value = _made(fn, *args, **kwargs)
                _STORE.put(key, value, seconds)
                return value

        inner.recompute = recompute  # type: ignore[attr-defined]
        return inner

    return wrap
