"""How much of what the research asks is answered by what it already had, and whether a search was paid twice inside the validity of its own
answer (plan RP-5.5, finding H27, ``search-reuse-v1``). READ ONLY: nothing here writes, searches, or changes what a pass does.

The plan's first step for RP-5.5 is to MEASURE, and the two figures were nowhere:

* **the reuse rate** - of the searches the passes asked (``web_asked`` in the counts of ``ai.fixture_passes``: answered by the web or by the
  cache), how many the cache answered (``web_asked - web_searches``). Research v2 keeps its own counts in the same rows (``v2_demand``,
  ``v2_paid``; what was not paid was answered by the cache it shares with v1), and what it did not even ask because an entity's answer was still
  fresh (``v2_reused``) is said apart: it is a saving of another kind;
* **the repeats** - the plan's criterion is ZERO identical searches inside the validity in seven days. A paid search is a row of the ledger
  (``ai.usage``: purpose ``web_search``, status ``ok``) and its ``input_hash`` is the key of its answer in the cache (``search_key``; research
  v2 writes the same key behind ``rk-v2:``). The key carries the query, the level and the bucket of the match (inside the last twelve hours before
  the kick-off or before them), so two payments of one key are the same question asked for the same moment of the same match. The answer of the
  first was kept four hours (late) or a day (early): a second payment inside that time is a search the cache should have answered.

WHAT A PAIR CAN BE (``judge``). The ledger does not keep the bucket, so it is rebuilt from the kick-off the match has TODAY, and what cannot be
rebuilt is said, never assumed:

    repetida           paid again inside the validity of the first answer: the criterion counts these, and only these
    por_comprobar_v2   research v2 paid again four hours or more after the first, inside its day of validity. Research v2 also asks that an
                       answer be fresh for the kick-off its entities face NOW (``fbi.ai.cache.ttl_for``): it is allowed when a team of the
                       match has a nearer match, and a repeat when none has - which the ledger cannot say
    saque_cambiado     the two payments of one key fall in different buckets under today's kick-off: the match was moved since
    sin_partido        the ledger no longer knows the match of the first payment (it was deleted): its validity cannot be rebuilt

HOW A REPEAT CAN HAPPEN. The cache is asked before every search, so in a pass that ends well there is none. But the ledger writes on its own
connection (``fbi.ai.usage.UsageLedger``) and the cached answer on the pass's: a pass that fails after paying keeps the payment and loses the
answer, and the next pass pays the same search again. Whether that happens in production, and how often, is what this measure is for.

The freshness of a cached row is the cache's own business (``fbi.ai.cache``); this module reads the ledger and the passes and never the cache's
rows to decide anything. The snapshot of ``ai.research_cache`` at the end is the state NOW (rows are overwritten when refreshed: a cache, not a record).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.ai.cache import EARLY_TTL, LATE_TTL, LATE_WINDOW
from fbi.ai.calendar import local_day

VERSION: Final = "search-reuse-v1"
V2_PREFIX: Final = "rk-v2:"
"""What the ledger's key of a search paid by research v2 starts with (``fbi.ai.entity_research.LEDGER_PREFIX``; a test holds the two together)."""
WINDOW_DAYS: Final = 7
"""The plan's window for the criterion."""

Kind = Literal["repetida", "por_comprobar_v2", "saque_cambiado", "sin_partido"]
KINDS: Final[tuple[Kind, ...]] = ("repetida", "por_comprobar_v2", "saque_cambiado", "sin_partido")
UNRESOLVED: Final[frozenset[Kind]] = frozenset({"por_comprobar_v2", "saque_cambiado", "sin_partido"})
"""The pairs the ledger cannot settle: listed for a person to check, never counted as repeats and never as clean."""


# ── the searches the ledger says were paid ───────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Paid:
    """One paid search: when, for which match, the key of its answer and which research paid it."""

    id: int
    at: datetime
    key: str
    path: Literal["v1", "v2"]
    fixture_id: int | None
    kickoff_at: datetime | None
    cost_usd: Decimal


def paid_of(row: Mapping[str, Any]) -> Paid:
    raw = str(row["input_hash"])
    v2 = raw.startswith(V2_PREFIX)
    return Paid(id=int(row["id"]), at=row["at"], key=raw[len(V2_PREFIX):] if v2 else raw, path="v2" if v2 else "v1",
                fixture_id=None if row.get("fixture_id") is None else int(row["fixture_id"]), kickoff_at=row.get("kickoff_at"),
                cost_usd=Decimal(str(row.get("cost_usd") or 0)))


def late(p: Paid) -> bool | None:
    """Whether the search was paid inside the last twelve hours before the kick-off (the collectors' own rule). None: the match is unknown."""
    return None if p.kickoff_at is None else p.kickoff_at - p.at <= LATE_WINDOW


def validity(p: Paid) -> timedelta | None:
    """How long the answer of a paid search was kept: four hours when late, a day when early. None when the match is unknown."""
    bucket = late(p)
    return None if bucket is None else (LATE_TTL if bucket else EARLY_TTL)


def judge(first: Paid, again: Paid) -> Kind | None:
    """What a second payment of the key of ``first`` is. None: it came after the validity of the first answer, so it is not a repeat."""
    gap = again.at - first.at
    kept = validity(first)
    if kept is None:  # the longest an answer is ever kept bounds what could be a repeat
        return "sin_partido" if gap < EARLY_TTL else None
    if gap >= kept:
        return None
    now_late = late(again)
    if now_late is None:
        return "sin_partido"
    if now_late != late(first):
        return "saque_cambiado"
    if again.path == "v2" and gap >= LATE_TTL:  # only reachable in the early bucket: a late answer is kept exactly LATE_TTL
        return "por_comprobar_v2"
    return "repetida"


@dataclass(frozen=True, slots=True)
class Pair:
    kind: Kind
    first: Paid
    again: Paid

    @property
    def gap(self) -> timedelta:
        return self.again.at - self.first.at


def pairs(paid: Sequence[Paid], *, since: datetime) -> list[Pair]:
    """Every payment at or after ``since`` whose key had been paid before inside the validity of that answer, with what it is. Each payment is
    compared with the one before it for the same key: that is the answer the cache held when it was asked again."""
    by_key: dict[str, list[Paid]] = defaultdict(list)
    for p in sorted(paid, key=lambda p: (p.at, p.id)):
        by_key[p.key].append(p)
    out: list[Pair] = []
    for rows in by_key.values():
        for first, again in pairwise(rows):
            if again.at < since:
                continue
            kind = judge(first, again)
            if kind is not None:
                out.append(Pair(kind=kind, first=first, again=again))
    return sorted(out, key=lambda x: (x.again.at, x.again.id))


# ── what the passes asked ────────────────────────────────────────────────────────────────────────────────


def _int(counts: Mapping[str, Any], key: str) -> int:
    value = counts.get(key)
    return int(value) if isinstance(value, int | float) and not isinstance(value, bool) else 0


@dataclass(frozen=True, slots=True)
class Asked:
    """What a set of passes asked of the web. ``uncounted``: passes that paid a search and did not count what they asked (written before the
    count existed): they are left out of the rate, never taken as «nothing reused»."""

    passes: int = 0
    asked: int = 0
    paid: int = 0
    uncounted: int = 0
    v2_demand: int = 0
    v2_paid: int = 0
    v2_not_asked: int = 0

    @property
    def reused(self) -> int:
        return max(self.asked - self.paid, 0)

    @property
    def rate(self) -> float | None:
        return None if self.asked == 0 else self.reused / self.asked

    @property
    def v2_reused(self) -> int:
        return max(self.v2_demand - self.v2_paid, 0)

    @property
    def v2_rate(self) -> float | None:
        return None if self.v2_demand == 0 else self.v2_reused / self.v2_demand

    def plus(self, counts: Mapping[str, Any]) -> Asked:
        asked, paid = _int(counts, "web_asked"), _int(counts, "web_searches")
        known = "web_asked" in counts or paid == 0
        return Asked(passes=self.passes + 1, asked=self.asked + (asked if known else 0), paid=self.paid + (paid if known else 0),
                     uncounted=self.uncounted + (0 if known else 1), v2_demand=self.v2_demand + _int(counts, "v2_demand"),
                     v2_paid=self.v2_paid + _int(counts, "v2_paid"), v2_not_asked=self.v2_not_asked + _int(counts, "v2_reused"))


def asked_of(passes: Sequence[Mapping[str, Any]]) -> tuple[Asked, dict[str, Asked], dict[str, Asked]]:
    """The whole window, by kind of pass and by day of the product (America/Bogota)."""
    total, by_pass, by_day = Asked(), defaultdict[str, Asked](Asked), defaultdict[str, Asked](Asked)
    for p in passes:
        counts = p.get("counts") or {}
        total = total.plus(counts)
        by_pass[str(p["pass"])] = by_pass[str(p["pass"])].plus(counts)
        day = local_day(p["finished_at"]).isoformat()
        by_day[day] = by_day[day].plus(counts)
    return total, dict(sorted(by_pass.items())), dict(sorted(by_day.items()))


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────

PAID_SQL: Final = """
SELECT u.id, u.at, u.input_hash, u.fixture_id, u.cost_usd, f.kickoff_at
  FROM ai.usage u LEFT JOIN core.fixtures f ON f.id = u.fixture_id
 WHERE u.purpose = 'web_search' AND u.status = 'ok' AND u.input_hash IS NOT NULL AND u.at >= %(lookback)s AND u.at < %(until)s
 ORDER BY u.at, u.id
"""
"""The paid searches of the window and of the day before it: a payment just before the window can be the first of a pair inside it."""
PASSES_SQL: Final = """
SELECT p.pass, p.finished_at, p.counts FROM ai.fixture_passes p WHERE p.finished_at >= %(since)s AND p.finished_at < %(until)s
"""
CACHE_SQL: Final = """
SELECT scope, count(*) AS rows, count(*) FILTER (WHERE expires_at > now()) AS alive, coalesce(sum(hits), 0) AS hits,
       count(*) FILTER (WHERE hits > 0) AS rows_hit
  FROM ai.research_cache GROUP BY scope ORDER BY scope
"""
"""The cache as it is at the moment of reading, by the database's clock: it is not the window's, whatever ``until`` says."""


@dataclass(frozen=True, slots=True)
class Window:
    since: datetime
    until: datetime
    paid: tuple[Paid, ...]
    """The paid searches INSIDE the window (the day before it is read only to find the first of a pair)."""
    pairs: tuple[Pair, ...]
    total: Asked
    by_pass: Mapping[str, Asked]
    by_day: Mapping[str, Asked]
    cache: tuple[Mapping[str, Any], ...]

    def of(self, kind: Kind) -> tuple[Pair, ...]:
        return tuple(x for x in self.pairs if x.kind == kind)

    @property
    def repeats(self) -> tuple[Pair, ...]:
        return self.of("repetida")

    @property
    def unresolved(self) -> tuple[Pair, ...]:
        return tuple(x for x in self.pairs if x.kind in UNRESOLVED)

    @property
    def criterion_met(self) -> bool | None:
        """Zero identical searches inside the validity. None while a pair waits for a person: neither met nor failed."""
        if self.repeats:
            return False
        return None if self.unresolved else True


def window(conn: psycopg.Connection[Any], *, until: datetime, days: int = WINDOW_DAYS) -> Window:
    """The measure of the ``days`` that end at ``until``. Reads the ledger, the passes and the cache's counts; writes nothing."""
    if days < 1:
        raise ValueError("a window has at least one day")
    since = until - timedelta(days=days)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(PAID_SQL, {"lookback": since - EARLY_TTL, "until": until})
        paid = [paid_of(r) for r in cur.fetchall()]
        cur.execute(PASSES_SQL, {"since": since, "until": until})
        total, by_pass, by_day = asked_of([dict(r) for r in cur.fetchall()])
        cur.execute(CACHE_SQL)
        cache = tuple(dict(r) for r in cur.fetchall())
    return Window(since=since, until=until, paid=tuple(p for p in paid if p.at >= since), pairs=tuple(pairs(paid, since=since)),
                  total=total, by_pass=by_pass, by_day=by_day, cache=cache)


__all__ = ["KINDS", "UNRESOLVED", "V2_PREFIX", "VERSION", "WINDOW_DAYS", "Asked", "Paid", "Pair", "Window", "asked_of", "judge", "late",
           "paid_of", "pairs", "validity", "window"]
