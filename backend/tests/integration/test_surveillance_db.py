"""RP-8.4 (tranche 2) on a real database: the scan reads what the registry has in force, reads what each calibrator said over its last 28 days, says which kinds are not
watched, and the command drafts a withdrawal once, for the owner, from a degrading version a reader covers."""

from __future__ import annotations

import argparse
import random
from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_proposals

from fbi.governance import promotions as registry
from fbi.intel import calibration
from fbi.proposals import store
from fbi.proposals import surveillance as rule
from fbi.proposals import watch as surveillance

pytestmark = pytest.mark.integration

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)


SAID: dict[str, list[calibration.Obs]] = {}


@pytest.fixture(autouse=True)
def settled(monkeypatch: pytest.MonkeyPatch) -> None:
    """The settled selections of each model, put by hand: how they are read from the picks is tested where the calibration is (``test_intel``)."""
    SAID.clear()
    monkeypatch.setattr(calibration, "load_observations", lambda conn, *, cutoff, market=None, history=None: [o for xs in SAID.values() for o in xs])


def calibrator(db: psycopg.Connection[Any], *, model: str = "poisson", matches: int = 600, off_by: float = 0.0) -> int:
    """A calibrator that leaves the probability of the model as it is, and what happened in the matches it told: ``off_by`` over what it said."""
    row = db.execute("INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash) "
                     "VALUES ('1X2', %s, 'platt', 'cal-platt-v1', %s, %s, %s, 1000, 'h') RETURNING id",
                     (model, Jsonb({"a": 0.0, "b": 1.0}), NOW - timedelta(days=20), NOW - timedelta(days=20))).fetchone()
    assert row is not None
    rng = random.Random(7)
    SAID[model] = []
    for m in range(matches):
        p, at = rng.uniform(0.2, 0.6), NOW - timedelta(hours=8 + m * 300 / matches)
        SAID[model].append(calibration.Obs(m, m, at, at + timedelta(hours=2), "1X2", model, p, p, 1.9, float(rng.random() < p + off_by), None))
    return int(row[0])


def champion(db: psycopg.Connection[Any], cid: int, model: str = "poisson", at: datetime = NOW - timedelta(days=15)) -> None:
    db.execute("INSERT INTO intel.promotions (at, entity, market_key, model_name, entity_id, from_role, to_role, gate_version, criteria, reason, decided_by) "
               "VALUES (%s, 'calibrator', '1X2', %s, %s, NULL, 'CHAMPION', 'calib-gate-v1', %s, 'first champion', 'system')", (at, model, cid, Jsonb({})))


def test_a_champion_calibrator_is_read_over_its_window_and_kept_when_it_keeps_its_word(db: psycopg.Connection[Any]) -> None:
    champion(db, calibrator(db, matches=600))
    report = surveillance.scan(db, at=NOW)
    (f,) = [x for x in report.findings if x.key == "1X2/poisson"]
    assert (f.entity_type, f.automatic, f.verdict.state) == ("calibrator", True, rule.KEEPS) and f.reading is not None and f.reading.n == 600


def test_a_small_sample_is_insufficient_and_a_degrading_calibrator_is_reported_but_not_proposed(db: psycopg.Connection[Any]) -> None:
    champion(db, calibrator(db, matches=100, off_by=0.3))
    champion(db, calibrator(db, model="elo_ologit", matches=900, off_by=0.15), model="elo_ologit")
    report = surveillance.scan(db, at=NOW)
    states = {f.key: f.verdict.state for f in report.findings if f.entity_type == "calibrator"}
    assert states == {"1X2/poisson": rule.SHORT, "1X2/elo_ologit": rule.DEGRADES}
    assert [rule.withdrawal(f) for f in report.findings if f.entity_type == "calibrator"] == [None, None], "the calibration step withdraws these by itself"


def test_a_retired_calibrator_is_not_in_force_and_so_not_watched(db: psycopg.Connection[Any]) -> None:
    cid = calibrator(db, matches=900, off_by=0.15)
    champion(db, cid)
    db.execute("INSERT INTO intel.promotions (at, entity, market_key, model_name, entity_id, from_role, to_role, gate_version, criteria, reason, decided_by) "
               "VALUES (%s, 'calibrator', '1X2', 'poisson', %s, 'CHAMPION', 'RETIRED', 'calib-gate-v1', %s, 'retired', 'system')", (NOW - timedelta(days=1), cid, Jsonb({})))
    assert [x for x in surveillance.scan(db, at=NOW).findings if x.entity_type == "calibrator"] == []


def test_the_kinds_without_a_reader_are_listed_as_not_watched_never_as_healthy(db: psycopg.Connection[Any]) -> None:
    db.execute("INSERT INTO intel.promotions (at, entity, market_key, model_name, entity_id, from_role, to_role, gate_version, criteria, reason, decided_by) "
               "VALUES (%s, 'selection_rule', '1X2', 'poisson', 7, NULL, 'CHAMPION', 'edge-gate-v1', %s, 'rule in force', 'system')", (NOW - timedelta(days=3), Jsonb({})))
    report = surveillance.scan(db, at=NOW)
    assert any(x["entity_type"] == "selection_rule" and x["key"] == "1X2/poisson" for x in report.not_watched)
    s = report.summary()
    assert s["in_force"] == s["watched"] + s["not_watched"] and s["not_watched"] >= 1


def test_the_command_drafts_one_withdrawal_for_a_degrading_version_a_reader_covers_and_registers_it_once(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db.execute("INSERT INTO intel.promotions (at, entity, market_key, model_name, entity_id, from_role, to_role, gate_version, criteria, reason, decided_by) "
               "VALUES (%s, 'selection_rule', '1X2', 'poisson', 6, NULL, 'CHAMPION', 'edge-gate-v1', %s, 'first rule', 'system'), "
               "(%s, 'selection_rule', '1X2', 'poisson', 7, 'CHAMPION', 'CHAMPION', 'edge-gate-v1', %s, 'second rule', 'system')",
               (NOW - timedelta(days=30), Jsonb({}), NOW - timedelta(days=10), Jsonb({})))
    monkeypatch.setitem(surveillance.READERS, "selection_rule", lambda conn, promotion, at: rule.Reading(900, 0.70, 0.60, None))
    monkeypatch.setattr(ia_proposals, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: NOW)}))
    monkeypatch.setattr(db, "commit", lambda: None)  # the command commits what it registers: here it stays in the test's transaction and is rolled back
    ns = argparse.Namespace(command="watch", write=False, proposal_id=None)
    plan, code = ia_proposals.run(db, ns)
    assert code == ia_proposals.OK and plan["written"] == [] and [p["target"] for p in plan["plan"]] == ["store:promotion/selection_rule/1X2/poisson"]
    ns.write = True
    done, _ = ia_proposals.run(db, ns)
    assert len([w for w in done["written"] if w is not None]) == 1
    again, _ = ia_proposals.run(db, ns)
    assert again["written"] == []
    (row,) = [r for r in store.rows(db) if r.proposal.kind == "retirada" and r.proposal.target.startswith("store:promotion/")]
    assert row.status == "pendiente_de_firma" and (row.proposal.current_version, row.proposal.proposed_version) == ("7", "6")
    assert store.summary(db)["applied_without_signature"] == 0 and registry.BY_VERSION  # nothing was applied or signed
