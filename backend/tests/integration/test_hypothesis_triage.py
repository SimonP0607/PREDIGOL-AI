"""IA-670 on a real database: the rule reads what waits and what is being tested, puts away what it says with its reason and whose rule it was, leaves the owner's alone, writes
what does not change once and not every night, and what is put away comes back when the owner asks."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.research import cycle_state, evolution
from fbi.research import triage as tr

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 31, 13, tzinfo=UTC)


def propose(db: psycopg.Connection[Any], title: str, n: int | None = None, *, key: str | None = None, by: str = "system", refs: list[int] | None = None,
            finder: str | None = None, at: datetime = NOW) -> int:
    evidence = {k: v for k, v in (("n_matches", n), ("memory_refs", refs), ("pattern_version", finder)) if v is not None}
    hid = evolution.propose(db, title=title, hypothesis="h", rationale="r", evidence=evidence, proposed_by=by, at=at, key=key or f"test:{title}")
    assert hid is not None
    return hid


def owner(db: psycopg.Connection[Any]) -> int:
    row = db.execute("INSERT INTO auth.users (email, display_name, password_hash) VALUES ('triage-owner@test.local', 'Owner', '$argon2id$x') RETURNING id").fetchone()
    assert row is not None
    return int(row[0])


def line(db: psycopg.Connection[Any], hid: int) -> tuple[Any, ...]:
    row = db.execute("SELECT status, decided_at, decided_by, decision_note, stage_history FROM analytics.research_hypotheses WHERE id = %s", (hid,)).fetchone()
    assert row is not None
    return tuple(row)


def test_the_rule_reads_what_waits_and_what_is_being_tested(db: psycopg.Connection[Any]) -> None:
    a = propose(db, "Sobreestimación de empate en 1X2", 18, refs=[5, 6, 7], finder="patterns-v1", by="ai")
    b = propose(db, "Calibrar empate frente al cierre")
    done = propose(db, "Empate ya decidido", 100)
    db.execute("UPDATE analytics.research_hypotheses SET status = 'REJECTED', decided_at = now() WHERE id = %s", (done,))
    db.execute("UPDATE analytics.research_hypotheses SET status = 'ACCEPTED', decided_at = now() WHERE id = %s", (b,))
    items = {i.id: i for i in tr.read(db)}
    assert set(items) == {a, b}
    assert (items[a].n_matches, items[a].seen, items[a].finder, items[a].of_before, items[a].since) == (18, frozenset({5, 6, 7}), "patterns-v1", True, NOW)
    assert (items[b].status, items[b].n_matches, items[b].noted, items[b].reopened) == ("ACCEPTED", None, None, False)


def test_a_night_puts_away_what_the_rule_says_with_its_reason_and_whose_rule_it_was(db: psycopg.Connection[Any]) -> None:
    rep = propose(db, "Sobreestimación de empate en 1X2", 900)
    dup = propose(db, "Calibrar empate frente al cierre", 100)
    few = propose(db, "El modelo es peor que el mercado en Serie A", 47, finder="patterns-v1")
    tested = propose(db, "Las ausencias no reportadas como feature", 900, key="ai:485bcb5f89c0c1013829f3b2")
    his = propose(db, "El clima como feature de goles", by="owner")
    before = tr.untriaged(db)
    done = tr.run(db, at=NOW)
    assert done == {"experiment": 1, "keep": 2, "archive": 2, "by_rule": {"duplicada": 1, "sin_muestra": 1}}
    status, at, who, note, history = line(db, dup)
    assert (status, at, who) == ("ARCHIVED", NOW, None) and note.startswith("Por la regla que usted aprobó el 31/12/2026: ") and str(rep) in note
    assert history[-1]["by"] == "rule" and history[-1]["triage"] == {"version": "triage-v2", "destination": "archive", "group": "p_model_draw",
                                                                     "direction": "encoger_hacia_el_mercado", "rule": "duplicada", "merged_into": rep, "sample": 100}
    assert line(db, few)[0] == "ARCHIVED" and line(db, tested)[0] == "ACCEPTED" and "EXP-E10" in line(db, tested)[3]
    for hid in (rep, his):
        assert line(db, hid)[:3] == ("PROPOSED", None, None) and line(db, hid)[4][-1]["triage"]["destination"] == "keep"
    assert before == 5 and tr.untriaged(db) == 0


def test_what_does_not_change_is_written_once_and_not_every_night(db: psycopg.Connection[Any]) -> None:
    rep = propose(db, "Sobreestimación de empate en 1X2", 900)
    for night in range(3):
        assert tr.run(db, at=NOW + timedelta(days=night))["keep"] == 1
    assert len(line(db, rep)[4]) == 1
    assert tr.run(db, at=NOW + timedelta(days=32))["by_rule"] == {"sin_prueba": 1} and line(db, rep)[0] == "ARCHIVED"


def test_one_the_owner_decides_on_a_moment_before_is_left_as_he_left_it(db: psycopg.Connection[Any]) -> None:
    uid = owner(db)
    a = propose(db, "El modelo es peor que el mercado en Serie A", 47)
    items = tr.read(db)
    decisions = tr.propose(items, at=NOW)
    evolution.decide(db, a, decision="investigate", user_id=uid, note="la miro yo", at=NOW)
    assert tr.apply(db, items, decisions, at=NOW)["archive"] == 0
    assert line(db, a)[0] == "INVESTIGATING" and line(db, a)[3] == "la miro yo"


def test_what_is_put_away_comes_back_when_the_owner_asks_and_the_rule_leaves_it(db: psycopg.Connection[Any]) -> None:
    uid = owner(db)
    a = propose(db, "El modelo es peor que el mercado en Serie A", 47)
    tr.run(db, at=NOW)
    assert line(db, a)[0] == "ARCHIVED"
    tr.reopen(db, a, user_id=uid, note="quiero verla con más partidos", at=NOW + timedelta(days=1))
    status, at, who, note, history = line(db, a)
    assert (status, at, who, note) == ("PROPOSED", None, None, None) and history[-1]["by"] == uid and history[-1]["from"] == "ARCHIVED"
    for night in (1, 90):
        assert tr.run(db, at=NOW + timedelta(days=night))["archive"] == 0
    assert line(db, a)[0] == "PROPOSED"
    with pytest.raises(cycle_state.TransitionRefusedError, match="archivo"):
        tr.reopen(db, a, user_id=uid, note="otra vez", at=NOW)
