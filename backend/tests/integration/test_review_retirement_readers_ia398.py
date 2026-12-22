"""IA-398 on a real database: the window of AD-D11 from the owner's signature and the pairs of its population, word by word of the
protocol (``fbi.ai.review_retirement_readers``)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.ai import review_retirement as rr
from fbi.ai import review_retirement_readers as readers
from fbi.protosign import current

from .conftest import Seed

pytestmark = pytest.mark.integration

SIGNED = datetime(2026, 11, 20, 8, 53, 52, tzinfo=UTC)
EVAL = ("INSERT INTO intel.selection_evaluations (version, layer, decision_source, decision_id, fixture_id, family, taken, market_key, "
        "selection, line, kickoff_at, decided_at, settled_at, result, p_judged, seal, p_market, odds, p_close, clv, hit, log_loss, brier, "
        "market_log_loss, market_brier, price_quality, verdict, evidence_held, evidence_contradicted, evidence_unevaluable, parity, "
        "detail, input_hash) VALUES ('eval-sel-v1', %(layer)s, 'intel.decisions_v2', %(decision)s, %(fixture)s, 'core', %(taken)s, 'OU', "
        "'Over', %(line)s, %(kickoff)s, %(decided)s, %(settled)s, 'win', 0.55, 'calibrada', 0.5, %(odds)s, %(close)s, %(clv)s, 1, 0.597837, "
        "0.2025, 0.693147, 0.25, %(quality)s, %(verdict)s, 0, 0, 0, 'igual', '{}', repeat('a', 64))")
REVIEW = ("INSERT INTO ai.pick_reviews (reviewed_at, fixture_id, market_key, selection, line, engine, engine_version, input_hash, decision, "
          "confidence, output, mode, status) VALUES (%s, %s, 'OU', 'Over', %s, %s, 'review-v2', repeat('b', 64), %s, 0.5, '{}', 'shadow', %s)")


def sign(db: psycopg.Connection, at: datetime = SIGNED) -> None:
    s = current(rr.KEY)
    db.execute("INSERT INTO ai.protocol_signatures (protocol_key, protocol_version, framework, fingerprint, reason, signed_at) "
               "VALUES (%s, %s, %s, %s, %s, %s)", (s.key, s.version, s.framework, s.fingerprint,
                                                   "Aprobado por el dueño (prueba de IA-398): la comparación preregistrada", at))


_ids = iter(range(980_000, 990_000))


def selection(db: psycopg.Connection, seed: Seed, *, line: str, kickoff: datetime, taken: bool, clv: float | None,
              reviews: list[tuple[datetime, str, str, str]], layer: str = "decision-v2") -> None:
    """One selection (OU Over ``line``) evaluated by ``layer``, and its reviews: (reviewed_at, engine, decision, status)."""
    odds = Decimal("2.000")
    close = None if clv is None else Decimal(str(round((1 + clv) / 2, 6)))
    db.execute(EVAL, {"layer": layer, "decision": next(_ids), "fixture": seed.fixture_id, "taken": taken, "line": Decimal(line),
                      "kickoff": kickoff, "decided": kickoff - timedelta(hours=2), "settled": kickoff + timedelta(hours=2), "odds": odds,
                      "close": close, "clv": None if clv is None else Decimal(str(clv)),
                      "quality": "UNKNOWN" if clv is None else "GOOD", "verdict": "SIN_DATOS" if clv is None else "MERECIDO"})
    for at, engine, decision, status in reviews:
        db.execute(REVIEW, (at, seed.fixture_id, Decimal(line), engine, decision, status))


def population(db: psycopg.Connection, seed: Seed) -> None:
    day1 = datetime(2026, 11, 25, 3, 0, tzinfo=UTC)  # 24-nov in Bogotá
    day2 = datetime(2026, 12, 1, 20, 0, tzinfo=UTC)
    # in: the model reviewed it, the latest combined review is APPROVE, decision-v2 left it out
    selection(db, seed, line="0.5", kickoff=day1, taken=False, clv=0.02,
              reviews=[(day1 - timedelta(hours=9), "llm", "APPROVE", "ok"), (day1 - timedelta(hours=9), "combined", "REJECT", "ok"),
                       (day1 - timedelta(hours=3), "combined", "APPROVE", "ok")])
    # in: the combined review rejects it, decision-v2 took it
    selection(db, seed, line="1.5", kickoff=day2, taken=True, clv=-0.01,
              reviews=[(day2 - timedelta(hours=5), "llm", "REJECT", "ok"), (day2 - timedelta(hours=5), "combined", "REJECT", "ok")])
    # out: the rules alone reviewed it (no model)
    selection(db, seed, line="2.5", kickoff=day2, taken=True, clv=0.03, reviews=[(day2 - timedelta(hours=5), "combined", "APPROVE", "ok")])
    # out: the model's review failed
    selection(db, seed, line="3.5", kickoff=day2, taken=True, clv=0.03,
              reviews=[(day2 - timedelta(hours=5), "llm", "APPROVE", "failed"), (day2 - timedelta(hours=5), "combined", "APPROVE", "ok")])
    # out: reviewed before the signature (nothing before it counts)
    early = SIGNED + timedelta(hours=3)
    selection(db, seed, line="4.5", kickoff=early, taken=True, clv=0.03,
              reviews=[(SIGNED - timedelta(hours=1), "llm", "APPROVE", "ok"), (SIGNED - timedelta(hours=1), "combined", "APPROVE", "ok")])
    # out: the model reviewed it after the kick-off
    selection(db, seed, line="5.5", kickoff=day2, taken=True, clv=0.03,
              reviews=[(day2 + timedelta(minutes=5), "llm", "APPROVE", "ok"), (day2 - timedelta(hours=5), "combined", "APPROVE", "ok")])
    # out: no closing price
    selection(db, seed, line="6.5", kickoff=day2, taken=True, clv=None,
              reviews=[(day2 - timedelta(hours=5), "llm", "APPROVE", "ok"), (day2 - timedelta(hours=5), "combined", "APPROVE", "ok")])
    # out: after the window
    late = SIGNED + readers.WINDOW + timedelta(hours=1)
    selection(db, seed, line="7.5", kickoff=late, taken=True, clv=0.03,
              reviews=[(late - timedelta(hours=5), "llm", "APPROVE", "ok"), (late - timedelta(hours=5), "combined", "APPROVE", "ok")])
    # out: decision-v1's evaluation is not the new path
    selection(db, seed, line="8.5", kickoff=day2, taken=True, clv=0.03, layer="decision-v1",
              reviews=[(day2 - timedelta(hours=5), "llm", "APPROVE", "ok"), (day2 - timedelta(hours=5), "combined", "APPROVE", "ok")])


def test_without_the_owners_signature_there_is_no_window(db: psycopg.Connection, seed: Seed) -> None:
    out = readers.report(db, at=SIGNED + timedelta(days=40))
    assert out["status"] == "sin_firma" and out["verdict"] is None and out["decides"] is False


def test_the_window_is_the_four_weeks_after_the_signature_in_force(db: psycopg.Connection) -> None:
    sign(db)
    w = readers.window(db)
    assert w is not None and w.start == SIGNED and w.end == datetime(2026, 12, 18, 8, 53, 52, tzinfo=UTC)


def test_the_population_is_the_protocols_word_by_word(db: psycopg.Connection, seed: Seed) -> None:
    sign(db)
    population(db, seed)
    w = readers.window(db)
    assert w is not None
    got = readers.pairs(db, w)
    assert got == [rr.Pair(date(2026, 11, 24), 0.02, True, False), rr.Pair(date(2026, 12, 1), -0.01, False, True)]


def test_while_the_window_is_open_it_says_only_how_large_the_sample_is(db: psycopg.Connection, seed: Seed) -> None:
    sign(db)
    population(db, seed)
    out: dict[str, Any] = readers.report(db, at=SIGNED + timedelta(days=25))
    assert out["status"] == "ventana_abierta" and out["verdict"] is None
    assert (out["pairs_so_far"], out["days_so_far"]) == (2, 2)
    assert "difference" not in out and "reference" not in out


def test_once_the_window_has_closed_it_gives_the_comparison_which_decides_nothing(db: psycopg.Connection, seed: Seed) -> None:
    sign(db)
    population(db, seed)
    out = readers.report(db, at=SIGNED + readers.WINDOW)
    assert out["status"] == "ventana_cerrada" and out["verdict"] == "INSUFICIENTE" and out["decides"] is False
    assert out["n"] == 2 and out["days"] == 2 and out["discordant"] == {"only_new": 1, "only_reference": 1}
    assert out["reasons"] == [f"selections_below_{rr.MIN_SELECTIONS}", f"days_below_{rr.MIN_DAYS}"]
    assert out["window"] == {"start": SIGNED.isoformat(), "end": (SIGNED + readers.WINDOW).isoformat()}


def test_the_command_reads_on_a_read_only_connection_and_says_when_there_is_no_window(migrated_database: str,
                                                                                    capsys: pytest.CaptureFixture[str]) -> None:
    import json

    from scripts import ia_review_retire

    assert ia_review_retire.main(["--dsn", migrated_database]) == ia_review_retire.NO
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "sin_firma" and out["key"] == "AD-D11"
