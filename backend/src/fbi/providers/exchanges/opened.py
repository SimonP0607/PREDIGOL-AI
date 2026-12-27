"""An exchange, opened (IA-603): its reader with its own client, pace and ceiling of calls, closed when the pass is done with it."""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any, Final

import httpx

from fbi.providers.exchanges import kalshi, polymarket, smarkets
from fbi.providers.exchanges.base import Exchange
from fbi.providers.exchanges.http import ExchangeHttp

Reader = kalshi.Kalshi | polymarket.Polymarket | smarkets.Smarkets
OF: Final[Mapping[Exchange, tuple[Any, type[Any]]]] = {"kalshi": (kalshi, kalshi.Kalshi), "polymarket": (polymarket, polymarket.Polymarket),
                                                       "smarkets": (smarkets, smarkets.Smarkets)}


@asynccontextmanager
async def opened(exchange: Exchange, *, transport: httpx.AsyncBaseTransport | None = None, pause: float | None = None) -> AsyncIterator[Reader]:
    module, reader = OF[exchange]
    async with ExchangeHttp(module.BASE_URL, pause=module.PAUSE if pause is None else pause, max_calls=module.MAX_CALLS, transport=transport) as http:
        yield reader(http)


__all__ = ["OF", "Reader", "opened"]
