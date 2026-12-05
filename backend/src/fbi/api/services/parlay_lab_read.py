"""The parlay laboratory (IA-257), read for the Admin Console (IA-258). Reading only; admin only; nothing here is shown to a reader.

Every view says what it is made of: its sample size, whether a group is an observation or has enough settled combinations, and what is exploratory
(``eligible`` false, or without a joint probability) and what is not. The patterns, experiments and learning views (IA-260) read the
pre-registered hypotheses and the daily reports kept by the laboratory: they never compute anything heavy on request, and before the first report they
say plainly that there is none yet (the hypotheses are registered, their rung is ``registrada``). The version of every
answer is ``parlay-lab-read-v1``. A table the database does not have yet leaves the answer «sin dato»; nothing else fails.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Final, Literal

from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.parlaylab import evaluate as ev
from fbi.parlaylab import generator, patterns, switch

VERSION: Final = "parlay-lab-read-v1"
EXISTS_SQL: Final = "SELECT to_regclass('ai.parlay_lab_combos') IS NOT NULL AS ok"
MAX_ROWS: Final = 50_000
"""A safety cap on the combinations one evaluation reads; the answer says when it was reached."""
BINS: Final = ((0.0, 0.02), (0.02, 0.05), (0.05, 0.10), (0.10, 0.20), (0.20, 0.40), (0.40, 1.01))
OPTIMISM_LIMIT_PP: Final = 2.0
"""The prospective criterion of the plan (RP-11): at most two points of optimism in the joint probability."""
Structure = Literal["distinct", "same_match"]
Scope = Literal["same_day", "multiday"]
DAY_SQL: Final = "(c.first_kickoff AT TIME ZONE 'America/Bogota')::date"

FILTERS_SQL: Final = f"""
       AND (%(from)s::date IS NULL OR {DAY_SQL} >= %(from)s) AND (%(to)s::date IS NULL OR {DAY_SQL} <= %(to)s)
       AND (%(n_legs)s::int IS NULL OR c.n_legs = %(n_legs)s) AND (%(structure)s::text IS NULL OR c.structure = %(structure)s)
       AND (%(scope)s::text IS NULL OR c.scope = %(scope)s) AND (%(band)s::text IS NULL OR c.band = %(band)s)
       AND (%(eligible)s::boolean IS NULL OR c.eligible = %(eligible)s)
       AND (%(market)s::text IS NULL OR EXISTS (SELECT 1 FROM ai.parlay_lab_legs l WHERE l.combo_id = c.id AND l.market_key = %(market)s))
       AND (%(competition)s::bigint IS NULL OR EXISTS (SELECT 1 FROM ai.parlay_lab_legs l JOIN core.fixtures f ON f.id = l.fixture_id
            JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE l.combo_id = c.id AND cs.competition_id = %(competition)s))
"""
ROWS_SQL: Final = f"""
SELECT c.id, c.n_legs, c.structure, c.scope, c.band, c.eligible, c.p_joint::float8 AS p_joint, c.combined_odds::float8 AS combined_odds,
       s.result, s.profit_units::float8 AS profit_units, {DAY_SQL} AS day,
       (SELECT array_agg(DISTINCT l.pick_id) FROM ai.parlay_lab_legs l WHERE l.combo_id = c.id) AS pick_ids,
       c.p_joint_low::float8 AS p_joint_low,
       (SELECT CASE WHEN count(l.p_market) = count(*) THEN exp(sum(ln(l.p_market::float8))) END
          FROM ai.parlay_lab_legs l WHERE l.combo_id = c.id) AS p_market_joint
  FROM ai.parlay_lab_combos c LEFT JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
 WHERE TRUE {FILTERS_SQL}
 ORDER BY c.id DESC LIMIT %(cap)s
"""
LIST_SQL: Final = f"""
SELECT c.id, c.combo_key, c.wave_id, c.n_legs, c.structure, c.scope, c.band, c.stratum, c.combined_odds::float8 AS combined_odds,
       c.p_joint::float8 AS p_joint, c.p_joint_method, c.ev::float8 AS ev, c.eligible, c.exploratory_reasons, c.first_kickoff, c.last_kickoff,
       c.known_at, s.result, s.profit_units::float8 AS profit_units
  FROM ai.parlay_lab_combos c LEFT JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
 WHERE (%(cursor)s::bigint IS NULL OR c.id < %(cursor)s) {FILTERS_SQL}
 ORDER BY c.id DESC LIMIT %(n)s
"""
COMBO_SQL: Final = """
SELECT c.*, c.combined_odds::float8 AS odds_f, c.p_joint::float8 AS p_joint_f, c.p_joint_low::float8 AS p_joint_low_f, c.ev::float8 AS ev_f
  FROM ai.parlay_lab_combos c WHERE c.id = %(id)s
"""
LEGS_SQL: Final = """
SELECT l.leg_no, l.pick_id, l.fixture_id, th.name AS home, ta.name AS away, l.kickoff_at, l.market_key, l.selection, l.line::float8 AS line,
       l.odds::float8 AS odds, l.n_bookmakers, l.p_model::float8 AS p_model, l.p_low::float8 AS p_low, l.p_high::float8 AS p_high,
       l.p_market::float8 AS p_market, l.price_at, l.bookmaker, l.model, l.known_at, r.result_status AS result
  FROM ai.parlay_lab_legs l JOIN core.fixtures f ON f.id = l.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN picks.pick_results r ON r.pick_id = l.pick_id
 WHERE l.combo_id = %(id)s ORDER BY l.leg_no
"""
SETTLEMENT_SQL: Final = """
SELECT result, n_won, n_lost, n_void, profit_units::float8 AS profit_units, leg_results, settle_version, known_at
  FROM ai.parlay_lab_settlements WHERE combo_id = %(id)s
"""
TOTALS_SQL: Final = """
SELECT (SELECT count(*) FROM ai.parlay_lab_waves)::int AS waves, count(*)::int AS combos,
       count(*) FILTER (WHERE c.eligible)::int AS eligible, count(*) FILTER (WHERE c.p_joint_method = 'not_computed')::int AS not_computed,
       count(s.id)::int AS settled, min(c.known_at) AS first_at, max(c.known_at) AS last_at,
       count(*) FILTER (WHERE s.id IS NULL AND c.last_kickoff < %(due)s)::int AS overdue
  FROM ai.parlay_lab_combos c LEFT JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
"""
WAVES_SQL: Final = """
SELECT w.id, w.day, w.slot, w.generated_at, w.pool_size, w.pool_used, w.fixtures, w.attempts, w.n_combos, w.n_eligible, w.seconds::float8 AS seconds,
       w.stopped_by, w.budgets, w.by_stratum, w.code_version
  FROM ai.parlay_lab_waves w WHERE (%(day)s::date IS NULL OR w.day = %(day)s) ORDER BY w.generated_at DESC LIMIT %(n)s
"""
HEALTH_SQL: Final = """
SELECT (SELECT count(*) FROM ai.parlay_lab_waves WHERE generated_at >= %(since)s)::int AS waves_7d,
       (SELECT coalesce(avg(seconds), 0)::float8 FROM ai.parlay_lab_waves WHERE generated_at >= %(since)s) AS avg_seconds,
       (SELECT coalesce(max(seconds), 0)::float8 FROM ai.parlay_lab_waves WHERE generated_at >= %(since)s) AS max_seconds,
       (SELECT count(*) FROM ai.parlay_lab_waves WHERE generated_at >= %(since)s AND stopped_by = 'time')::int AS stopped_by_time,
       (SELECT max(generated_at) FROM ai.parlay_lab_waves) AS last_wave_at,
       pg_total_relation_size('ai.parlay_lab_combos')::bigint AS combos_bytes, pg_total_relation_size('ai.parlay_lab_legs')::bigint AS legs_bytes,
       pg_total_relation_size('ai.parlay_lab_waves')::bigint AS waves_bytes, pg_total_relation_size('ai.parlay_lab_settlements')::bigint AS settlements_bytes
"""

def _there(conn: Conn) -> bool:
    row = fetch_one(conn, EXISTS_SQL)
    return bool(row and row["ok"])


def _empty(reason: str = "tabla_inexistente") -> dict[str, Any]:
    return {"version": VERSION, "available": False, "no_data": "sin dato", "reason": reason}


def _filters(*, frm: date | None, to: date | None, n_legs: int | None = None, structure: str | None = None, scope: str | None = None,
             band: str | None = None, eligible: bool | None = None, market: str | None = None, competition: int | None = None) -> dict[str, Any]:
    return {"from": frm, "to": to, "n_legs": n_legs, "structure": structure, "scope": scope, "band": band, "eligible": eligible, "market": market,
            "competition": competition}


def summary(conn: Conn, *, at: datetime) -> dict[str, Any]:
    """The laboratory in one screen: whether it is on, what it has registered, how much is exploratory, and how much is settled."""
    state = {"switch": switch.SWITCH, "mode": switch.mode(), "version": generator.VERSION, "eval_version": ev.VERSION}
    if not _there(conn):
        return {**_empty(), "state": state}
    t = fetch_one(conn, TOTALS_SQL, {"due": at - switch.SETTLE_AFTER}) or {}
    combos = int(t.get("combos") or 0)
    return {"version": VERSION, "available": True, "no_data": None if combos else "sin dato", "reason": None if combos else "aun_no_se_genera_nada",
            "state": state,
            "totals": {"waves": t.get("waves"), "combos": combos, "eligible": t.get("eligible"), "exploratory": combos - int(t.get("eligible") or 0),
                       "without_joint_probability": t.get("not_computed"), "settled": t.get("settled"), "pending": combos - int(t.get("settled") or 0),
                       "overdue_to_settle": t.get("overdue"), "first_at": t.get("first_at"), "last_at": t.get("last_at")},
            "note": "Todo es interno y en sombra: nada se publica ni se aconseja; el retorno es por unidad nominal e hipotético.",
            "sample_minimum": ev.MIN_SETTLED, "minimums": ev.minimums(), "effective_sample": effective_sample(conn)}


SETTLED_SQL: Final = f"""
SELECT c.id, {DAY_SQL} AS day, (SELECT array_agg(DISTINCT l.pick_id) FROM ai.parlay_lab_legs l WHERE l.combo_id = c.id) AS pick_ids
  FROM ai.parlay_lab_combos c JOIN ai.parlay_lab_settlements s ON s.combo_id = c.id
 ORDER BY c.id DESC LIMIT %(cap)s
"""


def effective_sample(conn: Conn) -> dict[str, Any]:
    """IA-272 (C-25): what the settled combinations are worth as evidence, now - settled combinations, independent clusters among them, distinct
    days - and the state that follows (``muestra_insuficiente`` / ``exploratoria`` / ``suficiente``). The console shows this state, never the count of
    combinations alone."""
    done = fetch_all(conn, SETTLED_SQL, {"cap": MAX_ROWS})
    clusters, days = ev.effective(done)
    return {"settled_combinations": len(done), "settled_clusters": clusters, "days_with_settled": days,
            "status": ev.sample_status(len(done), clusters, days), "minimums": ev.minimums(), "capped": len(done) >= MAX_ROWS}


def generation(conn: Conn, *, day: date | None, limit: int) -> dict[str, Any]:
    """The waves of a day (or the newest): pool, budgets, time, what each stratum filled."""
    if not _there(conn):
        return {**_empty(), "waves": []}
    waves = fetch_all(conn, WAVES_SQL, {"day": day, "n": limit})
    return {"version": VERSION, "available": True, "no_data": None if waves else "sin dato", "day": day, "waves": waves}


def results(conn: Conn, *, frm: date | None, to: date | None, n_legs: int | None, structure: Structure | None, scope: Scope | None, band: str | None,
            eligible: bool | None, market: str | None, competition: int | None, by: tuple[str, ...]) -> dict[str, Any]:
    """The evaluation of the filtered combinations (``parlay-lab-eval-v1``): groups by the chosen keys with sample size and intervals."""
    if not _there(conn):
        return {**_empty(), "evaluation": None}
    for k in by:
        if k not in ev.GROUP_KEYS:
            raise ApiError(422, "validation", f"cannot group by {k}")
    rows = fetch_all(conn, ROWS_SQL, {**_filters(frm=frm, to=to, n_legs=n_legs, structure=structure, scope=scope, band=band, eligible=eligible,
                                                 market=market, competition=competition), "cap": MAX_ROWS})
    return {"version": VERSION, "available": True, "no_data": None if rows else "sin dato", "rows_read": len(rows), "cap_reached": len(rows) >= MAX_ROWS,
            "evaluation": ev.summarize(rows, by)}


def combos(conn: Conn, *, frm: date | None, to: date | None, n_legs: int | None, structure: Structure | None, scope: Scope | None, band: str | None,
           eligible: bool | None, market: str | None, competition: int | None, cursor: int | None, limit: int) -> dict[str, Any]:
    """The newest combinations of the filter, with their state: for the list of the individual analysis."""
    if not _there(conn):
        return {**_empty(), "items": [], "next_cursor": None}
    items = fetch_all(conn, LIST_SQL, {**_filters(frm=frm, to=to, n_legs=n_legs, structure=structure, scope=scope, band=band, eligible=eligible,
                                                  market=market, competition=competition), "cursor": cursor, "n": limit + 1})
    more = len(items) > limit
    items = items[:limit]
    return {"version": VERSION, "available": True, "no_data": None if items else "sin dato", "items": items,
            "next_cursor": items[-1]["id"] if more and items else None}


def combo(conn: Conn, combo_id: int) -> dict[str, Any]:
    """One combination exactly as it was registered - its legs with odds and probabilities, the dependence by pair, why it is or is not
    ``eligible`` - and its settlement if it has one."""
    if not _there(conn):
        raise ApiError(404, "not_found", "the laboratory has not registered anything yet")
    row = fetch_one(conn, COMBO_SQL, {"id": combo_id})
    if row is None:
        raise ApiError(404, "not_found", "no such combination")
    legs = fetch_all(conn, LEGS_SQL, {"id": combo_id})
    settlement = fetch_one(conn, SETTLEMENT_SQL, {"id": combo_id})
    registered = {k: row[k] for k in ("id", "combo_key", "wave_id", "rule_version", "n_legs", "structure", "scope", "band", "stratum", "p_joint_method",
                                      "eligible", "exploratory_reasons", "dependence", "first_kickoff", "last_kickoff", "known_at")}
    registered |= {"combined_odds": row["odds_f"], "p_joint": row["p_joint_f"], "p_joint_low": row["p_joint_low_f"], "ev": row["ev_f"]}
    return {"version": VERSION, "registered_before_kickoff": row["known_at"] < row["first_kickoff"], "combo": registered, "legs": legs,
            "settlement": settlement,
            "reading": ("independiente_supuesto" if row["p_joint_method"] == "product_independent" else "sin_conjunta_por_dependencia")}


HYPOTHESES_EXIST_SQL: Final = "SELECT to_regclass('ai.parlay_lab_hypotheses') IS NOT NULL AS ok"
HYPOTHESES_SQL: Final = """
SELECT key, title, statement, metric, direction, group_filter, baseline_filter, related, definition_sha, rule_version, registered_at
  FROM ai.parlay_lab_hypotheses ORDER BY id
"""
LATEST_REPORT_SQL: Final = "SELECT day, built_at, payload FROM ai.parlay_lab_reports ORDER BY day DESC LIMIT 1"
HISTORY_SQL: Final = """
SELECT day, built_at, payload->'totals' AS totals, payload->'sample' AS sample, payload->'patterns'->'by_rung' AS by_rung
  FROM ai.parlay_lab_reports ORDER BY day DESC LIMIT %(n)s
"""
PIPELINE_SQL: Final = "SELECT status, count(*)::int AS n, min(created_at) AS oldest FROM analytics.research_hypotheses GROUP BY status ORDER BY status"


def _registry(conn: Conn) -> list[dict[str, Any]] | None:
    row = fetch_one(conn, HYPOTHESES_EXIST_SQL, {}) or {}
    return list(fetch_all(conn, HYPOTHESES_SQL, {})) if row.get("ok") else None


def _latest(conn: Conn) -> dict[str, Any] | None:
    if not (fetch_one(conn, "SELECT to_regclass('ai.parlay_lab_reports') IS NOT NULL AS ok", {}) or {}).get("ok"):
        return None
    return fetch_one(conn, LATEST_REPORT_SQL, {})


def _by_key(report: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    return {} if report is None else {h["key"]: h for h in report["payload"].get("patterns", {}).get("hypotheses", [])}


def _report_ref(report: dict[str, Any] | None) -> dict[str, Any] | None:
    return None if report is None else {"day": report["day"].isoformat(), "built_at": report["built_at"].isoformat(), "version": report["payload"].get("version")}


def experiments(conn: Conn) -> dict[str, Any]:
    """The pre-registered hypotheses (the registry): what each compares, its expected direction, when it was registered and its rung in the latest
    report. Registered once, never edited; only combinations known after the registration count for each."""
    if not _there(conn):
        return {**_empty(), "items": []}
    registry = _registry(conn)
    if registry is None:
        return {**_empty("tabla_inexistente"), "items": []}
    report = _latest(conn)
    judged = _by_key(report)
    items = [{"key": h["key"], "title": h["title"], "statement": h["statement"], "metric": h["metric"], "direction": h["direction"],
              "group": h["group_filter"], "baseline": h["baseline_filter"], "related": h["related"], "definition_sha": h["definition_sha"],
              "registered_at": h["registered_at"].isoformat(), "rung": judged.get(h["key"], {}).get("rung", "registrada"),
              "n_group": judged.get(h["key"], {}).get("n_group", 0), "n_baseline": judged.get(h["key"], {}).get("n_baseline", 0)} for h in registry]
    return {"version": VERSION, "available": True, "no_data": None if items else "sin dato", "n": len(items), "items": items,
            "latest_report": _report_ref(report), "rungs": ["registrada", "observacion", "exploratoria", "sustentada", "no_sustentada"],
            "caution": "Una hipótesis registrada no es un hallazgo. Ninguna cambia un modelo ni un producto sin evidencia suficiente y la firma del dueño."}


def patterns_view(conn: Conn) -> dict[str, Any]:
    """The comparisons of the latest daily report: for each hypothesis the group against its baseline, with the sample in clusters, the interval,
    the p-value and the one adjusted for looking at many, and its rung. Before the first report: the registry, without figures."""
    if not _there(conn):
        return {**_empty(), "hypotheses": []}
    report = _latest(conn)
    if report is None:
        registry = _registry(conn)
        n = 0 if registry is None else len(registry)
        return {"version": VERSION, "available": True, "no_data": "sin dato", "reason": "aun_no_hay_informe_diario", "registered": n, "hypotheses": [],
                "detail": "El primer informe se guarda al terminar el primer día completo del laboratorio; hasta entonces las hipótesis están solo registradas."}
    p = report["payload"].get("patterns", {})
    return {"version": VERSION, "available": True, "no_data": None, "latest_report": _report_ref(report), "sample": report["payload"].get("sample"),
            "hypotheses": p.get("hypotheses", []), "by_rung": p.get("by_rung", {}), "thresholds": p.get("thresholds"), "caution": p.get("caution")}


def learning(conn: Conn) -> dict[str, Any]:
    """The learning ladder in one place: how many hypotheses are on each rung, what stands behind the totals (effective sample), the history of the
    daily reports and what the research pipeline (the proposals awaiting triage) has. Nothing is promoted from here."""
    if not _there(conn):
        return {**_empty(), "history": []}
    report = _latest(conn)
    pipeline = [{"status": r["status"], "n": r["n"], "oldest": r["oldest"].date().isoformat()}
                for r in fetch_all(conn, PIPELINE_SQL, {})] if (fetch_one(conn, "SELECT to_regclass('analytics.research_hypotheses') IS NOT NULL AS ok", {}) or {}).get("ok") else []
    history: list[dict[str, Any]] = []
    if report is not None:
        history = [{"day": r["day"].isoformat(), "built_at": r["built_at"].isoformat(), "totals": r["totals"], "sample": r["sample"], "by_rung": r["by_rung"]}
                   for r in fetch_all(conn, HISTORY_SQL, {"n": 30})]
    p = {} if report is None else report["payload"].get("patterns", {})
    return {"version": VERSION, "available": True, "no_data": None if report is not None else "sin dato", "latest_report": _report_ref(report),
            "ladder": ["observacion", "hipotesis", "experimento_preinscrito", "evaluacion_prospectiva", "muestra_suficiente", "promover_o_descartar"],
            "by_rung": p.get("by_rung", {}), "sample": None if report is None else report["payload"].get("sample"), "history": history,
            "pipeline": pipeline, "thresholds": {"clusters_observation": patterns.MIN_CLUSTERS_OBSERVATION, "clusters_test": patterns.MIN_CLUSTERS_TEST,
                                                  "days": patterns.MIN_DAYS, "alpha": patterns.ALPHA},
            "caution": "Observación temprana no es evidencia. Se promueve o descarta solo con muestra suficiente, ajuste por comparaciones múltiples y la firma del dueño."}


def calibration(conn: Conn, *, frm: date | None, to: date | None, eligible: bool | None) -> dict[str, Any]:
    """The joint probability the generator gave against what happened, in bins, over the settled combinations that have one; and the plan's
    criterion (at most two points of optimism) with its sample. Combinations without a joint probability are not here: they are counted."""
    if not _there(conn):
        return {**_empty(), "bins": []}
    rows = fetch_all(conn, ROWS_SQL, {**_filters(frm=frm, to=to, eligible=eligible), "cap": MAX_ROWS})
    done = [r for r in rows if r["result"] in ("won", "lost", "partial_void") and r["p_joint"] is not None]
    bins: list[dict[str, Any]] = []
    for low, high in BINS:
        inside = [r for r in done if low <= r["p_joint"] < high]
        hits = sum(1 for r in inside if r["profit_units"] > 0)
        p_mean = sum(r["p_joint"] for r in inside) / len(inside) if inside else None
        bins.append({"from": low, "to": min(high, 1.0), "n": len(inside), "p_joint_mean": None if p_mean is None else round(p_mean, 4),
                     "hit_rate": round(hits / len(inside), 4) if inside else None, "hit_rate_ci95": ev.wilson(hits, len(inside)),
                     "sample": ev.sample_status(len(inside), *ev.effective(inside))})
    g = ev.group(done, (("all", True),))
    ok = None if g.optimism_pp is None or g.sample != "suficiente" else g.optimism_pp <= OPTIMISM_LIMIT_PP
    return {"version": VERSION, "available": True, "no_data": None if done else "sin dato", "n": len(done),
            "without_joint_probability": sum(1 for r in rows if r["p_joint"] is None and r["result"] is not None),
            "bins": bins, "optimism_pp": g.optimism_pp, "brier": g.brier,
            "criterion": {"max_optimism_pp": OPTIMISM_LIMIT_PP, "meets": ok, "reason": None if ok is not None else g.sample,
                          "settled_clusters": g.settled_clusters, "days_settled": g.days_settled, "minimums": ev.minimums()},
            "risk": {"roi_per_unit": g.roi, "roi_ci95": g.roi_ci, "note": "retorno hipotético por unidad nominal; no es dinero ganado"}}


def health(conn: Conn, *, at: datetime) -> dict[str, Any]:
    """Resources and health: the switch, the waves of the last week (time, stopped by), the backlog to settle and the space the tables take."""
    state = {"switch": switch.SWITCH, "mode": switch.mode()}
    if not _there(conn):
        return {**_empty(), "state": state}
    h = fetch_one(conn, HEALTH_SQL, {"since": at - timedelta(days=7)}) or {}
    t = fetch_one(conn, TOTALS_SQL, {"due": at - switch.SETTLE_AFTER}) or {}
    total = sum(int(h.get(k) or 0) for k in ("combos_bytes", "legs_bytes", "waves_bytes", "settlements_bytes"))
    return {"version": VERSION, "available": True, "state": state,
            "waves": {k: h.get(k) for k in ("waves_7d", "avg_seconds", "max_seconds", "stopped_by_time", "last_wave_at")},
            "budgets": {"max_combos": generator.Budget().max_combos, "max_pool": generator.Budget().max_pool, "max_seconds": generator.Budget().max_seconds},
            "backlog": {"unsettled_overdue": t.get("overdue")},
            "storage": {"total_bytes": total, "combos_bytes": h.get("combos_bytes"), "legs_bytes": h.get("legs_bytes"),
                        "waves_bytes": h.get("waves_bytes"), "settlements_bytes": h.get("settlements_bytes")}}
