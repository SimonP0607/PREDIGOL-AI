"""UX-518: what the bot tells the owner about the system is said in his language, in his hour and with the console's own names."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fbi.notify import service
from fbi.notify.service import (
    again_draft,
    dressed,
    failing_draft,
    owner_time,
    quiet,
    task_name,
    technical,
)

WEB = Path(__file__).resolve().parents[3] / "web" / "src" / "locales" / "es" / "admin.json"


def test_each_task_is_called_as_the_console_calls_it() -> None:
    """The bot runs where the web is not: it keeps its copy of the names, and this holds the two equal."""
    if not WEB.is_file():
        pytest.skip("the web is not next to the backend")
    assert json.loads(WEB.read_text(encoding="utf-8"))["jobs"] == service.TASK_NAMES
    assert task_name("live_odds_capture") == "Cuotas en vivo"
    assert task_name("a_task_of_tomorrow") == "a task of tomorrow"


def test_the_hour_is_the_owners() -> None:
    assert owner_time(datetime(2026, 12, 26, 14, 40, tzinfo=UTC)) == "26 dic, 9:40\u00a0a.\u00a0m."
    assert owner_time(datetime(2026, 12, 26, 3, 5, tzinfo=UTC)) == "25 dic, 10:05\u00a0p.\u00a0m."
    assert owner_time(datetime(2026, 9, 1, 17, 0, tzinfo=UTC)) == "1 sept, 12:00\u00a0p.\u00a0m."


def test_a_task_that_keeps_failing_says_what_to_do_once_a_day_and_when_it_works_again() -> None:
    at = datetime(2026, 12, 26, 3, 40, tzinfo=UTC)  # the 25th, 10:40 p. m. for the owner
    failing = failing_draft({"job_type": "odds_capture", "runs": 4, "last_at": at, "last_error": "HTTP 503", "cut": False})
    assert (failing.title, failing.dedup_key) == ("Una tarea falla: Cuotas antes del partido", "job_failing:odds_capture:2026-12-25"), "his day"
    assert failing.body == "Falló las últimas 4 veces; la última, el 25 dic, 10:40\u00a0p.\u00a0m. Avísale a PM.\nDetalle técnico: HTTP 503"
    cut = failing_draft({"job_type": "user_narrative", "runs": 3, "last_at": at, "last_error": None, "cut": True})
    assert cut.title == "Una tarea se corta cada vez: Textos para el lector" and cut.body.startswith("Se cortó las últimas 3 veces")
    for draft in (failing, cut):
        assert not re.search(r"pid|watchdog|\bRun\b|UTC|https?:", draft.title + draft.body), "the machine's words stay in the ledger, and the button leads"
        assert ".." not in draft.body, "«a. m.» ends the sentence by itself"
        assert draft.payload["buttons"] == [[["Ver el estado", "/admin/system"]]]
    again = again_draft({"job_type": "odds_capture", "dedup_key": failing.dedup_key})
    assert (again.kind, again.dedup_key, again.title) == ("job_failing", f"{failing.dedup_key}:again", "Ya funciona otra vez: Cuotas antes del partido")
    assert again.payload["again"] is True


def test_what_is_told_shows_how_serious_it_is_and_only_what_cannot_wait_sounds_at_night() -> None:
    assert dressed("payment_request_new", "Un lector dice que ya pagó", {}) == "💰 Un lector dice que ya pagó"
    assert dressed("synthetic_failed", "x", {}) == "🔴 x" and dressed("job_failing", "x", {}) == "🟠 x"
    assert dressed("job_failing", "x", {"again": True}) == dressed("synthetic_failed", "x", {"again": True}) == "🟢 x"
    assert dressed("lifecycle_daily", "Buenos días, Simón", {}) == "Buenos días, Simón"
    night, day = datetime(2026, 12, 26, 4, 0, tzinfo=UTC), datetime(2026, 12, 26, 15, 0, tzinfo=UTC)  # 11 p. m. and 10 a. m. in Bogotá
    assert quiet("payment_request_new", {}, night) and not quiet("payment_request_new", {}, day)
    assert not quiet("worker_down", {}, night) and not quiet("synthetic_failed", {}, night), "PrediGol does not work: it sounds"
    assert quiet("synthetic_failed", {"again": True}, day), "that it works again never does"
    assert quiet("ticket_new", {}, datetime(2026, 12, 26, 11, 59, tzinfo=UTC)) and not quiet("ticket_new", {}, datetime(2026, 12, 26, 12, 0, tzinfo=UTC)), \
        "from seven in the morning"


def test_the_machines_words_go_last_and_cut() -> None:
    assert technical(None) == technical("") == ""
    assert technical("HTTP 503") == "\nDetalle técnico: HTTP 503"
    assert len(technical("x" * 900)) < 330
