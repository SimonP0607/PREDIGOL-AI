"""How complete the facts of a window are under the one schema of a context fact (plan RP-4.1, ``context-fact-v1``): by kind, by category and by
attribute. Pure over the grouped rows ``value_sheet_readers.fact_rows`` reads; it decides and changes nothing.

Two groups are counted apart and never added together: the facts WRITTEN UNDER THE SCHEMA (``fact_schema`` set: the database refuses an incomplete one,
so they are complete by construction and the count says how many there are) and the facts written before (``fact_schema`` NULL: left as they are, and
counted by which of the seven attributes they happen to have, so that nobody reads a share of them as a failure of the schema). The acceptance of the
piece is about the first group: 100 % of the new facts complete, which ``complete_share`` states over the facts that DECLARE the schema and the
attributes they actually have.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from itertools import groupby
from typing import Any, Final

from fbi.ai import evidence, fact_writer, factor_schema

VERSION: Final = "context-fact-counts-v1"
WEB_PREVIEW_VERSION: Final = "web-fact-preview-v1"


def _has_all(row: Mapping[str, Any]) -> bool:
    """A grouped row has the attributes the database checks (source, date, entity, validity, side): the state always exists."""
    return bool(row["has_source"] and row["has_date"] and row["has_entity"] and row["has_validity"] and row["side"] is not None)


def report(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """The counts of a window: new facts (by kind and category), the facts of before, and the share of the new ones that are complete."""
    new_kind: Counter[str] = Counter()
    new_category: Counter[str] = Counter()
    old_kind: Counter[str] = Counter()
    old_category: Counter[str] = Counter()
    new_total = new_complete = old_total = old_with_all = 0
    for r in rows:
        n = int(r["n"])
        category = factor_schema.category_of(r["status"], str(r["origin"]), r["source_tier"], r.get("certainty")) or "sin_categoria"
        if r["fact_schema"] is not None:
            new_total += n
            new_complete += n if _has_all(r) else 0
            new_kind[str(r["kind"])] += n
            new_category[category] += n
        else:
            old_total += n
            old_with_all += n if _has_all(r) else 0
            old_kind[str(r["kind"])] += n
            old_category[category] += n
    return {
        "version": VERSION, "schema": factor_schema.VERSION,
        "new": {"facts": new_total, "complete": new_complete, "complete_share": None if not new_total else new_complete / new_total,
                "by_kind": dict(sorted(new_kind.items())), "by_category": dict(sorted(new_category.items()))},
        "before": {"facts": old_total, "with_all_attributes": old_with_all,
                   "by_kind": dict(sorted(old_kind.items())), "by_category": dict(sorted(old_category.items()))},
        "new_kinds_seen": sorted(set(new_kind) & set(factor_schema.NEW_KINDS)),
        "new_kinds_missing": sorted(set(factor_schema.NEW_KINDS) - set(new_kind)),
    }


def lines(doc: Mapping[str, Any]) -> list[str]:
    """The report in Spanish."""
    new, old = doc["new"], doc["before"]
    share = "sin hechos nuevos" if new["complete_share"] is None else f"{new['complete_share']:.0%} completos"
    cats = ", ".join(f"{k} {v}" for k, v in new["by_category"].items()) or "ninguna"
    kinds = ", ".join(f"{k} {v}" for k, v in new["by_kind"].items()) or "ninguno"
    old_cats = ", ".join(f"{k} {v}" for k, v in old["by_category"].items()) or "ninguna"
    return [
        f"Hechos de contexto ({doc['schema']})",
        f"Escritos con el esquema único: {new['facts']} ({share}); por tipo: {kinds}; por categoría: {cats}",
        f"Escritos antes: {old['facts']} (con los atributos que revisa la base: {old['with_all_attributes']}); por categoría: {old_cats}",
        "Tipos nuevos sin ningún hecho: " + (", ".join(doc["new_kinds_missing"]) or "ninguno"),
    ]


# ── the web writer of v1, before it is switched on (RP-4.1, IA-241) ───────────────────────────────────────────────────────────

_GIVEN: Final = datetime(2000, 1, 1, tzinfo=UTC)
"""A stand-in for an attribute the row has or the collector always gives: the rule asks whether it is there, never what it says."""


def web_missing(row: Mapping[str, Any]) -> list[str]:
    """The attributes of the schema a stored web row of v1 would lack, by the schema's own rule (``factor_schema.missing``) over the view the
    writer itself checks. The collector of the web always gives the entity (the match and the team), the validity (the kick-off), the side and
    the words; the source's name, its address and its date are the row's own."""
    as_written = evidence.EvidenceIn(
        fixture_id=0, team_id=0, kind=str(row["kind"]), claim="given", origin="web", source_name="given" if row["has_source"] else "",
        retrieved_at=_GIVEN, story_key="", source_url="given" if row["has_address"] else None, published_at=_GIVEN if row["has_date"] else None,
        fresh_until=_GIVEN, side="home", fact_schema=factor_schema.VERSION)
    return factor_schema.missing(as_written.fact_view())


def _walk(story: list[Mapping[str, Any]], *, extractor: str, since_ever: bool) -> tuple[Counter[str], int]:
    """One story, row by row in the order it was written: how the writer would have decided each plain row v1's extractor wrote inside the
    window. ``since_ever``: the rows of before the window are decided too (the switch on since ever); otherwise they are rows from before the
    schema (the switch turned on at the start of the window). Returns the outcomes and how many of the ``old_story`` ones are of a story that had
    rows before the window."""
    under = 0
    outcomes: Counter[str] = Counter()
    for before, r in enumerate(story):  # ``before``: the rows the story already had when this one was written
        ours = r["fact_schema"] is None and r["extract_version"] == extractor
        if r["fact_schema"] is not None:
            under += 1  # written under the schema already: it is what it is
        elif ours and (r["in_window"] or since_ever):
            how = fact_writer.decide(evidence.state_of(before, under), complete=not web_missing(r))
            under += int(how in fact_writer.UNDER_SCHEMA)
            if r["in_window"]:
                outcomes[how] += 1
    had_before = any(not r["in_window"] for r in story)
    return outcomes, outcomes["old_story"] if had_before else 0


def web_preview(rows: Iterable[Mapping[str, Any]], *, extractor: str) -> dict[str, Any]:
    """What ``fbi.ai.fact_writer`` would have done with the web facts v1 already stored, had its switch been on (pure; over
    ``value_sheet_readers.web_story_rows``: whole stories, in the order they were written).

    Only the plain rows of v1's extractor (``extractor``) inside the window are judged. A row already under the schema and a row another writer
    left on v1's path (the quarantined extractor) are counted apart: they are part of their story - they make it what it is - and the writer
    would not have decided them. Two readings, never added together:

    * ``on_at_window_start``: the switch turned on when the window starts. Every story that already had a row is a story from before.
    * ``on_since_ever``: the rows of before the window decided by the same rule. It is what the window would look like once the stories of
      before the switch have ended.

    A stored row is one content: the same words read twice are one row, so no outcome here is ``already_stored``."""
    listed = list(rows)
    window = [r for r in listed if r["in_window"]]
    judged = [r for r in window if r["fact_schema"] is None and r["extract_version"] == extractor]
    missing: Counter[str] = Counter()
    by_kind: dict[str, dict[str, int]] = {}
    complete = 0
    for r in judged:
        absent = web_missing(r)
        missing.update(absent)
        cell = by_kind.setdefault(str(r["kind"]), {"rows": 0, "complete": 0})
        cell["rows"] += 1
        cell["complete"] += int(not absent)
        complete += int(not absent)
    start: Counter[str] = Counter()
    ever: Counter[str] = Counter()
    from_before = stories = 0
    for _, group in groupby(listed, key=lambda r: str(r["story_key"])):
        story = list(group)
        stories += 1
        got, old = _walk(story, extractor=extractor, since_ever=False)
        start.update(got)
        from_before += old
        ever.update(_walk(story, extractor=extractor, since_ever=True)[0])

    def reading(outcomes: Counter[str]) -> dict[str, Any]:
        under = sum(n for how, n in outcomes.items() if how in fact_writer.UNDER_SCHEMA)
        return {"outcomes": dict(sorted(outcomes.items())), "under_schema": under, "share": None if not judged else under / len(judged)}

    return {
        "version": WEB_PREVIEW_VERSION, "schema": factor_schema.VERSION, "extractor": extractor, "stories": stories, "rows": len(window),
        "already_under_schema": sum(1 for r in window if r["fact_schema"] is not None),
        "other_writer": sum(1 for r in window if r["fact_schema"] is None and r["extract_version"] != extractor),
        "judged": len(judged), "complete": complete, "complete_share": None if not judged else complete / len(judged),
        "missing": dict(sorted(missing.items())), "by_kind": dict(sorted(by_kind.items())),
        "on_at_window_start": reading(start) | {"old_story_from_before": from_before},
        "on_since_ever": reading(ever),
    }


_OUTCOME_ES: Final = {"new_story": "historia nueva", "same_story": "historia ya bajo el esquema", "old_story": "historia con filas anteriores",
                      "incomplete": "incompleto"}
_MISSING_ES: Final = {"source": "la fuente (nombre o dirección)", "source_date": "la fecha de la página", "evidence": "la dirección de la página"}


def _share(part: int, whole: int) -> str:
    return "sin dato" if not whole else f"{part / whole * 100:.0f} %"


def web_lines(doc: Mapping[str, Any]) -> list[str]:
    """The preview of the web writer in Spanish."""
    judged = int(doc["judged"])
    out = [
        f"Hechos web de v1 bajo {doc['schema']} (simulación sobre lo ya guardado; no se escribe nada)",
        f"Filas web de la primera vía en la ventana: {doc['rows']} en {doc['stories']} historias · escritas por {doc['extractor']} sin esquema: {judged}"
        f" · ya bajo el esquema: {doc['already_under_schema']} · de otro escritor: {doc['other_writer']}",
    ]
    if not judged:
        return [*out, "Nada que simular: ninguna fila de v1 sin esquema en la ventana."]
    out.append(f"Completas (fuente, dirección y fecha de la página): {doc['complete']} de {judged} ({_share(doc['complete'], judged)})")
    if doc["missing"]:
        out.append("  Lo que falta en las demás: " + ", ".join(f"{_MISSING_ES.get(k, k)} {n}" for k, n in doc["missing"].items()))
    for key, title in (("on_at_window_start", "Encendido al empezar la ventana"), ("on_since_ever", "Encendido desde siempre")):
        r = doc[key]
        parts = ", ".join(f"{_OUTCOME_ES.get(k, k)} {n}" for k, n in r["outcomes"].items())
        out.append(f"{title}: bajo el esquema {r['under_schema']} de {judged} ({_share(r['under_schema'], judged)}) · {parts}")
        if key == "on_at_window_start" and r["old_story_from_before"]:
            out.append(f"  De las de «historia con filas anteriores», {r['old_story_from_before']} son de historias que empezaron antes de la ventana.")
    out.append("Por tipo (completas de filas): " + ", ".join(f"{k} {v['complete']}/{v['rows']}" for k, v in doc["by_kind"].items()))
    return out


__all__ = ["VERSION", "WEB_PREVIEW_VERSION", "lines", "report", "web_lines", "web_missing", "web_preview"]
