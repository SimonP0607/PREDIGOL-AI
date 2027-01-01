"""What was expected and what happened, line by line (IA-672): every selection of the seal settled with the rule of its market, and the ones the page told by their name. Pure.

Nothing is worked out again: the figure is the one the seal kept and the settlement is the one that settles a pick (``fbi.picks.count_settlement``) on the numbers the market is
settled on (``market.fixture_outcomes``). A line whose number nobody counted is not settled - never lost.

THE TALLY of a market counts, at each of its lines, the side the page saw likelier: how many of them happened, beside how many would have if every figure kept its word. The lines
of a match go together - more than 1.5, 2.5 and 3.5 goals are the same goals -, so a tally tells a match and proves nothing about the figures: that is asked of many matches
together (``fbi.intel.calibration_watch``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from typing import Any, Final

from fbi.api.services.aftermath import seal
from fbi.market.catalogue import market_key_for
from fbi.market.rules import RULES_BY_KEY, Rule, rule_for
from fbi.odds.quote_taxonomy import catalogue_specs
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status

LETTERS: Final[Mapping[Status, str]] = {Status.WIN: "W", Status.HALF_WIN: "w", Status.PUSH: "P", Status.HALF_LOSS: "l", Status.LOSS: "L"}
UNKNOWN: Final = "-"
HAPPENED: Final = frozenset("Ww")
"""It happened, whole or by half (a quarter line)."""
FAILED: Final = frozenset("Ll")

TOLD: Final[Mapping[str, tuple[str, Mapping[str, str]]]] = {
    "1X2": ("1X2", {"home": "Home", "draw": "Draw", "away": "Away"}), "OU": ("OU", {"over": "Over", "under": "Under"}), "BTTS": ("BTTS", {"yes": "Yes", "no": "No"}),
    "corners": ("CORNERS_OU", {"over": "Over", "under": "Under"}), "cards": ("CARDS_OU", {"over": "Over", "under": "Under"}), "goals_1h": ("OU_1H", {"over": "Over", "under": "Under"})}
"""What the page tells by its name (``seal.expects``): the market of each, and its selections by their outcome."""
COUNTED: Final[Mapping[str, tuple[str, str]]] = {
    "OU": ("goals_ft_home", "goals_ft_away"), "corners": ("corners_ft_home", "corners_ft_away"), "cards": ("cards_lines_ft_home", "cards_lines_ft_away"),
    "goals_1h": ("goals_1h_home", "goals_1h_away")}
"""The number that settles each of the counts."""


@dataclass(frozen=True, slots=True)
class Bet:
    kind: str
    subject: str
    rule: Rule


@lru_cache(maxsize=1)
def bets() -> Mapping[str, Bet]:
    """How each market of the catalogue is graded, by its unit."""
    out: dict[str, Bet] = {}
    for spec in catalogue_specs():
        unit, rule = market_key_for(spec), rule_for(spec)
        if unit is not None and rule is not None:
            out.setdefault(unit, Bet(spec.kind, spec.subject, rule))
    return out


def letter(rule: Rule | None, kind: str, subject: str, selection: str, line: Decimal, outcome: Mapping[str, Any]) -> str:
    """How a selection was settled; ``-``: nobody counted what settles it."""
    if rule is None:
        return UNKNOWN
    try:
        status = settle_numbers(rule, kind, subject, selection, line, outcome)
    except ValueError:
        return UNKNOWN
    return UNKNOWN if status is None else LETTERS.get(status, UNKNOWN)


def grades(content: Mapping[str, Any], outcome: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    """Market by market and selection by selection, a letter for each line of the seal, in the seal's own order: the two are read side by side."""
    out: dict[str, dict[str, str]] = {}
    for x in seal.lines(content):
        rule = None if x.rule is None else RULES_BY_KEY.get(x.rule)
        said = letter(rule, x.kind, x.subject, x.selection, x.line, outcome)
        row = out.setdefault(x.key, {})
        row[x.selection] = row.get(x.selection, "") + said
    return out


def tally(content: Mapping[str, Any], graded: Mapping[str, Mapping[str, str]]) -> dict[str, Any]:
    """Of each market, the likelier side at each of its lines: how many were told, how many happened and how many were to be expected."""
    best: dict[tuple[str, str, Decimal], tuple[float, str]] = {}
    at: dict[tuple[str, str], int] = {}
    for x in seal.lines(content):
        place = at.get((x.key, x.selection), 0)
        at[(x.key, x.selection)] = place + 1
        if x.page is None:
            continue
        said = graded[x.key][x.selection][place]
        of_line = (x.key, x.unit, x.line)
        if of_line not in best or x.page > best[of_line][0]:
            best[of_line] = (x.page, said)
    markets: dict[tuple[str, str], list[float]] = {}
    for (key, unit, _), (page, said) in best.items():
        if said in HAPPENED or said in FAILED:
            row = markets.setdefault((key, unit), [0, 0, 0.0])
            row[0] += 1
            row[1] += said in HAPPENED
            row[2] += page
    rows: list[dict[str, Any]] = [{"key": key, "unit": unit, "told": int(n), "happened": int(y), "expected": round(p, 2)} for (key, unit), (n, y, p) in sorted(markets.items())]
    return {"told": sum(r["told"] for r in rows), "happened": sum(r["happened"] for r in rows), "expected": round(sum(r["expected"] for r in rows), 2), "markets": rows}


def told(content: Mapping[str, Any], outcome: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What the page saw likeliest of each thing it tells by its name, what the houses said of the same, and what happened; ``in_chronicle``: «Qué puede esperarse» said it."""
    said = content.get("expects")
    if not isinstance(said, Mapping) or seal.is_empty(said):
        return []
    chronicle = content.get("chronicle")
    announced = set() if not isinstance(chronicle, Mapping) or seal.is_empty(chronicle) else set(chronicle.get("announced") or ())
    houses = {(x.unit, x.selection, x.line): (x.houses, x.houses_in) for x in seal.lines(content)}
    out = []
    for name, (unit, selections) in TOLD.items():
        e = said.get(name)
        if e is None or e["outcome"] not in selections:
            continue
        line, selection = Decimal(str(e["line"] if e["line"] is not None else 0)), selections[e["outcome"]]
        bet = bets()[unit]
        how = letter(bet.rule, bet.kind, bet.subject, selection, line, outcome)
        theirs, many = houses.get((unit, selection, line), (None, 0))
        out.append({"market": name, "outcome": e["outcome"], "line": e["line"], "p": e["p"], "houses": None if theirs is None else {"p": seal.whole(theirs), "books": many},
                    "happened": True if how in HAPPENED else False if how in FAILED else None, "found": found(name, outcome), "in_chronicle": name in announced})
    return out


def found(name: str, outcome: Mapping[str, Any]) -> str | int | None:
    """What there was of a thing the page tells: who won, whether both scored, or how many."""
    home, away = outcome.get("goals_ft_home"), outcome.get("goals_ft_away")
    if name in ("1X2", "BTTS"):
        if home is None or away is None:
            return None
        if name == "BTTS":
            return "yes" if home and away else "no"
        return "home" if home > away else "away" if away > home else "draw"
    pair = [outcome.get(c) for c in COUNTED[name]]
    return None if any(x is None for x in pair) else sum(int(x) for x in pair if x is not None)


def stated(content: Mapping[str, Any], *, calibrated: bool = True) -> dict[str, dict[str, float]]:
    """The figures the page states of the result, the 2.5 goals and both to score, by selection: the calibrated ones, which are the ones a rule may lean on."""
    rows = content.get("stated")
    if not isinstance(rows, list):
        return {}
    return {str(r["market"]): {s: p / seal.WHOLE for s, p in r["p"].items() if p is not None} for r in rows
            if (r["calibrated"] or not calibrated) and (r["market"] != "OU" or float(r["line"]) == 2.5)}


def came_out(market: str, outcome: Mapping[str, Any]) -> str | None:
    """The selection of a stated market that happened."""
    home, away = outcome.get("goals_ft_home"), outcome.get("goals_ft_away")
    if home is None or away is None:
        return None
    if market == "1X2":
        return "Home" if home > away else "Away" if away > home else "Draw"
    return ("Over" if home + away > 2 else "Under") if market == "OU" else ("Yes" if home and away else "No")


def letters(graded: Mapping[str, Mapping[str, str]]) -> Iterable[str]:
    return (c for rows in graded.values() for row in rows.values() for c in row)


__all__ = ["FAILED", "HAPPENED", "TOLD", "UNKNOWN", "Bet", "bets", "came_out", "found", "grades", "letter", "letters", "stated", "tally", "told"]
