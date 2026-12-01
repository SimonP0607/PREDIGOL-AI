"""The full analysis of a match, IN SHADOW (IA-249, plan piece RP-7.3): plan of six questions, write by sections, translate, keep. Born OFF.

SWITCH ``FBI_ANALYSIS_V1``: ``off`` (default, and any other word) - nothing is read, nothing is called, nothing is spent; ``shadow`` - every hour
(``FBI_ANALYSIS_V1_MINUTES``) the worker takes the matches PrediGol Intelligence has analysed that kick off within a day (or kicked off less than two
hours ago) and that are of research level A or B (``fbi.ai.research_order.level_of``: the owner's priority competitions, the Primera A of Colombia,
the rest of tiers 1 and 2), makes each one's plan of six questions (``content-plan-v2``, ``plan_v2_inputs.load``) and has ``analysis-v1`` write it
(``fbi.chronicle.analysis.write``: four sections by template, two worded by the small model, one translation, every sentence checked). The result is
kept in ``ai.analyses``. No reader sees it: ``FBI_MATCH_INTELLIGENCE`` is off.

WHAT IS WRITTEN: ``ai.analyses`` only (append-only); a call's row is the ledger's (``ai.usage``, prompts ``analysis-section-v1`` and
``analysis-translation-v1``). Nothing of PrediGol Intelligence: no packet, no state, no decision, no pick, no probability.

MONEY. US$ 4 a week at most (the plan's own estimate for the piece, ``WEEK_CAP_USD``; ``FBI_ANALYSIS_V1_WEEK_USD`` may only LOWER it): what the
ledger spent in the last seven days under ``analysis-`` plus the estimate of this match's calls must fit. The capability's month is
``analysis_v1`` of ``fbi.ai.capability_budget``: it warns at 80 % and the job stops asking at 95 % of it, the next calls counted (a month that
cannot be read stops it too). Then Intelligence's own budget still decides every call (``call_json``). Real time only: the shadow's volume does not
pay for a batch queue, and the answer of a section is the question of the next one.

ONE ATTEMPT PER INPUT. The same plan and the same claims are never asked twice (``already_tried``): a match that failed is not retried until its
input changes, so a provider that refuses a plan cannot be paid for again every hour. At most ``MAX_PER_DAY`` attempts a match a day and
``MAX_PER_RUN`` matches a run.

CLAIMS. The model reads the claim of EVERY news item of the plan (not only the planned ones of a first reading), by the reference the plan gives
and only while its row still has the content hash the plan saw.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Final, Literal

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row
from psycopg.types.json import Jsonb

from fbi.ai import capability_budget, research_order
from fbi.ai.batch import estimate_cost
from fbi.ai.calendar import day_start, local_day, month_start
from fbi.ai.config import AiSettings, Tier
from fbi.ai.day import DayFixture
from fbi.ai.gates import typed_visible
from fbi.ai.providers.base import JsonRequest, LlmProvider
from fbi.ai.usage import CallOutcome, UsageLedger, call_json, with_effort
from fbi.chronicle import analysis, plan_v2, plan_v2_inputs, verify
from fbi.chronicle.inputs import CLAIM_MAX, CLAIMS_SQL

log = structlog.get_logger(__name__)

JOB: Final = "analysis_v1"
SWITCH: Final = "FBI_ANALYSIS_V1"
MINUTES_SWITCH: Final = "FBI_ANALYSIS_V1_MINUTES"
WEEK_SWITCH: Final = "FBI_ANALYSIS_V1_WEEK_USD"
CAPABILITY: Final = "analysis_v1"
"""Its key in ``fbi.ai.capability_budget``: the month's cap the job stops at 95 % of."""
PROMPT_PREFIX: Final = "analysis-"
"""What the prompt versions of its calls start with (``analysis-section-v1``, ``analysis-translation-v1``) in the ledger."""
EVERY_MINUTES: Final = 60
WEEK_CAP_USD: Final = Decimal("4.00")
WEEK: Final = timedelta(days=7)
TIER: Final[Tier] = "bulk"
PURPOSE: Final = "match_brief"
AHEAD: Final = timedelta(hours=26)
AFTER_KICKOFF: Final = timedelta(hours=2)
MAX_PER_RUN: Final = 6
MAX_PER_DAY: Final = 3
CANDIDATES: Final = 200
LEVELS: Final = ("A", "B")
"""The research levels of the matches the job takes: the other two are not researched, so their plan has nothing a model could word."""
TYPICAL_OUTPUT: Final = 3500
"""Tokens a section or the translation is expected to write, thinking included: the reservation behind the cap's estimate."""
SAFETY: Final = 2
"""The estimate of a real-time call is doubled (the batch price it is computed at is half the price)."""

Mode = Literal["off", "shadow"]


def mode(env: Mapping[str, str] | None = None) -> Mode:
    raw = (os.environ if env is None else env).get(SWITCH, "")
    return "shadow" if raw.strip().lower() == "shadow" else "off"


def every_minutes(env: Mapping[str, str] | None = None) -> int:
    raw = (os.environ if env is None else env).get(MINUTES_SWITCH, "")
    try:
        return max(10, int(raw))
    except ValueError:
        return EVERY_MINUTES


def week_cap(env: Mapping[str, str] | None = None) -> Decimal:
    """The week's cap: US$ 4, or less when the environment says less (never more)."""
    raw = (os.environ if env is None else env).get(WEEK_SWITCH, "")
    try:
        value = Decimal(raw)
    except (InvalidOperation, ValueError):
        return WEEK_CAP_USD
    return max(Decimal(0), min(WEEK_CAP_USD, value))


# ── the claims and the input ─────────────────────────────────────────────────────────

def claims_of(conn: psycopg.Connection[Any], plan: plan_v2.Plan) -> dict[str, str]:
    """The claim of each news item of the plan, by item id - only when its row still has the content hash the plan saw."""
    news = {int(i.params["evidence_id"]): i for i in plan.items if i.kind.startswith("news.") and "evidence_id" in i.params}
    if not news:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(CLAIMS_SQL, {"ids": sorted(news), "typed": typed_visible(conn)})
        rows = [dict(r) for r in cur.fetchall()]
    out: dict[str, str] = {}
    for r in rows:
        item = news[int(r["id"])]
        if r["claim"] and str(r["content_hash"] or "") == str(item.params.get("content_hash") or ""):
            out[item.id] = " ".join(str(r["claim"]).split())[:CLAIM_MAX]
    return out


def input_hash(plan: plan_v2.Plan, claims: Mapping[str, str]) -> str:
    """The identity of what is asked: the versions of the analysis, the plan and the claims - never the clock."""
    body = {"analysis": analysis.VERSION, "prompt": analysis.PROMPT_VERSION, "translation": analysis.TRANSLATION_VERSION, "plan": plan.hash,
            "claims": dict(sorted(claims.items()))}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


# ── the table ────────────────────────────────────────────────────────────────────────

INSERT_SQL: Final = """
INSERT INTO ai.analyses (fixture_id, created_at, plan_at, version, plan_version, verify_version, research_level, plan_hash, input_hash, plan,
    status, content, incomplete, dropped, metrics, calls, usage_ids, provider, model, cost_usd, error, code_version)
VALUES (%(fixture)s, %(at)s, %(plan_at)s, %(version)s, %(plan_version)s, %(verify_version)s, %(level)s, %(plan_hash)s, %(input_hash)s, %(plan)s,
    %(status)s, %(content)s, %(incomplete)s, %(dropped)s, %(metrics)s, %(calls)s, %(usage_ids)s, %(provider)s, %(model)s, %(cost)s, %(error)s,
    %(code)s)
RETURNING id
"""
TRIED_SQL: Final = "SELECT 1 FROM ai.analyses WHERE fixture_id = %(f)s AND input_hash = %(input)s LIMIT 1"
TRIED_TODAY_SQL: Final = "SELECT count(*) FROM ai.analyses WHERE fixture_id = %(f)s AND created_at >= %(since)s AND calls > 0"
SPENT_SQL: Final = """
SELECT coalesce(sum(cost_usd), 0) FROM ai.usage WHERE prompt_version LIKE %(prefix)s AND at >= %(since)s AND at <= %(at)s
"""
"""What the ledger says the analysis spent between two moments (``analysis-section-v1`` and ``analysis-translation-v1``)."""


@dataclass
class Spent:
    """What the calls of one match cost and left in the ledger."""

    cost: Decimal = Decimal(0)
    usage_ids: list[int] = field(default_factory=list)
    calls: int = 0
    answered: int = 0
    provider: str | None = None
    model: str | None = None
    error: str | None = None
    stopped: str | None = None
    """``over_budget`` / ``not_configured`` when the budget or the configuration refused a call before anything was spent on it."""


def store(conn: psycopg.Connection[Any], plan: plan_v2.Plan, *, at: datetime, level: str, input_hash_: str, status: str,
          result: analysis.Analysis | None, spent: Spent, check: list[str] | None = None, code_version: str | None = None) -> int:
    """One row. ``failed`` carries no analysis; ``complete`` and ``incomplete`` carry it (and, in the metrics, what ``check`` found)."""
    content = None if result is None else result.as_json()
    metrics: dict[str, Any] = {} if result is None else dict(result.metrics)
    metrics["check"] = list(check or [])[:20]
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(INSERT_SQL, {
            "fixture": plan.fixture_id, "at": at, "plan_at": plan.at, "version": analysis.VERSION, "plan_version": plan.version,
            "verify_version": verify.VERSION, "level": level, "plan_hash": plan.hash, "input_hash": input_hash_, "plan": Jsonb(plan.as_json()),
            "status": status, "content": None if content is None else Jsonb(content),
            "incomplete": Jsonb([] if result is None else list(result.incomplete)),
            "dropped": Jsonb([] if result is None else [d.as_json() for d in result.dropped][:60]), "metrics": Jsonb(metrics),
            "calls": spent.calls, "usage_ids": Jsonb(spent.usage_ids), "provider": spent.provider, "model": spent.model, "cost": spent.cost,
            "error": None if spent.error is None else spent.error[:300], "code": code_version})
        row = cur.fetchone()
    assert row is not None
    return int(row[0])


def spent_since(conn: psycopg.Connection[Any], since: datetime, at: datetime) -> Decimal:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(SPENT_SQL, {"prefix": PROMPT_PREFIX + "%", "since": since, "at": at})
        row = cur.fetchone()
    return Decimal(str(row[0])) if row is not None and row[0] is not None else Decimal(0)


def spent_this_week(conn: psycopg.Connection[Any], at: datetime) -> Decimal:
    return spent_since(conn, at - WEEK, at)


def spent_this_month(conn: psycopg.Connection[Any], at: datetime) -> Decimal:
    return spent_since(conn, day_start(month_start(local_day(at))), at)


def _one_value(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> Any:
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    return None if row is None else row[0]


# ── the calls of one match ────────────────────────────────────────────────────────────

def caller(conn: psycopg.Connection[Any], settings: AiSettings, plan: plan_v2.Plan, spent: Spent, *, hash_: str, at: datetime,
           ledger: UsageLedger | None = None, transport: httpx.BaseTransport | None = None,
           provider: tuple[LlmProvider, str] | None = None) -> analysis.Caller:
    """``call_json`` for the analysis: the small tier, the prompt version of the step, the hash of the input, the match. Records on ``spent``
    what each call cost; after a call the budget or the configuration refused, no other call is made."""
    def call(request: JsonRequest, step: str) -> Any:
        if spent.stopped is not None:
            return None
        version = analysis.TRANSLATION_VERSION if step == analysis.TRANSLATION_STEP else analysis.PROMPT_VERSION
        out: CallOutcome = call_json(conn, settings, tier=TIER, purpose=PURPOSE, request=request, at=at, prompt_version=version,
                                     input_hash=hash_, fixture_id=plan.fixture_id, ledger=ledger, transport=transport, provider=provider)
        spent.calls += 1
        spent.cost += out.cost
        if out.usage_id is not None:
            spent.usage_ids.append(out.usage_id)
        spent.provider, spent.model = out.provider or spent.provider, out.model or spent.model
        if out.result is None:
            spent.error = f"{step}: {out.error or 'no answer'}"
            if out.error in ("over_budget", "not_configured") and out.usage_id is None:
                spent.stopped = out.error
            return None
        spent.answered += 1
        return out.result.data
    return call


@dataclass
class RunReport:
    mode: str
    status: str
    counts: Counter[str] = field(default_factory=Counter)
    cost_usd: Decimal = Decimal(0)
    written: list[int] = field(default_factory=list)

    def as_json(self) -> dict[str, Any]:
        return {"version": analysis.VERSION, "mode": self.mode, "status": self.status, "counts": dict(sorted(self.counts.items())),
                "cost_usd": str(self.cost_usd), "written": len(self.written)}


DUE_SQL: Final = """
SELECT f.id AS fixture_id, f.kickoff_at, c.id AS competition_id, c.name AS competition, c.country, c.tier, c.provider_league_id,
       th.name AS home, ta.name AS away
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE c.is_tracked AND f.kickoff_at > %(kicked)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.fixture_passes fp
                WHERE fp.fixture_id = f.id AND fp.status IN ('ok', 'partial') AND fp.packet_id IS NOT NULL AND fp.finished_at <= %(at)s)
 ORDER BY f.kickoff_at, f.id
 LIMIT %(limit)s
"""
"""The matches PrediGol Intelligence has analysed (any pass), kicking off within a day or less than two hours ago, with what the research order needs
of their competition."""


def level_of(row: Mapping[str, Any]) -> str:
    """The research level of a match by its competition (pure): the market is not read here, so C and D are the same for the job - not taken."""
    fixture = DayFixture(int(row["fixture_id"]), row["kickoff_at"], int(row["competition_id"]), str(row["competition"]), row["country"],
                         None if row["tier"] is None else int(row["tier"]), str(row["home"]), str(row["away"]), False, None, None, 0.0,
                         False, None if row["provider_league_id"] is None else int(row["provider_league_id"]))
    return research_order.level_of(fixture)


Builder = Callable[[psycopg.Connection[Any], int, datetime], plan_v2.Plan | None]


def _build(conn: psycopg.Connection[Any], fixture_id: int, at: datetime) -> plan_v2.Plan | None:
    loaded = plan_v2_inputs.load(conn, fixture_id, at=at)
    return None if loaded is None else plan_v2.build(loaded.input)


def guess_of(settings: AiSettings, plan: plan_v2.Plan, claims: Mapping[str, str], *, at: datetime) -> Decimal | None:
    """What the match's calls are expected to cost: each model section's request and one translation of the size of the largest, doubled for
    real time. 0 for a plan nothing of which a model words; None when the tier is not configured."""
    tm = settings.tier(TIER)
    if tm is None:
        return None
    requests = [r for code in analysis.MODEL_SECTIONS if (r := analysis.section_request(plan, code, claims)) is not None]
    if not requests:
        return Decimal(0)
    costs = [estimate_cost(tm.model, with_effort(r, TIER), typical_output=TYPICAL_OUTPUT, at=at) for r in requests]
    return (sum(costs, Decimal(0)) + max(costs)) * SAFETY


def run(conn: psycopg.Connection[Any], settings: AiSettings, *, at: datetime, mode_word: Mode | None = None, cap: Decimal | None = None,
        ledger: UsageLedger | None = None, transport: httpx.BaseTransport | None = None,
        provider: tuple[LlmProvider, str] | None = None, builder: Builder = _build, code_version: str | None = None) -> RunReport:
    """One pass. Off: returns before reading anything. Each match in a savepoint of its own: one that fails is counted, never the end."""
    word = mode_word or mode()
    if word == "off":
        return RunReport("off", "off")
    limit = week_cap() if cap is None else cap
    report = RunReport(word, "ok")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"kicked": at - AFTER_KICKOFF, "until": at + AHEAD, "at": at, "limit": CANDIDATES})
        due = [dict(r) for r in cur.fetchall()]
    report.counts["due"] = len(due)
    since = day_start(local_day(at))
    asked = 0
    stop: str | None = None
    for row in due:
        level = level_of(row)
        if level not in LEVELS:
            report.counts["level_" + level] += 1
            continue
        if stop is not None:
            report.counts["left_for_next_run"] += 1
            continue
        try:
            with conn.transaction():
                outcome = _one(conn, settings, int(row["fixture_id"]), level, at=at, since=since, cap=limit, report=report, builder=builder,
                               ledger=ledger, transport=transport, provider=provider, code_version=code_version, room=asked < MAX_PER_RUN)
        except Exception as exc:  # one match never stops the others
            report.counts["errors"] += 1
            log.error("analysis_v1.match_failed", fixture_id=row["fixture_id"], error=f"{type(exc).__name__}: {exc}"[:300])
            continue
        report.counts[outcome] += 1
        if outcome in ("complete", "incomplete", "failed"):
            asked += 1
        if outcome in ("piece_week_cap", "piece_month_cap", "over_budget", "not_configured"):
            stop = outcome
    if report.counts["errors"]:
        report.status = "partial"
    return report


def _one(conn: psycopg.Connection[Any], settings: AiSettings, fixture_id: int, level: str, *, at: datetime, since: datetime, cap: Decimal,
         report: RunReport, builder: Builder, ledger: UsageLedger | None, transport: httpx.BaseTransport | None,
         provider: tuple[LlmProvider, str] | None, code_version: str | None, room: bool) -> str:
    plan = builder(conn, fixture_id, at)
    if plan is None:
        return "no_match"
    claims = claims_of(conn, plan)
    hash_ = input_hash(plan, claims)
    if _one_value(conn, TRIED_SQL, {"f": fixture_id, "input": hash_}) is not None:
        return "already_tried"
    if int(_one_value(conn, TRIED_TODAY_SQL, {"f": fixture_id, "since": since}) or 0) >= MAX_PER_DAY:
        return "day_cap"
    if not room:
        return "left_for_next_run"
    guess = guess_of(settings, plan, claims, at=at)
    if guess is None:
        return "not_configured"
    if spent_this_week(conn, at) + guess > cap:
        return "piece_week_cap"
    if not capability_budget.piece_allows(CAPABILITY, spent_this_month(conn, at), guess).allowed:
        return "piece_month_cap"
    spent = Spent()
    result = analysis.write(plan, claims, call=caller(conn, settings, plan, spent, hash_=hash_, at=at, ledger=ledger, transport=transport,
                                                       provider=provider))
    report.cost_usd += spent.cost
    if spent.stopped is not None and spent.usage_ids == [] and spent.cost == 0:
        return spent.stopped
    failed = spent.calls > 0 and spent.answered == 0
    status = "failed" if failed else "complete" if result.complete else "incomplete"
    check = [] if failed else analysis.check(result, plan)
    report.written.append(store(conn, plan, at=at, level=level, input_hash_=hash_, status=status, result=None if failed else result, spent=spent,
                                check=check, code_version=code_version))
    log.info("analysis_v1.match", fixture_id=fixture_id, level=level, status=status, calls=spent.calls, cost_usd=str(spent.cost),
             check=len(check))
    return status


# ── the worker's job ─────────────────────────────────────────────────────────────

def run_job(conn: psycopg.Connection[Any], *, at: datetime, settings: AiSettings | None = None, code_version: str | None = None) -> RunReport:
    """One pass with its row in the job ledger (``raw.ingestion_runs``, job ``analysis_v1``). Off: no row, nothing read."""
    if mode() == "off":
        return RunReport("off", "off")
    from fbi.ingestion.ledger import RunCounters, RunLedger

    ledger = RunLedger(conn)
    run_id = ledger.open(JOB, params={"version": analysis.VERSION, "plan": plan_v2.VERSION})
    conn.commit()
    counters = RunCounters()
    report = RunReport("shadow", "failed")
    try:
        report = run(conn, settings or AiSettings.from_env(), at=at, code_version=code_version)
        conn.commit()
        counters.rows_inserted = len(report.written)
        counters.errors.extend(["a match raised (see analysis_v1.match_failed)"] * report.counts["errors"])
    finally:
        notes = ", ".join(f"{k} {v}" for k, v in sorted(report.counts.items()))
        ledger.close(run_id, counters, notes=f"{report.status}; {notes}; US$ {report.cost_usd}"[:1000])
        conn.commit()
    return report


__all__ = ["CAPABILITY", "JOB", "PURPOSE", "SWITCH", "TIER", "WEEK_CAP_USD", "RunReport", "Spent", "caller", "claims_of", "every_minutes", "guess_of",
           "input_hash", "level_of", "mode", "run", "run_job", "spent_this_month", "spent_this_week", "store", "week_cap"]
