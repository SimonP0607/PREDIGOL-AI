"""RP-5.5 (IA-238): the measure of the reuse of searches (``search-reuse-v1``), pure part. The readings on the real schema are in
``tests/integration/test_search_reuse.py``."""

from __future__ import annotations

import inspect
import json
import re
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_search_reuse as script

from fbi.ai import cache, collectors, entity_research
from fbi.ai import search_reuse as reuse

T0 = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
H = timedelta(hours=1)
FAR = T0 + 40 * H
"""A kick-off forty hours after T0: T0 and the day after it are in the early bucket."""


def paid(n: int, at: datetime, *, key: str = "k1", path: str = "v1", kickoff: datetime | None = FAR, fixture: int | None = 7,
         cost: str = "0.005") -> reuse.Paid:
    return reuse.Paid(id=n, at=at, key=key, path=path, fixture_id=fixture, kickoff_at=kickoff, cost_usd=Decimal(cost))  # type: ignore[arg-type]


# ── the words of the measure are the collectors' ─────────────────────────────────────────────────────────


def test_the_validity_the_prefix_and_the_window_are_the_ones_the_research_uses() -> None:
    assert (cache.LATE_WINDOW, cache.EARLY_TTL, cache.LATE_TTL) == (collectors.LATE_WINDOW, collectors.EARLY_TTL, collectors.LATE_TTL)
    assert (cache.LATE_WINDOW, cache.EARLY_TTL, cache.LATE_TTL) == (12 * H, 24 * H, 4 * H), "the measure's words say four hours and a day"
    assert reuse.V2_PREFIX == entity_research.LEDGER_PREFIX
    assert reuse.WINDOW_DAYS == 7, "the plan's criterion: zero identical searches inside the validity in seven days"
    code = inspect.getsource(collectors.collect_web) + inspect.getsource(entity_research)
    assert code.count("ttl=LATE_TTL if late else EARLY_TTL") == 2, "what each research keeps of a paid search: the rule ``validity`` rebuilds"
    assert "input_hash=key)" in inspect.getsource(collectors.collect_web) and "input_hash=LEDGER_PREFIX + key)" in inspect.getsource(entity_research)


def test_a_payment_of_the_ledger_is_read_with_its_key_and_its_research() -> None:
    row = {"id": 5, "at": T0, "input_hash": "abc", "fixture_id": 7, "cost_usd": Decimal("0.005"), "kickoff_at": FAR}
    assert reuse.paid_of(row) == paid(5, T0, key="abc")
    v2 = reuse.paid_of({**row, "input_hash": "rk-v2:abc", "fixture_id": None, "kickoff_at": None, "cost_usd": None})
    assert (v2.key, v2.path, v2.fixture_id, v2.kickoff_at, v2.cost_usd) == ("abc", "v2", None, None, Decimal(0)), "the same key behind v2's prefix"


@pytest.mark.parametrize(("before_kickoff", "expected"), [
    (12 * H + timedelta(seconds=1), 24 * H), (12 * H, 4 * H), (H, 4 * H), (-2 * H, 4 * H), (13 * 24 * H, 24 * H)])
def test_an_answer_is_kept_a_day_or_four_hours_inside_the_last_twelve(before_kickoff: timedelta, expected: timedelta) -> None:
    assert reuse.validity(paid(1, T0, kickoff=T0 + before_kickoff)) == expected
    assert reuse.late(paid(1, T0, kickoff=T0 + before_kickoff)) is (expected == 4 * H)


def test_a_payment_whose_match_the_ledger_lost_has_no_validity() -> None:
    assert reuse.validity(paid(1, T0, kickoff=None)) is None and reuse.late(paid(1, T0, kickoff=None)) is None


# ── what a second payment of a key is ────────────────────────────────────────────────────────────────────

NEAR = T0 + 6 * H
"""A kick-off six hours after T0: T0 is in the late bucket."""


@pytest.mark.parametrize(("first", "again", "expected"), [
    # early: the answer was kept a day
    (paid(1, T0), paid(2, T0 + H), "repetida"),
    (paid(1, T0), paid(2, T0 + 24 * H - timedelta(seconds=1)), "repetida"),
    (paid(1, T0), paid(2, T0 + 24 * H), None),
    (paid(1, T0), paid(2, T0 + 30 * H), None),
    # late: four hours
    (paid(1, T0, kickoff=NEAR), paid(2, T0 + 4 * H - timedelta(seconds=1), kickoff=NEAR), "repetida"),
    (paid(1, T0, kickoff=NEAR), paid(2, T0 + 4 * H, kickoff=NEAR), None),
    # whoever paid first, v1 only asks the cache's own expiry
    (paid(1, T0, path="v2"), paid(2, T0 + 10 * H), "repetida"),
    # research v2 also judges by the kick-off its entities face now: before four hours nothing allows it, after them only a nearer match does
    (paid(1, T0), paid(2, T0 + 4 * H - timedelta(seconds=1), path="v2"), "repetida"),
    (paid(1, T0), paid(2, T0 + 4 * H, path="v2"), "por_comprobar_v2"),
    (paid(1, T0, path="v2"), paid(2, T0 + 23 * H, path="v2"), "por_comprobar_v2"),
    (paid(1, T0, path="v2"), paid(2, T0 + 24 * H, path="v2"), None),
    (paid(1, T0, kickoff=NEAR, path="v2"), paid(2, T0 + 3 * H, kickoff=NEAR, path="v2"), "repetida"),
    # one key cannot be in two buckets: under today's kick-off it is, so the match was moved since
    (paid(1, T0, kickoff=T0 + 13 * H), paid(2, T0 + 2 * H, kickoff=T0 + 13 * H), "saque_cambiado"),
    # the ledger lost the match: nothing is assumed inside the longest validity, and nothing is a repeat after it
    (paid(1, T0, kickoff=None, fixture=None), paid(2, T0 + 5 * H), "sin_partido"),
    (paid(1, T0, kickoff=None, fixture=None), paid(2, T0 + 24 * H), None),
    (paid(1, T0), paid(2, T0 + 5 * H, kickoff=None, fixture=None), "sin_partido"),
    (paid(1, T0), paid(2, T0 + 25 * H, kickoff=None, fixture=None), None),
])
def test_a_second_payment_is_a_repeat_only_inside_the_validity_of_the_first(first: reuse.Paid, again: reuse.Paid, expected: str | None) -> None:
    assert reuse.judge(first, again) == expected


def test_only_a_repeat_fails_the_criterion_and_what_cannot_be_settled_is_never_called_clean() -> None:
    assert set(reuse.KINDS) == {"repetida", "por_comprobar_v2", "saque_cambiado", "sin_partido"}
    assert set(reuse.KINDS) - {"repetida"} == reuse.UNRESOLVED

    def of(*kinds: str) -> reuse.Window:
        found = tuple(reuse.Pair(kind=k, first=paid(1, T0), again=paid(2, T0 + H)) for k in kinds)  # type: ignore[arg-type]
        return reuse.Window(since=T0, until=T0 + 7 * 24 * H, paid=(), pairs=found, total=reuse.Asked(), by_pass={}, by_day={}, cache=())

    assert of().criterion_met is True
    assert of("repetida").criterion_met is False and of("repetida", "sin_partido").criterion_met is False
    for kind in sorted(reuse.UNRESOLVED):
        assert of(kind).criterion_met is None, f"{kind}: a pair waits for a person - neither met nor failed"
    both = of("repetida", "por_comprobar_v2", "repetida")
    assert len(both.repeats) == 2 and len(both.unresolved) == 1 and len(both.of("saque_cambiado")) == 0


def test_each_payment_is_compared_with_the_one_before_it_for_its_key() -> None:
    later = T0 + 60 * H
    rows = [paid(3, T0 + 2 * H), paid(1, T0), paid(2, T0 + H), paid(4, T0 + H, key="k2"), paid(5, T0 + 30 * H, key="k2", kickoff=later),
            paid(6, T0 + 31 * H, key="k2", kickoff=later), paid(7, T0 + 26 * H)]
    found = reuse.pairs(rows, since=T0)
    assert [(x.kind, x.first.id, x.again.id) for x in found] == [("repetida", 1, 2), ("repetida", 2, 3), ("repetida", 5, 6)], \
        "k1 three times in two hours is two repeats; k1 again a day after the third is none; k2 after thirty hours is none, and an hour later is one"
    assert found[0].gap == H
    # only the payments inside the window are counted; one before it can be the first of a pair
    assert [(x.first.id, x.again.id) for x in reuse.pairs(rows, since=T0 + 2 * H)] == [(2, 3), (5, 6)]
    assert reuse.pairs(rows, since=T0 + 32 * H) == []
    same_instant = [paid(2, T0), paid(1, T0)]
    assert [(x.first.id, x.again.id) for x in reuse.pairs(same_instant, since=T0)] == [(1, 2)], "two payments of one instant: by their order in the ledger"


# ── what the passes asked ────────────────────────────────────────────────────────────────────────────────


def a_pass(kind: str, counts: dict[str, Any], *, at: datetime = T0) -> dict[str, Any]:
    return {"pass": kind, "finished_at": at, "counts": counts}


def test_the_rate_is_of_what_the_passes_asked_how_much_the_cache_answered() -> None:
    a = reuse.Asked().plus({"web_asked": 3, "web_searches": 1}).plus({"web_asked": 2, "web_searches": 2}).plus({})
    assert (a.passes, a.asked, a.paid, a.reused, a.uncounted) == (3, 5, 3, 2, 0) and a.rate == pytest.approx(0.4)
    assert reuse.Asked().rate is None and reuse.Asked().plus({"web_asked": 0, "web_searches": 0}).rate is None, "nothing asked: no rate, never a zero"
    assert reuse.Asked().plus({"web_asked": 2, "web_searches": 0}).rate == 1.0


def test_a_pass_that_paid_without_counting_what_it_asked_is_left_out_of_the_rate() -> None:
    """Written before the count existed, or with research v2 instead of v1 (whose searches are the pass's and whose rate is its own)."""
    a = reuse.Asked().plus({"web_asked": 2, "web_searches": 1}).plus({"web_searches": 3})
    assert (a.passes, a.asked, a.paid, a.uncounted) == (2, 2, 1, 1) and a.rate == 0.5, "never read as «three paid of none asked»"
    v2 = reuse.Asked().plus({"web_searches": 2, "v2_demand": 5, "v2_paid": 2, "v2_reused": 4, "v2_shared": 3})
    assert (v2.v2_demand, v2.v2_paid, v2.v2_reused, v2.v2_not_asked) == (5, 2, 3, 4) and v2.v2_rate == pytest.approx(0.6)
    assert v2.rate is None and v2.uncounted == 1 and reuse.Asked().v2_rate is None
    assert reuse.Asked().plus({"web_asked": True, "web_searches": "2", "v2_demand": None}).asked == 0, "only numbers are counted"


def test_the_window_is_counted_whole_by_kind_of_pass_and_by_day_of_the_product() -> None:
    late_night = datetime(2026, 11, 21, 3, 0, tzinfo=UTC)  # 22:00 of the 20th in Bogota
    total, by_pass, by_day = reuse.asked_of([
        a_pass("first", {"web_asked": 1, "web_searches": 1}), a_pass("pre", {"web_asked": 3, "web_searches": 1}),
        a_pass("pre", {"web_asked": 2, "web_searches": 0}, at=late_night), a_pass("final", {}, at=late_night + 24 * H), a_pass("first", {"counts": 1})])
    assert (total.passes, total.asked, total.paid) == (5, 6, 2)
    assert list(by_pass) == ["final", "first", "pre"] and (by_pass["pre"].asked, by_pass["pre"].paid, by_pass["pre"].passes) == (5, 1, 2)
    assert list(by_day) == ["2026-11-20", "2026-11-21"] and by_day["2026-11-20"].asked == 6 and by_day["2026-11-21"].passes == 1
    assert reuse.asked_of([{"pass": "pre", "finished_at": T0, "counts": None}])[0].passes == 1


# ── the report ───────────────────────────────────────────────────────────────────────────────────────────


def a_window(found: tuple[reuse.Pair, ...] = (), *, payments: tuple[reuse.Paid, ...] = (), total: reuse.Asked | None = None) -> reuse.Window:
    total = total or reuse.Asked()
    return reuse.Window(since=T0, until=T0 + 7 * 24 * H, paid=payments, pairs=found, total=total, by_pass={"pre": total} if total.passes else {},
                        by_day={"2026-11-20": total} if total.passes else {},
                        cache=({"scope": "search", "rows": 9, "alive": 4, "hits": 12, "rows_hit": 5},) if total.passes else ())


def test_the_report_says_the_criterion_first_and_never_a_verdict_it_does_not_have() -> None:
    clean = script.report(a_window(payments=(paid(1, T0), paid(2, T0 + H, key="k2", path="v2")),
                                   total=reuse.Asked().plus({"web_asked": 4, "web_searches": 1})))
    assert list(clean)[:5] == ["version", "since", "until", "criterion_met", "repeats"]
    assert (clean["criterion_met"], clean["repeats"], clean["unresolved"], clean["paid_searches"]) == (True, 0, 0, 2)
    assert clean["paid_cost_usd"] == "0.01" and clean["repeats_cost_usd"] == "0" and clean["paid_by_path"] == {"v1": 1, "v2": 1} and clean["passes"]["rate"] == 0.75
    text = script.render(clean)
    assert "SE CUMPLE" in text and "NO SE CUMPLE" not in text and "respondidas por la caché 3 (75.0 %)" in text
    assert "search: 9 filas (4 vigentes) · 12 lecturas reutilizadas en 5 filas" in text and "AHORA" in text
    json.dumps(clean)

    repeat = reuse.Pair(kind="repetida", first=paid(1, T0), again=paid(2, T0 + 90 * timedelta(minutes=1), cost="0.007"))
    pending = reuse.Pair(kind="por_comprobar_v2", first=paid(3, T0, key="k9"), again=paid(4, T0 + 5 * H, key="k9", path="v2"))
    failed = script.report(a_window((repeat, pending), payments=(repeat.first, repeat.again)))
    assert (failed["criterion_met"], failed["repeats"], failed["repeats_cost_usd"], failed["unresolved"]) == (False, 1, "0.007", 1)
    assert failed["pairs_by_kind"] == {"repetida": 1, "por_comprobar_v2": 1, "saque_cambiado": 0, "sin_partido": 0}
    assert [x["kind"] for x in failed["pairs"]] == ["por_comprobar_v2", "repetida"], "the newest first"
    assert failed["pairs"][1] | {"key": ""} == {"kind": "repetida", "key": "", "first_at": T0.isoformat(), "again_at": (T0 + 1.5 * H).isoformat(),
                                               "gap_minutes": 90, "first_path": "v1", "again_path": "v1", "fixture_id": 7, "cost_usd": "0.007"}
    text = script.render(failed)
    assert "NO SE CUMPLE" in text and "[repetida dentro de la vigencia] partido 7" in text and "90 min" in text and "por comprobar: 1" in text

    waiting = script.report(a_window((pending,)))
    assert waiting["criterion_met"] is None and "SIN VEREDICTO: hay pares por comprobar" in script.render(waiting)
    assert set(script.WORDS) == set(reuse.KINDS)


def test_an_empty_window_says_there_is_nothing_to_measure_and_no_rate() -> None:
    empty = script.report(a_window())
    text = script.render(empty)
    assert empty["passes"]["rate"] is None and "nada que medir" in text and "%" not in text
    nothing_asked = script.render(script.report(a_window(total=reuse.Asked().plus({}))))
    assert "sin dato" in nothing_asked and "0.0 %" not in nothing_asked, "passes that asked nothing: no rate, never a zero"


def test_more_pairs_than_the_report_lists_are_still_counted() -> None:
    many = tuple(reuse.Pair(kind="repetida", first=paid(2 * n, T0 + n * H), again=paid(2 * n + 1, T0 + n * H + timedelta(minutes=5)))
                 for n in range(script.LISTED + 5))
    r = script.report(a_window(many, payments=tuple(x.again for x in many)))
    assert r["repeats"] == script.LISTED + 5 and len(r["pairs"]) == script.LISTED and r["paid_searches"] == script.LISTED + 5
    assert f"({script.LISTED} de {script.LISTED + 5})" in script.render(r)


# ── what it must never become ────────────────────────────────────────────────────────────────────────────


def test_the_measure_only_reads_and_nothing_that_decides_imports_it() -> None:
    src = Path(__file__).resolve().parents[2]
    for module in (reuse, script):
        body = inspect.getsource(module).split('"""', 2)[2]
        assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE)\b", body), module.__name__
    assert "default_transaction_read_only=on" in script.READ_ONLY
    tables = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+\.[a-z_]+)", inspect.getsource(reuse)))
    assert tables == {"ai.usage", "core.fixtures", "ai.fixture_passes", "ai.research_cache"}
    users = sorted(str(p.relative_to(src)) for root in ("src", "apps", "scripts") for p in (src / root).rglob("*.py")
                   if re.search(r"\bsearch_reuse\b", p.read_text(encoding="utf-8")))
    assert users == ["scripts/ia_search_reuse.py"], "a report: no pass, pick, forecast or page reads it"
    imports = {line.strip() for line in inspect.getsource(reuse).splitlines() if line.startswith(("from fbi", "import fbi"))}
    assert imports == {"from fbi.ai.cache import EARLY_TTL, LATE_TTL, LATE_WINDOW", "from fbi.ai.calendar import local_day"}, \
        "it takes the validity from the cache and the day from the calendar, and calls nothing that searches or writes"
