"""PrediGol Intelligence over HTTP (Admin Console, SUPER_ADMIN): the day, the decisions and their full record, the match
dossier and narrative, calibration and its gates, memory, the daily learning reports, the market registry, the runs
with the leakage audit, and the costs. Reading only: nothing here can change a decision, a pick, a model or a rule."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Literal

import psycopg
from fastapi import APIRouter, Depends, Path, Query

from fbi.api.contracts.intelligence.alerts import AlertsContract
from fbi.api.contracts.intelligence.console import ConsoleContract
from fbi.api.contracts.intelligence.match import MatchIntelligencePrivate
from fbi.api.contracts.intelligence.match_v2 import MatchIntelligenceV2Private
from fbi.api.contracts.intelligence.parlays import ParlaySetStatePrivate
from fbi.api.contracts.intelligence.post_evaluation import PostMatchEvaluation
from fbi.api.contracts.intelligence.tracking import Tracking
from fbi.api.deps import get_db
from fbi.api.envelope import Envelope, ok
from fbi.api.services import capabilities as capabilities_svc
from fbi.api.services import coherence as coherence_svc
from fbi.api.services import families as families_svc
from fbi.api.services import intelligence as svc
from fbi.api.services import intelligence_alerts as alerts_svc
from fbi.api.services import intelligence_console as console_svc
from fbi.api.services import match_intelligence, match_intelligence_v2
from fbi.api.services import news_coverage as news_coverage_svc
from fbi.api.services import parlay_explanations as parlay_explanations_svc
from fbi.api.services import parlay_lab_read as parlay_lab_svc
from fbi.api.services import parlay_states as parlay_states_svc
from fbi.api.services import pick_explanations as pick_explanations_svc
from fbi.api.services import pick_why as pick_why_svc
from fbi.api.services import post_evaluation as post_evaluation_svc
from fbi.api.services import product as product_svc
from fbi.api.services import tracking as tracking_svc
from fbi.core.clock import now
from fbi.lifecycle.machine import State as LifecycleState
from fbi.parlaylab.evaluate import GROUP_KEYS

router = APIRouter(tags=["admin: predigol intelligence"])
Db = Annotated[psycopg.Connection[Any], Depends(get_db)]
Day = Annotated[date | None, Query(description="A Bogotá day (default: today).")]
State = Literal["RECHAZADO", "INVESTIGACION", "CAUTELA", "APROBADO", "PICK_DEL_DIA", "CANDIDATO_PARLAY", "PICK_PREMIUM"]
Market = Literal["1X2", "OU", "BTTS", "DC", "AH"]
EntityType = Literal["team", "player", "coach", "referee", "competition", "market"]
Family = Literal["GOALS_HALF", "CORNERS", "CARDS", "YELLOW"]
FamilyState = Literal["INVESTIGACION", "RECHAZADO"]


@router.get("/intelligence/day", response_model=Envelope[dict[str, Any]])
def get_day(conn: Db, day: Day = None) -> Envelope[dict[str, Any]]:
    """EL DÍA DE PREDIGOL INTELLIGENCE: analysed, candidates by state and context, depth, cost and tokens, sources,
    the picks of the day (v6 shadow beside v5), the calibration behind them and the day's learning report."""
    return svc.day_view(conn, day=day)


@router.get("/intelligence/decisions", response_model=Envelope[dict[str, Any]])
def get_decisions(conn: Db, day: Day = None, state: State | None = None, market: Market | None = None,
                  fixture_id: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                  limit: Annotated[int, Query(ge=1, le=1000)] = 300) -> Envelope[dict[str, Any]]:
    """The newest decision of every selection of the day's matches, filtered."""
    return svc.decisions(conn, day=day, state=state, market=market, fixture_id=fixture_id, limit=limit)


@router.get("/intelligence/decisions/{decision_id}", response_model=Envelope[dict[str, Any]])
def get_decision(conn: Db, decision_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[dict[str, Any]]:
    """One decision whole: the model and its version, the calibrator, the market, price and bookmaker, the ten
    filters, the score and the stake with their components, the AI's review and the evidence, the outcome, the
    post-mortem and the selection's history - and, under ``intelligence``, contract C-02 «Selección» in its private
    projection (AD-J03, IA-114: why, against, what it depends on, how it settles, versions, sources, the market's
    validation, the cycle's state and the price with its age). Every key it had before is unchanged."""
    return svc.decision_detail(conn, decision_id)


@router.get("/intelligence/matches", response_model=Envelope[dict[str, Any]])
def get_matches(conn: Db, day: Day = None, q: Annotated[str | None, Query(min_length=1, max_length=60)] = None,
                limit: Annotated[int, Query(ge=1, le=100)] = 40) -> Envelope[dict[str, Any]]:
    """THE PICKER OF THE DOSSIER: the matches of a Bogotá day (the ones the AI studied first), or, with a text, the matches of the
    teams or competitions it names within 45 days of the day - a number is also looked up as a match id - each with whether the AI
    has a packet for it and how much research its latest brief asked for."""
    return svc.matches(conn, q=q, day=day, limit=limit)


@router.get("/intelligence/matches/{fixture_id}/dossier", response_model=Envelope[dict[str, Any]])
def get_dossier(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[dict[str, Any]]:
    """The match's MATCH INTELLIGENCE PACKAGE (dossier-v3), the weighted head-to-head, the scenarios, the status of the context
    factors the AI saw, its narrative, its latest brief (what it asked the server to look into and every claim the server refused),
    the passes that ran and its decisions."""
    return svc.dossier(conn, fixture_id)


@router.get("/intelligence/matches/{fixture_id}/intelligence", response_model=Envelope[MatchIntelligencePrivate])
def get_match_intelligence(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]
                           ) -> Envelope[MatchIntelligencePrivate]:
    """C-01, the match's contract, PRIVATE projection (AD-J02, IA-066): the public one and what only the owner sees - every
    selection with the decision layer's shadow state and numbers, the model's own figure (sin_calibrar), the AI's brief,
    the chronicle whatever its switch and every stored item of evidence. The untyped dossier above stays as it is."""
    return match_intelligence.private(conn, fixture_id)


@router.get("/intelligence/matches/{fixture_id}/intelligence/v2", response_model=Envelope[MatchIntelligenceV2Private])
def get_match_intelligence_v2(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]
                              ) -> Envelope[MatchIntelligenceV2Private]:
    """C-01 2.0.0, PRIVATE projection (AD-J02 delivery 2, IA-131): the public one and the shadow of every block - the scenarios
    (scenarios-v2), the one chronicle and its update after the line-up (chronicle-v4), E1-E4 with their verdicts, the C-07 sources
    embedded, the C-05 alerts of the match, each selection's state in the cycle (C-02) and the players' forecasts
    (player-engine-v2). The 1.x route above keeps its shape."""
    return match_intelligence_v2.private(conn, fixture_id)


@router.get("/intelligence/factors", response_model=Envelope[dict[str, Any]])
def get_factors(conn: Db) -> Envelope[dict[str, Any]]:
    """The registry of context factors as it stands: each factor, what an experiment would have to show, its status
    (DESCRIPTIVE until a person validates it with an experiment) and the decisions behind it."""
    return svc.factors(conn)


@router.get("/intelligence/calibration", response_model=Envelope[dict[str, Any]])
def get_calibration(conn: Db) -> Envelope[dict[str, Any]]:
    """Champions and challengers per (market, model), the gates fixed in advance, every promotion and retirement, the
    prospective evaluations."""
    return svc.calibration(conn)


@router.get("/intelligence/memory", response_model=Envelope[dict[str, Any]])
def get_memory(conn: Db, entity_type: EntityType | None = None,
               q: Annotated[str | None, Query(max_length=80)] = None,
               aspect: Annotated[str | None, Query(max_length=60)] = None,
               limit: Annotated[int, Query(ge=1, le=500)] = 100) -> Envelope[dict[str, Any]]:
    return svc.memory(conn, entity_type=entity_type, q=q, limit=limit, aspect=aspect)


@router.get("/intelligence/memory/{entity_type}/{entity_id}", response_model=Envelope[dict[str, Any]])
def get_memory_history(conn: Db, entity_type: EntityType,
                       entity_id: Annotated[str, Path(max_length=120)]) -> Envelope[dict[str, Any]]:
    return svc.memory_history(conn, entity_type, entity_id)


@router.get("/intelligence/reports", response_model=Envelope[dict[str, Any]])
def get_reports(conn: Db, day: Day = None) -> Envelope[dict[str, Any]]:
    """The DAILY LEARNING REPORT of a day (its newest revision) and the days that have one."""
    return svc.reports(conn, day=day)


@router.get("/intelligence/markets", response_model=Envelope[dict[str, Any]])
def get_markets(conn: Db) -> Envelope[dict[str, Any]]:
    """MARKET DISCOVERY ENGINE: every pre-match market of the provider with its ten criteria and status."""
    return svc.markets(conn)


@router.get("/intelligence/market-matrix", response_model=Envelope[dict[str, Any]])
def get_market_matrix(conn: Db) -> Envelope[dict[str, Any]]:
    """THE MATRIX OF MARKETS BY FAMILY (plan F9): for each kind of bet, what is priced, what can be graded and the verdict. Reads the
    newest stored matrix; building one is the weekly job's work."""
    return svc.market_matrix(conn)


@router.get("/intelligence/families", response_model=Envelope[dict[str, Any]])
def get_families(conn: Db, family: Family | None = None, state: FamilyState | None = None,
                 days: Annotated[int, Query(ge=1, le=families_svc.MAX_DAYS)] = families_svc.DEFAULT_DAYS,
                 limit: Annotated[int, Query(ge=1, le=500)] = 200) -> Envelope[dict[str, Any]]:
    """THE FAMILIES IN SHADOW (plan F10.17 and F11.11): corners, cards and the goals of the halves decide without being believed. The last word of
    each family's model on each market of the matches of the window, the rule that grades each bet, what became of it, the post-mortem the
    families made of it and what they remember. Reading only; empty while the switch of the families is off."""
    return families_svc.overview(conn, family=family, state=state, days=days, limit=limit)


@router.get("/intelligence/price-clock", response_model=Envelope[dict[str, Any]])
def get_price_clock(conn: Db) -> Envelope[dict[str, Any]]:
    """THE PRICE CLOCK: the provider's markets structured from the RAW /odds payloads (plan F1) - what is read, what waits,
    what it weighs and what went wrong."""
    return svc.price_clock(conn)


@router.get("/intelligence/runs", response_model=Envelope[dict[str, Any]])
def get_runs(conn: Db, limit: Annotated[int, Query(ge=1, le=500)] = 60) -> Envelope[dict[str, Any]]:
    """The jobs' record (duration, status, counts, errors, version) and the latest data-leakage audit."""
    return svc.runs(conn, limit=limit)


@router.get("/intelligence/costs", response_model=Envelope[dict[str, Any]])
def get_costs(conn: Db) -> Envelope[dict[str, Any]]:
    """Cost per match, candidate, pick, research and post-mortem, per day, and the month against the budget."""
    return svc.costs(conn)


@router.get("/intelligence/capabilities", response_model=Envelope[dict[str, Any]])
def get_capabilities(conn: Db) -> Envelope[dict[str, Any]]:
    """THE REGISTRY OF CAPABILITIES (IA-056, AD-003): every capability of the plan with its state (construida, en_sombra,
    lista_para_revision, autorizada), its safety and validation verdicts with evidence and sample, the newest rows of the gates it
    answers to and its agents' runs of the last seven days. Reading only: the registry switches nothing."""
    return capabilities_svc.overview(conn)


@router.get("/intelligence/alerts", response_model=Envelope[AlertsContract])
def get_alerts(conn: Db, hours: Annotated[int, Query(ge=1, le=720)] = 48,
               fixture_id: Annotated[int | None, Query(ge=1, le=2**62)] = None,
               kind: Literal["retirada", "sin_alineacion", "cambio_horario", "cambio_condiciones"] | None = None) -> Envelope[AlertsContract]:
    """THE OWNER'S PRIVATE ALERTS, contract C-05 (IA-107, AD-D08): what the evaluation cycle (eval-cycle-v1, in the shadow) withdrew, the
    line-ups that did not arrive in time and the changes of kick-off or conditions, each «antes -> ahora», newest first. Reading only: it
    notifies nobody, and nothing a reader sees comes from here."""
    return alerts_svc.alerts(conn, hours=hours, fixture_id=fixture_id, kind=kind)


@router.get("/intelligence/console", response_model=Envelope[ConsoleContract])
def get_console(conn: Db) -> Envelope[ConsoleContract]:
    """THE INTELLIGENCE CONSOLE, contract C-11 (IA-079, AD-J08): «nada sale de la sombra» (FBI_PICKS_SOURCE, FBI_AI_MODE and the switches of
    Intelligence, as they read), the registry of capabilities with their state and verdicts, the costs against their envelopes and the joint
    ceiling, the safety controls (the newest battery, the leakage audit, the gates with their real verdict, the schema) and the news engine and
    the private alerts' queue as absent with their reason. Reading only: it shows every switch and changes none."""
    return console_svc.console(conn)


TrackingFamily = Literal["core", "corners", "cards", "goals_halves"]


@router.get("/intelligence/tracking", response_model=Envelope[Tracking])
def get_tracking(conn: Db, state: LifecycleState | None = None, family: TrackingFamily | None = None,
                 competition: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                 date_from: Annotated[date | None, Query(alias="from", description="First Bogotá day of kick-off.")] = None,
                 date_to: Annotated[date | None, Query(alias="to", description="Last Bogotá day of kick-off (31 days at most).")] = None,
                 cursor: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                 limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Envelope[Tracking]:
    """C-03 «Seguimiento privado» (AD-J04, IA-115): the selections in the shadow by state of the cycle (the ten states, zero included),
    the sample each family accumulates against the sample the validation board needs (AD-K02), and the selections themselves with their
    figure, price, evaluation step, result and CLV, filtered and paged by the server. Reading only."""
    return ok(tracking_svc.tracking(conn, date_from=date_from, date_to=date_to, state=state, family=family,
                                    competition_id=competition, cursor=cursor, limit=limit))


ParlayKind = Literal["daily", "multiday"]


@router.get("/intelligence/parlays", response_model=Envelope[ParlaySetStatePrivate])
def get_parlays(conn: Db, kind: ParlayKind | None = None,
                date_from: Annotated[date | None, Query(alias="from", description="First product day (Bogotá).")] = None,
                date_to: Annotated[date | None, Query(alias="to", description="Last product day (31 days at most).")] = None,
                ) -> Envelope[ParlaySetStatePrivate]:
    """C-04 «Parlays con estado», private projection (AD-J05, IA-132): the parlays of parlay-v6 kept in the shadow over the period (the
    last seven product days by default) with the state of each set, its legs and their results, the joint and its pessimistic end, the
    margin accumulated and why a day had none; beside them the product's parlays of now (parlay-v5, what a reader is shown) and
    parlay-v5's kept history by state. Reading only."""
    kinds: tuple[ParlayKind, ...] = (kind,) if kind else ("daily", "multiday")
    live = [product_svc.parlay_board(conn, k, include_shadow=False).data for k in kinds]
    return ok(parlay_states_svc.private(conn, live=live, kind=kind, date_from=date_from, date_to=date_to))


@router.get("/intelligence/evaluations/{fixture_id}", response_model=Envelope[PostMatchEvaluation])
def get_post_evaluation(conn: Db, fixture_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[PostMatchEvaluation]:
    """C-08 «Evaluación posterior» (AD-J07, IA-133): per settled selection of the match, what we anticipated, what happened, whether it
    was a good price, which evidence held or failed, whether the line-up changed anything and whether the scenario came true (absent until
    AD-B02), with the accumulated calibration of its market on the validation board and the notice «Un acierto no valida el mercado».
    Reading only."""
    return ok(post_evaluation_svc.evaluation(conn, fixture_id))


ExplanationVerdict = Literal["explicable", "en_conflicto", "sin_respaldo"]


@router.get("/intelligence/explanations", response_model=Envelope[dict[str, Any]])
def get_pick_explanations(conn: Db, verdict: ExplanationVerdict | None = None, rebuildable: bool | None = None,
                          cursor: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                          limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Envelope[dict[str, Any]]:
    """IA-255 «Explicaciones guardadas»: what the worker kept of each pick when it was first seen (IA-254, born OFF) - counts by
    verdict and by whether the evidence of that moment could be rebuilt, and the newest picks with their match, price and result. Reading
    only: nothing is recomputed, nothing is shown to a reader."""
    return ok(pick_explanations_svc.listing(conn, verdict=verdict, rebuildable=rebuildable, cursor=cursor, limit=limit))


@router.get("/intelligence/parlays/explanations", response_model=Envelope[dict[str, Any]])
def get_parlay_explanations(conn: Db, verdict: Literal["combinable", "no_combinable"] | None = None,
                            cursor: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                            limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Envelope[dict[str, Any]]:
    """IA-271 «Por qué estas dos» (second audit, C-22): the explanations the worker kept of PrediGol's parlays (IA-259, shadow) - counts by
    verdict and the newest parlays. Reading only: nothing is recomputed, nothing is shown to a reader."""
    return ok(parlay_explanations_svc.listing(conn, verdict=verdict, cursor=cursor, limit=limit))


@router.get("/intelligence/parlays/{parlay_id}/explanation", response_model=Envelope[dict[str, Any]])
def get_parlay_explanation(conn: Db, parlay_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[dict[str, Any]]:
    """IA-271: one parlay's explanation exactly as it was kept before its first match - the nine checks, the effect of removing each leg,
    the joint risk («one in N») with the dependence measured or «sin medir», and each leg. 404 when none was kept. Reading only."""
    return ok(parlay_explanations_svc.detail(conn, parlay_id))


@router.get("/intelligence/coherence", response_model=Envelope[dict[str, Any]])
def get_coherence(conn: Db, day: Day = None, limit: Annotated[int, Query(ge=1, le=500)] = 100) -> Envelope[dict[str, Any]]:
    """IA-273 (C-20) «Coherencia entre módulos»: every pair of selections of one match that cannot both win, shown the same day by
    Picks or a parlay of the day (reader level: what a reader may be shown; owner level: the evaluation too), settled with the product's
    one settlement rule. Acceptance: 0 at the reader level seven days in a row. Reading only."""
    return ok(coherence_svc.day_report(conn, day=day, at=now(), limit=limit))


@router.get("/intelligence/explanations/{pick_id}", response_model=Envelope[dict[str, Any]])
def get_pick_explanation_kept(conn: Db, pick_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[dict[str, Any]]:
    """IA-255: one pick's kept row exactly as it was written before its match - the six-part explanation (IA-251: selection, grounds,
    against, price, limits, audit; verdict and conflicts) and the basic chronicle of the match in both languages (IA-252, eleven
    sections, each line with its citation). 404 when none was kept. Reading only."""
    return ok(pick_explanations_svc.detail(conn, pick_id))


LabStructure = Literal["distinct", "same_match"]
LabScope = Literal["same_day", "multiday"]
LabBand = Literal["lt2_5", "2_5_to_5", "5_to_10", "10_to_25", "ge25"]
LabGroupKey = Literal["n_legs", "structure", "scope", "band", "eligible"]


@router.get("/intelligence/parlay-lab/summary", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_summary(conn: Db) -> Envelope[dict[str, Any]]:
    """IA-258 «Laboratorio de parlays · resumen»: whether the laboratory is on, how many combinations it has registered (eligible and exploratory),
    how many are settled and how many are overdue. Internal and in shadow: nothing is published, no money is involved. Reading only."""
    return ok(parlay_lab_svc.summary(conn, at=now()))


@router.get("/intelligence/parlay-lab/generation", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_generation(conn: Db, day: Day = None, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> Envelope[dict[str, Any]]:
    """IA-258: the generation waves (pool, budgets, seconds, stopped by, what each stratum filled) of a Bogotá day or the newest ones."""
    return ok(parlay_lab_svc.generation(conn, day=day, limit=limit))


@router.get("/intelligence/parlay-lab/results", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_results(conn: Db, date_from: Annotated[date | None, Query(alias="from")] = None, date_to: Annotated[date | None, Query(alias="to")] = None,
                           n_legs: Annotated[int | None, Query(ge=1, le=20)] = None, structure: LabStructure | None = None, scope: LabScope | None = None,
                           band: LabBand | None = None, eligible: bool | None = None, market: Market | None = None,
                           competition: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                           by: Annotated[list[LabGroupKey] | None, Query()] = None) -> Envelope[dict[str, Any]]:
    """IA-258: the evaluation (``parlay-lab-eval-v1``) of the filtered combinations, grouped by ``by`` (all keys by default): generated, settled,
    hit rate with its interval, joint probability against what happened, hypothetical return per nominal unit, every group with its sample size and
    labelled «muestra insuficiente» under the minimum. Eligible and exploratory are never mixed unless the caller asks."""
    return ok(parlay_lab_svc.results(conn, frm=date_from, to=date_to, n_legs=n_legs, structure=structure, scope=scope, band=band, eligible=eligible,
                                     market=market, competition=competition, by=tuple(by) if by else GROUP_KEYS))


@router.get("/intelligence/parlay-lab/combos", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_combos(conn: Db, date_from: Annotated[date | None, Query(alias="from")] = None, date_to: Annotated[date | None, Query(alias="to")] = None,
                          n_legs: Annotated[int | None, Query(ge=1, le=20)] = None, structure: LabStructure | None = None, scope: LabScope | None = None,
                          band: LabBand | None = None, eligible: bool | None = None, market: Market | None = None,
                          competition: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                          cursor: Annotated[int | None, Query(ge=1, le=2**62)] = None,
                          limit: Annotated[int, Query(ge=1, le=200)] = 50) -> Envelope[dict[str, Any]]:
    """IA-258: the newest registered combinations of the filter with their state and result: the list of the individual analysis."""
    return ok(parlay_lab_svc.combos(conn, frm=date_from, to=date_to, n_legs=n_legs, structure=structure, scope=scope, band=band, eligible=eligible,
                                    market=market, competition=competition, cursor=cursor, limit=limit))


@router.get("/intelligence/parlay-lab/combos/{combo_id}", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_combo(conn: Db, combo_id: Annotated[int, Path(ge=1, le=2**62)]) -> Envelope[dict[str, Any]]:
    """IA-258: one combination as it was registered before its matches - legs, odds, probabilities, dependence by pair, why it is exploratory - and
    its settlement. 404 when there is none."""
    return ok(parlay_lab_svc.combo(conn, combo_id))


@router.get("/intelligence/parlay-lab/calibration", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_calibration(conn: Db, date_from: Annotated[date | None, Query(alias="from")] = None,
                               date_to: Annotated[date | None, Query(alias="to")] = None, eligible: bool | None = None) -> Envelope[dict[str, Any]]:
    """IA-258 «Calibración y riesgo»: the joint probability the laboratory gave against what happened, in bins with their sample, the optimism in
    points against the plan's criterion (at most 2), and the hypothetical return with its interval."""
    return ok(parlay_lab_svc.calibration(conn, frm=date_from, to=date_to, eligible=eligible))


@router.get("/intelligence/parlay-lab/health", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_health(conn: Db) -> Envelope[dict[str, Any]]:
    """IA-258 «Salud y recursos»: the switch, the waves of the last week (time, stopped by), the backlog to settle and the space the tables take."""
    return ok(parlay_lab_svc.health(conn, at=now()))


@router.get("/intelligence/parlay-lab/patterns", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_patterns(conn: Db) -> Envelope[dict[str, Any]]:
    """IA-260: the comparisons of the latest daily report (group against baseline, in independent clusters, with the interval, the p-value and the one
    adjusted for comparing many, and the rung of the scientific ladder). Before the first report it says so; it computes nothing on request."""
    return ok(parlay_lab_svc.patterns_view(conn))


@router.get("/intelligence/parlay-lab/experiments", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_experiments(conn: Db) -> Envelope[dict[str, Any]]:
    """IA-260: the registry of pre-registered hypotheses (immutable; only combinations known after each registration count for it)."""
    return ok(parlay_lab_svc.experiments(conn))


@router.get("/intelligence/parlay-lab/learning", response_model=Envelope[dict[str, Any]])
def get_parlay_lab_learning(conn: Db) -> Envelope[dict[str, Any]]:
    """IA-260: the learning ladder: hypotheses by rung, the effective sample, the history of the daily reports and the research pipeline."""
    return ok(parlay_lab_svc.learning(conn))


@router.get("/intelligence/news/coverage", response_model=Envelope[dict[str, Any]])
def get_news_coverage(conn: Db, days: Annotated[int, Query(ge=1, le=30)] = 7) -> Envelope[dict[str, Any]]:
    """IA-269 (C-16) «Cobertura de noticias»: the health of the news ingestion (sources read, sources waiting and why - the owner's
    signature of rights, D4 -, robots), what reached the store by route and domain, and the stories by country (one name per country),
    category and level, and by the competition of the matches they name. Reading only."""
    return ok(news_coverage_svc.coverage(conn, at=now(), days=days))


@router.get("/intelligence/picks/why-sample", response_model=Envelope[dict[str, Any]])
def get_pick_why_sample(conn: Db, n: Annotated[int, Query(ge=1, le=200)] = 50) -> Envelope[dict[str, Any]]:
    """IA-277 (C-01) «Revisión del porqué»: the newest kept explanations with the short why a reader would read and its defects (a code,
    a fact that does not say whose it is, a fact in favour whose own figures point against, a line repeated across selections, no why at
    all), for the owner's sample before ``FBI_PICK_WHY`` goes beyond shadow. Reading only."""
    return ok(pick_why_svc.sample(conn, n=n))
