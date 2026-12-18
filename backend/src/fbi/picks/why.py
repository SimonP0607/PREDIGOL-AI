"""The short «why» of a pick (IA-270, second audit C-01, C-02 and C-18): ``why-short-v1``. Pure, over the explanation as it is kept.

Here and not in ``fbi.chronicle`` so that the API (the cards of Picks and Inicio) and the explanations (the pick's and each leg of a parlay's)
read ONE function without the API importing the chronicle package (``tests/unit/test_architecture.py``).
"""

from __future__ import annotations

import re as _re
from collections.abc import Mapping
from typing import Any, Final

SIN_RESPALDO: Final = "sin_respaldo"
"""The verdict of an explanation nothing backs (``fbi.chronicle.pick_explanation.SIN_RESPALDO``, the same word)."""

WHY_VERSION: Final = "why-short-v2"
"""v2 (IA-277, second audit C-01): each fact is written for a reader from its own figures - whose it is (the chosen side or the rival), what,
how often, and against the average of its league - instead of the bare «Sturm Graz II perdió 5 de 7» that read as a defeat counted in
favour. A row kept before v2 (no figures) keeps its own sentence, unless it carries a code no reader reads."""


SUBJECT: Final[dict[str | None, tuple[str, str]]] = {
    "chosen": ("el equipo elegido, {team},", "the chosen side, {team},"),
    "rival": ("el rival, {team},", "the opponent, {team},"),
    None: ("{team}", "{team}"),
}
NONE_OF: Final[dict[str, tuple[str, str]]] = {
    "win": ("no ganó ninguno de sus {n} partidos", "won none of its {n} matches"),
    "draw": ("no empató ninguno de sus {n} partidos", "drew none of its {n} matches"),
    "loss": ("no perdió ninguno de sus {n} partidos", "lost none of its {n} matches"),
    "scores": ("no marcó en ninguno de sus {n} partidos", "scored in none of its {n} matches"),
    "btts": ("no vio marcar a los dos equipos en ninguno de sus {n} partidos", "saw both teams score in none of its {n} matches"),
    "over": ("no vio más de {line} goles en ninguno de sus {n} partidos", "saw over {line} goals in none of its {n} matches"),
}
"""IA-286: a count of none, said as a reader says it."""
VERB: Final[dict[str, tuple[str, str]]] = {
    "win": ("ganó {hits} de sus {n} partidos", "won {hits} of its {n} matches"),
    "draw": ("empató {hits} de sus {n} partidos", "drew {hits} of its {n} matches"),
    "loss": ("perdió {hits} de sus {n} partidos", "lost {hits} of its {n} matches"),
    "scores": ("marcó en {hits} de sus {n} partidos", "scored in {hits} of its {n} matches"),
    "scores_first": ("marcó primero en {hits} de sus {n} partidos", "scored first in {hits} of its {n} matches"),
    "clean_sheet": ("no recibió goles en {hits} de sus {n} partidos", "kept a clean sheet in {hits} of its {n} matches"),
    "btts": ("vio marcar a los dos equipos en {hits} de sus {n} partidos", "saw both teams score in {hits} of its {n} matches"),
    "over": ("vio más de {line} goles en {hits} de sus {n} partidos", "saw over {line} goals in {hits} of its {n} matches"),
    "ht_over": ("vio más de {line} goles en la primera parte en {hits} de sus {n} partidos",
                "saw over {line} first-half goals in {hits} of its {n} matches"),
    "corners_over": ("vio más de {line} córneres en {hits} de sus {n} partidos", "saw over {line} corners in {hits} of its {n} matches"),
    "cards_over": ("vio más de {line} tarjetas en {hits} de sus {n} partidos", "saw over {line} cards in {hits} of its {n} matches"),
}
PERIOD: Final[dict[tuple[str, str], tuple[str, str]]] = {
    ("season", "all"): (" esta temporada", " this season"), ("season", "home"): (" en casa esta temporada", " at home this season"),
    ("season", "away"): (" fuera de casa esta temporada", " away this season"),
}
RECENT: Final[dict[str, tuple[str, str]]] = {"all": (" más recientes", " most recent"), "home": (" más recientes en casa", " most recent at home"),
                                              "away": (" más recientes fuera de casa", " most recent away")}
LEAGUE: Final[dict[str, tuple[str, str]]] = {
    "mas_que_la_liga": (", más que la media de su liga ({pct} de cada 100)", ", more often than its league's average ({pct} in 100)"),
    "menos_que_la_liga": (", menos que la media de su liga ({pct} de cada 100)", ", less often than its league's average ({pct} in 100)"),
}
CODES: Final = _re.compile(r"\b[WDLGEP]{4,}\b|\b[A-Z_]{3,}:[\w.]+|\bP:|\bE:\d|[{}]")
"""What no reader reads: a run of result letters («PEEEEE», «WDLWW»), a reference or a code of the system, a placeholder."""


def _verb_key(key: str) -> str | None:
    if key in VERB:
        return key
    for prefix in ("ht_over", "corners_over", "cards_over"):
        if key.startswith(prefix + "_"):
            return prefix
    return "over" if key.startswith("over_") else None


def _num(value: Any, lang: str) -> str:
    text = f"{float(value):g}"
    return text.replace(".", ",") if lang == "es" else text


def sentence(params: Mapping[str, Any], lang: str) -> str | None:
    """A statistical fact as a reader's sentence, from its own figures; None when a figure is missing (never guessed). Pure."""
    k = 0 if lang == "es" else 1
    verb = _verb_key(str(params.get("key") or ""))
    team, hits, n = params.get("team"), params.get("hits"), params.get("n")
    if verb is None or not team or not isinstance(hits, int) or not isinstance(n, int) or n <= 0:
        return None
    line = params.get("line")
    if "{line}" in VERB[verb][k] and line is None:
        return None
    subject = params.get("subject") if params.get("subject") in ("chosen", "rival") else None
    who = SUBJECT[subject][k].format(team=team)
    what = VERB[verb][k].format(hits=hits, n=n, line="" if line is None else _num(line, lang))
    if hits == 0:  # IA-286: «no empató ninguno de sus 9 partidos», never «empató 0 de sus 9»
        what = NONE_OF.get(verb, ("", ""))[k].format(n=n, line="" if line is None else _num(line, lang)) or what
    scope, context = str(params.get("scope") or "season"), str(params.get("context") or "all")
    if scope == "season":
        when = PERIOD.get((scope, context), PERIOD[("season", "all")])[k]
    else:
        what = what.replace(" partidos", " partidos" + RECENT.get(context, RECENT["all"])[0]) if k == 0 else \
            what.replace(" matches", " " + RECENT.get(context, RECENT["all"])[1].strip() + " matches")
        when = ""
    league = ""
    pct, direction = params.get("league_pct"), params.get("direction")
    if isinstance(pct, (int, float)) and not isinstance(pct, bool) and direction in LEAGUE:
        league = LEAGUE[str(direction)][k].format(pct=_num(round(float(pct)), lang))
    text = f"{who} {what}{when}{league}."
    return text[0].upper() + text[1:]


def _text(statement: Mapping[str, Any], lang: str) -> str | None:
    raw = statement.get("params")
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    built = sentence(params, lang) if params.get("key") else None
    text = built or str(statement.get(lang) or "")
    return None if not text or CODES.search(text) else text


def _lower_first(text: str) -> str:
    return text[0].lower() + text[1:] if text[:4] in ("El e", "El r", "The ") else text


def why_short_of(explanation: Mapping[str, Any]) -> dict[str, Any] | None:
    """The pick's «why» in at most two sentences per language: the strongest football fact in its favour (the first of ``fundamento``, with
    its sample) and, when the plan holds one, the contrary fact of most weight (``en_contra``) - each written for a reader (``sentence``).
    Never the price, the market or the distance to it: a difference with the market is not a reason. ``None`` when nothing backs the
    selection (``sin_respaldo``) or nothing in its favour can be told without a code: there is no why, and without a why there is no pick
    (C-18). Reads the explanation as stored, so an old row and a new one go through the same code: one source for Picks, Inicio and every
    leg of a parlay."""
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    favour = [s for s in (parts.get("fundamento") or {}).get("statements") or [] if s.get("code") == "hecho_a_favor"]
    against = [s for s in (parts.get("en_contra") or {}).get("statements") or [] if s.get("code") == "hecho_en_contra"]
    first = next((s for s in favour if _text(s, "es") and _text(s, "en")), None)
    if first is None:
        return None
    es, en = str(_text(first, "es")), str(_text(first, "en"))
    facts = [str(f) for f in first.get("facts") or []]
    contrary = next((s for s in against if _text(s, "es") and _text(s, "en") and _text(s, "es") != es), None)
    if contrary is not None:
        es += f" En contra: {_lower_first(str(_text(contrary, 'es')))}"
        en += f" Against it: {_lower_first(str(_text(contrary, 'en')))}"
        facts += [str(f) for f in contrary.get("facts") or []]
    return {"version": WHY_VERSION, "es": es, "en": en, "facts": facts, "against": contrary is not None}


def argument_size(explanation: Mapping[str, Any]) -> tuple[int, bool]:
    """(the football facts in favour a reader can be told, whether a contrary fact can be told) of a kept explanation - the statements
    ``why_short_of`` chooses from, counted. IA-477: the pick of the day by its argument orders by it (``fbi.picks.argued``). Pure."""
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    favour = [s for s in (parts.get("fundamento") or {}).get("statements") or [] if s.get("code") == "hecho_a_favor"]
    against = [s for s in (parts.get("en_contra") or {}).get("statements") or [] if s.get("code") == "hecho_en_contra"]
    told = {str(_text(s, "es")) for s in favour if _text(s, "es") and _text(s, "en")}
    return len(told), any(_text(s, "es") and _text(s, "en") and str(_text(s, "es")) not in told for s in against)


__all__ = ["CODES", "SIN_RESPALDO", "WHY_VERSION", "argument_size", "sentence", "why_short_of"]
