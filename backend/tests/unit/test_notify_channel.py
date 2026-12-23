"""What the owner's Telegram channel says of a message it could not deliver: whether to try it again, and never its token."""

from __future__ import annotations

from collections.abc import Callable

import httpx
import pytest

from fbi.notify import service
from fbi.notify.service import ChannelError, TelegramChannel

TOKEN = "123:" + "not-a-real-token"


def _refusal(handler: Callable[[httpx.Request], httpx.Response]) -> ChannelError:
    with pytest.raises(ChannelError) as caught:
        TelegramChannel(TOKEN, "42", transport=httpx.MockTransport(handler)).send("t", "b")
    assert TOKEN not in str(caught.value) and caught.value.__cause__ is None
    return caught.value


@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError])
def test_silence_is_worth_another_try(error: type[httpx.TransportError]) -> None:
    def silent(request: httpx.Request) -> httpx.Response:
        raise error(f"no answer from {request.url}", request=request)

    refusal = _refusal(silent)
    assert refusal.again and str(refusal) == f"telegram unreachable ({error.__name__})"


@pytest.mark.parametrize(("code", "again"), [(400, False), (401, False), (403, False), (404, False),
                                             (429, True), (500, True), (502, True), (503, True)])
def test_an_answer_is_tried_again_only_when_it_is_not_about_the_message(code: int, again: bool) -> None:
    refusal = _refusal(lambda request: httpx.Response(code, json={"ok": False}))
    assert refusal.again is again and str(refusal) == f"telegram answered HTTP {code}"


def test_a_connection_that_is_not_made_is_tried_again_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the connection: with nothing sent yet, no message can arrive twice."""
    asked: list[int] = []

    def transport(*, retries: int = 0) -> httpx.BaseTransport:
        asked.append(retries)
        return httpx.MockTransport(lambda request: httpx.Response(200, json={"ok": True}))

    monkeypatch.setattr(httpx, "HTTPTransport", transport)
    monkeypatch.setenv("FBI_TELEGRAM_BOT_TOKEN", TOKEN)
    monkeypatch.setenv("FBI_TELEGRAM_CHAT_ID", "42")
    channel = service.channel_from_env()
    assert channel is not None
    channel.send("t", "b")
    channel.close()
    assert asked == [2]
