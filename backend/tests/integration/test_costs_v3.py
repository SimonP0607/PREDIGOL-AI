"""The cost panel of Phase 0 (Plan Maestro IA, sections 26, 28 and 29) on the built month of the budget tests (August 2032, today the 15th at
noon in Bogotá): the three envelopes against their own budgets, the savings read from the ledger, what the open batches have reserved, the reuse
counted by the cycles, the switches and the spent-limit state - and a panel that fails leaves the rest of the overview standing.

No network, no key: the ledger is written by hand. One transaction, rolled back."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ai import costs_v3
from fbi.ai.config import AiSettings
from fbi.ai.pricing import token_cost
from fbi.ai.providers.base import LlmUsage
from fbi.ai.usage import UsageLedger, shared
from fbi.api.services import ai_layer, ai_v2

from .test_budget_v3 import NOW, SONNET, limit_hit, month, settings, spend

D = Decimal
HAIKU = "claude-haiku-5-5"


def tokens(db: psycopg.Connection[Any], *, usage: LlmUsage, batch_id: int | None = None, custom_id: str | None = None,
           workspace: str = "PREDIGOL", model: str = SONNET.model) -> int:
    """One priced call with its tokens, the way the ledger writes it: the cost is the verified price of exactly these tokens."""
    cost = token_cost("anthropic", model, input_tokens=usage.input_tokens, output_tokens=usage.output_tokens,
                      cached_tokens=usage.cached_tokens, cache_write_5m_tokens=usage.cache_write_5m_tokens,
                      cache_write_1h_tokens=usage.cache_write_1h_tokens, batch=batch_id is not None, at=NOW)
    return UsageLedger(shared(db)).record(
        at=NOW - timedelta(hours=1), purpose="pick_review", tier="analysis", provider="anthropic", model=model,
        usage=usage, cost=cost, status="ok", workspace=workspace, batch_id=batch_id, custom_id=custom_id)


def panel(db: psycopg.Connection[Any], **kw: Any) -> dict[str, Any]:
    return costs_v3.envelopes(db, at=NOW, settings=settings(**kw))


def test_production_the_lab_and_exa_are_three_envelopes_with_their_own_budget(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")  # 14 closed days x US$5.00 and US$2.00 today = US$72.00 of production
    spend(db, NOW - timedelta(hours=3), "4.00", workspace="PREDIGOL-LAB")
    spend(db, NOW - timedelta(hours=1), "0.30", search=True)
    p = panel(db)
    prod, lab, exa, claude = p["production"], p["lab"], p["exa"], p["claude"]
    assert p["month"] == "2032-08-01" and p["days_left"] == 17 and p["budget_version"] == "v3"
    assert (prod["spent_usd"], prod["budget_usd"], prod["share"]) == ("72.0000", "185", round(72 / 185, 4))
    assert (prod["projected_usd"], prod["projection_share"], prod["state"]) == ("155.0000", round(155 / 185, 4), "NORMAL")
    assert (prod["reserve_usd"], prod["workspace"]) == ("10", "PREDIGOL")
    assert (lab["spent_usd"], lab["budget_usd"], lab["share"], lab["workspace"]) == ("4.0000", "55", round(4 / 55, 4), "PREDIGOL-LAB")
    assert (exa["spent_usd"], exa["budget_usd"], exa["searches"]) == ("0.3000", "35", 1)
    # Claude is production and the LAB under ONE ceiling; Exa's money is not in it
    assert (claude["spent_usd"], claude["ceiling_usd"], claude["share"]) == ("76.0000", "190", round(76 / 190, 4))
    assert claude["projected_usd"] == "159.0000" and claude["projection_share"] == round(159 / 190, 4)


def test_no_envelope_moves_another_ones_figures(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    before = panel(db)
    spend(db, NOW - timedelta(hours=1), "9.00", workspace="PREDIGOL-LAB")
    spend(db, NOW - timedelta(hours=1), "1.50", search=True)
    after = panel(db)
    assert after["production"]["spent_usd"] == before["production"]["spent_usd"] == "72.0000"
    assert after["production"]["projected_usd"] == before["production"]["projected_usd"]
    assert after["lab"]["spent_usd"] == "9.0000" and after["exa"]["spent_usd"] == "1.5000"


def test_the_savings_are_read_from_the_tokens_of_the_ledger_and_the_batch_is_priced_at_half(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")  # these rows carry a cost and no tokens: there is nothing to measure a saving on
    tokens(db, usage=LlmUsage(input_tokens=10_000, cached_tokens=6_000))
    tokens(db, usage=LlmUsage(input_tokens=10_000, cached_tokens=6_000), batch_id=7, custom_id="c1")
    saved = panel(db)["savings"]["month"]
    assert (saved["cache_usd"], saved["batch_usd"], saved["total_usd"]) == ("0.0171", "0.0100", "0.0271")
    assert (saved["calls"], saved["batch_calls"], saved["batch_share"]) == (2, 1, 0.5)
    assert (saved["input_tokens"], saved["cached_tokens"], saved["read_share"]) == (20_000, 12_000, 0.6)


def test_the_cache_writes_are_split_the_way_the_ledger_stores_them(db: psycopg.Connection[Any]) -> None:
    # the ledger keeps the TOTAL written in cache_write_tokens and, apart, the part written for an hour
    tokens(db, usage=LlmUsage(input_tokens=10_000, cache_write_5m_tokens=2_000, cache_write_1h_tokens=3_000))
    saved = panel(db)["savings"]["month"]
    assert saved["write_tokens"] == 5_000
    # 2,000 x 1.25 + 3,000 x 2 + 5,000 fresh = 13,500 token-prices against 10,000: US$0.0070 over the fresh price
    assert saved["cache_usd"] == "-0.0070"


def test_haikus_calls_are_priced_one_by_one_never_as_a_days_sum_ia051(db: psycopg.Connection[Any]) -> None:
    # twelve briefs in real time of 20,000 input tokens (5,000 read from the cache) and 1,000 output: 240,000 in the day, above Haiku's 100k
    # limit that no brief reached. Each read token saved 0.09 per million: 12 x 5,000 x 0.09 / 1e6 = US$0.0054. Priced as ONE call, the
    # day's sum said 5 x (0.0246 billed + 0.0054) - 0.0246 = US$0.1254.
    brief = LlmUsage(input_tokens=20_000, output_tokens=1_000, cached_tokens=5_000)
    for _ in range(12):
        tokens(db, usage=brief, model=HAIKU)
    assert panel(db)["savings"]["month"]["cache_usd"] == "0.0054"
    # and one in a batch: half of everything - the cache saved 0.000225 and the half price 0.00125
    tokens(db, usage=brief, model=HAIKU, batch_id=8, custom_id="h1")
    saved = panel(db)["savings"]["month"]
    assert (saved["cache_usd"], saved["batch_usd"]) == ("0.0056", "0.0013")
    assert (saved["calls"], saved["batch_calls"], saved["input_tokens"], saved["cached_tokens"]) == (13, 1, 260_000, 65_000)


def test_the_open_batches_are_reserved_and_counted(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    before = panel(db)
    row = db.execute("INSERT INTO ai.batches (batch_ref, provider, workspace, key_label, kind, status, created_at, submitted_at, "
                     "n_items) VALUES ('msgbatch_x', 'anthropic', 'PREDIGOL', 'worker-prod', 'production', 'in_progress', %s, %s, 1) "
                     "RETURNING id", (NOW - timedelta(hours=1), NOW - timedelta(hours=1))).fetchone()
    assert row is not None
    db.execute("INSERT INTO ai.batch_items (batch_id, custom_id, purpose, tier, model, input_hash, est_cost_usd, status, created_at) "
               "VALUES (%s, 'task1', 'pick_review', 'analysis', %s, 'h', 0.5, 'submitted', %s)",
               (row[0], SONNET.model, NOW - timedelta(hours=1)))
    p = panel(db)
    assert p["production"]["reserved_for_batches_usd"] == "0.5000" and p["lab"]["reserved_for_batches_usd"] == "0.0000"
    assert p["batch"]["open_items"] == 1 and p["batch"]["open_batches"] == 1
    # the reservation is part of today's expected cost, which the projection already held: it moves nothing, and it is not spent money
    assert p["production"]["projected_usd"] == before["production"]["projected_usd"] == "155.0000"
    assert p["production"]["spent_usd"] == before["production"]["spent_usd"] and p["production"]["spent_today_usd"] == "2.0000"


def test_the_reuse_is_counted_by_the_cycles_of_the_month_and_only_of_it(db: psycopg.Connection[Any]) -> None:
    def cycle(at: Any, counts: dict[str, int]) -> None:
        db.execute("INSERT INTO ai.cycles (kind, started_at, finished_at, status, mode, budget_state, counts) "
                   "VALUES ('analysis', %s, %s, 'ok', 'shadow', 'NORMAL', %s)", (at, at, Jsonb(counts)))

    cycle(NOW - timedelta(days=3), {"briefs_llm": 5, "briefs_reused": 3, "briefs_reused_material": 2, "llm_reused": 4, "reviews_batched": 6})
    cycle(NOW - timedelta(days=1), {"briefs_llm": 1, "briefs_reused": 1, "reviews_batched": 2})
    cycle(NOW - timedelta(days=40), {"briefs_llm": 99, "briefs_reused": 99})  # July
    assert panel(db)["reuse"] == {"briefs_paid": 6, "briefs_reused": 4, "briefs_reused_material": 2, "reviews_reused": 4,
                                  "reviews_batched": 8}


def test_a_spent_limit_and_the_switches_are_reported(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    assert panel(db)["production"]["limit"] == {"active": False, "until": None, "hits": 0}
    limit_hit(db, NOW - timedelta(minutes=10))
    limit = panel(db)["production"]["limit"]
    assert limit["active"] is True and limit["hits"] == 1 and limit["until"] is not None
    switches = panel(db)["switches"]
    assert switches["cache"]["on"] is True and switches["batch"]["on"] is False and switches["native_schema"]["on"] is False
    assert switches["cache_layout"]["on"] is False and switches["gates"]["batch"]["passed"] is False
    assert "waiting for" in switches["batch"]["why"]


def test_the_daily_series_has_one_line_per_day_of_the_last_two_weeks(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    spend(db, NOW - timedelta(hours=1), "1.25", workspace="PREDIGOL-LAB")
    days = panel(db)["days"]
    assert len(days) == costs_v3.SERIES_DAYS and days[-1]["day"] == "2032-08-15" and days[0]["day"] == "2032-08-02"
    assert days[-1] == {"day": "2032-08-15", "production_usd": "2.0000", "intelligence_usd": "2.0000", "readers_usd": "0.0000",
                        "lab_usd": "1.2500", "exa_usd": "0.0000"}
    assert days[-2]["production_usd"] == "5.0000"


def test_the_overview_carries_the_panel(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    out = ai_layer.overview(db, at=NOW)
    assert out.data.envelopes["month"] == "2032-08-01" and out.data.envelopes["production"]["spent_usd"] == "72.0000"
    assert set(out.data.envelopes) >= {"production", "lab", "exa", "claude", "savings", "reuse", "batch", "switches", "days"}


def test_a_panel_that_fails_leaves_the_rest_of_the_overview_standing(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(conn: psycopg.Connection[Any], **_: Any) -> dict[str, Any]:
        conn.execute("SELECT 1 / 0")  # a SQL error: it aborts the transaction unless a savepoint contains it
        return {}

    monkeypatch.setattr(costs_v3, "envelopes", broken)
    assert ai_v2.envelopes(db, at=NOW, settings=AiSettings()) == {}
    assert db.execute("SELECT 1").fetchone() == (1,), "the connection is still usable"
    out = ai_layer.overview(db, at=NOW)
    assert out.data.envelopes == {} and out.data.budget["state"] in {"NORMAL", "AJUSTE", "REDUCED", "CHEAP_ONLY", "EXHAUSTED"}


# ── IA-058: the envelopes of decision 12 ─────────────────────────────────────────────────────────────────────


def reader(db: psycopg.Connection[Any], at: Any, usd: str, *, prompt: str = "user-narrative-v3") -> None:
    """One call of the readers' chronicle in its own ledger (``ai.user_usage``)."""
    db.execute("INSERT INTO ai.user_usage (at, purpose, tier, provider, model, prompt_version, cost_usd, status) "
               "VALUES (%s, 'user_narrative', 'bulk', 'anthropic', %s, %s, %s, 'ok')", (at, HAIKU, prompt, D(usd)))


def tagged(db: psycopg.Connection[Any], at: Any, usd: str, prompt: str, *, workspace: str = "PREDIGOL") -> None:
    UsageLedger(shared(db)).record(at=at, purpose="pick_review", tier="analysis", provider="anthropic", model=SONNET.model,
                                   usage=None, cost=D(usd), status="ok", prompt_version=prompt, workspace=workspace)


def test_production_adds_the_readers_chronicle_and_squares_with_both_ledgers(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    before = panel(db)
    reader(db, NOW - timedelta(hours=1), "0.40")
    reader(db, NOW - timedelta(days=1), "0.60")
    reader(db, NOW - timedelta(days=40), "1.00")  # July: not this month
    p = panel(db)
    prod = p["production"]
    assert (prod["spent_usd"], prod["intelligence_spent_usd"], prod["readers_spent_usd"]) == ("73.0000", "72.0000", "1.0000")
    assert prod["share"] == round(73 / 185, 4) and prod["spent_today_usd"] == "2.4000"
    # the budget's control still counts Intelligence's alone: its projection and state do not move
    assert prod["control_counts"] == "intelligence"
    assert (prod["projected_usd"], prod["state"]) == (before["production"]["projected_usd"], before["production"]["state"])
    day, yesterday = p["days"][-1], p["days"][-2]
    assert (day["production_usd"], day["intelligence_usd"], day["readers_usd"]) == ("2.4000", "2.0000", "0.4000")
    assert (yesterday["production_usd"], yesterday["readers_usd"]) == ("5.6000", "0.6000")
    # the square: the panel's figure is the two ledgers' own sums of the month, read apart
    month_from = "2032-08-01 05:00+00"
    usage = db.execute("SELECT sum(cost_usd) FROM ai.usage_scoped WHERE scope = 'production' AND at >= %s", (month_from,)).fetchone()
    users = db.execute("SELECT sum(cost_usd) FROM ai.user_usage WHERE at >= %s", (month_from,)).fetchone()
    assert usage is not None and users is not None and D(prod["spent_usd"]) == usage[0] + users[0]
    envelope = {e["scope"]: e for e in p["alerts"]["envelopes"]}["production"]
    assert envelope["parts_usd"] == {"intelligence": "72.0000", "readers": "1.0000"} and envelope["spent_usd"] == "73.0000"


def test_the_envelopes_replace_the_joint_ceiling_and_the_panel_says_so(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.70")  # production projects over 135: the joint ceiling would cut the LAB below its 55
    joint = panel(db)["joint_ceiling"]
    assert joint["applies"] is False and joint["pending_owner"] is False and joint["independent"] is True
    assert joint["note"] == costs_v3.JOINT_CEILING_REPLACED_NOTE and joint["replaced_by"] == "envelopes-v2"
    assert (joint["usd"], joint["switch"], joint["envelopes_sum_usd"]) == ("190", "FBI_AI_ENVELOPES_INDEPENDENT", "240")
    assert joint["lab_allocation_usd"] == joint["lab_allocation_independent_usd"] == "55.0000", "IA-141: the LAB keeps its 55"
    assert D(joint["lab_allocation_joint_usd"]) < 55, "what the joint ceiling would leave, were it switched back"
    back = panel(db, envelopes_independent=False)["joint_ceiling"]
    assert back["applies"] is True and D(back["lab_allocation_usd"]) == D(back["lab_allocation_joint_usd"]) < 55, "the way back"


def test_new_capabilities_are_measured_against_their_cap_in_their_own_envelope(db: psycopg.Connection[Any]) -> None:
    month(db, unit="0.50")
    tagged(db, NOW - timedelta(hours=2), "2.50", "replay-bank-v1", workspace="PREDIGOL-LAB")  # 85 % of AD-K04's 2.93
    tagged(db, NOW - timedelta(hours=2), "9.00", "battery-v4", workspace="PREDIGOL")  # production's money: not the LAB's battery
    tagged(db, NOW - timedelta(hours=2), "1.00", "battery-v3", workspace="PREDIGOL-LAB")  # the old battery: no new capability
    reader(db, NOW - timedelta(hours=1), "0.70", prompt="chronicle-v4-es")  # 5 % of AD-F02's 14
    p = panel(db)
    items = {c["key"]: c for c in p["capabilities"]["items"]}
    assert (items["replay_regression"]["spent_usd"], items["replay_regression"]["alert"]) == ("2.50", 80)
    assert (items["battery_v4"]["spent_usd"], items["battery_v4"]["alert"]) == ("0.00", None)
    assert (items["chronicle_v4"]["spent_usd"], items["chronicle_v4"]["alert"]) == ("0.70", None)
    assert p["alerts"]["capabilities"] == [{"key": "replay_regression", "alert": 80}] and p["alerts"]["notifies_readers"] is False


def test_exas_price_is_the_one_the_panel_confirmed_and_what_was_written_dearer_before_shows(db: psycopg.Connection[Any]) -> None:
    for cost in ("0.015", "0.015", "0.007", "0.007"):  # IA-586: two searches of before, two of after
        spend(db, NOW - timedelta(hours=1), cost, search=True)
    price = panel(db)["exa"]["price"]
    assert (price["code_usd_per_search"], price["published_usd_per_search"]) == ("0.007", "0.007")
    assert (price["month_at_code_usd"], price["month_at_published_usd"], price["difference_usd"]) == ("0.0440", "0.0280", "0.0160")
    assert price["verified_by_invoice"] is True and price["status"] == "verificado con el panel de Exa del dueño"


def test_the_warnings_at_80_and_95_are_shown_logged_once_and_write_nothing(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch,
                                                                           caplog: pytest.LogCaptureFixture) -> None:
    from fbi.ai import envelopes_readers
    from fbi.ai.usage import check_alerts

    monkeypatch.setattr(envelopes_readers, "_LOGGED", set())
    monkeypatch.setattr(envelopes_readers.log, "disabled", False)  # alembic's fileConfig, run by the fixture, disables the loggers it found
    month(db, unit="0.50")
    spend(db, NOW - timedelta(hours=1), "33.30", search=True)  # Exa at 95.1 % of 35
    spend(db, NOW - timedelta(hours=1), "45.00", workspace="PREDIGOL-LAB")  # the LAB at 81.8 % of 55
    tables = ("ai.budget_alerts", "ai.envelope_alerts", "audit.notifications")
    before = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone() for t in tables}
    caplog.set_level("WARNING", logger="fbi.ai.envelopes")
    check_alerts(db, at=NOW, settings=settings())  # the cycle's alerts: they never read the readers' ledger nor log these
    assert [r for r in caplog.records if r.name == "fbi.ai.envelopes"] == []
    after_cycle = {t: db.execute(f"SELECT count(*) FROM {t}").fetchone() for t in tables}
    alerts = {e["scope"]: e["alert"] for e in panel(db)["alerts"]["envelopes"]}
    assert alerts == {"production": None, "exa": 95, "lab": 80}, "production is at 39 %"
    logged = [r.getMessage() for r in caplog.records if r.name == "fbi.ai.envelopes"]
    assert [m.split(" of its")[0] for m in logged] == ["IA-058 envelope exa reached 80 %", "IA-058 envelope exa reached 95 %",
                                                       "IA-058 envelope lab reached 80 %"]
    caplog.clear()
    panel(db)
    assert [r for r in caplog.records if r.name == "fbi.ai.envelopes"] == [], "once per process and month"
    assert {t: db.execute(f"SELECT count(*) FROM {t}").fetchone() for t in tables} == after_cycle
    assert before["audit.notifications"] == after_cycle["audit.notifications"]
