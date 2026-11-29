"""IA-235 (RP-8.4) on a real database: the block of the console with the proposals of change that wait for the owner's signature (C-11 1.6.0).

The proposals are registered, signed and recorded here through the owner's own command and store (the test may; no route can). The block must
count them as the register does, list only the ones without a decision, never carry their evidence, and write nothing."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from scripts import ia_proposals

from fbi.api.app import create_app
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.console import PROPOSAL_STATUSES, PROPOSALS_SHOWN
from fbi.api.deps import get_db
from fbi.api.services import intelligence_console, pending_proposals
from fbi.proposals import REJECTED, SIGNED, Proposal, store
from fbi.proposals.drafts import RETIREMENTS
from fbi.research import exp_protocol, verdicts
from fbi.research.protocol import fingerprint
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration

URL = "/api/v1/admin/intelligence/console"
NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)
TABLES = ("ai.change_proposals", "ai.change_signatures", "ai.change_applications")


def threshold(i: int) -> Proposal:
    return Proposal("umbral", f"threshold:fbi.decision.policy.MIN_EV_{i}", "decision-v2.1", "decision-v2.2", {"from": 0.03, "to": 0.04, "direction": "raise"},
                    {"board": "board-v1", "sample": 400 + i, "clv_low": 0.071}, ({"table": "intel.selection_evaluations", "from": "2026-11-01", "to": "2026-12-01"},),
                    "the board supports it")


def rows(db: psycopg.Connection[Any]) -> dict[str, int]:
    return {t: int(db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]) for t in TABLES}  # type: ignore[index]


def success(db: psycopg.Connection[Any], experiment: str, verdict: str = "exito") -> None:
    figures = (-0.002, -0.005, -0.001) if verdict == "exito" else (0.02, 0.01, 0.03)
    verdicts.record(db, experiment, exp_protocol.Judgement(verdict, "con intervalo y mismo signo en las dos mitades", *figures, 1200),  # type: ignore[arg-type]
                    claimed_fingerprint=fingerprint(exp_protocol.EXPERIMENTS[experiment]), computed_at=NOW)


def test_an_empty_register_says_that_nothing_waits(db: psycopg.Connection[Any]) -> None:
    block = pending_proposals.read(db)
    assert (block.version, block.can_sign_here, block.pending_total, block.pending) == ("proposals-v1", False, 0, [])
    assert block.oldest_pending_at == Missing(missing_reason="sin_datos") and block.successes_without_proposal == 0
    assert [(c.status, c.n) for c in block.counts] == [(s, 0) for s in PROPOSAL_STATUSES]


def test_the_block_lists_what_has_no_decision_and_counts_as_the_register_does(db: psycopg.Connection[Any]) -> None:
    waiting, rejected = (store.register(db, p) for p in RETIREMENTS[:2])
    signed, applied, reverted = (store.register(db, threshold(i)) for i in (1, 2, 3))
    assert None not in (waiting, rejected, signed, applied, reverted)
    store.sign(db, rejected, decision=REJECTED, signature="Rechazo: ese escritor se conserva", seen_hash=RETIREMENTS[1].hash)  # type: ignore[arg-type]
    for i, proposal_id in ((1, signed), (2, applied), (3, reverted)):
        store.sign(db, proposal_id, decision=SIGNED, signature="Firmo el cambio de umbral", seen_hash=threshold(i).hash)  # type: ignore[arg-type]
    for proposal_id in (applied, reverted):
        store.record(db, proposal_id, kind="aplicada", note="encendida la versión nueva")  # type: ignore[arg-type]
    store.record(db, reverted, kind="revertida", note="vuelta a la versión anterior")  # type: ignore[arg-type]
    before = rows(db)

    block = pending_proposals.read(db)
    by_status = {c.status: c.n for c in block.counts}
    assert by_status == {**dict.fromkeys(PROPOSAL_STATUSES, 0), **store.summary(db)["by_status"]}, "the register's own count, state by state"
    assert by_status == {"pendiente_de_firma": 1, "firmada": 1, "rechazada": 1, "aplicada": 1, "revertida": 1}
    assert [p.id for p in block.pending] == [waiting] and block.pending_total == 1, "only the one nobody decided"
    shown, draft = block.pending[0], RETIREMENTS[0]
    assert (shown.kind, shown.target, shown.current_version, shown.proposed_version, shown.proposed_by, shown.reason, shown.evidence_hash) == (
        draft.kind, draft.target, draft.current_version, draft.proposed_version, draft.proposed_by, draft.reason.strip(), draft.hash)
    assert block.oldest_pending_at == shown.created_at
    assert rows(db) == before, "reading the block writes nothing"


def test_the_indicator_is_the_successes_without_a_proposal_as_the_owners_command_counts_them(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(db, "commit", lambda: None)  # the owner's command commits what it registers: here it stays in the test's transaction
    success(db, "EXP-E1")
    success(db, "EXP-E7")                       # descriptive: its table is measured, not won
    success(db, "EXP-E3", "abandono")
    assert pending_proposals.read(db).successes_without_proposal == 1
    plan, _ = ia_proposals.run(db, argparse.Namespace(command="verdicts", write=False, proposal_id=None))
    assert plan["successes_without_a_proposal"] == 1, "the same figure the owner's command gives"
    done, _ = ia_proposals.run(db, argparse.Namespace(command="verdicts", write=True, proposal_id=None))
    assert len([w for w in done["written"] if w is not None]) == 1
    block = pending_proposals.read(db)
    assert block.successes_without_proposal == 0 and [p.target for p in block.pending] == ["capability:exp-e1"]
    assert block.pending[0].proposed_by == "system" and block.pending[0].kind == "promocion_capacidad"
    success(db, "EXP-E1", "abandono")           # a newer verdict that is no longer a success
    success(db, "EXP-E2")
    assert pending_proposals.read(db).successes_without_proposal == 1, "the new success of EXP-E2; EXP-E1 no longer counts either way"


INSERT_PROPOSAL = ("INSERT INTO ai.change_proposals (created_at, version, kind, target, current_version, proposed_version, rollback_to, change, evidence, evidence_refs, "
                   "evidence_hash, proposed_by, reason) VALUES (%s, 'proposals-v1', 'peso_fuente', %s, 'w1', 'w2', 'w1', %s, %s, %s, %s, 'owner', 'peso nuevo') RETURNING id")


def weight(db: psycopg.Connection[Any], i: int, at: datetime) -> int:
    row = db.execute(INSERT_PROPOSAL, (at, f"source:fuente_{i}", Jsonb({"from": 1, "to": 2}), Jsonb({"sample": i + 1}), Jsonb([{"table": "intel.source_stats"}]),
                                       f"{i:064x}")).fetchone()
    assert row is not None
    return int(row[0])


def test_the_list_carries_the_twenty_newest_and_the_total_says_how_many_wait(db: psycopg.Connection[Any]) -> None:
    decided = weight(db, 900, NOW - timedelta(days=30))                      # an older proposal the owner already rejected
    db.execute("INSERT INTO ai.change_signatures (proposal_id, evidence_hash, decision, signed_by, signature) VALUES (%s, %s, 'rechazada', 'owner', 'Rechazo este peso')",
               (decided, f"{900:064x}"))
    only_decided = pending_proposals.read(db)
    assert only_decided.pending_total == 0 and only_decided.oldest_pending_at == Missing(missing_reason="sin_datos"), "a decided proposal does not wait"
    assert {c.status: c.n for c in only_decided.counts}["rechazada"] == 1
    for i in range(PROPOSALS_SHOWN + 3):
        weight(db, i, NOW + timedelta(minutes=i))
    block = pending_proposals.read(db)
    assert block.pending_total == PROPOSALS_SHOWN + 3 and len(block.pending) == PROPOSALS_SHOWN
    assert [p.target for p in block.pending][:2] == ["source:fuente_22", "source:fuente_21"], "the newest first"
    assert block.oldest_pending_at == NOW, "the oldest one that WAITS: outside the list but not forgotten, and never the older one already decided"


def test_the_console_answers_with_the_block_and_a_database_without_the_register_is_told(db: psycopg.Connection[Any]) -> None:
    intelligence_console.clear_cache()
    store.register(db, RETIREMENTS[0])
    before = rows(db)
    app = signed_in(create_app(), "SUPER_ADMIN")
    app.dependency_overrides[get_db] = lambda: db
    http = TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)
    data = http.get(URL).json()["data"]
    assert data["contract_version"] == "1.6.0"
    block = data["proposals"]
    assert block["can_sign_here"] is False and block["pending_total"] == 1 and block["counts"][0] == {"status": "pendiente_de_firma", "n": 1}
    assert set(block["pending"][0]) == {"id", "kind", "target", "current_version", "proposed_version", "proposed_by", "reason", "evidence_hash", "created_at"}, (
        "the evidence and the change stay in the owner's command")
    assert block["pending"][0]["evidence_hash"] == RETIREMENTS[0].hash and rows(db) == before
    assert not set(pending_proposals.RELATIONS) & set(data["security"]["schema_check"]["missing_relations"])

    db.execute("DROP TABLE ai.change_applications, ai.change_signatures, ai.change_proposals CASCADE")  # rolled back with the test's transaction
    intelligence_console.clear_cache()
    answer = http.get(URL)
    assert answer.status_code == 200, answer.text
    behind = answer.json()["data"]
    assert behind["proposals"] == {"read_failed": True, "error": "UndefinedTable"}
    assert {"ai.change_proposals", "ai.change_signatures", "ai.change_applications"} <= set(behind["security"]["schema_check"]["missing_relations"])
    assert "shadow" in behind and "parlay_door" in behind, "the rest of the console is still read"
    intelligence_console.clear_cache()
