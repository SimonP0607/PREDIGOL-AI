"""The gate of the LAB, for code that production does not have yet (SEG-037; S4, piece P6d).

WHY. The laboratory of the chronicles tries the package of a BRANCH against the real model before anybody merges it: eighteen times in two days of
December 2026, each one a copy of the branch put inside the worker, as root, with every key at its hand. Now that script runs where any measurement does
(``ssh predigol-diag measure run --lab``: no network, no key, nothing it can write) and finds Claude at an address of its own container. This program is
what answers there: production's own package, in a container beside it, for as long as the measurement lasts. It puts the key, and it answers for the money.

WHAT PASSES. ``POST /v1/messages`` with the fields of a plain question (``Question``): text goes in; text, or the fields of a schema, come out. Not a tool
that the provider runs (its web search and its web fetch would be a way out for what the script has read), not a file, not an address to read, not a header
of the script's. And what is checked is what is sent: the question is written again from what was understood, never passed on as it came.

WHAT IT COSTS. Each call leaves its row in the ledger as any other of the application (``ai.usage``: the LAB's workspace, agent ``lab-gate``), written here
and never by the script. A call is not made when it could go over what this opening may spend (``predigolctl lab open --usd N``), nor when the LAB has no
envelope left (``usage.lab_may_spend``). A call that got no answer counts as if it had cost the most it could. And if a row cannot be written, that
was the last call. (Each measurement has its own gate: of the others it counts what is written, not the calls they have on their way.)

    python -m fbi.ai.lab_gate --socket /gate/claude.sock --since 2026-12-23T18:00:00Z --usd 3

It is started by ``deploy/vps/bin/lab.sh`` and ends when it is told to (SIGTERM), after the calls that are on their way.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import signal
import socketserver
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Annotated, Any, Final, Literal

import httpx
import psycopg
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from fbi.ai.config import TIERS, AiSettings, Tier
from fbi.ai.pricing import price_of, token_cost
from fbi.ai.providers.anthropic import ANTHROPIC_VERSION, read_usage
from fbi.ai.providers.base import LlmUsage
from fbi.ai.usage import Connect, UsageLedger, lab_may_spend, ledger_connection

AGENT: Final = "lab-gate"
VERSION: Final = "lab-gate-v1"
"""The ``prompt_version`` of its rows: the gate does not know what is being tried, only that it was asked through here."""
MAX_BODY: Final = 2 << 20
MAX_OUT: Final = 16_000
"""The most tokens an answer may be asked for (the application's longest is 12,000)."""
AT_ONCE: Final = 4
"""Calls on their way at the same time: the LAB shares its limits of speed with production."""
TIMEOUT_S: Final = 300.0
KEPT_HEADERS: Final = ("request-id", "retry-after")


# ── what may be asked ────────────────────────────────────────────────────────────────────────────────────────────

class _Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, populate_by_name=True)


class Cache(_Closed):
    type: Literal["ephemeral"]
    ttl: Literal["5m", "1h"] = "5m"


class Text(_Closed):
    type: Literal["text"]
    text: str
    cache_control: Cache | None = None


class ToolUse(_Closed):
    type: Literal["tool_use"]
    id: str
    name: str
    input: dict[str, Any]


class ToolResult(_Closed):
    type: Literal["tool_result"]
    tool_use_id: str
    content: str | list[Text] = ""
    is_error: bool = False


class Message(_Closed):
    role: Literal["user", "assistant"]
    content: str | list[Annotated[Text | ToolUse | ToolResult, Field(discriminator="type")]]


class Tool(_Closed):
    """A form to fill in, which the script reads. One that the provider would run has a ``type`` of its own, and does not fit here."""

    name: str
    description: str = ""
    input_schema: dict[str, Any]
    cache_control: Cache | None = None


class Choice(_Closed):
    type: Literal["auto", "any", "tool", "none"]
    name: str | None = None
    disable_parallel_tool_use: bool | None = None


class Form(_Closed):
    type: Literal["json_schema"]
    schema_: dict[str, Any] = Field(alias="schema")


class Output(_Closed):
    effort: str | None = None
    format: Form | None = None


class Question(_Closed):
    model: str
    max_tokens: int = Field(ge=1, le=MAX_OUT)
    messages: list[Message] = Field(min_length=1)
    system: str | list[Text] | None = None
    temperature: float | None = None
    stop_sequences: list[str] | None = None
    tools: list[Tool] | None = None
    tool_choice: Choice | None = None
    output_config: Output | None = None

    def sent(self) -> bytes:
        return json.dumps(self.model_dump(exclude_unset=True, by_alias=True), ensure_ascii=False, separators=(",", ":")).encode()


class RefusedError(Exception):
    """The gate does not make this call. It is said as the API says an error, so that the script understands it as it would there."""

    def __init__(self, status: int, message: str, kind: str = "invalid_request_error") -> None:
        super().__init__(message)
        self.status, self.kind = status, kind

    def body(self) -> bytes:
        return json.dumps({"type": "error", "error": {"type": self.kind, "message": f"the gate of the LAB: {self}"}}, ensure_ascii=False).encode()


def no_money(why: str) -> RefusedError:
    """In the words with which the API says that a workspace has spent its limit (``providers.anthropic.limit_kind``): the caller stops asking."""
    return RefusedError(400, f"workspace usage limit: {why}")


def understood(raw: bytes) -> Question:
    try:
        question = Question.model_validate(json.loads(raw))
    except ValidationError as exc:
        where = sorted({".".join(str(x) for x in e["loc"][:4]) or "the question" for e in exc.errors(include_input=False)})
        raise RefusedError(400, f"this does not pass: {', '.join(where[:6])}"[:300]) from None
    except (ValueError, RecursionError):
        raise RefusedError(400, "that is not JSON") from None
    if not question.model.startswith("claude-") or not price_of("anthropic", question.model)[1]:
        raise RefusedError(400, f"the price of {question.model[:60]!r} is not known (fbi.ai.pricing)")
    return question


# ── the money ────────────────────────────────────────────────────────────────────────────────────────────────────

SPENT_SQL: Final = "SELECT COALESCE(sum(cost_usd), 0) FROM ai.usage WHERE agent = %(agent)s AND at >= %(since)s"


def most_it_can_cost(question: Question, body: bytes) -> Decimal:
    """Of a call that has not been made: its text as tokens (three bytes each, more than the usual count), written to the dearest cache if it asks for one,
    and the longest answer it allows."""
    tokens = len(body) // 3
    return token_cost("anthropic", question.model, input_tokens=tokens, output_tokens=question.max_tokens, cache_write_1h_tokens=tokens if b'"cache_control"' in body else 0)


@dataclass
class Gate:
    settings: AiSettings
    since: datetime
    """When the LAB was opened: what it has spent since then is what counts against ``usd``."""
    usd: Decimal
    connect: Connect = ledger_connection
    transport: httpx.BaseTransport | None = None
    calls: int = 0
    cost: Decimal = Decimal(0)
    """Of this gate's calls."""
    lost: Decimal = Decimal(0)
    """The most that the calls without an answer may have cost."""
    held: Decimal = Decimal(0)
    """The most that the calls on their way can cost."""
    shut: str = ""
    """Why no other call is made."""
    lock: threading.Lock = field(default_factory=threading.Lock)
    turns: threading.Semaphore = field(default_factory=lambda: threading.Semaphore(AT_ONCE))

    def ask(self, raw: bytes) -> tuple[int, dict[str, str], bytes]:
        """The answer to one question: its status, the headers that matter and its body."""
        question = understood(raw)
        body = question.sent()
        most = most_it_can_cost(question, body)
        with self.turns:
            self._hold(most)
            try:
                return self._call(question, body, most)
            finally:
                with self.lock:
                    self.held -= most

    def _hold(self, most: Decimal) -> None:
        with self.lock:
            if self.shut:
                raise no_money(self.shut)
            try:
                with self.connect() as conn:
                    allowed = lab_may_spend(conn, self.settings, datetime.now(UTC))
                    row = conn.execute(SPENT_SQL, {"agent": AGENT, "since": self.since}).fetchone()
            except psycopg.Error as exc:
                raise RefusedError(503, f"the ledger does not answer ({type(exc).__name__})", "api_error") from None
            if not allowed:
                raise no_money("the LAB has no envelope left (fbi.ai.usage.lab_may_spend)")
            gone = Decimal(row[0] if row else 0) + self.lost
            if gone + self.held + most > self.usd:
                raise no_money(f"this opening may spend {self.usd} USD, it has spent {gone:.2f} and this call could cost {most:.2f}")
            self.held += most

    def _call(self, question: Question, body: bytes, most: Decimal) -> tuple[int, dict[str, str], bytes]:
        at, started = datetime.now(UTC), time.monotonic()
        try:
            with httpx.Client(base_url=self.settings.base_urls["anthropic"], timeout=TIMEOUT_S, transport=self.transport) as http:
                r = http.post("/v1/messages", content=body, headers={"x-api-key": self.settings.lab_keys["anthropic"], "anthropic-version": ANTHROPIC_VERSION,
                                                                     "content-type": "application/json"})  # fmt: skip
        except httpx.HTTPError as exc:
            late = isinstance(exc, httpx.TimeoutException)
            with self.lock:
                self.lost += most
            self._write(question, body, at, status="timeout" if late else "failed", error=f"{type(exc).__name__}: it may have been billed")
            raise RefusedError(504 if late else 502, "Claude did not answer", "api_error") from None
        usage, cost = LlmUsage(), Decimal(0)
        with contextlib.suppress(ValueError):
            said = r.json()
            if isinstance(said, dict) and isinstance(said.get("usage"), dict):
                usage = read_usage(said["usage"], long_ttl_asked=True)
                cost = token_cost("anthropic", question.model, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens, cached_tokens=usage.cached_tokens,
                                  cache_write_5m_tokens=usage.cache_write_5m_tokens, cache_write_1h_tokens=usage.cache_write_1h_tokens, at=at)  # fmt: skip
        self._write(question, body, at, usage=usage, cost=cost, status="ok" if r.status_code == 200 else "failed", error=None if r.status_code == 200 else f"HTTP {r.status_code}",
                    latency_ms=int((time.monotonic() - started) * 1000), request_id=r.headers.get("request-id"))  # fmt: skip
        return r.status_code, {name: r.headers[name] for name in KEPT_HEADERS if name in r.headers}, r.content

    def _write(self, question: Question, body: bytes, at: datetime, *, status: str, usage: LlmUsage | None = None, cost: Decimal = Decimal(0), **more: Any) -> None:
        workspace, label = self.settings.labelled(lab=True)
        try:
            UsageLedger(self.connect).record(at=at, purpose="other", tier=self._tier(question.model), provider="anthropic", model=question.model, usage=usage, cost=cost, status=status,
                                             prompt_version=VERSION, input_hash=hashlib.sha256(body).hexdigest(), workspace=workspace, key_label=label, agent=AGENT, **more)  # fmt: skip
        except psycopg.Error as exc:
            self.shut = f"a call could not be written in the ledger ({type(exc).__name__}): that was the last one"
        with self.lock:
            self.calls += 1
            self.cost += cost
            say(f"call {self.calls}: {question.model} {status} {cost:.4f} USD, {self.cost:.4f} in all{f'. {self.shut}' if self.shut else ''}")

    def _tier(self, model: str) -> Tier:
        return next((t for t in TIERS if (tm := self.settings.tiers.get(t)) is not None and tm.model == model), "analysis")


# ── the door ─────────────────────────────────────────────────────────────────────────────────────────────────────

def say(text: str) -> None:
    print(text, flush=True)  # what docker keeps: never a word of a question or of an answer


class Door(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path: Path, gate: Gate, book: Path | None = None) -> None:
        self.gate, self.book = gate, book
        path.unlink(missing_ok=True)
        super().__init__(str(path), _Caller)
        path.chmod(0o666)  # whoever is in the script's container may ask; nobody else sees the folder

    def handle_error(self, request: Any, client_address: Any) -> None:
        say(f"a caller went away ({type(sys.exc_info()[1]).__name__})")

    def write_down(self) -> None:
        """What it has spent, where `measure` reads it."""
        if self.book is None:
            return
        with contextlib.suppress(OSError):  # the measurement ended, and its folder went with it
            new = self.book.with_suffix(".new")
            new.write_text(json.dumps({"calls": self.gate.calls, "usd": f"{self.gate.cost:.4f}"}))
            new.replace(self.book)

    def finish(self) -> None:
        """No other question, and the calls on their way are waited for: what they cost is still to be written."""
        self.gate.shut = self.gate.shut or "it is closed"
        until = time.monotonic() + TIMEOUT_S + 5
        while self.gate.held > 0 and time.monotonic() < until:
            time.sleep(0.1)
        self.shutdown()


class _Caller(BaseHTTPRequestHandler):
    server: Door
    protocol_version = "HTTP/1.1"
    timeout = 60

    def do_POST(self) -> None:
        headers: dict[str, str] = {}
        try:
            status, headers, body = self.server.gate.ask(self._question())
        except RefusedError as exc:
            status, body = exc.status, exc.body()
            say(f"refused: {exc}"[:200])
        self.server.write_down()
        if self.close_connection:
            headers = headers | {"connection": "close"}  # said, or the caller's next question goes to a door that is closing
        self.send_response(status)
        for name, value in {**headers, "content-type": "application/json", "content-length": str(len(body))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _question(self) -> bytes:
        size = self.headers.get("content-length") or ""
        if self.path != "/v1/messages":
            self.close_connection = True
            raise RefusedError(404, "only /v1/messages", "not_found_error")
        if not size.isdecimal() or int(size) > MAX_BODY:
            self.close_connection = True
            raise RefusedError(413, f"a question has its content-length, of {MAX_BODY >> 20} MB at most", "request_too_large")
        return self.rfile.read(int(size))

    def log_message(self, format: str, *args: Any) -> None:
        """Nothing: ``say`` tells what matters."""


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="The gate of the LAB: Claude for a measurement, with the key and the money kept here.")
    ap.add_argument("--socket", type=Path, required=True)
    ap.add_argument("--since", type=datetime.fromisoformat, required=True)
    ap.add_argument("--usd", type=Decimal, required=True)
    args = ap.parse_args(argv)
    settings = AiSettings.from_env()
    if settings.lab_keys.get("anthropic", "not-here") == "not-here":
        print("the LAB has no key (FBI_AI_KEY_ANTHROPIC_LAB)", file=sys.stderr)
        return 1
    os.umask(0o022)
    door = Door(args.socket, Gate(settings, args.since, args.usd), args.socket.with_name("spent.json"))
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=door.finish, daemon=True).start())
    say(f"open: up to {args.usd} USD since {args.since.isoformat()}")
    with door:
        door.serve_forever(poll_interval=0.2)
    say(f"closed: {door.gate.calls} calls, {door.gate.cost:.4f} USD")
    return 0


if __name__ == "__main__":
    sys.exit(main())
