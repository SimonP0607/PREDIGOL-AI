"""The reports of absence a confirmed line-up denied, and whether they were replaced (plan RP-5.6, finding H15, ``denied-reports-v1``).
READ ONLY: nothing here writes, re-decides a status or changes what a pass, a text or a decision reads.

The plan's indicator for RP-5.6 is «reports denied by the line-up and not replaced: 0», counted over fourteen days. It was nowhere. Three
figures, each from what is already stored, none guessed:

A. WHAT THE MATCH REVIEW JUDGED (``intel.match_postmortems.findings.evidence``, the latest review of each match). After a match the review sets
   every report of absence that names a player BY HIS ID against who started (``fbi.intel.match_review``): ``wrong`` - it said he was out, and
   he started. It keeps the status the report had when the match was reviewed. A denied report was REPLACED when that status is ``OUTDATED``
   (the rule of ``fbi.ai.evidence.classify``: a confirmed starter is not absent, whatever an earlier report said) and NOT REPLACED otherwise:
   whoever read it before the match read it as it was. The plan's indicator is the count of the second kind. A doubt about a player who then
   started (verdict ``started``) is said apart: the same rule outdates it, but a doubt is not a report that proved wrong.

B. WHETHER A PASS EVER SAW THE LINE-UP. Statuses are re-decided only when a pass collects the provider's reports
   (``fbi.ai.collectors.collect_provider``), and that same call writes the line-up as evidence (kind ``lineup``, origin ``provider``). A match
   the AI passed over, with a confirmed line-up in ``core.fixture_lineups`` and no such row from before the kick-off, is a match whose reports
   nobody re-decided with the line-up: for it, the trigger the plan asks for («when the official line-up arrives») did not exist.

C. THE REPORTS NOBODY CAN SET AGAINST A LINE-UP: reports of absence that carry no player id. What v1 reads from the web names the player by
   his name only, and neither the rule of the statuses nor the match review judges a report without an id. They are COUNTED; no name is
   matched here, so none of them is called denied or confirmed.

The claims of research v2 are part of B and C only when the one question every reader of the evidence asks says so
(``fbi.ai.gates.typed_visible``); A reads what the review already filtered with the same question.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai.gates import typed_visible

VERSION: Final = "denied-reports-v1"
WINDOW_DAYS: Final = 14
"""The plan's window for the indicator."""
REPLACED: Final = "OUTDATED"
"""The status of a report that no longer stands (``fbi.ai.evidence``)."""
DENIED, DOUBT_RESOLVED = "wrong", "started"
"""The match review's words: it said he was out and he started; it said something else (a doubt) and he started."""
VERDICTS: Final = frozenset({"wrong", "right", "started", "did_not_start"})
NEGATIVE: Final = frozenset({"out", "doubtful"})


# ── A: what the match review judged ──────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Judged:
    """One report the review set against the line-up: its verdict and the status it had then."""

    fixture_id: int
    evidence_id: int
    origin: str
    verdict: str
    status: str

    @property
    def replaced(self) -> bool:
        return self.status == REPLACED


def judged_of(fixture_id: int, findings: Mapping[str, Any] | None) -> tuple[list[Judged], int]:
    """The reports of one review, and how many entries could not be read (no id, a verdict or a status that is not one of the review's words):
    those are counted, never taken for a verdict."""
    out: list[Judged] = []
    unreadable = 0
    entries = (findings or {}).get("evidence")
    for e in entries if isinstance(entries, list) else []:
        ok = isinstance(e, Mapping) and isinstance(e.get("evidence_id"), int) and not isinstance(e.get("evidence_id"), bool) \
            and e.get("verdict") in VERDICTS and isinstance(e.get("status"), str) and bool(e.get("status"))
        if not ok:
            unreadable += 1
            continue
        out.append(Judged(fixture_id=fixture_id, evidence_id=int(e["evidence_id"]), origin=str(e.get("origin") or "desconocido"),
                          verdict=str(e["verdict"]), status=str(e["status"])))
    return out, unreadable


@dataclass(frozen=True, slots=True)
class Tally:
    """How many reports of one verdict there were and how many of them were not replaced."""

    reports: int = 0
    not_replaced: int = 0

    @property
    def replaced(self) -> int:
        return self.reports - self.not_replaced

    def plus(self, j: Judged) -> Tally:
        return Tally(self.reports + 1, self.not_replaced + (0 if j.replaced else 1))


@dataclass(frozen=True, slots=True)
class Reviewed:
    matches: int
    judged: int
    unreadable: int
    denied: Tally
    denied_by_origin: Mapping[str, Tally]
    doubts: Tally
    matches_with_denied: int
    matches_with_not_replaced: tuple[int, ...]
    """The matches that had a denied report nobody replaced, by id: what a person opens to check."""


def reviewed_of(reviews: Sequence[tuple[int, Mapping[str, Any] | None]]) -> Reviewed:
    judged: list[Judged] = []
    unreadable = 0
    for fixture_id, findings in reviews:
        found, bad = judged_of(fixture_id, findings)
        judged += found
        unreadable += bad
    denied, doubts = Tally(), Tally()
    by_origin: dict[str, Tally] = defaultdict(Tally)
    for j in judged:
        if j.verdict == DENIED:
            denied = denied.plus(j)
            by_origin[j.origin] = by_origin[j.origin].plus(j)
        elif j.verdict == DOUBT_RESOLVED:
            doubts = doubts.plus(j)
    return Reviewed(matches=len(reviews), judged=len(judged), unreadable=unreadable, denied=denied, denied_by_origin=dict(sorted(by_origin.items())),
                    doubts=doubts, matches_with_denied=len({j.fixture_id for j in judged if j.verdict == DENIED}),
                    matches_with_not_replaced=tuple(sorted({j.fixture_id for j in judged if j.verdict == DENIED and not j.replaced})))


# ── B: whether a pass saw the line-up ────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Seen:
    """The matches of the window with a confirmed line-up. ``without_pass``: the AI never passed over them, so there was nothing to re-decide;
    they are said apart and are not part of the share."""

    with_pass: int
    seen: int
    without_pass: int

    @property
    def not_seen(self) -> int:
        return self.with_pass - self.seen

    @property
    def share(self) -> float | None:
        return None if self.with_pass == 0 else self.seen / self.with_pass


def seen_of(rows: Sequence[Mapping[str, Any]]) -> Seen:
    passed = [r for r in rows if r["had_pass"]]
    return Seen(with_pass=len(passed), seen=sum(1 for r in passed if r["seen"]), without_pass=len(rows) - len(passed))


# ── C: the reports without a player id ───────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Unjudged:
    """Reports of absence from before the kick-off of matches with a line-up that name no player id. ``negative``: the ones that say out or
    doubtful; ``standing``: of those, the ones whose status is not ``OUTDATED`` now."""

    reports: int
    negative: int
    standing: int
    by_origin: Mapping[str, int]


def unjudged_of(rows: Sequence[Mapping[str, Any]]) -> Unjudged:
    by_origin: dict[str, int] = defaultdict(int)
    reports = negative = standing = 0
    for r in rows:
        n = int(r["n"])
        reports += n
        by_origin[str(r["origin"])] += n
        if r["assertion"] in NEGATIVE:
            negative += n
            standing += n if r["status"] != REPLACED else 0
    return Unjudged(reports=reports, negative=negative, standing=standing, by_origin=dict(sorted(by_origin.items())))


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────

REVIEWS_SQL: Final = """
SELECT DISTINCT ON (m.fixture_id) m.fixture_id, m.findings
  FROM intel.match_postmortems m JOIN core.fixtures f ON f.id = m.fixture_id
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
 ORDER BY m.fixture_id, m.created_at DESC, m.id DESC
"""
"""The latest review of each match that kicked off in the window."""
LINEUPS_SQL: Final = """
SELECT f.id AS fixture_id,
       EXISTS (SELECT 1 FROM ai.fixture_passes p WHERE p.fixture_id = f.id) AS had_pass,
       EXISTS (SELECT 1 FROM ai.evidence e WHERE e.fixture_id = f.id AND e.kind = 'lineup' AND e.origin = 'provider'
                  AND e.retrieved_at < f.kickoff_at AND (e.subject_type IS NULL OR %(typed)s)) AS seen
  FROM core.fixtures f
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id)
"""
UNJUDGED_SQL: Final = """
SELECT e.origin, e.status, e.attributes->>'assertion' AS assertion, count(*) AS n
  FROM core.fixtures f JOIN ai.evidence e ON e.fixture_id = f.id
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND e.retrieved_at < f.kickoff_at
   AND e.kind IN ('injury', 'suspension', 'doubtful') AND e.provider_player_id IS NULL AND (e.subject_type IS NULL OR %(typed)s)
   AND EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id)
 GROUP BY e.origin, e.status, e.attributes->>'assertion'
"""


@dataclass(frozen=True, slots=True)
class Window:
    since: datetime
    until: datetime
    reviewed: Reviewed
    seen: Seen
    unjudged: Unjudged

    @property
    def criterion_met(self) -> bool | None:
        """No denied report left standing. None when no match of the window was reviewed: nothing was judged, so nothing is said."""
        return None if self.reviewed.matches == 0 else self.reviewed.denied.not_replaced == 0


def window(conn: psycopg.Connection[Any], *, until: datetime, days: int = WINDOW_DAYS, typed: bool | None = None) -> Window:
    """The measure of the matches that kicked off in the ``days`` before ``until``. ``typed``: whether the claims of research v2 count in B and
    C; by default what the gate says now."""
    if days < 1:
        raise ValueError("a window has at least one day")
    since = until - timedelta(days=days)
    params = {"since": since, "until": until, "typed": typed_visible(conn) if typed is None else typed}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(REVIEWS_SQL, params)
        reviews = [(int(r["fixture_id"]), r["findings"]) for r in cur.fetchall()]
        cur.execute(LINEUPS_SQL, params)
        lineups = [dict(r) for r in cur.fetchall()]
        cur.execute(UNJUDGED_SQL, params)
        unjudged = [dict(r) for r in cur.fetchall()]
    return Window(since=since, until=until, reviewed=reviewed_of(reviews), seen=seen_of(lineups), unjudged=unjudged_of(unjudged))


__all__ = ["DENIED", "DOUBT_RESOLVED", "NEGATIVE", "REPLACED", "VERDICTS", "VERSION", "WINDOW_DAYS", "Judged", "Reviewed", "Seen", "Tally",
           "Unjudged", "Window", "judged_of", "reviewed_of", "seen_of", "unjudged_of", "window"]
