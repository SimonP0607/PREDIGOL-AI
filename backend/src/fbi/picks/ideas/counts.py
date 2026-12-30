"""The corners, the cards and the shots (IA-636, ``counts-v1``; the seventh decision of the owner's seventh axis): what each fact says of them, and with which market and
line an idea about them is said. Pure.

It is the same reading and the same rules as the result and the goals: two reasons of different layers, more for it than against it, the page's own figure, the price
asked last. And one more, that a pick of a count needs above any other: «para córners, de córners» - a reason about what the market counts, and not about who is better.

A count is set against the half line that parts the matches of its competition in two (``fbi.ai.count_form``): nine and a half corners is many in one league and what
happens every week in another. That is the line the idea is said with, and nobody moves it to find a better price.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from decimal import Decimal
from typing import Any, Final, Literal

from fbi.ai import count_form
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import COUNTS, SIDES, Count, Idea, Side, other
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import Reading, Signal, bad, good, pressure_of
from fbi.picks.ideas.sheet import Sheet, number, whole

SaidAs = Literal["count", "count_next", "who"]
"""With the line of the competition; with the one after it, when that one pays too little; with who takes more corners."""
UNIT: Final[dict[Count, str]] = {"corners": "CORNERS_OU", "cards": "CARDS_OU", "shots": "SHOTS_OU"}
WHO: Final = "CORNERS_1X2"
UNITS: Final = frozenset({*UNIT.values(), WHO})
"""The markets an idea about a count is said with."""
OF_THE_COUNT: Final = frozenset({"count_seen", "count_stands_out", "referee", "corners_ahead", "corners_ground"})
"""The facts that speak of what the market counts: a pick needs one of them."""
FIRE: Final = frozenset({"relegation", "title", "promotion"})
"""What makes a match of two direct rivals: the two in the same fight."""


def _line(s: Sheet, count: Count) -> float | None:
    return number(s.count(count).get("line"))


def _seen(s: Sheet, count: Count) -> Iterator[Signal]:
    """In how many of the last ten of each side it went over the line of the competition, where the two point the same way."""
    block = s.count(count)
    way, line, league = count_form.way(block), number(block.get("line")), block.get("league")
    if way is None or line is None or not isinstance(league, Mapping):
        return
    over = {side: whole(s.of_count(count, side).get("over")) or 0 for side in SIDES}
    total = {side: whole(s.of_count(count, side).get("total")) or 0 for side in SIDES}
    n, usual = whole(league.get("n")) or 0, whole(league.get("over")) or 0
    many = way[0] == "many"
    both = over["home"] + over["away"]
    weight = good(both, cat.COUNT_MANY) if many else bad(both, cat.COUNT_FEW)
    if weight and n:
        times = over if many else {side: count_form.N - x for side, x in over.items()}  # the matches told are the ones on the side it points to
        yield Signal(count, "more" if many else "fewer", "llegada", "count_seen", weight, f"P:count_form.{count}", None, {
            "count": count, "line": line, "home_team": s.home, "away_team": s.away, "home": times["home"], "away": times["away"], "n": count_form.N,
            "home_mean": round(total["home"] / count_form.N, 1), "away_mean": round(total["away"] / count_form.N, 1),
            "usual": round(100 * (usual if many else n - usual) / n)})


def _volume(s: Sheet) -> Iterator[Signal]:
    """What the two shoot, for the corners: the shots of both sides together in the last ten of each, against the line of the competition."""
    block, line = s.count("shots"), _line(s, "shots")
    totals = [whole(s.of_count("shots", side).get("total")) for side in SIDES if whole(s.of_count("shots", side).get("n")) == count_form.N]
    if not block or line is None or len(totals) != 2 or any(t is None for t in totals):
        return
    mean = round(sum(t or 0 for t in totals) / (2 * count_form.N), 1)
    apart = round(mean - line, 2)
    if weight := good(abs(apart), cat.SHOTS_FOR_CORNERS):
        yield Signal("corners", "more" if apart > 0 else "fewer", "estadistica", "shots_volume", weight, "P:count_form.shots", None,
                     {"home_team": s.home, "away_team": s.away, "mean": mean, "line": line})


def _chances(s: Sheet) -> Iterator[Signal]:
    """The chances the two make and allow, for the shots."""
    of = {side: s.fact("xg", side) for side in SIDES}
    made: list[float] = []
    for f in of.values():
        a, b, n = (None, None, None) if f is None else (number(f.params.get("xg_for")), number(f.params.get("xg_against")), whole(f.params.get("n")))
        if a is None or b is None or n is None or n < cat.CHANCES_MATCHES:
            return
        made.append(a + b)
    total = round(sum(made) / 2, 2)
    params = {"home_team": s.home, "away_team": s.away, "total": total}
    if weight := good(total, cat.COUNT_CHANCES_MANY):
        yield Signal("shots", "more", "estadistica", "chances_volume", weight, "P:dossier.teams", None, params)
    elif weight := bad(total, cat.COUNT_CHANCES_FEW):
        yield Signal("shots", "fewer", "estadistica", "chances_volume", weight, "P:dossier.teams", None, params)


def _standout(s: Sheet, side: Side) -> Iterator[Signal]:
    """A side alone at an end of its table in the corners it takes, or in the shots on target it has or allows."""
    found = s.fact("stat_standout", side)
    metric, end = (None, None) if found is None else (str(found.params.get("metric")), str(found.params.get("end")))
    count: Count | None = "corners" if metric == "corners" else "shots" if metric in ("sot_for", "sot_against") else None
    if found is None or count is None:
        return
    params = {"team": s.team(side), "metric": metric, "end": end, **{k: found.params.get(k) for k in ("value", "total", "n", "teams")}}
    yield Signal(count, "more" if end == "most" else "fewer", "estadistica", "count_stands_out", 1, found.ref, side, params)
    if count == "corners":
        yield Signal("corner_side", side if end == "most" else other(side), "estadistica", "count_stands_out", 1, found.ref, side, params)


def _referee(s: Sheet) -> Iterator[Signal]:
    """The referee named for the match, by the cards of the matches he has had: he is one of the two or three things a day before the match that the cards depend on."""
    line, he = _line(s, "cards"), s.referee
    if line is None or he is None or he.matches < cat.REFEREE_MATCHES:
        return
    apart = round(he.cards - line, 2)
    if weight := good(abs(apart), cat.REFEREE_MORE if apart > 0 else cat.REFEREE_FEWER):
        yield Signal("cards", "more" if apart > 0 else "fewer", "estadistica", "referee", weight, "P:dossier.referee", None,
                     {"referee": he.name, "cards": he.cards, "matches": he.matches, "line": line})


def _heat(s: Sheet) -> Iterator[Signal]:
    """What is at stake between the two, for the cards: a match that has a name of its own, two sides in the same fight, or two with nothing left to play for."""
    kind = s.fact("match_kind")
    if kind is not None and kind.params.get("rivalry_es") and kind.params.get("rivalry_en"):  # a knockout tie may be a derby too
        yield Signal("cards", "more", "formato", "rivalry", 1, kind.ref, None, {"es": kind.params["rivalry_es"], "en": kind.params["rivalry_en"]})
    pressure = {side: pressure_of(s, side) for side in SIDES}
    if pressure["home"] is not None and pressure["home"] == pressure["away"]:
        told = {"home_team": s.home, "away_team": s.away, "pressure": pressure["home"]}
        if pressure["home"] in FIRE:
            yield Signal("cards", "more", "en_juego", "same_fight", 1, "P:stakes.home", None, told)
        elif pressure["home"] == "settled":
            yield Signal("cards", "fewer", "en_juego", "both_settled", 1, "P:stakes.home", None, told)


def _chase(s: Sheet) -> Iterator[Signal]:
    """A side that has to go and get it - behind from the first leg, or with a win as the only result that will do - shoots more and takes more corners."""
    leg = s.fact("first_leg")
    home, away = (None, None) if leg is None else (whole(leg.params.get("home_goals")), whole(leg.params.get("away_goals")))
    if leg is not None and home is not None and away is not None and home != away:
        behind: Side = "away" if home > away else "home"
        params = {"team": s.team(behind), "rival": s.team(other(behind)), "gap": abs(home - away)}
        for axis, points in (("corners", "more"), ("shots", "more"), ("corner_side", behind)):
            yield Signal(axis, points, "formato", "chase", 1, leg.ref, behind, params)  # type: ignore[arg-type]
    needy: list[tuple[Side, str]] = [(side, f.ref) for side in SIDES for f in s.all("match_stake")
                                     if f.params.get("side") == side and f.params.get("type") == "fail" and f.params.get("result") == "draw"]
    for side, ref in needy:
        for axis, points in (("corners", "more"), ("shots", "more"), *((("corner_side", side),) if len(needy) == 1 else ())):
            yield Signal(axis, points, "en_juego", "only_a_win", 1, ref, side, {"team": s.team(side)})  # type: ignore[arg-type]


def _corner_side(s: Sheet) -> Iterator[Signal]:
    """Which of the two takes more corners: in the last ten of each, and where each of them plays today."""
    ten = {side: s.last_ten(side) for side in SIDES}
    if all(s.known(side, "corners") >= cat.SHOTS_MATCHES for side in SIDES):
        gap = {side: _difference(b, "corners", "corners_against") for side, b in ten.items()}
        if gap["home"] is not None and gap["away"] is not None:
            yield from _ahead(s, "estadistica", "corners_ahead", gap["home"] - gap["away"], cat.CORNERS_AHEAD,
                              {side: (ten[side].get("corners"), ten[side].get("corners_against")) for side in SIDES})
    five = {side: s.at_ground(side) for side in SIDES}
    taken = {side: number(b.get("corners")) for side, b in five.items()}
    if not s.neutral and all(min(whole(five[side].get("n_stats")) or 0, s.known(side, "corners")) >= cat.GROUND_WITH_STATS for side in SIDES) and taken["home"] is not None and taken["away"] is not None:
        yield from _ahead(s, "llegada", "corners_ground", taken["home"] - taken["away"], cat.CORNERS_GROUND, {side: (taken[side], None) for side in SIDES})


def _difference(block: Mapping[str, Any], made: str, allowed: str) -> float | None:
    a, b = number(block.get(made)), number(block.get(allowed))
    return None if a is None or b is None else a - b


def _ahead(s: Sheet, layer: Literal["estadistica", "llegada"], code: str, gap: float, limits: tuple[float, float], of: Mapping[Side, tuple[Any, Any]]) -> Iterator[Signal]:
    if weight := good(abs(round(gap, 2)), limits):
        side: Side = "home" if gap > 0 else "away"
        mine, theirs = of[side], of[other(side)]
        yield Signal("corner_side", side, layer, code, weight, f"P:dossier.teams.{side}", side, {
            "team": s.team(side), "rival": s.team(other(side)), "ground": side, "made": mine[0], "rival_made": theirs[0],
            **({} if mine[1] is None else {"allowed": mine[1], "rival_allowed": theirs[1]})})


def signals(s: Sheet) -> tuple[Signal, ...]:
    """Every fact of the match that says something of its corners, its cards or its shots."""
    out: list[Signal] = [x for c in COUNTS for x in _seen(s, c)]
    out += [*_volume(s), *_chances(s), *_referee(s), *_heat(s), *_chase(s), *_corner_side(s)]
    return (*out, *(x for side in SIDES for x in _standout(s, side)))


def readings(s: Sheet) -> tuple[Reading, ...]:
    """What the match says of each idea about a count."""
    found = signals(s)
    return tuple(Reading(i, tuple(x for x in found if x.axis == i.axis and x.points == i.points),
                         tuple(x for x in found if x.axis == i.axis and x.points in i.against), s.looked) for i in cat.COUNT_IDEAS)


def readable(s: Sheet, idea: Idea) -> bool:
    """Whether the match comes with what an idea about a count is read from: the ten matches of each side with it, and the line of its competition."""
    count: Count = idea.count or "corners"
    return _line(s, count) is not None and all(whole(s.of_count(count, side).get("n")) == count_form.N for side in SIDES)


def of_the_count(reading: Reading) -> bool:
    return any(x.code in OF_THE_COUNT for x in reading.speaks_for)


# ── the market and its line ──────────────────────────────────────────────────────────────────────────────�

def said_with(idea: Idea, s: Sheet, board: Board) -> tuple[Price, SaidAs] | None:
    """The one market and line an idea about a count is said with, or None: nobody prices it. Where the line of the competition pays under 1,30, the one after it -
    one corner or one card more, two shots -, if the page still sees it as likelier than not."""
    if idea.count is None:
        who = board.get(WHO, "Home" if idea.side == "home" else "Away")
        return None if who is None else (who, "who")
    unit, line = UNIT[idea.count], _line(s, idea.count)
    if line is None:
        return None
    side, step = ("Over", 1) if idea.points == "more" else ("Under", -1)
    central, reach = Decimal(str(line)), Decimal(str(cat.COUNT_STEP[idea.count]))
    listed = [p for (market, selection, at), p in board.prices.items() if market == unit and selection == side and at % 1 == Decimal("0.5") and abs(at - central) <= reach]
    if not listed:
        return None
    nearest = min(listed, key=lambda p: (abs(p.line - central), step * p.line))
    if cat.band_of(nearest.odds) == "baja":
        further = board.get(unit, side, nearest.line + step * reach)
        if further is not None and further.page is not None and further.page >= cat.PAGE_GOALS:
            return further, "count_next"
    return nearest, "count"


def agrees(idea: Idea, price: Price, board: Board) -> bool | None:
    """Whether the page's figure says the same as the idea; None when it has none."""
    if idea.count is not None:
        return None if price.page is None else price.page >= cat.PAGE_GOALS
    mine, theirs = (board.get(WHO, x) for x in (("Home", "Away") if idea.side == "home" else ("Away", "Home")))
    if mine is None or theirs is None or mine.page is None or theirs.page is None:
        return None
    return mine.page >= cat.PAGE_BETTER and mine.page - theirs.page >= cat.PAGE_AHEAD


def others(idea: Idea, price: Price, board: Board) -> tuple[tuple[Literal["prudente", "arriesgada"], Price], ...]:
    """The more prudent line of the same count and the one with more risk, where they are priced."""
    if idea.count is None:
        return ()
    reach = Decimal(str(cat.COUNT_STEP[idea.count])) * (1 if idea.points == "more" else -1)
    found: tuple[tuple[Literal["prudente", "arriesgada"], Price | None], ...] = (
        ("prudente", board.get(price.market, price.selection, price.line - reach)), ("arriesgada", board.get(price.market, price.selection, price.line + reach)))
    return tuple((role, p) for role, p in found if p is not None)
