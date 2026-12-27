"""How a message looks in the owner's Telegram, and what the channel says of one it could not deliver: whether to try it again, and never its token."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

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


def _sent(monkeypatch: pytest.MonkeyPatch, *codes: int, base: str = "https://predigol.example", **kw: Any) -> list[dict[str, Any]]:
    """What Telegram is asked when it answers these codes in turn."""
    asked: list[dict[str, Any]] = []
    answers = list(codes)

    def telegram(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content))
        return httpx.Response(answers.pop(0), json={})

    monkeypatch.setattr(service, "WEB_BASE", base)
    TelegramChannel(TOKEN, "42", transport=httpx.MockTransport(telegram)).send("Pagos & más", "Ayer\n3 < 4", **kw)
    return asked


BUTTONS = [[["Confirmar el pago", "/admin/payments", service.DO], ["Ver al cliente", "/admin/users?view=at_risk"]], [["Abrir la consola", "/admin"]]]


def test_the_title_and_the_headings_go_in_bold_and_the_links_are_buttons(monkeypatch: pytest.MonkeyPatch) -> None:
    [message] = _sent(monkeypatch, 200, buttons=BUTTONS, bold=("Ayer",), quiet=True)
    assert message["text"] == "<b>Pagos &amp; más</b>\n\n<b>Ayer</b>\n3 &lt; 4" and message["parse_mode"] == "HTML"
    assert message["disable_notification"] is True and message["disable_web_page_preview"] is True
    assert message["reply_markup"] == {"inline_keyboard": [
        [{"text": "Confirmar el pago", "url": "https://predigol.example/admin/payments", "style": "success"},
         {"text": "Ver al cliente", "url": "https://predigol.example/admin/users?view=at_risk"}],
        [{"text": "Abrir la consola", "url": "https://predigol.example/admin"}]]}
    [bare] = _sent(monkeypatch, 200)
    assert set(bare) == {"chat_id", "disable_web_page_preview", "text", "parse_mode"}, "no button, no sound switch: nothing else is asked"


def test_a_message_refused_for_its_format_goes_out_as_plain_text(monkeypatch: pytest.MonkeyPatch) -> None:
    refused, plain = _sent(monkeypatch, 400, 200, buttons=BUTTONS)
    assert "reply_markup" in refused and set(plain) == {"chat_id", "disable_web_page_preview", "text"}
    assert plain["text"] == ("Pagos & más\n\nAyer\n3 < 4\nConfirmar el pago: https://predigol.example/admin/payments\n"
                             "Ver al cliente: https://predigol.example/admin/users?view=at_risk\nAbrir la consola: https://predigol.example/admin")
    [written] = _sent(monkeypatch, 200, base="http://localhost:5173", buttons=[[["Ver el estado", "/admin/system"]]])
    assert "reply_markup" not in written and written["text"].endswith("Ver el estado: http://localhost:5173/admin/system"), "a button opens https only"
