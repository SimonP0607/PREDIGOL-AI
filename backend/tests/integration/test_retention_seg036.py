"""SEG-036 (H-BD-10): what the privacy text says that is not kept goes in the night's maintenance (scripts/db_maintenance.py): the IP address and the browser of an account that
was erased, and the history of accesses after twelve months."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import psycopg
import pytest
from scripts import db_maintenance

TEXTS = Path(__file__).resolve().parents[2] / "src" / "fbi" / "customer" / "texts"


@pytest.fixture(autouse=True)
def _the_owner_said_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_EVENTS_PURGE", "on")


@pytest.fixture
def backups(tmp_path: Path) -> Path:
    (tmp_path / "predigol-x.dump").write_bytes(b"x")
    (tmp_path / "predigol-x.json").write_text(json.dumps({"created_at": datetime.now(UTC).isoformat()}))
    return tmp_path


def _account(db: psycopg.Connection, name: str, status: str = "active") -> int:
    row = db.execute("INSERT INTO auth.users (email, display_name, password_hash, role, status) VALUES (%s, %s, '$argon2id$x', 'USER', %s) RETURNING id",
                     (f"{name}@example.org", name, status)).fetchone()  # fmt: skip
    assert row is not None
    return int(row[0])


def _line(db: psycopg.Connection, action: str, *, actor: int | None = None, target: int | None = None, months: int = 0) -> int:
    row = db.execute("INSERT INTO auth.audit_events (action, actor_user_id, target_user_id, email, ip, detail, at) "
                     "VALUES (%s, %s, %s, 'x@example.org', '192.0.2.7', '{\"user_agent\": \"Firefox\", \"reason\": \"r\"}', now() - make_interval(months => %s, days => 1)) RETURNING id",
                     (action, actor, target, months)).fetchone()  # fmt: skip
    assert row is not None
    return int(row[0])


def _seen(db: psycopg.Connection, line: int) -> str:
    row = db.execute("SELECT ip, detail FROM auth.audit_events WHERE id = %s", (line,)).fetchone()
    if row is None:
        return "gone"
    assert row[1]["reason"] == "r", "of a line that stays, only the address and the browser go"
    assert (row[0] is None) == ("user_agent" not in row[1])
    return "whole" if row[0] else "blank"


def test_of_an_erased_account_no_address_and_no_browser_are_left(db: psycopg.Connection, backups: Path) -> None:
    erased, other, owner = _account(db, "erased", "deleted"), _account(db, "other"), _account(db, "owner")
    lines = {
        "it signed in": _line(db, "login.succeeded", actor=erased, target=erased),
        "somebody tried to enter it": _line(db, "login.failed", target=erased),
        "the owner erased it": _line(db, "user.anonymised", actor=owner, target=erased),
        "another account": _line(db, "login.succeeded", actor=other, target=other),
        "an address without account": _line(db, "login.failed"),
    }
    assert db_maintenance.cmd_retention(db, confirm=False, backups=backups) == 0
    assert {_seen(db, n) for n in lines.values()} == {"whole"}, "a dry run changes nothing"
    assert db_maintenance.cmd_retention(db, confirm=True, backups=backups) == 0
    assert {what: _seen(db, n) for what, n in lines.items()} == {
        "it signed in": "blank", "somebody tried to enter it": "blank", "the owner erased it": "whole", "another account": "whole", "an address without account": "whole"}  # fmt: skip
    written = db.execute("SELECT rows, details->>'blank' FROM audit.storage_cleanups WHERE kind = 'retention' AND subject = 'auth.audit_events' ORDER BY id LIMIT 1").fetchone()
    assert written == (2, db_maintenance.NO_TRACE)
    assert "nothing to remove" not in str(written) and db_maintenance.cmd_retention(db, confirm=True, backups=backups) == 0, "and a second night finds nothing"


def test_the_history_of_accesses_is_kept_for_twelve_months(db: psycopg.Connection, backups: Path) -> None:
    account = _account(db, "reader")
    lines = {(action, months): _line(db, action, actor=account, target=account, months=months)
             for action in ("login.succeeded", "login.failed", "logout", "mfa.verified", "password.reset", "session.revoked", "user.role_changed", "membership.paid", "admin.message_test")
             for months in (11, 12)}  # fmt: skip
    assert db_maintenance.cmd_retention(db, confirm=True, backups=backups) == 0
    for (action, months), line in lines.items():
        access = action.split(".")[0] in ("login", "logout", "mfa", "password", "session")
        assert _seen(db, line) == ("whole" if months == 11 else "gone" if access else "blank"), (action, months)


def test_without_a_fresh_backup_or_the_word_of_the_owner_nothing_goes(db: psycopg.Connection, tmp_path: Path, backups: Path, monkeypatch: pytest.MonkeyPatch,
                                                                    capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    line = _line(db, "login.succeeded", months=13)
    assert db_maintenance.cmd_retention(db, confirm=True, backups=tmp_path / "none") == 1 and _seen(db, line) == "whole"
    for word in ("dry", "off", ""):
        monkeypatch.setenv("FBI_EVENTS_PURGE", word)
        assert db_maintenance.cmd_retention(db, confirm=True, backups=backups) == 0 and _seen(db, line) == "whole"
    assert "1 row(s) - the history of accesses older than 12 months (only counted" in capsys.readouterr().out


def test_the_rules_say_what_the_text_says() -> None:
    said = (TEXTS / "es" / "privacy.json").read_text(encoding="utf-8")
    assert "Las sesiones, hasta 90 días después de vencer; el historial de accesos, 12 meses." in said, "if the period changes in the text, it changes in RULES"
    rules = " ".join(r.where for r in db_maintenance.RULES if r.table.startswith("auth."))
    assert "interval '90 days'" in rules and rules.count("interval '12 months'") == 2
