"""What the plan of six questions of a match is made from, read from the database (plan RP-7.1, second stretch): ``plan-v2-inputs-v1``.

``fbi.chronicle.plan_v2`` is pure: it is handed its facts. This module reads them, each one from its owner and as of the plan's moment, and
writes nothing:

    the context      the match's ``content-plan-v1`` (``fbi.chronicle.inputs.plan_input``: the packet's story, the news by reference, the
                     scenarios engine), built WITHOUT the figures and the C-13 sheet - the figure travels with the focus, so the context does
                     not change when a figure does. A match with no packet still has a plan: its context is empty and the note says why
    the statistics   the citable facts (``fbi.stats.facts``, RP-6.2) of TWO documents of each team - a choice written here before any data
                     was looked at: the whole season, and the season at the venue of THIS match (the home side at home, the away side away).
                     The short windows (the last five, ten or twenty) are not read: five matches reach two standard errors by chance too
                     easily, and every extra reading of a trend is one more chance of a «strong» one
    the focus        by an explicit MODE that the plan keeps (``Focus.chosen_by``): none; the likeliest result of the match by the single
                     figure (1X2, and only with its three outcomes; a tie goes to the order Home, Draw, Away); or a selection asked for. Its
                     figure and what it rests on are the single figure's (``forecast-v2``, ``figure_base``). Which mode a reader's text uses
                     is a product rule this module does not make
    the price        the consensus of the houses for the focus from the prices in force, by the very rules of the prices board (C-14): one
                     price a house, the fair odds only with three houses, the age in minutes. The prices in force are TODAY's: when one of
                     the consensus came into force AFTER the plan's moment, the reference is not read and the note says so
    the coverage     what the register of the research holds of the match up to the plan's moment (``fbi.ai.coverage_registry``, RP-5.3: «a
                     text that wants to say a match was investigated asks here first»). No row is no record, which the plan says as such
    the decision     none: this is the informative reading, and it recommends nothing

What is not there is never filled: the notes of a loaded input say what was missing and why (``Loaded.notes``), and the plan answers with its
own words for having nothing.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import coverage_registry
from fbi.chronicle import inputs as v1_inputs
from fbi.chronicle import plan as v1
from fbi.chronicle import plan_v2
from fbi.forecasting.single_figure import Figure, FigureSet
from fbi.market import in_force
from fbi.market.price_glossary import FAIR_PRICE_HOUSES
from fbi.odds.quote_current import CurrentBook
from fbi.statmath import formulas as fx
from fbi.stats import facts as stat_facts
from fbi.stats import reading

VERSION: Final = "plan-v2-inputs-v1"

FOCUS_NONE: Final = "ninguna"
FOCUS_LIKELIEST: Final = "resultado_mas_probable"
FOCUS_ASKED: Final = "pedida"
FOCUS_MODES: Final = (FOCUS_NONE, FOCUS_LIKELIEST, FOCUS_ASKED)
RESULT: Final = "1X2"
OUTCOMES: Final = ("Home", "Draw", "Away")
"""The three results of a match, in the order a tie between two of them is settled."""

SCOPE: Final = "season"
ALL: Final = "all"
"""The two documents read for a side: the whole season (``ALL``) and the season at its venue in this match (the side's own name)."""

WITH_PACKET: Final = "paquete"
NO_PACKET: Final = "no_packet"
"""``fbi.chronicle.inputs.plan_input``'s own word for a match without a packet."""
NO_FIGURE: Final = "sin_cifra"
"""The models give no single figure for the match (or for the selection asked for)."""
NO_PRICES: Final = "sin_precios"
NOT_PRICED: Final = "seleccion_sin_precio"
PRICE_AFTER: Final = "precio_posterior_al_plan"
"""A price of the consensus came into force after the plan's moment: today's reference is not the one of that moment."""

FIXTURE_SQL: Final = """
SELECT f.id, f.kickoff_at, f.competition_season_id, f.home_team_id, f.away_team_id, th.name AS home_name, ta.name AS away_name,
       c.name AS competition
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = %(f)s
"""


@dataclass(frozen=True, slots=True)
class Asked:
    """A selection the caller asks the reading to be about."""

    market: str
    selection: str
    line: float = 0.0


@dataclass(frozen=True, slots=True)
class Loaded:
    input: plan_v2.Input
    notes: Mapping[str, Any]
    """What was read and what was missing: ``context`` (``paquete`` or why not), ``documents`` (each of the four with its state and how many
    facts it gave), ``focus`` (the mode and why there is none), ``price`` (why there is none) and ``coverage`` (the rows of the register)."""


# ── the focus (pure) ───────────────────────────────────────────────────────────────────────────────────────

def likeliest(figures: FigureSet | None) -> Figure | None:
    """The result of the match the single figure gives most probability to, or None without the three of them. A tie goes to the first in
    ``OUTCOMES``: the same figures, the same choice."""
    if figures is None:
        return None
    found = [f for f in (figures.get(RESULT, outcome, 0) for outcome in OUTCOMES) if f is not None]
    if len(found) != len(OUTCOMES):
        return None
    return max(found, key=lambda f: f.p)


def _focus(figure: Figure, mode: str) -> plan_v2.Focus:
    return plan_v2.Focus(figure.market_key, figure.selection, float(figure.line), float(figure.p), figure.base.label, figure.reading_id, mode)


def focus_of(figures: FigureSet | None, *, mode: str, asked: Asked | None = None) -> tuple[plan_v2.Focus | None, str | None]:
    """The selection the reading is about by ``mode``, and why there is none or why it has no figure. Pure."""
    if mode == FOCUS_NONE:
        return None, None
    if mode == FOCUS_LIKELIEST:
        best = likeliest(figures)
        return (None, NO_FIGURE) if best is None else (_focus(best, mode), None)
    if mode == FOCUS_ASKED:
        if asked is None:
            raise ValueError("a selection asked for must be given")
        figure = None if figures is None else figures.get(asked.market, asked.selection, asked.line)
        if figure is None:
            return plan_v2.Focus(asked.market, asked.selection, float(asked.line), chosen_by=mode), NO_FIGURE
        return _focus(figure, mode), None
    raise ValueError(f"mode must be one of {FOCUS_MODES}, not {mode!r}")


# ── the price (pure) ───────────────────────────────────────────────────────────────────────────────────────

def price_of(book: CurrentBook | None, focus: plan_v2.Focus, *, at: datetime) -> tuple[plan_v2.PriceIn | None, str | None]:
    """The market's reference for the focus from the prices in force, as the prices board states it (``fbi.api.services.market_probs``), and why
    there is none. Pure."""
    if book is None or not book.quotes:
        return None, NO_PRICES
    rows = [q for q in in_force.unify(book.quotes) if q.market_key == focus.market and q.period == "FT" and q.subject == "match"]
    line = Decimal(str(focus.line))
    found = in_force.implied(rows).get((focus.selection, line))
    mine = [q for q in rows if q.selection == focus.selection and q.line == line]
    if found is None or not mine:
        return None, NOT_PRICED
    value, books, as_of = found
    if as_of > at:
        return None, PRICE_AFTER
    top = max(mine, key=lambda q: (q.odds, -q.bookmaker_id))
    fair = round(1 / value, 3) if 0 < value < 1 and books >= FAIR_PRICE_HOUSES else None
    return plan_v2.PriceIn(books=int(books), consensus=float(fx.half_up(value, 4)), fair_odds=fair, as_of=as_of,
                           age_minutes=max(0, int((at - as_of).total_seconds() // 60)), best_odds=float(top.odds), bookmaker=top.bookmaker), None


# ── the coverage (pure) ────────────────────────────────────────────────────────────────────────────────────

def coverage_of(match: coverage_registry.Match | None) -> plan_v2.CoverageIn | None:
    """What the register holds of the match as the plan takes it; None when it holds nothing (no record)."""
    if match is None:
        return None
    return plan_v2.CoverageIn(match.searched, match.searched_at, len(match.passes), sum(match.facts.values()))


# ── the readings ───────────────────────────────────────────────────────────────────────────────────────────

def stats_of(conn: psycopg.Connection[Any], *, competition_season_id: int, home_id: int, away_id: int,
             at: datetime) -> tuple[tuple[stat_facts.Fact, ...], dict[str, dict[str, Any]]]:
    """The citable facts of the two documents of each side in force at ``at``, and what each document gave."""
    facts: list[stat_facts.Fact] = []
    documents: dict[str, dict[str, Any]] = {}
    for side, team_id in (("home", home_id), ("away", away_id)):
        for context in (ALL, side):
            doc = reading.read(conn, kind="team", entity_id=team_id, competition_season_id=competition_season_id, scope=SCOPE,
                               context=context, as_of=at)
            found, left = stat_facts.facts_of(doc)
            facts += found
            documents[f"{side}:{context}"] = {"status": doc.status, "document_id": doc.document_id, "facts": len(found), "left_out": len(left)}
    return tuple(facts), documents


def context_of(conn: psycopg.Connection[Any], fixture: Mapping[str, Any], *, at: datetime) -> tuple[v1.ContentPlan, str]:
    """The match's ``content-plan-v1`` without figures or sheet, and where it came from: the packet, or why there is none (then the context
    is the plan of a match nothing is known of: it has no fact)."""
    fixture_id = int(fixture["id"])
    found = v1_inputs.plan_input(conn, fixture_id, at=at, figures=False, sheet=False)
    if isinstance(found, str):
        bare = v1.PlanInput(fixture_id=fixture_id, at=at, home=str(fixture["home_name"]), away=str(fixture["away_name"]),
                            competition=str(fixture["competition"]), home_team_id=int(fixture["home_team_id"]),
                            away_team_id=int(fixture["away_team_id"]))
        return v1.build(bare), found
    return v1.build(found), WITH_PACKET


def figures_of(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime) -> FigureSet | None:
    """The single figures of the match as of ``at`` (the private C-01's reader), or None when the models do not cover it."""
    from fbi.api.services.match_intelligence import read_figures

    found, _missing = read_figures(conn, fixture_id, at=at)
    return found


def load(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime, focus: str = FOCUS_LIKELIEST,
         asked: Asked | None = None) -> Loaded | None:
    """Everything the plan of six questions of a match at ``at`` is made from, or None for a match that does not exist. Reading only."""
    if focus not in FOCUS_MODES:
        raise ValueError(f"mode must be one of {FOCUS_MODES}, not {focus!r}")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURE_SQL, {"f": fixture_id})
        fixture = cur.fetchone()
    if fixture is None:
        return None
    home_id, away_id = int(fixture["home_team_id"]), int(fixture["away_team_id"])
    context, source = context_of(conn, fixture, at=at)
    stats, documents = stats_of(conn, competition_season_id=int(fixture["competition_season_id"]), home_id=home_id, away_id=away_id, at=at)
    figures = None if focus == FOCUS_NONE else figures_of(conn, fixture_id, at=at)
    chosen, why_focus = focus_of(figures, mode=focus, asked=asked)
    price, why_price = (None, None) if chosen is None else price_of(in_force.book(conn, fixture_id), chosen, at=at)
    held = coverage_registry.of_fixture(conn, fixture_id=fixture_id, at=at)
    notes = {"version": VERSION, "context": source, "documents": documents, "focus": {"mode": focus, "missing": why_focus},
             "price": why_price, "coverage": 0 if held is None else len(held.passes)}
    return Loaded(plan_v2.Input(context, home_id, away_id, stats, chosen, price, coverage_of(held), None), notes)


__all__ = ["ALL", "FOCUS_ASKED", "FOCUS_LIKELIEST", "FOCUS_MODES", "FOCUS_NONE", "NOT_PRICED", "NO_FIGURE", "NO_PACKET", "NO_PRICES", "OUTCOMES",
           "PRICE_AFTER", "RESULT", "SCOPE", "VERSION", "WITH_PACKET", "Asked", "Loaded", "context_of", "coverage_of", "figures_of", "focus_of",
           "likeliest", "load", "price_of", "stats_of"]
