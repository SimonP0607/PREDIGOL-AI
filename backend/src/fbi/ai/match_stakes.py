"""What a match decides for each of its sides, PROVED (IA-517, ``match-stakes-v1``; the owner's second axis, 22-dic-2026, 5.1 «Motor de
escenarios matemáticos»: «¿Qué sucede si gana el local? ¿Qué ocurre si empatan? ¿Qué cambia si gana el visitante?» … «Quiero que
Intelligence haga las matemáticas internamente y después traduzca esas conclusiones a lenguaje futbolístico comprensible» … «Este tipo de
explicación solo podrá publicarse si las posiciones, puntos, desempates y resultados necesarios están realmente comprobados»).

WHY
---
The chronicle said what a result would do «con los demás equipos en sus puntos de hoy» (IA-354) and, of the places of a competition's
next phase alone, who was through and what a side's LAST match had to give it (IA-376, IA-389: the provider's table, every match left
counted as a win for everybody). The engine of the first axis (``fbi.competitions.scenarios``) proves more, for every objective a
regulation gives and at any point of the season: what is decided, what each result of THIS match decides whatever the others do, and
whether an objective is in a side's own hands. It ran in shadow: on 23-dic-2026 its newest readings held 46 such claims for the week's
matches (the last round of the QSL Cup's first stage: «Al-Gharafa needs a win», «a draw is enough for Al-Duhail») and no reader was told
one.

WHAT
----
The packet's ``match_stakes`` block: for each side, its objectives in the table of the match's own phase, each with what is proved now and
after a win, a draw and a defeat. A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``): no model is given it; the story keeps what is
worth telling as facts only the code tells (``fbi.api.services.story.stakes_facts``) and the code writes the sentences
(``fbi.narrative.job.stakes_told``).

NOTHING IS TOLD THAT IS NOT PROVED FROM THE SEASON AS IT STANDS
--------------------------------------------------------------
* The claims are the engine's certificates: points only, ties against the claim, so no tie-breaker is needed for one to hold.
* A reading is taken only when it was made from exactly the season the packet sees: the rules, every match with the result known, the
  provider's points and the sanctions (``scenario_store.proofs`` = the reading's ``certified_from``). A result recorded after the reading,
  a match added to the calendar, a sanction: the reading is not used, and nothing is said until the next one (every hour).
* Never of an objective the regulation makes depend on something outside the table (``condicional``), of a table whose calendar holds
  more matches than its phase allows, nor - in this version - of a table that adds up several phases (an annual table, a «reclasificación»).
* A CALENDAR THAT MAY NOT BE WHOLE PROVES NOTHING. Where the regulation says how many matches each club plays, the engine counts the ones
  missing from the calendar as matches anybody can win (``calendar: fixed``). Where it does not (7 of the 135 coded phases with places on
  23-dic-2026: four English leagues, two Scottish ones, the QSL Cup with its rest rounds), the calendar is trusted as the provider lists
  it, and on 11-dic-2026 the provider held 22 of the 33 rounds of a league: «already relegated» would have been false. Those are told only
  when a person read the organiser's own schedule (``WHOLE_BY_SCHEDULE``: ``calendar: schedule``) or when the packet's own check says the
  stage is whole (IA-347: as many rounds as the season before; ``calendar: listed``, held by ``fbi.api.services.story.stakes_facts``).

Pure: a reading's rows in, the block and what is told of it out. The database side is ``fbi.ai.match_stakes_store``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

VERSION: Final = "match-stakes-v1"
BASIS: Final = "proved_from_the_whole_calendar"
STATES: Final = ("conseguido", "descartado", "abierto")
WHOLE_BY_SCHEDULE: Final[dict[tuple[int, int, str], str]] = {
    (677, 2026, "cup.first_stage"): "QSL Cup 2026/27: the league's official schedule (bulletin no. 25 of 08-09-2026, updated on 03-12-2026) "
                                    "has the 36 matches of the first stage the provider lists; one club rests in each round",
}
"""(league, season, table) whose regulation does not say how many matches each club plays and whose calendar a person read whole in the
organiser's own schedule, with where. Any other table without that number is told only when the packet's own check says its stage is
whole (module)."""
RESULTS: Final = (("win", "victoria"), ("draw", "empate"), ("loss", "derrota"))
"""A result of the match for a side, and the engine's word for it."""
FAVOURABLE: Final = "lograr"

def aims_of(match_side: Mapping[str, Any], team_row: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One side's objectives in a table, as the block keeps them: the engine's objective (``kind``, ``sense``, ``within``: finish within
    the first so many places), what is proved now and after each result of this match, whether it is in the side's own hands, and the
    points that would put it beyond anybody's reach. Only objectives the regulation does not make depend on something outside the table;
    one for each line of the table - where a zone to reach ends on the place before a zone to avoid begins (the next phase's places and
    the eliminated ones), the one to reach. Pure."""
    now = {(str(o["objetivo"]), int(o["terminar_entre_los"])): o for o in team_row.get("objetivos", [])}
    out: dict[int, dict[str, Any]] = {}
    for row in match_side.get("objetivos", []):
        whole = now.get((str(row["objetivo"]), int(row["terminar_entre_los"])))
        if whole is None or row.get("condicional") or whole.get("condicional"):
            continue
        state = str(whole.get("estado"))
        states = {word: _after(row.get(theirs)) for word, theirs in RESULTS}
        if state not in STATES or any(s is None for s in states.values()):
            continue
        if state != "abierto" and not (whole.get("decidido") or {}).get("demostrado"):
            continue  # decided on the points and not proved (the simulation contradicts it, the calendar is wrong): nothing is said of it
        within, sense = int(row["terminar_entre_los"]), str(whole.get("sentido"))
        needs = whole.get("necesita") or {}
        secure, have = needs.get("puntos_que_lo_aseguran"), needs.get("puntos_actuales")
        aim = {"kind": str(whole.get("zona")), "sense": sense, "within": within, "target": whole.get("destino"),
               "now": state, **states, "hands": row.get("en_su_mano"),
               "points": None if secure is None or have is None else max(0, int(secure) - int(have)), "or_out": False}
        kept = out.get(within)
        if kept is None:
            out[within] = aim
        elif sense == FAVOURABLE and kept["sense"] != FAVOURABLE:
            out[within] = {**aim, "or_out": kept["kind"] == "eliminated"}
        elif kept["sense"] == FAVOURABLE and sense != FAVOURABLE:
            kept["or_out"] = kept["or_out"] or aim["kind"] == "eliminated"
    return [out[k] for k in sorted(out)]


def _after(result: Any) -> str | None:
    """What a result of the match proves of an objective: the engine's state, read as open when its own simulation contradicts it (a
    place proved in every season played out has probability 1, one proved lost 0: ``scenarios.read_table`` withdraws the same way)."""
    if not isinstance(result, Mapping) or str(result.get("estado")) not in STATES:
        return None
    state, share = str(result["estado"]), result.get("probabilidad")
    if share is not None and ((state == "conseguido" and float(share) < 1.0) or (state == "descartado" and float(share) > 0.0)):
        return "abierto"
    return state


def side_of(match_side: Mapping[str, Any], team_row: Mapping[str, Any]) -> dict[str, Any] | None:
    """One side of the block: its matches left in the table, every kind of zone the table has (``?`` after one the regulation makes
    conditional: what a place gives can depend on it) and its objectives (``aims_of``). None when it has none to tell. Pure."""
    aims = aims_of(match_side, team_row)
    if not aims:
        return None
    zones = sorted({f"{o['zona']}{'?' if o.get('condicional') else ''}" for o in team_row.get("objetivos", [])})
    return {"team": int(team_row["team"]), "place": team_row.get("puesto"), "left": int(team_row.get("partidos_restantes") or 0),
            "zones": zones, "aims": aims}


def from_table(key: str, kind: str, flags: Sequence[str], pending: int, differences: Sequence[Any], match: Mapping[str, Any] | None,
               teams: Sequence[Mapping[str, Any]] | None, home: int, away: int, *, per_team: int | None = None,
               by_schedule: bool = False) -> dict[str, Any] | None:
    """The block's part of one table of a reading, or None when nothing of it can be told: not the table of a single phase, a calendar
    with more matches than the phase allows, the match not read one result at a time, or no side with an objective. ``calendar`` says
    what its calendar rests on (module): ``fixed`` (``per_team``: the regulation's number of matches a club), ``schedule`` (a person
    read it whole: ``by_schedule``) or ``listed``. Pure."""
    if kind != "phase" or match is None or any(str(f).startswith("calendario_excede") for f in flags):
        return None
    rows = {int(r["team"]): r for r in teams or []}
    sides: dict[str, Any] = {}
    for side, team in (("home", home), ("away", away)):
        mine = match.get(side)
        if mine is None or int(mine.get("team", -1)) != team or team not in rows:
            continue
        told = side_of(mine, rows[team])
        if told is not None:
            if differences:  # the provider's points differ: the points that would be enough are counted on ours alone, so not said
                told["aims"] = [{**a, "points": None} for a in told["aims"]]
            sides[side] = told
    if not sides:
        return None
    calendar = "fixed" if per_team is not None else "schedule" if by_schedule else "listed"
    return {"table": key, "pending": int(pending), "calendar": calendar, **sides}


# ── what is worth telling ───────────────────────────────────────────────────────────────────────────────────────────────

RUN_IN: Final = 3
"""The matches a side has left, at most, for the points that are enough or whose hands its place is in to be told: before the run-in every
side «depends on itself» for nearly everything, and saying so says nothing."""
MAX_CLAIMS: Final = 3
TARGETS: Final[dict[str, str]] = {
    "final": "final", "semifinales": "semi_finals", "semi-finals": "semi_finals", "semifinals": "semi_finals",
    "cuartos de final": "quarter_finals", "quarter-finals": "quarter_finals", "quarterfinals": "quarter_finals",
    "octavos de final": "round_of_16", "round of 16": "round_of_16",
    "cuadrangulares semifinales": "semi_final_groups", "cuadrangulares": "semi_final_groups",
}
"""The phase a zone of a regulation leads to (``Zone.target``, free text) when it is exactly one of these: named in the sentence. Any other
is «the next phase of the competition»."""


def worded(side: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """The objectives of a side this version has words for, tightest first, each with the key of its words (``fbi.narrative.job``):

    * ``champion``; ``promotion`` (``promotion_direct`` where the table also has play-off places or a promotion place that depends on
      something else: going up otherwise is still possible); ``relegation`` (``relegation_direct`` the same way: a play-off to stay up, a
      relegation place that depends on something else);
    * the places of the competition's own next phase, where the table has ONE line for them (``next``) or two, the first to the next phase
      and the second to a play-off for it (``direct`` and ``playoff``: a UEFA league phase, the Liga MX, the MLS).

    Everything else - places abroad, play-off places on their own, three kinds of next phase in a league that splits, anything of those
    kinds in a table with a conditional zone of the same kind - has no words yet and is not told. Pure."""
    aims = list(side.get("aims", []))
    zones = {str(z) for z in side.get("zones", [])}
    stage = [a for a in aims if a["sense"] == FAVOURABLE and a["kind"] in ("next_phase", "playoff_place")]
    unclear = bool(zones & {"next_phase?", "playoff_place?"})
    out: list[tuple[str, Mapping[str, Any]]] = []
    for a in aims:
        kind, key = a["kind"], None
        if a["sense"] == FAVOURABLE:
            if kind == "champion":
                key = "champion"
            elif kind == "promotion":
                key = "promotion_direct" if zones & {"playoff_place", "playoff_place?", "promotion?"} else "promotion"
            elif kind in ("next_phase", "playoff_place") and not unclear:
                if len(stage) == 1 and kind == "next_phase":
                    key = "next"
                elif [x["kind"] for x in stage] == ["next_phase", "playoff_place"]:
                    key = "direct" if kind == "next_phase" else "playoff"
        elif kind == "relegation":
            key = "relegation_direct" if zones & {"relegation_playoff", "relegation_playoff?", "relegation?"} else "relegation"
        if key is not None:
            out.append((key, a))
    return out


def _claim(kind: str, key: str, aim: Mapping[str, Any], side: Mapping[str, Any], others: int, **more: Any) -> dict[str, Any]:
    return {"type": kind, "words": key, "within": int(aim["within"]), "out": bool(aim.get("or_out")),
            "target": TARGETS.get(str(aim.get("target") or "").strip().lower()), "left": int(side.get("left") or 0),
            "others": max(0, others), **more}


def claims(side: Mapping[str, Any], pending: int) -> list[dict[str, Any]]:
    """What is told of one side of the block, in the order it is told, ``MAX_CLAIMS`` at most (``pending``: the matches left in the table,
    this one counted). Each is a proof of the engine, never a likelihood:

    * ``lost``: it is already relegated, or out - and then nothing else is told of it -, or it can no longer reach the next phase;
    * ``got``: the tightest objective it has already reached (the title: nothing else);
    * ``enough``: the tightest objective a result of this match reaches whatever the others do - ``draw`` when a draw is enough, else
      ``win`` - and, before it, a looser one a draw already reaches when the tighter needs the win;
    * ``fail``: what a result of this match loses for good - relegation first, else the loosest objective: ``loss``, or ``draw`` when
      anything but a win loses it;
    * in the run-in (``RUN_IN`` matches left at most), of its tightest objective still open that no result of this match reaches - or,
      when it has none, of staying up: ``points``, the points that reach it whatever the others do, else ``hands`` - ``self`` when
      winning every match left reaches it, ``others`` when even that needs somebody else to drop points. With one match left only
      ``others`` is told: what a win reaches is ``enough``.

    Pure."""
    told = worded(side)
    left, others = int(side.get("left") or 0), int(pending) - 1
    for key, a in reversed(told):
        if a["now"] == "descartado" and (key.startswith("relegation") or a.get("or_out")):
            return [_claim("lost", key, a, side, others)]
    out: list[dict[str, Any]] = []
    stage = next(((k, a) for k, a in reversed(told) if k in ("next", "playoff")), None)
    if stage is not None and stage[1]["now"] == "descartado":
        out.append(_claim("lost", stage[0], stage[1], side, others))
    got = [(k, a) for k, a in told if a["now"] == "conseguido" and a["sense"] == FAVOURABLE]
    if got:
        out.append(_claim("got", got[0][0], got[0][1], side, others))
        if got[0][0] == "champion":
            return out
    live = [(k, a) for k, a in told if a["now"] == "abierto"]
    enough = [(res, k, a) for k, a in live
              if (res := "draw" if a["draw"] == "conseguido" else "win" if a["win"] == "conseguido" else None) is not None]
    if enough:
        first = enough[0]
        looser = next((e for e in enough[1:] if e[0] == "draw"), None) if first[0] == "win" else None
        out.extend(_claim("enough", k, a, side, others, result=res) for res, k, a in ((looser, first) if looser else (first,)))
    fail = [(res, k, a) for k, a in live
            if (res := "draw" if a["draw"] == "descartado" else "loss" if a["loss"] == "descartado" else None) is not None]
    if fail:
        res, k, a = next((f for f in fail if f[1].startswith("relegation")), fail[-1])
        out.append(_claim("fail", k, a, side, others, result=res))
    if 1 <= left <= RUN_IN:
        reached = {id(a) for _res, _k, a in enough}
        aim = next(((k, a) for k, a in live if a["sense"] == FAVOURABLE and id(a) not in reached), None) or \
            next(((k, a) for k, a in live if a["sense"] != FAVOURABLE and id(a) not in reached), None)
        if aim is not None:
            key, a = aim
            if left > 1 and a.get("points") and int(a["points"]) <= 3 * left:
                out.append(_claim("points", key, a, side, others, points=int(a["points"])))
            elif a.get("hands") == "de_otros":
                out.append(_claim("hands", key, a, side, others, hands="others"))
            elif left > 1 and a.get("hands") == "de_si_mismo" and a["sense"] == FAVOURABLE:
                out.append(_claim("hands", key, a, side, others, hands="self"))
    return out[:MAX_CLAIMS]


__all__ = ["BASIS", "MAX_CLAIMS", "RESULTS", "RUN_IN", "TARGETS", "VERSION", "WHOLE_BY_SCHEDULE", "aims_of", "claims", "from_table", "side_of",
           "worded"]
