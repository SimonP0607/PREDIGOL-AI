"""The register of what was researched: one row for each match and pass, and one for a match with a market that had no pass (plan RP-5.3,
``research-coverage-v1``; table ``ai.research_coverage``, revision 0186).

``FBI_RESEARCH_COVERAGE`` = ``off`` (the default; anything not understood is ``off``) or ``on``.

* **Off**, the cycle writes exactly what it wrote: no key is added to a pass, no row to the register.
* **On**, two things happen and neither reaches a decision:

  1. a pass keeps, in its own counts, why it did not read the web (``note``). The reason was a local of the pass (``fbi.ai.cycle._pass``: not a pass that
     searches, no place among the day's searches, near the budget, the pass's share spent, the search refused or failed) and it was lost unless the
     match had asked for research;
  2. when an analysis cycle ends (``record``), every pass of today and yesterday that is not in the register gets its row, and so does every match
     with a market that kicked off without any pass (``none``): the plan's criterion is that EVERY match with a market has a row.

A row says the level of the match in the order of research (``fbi.ai.research_order.level_of``), when, whether the web was read (a search answered,
fresh or from the cache: the rule of the reader's «was it searched», ``fbi.api.services.news.search_state``), how many searches and pages, the new web
facts of the pass by category (``ai.evidence.kind``), and the reason when it was not read. Rows are never rewritten (the table is append-only and unique
by match, day and pass), so ``record`` is idempotent: running it twice writes nothing the second time.

Nothing reads the register to decide: the cycle, the picks, the forecasts and the pages do not know it. Its readers are the daily report
(``scripts/ia_research_coverage.py``), the owner's private route and the loader of the content plan of six questions
(``fbi.chronicle.plan_v2_inputs``, RP-7.1). A text that wants to say a match was investigated asks here first (the rule of the plan; the narrative
of RP-7 is its first consumer): ``of_fixture`` says what the register held of one match at a moment, and no row means nobody recorded it.
"""

from __future__ import annotations

import os
from collections import defaultdict
from collections.abc import Mapping, MutableMapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final, Literal, cast

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.ai import research_order
from fbi.ai.calendar import day_bounds, local_day
from fbi.ai.day import MARKET_LOOKBACK
from fbi.ai.gates import typed_visible

SWITCH: Final = "FBI_RESEARCH_COVERAGE"
VERSION: Final = "research-coverage-v1"
PASSES: Final = ("first", "pre", "final")
NONE: Final = "none"
"""The row of a match with a market that kicked off without any pass."""

Reason = Literal["pasada_sin_busqueda", "sin_cupo", "cerca_del_presupuesto", "presupuesto_de_la_pasada", "presupuesto_agotado",
                 "sobre_de_busquedas_agotado", "busqueda_sin_configurar", "busqueda_fallida", "motivo_no_registrado", "sin_pasada",
                 "aplazado_o_cancelado"]
REASONS: Final[tuple[Reason, ...]] = (
    "pasada_sin_busqueda", "sin_cupo", "cerca_del_presupuesto", "presupuesto_de_la_pasada", "presupuesto_agotado", "sobre_de_busquedas_agotado",
    "busqueda_sin_configurar", "busqueda_fallida", "motivo_no_registrado", "sin_pasada", "aplazado_o_cancelado")
"""Why a row says the web was not read. ``motivo_no_registrado``: a pass that could have searched and did not, written before the register kept
reasons (or with it off): the reason is not known and is not guessed. ``sin_pasada`` and ``aplazado_o_cancelado`` are the two reasons of a match
without any pass: it was to be played and no pass reached it, or by its kick-off it was no longer to be played."""
NOT_PLAYED: Final = ("postponed", "cancelled")

BARRIERS: Final[Mapping[str, Reason]] = {
    "no_search_pass": "pasada_sin_busqueda", "no_allowance": "sin_cupo", "near_budget": "cerca_del_presupuesto",
    "pass_budget": "presupuesto_de_la_pasada", "research_failed": "busqueda_fallida"}
"""The pass's own word for why it did not read the web (``barrier`` of ``fbi.ai.cycle._pass``) and the register's."""
SKIPS: Final[Mapping[str, Reason]] = {
    "budget_exa": "sobre_de_busquedas_agotado", "search_not_configured": "busqueda_sin_configurar",
    "model_not_configured": "busqueda_sin_configurar", "search_failed": "busqueda_fallida"}
"""Why the web, once chosen, was not asked (``Collected.skipped`` of ``fbi.ai.collectors.collect_web``). ``budget_<state>`` is the day's budget."""
NOTE_PREFIX: Final = "search_reason_"
"""The key a pass keeps in its counts: ``search_reason_<reason>``. No other reader of the counts looks at this prefix."""


def mode(env: Mapping[str, str] | None = None) -> Literal["off", "on"]:
    e = os.environ if env is None else env
    return "on" if e.get(SWITCH, "off").strip().lower() == "on" else "off"


# ── the pass's own word (pure) ──────────────────────────────────────────────────────────────────────────────


def reason_for(barrier: str | None, skipped: str | None) -> Reason | None:
    """The register's reason for what the pass knows when it ends its web step (pure). None: nothing stood in the way (whether the web answered is read
    from the pass's web counts, not from here)."""
    if barrier is not None:
        return BARRIERS.get(barrier, "busqueda_fallida")
    if skipped is None or skipped == "cached":
        return None
    if skipped in SKIPS:
        return SKIPS[skipped]
    return "presupuesto_agotado" if skipped.startswith("budget_") else "busqueda_fallida"


def note(counts: MutableMapping[str, int], *, barrier: str | None, skipped: str | None) -> None:
    """Keep in the pass's counts why it did not read the web (a closed word, never the text of an error). Called only with the register on."""
    reason = reason_for(barrier, skipped)
    if reason is not None:
        counts[f"{NOTE_PREFIX}{reason}"] = 1


def _int(counts: Mapping[str, Any], key: str) -> int:
    value = counts.get(key)
    return int(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0


def searched(counts: Mapping[str, Any]) -> bool:
    """Whether the pass read the web: a search answered (fresh or by the cache) - the reader's rule."""
    return _int(counts, "web_asked") > 0 or _int(counts, "web_searches") > 0


def reason_of(kind: str, counts: Mapping[str, Any]) -> Reason | None:
    """Why a recorded pass did not read the web (pure): None when it did; the pass's own note when it kept one; what the pass kind and the counts it
    always kept can say (a final pass never searches; a pass that saved its depth near the budget; a match that asked for research and was not served);
    else ``motivo_no_registrado``."""
    if searched(counts):
        return None
    for reason in REASONS:
        if _int(counts, f"{NOTE_PREFIX}{reason}") > 0:
            return reason
    if kind not in ("first", "pre"):
        return "pasada_sin_busqueda"
    for barrier, reason in BARRIERS.items():
        if _int(counts, f"research_unserved_{barrier}") > 0:
            return reason
    if _int(counts, "marginal_saved") > 0:
        return "cerca_del_presupuesto"
    return "motivo_no_registrado"


# ── the rows (pure) ────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Row:
    fixture_id: int
    day: date
    pass_kind: str
    level: str
    kickoff_at: datetime
    at: datetime
    searched: bool
    reason: Reason | None
    searches: int
    sources_read: int | None
    facts: Mapping[str, int]

    def as_tuple(self, *, recorded_at: datetime) -> tuple[Any, ...]:
        return (self.fixture_id, self.day, self.pass_kind, self.level, self.kickoff_at, self.at, self.searched, self.reason, self.searches,
                self.sources_read, Jsonb(dict(sorted(self.facts.items()))), VERSION, recorded_at)


@dataclass(frozen=True, slots=True)
class _Levelled:
    """What ``research_order.level_of`` reads of a match. Every match of the register had a market, so it is never level D."""

    provider_league_id: int | None
    tier: int | None
    has_market: bool = True


def level(provider_league_id: int | None, tier: int | None) -> str:
    return research_order.level_of(cast(Any, _Levelled(provider_league_id, tier)))


def of_pass(p: Mapping[str, Any], *, facts: Mapping[str, int]) -> Row:
    """The row of a recorded pass (``ai.fixture_passes`` with its competition's tier and league): pure."""
    counts = cast(Mapping[str, Any], p.get("counts") or {})
    read = searched(counts)
    return Row(
        fixture_id=int(p["fixture_id"]), day=p["day"], pass_kind=str(p["pass"]), level=level(p.get("provider_league_id"), p.get("tier")),
        kickoff_at=p["kickoff_at"], at=p["finished_at"], searched=read, reason=reason_of(str(p["pass"]), counts),
        searches=max(_int(counts, "web_asked"), _int(counts, "web_searches")) if read else 0,
        sources_read=_int(counts, "web_read") if "web_read" in counts else (None if read else 0), facts=dict(facts) if read else {})


def of_no_pass(m: Mapping[str, Any], *, day: date) -> Row:
    """The row of a match with a market that kicked off without any pass: pure."""
    reason: Reason = "aplazado_o_cancelado" if m.get("status_group") in NOT_PLAYED else "sin_pasada"
    return Row(fixture_id=int(m["id"]), day=day, pass_kind=NONE, level=level(m.get("provider_league_id"), m.get("tier")),
               kickoff_at=m["kickoff_at"], at=m["kickoff_at"], searched=False, reason=reason, searches=0, sources_read=0, facts={})


def facts_of(passes: Sequence[Mapping[str, Any]], evidence: Sequence[Mapping[str, Any]]) -> dict[tuple[int, str], dict[str, int]]:
    """The new web facts of each pass by category (pure): a fact belongs to the pass of its match in whose window it was retrieved (the cycle stamps
    a web fact with its own instant, which the pass's window always holds: ``started_at = min(start, at)``, ``finished_at = max(end, at)``)."""
    out: dict[tuple[int, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    by_fixture: dict[int, list[Mapping[str, Any]]] = defaultdict(list)
    for p in passes:
        by_fixture[int(p["fixture_id"])].append(p)
    for e in evidence:
        for p in by_fixture.get(int(e["fixture_id"]), ()):
            if p["started_at"] <= e["retrieved_at"] <= p["finished_at"]:
                out[(int(p["fixture_id"]), str(p["pass"]))][str(e["kind"])] += 1
                break
    return {k: dict(v) for k, v in out.items()}


# ── reading and writing ──────────────────────────────────────────────────────────────────────────────────

PASSES_SQL: Final = """
SELECT p.fixture_id, p.day, p.pass, p.started_at, p.finished_at, p.kickoff_at, p.counts, c.tier, c.provider_league_id
  FROM ai.fixture_passes p
  JOIN core.fixtures f ON f.id = p.fixture_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE p.day = ANY(%(days)s) AND p.finished_at <= %(at)s
   AND NOT EXISTS (SELECT 1 FROM ai.research_coverage r WHERE r.fixture_id = p.fixture_id AND r.day = p.day AND r.pass = p.pass)
 ORDER BY p.finished_at, p.id
"""
EVIDENCE_SQL: Final = """
SELECT e.fixture_id, e.kind, e.retrieved_at FROM ai.evidence e
 WHERE e.fixture_id = ANY(%(fixtures)s) AND e.origin = 'web' AND e.retrieved_at >= %(lo)s AND e.retrieved_at <= %(hi)s
   AND (e.subject_type IS NULL OR %(typed)s)
"""
"""What the web left for these matches inside the passes' windows. The claims of research v2 are web rows too (its extractor writes them with
``origin = 'web'``) and while it runs in shadow they are nobody's findings: the one question every reader of the table asks
(``fbi.ai.gates.typed_visible``) keeps them out of the count until research v2 is ``on`` with its gate passed."""
WITH_MARKET_SQL: Final = """
SELECT f.id, f.kickoff_at, f.status_group, c.tier, c.provider_league_id
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE c.is_tracked AND f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND f.kickoff_at <= %(at)s
   AND EXISTS (SELECT 1 FROM market.market_consensus mc
                WHERE mc.fixture_id = f.id AND mc.devig_method = 'shin' AND mc.as_of <= f.kickoff_at AND mc.as_of >= f.kickoff_at - %(lookback)s)
 ORDER BY f.kickoff_at, f.id
"""
"""The matches of a day that had a market by the day's own rule (``fbi.ai.day.universe``: a consensus of the followed competitions inside the
look-back), read at the kick-off, and that have kicked off: a match still to be played may yet have its pass."""
NO_PASS_SQL: Final = WITH_MARKET_SQL.replace(
    " ORDER BY f.kickoff_at, f.id",
    "   AND NOT EXISTS (SELECT 1 FROM ai.fixture_passes p WHERE p.fixture_id = f.id)\n"
    "   AND NOT EXISTS (SELECT 1 FROM ai.research_coverage r WHERE r.fixture_id = f.id)\n ORDER BY f.kickoff_at, f.id")
INSERT_SQL: Final = """
INSERT INTO ai.research_coverage (fixture_id, day, pass, level, kickoff_at, at, searched, reason, searches, sources_read, facts, version, recorded_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (fixture_id, day, pass) DO NOTHING
"""


def pending(conn: psycopg.Connection[Any], *, at: datetime, days: Sequence[date], typed: bool | None = None) -> list[Row]:
    """The rows the register lacks for these days as of ``at``: the passes that ended and the matches with a market that kicked off without one.
    ``typed``: whether the claims of research v2 count among what a pass found; by default what the gate says now (``typed_visible``)."""
    rows: list[Row] = []
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PASSES_SQL, {"days": list(days), "at": at})
        passes = [dict(r) for r in cur.fetchall()]
        facts: dict[tuple[int, str], dict[str, int]] = {}
        if passes:
            cur.execute(EVIDENCE_SQL, {"fixtures": sorted({int(p["fixture_id"]) for p in passes}),
                                       "lo": min(p["started_at"] for p in passes), "hi": max(p["finished_at"] for p in passes),
                                       "typed": typed_visible(conn) if typed is None else typed})
            facts = facts_of(passes, [dict(r) for r in cur.fetchall()])
        rows += [of_pass(p, facts=facts.get((int(p["fixture_id"]), str(p["pass"])), {})) for p in passes]
        for day in days:
            start, end = day_bounds(day)
            cur.execute(NO_PASS_SQL, {"start": start, "end": end, "at": at, "lookback": MARKET_LOOKBACK})
            rows += [of_no_pass(dict(r), day=day) for r in cur.fetchall()]
    return rows


def record(conn: psycopg.Connection[Any], *, at: datetime, days: Sequence[date] | None = None) -> dict[str, int]:
    """Write the rows the register lacks (today's and yesterday's by default). Returns how many of each kind were written. Does not commit."""
    if days is None:
        today = local_day(at)
        days = (today - timedelta(days=1), today)
    rows = pending(conn, at=at, days=days)
    written: dict[str, int] = defaultdict(int)
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(INSERT_SQL, row.as_tuple(recorded_at=at))
            if cur.rowcount:
                written["none" if row.pass_kind == NONE else "passes"] += 1
                written["searched" if row.searched else "not_searched"] += 1
    return dict(written)


# ── the day, counted ─────────────────────────────────────────────────────────────────────────────────────

DAY_ROWS_SQL: Final = """
SELECT r.fixture_id, r.pass, r.level, r.kickoff_at, r.at, r.searched, r.reason, r.searches, r.sources_read, r.facts
  FROM ai.research_coverage r WHERE r.day = %(day)s ORDER BY r.kickoff_at, r.fixture_id, r.at, r.id
"""
PASSED_SQL: Final = """
SELECT DISTINCT p.fixture_id FROM ai.fixture_passes p WHERE p.day = %(day)s AND p.kickoff_at <= %(at)s
"""


@dataclass(frozen=True, slots=True)
class Match:
    """One match of a day in the register: its rows together."""

    fixture_id: int
    level: str
    kickoff_at: datetime
    searched: bool
    searched_at: datetime | None
    searches: int
    sources_read: int | None
    facts: Mapping[str, int]
    reasons: tuple[str, ...]
    passes: tuple[str, ...]
    refreshed: bool = False
    """IA-440: a pass before kick-off (``pre``) read the web."""
    refresh_reasons: tuple[str, ...] = ()
    """IA-440: why its passes before kick-off that did not read the web did not, in order. A match searched at dawn whose ``pre`` pass was
    cut keeps the reason here, while ``reasons`` mixes it with those of every other pass."""


@dataclass(frozen=True, slots=True)
class Day:
    day: date
    with_market: int
    """Matches of the day that had a market (or a pass) and have kicked off."""
    with_row: int
    searched: int
    matches: tuple[Match, ...]
    missing: tuple[int, ...]
    """Matches with a market, kicked off, and no row: the plan's criterion says there must be none."""

    @property
    def complete(self) -> bool:
        return not self.missing

    def by_level(self) -> dict[str, tuple[int, int]]:
        """Level -> (matches with a row, of them searched)."""
        out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for m in self.matches:
            out[m.level][0] += 1
            out[m.level][1] += int(m.searched)
        return {k: (v[0], v[1]) for k, v in sorted(out.items())}

    def by_reason(self) -> dict[str, int]:
        """Why the matches that were not searched were not: each match once, by the reason of its last row."""
        out: dict[str, int] = defaultdict(int)
        for m in self.matches:
            if not m.searched and m.reasons:
                out[m.reasons[-1]] += 1
        return dict(sorted(out.items()))


def match_of(rows: Sequence[Mapping[str, Any]]) -> Match:
    """The rows of one match, together (pure). ``sources_read`` is unknown when a pass that searched did not count its pages."""
    read = [r for r in rows if r["searched"]]
    pages: int | None = 0
    for r in read:
        pages = None if pages is None or r["sources_read"] is None else pages + int(r["sources_read"])
    facts: dict[str, int] = defaultdict(int)
    for r in rows:
        for kind, n in cast(Mapping[str, Any], r["facts"] or {}).items():
            facts[str(kind)] += int(n)
    first = rows[0]
    pre = [r for r in rows if r["pass"] == "pre"]
    return Match(fixture_id=int(first["fixture_id"]), level=str(first["level"]), kickoff_at=first["kickoff_at"], searched=bool(read),
                 searched_at=max((r["at"] for r in read), default=None), searches=sum(int(r["searches"]) for r in read), sources_read=pages,
                 facts=dict(sorted(facts.items())), reasons=tuple(str(r["reason"]) for r in rows if r["reason"] is not None),
                 passes=tuple(str(r["pass"]) for r in rows), refreshed=any(r["searched"] for r in pre),
                 refresh_reasons=tuple(str(r["reason"]) for r in pre if not r["searched"] and r["reason"] is not None))


def day_of(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> Day:
    """A day of the register and the plan's indicator: of the matches with a market that have kicked off, how many have a row. Reading only."""
    start, end = day_bounds(day)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DAY_ROWS_SQL, {"day": day})
        by_fixture: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for r in cur.fetchall():
            by_fixture[int(r["fixture_id"])].append(dict(r))
        cur.execute(WITH_MARKET_SQL, {"start": start, "end": end, "at": at, "lookback": MARKET_LOOKBACK})
        expected = {int(r["id"]) for r in cur.fetchall()}
        cur.execute(PASSED_SQL, {"day": day, "at": at})
        expected |= {int(r["fixture_id"]) for r in cur.fetchall()}
    matches = tuple(match_of(rows) for rows in by_fixture.values())
    return Day(day=day, with_market=len(expected), with_row=len(expected & set(by_fixture)), searched=sum(m.searched for m in matches),
               matches=matches, missing=tuple(sorted(expected - set(by_fixture))))


FIXTURE_ROWS_SQL: Final = """
SELECT r.fixture_id, r.pass, r.level, r.kickoff_at, r.at, r.searched, r.reason, r.searches, r.sources_read, r.facts
  FROM ai.research_coverage r WHERE r.fixture_id = %(f)s AND r.at <= %(at)s AND r.recorded_at <= %(at)s ORDER BY r.at, r.id
"""
"""The rows of one match that the register held at a moment: of a pass up to it, and written up to it (the table's unique key starts with the
match)."""


def of_fixture(conn: psycopg.Connection[Any], *, fixture_id: int, at: datetime) -> Match | None:
    """What the register holds of one match up to ``at``, its rows together, or None when it holds none: nobody recorded whether the match
    was researched - which is not «it was not». A row of a later pass, or one the register wrote after ``at``, is not read: at that moment
    the register did not say it. This is what a text asks before it says a match was investigated (the narrative of RP-7,
    ``fbi.chronicle.plan_v2_inputs``). Reading only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FIXTURE_ROWS_SQL, {"f": fixture_id, "at": at})
        rows = [dict(r) for r in cur.fetchall()]
    return match_of(rows) if rows else None


__all__ = ["BARRIERS", "NONE", "NOTE_PREFIX", "NOT_PLAYED", "PASSES", "REASONS", "SKIPS", "SWITCH", "VERSION", "Day", "Match", "Reason", "Row", "day_of",
           "facts_of", "level", "match_of", "mode", "note", "of_fixture", "of_no_pass", "of_pass", "pending", "reason_for", "reason_of", "record",
           "searched"]
