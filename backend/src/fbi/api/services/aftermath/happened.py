"""What happened in a match (IA-672): the score, the figures of both sides, the story of the scoreboard, everything that has a minute, and what each man did. Pure.

It adds no fact of its own: it is what Match Knowledge already reads of a finished match (``fbi.knowledge``), set out for the account of the match, with the names it leaves out - who
came on for whom - and the score at every moment. What the provider does not say is not there, and never a zero.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any, Final, cast

from fbi.api.services.reading import spelled
from fbi.knowledge import events as ev
from fbi.knowledge.layers import Inputs, Knowledge

SIDES: Final = ("home", "away")
STATS: Final = ("shots", "on_target", "off_target", "blocked", "in_box", "xg", "possession", "passes", "passes_ok", "corners", "fouls", "offsides", "yellow", "red", "saves")
"""The figures of the account, in the order they are told: every one the provider gives of a side (IA-721; the shots from outside the box are the ones left)."""
SCORES: Final = frozenset({ev.GOAL, ev.OWN_GOAL, ev.PENALTY_GOAL})
DISMISSALS: Final = frozenset({ev.RED, ev.SECOND_YELLOW})
TOLD: Final = SCORES | DISMISSALS | {ev.PENALTY_MISSED, ev.SUBSTITUTION, ev.VAR_GOAL_CANCELLED, ev.VAR_GOAL_CONFIRMED, ev.VAR_PENALTY_AWARDED, ev.VAR_PENALTY_CANCELLED,
                                     ev.VAR_CARD_UPGRADED, ev.VAR_CARD_CANCELLED}
"""What has a line in the story of the match. A booking counts among the figures; a shoot-out is the result's."""
MEN: Final = (("minutes", "minutes"), ("goals", "goals"), ("assists", "assists"), ("shots", "shots"), ("shots_on", "on_target"), ("fouls", "fouls"), ("yellow_cards", "yellow"),
              ("red_cards", "red"), ("saves", "saves"), ("rating", "rating"), ("passes", "passes"), ("passes_key", "key_passes"), ("tackles", "tackles"), ("duels_total", "duels"),
              ("duels_won", "duels_won"), ("dribbles_success", "dribbles"))


def result(known: Knowledge) -> dict[str, Any] | None:
    """The score of the ninety minutes, what everything else is measured on; and how it went on when it did."""
    data = known.layers["c1_result"].get("data") or {}
    if not data.get("reg"):
        return None
    home, away = (int(x) for x in data["reg"])
    half = data.get("ht")
    out: dict[str, Any] = {"home": home, "away": away, "winner": "home" if home > away else "away" if away > home else "draw",
                           "half_time": None if not half else {"home": int(half[0]), "away": int(half[1])}, "decided_by": data.get("decided_by")}
    for name, key in (("final", "final"), ("shootout", "pen")):
        if data.get(key):
            out[name] = {"home": int(data[key][0]), "away": int(data[key][1])}
    return out


def stats(known: Knowledge) -> list[dict[str, Any]]:
    """Each figure of the two sides; one that is not told of either is left out."""
    data = known.layers["c2_team_stats"].get("data") or {}
    of = {side: data.get(side) or {} for side in SIDES}
    return [{"key": k, "home": of["home"].get(k), "away": of["away"].get(k)} for k in STATS if any(of[s].get(k) is not None for s in SIDES)]


def value(figures: Iterable[Mapping[str, Any]], key: str, side: str) -> float | None:
    """A figure of a side in the shape of ``stats``."""
    found = next((f[side] for f in figures if f["key"] == key), None)
    return None if found is None else float(found)


def story(known: Knowledge) -> dict[str, Any] | None:
    """Who was ahead and for how long, and the first goal; None when nobody listed what happened."""
    told = (known.layers["c5_tactics"].get("data") or {}).get("story")
    if not told:
        return None
    minutes = told.get("minutes") or {}
    return {"minutes": {"home": minutes.get("home_ahead"), "level": minutes.get("level"), "away": minutes.get("away_ahead")}, "lead_changes": told.get("lead_changes"),
            "first_goal": told.get("first_goal")}


def events(listed: Sequence[ev.Event]) -> list[dict[str, Any]]:
    """What has a minute, in order, each with the score as it stood after it: a goal with its scorer and who gave it, a change with who came on and who went off."""
    score = {"home": 0, "away": 0}
    out: list[dict[str, Any]] = []
    for e in sorted(listed, key=lambda e: (ev.PERIODS.index(e.period) if e.period in ev.PERIODS else 0, e.minute, e.extra_minute or 0, e.seq)):
        if e.kind not in TOLD or e.side not in SIDES:
            continue
        if e.kind in SCORES:
            score[e.side] += 1
        one, other = {"id": e.player_id, "name": named(e.player_name)}, {"id": e.assist_id, "name": named(e.assist_name)}
        if e.kind == ev.SUBSTITUTION:  # the provider names first who goes off
            one, other = other, one
        out.append({"kind": e.kind, "minute": e.minute, "extra": e.extra_minute, "side": e.side, "player": one, "other": other if other["id"] or other["name"] else None,
                    "score": [score["home"], score["away"]]})
    return out


def men(rows: Iterable[Mapping[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """What each man who played did (``center.PLAYER_STATS``), those who began first and by minutes."""
    out: dict[str, list[dict[str, Any]]] = {side: [] for side in SIDES}
    for r in rows:
        if r["side"] not in out or not r["minutes"]:
            continue
        did = {name: _number(r.get(column)) for column, name in MEN if r.get(column) is not None}
        out[r["side"]].append({"id": int(r["provider_player_id"]), "name": named(r["name"]), "started": not r["substitute"], **did})
    for rows_ in out.values():
        rows_.sort(key=lambda m: (not m["started"], -int(m.get("minutes") or 0), str(m["name"])))
    return out


def named(name: str | None) -> str | None:
    """A man's name as it is written. A few come all in small letters («hamza bouhadi»: 466 of 40,698 of the matches of the end of December), and some only the surname («Ali hayder»): no
    particle ends a name."""
    if not name:
        return None
    written = spelled(name)
    if written == written.lower():
        return written.title()
    *first, last = written.split(" ")
    return " ".join([*first, last.capitalize()]) if first and last == last.lower() else written


_INITIAL: Final = re.compile(r"\w{1,2}\.")


def _fuller(names: Counter[str]) -> str:
    """Of the ways a man is written in, the one with his first name whole; of several, the one he is written in most."""
    return min(names, key=lambda name: (_INITIAL.match(name) is not None, -names[name], name))


def _people(content: Any) -> Iterator[Mapping[str, Any]]:
    """Every man an account names: whoever has an ``id``, the number of the provider, and a ``name`` beside it."""
    if isinstance(content, Mapping):
        if content.get("id") is not None and "name" in content:
            yield content
        for v in content.values():
            yield from _people(v)
    elif isinstance(content, list):
        for v in content:
            yield from _people(v)


def one_name(content: Mapping[str, Any]) -> Mapping[str, Any]:
    """The account with every man written in one way (IA-718). The provider writes him in the line-up as «D. Lopy» and in the list of changes as «Dion Lopy», and on one sheet they read
    as two: on 1 January 2027, 552 of the 1,673 men of 57 matches were. What is kept is not touched: it is how it is read."""
    written: dict[int, Counter[str]] = defaultdict(Counter)
    for man in _people(content):
        if man["name"]:
            written[int(man["id"])][str(man["name"])] += 1

    def put(x: Any) -> Any:
        if isinstance(x, Mapping):
            names = written.get(int(x["id"])) if x.get("id") is not None and "name" in x else None
            return {k: named(_fuller(names)) if k == "name" and names else put(v) for k, v in x.items()}
        return [put(v) for v in x] if isinstance(x, list) else x

    return cast(Mapping[str, Any], put(content))


def _number(x: Any) -> int | float:
    f = float(x)
    return int(f) if f.is_integer() else round(f, 2)


def happened(inputs: Inputs, known: Knowledge, players: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    listed = known.layers["c3_events"].get("status") not in (None, "missing")
    return {"result": result(known), "stats": stats(known), "story": story(known), "events": events(known.events) if listed else None, "men": men(players),
            "listed": listed, "corrections": len(inputs.revisions)}


__all__ = ["DISMISSALS", "SCORES", "SIDES", "STATS", "events", "happened", "men", "named", "one_name", "result", "stats", "story", "value"]
