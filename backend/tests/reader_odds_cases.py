"""The hundred cases of the comparator of the reader's odds (plan RP-10.2; IA-236), with the hand formulas that judge them.

NOTHING HERE IMPORTS THE CODE UNDER TEST. The prices of an invented match are built from a table of scores, the consensus of each line is
computed from its definition, and every case carries the figures the definitions give:

* the price of a house is the break-even odds of the selection UNDER ITS SETTLEMENT RULE (a whole line gives the stake back on the exact figure,
  a quarter line wins or loses half), shortened by the house's own margin and written with two decimals, as a house prints it;
* the consensus of a line is, house by house, its prices without their margin by Shin's definition (IA-573): the inverse price of a
  selection of probability p is ``sqrt(z p + (1 - z) p^2)`` times the same sum over the line, for the one z at which the probabilities add
  up to one - averaged over the houses that price EVERY selection of the line. A double chance, whose three selections add up to two, is
  each inverse price over the sum of the house's (times two);
* of the reader's odds: the implied probability is one over them, the fair odds one over the consensus, the distance ``odds x consensus - 1`` in
  percent, the margin ``1 / odds - consensus`` in points; odds more than 25 % above the fair ones are an outlier (the product's own number).

The unit tests feed these prices to the pure functions and the integration tests seed them as the provider sends them (RAW ``/odds`` bodies read by
the real extractor) and ask the route: the server and these formulas must agree on the hundred cases (the criterion of the plan).
"""

from __future__ import annotations

import functools
import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

# ── the invented match: the probability of every score ─────────────────────────────────────────────────────────────────────

HOME_GOALS: Final = 1.55
AWAY_GOALS: Final = 1.10
MAX_GOALS: Final = 9


def _poisson(k: int, mean: float) -> float:
    return math.exp(-mean) * mean**k / math.factorial(k)


@functools.cache
def scores() -> dict[tuple[int, int], float]:
    """P(home goals, away goals): two independent counts cut at nine goals and made to add up to one."""
    raw = {(h, a): _poisson(h, HOME_GOALS) * _poisson(a, AWAY_GOALS) for h in range(MAX_GOALS + 1) for a in range(MAX_GOALS + 1)}
    total = sum(raw.values())
    return {score: p / total for score, p in raw.items()}


# ── how each selection is settled: +1 won, +0.5 half won, 0 stake back, -0.5 half lost, -1 lost ─────────────────────────────────────


def _halves(line: float) -> tuple[float, float]:
    """A quarter line is two half stakes on the lines beside it; any other line is itself twice."""
    return (line - 0.25, line + 0.25) if round(line * 4) % 2 else (line, line)


def _sign(x: float) -> float:
    return 1.0 if x > 1e-9 else (-1.0 if x < -1e-9 else 0.0)


def settle(kind: str, selection: str, line: float, home: int, away: int) -> float:
    """What a stake on the selection does with this score."""
    if kind == "one_x_two":
        return 1.0 if {"Home": home > away, "Draw": home == away, "Away": home < away}[selection] else -1.0
    if kind == "double_chance":
        return 1.0 if {"1X": home >= away, "12": home != away, "X2": home <= away}[selection] else -1.0
    if kind == "draw_no_bet":
        return _sign(home - away) if selection == "Home" else _sign(away - home)
    if kind == "both_teams_score":
        return 1.0 if (home > 0 and away > 0) == (selection == "Yes") else -1.0
    if kind == "over_under":
        total = home + away
        return sum(_sign(total - k) if selection == "Over" else _sign(k - total) for k in _halves(line)) / 2
    if kind == "asian_handicap":  # ``line`` is the selection's own handicap: the away side of home -1 is away +1
        diff = home - away if selection == "Home" else away - home
        return sum(_sign(diff + k) for k in _halves(line)) / 2
    raise ValueError(kind)


def break_even(kind: str, selection: str, line: float) -> float:
    """The odds at which a stake on the selection neither wins nor loses on average, under its settlement rule."""
    won = lost = 0.0
    for (home, away), p in scores().items():
        s = settle(kind, selection, line, home, away)
        won += p * max(s, 0.0)
        lost += p * max(-s, 0.0)
    return 1.0 + lost / won


def expected_profit(kind: str, selection: str, line: float, odds: float) -> float:
    """The mean profit of one unit staked at ``odds``, under the settlement rule."""
    return sum(p * (s * (odds - 1.0) if s > 0 else s) for (home, away), p in scores().items()
               for s in (settle(kind, selection, line, home, away),))


# ── the houses and what each one prices ─────────────────────────────────────────────────────────────────────────

HOUSES: Final[dict[str, tuple[int, float]]] = {
    # name: (the provider's id of the house, its margin)
    "Betplay": (936001, 0.060),
    "Rushbet": (936002, 0.070),
    "Bet365": (8, 0.050),
    "Pinnacle": (11, 0.025),
    "Betsson": (936003, 0.080),
}
LICENSED: Final[dict[str, tuple[str, ...]]] = {
    # the houses of these cases that are on the list of licensed houses of Colombia, with the spellings a reader may type
    "betplay": ("betplay",), "rushbet": ("rushbet", "rush bet"), "wplay": ("wplay",), "betsson": ("betsson",),
}
"""Bet365 and Pinnacle are not on that list; Wplay is, and prices nothing here."""


@dataclass(frozen=True)
class Group:
    """One line of one market: its selections as the board names them and the price of each house (None: the house does not price it)."""

    market: str
    bet_id: int
    bet_name: str
    kind: str
    selections: tuple[tuple[str, float], ...]
    provider_values: tuple[str, ...]
    prices: dict[str, tuple[str | None, ...]]
    total: float = 1.0
    shadowed: dict[str, tuple[str | None, ...]] | None = None
    """The same market under a second, HIGHER provider id (``shadow_bet``): for a house and a selection both ids price, the lower id's counts."""
    shadow_bet: tuple[int, str] | None = None


def _root(low: float, high: float, f: Any) -> float:
    """Where a function that falls from above zero to below it crosses it."""
    for _ in range(200):
        mid = (low + high) / 2.0
        low, high = (mid, high) if f(mid) > 0.0 else (low, mid)
    return (low + high) / 2.0


def _with_margin(fair: list[float], margin: float) -> list[float]:
    """The inverse prices of a line whose probabilities are ``fair`` at a house whose prices add up to ``1 + margin``, by Shin's definition."""
    def weights(z: float) -> list[float]:
        return [math.sqrt(z * p + (1.0 - z) * p * p) for p in fair]

    z = _root(0.0, 1.0, lambda x: (1.0 + margin) - sum(weights(x)) ** 2)
    return [w * sum(weights(z)) for w in weights(z)]


def _priced(kind: str, selections: tuple[tuple[str, float], ...], houses: tuple[str, ...],
            only: dict[str, tuple[int, ...]] | None = None, exact: bool = False) -> dict[str, tuple[str | None, ...]]:
    """Each house's price of each selection: the break-even odds shortened by the house's margin, two decimals. ``exact``: every decimal and
    the margin laid on the line as Shin's definition lays it (in equal parts on a double chance), which no house prints and which lets a
    test see the break-even odds come back. ``only``: the selections (by position) a house prices, for a house that does not price the
    whole line."""
    out: dict[str, tuple[str | None, ...]] = {}
    for house in houses:
        margin = HOUSES[house][1]
        if exact and kind != "double_chance" and not (only is not None and house in only):
            laid = _with_margin([1.0 / break_even(kind, selection, line) for selection, line in selections], margin)
            out[house] = tuple(repr(1.0 / x) for x in laid)
            continue
        row: list[str | None] = []
        for i, (selection, line) in enumerate(selections):
            if only is not None and house in only and i not in only[house]:
                row.append(None)
            else:
                price = max(1.01, break_even(kind, selection, line) / (1.0 + margin))
                row.append(repr(price) if exact else f"{price:.2f}")
        out[house] = tuple(row)
    return out


def _line(market: str, bet_id: int, bet_name: str, kind: str, selections: tuple[tuple[str, float], ...], values: tuple[str, ...],
          houses: tuple[str, ...], *, total: float = 1.0, only: dict[str, tuple[int, ...]] | None = None, exact: bool = False) -> Group:
    return Group(market, bet_id, bet_name, kind, selections, values, _priced(kind, selections, houses, only, exact), total)


OU: Final = "goals_over_under.FT.match"
AH: Final = "result_asian_handicap.FT.match"
CORNERS_DC: Final = "corners_double_chance.FT.match"


@functools.cache
def groups(*, exact: bool = False) -> tuple[Group, ...]:
    """The board of the invented match. Lines with a stake given back: goals 2, the handicaps -1 and 0 and the draw no bet; quarter lines:
    goals 2,25 and the handicaps -0,25 and -0,75. ``exact``: the prices with every decimal instead of the two a house prints."""
    ou, ah = (5, "Goals Over/Under", "over_under"), (4, "Asian Handicap", "asian_handicap")

    def _group(*args: Any, **kwargs: Any) -> Group:
        return _line(*args, exact=exact, **kwargs)

    return (
        _group("result_1x2.FT.match", 1, "Match Winner", "one_x_two", (("Home", 0.0), ("Draw", 0.0), ("Away", 0.0)),
               ("Home", "Draw", "Away"), ("Betplay", "Rushbet", "Bet365", "Pinnacle")),
        _group(OU, *ou, (("Over", 2.5), ("Under", 2.5)), ("Over 2.5", "Under 2.5"), ("Betplay", "Rushbet", "Bet365", "Pinnacle", "Betsson")),
        _group(OU, *ou, (("Over", 2.0), ("Under", 2.0)), ("Over 2", "Under 2"), ("Betplay", "Bet365", "Pinnacle")),
        _group(OU, *ou, (("Over", 2.25), ("Under", 2.25)), ("Over 2.25", "Under 2.25"), ("Rushbet", "Bet365", "Pinnacle")),
        # two houses: a consensus, and no fair price
        _group(OU, *ou, (("Over", 3.5), ("Under", 3.5)), ("Over 3.5", "Under 3.5"), ("Bet365", "Pinnacle")),
        # one side only: houses that price it, and no consensus
        _group(OU, *ou, (("Over", 4.5), ("Under", 4.5)), ("Over 4.5", "Under 4.5"), ("Betplay", "Bet365"),
               only={"Betplay": (0,), "Bet365": (0,)}),
        # the provider repeats the HOME handicap on both rows: «Away -1» is the away side at +1
        _group(AH, *ah, (("Home", -1.0), ("Away", 1.0)), ("Home -1", "Away -1"), ("Betplay", "Bet365", "Pinnacle")),
        _group(AH, *ah, (("Home", 0.0), ("Away", 0.0)), ("Home +0", "Away +0"), ("Rushbet", "Bet365", "Pinnacle")),
        _group(AH, *ah, (("Home", -0.25), ("Away", 0.25)), ("Home -0.25", "Away -0.25"), ("Betplay", "Rushbet", "Pinnacle")),
        # Betsson prices one side only: it is a house of that selection and no house of the consensus
        _group(AH, *ah, (("Home", -0.75), ("Away", 0.75)), ("Home -0.75", "Away -0.75"), ("Betplay", "Bet365", "Pinnacle", "Betsson"),
               only={"Betsson": (0,)}),
        _group("result_double_chance.FT.match", 12, "Double Chance", "double_chance", (("1X", 0.0), ("12", 0.0), ("X2", 0.0)),
               ("Home/Draw", "Home/Away", "Draw/Away"), ("Betplay", "Rushbet", "Bet365"), total=2.0),
        _group("result_draw_no_bet.FT.match", 2, "Home/Away", "draw_no_bet", (("Home", 0.0), ("Away", 0.0)), ("Home", "Away"),
               ("Betplay", "Rushbet", "Betsson")),
        _group("goals_btts.FT.match", 8, "Both Teams Score", "both_teams_score", (("Yes", 0.0), ("No", 0.0)), ("Yes", "No"),
               ("Betplay", "Pinnacle")),
        # the corners' double chance comes under two provider ids: Bet365 under both (the lower id's price counts), Betsson under the higher
        Group(CORNERS_DC, 307, "Corners. Double Chance", "double_chance", (("1X", 0.0), ("12", 0.0), ("X2", 0.0)),
              ("Home/Draw", "Home/Away", "Draw/Away"),
              {"Betplay": ("1.30", "1.22", "1.95"), "Bet365": ("1.33", "1.25", "2.00"), "Pinnacle": ("1.36", "1.27", "2.05")},
              2.0, {"Bet365": ("1.10", "1.10", "1.10"), "Betsson": ("1.28", "1.20", "1.90")}, (339, "Corners. Double Chance")),
    )


def in_force(g: Group) -> dict[str, tuple[str | None, ...]]:
    """The price of each house and selection that counts: the lower provider id's where a house prices the selection under both."""
    out = dict(g.prices)
    for house, row in (g.shadowed or {}).items():
        held = out.get(house, (None,) * len(g.selections))
        out[house] = tuple(h if h is not None else s for h, s in zip(held, row, strict=True))
    return out


def body(provider_fixture_id: int, kickoff_iso: str, update_iso: str) -> dict[str, object]:
    """The provider's answer to ``/odds`` for the match: one entry per house with its bets, as API-Football sends it."""
    bets: dict[str, dict[tuple[int, str], list[dict[str, str]]]] = {house: {} for house in HOUSES}
    for g in groups():
        for bet, prices in (((g.bet_id, g.bet_name), g.prices), (g.shadow_bet, g.shadowed or {})):
            if bet is None:
                continue
            for house, row in prices.items():
                for value, odd in zip(g.provider_values, row, strict=True):
                    if odd is not None:
                        bets[house].setdefault(bet, []).append({"value": value, "odd": odd})
    return {"get": "odds", "results": 1, "paging": {"current": 1, "total": 1}, "response": [{
        "fixture": {"id": provider_fixture_id, "date": kickoff_iso},
        "update": update_iso,
        "bookmakers": [{"id": HOUSES[house][0], "name": house,
                        "bets": [{"id": bet_id, "name": name, "values": values} for (bet_id, name), values in sorted(by_bet.items())]}
                       for house, by_bet in bets.items() if by_bet],
    }]}


# ── the consensus of a line, from its definition ─────────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Fair:
    probability: float
    books: int


def without_margin(inverse: dict[int, float], total: float) -> dict[int, float]:
    """The probabilities behind one house's inverse prices of a whole line: Shin's, or the share of ``total`` when the selections overlap."""
    book = sum(inverse.values())
    if total != 1.0:
        return {i: total * x / book for i, x in inverse.items()}

    def at(z: float) -> dict[int, float]:
        return {i: (math.sqrt(z * z + 4.0 * (1.0 - z) * x * x / book) - z) / (2.0 * (1.0 - z)) for i, x in inverse.items()}

    return at(_root(0.0, 1.0 - 1e-12, lambda z: sum(at(z).values()) - 1.0))


def consensus(g: Group) -> dict[tuple[str, float], Fair]:
    """Per selection of the line: the mean, over the houses that price every selection of it, of what the house says without its margin
    (``without_margin``). Empty when fewer than two selections are priced or no house prices them all."""
    rows = in_force(g)
    priced = {i for row in rows.values() for i, odd in enumerate(row) if odd is not None}
    whole = [row for row in rows.values() if {i for i, odd in enumerate(row) if odd is not None} == priced]
    if len(priced) < 2 or not whole:
        return {}
    out: dict[tuple[str, float], Fair] = {}
    for i in sorted(priced):
        shares = []
        for row in whole:
            shares.append(without_margin({j: 1.0 / float(odd) for j, odd in enumerate(row) if odd is not None}, g.total)[i])
        out[g.selections[i]] = Fair(min(1.0, sum(shares) / len(shares)), len(shares))
    return out


def pricing_houses(g: Group, index: int) -> tuple[str, ...]:
    """The houses that price one selection of the line, whether or not they price the others."""
    return tuple(sorted(house for house, row in in_force(g).items() if row[index] is not None))


@functools.cache
def board() -> dict[tuple[str, str, float], tuple[Fair | None, tuple[str, ...], Group]]:
    """Every selection of the invented match: its consensus (None where the line has none), the houses that price it and its line."""
    out: dict[tuple[str, str, float], tuple[Fair | None, tuple[str, ...], Group]] = {}
    for g in groups():
        fair = consensus(g)
        for i, (selection, line) in enumerate(g.selections):
            houses = pricing_houses(g, i)
            if houses:
                out[(g.market, selection, line)] = (fair.get((selection, line)), houses, g)
    return out


# ── the reader's house ───────────────────────────────────────────────────────────────────────────────


def house_state(brand: str | None, houses: tuple[str, ...]) -> str:
    """``sin_casa``, or whether the house is licensed in Colombia and, if it is, whether a house of that brand prices the selection."""
    if brand is None or not brand.strip():
        return "sin_casa"
    typed = " ".join(brand.lower().split())
    for licensed, spellings in LICENSED.items():
        if typed in spellings:
            return "cotizada" if any(h.lower().replace(" ", "") == licensed for h in houses) else "no_cotizada"
    return "no_licenciada"


# ── the hundred cases ───────────────────────────────────────────────────────────────────────────────

MIN_ODDS: Final = 1.01
MAX_ODDS: Final = 1000.0
MIN_HOUSES: Final = 3
OUTLIER: Final = 0.25
BRANDS: Final[tuple[str | None, ...]] = (None, "Betplay", " BETPLAY ", "Rush Bet", "Wplay", "Bet365", "Betsson", "Casa Inventada")
UNDER_AND_AT: Final = (0.90, 1.00)
OVER: Final = (1.08, 1.30, 1.24, 1.08, 1.26)
"""The reader's odds for a selection with a fair price: under it, at it and over it - a little over for most selections and, in turn, well past
the 25 % of an outlier, just short of it and just past it."""


@dataclass(frozen=True)
class Case:
    n: int
    market: str
    selection: str
    line: float
    odds: float
    house: str | None
    # what the definitions say
    status: str
    reference: str
    house_state: str
    implied: float | None
    fair_probability: float | None
    fair_odds: float | None
    distance: float | None
    margin: float | None
    books: int
    refund: bool = False
    atypical: bool = False
    """The odds are more than 25 % above the fair ones."""
    """The line gives the stake back, whole or half, on some score."""

    @property
    def request(self) -> dict[str, object]:
        sent: dict[str, object] = {"market": self.market, "selection": self.selection, "line": self.line, "odds": self.odds}
        if self.house is not None:
            sent["house"] = self.house
        return sent


def judge(n: int, market: str, selection: str, line: float, odds: float, house: str | None) -> Case:
    """The case with what the definitions give for it."""
    found = board().get((market, selection, line))
    fair, houses, g = found if found is not None else (None, (), None)
    state = house_state(house, houses)
    refund = g is not None and any(abs(settle(g.kind, selection, line, h, a)) < 1.0 for h, a in scores())
    if not MIN_ODDS <= odds <= MAX_ODDS:
        return Case(n, market, selection, line, odds, house, "cuota_invalida", "sin_dato", state, None, None, None, None, None, 0, refund)
    implied = 1.0 / odds
    if fair is None or not 0.0 < fair.probability < 1.0:
        return Case(n, market, selection, line, odds, house, "ok", "sin_dato", state, implied, None, None, None, None, 0, refund)
    if fair.books < MIN_HOUSES:
        return Case(n, market, selection, line, odds, house, "ok", "insuficiente", state, implied, None, None, None, None, fair.books, refund)
    p = fair.probability
    return Case(n, market, selection, line, odds, house, "ok", "suficiente", state, implied, p, 1.0 / p, (odds * p - 1.0) * 100.0,
                (implied - p) * 100.0, fair.books, refund, odds * p - 1.0 > OUTLIER)


@functools.cache
def cases() -> tuple[Case, ...]:
    """A hundred: every selection with a fair price at three odds (under it, at it, over it - ten of them past the 25 % of an outlier and five
    just short of it), the best price of a house for every selection of a line that gives the stake back, then the cases without a comparison -
    two houses, one side only, nothing on the board, odds that are no price - and the two ends of what is a price."""
    asked: list[tuple[str, str, float, float]] = []
    best: list[tuple[str, str, float, float]] = []
    with_fair = [(key, fair, g) for key, (fair, _, g) in board().items() if fair is not None and fair.books >= MIN_HOUSES]
    for i, ((market, selection, line), fair, g) in enumerate(with_fair):
        asked += [(market, selection, line, round(f / fair.probability, 2)) for f in (*UNDER_AND_AT, OVER[i % len(OVER)])]
        if any(abs(settle(g.kind, selection, line, h, a)) < 1.0 for h, a in scores()):
            index = g.selections.index((selection, line))
            best.append((market, selection, line, max(float(odd) for row in in_force(g).values() if (odd := row[index]) is not None)))
    asked += best
    asked += [
        ("goals_btts.FT.match", "Yes", 0.0, 1.85),  # two houses
        (OU, "Over", 3.5, 3.40),  # two houses
        (OU, "Over", 4.5, 6.50),  # one side only
        (OU, "Over", 7.5, 41.0),  # a line that is not on the board
        ("corners_over_under.FT.match", "Over", 9.5, 1.90),  # a market that is not on the board
        ("result_1x2.FT.match", "1X", 0.0, 1.30),  # a selection of another market
        ("result_1x2.FT.match", "Home", 0.0, 1.0), (OU, "Over", 2.5, 1000.5), (AH, "Home", -1.0, 0.5),  # odds that are no price
        ("result_1x2.FT.match", "Away", 0.0, 1.01), ("result_1x2.FT.match", "Draw", 0.0, 1000.0),  # the two ends of what is a price
    ]
    return tuple(judge(n, market, selection, line, odds, BRANDS[n % len(BRANDS)])
                 for n, (market, selection, line, odds) in enumerate(asked, start=1))


# ── does an answer say what the definitions say? ───────────────────────────────────────────────────────────────────

ROUNDING: Final[dict[str, float]] = {"implied_probability": 0.00005, "fair_probability": 0.00005, "fair_odds": 0.0005,
                                     "distance_pct": 0.005, "margin_points": 0.005}
"""Half a unit of the last decimal each figure is given with: an answer further than that from the definition is another figure."""


def differences(case: Case, answer: Mapping[str, Any]) -> list[str]:
    """Where the answer of the comparator (the ``data`` of the route, or the same fields) departs from what the definitions give for the
    case. Empty: they agree."""
    out: list[str] = []
    for name, want in (("status", case.status), ("reference", case.reference), ("house", case.house_state), ("books", case.books),
                       ("atypical", case.atypical)):
        if answer[name] != want:
            out.append(f"{name}: {answer[name]!r}, the definitions say {want!r}")
    for name, want_figure in (("implied_probability", case.implied), ("fair_probability", case.fair_probability),
                              ("fair_odds", case.fair_odds), ("distance_pct", case.distance), ("margin_points", case.margin)):
        got = answer[name]
        if got is None or want_figure is None:
            agree = got is None and want_figure is None
        else:
            agree = abs(float(got) - want_figure) <= ROUNDING[name] + 1e-9
        if not agree:
            out.append(f"{name}: {got!r}, the definitions say {want_figure!r}")
    read = case.reference in ("suficiente", "insuficiente")
    for name in ("reference_as_of", "reference_age_minutes"):
        if (answer[name] is not None) != read:
            out.append(f"{name}: {answer[name]!r} with reference {case.reference!r}")
    return out


__all__ = ["BRANDS", "HOUSES", "LICENSED", "OUTLIER", "ROUNDING", "Case", "Fair", "Group", "board", "body", "break_even", "cases", "consensus",
           "differences", "expected_profit", "groups", "house_state", "in_force", "judge", "pricing_houses", "scores", "settle"]
