"""``leak-audit-v11`` without a database (IA-662 and IA-663, ``fbi.intel.leakage_v11``): it says again four rules of v9 and leaves v9 as it was; nothing a gate reads is
among them; what the statements keep of v9's is v9's, word for word; and an answer nobody declared is a violation."""

from __future__ import annotations

import inspect
import re
from typing import Any

from fbi.ai import gate_b
from fbi.intel import cycle, h2h, leakage, tactics
from fbi.intel import leakage_v10 as v10
from fbi.intel import leakage_v11 as v11
from fbi.picks import pipeline


def flat(sql: str) -> str:
    return re.sub(r"\s+", " ", sql).strip()


def test_v9_is_the_audit_v11_says_again_and_it_is_untouched() -> None:
    assert leakage.VERSION == "leak-audit-v9" == v11.BASE_VERSION == v10.BASE_VERSION
    assert v11.VERSION == "leak-audit-v11" and cycle.versions()["leakage_v11"] == v11.VERSION
    said_again = [rule for rule, _companions, _sql in v11.RULES]
    companions = [companion for _rule, named, _sql in v11.RULES for _answer, companion in named]
    assert said_again == ["scenarios_known", "tactics_known", "forecast_known", "h2h_known"] and set(said_again) <= set(leakage.RULE_NAMES), "the four are v9's"
    assert len(set(companions)) == len(companions) == 5
    assert not set(companions) & (set(leakage.RULE_NAMES) | set(v10.RULE_NAMES)), "and what it explains is counted under a name of its own"
    assert v11.RULE_NAMES == ("scenarios_known", "scenarios_rank_explained", "tactics_known", "tactics_reread_explained", "tactics_half_time_explained",
                              "forecast_known", "forecast_pass_open_explained", "h2h_known", "h2h_reread_explained")
    for name in v11.RULE_NAMES:
        assert name in (v11.__doc__ or "")
    for _rule, named, sql in v11.RULES:
        for answer, _companion in named:
            assert answer not in ("ok", "bad") and f"THEN '{answer}'" in sql, "every answer a rule declares is one its statement gives"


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


def test_a_half_time_score_is_explained_only_by_the_first_change_of_the_score_after_the_moment() -> None:
    sql = flat(v11.TACTICS)
    assert f"v.kind = '{v11.SCORE}' AND v.observed_at > f.as_of ORDER BY v.observed_at, v.id LIMIT 1" in sql, "what the score was at the moment is what the first change after it found"
    assert "(v.old_state ->> 'ht_goals_home') IS NOT NULL AND (v.old_state ->> 'ht_goals_away') IS NOT NULL AS had" in sql
    assert "= COALESCE(ht.n, 0) - COALESCE(hl.came, 0) + COALESCE(hl.went, 0) THEN 'half_time'" in sql, "the number the table held at the moment: no other number is explained"
    block = sql[sql.index("SELECT b.packet_id, CASE WHEN (b.team IS NULL"):]
    assert block.index("IS DISTINCT FROM COALESCE(s.ga, 0)) THEN 'bad'") < block.index("'half_time'"), "the sample and the goals are judged first, as in v9"


def test_the_forecast_statement_keeps_the_checks_of_v9s_and_explains_only_by_the_pass_that_stated_the_newer_one() -> None:
    old, new = flat(leakage.RULES["forecast_known"]), flat(v11.FORECAST)
    assert new.startswith(old[:old.index("c AS (")]), "the packets and the markets of each are read as v9 reads them"
    for kept in ("m.known_at IS NULL OR m.known_at > m.as_of",
                 "AND f.line = m.line AND f.known_at = m.known_at AND f.model_name = m.model",
                 "AND n.line = m.line AND n.known_at > m.known_at AND n.known_at <= m.as_of"):
        assert kept in old and kept in new, kept
    assert v11.PASS == "pick_pipeline", "the job that states the forecasts"
    assert 'ledger.open("pick_pipeline", params={"at": at.isoformat()' in inspect.getsource(pipeline.run_pipeline), "and its row says its moment as the audit reads it"
    opened = flat(v11._OPEN)
    assert f"j.job_type = '{v11.PASS}'" in opened and "THEN (j.params ->> 'at')::timestamptz END = n.known_at" in opened, "the pass of that very moment, and no other"
    assert "AND (j.finished_at IS NULL OR j.finished_at > m.as_of)" in opened
    assert new.index("WHEN (m.known_at IS NULL") < new.index("'explained'"), "a forecast of after the moment, or one that is not in the table, is never explained"


def test_the_head_to_head_statement_keeps_every_check_of_v9s() -> None:
    old, new = flat(leakage.RULES["h2h_known"]), flat(v11.H2H)
    assert new.startswith(old[:old.index("c AS (")]), "the packets, the meetings and the first kick-off are read as v9 reads them"
    for kept in ("g.id IS NULL OR g.kickoff_at >= m.kickoff OR r.settled_at IS NULL OR r.settled_at > m.as_of",
                 "OR m.days_ago IS DISTINCT FROM floor(extract(epoch FROM (m.kickoff - g.kickoff_at)) / 86400)::int",
                 "WHERE l.fixture_id = m.leg AND l.fetched_at <= m.as_of",
                 "AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL AND g.id <> ALL (COALESCE(ml.legs, ARRAY[]::bigint[]))",
                 f"AND (jsonb_array_length(b.blk -> 'meetings') < {h2h.N} OR g.kickoff_at > ml.first_kick)"):
        assert kept in old and kept in new, kept
    assert "WHERE l.fixture_id = m.leg AND l.first_seen_at <= m.as_of) THEN 'explained'" in new
    assert new.index("OR m.days_ago IS DISTINCT FROM") < new.index("'explained'"), "a meeting that is not one, or of after the moment, is never explained"


class _Cursor:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def __enter__(self) -> _Cursor:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> None:
        return None

    def fetchall(self) -> list[dict[str, Any]]:
        return self.rows


class _Conn:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def cursor(self, **kw: Any) -> _Cursor:
        return _Cursor(self.rows)


def test_an_answer_the_rule_does_not_declare_is_counted_as_a_violation() -> None:
    rows = [{"verdict": "ok", "n": 10, "examples": [1]}, {"verdict": "explained", "n": 2, "examples": [2]},
            {"verdict": "half_time", "n": 3, "examples": [4, 3]}, {"verdict": "bad", "n": 1, "examples": [5]}]
    declared = v11.verdicts(_Conn(rows), "x", None, None, answers=("explained", "half_time"))  # type: ignore[arg-type]
    assert declared == {"ok": (10, [1]), "explained": (2, [2]), "half_time": (3, [4, 3]), "bad": (1, [5])}
    undeclared = v11.verdicts(_Conn(rows), "x", None, None)  # type: ignore[arg-type]
    assert undeclared == {"ok": (10, [1]), "explained": (2, [2]), "bad": (4, [3, 4, 5])}, "nothing is explained under a name nobody declared"
