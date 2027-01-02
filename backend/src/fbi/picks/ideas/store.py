"""What is kept of the picks born from a reading (IA-635): append-only, in four tables of migration 0215.

A pick is one row, as it was given, and is never touched again: what a later look finds is an event after it, and how it ended is a result after that. How a pick
stands is what its last event says. So a page can tell its whole life with its hours, and nothing that was known after the match can slip into what was said before.

A fifth, ``intel.idea_pick_now``, is written over on every look: the page's figure and the price of each pick as of a quarter of an hour ago at most, for a board to
show without asking the page's figures of twenty matches again. Nothing is decided nor measured with it.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import words
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.prices import Price
from fbi.picks.ideas.reasons import Signal
from fbi.picks.ideas.sheet import Sheet

Event = Literal["publicado", "confirmado", "cambiado", "retirado"]
MovedBy = Literal["pase", "noticia", "alineacion", "cuota", "dato"]
Conn = psycopg.Connection[Any]
STANDING: Final = ("publicado", "confirmado")
"""The events after which a pick stands."""
OF_THE_PRICE: Final = frozenset({"sin_cuota", "pocas_casas", "cuota_vieja", "cuota_atipica", "cuota_baja", "precio_corto", "cifra_atrasada", "condiciones"})
"""The reasons for no pick that come and go with the price: one thing to a reading, which is kept again only when what it says of the match changes."""

LAST_READING_SQL: Final = """
SELECT digest, known_at FROM intel.pick_readings WHERE fixture_id = %(f)s AND version = %(v)s ORDER BY known_at DESC LIMIT 1
"""
INSERT_READING_SQL: Final = """
INSERT INTO intel.pick_readings (fixture_id, version, known_at, kickoff_at, packet_id, data_at, outcome, ideas, digest, code_version)
VALUES (%(f)s, %(v)s, %(at)s, %(kickoff)s, %(packet)s, %(data_at)s, %(outcome)s, %(ideas)s, %(digest)s, %(code)s) RETURNING id
"""
INSERT_PICK_SQL: Final = """
INSERT INTO intel.idea_picks (reading_id, fixture_id, version, idea, family, scope, known_at, kickoff_at, market_key, selection, line, p_page, p_page_at,
                              figure_base, p_houses, houses, odds, second_odds, bookmaker_id, bookmaker, price_at, min_odds, band, strength, content, code_version)
VALUES (%(reading)s, %(f)s, %(v)s, %(idea)s, %(family)s, %(scope)s, %(at)s, %(kickoff)s, %(market)s, %(selection)s, %(line)s, %(page)s, %(page_at)s,
        %(base)s, %(p_houses)s, %(houses)s, %(odds)s, %(second)s, %(bookmaker_id)s, %(bookmaker)s, %(price_at)s, %(least)s, %(band)s, %(strength)s, %(content)s, %(code)s)
ON CONFLICT ON CONSTRAINT idea_picks_once DO NOTHING RETURNING id
"""
INSERT_EVENT_SQL: Final = """
INSERT INTO intel.idea_pick_events (pick_id, at, event, moved_by, reason, p_page, p_houses, odds, houses, price_at, detail, replaced_by)
VALUES (%(pick)s, %(at)s, %(event)s, %(moved_by)s, %(reason)s, %(page)s, %(p_houses)s, %(odds)s, %(houses)s, %(price_at)s, %(detail)s, %(replaced_by)s)
"""
NOW_SQL: Final = """
INSERT INTO intel.idea_pick_now (pick_id, at, p_page, p_houses, odds, bookmaker, houses, price_at)
VALUES (%(pick)s, %(at)s, %(page)s, %(p_houses)s, %(odds)s, %(bookmaker)s, %(houses)s, %(price_at)s)
ON CONFLICT (pick_id) DO UPDATE SET at = EXCLUDED.at, p_page = EXCLUDED.p_page, p_houses = EXCLUDED.p_houses, odds = EXCLUDED.odds, bookmaker = EXCLUDED.bookmaker,
                                    houses = EXCLUDED.houses, price_at = EXCLUDED.price_at
"""
HELD_SQL: Final = """
SELECT p.id, p.fixture_id, p.idea, p.family, p.scope, p.known_at, p.kickoff_at, p.market_key, p.selection, p.line, p.odds, p.min_odds, p.p_page,
       e.event, e.moved_by, e.at AS event_at, e.detail,
       (SELECT count(*) FROM intel.idea_pick_events x WHERE x.pick_id = p.id AND (x.moved_by = 'alineacion' OR x.detail->'lineups' = 'true'::jsonb)) AS with_lineups,
       EXISTS (SELECT 1 FROM intel.idea_pick_now n WHERE n.pick_id = p.id AND n.odds IS NOT NULL AND n.p_page IS NULL) AS unsaid
  FROM intel.idea_picks p
  JOIN LATERAL (SELECT * FROM intel.idea_pick_events e WHERE e.pick_id = p.id ORDER BY e.at DESC, e.id DESC LIMIT 1) e ON true
 WHERE p.fixture_id = %(f)s AND p.version = ANY(%(v)s)
 ORDER BY p.id
"""


@dataclass(frozen=True, slots=True)
class Held:
    """A pick already given and how it stands."""

    id: int
    fixture_id: int
    idea: str
    family: str
    scope: str
    known_at: datetime
    kickoff_at: datetime
    market: str
    selection: str
    line: Decimal
    odds: Decimal
    least: Decimal
    page: float
    event: str
    moved_by: str
    event_at: datetime
    detail: Mapping[str, Any] = field(default_factory=dict)
    with_lineups: bool = False
    """Whether it has been looked at with the official line-ups, or was given with them: then they confirm nothing a quarter of an hour later."""
    unsaid: bool = False
    """Whether the last look found its price and no figure of the page beside it."""

    @property
    def stands(self) -> bool:
        return self.scope == "pick" and self.event in STANDING


def _signal(s: Signal) -> dict[str, Any]:
    return {"code": s.code, "layer": s.layer, "axis": s.axis, "points": s.points, "weight": s.weight, "side": s.side, "ref": s.ref, "confirmed": s.confirmed, "params": _plain(s.params),
            "who": list(s.who)}


def _plain(x: Any) -> Any:
    if isinstance(x, Decimal):
        return float(x)
    if isinstance(x, Mapping):
        return {k: _plain(v) for k, v in x.items()}
    return [_plain(v) for v in x] if isinstance(x, list | tuple) else x


def _price(p: Price | None) -> dict[str, Any] | None:
    return None if p is None else {
        "market": p.market, "selection": p.selection, "line": float(p.line), "odds": float(p.odds), "books": p.books, "page": p.page, "houses": p.houses,
        "behind": None if p.behind is None else round(p.behind, 6),
        "asked_at": p.asked_at.isoformat()}


def as_row(c: Choice) -> dict[str, Any]:
    """One idea of a reading, as it is kept: what speaks for it and against it and what became of it."""
    r = c.reading
    return {"idea": c.idea.name, "outcome": c.outcome, "why_not": c.why_not, "layers_for": list(r.layers_for), "layers_against": list(r.layers_against),
            "looked": sorted(r.looked), "for": [_signal(s) for s in r.speaks_for], "against": [_signal(s) for s in r.speaks_against],
            "price": _price(c.price), "strength": c.strength, "unmet": list(c.unmet), "waits_for": list(c.waits_for)}


def digest_of(choices: Sequence[Choice]) -> str:
    """What a reading says, without what moves by the minute: a price that comes and goes, or a figure a point up, is the same reading.

    Each fact counts as it is TOLD, with its numbers (IA-719). By its code alone a reading stayed as it was first kept while the averages behind it moved, and as each catalogue is kept
    on its own, one page said twice how many goals the chances of two sides were worth and gave two numbers: of the 11 matches of 31 December and 1 January that said it twice, 8 did
    («3,16 goles» for the goals, «3,01» for the shots)."""
    def told(signals: Sequence[Signal]) -> list[tuple[str, str, int, str]]:
        return sorted((s.code, s.side or "", s.weight, words.clause(s)[0]) for s in signals)

    body = [[c.idea.name, "precio" if c.outcome == "pick" or c.why_not in OF_THE_PRICE else c.why_not, told(c.reading.speaks_for), told(c.reading.speaks_against)] for c in choices]
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def outcome_of(choices: Sequence[Choice]) -> str:
    found = {c.outcome for c in choices}
    return "pick" if "pick" in found else "estudio" if "estudio" in found else "sin_pick"


def save_reading(conn: Conn, sheet: Sheet, choices: Sequence[Choice], *, version: str, code_version: str, force: bool = False) -> int | None:
    """Keeps what a look says of the ideas of one catalogue when it is not what the last one said (``force``: anyway, for a pick that is given with it); its id, or None."""
    digest = digest_of(choices)
    last = conn.execute(LAST_READING_SQL, {"f": sheet.fixture_id, "v": version}).fetchone()
    if last is not None and not force and last[0] == digest:
        return None
    row = conn.execute(INSERT_READING_SQL, {
        "f": sheet.fixture_id, "v": version, "at": sheet.at, "kickoff": sheet.kickoff_at, "packet": sheet.packet_id, "data_at": sheet.data_at,
        "outcome": outcome_of(choices), "ideas": Jsonb([as_row(c) for c in choices]), "digest": digest, "code": code_version}).fetchone()
    return None if row is None else int(row[0])


def give(conn: Conn, reading_id: int, c: Choice, sheet: Sheet, content: Mapping[str, Any], *, code_version: str, detail: Mapping[str, Any]) -> int | None:
    """Keeps a pick as it is given, and its first event; its id, or None when this idea of the match already had one."""
    p = c.price
    assert p is not None and p.page is not None and p.page_at is not None and p.least is not None and c.outcome in ("pick", "estudio")
    row = conn.execute(INSERT_PICK_SQL, {
        "reading": reading_id, "f": sheet.fixture_id, "v": c.idea.version, "idea": c.idea.name, "family": c.idea.family, "scope": c.outcome, "at": sheet.at,
        "kickoff": sheet.kickoff_at, "market": p.market, "selection": p.selection, "line": p.line, "page": round(p.page, 6), "page_at": p.page_at, "base": p.base,
        "p_houses": None if p.houses is None else round(p.houses, 6), "houses": p.books, "odds": p.odds, "second": p.second, "bookmaker_id": p.bookmaker_id,
        "bookmaker": p.bookmaker, "price_at": p.asked_at, "least": p.least, "band": c.band, "strength": c.strength, "content": Jsonb(dict(content)),
        "code": code_version}).fetchone()
    if row is None:
        return None
    add_event(conn, int(row[0]), at=sheet.at, event="publicado", moved_by="pase", price=p, detail=detail)
    return int(row[0])


def add_event(conn: Conn, pick_id: int, *, at: datetime, event: Event, moved_by: MovedBy, reason: str | None = None, price: Price | None = None,
              detail: Mapping[str, Any] | None = None, replaced_by: int | None = None) -> None:
    conn.execute(INSERT_EVENT_SQL, {
        "pick": pick_id, "at": at, "event": event, "moved_by": moved_by, "reason": reason, "page": None if price is None or price.page is None else round(price.page, 6),
        "p_houses": None if price is None or price.houses is None else round(price.houses, 6), "odds": None if price is None else price.odds,
        "houses": None if price is None else price.books, "price_at": None if price is None else price.asked_at, "detail": Jsonb(dict(detail or {})),
        "replaced_by": replaced_by})


def say_now(conn: Conn, pick_id: int, price: Price | None, *, at: datetime) -> None:
    """The figure and the price of a pick at this look, over those of the last one. Without a price: nobody prices it now."""
    conn.execute(NOW_SQL, {
        "pick": pick_id, "at": at, "page": None if price is None or price.page is None else round(price.page, 6),
        "p_houses": None if price is None or price.houses is None else round(price.houses, 6), "odds": None if price is None else price.odds,
        "bookmaker": None if price is None else price.bookmaker, "houses": None if price is None else price.books, "price_at": None if price is None else price.asked_at})


def held(conn: Conn, fixture_id: int) -> list[Held]:
    """The picks already given of a match, each with how it stands."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(HELD_SQL, {"f": fixture_id, "v": list(cat.GIVEN)})
        return [Held(id=int(r["id"]), fixture_id=int(r["fixture_id"]), idea=str(r["idea"]), family=str(r["family"]), scope=str(r["scope"]), known_at=r["known_at"],
                     kickoff_at=r["kickoff_at"], market=str(r["market_key"]), selection=str(r["selection"]), line=Decimal(r["line"]), odds=Decimal(r["odds"]),
                     least=Decimal(r["min_odds"]), page=float(r["p_page"]), event=str(r["event"]), moved_by=str(r["moved_by"]), event_at=r["event_at"],
                     detail=r["detail"] or {}, with_lineups=int(r["with_lineups"]) > 0, unsaid=bool(r["unsaid"])) for r in cur.fetchall()]
