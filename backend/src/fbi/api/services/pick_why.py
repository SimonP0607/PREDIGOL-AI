"""The short «why» of a pick on its card, and the rule «without a why there is no pick» (IA-270, second audit C-01 and C-18). Reading only.

WHY. The audit read the reasons Picks and Inicio give: figures of the model against the market. A difference with the market is not a reason
(the same audit measured that above 20 points the market was right and the model wrong, IA-270 part one). The reason of a pick is a football
fact with its sample, and what weighs against it: ``fbi.picks.why.why_short_of`` over the explanation kept BEFORE the match
(``ai.pick_explanations``, IA-254). One source: the same sentence on the card, on Inicio and on each leg of a parlay.

SWITCH ``FBI_PICK_WHY``: ``off`` (default, and any other word) - nothing is read; ``shadow`` - each card carries ``why`` (the sentence, or
none, with the verdict of its explanation) and the board counts the picks that would fall; ``on`` - a pick whose explanation says
``sin_respaldo`` (no football fact in its favour) is not shown as a pick, not even in evaluation. A pick whose explanation was not kept yet is
shown with ``why.verdict = null``: the rule judges what it can read, never what it cannot. IA-277: in ``shadow`` only the owner's preview
carries any of it - a reader's card is unchanged until ``on`` (a shadow is never shown to a reader).

IA-276 (C-21), under the same switch: each card also carries the news of its match and what each says to the selection - ``confirma``,
``riesgo`` or ``contexto`` (``fbi.picks.news_link``) - with its level; an empty list is «sin noticias».
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping
from datetime import datetime
from decimal import Decimal
from typing import Any, Final, Literal

from fbi.ai import untrusted
from fbi.ai.gates import typed_visible
from fbi.ai.news_certainty import before_sql
from fbi.ai.outlet_sources import name_of
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.services.news import own_summary
from fbi.picks import news_link
from fbi.picks.why import CODES, SIN_RESPALDO, full_of, why_short_of

SWITCH: Final = "FBI_PICK_WHY"
VERSION: Final = "pick-why-v1"
Mode = Literal["off", "shadow", "on"]

EXISTS_SQL: Final = "SELECT to_regclass('ai.pick_explanations') IS NOT NULL AS ok"
KEPT_SQL: Final = """
SELECT DISTINCT ON (q.fixture_id, q.market_key, q.selection, q.line) q.fixture_id, q.market_key, q.selection, q.line, e.pick_id, e.verdict,
       e.explanation, e.built_at, th.name AS home, ta.name AS away,
       (SELECT coalesce(sum(CASE WHEN d.value->>'facts' ~ '^[0-9]+$' THEN (d.value->>'facts')::int ELSE 0 END), 0)
          FROM jsonb_each(CASE WHEN jsonb_typeof(e.notes->'documents') = 'object' THEN e.notes->'documents' ELSE '{}'::jsonb END) d)
         AS statistics
  FROM ai.pick_explanations e JOIN picks.picks q ON q.id = e.pick_id
  JOIN core.fixtures f ON f.id = q.fixture_id JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE q.fixture_id = ANY(%(fixtures)s)
 ORDER BY q.fixture_id, q.market_key, q.selection, q.line, (e.pick_id = ANY(%(ids)s)) DESC, e.built_at DESC
"""
"""IA-277: the newest explanation kept for the SAME SELECTION (match, market, selection, line) - the card's own pick's first. The board shows
one card per selection, whose newest pick changes every hour in evaluation; the explanation is about the selection, built before its match."""
NEWS_SQL: Final = """
SELECT e.id, e.fixture_id, e.kind, e.status, """ + before_sql("e") + """ AS status_before, e.claim, e.source_name, e.origin,
       e.attributes->>'result_title' AS title, e.attributes->>'assertion' AS assertion,
       coalesce(e.side, CASE WHEN e.team_id = f.home_team_id THEN 'home' WHEN e.team_id = f.away_team_id THEN 'away' END) AS side
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
 WHERE e.fixture_id = ANY(%(fixtures)s) AND e.status IN ('CONFIRMED', 'PROBABLE', 'RUMOR', 'CONTRADICTORY')
   AND e.origin IN ('web', 'provider') AND (e.subject_type IS NULL OR %(typed)s) AND (e.fresh_until IS NULL OR e.fresh_until > %(at)s)
   AND NOT (e.attributes ? 'news_type')
 ORDER BY e.fixture_id, e.id DESC
"""
"""IA-276 (C-21): the news of the cards' matches a reader may be told - verified enough, not outdated, from the web or the provider (never
an owner's note), and a claim of research v2 only while it is ``on`` (``fbi.ai.gates.typed_visible``). IA-477: with what each asserts
(``attributes.assertion``), so that a player who is back is not read as a risk for his side (``fbi.picks.news_link``, v2). IA-554: with
the status the rules before the measured record of a source give it (``status_before``), which is the one the decision still counts
(``linked``). IA-555: without what the reader of the news wrote (``attributes.news_type``) - the card of a pick shows at most
``MAX_NEWS`` of them, newest first, and the pick of the day by argument weighs every one (IA-477): a coach's statement would take the
place of an absence on the card and be one more piece of news to weigh, and neither has been measured (the owner's seventh axis)."""
MAX_NEWS: Final = 6


def mode(env: Mapping[str, str] | None = None) -> Mode:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"  # type: ignore[return-value]


Card = tuple[int, int, str, str, Any]
"""(pick id, match, market, selection, line) of a card."""


def data_at(explanation: Mapping[str, Any], built_at: Any) -> datetime | None:
    """The moment of the data a kept explanation was written with: the pick's data cut-off as the explanation's audit states it, else
    when the pick was decided, else when the explanation was built. Pure."""
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    chosen = next((s for s in (parts.get("auditoria") or {}).get("statements") or [] if s.get("code") == "elegido"), None)
    raw = (chosen or {}).get("params")
    params: Mapping[str, Any] = raw if isinstance(raw, Mapping) else {}
    for key in ("data_cutoff", "decided_at"):
        try:
            return datetime.fromisoformat(str(params[key]))
        except (KeyError, TypeError, ValueError):
            continue
    return built_at if isinstance(built_at, datetime) else None


def kept(conn: Conn, cards: Iterable[Card]) -> dict[int, dict[str, Any]]:
    """For each card whose selection has an explanation kept before its match: ``{verdict, es, en, facts, against}`` (es/en None without
    a why), by the card's pick id. IA-541: with a why, also ``full`` - the whole justification of the pick as its match draws it
    (``fbi.picks.why.full_of``, UX-431's ``PickWhy.full``): the same explanation told in full, with the names the plan was built with
    and the moment of its data (``data_at``). ``told`` puts it in the answer of one match and leaves a list its mark."""
    wanted = list(cards)
    if not wanted:
        return {}
    there = fetch_one(conn, EXISTS_SQL)
    if not (there and there["ok"]):
        return {}
    rows = fetch_all(conn, KEPT_SQL, {"fixtures": sorted({int(c[1]) for c in wanted}), "ids": sorted({int(c[0]) for c in wanted})})
    by_key = {(int(r["fixture_id"]), str(r["market_key"]), str(r["selection"]), Decimal(r["line"])): r for r in rows}
    out: dict[int, dict[str, Any]] = {}
    for pick_id, fixture, market, selection, line in wanted:
        r = by_key.get((int(fixture), str(market), str(selection), Decimal(line)))
        if r is None:
            continue
        explanation = r["explanation"] or {}
        why = why_short_of(explanation)
        out[int(pick_id)] = {"verdict": r["verdict"], "es": None if why is None else why["es"], "en": None if why is None else why["en"],
                             "facts": [] if why is None else why["facts"], "against": False if why is None else why["against"],
                             "no_statistics": int(r.get("statistics") or 0) == 0}
        sentences = None if why is None else full_of(explanation, market_key=str(market), selection=str(selection), line=float(line),
                                                     home=str(r["home"]), away=str(r["away"]))
        if sentences:
            out[int(pick_id)]["full"] = {"data_at": data_at(explanation, r.get("built_at")), "sentences": sentences}
    return out


def told(why: Mapping[str, Any] | None, *, match: bool) -> dict[str, Any]:
    """UX-431: a kept why as an answer carries it. The answer of one match (``match``) takes the whole justification (``full``); a list, only
    the mark that there is one (``has_full``): some 110 words in two languages for each of hundreds of selections are not a list's. Pure."""
    out: dict[str, Any] = {"verdict": None} if why is None else dict(why)
    full = out.pop("full", None)
    if full is not None:
        out["has_full"] = True
        if match:
            out["full"] = full
    return out


def news_of(conn: Conn, fixture_ids: Iterable[int], *, at: Any, limit: int | None = MAX_NEWS) -> dict[int, list[dict[str, Any]]]:
    """IA-276 (C-21): each match's news, newest first, at most ``limit`` (a card shows ``MAX_NEWS``; None: every one - IA-477, the rule of
    the pick of the day judges them all); empty for a match without any."""
    ids = sorted({int(i) for i in fixture_ids})
    out: dict[int, list[dict[str, Any]]] = {i: [] for i in ids}
    if not ids:
        return out
    for r in fetch_all(conn, NEWS_SQL, {"fixtures": ids, "at": at, "typed": typed_visible(conn)}):
        got = out[int(r["fixture_id"])]
        if limit is None or len(got) < limit:
            got.append(r)
    return out


BARE_DOMAIN: Final = re.compile(
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|info|bet|io|co|es|me|ly|app|xyz|top|club|site|online|link|vip|biz|tv)\b", re.I)
"""A web address written without ``http``/``www.`` (``apuestas-ya.com``): ``own_summary`` lets it through; a card never shows it."""


def shown_claim(r: Mapping[str, Any]) -> str | None:
    """SEG-010 (H-NEW-01): the sentence a card may show for a piece of news, or None (the news is not shown). The provider's line is
    written by PrediGol's own code from the provider's fields (``fbi.ai.collectors.collect_provider``); anything else - the ``claim`` the
    web extractor wrote reading untrusted web text, whatever its version - goes through the same filter as the match's news card
    (``news.own_summary``): out when it carries a link, does not read as Spanish or repeats the source's title - and, on the card of a paid pick, also when it
    names a bare web address (``BARE_DOMAIN``) or reads like an order (``fbi.ai.untrusted.instruction_like``: «apuesta segura», «ignora las
    instrucciones»). Pure."""
    if r.get("origin") == "provider":
        return str(r["claim"])[:300]
    text = own_summary(None if r.get("claim") is None else str(r["claim"]), r.get("title"))
    if text is None or BARE_DOMAIN.search(text) or untrusted.instruction_like(text):
        return None
    return text[:300]


def linked(market_key: str, selection: str, items: Iterable[Mapping[str, Any]], *, card: bool = False) -> list[dict[str, Any]]:
    """The news of a match as they bear on THIS selection (``fbi.picks.news_link``), risks first.

    ``card=True`` is what a reader's card SHOWS (SEG-010, H-NEW-01): a piece of news whose sentence may not be shown (``shown_claim``)
    is left out, never shown as the source wrote it. ``card=False`` (the default) is what the decision READS - the pick of the day by
    argument (``fbi.picks.argued``, IA-477) weighs every piece of news of the match, whatever language its sentence is in: a filter
    meant for the screen must not change which selections are chosen.

    IA-554: the level a card SHOWS is the item's status - how sure a reader is told it is, by the measured record of its source; the
    level the decision READS is the status the rules before it give (``status_before``, ``fbi.ai.news_certainty.before``): what a pick
    should count of the record is the owner's seventh axis, measured, and until then no selection is chosen or dropped by it."""
    out: list[dict[str, Any]] = []
    for r in items:
        claim = shown_claim(r) if card else str(r["claim"])[:300]
        if claim is None:
            continue
        out.append({"evidence_id": int(r["id"]),
                    "relation": news_link.relation(market_key, selection, news_side=r["side"], kind=str(r["kind"]),
                                                   assertion=r.get("assertion")),
                    "level": news_link.LEVEL[str(r["status"] if card else r.get("status_before") or r["status"])],
                    "side": r["side"], "kind": r["kind"], "claim": claim,
                    "source": (name_of(r["source_name"]) if card else None) or r["source_name"]})
    order = {"riesgo": 0, "confirma": 1, "contexto": 2}
    return sorted(out, key=lambda n: order[n["relation"]])


SAMPLE_SQL: Final = """
SELECT e.pick_id, e.fixture_id, e.verdict, e.built_at, e.explanation, q.market_key, q.selection, q.line
  FROM ai.pick_explanations e JOIN picks.picks q ON q.id = e.pick_id
 ORDER BY e.built_at DESC, e.pick_id DESC LIMIT %(n)s
"""
def _draw_sign(market_key: str, selection: str, line: float) -> int:
    """IA-286: what a side drawing MORE than its league says of a selection that backs one side - against a win (1X2, a handicap the side
    gives), in favour of not losing (double chance, a handicap the side receives); nothing on a level handicap."""
    if market_key == "DC":
        return 1
    if market_key == "AH":
        return 0 if line == 0 else (-1 if line < 0 else 1)
    return -1


def _favours(market_key: str, selection: str, line: float, subject: Any, key: str, direction: Any) -> bool:
    """For a selection that backs one side: whether a result trend (whose, what, against the league) is in its favour."""
    rel = {("chosen", "win"): 1, ("chosen", "loss"): -1, ("rival", "win"): -1, ("rival", "loss"): 1}.get((str(subject), key), 0)
    if key == "draw" and subject in ("chosen", "rival"):
        rel = _draw_sign(market_key, selection, line)
    sign = {"mas_que_la_liga": 1, "menos_que_la_liga": -1}.get(str(direction), 0)
    return rel * sign > 0


def defects(explanation: Mapping[str, Any], market_key: str, selection: str, line: float = 0.0) -> list[str]:
    """IA-277 (C-01): what is wrong with a kept explanation's why as a reader would read it. ``codigo`` (a code no reader reads),
    ``sin_sujeto`` (a fact of one side, for a selection that backs a side, that does not say whose it is), ``sentido_invertido`` (a fact in
    favour whose own figures point against: the defect UX saw), ``sin_porque`` (nothing in favour). Pure."""
    out: list[str] = []
    why = why_short_of(explanation)
    if why is None:
        return ["sin_porque"]
    if CODES.search(why["es"]) or CODES.search(why["en"]):
        out.append("codigo")
    side_pick = news_link.backed_side(market_key, selection) is not None
    parts = {str(p.get("code")): p for p in explanation.get("parts") or [] if isinstance(p, Mapping)}
    for st in (parts.get("fundamento") or {}).get("statements") or []:
        params = st.get("params") if isinstance(st.get("params"), Mapping) else {}
        if st.get("code") != "hecho_a_favor" or not params.get("key"):
            continue
        if side_pick and params.get("side") in ("home", "away") and params.get("subject") not in ("chosen", "rival"):
            out.append("sin_sujeto")
        key = str(params.get("key"))
        if side_pick and key in ("win", "draw", "loss") and \
                not _favours(market_key, selection, line, params.get("subject"), key, params.get("direction")):
            out.append("sentido_invertido")
    if side_pick and not any((st.get("params") or {}).get("key") for st in (parts.get("fundamento") or {}).get("statements") or []):
        out.append("sin_cifras")  # a row kept before IA-277: its sentence cannot say whose the fact is
    return sorted(set(out))


def sample(conn: Conn, *, n: int = 50) -> dict[str, Any]:
    """The newest ``n`` kept explanations with the why a reader would read and its defects, and the whys repeated word for word across
    different selections (a generic line). For the owner's review before ``FBI_PICK_WHY`` goes beyond shadow. Reading only."""
    there = fetch_one(conn, EXISTS_SQL)
    if not (there and there["ok"]):
        return {"version": VERSION, "available": False, "items": [], "totals": {}}
    rows = fetch_all(conn, SAMPLE_SQL, {"n": n})
    items = []
    for r in rows:
        why = why_short_of(r["explanation"] or {})
        items.append({"pick_id": r["pick_id"], "fixture_id": r["fixture_id"], "market_key": r["market_key"], "selection": r["selection"],
                      "line": r["line"], "verdict": r["verdict"], "built_at": r["built_at"], "why": why,
                      "defects": defects(r["explanation"] or {}, str(r["market_key"]), str(r["selection"]), float(r["line"] or 0))})
    seen: dict[str, set[tuple[Any, ...]]] = {}
    for it in items:
        if it["why"]:
            seen.setdefault(it["why"]["es"], set()).add((it["fixture_id"], it["market_key"], it["selection"], str(it["line"])))
    repeated = {text for text, keys in seen.items() if len(keys) > 1}
    for it in items:
        if it["why"] and it["why"]["es"] in repeated:
            it["defects"] = sorted({*it["defects"], "repetido"})
    totals: dict[str, int] = {"items": len(items), "with_why": sum(1 for i in items if i["why"]), "clean": sum(1 for i in items if not i["defects"])}
    for it in items:
        for d in it["defects"]:
            totals[d] = totals.get(d, 0) + 1
    return {"version": VERSION, "available": True, "totals": totals, "items": items}


def falls(why: Mapping[str, Any] | None) -> bool:
    """Whether the rule «without a why there is no pick» takes this pick out: its kept explanation says nothing backs it.

    IA-296 (owner, 5-dic-2026: no valid selection may disappear for a gap of the data): «sin respaldo» takes a pick out only when the
    explanation HAD statistics to read and none backs the selection. Without any usable statistic - a document computed after the cut-off,
    too few matches, no league reference: 317 of the 1,506 «sin respaldo» of 12 hours of production - nothing was judged, and the pick stays
    with ``no_statistics`` (the card says that the data are not enough, never that nothing backs it)."""
    return why is not None and why.get("verdict") == SIN_RESPALDO and not why.get("no_statistics")


__all__ = ["MAX_NEWS", "SWITCH", "VERSION", "defects", "falls", "kept", "linked", "mode", "news_of", "sample", "told"]
