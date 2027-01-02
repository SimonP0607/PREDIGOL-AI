"""UX-518: what the bot tells the owner about the system is said in his language, in his hour and with the console's own names."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.notify import service, words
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
    assert owner_time(datetime(2026, 9, 1, 17, 0, tzinfo=UTC)) == "1 sept, 12:00\u00a0m."


NB = "\u00a0"


def failed(job: str, *, runs: int = 4, cut: bool = False, error: str | None = "HTTP 503") -> dict[str, Any]:
    at = datetime(2026, 12, 26, 3, 40, tzinfo=UTC)  # the 25th, 10:40 p. m. for the owner
    return {"job_type": job, "runs": runs, "since": at - timedelta(minutes=90), "last_at": at, "last_error": error, "cut": cut}


def test_what_stops_is_said_by_what_his_readers_miss_and_not_by_its_name() -> None:
    """UX-603: «Las cuotas dejaron de actualizarse», since when, what they see meanwhile and whom to tell."""
    now = datetime(2026, 12, 26, 3, 45, tzinfo=UTC)
    draft = failing_draft(failed("odds_capture"), at=now)
    assert (draft.title, draft.dedup_key) == ("Las cuotas dejaron de actualizarse", "job_failing:odds_capture:2026-12-25"), "his day"
    assert draft.body.replace(NB, " ") == ("Desde las 9:10 p. m. Tus lectores ven los precios de esa hora.\n\nQué hacer: avísale a PM.\nDetalle técnico: HTTP 503")
    assert dressed("job_failing", draft.title, draft.payload) == "🔴 Las cuotas dejaron de actualizarse", "red: his readers are left without something"
    again = again_draft({"job_type": "odds_capture", "dedup_key": draft.dedup_key, "since": datetime(2026, 12, 26, 2, 10, tzinfo=UTC), "until": datetime(2026, 12, 26, 2, 22, tzinfo=UTC)})
    assert again.title == "Las cuotas ya se actualizan"
    assert again.body.replace(NB, " ") == "Estuvieron quietas 12 minutos, de 9:10 a 9:22 p. m.\n\nNo tienes que hacer nada."
    assert (again.dedup_key, again.payload["of"]) == (f"{draft.dedup_key}:again", draft.dedup_key), "written over the message that told it"


def test_any_other_task_is_told_by_its_name() -> None:
    now = datetime(2026, 12, 26, 14, 0, tzinfo=UTC)
    failing, cut = failing_draft(failed("stats_recalc"), at=now), failing_draft(failed("user_narrative", runs=3, cut=True, error=None), at=now)
    assert failing.title == "Una tarea falla: Estadísticas tras cada partido" and dressed("job_failing", "x", failing.payload) == "🟠 x"
    assert failing.body.replace(NB, " ") == "Desde ayer a las 9:10 p. m. Falló las últimas 4 veces.\n\nQué hacer: avísale a PM.\nDetalle técnico: HTTP 503"
    assert cut.title == "Una tarea se corta cada vez: Textos para el lector" and "Se cortó las últimas 3 veces." in cut.body
    for draft in (failing, cut):
        assert not re.search(r"pid|watchdog|\bRun\b|UTC|https?:", draft.title + draft.body), "the machine's words stay in the ledger, and the button leads"
        assert ".." not in draft.body, "«a. m.» ends the sentence by itself"
        assert draft.payload["buttons"] == [[["Ver el estado", "/admin/system"]]]
    again = again_draft({"job_type": "stats_recalc", "dedup_key": failing.dedup_key})
    assert (again.kind, again.title, again.body) == ("job_failing", "Ya funciona otra vez: Estadísticas tras cada partido", "No tienes que hacer nada."), "told before it kept since when"


def test_what_stops_is_a_task_of_the_console() -> None:
    assert set(words.STOPS) <= set(service.TASK_NAMES)
    for stop in words.STOPS.values():
        assert stop.means.endswith(".") and not stop.stopped.endswith(".") and not stop.works.endswith(".")


def test_what_is_told_shows_what_it_is_and_only_what_cannot_wait_sounds_at_night() -> None:
    assert dressed("payment_request_new", "Un lector avisó un pago", {}) == "👥 Un lector avisó un pago"
    assert dressed("synthetic_failed", "x", {}) == "🔴 x" and dressed("job_failing", "x", {}) == "🟠 x"
    assert dressed("job_failing", "x", {"again": True}) == dressed("synthetic_failed", "x", {"again": True}) == "🟢 x"
    assert dressed("lifecycle_daily", "Buenos días, Simón", {}) == "☀️ Buenos días, Simón"
    night, day = datetime(2026, 12, 26, 4, 0, tzinfo=UTC), datetime(2026, 12, 26, 15, 0, tzinfo=UTC)  # 11 p. m. and 10 a. m. in Bogotá
    assert quiet("payment_request_new", {}, night) and not quiet("payment_request_new", {}, day)
    assert not quiet("worker_down", {}, night) and not quiet("synthetic_failed", {}, night), "PrediGol does not work: it sounds"
    assert quiet("synthetic_failed", {"again": True}, day), "that it works again never does"
    assert all(quiet(kind, {}, day) for kind in ("release", "ai_budget", "ai_user_budget", "exa_cut")), "what is only for him to know never does"
    until = day + timedelta(hours=1)
    assert quiet("ticket_new", {}, day, until=until) and not quiet("worker_down", {}, day, until=until) and not quiet("ticket_new", {}, until, until=until), "while he asked for silence"
    assert quiet("ticket_new", {}, datetime(2026, 12, 26, 11, 59, tzinfo=UTC)) and not quiet("ticket_new", {}, datetime(2026, 12, 26, 12, 0, tzinfo=UTC)), \
        "from seven in the morning"


def test_the_machines_words_go_last_and_cut() -> None:
    assert technical(None) == technical("") == ""
    assert technical("HTTP 503") == "\nDetalle técnico: HTTP 503"
    assert len(technical("x" * 900)) < 330
