"""The closing test of the scenarios engine (plan 2026, AD-B02, IA-082): a closed season replayed day by day, and every claim the engine
proved on the way held against what happened.

For each day on which the season's matches were played, the season is cut at the end of that day (the results of the matches that had
kicked off by then; the calendar whole), the engine reads it (certification only), and every objective it states as ``conseguido`` or
``descartado`` is checked against the team's FINAL place - the provider's last table when one has exactly the table's teams, the
regulation applied to every result otherwise. A false claim is a defect: the closing criterion is zero.

It also reports how early each objective was decided (days before the last one), whether a decided objective ever changed (it must
not), how many rows used the safe bound instead of the exact enumeration, and what is still open after the last match (a tie the
regulation leaves to lots or a play-off).

IA-517: WHAT A MATCH DECIDES is held too. On each day the matches of the next match day are read one result at a time; what the engine
proved of the result each of them then had («with a win it is through», «with a defeat it is out») is checked against the same final
places, and so is every objective it said was in a team's own hands (``en_su_mano`` = ``de_si_mismo``) when the team went on to win every
match it had left. The closing criterion is the same: zero false.

IA-518: and THE ONE OTHER MATCH THAT DECIDES WITH A TEAM'S LAST ONE. Where the engine said that, with the result the team then had, a
second match settled its place («it needs a win and for A not to beat B»), the result that match had is looked up and what the engine
said it would give - in, or out - is checked against the final place; what it left to the regulation's criteria for level clubs
(``igualado``) is counted apart and held to the final points: the team did end level on points for that place. Zero false, again.

IA-525: and WHAT A TEAM'S LAST MATCH NEEDS OF EVERY OTHER (``con_los_demas``). With the result the team then had, how many of the rivals it
named did end behind it and how many above is counted on the final points: with enough behind it had to be in, with too many above out, and
between the two level on points for the place. Where each rival's last result was said to leave it is held to its final points as well.
Pure: the season in, the report out.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final

from fbi.competitions import scenarios as sc
from fbi.competitions.rules import Answer, Coded

VERSION: Final = "scenarios-replay-v1"


@dataclass(frozen=True, slots=True)
class Match:
    """A match of the closed season with its final result (None when it never got one) and its kick-off."""

    fixture: sc.Fixture
    kickoff_at: datetime


def cut(matches: Sequence[Match], at: datetime) -> list[sc.Fixture]:
    """The season at ``at``: the result of every match that had kicked off by then, every other one still to play."""
    out: list[sc.Fixture] = []
    for m in matches:
        f = m.fixture
        known = f.played and m.kickoff_at < at
        out.append(sc.Fixture(f.id, f.round, f.home, f.away, f.home_goals if known else None, f.away_goals if known else None))
    return out


def _truth(reading: Mapping[str, Any], final: Mapping[str, Sequence[tuple[int, int]]], *, closed: bool
           ) -> dict[tuple[str, int], tuple[int, str]]:
    out: dict[tuple[str, int], tuple[int, str]] = {}
    sets = [frozenset(row["team"] for row in t["teams"]) for t in reading["tables"]]
    for t, members in zip(reading["tables"], sets, strict=True):
        # the provider's table of these teams - unless two tables of the season have the same teams (an Apertura and a Clausura):
        # then which final table is which cannot be told by the teams, and the regulation applied to the results is the truth
        provider = None if sets.count(members) > 1 else next(
            ((label, {team: rank for rank, team in rows}) for label, rows in final.items() if {team for _, team in rows} == members),
            None)
        if t["phantom"] or (t["pending"] and (provider is None or not closed)):
            # matches never scheduled, a season still being played, or neither the provider's final table nor every result:
            # no truth to hold the claims to
            continue
        for row in t["teams"]:
            if provider is not None:
                out[(t["key"], row["team"])] = (provider[1][row["team"]], f"proveedor:{provider[0]}")
            elif row["puesto"] is not None:
                out[(t["key"], row["team"])] = (int(row["puesto"]), "reglamento")
    return out


def last_rounds(answer: Coded, matches: Sequence[Match], hint: Mapping[str, Sequence[sc.ProviderRow]]) -> set[date]:
    """IA-518: the days of a season that end right before a LAST MATCH - for each table of the season, each match that is the last one
    of one of its sides in it: where «the one other match that decides» can be said. Reading only those replays the last rounds of every
    group and every league of a season in a few readings instead of one a match day."""
    when = {m.fixture.id: m.kickoff_at for m in matches}
    days = sorted({m.kickoff_at.astimezone(UTC).date() for m in matches})
    out: set[date] = set()
    for spec in sc.tables_of(answer.rules, [m.fixture for m in matches], provider=hint)[0]:
        for team in spec.members:
            mine = [f for f in spec.fixtures if team in (f.home, f.away) and f.played and f.id in when]
            if not mine:
                continue
            day = max(when[f.id] for f in mine).astimezone(UTC).date()
            before = [d for d in days if d < day]
            if before:
                out.add(before[-1])
    return out


def replay(answer: Answer, matches: Sequence[Match], *, final: Mapping[str, Sequence[tuple[int, int]]] | None = None,
           groups: Mapping[str, Sequence[int]] | None = None, step: int = 1, only_last: bool = False) -> dict[str, Any]:
    """Replay a closed season (see the module). ``final``: the provider's last tables, label -> (rank, team); ``groups``: the
    provider's groups, label -> teams (a group phase), when they are not in ``final``. ``step``: read one match day in ``step``
    (and always the last one); 1 reads them all. ``only_last`` (IA-518): read only the days before a last match (``last_rounds``)."""
    if not isinstance(answer, Coded):
        return {"version": VERSION, "status": sc.NOT_CODED}
    hint = {label: [sc.ProviderRow(team, -1, -1) for team in teams] for label, teams in (groups or {}).items()}
    for label, rows in (final or {}).items():
        hint.setdefault(label, [sc.ProviderRow(team, -1, -1) for _, team in rows])
    wanted = last_rounds(answer, matches, hint) if only_last else None
    last = max(m.kickoff_at for m in matches) + timedelta(days=1)
    end = sc.evaluate(answer, cut(matches, last), at=last, provider=hint, include_closed=True)
    results = [m.kickoff_at for m in matches if m.fixture.played]
    # closed: no match without a result kicks off after the last result (a match awarded without a score mid-season is not one)
    closed = not any(not m.fixture.played and results and m.kickoff_at > max(results) for m in matches)
    truth = _truth(end, final or {}, closed=closed)
    days = sorted({m.kickoff_at.astimezone(UTC).date() for m in matches})
    claims = 0
    false: list[dict[str, Any]] = []
    first: dict[tuple[str, int, str, int], int] = {}
    state: dict[tuple[str, int, str, int], str] = {}
    flips = 0
    inexact = 0
    by_day: dict[date, list[Match]] = {}
    for m in matches:
        by_day.setdefault(m.kickoff_at.astimezone(UTC).date(), []).append(m)
    final_points = {(t["key"], int(row["team"])): int(row["puntos"]) for t in end["tables"] for row in t["teams"]}
    told = {"match_claims_checked": 0, "match_false_claims": 0, "hands_checked": 0, "hands_false": 0,
            "combos_checked": 0, "combos_false": 0, "combos_level": 0,
            "needs_checked": 0, "needs_false": 0, "needs_level": 0, "needs_rivals": 0, "needs_most": 0}
    played = {m.fixture.id: m.fixture for m in matches if m.fixture.played}
    told_false: list[dict[str, Any]] = []
    read = 0
    for i, d in enumerate(days):
        if step > 1 and i % step and i != len(days) - 1:
            continue
        if wanted is not None and d not in wanted and i != len(days) - 1:
            continue
        read += 1
        at = _end_of(d)
        coming = {m.fixture.id: m.fixture for m in (by_day[days[i + 1]] if i + 1 < len(days) else []) if m.fixture.played}
        reading = sc.evaluate(answer, cut(matches, at), at=at, provider=hint, focus=sorted(coming))
        for t in reading["tables"]:
            ok = not any(str(f).startswith("calendario_excede") for f in t["flags"])
            for fid, sides in t["matches"].items():
                f = coming[int(fid)]
                assert f.home_goals is not None and f.away_goals is not None
                for side, mine in sides.items():
                    seen = truth.get((t["key"], int(mine["team"])))
                    scored, conceded = (f.home_goals, f.away_goals) if side == "home" else (f.away_goals, f.home_goals)
                    word = "victoria" if scored > conceded else "empate" if scored == conceded else "derrota"
                    row = next(r for r in t["teams"] if r["team"] == mine["team"])
                    for o in mine["objetivos"]:
                        if seen is None or o["condicional"] or not ok:
                            continue
                        within, after = int(o["terminar_entre_los"]), o[word]["estado"]
                        if after != "abierto":
                            told["match_claims_checked"] += 1
                            if not (seen[0] <= within if after == "conseguido" else seen[0] > within):
                                told["match_false_claims"] += 1
                                told_false.append({"day": d.isoformat(), "table": t["key"], "match": int(fid), "team": int(mine["team"]),
                                                   "objetivo": o["objetivo"], "terminar_entre_los": within, "con": word, "estado": after,
                                                   "final": seen[0]})
                        both = (o.get("con_otro_partido") or {}).get(word)
                        other = played.get(int(both["fixture"])) if both is not None else None
                        if both is not None and other is not None:  # IA-518: the result the other match had, and what it was said to give
                            assert other.home_goals is not None and other.away_goals is not None
                            gave = both["si"]["home" if other.home_goals > other.away_goals else
                                              "draw" if other.home_goals == other.away_goals else "away"]
                            if gave == "igualado":  # held to the final points: level for the place, and the criteria decided
                                ends = [p for (key, u), p in final_points.items() if key == t["key"] and u != int(mine["team"])]
                                own = final_points[(t["key"], int(mine["team"]))]
                                holds = sum(p > own for p in ends) <= within - 1 and sum(p >= own for p in ends) >= within
                                told["combos_level"] += 1
                            else:
                                holds = seen[0] <= within if gave == "dentro" else seen[0] > within
                                told["combos_checked"] += 1
                            if not holds:
                                told["combos_false"] += 1
                                told_false.append({"day": d.isoformat(), "table": t["key"], "match": int(fid), "team": int(mine["team"]),
                                                   "objetivo": o["objetivo"], "terminar_entre_los": within, "con": word,
                                                   "otro_partido": int(both["fixture"]), "dio": gave, "final": seen[0]})
                        need = (o.get("con_los_demas") or {}).get(word)
                        if need is not None:  # IA-525: what its result needed of the others, against how each of them ended
                            verdict = _needs_held(need, final_points, str(t["key"]), int(mine["team"]), within, seen[0], played)
                            told["needs_level"] += verdict == "level"
                            told["needs_checked"] += verdict != "level"
                            told["needs_rivals"] += len(need["rivales"])
                            told["needs_most"] = max(told["needs_most"], len(need["rivales"]))
                            if verdict == "false":
                                told["needs_false"] += 1
                                told_false.append({"day": d.isoformat(), "table": t["key"], "match": int(fid), "team": int(mine["team"]),
                                                   "objetivo": o["objetivo"], "terminar_entre_los": within, "con": word, "necesitaba": need,
                                                   "final": seen[0]})
                        if o.get("en_su_mano") == "de_si_mismo" and final_points.get((t["key"], int(mine["team"]))) == row["puntos_maximos"]:
                            told["hands_checked"] += 1  # it won every match it had left: the place had to be its own
                            if seen[0] > within:
                                told["hands_false"] += 1
                                told_false.append({"day": d.isoformat(), "table": t["key"], "match": int(fid), "team": int(mine["team"]),
                                                   "objetivo": o["objetivo"], "terminar_entre_los": within, "en_su_mano": "de_si_mismo",
                                                   "final": seen[0]})
        for t in reading["tables"]:
            for row in t["teams"]:
                for o in row["objetivos"]:
                    key = (t["key"], int(row["team"]), str(o["objetivo"]), int(o["terminar_entre_los"]))
                    inexact += not o["exacto"]
                    before = state.get(key)
                    if before in ("conseguido", "descartado") and o["estado"] != before:
                        flips += 1
                    state[key] = o["estado"]
                    if o["estado"] == "abierto":
                        continue
                    seen = truth.get((t["key"], int(row["team"])))
                    if seen is None:
                        continue
                    claims += 1
                    holds = seen[0] <= key[3] if o["estado"] == "conseguido" else seen[0] > key[3]
                    if not holds:
                        false.append({"day": d.isoformat(), "table": t["key"], "team": key[1], "objetivo": key[2],
                                      "terminar_entre_los": key[3], "estado": o["estado"], "final": seen[0], "source": seen[1]})
                    first.setdefault(key, i)
    leads = sorted(len(days) - 1 - i for i in first.values())
    still_open = sum(1 for t in end["tables"] if not t["pending"] and not t["phantom"] for row in t["teams"] for o in row["objetivos"]
                     if o["estado"] == "abierto")
    return {"version": VERSION, "engine": sc.VERSION, "status": "ok", "league_id": answer.league_id, "season": answer.season,
            "days": len(days), "days_read": read, "step": step, "only_last": only_last, "season_closed": closed,
            "tables": sorted({k[0] for k in truth}), "teams": len({k[1] for k in truth}),
            "sources": sorted({v[1] for v in truth.values()}), "claims_checked": claims, "false_claims": len(false),
            "examples": false[:10], **told, "match_examples": told_false[:10], "objectives_decided": len(first),
            "days_before_end_median": leads[len(leads) // 2] if leads else None, "flips": flips, "inexact_rows": inexact,
            "open_after_last_match": still_open, "skipped": [s["reason"] for s in end["skipped"]]}


def _needs_held(need: Mapping[str, Any], points: Mapping[tuple[str, int], int], key: str, team: int, within: int, place: int,
                played: Mapping[int, sc.Fixture]) -> str:
    """IA-525: what ``con_los_demas`` said of a team's last result, held to the final points of the table: ``ok``, ``level`` (clubs
    level on points for the place: the regulation's criteria decided, and the points say so) or ``false``."""
    mine = points.get((key, team))
    ends = {int(r["team"]): points.get((key, int(r["team"]))) for r in need["rivales"]}
    if mine != int(need["puntos"]) or any(p is None for p in ends.values()):
        return "false"
    for r in need["rivales"]:
        match, by = r.get("partido"), r.get("si")
        f = None if match is None else played.get(int(match["fixture"]))
        if f is None or by is None or f.home_goals is None or f.away_goals is None:
            continue
        scored, conceded = (f.home_goals, f.away_goals) if f.home == int(r["team"]) else (f.away_goals, f.home_goals)
        said = by["victoria" if scored > conceded else "empate" if scored == conceded else "derrota"]
        end = ends[int(r["team"])]
        assert end is not None
        if said != ("detras" if end < mine else "igualado" if end == mine else "por_encima"):
            return "false"
    behind = sum(1 for p in ends.values() if p is not None and p < mine)
    above = sum(1 for p in ends.values() if p is not None and p > mine)
    if behind >= int(need["detras"]):
        return "ok" if place <= within and need["seguro"] else "false"
    if len(ends) - above < int(need["sin_pasarlo"]):
        return "ok" if place > within else "false"
    others = [p for (k, u), p in points.items() if k == key and u != team]
    level = sum(p > mine for p in others) <= within - 1 and sum(p >= mine for p in others) >= within
    return "level" if level else "false"


def _end_of(d: date) -> datetime:
    return datetime.combine(d + timedelta(days=1), time(0), tzinfo=UTC)
