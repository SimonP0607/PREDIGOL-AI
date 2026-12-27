"""How an exchange is asked (IA-603): one call at a time, at the pace its answers ask for, and never past a «no».

* a pause between two calls, and a longer one when the answer says few are left (``x-ratelimit-remaining`` and ``-reset``, which Smarkets sends);
* a 429 or a fault of theirs waits what they say, or a little more each time, three times at most;
* a 401, a 403 or a 451 is an answer: ``ExchangeRefusedError``, and the pass leaves that exchange alone. No other address, no proxy, no pretending to be somebody else: the
  name of PrediGol goes in every call;
* a ceiling of calls for a pass, so a page that never ends cannot keep the worker.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Sequence
from types import TracebackType
from typing import Any, Final

import httpx

from fbi.providers.exchanges.base import ExchangeError, ExchangeRefusedError

AGENT: Final = "PrediGol/1.0 (+https://predigolai.com)"
REFUSED: Final = frozenset({401, 403, 451})
WAITS: Final = (2.0, 6.0, 15.0)
"""Seconds before asking again, when the exchange does not say how many."""
LONGEST_WAIT: Final = 65.0
FEW_LEFT: Final = 1

Params = Sequence[tuple[str, str | int]]


class ExchangeHttp:
    """One polite reader of an exchange's public API."""

    def __init__(self, base_url: str, *, pause: float, max_calls: int, timeout: float = 30.0, transport: httpx.AsyncBaseTransport | None = None,
                 sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, clock: Callable[[], float] = time.monotonic) -> None:
        self._http = httpx.AsyncClient(base_url=base_url, timeout=timeout, transport=transport, follow_redirects=False,
                                       headers={"User-Agent": AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"})
        self._pause = pause
        self._max = max_calls
        self._sleep = sleep
        self._clock = clock
        self._ready_at = 0.0
        self.calls = 0

    async def __aenter__(self) -> ExchangeHttp:
        return self

    async def __aexit__(self, kind: type[BaseException] | None, exc: BaseException | None, trace: TracebackType | None) -> None:
        await self._http.aclose()

    @property
    def left(self) -> int:
        """The calls this pass may still make."""
        return max(0, self._max - self.calls)

    async def get(self, path: str, params: Params = ()) -> Any:
        """The answer, read. ``ExchangeRefusedError`` when they do not want to be read; ``ExchangeError`` when they did not answer."""
        for attempt in range(len(WAITS) + 1):
            if self.left == 0:
                raise ExchangeError("the calls of this pass are spent")
            wait = self._ready_at - self._clock()
            if wait > 0:
                await self._sleep(wait)
            self.calls += 1
            try:
                response = await self._http.get(path, params=list(params))
            except httpx.HTTPError as exc:
                self._rest(self._pause)
                if attempt == len(WAITS):
                    raise ExchangeError(f"no answer ({type(exc).__name__})") from None
                self._rest(WAITS[attempt])
                continue
            self._pace(response)
            if response.status_code in REFUSED:
                raise ExchangeRefusedError(f"refused ({response.status_code})")
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == len(WAITS):
                    raise ExchangeError(f"no answer ({response.status_code})")
                self._rest(_asked_wait(response) or WAITS[attempt])
                continue
            if response.status_code != 200:
                raise ExchangeError(f"the question was not understood ({response.status_code})")
            try:
                return response.json()
            except ValueError:
                raise ExchangeError("an answer that is not JSON") from None
        raise ExchangeError("no answer")  # pragma: no cover - the last attempt raises above

    def _rest(self, seconds: float) -> None:
        self._ready_at = max(self._ready_at, self._clock() + min(seconds, LONGEST_WAIT))

    def _pace(self, response: httpx.Response) -> None:
        self._rest(self._pause)
        left, reset = _whole(response.headers.get("x-ratelimit-remaining")), _whole(response.headers.get("x-ratelimit-reset"))
        if left is not None and reset is not None and left <= FEW_LEFT:
            self._rest(reset + 1.0)


def _whole(text: str | None) -> int | None:
    return int(text) if text is not None and text.strip().isdigit() else None


def _asked_wait(response: httpx.Response) -> float | None:
    """The seconds the exchange asks to be left alone; None when it does not say."""
    said = _whole(response.headers.get("retry-after")) or _whole(response.headers.get("x-ratelimit-reset"))
    return None if said is None else said + 1.0


__all__ = ["AGENT", "ExchangeHttp", "Params"]
