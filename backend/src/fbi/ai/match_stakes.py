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

IA-518 - THE ONE OTHER MATCH, THE PLACE AND THE LEAGUES THAT SPLIT
------------------------------------------------------------------
* The owner's «necesitan combinar su resultado con lo que ocurra en el otro partido del grupo»: in a side's LAST match of its table, each
  objective carries, for each of its results, the one other match that then settles it whatever the rest give (``combo``, from the
  engine's ``with_one_other_match``), and one claim of it is told by that match's sides («it needs a win and for A not to beat B»). A
  result of that match that would leave the side level on points for the place is said and left to the regulation's criteria.
* Each side carries its place in the table as the engine ranks it and the matches it has played: the chronicle's table of a side the
  provider gives no table of (``fbi.api.services.story.rank_facts``, ``last_facts``).
* A table that SPLITS - its lower half goes on to a next phase too - is told by its upper group alone, and only where its rulebook
  names it as the one that plays for the title (``splits``, ``TARGETS``): never «the next phase of the competition».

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
               "points": None if secure is None or have is None else max(0, int(secure) - int(have)), "or_out": False,
               "combo": _combo(row.get("con_otro_partido"))}
        kept = out.get(within)
        if kept is None:
            out[within] = aim
        elif sense == FAVOURABLE and kept["sense"] != FAVOURABLE:
            out[within] = {**aim, "or_out": kept["kind"] == "eliminated"}
        elif kept["sense"] == FAVOURABLE and sense != FAVOURABLE:
            kept["or_out"] = kept["or_out"] or aim["kind"] == "eliminated"
    return [out[k] for k in sorted(out)]


FATES: Final = ("dentro", "fuera", "igualado")
OTHER: Final = ("home", "draw", "away")
"""The results of another match, in the order they are told: its home side wins, a draw, its away side wins."""


def _combo(theirs: Any) -> dict[str, dict[str, Any] | None] | None:
    """IA-518: for each result of the side's LAST match of the table (``win``, ``draw``, ``loss``), the one other match that then settles
    the objective - its ``fixture`` and sides - and what each of its results gives (``if``: one of ``FATES`` for each of ``OTHER``), as
    the engine found them (``scenarios.with_one_other_match``); None for a result with no such match. None altogether when the reading
    has none, or what it has is not whole."""
    if not isinstance(theirs, Mapping):
        return None
    out: dict[str, dict[str, Any] | None] = {}
    for word, name in RESULTS:
        row = theirs.get(name)
        if row is None:
            out[word] = None
            continue
        gives = row.get("si") if isinstance(row, Mapping) else None
        if not isinstance(gives, Mapping) or any(gives.get(k) not in FATES for k in OTHER) or \
                any(not isinstance(row.get(k), int) for k in ("fixture", "home", "away")):
            return None
        out[word] = {"fixture": int(row["fixture"]), "home": int(row["home"]), "away": int(row["away"]),
                     "if": {k: str(gives[k]) for k in OTHER}}
    return out if any(v is not None for v in out.values()) else None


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
    """One side of the block: its place in the table by the regulation's criteria (``place_shared``: level with another club after
    every criterion, their order not decided) and the matches of it it has played (IA-518) and has left, every kind of zone the table
    has (``?`` after one the regulation makes conditional: what a place gives can depend on it) and its objectives (``aims_of``). None
    when it has neither an objective to tell nor a place. Pure."""
    aims = aims_of(match_side, team_row)
    if not aims and team_row.get("puesto") is None:
        return None
    zones = sorted({f"{o['zona']}{'?' if o.get('condicional') else ''}" for o in team_row.get("objetivos", [])})
    return {"team": int(team_row["team"]), "place": team_row.get("puesto"), "place_shared": bool(team_row.get("puesto_compartido")),
            "played": team_row.get("jugados"), "left": int(team_row.get("partidos_restantes") or 0), "zones": zones, "aims": aims}


def from_table(key: str, kind: str, flags: Sequence[str], pending: int, differences: Sequence[Any], match: Mapping[str, Any] | None,
               teams: Sequence[Mapping[str, Any]] | None, home: int, away: int, *, per_team: int | None = None,
               by_schedule: bool = False, group: str | None = None, zones: Sequence[Mapping[str, Any]] | None = None
               ) -> dict[str, Any] | None:
    """The block's part of one table of a reading, or None when nothing of it can be told: not the table of a single phase, a calendar
    with more matches than the phase allows, the match not read one result at a time, or no side with an objective or a place.
    ``calendar`` says what its calendar rests on (module): ``fixed`` (``per_team``: the regulation's number of matches a club),
    ``schedule`` (a person read it whole: ``by_schedule``) or ``listed``. ``group``: the table's label when it is one group of its
    phase. ``zones``: every line of the table (the reading's ``zones``), which says whether it SPLITS (``splits``). Pure."""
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
            told["split"] = splits(zones)
            sides[side] = told
    if not sides:
        return None
    calendar = "fixed" if per_team is not None else "schedule" if by_schedule else "listed"
    return {"table": key, "group": group, "pending": int(pending), "calendar": calendar, **sides}


def splits(zones: Sequence[Mapping[str, Any]] | None) -> bool:
    """IA-518: whether a table SPLITS - more than one of its lines leads to a next phase (Austria's Grunddurchgang: the first six to
    the Meistergruppe, the other six to the Qualifikationsgruppe). The engine keeps one objective of it, the upper line: the lower one
    is a place nobody can miss. So «the next phase of the competition» would be told of the upper half alone, and «it can no longer
    reach the next phase» of a club that plays it in the other group. Pure."""
    return sum(1 for z in zones or [] if z.get("zona") == "next_phase" and not z.get("condicional")) > 1


def other_teams(part: Mapping[str, Any]) -> list[int]:
    """IA-518: the sides of every other match a block names (``aims[].combo``): the clubs whose names it needs. Pure."""
    found: set[int] = set()
    for side in ("home", "away"):
        for aim in (part.get(side) or {}).get("aims", []):
            for row in (aim.get("combo") or {}).values():
                if row is not None:
                    found |= {int(row["home"]), int(row["away"])}
    return sorted(found)


# ── what is worth telling ───────────────────────────────────────────────────────────────────────────────────────────────

RUN_IN: Final = 3
"""The matches a side has left, at most, for the points that are enough or whose hands its place is in to be told: before the run-in every
side «depends on itself» for nearly everything, and saying so says nothing."""
MAX_CLAIMS: Final = 3
TITLE_GROUP: Final = "title_group"
TARGETS: Final[dict[str, str]] = {
    "final": "final", "semifinales": "semi_finals", "semi-finals": "semi_finals", "semifinals": "semi_finals",
    "cuartos de final": "quarter_finals", "quarter-finals": "quarter_finals", "quarterfinals": "quarter_finals",
    "octavos de final": "round_of_16", "round of 16": "round_of_16", "fase ii - octavos de final": "round_of_16",
    "round of 32": "round_of_32",
    "cuadrangulares semifinales": "semi_final_groups", "cuadrangulares": "semi_final_groups",
    # IA-518: the upper group of a league that splits, where it is the one that plays for the title - each as its rulebook writes it
    "mesterskabsspil": TITLE_GROUP, "meistergruppe": TITLE_GROUP, "skupina o titul": TITLE_GROUP, "upper play-off": TITLE_GROUP,
    "nadstavbová skupina o titul": TITLE_GROUP, "group a (plej of)": TITLE_GROUP, "group a (places 1-6)": TITLE_GROUP,
    "top six (places 1 to 6 at the end of the season)": TITLE_GROUP, "championship group (places 1-6 at the end)": TITLE_GROUP,
    "championship group (final places 1-4)": TITLE_GROUP, "final stage, first group (title, places 1-6)": TITLE_GROUP,
}
"""The phase a zone of a regulation leads to (``Zone.target``, free text) when it is exactly one of these: named in the sentence. Any other
is «the next phase of the competition» - except in a table that splits (``splits``), where only a group named here is told."""


def worded(side: Mapping[str, Any]) -> list[tuple[str, Mapping[str, Any]]]:
    """The objectives of a side this version has words for, tightest first, each with the key of its words (``fbi.narrative.job``):

    * ``champion``; ``promotion`` (``promotion_direct`` where the table also has play-off places or a promotion place that depends on
      something else: going up otherwise is still possible); ``relegation`` (``relegation_direct`` the same way: a play-off to stay up, a
      relegation place that depends on something else);
    * the places of the competition's own next phase, where the table has ONE line for them (``next``) or two, the first to the next phase
      and the second to a play-off for it (``direct`` and ``playoff``: a UEFA league phase, the Liga MX, the MLS).

    IA-518: in a table that SPLITS (``side["split"]``: its lower half goes on to a next phase too) the only line told is the first one,
    and only when its rulebook names it as the group that plays for the title (``TARGETS``): «se clasifica para el grupo por el título».

    Everything else - places abroad, play-off places on their own, the other groups of a league that splits, anything of those kinds in
    a table with a conditional zone of the same kind - has no words yet and is not told. Pure."""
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
            elif side.get("split"):
                if kind == "next_phase" and not unclear and a is stage[0] and target_of(a) == TITLE_GROUP:
                    key = "next"
            elif kind in ("next_phase", "playoff_place") and not unclear:
                if target_of(a) == TITLE_GROUP:
                    key = None  # a group for the title in a table that does not split as the rulebook says: not told
                elif len(stage) == 1 and kind == "next_phase":
                    key = "next"
                elif [x["kind"] for x in stage] == ["next_phase", "playoff_place"]:
                    key = "direct" if kind == "next_phase" else "playoff"
        elif kind == "relegation":
            key = "relegation_direct" if zones & {"relegation_playoff", "relegation_playoff?", "relegation?"} else "relegation"
        if key is not None:
            out.append((key, a))
    return out


def target_of(aim: Mapping[str, Any]) -> str | None:
    """The phase an objective's line leads to, when its rulebook writes it exactly as one of ``TARGETS``."""
    return TARGETS.get(str(aim.get("target") or "").strip().lower())


def _claim(kind: str, key: str, aim: Mapping[str, Any], side: Mapping[str, Any], others: int, **more: Any) -> dict[str, Any]:
    return {"type": kind, "words": key, "within": int(aim["within"]), "out": bool(aim.get("or_out")),
            "target": target_of(aim), "left": int(side.get("left") or 0), "others": max(0, others), **more}


def combo_of(aim: Mapping[str, Any]) -> dict[str, Any] | None:
    """IA-518: what is told of an objective from the side's last match and the ONE other that decides with it (``aim["combo"]``), or
    None. Of one result of the side's, the first of these that is still open:

    * ``win``: its win reaches the objective with SOME results of that other match (``when``, in ``OTHER``'s order), whatever the rest
      give. ``needs_win``: and no draw nor defeat reaches it, whatever anybody does;
    * ``draw``: a win reaches it on its own, and a draw with some results of that other match;
    * ``loss``: a draw reaches it on its own, and even a defeat with some results of that other match.

    ``level``: the results of that other match that leave the side level on points for the place (the regulation's criteria would
    decide); ``match``: its sides, home first. None when the result reaches it with none of them. Pure."""
    grid = aim.get("combo")
    if not isinstance(grid, Mapping):
        return None

    def part(result: str, needs_win: bool = False) -> dict[str, Any] | None:
        row = grid.get(result)
        if not isinstance(row, Mapping):
            return None
        when = [k for k in OTHER if row["if"].get(k) == "dentro"]
        if not 0 < len(when) < len(OTHER):
            return None
        return {"result": result, "when": when, "level": [k for k in OTHER if row["if"].get(k) == "igualado"], "needs_win": needs_win,
                "match": [int(row["home"]), int(row["away"])], "fixture": int(row["fixture"])}

    if aim["win"] == "abierto":
        return part("win", aim["draw"] == "descartado" and aim["loss"] == "descartado")
    if aim["win"] == "conseguido" and aim["draw"] == "abierto":
        return part("draw")
    if aim["draw"] == "conseguido" and aim["loss"] == "abierto":
        return part("loss")
    return None


def claims(side: Mapping[str, Any], pending: int, *, with_other: bool = True) -> list[dict[str, Any]]:
    """What is told of one side of the block, in the order it is told, ``MAX_CLAIMS`` at most (``pending``: the matches left in the table,
    this one counted; ``with_other`` False: without the one other match that decides with this one, as when its sides cannot be named).
    Each is a proof of the engine, never a likelihood:

    * ``lost``: it is already relegated, or out - and then nothing else is told of it -, or it can no longer reach the next phase;
    * ``got``: the tightest objective it has already reached (the title: nothing else);
    * ``enough``: the tightest objective a result of this match reaches whatever the others do - ``draw`` when a draw is enough, else
      ``win`` - and, before it, a looser one a draw already reaches when the tighter needs the win;
    * ``fail``: what a result of this match loses for good - relegation first, else the loosest objective: ``loss``, or ``draw`` when
      anything but a win loses it;
    * in the run-in (``RUN_IN`` matches left at most), of its tightest objective still open that no result of this match reaches - or,
      when it has none, of staying up: ``points``, the points that reach it whatever the others do, else ``hands`` - ``self`` when
      winning every match left reaches it, ``others`` when even that needs somebody else to drop points. With one match left only
      ``others`` is told: what a win reaches is ``enough``;
    * ``combo`` (IA-518), in the side's last match of the table, when ONE other match decides with it: which results of that match its
      win (or its draw, or even its defeat) needs (``combo_of``) - told instead of «it needs other results», and instead of «it needs a
      win» when nothing else does.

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
    both = next(((k, a, c) for k, a in sorted(live, key=lambda x: x[1]["sense"] != FAVOURABLE) if (c := combo_of(a)) is not None),
                None) if with_other else None
    if both is not None:  # IA-518: with the one other match that decides with this one
        out.append(_claim("combo", both[0], both[1], side, others, **both[2]))
    fail = [(res, k, a) for k, a in live
            if (res := "draw" if a["draw"] == "descartado" else "loss" if a["loss"] == "descartado" else None) is not None]
    if fail:
        res, k, a = next((f for f in fail if f[1].startswith("relegation")), fail[-1])
        if not (both is not None and both[1] is a and both[2]["needs_win"]):  # «it needs a win and …» already says it
            out.append(_claim("fail", k, a, side, others, result=res))
    if 1 <= left <= RUN_IN:
        reached = {id(a) for _res, _k, a in enough}
        aim = next(((k, a) for k, a in live if a["sense"] == FAVOURABLE and id(a) not in reached), None) or \
            next(((k, a) for k, a in live if a["sense"] != FAVOURABLE and id(a) not in reached), None)
        if aim is not None and both is not None and aim[1] is both[1]:
            aim = None  # which results it needs is told: «it needs other results» says less
        if aim is not None:
            key, a = aim
            if left > 1 and a.get("points") and int(a["points"]) <= 3 * left:
                out.append(_claim("points", key, a, side, others, points=int(a["points"])))
            elif a.get("hands") == "de_otros":
                out.append(_claim("hands", key, a, side, others, hands="others"))
            elif left > 1 and a.get("hands") == "de_si_mismo" and a["sense"] == FAVOURABLE:
                out.append(_claim("hands", key, a, side, others, hands="self"))
    return out[:MAX_CLAIMS]


__all__ = ["BASIS", "FATES", "MAX_CLAIMS", "OTHER", "RESULTS", "RUN_IN", "TARGETS", "TITLE_GROUP", "VERSION", "WHOLE_BY_SCHEDULE", "aims_of",
           "claims", "combo_of", "from_table", "other_teams", "side_of", "splits", "worded"]
