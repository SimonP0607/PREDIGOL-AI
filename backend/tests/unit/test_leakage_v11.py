"""``leak-audit-v11`` without a database (IA-662, ``fbi.intel.leakage_v11``): it says again two rules of v9 and leaves v9 as it was; nothing a gate reads is among them;
and what the two statements keep of v9's is v9's, word for word."""

from __future__ import annotations

import re

from fbi.ai import gate_b
from fbi.intel import cycle, leakage, tactics
from fbi.intel import leakage_v10 as v10
from fbi.intel import leakage_v11 as v11


def flat(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def test_v9_is_the_audit_v11_says_again_and_it_is_untouched() -> None:
    assert leakage.VERSION == "leak-audit-v9" == v11.BASE_VERSION == v10.BASE_VERSION
    assert v11.VERSION == "leak-audit-v11" and cycle.versions()["leakage_v11"] == v11.VERSION
    said_again = [rule for rule, _companion, _sql in v11.RULES]
    companions = [companion for _rule, companion, _sql in v11.RULES]
    assert said_again == ["scenarios_known", "tactics_known"] and set(said_again) <= set(leakage.RULE_NAMES), "the two it says again are v9's"
    assert not set(companions) & (set(leakage.RULE_NAMES) | set(v10.RULE_NAMES)), "and what it explains is counted under a name of its own"
    assert v11.RULE_NAMES == ("scenarios_known", "scenarios_rank_explained", "tactics_known", "tactics_reread_explained")
    for name in v11.RULE_NAMES:
        assert name in (v11.__doc__ or "")


def test_no_gate_reads_a_rule_that_v11_says_again() -> None:
    """Gate B takes the newest row of a night and rule, whatever its version: a rule it reads may not be said again without the owner's word on the gate."""
    assert not set(v11.RULE_NAMES) & set(gate_b.AUDIT_RULES)


def test_the_tactics_statement_keeps_every_check_of_v9s() -> None:
    old, new = flat(leakage.RULES["tactics_known"]), flat(v11.TACTICS)
    head = old[:old.index("c AS (")]
    assert new.startswith(head), "the packets, the cited matches, the goals, the first kick-off and the half-time sample are read as v9 reads them"
    for kept in (
            f"g.kickoff_at >= f.kickoff OR g.kickoff_at < f.kickoff - interval '{tactics.WINDOW.days} days' OR r.settled_at IS NULL OR r.settled_at > f.as_of",
            f"WHERE ev.fixture_id = f.fid AND (ev.fetched_at <= f.as_of OR {flat(leakage._reread('ev'))})",
            f"WHERE l.fixture_id = f.fid AND (l.fetched_at <= f.as_of OR {flat(leakage._reread('l'))})",
            f"jsonb_array_length(b.blk -> 'fixtures') > {tactics.N}",
            "IS DISTINCT FROM COALESCE(s.gf, 0)", "IS DISTINCT FROM COALESCE(s.ga, 0)", "IS DISTINCT FROM COALESCE(ht.n, 0)",
            f"AND (jsonb_array_length(b.blk -> 'fixtures') < {tactics.N} OR g.kickoff_at > fl.first_kick)"):
        assert kept in old and kept in new, kept


def test_the_scenarios_statement_keeps_the_snapshot_and_the_tie_of_v9s() -> None:
    old, new = flat(leakage.RULES["scenarios_known"]), flat(v11.SCENARIOS)
    for kept in ("b.snap IS NULL OR b.snap > b.as_of OR b.snap > b.kickoff",
                 "l.ah IS DISTINCT FROM l.ph OR l.aa IS DISTINCT FROM l.pa OR l.lead IS DISTINCT FROM l.ah - l.aa",
                 "OR l.a_level IS DISTINCT FROM l.lead OR l.a_behind IS DISTINCT FROM l.lead - 1",
                 "FROM p WHERE p.content #>> '{scenarios,tie,kind}' = 'second_leg'"):
        assert kept in old and kept in new, kept
    assert "st.points = s.points AND st.played = s.played" in new, "the points and the games are still a row of that snapshot"


def test_a_row_written_later_is_explained_only_by_what_was_in_the_store_by_the_moment() -> None:
    body = flat(v11._BODY)
    assert "ip.fetched_at <= m.as_of AND ip.fetched_at >= m.played_at" in body and f"ip.endpoint = '{v11.DETAILS}'" in body
    assert "= ANY (string_to_array(ip.params ->> 'ids', '-'))" in body, "the match by its whole number, never as a part of another"
    assert "l.first_seen_at <= m.as_of" in flat(v11.TACTICS)
    assert flat(v11.TACTICS).index("WHEN m.wrong_match THEN 'bad'") < flat(v11.TACTICS).index("'explained'"), "a match of after the moment is never explained"
