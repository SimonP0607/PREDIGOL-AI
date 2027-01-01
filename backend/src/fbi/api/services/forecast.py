"""PrediGol's forecast of a match, read for the product and for the Admin Console's preview (plan F5). Reading only.

The forecast is what the worker wrote to ``models.match_forecasts`` (``fbi.forecasting.match_forecast``): a probability, the
interval the model measured around it and whether a champion calibrator was applied. This module only lays it out. It never
computes a probability, never reads a price to make one, and never turns a forecast into a value or a pick.

Who sees what. A user sees the forecast and nothing else - no odds, no edge, no pick - and only once the owner has decided that
users see it (``FBI_FORECAST_USERS``; off until then). The Admin Console's preview (``preview=shadow``) sees the forecast with
its fair odds beside what the decision layer said about the same match (``value``, which needs a price) and the picks frozen for
it (``picks``), so that the three can be told apart.

A READER NEVER GETS AN UNCALIBRATED NUMBER (IA-394; the owner, 15-dec-2026: «NO PUBLICAR PROBABILIDADES SIN CALIBRAR», rule 4 of section 21
of the master plan). A market whose newest set carries no champion calibrator is the model's own number: until 15-dec-2026 a reader saw it
labelled «estimación preliminar»; now only the Admin Console's preview sees it. A match whose markets are all uncalibrated answers, to a
reader, that there is no forecast to show (``not_calibrated``); a list leaves the match without its forecast. Everything that reads the
forecast as a reader sees it - the reading, the chronicle, C-14's marks, C-01's public figures - reads it from here.

THE STABLE SEAL FOR A READER (IA-404, ``FBI_FORECAST_SEAL_READERS``, off by default). ``forecast-v1`` calls a number calibrated only with a price
of 6 hours or less, and the price is captured a few times a day, so in the days before a match many numbers were hidden for the age of their price
alone. With the switch on, in the markets whose stable seal passed AD-B03 v2 (``SEALED``: 1X2 and total goals at 2.5), a set of ``forecast-v1``
that is not calibrated gives way to the stable seal's newest set when that one is: the same model numbers and the same champion calibrator, with the
newest consensus of the last 4 days. A set is taken whole, never mixed, and nothing uncalibrated ever reaches a reader.

THE FIGURES WITH NO PRICE AT ALL (IA-409, ``FBI_FORECAST_NOMARKET_READERS``, off by default). A match with no price in the last 4 days has its
numbers uncalibrated in both versions (basis ``needs_price``): the champion of its market needs a price. AD-B11 (16-dec-2026) passed, for total
goals at 2.5 and both teams to score, a calibrator fitted on every outcome of every match (``outcome-cal-v1``, fitted every day by the worker in
``intel.outcome_calibrators``). With the switch on, in those markets (``NOMARKET``), such a set gives way to the model's numbers calibrated by
that calibrator, when the owner has signed it CHAMPION (``fbi.outcomecal.store.champion``): the same outcomes, without an interval, with basis
``champion`` - the web's sentence for it, «PrediGol corrigió la probabilidad del modelo con partidos ya jugados», is true of it.

THE LEVEL OF EACH LEAGUE (IA-617, AD-B15). That calibrator treats every league alike, and the ones of many goals or few come out off. Where the owner has
signed ``outcome-cal-v2`` (``fbi.outcomecal.levels``) its number takes the place, and with it a reader is also told who wins where no house has a price.
A figure is not said in a league whose last twelve months are off what it says (``levels.quiet``), whichever version it is of.

ONE ACCOUNT OF THE GOALS (IA-624, with ``FBI_READER_LINES``). Both teams to score was put right on its own, by a price of its own: when that price was
six hours old the page said it with none, beside a result and a total that kept theirs, so it moved five points or more in 37 matches of 100 and could
deny them - 54 % for over 2.5 and 43 % for both to score, where the goals that say the first say 58 %. With the switch on, in a match whose
result and total rest on a price, it is read off the goals that say those two (``both_from_the_goals``), as every other bet on the goals is. Measured
on 4,364 matches it says as much as its own figure did and nearer on the whole: 55.5 % said, 55.9 % happened, 54.3 % before.

The families (plan F10: the goals of each half, the corners and the cards) forecast under a version of their own, ``family-v1``: research,
uncalibrated, with no interval. This page never mixes them into the forecast above - that reads ``forecast-v1`` and nothing else - and a
user never gets them: the preview alone gets a section of its own (``families``), and it is null in every other answer.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from fbi.api.contracts.forecast import (
    FamilyLine,
    FamilyMarket,
    ForecastMarket,
    ForecastOutcome,
    MatchForecast,
    PickRow,
    ValueRow,
)
from fbi.api.envelope import DataStatus, Envelope, Section, ok, section, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.family_rules import FAMILIES, rule_of
from fbi.api.switches import pick_ideas_on, reader_lines_on, user_switch
from fbi.core.clock import now
from fbi.core.decision_versions import DECISION_CORE
from fbi.forecasting.figure_base import CALIBRATED_NO_MARKET
from fbi.market import coherence
from fbi.market.reader_lines import line_of
from fbi.market.reader_lines import load as lines_gate
from fbi.outcomecal import levels
from fbi.outcomecal import store as outcome_store
from fbi.outcomecal.levels import Bound
from fbi.outcomecal.store import Stored

VERSION: Final = "forecast-v1"
"""The forecast the worker writes (``fbi.forecasting.match_forecast.VERSION``; a test holds the two equal)."""
NOT_FIT: Final = frozenset({"PRODUCT_ONLY", "INSUFFICIENT"})
"""The competition data classes the worker does not forecast (``match_forecast.NOT_FIT``; a test holds them equal)."""
USERS_SWITCH: Final = "FBI_FORECAST_USERS"
"""Every signed-in account sees the forecast: on since plan UX A9 (the owner approved it), ``FBI_FORECAST_USERS=0`` hides it again
without a deploy (``fbi.api.switches``). The Admin Console's preview does not depend on it. The API needs a restart to read it."""
CALIBRATED: Final = "CALIBRATED"
"""IA-394: the only calibration a reader is shown (``models.match_forecasts.calibration``: a champion calibrator was applied)."""
NOT_CALIBRATED: Final = "not_calibrated"
"""IA-394: why a reader gets no forecast for a match that has one: none of its markets is calibrated."""
MARKET_ORDER: Final = {"1X2": 0, "OU": 1, "BTTS": 2}
MAX_VALUE_ROWS: Final = 200
SEAL_VERSION: Final = "forecast-v1-seal"
"""The stable seal (``fbi.forecasting.seal.SHADOW_VERSION``; a test holds the two equal): the same function and the same model numbers as
``forecast-v1``, calibrated with the newest consensus of the last 4 days instead of one of 6 hours or less (AD-B03)."""
SEAL_SWITCH: Final = "FBI_FORECAST_SEAL_READERS"
"""IA-404: OFF while the line is absent. On, in a market of ``SEALED`` whose newest ``forecast-v1`` set is not calibrated (its price is older than
6 hours), the reader gets the stable seal's newest set when that one is calibrated. The API needs a restart to read it."""
SEALED: Final = frozenset({"1X2", "OU"})
NOMARKET_SWITCH: Final = "FBI_FORECAST_NOMARKET_READERS"
"""IA-409: OFF while the line is absent. On, in a market of ``NOMARKET`` whose newest set has no price at all (``needs_price``), the numbers
calibrated by the signed CHAMPION of ``outcome-cal-v1`` reach a reader (AD-B11)."""
NOMARKET: Final = frozenset({("OU", Decimal("2.5")), ("BTTS", Decimal("0"))})
"""The markets and lines AD-B11 passed among the ones a reader sees (``fbi.outcomecal.store.TARGETS``, branch A; a test holds them equal)."""
NOMARKET_LEVELS: Final = NOMARKET | {("1X2", Decimal("0"))}
"""IA-617: the ones AD-B15 passed with the level of each league (``fbi.outcomecal.store.TARGETS_LEVELS``; a test holds them equal): who wins too."""
NEEDS_PRICE: Final = "needs_price"
"""The markets whose stable seal passed AD-B03 v2 (IA-403, measured on 16-dec-2026: 1X2 and total goals at 2.5; both teams to score did not,
so it keeps the 6-hour rule). A market joins only with its own PASA and the owner's signature."""
FAMILY_SWITCH: Final = "FBI_FAMILY_READERS"
"""IA-479: OFF while the line is absent. On, a reader gets the section ``families`` with the lines of ``family-v1`` the owner signed
(17-dec-2026: the count calibrators of AD-B07, the four of AD-B11 and the eight lines of AD-B14), each with its calibrated number."""
FAMILY_COUNT_LINES: Final[Mapping[str, frozenset[Decimal]]] = {
    "corners_side": frozenset(Decimal(x) for x in ("3.5", "4.5", "5.5", "6.5")),
    "cards_total": frozenset(Decimal(x) for x in ("3.5", "4.5", "5.5")),
    "cards_side": frozenset(Decimal(x) for x in ("1.5", "2.5")),
}
"""The lines of each family of ``count-cal-v1`` a reader gets, calibrated by the family's signed CHAMPION (AD-B07, VALIDADO): the ones
``family-v1`` states among the preregistered ladder. The corners of the whole match are not here: their lines were judged one by one in AD-B14."""
FAMILY_VERIFIED: Final = frozenset({
    ("CORNERS_OU", Decimal("12.5")), ("CORNERS_1X2", Decimal("0")), ("YELLOW_OU", Decimal("2.5")),
    ("YELLOW_OU_HOME", Decimal("1.5")), ("YELLOW_OU_HOME", Decimal("2.5")), ("YELLOW_OU_AWAY", Decimal("1.5"))})
"""AD-B14's «PASA (sin ajuste)» of 16-dec-2026, signed by the owner on 17-dec-2026 («Firmo AD-B14»): the model's own number was measured
against matches already played and needed no correction (``docs/owner/IA_410_CORNERS_Y_AMARILLAS_CON_TODOS_LOS_RESULTADOS.md``). ``basis``
verified. A line joins only with its own PASA and the owner's signature."""
VERIFIED: Final = "verified"
FAMILY_OF_COUNT_KEY: Final[Mapping[str, str]] = {
    "CORNERS_OU_HOME": "corners_side", "CORNERS_OU_AWAY": "corners_side", "CARDS_OU": "cards_total",
    "CARDS_OU_HOME": "cards_side", "CARDS_OU_AWAY": "cards_side"}
"""The family of ``count-cal-v1`` that calibrates each market key a reader gets (``fbi.countcal.calibrator.FAMILY_OF_KEY``; a test holds
them equal). Written here, with ``COUNT_CHAMPIONS_SQL`` and ``count_calibrated``, because ``fbi.countcal`` also holds the private
evaluation of selections and nothing that serves a reader imports it (``tests/unit/test_count_private_evaluation.py``)."""
COUNT_CHAMPIONS_SQL: Final = """
SELECT DISTINCT ON (c.family) c.family, c.params, c.verdict, s.role
  FROM intel.count_calibrator_signatures s JOIN intel.count_calibrators c ON c.id = s.calibrator_id
 WHERE s.at <= %(at)s
 ORDER BY c.family, s.at DESC, s.id DESC
"""
"""The newest signature of each family of counts by ``at`` (the rule of ``fbi.countcal.store.champions``): a family has a champion only
when that signature says CHAMPION and its calibrator's verdict is VALIDADO."""
FAMILY_VERSION: Final = "family-v1"
"""The forecasts of the families of counts (``fbi.families.forecast.VERSION``; a test holds the two equal): the goals of each half, the corners and the
cards. Research and uncalibrated. The forecast of the product never reads them; the Admin Console's preview does, in a section of its own."""

FIXTURE_SQL = """
SELECT f.id, f.kickoff_at, f.status_group,
       (SELECT s.class FROM analytics.competition_data_scores s
         WHERE s.competition_season_id = f.competition_season_id) AS data_class,
       EXISTS (SELECT 1 FROM analytics.fixture_validation v WHERE v.fixture_id = f.id AND v.state = 'QUARANTINED')
              AS quarantined
  FROM core.fixtures f WHERE f.id = %(f)s
"""

FORECAST_SQL = """
WITH last AS (
    SELECT market_key, line, max(known_at) AS k
      FROM models.match_forecasts
     WHERE fixture_id = %(f)s AND version = %(version)s AND known_at <= %(at)s
     GROUP BY 1, 2
)
SELECT x.market_key, x.line, x.family, x.selection, x.model_name, x.calibration, x.basis, x.known_at, x.data_cutoff_ts,
       x.p, x.p_lo, x.p_hi, x.p_model, x.p_market_used, x.figure_label
  FROM models.match_forecasts x JOIN last l ON l.market_key = x.market_key AND l.line = x.line AND l.k = x.known_at
 WHERE x.fixture_id = %(f)s AND x.version = %(version)s
 ORDER BY x.market_key, x.line, x.id
"""
"""The newest set of each market known by ``at``: all the outcomes of a market are written together."""

VALUE_SQL = """
SELECT DISTINCT ON (market_key, selection, line) market_key, selection, line, state, odds, p_cal, p_market, edge_cal,
       ev_cal, reasons, known_at
  FROM intel.decisions WHERE fixture_id = %(f)s AND decision_version = %(decision_version)s
 ORDER BY market_key, selection, line, known_at DESC, id DESC
 LIMIT %(limit)s
"""
"""The value of a price, from the pipeline's decision layer and no other: the rows of the families (``decision-fam-v1``) are research, and a page
that shows what the model sees in a price shows it from the layer that has calibrators, filters it was held to and a stake."""

PICKS_SQL = """
SELECT id, market_key, selection, line, status, mode, market_odds, p_calibrated
  FROM picks.picks WHERE fixture_id = %(f)s ORDER BY id
"""


def users_may_see() -> bool:
    return user_switch(USERS_SWITCH, default=True)


def seal_for_readers() -> bool:
    """IA-404: whether a reader may get the stable seal's set in a market of ``SEALED`` (``FBI_FORECAST_SEAL_READERS``, off by default)."""
    return user_switch(SEAL_SWITCH, default=False)


def nomarket_for_readers() -> bool:
    """IA-409: whether a reader may get the numbers calibrated without a price (``FBI_FORECAST_NOMARKET_READERS``, off by default)."""
    return user_switch(NOMARKET_SWITCH, default=False)


def _calibrated(rows: list[dict[str, Any]] | None) -> bool:
    return bool(rows) and all(r["calibration"] == CALIBRATED for r in rows or ())


def with_seal(current: list[dict[str, Any]], sealed: list[dict[str, Any]], *, key: tuple[str, ...] = ("market_key", "line")
              ) -> list[dict[str, Any]]:
    """The newest sets of ``forecast-v1`` with, in a market of ``SEALED`` whose set is not calibrated, the stable seal's set when that one is
    (pure). A set is replaced whole, never mixed: all the outcomes of a market come from one reading. ``key``: the columns that name a set."""
    def sets(rows: list[dict[str, Any]]) -> dict[tuple[Any, ...], list[dict[str, Any]]]:
        out: dict[tuple[Any, ...], list[dict[str, Any]]] = {}
        for r in rows:
            out.setdefault(tuple(r[k] for k in key), []).append(r)
        return out

    mine, theirs = sets(current), sets(sealed)
    out: list[dict[str, Any]] = []
    for k in [*mine, *(k for k in theirs if k not in mine)]:
        rs, alt = mine.get(k), theirs.get(k)
        market = str((rs or alt or [{}])[0].get("market_key", ""))
        if market in SEALED and not _calibrated(rs) and _calibrated(alt):
            out.extend(alt or ())
        elif rs:
            out.extend(rs)
    return out


def families_for_readers() -> bool:
    """IA-479: whether a reader may get the signed lines of the families (``FBI_FAMILY_READERS``, off by default)."""
    return user_switch(FAMILY_SWITCH, default=False)


def side_of(key: str) -> str | None:
    """Whose count a market key reads: home, away, or None for the whole match."""
    return "home" if key.endswith("_HOME") else "away" if key.endswith("_AWAY") else None


def count_calibrated(p_over: float, a: float, b: float) -> float:
    """``count-cal-v1``: the calibrated probability of «over» from the model's (``fbi.countcal.calibrator.transform``; a test holds them
    equal): the logistic of ``a * logit(p) + b``, with the model's number kept away from 0 and 1."""
    p = min(max(p_over, 1e-6), 1.0 - 1e-6)
    return 1.0 / (1.0 + math.exp(-(a * math.log(p / (1.0 - p)) + b)))


def _count_champions(conn: Conn, at: datetime) -> dict[str, tuple[float, float]]:
    """IA-479: the slope and the shift of the signed CHAMPION of each family of counts at ``at`` (reading only)."""
    out: dict[str, tuple[float, float]] = {}
    for r in fetch_all(conn, COUNT_CHAMPIONS_SQL, {"at": at}):
        params = r["params"] if isinstance(r["params"], Mapping) else {}
        if r["role"] == "CHAMPION" and r["verdict"] == "VALIDADO" and "a" in params and "b" in params:
            out[str(r["family"])] = (float(params["a"]), float(params["b"]))
    return out


def signed_family_sets(rows: list[dict[str, Any]], *, counts: Mapping[str, tuple[float, float]],
                       outcomes: Mapping[tuple[str, Decimal], Stored]) -> list[dict[str, Any]]:
    """IA-479: of the newest sets of ``family-v1``, the ones a reader may see, each with its calibrated number and no interval (pure). In this
    order: the signed CHAMPION of ``outcome-cal-v1`` for that very market and line; the signed CHAMPION of ``count-cal-v1`` for a line of
    ``FAMILY_COUNT_LINES`` (it maps the model's «over»; «under» is the rest); a line of ``FAMILY_VERIFIED`` as the model stated it. Every
    other set is left out: a reader is never given a number nobody calibrated."""
    sets: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        sets.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
    out: list[dict[str, Any]] = []
    for key, rs in sets.items():
        raw = {str(r["selection"]): float(r["p"]) for r in rs}
        total = sum(raw.values())
        if total <= 0:
            continue
        cal: Mapping[str, float] | None = None
        basis = "champion"
        stored = outcomes.get(key)
        family = FAMILY_OF_COUNT_KEY.get(key[0])
        if stored is not None:
            if set(raw) == set(stored.selections()):
                cal = stored.apply({k: v / total for k, v in raw.items()})
        elif family is not None and key[1] in FAMILY_COUNT_LINES.get(family, frozenset()) and family in counts:
            if set(raw) == {"Over", "Under"}:
                over = count_calibrated(raw["Over"] / total, *counts[family])
                cal = {"Over": over, "Under": 1.0 - over}
        elif key in FAMILY_VERIFIED:
            cal, basis = {k: v / total for k, v in raw.items()}, VERIFIED
        if cal is None:
            continue
        out.extend({**r, "p": Decimal(str(round(cal[str(r["selection"])], 6))), "p_lo": None, "p_hi": None,
                    "calibration": CALIBRATED, "basis": basis} for r in rs)
    return out


def _family_champions(conn: Conn, at: datetime) -> dict[tuple[str, Decimal], Stored]:
    """IA-479: the signed CHAMPION of ``outcome-cal-v1`` of each target read from ``family-v1`` (AD-B11's branch B, AD-B14's branch D)."""
    out: dict[tuple[str, Decimal], Stored] = {}
    for t in outcome_store.TARGETS:
        if t.source != FAMILY_VERSION:
            continue
        stored = outcome_store.champion(conn, market=t.market, line=float(t.line), at=at)
        if stored is not None:
            out[(t.market, Decimal(str(t.line)))] = stored
    return out


def family_calibrators(conn: Conn, at: datetime) -> tuple[dict[str, tuple[float, float]], dict[tuple[str, Decimal], Stored]]:
    """IA-559: the signed calibrators of the families at ``at`` - the counts' (``count-cal-v1``) and the outcomes' (``outcome-cal-v1``) -
    as ``signed_family_sets`` takes them: what the owner's sheet of a match (``fbi.api.services.market_sheet``) seals a family figure with.
    Reading only."""
    return _count_champions(conn, at), _family_champions(conn, at)


def with_outcome_cal(rows: list[dict[str, Any]], champions: Mapping[tuple[str, Decimal], Stored | Bound]) -> list[dict[str, Any]]:
    """The newest sets with, in a market of ``NOMARKET_LEVELS`` whose set is uncalibrated for want of any price, the set calibrated by its signed
    CHAMPION when ``champions`` has one (pure): of ``outcome-cal-v2``, tied to the match, or of ``outcome-cal-v1``. A set is replaced whole: each
    outcome's probability is the calibrated one, with no interval, ``calibration`` CALIBRATED, ``basis`` champion and the label of a figure corrected
    without a price; nothing else of the row changes. A set stated by another model than the one its calibrator corrects stays as it is."""
    sets: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        sets.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
    out: list[dict[str, Any]] = []
    for key, rs in sets.items():
        stored = champions.get(key)
        if (key in NOMARKET_LEVELS and stored is not None and _waits_for_a_price(rs)
                and all(stored.model in (None, r["model_name"]) for r in rs)):
            raw = {str(r["selection"]): float(r["p_model"]) for r in rs}
            total = sum(raw.values())
            if total > 0 and set(raw) == set(stored.selections()):
                cal = stored.apply({k: v / total for k, v in raw.items()})
                out.extend({**r, "p": Decimal(str(round(cal[str(r["selection"])], 6))), "p_lo": None, "p_hi": None,
                            "calibration": CALIBRATED, "basis": "champion", "figure_label": CALIBRATED_NO_MARKET} for r in rs)
                continue
        out.extend(rs)
    return out


def _rests_on_a_price(rs: Sequence[Mapping[str, Any]] | None) -> bool:
    return bool(rs) and all(r["calibration"] == CALIBRATED and r.get("figure_label") != CALIBRATED_NO_MARKET for r in rs or ())


def both_from_the_goals(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """IA-624: the newest sets with both teams to score read off the goals that say the result and the total, when those two are calibrated with a
    price (pure): the same distribution every other bet on the goals of the match is read off (``reader_lines.whole_match``), so no two of them
    contradict and none of them moves alone. The set is replaced whole, with no interval and the label, the basis and the moment of the two it is
    read off; the model and its own number stay as stored. The rows as they came when one of the two is missing, was put right without a
    price - there both teams to score has the level of its league in it - or no distribution of goals says them."""
    from fbi.api.services import reader_lines  # it reads the sets of this module

    sets: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        sets.setdefault((str(r["market_key"]), line_of(r["line"])), []).append(r)
    two = [sets.get(key) for key in (("1X2", line_of(0)), ("OU", line_of("2.5")))]
    both = ("BTTS", line_of(0))
    if both not in sets or not all(_rests_on_a_price(rs) for rs in two):
        return rows
    told = [r for rs in two for r in rs or ()]
    whole = reader_lines.whole_match({(str(r["market_key"]), str(r["selection"]), line_of(r["line"])): (float(r["p"]), r["known_at"]) for r in told},
                                     home_by=lines_gate().home_by)
    if whole is None:
        return rows
    out: list[dict[str, Any]] = []
    for r in rows:
        p = whole.goals.both_score(str(r["selection"])) if (str(r["market_key"]), line_of(r["line"])) == both else None
        out.append(r if p is None else {**r, "p": Decimal(str(round(p, 6))), "p_lo": None, "p_hi": None, "calibration": CALIBRATED, "basis": "champion",
                                        "figure_label": told[0].get("figure_label"), "known_at": whole.at,
                                        "data_cutoff_ts": max(x["data_cutoff_ts"] for x in told) if all(x.get("data_cutoff_ts") for x in told) else r.get("data_cutoff_ts")})
    return out


def _waits_for_a_price(rs: Sequence[Mapping[str, Any]]) -> bool:
    return any(r["calibration"] != CALIBRATED for r in rs) and all(r["basis"] == NEEDS_PRICE for r in rs)


def _nomarket_champions(conn: Conn, fixture_id: int, rows: list[dict[str, Any]], at: datetime) -> dict[tuple[str, Decimal], Stored | Bound]:
    """What corrects each set of a match that waits for a price (reading only): the signed CHAMPION of ``outcome-cal-v2`` with the level of its
    league or, while that one is not signed, the one of ``outcome-cal-v1``. Nothing in a league where the figure is off (``levels.quiet``)."""
    waiting = {key for key in NOMARKET_LEVELS
               if (rs := [r for r in rows if (str(r["market_key"]), Decimal(r["line"])) == key]) and _waits_for_a_price(rs)}
    out: dict[tuple[str, Decimal], Stored | Bound] = {}
    for market, line in sorted(waiting):
        signed = levels.champion(conn, market=market, line=float(line), at=at)
        if signed is not None:
            bound = levels.bind(conn, signed, [fixture_id], at=at).get(fixture_id)
            if bound is not None:
                out[(market, line)] = bound
        elif (market, line) in NOMARKET:
            stored = outcome_store.champion(conn, market=market, line=float(line), at=at)
            league = levels.competitions(conn, [fixture_id]).get(fixture_id)
            if stored is not None and league is not None and not levels.quiet(outcome_store.VERSION, market, float(line), league):
                out[(market, line)] = stored
    return out


LIKELY_SQL = """
WITH last AS (
    SELECT fixture_id, max(known_at) AS k
      FROM models.match_forecasts
     WHERE fixture_id = ANY(%(ids)s) AND version = %(version)s AND market_key = '1X2' AND known_at <= %(at)s
     GROUP BY 1
)
SELECT x.fixture_id, x.market_key, x.line, x.selection, x.p, x.calibration, x.known_at, x.basis, x.model_name, x.p_model
  FROM models.match_forecasts x JOIN last l ON l.fixture_id = x.fixture_id AND l.k = x.known_at
 WHERE x.version = %(version)s AND x.market_key = '1X2'
 ORDER BY x.fixture_id, x.id
"""
"""The newest result forecast (1X2) of many matches at once, for a list (Home, plan UX A9; the list of matches, IA-231)."""
RESULT_OUTCOMES: Final = ("Home", "Draw", "Away")


def likely_results(conn: Conn, fixture_ids: list[int], *, at: datetime | None = None
                   ) -> dict[int, tuple[str, Decimal, str]]:
    """Per match, the likely outcome of the result forecast as a reader may see it: (selection, probability, calibration).
    Nothing while readers do not see the forecast (``FBI_FORECAST_USERS=0``) and nothing for a match without one."""
    if not fixture_ids or not users_may_see():
        return {}
    rows = _likely_rows(conn, fixture_ids, at or now())
    uncalibrated = {int(r["fixture_id"]) for r in rows if r["calibration"] != CALIBRATED}  # IA-394: never the model's own number
    out: dict[int, tuple[str, Decimal, str]] = {}
    for r in rows:
        fid = int(r["fixture_id"])
        if fid in uncalibrated:
            continue
        if fid not in out or Decimal(r["p"]) > out[fid][1]:  # the first of two equal ones, as the match page says
            out[fid] = (str(r["selection"]), Decimal(r["p"]), str(r["calibration"]))
    return out


def _likely_rows(conn: Conn, fixture_ids: list[int], at: datetime) -> list[dict[str, Any]]:
    """The newest result sets (1X2) of the matches, with the stable seal's where ``FBI_FORECAST_SEAL_READERS`` lets a reader get it (IA-404) and, in
    a match with no price, the one corrected with the level of its league once the owner signed it (IA-617)."""
    rows = fetch_all(conn, LIKELY_SQL, {"ids": fixture_ids, "version": VERSION, "at": at})
    if seal_for_readers():
        sealed = fetch_all(conn, LIKELY_SQL, {"ids": fixture_ids, "version": SEAL_VERSION, "at": at})
        rows = with_seal(rows, sealed, key=("fixture_id", "market_key"))
    if not nomarket_for_readers():
        return rows
    sets: dict[int, list[dict[str, Any]]] = {}
    for r in rows:
        sets.setdefault(int(r["fixture_id"]), []).append(r)
    waiting = [fid for fid, rs in sets.items() if _waits_for_a_price(rs)]
    signed = levels.champion(conn, market="1X2", line=0.0, at=at) if waiting else None
    if signed is None:
        return rows
    bound = levels.bind(conn, signed, waiting, at=at)
    return [r for fid, rs in sets.items() for r in (with_outcome_cal(rs, {("1X2", Decimal("0")): bound[fid]}) if fid in bound else rs)]


@dataclass(frozen=True, slots=True)
class ResultForecast:
    """The result forecast of a match as its own page shows it to a reader: the three outcomes of the newest set, and its label."""

    home: Decimal
    draw: Decimal
    away: Decimal
    calibration: str
    known_at: datetime


def result_forecasts(conn: Conn, fixture_ids: list[int], *, at: datetime | None = None) -> dict[int, ResultForecast]:
    """Per match, the result forecast (1X2) as a reader sees it on the match's page (``match_forecast``): the newest set known by ``at``, read
    from the same store and version, its probabilities untouched and the calibration of its first row, as the page labels the market.
    Nothing while readers do not see the forecast (``FBI_FORECAST_USERS=0``), nothing for a match without one, and nothing for a set that
    lacks one of the three outcomes (a list draws the three or none)."""
    if not fixture_ids or not users_may_see():
        return {}
    sets: dict[int, dict[str, dict[str, Any]]] = {}
    first: dict[int, dict[str, Any]] = {}
    for r in _likely_rows(conn, fixture_ids, at or now()):
        fid = int(r["fixture_id"])
        first.setdefault(fid, r)
        sets.setdefault(fid, {}).setdefault(str(r["selection"]), r)
    out: dict[int, ResultForecast] = {}
    for fid, by_selection in sets.items():
        if any(r["calibration"] != CALIBRATED for r in by_selection.values()):
            continue  # IA-394: a reader never gets the model's own number
        if all(o in by_selection for o in RESULT_OUTCOMES):
            home, draw, away = (Decimal(by_selection[o]["p"]) for o in RESULT_OUTCOMES)
            out[fid] = ResultForecast(home=home, draw=draw, away=away, calibration=str(first[fid]["calibration"]),
                                      known_at=first[fid]["known_at"])
    return out


def _fair_odds(p: Decimal) -> Decimal | None:
    return (Decimal(1) / p).quantize(Decimal("0.01")) if p > 0 else None


INTERVAL_FOR_READERS: Final = "IA-476"
"""IA-476 (UX's question of 17-dec-2026, 20:05 UTC: the stable seal's 1X2 came to readers with an interval of less than a point, «56,2-56,5 %»,
in 94 of 95 matches): a calibrated number's interval (``fbi.forecasting.single_figure``) is the model's own interval passed through the
champion calibrator with the same price. With a ``logit2`` that leans on the market, it says how far the calibrated number moves when the
model's moves inside its interval, the price held still - not the calibrator's uncertainty nor the price's, so it is narrower than the
uncertainty of the number a reader reads. A reader gets no interval (the page says «sin rango medido», which is true); the Admin Console's
preview keeps it, beside the model's own number."""


def _markets(rows: list[dict[str, Any]], *, preview: bool) -> list[ForecastMarket]:
    grouped: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        grouped.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
    out: list[ForecastMarket] = []
    for (market, line), rs in sorted(grouped.items(), key=lambda kv: (MARKET_ORDER.get(kv[0][0], 99), kv[0][1])):
        best = max(rs, key=lambda r: r["p"])  # the first of them if two tie: ``max`` keeps the first maximum
        first = rs[0]
        out.append(ForecastMarket(
            market=market, line=line, family=str(first["family"]),
            model=str(first["model_name"]) if preview else None,
            calibration=first["calibration"], basis=first["basis"], known_at=first["known_at"],
            data_cutoff_at=first["data_cutoff_ts"],
            outcomes=[ForecastOutcome(
                selection=str(r["selection"]), probability=r["p"], likely=r is best,
                low=r["p_lo"] if preview else None, high=r["p_hi"] if preview else None,  # IA-476: a reader, no interval
                fair_odds=_fair_odds(r["p"]) if preview else None,
                model_probability=r["p_model"] if preview else None) for r in rs]))
    return out


def _why_none(fixture: dict[str, Any]) -> tuple[str, str]:
    """Why a match has no forecast, as a stable code and a sentence: said, not left to look like a gap."""
    if fixture["data_class"] in NOT_FIT:
        return "data_not_fit", "PrediGol does not forecast this competition: its data is not fit for a model yet."
    if fixture["quarantined"]:
        return "quarantined", "PrediGol made no forecast: the data of this match is under review."
    return "no_forecast_yet", "PrediGol has no forecast for this match yet."


def whole_double_chances(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """IA-557: the double chances of the families as they were STATED (pure). Until 25 Dec 2026 the three outcomes of a double chance were
    stored scaled to add up to one - each at half its value (``fbi.market.coherence``) - and the forecast table is append-only: the preview
    of a match of before shows what was said before the scaling, twice what its rows say, and its fair odds from that. A set written
    since adds up to two and is shown as it is."""
    sets: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        if coherence.is_double_chance(str(r["market_key"])):
            sets.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
    stated: dict[int, dict[str, Any]] = {}
    for rs in sets.values():
        for column in ("p", "p_model"):
            if any(r.get(column) is None for r in rs):
                continue
            whole = coherence.double_chance_whole({str(r["selection"]): float(r[column]) for r in rs})
            for r in rs:
                if whole[str(r["selection"])] != float(r[column]):
                    stated.setdefault(id(r), dict(r))[column] = Decimal(str(round(whole[str(r["selection"])], 6)))
    return [stated.get(id(r), r) for r in rows]


def as_measured(conn: Conn, fixture_id: int, rows: list[dict[str, Any]], *, at: datetime) -> list[dict[str, Any]]:
    """IA-579: the signed sets with the number Mercados gives them, while it gives one of every line (``FBI_READER_LINES``): the page says each bet
    once. A set Mercados does not say - its count is off in this competition - is not said here either; one that nothing measured says keeps the
    number it was signed with; and all of them do when the match has no lines to read."""
    from fbi.api.services import reader_lines  # it reads the sets of this module

    stated = [r for r in stated_rows(conn, fixture_id, at=at) if r["calibration"] == CALIBRATED]
    lines = reader_lines.read(conn, fixture_id, at=at, stated=stated)
    if lines is None:
        return rows
    sets: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
    for r in rows:
        sets.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
    out: list[dict[str, Any]] = []
    for (key, line), rs in sets.items():
        said = [lines.figure(key, str(r["selection"]), line) for r in rs]
        basis = None if (key, line_of(line)) in lines.signed else VERIFIED
        out.extend({**r, "p": Decimal(str(round(f.p, 6))), "known_at": f.as_of, "basis": basis or r["basis"]}
                   for r, f in zip(rs, said, strict=True) if f is not None and None not in said)
    return out


def _families(conn: Conn, fixture_id: int, at: datetime, *, preview: bool = True) -> Section[list[FamilyMarket]]:
    """What the families forecast for the match, by family and market, each line with the probability of every outcome. The same rule as the
    forecast: the newest set of each market and line known by ``at``. For the preview, the model's own number, uncalibrated, with no interval;
    the fair odds are 1 / probability, which only the preview shows. For a reader (IA-479), only the signed lines, calibrated
    (``signed_family_sets``; IA-579: with the number Mercados says of them): no model, no fair odds."""
    rows = whole_double_chances(fetch_all(conn, FORECAST_SQL, {"f": fixture_id, "version": FAMILY_VERSION, "at": at}))
    if rows and not preview:
        rows = signed_family_sets(rows, counts=_count_champions(conn, at), outcomes=_family_champions(conn, at))
        if rows and reader_lines_on():
            rows = as_measured(conn, fixture_id, rows, at=at)
        if not rows:
            return section([], status=DataStatus.NOT_AVAILABLE, code=NOT_CALIBRATED,
                           reason="PrediGol shows a forecast only once it is calibrated: none of these markets is yet.")
    if not rows:
        return section([], status=DataStatus.EMPTY, code="no_family_forecast",
                       reason="The families have forecast nothing for this match: they forecast the matches about to be played of the competitions "
                              "whose data is fit for a model.")
    grouped: dict[tuple[str, str], dict[Decimal, list[dict[str, Any]]]] = {}
    for r in rows:
        grouped.setdefault((str(r["family"]), str(r["market_key"])), {}).setdefault(Decimal(r["line"]), []).append(r)
    order = {family: i for i, family in enumerate(FAMILIES)}
    out: list[FamilyMarket] = []
    for (family, key), by_line in sorted(grouped.items(), key=lambda kv: (order.get(kv[0][0], len(order)), kv[0][1])):
        lines: list[FamilyLine] = []
        for line, rs in sorted(by_line.items()):
            best = max(rs, key=lambda r: r["p"])  # the first of them if two tie
            lines.append(FamilyLine(
                line=line, known_at=rs[0]["known_at"], calibration=rs[0]["calibration"], basis=rs[0]["basis"],
                outcomes=[ForecastOutcome(selection=str(r["selection"]), probability=r["p"], low=r["p_lo"], high=r["p_hi"], likely=r is best,
                                          fair_odds=_fair_odds(r["p"]) if preview else None) for r in rs]))
        newest = max(by_line.values(), key=lambda rs: rs[0]["known_at"])[0]
        rule = rule_of(key)
        out.append(FamilyMarket(
            family=family, market=key, side=side_of(key),  # type: ignore[arg-type]
            model=str(newest["model_name"]) if preview else None, calibration=newest["calibration"],
            rule=None if rule is None else rule.key, known_at=max(ln.known_at for ln in lines),
            data_cutoff_at=newest["data_cutoff_ts"], lines=lines))
    return section(out)


def _value(conn: Conn, fixture_id: int) -> Section[list[ValueRow]]:
    rows = fetch_all(conn, VALUE_SQL, {"f": fixture_id, "limit": MAX_VALUE_ROWS, "decision_version": DECISION_CORE})
    if not rows:
        return section([], status=DataStatus.EMPTY, code="no_evaluation",
                       reason="The decision layer has not evaluated any price of this match: without a price there is no value.")
    return section([ValueRow(
        market=str(r["market_key"]), selection=str(r["selection"]), line=r["line"], state=str(r["state"]), odds=r["odds"],
        probability=r["p_cal"], market_probability=r["p_market"], edge=r["edge_cal"], ev=r["ev_cal"],
        reasons=[str(x) for x in (r["reasons"] or [])], known_at=r["known_at"]) for r in rows])


def _picks(conn: Conn, fixture_id: int) -> Section[list[PickRow]]:
    rows = fetch_all(conn, PICKS_SQL, {"f": fixture_id})
    if not rows:
        return section([], status=DataStatus.EMPTY, code="no_pick",
                       reason="No pick was frozen for this match: a forecast, however sure, is not one.")
    return section([PickRow(id=int(r["id"]), market=str(r["market_key"]), selection=str(r["selection"]), line=r["line"],
                            status=str(r["status"]), mode=str(r["mode"]), odds=r["market_odds"],
                            probability=r["p_calibrated"]) for r in rows])


LAST_SAID_SQL: Final = """
SELECT fixture_id, max(known_at) AS said FROM models.match_forecasts
 WHERE fixture_id = ANY(%(ids)s) AND version = ANY(%(versions)s) AND known_at <= %(at)s GROUP BY fixture_id
"""


def last_said(conn: Conn, fixture_ids: Sequence[int], *, at: datetime, versions: Sequence[str] = ()) -> dict[int, datetime]:
    """IA-546: {match: when PrediGol last said a forecast of it, of any market}, as known at ``at`` - what tells a chronicle that
    closes with the forecast (``fbi.narrative.job.outlook_told``) that it has moved. A set is stored only when it moved, so a new
    moment is a forecast to tell again. A match with no forecast is not in it. IA-578: the forecast of the page and its seal alone; the counts are
    stored under six versions, every three hours and with every line-up: IA-590, who tells them asks for theirs (``versions``)."""
    if not fixture_ids:
        return {}
    return {int(r["fixture_id"]): r["said"] for r in fetch_all(
        conn, LAST_SAID_SQL, {"ids": list(fixture_ids), "at": at, "versions": list(versions) or [VERSION, SEAL_VERSION]})}


def stated_rows(conn: Conn, fixture_id: int, *, at: datetime) -> list[dict[str, Any]]:
    """The newest set of each market of a match as its page states it: ``forecast-v1``'s and, where its own is not calibrated, the stable seal's
    (IA-404) or the one calibrated without a price (IA-409), while their switches let a reader have them; both teams to score, off the goals the other two
    say while ``FBI_READER_LINES`` is on (IA-624). Who puts PrediGol's number beside
    something else reads it from here: C-14's marks read ``forecast-v1`` alone, and Mercados said nothing of PrediGol in 49 of the next 50 matches
    whose page gave its forecast (25-dec-2026; UX-504). A set that is not calibrated comes as it is, said so: to keep it from a reader is up to who
    asks (IA-394)."""
    rows = fetch_all(conn, FORECAST_SQL, {"f": fixture_id, "version": VERSION, "at": at})
    if seal_for_readers():  # IA-404: in a market of SEALED, the stable seal's set when forecast-v1's is not calibrated
        rows = with_seal(rows, fetch_all(conn, FORECAST_SQL, {"f": fixture_id, "version": SEAL_VERSION, "at": at}))
    if nomarket_for_readers():  # IA-409, IA-617: in a market with no price at all, its signed champion fitted on every outcome
        rows = with_outcome_cal(rows, _nomarket_champions(conn, fixture_id, rows, at))
    return both_from_the_goals(rows) if reader_lines_on() else rows  # IA-624: one account of the goals


def match_forecast(conn: Conn, fixture_id: int, *, preview: bool, at: datetime | None = None, counts: bool = True) -> Envelope[MatchForecast | None]:
    """The forecast of a match; with ``preview`` (the Admin Console), beside its value and its picks - of the method of before: while the preview shows the
    picks born from the reading of the match instead of those, neither is here (IA-648). ``counts`` false: without the block of the corners and the
    cards, for who reads the forecast alone (a chronicle)."""
    fixture = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "no such fixture")
    if not preview and not users_may_see():
        return unavailable(None, "The PrediGol forecast is not shown to users yet.")
    moment = at or now()
    every = _markets(stated_rows(conn, fixture_id, at=moment), preview=preview)
    markets = every if preview else [m for m in every if m.calibration == CALIBRATED]  # IA-394: a reader, only calibrated
    if markets:
        forecast = section(markets)
    elif every:
        forecast = section([], status=DataStatus.NOT_AVAILABLE, code=NOT_CALIBRATED,
                           reason="PrediGol shows a forecast only once it is calibrated: this match's is not yet.")
    else:
        code, reason = _why_none(fixture)
        forecast = section([], status=DataStatus.NOT_AVAILABLE, code=code, reason=reason)
    before = preview and not pick_ideas_on()
    data = MatchForecast(
        fixture_id=int(fixture["id"]), kickoff_at=fixture["kickoff_at"], status_group=str(fixture["status_group"]),
        forecast=forecast, value=_value(conn, fixture_id) if before else None,
        picks=_picks(conn, fixture_id) if before else None,
        families=_families(conn, fixture_id, moment, preview=preview) if counts and (preview or families_for_readers()) else None)
    return ok(data, data_as_of=max((m.known_at for m in markets), default=None))
