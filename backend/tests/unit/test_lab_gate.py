"""SEG-037: the gate of the LAB (fbi.ai.lab_gate), where a measurement of a session finds Claude.

What it lets through and what it does not; the money, which it answers for; and the door itself, on a real socket, with the application's own client on the other side.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import psycopg
import pytest

from fbi.ai import lab_gate, usage
from fbi.ai.config import AiSettings, TierModel
from fbi.ai.lab_gate import Door, Gate, RefusedError, understood
from fbi.ai.pricing import token_cost
from fbi.ai.providers.anthropic import AnthropicProvider, build_body, limit_kind
from fbi.ai.providers.base import JsonRequest, ProviderError
from fbi.ai.user_budget import UserUsageLedger

KEY = "clave-inventada-del-laboratorio"
MODEL = "claude-opus-5-5"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["word"], "properties": {"word": {"type": "string"}}}
PLAIN: dict[str, Any] = {"model": MODEL, "max_tokens": 1000, "messages": [{"role": "user", "content": "Escribe la crónica: ¿quién llega mejor?"}]}
ANSWER = {"id": "msg_1", "model": MODEL, "stop_reason": "tool_use", "content": [{"type": "tool_use", "id": "t1", "name": "submit", "input": {"word": "alfa"}}],
          "usage": {"input_tokens": 1000, "output_tokens": 200, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}  # fmt: skip
COST = token_cost("anthropic", MODEL, input_tokens=1000, output_tokens=200)


class World:
    """The ledger, the envelope and Anthropic, as the gate meets them."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []
        self.sent: list[httpx.Request] = []
        self.before = Decimal(0)  # what this opening had spent when the gate started
        self.envelope = True
        self.ledger_down = self.ledger_full = False
        self.answer: Callable[[httpx.Request], httpx.Response] = lambda _: httpx.Response(200, json=ANSWER, headers={"request-id": "req_1", "set-cookie": "no"})

    def upstream(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        return self.answer(request)

    @contextmanager
    def connect(self) -> Iterator[Any]:
        if self.ledger_down:
            raise psycopg.OperationalError("connection refused")
        yield SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchone=lambda: (self.before + sum(r["cost"] for r in self.rows),)))

    def record(self, **row: Any) -> int:
        if self.ledger_full:
            raise psycopg.errors.InsufficientPrivilege("permission denied for table usage")
        self.rows.append(row)
        return len(self.rows)


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> World:
    world = World()
    monkeypatch.setattr(lab_gate, "UsageLedger", lambda _: world)
    monkeypatch.setattr(lab_gate, "lab_may_spend", lambda *_: world.envelope)
    return world


@pytest.fixture
def gate(world: World) -> Gate:
    settings = AiSettings(lab_keys={"anthropic": KEY}, tiers={"bulk": None, "analysis": None, "final": TierModel("anthropic", MODEL)}, base_urls={"anthropic": "https://api.anthropic.com"})
    return Gate(settings, datetime(2026, 12, 23, 18, tzinfo=UTC), Decimal(3), world.connect, httpx.MockTransport(world.upstream))


def _raw(**changes: Any) -> bytes:
    return json.dumps(PLAIN | changes).encode()


# ── what passes ──────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("native", [False, True])
@pytest.mark.parametrize("cache", [False, True])
@pytest.mark.parametrize("shared", ["", "lo común del partido"])
def test_a_question_of_the_application_goes_as_it_is_with_the_key_and_leaves_its_row(world: World, gate: Gate, native: bool, cache: bool, shared: str) -> None:
    asked = JsonRequest("Eres un cronista", "¿Quién llega mejor?", SCHEMA, "submit", max_tokens=8000, shared=shared)
    body = build_body(MODEL, asked, forced=True, effort="medium", native=native, cache=cache)
    status, headers, answer = gate.ask(json.dumps(body).encode())
    assert (status, json.loads(answer), headers) == (200, ANSWER, {"request-id": "req_1"})
    [sent] = world.sent
    assert (sent.method, str(sent.url), json.loads(sent.content)) == ("POST", "https://api.anthropic.com/v1/messages", body)
    assert sent.headers["x-api-key"] == KEY and "anthropic-beta" not in sent.headers
    [row] = world.rows
    assert (row["cost"], row["status"], row["model"], row["tier"], row["request_id"], row["error"]) == (COST, "ok", MODEL, "final", "req_1", None)
    assert (row["workspace"], row["key_label"], row["agent"], row["purpose"], row["prompt_version"]) == ("PREDIGOL-LAB", "worker-lab", "lab-gate", "other", "lab-gate-v1")
    assert (row["usage"].input_tokens, row["usage"].output_tokens) == (1000, 200) and len(row["input_hash"]) == 64


def test_a_conversation_with_a_form_filled_in_passes_too() -> None:
    turns = [{"role": "user", "content": [{"type": "text", "text": "¿Qué dice la tabla?"}]}, {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "tabla", "input": {"liga": 39}}]},
             {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": "1. Alfa"}]}]}]  # fmt: skip
    asked = _raw(messages=turns, temperature=1, stop_sequences=["FIN"], tool_choice={"type": "auto"}, tools=[{"name": "tabla", "input_schema": SCHEMA}])
    assert json.loads(understood(asked).sent()) == json.loads(asked)


WEB = {"type": "web_search_20250305", "name": "web_search"}
@pytest.mark.parametrize("raw", [
    # what the provider would run for whoever asks: a way out for what the script has read
    _raw(tools=[WEB]), _raw(tools=[{"type": "web_fetch_20250910", "name": "web_fetch"}]), _raw(tools=[{"type": "code_execution_20250825", "name": "code_execution"}]),
    _raw(tools=[{"name": "submit", "input_schema": SCHEMA}, WEB]), _raw(tools=[{**WEB, "input_schema": SCHEMA}]), _raw(mcp_servers=[{"type": "url", "url": "https://x.example", "name": "x"}]),
    _raw(container="c1"), _raw(context_management={}),
    # an address to read, a file, an image
    _raw(messages=[{"role": "user", "content": [{"type": "document", "source": {"type": "url", "url": "https://x.example/a.pdf"}}]}]),
    _raw(messages=[{"role": "user", "content": [{"type": "image", "source": {"type": "url", "url": "https://x.example/a.png"}}]}]),
    _raw(messages=[{"role": "user", "content": [{"type": "document", "source": {"type": "file", "file_id": "f1"}}]}]),
    _raw(messages=[{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "image", "source": {"type": "url", "url": "https://x.example"}}]}]}]),
    _raw(messages=[{"role": "user", "content": [{"type": "text", "text": "a", "citations": {"enabled": True}}]}]),
    # the money: how much and at what price
    _raw(max_tokens=0), _raw(max_tokens=16001), _raw(max_tokens="100"), _raw(max_tokens=True), _raw(service_tier="priority"), _raw(speed="fast"), _raw(model="claude-desconocido-9"), _raw(model="gpt-6-luna"),
    # and what is not a question
    _raw(stream=True), _raw(messages=[]), _raw(messages=[{"role": "system", "content": "a"}]), _raw(metadata={"user_id": "x"}), b"", b"{", b"[]", b"[" * 100_000, b'{"model": "claude-opus-5-5"}',
])  # fmt: skip
def test_nothing_else_does(world: World, gate: Gate, raw: bytes) -> None:
    with pytest.raises(RefusedError) as no:
        gate.ask(raw)
    assert no.value.status == 400 and json.loads(no.value.body())["type"] == "error"
    assert not world.sent and not world.rows and gate.held == 0


def test_what_is_checked_is_what_is_sent(world: World, gate: Gate) -> None:
    twice = _raw(tools=[{"name": "submit", "input_schema": SCHEMA}]).replace(b'"tools":', b'"tools": ' + json.dumps([WEB]).encode() + b', "tools":')
    assert json.loads(twice)["tools"][0]["name"] == "submit", "a reader takes the last of two fields with one name; another could take the first"
    assert gate.ask(twice)[0] == 200
    assert b"web_search" not in world.sent[0].content


# ── the money ────────────────────────────────────────────────────────────────────────────────────────────────────

def _is_the_end(no: RefusedError) -> bool:
    """Whether the application's client takes it for a spent limit: it stops asking."""
    return limit_kind(httpx.Response(no.status, content=no.body())) == "workspace_limit"


def test_it_stops_before_what_the_opening_may_spend(world: World, gate: Gate) -> None:
    most = lab_gate.most_it_can_cost(understood(_raw()), understood(_raw()).sent())
    assert Decimal("0.02") < most < Decimal("0.021"), "the longest answer (1.000 tokens at 20 USD a million) and a short text"
    world.before = 3 - most
    assert gate.ask(_raw())[0] == 200, "it fits exactly"
    with pytest.raises(RefusedError, match=r"may spend 3 USD, it has spent 2\.99 and this call could cost 0\.02") as no:
        gate.ask(_raw())
    assert _is_the_end(no.value) and len(world.sent) == 1 and gate.held == 0


def test_a_text_for_the_dearest_cache_is_reserved_at_its_price() -> None:
    long = "a" * 300_000
    plain, cached = (understood(_raw(max_tokens=1, system=s)) for s in (long, [{"type": "text", "text": long, "cache_control": {"type": "ephemeral", "ttl": "1h"}}]))
    assert 1.99 < float(lab_gate.most_it_can_cost(cached, cached.sent()) / lab_gate.most_it_can_cost(plain, plain.sent())) < 2.01


def test_the_calls_on_their_way_count(world: World, gate: Gate) -> None:
    most = lab_gate.most_it_can_cost(understood(_raw()), understood(_raw()).sent())
    world.before = 3 - most * 3 / 2
    arrived, go = threading.Event(), threading.Event()

    def slow(_: httpx.Request) -> httpx.Response:
        arrived.set()
        go.wait(10)
        return httpx.Response(200, json=ANSWER)

    world.answer = slow
    first = threading.Thread(target=gate.ask, args=(_raw(),))
    first.start()
    assert arrived.wait(10) and gate.held == most
    with pytest.raises(RefusedError, match="this call could cost"):
        gate.ask(_raw())
    go.set()
    first.join(10)
    assert gate.held == 0 and len(world.rows) == 1


def test_no_more_than_four_at_once(world: World, gate: Gate) -> None:
    now, most_at_once, lock = [0], [0], threading.Lock()

    def slow(_: httpx.Request) -> httpx.Response:
        with lock:
            now[0] += 1
            most_at_once[0] = max(most_at_once[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return httpx.Response(200, json=ANSWER)

    world.answer = slow
    callers = [threading.Thread(target=gate.ask, args=(_raw(),)) for _ in range(10)]
    for caller in callers:
        caller.start()
    for caller in callers:
        caller.join(10)
    assert len(world.rows) == 10 and most_at_once[0] == lab_gate.AT_ONCE


def test_without_envelope_or_ledger_it_does_not_ask(world: World, gate: Gate) -> None:
    world.envelope = False
    with pytest.raises(RefusedError, match="no envelope") as no:
        gate.ask(_raw())
    assert _is_the_end(no.value)
    world.envelope, world.ledger_down = True, True
    with pytest.raises(RefusedError, match="the ledger does not answer") as no:
        gate.ask(_raw())
    assert no.value.status == 503 and not world.sent


def test_a_call_that_cannot_be_written_is_the_last_one(world: World, gate: Gate) -> None:
    world.ledger_full = True
    assert gate.ask(_raw())[0] == 200, "it is paid: whoever asked gets it"
    world.ledger_full = False
    with pytest.raises(RefusedError, match="could not be written in the ledger") as no:
        gate.ask(_raw())
    assert _is_the_end(no.value) and len(world.sent) == 1


@pytest.mark.parametrize(("trouble", "status", "how"), [(httpx.ReadTimeout("late"), 504, "timeout"), (httpx.ConnectError("no"), 502, "failed")])
def test_a_call_without_an_answer_counts_as_the_most_it_could_cost(world: World, gate: Gate, trouble: httpx.HTTPError, status: int, how: str) -> None:
    def broken(_: httpx.Request) -> httpx.Response:
        raise trouble

    world.answer = broken
    with pytest.raises(RefusedError) as no:
        gate.ask(_raw())
    assert no.value.status == status and world.rows[0]["status"] == how and world.rows[0]["cost"] == 0
    most = lab_gate.most_it_can_cost(understood(_raw()), understood(_raw()).sent())
    assert gate.lost == most and gate.held == 0
    world.before = 3 - most  # it would fit, but for that
    with pytest.raises(RefusedError, match="this call could cost"):
        gate.ask(_raw())


def test_what_anthropic_refuses_comes_back_as_it_says_it(world: World, gate: Gate) -> None:
    world.answer = lambda _: httpx.Response(429, json={"type": "error", "error": {"type": "rate_limit_error", "message": "slow down"}}, headers={"retry-after": "7", "request-id": "req_9"})
    status, headers, body = gate.ask(_raw())
    assert (status, headers) == (429, {"request-id": "req_9", "retry-after": "7"}) and b"slow down" in body
    assert (world.rows[0]["status"], world.rows[0]["error"], world.rows[0]["cost"]) == ("failed", "HTTP 429", 0)


# ── the door ─────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def door(tmp_path: Path, gate: Gate) -> Iterator[Door]:
    door = Door(tmp_path / "claude.sock", gate, tmp_path / "spent.json")
    thread = threading.Thread(target=door.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    thread.start()
    yield door
    door.shutdown()
    door.server_close()
    thread.join(10)


def _client(door: Door) -> httpx.HTTPTransport:
    return httpx.HTTPTransport(uds=str(door.server_address))


def test_the_client_of_the_application_finds_claude_there(world: World, door: Door, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    provider = AnthropicProvider("not-here", "http://127.0.0.1:8787", transport=_client(door))
    result = provider.complete_json(MODEL, JsonRequest("Eres un cronista", "¿Quién llega mejor?", SCHEMA, "submit", max_tokens=8000))
    assert result.data == {"word": "alfa"} and result.request_id == "req_1" and result.usage.output_tokens == 200
    assert world.sent[0].headers["x-api-key"] == KEY, "the client's own key goes nowhere"
    assert json.loads((tmp_path / "spent.json").read_text()) == {"calls": 1, "usd": f"{COST:.4f}"}
    world.before = Decimal(3)
    with pytest.raises(ProviderError) as no:
        provider.complete_json(MODEL, JsonRequest("s", "u", SCHEMA, "submit", max_tokens=8000))
    assert no.value.code == "limit_reached", "and it knows that there is no more money"
    said = capsys.readouterr().out
    assert "cronista" not in said and "llega" not in said and KEY not in said and "call 1: claude-opus-5-5 ok" in said


def test_nobody_but_a_question_gets_in(world: World, door: Door) -> None:
    with httpx.Client(base_url="http://gate", transport=_client(door)) as http:
        for path in ("/v1/messages/batches", "/v1/models", "/v1/messages?beta=true", "/"):
            assert http.post(path, json=PLAIN).status_code == 404, path
        assert http.get("/v1/messages").status_code == 501
        assert http.post("/v1/messages", content=b"a" * (lab_gate.MAX_BODY + 1)).status_code == 413
        assert http.post("/v1/messages", content=iter([b"{}"])).status_code == 413, "in pieces, without saying how long it is"
        assert http.post("/v1/messages", json=PLAIN | {"tools": [WEB]}, headers={"anthropic-beta": "mcp-client-2025-11-20"}).status_code == 400
        assert not world.sent
        assert http.post("/v1/messages", json=PLAIN, headers={"anthropic-beta": "mcp-client-2025-11-20", "x-api-key": "otra"}).status_code == 200
    assert "anthropic-beta" not in world.sent[0].headers and world.sent[0].headers["x-api-key"] == KEY


def test_a_connection_that_is_going_to_close_says_so(door: Door) -> None:
    """The caller keeps its connection for the next question: not told, one in ten went to a door that was closing (the CI saw it once)."""
    with httpx.Client(base_url="http://gate", transport=_client(door)) as http:
        for refused in (http.post("/v1/models", json=PLAIN), http.post("/v1/messages", content=b"a" * (lab_gate.MAX_BODY + 1)), http.post("/v1/messages", content=iter([b"{}"]))):
            assert refused.headers["connection"] == "close", refused
        for _ in range(2):  # and this one stays
            assert "connection" not in http.post("/v1/messages", json=PLAIN | {"tools": [WEB]}).headers


def test_when_it_is_told_to_go_it_waits_for_the_call_on_its_way(world: World, gate: Gate, tmp_path: Path) -> None:
    door = Door(tmp_path / "claude.sock", gate)
    serving = threading.Thread(target=door.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
    serving.start()
    arrived, go = threading.Event(), threading.Event()

    def slow(_: httpx.Request) -> httpx.Response:
        arrived.set()
        go.wait(10)
        return httpx.Response(200, json=ANSWER)

    world.answer = slow

    def ask() -> None:
        with httpx.Client(base_url="http://gate", transport=_client(door)) as http:
            http.post("/v1/messages", json=PLAIN)

    asking = threading.Thread(target=ask, daemon=True)
    asking.start()
    assert arrived.wait(10)
    going = threading.Thread(target=door.finish, daemon=True)
    going.start()
    time.sleep(0.3)
    assert going.is_alive() and serving.is_alive(), "what that call costs is still to be written"
    with pytest.raises(RefusedError, match="it is closed"):
        gate.ask(_raw())
    go.set()
    going.join(10)
    serving.join(10)
    assert not serving.is_alive() and len(world.rows) == 1
    door.server_close()


def test_without_a_key_there_is_no_gate(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for value in ("", "not-here"):
        monkeypatch.setenv("FBI_AI_KEY_ANTHROPIC_LAB", value)
        assert lab_gate.main(["--socket", str(tmp_path / "claude.sock"), "--since", "2026-12-23T18:00:00Z", "--usd", "3"]) == 1
    assert "the LAB has no key" in capsys.readouterr().err and not (tmp_path / "claude.sock").exists()


# ── the other side: whoever asks through the gate does not write the row a second time ───────────────────────────

def test_a_measurement_writes_no_row_of_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    def no(*_: Any, **__: Any) -> Any:
        raise AssertionError("it tried to write")

    monkeypatch.setattr(psycopg, "connect", no)
    row: dict[str, Any] = {"at": datetime.now(UTC), "purpose": "other", "tier": "bulk", "provider": "anthropic", "model": MODEL, "usage": None, "cost": Decimal(0), "status": "ok"}
    hit: dict[str, Any] = {"at": datetime.now(UTC), "provider": "anthropic", "workspace": "PREDIGOL-LAB", "key_label": None, "kind": "workspace_limit", "http_status": 400}
    monkeypatch.setenv("FBI_AI_LEDGER", "gate")
    assert usage.UsageLedger().record(**row) == 0 and UserUsageLedger().record(**row) == 0
    usage.UsageLedger().record_limit_hit(**hit)
    monkeypatch.delenv("FBI_AI_LEDGER")
    for write in (lambda: usage.UsageLedger().record(**row), lambda: usage.UsageLedger().record_limit_hit(**hit), lambda: UserUsageLedger().record(**row)):
        with pytest.raises(AssertionError, match="it tried to write"):
            write()
