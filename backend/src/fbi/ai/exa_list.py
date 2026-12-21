"""The list of absences Exa writes itself, in SHADOW (IA-486; the owner's order of 18-dec-2026: «Exa le da a Claude ya las noticias resumidas»).

WHY. The LAB of 18-dec-2026 (30 matches already played, scored against the confirmed matchday squad; ``docs/owner/IA_481_...``) asked Exa
for the same match in five ways. The one that found most was a ``deep`` search whose answer is a list Exa writes from the pages it read
(``outputSchema``), with no reader model: 173 absences that were true against 116 of the search of that day, and 1 match of 30 with none
against 9. It was not turned on: every piece of news a reader is told needs its source and its date (``fbi.analyst.provenance``), and
what reads the web for a reader passes the extractor's own tests (``fbi.ai.battery``). Before any of that is built, this module measures
the list on live matches, where the replay could not: hours before kick-off, with the pages of the day.

WHAT IT DOES. With ``FBI_EXA_LIST=shadow``, the ``pre`` pass of a match of level A also asks Exa for the list - once per match and
bucket - and keeps what came back (each player, side and status, with the sources Exa grounds it on) in the research cache (scope
``search``, key ``exa-list:<fixture>:<bucket>``, ``TTL``). NOTHING reads it: no evidence is stored, no packet, chronicle, pick or page
sees it. ``scripts.ia_exa_list`` compares it, once the match is played, with the confirmed squad and with what the extractor found.

The search is paid from Exa's own envelope, after the reserve of the priority competitions (``EXA_RESERVE``), and recorded in the ledger
at what Exa says it cost. A failure of any kind is counted and never stops the pass. Off (the default), nothing here runs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import httpx
import psycopg
from psycopg.rows import dict_row

from fbi.ai import cache
from fbi.ai.budget_v3 import EXA_RESERVE, exa_budget
from fbi.ai.collectors import FIXTURE_SQL, LATE_WINDOW, queries_for
from fbi.ai.config import AiSettings
from fbi.ai.usage import UsageLedger
from fbi.analyst.search import EXA_URL, SearchPlan, body_of
from fbi.core.env import environment

VERSION: Final = "exa-list-v1"
SWITCH: Final = "FBI_EXA_LIST"
SCOPE: Final = "search"
TTL: Final = timedelta(days=7)
PRICE: Final = Decimal("0.012")
"""What a ``deep`` search is recorded at when Exa's answer does not say its cost (Exa's price list, read 18-dec-2026)."""
MAX_ITEMS: Final = 40
STATUSES: Final = frozenset({"out", "doubtful"})
SCHEMA: Final[dict[str, Any]] = {
    "type": "object", "required": ["absences"],
    "properties": {"absences": {"type": "array", "items": {
        "type": "object", "required": ["player", "side", "status"],
        "properties": {"player": {"type": "string"}, "side": {"type": "string", "enum": ["home", "away"]},
                       "status": {"type": "string", "enum": ["out", "doubtful"]}, "reason": {"type": "string"}}}}}}
PROMPT: Final = ("Match: {home} (home) vs {away} (away), {day}. List only players that a source explicitly reports as injured, suspended, "
                 "doubtful or left out of the squad FOR THIS MATCH. Never infer; an empty list is a valid answer.")


def mode(env: dict[str, str] | None = None) -> str:
    word = ((env if env is not None else environment()).get(SWITCH) or "").strip().lower()
    return "shadow" if word == "shadow" else "off"


def key_of(fixture_id: int, bucket: str) -> str:
    return f"exa-list:{fixture_id}:{bucket}"


def request_body(query: str, *, home: str, away: str, kickoff: datetime, at: datetime) -> dict[str, Any]:
    """What is sent to Exa (pure): the match's own level-1 query as a ``deep`` search, with the list's schema and its instruction."""
    body = body_of(query, at=at, days=7, plan=SearchPlan(name="deep-list", type="deep", content="highlights"))
    body["outputSchema"] = SCHEMA
    body["systemPrompt"] = PROMPT.format(home=home[:80], away=away[:80], day=f"{kickoff:%Y-%m-%d}")
    return body


@dataclass(frozen=True, slots=True)
class Listed:
    items: tuple[dict[str, Any], ...]
    """Each: player, side (home | away), status (out | doubtful), reason (or None) and the sources Exa grounds it on (urls)."""
    results: int
    cost_usd: Decimal
    priced_by_exa: bool


def parse(data: Any) -> Listed | None:
    """The list of an answer of Exa (pure), each item checked on its own: one outside the schema is dropped. None when the answer has no
    list at all. The sources of an item are the citations Exa gives for its fields (``output.grounding``), http(s) alone."""
    if not isinstance(data, dict):
        return None
    output = data.get("output")
    content = output.get("content") if isinstance(output, dict) else None
    raw = content.get("absences") if isinstance(content, dict) else None
    if not isinstance(raw, list):
        return None
    grounding = output.get("grounding") if isinstance(output, dict) else None
    cited: dict[int, list[str]] = {}
    for g in grounding if isinstance(grounding, list) else []:
        field = str(g.get("field") or "") if isinstance(g, dict) else ""
        if not field.startswith("absences["):
            continue
        try:
            index = int(field[len("absences["):].split("]", 1)[0])
        except ValueError:
            continue
        for c in g.get("citations") or []:
            url = str(c.get("url") or "") if isinstance(c, dict) else ""
            if url.startswith(("http://", "https://")) and url not in cited.setdefault(index, []):
                cited[index].append(url[:600])
    items: list[dict[str, Any]] = []
    for i, x in enumerate(raw):
        if not isinstance(x, dict) or x.get("side") not in ("home", "away") or x.get("status") not in STATUSES:
            continue
        player = str(x.get("player") or "").strip()
        if not 2 <= len(player) <= 80:
            continue
        reason = str(x.get("reason") or "").strip()[:200] or None
        items.append({"player": player, "side": x["side"], "status": x["status"], "reason": reason, "sources": cited.get(i, [])[:5]})
        if len(items) >= MAX_ITEMS:
            break
    total = (data.get("costDollars") or {}).get("total") if isinstance(data.get("costDollars"), dict) else None
    priced = isinstance(total, (int, float)) and not isinstance(total, bool)
    results = data.get("results")
    return Listed(tuple(items), len(results) if isinstance(results, list) else 0, Decimal(str(total)) if priced else PRICE, priced)


def shadow(conn: psycopg.Connection[Any], settings: AiSettings, fixture_id: int, *, at: datetime, ledger: UsageLedger | None = None,
           transport: httpx.BaseTransport | None = None) -> str:
    """Ask Exa for the list of one match and keep it, in shadow. Returns what happened, one word: ``off``, ``not_configured``, ``cached``
    (already kept for this bucket), ``budget_exa``, ``failed``, ``invalid`` or ``kept``. Never raises for Exa's failure."""
    if mode() != "shadow":
        return "off"
    key = environment().get("EXA_API_KEY")
    if settings.search != "exa" or not key:
        return "not_configured"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURE_SQL, {"fixture": fixture_id})
        f = cur.fetchone()
    if f is None:
        return "failed"
    bucket = "late" if f["kickoff_at"] - at <= LATE_WINDOW else "early"
    cache_key = key_of(fixture_id, bucket)
    if cache.peek(conn, SCOPE, cache_key, at=at) is not None:
        return "cached"
    if not exa_budget(conn, at=at, settings=settings, keep=EXA_RESERVE).allowed:
        return "budget_exa"
    query = queries_for(f["home_name"], f["away_name"], f["kickoff_at"], f.get("country"), f.get("competition"), levels=(1,))[0]
    body = request_body(query, home=str(f["home_name"]), away=str(f["away_name"]), kickoff=f["kickoff_at"], at=at)
    ledger = ledger or UsageLedger()
    try:
        with httpx.Client(timeout=90.0, transport=transport) as client:
            r = client.post(EXA_URL, headers={"x-api-key": key, "content-type": "application/json"}, json=body)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        listed = parse(r.json())
    except Exception as exc:  # an outage of Exa: recorded, free, the pass goes on
        ledger.record(at=at, purpose="web_search", tier="search", provider="exa", model="exa-deep-list", usage=None, cost=Decimal(0),
                      status="failed", fixture_id=fixture_id, input_hash=cache_key, prompt_version=VERSION,
                      error=f"exa list failed: {type(exc).__name__}")
        return "failed"
    cost = PRICE if listed is None else listed.cost_usd
    ledger.record(at=at, purpose="web_search", tier="search", provider="exa", model="exa-deep-list", usage=None, cost=cost, status="ok",
                  fixture_id=fixture_id, input_hash=cache_key, prompt_version=VERSION)
    if listed is None:
        return "invalid"
    cache.put(conn, SCOPE, cache_key, {"version": VERSION, "fixture_id": fixture_id, "bucket": bucket, "at": at.isoformat(), "query": query,
                                       "results": listed.results, "cost_usd": str(listed.cost_usd), "priced_by_exa": listed.priced_by_exa,
                                       "items": list(listed.items)}, at=at, ttl=TTL)
    return "kept"


__all__ = ["MAX_ITEMS", "PRICE", "PROMPT", "SCHEMA", "SCOPE", "STATUSES", "SWITCH", "TTL", "VERSION", "Listed", "key_of", "mode", "parse",
           "request_body", "shadow"]
