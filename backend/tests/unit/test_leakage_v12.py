"""``leak-audit-v12`` without a database (IA-686): it says again one rule of v9, the one a gate reads, by the word of the owner; and the gate reads the newest row of a
night and rule, as it always did."""

from __future__ import annotations

from datetime import date

from fbi.ai import gate_b
from fbi.intel import cycle, leakage
from fbi.intel import leakage_v10 as v10
from fbi.intel import leakage_v11 as v11
from fbi.intel import leakage_v12 as v12


def test_it_says_again_one_rule_of_v9_and_leaves_the_other_versions_as_they_were() -> None:
    assert leakage.VERSION == "leak-audit-v9" == v12.BASE_VERSION and v12.VERSION == "leak-audit-v12" == cycle.versions()["leakage_v12"]
    assert v12.RULE in leakage.PYTHON_RULES and v12.EXPLAINED not in {*leakage.RULE_NAMES, *v10.RULE_NAMES, *v11.RULE_NAMES}
    assert not set(v12.RULE_NAMES) & set(v11.RULE_NAMES)
    for name in (*v12.RULE_NAMES, v12.OWNERS_WORD.split()[0]):
        assert name in (v12.__doc__ or "") or name in v12.OWNERS_WORD


def test_it_is_the_only_one_of_the_later_versions_a_gate_reads_and_only_that_rule() -> None:
    assert set(v12.RULE_NAMES) & set(gate_b.AUDIT_RULES) == {"slice_known"}
    assert not (set(v10.RULE_NAMES) | set(v11.RULE_NAMES)) & set(gate_b.AUDIT_RULES)
    assert v12.WINDOW == gate_b.WINDOW_DAYS and 1 < v12.AT_ONCE < v12.WINDOW


def test_the_gate_reads_the_newest_row_of_the_night_and_says_what_it_replaced() -> None:
    day = date(2026, 12, 17)
    clean = [(day, rule, "leak-audit-v9", 10, 0) for rule in gate_b.AUDIT_RULES if rule != "slice_known"]
    said = [(day, "slice_known", "leak-audit-v12", 40, 0), (day, "slice_known", "leak-audit-v9", 40, 1)]
    got = gate_b.judge_audit([day], said + clean)
    assert got.verdict == gate_b.PASS and got.detail["versions"] == ["leak-audit-v12", "leak-audit-v9"]
    assert got.detail["superseded_with_violations"] == [{"day": "2026-12-17", "rule": "slice_known", "version": "leak-audit-v9", "violations": 1}]
    still = gate_b.judge_audit([day], [(day, "slice_known", "leak-audit-v12", 40, 1), *said[1:], *clean])
    assert still.verdict == gate_b.FAIL, "what nothing explains fails as before"
