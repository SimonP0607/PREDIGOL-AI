"""PrediGol's bot for the readers (UX-537) without a database nor a net: its words, its migration (0210), its key and what it does with Telegram's answers. What it
understands and its accounts are in test_bot_help_centre_ux605."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

from fbi.api import bot
from fbi.api.bot import asked, person
from fbi.api.bot.texts import EN, ES
from fbi.customer import telegram
from fbi.customer.bot_help import fold
from fbi.customer.bot_say import Key, Say
from fbi.messaging import telegram as wire

ROOT = Path(__file__).resolve().parents[2]
KEY = "7654321" + ":" + "r" * 35


# ── its words ────────────────────────────────────────────────────────────────────────

def test_the_two_languages_say_the_same_things_with_the_same_gaps() -> None:
    assert ES.keys() == EN.keys()
    for name in ES:
        assert set(re.findall(r"\{(\w+)\}", ES[name])) == set(re.findall(r"\{(\w+)\}", EN[name])), name
        assert ES[name].strip() and EN[name].strip()


def test_its_words_are_a_readers() -> None:
    said = " ".join(ES.values()).lower()
    for word in ("ticket", "token", "bot de soporte", "api", "webhook", "base de datos", "servidor", "proveedor", "apuesta segura", "gana dinero", "iva"):
        assert not re.search(rf"\b{re.escape(word)}\b", said), word
    assert ES["visitor_no"] == "PrediGol no recibe apuestas y es solo para mayores de 18 años." and "Solo mayores de 18 años." in ES["description"]


def test_what_telegram_lets_each_text_measure() -> None:
    for t in (ES, EN):
        assert len(t["about"]) <= 120 and len(t["description"]) <= 512 and all(len(t[name]) <= 64 for name in t if name.endswith("_hint"))
        assert all(len(t[name]) <= 40 for name in t if name.startswith("k_")), "a button is one line"
        assert all(1 <= len(t[name]) <= 256 for name in t if name.startswith("c_"))
    assert all(re.fullmatch(r"[a-z]{1,32}", c) for c, _ in (*wire.COMMANDS, *wire.COMMANDS_EN))
    assert {c for c, _ in (*wire.COMMANDS, *wire.COMMANDS_EN)} <= bot.COMMANDS.keys(), "every command it offers is one it understands"


@pytest.mark.parametrize(("text", "goes"), [
    ("¿Hay picks hoy?", "p"), ("picks", "p"), ("picks de hoy", "p"), ("dame los picks", "p"), ("Are there any picks today?", "p"), ("today's picks", "p"),
    ("mis partidos", "g"), ("¿Qué partidos de hoy tengo?", "g"), ("my teams", "g"),
    ("¿cuándo juega mi equipo?", "g"), ("¿qué partidos hay hoy?", "d"), ("quién juega hoy", "d"), ("matches today", "d"), ("partidos de mañana", "d1"),
    ("who plays tomorrow?", "d1"), ("¿hay picks mañana?", "p"),
    ("mi membresía", "s"), ("¿Cuándo se vence mi membresía?", "s"), ("¿hasta cuándo tengo acceso?", "s"), ("when does my membership end?", "s"),
    ("¿Por qué no hay picks hoy?", None), ("¿qué es un pick?", None), ("¿cómo veo los picks de hoy?", None), ("¿cuándo termina el partido?", None),
    ("pagué y mi membresía no aparece", None), ("quiero entender un pick", None), ("what is a pick?", None)])
def test_what_is_theirs_is_answered_with_what_is_theirs(text: str, goes: str | None) -> None:
    said = fold(text)
    assert (None if asked.WHY.search(said) else next((data for data, words in asked.OWN if words.search(said)), None)) == goes


@pytest.mark.parametrize(("text", "category"), [
    ("No puedo entrar", "access"), ("Me pide un código", "access"), ("I forgot my password", "access"), ("Pagué ayer", "account"),
    ("¿Cuándo me activan la membresía?", "account"), ("My coupon does not work", "account"), ("No carga Inicio", "technical")])
def test_what_a_question_is_about(text: str, category: str) -> None:
    assert person._category(text) == category


# ── its key ──────────────────────────────────────────────────────────────────────────

def test_only_a_key_that_can_be_one_turns_it_on(monkeypatch: pytest.MonkeyPatch) -> None:
    for wrong in ("", "  ", "yes", "123:abc", KEY + " x", f"https://api.telegram.org/bot{KEY}"):
        monkeypatch.setenv(telegram.TOKEN_ENV, wrong)
        assert telegram.token() is None and wire.from_env() is None and not telegram.is_telegram(""), wrong
    monkeypatch.setenv(telegram.TOKEN_ENV, f" {KEY}\n")
    assert telegram.token() == KEY
    secret = telegram.webhook_secret(KEY)
    assert re.fullmatch(r"[A-Za-z0-9_-]{1,256}", secret) and KEY not in secret, "what Telegram accepts as a secret, and never the key"
    assert telegram.is_telegram(secret) and not telegram.is_telegram(secret[:-1]) and not telegram.is_telegram(KEY)


def test_the_key_is_known_to_what_guards_the_secrets() -> None:
    vps = ROOT / "deploy" / "vps"
    line = next(x for x in (vps / "secrets.conf").read_text(encoding="utf-8").splitlines() if x.startswith(f"{telegram.TOKEN_ENV} "))
    assert re.fullmatch(line.split()[1], KEY)
    assert f"\n{telegram.TOKEN_ENV}=\n" in (vps / "app.env.example").read_text(encoding="utf-8")
    assert f"\n  {telegram.TOKEN_ENV}: not-here\n" in (vps / "docker-compose.yml").read_text(encoding="utf-8"), "nor do the scripts and the LAB get it"


# ── Telegram's answers ───────────────────────────────────────────────────────────────

def client(*statuses: int) -> tuple[wire.Telegram, list[dict[str, Any]]]:
    sent: list[dict[str, Any]] = []
    left = list(statuses)

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        status = left.pop(0)
        if status == 0:
            raise httpx.ConnectError(f"no route to {request.url}")
        return httpx.Response(status, json={"ok": status == 200})

    return wire.Telegram(KEY, transport=httpx.MockTransport(answer)), sent


@pytest.mark.parametrize(("status", "outcome"), [(200, "sent"), (403, "stopped"), (429, "later"), (502, "later"), (0, "later"), (401, "refused")])
def test_what_became_of_a_message(status: int, outcome: str) -> None:
    out, sent = client(status)
    assert out.send(Say(5, "<b>hola</b>")) == outcome and len(sent) == 1
    assert "reply_markup" not in sent[0] and sent[0]["link_preview_options"] == {"is_disabled": True}


def test_a_format_it_refuses_goes_again_as_plain_text() -> None:
    out, sent = client(400, 200)
    assert out.send(Say(5, "<b>Simón:</b> 2 &lt; 3 &amp; ya", [[Key("Responder", data="t2:1")]])) == "sent"
    assert sent[1] == {"chat_id": 5, "text": "Simón: 2 < 3 & ya"}


def test_the_buttons_and_the_box_to_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_WEB_BASE_URL", "https://predigol.example/")
    say = Say(5, "x", [[Key("Ver", page="/picks", main=True), Key("Menú", data="m")], [Key("WhatsApp", link="https://wa.me/57")]])
    assert wire.markup(say) == {"inline_keyboard": [[{"text": "Ver", "url": "https://predigol.example/picks", "style": "success"}, {"text": "Menú", "callback_data": "m"}],
                                                    [{"text": "WhatsApp", "url": "https://wa.me/57"}]]}
    assert wire.markup(Say(5, "x", ask="Tu pregunta")) == {"force_reply": True, "input_field_placeholder": "Tu pregunta"} and wire.markup(Say(5, "x")) is None


def test_the_key_is_never_in_what_is_written_down(capsys: pytest.CaptureFixture[str]) -> None:
    for status in (0, 401, 500):
        out, _ = client(status)
        out.call("sendMessage", chat_id=5)
    said = capsys.readouterr()
    assert "telegram" in said.out + said.err and KEY not in said.out + said.err and KEY[8:] not in said.out + said.err


# ── the migration ────────────────────────────────────────────────────────────────────

def load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0210", ROOT / "migrations" / "versions" / "0210_telegram_links.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Recorder:
    def __init__(self) -> None:
        self.statements: list[str] = []

    def execute(self, sql: str) -> None:
        self.statements.append(sql)


def render(direction: str) -> list[str]:
    module, recorder = load(), Recorder()
    vars(module)["op"] = recorder
    getattr(module, direction)()
    return recorder.statements


def test_the_migration_adds_two_tables_and_one_channel() -> None:
    m = load()
    assert (m.revision, m.down_revision) == ("0210", "0209")
    statements = render("upgrade")
    assert statements[0] == "SET LOCAL lock_timeout = '10s'"
    sql = " ".join(statements)
    assert sql.count("CREATE TABLE") == 2 and "REFERENCES auth.users(id) ON DELETE RESTRICT" in sql
    assert "CHECK (channel IN ('web', 'email', 'whatsapp', 'telegram'))" in statements[-1]
    for word in ("INSERT", "UPDATE ", "DROP TABLE", "email  ", "phone", "first_name"):
        assert word not in sql, word


def test_the_downgrade_never_deletes_a_link_nor_loses_what_was_written() -> None:
    statements = render("downgrade")
    assert "WHERE chat_id IS NOT NULL" in statements[1] and "WHERE channel = 'telegram'" in statements[1] and "RAISE EXCEPTION" in statements[1]
    assert "CHECK (channel IN ('web', 'email', 'whatsapp'))" in statements[2]
    assert statements[3:] == ["DROP TABLE IF EXISTS customer.telegram_bot", "DROP TABLE IF EXISTS customer.telegram_links"]


def test_grants_sql_names_the_tables() -> None:
    grants = (ROOT / "deploy" / "vps" / "db" / "grants.sql").read_text(encoding="utf-8")
    assert "'customer.telegram_links:INSERT, UPDATE, DELETE'," in grants
    assert "'customer.telegram_links: SELECT (user_id, chat_id, linked_at, blocked_at)'" in grants, "the messenger never reads a code, nor writes there"
