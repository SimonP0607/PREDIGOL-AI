"""The memory of a club in a competition and a season (IA-673, ``club-sheet-v2``; the owner's fourth decision of 31-dic-2026). Pure: numbers in, the facts of a sheet out.

WHAT IT KEEPS, by the blocks he approved: its record against the top, the middle and the bottom third of the table; at home and away; how often its matches have each market; what
it collects when it scores first, when it concedes first, with a man sent off and on short rest; its coach, since when, and its numbers before and after; the chances it makes and
allows, five matches by five; its record with each regular and without him; and how often what the page saw likelier of its matches happened.

EVERY LINE says how many matches are behind it, and the ones that can be set against their league over the same days carry one of four words:

    tendencia     it stands apart from its league, both halves of its matches say so, and its KIND was proved to go on (``club_lines.PROVEN``: the chances made and allowed)
    indicio       it stands apart, but its kind does not go on, or one half of its matches does not say so
    normal        it does not stand apart
    sin_muestra   too few matches to say

THE STUDY MEASURED LEAGUES AND NOTHING ELSE. In a cup, in a continental competition or between national sides nobody plays everybody: there is no table to set a rival in, and no line is
called a tendency (``table`` False).

An ``indicio`` is told as it was counted and never called a tendency. NONE OF THIS MOVES A PROBABILITY: that asks for a proof of its own (his seventh rule). The counts are of this
season - but for the coach's and the regulars', which take the season before when there is one that counts, and say so (``old``) -; the word is given with the season before too, weighed
by how long ago it was, unless the club changed its coach or most of its men (``club_history``).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

import numpy as np

from fbi.statmath import formulas as fx
from fbi.stats import club_history as history
from fbi.stats import club_lines as cl

VERSION: Final = "club-sheet-v2"
"""v2 (IA-690): the word of a record against a third, at home or away, or in a condition is of the two figures beside it. In v1 it was of what the club adds there over what it does
always: «0,42 puntos por partido; en su liga, 0,52» was a hint, and «0,14; en su liga, 1,18» the usual thing."""
Tag = Literal["tendencia", "indicio", "normal", "sin_muestra"]
TENDENCY: Final = "tendencia"
HINT: Final = "indicio"
USUAL: Final = "normal"
FEW: Final = "sin_muestra"
LEAST: Final = 3
"""The matches of a season from which a club has a sheet."""
FIVE: Final = 5
MOST_FIVES: Final = 4
MOST_MEN: Final = 6
LINE_UPS: Final = 8
"""From here on the regulars of a club can be told."""
THIRDS: Final[Mapping[str, int]] = {"alto": cl.TOP, "medio": cl.MIDDLE, "bajo": cl.BOTTOM}
MARKETS: Final = ("over_1_5", "over_2_5", "over_3_5", "both_score", "first_half_goal", *cl.MANY)
AGAINST_ITS_LEAGUE: Final = frozenset({*MARKETS, "xg_for", "xg_against"})
CONDITIONS: Final = ("scores_first", "concedes_first", "man_down", "short_rest")
LIKELY: Final = 20
"""Something the page gave this many points of a hundred or fewer happened: the rule of the unexpected match (``unexpected-v3``)."""

Said = Mapping[str, Mapping[str, float]]
"""What the page stated of a match before it, calibrated: market -> selection -> probability."""


def tag(key: str, s: cl.Seen | None) -> str:
    if s is None or (s.error <= 0 and s.distance):
        return FEW
    if not s.distance or abs(s.distance) < cl.ERRORS * s.error:
        return USUAL
    return TENDENCY if s.stands_out and key in cl.PROVEN else HINT


KEPT: Final = 6
"""The decimals a figure is kept with. What is told of it has two, or is a whole point, and one rounded twice is off the last of them one time in twenty: 18 points in 13 matches were
1.385 in the sheet and «1,39» in its sentence (IA-717)."""


def _r(x: float | None, places: int = KEPT) -> float | None:
    return None if x is None or np.isnan(x) else round(float(x), places)


def _mean(x: cl.Arr) -> float | None:
    known = x[~np.isnan(x)]
    return float(known.mean()) if known.size else None


def _usual(values: cl.Arr, league: cl.Sides, where: cl.BoolArr) -> float | None:
    """What the clubs of the league do in that same case."""
    known = where & ~np.isnan(values)
    return cl.mean(values[known], league.weight[known]) if known.any() else None


def record(s: cl.Sides) -> dict[str, Any]:
    """Won, drawn, lost, points and goals a match."""
    n = len(s)
    won, drawn = int((s.points == 3).sum()), int((s.points == 1).sum())
    return {"n": n, "won": won, "drawn": drawn, "lost": n - won - drawn, "points": _r(_mean(s.points)), "scored": _r(_mean(s.scored)), "conceded": _r(_mean(s.conceded))}


@dataclass(frozen=True, slots=True)
class Club:
    """One club of a season, ready to be told."""

    now: history.Season
    club: int
    own: cl.Sides
    """Its matches of this season."""
    seen: history.Seen
    lines: Mapping[str, cl.Seen | None]
    table: bool = True
    """A league: everybody plays everybody, and the study of what goes on was made in it."""

    def tag(self, key: str) -> str:
        return self.word(key, self.lines.get(key))

    def word(self, key: str, s: cl.Seen | None) -> str:
        said = tag(key, s)
        return HINT if said == TENDENCY and not self.table else said

    def said(self, key: str, n: int) -> str:
        """The word of a line with ``n`` matches of this season. Without one there is nothing to call by any name, whatever the season before said (IA-709: on 1 Jan 2027 Shakhtar
        «allowed fewer chances than is usual», a tendency, in a league whose chances nobody gives this season)."""
        return self.tag(key) if n else FEW


def look(now: history.Season, before: history.Season | None, club: int, *, table: bool = True) -> Club:
    s = history.seen(now, before, club)
    asked = (*(spec for spec in cl.specs(s.league) if spec.key in AGAINST_ITS_LEAGUE), *cl.CASES)
    return Club(now, club, now.sides.take(now.rows_of(club)), s, {spec.key: cl.seen(spec, s.club, s.league) for spec in asked}, table)


def _rivals(c: Club) -> list[dict[str, Any]]:
    if not c.table:
        return []
    league = c.now.sides
    return [{"third": name, **(told := record(c.own.take(c.own.third == which))), "usual": _r(_usual(league.points, league, league.third == which)), "tag": c.said(f"against_{name}", told["n"])}
            for name, which in THIRDS.items()]


def _home_away(c: Club) -> list[dict[str, Any]]:
    league, out = c.now.sides, []
    for where, home in (("casa", True), ("fuera", False)):
        mine = c.own.take(c.own.home == home)
        out.append({"where": where, **record(mine), "chances": _r(_mean(mine.xf)), "allowed": _r(_mean(mine.xa)), "usual": _r(_usual(league.points, league, league.home == home)),
                    "tag": c.said(f"at_{where}", len(mine))})
    return out


def _markets(c: Club) -> list[dict[str, Any]]:
    out = []
    of_league = {s.key: s for s in cl.specs(c.now.sides)}
    for key in MARKETS:
        spec = of_league.get(key)
        if spec is None:
            continue
        x, lx = spec.value(c.own), spec.value(c.now.sides)
        known = ~np.isnan(x)
        if known.any():
            level = {"corners_high": c.now.sides.corners, "cards_high": c.now.sides.cards}.get(key)
            out.append({"key": key, "times": int(x[known].sum()), "n": int(known.sum()), "usual": _r(_usual(lx, c.now.sides, ~np.isnan(lx))),
                        "over": None if level is None else float(np.median(level[~np.isnan(level)])), "tag": c.tag(key)})
    return out


def _conditions(c: Club) -> list[dict[str, Any]]:
    league = c.now.sides
    cases = {"scores_first": (c.own.first == 1, league.first == 1), "concedes_first": (c.own.first == -1, league.first == -1), "man_down": (c.own.reds >= 1, league.reds >= 1),
             "short_rest": (c.own.rest <= cl.SHORT_REST, league.rest <= cl.SHORT_REST)}
    return [{"key": key, **(told := record(c.own.take(own))), "usual": _r(_usual(league.points, league, of_all)), "tag": c.said(f"when_{key}", told["n"])}
            for key, (own, of_all) in cases.items()]


def _coach(c: Club, before: history.Season | None) -> dict[str, Any] | None:
    """Who coaches, since when in this competition, and the numbers before him and with him: of this season and the one before. A match somebody stood in for him is of neither."""
    rows = c.now.rows_of(c.club)
    sides, coach, past = c.own, c.now.coach[rows], 0
    if before is not None and (old := before.rows_of(c.club)).size:
        sides, coach, past = history.join(before.sides.take(old), sides), np.concatenate([before.coach[old], coach]), int(old.size)
    if not coach.size or np.isnan(coach[-1]):
        return None
    charge = history.in_charge(coach)
    others = np.flatnonzero(~np.isnan(charge) & (charge != charge[-1]))
    start = int(others[-1]) + 1 if others.size else 0
    since = np.arange(coach.size) >= start
    then, his = sides.take(~since), sides.take(since & (np.isnan(coach) | (coach == coach[-1])))

    def told(s: cl.Sides) -> dict[str, Any] | None:
        return {**record(s), "chances": _r(_mean(s.xf)), "allowed": _r(_mean(s.xa))} if len(s) else None

    return {"id": int(coach[-1]), "since": float(his.day[0]), "came_in": start > 0, "with_him": told(his), "before": told(then), "old": past}


def _attack_defence(c: Club) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, key, field in (("chances", "xg_for", "xf"), ("allowed", "xg_against", "xa")):
        s = c.lines.get(key)
        x: cl.Arr = getattr(c.own, field)
        of_all: cl.Arr = getattr(c.now.sides, field)
        n = int((~np.isnan(x)).sum())
        word = c.said(key, n)
        out[name] = {"value": _r(_mean(x)), "n": n, "usual": _r(_usual(of_all, c.now.sides, ~np.isnan(of_all))), "tag": word,
                     "proven": list(cl.PROVEN[key]) if word == TENDENCY else None,
                     "distance": None if s is None else _r(s.distance), "error": None if s is None else _r(s.error)}
    fives: list[dict[str, Any]] = []
    end = len(c.own)
    while end > 0 and len(fives) < MOST_FIVES:
        part = c.own.take(slice(max(0, end - FIVE), end))
        fives.append({"since": float(part.day[0]), "until": float(part.day[-1]), **record(part), "chances": _r(_mean(part.xf)), "allowed": _r(_mean(part.xa))})
        end -= FIVE
    out["fives"] = fives[::-1]
    return out


def _absences(c: Club) -> dict[str, Any]:
    """Each regular who has missed enough matches: what the side did without him and with him. Of the others is only told how many they are."""
    men = c.seen.men
    known = np.array([bool(x) for x in men], dtype=np.bool_)
    if known.sum() < LINE_UPS:
        return {"line_ups": int(known.sum()), "men": [], "few": 0, "old": 0}
    starts = Counter(p for x in men for p in x)
    out: list[dict[str, Any]] = []
    few = 0
    for man, times in starts.items():
        if times < cl.REGULAR * known.sum():
            continue
        started = np.array([man in x for x in men], dtype=np.bool_)
        s = cl.absent(cl.without(started, known), c.seen.club, c.seen.league)
        if s is None:
            few += 1
            continue
        out.append({"id": man, "without": record(c.seen.club.take(known & ~started)), "with_him": record(c.seen.club.take(known & started)), "tag": c.word(cl.ABSENCE, s),
                    "distance": _r(s.distance), "error": _r(s.error)})
    out.sort(key=lambda r: (-abs(r["distance"] or 0) / (r["error"] or 1), r["id"]))
    return {"line_ups": int(known.sum()), "men": out[:MOST_MEN], "few": few, "old": int(known[:c.seen.old].sum())}


def _expected(c: Club, said: Mapping[int, Said]) -> dict[str, Any] | None:
    """What the page saw likelier of its matches of this season and what happened, and the ones nobody expected."""
    n = happened = 0
    favourite: list[tuple[float, float]] = []
    unexpected = []
    for i in range(len(c.own)):
        match, home = int(c.own.match[i]), bool(c.own.home[i])
        result = said.get(match, {}).get("1X2")
        if not result or len(result) < 3:
            continue
        mine, his = float(c.own.scored[i]), float(c.own.conceded[i])
        came = "Draw" if mine == his else ("Home" if (mine > his) == home else "Away")
        n += 1
        happened += max(result, key=lambda s: result[s]) == came
        own = result["Home" if home else "Away"]
        if own >= 0.5:
            favourite.append((own, float(c.own.points[i])))
        out = {"OU": "Over" if mine + his > 2 else "Under", "BTTS": "Yes" if mine and his else "No", "1X2": came}
        least = min(((said[match][m][s], m, s) for m, s in out.items() if s in said[match].get(m, {})), default=None)
        if least is not None and fx.pct_int(least[0]) <= LIKELY:
            unexpected.append({"match": match, "day": float(c.own.day[i]), "rival": int(c.own.rival[i]), "home": home, "score": [int(mine), int(his)], "market": least[1],
                               "selection": least[2], "p": round(least[0], 4)})
    if not n:
        return None
    points = [p for _, p in favourite]
    return {"n": n, "happened": happened, "favourite": {"n": len(favourite), "won": points.count(3.0), "drawn": points.count(1.0), "lost": points.count(0.0),
                                                        "p": round(sum(p for p, _ in favourite) / len(favourite), 4) if favourite else None}, "unexpected": unexpected}


def content(c: Club, before: history.Season | None, said: Mapping[int, Said]) -> dict[str, Any]:
    """The whole sheet, in the order of the blocks."""
    old = 0 if before is None else int(before.rows_of(c.club).size)
    return {"table": c.table, "matches": len(c.own), "record": record(c.own), "before": {"matches": old, "counts": c.seen.old > 0, "restart": c.seen.restart},
            "rivales": _rivals(c), "casa_fuera": _home_away(c), "mercados": _markets(c), "condiciones": _conditions(c), "tecnico": _coach(c, before),
            "ataque_defensa": _attack_defence(c), "ausencias": _absences(c), "lo_esperado": _expected(c, said)}


def sheets(now: Sequence[history.Played], before: Sequence[history.Played], days: Mapping[int, Sequence[float]], said: Mapping[int, Said],
           clubs: Iterable[int] | None = None, *, table: bool = True) -> dict[int, dict[str, Any]]:
    """The sheet of each club of a season with enough matches; none in a competition with fewer clubs than its usual can be told from. ``table``: whether it is a league."""
    season = history.placed(history.season(now, days))
    if len(season.clubs) < history.MIN_CLUBS:
        return {}
    old = history.placed(history.season(before, days)) if before else None
    wanted = set(season.clubs if clubs is None else clubs)
    return {club: content(look(season, old, club, table=table), old, said) for club in season.clubs if club in wanted and season.rows_of(club).size >= LEAST}


__all__ = ["CONDITIONS", "FEW", "HINT", "LEAST", "MARKETS", "TENDENCY", "THIRDS", "USUAL", "VERSION", "Club", "Said", "content", "look", "record", "sheets", "tag"]
