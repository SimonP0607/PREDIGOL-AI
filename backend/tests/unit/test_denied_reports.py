"""RP-5.6 (IA-239): the count of the reports of absence a confirmed line-up denied (``denied-reports-v1``), pure part. The readings on the
real schema, with the real match review, are in ``tests/integration/test_denied_reports.py``."""

from __future__ import annotations

import inspect
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_denied_reports as script

from fbi.ai import denied_reports as denied
from fbi.ai import evidence
from fbi.intel import match_review

T0 = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def entry(n: int, verdict: str = "wrong", status: str = "CONFIRMED", origin: str | None = "provider", **more: Any) -> dict[str, Any]:
    return {"evidence_id": n, "verdict": verdict, "status": status, "side": "home", "kind": "injury", "assertion": "out"} \
        | ({} if origin is None else {"origin": origin}) | more


# ── the words of the measure are the ones the code that judges uses ──────────────────────────────────────


def test_the_verdicts_and_the_status_are_the_match_reviews_and_the_evidences() -> None:
    review = inspect.getsource(match_review.analyse)
    for word in sorted(denied.VERDICTS):
        assert f'"{word}"' in review, f"the match review no longer says {word!r}"
    assert '"wrong" if started and assertion == "out"' in review, "a denied report: it said he was out, and he started"
    for key in ("evidence_id", "origin", "status", "verdict"):
        assert f'"{key}":' in review, f"the review no longer keeps {key!r} of each report"
    assert "if side is None or pid is None or not lineup:" in review, "a report without a player id is never judged: what part C counts"
    decide = inspect.getsource(evidence.classify)
    assert f'("{denied.REPLACED}", "the player is in the confirmed starting line-up")' in decide
    assert frozenset({"out", "doubtful"}) == denied.NEGATIVE == evidence.NEGATIVE
    assert (denied.DENIED, denied.DOUBT_RESOLVED, denied.WINDOW_DAYS) == ("wrong", "started", 14)
    collector = inspect.getsource(__import__("fbi.ai.collectors", fromlist=["collect_provider"]).collect_provider)
    assert 'kind="lineup"' in collector and collector.index('kind="lineup"') < collector.index("refresh_statuses("), \
        "the pass that re-decides the statuses is the one that writes the line-up as evidence: what part B looks for"


# ── A: what the review judged ────────────────────────────────────────────────────────────────────────────


def test_a_review_is_read_entry_by_entry_and_what_cannot_be_read_is_counted() -> None:
    findings = {"evidence": [entry(1), entry(2, status="OUTDATED"), entry(3, "started", "PROBABLE", origin="web"), entry(4, "right"),
                             entry(5, "did_not_start"), entry(6, origin=None),
                             entry(7, "bogus"), {"verdict": "wrong", "status": "CONFIRMED"}, entry(True), entry(8, status=""), "text", None]}
    judged, unreadable = denied.judged_of(9, findings)
    assert [(j.evidence_id, j.verdict, j.status, j.origin, j.replaced) for j in judged] == [
        (1, "wrong", "CONFIRMED", "provider", False), (2, "wrong", "OUTDATED", "provider", True), (3, "started", "PROBABLE", "web", False),
        (4, "right", "CONFIRMED", "provider", False), (5, "did_not_start", "CONFIRMED", "provider", False),
        (6, "wrong", "CONFIRMED", "desconocido", False)]
    assert unreadable == 6 and {j.fixture_id for j in judged} == {9}
    empty: tuple[dict[str, Any] | None, ...] = (None, {}, {"evidence": None}, {"evidence": "x"}, {"evidence": {}}, {"missing_information": [entry(1)]})
    for nothing in empty:
        assert denied.judged_of(1, nothing) == ([], 0)


def test_a_denied_report_counts_as_replaced_only_when_it_is_outdated() -> None:
    reviews: list[tuple[int, dict[str, Any] | None]] = [
        (1, {"evidence": [entry(1), entry(2, status="OUTDATED"), entry(3, status="PROBABLE", origin="web"), entry(4, "started", "RUMOR")]}),
        (2, {"evidence": [entry(5, status="OUTDATED", origin="web"), entry(6, "started", "OUTDATED"), entry(7, "right"), entry(8, "bogus")]}),
        (3, {"evidence": [entry(9, "right"), entry(10, "did_not_start")]}), (4, None), (5, {"evidence": [entry(11, status="CONTRADICTORY")]})]
    r = denied.reviewed_of(reviews)
    assert (r.matches, r.judged, r.unreadable) == (5, 10, 1)
    assert r.denied == denied.Tally(5, 3) and (r.denied.replaced, r.denied.not_replaced) == (2, 3)
    assert r.denied_by_origin == {"provider": denied.Tally(3, 2), "web": denied.Tally(2, 1)} and list(r.denied_by_origin) == ["provider", "web"]
    assert r.doubts == denied.Tally(2, 1), "a doubt about a starter is said apart: it is not a report that proved wrong"
    assert r.matches_with_denied == 3 and r.matches_with_not_replaced == (1, 5)
    empty = denied.reviewed_of([])
    assert (empty.matches, empty.judged, empty.denied, empty.matches_with_not_replaced) == (0, 0, denied.Tally(), ())


# ── B and C ──────────────────────────────────────────────────────────────────────────────────────────────


def test_a_match_the_ai_never_passed_over_is_not_part_of_the_share() -> None:
    rows = [{"fixture_id": 1, "had_pass": True, "seen": True}, {"fixture_id": 2, "had_pass": True, "seen": False},
            {"fixture_id": 3, "had_pass": True, "seen": False}, {"fixture_id": 4, "had_pass": False, "seen": False},
            {"fixture_id": 5, "had_pass": False, "seen": True}]
    s = denied.seen_of(rows)
    assert (s.with_pass, s.seen, s.not_seen, s.without_pass) == (3, 1, 2, 2) and s.share == pytest.approx(1 / 3)
    assert denied.seen_of([]).share is None and denied.seen_of(rows[3:]).share is None, "no match with a pass: no share, never a zero"


def test_the_reports_without_an_id_are_counted_by_what_they_say_and_whether_they_still_stand() -> None:
    rows: list[dict[str, Any]] = [
        {"origin": "web", "status": "PROBABLE", "assertion": "out", "n": 4}, {"origin": "web", "status": "OUTDATED", "assertion": "out", "n": 2},
            {"origin": "web", "status": "RUMOR", "assertion": "doubtful", "n": 1}, {"origin": "web", "status": "PROBABLE", "assertion": "available", "n": 5},
            {"origin": "owner", "status": "CONFIRMED", "assertion": None, "n": 3}, {"origin": "owner", "status": "OUTDATED", "assertion": "doubtful", "n": 1}]
    u = denied.unjudged_of(rows)
    assert (u.reports, u.negative, u.standing) == (16, 8, 5) and u.by_origin == {"owner": 4, "web": 12}
    assert denied.unjudged_of([]) == denied.Unjudged(0, 0, 0, {})


# ── the indicator and the report ─────────────────────────────────────────────────────────────────────────


def a_window(reviews: Sequence[tuple[int, Mapping[str, Any] | None]], *, seen: list[dict[str, Any]] | None = None,
             unjudged: list[dict[str, Any]] | None = None) -> denied.Window:
    return denied.Window(since=T0 - timedelta(days=14), until=T0, reviewed=denied.reviewed_of(reviews), seen=denied.seen_of(seen or []),
                         unjudged=denied.unjudged_of(unjudged or []))


def test_the_indicator_is_met_only_when_matches_were_reviewed_and_no_denied_report_stands() -> None:
    assert a_window([]).criterion_met is None, "nothing reviewed: nothing is said"
    assert a_window([(1, {"evidence": []})]).criterion_met is True
    assert a_window([(1, {"evidence": [entry(1, status="OUTDATED"), entry(2, "started", "PROBABLE")]})]).criterion_met is True, \
        "a denied report that was replaced, and a doubt left as it was: the indicator is about reports that proved wrong"
    assert a_window([(1, {"evidence": [entry(1, status="OUTDATED")]}), (2, {"evidence": [entry(2)]})]).criterion_met is False


def test_the_report_says_the_indicator_first_and_never_a_verdict_it_does_not_have() -> None:
    w = a_window([(7, {"evidence": [entry(1), entry(2, status="OUTDATED"), entry(3, "started", "PROBABLE"), entry(4, "bogus")]}),
                  (8, {"evidence": [entry(5, origin="web")]})],
                 seen=[{"fixture_id": 7, "had_pass": True, "seen": True}, {"fixture_id": 8, "had_pass": True, "seen": False},
                       {"fixture_id": 9, "had_pass": False, "seen": False}],
                 unjudged=[{"origin": "web", "status": "PROBABLE", "assertion": "out", "n": 6}])
    r = script.report(w)
    json.dumps(r)
    assert list(r)[:5] == ["version", "since", "until", "criterion_met", "denied_not_replaced"]
    assert (r["criterion_met"], r["denied_not_replaced"], r["denied"]) == (False, 2, {"reports": 3, "replaced": 1, "not_replaced": 2})
    assert r["denied_by_origin"] == {"provider": {"reports": 2, "replaced": 1, "not_replaced": 1}, "web": {"reports": 1, "replaced": 0, "not_replaced": 1}}
    assert (r["matches_reviewed"], r["reports_judged"], r["entries_unreadable"], r["matches_with_not_replaced"]) == (2, 4, 1, [7, 8])
    text = script.render(r)
    assert "NO SE CUMPLE" in text and "SIN SUSTITUIR: 2" in text and "Partidos con un desmentido sin sustituir (2): 7, 8" in text
    assert "no se pudieron leer (no cuentan como veredicto): 1" in text and "(50.0 %)" in text and "(aparte: 1 partidos" in text
    assert "Dudas sobre un jugador que fue titular (no son reportes falsos): 1 · sin actualizar: 1" in text

    met = script.render(script.report(a_window([(1, {"evidence": [entry(1, status="OUTDATED")]})])))
    assert "): SE CUMPLE" in met and "NO SE CUMPLE" not in met and "sin dato" in met, "no match with a line-up and a pass: no share"
    nothing = script.render(script.report(a_window([])))
    assert "SIN DATO: ningún partido de la ventana tiene revisión" in nothing and "SE CUMPLE" not in nothing


def test_more_matches_than_the_report_lists_are_still_counted() -> None:
    many = [(n, {"evidence": [entry(n)]}) for n in range(1, script.LISTED + 6)]
    r = script.report(a_window(many))
    text = script.render(r)
    assert len(r["matches_with_not_replaced"]) == script.LISTED + 5 and f"({script.LISTED + 5}): 1, 2," in text and text.count(" …") == 1


# ── what it must never become ────────────────────────────────────────────────────────────────────────────


def test_the_measure_only_reads_matches_no_name_and_nothing_that_decides_imports_it() -> None:
    src = Path(__file__).resolve().parents[2]
    for module in (denied, script):
        body = inspect.getsource(module).split('"""', 2)[2]
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE)\b", body), module.__name__
    assert "default_transaction_read_only=on" in script.READ_ONLY
    code = inspect.getsource(denied)
    tables = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+\.[a-z_]+)", code))
    assert tables == {"intel.match_postmortems", "core.fixtures", "ai.fixture_passes", "ai.evidence", "core.fixture_lineups"}
    assert code.count("(e.subject_type IS NULL OR %(typed)s)") == 2, "the two reads of the evidence ask the one question of its readers"
    body = code.split('"""', 2)[2]
    assert "player_name" not in body and "normalize_name" not in body, "no name is matched: a report without an id is counted, never judged"
    users = sorted(str(p.relative_to(src)) for root in ("src", "apps", "scripts") for p in (src / root).rglob("*.py")
                   if re.search(r"\bdenied_reports\b", p.read_text(encoding="utf-8")))
    assert users == ["scripts/ia_denied_reports.py"], "a report: no pass, status, text, pick or page reads it"
    imports = {line.strip() for line in code.splitlines() if line.startswith(("from fbi", "import fbi"))}
    assert imports == {"from fbi.ai.gates import typed_visible"}, "it calls nothing that re-decides a status or reviews a match"
