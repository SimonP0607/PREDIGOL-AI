"""The worker: an APScheduler loop around the odds capturer.

Two jobs, both deliberately boring:

  * ``odds_capture``  runs every ``FBI_ODDS_TICK_MINUTES`` (default 15) and
    captures whatever windows are due. The planner - not the cron expression -
    decides what that means, so changing the cadence never requires touching
    the schedule.
  * ``ensure_partitions`` creates next month's partition of
    market.odds_snapshots before it is needed. Without it every row would land
    in the DEFAULT partition and the range pruning would be worthless.

The tick is short and the planner is idempotent: a missed tick costs one window
at worst, and a duplicated tick costs nothing at all.

  * ``fixtures_sync``  every 12 h, horizon 1 day  -> 2 requests per run, 4/day
  * ``results_sync``   every 6 h, lookback 1 day  -> 2 requests per run, 8/day
  * ``pick_pipeline``  every 30 min and right after a capture: forecasts,
    shadow picks, settlement. Database only, zero requests. One pass at a time
    (``OnePass``), and the capture never waits for it.
  * ``notifier``       every 10 min: new events -> audit.notifications ->
    Telegram when a token is configured, 'skipped' otherwise.
  * ``ai_daily_report`` / ``ai_pick_review``  the AI layer (``fbi.analyst``): the research
    report from 06:00 Bogotá and the pick reviewer's flags every hour. Zero API-Football
    requests; the LLM and search APIs only when the owner configured them, inside a monthly cap.
  * ``ai_day_close`` (23:59 Bogotá) / ``ai_day_follow`` (every 30 min)  CIERRE DEL DÍA (``fbi.ai.daily_review``):
    the day written down when it ends, then revised while a late match settles or its post-mortems arrive.
  * ``ai_cycle`` (every 15 min) / ``ai_day_start`` (00:05 Bogotá) / ``ai_learn`` (07:35 Bogotá) /
    ``ai_requests`` (every 2 min)  the AI decision layer (``fbi.ai``): packets, evidence, reviews and analyses
    for free over four days; models and the web only for TODAY's matches with a market, at their three passes
    (from 00:05, 6-4 h before, after the line-ups); post-mortems, yesterday's notes, patterns as hypotheses, the
    parlays' measured dependence, the AI's own shadow report and tomorrow prepared; the owner's "run now".
    Zero API-Football requests; a language model and a search API only when configured, inside the budget.
  * ``ai_batch_poll`` (every 5 min)  the Message Batches the analysis cycle sent for what can wait (``fbi.ai.batch``, plan IA
    section 29): the ones that ended are collected, priced at half and stored as the reviews they answer. One query when none is
    open; it never sends anything and works whatever the Batch switch says.
  * ``ai_package`` (every 10 min)  the state of each match at the end of each pass (``fbi.ai.match_runs``, plan IA phase 1): the
    ``mcp-v1`` package derived from the packet the pass stored, its slices measured, one row of ``ai.match_runs``. Database only - no
    model, no search, no request, nothing paid - and nothing reads it yet. One query when nothing waits; ``FBI_AI_PACKAGE=0`` stops it.
  * ``ai_orchestrate`` (every 5 min, ``FBI_AI_ORCHESTRATE_MINUTES``)  the shadow engines of plan IA phase 3 (``fbi.ai.orchestrator``): ``ma-v1``,
    ``ma-v1-h`` and ``cs-v1`` over the sample of matches the analysis cycle has reviewed, in the LAB workspace; one row of ``ai.cycles``
    (kind ``orchestrate``) with its report. Inert - no connection opened - until ``FBI_AI_ENGINES``, ``FBI_AI_SHADOW_SAMPLE`` and ``FBI_AI_AGENTS``
    all say so; it takes no cycle lock and never raises into the clock; what it writes never reaches the decision layer.
  * ``ai_switches`` (every 10 min, the first look a minute after the worker starts)  the owner's words the worker runs with (the five switches, the
    mode, research v2, the model of each tier, the three envelopes), written to the ledger ``ai.feature_gates`` (gate ``switches``, plan IA,
    review of phase 2) when they are not the words of the newest row: an environment variable changed by hand leaves no row of its own, and Gate A
    must know what was in force and on which days the configuration changed. One query when nothing changed; no model, no search, no key read, and
    no switch turns it off.
  * ``intel_decide`` (every 15 min) / ``intel_nightly`` (07:50 Bogotá) / ``intel_weekly`` (Monday 04:40 Bogotá)
    PrediGol Intelligence (``fbi.intel``): the decision layer (ten filters, states, score, stake) on the next 36
    hours and the picks of the day of daily-set-v6; outcomes, post-mortems pm-v4, memory, calibration, the leakage
    audit and the DAILY LEARNING REPORT; the market discovery engine. Shadow; database only. While
    ``FBI_FAMILY_DECISIONS`` is not ``off`` the same jobs carry the steps of the families (``family_decide_steps`` /
    ``family_nightly_steps``: their decision once an hour, after the picks of the day, and their settlement).
  * ``user_narrative``  every 10 min (``FBI_USER_NARRATIVE_MINUTES``), only while ``FBI_USER_NARRATIVE`` is not off: the readers'
    narrative of the matches PrediGol Intelligence gave its final pass (plan UX, A11; ``fbi.narrative.job``), from the facts
    of the structured reading, checked sentence by sentence, with its own budget (``FBI_AI_USER_MONTHLY_BUDGET_USD``, 0 by
    default). Nothing of Intelligence is written; nothing of a reader is read.
  * ``family_forecasts``  every 3 hours (``FBI_FAMILY_FORECAST_MINUTES``): the goals of each half, the corners and the cards of the
    upcoming matches (``fbi.families``, plan F10), a negative binomial per team, written to the forecast table under ``family-v1``.
    Research: the forecast of a match reads none of it; only the Admin Console's preview of a match shows it, in a section of its own.
    Database only; ``FBI_FAMILY_FORECASTS=0`` switches it off. While ``FBI_FAMILY_LEVEL`` is ``shadow`` (off by default) the same job
    then runs the pass of ``fbi.familylevel`` (IA-564, ``family-level-v1``) with the same moment: each family with the mean of each
    side multiplied by the week's level, written under a version no reader asks for, only beside a market the family has stated.
  * ``family_match`` has a second part, only while ``FBI_FAMILY_STARTERS`` is ``shadow`` (off by default): what each man who starts those matches will
    do in them (``fbi.familylevel.starters_job``, IA-584, ``starters-v1``), in a table of its own that no reader, no pick and no parlay reads;
    ``family_forecasts`` learns its correction once a week. Database only.
  * ``family_match``  every 5 min, only while ``FBI_FAMILY_MATCH`` is not off (off by default): the corners, the cards, the shots and the fouls of the
    matches whose two official line-ups have just come in, stated again with their match (``fbi.familylevel.match_job``, IA-578 and IA-582,
    ``family-match-v1``); nothing to do, nothing written. ``family_forecasts`` states every upcoming match after its own passes, with how strong
    each side is, the other counts of the match and the men the provider reports out. Database only.
  * ``pick_ideas``  every 15 min, only while ``FBI_PICK_IDEAS`` is not off (off by default): the matches of the next two days, the nearest ones more often, read
    from the packet and the prices already stored; the picks their reading gives, what each later look does to them and how they ended
    (``fbi.picks.ideas.job``, IA-635, ``ideas-v2``), in seven tables of their own. In a process of its own (``scripts.pick_ideas``). No reader is shown them. Database
    only, and no language model.
  * ``match_seal``  every 2 min, unless ``FBI_MATCH_SEAL`` is off: whether some match about to start asks for its seal; and only then everything its page says, kept in one
    sheet that nothing changes once it has started (``fbi.chronicle.seal_job``, IA-668, ``seal-v1``). In a process of its own (``scripts.match_seal``). Database only.
  * ``match_account``  every 5 min, unless ``FBI_MATCH_ACCOUNT`` is off: whether some match that is over asks for its account; and only then what was expected beside what
    happened, a provisional sheet about an hour after the end and the firm one the next day (``fbi.chronicle.account_job``, IA-672, ``account-v3``). In a process of its own
    (``scripts.match_account``). Database only. No reader is shown it.
  * ``club_sheets``  every day at 11:20 UTC, unless ``FBI_CLUB_SHEETS`` is off: the memory of each club, a sheet a competition and season made again from its finished matches
    (``fbi.chronicle.club_sheet_job``, IA-673, ``club-sheet-v1``). In a process of its own (``scripts.club_sheets``). Database only. No reader is shown it and it moves no
    probability.
  * ``learning_report``  on Mondays at 12:15 UTC, unless ``FBI_LEARNING_REPORT`` is off: what the accounts of the week left to learn, five conclusions at most, kept once and sent
    to the owner (``fbi.chronicle.learning_job``, IA-674, ``learning-report-v1``). It judges too the tests that had been waiting for their sample and, in the first one of a month, measures
    the risks of a pick again (IA-724). In a process of its own (``scripts.learning_report``). Database only.
  * ``prediction_markets``  every day at 10:37 UTC, only while ``FBI_PREDICTION_MARKETS`` is ``shadow`` (off by default): the 1X2 of the prediction
    markets and the exchanges for the matches of eleven competitions (``fbi.ingestion.prediction_markets``, IA-591), through The Odds API and
    within its free plan, a call a competition, written in two tables of its own that no reader, no pick and no parlay reads.
  * ``exchange_prices``  every 15 min, only while ``FBI_EXCHANGES`` is not off (off by default): the prices of the matches of the next days at Kalshi,
    Polymarket and Smarkets, read straight from their public API (``fbi.ingestion.exchanges``, IA-603), the nearest matches first, in four tables of
    their own that no pick and no parlay reads.
  * ``odds_book_build``  every 10 min (``FBI_ODDS_BOOK_MINUTES``), only while ``FBI_ODDS_BOOK`` is on (off by default): the
    current-price book (``fbi.odds.book``, plan Cuotas BE-010) of the matches whose asks or extractions changed, read back from
    RAW for every bet type tax-v3 can read, and the rows of matches that kicked off more than 6 h ago deleted. Database and RAW
    only - no request to the provider, and nothing the models, the picks or the parlay read.
  * ``odds_book_refresh``  every 5 min (``FBI_ODDS_BOOK_REFRESH_MINUTES``), only while ``FBI_ODDS_BOOK_REFRESH`` and
    ``FBI_ODDS_BOOK`` are on (both off by default): ``/odds`` asked again for the book between the model windows (every 3 h to
    T-6 h, hourly to T-1 h, T-30 and T-10 min; ``fbi.odds.book_refresh``, plan Cuotas BE-011), then the book of those matches built.
    Its own daily budget (``FBI_ODDS_BOOK_DAILY_BUDGET``, 8,000) inside the shared quota, cut before any other job; its asks go
    to ``market.book_asks`` and RAW only - the extractor skips them, so the models, the picks and the parlay see nothing of it.
  * ``lineup_watch``  every 3 min (``FBI_LINEUP_WATCH_MINUTES``), only while ``FBI_LINEUP_WATCH=shadow`` (off by default):
    the tracked matches of the next 90 minutes asked for their line-ups, 20 per request (``fbi.ingestion.lineup_watch``, IA-069),
    each side's line-up recorded in ``core.fixture_lineup_arrivals`` and NOTHING else - no fixture, detail or line-up row the
    product reads. Its own daily budget (``FBI_LINEUP_WATCH_DAILY_BUDGET``, 1,200) inside the shared quota, cut first.
  * ``lifecycle_shadow``  every 30 min (``FBI_SELECTION_LIFECYCLE_MINUTES``), only while ``FBI_SELECTION_LIFECYCLE`` is ``shadow`` (off by default): the one
    cycle of states of each selection (``fbi.lifecycle``, IA-068), read off the decisions, the shadow picks, the reviews, the settlements
    and the post-mortems of the matches of the last 7 days and the next 48 hours, appended to ``intel.selection_lifecycle``. Database
    only; it writes nothing else and nothing reads it but the owner's views.
  * ``selection_settle_shadow``  every 15 min, only while ``FBI_SELECTION_SETTLE`` is ``shadow`` (off by default): the chains of
    decision-v2's kept shadow settled on settle-v4 - En juego -> Liquidada -> Evaluada - in ``intel.selection_settlements`` (IA-109).
  * ``parlay_v6_shadow``  every 15 min, only while ``FBI_PARLAY_V6`` is ``shadow`` (off by default): ``parlay-v6`` built from the chains
    confirmed in the shadow, at most 3 legs, none if nothing meets, kept in ``intel.parlays_v6`` (IA-110). ``parlay-v5`` is untouched.
  * ``decision_v2_shadow``  every 5 min (``FBI_DECISION_V2_MINUTES``), only while ``FBI_DECISION_V2`` is ``shadow`` (off by default):
    decision-v2 decides by itself at E1 (T-24 to T-12 h), at E4 (the last moment before kick-off it still judges) and at every moment
    decision-v1 decided (the mirror), and each decision is kept in ``intel.decisions_v2`` with its moment in ``intel.decision_v2_moments``
    (``fbi.shadowjobs.decision_v2``, IA-093); its chains go to the cycle of states through the cycle's API. Database and RAW only; nothing
    a reader, a pick or decision-v1 sees.
  * ``ladder_shadow``  every 30 min (``FBI_LADDER_SHADOW_MINUTES``), only while ``FBI_LADDER_SHADOW`` is ``shadow`` (off by default): the stored figures of
    the next matches beside the coherent ladder (``fbi.shadowjobs.ladder_shadow``, IA-220, ``ladder-projection-v1``), one photograph per match 3 to 4.5 h before kick-off, append-only, in
    ``intel.ladder_shadow`` and ``intel.ladder_shadow_matches``. Database only; no provider, no model; nothing reads it but the report of ``LAD-P1``.
  * ``context_facts``  every 3 h at minute 37 UTC, only while at least one of ``FBI_STAKES_FACTS``, ``FBI_CALENDAR_FACTS`` and ``FBI_PEOPLE_FACTS`` is on (all
    off by default): the calculated context facts of the coming matches (``fbi.ai.context_facts_job``, IA-228; plan RP-4.2, RP-4.3 and RP-4.4), each module
    behind its own switch and committed on its own, into ``ai.evidence``. Database only; no provider, no model.
  * ``lineup_estimate_shadow``  every 5 min (``FBI_LINEUP_ESTIMATE_MINUTES``), only while ``FBI_LINEUP_ESTIMATE`` is ``shadow`` (off by
    default): the estimated starters of the tracked matches at E1 and E4 (``fbi.shadowjobs.lineup_estimate``, IA-094,
    ``lineup-estimate-v1``), one row per player in ``intel.lineup_estimates``, sealed ``sin_calibrar``. Database only; no provider, no
    model; nothing a reader, a pick or a decision reads.
  * ``player_forecast_shadow``  every 5 min (``FBI_PLAYER_ENGINE_V2_MINUTES``), only while ``FBI_PLAYER_ENGINE_V2`` is ``shadow`` (off by
    default): ``player-engine-v2`` (``fbi.shadowjobs.player_forecast``, IA-129) forecasts every player market of the tracked matches at
    E1 and E4 - expected minutes x rate per 90 x the start probability of ``lineup-estimate-v1`` - one row per player, family and line
    in ``intel.player_forecasts``. Database only; no provider, no model; nothing a reader, a pick or a decision reads.
  * ``stats_documents``  once a night at 07:20 UTC (and 12 minutes after the worker starts, unless a full pass ended in the last 20 hours: OPS-026), only while ``FBI_STATS_AGG`` is ``on`` (off
    by default): the statistics documents of plan EA (``fbi.stats.job``: percentiles, pulse, goals by interval, survival of 0-0, game
    states, trends) into ``analytics.stat_documents``. Database only; no provider, no model; nothing a model, a pick or a decision reads.
  * ``stats_recalc``  at :10 and :40 of every hour, only while ``FBI_STATS_AGG`` is ``on`` and ``FBI_STATS_RECALC`` is on (off by default):
    ONLY starts the short pass of those documents (``scripts.stats_recalc``, ``fbi.stats.recalc``, BE-128) in a process of its own, for
    the seasons with a match that ended since the last pass; never from 07:05 to 08:20 UTC nor in the first 50 minutes of a worker.
  * ``image_mirror``  every 30 min, only while ``FBI_IMAGE_MIRROR`` is on (off by default) and there is a folder for them (``FBI_MEDIA_DIR``): ONLY starts
    the pass that brings the crests, the flags and the photos of the site (``scripts.image_mirror``, ``fbi.images``, SEG-039) in a process of its own:
    two images a second, 27 minutes at most, the new ones and the ones that are due. Images do not count for the provider's quota.
  * ``availability_refresh``  once a night at 08:00 UTC (attempts again at 08:40 and 11:20 when the first found no room), only while
    ``FBI_AVAILABILITY_REFRESH`` is on (the default; ``0`` turns it off): ONLY starts the recalculation of the availability matrix
    (``scripts.availability_refresh``, ``fbi.coverage.job``, PM-02-03) in a process of its own with a 512 MiB cap, and only when the
    container has 384 MiB free besides its page cache - the worker sits near its 3 GiB. Incremental each night, full on Sundays (and the
    next nights until one completes); writes only ``analytics.coverage_*``. Database only; nothing a reader sees reads it while
    ``FBI_AVAILABILITY`` is off.
  * ``availability_shadow``  once a day at 08:30 UTC (attempts again at 09:10 and 11:50 until one completes), while
    ``FBI_AVAILABILITY_REFRESH`` and ``FBI_AVAILABILITY_SHADOW`` are on (the default): ONLY starts the shadow comparison of PM-02-06
    (``scripts.availability_refresh --shadow-only``: 500 matches, ``analytics.availability_discrepancies``) in a process of its own with the
    same cap and the same room as the pass (BE-094: in the pass's process it died twice without a row).
  * ``chronicle_v4``  every 30 min (``FBI_CHRONICLE_V4_MINUTES``), only while ``FBI_CHRONICLE_V4=shadow`` (off by default): the content plan
    (``content-plan-v1``) and the single chronicle (``chronicle-v4``, the small model, by batch when the gate allows) of the analysed matches
    of the next day, checked sentence by sentence (``fbi.chronicle.v4_job``, IA-103/IA-104), into ``ai.chronicles``. At most US$ 1 a day;
    nothing a reader, a pick or a decision reads.
  * ``analysis_v1``  every 60 min (``FBI_ANALYSIS_V1_MINUTES``), only while ``FBI_ANALYSIS_V1=shadow`` (off by default): the plan of six
    questions (``content-plan-v2``) and the full analysis (``analysis-v1``: two sections worded by the small model, one translation, every
    sentence checked) of the analysed matches of level A or B of the next day (``fbi.chronicle.analysis_job``, IA-249), into ``ai.analyses``.
    At most US$ 4 a week; nothing a reader, a pick or a decision reads.
  * ``pick_explanations``  every 15 min (``FBI_PICK_EXPLANATIONS_MINUTES``), only while ``FBI_PICK_EXPLANATIONS=shadow`` (off by default): the
    explanation of each pick that entered a parlay or qualified, and the basic chronicle of its match, kept ONCE before kick-off
    (``fbi.chronicle.pick_explanation_job``, IA-254), into ``ai.pick_explanations``. No model, no cost; nothing a reader, a pick or a decision reads.
  * ``parlay_explanations``  every 15 min (``FBI_PARLAY_EXPLANATIONS_MINUTES``), only while ``FBI_PARLAY_EXPLANATIONS=shadow`` (off by default): the
    explanation of each READY parlay whose matches have not started (``fbi.chronicle.parlay_explanation_job``, IA-259), kept ONCE into
    ``ai.parlay_explanations``. No model, no cost; nothing a reader, a pick or a decision reads.
  * ``last_news``  every 10 min, only while ``FBI_AI_LAST_NEWS=on`` (off by default): one search more of the news, of the last day, about two hours before
    the kick-off of the matches of level A (``fbi.ai.last_news``, IA-608), inside Exa's envelope.
  * ``eve_research``  every 30 min, 12:00-23:30 Bogotá, only while ``FBI_AI_EVE_RESEARCH=on`` (off by default; the owner's decision of 3 Dec
    2026): the press search the eve of the match for tomorrow's matches of priority group 1 (``fbi.ai.eve_research``, IA-265), inside Exa's
    own envelope. It writes what a match-day search writes; nothing a pick or a decision reads.
  * ``parlay_lab``  every 30 min (``FBI_PARLAY_LAB_MINUTES``), only while ``FBI_PARLAY_LAB=shadow`` (off by default): the permanent parlay laboratory
    (``fbi.picks.parlay_lab_job``, IA-257): the wave of the current six-hour slot (at most 1000 combinations of 2 to 5 legs from at most 800 selections in at
    most 15 s, registered as drawn) and the settlement of the combinations whose legs are all final, into ``ai.parlay_lab_*``. No model, no cost, no
    money; nothing a reader, a pick, a parlay or a decision reads.
  * ``chronicle_update``  every 2 min, only while ``FBI_CHRONICLE_LINEUP=shadow`` (off by default): for each E3 of the evaluation cycle of a
    match with a chronicle, one new version of it in ``ai.chronicles`` with the paragraph of the official line-up and the why of each
    selection, by template (``fbi.chronicle.update_job``, IA-116). No model, no cost; nothing a reader, a pick or a decision reads.
  * ``chronicle_review_v2``  every 60 min, only while ``FBI_CHRONICLE_REVIEW_V2=shadow`` (off by default): the single chronicle of each
    finished match judged on its cited facts (``chronicle-review-v2``, ``fbi.chronicle.review_v2``, IA-118) into ``ai.chronicle_reviews``.
    No model, no cost.
  * ``eval_cycle_shadow``  every 5 min (``FBI_EVAL_CYCLE_MINUTES``) and ``eval_cycle_e3`` every 60 s (``FBI_EVAL_CYCLE_E3_SECONDS``),
    only while ``FBI_EVAL_CYCLE`` is ``shadow`` (off by default): the evaluations E1-E4 of the tracked matches (``fbi.shadowjobs.eval_cycle``,
    IA-105..IA-108, ``eval-cycle-v1``) - E1 with each selection's line-up dependencies, E2 per new fact, E3 when the official line-up
    arrives (code only), E4 from T-20 to T-10 with the match read again - kept in ``intel.eval_runs`` and its tables, decision-v2's
    versions in ``intel.decisions_v2``, the owner's private alerts in ``intel.private_alerts`` and the chains through the cycle's API.
    Database and RAW only; the passes first/pre/final, decision-v1 and every reader are untouched.
  * ``selection_eval_shadow``  every 60 min (``FBI_SELECTION_EVAL_MINUTES``), only while ``FBI_SELECTION_EVAL`` is ``shadow`` (off by
    default): the one evaluation after the match of every selection settled in the last seven days (``fbi.shadowjobs.selection_eval``,
    IA-112, ``eval-sel-v1``), appended to ``intel.selection_evaluations``. Database only; nothing a reader, a pick or a decision reads.
  * ``council_reduced_shadow``  every 30 min (``FBI_COUNCIL_REDUCED_MINUTES``), only while ``FBI_COUNCIL_REDUCED`` is ``shadow`` (off by
    default): the reduced Council of every pass of the shadow (``fbi.shadowjobs.council_reduced``, IA-124, ``council-reduced-v1``) - the
    rules by default, the judge only where a material contradiction with value and time is recorded - appended to ``ai.council_reduced``.
    Database only, no model; nothing a reader, a pick or a decision reads.
  * ``source_credibility_shadow``  every 24 h (``FBI_SOURCE_CREDIBILITY_HOURS``), only while ``FBI_SOURCE_CREDIBILITY`` is ``shadow`` (off
    by default): the credibility of every source by type of fact with its interval (``fbi.shadowjobs.source_credibility``, IA-126,
    ``credibility-v2``), appended to ``ai.source_credibility``. Database only; it changes no status, tier or anything a reader reads.
  * ``signals_ingest``  every 15 min (``FBI_SIGNALS_MINUTES``), only while ``FBI_SIGNALS=shadow`` (off by default): the RSS feeds and
    sitemaps of the directory v2 (``fbi.news.signals``, IA-085) - only of sources the policy lets be read (authorised and signed by the
    owner), robots.txt first, conditional requests; titles, dates and links into ``news.items``, and for the pending sources only what
    it would have read (``news.feed_reads``, ``ai.source_policy_log``). No model, no Exa search, nothing a reader sees.
  * ``news_stories``  every 30 min (``FBI_NEWS_STORIES_MINUTES``), only while ``FBI_NEWS_STORIES=shadow`` (off by default): the news
    pipeline in shadow (``fbi.news.pipeline``, IA-099 to IA-102) - who each new article names, its story, the story's category, language,
    country and level, the rules of moderation; and, only with ``FBI_NEWS_TEXT=shadow`` (off by default), PrediGol's own text of the
    stories whose sources allow it, paid by the LAB (at most US$ 2 a month). Nothing a reader sees.
  * ``reference_refresh``  every 30 min: the reference feeds (``fbi.ingestion.reference``) -
    the provider's predictions (auxiliary), rounds, top scorers, coaches, transfers, sidelined,
    trophies, the odds catalogues and mapping - what is due on the documented cadence, at most
    ``FBI_REFERENCE_MAX_PER_RUN`` requests a run and never into the live reserve.
  * ``channel_daily``  every 10 min from 08:00 to noon in Bogotá, only while ``FBI_CHANNEL_DAILY`` is on (off by default): today's matches and
    yesterday's results to the channel of ``FBI_TELEGRAM_CHANNEL_ID``, once a day (``fbi.notify.channel_daily``, BE-140). Database only; it
    never says a price, a pick or a probability.
  * ``research_monitor`` (07:05 Bogotá) / ``research_v2_weekly`` (Monday 04:20 Bogotá)  the
    evolution loop (``fbi.research.loop``): results into memory and proposals for the owner.
    Database only; the weekly run only when the code changed or four weeks passed.

Standing cost is therefore about 12 requests/day, leaving roughly 48 of the
60-request budget for odds capture - enough for a Premier League matchday at
four reachable windows per fixture. The numbers are environment variables
rather than constants because the right cadence changes the moment the plan
does.
"""

from __future__ import annotations

import asyncio
import functools
import importlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import structlog
from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
    JobEvent,
    JobSubmissionEvent,
)
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from fbi.core.clock import now
from fbi.core.config import settings
from fbi.core.deadline import run_in_own_loop, run_with_deadline
from fbi.core.logging import configure as configure_logging
from fbi.core.logging import new_run_id
from fbi.core.turns import InTurns, shortest_turns, take_short_turns
from fbi.core.version import code_version
from fbi.odds.horizons import DEFAULT_HORIZON_DAYS
from fbi.odds.live_cadence import (
    DEFAULT_LIVE_DAILY_BUDGET,
    POLL_FLOOR_SECONDS,
    wake_interval,
)
from fbi.odds.partitions import ensure_partitions
from fbi.odds.schedule import NEAR_CLOSE_TOLERANCE_MINUTES
from fbi.ops import job_book, made_up, memwatch
from fbi.ops.heartbeat import (
    HeartbeatWriter,
    LivenessPulse,
    TickOutcome,
    default_worker_id,
    last_success,
    latest_heartbeat,
    next_run_after,
)
from fbi.ops.reaper import boot_time
from fbi.ops.run_watchdog import recover_runs, timeout_for
from fbi.ops.worker_lock import WorkerLock, holder

log = structlog.get_logger("worker")


def _booked(job_type: str) -> Callable[[job_book.F], job_book.F]:
    """RP-1.1: every pass of the job leaves one row in the ledger (``fbi.ops.job_book``), opened before and closed after, also on failure."""
    return job_book.booked_job(job_type, lambda: _connect)


# Defaults follow the plan. On the free plan the provider shows fixtures about a
# day ahead and history is a few requests a day; on a paid plan the worker looks
# four days ahead (so T-72h and T-48h become reachable) and the historical
# migration runs every hour, always behind the live reserve it computes itself.
PAID_PLAN = settings.provider_plan.plan != "free"
NEAR_CLOSE_SPAN_MINUTES = 2 * NEAR_CLOSE_TOLERANCE_MINUTES
"""Width of the near-close opportunity: the planner accepts a fixture within that many
minutes either side of the configured window."""

TICK_MINUTES = int(os.environ.get(
    "FBI_ODDS_TICK_MINUTES", str(max(1, NEAR_CLOSE_SPAN_MINUTES - 1))))
"""How often the capture tick runs, and it cannot be coarser than the near-close window.

It was 15 minutes against a 6-minute window, so the closing price was captured on about
40% of fixtures - and /odds/live keeps no history, so the other 60% are unrecoverable. The
closing line is the most informative price there is: it is the market's final word and the
benchmark any edge is measured against.

Ticking more often is nearly free. The planner computes what is due from the database and
a tick with nothing due issues no provider request at all, while the 45-minute prematch
tolerance and the covered-key de-duplication keep the extra ticks from re-requesting a
window already captured. The cost is a few database queries, not quota."""
FIXTURES_SYNC_HOURS = int(os.environ.get("FBI_FIXTURES_SYNC_HOURS", "6" if PAID_PLAN else "12"))
"""Every current season's whole fixture list, one request each (~124 a run). Six hours, not
twelve: a cup draw published in the morning reached the database at the next run, and a
match announced 3 days out had already missed its T-72h price window."""
FIXTURES_HORIZON_DAYS = int(os.environ.get(
    "FBI_FIXTURES_HORIZON_DAYS", str(DEFAULT_HORIZON_DAYS) if PAID_PLAN else "1"))
"""Four days was the Free-plan figure, kept after the upgrade by oversight.

Prices were measured at T-18.2 days, so a four-day horizon meant a fixture ten days
out was not in the database at all, the capture planner could not see it, and the
earliest and least efficient part of its price series - the part no later request can
recover - was never captured. Under the LEAGUE strategy the wider horizon costs the
same one request per competition-season."""
RESULTS_SYNC_HOURS = int(os.environ.get("FBI_RESULTS_SYNC_HOURS", "6"))
RESULTS_LOOKBACK_DAYS = int(os.environ.get("FBI_RESULTS_LOOKBACK_DAYS", "1"))
QUALITY_SWEEP_HOURS = int(os.environ.get("FBI_QUALITY_SWEEP_HOURS", "6"))
CONTEXT_REFRESH_HOURS = int(os.environ.get("FBI_CONTEXT_REFRESH_HOURS", "12"))
"""League tables and injury reports for the active seasons (fbi.ingestion.context_refresh)."""
CONTEXT_DUE_MINUTES = int(os.environ.get("FBI_CONTEXT_DUE_MINUTES", "30"))
"""Tables a finished match changed, injury lists of the next 48 hours (``refresh_due_context``).

The provider updates a table every hour and injuries every four hours; the twelve-hour
cycle above left a table up to half a day behind the match that changed it."""
ELO_REFRESH_HOURS = int(os.environ.get("FBI_ELO_REFRESH_HOURS", "6"))
"""Elo recomputed from every stored result (fbi.features.elo_refresh). The ratings were
computed once and never extended; six hours keeps them within a matchday."""
CATALOGUE_REFRESH_HOURS = int(os.environ.get("FBI_CATALOGUE_REFRESH_HOURS", "24"))
"""Seasons and coverage flags from one /leagues request (fbi.ingestion.catalogue_refresh)."""
RESULTS_REPAIR_MINUTES = int(os.environ.get("FBI_RESULTS_REPAIR_MINUTES", "30"))
"""Tracked fixtures over three hours past kick-off that still do not say they finished,
re-read by id (20 per request). It rode along with the six-hourly results sync, so a
match the live follower missed could stay "awaiting a result" for six hours."""
REFERENCE_MINUTES = int(os.environ.get("FBI_REFERENCE_MINUTES", "30"))
REFERENCE_MAX_PER_RUN = int(os.environ.get("FBI_REFERENCE_MAX_PER_RUN", "300"))
"""Reference feeds (fbi.ingestion.reference). 300 a run caps the first fill - ~80,000 players' sidelined
and trophies, ~2,600 teams' coaches and transfers - at 14,400 requests a day; afterwards a day needs about
3,000 (predictions three times a match, rounds and top lists daily, people weekly)."""
FINAL_PREMATCH_MINUTES = int(os.environ.get("FBI_FINAL_PREMATCH_MINUTES", "60"))
"""The provider's last pre-match prices for every tracked match played in the last six days,
read once each (fbi.odds.final_prematch). It keeps them seven days, so the matches the capture
missed while the worker was down are recovered as long as it comes back within the week."""
LIVE_MATCH_SECONDS = int(os.environ.get("FBI_LIVE_MATCH_SECONDS", "60"))
AI_DAY_FOLLOW_MINUTES = 30
"""How often the closed days are re-read for a new revision of their CIERRE DEL DÍA (database only)."""
LIVE_MATCH_MAX_REQUESTS = int(os.environ.get("FBI_LIVE_MATCH_MAX_REQUESTS", "10"))
LIVE_MATCH_RESERVE = int(os.environ.get("FBI_LIVE_MATCH_RESERVE", "3000"))
"""Matches in play are followed through the fixture feed every minute: state, events,
statistics and line-ups for 20 fixtures per request (fbi.ingestion.live_match). It stops
when fewer than LIVE_MATCH_RESERVE requests are left today, so the odds capture - which
comes first - always keeps its share."""
LIVE_SCORE = os.environ.get("FBI_LIVE_SCORE", "0").strip().lower() in {"1", "on", "true", "yes"}
"""BE-153: with it, the same job wakes every 20 seconds, asks for the one list of what is in play and reads at once the matches where the
score, the status or an event moved (fbi.ingestion.live_score); every match is still read whole once every LIVE_MATCH_SECONDS. Off by default:
the job is then exactly the minute's follow."""
LIVE_WAKE_SECONDS = min(LIVE_MATCH_SECONDS, 20) if LIVE_SCORE else LIVE_MATCH_SECONDS
"""The sweep reads the database only (about 10 s). It used to be run by hand, so the
Data Quality page showed whatever the last manual run found - two days old after
the machine was off."""
BACKFILL_HOURS = int(os.environ.get("FBI_BACKFILL_HOURS", "1" if PAID_PLAN else "6"))
BACKFILL_MAX_PER_RUN = int(os.environ.get("FBI_BACKFILL_MAX_PER_RUN", "1500" if PAID_PLAN else "6"))
LIVE_TICK_SECONDS = int(os.environ.get(
    "FBI_LIVE_TICK_SECONDS", str(wake_interval(POLL_FLOOR_SECONDS))))
"""How often the live job WAKES. How often it CALLS is the cadence's decision.

HALF the 30 s capture interval, and the halving is the point. The provider's
measured refresh period is ~31 s - 12 calls 10.4 s apart returned 5 distinct
payloads, every fixture's ``update`` stamp moving together once every three
ticks - so 30 s is the interval worth capturing at. Waking at 30 s to capture
every 30 s produced 60 s: the wake-up arrives a fraction before its own
deadline, the cadence correctly declines, and the next one is a full interval
late. The first night of live capture ran at exactly half the intended rate for
this reason, and a missed in-play refresh cannot be re-fetched.

A wake-up is not a request. The job asks the database whether anything could be
on the pitch and returns without calling the provider when nothing is - so a
night with no football costs a handful of queries and no quota at all."""
LIVE_DAILY_BUDGET = int(os.environ.get(
    "FBI_LIVE_DAILY_BUDGET", str(DEFAULT_LIVE_DAILY_BUDGET)))
PIPELINE_MINUTES = int(os.environ.get("FBI_PIPELINE_MINUTES", "30"))
QUOTES_MINUTES = int(os.environ.get("FBI_QUOTES_EXTRACT_MINUTES", "10"))
QUOTES_PER_RUN = int(os.environ.get("FBI_QUOTES_PER_RUN", "300"))
QUOTES_RUN_SECONDS = float(os.environ.get("FBI_QUOTES_RUN_SECONDS", "240"))
QUOTES_ENABLED = os.environ.get("FBI_QUOTES_EXTRACT", "1").strip().lower() not in {"0", "off", "false", "no"}
"""The price clock (plan F1): the structured markets of every RAW /odds payload, a bounded pass every QUOTES_MINUTES.
Database and the RAW files only - no request to the provider. FBI_QUOTES_EXTRACT=0 switches it off without a deploy;
FBI_QUOTES_MIN_FREE_GB / FBI_QUOTES_MAX_TABLE_GB are its disk and size brakes."""
QUOTES_MIN_FREE_GB = float(os.environ.get("FBI_QUOTES_MIN_FREE_GB", "8"))
QUOTES_MAX_TABLE_GB = float(os.environ.get("FBI_QUOTES_MAX_TABLE_GB", "25"))
BOOK_MINUTES = int(os.environ.get("FBI_ODDS_BOOK_MINUTES", "10"))
BOOK_PER_RUN = int(os.environ.get("FBI_ODDS_BOOK_PER_RUN", "1500"))
BOOK_RUN_SECONDS = float(os.environ.get("FBI_ODDS_BOOK_RUN_SECONDS", "240"))
"""The current-price book (plan Cuotas, BE-010): ``FBI_ODDS_BOOK`` (``settings.odds.book_enabled``, off by default) decides whether
the job is scheduled at all; these are its cadence and its budget. Database and the RAW files only - no request to the provider."""
BOOK_REFRESH_MINUTES = int(os.environ.get("FBI_ODDS_BOOK_REFRESH_MINUTES", "5"))
BOOK_REFRESH_PER_RUN = int(os.environ.get("FBI_ODDS_BOOK_REFRESH_PER_RUN", "400"))
BOOK_REFRESH_RUN_SECONDS = float(os.environ.get("FBI_ODDS_BOOK_REFRESH_RUN_SECONDS", "240"))
"""The book refreshes (plan Cuotas, BE-011): ``FBI_ODDS_BOOK_REFRESH`` with ``FBI_ODDS_BOOK`` (``settings.odds.book_refresh_enabled``,
off by default) decides whether the job is scheduled; these are its tick, its most asks a pass and its time a pass. Its daily budget
and its floor are ``FBI_ODDS_BOOK_DAILY_BUDGET`` / ``FBI_ODDS_BOOK_RESERVE`` (``fbi.odds.book_refresh``)."""
STRUCTURE_MINUTES = int(os.environ.get("FBI_COMPETITION_STRUCTURE_MINUTES", "15"))
STRUCTURE_PER_RUN = int(os.environ.get("FBI_COMPETITION_STRUCTURE_PER_RUN", "400"))
STRUCTURE_RUN_SECONDS = float(os.environ.get("FBI_COMPETITION_STRUCTURE_RUN_SECONDS", "240"))
STRUCTURE_SWEEP_SECONDS = float(os.environ.get("FBI_COMPETITION_STRUCTURE_SWEEP_SECONDS", "900"))
STRUCTURE_SWEEP_HOUR, STRUCTURE_SWEEP_MINUTE = 9, 40
STRUCTURE_ENABLED = os.environ.get("FBI_COMPETITION_STRUCTURE", "1").strip().lower() not in {"0", "off", "false", "no"}
"""The stages and ties of the competitions (plan F2): which phase of a competition every match belongs to and which tie it is a
leg of, derived from the fixtures already stored (``fbi.competitions``). Database only - no request to the provider. A pass
every STRUCTURE_MINUTES builds the seasons never built, those built by older rules and those with a match near now (a bounded
number, a bounded time); a sweep at STRUCTURE_SWEEP_HOUR:STRUCTURE_SWEEP_MINUTE UTC reads every season, so that a result the
provider corrects long after its season ended still reaches its tie. FBI_COMPETITION_STRUCTURE=0 switches both off without a
deploy: the columns it fills (``fixtures.stage_id`` / ``leg`` / ``tie_id``) then simply stop being refreshed."""
REFEREE_MINUTES = int(os.environ.get("FBI_REFEREE_IDENTITY_MINUTES", "60"))
REFEREE_SWEEP_HOUR, REFEREE_SWEEP_MINUTE = 9, 50
REFEREE_ENABLED = os.environ.get("FBI_REFEREE_IDENTITY", "1").strip().lower() not in {"0", "off", "false", "no"}
"""The identity of the referees (plan F3): who is who among the spellings the provider wrote, and who officiated each match,
derived from the facts already stored (``fbi.people``). Database only - no request to the provider. A pass every REFEREE_MINUTES
places the spellings nobody has placed (most hours there are none: no ledger row); a sweep at REFEREE_SWEEP_HOUR:REFEREE_SWEEP_MINUTE
UTC audits the result and logs what is off. FBI_REFEREE_IDENTITY=0 switches both off without a deploy: the matches then simply
stop getting a referee id and the readers keep the text they read before."""
PLAYER_HISTORY_MINUTES = int(os.environ.get("FBI_PLAYER_HISTORY_MINUTES", "240"))
PLAYER_HISTORY_SWEEP_HOUR, PLAYER_HISTORY_SWEEP_MINUTE = 10, 0
PLAYER_HISTORY_ENABLED = os.environ.get("FBI_PLAYER_HISTORY", "1").strip().lower() not in {"0", "off", "false", "no"}
"""The clubs and national-team caps of the players, and the careers of the coaches tied to the person and the club (plan F3),
derived from the facts already stored (``fbi.people``). Database only - no request to the provider. A pass every
PLAYER_HISTORY_MINUTES reads the players of the matches, transfers and squad lists of the last days and writes the difference (most
passes write nothing: no ledger row); a sweep at PLAYER_HISTORY_SWEEP_HOUR:PLAYER_HISTORY_SWEEP_MINUTE UTC (after the referees')
reads everyone, which catches what arrived late, and audits the tables. FBI_PLAYER_HISTORY=0 switches both off without a deploy:
the tables then simply stop being refreshed and the readers keep what they read before."""
KNOWLEDGE_MINUTES = int(os.environ.get("FBI_MATCH_KNOWLEDGE_MINUTES", "30"))
KNOWLEDGE_DAYS = int(os.environ.get("FBI_MATCH_KNOWLEDGE_DAYS", "10"))
KNOWLEDGE_SWEEP_DAYS = int(os.environ.get("FBI_MATCH_KNOWLEDGE_SWEEP_DAYS", "400"))
KNOWLEDGE_PER_RUN = int(os.environ.get("FBI_MATCH_KNOWLEDGE_PER_RUN", "300"))
KNOWLEDGE_RUN_SECONDS = float(os.environ.get("FBI_MATCH_KNOWLEDGE_RUN_SECONDS", "240"))
KNOWLEDGE_SWEEP_SECONDS = float(os.environ.get("FBI_MATCH_KNOWLEDGE_SWEEP_SECONDS", "900"))
KNOWLEDGE_SWEEP_HOUR, KNOWLEDGE_SWEEP_MINUTE = 10, 30
KNOWLEDGE_ENABLED = os.environ.get("FBI_MATCH_KNOWLEDGE", "1").strip().lower() not in {"0", "off", "false", "no"}
FAMILY_MINUTES = int(os.environ.get("FBI_FAMILY_FORECAST_MINUTES", "180"))
FAMILY_ENABLED = os.environ.get("FBI_FAMILY_FORECASTS", "1").strip().lower() not in {"0", "off", "false", "no"}
"""The forecast of the counts (plan F10: the goals of each half, corners, cards): every FAMILY_MINUTES the upcoming matches are forecast by
each family and what is new is written to the forecast table under ``family-v1`` (``fbi.families.job``). Database only - no request to the
provider, no language model - and invisible to every user: the page of the forecast of a match reads another version. FBI_FAMILY_FORECASTS=0
switches it off."""
"""Match Knowledge (plan F7): a finished match as one object in layers (``fbi.knowledge``), built from the facts already stored once the
match has been settled (26 hours after kick-off), and built again, as a new row that names the one it replaced, only when what it was built
from has changed. Database only - no request to the provider, and nothing a user sees until FBI_KNOWLEDGE_USERS says so. A pass every
KNOWLEDGE_MINUTES looks at the matches of the last KNOWLEDGE_DAYS days (a bounded number of rows, a bounded time; most passes write nothing:
no ledger row); a sweep at KNOWLEDGE_SWEEP_HOUR:KNOWLEDGE_SWEEP_MINUTE UTC looks at the last KNOWLEDGE_SWEEP_DAYS days, which catches a
result the provider corrects weeks later and a rule that changed. FBI_MATCH_KNOWLEDGE=0 switches both off without a deploy: the rows
stop being refreshed and the readers keep what they read before."""
NOTIFY_MINUTES = int(os.environ.get("FBI_NOTIFY_MINUTES", "10"))
AI_REPORT_HOUR = int(os.environ.get("FBI_AI_REPORT_HOUR", "6"))
"""The daily research report is written from this hour (Bogotá), once a day: a check every
AI_CHECK_MINUTES writes it when the hour has passed and the day has none - so a worker that was
down at six writes it when it comes back. Database, plus the LLM and search APIs when the owner
configured them; zero API-Football requests."""
AI_CHECK_MINUTES = int(os.environ.get("FBI_AI_CHECK_MINUTES", "15"))
AI_REVIEW_MINUTES = int(os.environ.get("FBI_AI_REVIEW_MINUTES", "60"))
AI_CYCLE_MINUTES = int(os.environ.get("FBI_AI_CYCLE_MINUTES", "15"))
"""The AI decision layer's analysis cycle (``fbi.ai.cycle``): packets, evidence, reviews and the per-match
analyses of the next days. Database only unless a model or a search API is configured."""
AI_LEARN_HOUR = int(os.environ.get("FBI_AI_LEARN_HOUR", "7"))
"""Post-mortems, memory, patterns and the AI's shadow report, daily at HH:35 Bogotá (after the monitor)."""
AI_REQUESTS_MINUTES = 2
AI_BATCH_POLL_MINUTES = int(os.environ.get("FBI_AI_BATCH_POLL_MINUTES", "5"))
"""How often the open Message Batches are asked about (``fbi.ai.batch.poll``). A batch ends within the hour in the usual case and
within 24 h at the latest; with none open the job is a single query."""
AI_PACKAGE_MINUTES = int(os.environ.get("FBI_AI_PACKAGE_MINUTES", "10"))
"""How often the passes without a state are turned into one (``fbi.ai.match_runs.run``): the ``mcp-v1`` package of each, its slices measured,
a row of ``ai.match_runs``. Database only - no model, no search, no request - and a single query when nothing waits. ``FBI_AI_PACKAGE=0``
(or ``FBI_AI_MODE=off``) stops it; the rows already written stay."""
AI_ORCHESTRATE_MINUTES = max(1, int(os.environ.get("FBI_AI_ORCHESTRATE_MINUTES", "5")))
"""How often the orchestrator looks for matches to run the shadow engines on (``fbi.ai.orchestrator.run``, plan IA, phase 3): ``ma-v1``,
``ma-v1-h`` and ``cs-v1`` over the matches the analysis cycle already reviewed, in the LAB workspace only. Inert until the owner's three words
(``FBI_AI_ENGINES``, ``FBI_AI_SHADOW_SAMPLE``, ``FBI_AI_AGENTS``) all say so (``AiSettings.orchestrate``): then the job does not even open a
connection. A value below 1 counts as 1."""
AI_SWITCHES_MINUTES = 10
"""How often the worker looks at the owner's words it runs with and leaves a trace when they changed (``fbi.ai.gates.record_switches``): one
query when nothing changed, one row when something did. The first look is one minute after the worker starts, so a change made in the environment
- which means a new worker - is written within the minute."""
RESEARCH_MONITOR_HOUR = int(os.environ.get("FBI_RESEARCH_MONITOR_HOUR", "7"))
"""The evolution loop's daily monitor (Bogotá): the shadow-pick audit and the prospective
evaluation, turned into memory and proposals. Seconds of database reads, zero requests."""
RESEARCH_V2_WEEKDAY = os.environ.get("FBI_RESEARCH_V2_WEEKDAY", "mon")
RESEARCH_V2_HOUR = int(os.environ.get("FBI_RESEARCH_V2_HOUR", "4"))
"""The weekly research-V2 run (Bogotá), in its own process so its memory is returned; it runs
only when the code changed or the last run is four weeks old (``fbi.research.loop.v2_due``)."""
INTEL_DECIDE_MINUTES = int(os.environ.get("FBI_INTEL_DECIDE_MINUTES", "15"))
"""PrediGol Intelligence's decision layer (``fbi.intel.cycle.run_decide``): the next 36 hours' candidates through the
ten filters, written at their checkpoints; the picks of the day of daily-set-v6 once the AI has read the day. Shadow,
database only, zero requests and zero model calls."""
INTEL_NIGHTLY_HOUR, INTEL_NIGHTLY_MINUTE = 7, 50
"""After the AI's learning (07:35): outcomes, post-mortems pm-v4, memory, calibration, leakage audit, the report."""
INTEL_WEEKLY_WEEKDAY, INTEL_WEEKLY_HOUR, INTEL_WEEKLY_MINUTE = "mon", 4, 40
"""The market discovery engine, weekly (Bogotá)."""
REPO_ROOT = Path(__file__).resolve().parents[2]
"""The pick reviewer over today's and tomorrow's sets: rules every run (stored only when the
flags change), the model only when the picks or the day's claims changed."""


async def _tick() -> TickOutcome:
    """One scheduler tick: partitions, then the windows that are due.

    The planner decides what "due" means; a tick that finds nothing due costs
    zero provider calls. The ledger records every tick that did something.
    """
    from scripts.capture_odds import _build_planner, _client, _upcoming

    from fbi.core.clock import today
    from fbi.odds.capture import OddsCaptureService
    from fbi.odds.repository import OddsRepository
    from fbi.odds.schedule import validate_plan
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        ensure_partitions(conn, today=today())
        fixtures = _upcoming(conn, 96)
        if not fixtures:
            log.info("tick.nothing_scheduled")
            return "nothing_scheduled"
        planner = _build_planner()
        repo = OddsRepository(conn)
        ids = [f.provider_fixture_id for f in fixtures]
        covered = planner.covered_keys(repo.window_observations_since(since=now() - timedelta(hours=24),
                                                                      provider_fixture_ids=ids))
        asked = repo.last_asked(provider_fixture_ids=ids, since=now() - timedelta(days=4))
        tasks = planner.plan(fixtures, at=now(), already_done=covered, last_asked=asked)
        if not tasks:
            log.info("tick.nothing_due", fixtures=len(fixtures), next_window=planner.next_run_at(fixtures, at=now()))
            return "nothing_due"
        check = validate_plan(
            tasks, at=now(), budget_remaining=settings.api_football.daily_budget,
            known_fixture_ids={f.provider_fixture_id for f in fixtures},
        )
        if not check.ok:
            log.error("tick.plan_rejected", issues=check.issues)
            return "plan_rejected"
        provider = ApiFootballProvider(_client(), market_filter=settings.odds.market_filter)
        try:
            service = OddsCaptureService(conn, provider, planner, raw_root=settings.runtime.raw_store_dir)
            await service.capture(fixtures)
        finally:
            await provider.aclose()
    # A fresh price is evaluated at once, not up to half an hour later - but beside the tick, not inside it. On
    # the server a pass takes minutes, and a tick that waited for it missed its next windows and its own heartbeat:
    # on 9 Oct 2026 at 11:48 UTC the worker was restarted as stale while two passes waited on each other.
    _request_pipeline()
    return "captured"


async def _live_tick() -> None:
    """In-play capture: the book as it stands NOW. Its own pipeline, sharing only client and quota.

    This job can reach market.live_fixture_current and market.live_odds_current and nothing else -
    LiveCaptureService holds no pre-match repository - so an in-play price cannot land in the pre-match series,
    a model or the backtest from here. Both tables are ephemeral (revision 0068): a wake-up with nothing in play
    still purges what left the live book, at the cost of one DELETE and no request.
    """
    from scripts.capture_odds import _client

    from fbi.core.clock import today
    from fbi.odds.live_capture import LiveCaptureService
    from fbi.odds.partitions import ensure_partitions
    from fbi.providers.api_football import ApiFootballProvider
    from fbi.providers.quota import read_usage

    new_run_id()
    cfg = settings.api_football
    with _connect() as conn:
        remaining = read_usage(
            conn, budget=min(cfg.daily_budget, cfg.per_day_limit)
        ).remaining
        service = LiveCaptureService(
            conn, provider=None, live_daily_budget=LIVE_DAILY_BUDGET  # type: ignore[arg-type]
        )
        decision = service.plan(remaining_quota=remaining)
        if not decision.should_capture:
            purged = service.purge_stale()
            log.debug("live_tick.skipped", reason=decision.reason,
                      next_in_seconds=decision.next_in_seconds, purged_fixtures=purged.fixtures)
            return
        ensure_partitions(conn, today=today())
        provider = ApiFootballProvider(_client())
        try:
            report = await LiveCaptureService(
                conn, provider, live_daily_budget=LIVE_DAILY_BUDGET
            ).capture(remaining_quota=remaining)
        finally:
            await provider.aclose()
    if report.captured:
        log.info("live_tick.captured", fixtures=report.fixtures_priced,
                 written=report.quotes_written, duplicate=report.quotes_duplicate,
                 untracked=report.quotes_untracked, suspended=report.values_suspended,
                 book_fixtures=report.book_fixtures, book_quotes=report.book_quotes,
                 raw_kept=report.raw_kept, accounting_holds=report.accounting_holds)


async def _live_match_tick() -> None:
    """Follow tracked matches in play. Spends nothing when none is. With FBI_LIVE_SCORE it wakes three times a minute, and between two whole
    passes only reads the matches where something moved. It goes before the other jobs for as long as it lasts (BE-164)."""
    from scripts.capture_odds import _client

    from fbi.ingestion import live_score
    from fbi.ingestion.live_match import (
        capture_live_matches,
        fixtures_to_follow,
        prematch_lineups_due,
        refresh_prematch_lineups,
    )
    from fbi.providers.api_football import ApiFootballProvider
    from fbi.providers.quota import read_usage

    cfg = settings.api_football
    with shortest_turns(), _connect() as conn:
        moment = now()
        matches = fixtures_to_follow(conn, at=moment)
        whole = not LIVE_SCORE or live_score.MEMORY.whole_due(moment, every=timedelta(seconds=LIVE_MATCH_SECONDS))
        lineups = whole and bool(prematch_lineups_due(conn, at=moment))
        if not matches and not lineups:
            return
        remaining = read_usage(conn, budget=min(cfg.daily_budget, cfg.per_day_limit)).remaining
        if remaining < LIVE_MATCH_RESERVE:
            log.warning("live_match.skipped", reason="quota reserve", remaining=remaining)
            return
        new_run_id()
        provider = ApiFootballProvider(_client())
        report = None
        try:
            if matches and LIVE_SCORE:
                report = await live_score.follow(conn, provider, matches, whole=whole, max_requests=LIVE_MATCH_MAX_REQUESTS)
            elif matches:
                report = await capture_live_matches(conn, provider, max_requests=LIVE_MATCH_MAX_REQUESTS)
            if lineups:
                # the line-ups of the next 75 minutes, before the follow takes those matches (REVIEW point 7)
                await refresh_prematch_lineups(conn, provider)
        finally:
            await provider.aclose()
    if report is not None and report.ended:
        _request_settlement(report.ended, "live_follow")


async def _lineup_watch() -> None:
    """The pre-match line-up watch (IA-069): in shadow, the line-ups of the next 90 minutes recorded as arrivals only. On a
    loop of its own (OWN_LOOP_JOBS) so its provider calls never hold the live jobs; it re-reads its switch every pass."""
    from fbi.ingestion.lineup_watch import run_watch_job

    new_run_id()
    with _connect() as conn:
        await run_watch_job(conn)


async def _context_refresh() -> None:
    """Tables and injuries for the current seasons: what the Match Center shows as context."""
    from scripts.capture_odds import _client

    from fbi.ingestion.context_refresh import refresh_context
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            await refresh_context(conn, provider)
        finally:
            await provider.aclose()


async def _context_due() -> None:
    """Only what a match made due: a changed table, the injury lists of the next two days."""
    from scripts.capture_odds import _client

    from fbi.ingestion.context_refresh import refresh_due_context
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            await refresh_due_context(conn, provider)
        finally:
            await provider.aclose()


async def _results_repair() -> None:
    """Fixtures past kick-off that still do not say they finished, by id; and one more read
    of each finished match once it has settled (final statistics, corrected events)."""
    from scripts.capture_odds import _client

    from fbi.ingestion.live_match import refresh_post_match, repair_stale_results
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            repaired = await repair_stale_results(conn, provider)
            await refresh_post_match(conn, provider)
        finally:
            await provider.aclose()
    if repaired.ended:
        _queue_settlement(repaired.ended, "results_repair")
        _settle_now()


async def _final_prematch() -> None:
    """Each played match's last pre-match prices, once, for the closing-line benchmark."""
    from scripts.capture_odds import _client

    from fbi.odds.final_prematch import recover_final_prematch
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client(), market_filter=settings.odds.market_filter)
        try:
            await recover_final_prematch(conn, provider)
        finally:
            await provider.aclose()


async def _reference_refresh() -> None:
    """What the reference feeds have due: the provider's predictions (auxiliary, never a model input), rounds,
    top lists, coaches, transfers, sidelined, trophies, the odds catalogues and mapping."""
    from scripts.capture_odds import _client

    from fbi.coverage import depth as reference_depth
    from fbi.ingestion.reference import refresh_reference
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            # PM-04-04: the depth of each competition, read only while FBI_REFERENCE_DEPTH is on.
            await refresh_reference(conn, provider, daily_budget=settings.provider_plan.effective_budget,
                                    max_requests=REFERENCE_MAX_PER_RUN,
                                    prematch_windows=settings.odds.prematch_windows,
                                    depths=reference_depth.current)
        finally:
            await provider.aclose()


async def _catalogue_refresh() -> None:
    """Which season is current, and the coverage flags: one /leagues request a day."""
    from scripts.capture_odds import _client

    from fbi.ingestion.catalogue_refresh import refresh_catalogue
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            await refresh_catalogue(conn, provider)
        finally:
            await provider.aclose()


async def _daily_fixtures_sync() -> None:
    """Refresh the fixture list for active competitions.

    The horizon is deliberately short. On the free plan ``/fixtures?date=`` is
    served only for about a day either side of today, so a longer horizon does
    not see further - it just spends requests on refusals. Running often is
    what buys reach here, not asking for more at once.
    """
    from scripts.capture_odds import _client, _connect

    from fbi.ingestion.fixtures import SyncStrategy, sync_fixtures
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    # On the free plan the league query is always refused; asking anyway spent
    # one request of our budget per run just to be told so again.
    strategy = SyncStrategy.DATE if settings.provider_plan.plan == "free" else SyncStrategy.AUTO
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            await sync_fixtures(conn, provider, horizon_days=FIXTURES_HORIZON_DAYS, strategy=strategy)
        finally:
            await provider.aclose()


async def _results_sync() -> None:
    """Close the loop on fixtures that have been played.

    Without this a fixture whose kick-off passed keeps saying 'NS' for ever,
    because the fixture sync only looks forward. And the window to fix it is
    narrow: the free plan stops serving a date about a day after it passes, so
    a result missed today is missed permanently. That is why this runs on its
    own short cycle instead of riding along with a daily job.
    """
    from scripts.capture_odds import _client, _connect

    from fbi.ingestion.results import sync_results
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        provider = ApiFootballProvider(_client())
        try:
            await sync_results(conn, provider, lookback_days=RESULTS_LOOKBACK_DAYS)
            # What the date sweep left behind (a day the worker was off): by id.
            from fbi.ingestion.live_match import repair_stale_results
            await repair_stale_results(conn, provider)
        finally:
            await provider.aclose()


async def _historical_backfill() -> None:
    """Carry on with pending history - only what live capture can spare.

    The backfill computes its own reserve for the next 24 h of odds windows
    and standing syncs, and defers entirely when the day's remaining budget is
    inside it. History is seeded deliberately with ``scripts.backfill seed``; the
    worker never widens the scope on its own. What it does seed is the refresh of
    the scope it already has: a monthly player-profile sweep and a weekly round of
    current squads (fbi.ingestion.people).

    With FBI_PLAYER_CAREERS on (BE-152), what this hour's history leaves of its requests goes to the seasons of
    the players' careers (fbi.ingestion.careers), under their own name and never the day's last 15,000.
    """
    from scripts.capture_odds import _client

    from fbi.coverage import depth as reference_depth
    from fbi.ingestion import careers
    from fbi.ingestion.backfill import run_backfill, seed_current_details
    from fbi.ingestion.people import seed_people_refresh, seed_player_seasons
    from fbi.providers.api_football import ApiFootballProvider

    new_run_id()
    with _connect() as conn:
        # Player profiles monthly, current squads weekly: a refresh of the tracked scope,
        # queued behind everything else in the same budget-guarded backfill.
        seed_people_refresh(conn, at=now())
        # The provider's season player statistics of current seasons, weekly (core.player_season_stats).
        # With FBI_REFERENCE_DEPTH on (PM-04-04): P0 to P2 only, never a «minima» competition.
        seed_player_seasons(conn, at=now(), depths=reference_depth.current)
        # Played matches of the current seasons whose detail nobody fetched (the live follower missed them).
        seed_current_details(conn)
        provider = ApiFootballProvider(_client())
        try:
            report = await run_backfill(
                conn, provider, max_requests=BACKFILL_MAX_PER_RUN,
                daily_budget=settings.provider_plan.effective_budget,
                prematch_windows=settings.odds.prematch_windows,
            )
            log.info("backfill.tick", done=report.done, refused=report.refused, failed=report.failed,
                     allowance=report.allowance, reserve=report.reserve, deferred=report.deferred_reason)
            if careers.enabled() and careers.awake(now()):
                added = careers.seed(conn, at=now())
                seasons = await run_backfill(
                    conn, provider, max_requests=BACKFILL_MAX_PER_RUN - report.attempted,
                    daily_budget=settings.provider_plan.effective_budget,
                    prematch_windows=settings.odds.prematch_windows, only=careers.KIND, floor=careers.FLOOR,
                )
                log.info("player_careers.tick", added=added, done=seasons.done, failed=seasons.failed, rows=seasons.rows_written,
                         allowance=seasons.allowance, deferred=seasons.deferred_reason)
        finally:
            await provider.aclose()


class OnePass:
    """A job that runs one pass at a time, and never loses a request.

    A request that arrives while a pass runs is not run beside it: two pick pipelines at once only wait on each
    other's locks - on the server, 9 Oct 2026, twenty passes waited about four minutes each for another one's
    transaction to end - and take the database's time from everything else. It is folded into exactly one more
    pass, started as soon as the running one ends, so a price captured meanwhile is still evaluated.

    Every request raises the flag BEFORE it tries the gate, and the pass holding the gate looks at the flag AFTER
    it lets go: whichever way two threads interleave, a raised flag is always seen by someone who then runs.
    """

    def __init__(self, fn: Callable[[], None], name: str) -> None:
        self._fn = fn
        self._name = name
        self._gate = threading.Lock()
        self._again = threading.Event()

    @property
    def running(self) -> bool:
        return self._gate.locked()

    def __call__(self) -> bool:
        """Run the pass now, or leave it to the pass already running. True when this call ran at least one."""
        self._again.set()
        ran = False
        while self._again.is_set():
            if not self._gate.acquire(blocking=False):
                log.info("job.folded", job=self._name)  # the running pass will see the flag when it ends
                return ran
            try:
                if self._again.is_set():
                    self._again.clear()
                    try:
                        self._fn()
                    except Exception as exc:  # the pass records its own failures; a waiting request still runs
                        log.error("job.pass_failed", job=self._name, error=f"{type(exc).__name__}: {exc}"[:300])
                    ran = True
            finally:
                self._gate.release()
        return ran


def _pipeline_once() -> None:
    """Forecasts, evaluation of captured prices, settlement. Never raises into
    the capture: a failure is logged and recorded in its own ledger run."""
    from fbi.picks.pipeline import run_pipeline

    try:
        with _connect() as conn:
            run_pipeline(conn, at=now(), code_version=code_version())
    except Exception as exc:  # the capture has already been committed
        log.error("pipeline.failed", error=f"{type(exc).__name__}: {exc}"[:300])


_pipeline_now = OnePass(_pipeline_once, "pick_pipeline")
"""The pick pipeline, one pass at a time: the 30-minute job and the request after every capture share it."""

_ended_lock = threading.Lock()
_ended: dict[int, str] = {}
"""Matches that just ended, waiting for the fast settlement, with who found them (the settlement-latency path)."""


def _queue_settlement(fixture_ids: list[int], path: str) -> None:
    with _ended_lock:
        for fid in fixture_ids:
            _ended.setdefault(fid, path)


def _settle_once() -> None:
    """Settle the bets on the matches that just ended (fbi.picks.fast_settlement): one match per transaction,
    its own ledger run. A match another pass is settling is put back for the next request; anything else that
    fails is logged and left to the pipeline's pass, which settles whatever is still open."""
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from fbi.picks.fast_settlement import settle_fixtures

    with _ended_lock:
        todo = dict(_ended)
        _ended.clear()
    if not todo:
        return
    deferred: list[int] = []
    try:
        with _connect() as conn:
            ledger = RunLedger(conn)
            run_id = ledger.open("pick_settlement", params={"fixtures": len(todo)})
            counters = RunCounters()
            notes: list[str] = []
            try:
                for path in sorted(set(todo.values())):
                    ids = [f for f, p in todo.items() if p == path]
                    rep = settle_fixtures(conn, ids, path=path, run_id=run_id)  # type: ignore[arg-type]
                    deferred.extend(rep.deferred)
                    counters.rows_updated += rep.picks + rep.items
                    counters.errors.extend(rep.errors)
                    notes.append(f"{path}: {len(ids)} ended, {rep.fixtures} settled ({rep.picks} picks, "
                                 f"{rep.items} records), {len(rep.deferred)} deferred")
            finally:
                ledger.close(run_id, counters, notes="; ".join(notes) or "nothing to settle")
                conn.commit()
    except Exception as exc:  # the pipeline's pass is the safety net
        log.error("settlement.failed", error=f"{type(exc).__name__}: {exc}"[:300])
    if deferred:
        _queue_settlement(deferred, "live_follow")


_settle_now = OnePass(_settle_once, "pick_settlement")
"""The fast settlement, one pass at a time; a request while one runs is folded into one more pass."""


def _request_settlement(fixture_ids: list[int], path: str) -> None:
    """Settle these matches beside the live follow, without making it wait.

    The pass is started on the scheduler's loop even when the follow runs on a loop of its own (OWN_LOOP_JOBS): that
    loop ends with the follow, and a pass started on it would hold the follow until the pass ended."""
    _queue_settlement(fixture_ids, path)
    _on_main_loop(_start_settlement)


def _start_settlement() -> None:
    task = asyncio.get_running_loop().create_task(asyncio.to_thread(_settle_now))
    _background.add(task)
    task.add_done_callback(_background.discard)


def _on_main_loop(fn: Callable[[], None]) -> None:
    """Run ``fn`` on the scheduler's loop: now when called from it (or before the worker set it), else as soon as that
    loop gets to it."""
    main_loop = _main_loop
    try:
        running: asyncio.AbstractEventLoop | None = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if main_loop is None or main_loop is running or main_loop.is_closed():
        fn()
    else:
        main_loop.call_soon_threadsafe(fn)

_background: set[asyncio.Task[Any]] = set()
"""Passes started beside a job, kept here until they end (an unreferenced task can be collected mid-run)."""


def _request_pipeline() -> None:
    """A pipeline pass after a capture, without making the capture wait for it."""
    task = asyncio.get_running_loop().create_task(asyncio.to_thread(_pipeline_now))
    _background.add(task)
    task.add_done_callback(_background.discard)


def _quality_sweep_now() -> None:
    """Record what is wrong, never repair it. Failures are logged and in the ledger."""
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from fbi.quality.detect import sweep, sweep_connection

    try:
        with sweep_connection(settings.database.psycopg_url) as conn:  # serial plans: see detect.SERIAL_PLANS
            ledger = RunLedger(conn)
            run_id = ledger.open("quality_sweep", params={"apply": True, "source": "worker"})
            counters = RunCounters()
            report = None
            try:
                report = sweep(conn, run_id=run_id, apply=True)
                counters.rows_inserted = report.issues_opened
                counters.rows_updated = report.issues_seen_again
            finally:
                ledger.close(run_id, counters,
                             notes=f"{len(report.checks)} checks" if report else "the sweep did not finish")
                conn.commit()
    except Exception as exc:  # a sweep problem must never stop the capture
        log.error("quality_sweep.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _quality_sweep() -> None:
    new_run_id()
    await asyncio.to_thread(_quality_sweep_now)


async def _pipeline() -> None:
    new_run_id()
    await asyncio.to_thread(_pipeline_now)


def _elo_refresh_now() -> None:
    from fbi.catalog.team_kind import refresh_team_kind
    from fbi.features.elo_refresh import refresh_elo
    from fbi.validation.historical import run_validation

    with _connect() as conn:
        # National or club, from the competitions each side plays (core.team_kind; read by the product's player
        # pages, not by the models).
        refresh_team_kind(conn, at=now())
        conn.commit()
        refresh_elo(conn)
        # Approval needs the new ratings: validate the history right after them.
        run_validation(conn, at=now())


async def _elo_refresh() -> None:
    """The whole Elo history from every stored result (seconds of arithmetic, zero requests),
    in a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_elo_refresh_now)


def _quotes_extract_now() -> None:
    from fbi.odds.quote_extract import run_extraction_job

    with _connect() as conn:
        run_extraction_job(conn, settings.runtime.raw_store_dir, limit=QUOTES_PER_RUN, max_seconds=QUOTES_RUN_SECONDS,
                           min_free_gb=QUOTES_MIN_FREE_GB, max_table_gb=QUOTES_MAX_TABLE_GB)


async def _quotes_extract() -> None:
    """The price clock: every structured market of the RAW /odds payloads nobody has read yet (plan F1). Reads local files and
    the database, writes only market.odds_quotes and its ledger; in a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_quotes_extract_now)


def _odds_book_now() -> None:
    from fbi.odds.book import run_book_job

    with _connect() as conn:
        run_book_job(conn, settings.runtime.raw_store_dir, limit=BOOK_PER_RUN, max_seconds=BOOK_RUN_SECONDS)


async def _odds_book_refresh() -> None:
    """The book refreshes (plan Cuotas, BE-011): /odds asked again for the explorer's book at the refresh points that are not
    model windows, within their own budget and cut first, then the book of those matches built. On a loop of its own
    (OWN_LOOP_JOBS): its database work never holds the live jobs. The job re-reads its switches and does nothing while off."""
    from fbi.odds.book_refresh import run_refresh_job

    new_run_id()
    with _connect() as conn:
        await run_refresh_job(conn, settings.runtime.raw_store_dir, per_run=BOOK_REFRESH_PER_RUN,
                              max_seconds=BOOK_REFRESH_RUN_SECONDS)


async def _odds_book() -> None:
    """The current-price book (plan Cuotas, BE-010): the matches whose asks or extractions changed, rebuilt from RAW into
    market.book_current, and the rows of matches long started deleted. Writes nothing else; in a thread so the live jobs keep
    their cadence. The job re-reads FBI_ODDS_BOOK and does nothing while it is off."""
    new_run_id()
    await asyncio.to_thread(_odds_book_now)


def _competition_structure_now(*, everything: bool = False) -> None:
    from fbi.ingestion.competition_structure import run_job

    with _connect() as conn:
        if everything:
            run_job(conn, now=now(), max_seconds=STRUCTURE_SWEEP_SECONDS, limit=None, everything=True)
        else:
            run_job(conn, now=now(), max_seconds=STRUCTURE_RUN_SECONDS, limit=STRUCTURE_PER_RUN)


async def _competition_structure() -> None:
    """The stages and ties of the seasons that need them (plan F2): reads the fixtures and results already stored and writes
    ``core.competition_stages``, ``core.ties`` and the three columns of the fixtures. A quiet pass leaves no row in the ledger.
    In a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_competition_structure_now)


async def _competition_structure_sweep() -> None:
    """The same, over every season whatever its age (daily): the pass above only looks at the seasons near today."""
    new_run_id()
    await asyncio.to_thread(functools.partial(_competition_structure_now, everything=True))


def _referee_identity_now(*, sweep: bool = False) -> None:
    from fbi.ingestion.referee_identity import run_job

    with _connect() as conn:
        run_job(conn, sweep=sweep)


async def _referee_identity() -> None:
    """Who officiated the matches whose referee nobody has placed yet (plan F3): reads the facts already stored and writes
    ``core.referees``, ``core.referee_aliases``, ``core.fixture_officials`` and the merge queue. A quiet pass leaves no row in
    the ledger. In a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_referee_identity_now)


async def _referee_identity_sweep() -> None:
    """The same, once a day, and then an audit of the result that logs what is off."""
    new_run_id()
    await asyncio.to_thread(functools.partial(_referee_identity_now, sweep=True))


def _player_history_now(*, sweep: bool = False) -> None:
    from fbi.ingestion.player_history import run_job

    with _connect() as conn:
        run_job(conn, sweep=sweep)


async def _player_history() -> None:
    """The clubs and caps of the players of the last days and the careers of the coaches (plan F3): reads the facts already
    stored and writes ``core.player_spells``, ``core.player_national_caps`` and the links of ``core.coach_careers``. A quiet pass
    leaves no row in the ledger. In a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_player_history_now)


async def _player_history_sweep() -> None:
    """The same over everyone (once a day), and then an audit of the result that logs what is off."""
    new_run_id()
    await asyncio.to_thread(functools.partial(_player_history_now, sweep=True))


def _match_knowledge_now(*, sweep: bool = False) -> None:
    from fbi.ingestion.match_knowledge import run_job

    with _connect() as conn:
        if sweep:
            run_job(conn, now=now(), days=KNOWLEDGE_SWEEP_DAYS, max_seconds=KNOWLEDGE_SWEEP_SECONDS, limit=None)
        else:
            run_job(conn, now=now(), days=KNOWLEDGE_DAYS, max_seconds=KNOWLEDGE_RUN_SECONDS, limit=KNOWLEDGE_PER_RUN)


async def _match_knowledge() -> None:
    """Match Knowledge of the finished matches of the last days (plan F7): reads what is stored and writes ``intel.match_knowledge`` and
    ``core.fixture_event_kinds``. A quiet pass leaves no row in the ledger. In a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_match_knowledge_now)


def _catalogue_now() -> None:
    """The rules and the keys the code asks for and the database does not have yet (``fbi.market.catalogue.sync``, what the weekly job does first), written
    before the counts are stated: a count with no key in the catalogue is stated nowhere, and the ones that are read beside it go without it. The fouls waited
    like that from the day they were deployed until the Monday after (IA-568, 27-dec-2026), and the cards with them. Idempotent; never raises."""
    from fbi.market import catalogue

    try:
        with _connect() as conn, conn.transaction():
            report = catalogue.sync(conn)
        if report.rules_written or report.keys_written or report.markets_linked or report.rules_linked:
            log.info("catalogue.synced", **report.as_dict())
    except Exception as exc:
        log.error("catalogue.sync_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _family_forecasts_now() -> None:
    from fbi.families.job import run_job

    _catalogue_now()
    moment = now()
    started = time.monotonic()
    with _connect() as conn:
        run_job(conn, now=moment, code_version=code_version())
    _family_level_now(moment)
    _family_own_now(moment, spent=time.monotonic() - started)
    _family_league_now(moment, spent=lambda: time.monotonic() - started)
    _family_match_now(moment)
    _starters_week_now(moment)


def _family_level_now(moment: datetime) -> None:
    """The families with their level re-adjusted every week, kept beside them (IA-564, ``family-level-v1``): one pass right after the
    families' own, with the same moment, only while ``FBI_FAMILY_LEVEL`` is ``shadow`` (off by default). Never raises; writes only the
    forecast table under its own version and one model version a week and family; nothing a reader, a pick or a decision reads."""
    from fbi.familylevel import job as family_level

    if family_level.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            report = family_level.run_pass(conn, now=moment, code_version=code_version())
        log.info("family_level.pass", **report.as_log())
    except Exception as exc:
        log.error("family_level.pass_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _family_own_now(moment: datetime, *, spent: float = 0.0) -> None:
    """The shots and the shots on target of each match, which no family states (IA-567, ``family-own-v1``): one pass after the families'
    and the level's, with the same moment, only while ``FBI_FAMILY_OWN`` is ``shadow`` (off by default). Never raises; writes only the
    forecast table under its own version and one model version a week and count; only the owner's sheet of a match reads it.
    ``spent``: the seconds the job has run before it - a week is measured (minutes, once a week) only when they left the time for it."""
    from fbi.familylevel import own

    if own.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            report = own.run_pass(conn, now=moment, code_version=code_version(), may_measure=spent <= own.MEASURE_WITHIN)
        log.info("family_own.pass", **report.as_log())
    except Exception as exc:
        log.error("family_own.pass_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _family_league_now(moment: datetime, *, spent: Callable[[], float]) -> None:
    """The cards, the yellow cards and the shots of each match with the level of its competition (IA-575, ``family-league-v2``): one pass
    after the three before it, with the same moment, only while ``FBI_FAMILY_LEAGUE`` is ``shadow`` (off by default). Never raises; writes
    only the forecast table under its own version and one model version a week and count; the board of prices reads the lines that passed
    their test. ``spent``: the seconds the job has run, asked before each count - a week is measured only when there is time left for it."""
    from fbi.familylevel import league, own

    if own.mode(switch=league.SWITCH) != "shadow":
        return
    try:
        with _connect() as conn:
            report = own.run_pass(conn, now=moment, code_version=code_version(), specs=league.SPECS, edition=league.EDITION,
                                  may_measure=lambda: spent() <= own.MEASURE_WITHIN)
        log.info("family_league.pass", **report.as_log())
    except Exception as exc:
        log.error("family_league.pass_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _family_match_now(moment: datetime, *, every: bool = True) -> dict[str, Any]:
    """The corners, the cards, the shots and the fouls of each match stated with it (IA-582, IA-578, ``family-match-v1``), while ``FBI_FAMILY_MATCH``
    is not ``off`` (its default): every upcoming match after the passes whose rows it starts from, or (``every`` false) only those whose two
    line-ups have just come in. Never raises; writes only the forecast table under its own version and one model version per count, way of
    knowing who plays and measurement; the board of prices reads it when the switch is ``on``."""
    from fbi.familylevel import match_job

    if match_job.mode() == "off":
        return {}
    try:
        with _connect() as conn:
            report = match_job.run_pass(conn, now=moment, code_version=code_version(), every=every)
        if every or report.targets:
            log.info("family_match.pass", every=every, **report.as_log())
        return report.as_log()
    except Exception as exc:
        log.error("family_match.pass_failed", every=every, error=f"{type(exc).__name__}: {exc}"[:300])
        return {}


def _starters_now(moment: datetime) -> dict[str, Any]:
    """What each man who starts the matches whose line-ups have just come in will do in them (IA-584, ``starters-v1``), while ``FBI_FAMILY_STARTERS`` is ``shadow``
    (off by default): right after the counts of those matches were stated again, for a man's figure is a part of his side's. Never raises; writes only its own table
    and one model version a week; no reader, no pick and no parlay reads it."""
    from fbi.familylevel import starters_job

    if starters_job.mode() == "off":
        return {}
    try:
        with _connect() as conn:
            report = starters_job.run_pass(conn, now=moment, code_version=code_version())
        if report.due:
            log.info("starters.pass", **report.as_log())
        return report.as_log()
    except Exception as exc:
        log.error("starters.pass_failed", error=f"{type(exc).__name__}: {exc}"[:300])
        return {}


def _starters_week_now(moment: datetime) -> dict[str, Any]:
    """Once a week, the correction of those figures learnt again from what they said and what happened (IA-584). Never raises."""
    from fbi.familylevel import starters_job

    if starters_job.mode() == "off":
        return {}
    try:
        with _connect() as conn, conn.transaction():
            learnt = starters_job.learn_week(conn, now=moment, code_version=code_version())
        if learnt["learnt"]:
            log.info("starters.week", **learnt)
        return learnt
    except Exception as exc:
        log.error("starters.week_failed", error=f"{type(exc).__name__}: {exc}"[:300])
        return {}


@_booked("family_match")
def _family_match_due_now() -> None:
    """The matches whose line-ups have just come in. A pass with nothing due leaves its row in the ledger and nothing else."""
    from fbi.familylevel import match_job

    if match_job.mode() == "off":
        job_book.skip()
        return
    moment = now()
    _family_match_now(moment, every=False)
    _starters_now(moment)


async def _family_match() -> None:
    new_run_id()
    await asyncio.to_thread(_family_match_due_now)


PICK_IDEAS_TIMEOUT = 10 * 60.0
"""The most the worker waits for a pass of the picks: less than the job's deadline (``fbi.ops.run_watchdog``: 12 minutes) and than the quarter of an hour between two.
Each match is kept as it is read, so a pass cut here goes on at the next one."""
PICK_IDEAS_MEMORY_MIB = 1536
"""Address space, not resident memory (``LEAN_ENV``): the page's own figures and stories, numpy and scipy."""
PICK_IDEAS_HEADROOM_MIB = 448


@_booked("pick_ideas")
def _pick_ideas_now() -> None:
    """START a pass of the picks that are born from the reading of their match (IA-635), while ``FBI_PICK_IDEAS`` is not off, in a process of its own
    (``scripts.pick_ideas``): PM-13-05, no new job of the plan runs inside the worker. Never raises; a match that fails is counted and does not stop the others."""
    from fbi.picks.ideas import job as ideas

    if ideas.mode() == "off":
        job_book.skip()
        return
    done = _own_process("pick_ideas", "pick_ideas", ["scripts.pick_ideas", "run"], memory_mib=PICK_IDEAS_MEMORY_MIB, headroom_mib=PICK_IDEAS_HEADROOM_MIB,
                        timeout_s=PICK_IDEAS_TIMEOUT)
    if done is None:
        return
    job_book.count(int(done.pop("rows", 0)))
    if done.get("skipped") is not None:
        job_book.skip("ya hay una pasada en marcha")
    elif done.get("failed") or done.get("unbacked") or (done.get("pages") or {}).get("error"):  # IA-650: the review of the pages goes behind the pass
        log.error("pick_ideas.incomplete", **done)
    else:
        log.info("pick_ideas.pass", **done)


async def _pick_ideas() -> None:
    new_run_id()
    await asyncio.to_thread(_pick_ideas_now)


MATCH_SEAL_TIMEOUT = 4 * 60.0
"""The most the worker waits for a pass of the seals: a pass leaves the rest to the next one after a hundred seconds, and less than its deadline (5 minutes)."""


@_booked("match_seal")
def _match_seal_now() -> None:
    """START a pass that seals the matches about to start (IA-668), in a process of its own (``scripts.match_seal``): PM-13-05. Never raises; a match that fails is counted,
    asked for again two minutes later while it has not started, and does not stop the others."""
    done = _own_process("match_seal", "match_seal", ["scripts.match_seal", "run"], memory_mib=PICK_IDEAS_MEMORY_MIB, headroom_mib=PICK_IDEAS_HEADROOM_MIB,
                        timeout_s=MATCH_SEAL_TIMEOUT)
    if done is None:
        return
    job_book.count(int(done.pop("rows", 0)))
    if done.get("skipped") is not None:
        job_book.skip("ya hay una pasada en marcha")
    elif done.get("failed") or done.get("holes"):
        log.error("match_seal.incomplete", **done)
    else:
        log.info("match_seal.pass", **done)


def _match_seal_due_now() -> None:
    """Asks the database whether some match wants its seal, a few milliseconds, and only then starts the process: a pass every two minutes with nothing to do is no row of
    the ledger."""
    from fbi.chronicle import seal_job

    try:
        with _connect() as conn:
            asked = seal_job.due(conn, now())
    except psycopg.Error as exc:
        log.error("match_seal.due_failed", error=str(exc)[:200])
        return
    if asked:
        _match_seal_now()


async def _match_seal() -> None:
    new_run_id()
    await asyncio.to_thread(_match_seal_due_now)


MATCH_ACCOUNT_TIMEOUT = 5 * 60.0
"""The most the worker waits for a pass of the accounts: a pass leaves the rest to the next one after a hundred and fifty seconds, and less than its deadline (6 minutes)."""


@_booked("match_account")
def _match_account_now() -> None:
    """START a pass that makes the account of the matches that are over (IA-672), in a process of its own (``scripts.match_account``): PM-13-05. Never raises; a match that fails is
    counted, asked for again an hour later and does not stop the others."""
    done = _own_process("match_account", "match_account", ["scripts.match_account", "run"], memory_mib=PICK_IDEAS_MEMORY_MIB, headroom_mib=PICK_IDEAS_HEADROOM_MIB,
                        timeout_s=MATCH_ACCOUNT_TIMEOUT)
    if done is None:
        return
    job_book.count(int(done.pop("rows", 0)))
    if done.get("skipped") is not None:
        job_book.skip("ya hay una pasada en marcha")
    elif done.get("failed"):
        log.error("match_account.incomplete", **done)
    else:
        log.info("match_account.pass", **done)


def _match_account_due_now() -> None:
    """Asks the database whether some match wants its account, a few milliseconds, and only then starts the process: a pass with nothing to do is no row of the ledger."""
    from fbi.chronicle import account_job

    try:
        with _connect() as conn:
            asked = account_job.due(conn, now())
    except psycopg.Error as exc:
        log.error("match_account.due_failed", error=str(exc)[:200])
        return
    if asked:
        _match_account_now()


async def _match_account() -> None:
    new_run_id()
    await asyncio.to_thread(_match_account_due_now)


CLUB_SHEETS_TIMEOUT = 20 * 60.0
"""The most the worker waits for the night of the clubs: a pass leaves the rest after fifteen minutes, and less than its deadline (25 minutes)."""


@_booked("club_sheets")
def _club_sheets_now() -> None:
    """START the pass that makes the memory of each club again (IA-673), in a process of its own (``scripts.club_sheets``): PM-13-05. Never raises; a competition that fails is
    counted and does not stop the others, and the next night makes it again."""
    done = _own_process("club_sheets", "club_sheets", ["scripts.club_sheets", "run"], memory_mib=PICK_IDEAS_MEMORY_MIB, headroom_mib=PICK_IDEAS_HEADROOM_MIB,
                        timeout_s=CLUB_SHEETS_TIMEOUT)
    if done is None:
        return
    job_book.count(int(done.pop("rows", 0)))
    if done.get("skipped") is not None:
        job_book.skip("ya hay una pasada en marcha")
    elif done.get("failed") or done.get("left"):
        log.error("club_sheets.incomplete", **done)
    else:
        log.info("club_sheets.pass", **done)


async def _club_sheets() -> None:
    new_run_id()
    await asyncio.to_thread(_club_sheets_now)


LEARNING_REPORT_TIMEOUT = 20 * 60.0


@_booked("learning_report")
def _learning_report_now() -> None:
    """START the report of this Monday (IA-674), in a process of its own (``scripts.learning_report``): PM-13-05. Never raises; the report is kept once a week, and a second pass of the
    same Monday sends nothing."""
    done = _own_process("learning_report", "learning_report", ["scripts.learning_report", "run"], memory_mib=PICK_IDEAS_MEMORY_MIB, headroom_mib=PICK_IDEAS_HEADROOM_MIB,
                        timeout_s=LEARNING_REPORT_TIMEOUT)
    if done is None:
        return
    job_book.count(int(done.pop("rows", 0)))
    if done.get("message") not in ("sent", "already"):
        log.error("learning_report.not_sent", **done)
    else:
        log.info("learning_report.done", **done)
    if done.get("not_asked"):
        log.error("learning_report.not_asked", tests=done["not_asked"], hint="the report was made without them: they are asked again next Monday (IA-724)")


async def _learning_report() -> None:
    new_run_id()
    await asyncio.to_thread(_learning_report_now)


@_booked("prediction_markets")
def _prediction_markets_now() -> None:
    """The prices of the prediction markets and the exchanges of a day (IA-591), while ``FBI_PREDICTION_MARKETS`` is ``shadow`` and the key of The Odds API
    is set. Once a day whatever the worker restarts; each call is written as it is made, for it has been paid. Never raises."""
    from fbi.ingestion import prediction_markets
    from fbi.providers.the_odds_api.client import TheOddsApiClient
    from fbi.providers.the_odds_api.settings import TheOddsApiSettings

    if prediction_markets.mode() == "off":
        job_book.skip()
        return
    found = TheOddsApiSettings()
    if not found.enabled:
        job_book.skip("sin clave")
        return

    async def read() -> prediction_markets.Report:
        with _connect() as conn:
            conn.autocommit = True
            client = TheOddsApiClient(found, store=prediction_markets.ReadsStore(conn))
            try:
                return await prediction_markets.run_pass(conn, client, at=now())
            finally:
                await client.aclose()

    try:
        done = asyncio.run(read())
        job_book.count(done.counts["quotes"])
        if done.skipped == "read_today":
            job_book.skip("ya leido hoy")
        elif done.counts["failed"]:
            log.error("prediction_markets.incomplete", **done.as_log())
        else:
            log.info("prediction_markets.pass", **done.as_log())
    except Exception as exc:
        log.error("prediction_markets.failed", error=type(exc).__name__)


async def _prediction_markets() -> None:
    new_run_id()
    await asyncio.to_thread(_prediction_markets_now)


@_booked("exchange_prices")
def _exchange_prices_now() -> None:
    """A pass of the exchanges (IA-603), while ``FBI_EXCHANGES`` is not off. What one of the three does not answer is in its row and in the log; the job
    fails when none of them did. Never raises."""
    from fbi.ingestion import exchanges
    from fbi.providers.exchanges.opened import opened

    if exchanges.mode() == "off":
        job_book.skip()
        return

    async def read() -> exchanges.Report:
        with _connect() as conn:
            conn.autocommit = True
            return await exchanges.run_pass(conn, opened, at=now())

    try:
        done = asyncio.run(read())
        job_book.count(done.prices)
        if len(done.failed) == len(done.by):
            log.error("exchange_prices.nobody_answered", **done.as_log())
        else:
            log.info("exchange_prices.pass", **done.as_log())
    except Exception as exc:
        log.error("exchange_prices.failed", error=type(exc).__name__)


async def _exchange_prices() -> None:
    new_run_id()
    await asyncio.to_thread(_exchange_prices_now)


SCENARIOS_TIMEOUT = 25 * 60.0
"""The most the worker waits for a step of the scenarios engine: less than the job's deadline (``fbi.ops.run_watchdog``: 30 minutes). Each
season is kept as it is read, so a step cut here goes on at the next one with those it left."""
SCENARIOS_MEMORY_MIB = 1536
"""Address space, not resident memory (``LEAN_ENV``): numpy, scipy and the results of a competition of several years."""
SCENARIOS_HEADROOM_MIB = 512
"""The room the container must have before a step starts (``_no_room``); without it the row of the pass says so and nothing starts: what a
match decides does not wait for it (``fbi.ai.match_stakes_store``, IA-639)."""


@_booked("scenarios_shadow")
def _scenarios_shadow_now() -> None:
    """IA-639: START the step of the scenarios engine in a process of its own (``scripts.ia_scenarios run``), with a lower priority and its
    own cap, never here. Inside the worker it took the interpreter from the matches in play: on 28-dic-2026, with 47 of them, a step of 212
    seconds left four passes of the live score between 9 and 33 seconds (PM's measurement; 2.4 the usual one). Same step, same switch, same
    row in the book of runs, which now counts the readings written. What fails is written down and makes the row a failed one."""
    report = _own_process("scenarios_shadow", "scenarios", ["scripts.ia_scenarios", "run", "--json"], memory_mib=SCENARIOS_MEMORY_MIB,
                          headroom_mib=SCENARIOS_HEADROOM_MIB, timeout_s=SCENARIOS_TIMEOUT)
    if report is None:
        return
    job_book.count(int(report.get("written", 0)))
    log.info("scenarios.shadow", **{k: v for k, v in report.items() if k != "errors"}, errors=report.get("errors", [])[:3])


async def _scenarios_shadow() -> None:
    """The scenarios engine (IA-082, scenarios-v2) in shadow: one reading per live coded competition season, appended to
    intel.scenario_readings when something changed. Database only. In a process of its own (``_scenarios_shadow_now``) and a thread that
    waits for it, so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_scenarios_shadow_now)


async def _family_forecasts() -> None:
    """The forecast of the counts (plan F10) of the upcoming matches. Reads what is stored and writes the forecast table under ``family-v1``;
    a pass that writes nothing leaves no row in the ledger. In a thread so the live jobs keep their cadence."""
    new_run_id()
    await asyncio.to_thread(_family_forecasts_now)


OUTCOME_CAL_HOUR, OUTCOME_CAL_MINUTE = 5, 15
"""IA-408: a quarter of an hour after the Bogotá day begins (00:00 in Bogotá is 05:00 UTC): the fit of the day AD-B11 applies to a figure
read that day."""


@_booked("outcome_cal_fit")
def _outcome_cal_fit_now() -> None:
    """IA-408 (AD-B11, shadow) and IA-475 (AD-B14): the day's fit of each calibrator fitted on every outcome that a protocol passed,
    written to ``intel.outcome_calibrators`` while ``FBI_OUTCOME_CAL`` is ``shadow`` (the default); the corners and yellow cards of branch
    D are settled by the match's count, read through the families' door (``scripts.ia_outcome_cal_fit.day_counts``). No reader reads it
    until the owner signs and a later change, behind its own switch, does. After them, and apart, the fits of ``outcome-cal-v2`` with the level of
    each league (IA-617, AD-B15): a defect there leaves the others written. The run's row counts the fits written. Never raises."""
    from scripts.ia_outcome_cal_fit import day_counts

    from fbi.outcomecal import levels, store

    if store.mode() != "shadow":
        job_book.skip("FBI_OUTCOME_CAL=off")
        return
    try:
        at = now()
        with _connect() as conn:
            try:
                counts = day_counts(conn, at=at)
            except Exception as exc:  # branch D waits for the next day; the fits of AD-B11 do not
                log.error("outcome_cal.counts_failed", error=f"{type(exc).__name__}: {exc}"[:300])
                conn.rollback()
                counts = {}
            fitted = store.fit_day(conn, at=at, counts=counts)
            written = store.save(conn, fitted, fitted_at=at, code_version=code_version())
            conn.commit()
            try:
                by_league = levels.fit_day(conn, at=at)
                written += levels.save(conn, by_league, fitted_at=at, code_version=code_version())
                conn.commit()
            except Exception as exc:  # the day keeps the fits above, and a reader the last ones of this version
                log.error("outcome_cal.levels_failed", error=f"{type(exc).__name__}: {exc}"[:300])
                conn.rollback()
        job_book.count(written)
        log.info("outcome_cal.fitted", written=written, below_minimum=sum(f.fit is None for f in fitted), version=store.VERSION)
    except Exception as exc:
        log.error("outcome_cal.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _outcome_cal_fit() -> None:
    """Daily: the calibrators fitted on every outcome (fbi.outcomecal), in shadow."""
    await asyncio.to_thread(_outcome_cal_fit_now)


async def _match_knowledge_sweep() -> None:
    """The same over the last year and a bit (daily): the pass above only looks at the matches of the last days."""
    new_run_id()
    await asyncio.to_thread(functools.partial(_match_knowledge_now, sweep=True))


def _synthetic_now() -> None:
    from fbi.ops.synthetic import config_from_env, run_once

    cfg = config_from_env()
    if cfg is None:  # the owner took the account or its password away since the clock started
        return
    with _connect() as conn:
        run_once(conn, cfg)


async def _synthetic() -> None:
    """The synthetic journey (plan UX, A2): a dedicated USER account walks the sign-in, Home, a match of today, the
    picks and its own picks through the public front door, and writes one row in the ledger. In a thread so the live
    jobs keep their cadence; nothing of PrediGol Intelligence is read or written."""
    new_run_id()
    await asyncio.to_thread(_synthetic_now)


USER_NARRATIVE_MINUTES = int(os.environ.get("FBI_USER_NARRATIVE_MINUTES", "10"))

CHRONICLE_REVIEW_MINUTES = int(os.environ.get("FBI_CHRONICLE_REVIEW_MINUTES", "60"))
CHRONICLE_REVIEW_ENABLED = os.environ.get("FBI_CHRONICLE_REVIEW", "1").strip().lower() not in {"0", "off", "false", "no"}
"""IA-022/023: the post-match review of the chronicle (``fbi.chronicle.review``). It calls no model and spends nothing; it reads what the match
showed and appends a row to ``ai.chronicle_reviews``. ``FBI_CHRONICLE_REVIEW=0`` switches it off without a deploy (the rows stay)."""


@_booked("lifecycle_shadow")
def _lifecycle_shadow_now() -> None:
    """The shadow writer of the cycle of states (IA-068): one pass. Never raises: it must never stop the worker, and it changes no
    decision, review, pick or settlement - it only appends to ``intel.selection_lifecycle``."""
    from fbi.lifecycle import store as lifecycle

    if lifecycle.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = lifecycle.run_pass(conn, now=now())
        log.info("lifecycle_shadow.run", fixtures=r.fixtures, selections=r.selections, appended=r.appended, divergent=r.divergent,
                 illegal=r.illegal, errors=len(r.errors))
    except Exception as exc:
        log.error("lifecycle_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


@_booked("signals_ingest")
def _signals_now() -> None:
    """The ingestion of signals (IA-085): one pass in shadow. Never raises - it must never stop the worker - and writes only ``news.feeds``,
    ``news.items``, ``news.feed_reads`` and ``ai.source_policy_log``."""
    import httpx

    from fbi.news import signals

    if signals.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn, httpx.Client() as client:
            r = signals.run_pass(conn, at=now(), fetch=signals.http_fetcher(client))
            conn.commit()
        log.info("signals.pass", **{k: v for k, v in r.as_json().items() if k not in ("errors", "at")}, errors=r.errors[:3])
    except Exception as exc:
        log.error("signals.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _signals_ingest() -> None:
    new_run_id()
    await asyncio.to_thread(_signals_now)


@_booked("news_stories")
def _news_stories_now() -> None:
    """The news pipeline (IA-099 to IA-102): one pass in shadow. Never raises - it must never stop the worker - and writes only the
    append-only tables of ``news`` (entities, stories, links, texts, the register of moderation)."""
    from fbi.news import pipeline

    if pipeline.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = pipeline.run_pass(conn, at=now())
            conn.commit()
        log.info("news_stories.pass", **{k: v for k, v in r.as_json().items() if k not in ("errors", "at")}, errors=r.errors[:3])
    except Exception as exc:
        log.error("news_stories.failed", error=f"{type(exc).__name__}: {exc}"[:300])
    _news_sweep_now()


def _news_sweep_now() -> None:
    """The sweep of general news (IA-585, ``FBI_NEWS_SWEEP``), a step of the news pass on a connection of its own: when it is on and three hours have
    gone by, it searches, reads and writes its stories. Never raises, and what the pipeline did stands whatever happens here."""
    from fbi.news import sweep

    if sweep.mode() != "on":
        return
    try:
        with _connect() as conn:
            done = sweep.run(conn, at=now())
            conn.commit()
        if done.skipped != "not_due":
            log.info("news_sweep.run", **done.as_json())
    except Exception as exc:
        log.error("news_sweep.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _news_stories() -> None:
    new_run_id()
    await asyncio.to_thread(_news_stories_now)


async def _lifecycle_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_lifecycle_shadow_now)


@_booked("decision_v2_shadow")
def _decision_v2_shadow_now() -> None:
    """decision-v2's kept shadow (IA-093): one pass. Never raises - it must never stop the worker - and writes only its own two tables
    and, through the cycle's API, its chains in ``intel.selection_lifecycle``."""
    from fbi.shadowjobs import decision_v2 as dv2

    if dv2.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = dv2.run(conn, now=now(), raw_root=settings.runtime.raw_store_dir, code_version=code_version())
        log.info("decision_v2_shadow.run", moments=r["moments"], decisions=r["decisions"], mirror=r["mirror"], leaks=r["leaks"],
                 errors=r["errors"][:3])
    except Exception as exc:
        log.error("decision_v2_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _decision_v2_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_decision_v2_shadow_now)


def _chronicle_v4_now() -> None:
    """The single chronicle in shadow (IA-103/IA-104): one pass. Never raises; writes ``ai.chronicles`` (and, for its calls, the ledger and
    the batch queue). Spends at most US$ 1 a day (``fbi.chronicle.v4_job.DAY_CAP_USD``); no reader sees what it writes."""
    from fbi.chronicle import v4_job

    if v4_job.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = v4_job.run_job(conn, at=now(), code_version=code_version())
        log.info("chronicle_v4.run", **r.as_json())
    except Exception as exc:
        log.error("chronicle_v4.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _chronicle_v4() -> None:
    new_run_id()
    await asyncio.to_thread(_chronicle_v4_now)


def _analysis_v1_now() -> None:
    """The full analysis in shadow (IA-249): one pass. Never raises; writes ``ai.analyses`` (and, for its calls, the ledger). Spends at most
    US$ 4 a week (``fbi.chronicle.analysis_job.WEEK_CAP_USD``); no reader sees what it writes."""
    from fbi.chronicle import analysis_job

    if analysis_job.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = analysis_job.run_job(conn, at=now(), code_version=code_version())
        log.info("analysis_v1.run", **r.as_json())
    except Exception as exc:
        log.error("analysis_v1.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _analysis_v1() -> None:
    new_run_id()
    await asyncio.to_thread(_analysis_v1_now)


def _pick_explanations_now() -> None:
    """The explanation of a pick, kept before kick-off (IA-254): one pass. Never raises; writes only ``ai.pick_explanations`` (no model, no cost)."""
    from fbi.chronicle import pick_explanation_job

    if pick_explanation_job.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = pick_explanation_job.run_job(conn, at=now(), code_version=code_version())
        log.info("pick_explanations.run", **r.as_json())
    except Exception as exc:
        log.error("pick_explanations.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _pick_explanations() -> None:
    new_run_id()
    await asyncio.to_thread(_pick_explanations_now)


def _parlay_explanations_now() -> None:
    """The explanation of a parlay, kept before its first match (IA-259): one pass. Never raises; writes only ``ai.parlay_explanations``."""
    from fbi.chronicle import parlay_explanation_job

    if parlay_explanation_job.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = parlay_explanation_job.run_job(conn, at=now(), code_version=code_version())
        log.info("parlay_explanations.run", **r.as_json())
    except Exception as exc:
        log.error("parlay_explanations.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _parlay_explanations() -> None:
    new_run_id()
    await asyncio.to_thread(_parlay_explanations_now)


def _eve_research_now() -> None:
    """The press search the eve of the match (IA-265): one pass. Never raises; searches only inside Exa's envelope."""
    from fbi.ai import eve_research

    if eve_research.mode() != "on":
        return
    try:
        with _connect() as conn:
            r = eve_research.run_job(conn, at=now())
        if r.window:
            log.info("eve_research.run", **r.as_json())
    except Exception as exc:
        log.error("eve_research.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _eve_research() -> None:
    new_run_id()
    await asyncio.to_thread(_eve_research_now)


@_booked("last_news")
def _last_news_now() -> None:
    """The last read of the news, about two hours before the kick-off (IA-608): one pass. Never raises; searches only inside Exa's envelope."""
    from fbi.ai import last_news

    if last_news.mode() != "on":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = last_news.run_job(conn, at=now())
        job_book.count(r.found + r.news)
        if r.candidates:
            log.info("last_news.run", **r.as_json())
    except Exception as exc:
        log.error("last_news.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _last_news() -> None:
    new_run_id()
    await asyncio.to_thread(_last_news_now)


def _parlay_lab_now() -> None:
    """The parlay laboratory (IA-257): one pass. Never raises; writes only ``ai.parlay_lab_*`` (no model, no cost, nothing published)."""
    from fbi.picks import parlay_lab_job as parlay_lab

    if parlay_lab.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = parlay_lab.run_job(conn, at=now(), code_version=code_version())
        log.info("parlay_lab.run", **r.as_json())
    except Exception as exc:
        log.error("parlay_lab.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _parlay_lab() -> None:
    new_run_id()
    await asyncio.to_thread(_parlay_lab_now)


def _chronicle_update_now() -> None:
    """The chronicle after the official line-up (IA-116): one pass. Never raises; writes only ``ai.chronicles`` (route none, cost 0)."""
    from fbi.chronicle import update_job

    if update_job.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = update_job.run_job(conn, at=now(), code_version=code_version())
        if r.written or r.counts["errors"]:
            log.info("chronicle_update.run", **r.as_json())
    except Exception as exc:
        log.error("chronicle_update.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _chronicle_update() -> None:
    new_run_id()
    await asyncio.to_thread(_chronicle_update_now)


def _chronicle_review_v2_now() -> None:
    """The factual review of the single chronicle (IA-118): one pass with its ledger row when it wrote. Never raises."""
    from fbi.chronicle import review_v2
    from fbi.chronicle.job import run_v2_job

    if review_v2.mode() != "shadow":
        return
    try:
        with _connect() as conn:
            r = run_v2_job(conn, at=now())
        log.info("chronicle_review_v2.run", due=r.due, written=r.written, waiting=r.waiting, unsupported=r.unsupported,
                 contradicted=r.contradicted)
    except Exception as exc:
        log.error("chronicle_review_v2.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _chronicle_review_v2() -> None:
    new_run_id()
    await asyncio.to_thread(_chronicle_review_v2_now)


@_booked("selection_settle_shadow")
def _selection_settle_shadow_now() -> None:
    """The tracking of loose selections (IA-109): one pass. Never raises; writes only ``intel.selection_settlements`` and, through the
    cycle's API, the chains' moves after kick-off in ``intel.selection_lifecycle``."""
    from fbi.shadowjobs import selection_settle as ss

    if ss.settle_mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = ss.settle(conn, now=now())
        log.info("selection_settle_shadow.run", chains=r["chains"], settled=r["settled"], corrected=r["corrected"], firm=r["firm"],
                 appended=r["appended"], errors=r["errors"][:3])
    except Exception as exc:
        log.error("selection_settle_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _selection_settle_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_selection_settle_shadow_now)


@_booked("parlay_v6_shadow")
def _parlay_v6_shadow_now() -> None:
    """``parlay-v6`` in the shadow (IA-110): one pass. Never raises; writes only ``intel.parlays_v6`` and ``intel.parlay_v6_legs``."""
    from fbi.shadowjobs import selection_settle as ss

    if ss.parlay_mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = ss.parlays(conn, now=now(), code_version=code_version())
        log.info("parlay_v6_shadow.run", built=r["built"], looked=r["looked"], days_without=r["days_without"], by_kind=r["by_kind"],
                 errors=r["errors"][:3])
    except Exception as exc:
        log.error("parlay_v6_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _parlay_v6_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_parlay_v6_shadow_now)


@_booked("lineup_estimate_shadow")
def _lineup_estimate_shadow_now() -> None:
    """The estimated starters (IA-094): one pass. Never raises; writes only ``intel.lineup_estimates``."""
    from fbi.shadowjobs import lineup_estimate as les

    if les.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = les.run_pass(conn, now=now(), code_version=code_version())
        log.info("lineup_estimate_shadow.run", **{k: v for k, v in r.as_json().items() if k != "errors"}, errors=r.errors[:3])
    except Exception as exc:
        log.error("lineup_estimate_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _lineup_estimate_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_lineup_estimate_shadow_now)


@_booked("ladder_shadow")
def _ladder_shadow_now() -> None:
    """The shadow of the coherent line ladder (RP-2.2, IA-220): one pass. Never raises; writes only ``intel.ladder_shadow*``."""
    from fbi.shadowjobs import ladder_shadow as ls

    if ls.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = ls.run_pass(conn, now=now())
        log.info("ladder_shadow.run", **{k: v for k, v in r.as_json().items() if k != "errors"}, errors=r.errors[:3])
    except Exception as exc:
        log.error("ladder_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ladder_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_ladder_shadow_now)


@_booked("context_facts")
def _context_facts_now() -> None:
    """The calculated context facts (RP-4.2 to RP-4.4, IA-228): one pass. Never raises; each module writes only with its own switch on."""
    from fbi.ai import context_facts_job as cfj

    if not cfj.any_on():
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = cfj.run_pass(conn, now=now())
        log.info("context_facts.run", ran=r.ran, skipped=r.skipped, errors=r.errors[:5])
    except Exception as exc:
        log.error("context_facts.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _context_facts() -> None:
    new_run_id()
    await asyncio.to_thread(_context_facts_now)


@_booked("player_forecast_shadow")
def _player_forecast_shadow_now() -> None:
    """player-engine-v2 (IA-129): one pass. Never raises; writes only ``intel.player_forecasts``."""
    from fbi.shadowjobs import player_forecast as pfs

    if pfs.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = pfs.run_pass(conn, now=now(), code_version=code_version())
        log.info("player_forecast_shadow.run", **{k: v for k, v in r.as_json().items() if k != "errors"}, errors=r.errors[:3])
    except Exception as exc:
        log.error("player_forecast_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _player_forecast_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_player_forecast_shadow_now)


@_booked("stats_documents")
def _stats_documents_now() -> None:
    """The statistics documents of plan EA (EA-003 to EA-006): one pass. Never raises; writes only ``analytics.stat_documents``."""
    from fbi.stats import job as stats_job

    if stats_job.mode() != "on":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = stats_job.run_pass(conn, now=now(), code_version=code_version())
        log.info("stats_documents.run", **{k: v for k, v in r.as_json().items() if k != "errors"}, errors=r.errors[:3])
    except Exception as exc:
        log.error("stats_documents.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _stats_documents() -> None:
    new_run_id()
    await asyncio.to_thread(_stats_documents_now)


STATS_CATCH_UP_HOURS = 20
"""PM-13-05 (OPS-026): the catch-up pass that follows a start of the worker runs only when no full pass ended in this many hours."""
STATS_RECALC_MARK = "+recalc"
"""``fbi.stats.recalc.MARK`` (a test keeps them equal): what ends the ``code_version`` of a short pass's row in ``analytics.stat_runs``."""


def _stats_pass_needed(hours: int = STATS_CATCH_UP_HOURS) -> bool:
    """PM-13-05 (OPS-026): should a start of the worker schedule the catch-up pass of the statistics documents? Measured on 26 Nov 2026:
    nine restarts of the worker in a day (every merge deploys) started nine passes twelve minutes after each, 26 to 35 minutes long, that
    grew the process by 470 to 1,930 MiB each and at least five stopped at the 35-minute limit: the biggest peaks of the day, for
    documents the nightly pass (07:20 UTC) rewrites anyway. It is needed only when no pass finished whole (no ``stopped_reason``) in the
    last ``hours``; a short pass (BE-128: its ``code_version`` ends in ``+recalc``) computes only some seasons and does not count.
    Whatever fails to answer says yes: the behaviour of before."""
    try:
        with _connect() as conn:
            row = conn.execute("SELECT 1 FROM analytics.stat_runs WHERE finished_at IS NOT NULL AND stopped_reason IS NULL "
                               "AND finished_at > now() - make_interval(hours => %s) AND COALESCE(code_version, '') NOT LIKE %s LIMIT 1",
                               (hours, "%" + STATS_RECALC_MARK)).fetchone()
        return row is None
    except Exception as exc:
        log.warning("worker.stats_pass_check_failed", error=f"{type(exc).__name__}: {exc}"[:200])
        return True


APP_DIR = Path(__file__).resolve().parents[2]
"""Where ``python -m scripts.<name>`` runs (``/app`` in the image)."""


LEAN_ENV: dict[str, str] = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "MALLOC_ARENA_MAX": "2"}
"""BE-094: the environment of the matrix's processes. Their cap (``RLIMIT_AS``) counts ADDRESS SPACE, not resident memory: a numerical
library that starts one thread per core (6 on the server) and a C library that reserves an arena of 64 MiB for each thread spend it
without using it. One thread and two arenas: nothing these processes do is parallel."""


def _matrix_process(args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    """``python -m scripts.availability_refresh <args>`` in a process of its own: lean environment, its own cap, never the worker's."""
    return subprocess.run([sys.executable, "-m", "scripts.availability_refresh", *args], cwd=APP_DIR, capture_output=True, text=True,
                          timeout=timeout, check=False, env={**os.environ, **LEAN_ENV})


def _tail(done: subprocess.CompletedProcess[str], lines: int = 3) -> str:
    """The last lines a process wrote: the result it prints, or the error that ended it (a process that dies leaves only this)."""
    out = (done.stdout or "").strip().splitlines()[-1:]
    err = (done.stderr or "").strip().splitlines()[-lines:]
    return " | ".join(out + err)[:600]


def _no_room(job_type: str, retry: bool, needed_mib: float | None = None, *, record: bool = True) -> bool:
    """True, with a ledger row (unless ``record`` is off), when the container lacks the room for one of the processes the worker starts:
    the matrix's (``fbi.coverage.job.HEADROOM_MIB``) or, with ``needed_mib``, the one the caller names (the night's fill, OPS-027)."""
    from fbi.coverage import job as cov
    from fbi.ingestion.ledger import RunCounters, RunLedger

    needed = cov.HEADROOM_MIB if needed_mib is None else needed_mib
    room = cov.headroom_mib()
    if room is None or room >= needed:
        return False
    if record:
        with _connect() as conn:
            ledger = RunLedger(conn)
            run_id = ledger.open(job_type, params={"skipped": "sin_margen_de_memoria", "headroom_mib": room,
                                                   "needed_mib": needed, "retry": retry})
            ledger.close(run_id, RunCounters(stopped_early="sin_margen_de_memoria"))
    log.warning(f"{job_type}.skipped", reason="sin_margen_de_memoria", headroom_mib=room, needed_mib=needed)
    return True


def _own_process(job_type: str, event: str, args: Sequence[str], *, memory_mib: int, headroom_mib: float, timeout_s: float) -> dict[str, Any] | None:
    """IA-639: a pass of a booked job (``_booked``) in a process of its own, ``python -m <args>``: a lean environment, a cap of its address space (the process sets it,
    with its lower priority: ``scripts.period_backfill.cap_memory``) and only while the container has the room it needs. What it returns is the report the process prints
    on its last line. None when there is none: without room, the row of the pass says so and nothing starts; and a process that takes too long, or ends without its
    report, is written down as an error, which makes the row a failed one."""
    if _no_room(job_type, False, headroom_mib, record=False):
        job_book.skip("sin_margen_de_memoria")
        return None
    try:
        done = subprocess.run([sys.executable, "-m", *args, "--max-memory-mib", str(memory_mib)], cwd=APP_DIR, capture_output=True, text=True,
                              timeout=timeout_s, check=False, env={**os.environ, **LEAN_ENV})
    except subprocess.TimeoutExpired:
        log.error(f"{event}.timeout", seconds=timeout_s)
        return None
    try:
        report = json.loads((done.stdout or "").strip().splitlines()[-1])
    except (ValueError, IndexError):
        report = None
    if not isinstance(report, dict) or "error" in report:
        log.error(f"{event}.failed", exit=done.returncode, error=(str(report["error"]) if isinstance(report, dict) else _tail(done))[:300])
        return None
    return report


def _done_today(job_type: str) -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM raw.ingestion_runs WHERE job_type = %s AND status = 'completed' "
                           "AND started_at >= date_trunc('day', %s::timestamptz AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' "
                           "LIMIT 1", (job_type, now())).fetchone()
    return row is not None


def _availability_refresh_now(*, retry: bool = False) -> None:
    """PM-02-03 (BE-056): START the recalculation of the availability matrix in a process of its own - never compute it here (the worker
    sits near its 3 GiB). Skipped, with a ledger row, when the container lacks the room for it; a retry does nothing once a pass of the
    day completed. The shadow comparison (PM-02-06) is NOT in this process any more (BE-094): it has its own start
    (``_availability_shadow_now``), its own process and its own cap. Never raises."""
    from fbi.coverage import job as cov

    if cov.mode() != "on":
        return
    try:
        if retry and _done_today(cov.JOB):
            return
        if _no_room(cov.JOB, retry):
            return
        done = _matrix_process(["--scheduled", "--no-shadow", "--max-memory-mib", str(cov.CAP_MIB)], cov.PROCESS_TIMEOUT)
        log.info("availability_refresh.run", exit=done.returncode, last=_tail(done))
    except subprocess.TimeoutExpired:
        log.error("availability_refresh.timeout", seconds=cov.PROCESS_TIMEOUT)
    except Exception as exc:
        log.error("availability_refresh.failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _availability_shadow_now(*, retry: bool = False) -> None:
    """PM-02-06 (BE-059, BE-094): START the day's shadow comparison in a process of its own (``--shadow-only``), after the night's pass
    (``fbi.coverage.shadow.HOUR``), with the same cap and the same room as the pass. On 21 and 23-nov-2026 it ran in the pass's process,
    after it, and that process died (\"process gone\") without a row of discrepancies; alone, it starts from a clean address space, and a
    retry (``fbi.coverage.shadow.RETRY_TIMES``) catches a day it did not finish. Nothing once the day's comparison completed. Never
    raises."""
    from fbi.coverage import job as cov
    from fbi.coverage import shadow

    if cov.mode() != "on" or shadow.mode() != "on":
        return
    try:
        if _done_today(shadow.JOB):
            return
        if _no_room(shadow.JOB, retry):
            return
        done = _matrix_process(["--scheduled", "--shadow-only", "--max-memory-mib", str(cov.CAP_MIB)], shadow.PROCESS_TIMEOUT)
        log.info("availability_shadow.run", exit=done.returncode, last=_tail(done))
    except subprocess.TimeoutExpired:
        log.error("availability_shadow.timeout", seconds=shadow.PROCESS_TIMEOUT)
    except Exception as exc:
        log.error("availability_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _availability_refresh() -> None:
    new_run_id()
    await asyncio.to_thread(_availability_refresh_now)


async def _availability_refresh_retry() -> None:
    new_run_id()
    await asyncio.to_thread(functools.partial(_availability_refresh_now, retry=True))


async def _availability_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_availability_shadow_now)


PERIOD_STATS_TIMEOUT = 20 * 60.0
"""The most the worker waits for one pass's process: a pass asks at most 40 requests (``period_stats.PASS_MAX``) and writes their rows, in
about a minute; less than the job's deadline (``fbi.ops.run_watchdog``: 30 minutes) and than the half hour between two starts."""
PERIOD_STATS_MEMORY_MIB = 384


def _period_stats_now() -> None:
    """PM-05-01 (BE-098) and PM-13-05 (BE-119): START the closing pass of the statistics by half - the finished matches of the last week,
    settled, of the competitions the availability matrix grades A or B in corners, once each - in a process of its own
    (``scripts.period_stats``), never here (PM-13-05: no new job of the plan runs inside the worker). The same pass and the same caps as
    before (at most 40 requests a pass and 400 a day, of the lane ``estadisticas_contexto``); the process opens and closes its own ledger
    row. Only while ``FBI_STATS_BY_PERIOD`` is on and the container has the room the process needs (``period_stats.FILL_HEADROOM_MIB``,
    the night's fill's: same client, same database work); without it, a ledger row says so and nothing starts. Never raises."""
    from fbi.ingestion import period_stats

    if period_stats.mode() != "on":
        return
    try:
        if _no_room(period_stats.JOB, False, period_stats.FILL_HEADROOM_MIB):
            return
        done = subprocess.run([sys.executable, "-m", "scripts.period_stats", "run", "--max-memory-mib", str(PERIOD_STATS_MEMORY_MIB)],
                              cwd=APP_DIR, capture_output=True, text=True, timeout=PERIOD_STATS_TIMEOUT, check=False,
                              env={**os.environ, **LEAN_ENV})
        log.info("period_stats.run", exit=done.returncode, last=_tail(done))
    except subprocess.TimeoutExpired:
        log.error("period_stats.timeout", seconds=PERIOD_STATS_TIMEOUT)
    except Exception as exc:
        log.error("period_stats.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _period_stats() -> None:
    new_run_id()
    await asyncio.to_thread(_period_stats_now)


STATS_RECALC_TIMEOUT = 15 * 60.0
"""The most the worker waits for one short pass's process: the pass stops by itself at ``fbi.stats.recalc.MAX_SECONDS`` (10 minutes);
less than the job's deadline (``fbi.ops.run_watchdog``: 20 minutes) and than the half hour between two starts."""
STATS_RECALC_MEMORY_MIB = 768
"""``scripts.stats_recalc.DEFAULT_CAP_MIB``: address space, not resident memory (measured in production on 18-dic-2026, see BE-128)."""
STATS_RECALC_HEADROOM_MIB = 384
"""The room the container must have before a short pass starts (``_no_room``); without it a ledger row says so and nothing starts."""


def _stats_recalc_now() -> None:
    """Fase 0 del módulo Jugadores (BE-128): START the short pass of the statistics documents - the competition seasons with a match that
    ended since the last pass, with the nightly pass's own function - in a process of its own (``scripts.stats_recalc``), never here
    (PM-13-05: no new job of the plan runs inside the worker). Only while ``FBI_STATS_AGG`` and ``FBI_STATS_RECALC`` are on, outside the
    nightly pass's window (``fbi.stats.recalc.quiet``) and when the container has ``STATS_RECALC_HEADROOM_MIB`` free; without the room,
    a ledger row says so and nothing starts. The process opens and closes its own ledger row when there is something to compute. Never
    raises."""
    from fbi.stats import job as stats_job
    from fbi.stats import recalc

    if stats_job.mode() != "on" or not recalc.on() or recalc.quiet(now()):
        return
    try:
        if _no_room(recalc.JOB, False, STATS_RECALC_HEADROOM_MIB):
            return
        done = subprocess.run([sys.executable, "-m", "scripts.stats_recalc", "run", "--max-memory-mib", str(STATS_RECALC_MEMORY_MIB)],
                              cwd=APP_DIR, capture_output=True, text=True, timeout=STATS_RECALC_TIMEOUT, check=False,
                              env={**os.environ, **LEAN_ENV})
        log.info("stats_recalc.run", exit=done.returncode, last=_tail(done))
    except subprocess.TimeoutExpired:
        log.error("stats_recalc.timeout", seconds=STATS_RECALC_TIMEOUT)
    except Exception as exc:
        log.error("stats_recalc.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _stats_recalc() -> None:
    new_run_id()
    await asyncio.to_thread(_stats_recalc_now)


IMAGE_MIRROR_TIMEOUT = 29 * 60.0
"""The most a pass of the images may take, process included: it stops asking at 27 minutes (``fbi.images.mirror.MAX_SECONDS``) and the next one starts at 30."""
IMAGE_MIRROR_MEMORY_MIB = 384
IMAGE_MIRROR_HEADROOM_MIB = 160
"""The room the container must have before a pass starts; its measured peak is under half of it."""


def _image_mirror_now() -> None:
    """SEG-039: START one pass of the images of the site in a process of its own (``scripts.image_mirror``), never here (PM-13-05). Only while ``FBI_IMAGE_MIRROR`` is on,
    where there is a folder for them and when the container has the room; without it nothing is written down: an image can wait half an hour. The process writes its own ledger
    row, only when it asked for something. Never raises."""
    from fbi.images import mirror

    if not mirror.on() or mirror.folder() is None:
        return
    try:
        if _no_room(mirror.JOB, False, IMAGE_MIRROR_HEADROOM_MIB, record=False):
            return
        done = subprocess.run([sys.executable, "-m", "scripts.image_mirror", "run", "--max-memory-mib", str(IMAGE_MIRROR_MEMORY_MIB)], cwd=APP_DIR, capture_output=True, text=True,
                              timeout=IMAGE_MIRROR_TIMEOUT, check=False, env={**os.environ, **LEAN_ENV})
        log.info("image_mirror.run", exit=done.returncode, last=_tail(done))
    except subprocess.TimeoutExpired:
        log.error("image_mirror.timeout", seconds=IMAGE_MIRROR_TIMEOUT)
    except Exception as exc:
        log.error("image_mirror.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _image_mirror() -> None:
    new_run_id()
    await asyncio.to_thread(_image_mirror_now)


PERIOD_FILL_TIMEOUT = 5 * 3600.0
"""The night's fill stops by itself at 03:25 UTC (``scripts.period_backfill``): this is the most the worker waits for the process."""
PERIOD_FILL_MEMORY_MIB = 384
_PERIOD_FILL_START = threading.Lock()
"""One start of the night's fill at a time in this worker (the slots of the scheduler and the start after a restart may meet)."""


def _period_backfill_running() -> bool:
    with _connect() as conn:
        row = conn.execute("SELECT 1 FROM raw.ingestion_runs WHERE job_type = 'period_backfill' AND status = 'running' "
                           "AND started_at > now() - interval '6 hours' LIMIT 1").fetchone()
    return row is not None


def _period_backfill_now(*, retry: bool = False) -> None:
    """PM-05-02 (BE-098, OPS-027): START the night's fill of the statistics by half in a process of its own (``scripts.period_backfill``),
    never here: its own cap, its own priority, and nothing of the worker's memory. Only while ``FBI_STATS_BY_PERIOD_FILL`` is on and the
    container has the room the process needs (``period_stats.FILL_HEADROOM_MIB``); one at a time (a start while the night's process still
    runs does nothing). Every start after the first of a night is a retry: it leaves no ledger row when it finds no room (the process
    writes its own, and the night's caps are the process's, not the number of starts). Never raises."""
    from fbi.ingestion import period_stats

    if period_stats.fill_mode() != "on":
        return
    if not _PERIOD_FILL_START.acquire(blocking=False):  # another start of this worker is on it: two processes would ask the same matches
        return
    try:
        if _period_backfill_running() or _no_room("period_backfill", retry, period_stats.FILL_HEADROOM_MIB, record=not retry):
            return
        done = subprocess.run([sys.executable, "-m", "scripts.period_backfill", "run", "--scheduled", "--max-memory-mib",
                               str(PERIOD_FILL_MEMORY_MIB)], cwd=APP_DIR, capture_output=True, text=True, timeout=PERIOD_FILL_TIMEOUT,
                              check=False, env={**os.environ, **LEAN_ENV})
        log.info("period_backfill.run", exit=done.returncode, last=_tail(done), retry=retry)
    except subprocess.TimeoutExpired:
        log.error("period_backfill.timeout", seconds=PERIOD_FILL_TIMEOUT)
    except Exception as exc:
        log.error("period_backfill.failed", error=f"{type(exc).__name__}: {exc}"[:300])
    finally:
        _PERIOD_FILL_START.release()


async def _period_backfill() -> None:
    new_run_id()
    await asyncio.to_thread(_period_backfill_now)


async def _period_backfill_retry() -> None:
    new_run_id()
    await asyncio.to_thread(functools.partial(_period_backfill_now, retry=True))


async def _availability_shadow_retry() -> None:
    new_run_id()
    await asyncio.to_thread(functools.partial(_availability_shadow_now, retry=True))


@_booked("eval_cycle_shadow")
def _eval_cycle_shadow_now() -> None:
    """The evaluation cycle's main pass (IA-105): the match read again, E1, E2, E4 and the chains. Never raises; writes only the cycle's
    tables, decision-v2's through its own function and the cycle of states through its API."""
    from fbi.shadowjobs import eval_cycle as ec

    if ec.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = ec.run(conn, now=now(), raw_root=settings.runtime.raw_store_dir, code_version=code_version())
        log.info("eval_cycle_shadow.run", runs=r["runs"], failed=r["failed"], verdicts=r["verdicts"], alerts=r["alerts"],
                 errors=r["errors"][:3])
    except Exception as exc:
        log.error("eval_cycle_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _eval_cycle_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_eval_cycle_shadow_now)


@_booked("eval_cycle_e3")
def _eval_cycle_e3_now() -> None:
    """E3 of the evaluation cycle (IA-106): the official line-ups that arrived, judged by code. Never raises."""
    from fbi.shadowjobs import eval_cycle as ec

    if ec.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = ec.run_e3(conn, now=now(), raw_root=settings.runtime.raw_store_dir, code_version=code_version())
        if r["runs"] or r["failed"]:
            log.info("eval_cycle_e3.run", runs=r["runs"], failed=r["failed"], latency=r["e3_latency_ms"], alerts=r["alerts"],
                     errors=r["errors"][:3])
    except Exception as exc:
        log.error("eval_cycle_e3.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _eval_cycle_e3() -> None:
    new_run_id()
    await asyncio.to_thread(_eval_cycle_e3_now)
@_booked("selection_eval_shadow")
def _selection_eval_shadow_now() -> None:
    """The evaluation after the match (IA-112): one pass. Never raises; writes only ``intel.selection_evaluations``."""
    from fbi.shadowjobs import selection_eval as sev

    if sev.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = sev.run(conn, now=now(), code_version=code_version())
        log.info("selection_eval_shadow.run", **{k: v for k, v in r.items() if k != "errors"}, errors=r["errors"][:3])
    except Exception as exc:
        log.error("selection_eval_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _selection_eval_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_selection_eval_shadow_now)


@_booked("council_reduced_shadow")
def _council_reduced_shadow_now() -> None:
    """The reduced Council (IA-124): one pass. Never raises; writes only ``ai.council_reduced``."""
    from fbi.shadowjobs import council_reduced as crd

    if crd.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = crd.run(conn, now=now(), code_version=code_version())
        log.info("council_reduced_shadow.run", **{k: v for k, v in r.items() if k != "errors"}, errors=r["errors"][:3])
    except Exception as exc:
        log.error("council_reduced_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _council_reduced_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_council_reduced_shadow_now)
@_booked("source_credibility_shadow")
def _source_credibility_shadow_now() -> None:
    """credibility-v2 (IA-126): one snapshot. Never raises; writes only ``ai.source_credibility``."""
    from fbi.shadowjobs import source_credibility as scr

    if scr.mode() != "shadow":
        job_book.skip()
        return
    try:
        with _connect() as conn:
            r = scr.run(conn, now=now(), code_version=code_version())
        log.info("source_credibility_shadow.run", **r)
    except Exception as exc:
        log.error("source_credibility_shadow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _source_credibility_shadow() -> None:
    new_run_id()
    await asyncio.to_thread(_source_credibility_shadow_now)


def _user_narrative_now() -> None:
    """The readers' narrative (plan UX, A11): one pass with its ledger row. Never raises: the readers' AI must never stop the
    worker."""
    from fbi.narrative.job import run_job

    try:
        with _connect() as conn:
            r = run_job(conn)
        log.info("user_narrative.run", status=r.status, cost_usd=str(r.cost_usd), alerts=r.alerts, **dict(r.counts))
    except Exception as exc:
        log.error("user_narrative.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _user_narrative() -> None:
    new_run_id()
    await asyncio.to_thread(_user_narrative_now)


def _chronicle_review_now() -> None:
    """The chronicle's post-match review (IA-022): one pass with its ledger row. Never raises: a review must never stop the worker, and it
    changes no model, threshold or pick."""
    from fbi.chronicle.job import run_job

    try:
        with _connect() as conn:
            r = run_job(conn, at=now())
        log.info("chronicle_review.run", due=r.due, written=r.written, waiting=r.waiting, firm=r.firm, contradicted=r.contradicted)
    except Exception as exc:
        log.error("chronicle_review.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _chronicle_review() -> None:
    new_run_id()
    await asyncio.to_thread(_chronicle_review_now)


@_booked("notifier")
def _notify_now() -> None:
    """Turn new events into messages. Without a Telegram token they are recorded as skipped."""
    from fbi.ai.user_budget import month_lines
    from fbi.notify.service import channel_from_env, run_notifier

    channel = channel_from_env()
    try:
        with _connect() as conn:
            run_notifier(conn, channel, spend=month_lines)
    except Exception as exc:  # a notification problem must never stop the worker
        log.error("notify.failed", error=type(exc).__name__)
    finally:
        if channel is not None:
            channel.close()


async def _notify() -> None:
    await asyncio.to_thread(_notify_now)


@_booked("ai_daily_report")
def _ai_report_now() -> None:
    """Today's research report, once, after AI_REPORT_HOUR in Bogotá. Never raises."""
    from fbi.analyst.research import due, run_daily_report

    try:
        with _connect() as conn:
            if not due(conn, at=now(), hour=AI_REPORT_HOUR):
                return
            r = run_daily_report(conn, at=now())
        log.info("ai.daily_report", status=r.status, day=r.day.isoformat(), source=r.source, claims=len(r.claims))
    except Exception as exc:  # the AI layer must never stop the worker
        log.error("ai.daily_report.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_report() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_report_now)


@_booked("ai_pick_review")
def _ai_review_now() -> None:
    """Flags on today's and tomorrow's pick sets. Never raises."""
    from fbi.analyst.reviewer import review_days, run_pick_review

    try:
        moment = now()
        with _connect() as conn:
            for day in review_days(moment):
                for source in ("evaluation", "qualified"):
                    r = run_pick_review(conn, at=moment, day=day, source=source)
                    if r.rules_run or r.model_run:
                        log.info("ai.pick_review", day=day.isoformat(), source=source, flags=len(r.flags),
                                 status=r.status)
    except Exception as exc:  # the AI layer must never stop the worker
        log.error("ai.pick_review.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_review() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_review_now)


@_booked("ai_cycle")
def _ai_cycle_now() -> None:
    """Packets, evidence, reviews, analyses. Never raises: the AI layer must never stop the worker."""
    from fbi.ai.cycle import run_analysis_cycle

    try:
        with _connect() as conn:
            r = run_analysis_cycle(conn, at=now())
        log.info("ai.cycle", status=r.status, cost_usd=str(r.cost_usd), **{k: v for k, v in dict(r.counts).items()
                                                                           if k in ("fixtures", "shortlist", "reviews",
                                                                                    "llm_reviews", "packets", "universe",
                                                                                    "passes_due", "briefs_llm",
                                                                                    "web_searches")})
    except Exception as exc:
        log.error("ai.cycle.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_cycle() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_cycle_now)


@_booked("ai_day_start")
def _ai_day_start_now() -> None:
    """00:05 Bogotá: the day opened and its first passes. Never raises."""
    from fbi.ai.cycle import run_day_start

    try:
        for _ in range(10):  # a cycle already running holds the lock: wait for it, then open the day
            with _connect() as conn:
                r = run_day_start(conn, at=now())
            if not r.counts.get("skipped_busy"):
                break
            time.sleep(30)
        log.info("ai.day_start", status=r.status, **{k: v for k, v in dict(r.counts).items()
                                                      if k in ("universe", "passes_due", "pass_first", "briefs_llm",
                                                               "llm_reviews", "web_searches")})
    except Exception as exc:
        log.error("ai.day_start.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_day_start() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_day_start_now)


@_booked("ai_day_close")
def _ai_day_close_now() -> None:
    """23:59 Bogotá: CIERRE DEL DÍA (fbi.ai.daily_review). Never raises."""
    from fbi.ai.daily_review import close_day

    try:
        with _connect() as conn:
            review = close_day(conn, at=now())
            conn.commit()
        log.info("ai.day_close", review=review)
    except Exception as exc:  # the AI layer must never stop the worker
        log.error("ai.day_close.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_day_close() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_day_close_now)


@_booked("ai_day_follow")
def _ai_day_follow_now() -> None:
    """The closed days that changed since their last revision (a late match settled, a post-mortem, the morning's
    learning), and yesterday's close if the worker missed 23:59. Never raises."""
    from fbi.ai.daily_review import follow_days

    try:
        with _connect() as conn:
            written = follow_days(conn, at=now())
            conn.commit()
        if written:
            log.info("ai.day_follow", revisions=written)
    except Exception as exc:  # the AI layer must never stop the worker
        log.error("ai.day_follow.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_day_follow() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_day_follow_now)


@_booked("ai_learn")
def _ai_learn_now() -> None:
    """Post-mortems, patterns, dependence, the AI's shadow report. Never raises."""
    from fbi.ai.cycle import run_learning_cycle

    try:
        with _connect() as conn:
            r = run_learning_cycle(conn, at=now())
        log.info("ai.learning", status=r.status, **{k: v for k, v in dict(r.counts).items()
                                                     if k in ("postmortems", "memory_events", "hypotheses_proposed")})
    except Exception as exc:
        log.error("ai.learning.failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _last_ai_cycle(conn: psycopg.Connection[Any], kind: str) -> datetime | None:
    """When the AI layer last finished a cycle of this kind (``ai.cycles``); None on an older database."""
    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT max(finished_at) FROM ai.cycles WHERE kind = %s AND status IN ('ok', 'partial')",
                        (kind,))
            row = cur.fetchone()
    except psycopg.errors.UndefinedTable:
        return None
    return None if row is None else row[0]


async def _ai_learn() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_learn_now)


@_booked("ai_requests")
def _ai_requests_now() -> None:
    """The owner's "run now" from the Admin Console. Never raises."""
    from fbi.ai.cycle import process_requests

    try:
        with _connect() as conn:
            n = process_requests(conn, at=now())
        if n:
            log.info("ai.requests", processed=n)
    except Exception as exc:
        log.error("ai.requests.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_requests() -> None:
    await asyncio.to_thread(_ai_requests_now)


@_booked("ai_batch_poll")
def _ai_batch_poll_now() -> None:
    """Collect the Message Batches that ended: validated, stored, priced at half (``fbi.ai.batch.poll``). Never raises. It works on
    whatever is open whatever the Batch switch says: ``FBI_AI_BATCH=0`` stops new batches, never the collection of those paid for."""
    from fbi.ai.batch import poll
    from fbi.ai.config import AiSettings

    try:
        with _connect() as conn:
            r = poll(conn, AiSettings.from_env(), at=now())
        if r.abandoned:  # recorded and never sent, with no cycle running: the cycle that recorded them stopped
            log.warning("ai.batch_unsent_abandoned", items=r.abandoned)
        if r.batches or r.errors:
            log.info("ai.batch_poll", batches=r.batches, ended=r.ended, waiting=r.waiting, items=r.items,
                     cost_usd=str(r.cost_usd), errors=len(r.errors), **r.counts)
    except Exception as exc:
        log.error("ai.batch_poll.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_batch_poll() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_batch_poll_now)


@_booked("ai_switches")
def _ai_switches_now() -> None:
    """The owner's words this worker runs with (the switches, the mode, research v2, the models, the envelopes), written down when they are not the
    words of the newest row of the ledger (``fbi.ai.gates.record_switches``): an environment variable changed by hand leaves no row of its own, and
    Gate A needs to know what was in force and on which days the configuration changed. It calls no model, searches nothing, reads no key, and is
    not switched off by any switch - it is the trace of the switches. Never raises."""
    from fbi.ai import gates
    from fbi.ai.config import AiSettings

    try:
        with _connect() as conn:
            row = gates.record_switches(conn, AiSettings.from_env(), at=now(), code_version=code_version())
            conn.commit()
        if row is not None:
            log.info("ai.switches.recorded", row=row)
    except Exception as exc:
        log.error("ai.switches.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_switches() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_switches_now)


@_booked("ai_package")
def _ai_package_now() -> None:
    """The passes the AI layer has already run, turned into the state of their match (``fbi.ai.match_runs.run``). It calls no model, searches
    nothing and asks the provider for nothing. Never raises. Off with ``FBI_AI_PACKAGE=0`` or ``FBI_AI_MODE=off`` (and then it does not even
    open a connection); with nothing waiting it is one query and leaves no trace."""
    from fbi.ai.config import AiSettings
    from fbi.ai.match_runs import run

    try:
        settings = AiSettings.from_env()
        if settings.mode == "off" or not settings.package:
            job_book.skip()
            return
        with _connect() as conn:
            r = run(conn, settings, at=now())
        if r is not None:
            log.info("ai.package", status=r.status, cycle=r.cycle_id, **dict(r.counts))
            if r.errors:
                log.warning("ai.package.errors", errors=[e[:200] for e in r.errors[:3]], total=len(r.errors))
    except Exception as exc:
        log.error("ai.package.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_package() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_package_now)


def _plain(value: Any) -> Any:
    """``value`` as plain JSON: a Decimal is written as its text, a tuple or set as a list; nothing else changes."""
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set | frozenset):
        return [_plain(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    return value


def _orchestrate_cycle_report(data: dict[str, Any], *, cycle_id: int) -> Any:
    """The orchestrator's report (``Report.to_json()``) as the record of its cycle (a ``CycleReport``): the whole report, as plain JSON, is what
    ``ai.cycles.counts`` keeps; the cost goes to ``cost_usd``. A report that skipped the run is ``ok`` (nothing was wrong); one whose engines
    failed open is ``partial`` when others ran and ``failed`` when none did."""
    from fbi.ai.cycle import CycleReport

    try:
        cost = max(Decimal(0), Decimal(str(data.get("cost_usd") or 0)))
    except ArithmeticError:
        cost = Decimal(0)
    failed, ran = data.get("failed_open"), data.get("ran")
    status = "ok"
    if not data.get("skipped") and isinstance(failed, int) and failed > 0:
        status = "partial" if isinstance(ran, int) and ran > 0 else "failed"
    return CycleReport(cycle_id=cycle_id, status=status, cost_usd=cost, detail=data)


@_booked("ai_orchestrate")
def _ai_orchestrate_now() -> None:
    """The shadow engines of phase 3 (``fbi.ai.orchestrator.run``): ``ma-v1``, ``ma-v1-h`` and ``cs-v1`` over the sample of matches the analysis
    cycle has reviewed, in the LAB workspace; what they write never reaches the decision layer. Never raises. Off - and then it does not even open a
    connection - unless ``AiSettings.orchestrate`` (the three words ``FBI_AI_ENGINES``, ``FBI_AI_SHADOW_SAMPLE`` and ``FBI_AI_AGENTS``, and the layer
    not off). It leaves a row of ``ai.cycles`` of kind ``orchestrate``; it does not take the cycle lock (it runs beside the analysis cycle) and
    ``max_instances=1`` keeps it from running beside itself."""
    from fbi.ai.config import AiSettings

    try:
        settings = AiSettings.from_env()
        if not settings.orchestrate:
            job_book.skip()
            return
        from fbi.ai.cycle import CycleReport, close_cycle, open_cycle

        run = importlib.import_module("fbi.ai.orchestrator").run  # read only when the shadow is on, and by name: it is another branch's module
        at = now()
        with _connect() as conn:
            cycle_id = open_cycle(conn, "orchestrate", at=at, settings=settings)
            try:
                data = _plain(run(conn, settings, at=at).to_json())
                report = _orchestrate_cycle_report(data, cycle_id=cycle_id)
            except Exception as exc:
                why = f"{type(exc).__name__}: {exc}"[:300]
                close_cycle(conn, cycle_id, CycleReport(cycle_id=cycle_id, status="failed", errors=[why]), at=at)
                raise
            close_cycle(conn, cycle_id, report, at=at)
        counts = {k: v for k, v in data.items() if isinstance(v, int) and not isinstance(v, bool)}
        log.info("ai.orchestrate", status=report.status, cycle=cycle_id, skipped=data.get("skipped"),
                 cost_usd=str(report.cost_usd), budget_stop=data.get("budget_stop"), **counts)
    except Exception as exc:
        log.error("ai.orchestrate.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _ai_orchestrate() -> None:
    new_run_id()
    await asyncio.to_thread(_ai_orchestrate_now)


def _research_monitor_now() -> None:
    """Audit + prospective -> memory and proposals. Never raises."""
    from fbi.research.loop import run_monitor

    try:
        with _connect() as conn:
            r = run_monitor(conn, at=now())
        log.info("research.monitor", picks=r.settled_picks, played=r.prospective_played, memory=len(r.memory),
                 proposals=len(r.proposals))
    except Exception as exc:  # research must never stop the worker
        log.error("research.monitor.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _research_monitor() -> None:
    new_run_id()
    await asyncio.to_thread(_research_monitor_now)


def _research_weekly_now() -> None:
    """The full research-V2 run when it is due, in a child process. Never raises. While the research is frozen for audit
    (``FBI_RESEARCH_FROZEN``) it does not open the database at all - not even for the book of runs - so it leaves nothing until the freeze ends."""
    from fbi.research.loop import frozen

    try:
        why = frozen()
        if why:
            log.info("research.weekly.frozen", reason=why)
            return
    except Exception as exc:  # research must never stop the worker
        log.error("research.weekly.failed", error=f"{type(exc).__name__}: {exc}"[:300])
        return
    _research_weekly_pass()


@_booked("research_v2_weekly")
def _research_weekly_pass() -> None:
    from fbi.research import launcher
    from fbi.research.loop import v2_due

    if launcher.runner() == "ops":
        # RP-1.6 (IA-233): the operations timer runs it through the launcher (predigol-research.timer). This pass runs nothing and says so
        # in its row of the book, so the weekly stage reads the launcher's run and never two runs of the same research.
        log.info("research.weekly.delegated", runner="ops")
        job_book.skip(launcher.DELEGATED)
        return
    try:
        with _connect() as conn:
            reason = v2_due(conn, at=now())
        if reason is None:
            log.info("research.weekly.skipped", reason="same code, last run under four weeks old")
            job_book.skip("no_toca_aun")
            return
        proc = subprocess.run([sys.executable, "-m", "scripts.research_v2", "--apply"], cwd=REPO_ROOT,
                              capture_output=True, text=True, timeout=3600, check=False)
        log.info("research.weekly", reason=reason, exit=proc.returncode,
                 tail=(proc.stdout or "")[-300:] if proc.returncode == 0 else (proc.stderr or "")[-300:])
    except Exception as exc:  # research must never stop the worker
        log.error("research.weekly.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _research_weekly() -> None:
    new_run_id()
    await asyncio.to_thread(_research_weekly_now)


def family_decide_steps(conn: psycopg.Connection[Any], at: datetime) -> dict[str, list[tuple[str, Callable[[], Any]]]]:
    """The decision of the families (plan F11) as a step of the decide job: it runs AFTER the one that chooses the picks of the day, so that it
    cannot delay them, and only while ``FBI_FAMILY_DECISIONS`` is not ``off``: with the switch off the job is what it was before the families
    existed - no step, no key in its record. The intelligence package does not import the families (they sit above it); the worker, which
    sits above both, puts them together."""
    from fbi.familydecisions import decide

    if decide.mode() == "off":
        return {}
    return {"select": [("families", lambda: decide.run_step(conn, at=at))]}


def family_nightly_steps(conn: psycopg.Connection[Any], at: datetime) -> dict[str, list[tuple[str, Callable[[], Any]]]]:
    """What the nightly job does for the families (plan F11), each step right after the one of the core layer it follows, and only while
    ``FBI_FAMILY_DECISIONS`` is not ``off``: the settlement of the decisions they took (``family_outcomes``), once settled what became of each
    one (``family_postmortems``) and what those post-mortems add up to (``family_memory``). The order is the one of the core layer: outcomes first,
    then the post-mortems that read them, then the memory that sums them."""
    from fbi.familydecisions import decide, memory, outcomes, postmortem

    if decide.mode() == "off":
        return {}
    return {
        "outcomes": [("family_outcomes", lambda: outcomes.run_step(conn, at=at))],
        "postmortems": [("family_postmortems", lambda: postmortem.run_step(conn, at=at))],
        "memory": [("family_memory", lambda: memory.run_step(conn, at=at))],
    }


@_booked("intel_decide")
def _intel_decide_now() -> None:
    """PrediGol Intelligence's decision layer. Never raises: it must never stop the worker."""
    from fbi.intel.cycle import run_decide

    try:
        moment = now()
        with _connect() as conn:
            r = run_decide(conn, at=moment, after=family_decide_steps(conn, moment))
        if r.status == "skipped":
            job_book.skip("omitida_por_el_ciclo")
        else:
            d = r.counts.get("decide") or {}
            log.info("intel.decide", status=r.status, candidates=d.get("candidates"), written=d.get("written"),
                     by_state=d.get("by_state"), select=r.counts.get("select"), families=r.counts.get("families"),
                     errors=r.errors[:2])
    except Exception as exc:
        log.error("intel.decide.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _intel_decide() -> None:
    new_run_id()
    await asyncio.to_thread(_intel_decide_now)


@_booked("intel_nightly")
def _intel_nightly_now() -> None:
    """Outcomes, post-mortems, memory, calibration, leakage audit, the daily learning report. Never raises."""
    from fbi.intel.cycle import run_nightly

    try:
        moment = now()
        with _connect() as conn:
            r = run_nightly(conn, at=moment, after=family_nightly_steps(conn, moment))
        log.info("intel.nightly", status=r.status, counts={k: v for k, v in r.counts.items() if not k.endswith("_ms")},
                 errors=r.errors[:3])
    except Exception as exc:
        log.error("intel.nightly.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _intel_nightly() -> None:
    new_run_id()
    await asyncio.to_thread(_intel_nightly_now)


@_booked("intel_weekly")
def _intel_weekly_now() -> None:
    """The market discovery engine. Never raises."""
    from fbi.intel.cycle import run_weekly

    try:
        with _connect() as conn:
            r = run_weekly(conn, at=now())
        log.info("intel.weekly", status=r.status, counts=r.counts, errors=r.errors[:2])
    except Exception as exc:
        log.error("intel.weekly.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _intel_weekly() -> None:
    new_run_id()
    await asyncio.to_thread(_intel_weekly_now)


def _last_intel_run(conn: psycopg.Connection[Any], job: str) -> datetime | None:
    try:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT max(finished_at) FROM intel.runs WHERE job = %s AND status IN ('ok', 'partial')", (job,))
            row = cur.fetchone()
    except psycopg.errors.UndefinedTable:
        return None
    return None if row is None else row[0]


_scheduler: AsyncIOScheduler | None = None
_lock: WorkerLock | None = None
_stop: asyncio.Event | None = None
_main_loop: asyncio.AbstractEventLoop | None = None
"""The scheduler's event loop, for what a job on a loop of its own starts beside itself (``_on_main_loop``)."""

EXIT_ANOTHER_WORKER = 75
"""EX_TEMPFAIL: not an error in this worker, and worth trying again later."""


WORKER_JOB_TYPES = frozenset({
    "odds_capture", "live_odds_capture", "live_match_capture", "live_score", "fixtures_sync", "results_sync", "historical_backfill", "player_careers",
    "pick_pipeline", "quality_sweep", "context_refresh", "context_due", "results_repair", "final_prematch",
    "reference_refresh", "catalogue_refresh", "elo_refresh", "post_match_detail", "historical_validation",
    "research_monitor", "research_v2", "feature_build", "pick_settlement", "odds_quotes_extract",
    "competition_structure", "referee_identity", "player_history", "match_knowledge", "family_forecasts", "family_match", "prediction_markets",
    "exchange_prices", "pick_ideas", "match_seal", "match_account", "club_sheets",
    "synthetic_journey", "user_narrative", "odds_book_build", "odds_book_refresh", "chronicle_review",
    "lineup_watch", "lifecycle_shadow", "scenarios_shadow", "signals_ingest", "decision_v2_shadow", "lineup_estimate_shadow",
    "player_forecast_shadow", "stats_documents", "stats_recalc", "image_mirror", "availability_refresh", "availability_shadow", "period_stats", "period_backfill",
    "news_stories", "chronicle_v4", "eval_cycle_shadow", "eval_cycle_e3", "selection_settle_shadow", "parlay_v6_shadow", "selection_eval_shadow",
    "chronicle_update", "chronicle_review_v2", "council_reduced_shadow", "source_credibility_shadow", "ladder_shadow",
    "context_facts", "analysis_v1", "pick_explanations", "parlay_explanations", "parlay_lab", "eve_research", "last_news",
}) | frozenset(job_book.BOOKED_JOB_TYPES)
"""The ledger job types this worker opens (fbi.ops.run_watchdog: a run of one of these, opened before the current
worker process and recorded without an owner, belonged to a previous worker)."""
WATCHDOG_MINUTES = 5
STALL_CHECK_MINUTES = 60
_worker_started_at: datetime | None = None


@_booked("run_watchdog")
def _run_watchdog_now() -> None:
    with _connect() as conn:
        recover_runs(conn, at=now(), worker_started_at=_worker_started_at, worker_job_types=WORKER_JOB_TYPES,
                     booted_at=boot_time())


async def _run_watchdog() -> None:
    """Close every run whose process is gone or whose deadline passed (fbi.ops.run_watchdog)."""
    await asyncio.to_thread(_run_watchdog_now)


@_booked("stall_check")
def _stall_check_now() -> None:
    """RP-1.5: read the freshness of the twelve stages of the learning cycle (``fbi.ops.freshness``). A stopped stage is an error line of the
    run, so the run is ``failed`` and says which one; nothing is decided, changed or written besides the run's own row. Never raises."""
    from fbi.ops import freshness

    try:
        with _connect() as conn:
            readings = freshness.read_all(conn, at=now())
        job_book.count(len(readings))
        stopped = freshness.alarms(readings)
        log.info("ops.stall_check", stages=len(readings), stopped=[r.stage.key for r in stopped])
        for r in stopped:
            log.error("ops.stage_stalled", error=f"etapa {r.stage.number} {r.stage.key}: {r.stage.alarm_es}", stage=r.stage.key, detail=r.detail_es)
    except Exception as exc:
        log.error("ops.stall_check.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _stall_check() -> None:
    """Hourly: is any stage of the cycle stopped without a word (fbi.ops.freshness)."""
    await asyncio.to_thread(_stall_check_now)


COVERAGE_CHECK_HOUR, COVERAGE_CHECK_MINUTE = 11, 40
"""IA-392: 11:40 UTC (06:40 in Bogotá), when the Bogotá day before has closed and its last matches have been played - not at the daily
backup (04:18), the Monday restore test (06:00-06:41) or the hour of the research monitor (12:05)."""


@_booked("coverage_check")
def _coverage_check_now() -> None:
    """IA-392 (plan, front 10, 10.2): the readers' chronicle coverage of the Bogotá day before and its cost, judged against what the plan
    asks (``fbi.ops.coverage_alarm``). Each alarm is an error line of the run, so the run is ``failed`` and says which; the day's
    figures go to its info line. Read-only: nothing is decided, changed or written besides the run's own row. Never raises."""
    from fbi.api.services import chronicle_coverage
    from fbi.ops import coverage_alarm

    try:
        with _connect() as conn:
            figures = chronicle_coverage.of_days(conn, at=now(), days=coverage_alarm.MIN_DAYS_BEFORE + 6)
        days = figures["days"]
        day, before = days[-2], days[:-2]  # the last closed day; today is still being played
        job_book.count(int(day.get("eligible") or 0))
        alarms = coverage_alarm.judge(day, before)
        log.info("ops.coverage_check", day=day["day"], line=chronicle_coverage.line(day), alarms=[a.key for a in alarms],
                 version=coverage_alarm.VERSION)
        for a in alarms:
            log.error("ops.coverage_alarm", error=f"{a.key}: {a.text_es}", alarm=a.key, day=day["day"])
    except Exception as exc:
        log.error("ops.coverage_check.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _coverage_check() -> None:
    """Daily: did the readers' chronicle cover the day before, and at what cost (fbi.ops.coverage_alarm)."""
    await asyncio.to_thread(_coverage_check_now)


OWNER_PARLAYS_DAY, OWNER_PARLAYS_HOUR, OWNER_PARLAYS_MINUTE = "mon", 13, 5
"""IA-396: Mondays at 13:05 UTC (08:05 in Bogotá), when the week before has closed and its last parlays are settled - not at the daily
backup (04:18), the Monday restore test (06:00-06:41), the coverage alarm (11:40) or the hour of the research monitor (12:05)."""


@_booked("owner_parlays_weekly")
def _owner_parlays_now() -> None:
    """IA-396: the owner's weekly report of his own parlays, sent to his Telegram chat only (``fbi.ops.owner_parlays``). His figures go to
    that message and nowhere else: the run's row counts the parlays read, the log line says it was sent. Nothing is written. Never raises."""
    from fbi.notify.service import ChannelError, channel_from_env
    from fbi.ops import owner_parlays

    try:
        at = now()
        owner = owner_parlays.owner_id()
        if owner is None:
            log.error("ops.owner_parlays.no_owner", hint="FBI_OWNER_USER_ID is not set in app.env", version=owner_parlays.VERSION)
            return
        with _connect() as conn:
            parlays = owner_parlays.load(conn, owner, until=at)
        made = owner_parlays.report(parlays, at=at)
        job_book.count(made.counted)
        channel = channel_from_env()
        if channel is None:
            log.warning("ops.owner_parlays.no_channel", version=owner_parlays.VERSION)
            return
        try:
            channel.send(made.title, made.body)
        except ChannelError as exc:
            log.error("ops.owner_parlays.failed", error=str(exc)[:200])
            return
        finally:
            channel.close()
        log.info("ops.owner_parlays.sent", week=made.week[0].isoformat(), version=owner_parlays.VERSION)
    except Exception as exc:
        log.error("ops.owner_parlays.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _owner_parlays() -> None:
    """Weekly: the owner's own parlays, to him only (fbi.ops.owner_parlays)."""
    await asyncio.to_thread(_owner_parlays_now)


OWNER_STAKES_DAY, OWNER_STAKES_HOUR, OWNER_STAKES_MINUTE = "mon", 13, 10
"""IA-405: after the owner's parlays (13:05), on the same Monday."""


@_booked("owner_stakes_weekly")
def _owner_stakes_now() -> None:
    """IA-405, IA-722: the picks with their unit beside one fixed unit, to the owner's Telegram only
    (``fbi.ops.owner_stakes``). Reads; writes nothing but the run's row, which counts the settled picks. Never raises."""
    from fbi.notify.service import ChannelError, channel_from_env
    from fbi.ops import owner_stakes

    try:
        at = now()
        with _connect() as conn:
            lines = owner_stakes.load(conn, until=at.astimezone(owner_stakes.TZ).date())
        title, text, counted = owner_stakes.report(lines, at=at)
        job_book.count(counted)
        channel = channel_from_env()
        if channel is None:
            log.warning("ops.owner_stakes.no_channel", version=owner_stakes.VERSION)
            return
        try:
            channel.send(title, text)
        except ChannelError as exc:
            log.error("ops.owner_stakes.failed", error=str(exc)[:200])
            return
        finally:
            channel.close()
        log.info("ops.owner_stakes.sent", lines=counted, version=owner_stakes.VERSION)
    except Exception as exc:
        log.error("ops.owner_stakes.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _owner_stakes() -> None:
    """Weekly: the picks with their unit, to the owner only (fbi.ops.owner_stakes)."""
    await asyncio.to_thread(_owner_stakes_now)


CHANNEL_DAILY_HOURS, CHANNEL_DAILY_MINUTES = "8-11", "*/10"
"""BE-140: from 08:00 to noon in Bogotá (``fbi.notify.channel_daily``), every ten minutes until the day's message has left: the first pass sends it and
the others say it is already there; a channel that does not answer is tried again ten minutes later."""


@_booked("channel_daily")
def _channel_daily_now() -> None:
    """BE-140 (plan PM, PM-11-10): today's matches and yesterday's results to PrediGol's own Telegram channel, once a day and never with a price or a
    pick (``fbi.notify.channel_daily``). Reads ``core``; writes nothing but the run's row, which counts one when the message left. Never raises."""
    from fbi.notify import channel_daily
    from fbi.notify.service import ChannelError

    try:
        at = now()
        day = channel_daily.day_of(at)
        if not channel_daily.due(at):
            job_book.skip("fuera de su hora")
            return
        channel = channel_daily.channel_from_env()
        if channel is None:
            job_book.skip("sin canal")
            log.warning("ops.channel_daily.no_channel", version=channel_daily.VERSION)
            return
        try:
            with _connect() as conn:
                if channel_daily.sent(conn, day=day):
                    job_book.skip("ya enviado hoy")
                    return
                made = channel_daily.load(conn, day=day)
            channel.send(*channel_daily.compose(made))
        except ChannelError as exc:
            log.error("ops.channel_daily.failed", error=str(exc)[:200])
            return
        finally:
            channel.close()
        job_book.count(1)
        log.info("ops.channel_daily.sent", day=day.isoformat(), today=len(made.today), yesterday=len(made.yesterday), version=channel_daily.VERSION)
    except Exception as exc:
        log.error("ops.channel_daily.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _channel_daily() -> None:
    """Every morning: the day's message of the Telegram channel (fbi.notify.channel_daily)."""
    await asyncio.to_thread(_channel_daily_now)


EXA_CUT_MINUTES = 30
EXA_DAY_HOUR, EXA_DAY_MINUTE = 5, 20
"""IA-402: the day's report the morning after, at 00:20 in Bogotá (05:20 UTC), when the day's last kick-off has its row in the research
register - not at the daily backup (04:18) nor during the Monday restore test (06:00-06:41)."""


def _exa_send(title: str, text: str) -> bool:
    """IA-402: one message to the owner's Telegram chat; False (and a log line) when there is no channel or it fails."""
    from fbi.ai import exa_cuts
    from fbi.notify.service import ChannelError, channel_from_env

    channel = channel_from_env()
    if channel is None:
        log.warning("ai.exa_cuts.no_channel", version=exa_cuts.VERSION)
        return False
    try:
        channel.send(title, text)
    except ChannelError as exc:
        log.error("ai.exa_cuts.send_failed", error=str(exc)[:200])
        return False
    finally:
        channel.close()
    return True


@_booked("exa_cut_check")
def _exa_cut_check_now() -> None:
    """IA-402 (owner's decision of 16-dec-2026): when Exa's envelope closes the day's searches, the owner hears it once that day, with the
    matches of the day left without a search (``fbi.ai.exa_cuts``). The run's row counts one when it told him. Never raises."""
    from fbi.ai import exa_cuts
    from fbi.ai.calendar import DAY_TZ
    from fbi.ai.config import AiSettings

    try:
        at = now()
        with _connect() as conn:
            if exa_cuts.sent_today(conn, job=exa_cuts.CUT_JOB, day=at.astimezone(DAY_TZ).date()):
                job_book.skip("ya avisado hoy")
                return
            notice = exa_cuts.cut_notice(conn, at=at, settings=AiSettings.from_env())
        if notice is None:
            job_book.skip("sobre abierto")
            return
        if _exa_send("Exa: búsquedas cortadas", exa_cuts.text_cut(notice)):
            job_book.count(1)
            log.info("ai.exa_cuts.cut_sent", reason=notice.reason, waiting=len(notice.waiting), version=exa_cuts.VERSION)
    except Exception as exc:
        log.error("ai.exa_cuts.cut_failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _exa_cut_check() -> None:
    """Every half hour: did Exa's envelope close today's searches (fbi.ai.exa_cuts)."""
    await asyncio.to_thread(_exa_cut_check_now)


@_booked("exa_day_report")
def _exa_day_report_now() -> None:
    """IA-402: the closed Bogotá day's research, to the owner: researched, left without a search for money (which), the day's Exa spend and
    what the missing ones would have cost (``fbi.ai.exa_cuts``); IA-440: and the researched ones left without their search before kick-off
    (which). The run's row counts one when it was sent. Never raises."""
    from fbi.ai import exa_cuts

    try:
        at = now()
        with _connect() as conn:
            report = exa_cuts.day_report(conn, day=exa_cuts.yesterday(at), at=at)
            try:  # IA-485: the month's money and the day ahead; a failure of this reading never keeps the report from going
                from dataclasses import replace

                from fbi.ai.config import AiSettings

                report = replace(report, month=exa_cuts.month_view(conn, at=at, settings=AiSettings.from_env()))
            except Exception as exc:
                log.warning("ai.exa_cuts.month_failed", error=f"{type(exc).__name__}: {exc}"[:300])
        if _exa_send(exa_cuts.DAY_TITLE, exa_cuts.text_day(report)):
            job_book.count(1)
            log.info("ai.exa_cuts.day_sent", day=report.day.isoformat(), searched=report.searched, cut=len(report.cut),
                     refreshed=report.refreshed, no_refresh=len(report.no_refresh), version=exa_cuts.VERSION)
    except Exception as exc:
        log.error("ai.exa_cuts.day_failed", error=f"{type(exc).__name__}: {exc}"[:300])
    _competition_watch_now()


def _competition_watch_now() -> None:
    """IA-488 (Plan Maestro, first axis, 4.2): after the morning report, the competitions whose knowledge must be read again - an entry of
    the sheet past its date, a new season the rules do not cover, a league that plays soon with its zones unread, a table the provider now
    words otherwise than at its review (``fbi.ai.competition_watch``); since IA-494 also the seasons the provider opens, the rulebooks whose
    table is no longer the provider's and the readings with a date. A message only when there is something; read-only. Never raises."""
    from fbi.ai import competition_watch
    from fbi.competitions import card

    try:
        at = now()
        with psycopg.connect(settings.database.psycopg_url, connect_timeout=5, autocommit=True,
                             options="-c default_transaction_read_only=on -c statement_timeout=120000") as conn:
            items = competition_watch.watch_items(conn, at=at)
        if items is None:
            log.warning("ai.competition_watch.unread", version=card.VERSION)
            return
        if items and _exa_send("Competiciones por revisar", card.text_watch(items)):
            log.info("ai.competition_watch.sent", items=len(items), soon=sum(1 for w in items if w.next_days > 0), version=card.VERSION)
        elif not items:
            log.info("ai.competition_watch.none", version=card.VERSION)
    except Exception as exc:
        log.error("ai.competition_watch.failed", error=f"{type(exc).__name__}: {exc}"[:300])


async def _exa_day_report() -> None:
    """Daily: the day before's web research and its cuts, to the owner (fbi.ai.exa_cuts)."""
    await asyncio.to_thread(_exa_day_report_now)


OWN_LOOP_JOBS = frozenset({"fixtures_sync", "results_sync", "historical_backfill", "reference_refresh",
                           "catalogue_refresh", "final_prematch", "context_refresh", "context_due", "results_repair",
                           "odds_book_refresh", "live_match_capture", "lineup_watch", "period_stats"})
"""Jobs run on an event loop of their own, in a thread (fbi.core.deadline.run_in_own_loop): their blocking database
work - a season of 8,327 club friendlies, a page of 40,000 transfers - must not hold the loop the in-play odds capture
and the pre-match tick run on, which stay on the scheduler's loop.

The in-play follow (``live_match_capture``) runs here too since OPS-006. It writes core.fixtures with blocking psycopg,
and a row the fixtures sync held made it wait on the scheduler's loop: from 13 to 15 Nov 2026 the server's check
restarted the worker seven times, each time inside a fixtures sync, because the wait stopped the loop and the beat with
it; the 21 follows of more than two minutes all fell inside one. On its own loop a wait costs that follow its minute,
not the loop."""


def _deadline(job_id: str, job_type: str, fn: Any) -> Any:
    """The job wrapped with its deadline (fbi.core.deadline): it can never block its own next run for ever."""
    job = functools.partial(run_in_own_loop, fn) if job_type in OWN_LOOP_JOBS else fn
    return functools.partial(run_with_deadline, job_id, job, timeout_for(job_type).total_seconds())


def _connect() -> psycopg.Connection:
    """What every job reads and writes with. A job that reads a hundred thousand rows takes turns with the others while they arrive (BE-163)."""
    return psycopg.connect(settings.database.psycopg_url, connect_timeout=5, cursor_factory=InTurns)


def _writer(conn: psycopg.Connection) -> HeartbeatWriter:
    return HeartbeatWriter(
        conn, worker_id=default_worker_id(), tick_interval_s=TICK_MINUTES * 60, code_version=code_version()
    )


_owed: dict[str, datetime] = {}
"""The hour the run in progress of a job of ``made_up.JOBS`` was due at, or the one that waits to be made up (BE-158)."""


def _jobs() -> dict[str, Any]:
    """When each job runs next. A daily one that is running, or owed, says the hour it was due at, for the next worker in case this one never ends it."""
    if _scheduler is None:
        return {}
    plan = {j.id: _owed.get(j.id, j.next_run_time) for j in _scheduler.get_jobs()}
    return {job_id: (at.isoformat() if at else None) for job_id, at in plan.items()}


def _make_up(*, at: datetime) -> None:
    """BE-158: the daily jobs whose hour came while no worker was running (``fbi.ops.made_up``). Before ``HeartbeatWriter.started``, which writes this
    worker's own plan over the last one's. Never a reason not to start."""
    if _scheduler is None:
        return
    try:
        clocked = {j.id: timedelta(seconds=j.misfire_grace_time or 0) for j in _scheduler.get_jobs()}
        with _connect() as conn:
            last = latest_heartbeat(conn)
            waiting = [w for w in made_up.owed(last.jobs if last else {}, clocked, at=at) if not made_up.ran(conn, w)]
        for turn, what in enumerate(waiting):
            run_at = made_up.when(turn, at=at)
            _scheduler.modify_job(what.job_id, next_run_time=run_at)
            _owed[what.job_id] = what.due
            log.warning("worker.made_up", job=what.job_id, due=what.due.isoformat(), runs_at=run_at.isoformat())
    except Exception as exc:
        log.error("worker.make_up_failed", error=f"{type(exc).__name__}: {exc}"[:300])


def _lag_ms() -> int | None:
    """How late this tick started relative to its scheduled instant.

    For an interval trigger the current run was scheduled exactly one interval
    before the job's (already advanced) next run time.
    """
    if _scheduler is None:
        return None
    job = _scheduler.get_job("odds_capture")
    if job is None or job.next_run_time is None:
        return None
    scheduled = job.next_run_time - timedelta(minutes=TICK_MINUTES)
    return max(int((now() - scheduled).total_seconds() * 1000), 0)


async def _tick_with_heartbeat() -> None:
    """Run the tick and record that the worker is alive - whatever happened.

    A failed tick still beats: the process is alive, and "alive but failing"
    is a different diagnosis from "dead". The failure is re-raised so the
    scheduler logs it as well.
    """
    if _lock is not None:
        held = _lock.still_held()
        if held is False:
            # The database restarted and another worker took the lock first.
            log.error("worker.lock_lost", action="stopping; the other worker carries on")
            if _stop is not None:
                _stop.set()
            return
    lag = _lag_ms()
    started = time.monotonic()
    outcome: TickOutcome = "failed"
    try:
        outcome = await _tick()
    finally:
        duration = int((time.monotonic() - started) * 1000)
        try:
            with _connect() as conn:
                _writer(conn).beat(outcome=outcome, duration_ms=duration, lag_ms=lag, jobs=_jobs())
        except psycopg.Error as exc:
            log.error("heartbeat.write_failed", error=exc.__class__.__name__)


def _on_missed(event: JobEvent) -> None:
    """A run skipped because the process could not start it in time - most
    often a suspended laptop. Each one is a window that may be gone."""
    log.warning("job.missed", job=event.job_id)


def _on_error(event: JobEvent) -> None:
    log.error("job.failed", job=event.job_id)


def _on_begun(event: JobSubmissionEvent) -> None:
    """BE-158: a daily job's run starts; until it ends, the plan says the hour it was due at."""
    if event.job_id in made_up.JOBS and event.scheduled_run_times:
        _owed.setdefault(event.job_id, event.scheduled_run_times[0])


def _on_ended(event: JobEvent) -> None:
    _owed.pop(event.job_id, None)


def _on_submitted(event: JobEvent) -> None:
    """PM-13-05 (OPS-010): a job's run starts - its memory span opens (``fbi.ops.memwatch``; a no-op when it is off)."""
    memwatch.WATCH.begin(f"job:{event.job_id}", str(event.job_id))


def _on_done(event: JobEvent) -> None:
    """PM-13-05 (OPS-010): a job's run ended, well or not - one ``job.memory`` line with what it took."""
    mem = memwatch.WATCH.end(f"job:{event.job_id}")
    if mem is not None:
        log.info("job.memory", **mem)


async def main() -> None:
    global _scheduler, _lock, _stop, _main_loop
    configure_logging(settings.runtime.log_level)
    take_short_turns()
    # One worker per database, host or container: the second one leaves at once.
    _lock = WorkerLock.acquire(settings.database.psycopg_url)
    if _lock is None:
        with _connect() as conn:
            other = holder(conn)
        log.error("worker.already_running", held_by=other.application_name if other else None,
                  since=other.backend_start.isoformat() if other and other.backend_start else None,
                  action="not starting: stop the other worker first (scripts/dev-down worker, "
                         "or docker compose stop worker)")
        raise SystemExit(EXIT_ANOTHER_WORKER)
    # Holding the lock means no other worker is alive: runs a previous worker or a dead process left open are
    # closed now, and every five minutes after (fbi.ops.run_watchdog).
    global _worker_started_at
    _worker_started_at = now()
    with _connect() as conn:
        recovered = recover_runs(conn, at=now(), worker_started_at=_worker_started_at,
                                 worker_job_types=WORKER_JOB_TYPES, booted_at=boot_time())
    if recovered:
        log.warning("worker.recovered_runs", runs=[(r.run_id, r.job_type, r.status) for r in recovered])
    try:  # the AI layer's own records of work in progress, same rule: nothing opened before this worker still runs
        from fbi.ai.cycle import recover_interrupted

        with _connect() as conn:
            cycles, requests = recover_interrupted(conn, before=_worker_started_at or now(), at=now())
        if cycles or requests:
            log.warning("worker.recovered_ai", cycles=cycles, requests=requests)
    except Exception as exc:  # never a reason not to start
        log.error("worker.recover_ai_failed", error=f"{type(exc).__name__}: {exc}"[:300])
    try:  # PrediGol Intelligence's runs left open by a previous worker
        from fbi.intel.cycle import recover_interrupted as recover_intel

        with _connect() as conn:
            closed = recover_intel(conn, before=_worker_started_at or now())
        if closed:
            log.warning("worker.recovered_intel", runs=closed)
    except Exception as exc:  # never a reason not to start
        log.error("worker.recover_intel_failed", error=f"{type(exc).__name__}: {exc}"[:300])
    scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler = scheduler
    moment = now()

    # Periodic syncs are anchored on the ledger, not on process start: a worker
    # that was down for twelve hours catches up at once, and one restarted five
    # times in an hour does not spend five times the requests.
    with _connect() as conn:
        fixtures_next = next_run_after(last_success(conn, "fixtures_sync"), timedelta(hours=FIXTURES_SYNC_HOURS), moment)
        results_next = next_run_after(last_success(conn, "results_sync"), timedelta(hours=RESULTS_SYNC_HOURS), moment)
        backfill_next = next_run_after(last_success(conn, "historical_backfill"), timedelta(hours=BACKFILL_HOURS), moment)
        sweep_next = next_run_after(last_success(conn, "quality_sweep"), timedelta(hours=QUALITY_SWEEP_HOURS), moment)
        context_next = next_run_after(last_success(conn, "context_refresh"),
                                      timedelta(hours=CONTEXT_REFRESH_HOURS), moment)
        catalogue_next = next_run_after(last_success(conn, "catalogue_refresh"),
                                        timedelta(hours=CATALOGUE_REFRESH_HOURS), moment)
        elo_next = next_run_after(last_success(conn, "elo_refresh"), timedelta(hours=ELO_REFRESH_HOURS), moment)
        monitor_last = last_success(conn, "research_monitor")
        learn_last = _last_ai_cycle(conn, "learning")
        intel_nightly_last = _last_intel_run(conn, "nightly")
        intel_weekly_last = _last_intel_run(conn, "weekly")

    # A tick that could not start on time is still worth running late, and how late is
    # set by the capture tolerance - NOT by the interval. Tying it to the interval made
    # the grace shrink from 900s to 300s the moment the tick was tightened to 5 minutes
    # for the near-close window, so a database busy for longer than that dropped every
    # tick instead of running them late. A restore test on the live machine did exactly
    # that for five hours and twenty minutes, and the capture simply stopped.
    tick_grace = settings.odds.odds_window_tolerance * 60
    scheduler.add_job(_deadline("odds_capture", "odds_capture", _tick_with_heartbeat), "interval", minutes=TICK_MINUTES, id="odds_capture",
                      max_instances=1, coalesce=True, misfire_grace_time=tick_grace, next_run_time=moment)
    # Live capture comes before everything else in priority, so it gets its own
    # job rather than a slice of the odds tick: a long pre-match capture must
    # never be the reason an in-play price was missed, and an in-play price
    # missed is gone - /odds/live has no history to come back for.
    scheduler.add_job(_deadline("live_odds", "live_odds_capture", _live_tick), "interval", seconds=LIVE_TICK_SECONDS, id="live_odds",
                      max_instances=1, coalesce=True,
                      misfire_grace_time=LIVE_TICK_SECONDS, next_run_time=moment)
    scheduler.add_job(_deadline("live_match", "live_match_capture", _live_match_tick), "interval", seconds=LIVE_WAKE_SECONDS, id="live_match",
                      max_instances=1, coalesce=True, misfire_grace_time=LIVE_MATCH_SECONDS,
                      next_run_time=moment + timedelta(seconds=20))
    scheduler.add_job(_deadline("fixtures_sync", "fixtures_sync", _daily_fixtures_sync), "interval", hours=FIXTURES_SYNC_HOURS, id="fixtures_sync",
                      max_instances=1, coalesce=True, misfire_grace_time=3600, next_run_time=fixtures_next)
    scheduler.add_job(_deadline("results_sync", "results_sync", _results_sync), "interval", hours=RESULTS_SYNC_HOURS, id="results_sync",
                      max_instances=1, coalesce=True, misfire_grace_time=3600, next_run_time=results_next)
    # History waits a few minutes after start so the catch-up syncs go first.
    scheduler.add_job(_deadline("historical_backfill", "historical_backfill", _historical_backfill), "interval", hours=BACKFILL_HOURS, id="historical_backfill",
                      max_instances=1, coalesce=True, misfire_grace_time=3600,
                      next_run_time=max(backfill_next, moment + timedelta(minutes=5)))
    # Database only: forecasts for new fixtures or new results, shadow picks for
    # new prices, settlement for new results. First run shortly after start.
    scheduler.add_job(_pipeline, "interval", minutes=PIPELINE_MINUTES, id="pick_pipeline", max_instances=1,
                      coalesce=True, misfire_grace_time=PIPELINE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=2))
    scheduler.add_job(_notify, "interval", minutes=NOTIFY_MINUTES, id="notifier", max_instances=1, coalesce=True,
                      misfire_grace_time=NOTIFY_MINUTES * 60, next_run_time=moment + timedelta(minutes=3))
    scheduler.add_job(_quality_sweep, "interval", hours=QUALITY_SWEEP_HOURS, id="quality_sweep",
                      max_instances=1, coalesce=True, misfire_grace_time=3600,
                      next_run_time=max(sweep_next, moment + timedelta(minutes=10)))
    scheduler.add_job(_deadline("context_refresh", "context_refresh", _context_refresh), "interval", hours=CONTEXT_REFRESH_HOURS, id="context_refresh",
                      max_instances=1, coalesce=True, misfire_grace_time=3600,
                      next_run_time=max(context_next, moment + timedelta(minutes=15)))
    scheduler.add_job(_deadline("context_due", "context_due", _context_due), "interval", minutes=CONTEXT_DUE_MINUTES, id="context_due",
                      max_instances=1, coalesce=True, misfire_grace_time=CONTEXT_DUE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=6))
    scheduler.add_job(_deadline("results_repair", "results_repair", _results_repair), "interval", minutes=RESULTS_REPAIR_MINUTES, id="results_repair",
                      max_instances=1, coalesce=True, misfire_grace_time=RESULTS_REPAIR_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=4))
    scheduler.add_job(_deadline("final_prematch", "final_prematch", _final_prematch), "interval", minutes=FINAL_PREMATCH_MINUTES, id="final_prematch",
                      max_instances=1, coalesce=True, misfire_grace_time=FINAL_PREMATCH_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=7))
    scheduler.add_job(_deadline("reference_refresh", "reference_refresh", _reference_refresh), "interval", minutes=REFERENCE_MINUTES, id="reference_refresh",
                      max_instances=1, coalesce=True, misfire_grace_time=REFERENCE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=14))
    scheduler.add_job(_deadline("catalogue_refresh", "catalogue_refresh", _catalogue_refresh), "interval", hours=CATALOGUE_REFRESH_HOURS, id="catalogue_refresh",
                      max_instances=1, coalesce=True, misfire_grace_time=3600,
                      next_run_time=max(catalogue_next, moment + timedelta(minutes=8)))
    scheduler.add_job(_elo_refresh, "interval", hours=ELO_REFRESH_HOURS, id="elo_refresh",
                      max_instances=1, coalesce=True, misfire_grace_time=3600,
                      next_run_time=max(elo_next, moment + timedelta(minutes=12)))
    if QUOTES_ENABLED:
        scheduler.add_job(_deadline("odds_quotes_extract", "odds_quotes_extract", _quotes_extract), "interval",
                          minutes=QUOTES_MINUTES, id="odds_quotes_extract", max_instances=1, coalesce=True,
                          misfire_grace_time=QUOTES_MINUTES * 60, next_run_time=moment + timedelta(minutes=13))
    else:
        log.warning("worker.quotes_extract_off", hint="FBI_QUOTES_EXTRACT=0: the price clock is not structuring RAW /odds")
    # The lanes of the daily budget (plan PM, PM-04-01): each job's lane is the table of fbi.providers.lanes, by its job_type; the
    # guard is built with the first client (build_client) and logs quota.lanes then. Off: the behaviour before the lanes.
    if settings.provider_plan.lanes_mode == "off":
        log.info("worker.quota_lanes_off", hint="FBI_APIFOOTBALL_LANES off: no lane ceiling is measured or applied")
    else:
        log.info("worker.quota_lanes", mode=settings.provider_plan.lanes_mode)
    if settings.odds.book_enabled:
        # After the price clock's first pass: the book reads the answers the extractor has read.
        scheduler.add_job(_deadline("odds_book_build", "odds_book_build", _odds_book), "interval",
                          minutes=BOOK_MINUTES, id="odds_book_build", max_instances=1, coalesce=True,
                          misfire_grace_time=BOOK_MINUTES * 60, next_run_time=moment + timedelta(minutes=15))
    else:
        log.info("worker.odds_book_off", hint="FBI_ODDS_BOOK off: the current-price book (market.book_current) is not built")
    if settings.odds.book_refresh_enabled:
        # After the book's first pass; on a loop of its own (OWN_LOOP_JOBS) so its provider calls never hold the live jobs.
        scheduler.add_job(_deadline("odds_book_refresh", "odds_book_refresh", _odds_book_refresh), "interval",
                          minutes=BOOK_REFRESH_MINUTES, id="odds_book_refresh", max_instances=1, coalesce=True,
                          misfire_grace_time=BOOK_REFRESH_MINUTES * 60, next_run_time=moment + timedelta(minutes=16))
    elif settings.odds.odds_book_refresh.strip().lower() in {"1", "on", "true", "yes"}:
        log.warning("worker.odds_book_refresh_needs_book",
                    hint="FBI_ODDS_BOOK_REFRESH is on but FBI_ODDS_BOOK is off: no refresh is asked without a book to build")
    else:
        log.info("worker.odds_book_refresh_off", hint="FBI_ODDS_BOOK_REFRESH off: the book is refreshed at the model windows only")
    from fbi.ingestion.lineup_watch import watch_settings

    lineup_watch = watch_settings()
    if lineup_watch.enabled:
        # In shadow only (IA-069): arrivals of the next 90 minutes' line-ups, on a loop of its own (OWN_LOOP_JOBS).
        scheduler.add_job(_deadline("lineup_watch", "lineup_watch", _lineup_watch), "interval",
                          minutes=lineup_watch.every_minutes, id="lineup_watch", max_instances=1, coalesce=True,
                          misfire_grace_time=lineup_watch.every_minutes * 60, next_run_time=moment + timedelta(minutes=4))
    else:
        log.info("worker.lineup_watch_off", hint="FBI_LINEUP_WATCH off: line-up arrivals come from the detail writers only")
    if STRUCTURE_ENABLED:
        # The first pass waits for the quotes clock's, and a person's historical build (python -m scripts.competition_stages)
        # may have gone first: whatever it built is left as it is.
        scheduler.add_job(_deadline("competition_structure", "competition_structure", _competition_structure), "interval",
                          minutes=STRUCTURE_MINUTES, id="competition_structure", max_instances=1, coalesce=True,
                          misfire_grace_time=STRUCTURE_MINUTES * 60, next_run_time=moment + timedelta(minutes=17))
        scheduler.add_job(_deadline("competition_structure_sweep", "competition_structure", _competition_structure_sweep),
                          "cron", hour=STRUCTURE_SWEEP_HOUR, minute=STRUCTURE_SWEEP_MINUTE, timezone="UTC",
                          id="competition_structure_sweep", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    else:
        log.warning("worker.competition_structure_off",
                    hint="FBI_COMPETITION_STRUCTURE=0: stages and ties are not being refreshed")
    if REFEREE_ENABLED:
        scheduler.add_job(_deadline("referee_identity", "referee_identity", _referee_identity), "interval",
                          minutes=REFEREE_MINUTES, id="referee_identity", max_instances=1, coalesce=True,
                          misfire_grace_time=REFEREE_MINUTES * 60, next_run_time=moment + timedelta(minutes=19))
        scheduler.add_job(_deadline("referee_identity_sweep", "referee_identity", _referee_identity_sweep),
                          "cron", hour=REFEREE_SWEEP_HOUR, minute=REFEREE_SWEEP_MINUTE, timezone="UTC",
                          id="referee_identity_sweep", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    else:
        log.warning("worker.referee_identity_off",
                    hint="FBI_REFEREE_IDENTITY=0: the referees of the matches are not being identified")
    if PLAYER_HISTORY_ENABLED:
        scheduler.add_job(_deadline("player_history", "player_history", _player_history), "interval",
                          minutes=PLAYER_HISTORY_MINUTES, id="player_history", max_instances=1, coalesce=True,
                          misfire_grace_time=PLAYER_HISTORY_MINUTES * 60, next_run_time=moment + timedelta(minutes=23))
        scheduler.add_job(_deadline("player_history_sweep", "player_history", _player_history_sweep),
                          "cron", hour=PLAYER_HISTORY_SWEEP_HOUR, minute=PLAYER_HISTORY_SWEEP_MINUTE, timezone="UTC",
                          id="player_history_sweep", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    else:
        log.warning("worker.player_history_off",
                    hint="FBI_PLAYER_HISTORY=0: the clubs and caps of the players are not being rebuilt")
    if KNOWLEDGE_ENABLED:
        scheduler.add_job(_deadline("match_knowledge", "match_knowledge", _match_knowledge), "interval",
                          minutes=KNOWLEDGE_MINUTES, id="match_knowledge", max_instances=1, coalesce=True,
                          misfire_grace_time=KNOWLEDGE_MINUTES * 60, next_run_time=moment + timedelta(minutes=29))
        scheduler.add_job(_deadline("match_knowledge_sweep", "match_knowledge", _match_knowledge_sweep),
                          "cron", hour=KNOWLEDGE_SWEEP_HOUR, minute=KNOWLEDGE_SWEEP_MINUTE, timezone="UTC",
                          id="match_knowledge_sweep", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    else:
        log.warning("worker.match_knowledge_off",
                    hint="FBI_MATCH_KNOWLEDGE=0: the finished matches are not being put together (Match Knowledge)")
    from fbi.competitions.scenario_store import EVERY_MINUTES as SCENARIOS_MINUTES
    from fbi.competitions.scenario_store import mode as scenarios_mode

    if scenarios_mode() == "shadow":
        scheduler.add_job(_deadline("scenarios_shadow", "scenarios_shadow", _scenarios_shadow), "interval",
                          minutes=SCENARIOS_MINUTES, id="scenarios_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=SCENARIOS_MINUTES * 60, next_run_time=moment + timedelta(minutes=41))
    else:
        log.info("worker.scenarios_off", hint="FBI_SCENARIOS unset or off: the scenarios engine (IA-082) writes nothing")
    if FAMILY_ENABLED:
        scheduler.add_job(_deadline("family_forecasts", "family_forecasts", _family_forecasts), "interval",
                          minutes=FAMILY_MINUTES, id="family_forecasts", max_instances=1, coalesce=True,
                          misfire_grace_time=FAMILY_MINUTES * 60, next_run_time=moment + timedelta(minutes=37))
    else:
        log.warning("worker.family_forecasts_off",
                    hint="FBI_FAMILY_FORECASTS=0: the goals of each half, the corners and the cards are not being forecast")
    from fbi.familylevel import match_job

    if match_job.mode() != "off":
        scheduler.add_job(_deadline("family_match", "family_match", _family_match), "interval", minutes=match_job.EVERY_MINUTES, id="family_match",
                          max_instances=1, coalesce=True, misfire_grace_time=match_job.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=5))
    else:
        log.info("worker.family_match_off", hint="FBI_FAMILY_MATCH off: no count is stated with its match (IA-578, IA-582)")
    from fbi.picks.ideas import job as ideas_job

    if ideas_job.mode() != "off":
        scheduler.add_job(_deadline("pick_ideas", "pick_ideas", _pick_ideas), "interval", minutes=ideas_job.EVERY_MINUTES, id="pick_ideas",
                          max_instances=1, coalesce=True, misfire_grace_time=ideas_job.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=8))
    else:
        log.info("worker.pick_ideas_off", hint="FBI_PICK_IDEAS off: no pick is born from the reading of its match (IA-635)")
    from fbi.chronicle import seal_job

    if seal_job.mode() != "off":
        scheduler.add_job(_deadline("match_seal", "match_seal", _match_seal), "interval", minutes=seal_job.EVERY_MINUTES, id="match_seal",
                          max_instances=1, coalesce=True, misfire_grace_time=seal_job.EVERY_MINUTES * 60, next_run_time=moment + timedelta(seconds=45))
    else:
        log.warning("worker.match_seal_off", hint="FBI_MATCH_SEAL off: what the page of a match says before it is not being sealed (IA-668)")
    from fbi.chronicle import account_job

    if account_job.mode() != "off":
        scheduler.add_job(_deadline("match_account", "match_account", _match_account), "interval", minutes=account_job.EVERY_MINUTES, id="match_account",
                          max_instances=1, coalesce=True, misfire_grace_time=account_job.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=3))
    else:
        log.warning("worker.match_account_off", hint="FBI_MATCH_ACCOUNT off: nobody sets what happened in a match beside what was expected (IA-672)")
    from fbi.chronicle import club_sheet_job

    if club_sheet_job.mode() != "off":
        scheduler.add_job(_deadline("club_sheets", "club_sheets", _club_sheets), "cron", hour=club_sheet_job.HOUR, minute=club_sheet_job.MINUTE, timezone="UTC", id="club_sheets",
                          max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    else:
        log.warning("worker.club_sheets_off", hint="FBI_CLUB_SHEETS off: the memory of the clubs is not being made again (IA-673)")
    from fbi.chronicle import learning_job

    if learning_job.mode() != "off":
        scheduler.add_job(_deadline("learning_report", "learning_report", _learning_report), "cron", day_of_week="mon", hour=learning_job.HOUR, minute=learning_job.MINUTE, timezone="UTC",
                          id="learning_report", max_instances=1, coalesce=True, misfire_grace_time=12 * 3600)
    else:
        log.warning("worker.learning_report_off", hint="FBI_LEARNING_REPORT off: nobody tells the owner on Mondays what the accounts left to learn (IA-674)")
    from fbi.ingestion import prediction_markets as pm_job

    if pm_job.mode() != "off":
        scheduler.add_job(_deadline("prediction_markets", "prediction_markets", _prediction_markets), "cron", hour=pm_job.HOUR, minute=pm_job.MINUTE,
                          timezone="UTC", id="prediction_markets", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
        if (moment.hour, moment.minute) >= (pm_job.HOUR, pm_job.MINUTE):
            # today's was missed while the worker was down, or was made: the pass itself knows
            scheduler.add_job(_deadline("prediction_markets", "prediction_markets", _prediction_markets), "date", run_date=moment + timedelta(minutes=9),
                              id="prediction_markets_catch_up", max_instances=1, misfire_grace_time=3600)
    else:
        log.info("worker.prediction_markets_off", hint="FBI_PREDICTION_MARKETS off: no prediction market is read (IA-591)")
    from fbi.ingestion import exchanges as ex_job

    if ex_job.mode() != "off":
        scheduler.add_job(_deadline("exchange_prices", "exchange_prices", _exchange_prices), "interval", minutes=ex_job.EVERY_MINUTES, id="exchange_prices",
                          max_instances=1, coalesce=True, misfire_grace_time=ex_job.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=4))
    else:
        log.info("worker.exchange_prices_off", hint="FBI_EXCHANGES off: Kalshi, Polymarket and Smarkets are not read (IA-603)")
    scheduler.add_job(_outcome_cal_fit, "cron", hour=OUTCOME_CAL_HOUR, minute=OUTCOME_CAL_MINUTE, timezone="UTC", id="outcome_cal_fit",
                      max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    from fbi.ops.synthetic import EVERY_MINUTES as SYNTHETIC_MINUTES
    from fbi.ops.synthetic import config_from_env as synthetic_config

    if synthetic_config() is not None:
        scheduler.add_job(_deadline("synthetic_journey", "synthetic_journey", _synthetic), "interval",
                          minutes=SYNTHETIC_MINUTES, id="synthetic_journey", max_instances=1, coalesce=True,
                          misfire_grace_time=SYNTHETIC_MINUTES * 60, next_run_time=moment + timedelta(minutes=4))
    else:
        log.info("worker.synthetic_journey_off",
                 hint="FBI_SYNTHETIC_BASE_URL, FBI_SYNTHETIC_EMAIL and its password unset: no synthetic journey")
    from fbi.api.services.reading import narrative_mode

    if narrative_mode() != "off":
        scheduler.add_job(_deadline("user_narrative", "user_narrative", _user_narrative), "interval",
                          minutes=USER_NARRATIVE_MINUTES, id="user_narrative", max_instances=1, coalesce=True,
                          misfire_grace_time=USER_NARRATIVE_MINUTES * 60, next_run_time=moment + timedelta(minutes=6))
    else:
        log.info("worker.user_narrative_off",
                 hint="FBI_USER_NARRATIVE unset or off: the readers keep the structured reading, nothing is spent")
    from fbi.lifecycle import store as lifecycle

    if lifecycle.mode() == "shadow":
        scheduler.add_job(_deadline("lifecycle_shadow", "lifecycle_shadow", _lifecycle_shadow), "interval",
                          minutes=lifecycle.EVERY, id="lifecycle_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=lifecycle.EVERY * 60, next_run_time=moment + timedelta(minutes=23))
    else:
        log.info("worker.lifecycle_shadow_off", hint="FBI_SELECTION_LIFECYCLE is not shadow: the cycle of states is not being written")
    from fbi.shadowjobs import decision_v2 as dv2

    if dv2.mode() == "shadow":
        scheduler.add_job(_deadline("decision_v2_shadow", "decision_v2_shadow", _decision_v2_shadow), "interval",
                          minutes=dv2.every_minutes(), id="decision_v2_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=dv2.every_minutes() * 60, next_run_time=moment + timedelta(minutes=3))
    else:
        log.info("worker.decision_v2_shadow_off", hint="FBI_DECISION_V2 is not shadow: decision-v2 keeps no decision (IA-093)")
    from fbi.shadowjobs import selection_settle as ss

    if ss.settle_mode() == "shadow":
        scheduler.add_job(_deadline("selection_settle_shadow", "selection_settle_shadow", _selection_settle_shadow), "interval",
                          minutes=15, id="selection_settle_shadow", max_instances=1, coalesce=True, misfire_grace_time=15 * 60,
                          next_run_time=moment + timedelta(minutes=8))
    else:
        log.info("worker.selection_settle_shadow_off",
                 hint="FBI_SELECTION_SETTLE is not shadow: the loose selections of the shadow are not settled (IA-109)")
    if ss.parlay_mode() == "shadow":
        scheduler.add_job(_deadline("parlay_v6_shadow", "parlay_v6_shadow", _parlay_v6_shadow), "interval",
                          minutes=15, id="parlay_v6_shadow", max_instances=1, coalesce=True, misfire_grace_time=15 * 60,
                          next_run_time=moment + timedelta(minutes=9))
    else:
        log.info("worker.parlay_v6_shadow_off", hint="FBI_PARLAY_V6 is not shadow: parlay-v6 is not built (IA-110)")
    from fbi.shadowjobs import lineup_estimate as les

    if les.mode() == "shadow":
        scheduler.add_job(_deadline("lineup_estimate_shadow", "lineup_estimate_shadow", _lineup_estimate_shadow), "interval",
                          minutes=les.every_minutes(), id="lineup_estimate_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=les.every_minutes() * 60, next_run_time=moment + timedelta(minutes=4))
    else:
        log.info("worker.lineup_estimate_shadow_off", hint="FBI_LINEUP_ESTIMATE is not shadow: no estimated starters are kept (IA-094)")
    from fbi.shadowjobs import ladder_shadow as lad

    if lad.mode() == "shadow":
        scheduler.add_job(_deadline("ladder_shadow", "ladder_shadow", _ladder_shadow), "interval",
                          minutes=lad.every_minutes(), id="ladder_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=lad.every_minutes() * 60, next_run_time=moment + timedelta(minutes=6))
    else:
        log.info("worker.ladder_shadow_off", hint="FBI_LADDER_SHADOW is not shadow: the coherent ladder is not kept beside the stored figures (IA-220)")
    from fbi.ai import context_facts_job as cfj

    if cfj.any_on():
        scheduler.add_job(_deadline("context_facts", "context_facts", _context_facts), "cron", hour=cfj.HOURS, minute=cfj.MINUTE, timezone="UTC",
                          id="context_facts", max_instances=1, coalesce=True, misfire_grace_time=3600)
    else:
        log.info("worker.context_facts_off",
                 hint="FBI_STAKES_FACTS, FBI_CALENDAR_FACTS and FBI_PEOPLE_FACTS are off: no calculated context fact is kept (IA-228)")
    from fbi.shadowjobs import player_forecast as pfs

    if pfs.mode() == "shadow":
        scheduler.add_job(_deadline("player_forecast_shadow", "player_forecast_shadow", _player_forecast_shadow), "interval",
                          minutes=pfs.every_minutes(), id="player_forecast_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=pfs.every_minutes() * 60, next_run_time=moment + timedelta(minutes=6))
    else:
        log.info("worker.player_forecast_shadow_off", hint="FBI_PLAYER_ENGINE_V2 is not shadow: no player forecasts are kept (IA-129)")
    from fbi.stats import job as stats_job

    if stats_job.mode() == "on":
        scheduler.add_job(_deadline("stats_documents", "stats_documents", _stats_documents), "cron", hour=stats_job.HOUR,
                          minute=stats_job.MINUTE, timezone="UTC", id="stats_documents", max_instances=1, coalesce=True,
                          misfire_grace_time=3 * 3600)
        if _stats_pass_needed():
            scheduler.add_job(_deadline("stats_documents", "stats_documents", _stats_documents), "date",
                              run_date=moment + timedelta(minutes=12), id="stats_documents_catch_up", max_instances=1)
        else:
            log.info("worker.stats_documents_catch_up_skipped", hint=f"a full pass ended in the last {STATS_CATCH_UP_HOURS} hours")
        from fbi.stats import recalc as stats_recalc

        if stats_recalc.on():
            scheduler.add_job(_deadline("stats_recalc", "stats_recalc", _stats_recalc), "cron",
                              minute=",".join(str(m) for m in stats_recalc.MINUTES), timezone="UTC", id="stats_recalc", max_instances=1,
                              coalesce=True, misfire_grace_time=10 * 60, start_date=moment + timedelta(minutes=stats_recalc.AFTER_START))
        else:
            log.info("worker.stats_recalc_off", hint="FBI_STATS_RECALC is not on: the statistics documents move once a night (BE-128)")
    else:
        log.info("worker.stats_documents_off", hint="FBI_STATS_AGG is not on: no statistics documents are computed (plan EA)")
    from fbi.images import mirror as image_mirror

    if image_mirror.on() and image_mirror.folder() is not None:
        # SEG-039: five minutes after a start, which comes with every release, it goes on from the last image.
        scheduler.add_job(_deadline("image_mirror", "image_mirror", _image_mirror), "interval", minutes=image_mirror.EVERY_MINUTES, id="image_mirror", max_instances=1,
                          coalesce=True, misfire_grace_time=image_mirror.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=5))
    else:
        log.info("worker.image_mirror_off", hint="FBI_IMAGE_MIRROR is not on: no image of the site is brought (what is on the disk is still given out)")
    from fbi.coverage import job as cov_job

    if cov_job.mode() == "on":
        # PM-02-03 (BE-056): only the start; the pass runs in a process of its own (scripts.availability_refresh).
        scheduler.add_job(_deadline("availability_refresh", "availability_refresh", _availability_refresh), "cron",
                          hour=cov_job.HOUR, minute=cov_job.MINUTE, timezone="UTC", id="availability_refresh", max_instances=1,
                          coalesce=True, misfire_grace_time=30 * 60)
        for hour, minute in cov_job.RETRY_TIMES:
            scheduler.add_job(_deadline("availability_refresh", "availability_refresh", _availability_refresh_retry), "cron",
                              hour=hour, minute=minute, timezone="UTC", id=f"availability_refresh_retry_{hour:02d}{minute:02d}",
                              max_instances=1, coalesce=True, misfire_grace_time=30 * 60)
        from fbi.coverage import shadow as cov_shadow

        if cov_shadow.mode() == "on":
            # PM-02-06 (BE-094): the shadow comparison in a process of its own, after the pass and at its own attempts.
            scheduler.add_job(_deadline("availability_shadow", "availability_shadow", _availability_shadow), "cron",
                              hour=cov_shadow.HOUR, minute=cov_shadow.MINUTE, timezone="UTC", id="availability_shadow", max_instances=1,
                              coalesce=True, misfire_grace_time=30 * 60)
            for hour, minute in cov_shadow.RETRY_TIMES:
                scheduler.add_job(_deadline("availability_shadow", "availability_shadow", _availability_shadow_retry), "cron",
                                  hour=hour, minute=minute, timezone="UTC", id=f"availability_shadow_retry_{hour:02d}{minute:02d}",
                                  max_instances=1, coalesce=True, misfire_grace_time=30 * 60)
    else:
        log.info("worker.availability_refresh_off", hint="FBI_AVAILABILITY_REFRESH is off: the availability matrix is not recalculated")
    from fbi.ingestion import period_stats as period_job

    if period_job.mode() == "on":
        # PM-05-01 (BE-098): twice an hour, off the :00/:30 of the other passes; never inside the copies' window (it checks itself).
        scheduler.add_job(_deadline("period_stats", "period_stats", _period_stats), "cron", minute="17,47", timezone="UTC",
                          id="period_stats", max_instances=1, coalesce=True, misfire_grace_time=20 * 60)
    else:
        log.info("worker.period_stats_off", hint="FBI_STATS_BY_PERIOD is off: the statistics by half are not asked for")
    if period_job.fill_mode() == "on":
        # PM-05-02 (BE-098, OPS-027): the night's fill starts at 22:30 UTC in a process of its own. A deploy restarts the worker (and the
        # process with it) several times a day, so the pass is picked up again at 10 past each hour until 02:10 and four minutes after
        # each start of the worker inside the window: a start while the pass runs does nothing, and the night's caps (5,000 requests, the
        # lane, the budget) are the process's, however many starts there are.
        scheduler.add_job(_deadline("period_backfill", "period_backfill", _period_backfill), "cron", hour=22, minute=30,
                          timezone="UTC", id="period_backfill_2230", max_instances=1, coalesce=True, misfire_grace_time=20 * 60)
        for hour in (23, 0, 1, 2):
            scheduler.add_job(_deadline("period_backfill", "period_backfill", _period_backfill_retry), "cron", hour=hour, minute=10,
                              timezone="UTC", id=f"period_backfill_{hour:02d}10", max_instances=1, coalesce=True,
                              misfire_grace_time=20 * 60)
        if period_job.fill_window_open(moment + timedelta(minutes=4)):
            scheduler.add_job(_deadline("period_backfill", "period_backfill", _period_backfill_retry), "date",
                              run_date=moment + timedelta(minutes=4), id="period_backfill_resume", max_instances=1)
    else:
        log.info("worker.period_backfill_off", hint="FBI_STATS_BY_PERIOD_FILL is off: the fill of the statistics by half does not run")
    from fbi.shadowjobs import eval_cycle as ec

    if ec.mode() == "shadow":
        scheduler.add_job(_deadline("eval_cycle_shadow", "eval_cycle_shadow", _eval_cycle_shadow), "interval",
                          minutes=ec.every_minutes(), id="eval_cycle_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=ec.every_minutes() * 60, next_run_time=moment + timedelta(minutes=5))
        scheduler.add_job(_deadline("eval_cycle_e3", "eval_cycle_e3", _eval_cycle_e3), "interval",
                          seconds=ec.e3_every_seconds(), id="eval_cycle_e3", max_instances=1, coalesce=True,
                          misfire_grace_time=ec.e3_every_seconds(), next_run_time=moment + timedelta(minutes=2))
    else:
        log.info("worker.eval_cycle_off", hint="FBI_EVAL_CYCLE is not shadow: no evaluation E1-E4 is kept (IA-105)")
    from fbi.shadowjobs import selection_eval as sev

    if sev.mode() == "shadow":
        scheduler.add_job(_deadline("selection_eval_shadow", "selection_eval_shadow", _selection_eval_shadow), "interval",
                          minutes=sev.every_minutes(), id="selection_eval_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=sev.every_minutes() * 60, next_run_time=moment + timedelta(minutes=37))
    else:
        log.info("worker.selection_eval_shadow_off", hint="FBI_SELECTION_EVAL is not shadow: no evaluation after the match is kept (IA-112)")
    from fbi.shadowjobs import council_reduced as crd

    if crd.mode() == "shadow":
        scheduler.add_job(_deadline("council_reduced_shadow", "council_reduced_shadow", _council_reduced_shadow), "interval",
                          minutes=crd.every_minutes(), id="council_reduced_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=crd.every_minutes() * 60, next_run_time=moment + timedelta(minutes=23))
    else:
        log.info("worker.council_reduced_shadow_off", hint="FBI_COUNCIL_REDUCED is not shadow: no reduced Council is kept (IA-124)")
    from fbi.shadowjobs import source_credibility as scr

    if scr.mode() == "shadow":
        scheduler.add_job(_deadline("source_credibility_shadow", "source_credibility_shadow", _source_credibility_shadow), "interval",
                          hours=scr.every_hours(), id="source_credibility_shadow", max_instances=1, coalesce=True,
                          misfire_grace_time=scr.every_hours() * 3600, next_run_time=moment + timedelta(minutes=53))
    else:
        log.info("worker.source_credibility_shadow_off", hint="FBI_SOURCE_CREDIBILITY is not shadow: no credibility by type is kept (IA-126)")
    from fbi.news import signals

    if signals.mode() == "shadow":
        # IA-085: the feeds of the directory in shadow; a thread of its own (asyncio.to_thread) so its requests never hold the live jobs.
        scheduler.add_job(_deadline("signals_ingest", "signals_ingest", _signals_ingest), "interval",
                          minutes=signals.EVERY_MINUTES, id="signals_ingest", max_instances=1, coalesce=True,
                          misfire_grace_time=signals.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=27))
    else:
        log.info("worker.signals_off", hint="FBI_SIGNALS is not shadow: no feed of the directory is read")
    from fbi.chronicle import v4_job

    if v4_job.mode() == "shadow":
        # IA-103/IA-104: the content plan and the single chronicle in shadow, at most US$ 1 a day; nothing reaches a reader.
        scheduler.add_job(_deadline("chronicle_v4", "chronicle_v4", _chronicle_v4), "interval", minutes=v4_job.every_minutes(),
                          id="chronicle_v4", max_instances=1, coalesce=True, misfire_grace_time=v4_job.every_minutes() * 60,
                          next_run_time=moment + timedelta(minutes=21))
    else:
        log.info("worker.chronicle_v4_off", hint="FBI_CHRONICLE_V4 is not shadow: no content plan and no single chronicle are written")
    from fbi.chronicle import analysis_job

    if analysis_job.mode() == "shadow":
        # IA-249: the full analysis of the matches of level A or B, at most US$ 4 a week; nothing reaches a reader.
        scheduler.add_job(_deadline("analysis_v1", "analysis_v1", _analysis_v1), "interval", minutes=analysis_job.every_minutes(),
                          id="analysis_v1", max_instances=1, coalesce=True, misfire_grace_time=analysis_job.every_minutes() * 60,
                          next_run_time=moment + timedelta(minutes=27))
    else:
        log.info("worker.analysis_v1_off", hint="FBI_ANALYSIS_V1 is not shadow: no full analysis is written")
    from fbi.ai import eve_research

    if eve_research.mode() == "on":
        # IA-265: the eve press search of priority group 1 (owner's decision of 3 Dec 2026); inside Exa's envelope.
        scheduler.add_job(_deadline("eve_research", "eve_research", _eve_research), "interval", minutes=eve_research.EVERY_MINUTES,
                          id="eve_research", max_instances=1, coalesce=True, misfire_grace_time=eve_research.EVERY_MINUTES * 60,
                          next_run_time=moment + timedelta(minutes=13))
    else:
        log.info("worker.eve_research_off", hint="FBI_AI_EVE_RESEARCH is not on: the press is read only on the match's day")
    from fbi.ai import last_news

    if last_news.mode() == "on":
        # IA-608: one search more about two hours before the kick-off of the matches of level A; inside Exa's envelope.
        scheduler.add_job(_deadline("last_news", "last_news", _last_news), "interval", minutes=last_news.EVERY_MINUTES, id="last_news", max_instances=1,
                          coalesce=True, misfire_grace_time=last_news.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=7))
    else:
        log.info("worker.last_news_off", hint="FBI_AI_LAST_NEWS is not on: the last search of a match is the one of its second pass")
    from fbi.chronicle import pick_explanation_job

    if pick_explanation_job.mode() == "shadow":
        # IA-254: the explanation of each pick of a parlay or qualified, kept once before kick-off; no model, no cost; nothing reaches a reader.
        scheduler.add_job(_deadline("pick_explanations", "pick_explanations", _pick_explanations), "interval",
                          minutes=pick_explanation_job.every_minutes(), id="pick_explanations", max_instances=1, coalesce=True,
                          misfire_grace_time=pick_explanation_job.every_minutes() * 60, next_run_time=moment + timedelta(minutes=9))
    else:
        log.info("worker.pick_explanations_off", hint="FBI_PICK_EXPLANATIONS is not shadow: no pick explanation is kept")
    from fbi.chronicle import parlay_explanation_job

    if parlay_explanation_job.mode() == "shadow":
        # IA-259: the explanation of each READY parlay, kept once before its first match; no model, no cost; nothing reaches a reader.
        scheduler.add_job(_deadline("parlay_explanations", "parlay_explanations", _parlay_explanations), "interval",
                          minutes=parlay_explanation_job.every_minutes(), id="parlay_explanations", max_instances=1, coalesce=True,
                          misfire_grace_time=parlay_explanation_job.every_minutes() * 60, next_run_time=moment + timedelta(minutes=11))
    else:
        log.info("worker.parlay_explanations_off", hint="FBI_PARLAY_EXPLANATIONS is not shadow: no parlay explanation is kept")
    from fbi.picks import parlay_lab_job

    if parlay_lab_job.mode() == "shadow":
        # IA-257: the permanent parlay laboratory; no model, no cost, no money; nothing reaches a reader or changes a pick.
        scheduler.add_job(_deadline("parlay_lab", "parlay_lab", _parlay_lab), "interval", minutes=parlay_lab_job.every_minutes(), id="parlay_lab",
                          max_instances=1, coalesce=True, misfire_grace_time=parlay_lab_job.every_minutes() * 60,
                          next_run_time=moment + timedelta(minutes=11))
    else:
        log.info("worker.parlay_lab_off", hint="FBI_PARLAY_LAB is not shadow: the parlay laboratory draws and settles nothing")
    from fbi.chronicle import review_v2 as chronicle_review_v2
    from fbi.chronicle import update_job as chronicle_update

    if chronicle_update.mode() == "shadow":
        # IA-116: the paragraph of the official line-up and the why of each selection, by template; no model, no cost.
        scheduler.add_job(_deadline("chronicle_update", "chronicle_update", _chronicle_update), "interval",
                          minutes=chronicle_update.EVERY_MINUTES, id="chronicle_update", max_instances=1, coalesce=True,
                          misfire_grace_time=chronicle_update.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=3))
    else:
        log.info("worker.chronicle_update_off", hint="FBI_CHRONICLE_LINEUP is not shadow: no chronicle is updated after the line-up")
    if chronicle_review_v2.mode() == "shadow":
        # IA-118: the single chronicle judged on its cited facts after the match; no model, no cost.
        scheduler.add_job(_deadline("chronicle_review_v2", "chronicle_review_v2", _chronicle_review_v2), "interval",
                          minutes=60, id="chronicle_review_v2", max_instances=1, coalesce=True, misfire_grace_time=3600,
                          next_run_time=moment + timedelta(minutes=41))
    else:
        log.info("worker.chronicle_review_v2_off", hint="FBI_CHRONICLE_REVIEW_V2 is not shadow: the single chronicle is not reviewed")
    from fbi.news import pipeline as news_pipeline

    if news_pipeline.mode() == "shadow":
        # IA-099..102: stories, classification and moderation of news.items in shadow (FBI_NEWS_TEXT apart, off by default).
        scheduler.add_job(_deadline("news_stories", "news_stories", _news_stories), "interval",
                          minutes=news_pipeline.EVERY_MINUTES, id="news_stories", max_instances=1, coalesce=True,
                          misfire_grace_time=news_pipeline.EVERY_MINUTES * 60, next_run_time=moment + timedelta(minutes=33))
    else:
        log.info("worker.news_stories_off", hint="FBI_NEWS_STORIES is not shadow: news.items are not grouped into stories")
    if CHRONICLE_REVIEW_ENABLED:
        scheduler.add_job(_deadline("chronicle_review", "chronicle_review", _chronicle_review), "interval",
                          minutes=CHRONICLE_REVIEW_MINUTES, id="chronicle_review", max_instances=1, coalesce=True,
                          misfire_grace_time=CHRONICLE_REVIEW_MINUTES * 60, next_run_time=moment + timedelta(minutes=37))
    else:
        log.info("worker.chronicle_review_off", hint="FBI_CHRONICLE_REVIEW=0: the chronicles are not being compared with what happened")
    scheduler.add_job(_ai_report, "interval", minutes=AI_CHECK_MINUTES, id="ai_daily_report",
                      max_instances=1, coalesce=True, misfire_grace_time=AI_CHECK_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=9))
    scheduler.add_job(_ai_review, "interval", minutes=AI_REVIEW_MINUTES, id="ai_pick_review",
                      max_instances=1, coalesce=True, misfire_grace_time=AI_REVIEW_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=11))
    scheduler.add_job(_ai_cycle, "interval", minutes=AI_CYCLE_MINUTES, id="ai_cycle", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_CYCLE_MINUTES * 60, next_run_time=moment + timedelta(minutes=8))
    scheduler.add_job(_ai_day_start, "cron", hour=0, minute=5, timezone="America/Bogota", id="ai_day_start",
                      max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    scheduler.add_job(_ai_learn, "cron", hour=AI_LEARN_HOUR, minute=35, timezone="America/Bogota", id="ai_learn",
                      max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    if learn_last is None or moment - learn_last > timedelta(hours=26):
        scheduler.add_job(_ai_learn, "date", run_date=moment + timedelta(minutes=16), id="ai_learn_catch_up",
                          misfire_grace_time=3600)
    # CIERRE DEL DÍA: the day written down at 23:59 Bogotá, then revised while anything of it changes.
    scheduler.add_job(_ai_day_close, "cron", hour=23, minute=59, timezone="America/Bogota", id="ai_day_close",
                      max_instances=1, coalesce=True, misfire_grace_time=3 * 3600)
    scheduler.add_job(_ai_day_follow, "interval", minutes=AI_DAY_FOLLOW_MINUTES, id="ai_day_follow",
                      max_instances=1, coalesce=True, misfire_grace_time=AI_DAY_FOLLOW_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=7))
    scheduler.add_job(_ai_requests, "interval", minutes=AI_REQUESTS_MINUTES, id="ai_requests", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_REQUESTS_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=1))
    scheduler.add_job(_ai_batch_poll, "interval", minutes=AI_BATCH_POLL_MINUTES, id="ai_batch_poll", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_BATCH_POLL_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=3))
    scheduler.add_job(_ai_package, "interval", minutes=AI_PACKAGE_MINUTES, id="ai_package", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_PACKAGE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=4))
    scheduler.add_job(_ai_orchestrate, "interval", minutes=AI_ORCHESTRATE_MINUTES, id="ai_orchestrate", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_ORCHESTRATE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=6))
    scheduler.add_job(_ai_switches, "interval", minutes=AI_SWITCHES_MINUTES, id="ai_switches", max_instances=1,
                      coalesce=True, misfire_grace_time=AI_SWITCHES_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=1))
    scheduler.add_job(_research_monitor, "cron", hour=RESEARCH_MONITOR_HOUR, minute=5, timezone="America/Bogota",
                      id="research_monitor", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    if monitor_last is None or moment - monitor_last > timedelta(hours=26):
        # missed while the worker was down: once now, then on the clock
        scheduler.add_job(_research_monitor, "date", run_date=moment + timedelta(minutes=13),
                          id="research_monitor_catch_up", misfire_grace_time=3600)
    scheduler.add_job(_research_weekly, "cron", day_of_week=RESEARCH_V2_WEEKDAY, hour=RESEARCH_V2_HOUR, minute=20,
                      timezone="America/Bogota", id="research_v2_weekly", max_instances=1, coalesce=True,
                      misfire_grace_time=12 * 3600)
    # PrediGol Intelligence (fbi.intel): the decision layer every 15 minutes, the nightly learning after the AI's,
    # the market discovery weekly - each caught up once when the worker was down at its time.
    scheduler.add_job(_intel_decide, "interval", minutes=INTEL_DECIDE_MINUTES, id="intel_decide", max_instances=1,
                      coalesce=True, misfire_grace_time=INTEL_DECIDE_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=10))
    scheduler.add_job(_intel_nightly, "cron", hour=INTEL_NIGHTLY_HOUR, minute=INTEL_NIGHTLY_MINUTE,
                      timezone="America/Bogota", id="intel_nightly", max_instances=1, coalesce=True,
                      misfire_grace_time=6 * 3600)
    if intel_nightly_last is None or moment - intel_nightly_last > timedelta(hours=26):
        scheduler.add_job(_intel_nightly, "date", run_date=moment + timedelta(minutes=25), id="intel_nightly_catch_up",
                          misfire_grace_time=3600)
    scheduler.add_job(_intel_weekly, "cron", day_of_week=INTEL_WEEKLY_WEEKDAY, hour=INTEL_WEEKLY_HOUR,
                      minute=INTEL_WEEKLY_MINUTE, timezone="America/Bogota", id="intel_weekly", max_instances=1,
                      coalesce=True, misfire_grace_time=12 * 3600)
    if intel_weekly_last is None or moment - intel_weekly_last > timedelta(days=8):
        scheduler.add_job(_intel_weekly, "date", run_date=moment + timedelta(minutes=40), id="intel_weekly_catch_up",
                          misfire_grace_time=3600)
    scheduler.add_job(_run_watchdog, "interval", minutes=WATCHDOG_MINUTES, id="run_watchdog", max_instances=1,
                      coalesce=True, misfire_grace_time=WATCHDOG_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=WATCHDOG_MINUTES))
    scheduler.add_job(_stall_check, "interval", minutes=STALL_CHECK_MINUTES, id="stall_check", max_instances=1,
                      coalesce=True, misfire_grace_time=STALL_CHECK_MINUTES * 60,
                      next_run_time=moment + timedelta(minutes=15))
    scheduler.add_job(_coverage_check, "cron", hour=COVERAGE_CHECK_HOUR, minute=COVERAGE_CHECK_MINUTE, timezone="UTC",
                      id="coverage_check", max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    scheduler.add_job(_owner_parlays, "cron", day_of_week=OWNER_PARLAYS_DAY, hour=OWNER_PARLAYS_HOUR, minute=OWNER_PARLAYS_MINUTE,
                      timezone="UTC", id="owner_parlays_weekly", max_instances=1, coalesce=True, misfire_grace_time=12 * 3600)
    scheduler.add_job(_owner_stakes, "cron", day_of_week=OWNER_STAKES_DAY, hour=OWNER_STAKES_HOUR, minute=OWNER_STAKES_MINUTE,
                      timezone="UTC", id="owner_stakes_weekly", max_instances=1, coalesce=True, misfire_grace_time=12 * 3600)
    from fbi.notify import channel_daily

    if channel_daily.enabled():
        # BE-140: the morning message of PrediGol's own Telegram channel: matches and results, never a price or a pick.
        scheduler.add_job(_deadline("channel_daily", "channel_daily", _channel_daily), "cron", hour=CHANNEL_DAILY_HOURS, minute=CHANNEL_DAILY_MINUTES,
                          timezone="America/Bogota", id="channel_daily", max_instances=1, coalesce=True, misfire_grace_time=600)
    else:
        log.info("worker.channel_daily_off", hint="FBI_CHANNEL_DAILY is not on: nothing is sent to the Telegram channel (BE-140)")
    scheduler.add_job(_exa_cut_check, "interval", minutes=EXA_CUT_MINUTES, id="exa_cut_check", max_instances=1, coalesce=True,
                      misfire_grace_time=EXA_CUT_MINUTES * 60, next_run_time=moment + timedelta(minutes=12))
    scheduler.add_job(_exa_day_report, "cron", hour=EXA_DAY_HOUR, minute=EXA_DAY_MINUTE, timezone="UTC", id="exa_day_report",
                      max_instances=1, coalesce=True, misfire_grace_time=6 * 3600)
    scheduler.add_listener(_on_missed, EVENT_JOB_MISSED)
    scheduler.add_listener(_on_error, EVENT_JOB_ERROR)
    scheduler.add_listener(_on_begun, EVENT_JOB_SUBMITTED)
    scheduler.add_listener(_on_ended, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR | EVENT_JOB_MISSED)
    # PM-13-05 (OPS-010): the memory of each job, by sampling (FBI_WORKER_MEMWATCH=0 turns it off).
    if memwatch.start():
        scheduler.add_listener(_on_submitted, EVENT_JOB_SUBMITTED)
        scheduler.add_listener(_on_done, EVENT_JOB_EXECUTED | EVENT_JOB_ERROR)
    _main_loop = asyncio.get_running_loop()
    scheduler.start()

    _make_up(at=now())  # not ``moment``: an hour that struck in between was planned for tomorrow by the scheduler
    with _connect() as conn:
        _writer(conn).started(jobs=_jobs())
    # The heartbeat on a thread of its own (OPS-006): a job that holds the loop for a while no longer reads as a dead
    # worker; a loop that runs nothing for ten minutes still does (fbi.ops.heartbeat.LivenessPulse).
    pulse = LivenessPulse(_connect, worker_id=default_worker_id(), loop=_main_loop,
                          healthy=lambda: _scheduler is not None and _scheduler.running)
    pulse.start()
    log.info(
        "worker.started",
        tick_minutes=TICK_MINUTES,
        fixtures_sync_hours=FIXTURES_SYNC_HOURS,
        results_sync_hours=RESULTS_SYNC_HOURS,
        daily_budget=settings.api_football.daily_budget,
        code_version=code_version(),
        fixtures_sync_next=fixtures_next.isoformat(),
        results_sync_next=results_next.isoformat(),
    )

    stop = asyncio.Event()
    _stop = stop
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()
    left = _jobs()  # while the scheduler still has them
    pulse.stop()  # before the stop is written: no pulse may follow it
    scheduler.shutdown(wait=True)
    try:
        with _connect() as conn:
            _writer(conn).stopped(jobs=left)
    except psycopg.Error:
        pass
    _lock.release()
    log.info("worker.stopped")


if __name__ == "__main__":
    asyncio.run(main())
