"""RP-5.3 (IA-237): the register of research, without a database - the switch, the reason a pass keeps, the row of a pass and of a match without
one, the facts of each pass and the day counted."""

from __future__ import annotations

import inspect
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.ai import collectors, cycle
from fbi.ai import coverage_registry as reg

DAY = date(2032, 8, 1)
KO = datetime(2032, 8, 1, 20, 0, tzinfo=UTC)
T0 = KO - timedelta(hours=8)


def a_pass(kind: str = "first", counts: dict[str, Any] | None = None, *, fixture: int = 7, start: datetime = T0, minutes: int = 2,
           league: int | None = 97401, tier: int | None = None) -> dict[str, Any]:
    return {"fixture_id": fixture, "day": DAY, "pass": kind, "started_at": start, "finished_at": start + timedelta(minutes=minutes),
            "kickoff_at": KO, "counts": counts or {}, "tier": tier, "provider_league_id": league}


# ── the switch ────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("value", "expected"), [(None, "off"), ("", "off"), ("off", "off"), ("1", "off"), ("true", "off"), ("shadow", "off"),
                                                 ("on", "on"), (" ON ", "on")])
def test_the_register_is_off_unless_the_line_says_on(value: str | None, expected: str) -> None:
    assert reg.mode({} if value is None else {reg.SWITCH: value}) == expected
    assert reg.SWITCH == "FBI_RESEARCH_COVERAGE" and reg.VERSION == "research-coverage-v1"


# ── why a pass did not read the web ─────────────────────────────────────────────────────────────────────────────


def test_every_word_of_the_pass_has_one_of_the_registers() -> None:
    """The barriers of ``cycle._pass`` and the reasons ``collect_web`` gives for not asking are read from their own source: a new one that the
    register does not know fails here instead of being filed under another reason."""
    in_pass = set(re.findall(r'barrier = "([a-z_]+)"', inspect.getsource(cycle._pass)))
    assert in_pass == set(reg.BARRIERS), "a barrier of the pass the register does not name (or one it names that the pass no longer says)"
    said = set(re.findall(r'out\.skipped = f?"([a-z_ {}.()]+)"', inspect.getsource(collectors.collect_web)))
    assert said == {"search_not_configured", "budget_{b.state.lower()}", "model_not_configured", "no such fixture", "budget_exa",
                    "search_failed", "cached", "invalid_output"}, said
    assert set(reg.BARRIERS.values()) | set(reg.SKIPS.values()) <= set(reg.REASONS)
    assert len(set(reg.REASONS)) == len(reg.REASONS) == 11
    assert all(re.fullmatch(r"[a-z_]{3,40}", r) for r in reg.REASONS), "the table's own check on a reason (revision 0186)"


@pytest.mark.parametrize(("barrier", "skipped", "expected"), [
    (None, None, None), (None, "cached", None),
    ("no_search_pass", None, "pasada_sin_busqueda"), ("no_allowance", None, "sin_cupo"), ("near_budget", None, "cerca_del_presupuesto"),
    ("pass_budget", None, "presupuesto_de_la_pasada"), ("research_failed", None, "busqueda_fallida"),
    ("no_allowance", "budget_exa", "sin_cupo"),
    (None, "budget_exa", "sobre_de_busquedas_agotado"), (None, "budget_stop", "presupuesto_agotado"), (None, "budget_degraded", "presupuesto_agotado"),
    (None, "search_not_configured", "busqueda_sin_configurar"), (None, "model_not_configured", "busqueda_sin_configurar"),
    (None, "search_failed", "busqueda_fallida"), (None, "no such fixture", "busqueda_fallida"), (None, "invalid_output", "busqueda_fallida"),
    (None, "ConnectError: 203.0.113.9 refused; key sk-secret", "busqueda_fallida"), ("something_new", None, "busqueda_fallida"),
])
def test_the_reason_is_a_closed_word_and_never_the_text_of_an_error(barrier: str | None, skipped: str | None, expected: str | None) -> None:
    assert reg.reason_for(barrier, skipped) == expected
    counts: dict[str, int] = {"web_asked": 0}
    reg.note(counts, barrier=barrier, skipped=skipped)
    assert counts == ({"web_asked": 0} if expected is None else {"web_asked": 0, f"search_reason_{expected}": 1})
    assert all(key == "web_asked" or key.removeprefix(reg.NOTE_PREFIX) in reg.REASONS for key in counts)


@pytest.mark.parametrize(("kind", "counts", "expected"), [
    ("first", {"web_asked": 2}, None), ("pre", {"web_searches": 1}, None), ("first", {"web_asked": 1, "search_reason_sin_cupo": 1}, None),
    ("first", {"search_reason_sin_cupo": 1}, "sin_cupo"), ("pre", {"search_reason_sobre_de_busquedas_agotado": 1}, "sobre_de_busquedas_agotado"),
    ("final", {}, "pasada_sin_busqueda"), ("final", {"marginal_saved": 1}, "pasada_sin_busqueda"),
    ("first", {"research_unserved_no_allowance": 1}, "sin_cupo"), ("pre", {"research_unserved_pass_budget": 1}, "presupuesto_de_la_pasada"),
    ("first", {"marginal_saved": 1}, "cerca_del_presupuesto"),
    ("first", {}, "motivo_no_registrado"), ("pre", {"web_asked": 0, "web_read": 0, "reviews": 3}, "motivo_no_registrado"),
    ("first", {"web_asked": True}, "motivo_no_registrado"),
])
def test_a_recorded_pass_says_why_it_did_not_search_and_never_guesses(kind: str, counts: dict[str, Any], expected: str | None) -> None:
    assert reg.reason_of(kind, counts) == expected
    assert reg.searched(counts) is (expected is None)


# ── the rows ─────────────────────────────────────────────────────────────────────────────────────────


def test_the_row_of_a_pass_that_searched_and_of_one_that_did_not() -> None:
    read = reg.of_pass(a_pass("pre", {"web_asked": 3, "web_searches": 2, "web_read": 5, "web_new": 4}), facts={"injury": 2, "news": 2})
    assert (read.pass_kind, read.searched, read.reason, read.searches, read.sources_read) == ("pre", True, None, 3, 5)
    assert read.facts == {"injury": 2, "news": 2} and read.at == T0 + timedelta(minutes=2) and read.kickoff_at == KO and read.day == DAY
    uncounted = reg.of_pass(a_pass("first", {"web_searches": 1}), facts={})
    assert uncounted.searched and uncounted.searches == 1 and uncounted.sources_read is None, "pages unknown is not zero pages"
    silent = reg.of_pass(a_pass("first", {"search_reason_sin_cupo": 1}), facts={"news": 9})
    assert (silent.searched, silent.reason, silent.searches, silent.sources_read, silent.facts) == (False, "sin_cupo", 0, 0, {})
    row = read.as_tuple(recorded_at=KO)
    assert len(row) == 13 and row[:10] == (7, DAY, "pre", "C", KO, T0 + timedelta(minutes=2), True, None, 3, 5) and row[11:] == (reg.VERSION, KO)


def test_the_level_is_the_order_of_researchs_and_a_match_of_the_register_always_had_a_market() -> None:
    from fbi.ai import research_order
    from fbi.intel import day_priority

    priority = next(league for league in range(1, 400) if day_priority.group_of(league) in research_order.A_GROUPS)
    assert reg.level(priority, None) == "A" and reg.level(97401, 1) == "B" and reg.level(97401, 2) == "B"
    assert reg.level(97401, None) == reg.level(None, 3) == "C", "never D: D is a match without a market"


def test_a_match_without_a_pass_says_whether_it_was_still_to_be_played() -> None:
    m = {"id": 9, "kickoff_at": KO, "status_group": "finished", "tier": None, "provider_league_id": 97401}
    row = reg.of_no_pass(m, day=DAY)
    assert (row.pass_kind, row.searched, row.reason, row.searches, row.sources_read, row.facts, row.at) == ("none", False, "sin_pasada", 0, 0, {}, KO)
    for status in ("postponed", "cancelled"):
        assert reg.of_no_pass({**m, "status_group": status}, day=DAY).reason == "aplazado_o_cancelado"
    assert reg.of_no_pass({**m, "status_group": "live"}, day=DAY).reason == "sin_pasada"


def test_a_fact_belongs_to_the_pass_of_its_match_in_whose_window_it_was_retrieved() -> None:
    first, pre = a_pass("first"), a_pass("pre", start=T0 + timedelta(hours=4))
    other = a_pass("first", fixture=8)
    evidence = [
        {"fixture_id": 7, "kind": "injury", "retrieved_at": T0}, {"fixture_id": 7, "kind": "injury", "retrieved_at": T0 + timedelta(minutes=2)},
        {"fixture_id": 7, "kind": "news", "retrieved_at": T0 + timedelta(minutes=1)},
        {"fixture_id": 7, "kind": "news", "retrieved_at": T0 + timedelta(hours=1)},  # between the passes: the owner's «run now», no pass's
        {"fixture_id": 7, "kind": "coach", "retrieved_at": T0 + timedelta(hours=4, minutes=1)},
        {"fixture_id": 8, "kind": "lineup", "retrieved_at": T0}, {"fixture_id": 99, "kind": "news", "retrieved_at": T0},
    ]
    assert reg.facts_of([first, pre, other], evidence) == {(7, "first"): {"injury": 2, "news": 1}, (7, "pre"): {"coach": 1},
                                                           (8, "first"): {"lineup": 1}}


# ── the day ─────────────────────────────────────────────────────────────────────────────────────────


def a_row(fixture: int, kind: str, *, searched: bool, reason: str | None = None, level: str = "C", at: datetime = T0, searches: int = 0,
          pages: int | None = 0, facts: dict[str, int] | None = None) -> dict[str, Any]:
    return {"fixture_id": fixture, "pass": kind, "level": level, "kickoff_at": KO, "at": at, "searched": searched, "reason": reason,
            "searches": searches, "sources_read": pages, "facts": facts or {}}


def test_the_rows_of_a_match_are_read_together() -> None:
    m = reg.match_of([a_row(7, "first", searched=False, reason="sin_cupo"),
                      a_row(7, "pre", searched=True, at=T0 + timedelta(hours=4), searches=3, pages=5, facts={"injury": 1, "news": 2}),
                      a_row(7, "final", searched=False, reason="pasada_sin_busqueda", at=T0 + timedelta(hours=7))])
    assert (m.searched, m.searched_at, m.searches, m.sources_read) == (True, T0 + timedelta(hours=4), 3, 5)
    assert m.facts == {"injury": 1, "news": 2} and m.reasons == ("sin_cupo", "pasada_sin_busqueda") and m.passes == ("first", "pre", "final")
    unknown = reg.match_of([a_row(7, "first", searched=True, searches=1, pages=None), a_row(7, "pre", searched=True, searches=2, pages=4)])
    assert unknown.searches == 3 and unknown.sources_read is None, "one pass that did not count its pages leaves the total unknown"
    never = reg.match_of([a_row(9, "none", searched=False, reason="sin_pasada")])
    assert (never.searched, never.searched_at, never.searches, never.sources_read, never.passes) == (False, None, 0, 0, ("none",))


def test_a_match_keeps_apart_whether_its_pass_before_kick_off_read_the_web_and_why_not_ia440() -> None:
    dawn_only = reg.match_of([a_row(7, "first", searched=True, searches=2, pages=3),
                              a_row(7, "pre", searched=False, reason="presupuesto_de_la_pasada", at=T0 + timedelta(hours=4)),
                              a_row(7, "final", searched=False, reason="pasada_sin_busqueda", at=T0 + timedelta(hours=7))])
    assert dawn_only.searched and not dawn_only.refreshed and dawn_only.refresh_reasons == ("presupuesto_de_la_pasada",)
    assert dawn_only.reasons == ("presupuesto_de_la_pasada", "pasada_sin_busqueda"), "the reasons of every pass, as before"
    again = reg.match_of([a_row(7, "first", searched=True, searches=1), a_row(7, "pre", searched=True, searches=1, at=T0 + timedelta(hours=4))])
    assert again.refreshed and again.refresh_reasons == ()
    no_pre = reg.match_of([a_row(9, "first", searched=False, reason="sin_cupo")])
    assert not no_pre.refreshed and no_pre.refresh_reasons == (), "the reason of the first pass is not the one before kick-off"


def test_the_day_counts_each_unsearched_match_once_by_the_reason_of_its_last_row() -> None:
    matches = (reg.match_of([a_row(1, "first", searched=False, reason="sin_cupo"), a_row(1, "final", searched=False, reason="pasada_sin_busqueda")]),
               reg.match_of([a_row(2, "first", searched=False, reason="sin_cupo")]),
               reg.match_of([a_row(3, "first", searched=False, reason="sin_cupo"), a_row(3, "pre", searched=True, searches=1, pages=2)]),
               reg.match_of([a_row(4, "none", searched=False, reason="sin_pasada", level="A")]))
    d = reg.Day(day=DAY, with_market=5, with_row=4, searched=1, matches=matches, missing=(77,))
    assert d.by_reason() == {"pasada_sin_busqueda": 1, "sin_cupo": 1, "sin_pasada": 1}
    assert d.by_level() == {"A": (1, 0), "C": (3, 1)} and not d.complete
    assert reg.Day(day=DAY, with_market=4, with_row=4, searched=1, matches=matches, missing=()).complete


def test_the_facts_of_a_pass_are_read_with_the_question_every_reader_of_the_evidence_asks() -> None:
    """What research v2 writes in shadow is a web row too; it is not what a pass found until ``typed_visible`` says so."""
    assert "e.origin = 'web'" in reg.EVIDENCE_SQL and "(e.subject_type IS NULL OR %(typed)s)" in reg.EVIDENCE_SQL
    assert "typed_visible(conn) if typed is None else typed" in inspect.getsource(reg.pending)
    assert "typed" not in inspect.getsource(reg.record), "the writer never chooses: it records what the gate says at that moment"


# ── what it must never become ────────────────────────────────────────────────────────────────────────────────


def test_nothing_reads_the_register_to_decide() -> None:
    """Its readers are the report, the owner's private route, its own writer in the cycle, the owner's Telegram messages of Exa's cuts (IA-402),
    which count what it says, and - the consumer the plan named for it - the loader of the content plan of six questions (RP-7.1), which asks
    whether a match was searched before a text may say so: no pick, forecast, model or page imports it."""
    src = Path(__file__).resolve().parents[2]
    readers = sorted(str(p.relative_to(src)) for root in ("src", "apps", "scripts") for p in (src / root).rglob("*.py")
                     if re.search(r"coverage_registry|ai\.research_coverage", p.read_text(encoding="utf-8")))
    assert readers == ["scripts/ia_research_coverage.py", "src/fbi/ai/coverage_registry.py", "src/fbi/ai/cycle.py", "src/fbi/ai/exa_cuts.py",
                       "src/fbi/api/contracts/research_coverage.py", "src/fbi/api/services/research_coverage.py",
                       "src/fbi/chronicle/plan_v2_inputs.py"]
    loader = (src / "src/fbi/chronicle/plan_v2_inputs.py").read_text(encoding="utf-8")
    assert set(re.findall(r"coverage_registry\.(\w+)", loader)) == {"of_fixture", "Match"}, "it asks what the register holds of one match; it never writes"
    cuts = (src / "src/fbi/ai/exa_cuts.py").read_text(encoding="utf-8")
    assert set(re.findall(r"coverage_registry\.(\w+)", cuts)) == {"day_of"}, "IA-402: the owner's messages of Exa's cuts count what it says"
    code = inspect.getsource(reg)
    assert code.count("INSERT INTO") == 1 and "UPDATE " not in code.split('"""', 2)[2] and "DELETE" not in code
    in_cycle = inspect.getsource(cycle)
    assert in_cycle.count("coverage_registry.mode() == \"on\"") == 2, "the two places of the cycle, each behind the switch"
    assert "coverage_registry" not in inspect.getsource(cycle.web_choice) and "coverage_registry" not in inspect.getsource(cycle._run)
