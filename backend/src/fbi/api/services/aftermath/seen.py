"""What there was of each thing the page had told by its name (IA-704): beside «más de 2,5 goles, 57 %: no, un gol», what the chances were worth and how many shots went on target, and
what is usually seen when the same comes true and when it does not. In words, in the two languages. Pure.

WHY. The owner's own question of his eighth axis: «que hubo muchos goles en un partido donde no se esperaban goles, o en un partido donde ambos no marcaban y sí marcaron, o sea, ¿por qué
se dio? Por los goles esperados, por los corners, por los ataques, tiros a puerta, tiros, posición de la pelota». The eight questions (``surprise``) look at a favourite that did not win.
None looked at the goals, the corners or the cards that did not come.

WHAT GOES WITH EACH was asked of the matches before a sentence was written (``rates.json``, ``seen``; docs/owner/IA_704_QUE_HUBO_DE_CADA_COSA.md), and only that is told:

    the goals     what the chances were worth, and the shots on target. When more than 2.5 are expected and come, 3.44 and 10.9; when they do not, 2.60 and 8.0
    who scores    the chances of the side that had fewer
    the corners   the shots
    the cards     the fouls, and a sending-off

What does not go with them is left out on purpose. The corners, the ball and a sending-off are as many in a match with the goals that were expected as in one without them. An early goal, a
penalty, an own goal and a late one are as many OF EVERY HUNDRED GOALS in both: there are more of them where there are more goals, and that is all. They stay in the story of the match.

IT IS NOT WHY. It says what was seen and what is usually seen, each with its figure; the words that would say more are refused (``say.causal``). Nothing here is worked out before a match.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from fbi.api.services.aftermath import surprise as sp
from fbi.api.services.aftermath.happened import DISMISSALS, value
from fbi.api.services.aftermath.say import CHANCES, Pair, number
from fbi.knowledge import events as ev
from fbi.picks.ideas.words import average
from fbi.statmath import formulas as fx

COUNTS: Final = 1
"""The decimals of an average of shots or of fouls: the ones the page gives them."""
FULL_TIME: Final = 90
WHOLE: Final[Pair] = ("Son cifras de todo el partido, también de lo que se jugó después del minuto 90.", "They are the figures of the whole match, with what was played after minute 90.")
"""What is added when a match went on: nobody gives its figures without the extra time, and what the page had told is of the ninety minutes."""


def _went_on(h: Mapping[str, Any]) -> bool:
    return bool((h["result"] or {}).get("final"))


def _both(h: Mapping[str, Any], key: str) -> dict[str, float] | None:
    """A figure of the two sides; None when it is not told of both. A match in which nobody shot, or nobody fouled, is one nobody measured: of the 15 of 2026 with chances worth nothing
    for the two, 14 had goals."""
    home, away = (value(h["stats"], key, side) for side in ("home", "away"))
    if home is None or away is None or (home + away == 0 and (key != "on_target" or _scored(h))):
        return None
    return {"home": home, "away": away}


def _scored(h: Mapping[str, Any]) -> bool:
    """Whether a goal went in that was not an own goal."""
    return h["result"] is not None and int(h["result"]["home"]) + int(h["result"]["away"]) > _own(h)


def _own(h: Mapping[str, Any], side: str | None = None) -> int:
    """The own goals of the ninety minutes, of a side the ones that count for it: no chance of anybody's is worth them."""
    return sum(1 for e in h["events"] or () if e["kind"] == ev.OWN_GOAL and int(e["minute"]) <= FULL_TIME and side in (None, e["side"]))


def _worth(x: float) -> Pair:
    return average(x, True, CHANCES), average(x, False, CHANCES)


def _on_target(n: int) -> Pair:
    """After a comma: «con 9 tiros al arco», «sin tiros al arco»."""
    return ("sin tiros al arco", "without a shot on target") if n == 0 else ("con un tiro al arco", "with one shot on target") if n == 1 else (f"con {n} tiros al arco", f"with {n} shots on target")


def _shot(n: int) -> Pair:
    return ("no tiró al arco", "had no shot on target") if n == 0 else ("tiró una vez al arco", "had one shot on target") if n == 1 else (f"tiró {n} veces al arco", f"had {n} shots on target")


def _went_in(goals: int, worth: float) -> Pair:
    """How many went in beside what the chances were worth, in whole goals: nobody counts half of one."""
    if goals == 0:
        return ", y no entró ninguno", ", and none went in"
    apart = goals - worth
    if abs(apart) < 1:
        return ": entraron más o menos los que daban", ": about as many went in as they were worth"
    n, (more_es, more_en) = int(fx.half_up(abs(apart))), ("más", "more") if apart > 0 else ("menos", "fewer")
    if n == 1:
        return f": entró uno {more_es} de los que daban", f": one {more_en} went in than they were worth"
    return f": entraron unos {number(n, True)} {more_es} de los que daban", f": about {number(n, False)} {more_en} went in than they were worth"


def _goals(h: Mapping[str, Any]) -> tuple[Pair, frozenset[str]] | None:
    result, chances, target = h["result"], _both(h, "xg"), _both(h, "on_target")
    if result is None or (chances is None and target is None):
        return None
    total, own = int(result["home"]) + int(result["away"]), _own(h)
    shots = None if target is None else int(sum(target.values()))
    if chances is None:
        assert shots is not None
        there = ("No hubo tiros al arco.", "There were no shots on target.") if shots == 0 else ("Hubo un solo tiro al arco entre los dos.", "There was a single shot on target.") if shots == 1 else (
            f"Hubo {shots} tiros al arco entre los dos.", f"There were {shots} shots on target between the two.")
        return there, frozenset({"on_target"})
    (worth_es, worth_en), entered = _worth(sum(chances.values())), total - own
    es = f"Las ocasiones daban para {worth_es} goles entre los dos" + ("" if shots is None else f", {_on_target(shots)[0]}")
    en = f"The chances were worth {worth_en} goals between the two" + ("" if shots is None else f", {_on_target(shots)[1]}")
    if _went_on(h):
        es, en = f"{es}.", f"{en}."
    elif own and not entered:
        es += ". El único gol fue un autogol." if own == 1 else f". Los {number(own, True)} goles fueron autogoles."
        en += ". The only goal was an own goal." if own == 1 else f". The {number(own, False)} goals were own goals."
    else:
        in_es, in_en = _went_in(entered, sum(chances.values()))
        es += f"{in_es}." + ("" if not own else " Además hubo un autogol." if own == 1 else f" Además hubo {number(own, True)} autogoles.")
        en += f"{in_en}." + ("" if not own else " And there was an own goal." if own == 1 else f" And there were {number(own, False)} own goals.")
    return (es, en), frozenset({"chances"} if shots is None else {"chances", "on_target"})


def _had(side: str, chances: Mapping[str, float] | None, target: Mapping[str, float] | None) -> Pair:
    """What a side made: «con 5 tiros al arco y ocasiones para 1,16», «sin tiros al arco y con ocasiones para 0,10»."""
    shots = None if target is None else int(target[side])
    es, en = ([], []) if shots is None else ([x] for x in _on_target(shots))
    if chances is not None:
        worth, again = _worth(chances[side]), not shots  # «con» is said once: again only after «sin»
        es.append(f"{'con ' if again else ''}ocasiones para {worth[0]}")
        en.append(f"{'with ' if again else ''}chances worth {worth[1]}")
    return " y ".join(es), " and ".join(en)


def _who_scored(h: Mapping[str, Any], teams: Mapping[str, str]) -> tuple[Pair, frozenset[str]] | None:
    """Of the side that did not score, or of the two; when both did, of the one that had fewer chances."""
    result, chances, target = h["result"], _both(h, "xg"), _both(h, "on_target")
    if result is None or (chances is None and target is None):
        return None
    known = frozenset({"chances"} if chances is not None else {"on_target"})
    blank = [side for side in ("home", "away") if not int(result[side])]
    if len(blank) == 2:
        (home_es, home_en), (away_es, away_en) = (_had(side, chances, target) for side in ("home", "away"))
        return (f"Ninguno marcó: {teams['home']}, {home_es}; {teams['away']}, {away_es}.", f"Neither scored: {teams['home']}, {home_en}; {teams['away']}, {away_en}."), known
    if blank:
        es, en = _had(blank[0], chances, target)
        return (f"{teams[blank[0]]} no marcó, {es}.", f"{teams[blank[0]]} did not score, {en}."), known
    of = chances if chances is not None else target
    assert of is not None
    side = min(("home", "away"), key=lambda s: of[s])
    fewer = ("el que tuvo menos ocasiones", "the side with fewer chances") if chances is not None else ("el que menos tiró al arco", "the side with fewer shots on target")
    own = _own(h, side)
    goals, (made_es, made_en) = int(result[side]) - own, _had(side, chances, target)
    did_es = [] if not goals else ["marcó un gol"] if goals == 1 else [f"marcó {number(goals, True)} goles"]
    did_en = [] if not goals else ["scored one goal"] if goals == 1 else [f"scored {number(goals, False)} goals"]
    if own:
        did_es.append("sumó un autogol del rival" if own == 1 else f"sumó {number(own, True)} autogoles del rival")
        did_en.append("got an own goal from their rivals" if own == 1 else f"got {number(own, False)} own goals from their rivals")
    return (f"{teams[side]}, {fewer[0]}, {' y '.join(did_es)}, {made_es}.", f"{teams[side]}, {fewer[1]}, {' and '.join(did_en)}, {made_en}."), known


def _sides(h: Mapping[str, Any], teams: Mapping[str, str], side: str) -> tuple[Pair, frozenset[str]] | None:
    """Of who wins: what the chances of each were worth, the expected winner first."""
    chances, target, rival = _both(h, "xg"), _both(h, "on_target"), sp.other(side)
    if chances is not None:
        (mine_es, mine_en), (theirs_es, theirs_en) = _worth(chances[side]), _worth(chances[rival])
        return (f"Las ocasiones de {teams[side]} daban para {mine_es} goles y las de {teams[rival]}, para {theirs_es}.",
                f"The chances of {teams[side]} were worth {mine_en} goals and those of {teams[rival]}, {theirs_en}."), frozenset({"own", "rival"})
    if target is None:
        return None
    mine, theirs = _shot(int(target[side])), _shot(int(target[rival]))
    return (f"{teams[side]} {mine[0]} y {teams[rival]} {theirs[0]}.", f"{teams[side]} {mine[1]} and {teams[rival]} {theirs[1]}."), frozenset()


def _corners(h: Mapping[str, Any]) -> tuple[Pair, frozenset[str]] | None:
    shots = _both(h, "shots")
    if shots is None:
        return None
    n = int(sum(shots.values()))
    return (("Hubo un solo tiro entre los dos.", "There was a single shot.") if n == 1 else (f"Hubo {n} tiros entre los dos.", f"There were {n} shots between the two.")), frozenset({"shots"})


def _cards(h: Mapping[str, Any]) -> tuple[Pair, frozenset[str]] | None:
    fouls = _both(h, "fouls")
    reds = None if h["events"] is None else sum(1 for e in h["events"] if e["kind"] in DISMISSALS and int(e["minute"]) <= FULL_TIME)
    if fouls is None:
        return None
    n = int(sum(fouls.values()))
    many = ("una falta", "one foul") if n == 1 else (f"{n} faltas", f"{n} fouls")
    sent = ("", "") if reds is None else (" y ninguna expulsión", " and nobody sent off") if reds == 0 else (" y una expulsión", " and one man sent off") if reds == 1 else (
        f" y {number(reds, True)} expulsiones", f" and {number(reds, False)} men sent off")
    return (f"Hubo {many[0]} entre los dos{sent[0]}.", f"There were {many[1]} between the two{sent[1]}."), frozenset({"fouls"} if reds is None else {"fouls", "sent_off"})


def _found(e: Mapping[str, Any], h: Mapping[str, Any], teams: Mapping[str, str]) -> tuple[Pair, frozenset[str]] | None:
    market = str(e["market"])
    if market == "1X2":
        return _sides(h, teams, "home" if e["outcome"] == "draw" else str(e["outcome"]))
    if market == "BTTS":  # of a match that went on nobody gives the chances of before minute 90, and whoever scored later did not score in it
        return None if _went_on(h) else _who_scored(h, teams)
    return {"OU": _goals, "corners": _corners, "cards": _cards}[market](h) if market in ("OU", "corners", "cards") else None


# ── what is usually seen ──────────────────────────────────────────────────────────────────────────

WHEN: Final[Mapping[tuple[str, str], Pair]] = {
    ("1X2", "side"): ("Cuando gana el que la página ve más probable", "When the side the page sees as likelier wins"),
    ("OU", "over"): ("Cuando la página ve más probable que haya más de 2,5 goles y los hay", "When the page sees over 2.5 goals as likelier and there are"),
    ("OU", "under"): ("Cuando la página ve más probable que haya menos de 2,5 goles y se cumple", "When the page sees under 2.5 goals as likelier and it comes true"),
    ("BTTS", "yes"): ("Cuando la página ve más probable que marquen los dos y marcan", "When the page sees both scoring as likelier and both do"),
    ("BTTS", "no"): ("Cuando la página ve más probable que no marquen los dos y se cumple", "When the page sees it as likelier that not both score and it comes true"),
    ("corners", "over"): ("Cuando la página ve más probable que los córners pasen de la línea y pasan", "When the page sees the corners over the line as likelier and they are"),
    ("corners", "under"): ("Cuando la página ve más probable que los córners no lleguen a la línea y se cumple", "When the page sees the corners under the line as likelier and they are"),
    ("cards", "over"): ("Cuando la página ve más probable que las tarjetas pasen de la línea y pasan", "When the page sees the cards over the line as likelier and they are"),
    ("cards", "under"): ("Cuando la página ve más probable que las tarjetas no lleguen a la línea y se cumple", "When the page sees the cards under the line as likelier and they are")}
TOLD: Final[Mapping[str, tuple[tuple[str, int, Pair, Pair], ...]]] = {
    "1X2": (("own", CHANCES, ("sus ocasiones dan para {x} goles de promedio", "their chances are worth {x} goals on average"), ("para {x}", "{x}")),
            ("rival", CHANCES, ("las del rival, para {x}", "their rivals' {x}"), ("{x}", "{x}"))),
    "OU": (("chances", CHANCES, ("las ocasiones dan para {x} de promedio", "the chances are worth {x} on average"), ("para {x}", "{x}")),
           ("on_target", COUNTS, ("hay {x} tiros al arco", "there are {x} shots on target"), ("{x}", "{x}"))),
    "BTTS": (("chances", CHANCES, ("las ocasiones del que menos tiene dan para {x} goles de promedio", "the chances of the side with fewer are worth {x} goals on average"), ("para {x}", "{x}")),
             ("on_target", COUNTS, ("el que menos tira al arco lo hace {x} veces de promedio", "the side with fewer shots on target has {x} on average"), ("{x}", "{x}"))),
    "corners": (("shots", COUNTS, ("hay {x} tiros entre los dos de promedio", "there are {x} shots between the two on average"), ("{x}", "{x}")),),
    "cards": (("fouls", COUNTS, ("hay {x} faltas entre los dos de promedio", "there are {x} fouls between the two on average"), ("{x}", "{x}")),
              ("sent_off", -2, ("una expulsión en {x} de cada 100 partidos", "a sending-off in {x} of every 100 matches"), ("en {x}", "in {x}")))}
"""Of each market, the figures that go with it: with how many decimals (``-2``: of every hundred), how each is told when it came true and how when it did not."""


def _usual(e: Mapping[str, Any], known: frozenset[str]) -> Pair | None:
    """What is usually seen when what the page saw likelier comes true and when it does not, of the figures this match has; with how many matches it was measured in."""
    market = str(e["market"])
    which = "side" if market == "1X2" and e["outcome"] != "draw" else str(e["outcome"])
    row: Mapping[str, Any] = sp.rates()["seen"].get(market, {}).get(which, {})
    told = [(places, came, missed, row[name]) for name, places, came, missed in TOLD.get(market, ()) if name in known and name in row]
    if not told:
        return None

    def figure(x: float, places: int, spanish: bool) -> str:
        return str(int(fx.half_up(x * 100))) if places < 0 else average(x, spanish, places)

    out = []
    matches = min(int(m["came"][1]) + int(m["not"][1]) for *_, m in told)
    for k, (spanish, and_, missed_, of) in enumerate(((True, " y ", "cuando no", "partidos"), (False, " and ", "when not", "matches"))):
        came = and_.join(t[k].format(x=figure(m["came"][0], places, spanish)) for places, t, _, m in told)
        other = and_.join(t[k].format(x=figure(m["not"][0], places, spanish)) for places, _, t, m in told)
        many = f"{matches:,}".replace(",", "." if spanish else ",")
        out.append(f"{WHEN[(market, which)][k]}, {came}; {missed_}, {other} ({many} {of}).")
    return out[0], out[1]


def _afterwards(h: Mapping[str, Any], teams: Mapping[str, str]) -> Pair | None:
    """How a match ended that the ninety minutes did not settle. It is told beside who the page saw winning: the page speaks of the ninety minutes, and who reads it remembers who took
    the cup. Of the extra time the score alone, for in a second leg it does not say who goes through (IA-710)."""
    result = h["result"] or {}
    kicks, end = result.get("shootout"), result.get("final")
    if kicks:
        won, lost = ("home", "away") if kicks["home"] > kicks["away"] else ("away", "home")
        return f"Después, {teams[won]} ganó en los penaltis, {kicks[won]}-{kicks[lost]}.", f"{teams[won]} then won on penalties, {kicks[won]}-{kicks[lost]}."
    return None if not end else (f"Con el tiempo extra quedó {end['home']}-{end['away']}.", f"After extra time it was {end['home']}-{end['away']}.")


def seen(e: Mapping[str, Any], h: Mapping[str, Any], teams: Mapping[str, str]) -> tuple[Pair | None, Pair | None]:
    """Of a thing the page told by its name (an item of ``expected``) and what happened in the match (``happened``): what there was of it, and what is usually seen. None, when the
    figures of the match did not come, or nobody gives them: of the goals before half-time there are no chances nor shots by half."""
    found, after = _found(e, h, teams), _afterwards(h, teams) if e["market"] == "1X2" else None
    there, usual = None if found is None else found[0], None if found is None or _went_on(h) else _usual(e, found[1])
    if there is not None and _went_on(h):
        there = f"{there[0]} {WHOLE[0]}", f"{there[1]} {WHOLE[1]}"
    if after is None:
        return there, usual
    return (after if there is None else (f"{after[0]} {there[0]}", f"{after[1]} {there[1]}")), usual


__all__ = ["COUNTS", "TOLD", "WHEN", "WHOLE", "seen"]
