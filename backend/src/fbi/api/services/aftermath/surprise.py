"""What was not expected (IA-672, ``unexpected-v4``): a fixed rule that marks a match, the owner's eight questions answered with a fact or with «no se sabe», and apart, below, the
hypotheses with how often each thing happens and how those matches ended. Pure.

THE RULE, approved by the owner on 31 December 2026 and written before any account was made: a match is unexpected when something happened in it that the page gave 20 in 100 or
less - of the result, the 2.5 goals and both to score, the three figures it states calibrated. In the 6,301 matches from 15 October to 30 December that was 518: 8 in 100, some
seven a day. Nobody decides it after seeing the match. The figure is the one the page shows, in whole points (IA-692): a draw at «20 %» is unexpected whatever its decimals were.

THE EIGHT QUESTIONS are the owner's (11.2), and they are asked of EVERY match, not only of the unexpected ones: a fact that shows up as often among the matches that went as
expected explains nothing, and the only way to see it is to count both sides. The first six are answered by what was kept of the match. Whether a figure is inflated one match
cannot say: what can be said is what the houses gave to the same thing, and how often one like it happens. And whether something was missing from the reading nobody knows: what
happened that no reading looks at beforehand is noted, and the notes are counted every week on both sides.

NOTHING HERE SAYS WHY. A goal in the seventh minute is a fact; that the match was lost for it is a hypothesis, and it never goes with the facts: it goes in a block of its own, with
the matches in which the same thing was seen and how they ended (``rates.json``, measured offline over the same 6,301).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

from fbi.api.services.aftermath import ideas, lines, seal
from fbi.api.services.aftermath.happened import DISMISSALS, SCORES, value
from fbi.api.services.aftermath.played import LEFT_OUT
from fbi.knowledge import events as ev
from fbi.statmath import formulas as fx

VERSION: Final = "unexpected-v4"
AT_MOST: Final = 0.20
EARLY: Final = 15
"""A goal against is early up to this minute."""
FEW: Final = 3
"""Few shots on target: this many or fewer."""
SURPLUS: Final = 0.5
"""From here a side scored more than its chances were worth."""
SOME: Final = 0.3
"""With few shots on target, from here. Of the 35 matches with statistics of 31 December and 1 January one goal from chances worth 0.95 was «Sí» and one from 0.90 «No» (IA-719)."""
ABOVE: Final = 1.0
"""A side scores over its chances from this many goals more than its expected goals."""
INFLATED: Final = 0.05
"""From here the page stood over the houses."""
CLEAR: Final = 0.65
"""A clear favourite: its matches are counted apart from the ones of any favourite."""
FAVOURITE: Final = 0.50
LEAST_MATCHES: Final = 100
"""Nothing is told of how often a figure happens with fewer matches like it."""
EVEN: Final = 1
"""The facts of the two sides are even up to this difference of weight."""
UNSEEN: Final = frozenset({ev.PENALTY_GOAL, ev.PENALTY_MISSED, ev.OWN_GOAL, ev.VAR_GOAL_CANCELLED})
"""What no reading looks at before a match. The sendings-off and the regulars missing unannounced have a question of their own."""
POINTS: Final[Mapping[tuple[str, str], str]] = {("1X2", "Home"): "home", ("1X2", "Draw"): "draw", ("1X2", "Away"): "away", ("OU", "Over"): "open", ("OU", "Under"): "closed",
                                                 ("BTTS", "Yes"): "open", ("BTTS", "No"): "closed"}
"""Where a fact of before had to point for each thing that can come: «que haya goles» is where both scoring is, and «que haya pocos» where one of them does not."""
WENT_OFF: Final = "early_change"
SOON: Final = 30
"""A man of the eleven went off early before this minute."""

Answer = Literal["si", "no", "a_medias", "no_se_sabe"]
YES: Final = "si"
NO: Final = "no"
HALF: Final = "a_medias"
NOBODY_KNOWS: Final = "no_se_sabe"
QUESTIONS: Final = ("expulsiones", "bajas", "gol_temprano", "domino", "pocas_ocasiones", "senales", "cifra_inflada", "variable")
MARKETS: Final = ("1X2", "OU", "BTTS")
RATES_FILE: Final = Path(__file__).with_name("rates.json")


@lru_cache(maxsize=1)
def rates() -> Mapping[str, Any]:
    """How often each thing happens, as it was measured."""
    loaded: dict[str, Any] = json.loads(RATES_FILE.read_text(encoding="utf-8"))
    return loaded


@dataclass(frozen=True, slots=True)
class Match:
    """What the questions are asked of: the seal, what happened and who played."""

    content: Mapping[str, Any]
    outcome: Mapping[str, Any]
    happened: Mapping[str, Any]
    played: Mapping[str, Any]
    signals: Sequence[Mapping[str, Any]] | None = None
    """What the reading of before had about the result and about the goals, each with where it pointed and whether the match ended there (``ideas.signals``); None without a reading."""


def _yes(said: bool) -> str:
    return YES if said else NO


def other(side: str) -> str:
    return "away" if side == "home" else "home"


def least(content: Mapping[str, Any], outcome: Mapping[str, Any]) -> dict[str, Any] | None:
    """Of what happened, what the page gave least; None when it stated no calibrated figure."""
    said = lines.stated(content)
    found = [(said[m][s], m, s) for m in MARKETS if m in said and (s := lines.came_out(m, outcome)) is not None and s in said[m]]
    if not found:
        return None
    p, market, selection = min(found)
    return {"market": market, "selection": selection, "p": round(p, 4)}


def favourite(content: Mapping[str, Any]) -> dict[str, Any] | None:
    """The side the page saw likelier to win, with what the houses gave it; None when it states no calibrated result."""
    said = lines.stated(content).get("1X2")
    if not said or not {"Home", "Away"} <= said.keys():
        return None
    side = "home" if said["Home"] >= said["Away"] else "away"
    word = side.capitalize()
    houses = next((x.houses for x in seal.lines(content) if x.unit == "1X2" and x.selection == word), None)
    return {"side": side, "p": round(said[word], 4), "houses": None if houses is None else round(houses, 4)}


def measured(market: str) -> list[dict[str, float]]:
    """The ranges of a market as they were measured, for whoever reads between two of them (IA-693): from where to where, what was said on average, how often it happened and in how
    many. The last one goes from 80 up."""
    return [{"low": float(k), "high": 1.0 if k == "0.8" else round(float(k) + 0.1, 1), "said": float(said), "happened": round(came / n, 4), "n": int(n)}
            for k, (n, came, said) in rates()["bands"].get(market, {}).items() if n >= LEAST_MATCHES]


# ── the eight questions ───────────────────────────────────────────────────────────────────────────

def _sent_off(m: Match, _side: str) -> dict[str, Any]:
    if m.happened["events"] is None:
        return {"answer": NOBODY_KNOWS, "facts": {}}
    reds = [{"side": e["side"], "minute": e["minute"], "extra": e["extra"], "player": e["player"], "score": e["score"]} for e in m.happened["events"] if e["kind"] in DISMISSALS]
    return {"answer": _yes(bool(reds)), "facts": {"red": reds}}


def _absent(men: Iterable[Mapping[str, Any]], side: str) -> list[Mapping[str, Any]]:
    """The men of a side who were named before the match and were not there: on no list of it or, when it never came, given out. One given out whom the list has was there."""
    return [a for a in men if a["side"] == side and (a["fate"] == LEFT_OUT or (a["fate"] == NOBODY_KNOWS and a["level"] == "out"))]


def _missing(m: Match, side: str) -> dict[str, Any]:
    """Of the side that was expected to win: who weighs in it and was not there, and which regular was missing and nobody had said so; and beside it who the rival was without.

    A man in doubt who was on no list was missing like one given out (IA-719): of the 58 accounts of 31 December and 1 January three said «Ninguna de peso», or named another, over a list
    where a man of the ones who weigh most was in doubt and on no list. And where the line-ups came but nobody lists who is out nor had an eleven been worked out to set them against,
    nobody knows who was missing: three Welsh matches and one of the A-League Women said that nobody was."""
    known, official = isinstance(m.content.get("absences"), list), bool(m.played[side]["official"])
    if not known and not official:
        return {"answer": NOBODY_KNOWS, "facts": {}}
    listed, rival = m.played["absences"], other(side)
    gone = {s: _absent(listed, s) for s in (side, rival)}
    key = {s: [{"id": a["id"], "name": a["name"], "doubt": a["level"] == "doubt"} for a in men if a["key"]] for s, men in gone.items()}
    out = {s: sum(1 for a in men if a["level"] == "out") for s, men in gone.items()}
    doubts = {s: sum(1 for a in men if a["level"] == "doubt" and a["fate"] == LEFT_OUT) for s, men in gone.items()}
    sudden = [{"id": a["id"], "name": a["name"]} for a in m.played[side]["unannounced"]]
    unsure = [{"id": a["id"], "name": a["name"]} for a in listed if a["side"] == side and a["key"] and a["level"] == "doubt" and a["fate"] == NOBODY_KNOWS]
    compared = official and m.played[side]["eleven"] is not None
    told = any(out.values()) or (official and (compared or bool(listed)))  # in many leagues nobody lists who is out: with nobody known and nothing to compare it says nothing (IA-676)
    return {"answer": YES if key[side] or sudden else NO if told and not unsure else NOBODY_KNOWS,
            "facts": {"side": side, "out": out[side], "key": key[side], "unannounced": sudden, "unsure": unsure, "line_up_known": official, "compared": compared, "rival_out": out[rival],
                      "rival_key": key[rival], "doubts_out": doubts[side], "rival_doubts_out": doubts[rival]}}


def _early_goal(m: Match, side: str) -> dict[str, Any]:
    result, story = m.happened["result"], m.happened["story"]
    first = None if story is None else story["first_goal"]
    if first is None and (result is None or result["home"] + result["away"] > 0):
        return {"answer": NOBODY_KNOWS, "facts": {}}
    half = result["half_time"] if result else None
    if first is not None:  # 45 and 2: the story of the scoreboard counts minutes of the match and not of its added time
        first = {**first, "extra": next((e["extra"] for e in m.happened["events"] or () if e["kind"] in SCORES and e["minute"] == first["minute"]), None)}
    return {"answer": _yes(first is not None and first["side"] != side and int(first["minute"]) <= EARLY), "facts": {"side": side, "first_goal": first, "half_time": half}}


def _dominated(m: Match, side: str) -> dict[str, Any]:
    """Whether it had more of the match: of the shots, the ones on target and the chances. With the ball alone nobody dominates: it is told, and does not count."""
    figures, rival = m.happened["stats"], other(side)
    pairs = {k: (value(figures, k, side), value(figures, k, rival)) for k in ("shots", "on_target", "xg", "possession", "corners")}
    told = [(a, b) for k in ("shots", "on_target", "xg") for a, b in (pairs[k],) if a is not None and b is not None]
    if len(told) < 2:
        return {"answer": NOBODY_KNOWS, "facts": {}}
    more = sum(a > b for a, b in told)
    story = m.happened["story"]
    facts = {"side": side, **{k: [a, b] for k, (a, b) in pairs.items() if a is not None and b is not None},
             "minutes_ahead": None if story is None else story["minutes"][side]}
    return {"answer": YES if more == len(told) else NO if more == 0 else HALF, "facts": facts}


def _few_chances(m: Match, side: str) -> dict[str, Any]:
    """Whether the rival scored more than it had made: half a goal more than its chances were worth or, from few shots on target, a third of one. Where nobody measures the chances,
    whether it scored with few shots on target. An own goal is not a chance of its own, and is told apart (IA-676: «Sí: marcó un gol con 3 tiros al arco. Sus ocasiones daban para 2,3»)."""
    rival, result = other(side), m.happened["result"]
    shots, worth = value(m.happened["stats"], "on_target", rival), value(m.happened["stats"], "xg", rival)
    if result is None or (shots is None and worth is None):
        return {"answer": NOBODY_KNOWS, "facts": {}}
    end, last = (result["final"], 120) if result.get("final") else (result, 90)  # the shots and the chances of a match that went on are the ones of its two hours
    own = sum(1 for e in m.happened["events"] or () if e["kind"] == ev.OWN_GOAL and e["side"] == rival and int(e["minute"]) <= last)
    goals = max(0, int(end[rival]) - own)
    few = shots is not None and shots <= FEW
    surplus = None if worth is None else round(goals - round(worth, 1), 1)  # as it is read: «marcó un gol y sus ocasiones daban para 0,5»
    more = few if surplus is None else surplus >= (SOME if few else SURPLUS)
    return {"answer": _yes(goals >= 1 and more), "facts": {"side": rival, "goals": goals, "own": own, "on_target": None if shots is None else int(shots), "xg": worth}}


def _signs(m: Match, _side: str) -> dict[str, Any]:
    came = least(m.content, m.outcome)
    if came is None:
        return {"answer": NOBODY_KNOWS, "facts": {}}
    houses = next((x.houses for x in seal.lines(m.content) if x.unit == came["market"] and x.selection == came["selection"] and (came["market"] != "OU" or float(x.line) == 2.5)), None)
    return signs(came, None if houses is None else round(houses, 4), m.signals)


def signs(came: Mapping[str, Any], houses: float | None, signals: Sequence[Mapping[str, Any]] | None) -> dict[str, Any]:
    """Whether what was known before pointed to what happened: the facts of the reading about that very thing - the result, or the goals -, by their weight, with the heaviest of the
    side that weighed more, and what the houses gave it. Hardly any fact points to a draw: of one is told which side they pointed to, or that they were even.

    Where a fact pointed is asked of WHAT CAME (``POINTS``), not of how many goals there were: of a 3-0 what was least expected was that the two did not score, and «su goleador no
    sale desde el inicio» pointed there although three went in (IA-716). Pure of the account as it was kept, so that one made before is answered like one made now."""
    facts: dict[str, Any] = {"what": came, "houses": houses, "told": None}
    if signals is None:
        return {"answer": NOBODY_KNOWS, "facts": facts}
    of_it = [s for s in signals if s["family"] == ("resultado" if came["market"] == "1X2" else "goles")]
    there_is = POINTS[(str(came["market"]), str(came["selection"]))]
    there, elsewhere = [s for s in of_it if s["points"] == there_is], [s for s in of_it if s["points"] != there_is]
    facts |= {"told": len(of_it), "there": len(there), "elsewhere": len(elsewhere), "sides": None}
    if not of_it:
        return {"answer": NOBODY_KNOWS, "facts": facts}
    if came["selection"] == "Draw" and _weight(there) <= _weight(elsewhere):
        sides = {side: [s for s in elsewhere if s["points"] == side] for side in ("home", "away")}
        more = max(sides, key=lambda side: _weight(sides[side]))
        even = _weight(sides[more]) - _weight(sides[other(more)]) <= EVEN
        return {"answer": HALF if even else NO, "facts": facts | {"sides": {side: len(x) for side, x in sides.items()}, "to": None if even else more, "main": _main(sides[more])}}
    answer = YES if _weight(there) > _weight(elsewhere) else HALF if _weight(there) == _weight(elsewhere) else NO
    return {"answer": answer, "facts": facts | {"main": _main(elsewhere if answer == NO else there)}}


def again(content: Mapping[str, Any]) -> Mapping[str, Any] | None:
    """What was not expected in a match, as its account says it to whoever reads it. The signs of before are counted then, off the facts of the reading it keeps: an account is never
    written over, and the ones made until IA-716 asked them how many goals there were also where what came was that the two did not score."""
    kept, read = content.get("surprise"), content.get("reading")
    if kept is None or read is None:
        return None if kept is None else dict(kept)
    return {**kept, "questions": [{**q, **signs(q["facts"]["what"], q["facts"]["houses"], ideas.signals(read))} if q["key"] == "senales" and q["facts"] else q for q in kept["questions"]]}


def _weight(facts: Iterable[Mapping[str, Any]]) -> int:
    return sum(int(s["weight"]) for s in facts)


def _main(facts: Iterable[Mapping[str, Any]]) -> list[dict[str, str]]:
    """The two heaviest, as the reading tells them."""
    return [{"es": s["es"], "en": s["en"]} for s in sorted(facts, key=lambda s: -int(s["weight"]))[:2]]


def _inflated(m: Match, _side: str) -> dict[str, Any]:
    """What the page gave the favourite beside what the houses did. One match does not say whether a figure is inflated; how often one like it wins is told when it is read, off the
    record of the page (``match_account``)."""
    f = favourite(m.content)
    if f is None:
        return {"answer": NOBODY_KNOWS, "facts": {}}
    return {"answer": NOBODY_KNOWS if f["houses"] is None else _yes(f["p"] - f["houses"] >= INFLATED), "facts": f}


def _variable(m: Match, _side: str) -> dict[str, Any]:
    """Whether something was missing from the reading nobody knows, and it is always answered so. What happened that no reading looks at beforehand is noted beside it."""
    noted = [{"kind": e["kind"], "side": e["side"], "minute": e["minute"], "extra": e["extra"], "player": e["player"], "score": e["score"]} for e in m.happened["events"] or ()
             if e["kind"] in UNSEEN]
    noted += [{"kind": WENT_OFF, "side": e["side"], "minute": e["minute"], "extra": e["extra"], "player": e["other"], "score": e["score"]} for e in m.happened["events"] or ()
              if e["kind"] == ev.SUBSTITUTION and int(e["minute"]) < SOON and e["other"]]
    return {"answer": NOBODY_KNOWS, "facts": {"noted": sorted(noted, key=lambda n: (int(n["minute"]), int(n["extra"] or 0)))} if noted else {}}


ASKED: Final[Mapping[str, Callable[[Match, str], dict[str, Any]]]] = {
    "expulsiones": _sent_off, "bajas": _missing, "gol_temprano": _early_goal, "domino": _dominated, "pocas_ocasiones": _few_chances, "senales": _signs, "cifra_inflada": _inflated,
    "variable": _variable}


# ── the hypotheses ───────────────────────────────────────────────────────────────────────────────

def facts_of(m: Match, side: str) -> dict[str, bool]:
    """Which of the things that were measured were seen in this match; one nobody can tell is left out."""
    result, story, listed, figures, rival = m.happened["result"], m.happened["story"], m.happened["events"], m.happened["stats"], other(side)
    if result is None:
        return {}
    mine, theirs = int(result[side]), int(result[rival])
    out: dict[str, bool] = {}
    if listed is not None:
        reds = {e["side"] for e in listed if e["kind"] in DISMISSALS}
        out |= {"favourite_sent_off": side in reds, "rival_sent_off": rival in reds}
    first = None if story is None else story["first_goal"]
    if first is not None:
        out |= {"early_goal_against": first["side"] == rival and int(first["minute"]) <= EARLY, "rival_scored_first": first["side"] == rival}
    if result["half_time"] is not None:
        out["behind_at_half_time"] = result["half_time"][side] < result["half_time"][rival]
    for name, key in (("fewer_shots", "shots"), ("fewer_chances", "xg"), ("less_ball", "possession")):
        a, b = value(figures, key, side), value(figures, key, rival)
        if a is not None and b is not None:
            out[name] = a < b
    shots, xg, own = value(figures, "on_target", rival), value(figures, "xg", rival), value(figures, "xg", side)
    if shots is not None:
        out["scored_with_few_on_target"] = theirs >= 1 and shots <= FEW
    if xg is not None:
        out["rival_over_its_chances"] = theirs >= xg + ABOVE
    if own is not None:
        out["favourite_under_its_chances"] = mine <= own - ABOVE
    return out


HYPOTHESES: Final = ("favourite_sent_off", "early_goal_against", "fewer_chances", "rival_over_its_chances", "favourite_under_its_chances", "scored_with_few_on_target")
"""The things of a match that may be put forward for a favourite that did not win, in the order they are told. That it was behind, or that its rival scored first, is the result told
another way: they are counted and never put forward."""


def hypotheses(m: Match, f: Mapping[str, Any]) -> list[dict[str, Any]]:
    """What was seen in a match whose favourite did not win, each with how often the same is seen among the favourites that won, drew and lost. It affirms nothing."""
    side, result = str(f["side"]), m.happened["result"]
    if result is None or result["winner"] == side or f["p"] < FAVOURITE:
        return []
    clear, ended = f["p"] >= CLEAR, "drew" if result["winner"] == "draw" else "lost"
    table = rates()["favourite"]["65" if clear else "50"]
    there = facts_of(m, side)
    return [{"key": key, "clear": clear, "ended": ended, **{end: {"seen": int(n), "of": int(of)} for end, (n, of) in zip(("won", "drew", "lost"), table["facts"][key], strict=True)}}
            for key in HYPOTHESES if there.get(key)]


def surprise(m: Match) -> dict[str, Any]:
    """The whole block of a match. The questions are asked of the side expected to win, or of the home side when the page saw none."""
    came, f = least(m.content, m.outcome), favourite(m.content)
    side = str(f["side"]) if f is not None else "home"
    is_it = None if came is None else fx.pct_int(came["p"]) <= fx.pct_int(AT_MOST)
    return {"version": VERSION, "at_most": AT_MOST, "unexpected": is_it, "least": came, "favourite": f, "about": side,
            "questions": [{"key": q, **ASKED[q](m, side)} for q in QUESTIONS],
            "facts": facts_of(m, side), "hypotheses": hypotheses(m, f) if is_it and f is not None else []}


def count(blocks: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """For the week: how each question was answered among the unexpected matches and among the others, and in how many of each there was one of the things nobody looks at before."""
    out: dict[str, Any] = {"unexpected": 0, "others": 0, "answers": {q: {"unexpected": {}, "others": {}} for q in QUESTIONS},
                           "noted": {k: {"unexpected": 0, "others": 0} for k in (*sorted(UNSEEN), WENT_OFF)}}
    for b in blocks:
        if b["unexpected"] is None:
            continue
        which = "unexpected" if b["unexpected"] else "others"
        out[which] += 1
        for q in b["questions"]:
            row = out["answers"][q["key"]][which]
            row[q["answer"]] = row.get(q["answer"], 0) + 1
            for kind in {n["kind"] for n in q["facts"].get("noted", ())}:
                out["noted"][kind][which] += 1
    return out


__all__ = ["AT_MOST", "HYPOTHESES", "QUESTIONS", "UNSEEN", "VERSION", "WENT_OFF", "Match", "again", "count", "facts_of", "favourite", "hypotheses", "least", "measured", "rates", "signs",
           "surprise"]
