"""How many web facts arrive with an unknown source level, why, and which sources depend on the owner's signature (plan RP-5.7, findings H14
and H15, ``source-levels-v1``). READ ONLY.

The level of a web fact is the tier ``ai.sources`` gives its domain (``tiers-v1``, 402 domains): a domain it does not have is ``unknown``,
and what only unknown sources say never rises above a rumour. The directory of sources (``ai.source_registry``, 2.001 sources) knows many more
domains, and nothing reads it for the level. This module does the first steps of the plan's piece with nothing switched on and nothing changed:

1. THE INDICATOR. Of the web facts of a window (14 days: the plan's closing count), how many have an unknown level. The plan's target is 30 %
   or less.
2. WHY. Each unknown fact by what the registry says of its domain: a source of the directory (its state, and the tier the directory implies
   for it, ``source_registry.derived_tier``), a domain of the exclusion list (its class), or a domain nobody has. And what the indicator WOULD
   be if the sources of the directory had the tier it implies - said as what it is, an arithmetic over stored rows and not a measurement of
   anything that ran - in two readings that are never added: every source of the directory, and only the VERIFIED ones (authorised, or pending
   of rights: who the source is has been checked, whatever may be done with its text).
3. THE QUEUE FOR THE OWNER'S SIGNATURE (decision D4). The sources of the directory the strict policy would stop reading, by the CONFIRMED
   facts their domains gave in the window, then by facts. Two kinds, each with the step it needs: authorised by the directory and not yet
   signed (``firmar``: the owner can sign it today), and pending of rights (``revisar_derechos``: its terms have to be read first - only a
   source the directory found authorised can be signed). The policy only RECORDS today what it would block (``fbi.ai.source_policy``, in
   shadow), so those sources are read and what they gave is in the table: the count is of stored facts, not an estimate. A source that
   reserves its text from AI is never in the queue: no signature lets a model read it.
4. A CHECK. The facts of the window whose source reserves its text from AI or is reference-only: IA-063 keeps their pages from every model
   whatever the switches say, so none is expected.

WHAT IT DOES NOT DO. It assigns no level, changes no source's state, signs nothing and reads no page: giving the directory's sources their level
is the second step of the piece, with a switch of its own and the owner's signed list. It reads which domain a fact came from and the state
the server gave it, never its words. Nothing imports it but its command.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import source_policy, source_select
from fbi.ai.gates import typed_visible
from fbi.ai.source_policy import Standing

VERSION: Final = "source-levels-v1"
WINDOW_DAYS: Final = 14
"""The plan's closing count is over fourteen days."""
TARGET: Final = 0.30
"""The plan's acceptance: an unknown level in 30 % or less of the web facts."""
UNKNOWN: Final = "unknown"
"""The tier of a domain ``ai.sources`` does not have (``fbi.ai.evidence.tier_of``)."""
TOP: Final = 30
VERIFIED: Final = frozenset({"verificada_autorizada", "verificada_pendiente_derechos"})
"""The states of a source whose identity the directory checked; what may be done with its text is another question."""
PLACES: Final = ("directorio", "exclusion", "ninguno")


@dataclass(frozen=True, slots=True)
class DomainFacts:
    """What one domain gave in the window, under one stored tier."""

    domain: str | None
    tier: str
    facts: int
    confirmed: int
    probable: int


@dataclass(frozen=True, slots=True)
class Queued:
    """A source of the directory that the strict policy would stop reading, and what its domains gave in the window."""

    source_id: str
    name: str
    domain: str
    state: str
    facts: int
    confirmed: int
    probable: int
    unknown: int
    """How many of its facts arrived with an unknown level."""
    implied_tier: str | None

    @property
    def order(self) -> tuple[int, int, str]:
        return (-self.confirmed, -self.facts, self.source_id)

    @property
    def step(self) -> str:
        """What the source needs to pass the strict policy: the owner's signature, or first the reading of its terms."""
        return "firmar" if self.state == source_policy.AUTHORISED else "revisar_derechos"


@dataclass(frozen=True, slots=True)
class Reading:
    """The indicator as it would be with the directory's implied tier for some of its sources: an arithmetic, not a measurement."""

    unknown: int
    share: float | None


@dataclass(frozen=True, slots=True)
class Levels:
    facts: int
    by_tier: Mapping[str, int]
    unknown: int
    by_place: Mapping[str, int]
    """The unknown facts by where the registry has their domain: ``PLACES``."""
    by_state: Mapping[str, int]
    """Of the unknown facts of a source of the directory: by the state of the source."""
    by_implied_tier: Mapping[str, int]
    by_class: Mapping[str, int]
    """Of the unknown facts of a domain of the exclusion list: by its class."""
    if_directory: Reading
    if_verified: Reading
    queue: tuple[Queued, ...]
    reserved_facts: int
    """Facts of a source no model may ever read (it reserves its text from AI, or it is reference-only): none is expected."""
    nowhere: tuple[tuple[str, int], ...]
    """The unknown domains nobody has, by facts: the ones to look at for the next directory."""
    no_domain: int
    """Web facts without a domain (never expected: a web fact has an address)."""

    @property
    def unknown_share(self) -> float | None:
        return None if not self.facts else self.unknown / self.facts

    @property
    def meets(self) -> bool | None:
        """The plan's acceptance: None with nothing to measure, never «met» by an empty window."""
        share = self.unknown_share
        return None if share is None else share <= TARGET


def place_of(standing: Standing) -> str:
    """Where the registry has a domain: a source of the directory, a domain of the exclusion list, or nowhere."""
    if standing.source_id is not None:
        return "directorio"
    return "exclusion" if standing.rule_class is not None else "ninguno"


def queued(standing: Standing) -> bool:
    """Whether a source is one the owner's signature decides: the strict policy would not let a model read it, and a signature could. A source
    that reserves its text from AI, a reference-only one, a blocked or an unchecked one are not: no signature of this queue opens them."""
    if standing.source_id is None or standing.hard_reason is not None or standing.excluded or standing.authorised:
        return False
    return standing.state in VERIFIED


def _reading(facts: int, unknown: int, lifted: int) -> Reading:
    left = unknown - lifted
    return Reading(left, None if not facts else left / facts)


def tally(rows: Sequence[DomainFacts], standing_of: Callable[[str | None], Standing], sources: Mapping[str, source_select.SourceInfo], *,
          top: int = TOP) -> Levels:
    """The window's facts set against the registry (pure). ``standing_of``: what the registry says of a domain; ``sources``: the directory by
    source id (its name and the tier it implies)."""
    by_tier: Counter[str] = Counter()
    by_place: Counter[str] = Counter()
    by_state: Counter[str] = Counter()
    by_implied: Counter[str] = Counter()
    by_class: Counter[str] = Counter()
    nowhere: Counter[str] = Counter()
    per_source: dict[str, list[int]] = {}
    standing_by_source: dict[str, Standing] = {}
    facts = unknown = reserved = no_domain = lifted_all = lifted_verified = 0
    for r in rows:
        facts += r.facts
        by_tier[r.tier] += r.facts
        if r.domain is None:
            no_domain += r.facts
        standing = standing_of(r.domain)
        info = None if standing.source_id is None else sources.get(standing.source_id)
        is_unknown = r.tier == UNKNOWN
        if standing.source_id is not None:
            if standing.hard_reason is not None:
                reserved += r.facts
            if queued(standing):
                cell = per_source.setdefault(standing.source_id, [0, 0, 0, 0])
                cell[0] += r.facts
                cell[1] += r.confirmed
                cell[2] += r.probable
                cell[3] += r.facts if is_unknown else 0
                standing_by_source[standing.source_id] = standing
        if not is_unknown:
            continue
        unknown += r.facts
        place = place_of(standing)
        by_place[place] += r.facts
        if place == "directorio":
            by_state[standing.state] += r.facts
            implied = None if info is None else info.tier
            by_implied[implied or "sin_ficha"] += r.facts
            if implied is not None:  # a source whose record cannot be read gets no implied tier: it stays unknown in both readings
                lifted_all += r.facts
                lifted_verified += r.facts if standing.state in VERIFIED else 0
        elif place == "exclusion":
            by_class[str(standing.rule_class)] += r.facts
        elif r.domain is not None:
            nowhere[r.domain] += r.facts
    queue = []
    for sid, (n, confirmed, probable, unknown_of) in per_source.items():
        standing, info = standing_by_source[sid], sources.get(sid)
        queue.append(Queued(sid, sid if info is None else info.name, str(standing.domain), standing.state, n, confirmed, probable, unknown_of,
                            None if info is None else info.tier))
    queue.sort(key=lambda q: q.order)
    return Levels(
        facts=facts, by_tier=dict(sorted(by_tier.items())), unknown=unknown, by_place={p: by_place[p] for p in PLACES},
        by_state=dict(sorted(by_state.items())), by_implied_tier=dict(sorted(by_implied.items())), by_class=dict(sorted(by_class.items())),
        if_directory=_reading(facts, unknown, lifted_all), if_verified=_reading(facts, unknown, lifted_verified), queue=tuple(queue),
        reserved_facts=reserved, nowhere=tuple(sorted(nowhere.items(), key=lambda kv: (-kv[1], kv[0]))[:top]), no_domain=no_domain)


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────

FACTS_SQL: Final = """
SELECT e.source_domain AS domain, e.source_tier AS tier, count(*) AS facts,
       count(*) FILTER (WHERE e.status = 'CONFIRMED') AS confirmed, count(*) FILTER (WHERE e.status = 'PROBABLE') AS probable
  FROM ai.evidence e
 WHERE e.origin = 'web' AND (e.subject_type IS NULL OR %(typed)s) AND e.retrieved_at >= %(since)s AND e.retrieved_at < %(until)s
 GROUP BY e.source_domain, e.source_tier
"""
"""The web facts of the window by domain and by the tier stored on the row (the one ``ai.sources`` gave it when it was written). What research
v2 wrote counts only while it is visible, like every reader of ``ai.evidence`` that is not its own."""


@dataclass(frozen=True, slots=True)
class Window:
    since: datetime
    until: datetime
    registry: str
    """The versions of the directory and of the exclusion list in force."""
    registry_origin: str
    """``db`` (the loaded versions) or ``bundled`` (the pinned files of the image: the same data, before the loader ran)."""
    levels: Levels


def window(conn: psycopg.Connection[Any], *, until: datetime, days: int = WINDOW_DAYS, top: int = TOP, typed: bool | None = None) -> Window:
    """The web facts retrieved in the ``days`` days that end at ``until``, set against the registry of sources in force. Reads; writes
    nothing."""
    if until.tzinfo is None:
        raise ValueError("the end of the window needs its offset")
    if days < 1:
        raise ValueError("a window has at least one day")
    policy = source_policy.load(conn)
    if policy is None:
        raise ValueError("the registry of sources cannot be read")
    since = until - timedelta(days=days)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FACTS_SQL, {"since": since, "until": until, "typed": typed_visible(conn) if typed is None else typed})
        rows = [DomainFacts(None if r["domain"] is None else str(r["domain"]), str(r["tier"] or UNKNOWN), int(r["facts"]), int(r["confirmed"]),
                            int(r["probable"])) for r in cur.fetchall()]
    sources = source_select.catalog_for(conn, policy).by_id()
    return Window(since, until, policy.version, policy.origin, tally(rows, policy.standing, sources, top=top))


__all__ = ["PLACES", "TARGET", "TOP", "UNKNOWN", "VERIFIED", "VERSION", "WINDOW_DAYS", "DomainFacts", "Levels", "Queued", "Reading", "Window",
           "place_of", "queued", "tally", "window"]
