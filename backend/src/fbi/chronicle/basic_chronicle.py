"""THE BASIC STATISTICAL CHRONICLE OF A MATCH, by template, from stored figures only (plan RP-7.2 / rediseño de crónicas): ``basic-chronicle-v1``.

WHY. A match with no pick, no web search and no language model still has something true to say about each side: how it attacks and defends,
how its last matches went, what it does at home or away, how often its matches go over the goal, corner and card lines, who it has faced, how
rested it comes, whether the line-ups are known and what the market says. ``content-plan-v2`` only tells what DEPARTS from the league; this
chronicle describes both teams in the same eleven sections whether or not anything departs, and says so when a section has nothing to say.

THE ELEVEN SECTIONS, in their one order (``SECTIONS``):

    ataque, defensa     goals, expected goals and shots on target (for / against) per match, each with its sample, the league's figure and where
                        the team stands among its league («su cifra supera a la de N de cada 100 equipos»: the percentile of the RAW figure -
                        it does not say whether that is good)
    forma               the team's last ``FORM_MATCHES`` results in this competition, from the document's own series (W/D/L, goals for and against)
    localia             the figures above for the venue the team plays at in THIS match (home side: its home document; away side: its away
                        document), with that document's own sample
    goles               how often its matches went over 2.5, both scored, and it kept a clean sheet - each only with the league's reference
    corners, tarjetas   corners and cards per match and how often its matches went over a line, when the provider covers them
    alineaciones        confirmed or not confirmed - it never says who plays when nobody knows
    calendario          days since each side's last match IN THIS COMPETITION (other competitions are not read, and the line says so)
    rival               how strong the rivals of its last matches were (thirds of the league's Elo, ``fbi.stats.rival_strength``): needs
                        ``MIN_PLACED`` rivals placed
    mercado             the market's fair odds with how many houses stand behind them; with fewer than ``MIN_BOOKS`` houses it says the
                        reference is insufficient, and an old one says it is old

NOTHING IS INVENTED. A figure the document does not publish, with a sample under ``MIN_SAMPLE`` matches or without the league's reference is
LEFT OUT and the section says why (``omitted``, each with its code): a section with no line says «sin dato» and is never filled. Each line
carries the citations it stands on (document, key, sample, date) so a reader - or a check - can find the figure again. The words are a template:
no model writes here, no probability is computed or changed, nothing is stored. A statement about the match is a description of the
past; it is not a forecast and recommends nothing (the words of certainty and betting of the verifier, ``fbi.narrative.job.FORBIDDEN``, never appear:
``check``).

Pure: the same input gives the same chronicle and the same ``hash``. No database, no clock, no model.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from fbi.narrative.job import FORBIDDEN, fold
from fbi.stats.facts import MIN_SAMPLE
from fbi.stats.reading import Document

VERSION: Final = "basic-chronicle-v1"
LANGS: Final = ("es", "en")
SECTIONS: Final[tuple[str, ...]] = ("ataque", "defensa", "forma", "localia", "goles", "corners", "tarjetas", "alineaciones", "calendario",
                                    "rival", "mercado")
FORM_MATCHES: Final = 5
MIN_PLACED: Final = 3
"""Rivals that must be placed in a third of the league before the section speaks."""
MIN_BOOKS: Final = 3
MAX_PRICE_AGE_MINUTES: Final = 180

ATTACK: Final = ("goals_for", "xg_for", "shots_on_target_for")
DEFENCE: Final = ("goals_against", "xg_against", "shots_on_target_against")
CORNERS: Final = ("corners_for", "corners_against")
CARDS: Final = ("cards", "fouls")
TRENDS_GOALS: Final = ("over_2_5", "btts", "clean_sheet")
TRENDS_CORNERS: Final = ("corners_over_9_5",)
TRENDS_CARDS: Final = ("cards_over_3_5", "cards_over_4_5")
VENUE: Final = ("goals_for", "goals_against", "points")

# omission codes: why a figure or a section is not told
NO_DOCUMENT: Final = "sin_documento"
NO_FIGURE: Final = "cifra_no_publicada"
SMALL_SAMPLE: Final = "muestra_insuficiente"
NO_REFERENCE: Final = "sin_referencia_de_liga"
NO_SERIES: Final = "sin_partidos"
FEW_RIVALS: Final = "pocos_rivales_ubicados"

TEXT: Final[Mapping[str, tuple[str, str]]] = {
    "figure": ("{team}: {label} {value} por partido ({n} partidos; en su liga, {league}). Su cifra supera a la de {pct} de cada 100 equipos.",
               "{team}: {label} {value} per match ({n} matches; league figure {league}). Its figure is above that of {pct} in 100 teams."),
    "figure_nopct": ("{team}: {label} {value} por partido ({n} partidos; en su liga, {league}).",
                     "{team}: {label} {value} per match ({n} matches; league figure {league})."),
    "venue": ("{team} {where}: {label} {value} por partido ({n} partidos {where}; en la temporada, {season}).",
              "{team} {where}: {label} {value} per match ({n} matches {where}; whole season {season})."),
    "trend": ("{team}: {label} en {hits} de {n} partidos (en su liga pasa en {league} de cada 100).",
              "{team}: {label} in {hits} of {n} matches (in its league it happens in {league} in 100)."),
    "form": ("{team}: últimos {n} partidos de esta competición {seq}; {gf} goles a favor y {ga} en contra.",
             "{team}: last {n} matches of this competition {seq}; {gf} goals for and {ga} against."),
    "lineups_yes": ("Las alineaciones están confirmadas.", "The line-ups are confirmed."),
    "lineups_no": ("Las alineaciones aún no están confirmadas.", "The line-ups are not confirmed yet."),
    "lineups_unknown": ("No se sabe si las alineaciones están confirmadas.", "It is not known whether the line-ups are confirmed."),
    "rest": ("{team}: {days} días desde su último partido en esta competición (otras competiciones no se leen aquí).",
             "{team}: {days} days since its last match in this competition (other competitions are not read here)."),
    "rivals": ("{team}: de sus últimos {n} rivales con fuerza conocida, {top} del tercio fuerte, {mid} del medio y {bottom} del débil de la liga.",
               "{team}: of its last {n} rivals with a known strength, {top} from the league's strong third, {mid} from the middle and {bottom} from the weak one."),
    "market": ("Cuotas justas de referencia (sin margen) de {houses} casas: local {home}, empate {draw}, visitante {away}.",
               "Fair reference odds (margin removed) from {houses} houses: home {home}, draw {draw}, away {away}."),
    "market_few": ("Referencia de mercado insuficiente: solo {houses} casas.", "Market reference insufficient: only {houses} houses."),
    "market_old": ("La referencia de mercado tiene {minutes} minutos.", "The market reference is {minutes} minutes old."),
}
LABELS: Final[Mapping[str, tuple[str, str]]] = {
    "goals_for": ("marca", "scores"), "xg_for": ("genera (goles esperados)", "creates (expected goals)"),
    "shots_on_target_for": ("tira al arco", "shoots on target"), "goals_against": ("recibe (goles)", "concedes"),
    "xg_against": ("concede (goles esperados)", "allows (expected goals)"), "shots_on_target_against": ("recibe (tiros al arco)", "faces on target"),
    "points": ("suma (puntos)", "takes (points)"), "corners_for": ("saca córners", "wins corners"),
    "corners_against": ("concede córners", "concedes corners"), "cards": ("recibe tarjetas", "receives cards"),
    "fouls": ("comete faltas", "commits fouls"),
    "over_2_5": ("más de 2,5 goles", "over 2.5 goals"), "btts": ("marcaron los dos", "both teams scored"),
    "clean_sheet": ("dejó el arco en cero", "kept a clean sheet"), "corners_over_9_5": ("más de 9,5 córners", "over 9.5 corners"),
    "cards_over_3_5": ("más de 3,5 tarjetas", "over 3.5 cards"), "cards_over_4_5": ("más de 4,5 tarjetas", "over 4.5 cards"),
}
WHERE: Final[Mapping[str, tuple[str, str]]] = {"home": ("en casa", "at home"), "away": ("fuera", "away")}
SECTION_NAME: Final[Mapping[str, tuple[str, str]]] = {
    "ataque": ("Ataque", "Attack"), "defensa": ("Defensa", "Defence"), "forma": ("Forma", "Form"), "localia": ("Casa y fuera", "Home and away"),
    "goles": ("Goles", "Goals"), "corners": ("Córners", "Corners"), "tarjetas": ("Tarjetas", "Cards"),
    "alineaciones": ("Alineaciones", "Line-ups"), "calendario": ("Calendario", "Calendar"), "rival": ("Rivales", "Rivals"),
    "mercado": ("Mercado", "Market")}
NO_DATA: Final = ("sin dato", "no data")


# ── the input ──────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class TeamIn:
    """One side: its name, its season document, the document of the venue it plays at in THIS match (home side: ``home``; away side: ``away``)
    and, for each match of the document's series, the third of the league its rival stood in (``rival_thirds``: fixture id -> third, absent when
    it could not be placed)."""

    side: str
    name: str
    season: Document | None = None
    venue: Document | None = None
    rival_thirds: Mapping[int, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class MarketIn:
    houses: int
    home: float | None = None
    draw: float | None = None
    away: float | None = None
    age_minutes: int | None = None


@dataclass(frozen=True, slots=True)
class Input:
    fixture_id: int
    kickoff: datetime
    home: TeamIn
    away: TeamIn
    lineups: str | None = None
    """``confirmed``, ``unconfirmed`` or None when nobody knows."""
    market: MarketIn | None = None


# ── the output ─────────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Cite:
    """What a line stands on: the document and key (or the series' fixtures), the sample and the date the document was computed."""

    source: str
    key: str
    document_id: str | None
    n: int
    known_at: str | None

    def as_json(self) -> dict[str, Any]:
        return {"source": self.source, "key": self.key, "document_id": self.document_id, "n": self.n, "known_at": self.known_at}


@dataclass(frozen=True, slots=True)
class Line:
    text: str
    numbers: tuple[str, ...]
    cites: tuple[Cite, ...]

    def as_json(self) -> dict[str, Any]:
        return {"text": self.text, "numbers": list(self.numbers), "cites": [c.as_json() for c in self.cites]}


@dataclass(frozen=True, slots=True)
class Section:
    key: str
    title: str
    lines: tuple[Line, ...]
    omitted: tuple[tuple[str, str], ...] = ()
    """(what, code): each figure or side left out, and why."""

    @property
    def empty(self) -> bool:
        return not self.lines

    def as_json(self) -> dict[str, Any]:
        return {"key": self.key, "title": self.title, "empty": self.empty, "lines": [x.as_json() for x in self.lines],
                "omitted": [{"what": w, "code": c} for w, c in self.omitted], "no_data": NO_DATA[0] if self.empty else None}


@dataclass(frozen=True, slots=True)
class Chronicle:
    version: str
    fixture_id: int
    lang: str
    sections: tuple[Section, ...]

    def by_key(self) -> dict[str, Section]:
        return {s.key: s for s in self.sections}

    def hash(self) -> str:
        return hashlib.sha256(json.dumps(self.as_json(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def as_json(self) -> dict[str, Any]:
        return {"version": self.version, "fixture_id": self.fixture_id, "lang": self.lang, "sections": [s.as_json() for s in self.sections]}


# ── words and numbers ──────────────────────────────────────────────────────────────────────────

def _i(lang: str) -> int:
    if lang not in LANGS:
        raise ValueError(f"lang must be one of {LANGS}, not {lang!r}")
    return LANGS.index(lang)


def num(value: float, lang: str, *, digits: int = 2) -> str:
    """A figure as its language writes it: 1,67 in Spanish, 1.67 in English; a whole number without decimals."""
    text = f"{round(value, digits):.{digits}f}".rstrip("0").rstrip(".") or "0"
    return text.replace(".", ",") if lang == "es" else text


def _say(code: str, lang: str, **parts: Any) -> tuple[str, tuple[str, ...]]:
    """A template filled; the numbers it wrote are the parts that carry a digit. The digits of a team's own name («Mainz 05») are the template's too:
    they come from the data and are never a figure of the chronicle, so they are listed for the control and not taken for an invented number."""
    text = TEXT[code][_i(lang)].format(**parts)
    numbers = tuple(str(v) for k, v in parts.items() if k not in ("team", "label", "where", "seq") and re.search(r"\d", str(v)))
    name = parts.get("team")
    if name is not None:
        numbers += tuple(m.group(0) for m in re.finditer(r"\d+", str(name)))
    return text, numbers


def _cite(doc: Document, key: str, n: int) -> Cite:
    return Cite("C-13", key, doc.document_id, n, None if doc.computed_at is None else doc.computed_at.isoformat())


def _ok(doc: Document | None) -> bool:
    return doc is not None and doc.status == "ok"


# ── the sections ───────────────────────────────────────────────────────────────────────────────

def _figures(team: TeamIn, keys: Sequence[str], lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    lines: list[Line] = []
    omitted: list[tuple[str, str]] = []
    doc = team.season
    if not _ok(doc):
        return lines, [(f"{team.side}", NO_DOCUMENT)]
    assert doc is not None
    for key in keys:
        r = doc.get(key)
        what = f"{team.side}.{key}"
        if r is None or r.value is None:
            omitted.append((what, NO_FIGURE))
            continue
        if r.matches_with_data < MIN_SAMPLE:
            omitted.append((what, SMALL_SAMPLE))
            continue
        if r.league_value is None:
            omitted.append((what, NO_REFERENCE))
            continue
        label = LABELS[key][_i(lang)]
        common = {"team": team.name, "label": label, "value": num(r.value, lang), "n": r.matches_with_data, "league": num(r.league_value, lang)}
        if r.percentile is None:
            text, numbers = _say("figure_nopct", lang, **common)
        else:
            text, numbers = _say("figure", lang, pct=r.percentile, **common)
        lines.append(Line(text, numbers, (_cite(doc, key, r.matches_with_data),)))
    return lines, omitted


def _venue(team: TeamIn, lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    lines: list[Line] = []
    omitted: list[tuple[str, str]] = []
    v, s = team.venue, team.season
    if not _ok(v) or not _ok(s):
        return lines, [(f"{team.side}", NO_DOCUMENT)]
    assert v is not None and s is not None
    where = WHERE[team.side][_i(lang)]
    for key in VENUE:
        rv, rs = v.get(key), s.get(key)
        what = f"{team.side}.{key}"
        if rv is None or rv.value is None or rs is None or rs.value is None:
            omitted.append((what, NO_FIGURE))
        elif rv.matches_with_data < MIN_SAMPLE:
            omitted.append((what, SMALL_SAMPLE))
        else:
            text, numbers = _say("venue", lang, team=team.name, where=where, label=LABELS[key][_i(lang)], value=num(rv.value, lang),
                                 n=rv.matches_with_data, season=num(rs.value, lang))
            lines.append(Line(text, numbers, (_cite(v, key, rv.matches_with_data), _cite(s, key, rs.matches_with_data))))
    return lines, omitted


def _trends(team: TeamIn, keys: Sequence[str], lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    lines: list[Line] = []
    omitted: list[tuple[str, str]] = []
    doc = team.season
    if not _ok(doc):
        return lines, [(f"{team.side}", NO_DOCUMENT)]
    assert doc is not None
    by = {t.key: t for t in doc.trends}
    for key in keys:
        t = by.get(key)
        what = f"{team.side}.{key}"
        if t is None:
            omitted.append((what, NO_FIGURE))
        elif t.n < MIN_SAMPLE:
            omitted.append((what, SMALL_SAMPLE))
        elif t.league_pct is None:
            omitted.append((what, NO_REFERENCE))
        else:
            text, numbers = _say("trend", lang, team=team.name, label=LABELS[key][_i(lang)], hits=t.hits, n=t.n, league=t.league_pct)
            lines.append(Line(text, numbers, (_cite(doc, key, t.n),)))
    return lines, omitted


def _series(team: TeamIn) -> list[Mapping[str, Any]]:
    """The team's matches of the document's series with a result, oldest first."""
    if not _ok(team.season):
        return []
    assert team.season is not None
    rows = team.season.body.get("series")
    if not isinstance(rows, list):
        return []
    done = [r for r in rows if isinstance(r, Mapping) and isinstance(r.get("goals_for"), int) and isinstance(r.get("goals_against"), int)
            and isinstance(r.get("kickoff_at"), str)]
    return sorted(done, key=lambda r: str(r["kickoff_at"]))


LETTERS: Final[Mapping[str, tuple[str, str, str]]] = {"es": ("G", "E", "P"), "en": ("W", "D", "L")}


def _form(team: TeamIn, lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    rows = _series(team)[-FORM_MATCHES:]
    if not rows:
        return [], [(team.side, NO_SERIES if _ok(team.season) else NO_DOCUMENT)]
    if len(rows) < MIN_SAMPLE:
        return [], [(team.side, SMALL_SAMPLE)]
    win, draw, loss = LETTERS[lang]
    seq = " ".join(win if r["goals_for"] > r["goals_against"] else draw if r["goals_for"] == r["goals_against"] else loss for r in rows)
    gf, ga = sum(int(r["goals_for"]) for r in rows), sum(int(r["goals_against"]) for r in rows)
    text, numbers = _say("form", lang, team=team.name, n=len(rows), seq=seq, gf=gf, ga=ga)
    assert team.season is not None
    cite = Cite("C-13", "series:" + ",".join(str(r.get("fixture_id")) for r in rows), team.season.document_id, len(rows),
                None if team.season.computed_at is None else team.season.computed_at.isoformat())
    return [Line(text, numbers, (cite,))], []


def _rest(inp: Input, team: TeamIn, lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    rows = [r for r in _series(team) if datetime.fromisoformat(str(r["kickoff_at"])) < inp.kickoff]
    if not rows:
        return [], [(team.side, NO_SERIES if _ok(team.season) else NO_DOCUMENT)]
    last = datetime.fromisoformat(str(rows[-1]["kickoff_at"]))
    days = (inp.kickoff - last).days
    text, numbers = _say("rest", lang, team=team.name, days=days)
    assert team.season is not None
    cite = Cite("C-13", f"series:{rows[-1].get('fixture_id')}", team.season.document_id, 1,
                None if team.season.computed_at is None else team.season.computed_at.isoformat())
    return [Line(text, numbers, (cite,))], []


def _rivals(team: TeamIn, lang: str) -> tuple[list[Line], list[tuple[str, str]]]:
    rows = _series(team)[-FORM_MATCHES:]
    thirds = [team.rival_thirds.get(int(r["fixture_id"])) for r in rows if isinstance(r.get("fixture_id"), int)]
    placed = [t for t in thirds if t in ("top", "mid", "bottom")]
    if len(placed) < MIN_PLACED:
        return [], [(team.side, FEW_RIVALS)]
    text, numbers = _say("rivals", lang, team=team.name, n=len(placed), top=placed.count("top"), mid=placed.count("mid"),
                         bottom=placed.count("bottom"))
    assert team.season is not None
    cite = Cite("rival-strength-v1", "thirds", team.season.document_id, len(placed), None)
    return [Line(text, numbers, (cite,))], []


def _market(inp: Input, lang: str) -> Section:
    m = inp.market
    title = SECTION_NAME["mercado"][_i(lang)]
    if m is None:
        return Section("mercado", title, (), (("mercado", "sin_precio"),))
    cite = Cite("market", "consensus", None, m.houses, None)
    if m.houses < MIN_BOOKS or m.home is None or m.draw is None or m.away is None:
        text, numbers = _say("market_few", lang, houses=m.houses)
        return Section("mercado", title, (Line(text, numbers, (cite,)),), (("mercado", "referencia_insuficiente"),))
    text, numbers = _say("market", lang, houses=m.houses, home=num(m.home, lang), draw=num(m.draw, lang), away=num(m.away, lang))
    lines = [Line(text, numbers, (cite,))]
    if m.age_minutes is not None and m.age_minutes > MAX_PRICE_AGE_MINUTES:
        t2, n2 = _say("market_old", lang, minutes=m.age_minutes)
        lines.append(Line(t2, n2, (cite,)))
    return Section("mercado", title, tuple(lines), ())


def build(inp: Input, lang: str) -> Chronicle:
    """The chronicle of a match in a language. Pure."""
    _i(lang)

    def sec(key: str, lines: tuple[Line, ...], omitted: tuple[tuple[str, str], ...]) -> Section:
        return Section(key, SECTION_NAME[key][_i(lang)], lines, omitted)

    def figures(keys: Sequence[str]) -> tuple[tuple[Line, ...], tuple[tuple[str, str], ...]]:
        lines: list[Line] = []
        omitted: list[tuple[str, str]] = []
        for team in (inp.home, inp.away):
            a, b = _figures(team, keys, lang)
            lines += a
            omitted += b
        return tuple(lines), tuple(omitted)

    def per_team(fn: Any) -> tuple[tuple[Line, ...], tuple[tuple[str, str], ...]]:
        lines: list[Line] = []
        omitted: list[tuple[str, str]] = []
        for team in (inp.home, inp.away):
            a, b = fn(team)
            lines += a
            omitted += b
        return tuple(lines), tuple(omitted)

    def trends(keys: Sequence[str]) -> tuple[tuple[Line, ...], tuple[tuple[str, str], ...]]:
        return per_team(lambda t: _trends(t, keys, lang))

    sections: list[Section] = []
    sections.append(sec("ataque", *figures(ATTACK)))
    sections.append(sec("defensa", *figures(DEFENCE)))
    sections.append(sec("forma", *per_team(lambda t: _form(t, lang))))
    sections.append(sec("localia", *per_team(lambda t: _venue(t, lang))))
    gl, go = trends(TRENDS_GOALS)
    sections.append(sec("goles", gl, go))
    cl, co = figures(CORNERS)
    ct, cto = trends(TRENDS_CORNERS)
    sections.append(sec("corners", cl + ct, co + cto))
    kl, ko = figures(CARDS)
    kt, kto = trends(TRENDS_CARDS)
    sections.append(sec("tarjetas", kl + kt, ko + kto))
    if inp.lineups == "confirmed":
        code = "lineups_yes"
    elif inp.lineups == "unconfirmed":
        code = "lineups_no"
    else:
        code = "lineups_unknown"
    text, numbers = _say(code, lang)
    sections.append(sec("alineaciones", (Line(text, numbers, (Cite("lineups", inp.lineups or "desconocido", None, 0, None),)),), ()))
    sections.append(sec("calendario", *per_team(lambda t: _rest(inp, t, lang))))
    sections.append(sec("rival", *per_team(lambda t: _rivals(t, lang))))
    sections.append(_market(inp, lang))
    assert tuple(s.key for s in sections) == SECTIONS
    return Chronicle(VERSION, inp.fixture_id, lang, tuple(sections))


def both(inp: Input) -> dict[str, Chronicle]:
    return {lang: build(inp, lang) for lang in LANGS}


# ── the control ────────────────────────────────────────────────────────────────────────────────

NUMBER: Final = re.compile(r"\d+(?:[.,]\d+)?")


def _tokens(text: str) -> list[str]:
    return [m.group(0).replace(",", ".") for m in NUMBER.finditer(text)]


def check(chron: Chronicle) -> list[str]:
    """The control of a chronicle by code: the sections in their order; every line stands on a citation; every number of a text is one of the
    numbers its template was filled with (never a figure of its own); no forbidden word; no percentage sign; a section without lines says
    why it has none (an omission) unless it is the market or the line-ups, which always say something. Empty list: it passes."""
    problems: list[str] = []
    if tuple(s.key for s in chron.sections) != SECTIONS:
        problems.append("sections: not the eleven, in their order")
    for s in chron.sections:
        if s.empty and not s.omitted:
            problems.append(f"{s.key}: empty without a reason")
        for ln in s.lines:
            if not ln.cites:
                problems.append(f"{s.key}: a line without a citation: {ln.text[:40]}")
            allowed = {t for n in ln.numbers for t in _tokens(n)}
            extra = [t for t in _tokens(ln.text) if t not in allowed and t not in _template_digits(ln.text)]
            if extra:
                problems.append(f"{s.key}: numbers {extra} are not the template's own")
            if "%" in ln.text:
                problems.append(f"{s.key}: a percentage sign")
            hit = FORBIDDEN[chron.lang].search(fold(ln.text))
            if hit:
                problems.append(f"{s.key}: forbidden word {hit.group(0)!r}")
    return problems


def _template_digits(text: str) -> set[str]:
    """Numbers written in the template itself (a line of 2.5, 9.5, 3.5, 4.5 or the «100» of «de cada 100»)."""
    return {"2.5", "9.5", "3.5", "4.5", "100"}


__all__ = ["SECTIONS", "VERSION", "Chronicle", "Cite", "Input", "Line", "MarketIn", "Section", "TeamIn", "both", "build", "check", "num"]
