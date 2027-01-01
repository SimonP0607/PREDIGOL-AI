"""What the account of a match says that the one before did not, in whole sentences (IA-718). Pure.

The account comes at two moments, and the provider reads a match again the next day: «Al-Ittihad 2-2 Al Taawon» had 1.47 goals in the chances of one side an hour after the end and 1.37
the next day. ``account.changes`` keeps what moved as the path of each fact with what it was and what it is (``stats.xg.home``), and nobody reads that. Here the two sides of a figure
are told together, as the page has them, home first.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Final

from fbi.api.services.aftermath.say import CHANCES, Pair, thing
from fbi.picks.ideas.words import num, sentence

BEFORE: Final[Pair] = ("en la cuenta anterior", "in the account before")
STATS: Final[Mapping[str, Pair]] = {
    "shots": ("Tiros", "Shots"), "on_target": ("Tiros al arco", "Shots on target"), "off_target": ("Tiros fuera", "Shots off target"), "blocked": ("Tiros bloqueados", "Blocked shots"),
    "in_box": ("Tiros dentro del área", "Shots inside the box"), "xg": ("Goles que daban las ocasiones", "Goals the chances were worth"),
    "possession": ("Posesión", "Possession"), "corners": ("Córners", "Corners"), "fouls": ("Faltas", "Fouls"), "offsides": ("Fueras de lugar", "Offsides"),
    "yellow": ("Amarillas", "Yellow cards"), "red": ("Rojas", "Red cards"), "saves": ("Atajadas", "Saves")}
EVENTS: Final[Mapping[str, Pair]] = {
    "goal": ("Goles con su minuto, sin penaltis ni autogoles", "Goals with their minute, apart from penalties and own goals"), "penalty_goal": ("Goles de penalti", "Penalty goals"),
    "own_goal": ("Autogoles", "Own goals"), "penalty_missed": ("Penaltis fallados", "Missed penalties"), "red": ("Rojas directas con su minuto", "Straight red cards with their minute"),
    "second_yellow": ("Expulsiones por doble amarilla", "Second yellow cards"), "sub": ("Cambios de jugadores", "Substitutions"),
    "var_goal_cancelled": ("Goles anulados por el VAR", "Goals ruled out by VAR"), "var_goal_confirmed": ("Goles confirmados por el VAR", "Goals confirmed by VAR"),
    "var_penalty_awarded": ("Penaltis dados por el VAR", "Penalties given by VAR"), "var_penalty_cancelled": ("Penaltis quitados por el VAR", "Penalties taken back by VAR"),
    "var_card_upgraded": ("Tarjetas subidas por el VAR", "Cards raised by VAR"), "var_card_cancelled": ("Tarjetas quitadas por el VAR", "Cards taken back by VAR")}
"""By the kind of the event, as the account keeps it (``happened.TOLD``)."""
DECIDED: Final[Mapping[str, Pair]] = {"regulation": ("en los 90 minutos", "in the 90 minutes"), "extra_time": ("en el tiempo extra", "in extra time"), "penalties": ("en los penaltis", "on penalties")}
ENDED: Final[Mapping[str, Pair]] = {
    "win": ("ganado", "won"), "loss": ("perdido", "lost"), "push": ("devuelto", "with its stake returned"), "void": ("anulado", "void"), "half_win": ("medio ganado", "half won"),
    "half_loss": ("medio perdido", "half lost")}
UNKNOWN: Final[Pair] = ("sin dato", "not known")


def _figure(key: str, value: Any, spanish: bool) -> str:
    if value is None:
        return UNKNOWN[0 if spanish else 1]
    told = num(value, spanish, places=CHANCES if key == "xg" else None)
    return told if key != "possession" else f"{told} %" if spanish else f"{told}%"


def _two(key: str, pair: tuple[Any, Any], spanish: bool) -> str:
    """«14-12», «sin dato»: a pair nobody had is said once."""
    return _figure(key, None, spanish) if pair[0] is None and pair[1] is None else f"{_figure(key, pair[0], spanish)}-{_figure(key, pair[1], spanish)}"


def _line(name: Pair, now: Pair, was: Pair) -> Pair:
    """«Tiros: 14-12; en la cuenta anterior, 13-12.»"""
    return f"{name[0]}: {now[0]}; {BEFORE[0]}, {was[0]}.", f"{name[1]}: {now[1]}; {BEFORE[1]}, {was[1]}."


def told(rows: Sequence[Mapping[str, Any]], content: Mapping[str, Any], teams: Mapping[str, str], picks: Mapping[int, Mapping[str, str]]) -> list[Pair]:
    """One sentence a thing that moved, in the order of the account. ``rows``: ``account.changes``; ``content``: the account that says them now; ``picks``: how each pick was called."""
    moved = {str(r["what"]): r for r in rows}
    out: list[Pair] = []

    def sides(path: str, now: Mapping[str, Any] | None, name: Pair, key: str) -> None:
        """The figure of the two sides, when either moved: the one that did not is as it was."""
        home, away = moved.get(f"{path}.home"), moved.get(f"{path}.away")
        if home is None and away is None:
            return
        here = tuple((now or {}).get(k) for k in ("home", "away"))
        before = (here[0] if home is None else home["was"], here[1] if away is None else away["was"])
        out.append(_line(name, (_two(key, (here[0], here[1]), True), _two(key, (here[0], here[1]), False)), (_two(key, before, True), _two(key, before, False))))

    result = content["happened"]["result"] or {}
    sides("result", result, ("Marcador de los 90 minutos", "Score after 90 minutes"), "result")
    sides("result.half_time", result.get("half_time"), ("Al descanso", "At half-time"), "result")
    if (r := moved.get("result.decided_by")) is not None:
        now, was = DECIDED.get(str(r["now"]), UNKNOWN), DECIDED.get(str(r["was"]), UNKNOWN)
        out.append(_line(("Dónde se decidió", "Where it was decided"), now, was))
    for kind, name in EVENTS.items():
        if (r := moved.get(f"events.{kind}")) is not None:
            out.append(_line(name, (str(int(r["now"] or 0)),) * 2, (str(int(r["was"] or 0)),) * 2))
    figures = {s["key"]: s for s in content["happened"]["stats"]}
    for key, name in STATS.items():
        sides(f"stats.{key}", figures.get(key), name, key)
    for e in content["expected"]:
        if (r := moved.get(f"expected.{e['market']}")) is not None:
            es, en = thing(e["market"], e["outcome"], e["line"], teams)
            came = {True: ("se dio", "it happened"), False: ("no se dio", "it did not happen"), None: ("no se sabe", "it is not known")}
            out.append(_line((sentence(es).removesuffix("."), sentence(en).removesuffix(".")), came[r["now"]], came[r["was"]]))
    happened, said, tally = moved.get("lines.happened"), moved.get("lines.told"), content["lines"]
    if tally is not None and (happened is not None or said is not None):
        was = tuple(tally[k] if r is None else r["was"] for k, r in (("happened", happened), ("told", said)))
        then = UNKNOWN if None in was else (f"{int(was[0])} de {int(was[1])}", f"{int(was[0])} of {int(was[1])}")
        out.append(_line(("De lo que la página veía más probable se dieron", "Of what the page saw likelier, there happened"),
                         (f"{tally['happened']} de {tally['told']}", f"{tally['happened']} of {tally['told']}"), then))
    for p in content["picks"]:
        if (r := moved.get(f"picks.{p['id']}")) is not None:
            named = picks.get(int(p["id"])) or {"es": "el pick", "en": "the pick"}
            out.append(_line((f"Pick, {named['es']}", f"Pick, {named['en']}"), ENDED.get(str(r["now"]), UNKNOWN), ENDED.get(str(r["was"]), UNKNOWN)))
    if (r := moved.get("surprise.unexpected")) is not None and r["now"] is not None:
        out.append(("Ahora cuenta como inesperado.", "It now counts as unexpected.") if r["now"] else ("Ya no cuenta como inesperado.", "It no longer counts as unexpected."))
    return out


__all__ = ["BEFORE", "DECIDED", "ENDED", "EVENTS", "STATS", "UNKNOWN", "told"]
