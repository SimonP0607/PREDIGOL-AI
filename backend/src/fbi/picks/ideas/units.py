"""How much of a unit a pick carries: ``stake-v2`` (IA-722; the owner's ninth axis, 1 January 2027).

WHY. The owner: «No es lo mismo un pick que tenga 0.25 unidades a un pick de una unidad, que es bastante confianza. Entonces hay que saber medir eso». And in the same text: «no quiero
confundir mayor confianza narrativa con una ventaja económica demostrada». It was measured first, twenty-two risks with their rule written before looking, on the matches of 24 October 2026
to 1 January 2027 (``docs/owner/IA_722_UNIDADES_Y_RIESGO.md``):

* what a price pays over what the houses say together is worth what it says: 1.1 per cent of profit for each per cent (0.6 to 1.6), the same in both halves of those weeks and in the three
  markets, in 26,514 selections of 6,183 matches. The ones that paid it or more left 5.7 per cent of what was staked; up to two per cent short, -2.5; the rest, -3.7;
* what the page's figure sees over the houses is not. They come to say a twentieth of it, and the more advantage it saw in a price the more it missed: 0.4 points where it saw one per cent,
  12.8 where it saw twelve or more. ``stake-v1``, a quarter of Kelly on that advantage, put the most where it was most wrong;
* when a weighty man of one side alone is known to be out, the houses go on correcting 0.3 points until the match;
* with three to five houses, in a cup, in the lowest leagues or with part of the reading missing nothing came out worse, but what the houses say moves 1.3 to 1.7 times as much before the
  match: there a pick carries half a unit at most. That is prudence and it is called so, never a loss that was measured;
* nothing else could be seen: how good or how old the data are within what is already let in, rumours, doubts, rest, another match close by, a season that has just begun. Nor does what a
  league or a market had paid go on: the leagues that were winning until November lost more in December than the ones that were losing.

WHAT. ``weigh`` says what a pick is worth at the close, in per cent of what is staked, and the unit that gives; ``within`` holds it to the room its match, its competition and its day have
left (``room``). A unit does not say how likely a pick is - that is its figure -, it says how far its price is trusted to pay for its risk.

WHAT IT NEVER DOES. Give a pick or take one away: what cannot be judged gives no pick at all, and that is asked before (``choose``). Make up for a missing figure with a smaller unit:
a corner, a card or a shot, whose calibration is not signed, has none. Reach a reader: it is kept inside the pick and the owner's private answer alone tells it; what a reader will see the
day he opens it (his decision D8) is the number and nothing of why.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final, Literal

from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.core.calendar import day_bounds, local_day
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import Side, other
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.prices import Board
from fbi.picks.ideas.reasons import missing
from fbi.picks.ideas.sheet import Sheet, obj, whole
from fbi.statmath import formulas as fx

RULE: Final = "stake-v2"
STEPS: Final = (1.0, 0.5, 0.25)
"""The units a pick may carry (the owner, 1-ene-2027: «si 0.25, si 0.50 o una unidad»)."""
FAIR: Final = 0.0
"""What a pick has to be worth at the close, in per cent, for a whole unit: its price pays by itself what the houses say."""
SHORT: Final = -2.0
"""And for half of one. Two per cent is about the most the page's own difference could make up for, in the kindest reading of what was measured: a third of three points, at the usual price."""
OF_OURS: Final = 0.05
"""How much of each point the page is over the houses they end up saying."""
WHO_IS_OUT: Final = 0.3
"""The points the houses go on correcting when one side alone has a weighty man out."""
PRUDENT: Final = 0.5
"""The most a pick carries where what the houses say is not settled yet."""
FEW_HOUSES: Final = 5
LOW_LEAGUE: Final = 10
"""The tiers of ``core.competitions`` from which a league is of the lowest."""

Why = Literal["price", "our_figure", "own_absence", "rival_absence"]
Hold = Literal["few_houses", "cup", "low_league", "gaps", "long_odds", "fair_reasons"]
"""What keeps a pick at half a unit: three to five houses; a cup, a knockout or a tournament between countries; a league of the lowest tiers; part of the reading missing; a price over 2,20,
which takes more with it when it fails; reasons that are only enough."""
Fail = Literal["draw", "loses", "by_one", "few_goals", "many_goals", "one_scoreless", "both_score"]
"""What makes a pick fail."""
Bound = Literal["partido", "competicion", "dia"]
NoUnit = Literal["en_evaluacion", "en_estudio", "sin_casas"]
"""Why one carries none: its market is in evaluation (a corner, a card or a shot), it pays over 3,00 and is only studied, or nobody knows what the houses say of it together."""

LIMITS: Final[Mapping[Bound, float]] = {"partido": 1.0, "competicion": 2.0, "dia": 10.0}
"""The most that is out at once. Two picks of one match go together (0.24 between a favourite winning and there being goals); those of one league and day, or of one day, do not (0.01), and
their limits are only against an error of ours that touches them all."""
NOT_A_GAP: Final = frozenset({"lineups", "market", "models", "elo"})
"""What a packet lacks and is no gap of the reading: the line-ups come an hour before; the others are read elsewhere."""


@dataclass(frozen=True, slots=True)
class Part:
    """One thing that adds to what a pick is worth, or takes from it."""

    code: Why
    points: float
    """In per cent of what is staked."""
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Held:
    code: Hold
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Stake:
    units: float | None
    """None: it carries none (``none``). Zero: it would, and there is no room left for it (``bound_by``)."""
    weighed: float | None = None
    """What it would carry with nothing else out."""
    worth: float | None = None
    parts: tuple[Part, ...] = ()
    held: tuple[Held, ...] = ()
    fails: tuple[tuple[Fail, float], ...] = ()
    none: NoUnit | None = None
    room: Mapping[Bound, float] = field(default_factory=dict)
    bound_by: Bound | None = None

    def kept(self) -> dict[str, Any]:
        """As it goes inside the pick, for good."""
        return {"rule": RULE, "units": self.units, "weighed": self.weighed, "worth": self.worth, "parts": [{"code": p.code, "points": p.points, "params": dict(p.params)} for p in self.parts],
                "held": [{"code": h.code, "params": dict(h.params)} for h in self.held], "fails": [{"code": c, "p": round(p, 4)} for c, p in self.fails],
                "none": self.none, "room": dict(self.room), "bound_by": self.bound_by}


def step(units: float) -> float:
    """The largest unit there is under a number; zero when not even a quarter fits."""
    return next((s for s in STEPS if s <= units + 1e-9), 0.0)


def _weighty(sheet: Sheet, side: Side) -> list[str]:
    """The men of a side who weigh and are out for certain: its goalkeeper, its scorer, its usual starters."""
    return [a.player for a in missing(sheet, side) if a.out and a.mark is not None]


def _tenth(x: float) -> float:
    return fx.half_up(round(x, 6), 1) + 0.0


def parts(c: Choice, sheet: Sheet) -> tuple[Part, ...]:
    """What a pick is worth at the close, thing by thing, each to the tenth it is told with: what is told adds up. Its price first: it is nearly all of it."""
    price = c.price
    assert price is not None and price.page is not None and price.houses is not None
    odds, over = float(price.odds), 100 * (price.page - price.houses)
    out = [Part("price", _tenth(100 * (odds * price.houses - 1))), Part("our_figure", _tenth(OF_OURS * odds * over), {"over": _tenth(over)})]
    if (side := c.idea.side) is not None:
        mine, theirs = _weighty(sheet, side), _weighty(sheet, other(side))
        if mine and not theirs:
            out.append(Part("own_absence", _tenth(-WHO_IS_OUT * odds), {"players": mine}))
        elif theirs and not mine:
            out.append(Part("rival_absence", _tenth(WHO_IS_OUT * odds), {"players": theirs}))
    return tuple(out)


def is_cup(sheet: Sheet) -> bool:
    """A cup, a knockout, a final or a tournament between countries: anything but a league."""
    context, kind = obj(obj(sheet.content.get("dossier")).get("context")), str(obj(sheet.content.get("fixture")).get("competition_type") or "league")
    return kind.lower() != "league" or any(bool(context.get(k)) for k in ("cup", "knockout", "final"))


def holds(c: Choice, sheet: Sheet) -> tuple[Held, ...]:
    """What keeps a pick at half a unit, out of prudence."""
    price = c.price
    assert price is not None
    tier = whole(obj(sheet.content.get("fixture")).get("competition_tier"))
    gaps = sorted(str(m) for m in sheet.content.get("missing") or () if m not in NOT_A_GAP)
    found: list[Held] = []
    if price.books <= FEW_HOUSES:
        found.append(Held("few_houses", {"books": price.books}))
    if is_cup(sheet):
        found.append(Held("cup"))
    elif tier is not None and tier >= LOW_LEAGUE:
        found.append(Held("low_league"))
    if gaps:
        found.append(Held("gaps", {"gaps": gaps}))
    if price.odds > cat.PRIORITY_TO:
        found.append(Held("long_odds"))
    if c.evidence == "justa":
        found.append(Held("fair_reasons"))
    return tuple(found)


def fails(c: Choice, board: Board) -> tuple[tuple[Fail, float], ...]:
    """What makes a pick fail, each with the page's own figure of it: the likeliest first."""
    price, side = c.price, c.idea.side
    assert price is not None and price.page is not None
    left = 1 - price.page
    if side is None:
        if c.said_as == "both":
            return (("one_scoreless" if c.idea.key == "abierto" else "both_score", left),)
        return (("few_goals" if c.idea.key == "abierto" else "many_goals", left),)
    result = board.result
    if result is None:
        return ()
    win, draw, loss = (result[0], result[1], result[2]) if side == "home" else (result[2], result[1], result[0])
    found: list[tuple[Fail, float]] = [("draw", draw), ("loses", loss)]
    if c.said_as == "margin" and win > price.page:
        found.append(("by_one", win - price.page))
    return tuple(sorted(found, key=lambda x: -x[1]))


def weigh(c: Choice, sheet: Sheet, board: Board) -> Stake:
    """The unit of a pick by itself, with nothing else out. Pure."""
    price = c.price
    if c.outcome == "estudio":
        return Stake(None, none="en_estudio")
    if c.idea.apart:
        return Stake(None, none="en_evaluacion")
    if price is None or price.page is None or price.houses is None:
        return Stake(None, none="sin_casas")
    found, kept_at = parts(c, sheet), holds(c, sheet)
    worth = _tenth(sum(p.points for p in found))
    units = 1.0 if worth >= FAIR else 0.5 if worth >= SHORT else 0.25
    units = min(units, PRUDENT) if kept_at else units
    return Stake(units, units, worth, found, kept_at, fails(c, board))


def within(stake: Stake, room: Mapping[Bound, float]) -> Stake:
    """A pick held to the room that is left: to the largest unit that fits, or to none. ``bound_by`` is the limit that leaves the least, the match first. Pure."""
    if stake.units is None:
        return stake
    least = min(room.values())
    units = step(min(stake.units, least))
    return replace(stake, units=units, room=dict(room), bound_by=None if units >= stake.units else next(b for b in LIMITS if room[b] <= least + 1e-9))


OUT_SQL: Final = """
SELECT f.id AS fixture_id, cs.competition_id, (p.content->'stake'->>'units')::float8 AS units
  FROM intel.idea_picks p
  JOIN core.fixtures f ON f.id = p.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN LATERAL (SELECT e.event FROM intel.idea_pick_events e WHERE e.pick_id = p.id ORDER BY e.at DESC, e.id DESC LIMIT 1) last ON true
 WHERE p.scope = 'pick' AND f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND (p.content->'stake'->>'units')::float8 > 0
   AND ((last.event = ANY(%(standing)s) AND p.id <> ALL(%(leaving)s::bigint[])) OR p.id = ANY(%(back)s::bigint[]))
"""
"""What is out on a day: the picks of its matches that stand and carry something. One that was withdrawn leaves its room, and takes it again if it comes back."""
MATCH_SQL: Final = """
SELECT f.kickoff_at, cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = %(f)s
"""
STANDING: Final = ("publicado", "confirmado")


def room(conn: Conn, fixture_id: int, *, leaving: Sequence[int] = (), back: Sequence[int] = ()) -> dict[Bound, float]:
    """What is left for a match: of itself, of its competition that day and of its day, in Bogotá. ``leaving`` and ``back``: the picks this very look withdraws, or brings back."""
    mine = fetch_one(conn, MATCH_SQL, {"f": fixture_id})
    if mine is None:
        return dict(LIMITS)
    kickoff: datetime = mine["kickoff_at"]
    start, end = day_bounds(local_day(kickoff))
    out = fetch_all(conn, OUT_SQL, {"standing": list(STANDING), "start": start, "end": end, "leaving": list(leaving), "back": list(back)})
    used: dict[Bound, float] = {"partido": sum(float(r["units"]) for r in out if int(r["fixture_id"]) == fixture_id),
                                "competicion": sum(float(r["units"]) for r in out if r["competition_id"] == mine["competition_id"]), "dia": sum(float(r["units"]) for r in out)}
    return {b: max(0.0, round(limit - used[b], 4)) for b, limit in LIMITS.items()}


def less(left: Mapping[Bound, float], units: float | None) -> dict[Bound, float]:
    """The same room once one more is out: the second pick of a match in one look."""
    return {b: max(0.0, round(x - (units or 0.0), 4)) for b, x in left.items()}


# ── how it is told to the owner ───────────────────────────────────────────────────────────────────

Pair = tuple[str, str]


def _dec(x: float, digits: int = 1) -> Pair:
    said = f"{abs(x):.{digits}f}"
    return said.replace(".", ","), said


def _names(men: list[str], *, spanish: bool) -> str:
    return men[0] if len(men) == 1 else f"{', '.join(men[:-1])} {'y' if spanish else 'and'} {men[-1]}"


def part_words(code: str, points: float, params: Mapping[str, Any], *, team: str | None, rival: str | None) -> Pair:
    """A thing that adds or takes, in a sentence."""
    if code == "price":
        es, en = _dec(points)
        if es == "0,0":
            return "La cuota paga lo que dicen las casas juntas.", "The price pays what the houses say together."
        return (f"La cuota paga {es} % {'más' if points > 0 else 'menos'} de lo que dicen las casas juntas.",
                f"The price pays {en}% {'more' if points > 0 else 'less'} than the houses say together.")
    if code == "our_figure":
        over = float(params["over"])
        es, en = _dec(over)
        if es == "0,0":
            return "Nuestra cifra dice lo mismo que las casas.", "Our figure says the same as the houses."
        return (f"Nuestra cifra va {es} puntos por {'encima' if over > 0 else 'debajo'} de las casas. De eso cuenta una vigésima parte.",
                f"Our figure is {en} points {'over' if over > 0 else 'under'} the houses. A twentieth of it counts.")
    men = [str(x) for x in params.get("players") or ()]
    one, whose, whole_ = len(men) == 1, (team if code == "own_absence" else rival) or "", (rival if code == "own_absence" else team) or ""
    return (f"A {whose} le {'falta' if one else 'faltan'} {_names(men, spanish=True)}, de los que más pesan. En {whole_} no hay bajas seguras de ese peso.",
            f"{whose} are without {_names(men, spanish=False)}, of the ones who weigh the most. {whole_} have nobody of that weight out for certain.")


GAPS: Final[Mapping[str, Pair]] = {"h2h": ("sus enfrentamientos", "their past meetings"), "stats": ("estadística de sus partidos", "statistics of their matches"),
                                   "standings": ("la tabla", "the table"), "absences": ("el parte de bajas", "the report of absences"), "form": ("sus últimos partidos", "their last matches"),
                                   "phase": ("la fase", "the stage"), "dossier": ("sus últimos diez", "their last ten"), "schedule": ("su calendario", "their calendar"),
                                   "factors": ("otros datos", "other data"), "forecast": ("otros datos", "other data")}
"""Every block a packet can name as missing (``fbi.ai.packet``) and holds a pick, in words; a test holds the two together."""
OTHER_GAP: Final[Pair] = ("otros datos", "other data")


def held_words(code: str, params: Mapping[str, Any]) -> Pair:
    """What keeps it at half a unit, in a sentence."""
    if code == "few_houses":
        n = int(params["books"])
        return f"Solo la cotizan {n} casas, y lo que dicen se mueve más hasta el partido.", f"Only {n} houses price it, and what they say moves more until the match."
    if code == "gaps":
        gaps = list(dict.fromkeys(GAPS.get(str(g), OTHER_GAP) for g in params["gaps"]))
        return f"Falta parte de la lectura: {_names([g[0] for g in gaps], spanish=True)}.", f"Part of the reading is missing: {_names([g[1] for g in gaps], spanish=False)}."
    return {"cup": ("Es un partido de copa, de eliminatoria o entre países, y lo que dicen las casas se mueve más hasta el partido.",
                    "It is a cup, a knockout or a match between countries, and what the houses say moves more until the match."),
            "low_league": ("Es una liga de las de menos nivel, y lo que dicen las casas se mueve más hasta el partido.",
                           "It is a league of the lowest level, and what the houses say moves more until the match."),
            "long_odds": ("Paga más de 2,20: cuando falla, pesa más.", "It pays over 2.20: when it fails it weighs more."),
            "fair_reasons": ("Las razones son solo suficientes.", "The reasons are only just enough.")}[code]


def fail_words(code: str, *, team: str | None, rival: str | None, line: float) -> Pair:
    """What makes it fail, without its figure: «que empaten»."""
    most, least = int(line), int(line) + 1
    return {"draw": ("que empaten", "a draw"), "loses": (f"que gane {rival}", f"{rival} winning"), "by_one": (f"que {team} gane por un solo gol", f"{team} winning by a single goal"),
            "few_goals": (f"que haya {most} {'gol' if most == 1 else 'goles'} o menos", f"{most} goal{'' if most == 1 else 's'} or fewer"),
            "many_goals": (f"que haya {least} goles o más", f"{least} goals or more"), "one_scoreless": ("que uno de los dos no marque", "one of the two not scoring"),
            "both_score": ("que marquen los dos", "both sides scoring")}[code]


BOUND_WORDS: Final[Mapping[Bound, Pair]] = {
    "partido": ("En este partido ya había algo en juego, y no pasan de 1 unidad.", "There was something out in this match already, and they never add up to more than 1 unit."),
    "competicion": ("En esta competición ya había 2 unidades en juego ese día, o casi.", "In this competition 2 units were out that day already, or nearly."),
    "dia": ("Ese día ya había 10 unidades en juego, o casi.", "That day 10 units were out already, or nearly.")}
NONE_WORDS: Final[Mapping[NoUnit, Pair]] = {
    "en_evaluacion": ("Sin unidades: la cifra de este mercado está en evaluación.", "No units: the figure of this market is in evaluation."),
    "en_estudio": ("Sin unidades: paga más de 3,00 y solo se estudia.", "No units: it pays over 3.00 and is only studied."),
    "sin_casas": ("Sin unidades: no se sabe qué dicen las casas juntas.", "No units: what the houses say together is not known.")}


__all__ = ["LIMITS", "RULE", "STEPS", "Held", "Part", "Stake", "fails", "holds", "is_cup", "less", "part_words", "parts", "room", "step", "weigh", "within"]
