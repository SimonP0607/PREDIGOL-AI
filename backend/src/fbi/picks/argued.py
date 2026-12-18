"""The pick of the day chosen by its argument: ``daily-set-v8`` (IA-477; the owner's order of 17 Dec 2026, Plan Maestro §10). Born OFF.

WHY. Read in production on 17 Dec 2026 (reading only) over the 326 picks of the day of the owner's preview, 11 Oct - 17 Dec, chosen by
``daily-set-v5`` - the selections where the RAW model is furthest above the market, by pessimistic growth:

* they won 41.0 % where the raw model said 55.7 % and the market 42.0 %: what happened follows the market, not the model (-18.4 units);
* against the last de-vigged consensus before kick-off they were worth 3.1 % less than the price frozen with each (standard error 0.3;
  70 of the 326 were worth more than their price): the market moved against them, the opposite of being ahead of the news;
* 209 were priced 2.20-3.00 (35.1 % won, -20.1 u) and 111 priced 1.50-2.20 (52.7 % won, -0.6 u);
* Intelligence's own decision layer (the calibrated probability and ten filters) had 274 of the 326 as RECHAZADO; and a selection whose
  review said REJECT for the news against it, or whose explanation held no fact in its favour («Datos insuficientes para explicar esta
  selección»), was still a pick of the day: the review acts only when enforced and the set never read the explanation.

The owner's rule (Plan Maestro, §10): quality and arguments before odds or quantity; 1.30-2.20 first; 2.20-3.00 only with concrete
evidence; above 3.00 is research material; a pick says what backs it, what news there is and what contradicts it; no day owes a pick.

WHAT IT DOES. With ``FBI_DAY_PICKS_RULE=argued`` the EVALUATION set of the day - the owner's preview, labelled «En evaluación»; never the
set a reader is shown, which stays ``daily-set-v5`` over qualified picks alone - is chosen from the same candidates, stage by stage, and
every stop has a name (``calibrated``, ``gated``, ``stop_of``):

    figure      PrediGol Intelligence decided the selection and has a CALIBRATED probability for it (``intel.decisions.p_cal``): the
                number the pick is judged with, frozen with and shown with. No calibrated probability, no pick.
    decision    none of the decision's own stops (``DECISION_STOPS``: the data, the model, the market, a key absence on the chosen
                side, a review against). ``ev_cal_below`` and ``edge_not_validated`` are NOT stops: the first is judged here at the
                price of now, the second is why the set is «en evaluación»; nor is ``risk`` (see ``DECISION_STOPS``).
    value       the value gate of every pick of the day (``fbi.parlays.engine.assess``) with the calibrated probability at the best
                price NOW: two houses or more, at most three hours old, not an outlier, and worth more than its fair price.
    band        1.30-2.20 (``A``); above 2.20 up to 3.00 (``B``) only with a piece of news in its favour, confirmed or probable; under
                1.30 or above 3.00 it is not a pick of the day.
    research    the match had its pass of the day and the web was searched in it; the day was read whole (``context-v2``); the newest
                review of the selection is neither REJECT nor DOWNGRADE.
    argument    an explanation kept for the selection with a football fact in its favour that a reader can be told
                (``fbi.picks.why``), and none of ``EXPLANATION_STOPS``.
    news        no piece of news against the chosen side, confirmed or probable (``fbi.picks.news_link``).
    weight      what is in its favour weighs more than what is against it (``score`` of ``MIN_SCORE`` or more): one fact in favour with
                a contrary fact beside it, and no news in favour, is not a pick of the day.

THE ORDER (``order_key``): band A before B; the owner's competitions first (``fbi.intel.day_priority``); then the size of the argument
(``score``: the facts in favour, plus the news in favour, minus a contrary fact); then the calibrated expected value. Five at most, one per
match, two per competition; never padded: a day with none has none.

WHAT IT IS NOT. A claim of profit: nothing here has been shown to beat the market, which is why the set stays in evaluation and is measured
by its protocol (``fbi.research.protocol``, SA-IA477-PICKS: the value against the near-close price first, the hit rate against the market's
probability second, on a sample fixed beforehand). It changes no probability, model, calibrator, threshold of a gate or decision, and it
enforces nothing for a reader: ``FBI_AI_MODE`` and ``FBI_PICKS_SOURCE`` are untouched.

A failure of any read here leaves the evaluation set as it is for that pass (logged, ``daily.argued_failed``): it never falls back to the
rule before it and it never stops the pipeline.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Final, Literal

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.intel.day_priority import VERSION as PRIORITY_VERSION
from fbi.intel.day_priority import group_of
from fbi.parlays.engine import GateConfig, Leg, assess
from fbi.picks.daily import (
    CONTEXT,
    HORIZON,
    MAX_ITEMS,
    RISK,
    AiView,
    Ranked,
    ai_view,
    candidate_of,
    frozen_inputs,
    insert_item,
    load_candidates,
    product_day,
    set_id_of,
    single_elg,
    stage_of,
)
from fbi.picks.why import SIN_RESPALDO, argument_size, why_short_of

log = structlog.get_logger(__name__)

RULE_VERSION: Final = "daily-set-v8"
SWITCH: Final = "FBI_DAY_PICKS_RULE"
ARGUED: Final = "argued"
"""The word that turns the rule on; anything else (and no word) is the rule before it, ``daily-set-v5``."""
SOURCE: Final = "evaluation"
"""The only set this rule chooses: the owner's preview."""

BAND_A: Final = (Decimal("1.30"), Decimal("2.20"))
"""The owner's first range (Plan Maestro, §10.1), both ends inside."""
Band = Literal["A", "B"]
MAX_PER_COMPETITION: Final = 2
"""As PrediGol Intelligence's own day (``fbi.intel.decision.MAX_PER_COMPETITION``): five picks of one league are one opinion."""
DECISION_STOPS: Final = frozenset({
    "data", "model", "no_price", "thin_market", "price_outlier", "not_calibrated", "ev_unknown", "context_stop", "key_absence_confirmed",
    "key_absence_reported", "ai_reject", "ai_downgrade"})
"""The reasons of a decision (``fbi.intel.state_v2.REASON_EFFECT``) that keep its selection from being a pick of the day. Not here, on
purpose: ``ev_cal_below`` (judged here at the price of now), ``price_stale`` and ``price_not_fresh`` (the value gate reads the price of
now), ``edge_not_validated`` (the reason the set is in evaluation), ``correlated_same_match`` (the set holds one pick per match) and
``risk``. Of the three things ``risk`` means (``fbi.intel.decision``, filter 7), a price above 3.00 is the band's stop and a calibrated
probability under 0.30 cannot be worth a price of 3.00 or less; what is left is the RAW model's interval being wider than 25 points, which
is the rule and not the exception - read on 17 Dec 2026 over the next day's decisions, 173 of the 195 priced 1.30-3.00 (median width 35
points) - and is not the doubt of the calibrated figure this rule judges with (IA-476)."""
EXPLANATION_STOPS: Final = frozenset({"revision_la_rebaja", "datos_viejos"})
"""The conflicts of a kept explanation (``fbi.chronicle.pick_explanation``) that stop it. ``cifra_distinta`` and ``modelos_en_desacuerdo``
are about the raw figure the scan chose the selection with; this rule judges and shows the calibrated one."""
REVIEW_STOPS: Final = frozenset({"REJECT", "DOWNGRADE"})
NEWS_LEVELS: Final = frozenset({"confirmada", "probable"})
"""The levels of a piece of news that count for or against a pick (``fbi.picks.news_link.LEVEL``): a rumour is told, never counted."""
MAX_NEWS_IN_SCORE: Final = 2
MIN_SCORE: Final = 1
"""The least an argument must weigh (``score``) for its selection to be a pick of the day: more in its favour than against it. Read on
17 Dec 2026 over the next day's candidates, the only two selections that passed every other stage each held ONE fact in favour and a
contrary fact of at least its weight («perdió 3 de 15» against «el rival ganó 7 de 8 en casa»): an argument that cancels out is not one."""
CFG: Final = GateConfig(allow_unqualified=True)
"""The value gate of the owner's preview, as ``daily-set-v5`` builds it for the evaluation set."""
Key = tuple[int, str, str, Decimal]


def enabled(env: Mapping[str, str] | None = None) -> bool:
    return (os.environ if env is None else env).get(SWITCH, "").strip().lower() == ARGUED


@dataclass(frozen=True, slots=True)
class Argument:
    """What the kept explanation of a selection holds, as a reader would be told it."""

    verdict: str
    conflicts: tuple[str, ...]
    facts: int
    """Football facts in its favour that can be told (``fbi.picks.why.argument_size``)."""
    contrary: bool
    why: str | None
    """The card's sentence (``why_short_of``), or None when nothing in its favour can be told."""
    pick_id: int
    """The pick the explanation was kept for (the newest of the selection)."""


@dataclass(frozen=True, slots=True)
class News:
    """The news of the match as they bear on the selection (``fbi.picks.news_link``), confirmed or probable only."""

    confirms: int = 0
    risks: int = 0
    told: int = 0
    """Every piece of news of the match a reader may be told, whatever it says to the selection."""


@dataclass(frozen=True, slots=True)
class Option:
    """A selection that passed every stage: what the day chooses from."""

    ranked: Ranked
    band: Band
    group: int
    score: int
    argument: Argument
    news: News
    decision: Mapping[str, Any]
    p_raw: Decimal

    @property
    def fixture_id(self) -> int:
        return self.ranked.leg.candidate.fixture_id

    @property
    def competition_id(self) -> int:
        return int(self.ranked.row["competition_id"])


def band_of(price: Decimal) -> Band | None:
    """The band of a price: ``A`` 1.30-2.20, ``B`` above 2.20 up to the cap of risk-v1 (3.00); None outside both. Pure."""
    if BAND_A[0] <= price <= BAND_A[1]:
        return "A"
    cap = RISK.max_odds
    return "B" if price > BAND_A[1] and (cap is None or price <= cap) else None


def score(argument: Argument, news: News) -> int:
    """The size of the argument: the facts in favour, plus the news in favour (two at most), minus a contrary fact. Pure. An order among
    selections that already passed every stage - never a probability and never a reason to pass one."""
    return argument.facts + min(news.confirms, MAX_NEWS_IN_SCORE) - (1 if argument.contrary else 0)


def _key(r: Mapping[str, Any]) -> Key:
    return (int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))


def calibrated(rows: Sequence[Mapping[str, Any]], decisions: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, Any]], Counter[str]]:
    """The candidate rows PrediGol Intelligence decided with a calibrated probability and no stop of its own: ``p_model`` becomes the
    calibrated probability (so the value gate judges it and the item freezes it), the raw one stays under ``p_raw`` and the decision
    under ``decision``. The low end is the lower of the model's own and the calibrated figure. Pure. Returns (rows, why the others stopped)."""
    by_selection = {_key(d): d for d in decisions}
    out: list[dict[str, Any]] = []
    stops: Counter[str] = Counter()
    for r in rows:
        d = by_selection.get(_key(r))
        if d is None:
            stops["not_decided"] += 1
            continue
        if d["p_cal"] is None:
            stops["not_calibrated"] += 1
            continue
        hard = sorted(set(d["reasons"] or ()) & DECISION_STOPS)
        if hard:
            stops[f"decision_{hard[0]}"] += 1
            continue
        raw, p_cal = Decimal(str(r["p_model"])), Decimal(str(d["p_cal"]))
        low = p_cal if r.get("p_low") is None else min(Decimal(str(r["p_low"])), p_cal)
        out.append(dict(r) | {"p_model": p_cal, "p_low": low, "p_raw": raw, "decision": d})
    return out, stops


def gated(rows: Sequence[Mapping[str, Any]], *, at: datetime) -> tuple[list[tuple[Ranked, Band]], Counter[str]]:
    """The calibrated rows through the value gate at the price of now, inside the 24-hour window and inside a band: one per selection
    (its newest pick). Pure. Returns (what passed with its band, why the others stopped)."""
    best: dict[Key, tuple[Ranked, Band]] = {}
    stops: Counter[str] = Counter()
    for r in sorted(rows, key=lambda x: -int(x["pick_id"])):
        if _key(r) in best:
            continue
        row = dict(r)
        verdict = assess(candidate_of(row), at, CFG)
        if not isinstance(verdict, Leg):
            stops[str(verdict.value)] += 1
            continue
        c = verdict.candidate
        assert c.price is not None
        if stage_of((c.kickoff_at - at).total_seconds() / 60) is None:
            stops["outside_window"] += 1
            continue
        band = band_of(c.price)
        if band is None:
            stops["odds_below_band" if c.price < BAND_A[0] else "odds_above_cap"] += 1
            continue
        low = Decimal(row["p_low"])
        best[_key(r)] = (Ranked(verdict, row, low, single_elg(c.price, low, c.p_push)), band)
    return list(best.values()), stops


def stop_of(x: Ranked, band: Band, *, ai: AiView, argument: Argument | None, news: News) -> str | None:
    """The first stage of research, argument and news a selection fails; None when it is an option of the day. Pure."""
    if ai.mode == "off":
        return "ai_off"
    context = CONTEXT.stop(x, ai)
    if context is not None:
        return context
    if ai.decision(x) in REVIEW_STOPS:
        return "review_against"
    if x.leg.candidate.fixture_id not in ai.searched:
        return "not_searched"
    if argument is None:
        return "no_explanation"
    if argument.verdict == SIN_RESPALDO or argument.facts == 0 or argument.why is None:
        return "no_fact_in_favour"
    blocking = sorted(set(argument.conflicts) & EXPLANATION_STOPS)
    if blocking:
        return f"explanation_{blocking[0]}"
    if news.risks:
        return "news_against"
    if band == "B" and news.confirms == 0:
        return "band_b_without_news"
    if score(argument, news) < MIN_SCORE:
        return "argument_offset"
    return None


def order_key(o: Option) -> tuple[int, int, int, Decimal, datetime, int]:
    c = o.ranked.leg.candidate
    return (0 if o.band == "A" else 1, o.group, -o.score, -o.ranked.leg.ev, c.kickoff_at, c.pick_id)


def choose(options: Sequence[Option], *, fixtures: set[int], competitions: Counter[int], room: int) -> list[Option]:
    """The options the day takes, in order: one per match, ``MAX_PER_COMPETITION`` per competition, ``room`` at most. ``fixtures`` and
    ``competitions`` are what the day's set already holds. Pure: nothing given is changed."""
    seen, per = set(fixtures), Counter(competitions)
    out: list[Option] = []
    for o in sorted(options, key=order_key):
        if len(out) >= room:
            break
        if o.fixture_id in seen or per[o.competition_id] >= MAX_PER_COMPETITION:
            continue
        out.append(o)
        seen.add(o.fixture_id)
        per[o.competition_id] += 1
    return out


EXPLANATIONS_SQL: Final = """
SELECT DISTINCT ON (q.fixture_id, q.market_key, q.selection, q.line) q.fixture_id, q.market_key, q.selection, q.line, e.pick_id, e.verdict,
       e.conflicts, e.explanation
  FROM ai.pick_explanations e JOIN picks.picks q ON q.id = e.pick_id
 WHERE q.fixture_id = ANY(%(fixtures)s) AND e.built_at <= %(at)s
 ORDER BY q.fixture_id, q.market_key, q.selection, q.line, e.built_at DESC, e.pick_id DESC
"""
"""The newest explanation kept for each selection of these matches as of ``at`` (``fbi.api.services.pick_why.KEPT_SQL`` reads the same
one for the card: the explanation is about the selection, built before its match)."""
LEAGUES_SQL: Final = "SELECT id, provider_league_id FROM core.competitions WHERE id = ANY(%(ids)s)"
TAKEN_SQL: Final = """
SELECT s.id AS set_id, i.fixture_id, cs.competition_id
  FROM picks.daily_sets s LEFT JOIN picks.daily_set_items i ON i.set_id = s.id
  LEFT JOIN core.fixtures f ON f.id = i.fixture_id LEFT JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE s.day = %(day)s AND s.source = %(source)s
"""


def arguments(conn: psycopg.Connection[Any], fixtures: Sequence[int], *, at: datetime) -> dict[Key, Argument]:
    """The kept explanation of each selection of these matches, read as its argument."""
    if not fixtures:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(EXPLANATIONS_SQL, {"fixtures": sorted(set(fixtures)), "at": at})
        rows = cur.fetchall()
    out: dict[Key, Argument] = {}
    for r in rows:
        explanation = r["explanation"] or {}
        facts, contrary = argument_size(explanation)
        why = why_short_of(explanation)
        out[_key(r)] = Argument(str(r["verdict"]), tuple(str(c) for c in r["conflicts"] or ()), facts, contrary,
                                None if why is None else str(why["es"]), int(r["pick_id"]))
    return out


def news_of(conn: psycopg.Connection[Any], ranked: Sequence[Ranked], *, at: datetime) -> dict[Key, News]:
    """What the news of each match say to each of these selections: the same news and the same link the card shows
    (``fbi.api.services.pick_why``), every one of them and not only the newest six."""
    from fbi.api.services import pick_why

    items = pick_why.news_of(conn, (x.leg.candidate.fixture_id for x in ranked), at=at, limit=None)
    out: dict[Key, News] = {}
    for x in ranked:
        c = x.leg.candidate
        linked = pick_why.linked(c.market_key, c.selection, items.get(c.fixture_id, []))
        counted = [n for n in linked if n["level"] in NEWS_LEVELS]
        out[c.selection_key] = News(confirms=sum(1 for n in counted if n["relation"] == "confirma"),
                                    risks=sum(1 for n in counted if n["relation"] == "riesgo"), told=len(linked))
    return out


def groups_of(conn: psycopg.Connection[Any], competition_ids: Sequence[int]) -> dict[int, int]:
    """The owner's priority group of each competition (``comp-priority-v1``)."""
    if not competition_ids:
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LEAGUES_SQL, {"ids": sorted(set(competition_ids))})
        return {int(r["id"]): group_of(r["provider_league_id"]) for r in cur.fetchall()}


@dataclass(frozen=True, slots=True)
class Read:
    """One reading of the candidates of the next 24 hours by this rule."""

    options: tuple[Option, ...]
    ai: AiView
    stops: Mapping[str, int]
    """Why the selections that are not options stopped, by its first stop."""
    candidates: int


def read(conn: psycopg.Connection[Any], *, at: datetime) -> Read:
    """Every stage over the candidates of the next 24 hours. Reading only."""
    from fbi.api.repositories import product as repo

    rows = load_candidates(conn, at=at, until=at + HORIZON, include_shadow=True)
    decisions = repo.intel_decisions(conn, fixture_ids=[int(r["fixture_id"]) for r in rows], now=at)
    kept, stops = calibrated(rows, decisions)
    passed, gate_stops = gated(kept, at=at)
    stops.update(gate_stops)
    ranked = [x for x, _ in passed]
    ai = ai_view(conn, ranked, at=at)
    fixtures = sorted({x.leg.candidate.fixture_id for x in ranked})
    known = arguments(conn, fixtures, at=at)
    news = news_of(conn, ranked, at=at)
    groups = groups_of(conn, [int(x.row["competition_id"]) for x in ranked])
    options: list[Option] = []
    for x, band in passed:
        key = x.leg.candidate.selection_key
        argument, told = known.get(key), news.get(key, News())
        why = stop_of(x, band, ai=ai, argument=argument, news=told)
        if why is not None:
            stops[why] += 1
            continue
        assert argument is not None
        options.append(Option(x, band, groups.get(int(x.row["competition_id"]), group_of(None)), score(argument, told), argument, told,
                              x.row["decision"], Decimal(x.row["p_raw"])))
    return Read(tuple(sorted(options, key=order_key)), ai, dict(stops), len(rows))


def frozen(o: Option, *, at: datetime, ai: AiView) -> dict[str, Any]:
    """What the item freezes: the inputs every pick of the day freezes (``fbi.picks.daily.frozen_inputs``, with the calibrated
    probability as ``p_model``) and, under ``argued``, what this rule read to choose it."""
    d = o.decision
    base = frozen_inputs(o.ranked, at=at, source=SOURCE, rule=RULE_VERSION, ai=ai)
    return base | {"argued": {
        "p_raw": str(o.p_raw), "p_cal": str(o.ranked.leg.candidate.p_model), "band": o.band, "group": o.group,
        "priority_version": PRIORITY_VERSION, "score": o.score, "facts": o.argument.facts, "contrary": o.argument.contrary,
        "why": o.argument.why, "explanation": {"pick_id": o.argument.pick_id, "verdict": o.argument.verdict,
                                               "conflicts": list(o.argument.conflicts)},
        "news": {"confirma": o.news.confirms, "riesgo": o.news.risks, "contadas": sorted(NEWS_LEVELS), "del_partido": o.news.told},
        "decision": {"id": int(d["id"]), "state": d["state"], "reasons": list(d["reasons"] or ()), "known_at": d["known_at"].isoformat(),
                     "checkpoint": d["checkpoint"]}}}


def taken(conn: psycopg.Connection[Any], day: date) -> tuple[int | None, set[int], Counter[int]]:
    """(the day's evaluation set, the matches it holds, how many picks of each competition it holds)."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(TAKEN_SQL, {"day": day, "source": SOURCE})
        rows = cur.fetchall()
    held = [r for r in rows if r["fixture_id"] is not None]
    return (int(rows[0]["set_id"]) if rows else None, {int(r["fixture_id"]) for r in held},
            Counter(int(r["competition_id"]) for r in held))


def build(conn: psycopg.Connection[Any], *, at: datetime) -> tuple[int, int]:
    """Add to today's evaluation set what this rule now chooses. Idempotent; never removes. Returns (sets created, items added)."""
    got = read(conn, at=at)
    by_day: dict[date, list[Option]] = {}
    for o in got.options:
        by_day.setdefault(product_day(o.ranked.leg.candidate.kickoff_at), []).append(o)
    created = added = 0
    for day, options in sorted(by_day.items()):
        set_id, fixtures, competitions = taken(conn, day)
        chosen = choose(options, fixtures=fixtures, competitions=competitions, room=MAX_ITEMS - len(fixtures))
        if not chosen:
            continue
        if set_id is None:
            set_id, created = set_id_of(conn, day, SOURCE, at, rule=RULE_VERSION), created + 1
        with conn.cursor() as cur:
            for n, o in enumerate(chosen, start=len(fixtures) + 1):
                added += insert_item(cur, set_id=set_id, rank=n, x=o.ranked, at=at, inputs=Jsonb(frozen(o, at=at, ai=got.ai)))
            cur.execute("UPDATE picks.daily_sets SET updated_at = %s WHERE id = %s", (at, set_id))
    log.info("daily.argued", rule=RULE_VERSION, candidates=got.candidates, options=len(got.options), added=added,
             stops=dict(sorted(got.stops.items())))
    return created, added


__all__ = ["ARGUED", "BAND_A", "DECISION_STOPS", "EXPLANATION_STOPS", "MAX_PER_COMPETITION", "MIN_SCORE", "NEWS_LEVELS", "REVIEW_STOPS", "RULE_VERSION",
           "SWITCH", "Argument", "News", "Option", "Read", "arguments", "band_of", "build", "calibrated", "choose", "enabled", "frozen",
           "gated", "groups_of", "news_of", "order_key", "read", "score", "stop_of", "taken"]
