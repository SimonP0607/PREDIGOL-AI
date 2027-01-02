"""C-14 served (plan EA, EA-201): the three marks of every price in force of a match. Read only; nothing is fitted here.

* the prices are the ones ``/matches/{id}/markets/catalog`` shows (``read_in_force`` + ``unify``), grouped by the same key;
* the catalogue's state of each market is IA-070's (``load_catalogue``);
* the model: the figure the page of the match states to a reader (``forecast.stated_rows``: ``forecast-v1``, or the set that takes its place when
  it is not calibrated, UX-504), ONLY on an ``evaluable`` market, ONLY a calibrated figure (IA-394) and while ``FBI_FORECAST_USERS`` lets readers
  see the forecast; the owner also gets ``model_shadow`` - ``family-v1`` or ``forecast-v1`` on a market still in calibration, or a figure not
  calibrated;
* the lines (IA-571, ``FBI_READER_LINES``): every other price whose line was measured against matches already played and passed carries the
  one figure ``fbi.api.services.reader_lines`` gives it, whatever the state of its market - the state says whether the market can be offered,
  the measurement whether its figure may be read;
* the implied probability: per house, the margin taken out of its prices of one line by Shin's method (IA-573; a double chance keeps its
  proportional share of two), then the mean over the houses that price the whole line;
* the history: the selection settled by its rule (``settle_numbers``) on the last ``HISTORY`` matches of the home side at home and of
  the away side away, before the kick-off.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from functools import partial
from typing import Any, Final, cast

from fbi.api.cache import shared
from fbi.api.contracts.intelligence.base import Freshness, ItemList, Missing, Probability
from fbi.api.contracts.intelligence.market_probs import (
    HistoryMark,
    Implied,
    MarketMarksPrivate,
    MarketProbs,
    MarketProbsPrivate,
    ParlayFlag,
    SelectionMarksPrivate,
    SettlementRule,
    WhoPlays,
)
from fbi.api.contracts.intelligence.projection import to_public
from fbi.api.contracts.intelligence.stats_profile import Ref
from fbi.api.envelope import Envelope, ok
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import reader_lines
from fbi.api.services.forecast import (
    CALIBRATED,
    FAMILY_VERSION,
    VERSION,
    stated_rows,
    users_may_see,
)
from fbi.api.services.market_status import MarketCatalogue, load_catalogue
from fbi.api.switches import (
    market_probs_on,
    parlay_markets_v2_on,
    reader_lines_on,
    score_markets_on,
)
from fbi.core.clock import now
from fbi.market import coherence
from fbi.market.catalogue import market_key_for
from fbi.market.eligibility import Verdict, spec_for_key, verdict
from fbi.market.in_force import book as book_in_force
from fbi.market.in_force import group_key, implied, unify
from fbi.market.price_glossary import FAIR_PRICE_HOUSES
from fbi.market.rule_text import TEXT_BY_KEY
from fbi.market.rules import rule_for
from fbi.market.settle_coverage import SeasonCoverage
from fbi.odds.quote_current import CurrentQuote, market_key
from fbi.odds.quote_taxonomy import spec_for
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status
from fbi.statmath import formulas as fx
from fbi.userdata.records import Beside, MarketPolicy, outlier_price

HISTORY: Final = 10
CACHE_SECONDS: Final = 60

FIXTURE_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, th.name AS home_name, ta.name AS away_name
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.id = %(f)s
"""
SIDE_IDS_SQL: Final = """
SELECT f.id FROM core.fixtures f
 WHERE {column} = %(team)s AND f.kickoff_at < %(kickoff)s AND f.status_group = 'finished'
 ORDER BY f.kickoff_at DESC LIMIT %(slack)s
"""
SIDE_HISTORY_SQL: Final = """
SELECT o.* FROM market.fixture_outcomes o
 WHERE o.fixture_id = ANY(%(ids)s::bigint[]) AND o.goals_ft_home IS NOT NULL
 ORDER BY o.kickoff_at DESC LIMIT %(n)s
"""
HISTORY_SLACK: Final = 5
"""Finished matches read per match wanted: the first ones of a team without a score (a view row needs a result) do not leave the history short."""
FORECASTS_SQL: Final = """
WITH last AS (
    SELECT version, market_key, line, max(known_at) AS k
      FROM models.match_forecasts
     WHERE fixture_id = %(f)s AND version = ANY(%(versions)s) AND known_at <= %(at)s
     GROUP BY 1, 2, 3
)
SELECT x.version, x.market_key, x.line, x.selection, x.calibration, x.known_at, x.p, x.p_lo, x.p_hi, x.figure_label
  FROM models.match_forecasts x
  JOIN last l ON l.version = x.version AND l.market_key = x.market_key AND l.line = x.line AND l.k = x.known_at
 WHERE x.fixture_id = %(f)s
"""

ForecastKey = tuple[str, str, Decimal]


def _missing(reason: str) -> Missing:
    return Missing.model_validate({"missing_reason": reason})


def side_history(conn: Conn, column: str, team: int, kickoff: datetime) -> list[dict[str, Any]]:
    """The last ``HISTORY`` finished matches of a team on one side, before ``kickoff``, with every figure a rule reads (BE-115).

    Two steps on purpose: the team's own matches by its index first (a few ids), then the view of outcomes ONLY for those ids. One
    statement joining the view to ``core.fixtures`` made the planner compute the whole view (some 243,000 finished matches, 20 s) for a
    team with fewer than ``HISTORY`` matches - every team of a competition added this week - and the shadow of the availability matrix
    (PM-02-06) ran out of its 25 minutes. The result is the same rows in the same order."""
    ids = [int(r["id"]) for r in fetch_all(conn, SIDE_IDS_SQL.format(column=column),
                                           {"team": team, "kickoff": kickoff, "slack": HISTORY * HISTORY_SLACK})]
    if not ids:
        return []
    return fetch_all(conn, SIDE_HISTORY_SQL, {"ids": ids, "n": HISTORY})


def history(rows_home: Sequence[dict[str, Any]], rows_away: Sequence[dict[str, Any]], q: CurrentQuote) -> HistoryMark | Missing:
    spec = spec_for(q.bet_id, q.provider_name)
    rule = rule_for(spec)
    if rule is None:
        return _missing("sin_datos")
    rows = {"match": [*rows_home, *rows_away], "home": list(rows_home), "away": list(rows_away)}.get(q.subject, [])
    hits = n = 0
    for r in rows:
        try:
            status = settle_numbers(rule, q.kind, q.subject, q.selection, q.line, r)
        except ValueError:
            return _missing("sin_datos")
        if status == Status.WIN:
            hits, n = hits + 1, n + 1
        elif status == Status.LOSS:
            n += 1
    if n == 0:
        return _missing("sin_datos")
    pct, lo, hi = fx.wilson_pct(hits, n)
    return HistoryMark(hits=hits, n=n, pct=pct, wilson_low=lo, wilson_high=hi, window="u10_contexto", rule_key=rule.key)


def _probability(row: dict[str, Any], origin: str) -> Probability:
    lo, hi = row.get("p_lo"), row.get("p_hi")
    value = float(row["p"])
    interval: tuple[int, int] | Missing = _missing("sin_datos")
    if lo is not None and hi is not None:
        pct = fx.half_up(value * 100)
        interval = (min(int(fx.half_up(float(lo) * 100)), int(pct)), max(int(fx.half_up(float(hi) * 100)), int(pct)))
    return Probability.of(value, calibration="calibrada" if row.get("calibration") == "CALIBRATED" else "sin_calibrar",
                          as_of=row["known_at"], origin=origin, evaluation=_missing("sin_datos"),
                          evaluation_version=_missing("sin_datos"), interval=interval)


def _forecasts(conn: Conn, fixture_id: int, at: datetime) -> dict[str, dict[ForecastKey, dict[str, Any]]]:
    out: dict[str, dict[ForecastKey, dict[str, Any]]] = {VERSION: {}, FAMILY_VERSION: {}}
    for r in fetch_all(conn, FORECASTS_SQL, {"f": fixture_id, "versions": [VERSION, FAMILY_VERSION], "at": at}):
        out[str(r["version"])][(str(r["market_key"]), str(r["selection"]), Decimal(r["line"]))] = r
    return out


def _said(conn: Conn, fixture_id: int, at: datetime) -> tuple[dict[ForecastKey, dict[str, Any]], reader_lines.ReaderLines | None]:
    """What a reader has beside the prices of a match: what its page states of it and, for every other price, the lines measured against matches played."""
    if not users_may_see():
        return {}, None
    stated = {(str(r["market_key"]), str(r["selection"]), Decimal(r["line"])): r for r in stated_rows(conn, fixture_id, at=at)
              if r["calibration"] == CALIBRATED}  # IA-394: a reader, never uncalibrated
    return stated, reader_lines.read(conn, fixture_id, at=at, stated=list(stated.values())) if reader_lines_on() else None


SINGLE_FIGURE: Final = "forecast-v2"
"""The single figure of every goals market (``fbi.forecasting.single_figure``, AD-B05) - the score matrix's coherent derivations of
draw-no-bet, the team totals and every Asian line (plan EA, EA-307): in the owner's projection only, as ``model_shadow``."""


def _shadow_figures(conn: Conn, fixture_id: int, at: datetime) -> Any:
    from fbi.api.services.match_intelligence import (
        read_figures,  # the private answer only: its import stays lazy
    )

    found, _ = read_figures(conn, fixture_id, at=at)
    return found


def _figure_probability(fig: Any) -> Probability:
    interval: tuple[int, int] | Missing = _missing("sin_datos")
    pct = int(fx.half_up(float(fig.p) * 100))
    if fig.lo is not None and fig.hi is not None:
        interval = (min(int(fx.half_up(float(fig.lo) * 100)), pct), max(int(fx.half_up(float(fig.hi) * 100)), pct))
    return Probability.of(min(1.0, max(0.0, float(fig.p))), calibration="calibrada" if fig.calibration == "CALIBRATED" else "sin_calibrar",
                          as_of=fig.cutoff, origin=SINGLE_FIGURE, evaluation=_missing("sin_datos"),
                          evaluation_version=_missing("sin_datos"), interval=interval)


def _rescaled(p: Probability, value: float) -> Probability:
    """The same figure on other terms (``fbi.market.coherence``): its value and its band scaled alike, its seal kept."""
    value = min(1.0, max(0.0, value))
    pct = int(fx.half_up(value * 100))
    interval: tuple[int, int] | Missing = _missing("sin_datos")
    band = p.interval_pct
    if not isinstance(band, Missing) and p.value > 0:
        factor = value / p.value
        lo, hi = int(fx.half_up(float(band.low) * factor)), int(fx.half_up(float(band.high) * factor))
        interval = (max(0, min(lo, pct)), min(100, max(hi, pct)))
    return Probability.of(value, calibration=p.calibration, as_of=p.as_of, origin=p.origin, evaluation=p.evaluation,
                          evaluation_version=p.evaluation_version, interval=interval)


def _line_probability(fig: reader_lines.Figure) -> Probability:
    """The figure of a measured line (IA-571): already on the terms of the price - what would be given back left out - and with no interval."""
    return Probability.of(fig.p, calibration="calibrada", as_of=fig.as_of, origin=reader_lines.ORIGIN, evaluation=_missing("sin_datos"),
                          evaluation_version=_missing("sin_datos"), interval=_missing("sin_datos"))


def _coherent(kind: str, selections: list[SelectionMarksPrivate]) -> list[SelectionMarksPrivate]:
    """Each model figure on the terms of the implied probability and the history (``fbi.market.coherence.conditional``). The figures of the
    measured lines come on those terms already."""
    if kind not in coherence.PUSH_KINDS:
        return selections
    out = selections
    for field in ("model", "model_shadow"):
        figures = {(s.selection, Decimal(str(s.line))): p for s in out
                   if isinstance(p := getattr(s, field), Probability) and p.origin != reader_lines.ORIGIN}
        if not figures:
            continue
        fixed = coherence.conditional(kind, {k: p.value for k, p in figures.items()})
        rebuilt = []
        for s in out:
            k = (s.selection, Decimal(str(s.line)))
            if k in figures:
                v = fixed.get(k)
                s = s.model_copy(update={field: _missing("sin_datos") if v is None else _rescaled(figures[k], v)})
            rebuilt.append(s)
        out = rebuilt
    return out


def _sum_probability(rows: Sequence[dict[str, Any]], value: float, origin: str) -> Probability:
    """A figure made of several stored ones of one model (a double chance from its outcomes): their seal, the latest time."""
    calibrated = all(r.get("calibration") == "CALIBRATED" for r in rows)
    return Probability.of(value, calibration="calibrada" if calibrated else "sin_calibrar", as_of=max(r["known_at"] for r in rows),
                          origin=origin, evaluation=_missing("sin_datos"), evaluation_version=_missing("sin_datos"),
                          interval=_missing("sin_datos"))


def _one_x_two_unit(cat: MarketCatalogue, family: str, period: str, subject: str) -> str | None:
    for st in cat.statuses.values():
        e = st.entry
        if e.kind == "one_x_two" and e.family == family and e.period == period and e.subject == subject:
            return e.key
    return None


def _age_minutes(captured: datetime, moment: datetime) -> int:
    return max(0, int((moment - captured).total_seconds() // 60))


def _implied(i: tuple[Any, ...], moment: datetime, *, kind: str = "") -> Implied:
    """The consensus of the houses as a figure, the fair odds it is equivalent to and how old it is (RP-10.1). The fair odds is said only when
    three houses at least make the consensus (``price_glossary.FAIR_PRICE_HOUSES``): with one or two, the figure and its houses travel without it."""
    value = float(i[0])
    fair = round(1 / value, 3) if 0 < value < 1 and int(i[1]) >= FAIR_PRICE_HOUSES else None
    return Implied(value=fx.half_up(i[0], 4), pct=fx.pct_int(i[0]), books=i[1], as_of=i[2], reference="consenso_vigente",
                   fair_odds=fair, age_minutes=_age_minutes(i[2], moment),
                   method="proporcional_media_casas" if kind == "double_chance" else "shin_media_casas")


def _who_plays(lines: reader_lines.ReaderLines | None) -> WhoPlays | None:
    """What the figures of the counts know of who plays the match (IA-578)."""
    known = None if lines is None else lines.who_plays
    return None if known is None else WhoPlays(basis=cast(Any, known[0]), as_of=known[1])


def _settlement(rule_key: str | None) -> SettlementRule | None:
    """What the settlement rule of the market says, in both languages, or None when the market has no rule or the rule has no text."""
    text = TEXT_BY_KEY.get(rule_key) if rule_key else None
    if text is None:
        return None
    return SettlementRule(rule=text.key, text_es=text.es, text_en=text.en, may_differ=text.may_differ,
                          differ_es=text.differ_es or None, differ_en=text.differ_en or None)


def _parlay_flag(v: Verdict, top: CurrentQuote, fair: tuple[Any, ...] | None) -> ParlayFlag:
    """What Mi parlay says of a selection now: the rule of its market (``verdict``) and, for one the rule takes, the check of the outlier price the
    server makes when the leg comes in (``fbi.userdata.records.validate_parlay``), on the same two numbers - the best price in force and the
    consensus of the houses, rounded as the server rounds it. Without it the mark said «se puede añadir» for a price the server then refused
    (IA-230: 638 selections of 321 matches on 28-nov-2026, extreme lines; measured by plan PM's shadow of the matrix)."""
    if v.allowed and fair is not None and outlier_price({"best_odds": top.odds, "p_fair": Decimal(str(round(float(fair[0]), 6)))}):
        return ParlayFlag(allowed=False, reason="precio_atipico")
    return ParlayFlag(allowed=v.allowed, reason=cast(Any, v.reason))


def build(conn: Conn, fixture_id: int, *, at: datetime | None = None, catalogue: MarketCatalogue | None = None,
          shadow: bool = False, quotes: Sequence[CurrentQuote] | None = None, histories: bool = True) -> MarketProbsPrivate:
    """``quotes``: the prices in force when the caller has read them already (IA-635: it needs every house's, and the answer has the best);
    ``histories``: False for a caller that reads the figures and not in how many of the last matches a selection was settled."""
    moment = at or now()
    fx_row = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fx_row is None:
        raise ApiError(404, "not_found", "not found")
    if quotes is None:
        book = book_in_force(conn, fixture_id, shown=score_markets_on())
        quotes = unify(book.quotes) if book is not None else []
    cat = catalogue or load_catalogue()
    kickoff: datetime = fx_row["kickoff_at"]
    started = moment >= kickoff
    home_rows = side_history(conn, "f.home_team_id", fx_row["home_team_id"], kickoff) if histories else []
    away_rows = side_history(conn, "f.away_team_id", fx_row["away_team_id"], kickoff) if histories else []
    forecasts = _forecasts(conn, fixture_id, moment)
    figures = _shadow_figures(conn, fixture_id, moment) if shadow else None
    stated, lines = _said(conn, fixture_id, moment)
    switch = parlay_markets_v2_on()
    coverage = SeasonCoverage.of_fixture(cast(Any, conn), fixture_id)
    by_key: dict[str, list[CurrentQuote]] = defaultdict(list)
    for q in quotes:
        by_key[market_key(q.bet_id, q.period, q.subject)].append(q)
    markets: list[MarketMarksPrivate] = []
    for key, rows in sorted(by_key.items()):
        lead = min(rows, key=lambda q: q.bet_id)
        spec = spec_for(lead.bet_id, lead.provider_name)
        status = cat.for_bet(lead.bet_id)
        unit = status.key
        published_key = lead.market_key if lead.period == "FT" and lead.subject == "match" else None
        evaluable = status.state == "evaluable"
        measured_unit = market_key_for(spec)  # the code's key: the catalogue of the last measurement may not have it yet
        family_1x2: dict[str, dict[str, Any]] = {}
        if lead.kind == "double_chance":
            u = _one_x_two_unit(cat, status.entry.family, lead.period, lead.subject)
            if u is not None:
                family_1x2 = {o: r for o in ("Home", "Draw", "Away")
                              if (r := forecasts[FAMILY_VERSION].get((u, o, Decimal(0)))) is not None}
        imp = implied(rows)
        by_sel: dict[tuple[str, Decimal], list[CurrentQuote]] = defaultdict(list)
        for q in rows:
            by_sel[(q.selection, q.line)].append(q)
        selections = []
        origin: str | Missing = _missing("sin_datos")
        for (sel, line), qs in sorted(by_sel.items(), key=lambda kv: (group_key(kv[1][0]), kv[0][0])):
            top = max(qs, key=lambda q: (q.odds, -q.bookmaker_id))
            published = forecasts[VERSION].get((published_key, sel, line)) if published_key else None
            said = stated.get((published_key, sel, line)) if published_key and evaluable else None
            family = forecasts[FAMILY_VERSION].get((unit, sel, line))
            model: Probability | Missing = _missing("sin_datos")
            shadow_p: Probability | Missing = _missing("sin_datos")
            base: str | None = None  # what the figure in ``model`` rests on
            shadow_base: str | None = None  # and the one in ``model_shadow``
            if said is not None:  # what the page states; the set it takes the place of stays the owner's
                origin = VERSION
                model, base = _probability(said, VERSION), said.get("figure_label")
                if published is not None and published.get("calibration") != CALIBRATED:
                    shadow_p, shadow_base = _probability(published, VERSION), published.get("figure_label")
            elif published is not None:
                origin = VERSION
                shadow_p, shadow_base = _probability(published, VERSION), published.get("figure_label")
            elif family is not None and lead.kind == "double_chance":
                # a double chance is two outcomes of three: read from the same model's outcomes, never from a stored figure that
                # does not add up to 2 (fbi.market.coherence)
                parts = coherence.DOUBLE_CHANCE.get(sel, ())
                rows_1x2 = [r for r in (family_1x2.get(o) for o in parts) if r is not None]
                outcomes = {o: float(r["p"]) for o, r in family_1x2.items()}
                value = coherence.double_chance(sel, outcomes.get)
                if value is not None and len(rows_1x2) == 2:
                    origin = FAMILY_VERSION
                    shadow_p = _sum_probability(rows_1x2, value, FAMILY_VERSION)
                    labels = {r.get("figure_label") for r in rows_1x2}
                    shadow_base = labels.pop() if len(labels) == 1 else None
            elif family is not None:
                origin = FAMILY_VERSION
                shadow_p, shadow_base = _probability(family, FAMILY_VERSION), family.get("figure_label")
            if figures is not None and isinstance(shadow_p, Missing) and lead.period == "FT":
                fig = figures.get(unit, sel, line)
                if fig is not None:
                    shadow_p, shadow_base = _figure_probability(fig), fig.base.label
                    if isinstance(origin, Missing):
                        origin = SINGLE_FIGURE
            measured = lines.told(measured_unit, sel, line, float(top.odds)) if lines is not None and measured_unit and isinstance(model, Missing) else None
            if measured is not None:
                model, base = _line_probability(measured), measured.base
                if origin != VERSION:
                    origin = reader_lines.ORIGIN
            i = imp.get((sel, line))
            v = verdict(spec, line=line, books=len({q.bookmaker_id for q in qs}), state=status.state, started=started,
                        switch_on=switch, covered=coverage.covered)
            selections.append(SelectionMarksPrivate(
                selection=sel, line=float(line), best_odds=float(top.odds), bookmaker=top.bookmaker, model=model,
                implied=_implied(i, moment, kind=lead.kind) if i else _missing("sin_datos"),
                history=history(home_rows, away_rows, top), parlay=_parlay_flag(v, top, i),
                model_shadow=shadow_p, figure_base=cast(Any, base), shadow_base=cast(Any, shadow_base),
                best_implied=round(1 / float(top.odds), 4), price_age_minutes=_age_minutes(top.captured_at, moment)))
        selections = _coherent(lead.kind, selections)
        markets.append(MarketMarksPrivate(
            key=key, unit=unit, category=lead.family, kind=lead.kind, period=lead.period, subject=lead.subject,
            state=cast(Any, status.state), state_reason=status.reason, rule_key=status.entry.rule_key or _missing("sin_datos"),
            model_origin=origin, distribution=_missing("sin_datos"), selections=selections,
            distribution_shadow=_missing("sin_datos"), settlement=_settlement(status.entry.rule_key)))
    items = ItemList[MarketMarksPrivate](items=markets) if markets else ItemList[MarketMarksPrivate](items=[], missing_reason="sin_datos")
    return MarketProbsPrivate(
        fixture_id=fixture_id, kickoff_at=kickoff, home=Ref(id=int(fx_row["home_team_id"]), name=str(fx_row["home_name"])),
        away=Ref(id=int(fx_row["away_team_id"]), name=str(fx_row["away_name"])), catalog_version=cat.catalog_version,
        markets=items, freshness=Freshness(generated_at=moment, stale=False), who_plays=_who_plays(lines))


def beside(conn: Conn, fixture_id: int, at: datetime, *, catalogue: MarketCatalogue | None = None) -> Beside:
    """IA-725: what ``build`` writes beside each price of a match, one selection at a time, without reading its prices: the figure Mi parlay adds up
    (``fbi.userdata.records.validate_parlay``). A test holds the two equal on every price of a match."""
    if not market_probs_on():
        return lambda market, selection, line, odds: None
    stated, lines = _said(conn, fixture_id, at)
    cat = catalogue or load_catalogue()

    def figure(market: str, selection: str, line: Decimal, odds: Decimal | None) -> float | None:
        spec = spec_for_key(market)
        if spec is None:
            return None
        said = stated.get((spec.market_key, selection, line)) if spec.market_key and cat.for_bet(spec.bet_id).state == "evaluable" else None
        if said is not None:
            return float(said["p"])
        unit = market_key_for(spec)
        told = None if lines is None or unit is None else lines.told(unit, selection, line, None if odds is None else float(odds))
        return None if told is None else told.p

    return figure


def parlay_policy() -> MarketPolicy:
    """What Mi parlay takes beyond the five (EA-501): ``FBI_PARLAY_MARKETS_V2`` and the catalogue's state of each bet - the same
    inputs that mark a price ``parlay.allowed`` here, so the page never offers what the server refuses - and the figure the page writes beside
    each price (IA-725), and what several selections of one match are as one bet (IA-726)."""
    from fbi.api.services import same_match

    cat = load_catalogue()
    return MarketPolicy(enabled=parlay_markets_v2_on(), state_of=lambda bet_id: cat.for_bet(bet_id).state, beside=partial(beside, catalogue=cat), same_match=same_match.judge)


def without_interval(p: Probability) -> Probability:
    """The same figure with no interval (IA-482). The interval of a stored figure is the model's own, passed through the champion
    calibrator with the price held still (``fbi.api.services.forecast.INTERVAL_FOR_READERS``, IA-476): narrower than the uncertainty of
    the number a reader reads - «56-56 %» beside a 56 - so a reader gets none, here as in the forecast. The owner's projection keeps it."""
    if isinstance(p.interval_pct, Missing):
        return p
    return p.model_copy(update={"interval_pct": _missing("sin_datos")})


def for_reader(answer: MarketProbs) -> MarketProbs:
    """The public C-14 as a reader gets it: every ``model`` figure without its interval. Nothing else changes."""
    if not answer.markets.items:
        return answer
    markets = [m.model_copy(update={"selections": [
        s.model_copy(update={"model": without_interval(s.model)}) if isinstance(s.model, Probability) else s for s in m.selections]})
        for m in answer.markets.items]
    return answer.model_copy(update={"markets": answer.markets.model_copy(update={"items": markets})})


@shared(CACHE_SECONDS)
def _public_cached(conn: Conn, fixture_id: int) -> Envelope[MarketProbs]:
    projected = to_public(build(conn, fixture_id), MarketProbs)
    assert isinstance(projected, MarketProbs)
    return ok(for_reader(projected))


def public(conn: Conn, fixture_id: int) -> Envelope[MarketProbs]:
    if not market_probs_on():
        raise ApiError(404, "not_found", "not found")
    return _public_cached(conn, fixture_id)


def private(conn: Conn, fixture_id: int) -> Envelope[MarketProbsPrivate]:
    return ok(build(conn, fixture_id, shadow=True))
