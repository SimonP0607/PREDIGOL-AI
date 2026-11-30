"""The report of the plan of six questions over the real matches (plan RP-7.1 and RP-7.2): for the matches with a market still to be played,
whether each one has its plan and its quick reading, which answers are empty and with which word, and how the levels of evidence are spread
(``plan-v2-report-v2``).

Read only. It loads each match's inputs (``fbi.chronicle.plan_v2_inputs``), builds its plan (``fbi.chronicle.plan_v2``) and writes its quick
reading in the two languages (``fbi.chronicle.quick_reading``); it stores nothing and shows nothing to a reader. What it is for:

* the indicator of the plan: a plan for EVERY match with a market (the day's own rule of what has a market, ``fbi.ai.day.universe``);
* the indicator of the quick reading: a reading for every plan, and every reading clean by its own control (``quick_reading.check``);
* what the plans lack: each answer with nothing says so with a word, and the report counts the words - never fills one in;
* the spread of the levels of evidence, which must be looked at BEFORE the level is used for anything: a level almost every match reaches
  tells nothing apart. It looks at no result of any match;
* the review sheet (``sheet``): the readings of the next matches, in kick-off order - never chosen -, each line with the facts it names,
  for a person to look for a claim no fact backs.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.ai import day as ai_day
from fbi.ai.calendar import local_day
from fbi.chronicle import plan_v2, quick_reading
from fbi.chronicle import plan_v2_inputs as inputs

VERSION: Final = "plan-v2-report-v2"
SHEET: Final = 50
"""The readings the piece's closing asks a person to review."""
DAYS: Final = 2
"""Today and tomorrow (Bogotá days, the analysis day's calendar)."""
STATED: Final = "enunciable"
CARRIED: Final = "no_enunciable"
NO_FOCUS: Final = "sin_seleccion"
"""A plan's focus: its figure may be stated; it has a focus whose figure may not (the model's raw number, or none); it has no focus."""


def days_of(at: datetime, days: int) -> list[date]:
    first = local_day(at)
    return [first + timedelta(days=n) for n in range(days)]


def matches(conn: psycopg.Connection[Any], *, at: datetime, days: int) -> list[int]:
    """The matches still to be played of the coming days that have a market as of ``at``, in kick-off order."""
    found = [f for d in days_of(at, days) for f in ai_day.universe(conn, day=d, at=at) if f.has_market and f.kickoff_at > at]
    return [f.fixture_id for f in sorted(found, key=lambda f: (f.kickoff_at, f.fixture_id))]


def one(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime, focus: str = inputs.FOCUS_LIKELIEST,
        asked: inputs.Asked | None = None) -> dict[str, Any] | None:
    """One match's plan with the notes of what it was made from; None for a match that does not exist."""
    loaded = inputs.load(conn, fixture_id, at=at, focus=focus, asked=asked)
    if loaded is None:
        return None
    plan = plan_v2.build(loaded.input)
    readings, problems = readings_of(plan)
    return {"version": VERSION, "fixture_id": fixture_id, "hash": plan.hash, "notes": dict(loaded.notes), "plan": plan.as_json(),
            "readings": {lang: r.as_json() for lang, r in readings.items()}, "reading_problems": problems}


def readings_of(plan: plan_v2.Plan) -> tuple[dict[str, quick_reading.Reading], dict[str, list[str]]]:
    """The quick reading of a plan in the two languages and what its own control finds wrong with each (nothing, when it is clean)."""
    both = quick_reading.both(plan)
    return both, {lang: quick_reading.check(r, plan) for lang, r in both.items()}


def focus_state(plan: plan_v2.Plan) -> str:
    if plan.focus is None:
        return NO_FOCUS
    return STATED if plan.focus.stated else CARRIED


def report(conn: psycopg.Connection[Any], *, at: datetime, days: int = DAYS, focus: str = inputs.FOCUS_LIKELIEST) -> dict[str, Any]:
    """The plans of the matches with a market of the coming days, counted, each with its quick reading. A match whose plan cannot be
    built, or whose reading cannot be written, is counted with its error and named: it is never left out in silence."""
    if focus not in (inputs.FOCUS_NONE, inputs.FOCUS_LIKELIEST):
        raise ValueError("the report takes the modes that need no selection given: none, or the likeliest result")
    fixtures = matches(conn, at=at, days=days)
    answers: dict[str, Counter[str]] = {code: Counter() for code in plan_v2.QUESTIONS}
    levels: Counter[str] = Counter()
    supports: Counter[str] = Counter()
    held: Counter[int] = Counter()
    coverage: Counter[str] = Counter()
    focuses: Counter[str] = Counter()
    selections: Counter[str] = Counter()
    no_focus: Counter[str] = Counter()
    no_price: Counter[str] = Counter()
    context: Counter[str] = Counter()
    documents: dict[str, Counter[str]] = {}
    observed: Counter[int] = Counter()
    failed: list[dict[str, Any]] = []
    clean: Counter[str] = Counter()
    unclean: list[dict[str, Any]] = []
    contradicted = contrary = built = 0
    for fixture_id in fixtures:
        try:
            with conn.transaction():
                loaded = inputs.load(conn, fixture_id, at=at, focus=focus)
                plan = None if loaded is None else plan_v2.build(loaded.input)
                found = {} if plan is None else readings_of(plan)[1]
        except Exception as exc:  # counted and named, and the report goes on: one match never hides the others
            failed.append({"fixture_id": fixture_id, "error": type(exc).__name__})
            continue
        if loaded is None or plan is None:
            failed.append({"fixture_id": fixture_id, "error": "no_fixture"})
            continue
        built += 1
        for lang, problems in found.items():
            if problems:
                unclean.append({"fixture_id": fixture_id, "lang": lang, "problems": problems})
            else:
                clean[lang] += 1
        for a in plan.answers:
            answers[a.code]["con_respuesta" if a.abstention is None else a.abstention] += 1
        levels[plan.level] += 1
        supports.update(plan.supports)
        held[len(plan.supports)] += 1
        coverage[plan.coverage] += 1
        contradicted += int(plan.contradicted)
        contrary += int(bool(plan.answer(plan_v2.QUESTIONS[3]).mandatory))
        observed[len(plan.answer(plan_v2.QUESTIONS[0]).facts)] += 1
        state = focus_state(plan)
        focuses[state] += 1
        if plan.focus is not None:
            selections[f"{plan.focus.market}:{plan.focus.selection}"] += 1
        notes = loaded.notes
        if notes["focus"]["missing"]:
            no_focus[str(notes["focus"]["missing"])] += 1
        if notes["price"]:
            no_price[str(notes["price"])] += 1
        context[str(notes["context"])] += 1
        for name, doc in notes["documents"].items():
            documents.setdefault(name, Counter())[str(doc["status"]) if doc["facts"] or doc["status"] != "ok" else "sin_hechos"] += 1
    return {
        "version": VERSION, "plan_version": plan_v2.VERSION, "level_version": plan_v2.LEVEL_VERSION, "inputs_version": inputs.VERSION,
        "at": at.isoformat(), "days": [d.isoformat() for d in days_of(at, days)], "focus_mode": focus,
        "matches": len(fixtures), "plans": built, "failed": failed,
        "readings": {"version": quick_reading.VERSION, "written": built, "clean": {lang: clean.get(lang, 0) for lang in quick_reading.LANGS},
                     "problems": unclean},
        "answers": {code: dict(sorted(c.items())) for code, c in answers.items()},
        "levels": {level: levels.get(level, 0) for level in plan_v2.LEVELS},
        "supports": {s: supports.get(s, 0) for s in plan_v2.SUPPORTS},
        "supports_held": {str(n): held.get(n, 0) for n in range(len(plan_v2.SUPPORTS) + 1)},
        "contradicted": contradicted, "with_contrary_fact": contrary,
        "observed": {str(n): observed.get(n, 0) for n in range(plan_v2.MAX_OBSERVED + 1)},
        "coverage": {c: coverage.get(c, 0) for c in plan_v2.COVERAGE},
        "focus": {"states": {s: focuses.get(s, 0) for s in (STATED, CARRIED, NO_FOCUS)}, "selections": dict(sorted(selections.items())),
                  "missing": dict(sorted(no_focus.items()))},
        "price_missing": dict(sorted(no_price.items())),
        "context": dict(sorted(context.items())),
        "documents": {name: dict(sorted(c.items())) for name, c in sorted(documents.items())},
    }


def sheet(conn: psycopg.Connection[Any], *, at: datetime, days: int = DAYS, focus: str = inputs.FOCUS_LIKELIEST,
          limit: int = SHEET) -> dict[str, Any]:
    """The review sheet of the quick reading: the first ``limit`` matches with a market still to be played, in kick-off order (the next
    ones, never chosen), each with its four lines in the two languages and, under each line, the facts it names with where they come from.
    The level of evidence the last sentence of a reading says comes with the supports the plan counted for it. A match whose reading cannot
    be written is named in its place with its error: the sheet never leaves a match out in silence."""
    if focus not in (inputs.FOCUS_NONE, inputs.FOCUS_LIKELIEST):
        raise ValueError("the sheet takes the modes that need no selection given: none, or the likeliest result")
    rows: list[dict[str, Any]] = []
    fixtures = matches(conn, at=at, days=days)
    for fixture_id in fixtures[:limit]:
        try:
            with conn.transaction():
                loaded = inputs.load(conn, fixture_id, at=at, focus=focus)
                row = {"fixture_id": fixture_id, "error": "no_fixture"} if loaded is None else sheet_row(plan_v2.build(loaded.input))
        except Exception as exc:  # named in its place, and the sheet goes on
            row = {"fixture_id": fixture_id, "error": type(exc).__name__}
        rows.append(row)
    return {"version": VERSION, "reading_version": quick_reading.VERSION, "at": at.isoformat(), "focus_mode": focus, "asked": limit,
            "with_market": len(fixtures), "matches": rows}


def sheet_row(plan: plan_v2.Plan) -> dict[str, Any]:
    """One match of the review sheet, from its plan: the four lines in the two languages, each with the facts it names and where they come
    from; the level of evidence with the supports the plan counted for it; and what the reading's own control finds. Pure."""
    readings, problems = readings_of(plan)
    cited = {c["id"]: c for c in plan.answer(plan_v2.QUESTIONS[2]).block.get("citations", [])}
    return {"fixture_id": plan.fixture_id, "match": {"home": plan.home, "away": plan.away, "competition": plan.competition},
            "hash": plan.hash, "level": plan.level, "supports": list(plan.supports), "contradicted": plan.contradicted, "problems": problems,
            "lines": [{"code": a.code, "es": a.text, "en": b.text, "facts": [dict(cited.get(f, {"id": f})) for f in a.facts]}
                      for a, b in zip(readings["es"].lines, readings["en"].lines, strict=True)]}


__all__ = ["CARRIED", "DAYS", "NO_FOCUS", "SHEET", "STATED", "VERSION", "days_of", "focus_state", "matches", "one", "readings_of", "report",
           "sheet", "sheet_row"]
