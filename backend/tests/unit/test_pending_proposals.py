"""IA-235 (RP-8.4): the block of the console with the proposals of change that wait for the owner's signature (C-11 1.6.0). Pure.

The console's reader may not import the register (``fbi.proposals`` is the owner's command's): what it repeats from it is pinned here, it holds no
statement that writes, and the contract cannot say that the console signs."""

from __future__ import annotations

import ast
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

import fbi.proposals as register
from fbi.api.contracts.intelligence import console as contract
from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.console import (
    ConsoleContract,
    PendingProposal,
    ProposalCount,
    Proposals,
    ReadFailure,
)
from fbi.api.services import pending_proposals as reader
from fbi.proposals.drafts import RETIREMENTS

BACKEND = Path(__file__).resolve().parents[2]
EXAMPLES = BACKEND / "tests" / "fixtures" / "contracts" / "intelligence" / "C-11"
AT = datetime(2026, 11, 29, 19, 30, tzinfo=UTC)
NO_DATA = Missing(missing_reason="sin_datos")


def pending(i: int, **kw: Any) -> PendingProposal:
    base: dict[str, Any] = {"id": i, "kind": "promocion_capacidad", "target": "capability:exp-e4", "current_version": "en_sombra",
                            "proposed_version": "lista_para_revision", "proposed_by": "system", "reason": "EXP-E4: veredicto de éxito; la firma del dueño decide",
                            "evidence_hash": "ab" * 32, "created_at": AT}
    return PendingProposal(**(base | kw))


def block(n_pending: int = 2, **kw: Any) -> Proposals:
    counts = {"pendiente_de_firma": n_pending, "firmada": 1, "rechazada": 0, "aplicada": 4, "revertida": 1}
    base: dict[str, Any] = {"version": "proposals-v1", "pending_total": n_pending,
                            "pending": [pending(i) for i in range(min(n_pending, contract.PROPOSALS_SHOWN), 0, -1)],
                            "oldest_pending_at": AT if n_pending else NO_DATA,
                            "counts": [ProposalCount(status=s, n=counts[s]) for s in contract.PROPOSAL_STATUSES], "successes_without_proposal": 0}
    return Proposals(**(base | kw))


# ── what the reader repeats from the register ───────────────────────────────────────────────────────────────────────────────────────────────


def test_the_reader_repeats_the_register_without_importing_it() -> None:
    tree = ast.parse((BACKEND / "src" / "fbi" / "api" / "services" / "pending_proposals.py").read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in imported if m.startswith("fbi.proposals")], "the register is the owner's command's"
    assert reader.VERSION == register.VERSION == "proposals-v1"
    assert set(reader.DESCRIPTIVE) == set(register.DESCRIPTIVE), "a descriptive experiment's success proposes nothing, here as in the register"
    assert register.TARGET.pattern == contract.PROPOSAL_TARGET_PATTERN
    assert set(contract.ProposalKind.__args__) == set(register.KINDS)  # type: ignore[attr-defined]


def test_the_five_states_are_the_ones_the_register_derives() -> None:
    p = RETIREMENTS[0]
    derived = {register.Row(1, p).status, register.Row(1, p, register.SIGNED).status, register.Row(1, p, register.REJECTED).status,
               register.Row(1, p, register.SIGNED, ("aplicada",)).status, register.Row(1, p, register.SIGNED, ("aplicada", "revertida")).status}
    assert derived == set(contract.PROPOSAL_STATUSES) and len(contract.PROPOSAL_STATUSES) == 5
    assert contract.PROPOSAL_STATUSES[0] == "pendiente_de_firma", "what the owner still has to decide comes first"
    for status in contract.PROPOSAL_STATUSES:
        assert f"'{status}'" in reader.COUNTS_SQL, status


def test_the_reader_only_reads() -> None:
    statements = (reader.PENDING_SQL, reader.OLDEST_SQL, reader.COUNTS_SQL, reader.WITHOUT_SQL)
    writes = re.compile(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|DROP|CREATE|GRANT|COPY)\b", re.IGNORECASE)
    for sql in statements:
        assert sql.strip().upper().startswith("SELECT") and not writes.search(sql)
    source = (BACKEND / "src" / "fbi" / "api" / "services" / "pending_proposals.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+", source), "no statement of the module writes"
    assert "p.evidence," not in reader.PENDING_SQL and "p.change" not in reader.PENDING_SQL, "the evidence and the change stay in the owner's command"
    assert set(reader.RELATIONS) == {"ai.change_proposals", "ai.change_signatures", "ai.change_applications", "analytics.experiment_verdicts"}


# ── the contract ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_the_block_says_what_waits_and_never_that_the_console_signs() -> None:
    b = block()
    assert b.can_sign_here is False and [p.id for p in b.pending] == [2, 1]
    dumped = json.loads(b.model_dump_json())
    assert dumped["can_sign_here"] is False and dumped["oldest_pending_at"] == "2026-11-29T19:30:00Z"
    assert "evidence" not in dumped["pending"][0] and "change" not in dumped["pending"][0], "only the digest of the evidence travels"
    with pytest.raises(ValidationError):
        block(can_sign_here=True)
    none = block(0)
    assert none.pending == [] and none.oldest_pending_at == NO_DATA and json.loads(none.model_dump_json())["oldest_pending_at"] == {"missing_reason": "sin_datos"}


@pytest.mark.parametrize(("change", "why"), [
    ({"pending_total": 3}, "pending_total is the count"),
    ({"counts": list(reversed(block().counts))}, "the five states"),
    ({"counts": block().counts[:4]}, "at least 5"),
    ({"pending": [pending(1), pending(2)]}, "the newest first"),
    ({"pending": [pending(2), pending(2)]}, "the newest first"),
    ({"pending": [pending(2)]}, "up to its limit"),
    ({"oldest_pending_at": NO_DATA}, "the oldest pending"),
])
def test_a_block_that_contradicts_itself_is_refused(change: dict[str, Any], why: str) -> None:
    with pytest.raises(ValidationError, match=why):
        block(**change)


def test_the_list_is_capped_and_the_total_says_how_many_there_are() -> None:
    many = block(57)
    assert len(many.pending) == contract.PROPOSALS_SHOWN == 20 and many.pending_total == 57 and many.counts[0].n == 57
    with pytest.raises(ValidationError):
        block(57, pending=[pending(i) for i in range(21, 0, -1)])
    with pytest.raises(ValidationError, match="the oldest pending"):
        block(0, oldest_pending_at=AT)


@pytest.mark.parametrize("bad", [{"kind": "probabilidad"}, {"target": "probability:1x2"}, {"evidence_hash": "abc"}, {"proposed_by": "agent"},
                                 {"reason": ""}, {"reason": "x" * 601}, {"id": 0}])
def test_a_pending_proposal_keeps_the_shapes_of_the_register(bad: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        pending(1, **bad)


# ── the examples ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def example(name: str) -> ConsoleContract:
    return ConsoleContract.model_validate(json.loads((EXAMPLES / f"{name}.private.json").read_text(encoding="utf-8")))


def test_the_example_shows_the_three_retirements_that_wait_with_their_real_digests() -> None:
    shown = example("en_sombra").proposals
    assert isinstance(shown, Proposals) and ConsoleContract.CONTRACT_VERSION == "1.6.0"
    by_target = {p.target: p for p in shown.pending}
    assert set(by_target) == {r.target for r in RETIREMENTS} and shown.pending_total == 3
    for draft in RETIREMENTS:
        got = by_target[draft.target]
        assert (got.kind, got.current_version, got.proposed_version, got.proposed_by, got.reason, got.evidence_hash) == (
            draft.kind, draft.current_version, draft.proposed_version, draft.proposed_by, draft.reason, draft.hash), draft.target
    assert shown.successes_without_proposal == 0 and shown.can_sign_here is False


def test_a_database_behind_the_code_gets_the_class_of_the_error_and_the_tables_that_are_missing() -> None:
    behind = example("esquema_atrasado")
    assert isinstance(behind.proposals, ReadFailure) and behind.proposals.error == "UndefinedTable"
    missing = behind.security.schema_check.missing_relations  # type: ignore[union-attr]
    assert set(reader.RELATIONS) <= set(missing) and missing == sorted(missing)


def test_an_answer_of_the_version_before_still_reads() -> None:
    before = json.loads((EXAMPLES / "anteriores" / "1.5.0" / "en_sombra.private.json").read_text(encoding="utf-8"))
    assert before["contract_version"] == "1.5.0" and "proposals" not in before
    read = ConsoleContract.model_validate({**before, "contract_version": "1.6.0"})
    assert read.proposals is None and "proposals" not in json.loads(read.model_dump_json()), "absent stays absent: the change is additive"
