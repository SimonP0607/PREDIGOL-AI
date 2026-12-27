"""The sheet of a match, read (sixth axis, IA-559, ``sheet-v1``): one row per selection of every line our houses price or PrediGol can state.
Read only; the owner's - no route serves it to a reader and nothing here publishes a figure.

Nothing is computed that another module does not already compute; the sheet only sets it side by side (``fbi.market.sheet`` says what a row
is and the six classes of the owner's point 9.4):

* the prices are the ones the Mercados tab shows (``fbi.market.in_force``: one price per house); the market's probability without the
  margin is the houses' consensus by SHIN's method (``consensus``), the one the calibrators are fitted on, and not the proportional share
  the tab shows: measured in production on 25 Dec 2026 (30 days, the last consensus before the kick-off, 3 houses or more), the proportional
  share says 7.6 % where 4.4 % happened on the least likely goal lines and 17.0 % where 15.1 % did, while Shin's says 6.3 % for 6.0 % and
  17.2 % for 18.1 %; on the result, 7.0 % for 5.5 % against 6.4 % for 5.8 %;
* the goals of the whole match are the single figure (``forecast-v2``, ``fbi.forecasting.single_figure``) asked for EVERY line of the ladder
  below and every line a house prices, whether a model stored it or not: a line nobody stored comes from the goal model's own score matrix,
  rebuilt from its seven stored rows (measured in production on 25 Dec 2026, 135,738 stored lines of 18 days: the rebuilt figure and the
  stored one differ by 0.00013 points at most, and no set failed to invert);
* the halves, the corners and the cards are the newest sets of ``family-v1``, sealed where the owner signed a calibrator or a verified line
  (``fbi.api.services.forecast.signed_family_sets``) and the model's own number everywhere else. The families state half lines alone
  (IA-560: every one our houses price); a whole or a quarter line that a house prices is read off its neighbours (``ladder_estimate``);
  the Asian handicap and odd/even of a HALF, which the family does not store, are read off the two means it does state (IA-562,
  ``half_estimate``);
* the shots, the shots on target and the fouls, which no family states, are the newest sets of ``family-own-v1`` (IA-567, IA-568: a count per
  team with the week's level, kept in shadow): the model's own number, unsealed, where their line did not pass its measurement;
* the corners, the shots and the shots on target of each half are the match's thinned by the measured share of a half (IA-563, IA-568;
  ``half_count_estimate``);
* and over all of that, ONE FIGURE FOR THE WHOLE HOUSE (IA-576): what the page of the match tells a reader beside a price - the calibrated
  forecast it states and every line that passed its measurement (``fbi.api.services.reader_lines``, IA-571) - is what the sheet says of it, with
  the error measured for that very line. Two numbers for one bet, one for the reader and another for the owner and the picks, would be worse
  than none. The sheet does not wait for the readers' switch; a line that did not pass keeps the model's own number, unsealed;
* the state of each market is the catalogue's (``market-states-v1``, decision n.º 7), read and never edited;
* the measured error of a sealed figure of the five core markets is its champion's own walk-forward error (``intel.calibration``); any
  other error is the caller's to give (``Errors``): the sheet never makes one up, and a figure without one has no ``min_odds``.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines
from fbi.api.services.family_rules import rule_of
from fbi.api.services.market_status import (
    CatalogEntry,
    Evidence,
    MarketCatalogue,
    MarketStatus,
    judge,
    load_catalogue,
)
from fbi.core.clock import now
from fbi.forecasting import single_figure as sf
from fbi.forecasting.market_reader import figures_at
from fbi.forecasting.market_view import CALIBRATED
from fbi.intel.calibration import CalibrationState, calibration_state
from fbi.market import half_corners, half_counts, half_goals, possession, sheet
from fbi.market.in_force import book as book_in_force
from fbi.market.in_force import implied, unify
from fbi.market.rule_text import TEXT_BY_KEY
from fbi.market.rules import RULES_BY_MEASURE
from fbi.models.lines import quarter_legs
from fbi.odds.quote_current import CurrentQuote, market_key

FIGURE_ORIGIN: Final = sf.VERSION
FAMILY_ORIGIN: Final = forecast_service.FAMILY_VERSION
OWN_ORIGIN: Final = "family-own-v1"
"""The version of the counts no family states - the shots and the shots on target (IA-567, ``fbi.familylevel.own.VERSION``: the API does
not import that package, and a test holds the two equal)."""
SIGNED: Final = "signed"
"""The suffix of the origin of a family figure the owner signed (``family-v1:signed``): its error is not the raw model's."""

OU_LADDER: Final = tuple(Decimal(n) + Decimal("0.5") for n in range(8))
"""0.5 ... 7.5: «más de N goles» for every N a match can reasonably reach, priced or not."""
AH_LADDER: Final = tuple(Decimal(n) / 2 for n in range(-9, 10))
"""-4.5 ... +4.5 by halves, the home side's line: every margin a side can be asked to win by."""
TEAM_LADDER: Final = tuple(Decimal(n) + Decimal("0.5") for n in range(5))
"""0.5 ... 4.5: the goals of one side."""

RISK_RULE_DIFFERS: Final = "regla_distinta_entre_casas"

FIXTURE_SQL: Final = """
SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, th.name AS home_name, ta.name AS away_name, c.name AS competition,
       (SELECT s.class FROM analytics.competition_data_scores s WHERE s.competition_season_id = f.competition_season_id) AS data_class,
       EXISTS (SELECT 1 FROM analytics.fixture_validation v WHERE v.fixture_id = f.id AND v.state = 'QUARANTINED') AS quarantined
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = %(f)s
"""

Key = tuple[str, str, Decimal]
"""(market unit, selection, the selection's own line)."""


@dataclass(frozen=True, slots=True)
class Measured:
    """An error measured against matches already played: the figure, how many settled figures it was measured on and where it comes from."""

    error: float
    n: int | None
    source: str


@dataclass(frozen=True, slots=True)
class Errors:
    """The measured errors the caller brings, by (origin, market unit, line) or, for every line of a market, (origin, market unit, None)."""

    entries: Mapping[tuple[str, str, Decimal | None], Measured] = field(default_factory=dict)

    def lookup(self, origin: str, unit: str, line: Decimal) -> Measured | None:
        return self.entries.get((origin, unit, sf.line_of(line))) or self.entries.get((origin, unit, None))


NO_ERRORS: Final = Errors()


@dataclass(frozen=True, slots=True)
class Sheet:
    fixture_id: int
    kickoff_at: datetime
    home: str
    away: str
    competition: str
    data_class: str | None
    quarantined: bool
    moment: datetime
    rows: tuple[sheet.Row, ...]
    goal_models: tuple[str, ...]
    """The goal models whose score matrix was rebuilt for this match (none: no goal model forecasts it)."""
    catalog_version: str
    version: str = sheet.VERSION
    ball: possession.Ball | None = None
    """How much of the ball each side will have (IA-581): no market of ours, said beside them."""

    @property
    def data_fit(self) -> bool:
        return not self.quarantined and self.data_class not in forecast_service.NOT_FIT


POSSESSION_SQL: Final = """
SELECT f.kickoff_at, f.home_team_id, f.away_team_id, h.possession_pct::float8 AS share
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.fixture_team_stats h ON h.fixture_id = f.id AND h.team_side = 'home' AND h.source = 'api-football'
  JOIN core.fixture_team_stats a ON a.fixture_id = f.id AND a.team_side = 'away' AND a.source = 'api-football'
 WHERE cs.competition_id = (SELECT s.competition_id FROM core.fixtures x JOIN core.competition_seasons s ON s.id = x.competition_season_id WHERE x.id = %(f)s)
   AND f.status_group = 'finished' AND f.kickoff_at > %(since)s AND f.kickoff_at < %(at)s
   AND h.possession_pct + a.possession_pct BETWEEN 99 AND 101
 ORDER BY f.kickoff_at, f.id
"""
"""The share of the ball of the home side in the matches of the competition whose two shares add up."""


def ball_of(conn: Conn, fixture_id: int, home_id: int, away_id: int, *, at: datetime) -> possession.Ball | None:
    """What is said of the possession of a match (``fbi.market.possession``)."""
    played = fetch_all(conn, POSSESSION_SQL, {"f": fixture_id, "at": at, "since": at - timedelta(days=possession.HISTORY_DAYS)})
    return possession.ball([possession.Shared(r["kickoff_at"], int(r["home_team_id"]), int(r["away_team_id"]), float(r["share"])) for r in played],
                           home_id, away_id, at=at)


# -- the prices -------------------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class _Priced:
    price: sheet.Price
    lead: CurrentQuote
    status: MarketStatus


consensus: Final = implied
"""The houses' consensus without the margin, by Shin's method: the one of the board of prices since IA-573 (``fbi.market.in_force.implied``)."""


def _prices(quotes: Sequence[CurrentQuote], cat: MarketCatalogue, moment: datetime) -> dict[Key, _Priced]:
    """Every selection our houses price now, under the catalogue's unit of its market."""
    by_market: dict[str, list[CurrentQuote]] = defaultdict(list)
    for q in quotes:
        by_market[market_key(q.bet_id, q.period, q.subject)].append(q)
    out: dict[Key, _Priced] = {}
    for rows in by_market.values():
        lead = min(rows, key=lambda q: q.bet_id)
        status = cat.for_bet(lead.bet_id)
        fair = consensus(rows)
        by_sel: dict[tuple[str, Decimal], list[CurrentQuote]] = defaultdict(list)
        for q in rows:
            by_sel[(q.selection, q.line)].append(q)
        for (sel, line), qs in by_sel.items():
            top = max(qs, key=lambda q: (q.odds, -q.bookmaker_id))
            found = fair.get((sel, line))
            books = len({q.bookmaker_id for q in qs})
            key = (status.key, sel, sf.line_of(line))
            held = out.get(key)
            if held is not None and held.price.books >= books:
                continue  # two provider markets under one unit: the one more houses price
            out[key] = _Priced(sheet.Price(
                best_odds=float(top.odds), house=top.bookmaker, books=books, p_market=None if found is None else float(found[0]),
                market_books=0 if found is None else int(found[1]),
                age_minutes=max(0, int((moment - top.captured_at).total_seconds() // 60))), lead, status)
    return out


# -- PrediGol's figures -----------------------------------------------------------------------------------------------------------------------

def ladder(priced: Iterable[Key]) -> list[sf.PriceKey]:
    """What the single figure is asked for: the whole ladder of each market of lines and every line a house prices."""
    keys: list[sf.PriceKey] = [sf.key_of("OU", "Over", x) for x in OU_LADDER]
    keys += [sf.key_of("AH", "Home", x) for x in AH_LADDER]
    keys += [sf.key_of(m, "Over", x) for m in ("OU_HOME", "OU_AWAY") for x in TEAM_LADDER]
    keys += [sf.key_of(*k) for k in priced if k[0] in sf.MENU]
    return keys


def _figure_estimate(fig: sf.Figure, cal: CalibrationState, errors: Errors) -> sheet.Estimate:
    sealed = fig.calibration == CALIBRATED
    measured: Measured | None = None
    if sealed:
        market = "1X2" if fig.source == sf.SOURCE_RESULT else fig.market_key
        wf = cal.wf.get((market, fig.model)) or {}
        if wf.get("ece_cal") is not None:
            measured = Measured(float(wf["ece_cal"]), None if wf.get("n") is None else int(wf["n"]), f"walk-forward {market}/{fig.model}")
    else:
        measured = errors.lookup(FIGURE_ORIGIN, fig.market_key, fig.line)
    return sheet.Estimate(
        win=fig.p, push=fig.push, win_model=fig.p_model, sealed=sealed, basis=fig.basis, origin=FIGURE_ORIGIN, model=fig.model,
        source=fig.source, error=None if measured is None else measured.error, error_n=None if measured is None else measured.n,
        error_source=None if measured is None else measured.source)


def _family_estimates(rows: Sequence[Mapping[str, Any]], signed: Sequence[Mapping[str, Any]], errors: Errors, *,
                      version: str = FAMILY_ORIGIN) -> dict[Key, sheet.Estimate]:
    """The newest sets of ``family-v1``: the signed number where the owner signed one, the model's own everywhere else. With another
    ``version`` (``family-own-v1``: the shots, IA-567), the sets of that one, whose errors are asked for under its own name."""
    sealed = {(str(r["market_key"]), str(r["selection"]), sf.line_of(r["line"])): r for r in signed}
    out: dict[Key, sheet.Estimate] = {}
    for r in rows:
        key = (str(r["market_key"]), str(r["selection"]), sf.line_of(r["line"]))
        raw = float(r["p_model"]) if r.get("p_model") is not None else float(r["p"])
        s = sealed.get(key)
        origin = version if s is None else f"{version}:{SIGNED}"
        measured = errors.lookup(origin, key[0], key[2])
        out[key] = sheet.Estimate(
            win=float(r["p"]) if s is None else float(s["p"]), push=0.0, win_model=raw, sealed=s is not None,
            basis=str(r.get("basis") or "no_champion") if s is None else str(s["basis"]), origin=version,
            model=str(r.get("model_name") or version), source="family", error=None if measured is None else measured.error,
            error_n=None if measured is None else measured.n, error_source=None if measured is None else measured.source)
    return out


NOT_IN_CATALOGUE: Final = "fuera_del_catalogo"
"""The reason the catalogue gives a key it does not hold (``MarketCatalogue.status``)."""
LADDER_SOURCE: Final = "ladder"
"""The source of a figure read off the half lines beside it."""


def _stated_over(unit: str, line: Decimal, estimates: Mapping[Key, sheet.Estimate]) -> sheet.Estimate | None:
    """What a family states for «over» at a half line of the market, or None."""
    found = estimates.get((unit, "Over", sf.line_of(line)))
    return found if found is not None and found.origin == FAMILY_ORIGIN and found.source == "family" else None


def ladder_estimate(key: Key, estimates: Mapping[Key, sheet.Estimate]) -> sheet.Estimate | None:
    """A whole or a quarter line of a count (the corners, the cards, the goals of a half), read off the half lines the family states: a
    count passes a whole line L when it passes L + 1/2 and lands on it with what is left between L - 1/2 and L + 1/2, and a quarter line
    is half the stake on each of its two neighbours (``fbi.forecasting.ladder``, ``fbi.models.lines``). None when a neighbour is not
    stated, or when two figures sealed apart leave less than nothing on the line. It is sealed only if every neighbour is, and its error
    is the largest of theirs (None when one of them has none)."""
    unit, selection, line = key
    if selection not in ("Over", "Under") or line % 1 == Decimal("0.5"):
        return None
    legs = quarter_legs(line) or (line,)
    wins: list[float] = []
    pushes: list[float] = []
    models: list[float] = []
    used: list[sheet.Estimate] = []
    for leg in legs:
        if leg % 1 == Decimal("0.5"):
            at = _stated_over(unit, leg, estimates)
            if at is None:
                return None
            over, push, over_model, push_model, around = at.win, 0.0, at.win_model, 0.0, [at]
        else:
            below, above = _stated_over(unit, leg - Decimal("0.5"), estimates), _stated_over(unit, leg + Decimal("0.5"), estimates)
            if below is None or above is None or below.win < above.win:
                return None
            over, push, over_model, around = above.win, below.win - above.win, above.win_model, [below, above]
            push_model = max(0.0, below.win_model - above.win_model)
        wins.append(over if selection == "Over" else 1.0 - over - push)
        models.append(over_model if selection == "Over" else 1.0 - over_model - push_model)
        pushes.append(push)
        used += around
    errors = [e.error for e in used]
    counts = [e.error_n for e in used if e.error_n is not None]
    measured = None if any(x is None for x in errors) else max(x for x in errors if x is not None)
    sealed = all(e.sealed for e in used)
    return sheet.Estimate(
        win=sum(wins) / len(wins), push=sum(pushes) / len(pushes), win_model=min(1.0, max(0.0, sum(models) / len(models))),
        sealed=sealed, basis=LADDER_SOURCE if sealed else next(e.basis for e in used if not e.sealed), origin=FAMILY_ORIGIN,
        model=used[0].model, source=LADDER_SOURCE, error=measured, error_n=min(counts) if measured is not None and counts else None,
        error_source=None if measured is None else "el mayor de sus líneas vecinas")


HALVES: Final = ("1H", "2H")
HALF_AH_LADDER: Final = tuple(Decimal(n) / 2 for n in (-3, -2, -1, 1, 2, 3))
"""The handicaps of a half the sheet states whether a house prices them or not: the home side from -1.5 to +1.5 (0 is the draw no bet
the family already states). Any other one a house prices is read the same way."""


def _half_means(period: str, estimates: Mapping[Key, sheet.Estimate]) -> tuple[float, float, sheet.Estimate] | None:
    """The mean goals of each side in a half, from the chance the family states that the side scores in it (its line 0.5, the model's
    own number: ``half_goals.mean_of``). None when the family did not state both."""
    means: list[float] = []
    stated: sheet.Estimate | None = None
    for side in ("HOME", "AWAY"):
        at = _stated_over(f"OU_{side}_{period}", Decimal("0.5"), estimates)
        mean = None if at is None else half_goals.mean_of(at.win_model)
        if at is None or mean is None:
            return None
        means.append(mean)
        stated = at
    return (means[0], means[1], stated) if stated is not None else None


def half_estimate(key: Key, estimates: Mapping[Key, sheet.Estimate], errors: Errors = NO_ERRORS) -> sheet.Estimate | None:
    """The Asian handicap (``AH_1H``, ``AH_2H``) and odd/even (``OE_1H``, ``OE_2H``) of a half (IA-562). The family of the goals of a
    half does not store them - a handicap is one line per outcome, which the forecast table has no column for - but it states what they
    are made of: each side's goals in the half, a Poisson count, the two sides independent. Its two means are read off the lines it
    stores (``_half_means``) and the bet off the two distributions (``fbi.market.half_goals``: the family's own arithmetic, which a
    test holds equal to ``families.derive``). Measured on 26 Dec 2026 over the 12-month walk-forward of the family (29,820 matches):
    reading the distributions off the stored ladders with their tails lumped instead differs from the family by up to 6.6 points in
    a lopsided half.

    It is the model's own number, never sealed. A handicap is looked up in ``errors`` by the HOME side's line (the away side at +0.5
    is the home side at -0.5); odd/even by line 0."""
    unit, selection, line = key
    kind, _, period = unit.partition("_")
    if not half_goals.POISSON or kind not in ("AH", "OE") or period not in HALVES:
        return None
    found = _half_means(period, estimates)
    if found is None:
        return None
    home_mean, away_mean, stated = found
    if kind == "OE":
        odd = half_goals.odd(home_mean, away_mean)
        if selection not in ("Odd", "Even"):
            return None
        win, push, at_line = (odd if selection == "Odd" else 1.0 - odd), 0.0, Decimal(0)
    else:
        if selection not in ("Home", "Away"):
            return None
        at_line = line if selection == "Home" else -line
        home_wins, push, away_wins = half_goals.handicap(home_mean, away_mean, at_line)
        win = home_wins if selection == "Home" else away_wins
    measured = errors.lookup(FAMILY_ORIGIN, unit, at_line)
    return sheet.Estimate(
        win=win, push=push, win_model=win, sealed=False, basis=stated.basis, origin=FAMILY_ORIGIN, model=stated.model, source=LADDER_SOURCE,
        error=None if measured is None else measured.error, error_n=None if measured is None else measured.n,
        error_source=None if measured is None else measured.source)


def half_keys(estimates: Mapping[Key, sheet.Estimate]) -> list[Key]:
    """What the sheet states of the handicap and odd/even of each half whether a house prices it or not: ``HALF_AH_LADDER`` for both
    sides and the two outcomes of odd/even, for every half whose two means the family states."""
    out: list[Key] = []
    for period in HALVES:
        if not half_goals.POISSON or _half_means(period, estimates) is None:
            continue
        out += [(f"AH_{period}", side, sf.line_of(x)) for x in HALF_AH_LADDER for side in ("Home", "Away")]
        out += [(f"OE_{period}", word, sf.line_of(Decimal(0))) for word in ("Odd", "Even")]
    return out


# -- the corners and the shots of each half (IA-563, IA-568) ------------------------------------------------------------------------------------

def _half_lines(first: int, last: int) -> tuple[Decimal, ...]:
    return tuple(Decimal(n) + Decimal("0.5") for n in range(first, last + 1))


HALF_LADDERS: Final[Mapping[str, Mapping[str, tuple[tuple[int, int], tuple[int, int]]]]] = {
    "CORNERS": {"1H": ((1, 8), (0, 5)), "2H": ((1, 9), (0, 5))}, "SHOTS": {"1H": ((6, 18), (2, 11)), "2H": ((8, 21), (2, 13))},
    "SOT": {"1H": ((1, 7), (0, 4)), "2H": ((1, 8), (0, 5))}}
"""The half lines the sheet states of each count of a half whether a house prices them or not - the first and the last ``n`` of ``n + 0.5`` -, of the
total and of each side's. Bet 77 (the corners of the first half) is the only one of these markets our houses price; the rest have no bet read."""


def ladder_of(half: half_counts.HalfUnit) -> tuple[Decimal, ...]:
    total, side = HALF_LADDERS[half.count][half.period]
    return _half_lines(*(total if half.subject == "match" else side))


MatchCounts = Mapping[str, tuple[float, float, sheet.Estimate]]


def match_counts(estimates: Mapping[Key, sheet.Estimate]) -> MatchCounts:
    """The mean and the dispersion of the corners, the shots and the shots on target of the match and of each side, read back off the half lines
    that are stored (the model's own numbers: ``half_corners.recover``), with one of those lines to say whose figure it is. A market whose stored
    lines are not those of such a count is left out: nothing is read off it."""
    out: dict[str, tuple[float, float, sheet.Estimate]] = {}
    for base in sorted({unit.base for unit in half_counts.UNITS.values()}):
        stated = {k[2]: e for k, e in estimates.items() if k[0] == base and k[1] == "Over" and k[2] % 1 == Decimal("0.5")
                  and e.origin in (FAMILY_ORIGIN, OWN_ORIGIN) and e.source == "family"}
        found = half_corners.recover({line: e.win_model for line, e in stated.items()})
        if found is not None:
            out[base] = (found[0], found[1], stated[min(stated)])
    return out


def half_count_rule(unit: str) -> str | None:
    """The key of the settlement rule IN FORCE that grades that count of a half, or None while none can (of the corners, with
    ``FBI_CORNERS_BY_HALF`` off: the first version of the rule says the figure does not exist)."""
    half = half_counts.UNITS.get(unit)
    rule = None if half is None else RULES_BY_MEASURE.get(half.measure)
    return rule.key if rule is not None and rule.liquidable else None


def half_count_estimate(key: Key, counts: MatchCounts, errors: Errors = NO_ERRORS) -> sheet.Estimate | None:
    """«Over» or «under» a half line of the corners or the shots of one half: the match's count as it is stated, thinned by the measured share that
    falls in that half (``fbi.market.half_counts``). The model's own number, never sealed; its error is the caller's, measured for that market
    and line. None for any other market or line (a whole line of a half is not read: the houses do not settle it alike), and while no rule
    in force can grade the half."""
    unit, selection, line = key
    half = half_counts.UNITS.get(unit)
    if half is None or selection not in ("Over", "Under") or line % 1 != Decimal("0.5") or half_count_rule(unit) is None:
        return None
    found = counts.get(half.base)
    if found is None:
        return None
    mean, phi, stated = found
    passes = half_corners.over(half.cells(mean, phi), line)
    win = passes if selection == "Over" else 1.0 - passes
    measured = errors.lookup(stated.origin, unit, line)
    return sheet.Estimate(
        win=win, push=0.0, win_model=win, sealed=False, basis=stated.basis, origin=stated.origin, model=stated.model, source=LADDER_SOURCE,
        error=None if measured is None else measured.error, error_n=None if measured is None else measured.n,
        error_source=None if measured is None else measured.source)


def half_count_keys(counts: MatchCounts) -> list[Key]:
    """What the sheet states of the corners and the shots of each half whether a house prices it or not."""
    return [(unit, word, sf.line_of(line)) for unit, half in half_counts.UNITS.items() if half.base in counts for line in ladder_of(half)
            for word in ("Over", "Under")]


def own_status(unit: str) -> MarketStatus | None:
    """The state of a market PrediGol states and no provider bet of the catalogue carries (the counts of a half but one): judged by the catalogue's
    own rules (``market_status.judge``) with the facts of a market that has a rule in force and that nobody prices - ``no_ofrecer``,
    ``sin_cuotas``. None for any other key, and while no rule in force grades it."""
    half, rule_key = half_counts.UNITS.get(unit), half_count_rule(unit)
    if half is None or rule_key is None:
        return None
    entry = CatalogEntry(key=unit, name="", family="corners" if half.count == "CORNERS" else "shots", period=half.period, subject=half.subject,
                         kind="over_under", bet_ids=(), extracted=False, rule_key=rule_key, rule_reason="ok")
    evidence = Evidence(rule_registered=True)
    state, reason = judge(entry, evidence)
    return MarketStatus(entry, evidence, state, reason)


# -- one figure for the whole house (IA-576) ----------------------------------------------------------------------------------------------------

MEASURED: Final = "measured"
"""What such a figure rests on (``Estimate.basis``): its line was measured against matches already played, and passed."""
STATED: Final = "stated"
"""And what the three figures the page states as its forecast rest on: their champion."""
MEASUREMENT: Final = "medición de cada línea (reader_lines-v1)"


def _told(key: Key, lines: reader_lines.ReaderLines, stated: Mapping[Key, Mapping[str, Any]], held: sheet.Estimate | None,
          odds: float | None = None) -> sheet.Estimate | None:
    """What the page of the match says of a price, as an estimate of the sheet; None where a reader is told nothing. What the sheet had
    already of the selection stays in it: the chance that the stake comes back, the model's own number and, for a figure with no
    measurement of its own, its error. A line the owner signed that nothing measured says (IA-579) is not touched: the page says that same number, and
    its error is the signature's."""
    unit, selection, line = key
    if (unit, line) in lines.signed:
        return None
    row = stated.get(key)
    figure = lines.told(unit, selection, line, odds) if row is None else None
    p = float(row["p"]) if row is not None else None if figure is None else figure.p
    if p is None:
        return None
    measured, push = lines.error(unit, selection, line) if row is None else None, 0.0 if held is None else held.push
    win = p * (1.0 - push)
    return sheet.Estimate(
        win=win, push=push, win_model=win if held is None else held.win_model, sealed=True, basis=STATED if row is not None else MEASURED,
        origin=forecast_service.VERSION if row is not None else reader_lines.ORIGIN,
        model=str(row["model_name"]) if row is not None and row.get("model_name") else reader_lines.ORIGIN if held is None else held.model,
        source="page", error=measured[0] if measured is not None else None if held is None else held.error,
        error_n=measured[1] if measured is not None else None if held is None else held.error_n,
        error_source=MEASUREMENT if measured is not None else None if held is None else held.error_source)


# -- the sheet --------------------------------------------------------------------------------------------------------------------------------

def _market_risks(rule_key: str | None) -> tuple[str, ...]:
    text = TEXT_BY_KEY.get(rule_key) if rule_key else None
    return (RISK_RULE_DIFFERS,) if text is not None and text.may_differ else ()


def _rule_key(status: MarketStatus, unit: str) -> str | None:
    if status.entry.rule_key:
        return status.entry.rule_key
    rule = rule_of(unit)
    return None if rule is None else rule.key


def assemble(*, priced: Mapping[Key, _Priced], estimates: Mapping[Key, sheet.Estimate], cat: MarketCatalogue, data_fit: bool
             ) -> tuple[sheet.Row, ...]:
    """One row per selection that has a price or a figure (pure)."""
    rows: list[sheet.Row] = []
    for key in sorted(set(priced) | set(estimates), key=lambda k: (k[0], k[2], k[1])):
        unit, selection, line = key
        p = priced.get(key)
        status = p.status if p is not None else cat.status(unit)
        if p is None and status.reason == NOT_IN_CATALOGUE:
            status = own_status(unit) or status
        entry = status.entry
        rule_key = _rule_key(status, unit)
        rows.append(sheet.row(
            unit=unit, family=p.lead.family if p is not None else entry.family, period=p.lead.period if p is not None else entry.period,
            subject=p.lead.subject if p is not None else entry.subject, kind=p.lead.kind if p is not None else entry.kind, line=line,
            selection=selection, price=None if p is None else p.price, estimate=estimates.get(key), state=status.state,
            state_reason=status.reason, rule_key=rule_key, data_fit=data_fit, market_risks=_market_risks(rule_key)))
    return tuple(rows)


def build(conn: Conn, fixture_id: int, *, at: datetime | None = None, errors: Errors = NO_ERRORS,
          catalogue: MarketCatalogue | None = None) -> Sheet:
    """The sheet of the match as of ``at`` (now). Reading only."""
    moment = at or now()
    fx = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fx is None:
        raise ApiError(404, "not_found", "not found")
    cat = catalogue or load_catalogue()
    data_fit = not fx["quarantined"] and fx["data_class"] not in forecast_service.NOT_FIT
    book = book_in_force(conn, fixture_id, shown=True)
    priced = _prices(unify(book.quotes) if book is not None else [], cat, moment)

    estimates: dict[Key, sheet.Estimate] = {}
    goal_models: tuple[str, ...] = ()
    if data_fit:  # the gate of every forecast: a match whose data is not fit gets no figure (``match_intelligence.read_figures``)
        cal = calibration_state(conn, at=moment)
        found = figures_at(conn, [fixture_id], at=moment, cal=cal, extra={fixture_id: ladder(priced)}).get(fixture_id)
        if found is not None:
            goal_models = tuple(sorted(name for name, inv in found.matrices.items() if inv is not None))
            for k, fig in found.figures.items():
                estimates[k] = _figure_estimate(fig, cal, errors)
        family_rows = forecast_service.whole_double_chances(fetch_all(
            conn, forecast_service.FORECAST_SQL, {"f": fixture_id, "version": FAMILY_ORIGIN, "at": moment}))
        if family_rows:
            counts, outcomes = forecast_service.family_calibrators(conn, moment)
            signed = forecast_service.signed_family_sets(family_rows, counts=counts, outcomes=outcomes)
            for k, e in _family_estimates(family_rows, signed, errors).items():
                estimates.setdefault(k, e)  # a market of the whole match is the single figure's
            for k in priced:
                if k not in estimates:
                    read_off = ladder_estimate(k, estimates)
                    if read_off is not None:
                        estimates[k] = read_off
            for k in (*priced, *half_keys(estimates)):  # IA-562: the handicap and odd/even of each half, priced or not
                if k not in estimates:
                    of_half = half_estimate(k, estimates, errors)
                    if of_half is not None and cat.status(k[0]).state != sheet.NO_OFFER:
                        estimates[k] = of_half
        own_rows = fetch_all(conn, forecast_service.FORECAST_SQL, {"f": fixture_id, "version": OWN_ORIGIN, "at": moment})
        for k, e in _family_estimates(own_rows, (), errors, version=OWN_ORIGIN).items():  # IA-567, IA-568: the shots and the fouls
            estimates.setdefault(k, e)
        counts_of_match = match_counts(estimates)
        for k in (*priced, *half_count_keys(counts_of_match)):  # IA-563, IA-568: the corners and the shots of each half, priced or not
            if k not in estimates:
                of_count = half_count_estimate(k, counts_of_match, errors)
                if of_count is not None:
                    estimates[k] = of_count
        stated = {(str(r["market_key"]), str(r["selection"]), sf.line_of(r["line"])): r
                  for r in forecast_service.stated_rows(conn, fixture_id, at=moment) if r["calibration"] == CALIBRATED}
        lines = reader_lines.read(conn, fixture_id, at=moment, stated=list(stated.values()))
        if lines is not None:
            for k in {**estimates, **priced, **stated}:
                page = _told(k, lines, stated, estimates.get(k), priced[k].price.best_odds if k in priced else None)
                if page is not None:
                    estimates[k] = page
    return Sheet(
        fixture_id=fixture_id, kickoff_at=fx["kickoff_at"], home=str(fx["home_name"]), away=str(fx["away_name"]),
        competition=str(fx["competition"]), data_class=fx["data_class"], quarantined=bool(fx["quarantined"]), moment=moment,
        rows=assemble(priced=priced, estimates=estimates, cat=cat, data_fit=data_fit), goal_models=goal_models,
        catalog_version=cat.catalog_version, ball=ball_of(conn, fixture_id, int(fx["home_team_id"]), int(fx["away_team_id"]), at=moment) if data_fit else None)


def _ball_json(b: possession.Ball | None) -> dict[str, Any] | None:
    if b is None:
        return None
    low, high = b.between()
    home, level, away = b.more
    return {"home_pct": round(b.expected, 1), "between_pct": [round(low, 1), round(high, 1)], "in_ten": 8,
            "more": {"home": round(100 * home, 1), "level": round(100 * level, 1), "away": round(100 * away, 1)},
            "over": {str(line): round(100 * b.over(line), 1) for line in possession.LINES}, "seen": b.seen,
            "error_pts": round(100 * possession.ERROR, 1), "error_n": possession.MEASURED_ON, "version": possession.VERSION}


def as_json(s: Sheet) -> dict[str, Any]:
    """The sheet as plain data (the report and, later, the private contract)."""
    def pct(x: float | None) -> float | None:
        return None if x is None else round(100 * x, 2)

    rows: list[dict[str, Any]] = []
    for r in s.rows:
        p, e = r.price, r.estimate
        rows.append({
            "unit": r.unit, "family": r.family, "period": r.period, "subject": r.subject, "kind": r.kind, "line": float(r.line),
            "selection": r.selection, "state": r.state, "state_reason": r.state_reason, "rule": r.rule_key,
            "price": None if p is None else {
                "best_odds": p.best_odds, "house": p.house, "books": p.books, "implied_pct": pct(p.p_implied),
                "market_pct": pct(p.p_market), "market_books": p.market_books, "age_minutes": p.age_minutes},
            "estimate": None if e is None else {
                "pct": pct(e.p), "model_pct": pct(e.p_model), "push_pct": pct(e.push), "sealed": e.sealed, "basis": e.basis,
                "origin": e.origin, "model": e.model, "source": e.source, "error_pts": pct(e.error), "error_n": e.error_n,
                "error_source": e.error_source},
            "gap_pts": pct(r.gap), "cautious_pct": pct(r.cautious), "own_odds": r.own_odds, "min_odds": r.min_odds,
            "class": r.verdict.klass, "class_name": r.verdict.name, "passed": sorted(r.verdict.passed),
            "research": r.verdict.research, "reasons": list(r.verdict.reasons), "eligible": r.verdict.eligible, "why": r.verdict.why, "detail": r.verdict.detail,
            "research_why": r.verdict.research_why, "risks": list(r.risks)})
    return {"version": s.version, "fixture_id": s.fixture_id, "kickoff_at": s.kickoff_at.isoformat(), "home": s.home, "away": s.away,
            "competition": s.competition, "data_class": s.data_class, "quarantined": s.quarantined, "data_fit": s.data_fit,
            "moment": s.moment.isoformat(), "goal_models": list(s.goal_models), "catalog_version": s.catalog_version,
            "classes": {sheet.CLASS_NAMES[k]: v for k, v in sheet.count_by_class(s.rows).items()}, "possession": _ball_json(s.ball), "rows": rows}
