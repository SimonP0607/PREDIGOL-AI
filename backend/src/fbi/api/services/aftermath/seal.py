"""The seal of a match (IA-668, ``seal-v1``): everything its page said at the last look before the kick-off, in one sheet that nothing changes afterwards. Pure.

WHY. The owner's 11.4 (31-dic-2026): «1. Registre el pronóstico antes del partido. 2. Congele su versión y datos disponibles.» Of what a page says of a match three markets
were kept as they stood - the result, the 2.5 goals and both teams to score, in 93 of every 100 matches. The figure beside every other price (the sixth axis) was worked
out again afterwards by whoever wanted to look at it, with the account of the day of the look and not with the one of the day of the match; and the reading, the chronicle,
who was out and who was going to play were each in a table of their own, with a moment of their own. What is learnt from a match is the difference between what was said
and what happened: it cannot be learnt from something that is written afterwards.

WHAT IT KEEPS (``content``)

    match       the two clubs, the competition and the season, as they were: the provider can change them (two friendlies of 23-dic-2026 changed of club)
    figures     beside EVERY price in force, market by market (contract C-14, read and never computed here): what the page said, what the accounts in evaluation said - the
                owner's view alone -, what the houses said together and how many they were, and the best price
    stated      the result, the goals and both teams to score as the page states them, with a price or without one, and the account and the moment of each
    expects     what «Qué puede esperarse» is written from: the likeliest of each market, and of the corners, the cards and the goals before half-time
    reading     which reading of the match was in force, of each catalogue: its ideas and its reasons are in ``intel.pick_readings``, which nothing changes
    picks       each pick given, and how it stood
    chronicle   which chronicle was on the page: who wrote it, when, from how many outlets, and its closing paragraph word by word
    absences    who was known to be out or in doubt, who said so, how firm it was, what he is for his side, and whether the chronicle told it
    line_ups    the official eleven of each side when it was in and when it came in; and the eleven PrediGol expected
    accounts    the version of each of the above

A block that could not be read says so (``{"missing": reason}``) and the seal is not ``complete``: while the match has not started it is taken again. One that was read and had
nothing in it says that instead (``{"none": reason}``): a match with no chronicle on its page.

THE NUMBERS. A probability is kept in ten-thousandths, whole (``6440``: 64,40 %): a seal has some eight hundred of them. ``lines`` gives them back.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

from fbi.api.contracts.intelligence.base import Missing, Probability
from fbi.api.contracts.intelligence.market_probs import Implied, MarketProbsPrivate
from fbi.api.contracts.reading import ReadingNarrative
from fbi.api.services.reading import spelled
from fbi.api.services.story import Fact
from fbi.market import reader_lines as measured
from fbi.picks.ideas.sheet import Expected, Told, obj
from fbi.picks.ideas.store import Held
from fbi.statmath import formulas as fx

VERSION: Final = "seal-v1"
WHOLE: Final = 10_000
BLOCKS: Final = ("match", "figures", "stated", "expects", "reading", "picks", "chronicle", "absences", "line_ups", "accounts")
ELEVEN: Final = 11
NEWS: Final = "E:"
"""A sentence of a chronicle that rests on a piece of news (``reading.NarrativeSentence.refs``)."""
OUTLOOK: Final = "outlook"
FORECAST: Final = "P:forecast."


def whole(p: float | Decimal | None) -> int | None:
    """A probability in ten-thousandths, that reads in whole points what the probability itself does: 60.497 is «60 %» on the page, and the 60.50 it is nearest to would be read «61 %»
    in its account (IA-717: one figure in two hundred)."""
    if p is None:
        return None
    x = round(float(p) * WHOLE)
    said, read = fx.pct_int(float(p)), fx.pct_int(x / WHOLE)
    return x + (said > read) - (said < read)


def share(x: int | None) -> float | None:
    return None if x is None else x / WHOLE


def _plain(x: float) -> int | float:
    return int(x) if float(x).is_integer() else float(x)


def _when(at: datetime | None) -> str | None:
    return None if at is None else at.isoformat()


def missing(reason: str) -> dict[str, str]:
    """A block that could not be read."""
    return {"missing": reason}


def is_missing(block: Any) -> bool:
    return isinstance(block, Mapping) and set(block) == {"missing"}


def nobody(reason: str) -> dict[str, str]:
    """A block that was read and had nothing in it: the page showed no chronicle."""
    return {"none": reason}


def is_empty(block: Any) -> bool:
    """Whether a block says nothing: it was not read, or there was nothing."""
    return isinstance(block, Mapping) and set(block) in ({"missing"}, {"none"})


# ── what the page says beside every price ───────────────────────────────────────────────────────

def _value(p: Probability | Implied | Missing) -> int | None:
    return None if isinstance(p, Missing) else whole(p.value)


def figures(answer: MarketProbsPrivate) -> list[dict[str, Any]]:
    """Market by market, and in each by selection: ``[line, page, evaluation, houses, how many houses, best price]``. A selection of which nobody says anything is left out."""
    out: list[dict[str, Any]] = []
    for m in answer.markets.items:
        rows: dict[str, list[list[Any]]] = {}
        origins: set[str] = set()
        newest: datetime | None = None
        for s in m.selections:
            page, evaluation, houses = _value(s.model), _value(s.model_shadow), _value(s.implied)
            if page is None and evaluation is None and houses is None:
                continue
            if isinstance(s.model, Probability):
                origins.add(s.model.origin)
                newest = s.model.as_of if newest is None else max(newest, s.model.as_of)
            rows.setdefault(s.selection, []).append([
                _plain(s.line), page, evaluation, houses, None if isinstance(s.implied, Missing) else s.implied.books, round(s.best_odds, 3)])
        if rows:
            out.append({"key": m.key, "unit": m.unit, "kind": m.kind, "state": str(m.state), "rule": None if isinstance(m.rule_key, Missing) else m.rule_key,
                        "by": sorted(origins), "at": _when(newest), "rows": rows})
    return out


@dataclass(frozen=True, slots=True)
class Line:
    """One selection of a seal, with what was said of it."""

    key: str
    unit: str
    kind: str
    state: str
    rule: str | None
    selection: str
    line: Decimal
    page: float | None
    evaluation: float | None
    houses: float | None
    houses_in: int
    odds: float

    @property
    def period(self) -> str:
        return self.key.split(".")[1]

    @property
    def subject(self) -> str:
        return self.key.split(".")[2]


def lines(content: Mapping[str, Any]) -> Iterator[Line]:
    """The selections of a seal, as they were kept."""
    kept = content.get("figures")
    if not isinstance(kept, list):
        return
    for m in kept:
        for selection, rows in m["rows"].items():
            for line, page, evaluation, houses, n, odds in rows:
                yield Line(m["key"], m["unit"], m["kind"], m["state"], m["rule"], selection, Decimal(str(line)), share(page), share(evaluation), share(houses), int(n or 0), float(odds))


# ── what it states, and what it closes with ─────────────────────────────────────────────────────

def stated(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The sets of ``fbi.api.services.forecast.stated_rows``, one a market and line: the page's own forecast, calibrated or said not to be."""
    out: dict[tuple[str, Any], dict[str, Any]] = {}
    for r in rows:
        kept = out.setdefault((str(r["market_key"]), r["line"]), {
            "market": str(r["market_key"]), "line": _plain(float(r["line"])), "p": {}, "calibrated": r["calibration"] == "CALIBRATED", "model": r["model_name"],
            "basis": r["basis"], "label": r.get("figure_label"), "known_at": _when(r["known_at"]), "data_at": _when(r["data_cutoff_ts"])})
        kept["p"][str(r["selection"])] = whole(r["p"])
    return [out[k] for k in sorted(out)]


def expects(of_the_reading: Mapping[str, Expected], counts: Iterable[tuple[str, bool, float, float]]) -> dict[str, dict[str, Any]]:
    """What the closing paragraph of the chronicle has to tell: the likeliest of each market of the forecast a reader sees, and the way each count leans, with its line."""
    out = {market: {"outcome": e.outcome, "line": None if e.line is None else _plain(e.line), "p": whole(e.probability)} for market, e in of_the_reading.items()}
    for name, more, line, p in counts:
        out[name] = {"outcome": "over" if more else "under", "line": _plain(line), "p": whole(p)}
    return out


# ── the reading, the picks and the chronicle ────────────────────────────────────────────────────

def readings(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    return [{"id": int(r["id"]), "version": str(r["version"]), "known_at": _when(r["known_at"]), "outcome": str(r["outcome"])} for r in rows]


def picks(held: Iterable[Held], now: Mapping[int, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The picks of the match, each with what was seen of it at its last look."""
    out = []
    for h in held:
        seen = now.get(h.id) or {}
        out.append({"id": h.id, "idea": h.idea, "family": h.family, "scope": h.scope, "market": h.market, "selection": h.selection, "line": _plain(float(h.line)),
                    "given_at": _when(h.known_at), "p": whole(h.page), "odds": float(h.odds), "least": float(h.least), "state": h.event, "since": _when(h.event_at),
                    "moved_by": h.moved_by, "with_lineups": h.with_lineups, "stands": h.stands,
                    "now": {"p": whole(seen.get("p_page")), "odds": None if seen.get("odds") is None else float(seen["odds"]), "at": _when(seen.get("at"))}})
    return out


def _cited(told: ReadingNarrative) -> set[str]:
    return {ref for section in told.es for sentence in section.sentences for ref in sentence.refs}


def chronicle(told: ReadingNarrative | None) -> dict[str, Any] | None:
    """The chronicle that was on the page: whose it is, from when, what it is made of, and its closing paragraph as it was read."""
    if told is None:
        return None
    sentences = [s for section in told.es for s in section.sentences]
    closing = {lang: next((sec.sentences for sec in sections if sec.key == OUTLOOK), []) for lang, sections in (("es", told.es), ("en", told.en))}
    return {
        "version": told.version, "level": told.level, "written_at": _when(told.written_at), "data_at": _when(told.data_at), "refreshing": told.refreshing,
        "sections": [str(sec.key) for sec in told.es], "sentences": len(sentences), "outlets": len(told.sources),
        "with_news": sum(1 for s in sentences if any(r.startswith(NEWS) for r in s.refs)),
        "outlook": [{"es": es.text, "en": en.text, "refs": list(es.refs)} for es, en in zip(closing["es"], closing["en"], strict=False)],
        "announced": sorted({r.removeprefix(FORECAST) for s in closing["es"] for r in s.refs if r.startswith(FORECAST)})}


# ── who was out, and who was going to play ──────────────────────────────────────────────────────

def absences(packet: Mapping[str, Any], facts: Iterable[Fact], news: Iterable[Told], chronicle_told: ReadingNarrative | None) -> list[dict[str, Any]]:
    """Who was known to be out or in doubt, one row a man: from the provider's report, as the packet marks it, and from the news of the match. ``told``: the chronicle on the
    page cited it."""
    cited = _cited(chronicle_told) if chronicle_told is not None else set()
    of_him = {(str(f.params.get("side")), str(f.params.get("player"))): f for f in facts if f.code == "absence"}
    out: dict[tuple[str, int], dict[str, Any]] = {}
    for side in ("home", "away"):
        for p in obj(obj(packet.get("absences")).get(side)).get("players") or []:
            if not isinstance(p, Mapping) or p.get("player_id") is None:
                continue
            fact = of_him.get((side, str(p.get("name"))))
            status = "out" if fact is None else str(fact.params.get("status") or "out")
            out[(side, int(p["player_id"]))] = {
                "side": side, "id": int(p["player_id"]), "name": spelled(p.get("name")), "level": status, "from": ["informe"], "firm": True, "key": bool(p.get("key")),
                "keeper": bool(p.get("first_choice_gk")), "reason": p.get("reason"), "minutes": p.get("minutes_share"), "told": fact is not None and fact.ref in cited}
    for t in news:
        level = "back" if t.back else "out" if t.out else "doubt"
        kept = out.get((t.side, t.id))
        if kept is None:
            out[(t.side, t.id)] = {"side": t.side, "id": t.id, "name": t.player, "level": level, "from": ["noticias"], "firm": t.firm, "key": t.mark is not None,
                                   "keeper": t.mark == "keeper", "reason": t.kind, "minutes": None, "told": t.ref in cited}
        else:
            kept["from"].append("noticias")
            kept["told"] = kept["told"] or t.ref in cited
            if level != "out":  # the report has him out and the news do not agree: he is a doubt (IA-642)
                kept["level"], kept["firm"] = "doubt", t.firm
    return [out[k] for k in sorted(out)]


def line_ups(official: Iterable[Mapping[str, Any]], expected: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """Of each side, the official line-up as it was in - ``eleven`` and ``bench``, by the provider's number, and when it was first seen - and the eleven PrediGol expected,
    each with how likely it saw him to start."""
    out: dict[str, dict[str, Any]] = {side: {"official": None, "expected": None} for side in ("home", "away")}
    for r in official:
        out[str(r["side"])]["official"] = {
            "seen_at": _when(r["seen_at"]), "formation": r["formation"], "coach": r["coach"], "coach_id": r["coach_id"],
            "eleven": sorted(int(x) for x in r["eleven"] or ()), "bench": sorted(int(x) for x in r["bench"] or ())}
    by_side: dict[str, list[Mapping[str, Any]]] = {}
    for r in expected:
        by_side.setdefault(str(r["side"]), []).append(r)
    for side, men in by_side.items():
        out[side]["expected"] = {"known_at": _when(men[0]["known_at"]), "version": men[0]["version"], "confirmed": bool(men[0]["lineup_confirmed"]),
                                 "eleven": [[int(m["player"]), whole(m["p_start"])] for m in likeliest(men)]}
    return out


def likeliest(men: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The eleven who are likeliest to start: one keeper and the ten others."""
    ranked = sorted(men, key=lambda m: (-float(m["p_start"]), int(m["player"])))
    keepers = [m for m in ranked if m["position"] == "G"][:1]
    return keepers + [m for m in ranked if m["position"] != "G"][:ELEVEN - len(keepers)]


# ── the sheet ───────────────────────────────────────────────────────────────────────────────────

def accounts(*, packet_id: int | None, data_at: datetime | None, answer: MarketProbsPrivate | None, code_version: str) -> dict[str, Any]:
    """The version of what the seal is made of: the code, the packet, the catalogue of the markets, and the measurement of the lines beside each price."""
    who = None if answer is None else answer.who_plays
    return {"code": code_version, "packet": {"id": packet_id, "as_of": _when(data_at)}, "catalogue": None if answer is None else answer.catalog_version,
            "lines": {"version": measured.VERSION, "measured_at": measured.measured_at()}, "who_plays": None if who is None else {"basis": str(who.basis), "as_of": _when(who.as_of)}}


def whole_sheet(blocks: Mapping[str, Any]) -> dict[str, Any]:
    """The content of a seal in its order. A block nobody could read says so, and is never taken for one with nothing in it."""
    return {b: missing("no_se_pudo_leer") if blocks.get(b) is None else blocks[b] for b in BLOCKS}


def digest(content: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str).encode()).hexdigest()


__all__ = [
    "BLOCKS",
    "VERSION",
    "Line",
    "absences",
    "accounts",
    "chronicle",
    "digest",
    "expects",
    "figures",
    "is_empty",
    "is_missing",
    "likeliest",
    "line_ups",
    "lines",
    "missing",
    "nobody",
    "picks",
    "readings",
    "share",
    "stated",
    "whole",
    "whole_sheet",
]
