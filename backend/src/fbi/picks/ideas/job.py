"""The pass that reads the matches of the next two days and gives, looks at again and settles their picks (IA-635). Started by the worker, by ``FBI_PICK_IDEAS``, in
a process of its own (``scripts.pick_ideas``, PM-13-05): reading a match is work of the processor, and in the worker's it would be taken from the matches in play.

    off     nothing runs (the default).
    shadow  it runs and keeps what it finds; nobody is shown it.
    on      the same, and the owner's preview of the picks reads these and no longer the ones of before (his eighth decision). A reader sees none in any of the
            three: that is the owner's ninth decision, with the numbers before him.

The nearer a match, the more often it is looked at: every pass in its last three hours, when the line-ups come in; every hour of its last day; every four before;
and on every pass while it has a pick, whose figure and price are then never older than a quarter of an hour. A match is one transaction: one that fails leaves nothing half done and does not stop the others. Its pass reads the packet and the prices already stored: no
provider is asked, and no language model.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.api.problem import ApiError
from fbi.api.repositories import Conn as ApiConn
from fbi.picks.ideas import (
    answers,
    choose,
    counts,
    grade,
    prices,
    reasons,
    reviews,
    settle,
    sheet,
    store,
    units,
)
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.choose import Choice
from fbi.picks.ideas.prices import Board
from fbi.picks.parlays import job as parlays

log = structlog.get_logger(__name__)

SWITCH: Final = "FBI_PICK_IDEAS"
COUNTS_SWITCH: Final = "FBI_PICK_COUNTS"
"""``on``: the corners, the cards and the shots are read too, as a catalogue of their own (IA-636; the owner's seventh decision); off by default. Without ``SWITCH`` it is
nothing."""
EVERY_MINUTES: Final = 15
MATCHES_A_PASS: Final = 60
UNREADABLE: Final = (psycopg.Error, ApiError, ValueError, LookupError, ArithmeticError, TypeError, AttributeError, AssertionError)
"""What a match with a shape nobody expected can raise: it is told, and it does not stop the others."""
LEAST_NOTICE: Final = timedelta(minutes=20)
"""A pick is not given when there is no time left to take it."""
SOON: Final = timedelta(hours=3)
GAPS: Final = ((SOON, timedelta(0)), (timedelta(hours=24), timedelta(hours=1)), (cat.HORIZON, timedelta(hours=4)))
"""How long a match waits between two looks, by how near it is."""
LOCK: Final = 635_2026
"""The advisory lock of the pass: a second one leaves it to the first."""

DUE_SQL: Final = """
SELECT f.id, f.kickoff_at, (SELECT l.looked_at FROM intel.pick_looks l WHERE l.fixture_id = f.id) AS looked_at,
       EXISTS (SELECT 1 FROM intel.idea_picks p WHERE p.fixture_id = f.id AND p.version = ANY(%(all)s) AND p.scope = 'pick') AS given
  FROM core.fixtures f
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id)
 ORDER BY f.kickoff_at, f.id
"""

LOOKED_SQL: Final = """
INSERT INTO intel.pick_looks (fixture_id, looked_at) VALUES (%(f)s, %(at)s)
ON CONFLICT (fixture_id) DO UPDATE SET looked_at = greatest(intel.pick_looks.looked_at, EXCLUDED.looked_at)
"""
"""A match was looked at, whatever was found: a look that finds nothing new leaves no reading, and the next pass is another process."""
STARTED_SQL: Final = "DELETE FROM intel.pick_looks l USING core.fixtures f WHERE f.id = l.fixture_id AND f.kickoff_at <= %(at)s"


def mode(env: Mapping[str, str] | None = None) -> str:
    word = (os.environ if env is None else env).get(SWITCH, "off").strip().lower()
    return word if word in ("shadow", "on") else "off"


def with_counts(env: Mapping[str, str] | None = None) -> bool:
    return (os.environ if env is None else env).get(COUNTS_SWITCH, "off").strip().lower() == "on"


@dataclass
class Report:
    due: int = 0
    looked: int = 0
    readings: int = 0
    given: int = 0
    studied: int = 0
    settled: int = 0
    graded: int = 0
    offered: int = 0
    """The matches kept with what they can put in a parlay (IA-726)."""
    failed: int = 0
    skipped: str | None = None
    events: Counter[str] = field(default_factory=Counter)
    why_not: Counter[str] = field(default_factory=Counter)
    unbacked: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def rows(self) -> int:
        return self.readings + self.given + self.studied + self.settled + self.graded + sum(self.events.values())

    def as_log(self) -> dict[str, Any]:
        return {"due": self.due, "looked": self.looked, "readings": self.readings, "given": self.given, "studied": self.studied, "settled": self.settled,
                "graded": self.graded, **({"offered": self.offered} if self.offered else {}), "failed": self.failed, "events": dict(self.events), "why_not": dict(self.why_not), "unbacked": self.unbacked[:5],
                "errors": self.errors[:3], **({} if self.skipped is None else {"skipped": self.skipped})}


def due(conn: psycopg.Connection[Any], at: datetime) -> list[int]:
    """The matches to look at on this pass: the ones with a pick, and then the nearest first."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"at": at, "until": at + cat.HORIZON, "all": list(cat.GIVEN)})
        rows = cur.fetchall()
    given = [int(r["id"]) for r in rows if r["given"]]
    others: list[int] = []
    for r in rows:
        fid, away = int(r["id"]), r["kickoff_at"] - at
        wait = next((gap for limit, gap in GAPS if away <= limit), GAPS[-1][1])
        if not r["given"] and (r["looked_at"] is None or at - r["looked_at"] >= wait):
            others.append(fid)
    return [*given, *others][:MATCHES_A_PASS]


@dataclass(frozen=True, slots=True)
class Look:
    """A match read whole: its sheet, its prices and what becomes of each idea."""

    sheet: sheet.Sheet
    board: Board
    choices: tuple[Choice, ...]


def look(conn: ApiConn, fixture_id: int, *, at: datetime, priced: bool = False, counted: bool = False, offered: bool = False) -> Look | None:
    """Reads a match at ``at``: None when it has no story to tell yet. The prices are read only where a reading holds, or when they are asked for (``priced``);
    ``counted``: with its corners, its cards and its shots; ``offered``: the ones of its five markets in any case, for the parlays (IA-726)."""
    page = sheet.read(conn, fixture_id, at=at)
    if page is None:
        return None
    found = (*reasons.readings(page), *(counts.readings(page) if counted else ()))
    held = [r for r in found if r.why_not is None and page.kind != "friendly"]
    asked = counted and (priced or any(r.idea.apart and counts.of_the_count(r) and counts.readable(page, r.idea) for r in held))
    board = prices.read(conn, fixture_id, at=at, counts=counts.UNITS if asked else ()) if asked or priced or offered or (page.has_stats and held) else Board()
    return Look(page, board, choose.decide(found, page, board, at=at))


def _keep(conn: psycopg.Connection[Any], seen: Look, held: Sequence[store.Held], report: Report, *, at: datetime, code_version: str) -> None:
    """What a look leaves: each pick already given as it stands now, the reading when it says something new, and the new picks."""
    steps = {h.id: s for h in held if (s := reviews.review(h, seen.choices, seen.sheet, seen.board, at=at)) is not None}
    standing = {h.id: h for h in held if h.stands and (h.id not in steps or steps[h.id].event in store.STANDING)}
    for h in held:  # a withdrawn pick that is worth it again comes back only where there is still room for it: two a match, of different families
        if not h.stands and h.id in steps and steps[h.id].event in store.STANDING:
            if len(standing) >= cat.PER_MATCH or any(s.family == h.family for s in standing.values()):
                del steps[h.id]
            else:
                standing[h.id] = h
    known = {(h.idea, h.scope) for h in held}
    new: list[tuple[Choice, dict[str, Any]]] = []
    left: dict[units.Bound, float] | None = None
    if seen.sheet.kickoff_at - at >= LEAST_NOTICE:
        families = {h.family for h in standing.values()}
        room = cat.PER_MATCH - len(standing)
        for c in sorted((c for c in seen.choices if c.outcome != "sin_pick" and (c.idea.name, c.outcome) not in known), key=lambda c: (c.idea.apart, -c.strength)):
            if c.outcome == "pick" and (room <= 0 or c.idea.family in families):
                continue
            kept = answers.content(c, seen.sheet)
            if lacking := answers.unbacked(kept):  # a number of the words its data does not have: it is not given
                report.unbacked.append(f"{seen.sheet.fixture_id}:{c.idea.name}:{','.join(lacking)}")
                continue
            stake = units.weigh(c, seen.sheet, seen.board)
            if stake.units is not None:  # held to what is left of its match, of its competition that day and of its day
                if left is None:
                    left = units.room(conn, seen.sheet.fixture_id, leaving=[h.id for h in held if h.stands and h.id not in standing],
                                      back=[h.id for h in held if not h.stands and h.id in standing])
                stake = units.within(stake, left)
                left = units.less(left, stake.units)
            new.append((c, {**kept, "stake": stake.kept()}))
            if c.outcome == "pick":
                room -= 1
                families.add(c.idea.family)
    read: dict[str, int | None] = {}
    for version in cat.VERSIONS:  # each catalogue is a reading of its own
        if of := [c for c in seen.choices if c.idea.version == version]:
            read[version] = store.save_reading(conn, seen.sheet, of, version=version, code_version=code_version, force=any(c.idea.version == version for c, _ in new))
            report.readings += read[version] is not None
    given: dict[str, int] = {}
    for c, kept in new:
        reading_id = read[c.idea.version]
        assert reading_id is not None
        detail = reviews.state_of(c.reading, seen.sheet)
        pick_id = store.give(conn, reading_id, c, seen.sheet, kept, code_version=code_version, detail=detail)
        if pick_id is None:
            continue
        if c.outcome == "pick":  # one that is only studied takes nobody's place
            given[c.idea.family] = pick_id
        store.say_now(conn, pick_id, c.price, at=at)
        report.given += c.outcome == "pick"
        report.studied += c.outcome == "estudio"
    for h in held:
        store.say_now(conn, h.id, seen.board.get(h.market, h.selection, h.line), at=at)
        step = steps.get(h.id)
        if step is None:
            continue
        replaced = given.get(h.family) if step.event == "retirado" and h.stands else None  # another pick of the same family takes its place
        event: store.Event = "cambiado" if replaced is not None else step.event
        store.add_event(conn, h.id, at=at, event=event, moved_by=step.moved_by, reason=step.reason, price=step.price, detail=step.detail, replaced_by=replaced)
        report.events[event] += 1


def run_pass(conn: psycopg.Connection[Any], *, at: datetime, code_version: str, fixture_ids: Sequence[int] | None = None, commit: bool = True) -> Report:
    """One pass: the matches whose turn it is, each whole or not at all, and the picks whose match is over. ``commit``: False leaves the caller's transaction as
    its own (the tests)."""
    report = Report()
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not got[0]:
        report.skipped = "another pass is running"
        return report
    try:
        ids = list(fixture_ids) if fixture_ids is not None else due(conn, at)
        if commit:
            conn.commit()  # each match is a transaction of its own
        report.due = len(ids)
        for fid in ids:
            try:
                with conn.transaction():
                    _one(conn, fid, report, at=at, code_version=code_version)
                    conn.execute(LOOKED_SQL, {"f": fid, "at": at})
            except UNREADABLE as exc:
                report.failed += 1
                report.errors.append(f"{fid}: {type(exc).__name__}: {exc}"[:200])
                log.warning("pick_ideas.match_failed", fixture_id=fid, error=f"{type(exc).__name__}: {exc}"[:300])
        with conn.transaction():
            report.settled = settle.settle_pass(conn, at=at)
            report.graded = grade.grade_pass(conn, at=at)
            conn.execute(STARTED_SQL, {"at": at})
    finally:
        if commit:
            conn.rollback()  # what was left half done; what was written is already committed
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


def _one(conn: psycopg.Connection[Any], fixture_id: int, report: Report, *, at: datetime, code_version: str) -> None:
    held, offered = store.held(conn, fixture_id), parlays.mode() != "off"
    seen = look(conn, fixture_id, at=at, priced=bool(held), counted=with_counts(), offered=offered)
    if seen is None:
        return
    report.looked += 1
    report.why_not.update(c.why_not for c in seen.choices if c.why_not is not None and len(c.reading.layers_for) >= cat.MIN_LAYERS)
    _keep(conn, seen, held, report, at=at, code_version=code_version)
    if offered:
        try:
            with conn.transaction():  # the picks of the match are kept whatever becomes of this
                parlays.keep(conn, seen.sheet, seen.board, seen.choices, at=at)
            report.offered += 1
        except UNREADABLE as exc:
            report.errors.append(f"{fixture_id}: parlays: {type(exc).__name__}: {exc}"[:200])
            log.warning("parlay_ideas.match_failed", fixture_id=fixture_id, error=f"{type(exc).__name__}: {exc}"[:300])
