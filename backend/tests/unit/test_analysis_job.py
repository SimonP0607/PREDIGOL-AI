"""The pure side of the full analysis's job (IA-249): the switch is born off, the caps only go down, the identity of an input does not depend on
the clock, the level of a match is the research order's and the job's touch points are all registered. The database side is in
``tests/integration/test_analysis_job_db.py``."""

from __future__ import annotations

import inspect
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from fbi.ai import capability_budget
from fbi.ai.config import AiSettings, TierModel
from fbi.chronicle import analysis, analysis_job
from fbi.ops import flow, run_watchdog

from .test_chronicle_plan_v2 import NOTHING, plan
from .test_chronicle_verify import CLAIMS

ROOT = Path(__file__).resolve().parents[2]
AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
SETTINGS = AiSettings(tiers={"bulk": TierModel("anthropic", "claude-haiku-5-5")}, keys={"anthropic": "test-key-not-real"},
                      monthly_budget=Decimal("180"), daily_budget=Decimal("6"))


@pytest.mark.parametrize("word", [None, "", "off", "on", "true", "1", "shadow-off", "live"])
def test_the_switch_is_born_off_and_only_the_word_shadow_turns_it_on(word: str | None) -> None:
    env = {} if word is None else {"FBI_ANALYSIS_V1": word}
    assert analysis_job.mode(env) == "off"
    assert analysis_job.mode({"FBI_ANALYSIS_V1": " SHADOW "}) == "shadow"


def test_no_environment_makes_it_spend_more_than_four_dollars_a_week_or_run_more_than_every_ten_minutes() -> None:
    assert Decimal("4.00") == analysis_job.WEEK_CAP_USD and analysis_job.week_cap({}) == Decimal("4.00")
    for raw, expected in (("100", "4.00"), ("2.5", "2.5"), ("-3", "0"), ("nonsense", "4.00")):
        assert analysis_job.week_cap({"FBI_ANALYSIS_V1_WEEK_USD": raw}) == Decimal(expected), raw
    assert analysis_job.every_minutes({}) == 60 and analysis_job.every_minutes({"FBI_ANALYSIS_V1_MINUTES": "1"}) == 10
    assert analysis_job.every_minutes({"FBI_ANALYSIS_V1_MINUTES": "x"}) == 60


def test_the_identity_of_an_input_is_its_plan_and_its_claims_never_the_clock() -> None:
    p = plan()
    assert analysis_job.input_hash(p, CLAIMS) == analysis_job.input_hash(replace(p, at=p.at + timedelta(days=3)), dict(reversed(CLAIMS.items())))
    other = dict(CLAIMS) | {next(iter(CLAIMS)): "otra afirmación"}
    assert analysis_job.input_hash(p, other) != analysis_job.input_hash(p, CLAIMS)
    assert analysis_job.input_hash(p, {}) != analysis_job.input_hash(p, CLAIMS)
    assert len(analysis_job.input_hash(p, CLAIMS)) == 64


def row(league: int | None, tier: int | None) -> dict[str, object]:
    return {"fixture_id": 1, "kickoff_at": AT, "competition_id": 1, "competition": "X", "country": None, "tier": tier,
            "provider_league_id": league, "home": "H", "away": "A"}


def test_the_level_of_a_match_is_the_research_orders_and_only_a_and_b_are_taken() -> None:
    assert analysis_job.level_of(row(39, 1)) == "A", "a priority competition"
    assert analysis_job.level_of(row(239, None)) == "A", "the Primera A of Colombia (decision D2)"
    assert analysis_job.level_of(row(999_999, 2)) == "B"
    assert analysis_job.level_of(row(999_999, None)) in ("C", "D") and analysis_job.LEVELS == ("A", "B")


def test_a_plan_a_model_words_nothing_of_costs_nothing_and_a_plan_it_words_has_a_guess_above_zero() -> None:
    p = plan()
    guess = analysis_job.guess_of(SETTINGS, p, CLAIMS, at=AT)
    assert guess is not None and guess > 0
    assert analysis_job.guess_of(AiSettings(tiers={}, keys={}, monthly_budget=Decimal("1"), daily_budget=Decimal("1")), p, CLAIMS, at=AT) is None
    assert analysis_job.guess_of(SETTINGS, plan(context=NOTHING), {}, at=AT) == 0


def test_the_job_is_registered_everywhere_a_job_must_be() -> None:
    cap = capability_budget.get(analysis_job.CAPABILITY)
    assert cap is not None and cap.envelope == "production" and cap.prompts == (analysis.PROMPT_VERSION, analysis.TRANSLATION_VERSION)
    assert capability_budget.capability_of("production", analysis.PROMPT_VERSION, "match_brief") == "analysis_v1"
    assert capability_budget.capability_of("production", analysis.TRANSLATION_VERSION, "match_brief") == "analysis_v1"
    assert all(v.startswith(analysis_job.PROMPT_PREFIX) for v in (analysis.PROMPT_VERSION, analysis.TRANSLATION_VERSION))
    assert analysis_job.JOB in run_watchdog.JOB_TIMEOUTS and analysis_job.JOB in {j for jobs in flow.STAGE_JOBS.values() for j in jobs}
    scheduler = (ROOT / "apps" / "worker" / "scheduler.py").read_text()
    assert f'"{analysis_job.JOB}"' in scheduler and "analysis_job.mode() == \"shadow\"" in scheduler
    web = (ROOT.parent / "web" / "src" / "live" / "flowStages.ts").read_text()
    assert f'"{analysis_job.JOB}"' in web


def test_the_job_names_no_pick_no_decision_no_probability_and_no_state_of_intelligence() -> None:
    source = inspect.getsource(analysis_job)
    for table in ("ai.picks", "ai.pick_", "intel.decisions", "ai.decision", "ai.match_packets (", "UPDATE ai.", "DELETE FROM"):
        assert table not in source, table
    insert = analysis_job.INSERT_SQL
    assert insert.count("INSERT INTO") == 1 and "ai.analyses" in insert
