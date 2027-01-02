"""What became of each idea of the reading and of each fact behind it (IA-672), in every match that had a reading and not only in the ones that gave a pick. Pure.

Two questions, the ones a pick's reasons are asked (``fbi.picks.ideas.grade``): whether the match ended where it pointed, and whether the fact itself was seen in it - the side that
makes more chances made more, the man who was out did not play. An idea held when the match ended where it pointed: the side it saw better won, there were more goals than two.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Final

from fbi.api.services.aftermath.happened import SIDES, value
from fbi.picks.ideas import words
from fbi.picks.ideas.catalogue import BY_NAME
from fbi.picks.ideas.grade import Played, seen, went
from fbi.picks.ideas.reasons import Signal

MEASURED: Final = frozenset({"chances_ahead", "shots_ahead", "chances_total", "shots_total", "goals_seen", "both_scored", "met_goals", "stands_out", "absent", "keeper_out", "scorer_out",
                             "not_starting", "count_seen", "shots_volume", "chances_volume", "count_stands_out", "referee", "corners_ahead", "corners_ground"})
"""The facts a match can say by itself; of the others is told where the match ended. The same list as the picks' (``api.services.idea_picks.MEASURED``: a test holds them equal)."""


CHANCES: Final = frozenset({"chances_total", "chances_volume"})
"""What the chances of the two sides are worth, which the catalogue of the goals tells and the one of the counts too."""


def match_of(happened: Mapping[str, Any], *, on_the_pitch: Iterable[int], started: Iterable[int]) -> Played | None:
    """The match in the shape the reasons are asked of; None without a result."""
    result = happened["result"]
    if result is None:
        return None
    figures = happened["stats"]
    stats: dict[Any, dict[str, float]] = {}
    for side in SIDES:
        told = {name: value(figures, key, side) for name, key in (("xg", "xg"), ("sot", "on_target"), ("corners", "corners"), ("shots", "shots"), ("cards", "yellow"))}
        if told["cards"] is not None:
            told["cards"] += value(figures, "red", side) or 0.0
        stats[side] = {k: v for k, v in told.items() if v is not None}
    on, first = frozenset(on_the_pitch), frozenset(started)
    return Played(result["home"], result["away"], {} if result["decided_by"] != "regulation" else stats, on or None, first if len(first) >= 22 else None)


def _central(idea: Mapping[str, Any], usual: Mapping[str, Any] | None) -> float | None:
    """The line of the competition a count is set against: as its facts kept it, and when none of them names it - «los dos pelean por ascender» speaks for many cards and for no number of
    them -, the one that was read with them (``usual``; IA-716: of 55 matches, 25 had an idea nobody knew whether it held, with its cards counted on the same sheet)."""
    lines = [r["params"].get("line") for r in (*idea["for"], *idea["against"]) if r["params"].get("line") is not None]
    line = lines[0] if lines else (usual or {}).get(BY_NAME[str(idea["idea"])].count or "")
    return None if line is None else float(line)


def _fact(r: Mapping[str, Any], m: Played, central: float | None) -> dict[str, Any]:
    was, _ = seen(r, m)
    end = went(r, m, central)
    es, en = words.clause(Signal(r["axis"], r["points"], r["layer"], r["code"], int(r["weight"]), r["ref"], r["side"], r["params"], bool(r["confirmed"]), tuple(r["who"] or ())))
    return {"code": r["code"], "layer": r["layer"], "side": r["side"], "points": r["points"], "weight": int(r["weight"]), "es": es, "en": en, "went": end,
            "came_true": was if r["code"] in MEASURED else end}


def _one_total(readings: Sequence[Mapping[str, Any]]) -> Any:
    """What the chances of the two were worth, by the newest of the readings that says it: each catalogue was kept when it said something new, and until IA-719 the two gave their own."""
    said = [(r.get("known_at"), f["params"].get("total")) for r in readings for i in r["ideas"] for f in (*i["for"], *i["against"]) if f["code"] in CHANCES]
    dated = [(at, total) for at, total in said if at is not None]
    return max(dated, key=lambda x: x[0])[1] if dated else None


def ideas(readings: Iterable[Mapping[str, Any]], m: Played) -> list[dict[str, Any]]:
    """Every idea of the readings that were in force, with what spoke for it and against it, and what became of each. ``lines`` of a reading: what is usual of each count in the
    competition, as its packet had it."""
    out, kept = [], list(readings)
    total = _one_total(kept)
    for reading in kept:
        for i in reading["ideas"]:
            if total is not None:
                i = {**i, **{which: [{**f, "params": {**f["params"], "total": total}} if f["code"] in CHANCES else f for f in i[which]] for which in ("for", "against")}}
            idea, central = BY_NAME[str(i["idea"])], _central(i, reading.get("lines"))
            out.append({"idea": idea.key, "side": idea.side, "family": idea.family, "gave_a_pick": i["outcome"] == "pick", "why_not": i.get("why_not"),
                        "held": went({"axis": idea.axis, "points": idea.points}, m, central),
                        "for": [_fact(r, m, central) for r in i["for"]], "against": [_fact(r, m, central) for r in i["against"]]})
    return out


def signals(graded: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """What there was to be known before the match about its result and about its goals (``family``): each fact once in each, whatever ideas it spoke for."""
    found: dict[tuple[Any, ...], dict[str, Any]] = {}
    for i in graded:
        for r in (*i["for"], *i["against"]):
            if i["family"] in ("resultado", "goles") and r["weight"]:
                found.setdefault((i["family"], r["code"], r["side"], r["es"]), {**r, "family": i["family"]})
    return list(found.values())


__all__ = ["MEASURED", "ideas", "match_of", "signals"]
