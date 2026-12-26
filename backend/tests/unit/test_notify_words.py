"""UX-518: what the bot tells the owner about the system is said in his language, in his hour and with the console's own names."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from fbi.notify import service
from fbi.notify.service import failing_draft, owner_time, recovered_draft, task_name, technical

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


def test_a_task_that_never_ended_and_one_that_fails_every_time_say_what_to_do() -> None:
    hung = recovered_draft({"id": 541631, "job_type": "user_narrative", "status": "stale",
                            "last_error": "stale: no end after 40 min (pid 7); recovered by the run watchdog"})
    assert (hung.kind, hung.title, hung.dedup_key) == ("run_recovered", "Una tarea no terminó: Textos para el lector", "run:541631:stale")
    assert hung.payload["run_id"] == 541631
    assert not re.search(r"pid|watchdog|\bRun\b|UTC", hung.title + hung.body), "the machine's words stay in the ledger"
    at = datetime(2026, 12, 26, 14, 40, tzinfo=UTC)
    failing = failing_draft({"job_type": "odds_capture", "last_at": at, "last_error": "HTTP 503", "cut": False})
    assert failing.title == "Una tarea falla: Cuotas antes del partido"
    assert failing.body.startswith("Falló las últimas 3 veces; la última, el 26 dic, 9:40\u00a0a.\u00a0m. Avísale a PM.\nDetalle técnico: HTTP 503")
    cut = failing_draft({"job_type": "user_narrative", "last_at": at, "last_error": None, "cut": True})
    assert (cut.title, cut.dedup_key) == ("Una tarea se corta cada vez: Textos para el lector", "job_failing:user_narrative:2026122614")
    assert cut.body.startswith("Se cortó las últimas 3 veces")
    for draft in (hung, failing, cut):
        assert "Avísale a PM" in draft.body or "avísale a PM" in draft.body
        assert ".." not in draft.body, "«a. m.» ends the sentence by itself"
        assert draft.body.endswith("/admin/system")


def test_the_machines_words_go_last_and_cut() -> None:
    assert technical(None) == technical("") == ""
    assert technical("HTTP 503") == "\nDetalle técnico: HTTP 503"
    assert len(technical("x" * 900)) < 330
