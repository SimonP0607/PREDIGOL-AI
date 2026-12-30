"""The measured record of a source on who plays (IA-554: the owner's fifth axis, step 3; his yes of 24 Dec 2026).

WHY. The certainty of a piece of news was the list its source is in: a known outlet was PROBABLE, a site nobody had listed was a RUMOR.
Read in production on 24 Dec 2026 over 14 days, every «he is out» of the web set against the official matchday list of its match
(5,354 judged): the absences of the sites nobody listed HELD as often as the known outlets' (93.5 % against 93.2 %), while a known outlet
whose pages list the injured of a live blog held 52 %. What tells a source that can be believed from one that cannot is what it has got
right, and the provider gives the answer for every match: who was named for it.

WHAT IS JUDGED. A fact of the web (research v1) that says a player is OUT - an injury or a suspension - read before the kick-off of a
match that has been played, whose player the two squads of the match told (``attributes.squad_player_id``, IA-553), when the official
lists of BOTH sides are whole (``fbi.ai.evidence.WHOLE_LIST``). It HELD when the player is not in the list of his team - not in the
eleven, not on the bench. One match, one player and one source count once, however many pages of the source said it. Why he was out is
not judged: the list says who was named, not what he has.

THE RECORD of a source as of a moment: the facts judged in the matches kicked off in the ``WINDOW`` before it, settled ``SETTLED`` ago
(so a match never counts for its own news, and nothing of a match in play). A source FAILS with ``MIN_JUDGED`` or more judged and under
``MIN_RATE`` of them held; with fewer it has no record yet, and no record is not a failure. Nothing is stored: the record is read again
from the facts and the lists, which never change, so the record of any past moment can be read again as it was.

THE SEED (``source_record_seed.json``). The facts stored before IA-553 carry no player, so the record would start empty and a source
that fails today would take weeks to be seen failing. The seed holds, per day of kick-off and source, how many of those facts were judged
and how many held, told once by the names (``scripts/ia_source_record.py --seed``: the squads and ``fbi.ai.web_players``, the reading the
owner's sample was made with). It covers the matches kicked off up to its ``cut``; the facts themselves cover the ones after. Thirty days
on, no day of the seed is inside the window and the file can go.

What it decides: ``fbi.ai.evidence._base_status``, for the stories of who plays that only the web tells. Nothing else reads it.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.ai import web_players
from fbi.ai.evidence import WHOLE_LIST

log = structlog.get_logger(__name__)

VERSION: Final = "source-record-v1"
WINDOW: Final = timedelta(days=30)
SETTLED: Final = timedelta(hours=3)
"""A match counts once it kicked off this long ago: its official list is in, and it is not the match a pass is preparing."""
MIN_JUDGED: Final = 20
MIN_RATE: Final = (4, 5)
"""Under four in five held, with ``MIN_JUDGED`` or more judged, a source fails (the owner's sample: 80 %). As a fraction: no rounding."""
SEED_FILE: Final = Path(__file__).with_name("source_record_seed.json")
SEED_VERSION: Final = "source-record-seed-v1"

Record = dict[str, tuple[int, int]]
"""Source (the host as ``ai.evidence.source_domain`` keeps it) -> (facts judged, facts that held)."""

RECORD_SQL: Final = """
WITH said AS (
    SELECT DISTINCT e.fixture_id, e.source_domain AS domain, (e.attributes->>'squad_player_id')::bigint AS player,
           CASE WHEN e.team_id = f.home_team_id THEN 'home' WHEN e.team_id = f.away_team_id THEN 'away' END AS side
      FROM core.fixtures f JOIN ai.evidence e ON e.fixture_id = f.id
     WHERE f.kickoff_at > %(since)s AND f.kickoff_at <= %(until)s
       AND e.origin = 'web' AND e.subject_type IS NULL AND e.kind IN ('injury', 'suspension')
       AND e.attributes->>'assertion' = 'out' AND e.attributes->>'squad_player_id' ~ '^[0-9]{1,12}$'
       AND e.source_domain IS NOT NULL AND e.retrieved_at <= f.kickoff_at
), whole AS (
    SELECT lp.fixture_id
      FROM core.fixture_lineup_players_sided lp
     WHERE lp.fixture_id IN (SELECT fixture_id FROM said)
     GROUP BY lp.fixture_id
    HAVING count(DISTINCT lp.provider_player_id) FILTER (WHERE lp.team_side = 'home') >= %(whole)s
       AND count(DISTINCT lp.provider_player_id) FILTER (WHERE lp.team_side = 'away') >= %(whole)s
)
SELECT s.domain, count(*) AS judged,
       count(*) FILTER (WHERE NOT EXISTS (SELECT 1 FROM core.fixture_lineup_players_sided lp
                                           WHERE lp.fixture_id = s.fixture_id AND lp.team_side = s.side
                                             AND lp.provider_player_id = s.player)) AS held
  FROM said s JOIN whole w ON w.fixture_id = s.fixture_id
 WHERE s.side IS NOT NULL GROUP BY 1
"""
"""What the facts themselves say (module docstring, WHAT IS JUDGED), per source, over the matches kicked off in ``(since, until]``. From
the facts to the lists: only the lists of the matches somebody said something of are counted (the cycle reads this once a run)."""


@dataclass(frozen=True)
class Seed:
    """What was judged by the names before the facts carried their player: per day of kick-off (UTC) and source, (judged, held)."""

    cut: datetime | None = None
    """The seed is of the matches kicked off up to here; the facts themselves are read for the ones after. None: no seed."""
    days: Mapping[date, Mapping[str, tuple[int, int]]] = field(default_factory=dict)


def parse_seed(raw: Any) -> Seed:
    """A seed from what its file holds; anything that is not one - no file, another version, a shape that is not this - is no seed. Pure."""
    if not isinstance(raw, Mapping) or raw.get("version") != SEED_VERSION or not isinstance(raw.get("days"), Mapping):
        return Seed()
    try:
        cut = datetime.fromisoformat(str(raw["cut"]))
        days = {date.fromisoformat(str(day)): {str(domain): (int(pair[0]), int(pair[1])) for domain, pair in per.items()}
                for day, per in raw["days"].items()}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        return Seed()
    if cut.tzinfo is None or any(n < h or h < 0 for per in days.values() for n, h in per.values()):
        return Seed()
    return Seed(cut, days)


@lru_cache(maxsize=1)
def seed() -> Seed:
    """The seed of the code that is running (``SEED_FILE``), read once."""
    try:
        return parse_seed(json.loads(SEED_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return Seed()


def seeded(s: Seed, *, at: datetime) -> Record:
    """What the seed adds to the record as of ``at``: its days that are whole inside the window - and, for a moment before its cut, only
    the days settled by then, so the record of a past moment never counts a match that had not been played. Pure."""
    out: dict[str, list[int]] = {}
    if s.cut is None:
        return {}
    for day, per in s.days.items():
        opens = datetime.combine(day, time.min, tzinfo=UTC)
        if opens < at - WINDOW or (at < s.cut and opens + timedelta(days=1) > at - SETTLED):
            continue
        for domain, (n, h) in per.items():
            got = out.setdefault(domain, [0, 0])
            got[0] += n
            got[1] += h
    return {d: (n, h) for d, (n, h) in out.items()}


def merged(a: Mapping[str, tuple[int, int]], b: Mapping[str, tuple[int, int]]) -> Record:
    """Two records of matches that are not the same ones, as one. Pure."""
    out = dict(a)
    for domain, (n, h) in b.items():
        had = out.get(domain, (0, 0))
        out[domain] = (had[0] + n, had[1] + h)
    return out


def fails(judged: int, held: int) -> bool:
    """Does a source with this record fail (``MIN_JUDGED``, ``MIN_RATE``)? Pure."""
    return judged >= MIN_JUDGED and held * MIN_RATE[1] < judged * MIN_RATE[0]


def record(conn: psycopg.Connection[Any], *, at: datetime, known: Seed | None = None) -> Record:
    """The record of every source as of ``at``: the seed's days and, for the matches after its cut, what the facts say. Reads only."""
    s = seed() if known is None else known
    since = at - WINDOW
    if s.cut is not None:
        since = max(since, s.cut)
    counted: Record = {}
    if since < at - SETTLED:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(RECORD_SQL, {"since": since, "until": at - SETTLED, "whole": WHOLE_LIST})
            counted = {str(r["domain"]): (int(r["judged"]), int(r["held"])) for r in cur.fetchall()}
    return merged(seeded(s, at=at), counted)


def failing(conn: psycopg.Connection[Any], *, at: datetime, known: Seed | None = None) -> frozenset[str]:
    """The sources whose record on who plays fails as of ``at``. In a savepoint: a record that cannot be read fails nobody - the
    statuses are decided as for sources with no record yet - and never stops the pass that asked."""
    try:
        with conn.transaction():
            return frozenset(d for d, (n, h) in record(conn, at=at, known=known).items() if fails(n, h))
    except psycopg.Error as exc:
        log.warning("source_record.unreadable", error=type(exc).__name__)
        return frozenset()


FACTS_SQL: Final = """
SELECT e.id, e.fixture_id, e.team_id, e.source_domain, e.attributes->>'player_name' AS player, e.attributes->>'squad_player_id' AS told,
       COALESCE(e.attributes->>'claim_as_written', e.claim) AS written, f.home_team_id, f.away_team_id, th.name AS home, ta.name AS away,
       f.kickoff_at
  FROM ai.evidence e JOIN core.fixtures f ON f.id = e.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE e.origin = 'web' AND e.subject_type IS NULL AND e.kind IN ('injury', 'suspension') AND e.attributes->>'assertion' = 'out'
   AND e.attributes->>'player_name' IS NOT NULL AND e.source_domain IS NOT NULL AND e.retrieved_at <= f.kickoff_at
   AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(cut)s
 ORDER BY f.kickoff_at, e.id
"""
LISTS_SQL: Final = """
SELECT fixture_id, team_side, array_agg(DISTINCT provider_player_id) AS players
  FROM core.fixture_lineup_players_sided
 WHERE fixture_id = ANY(%(fixtures)s) GROUP BY 1, 2
"""


def judged_by_names(conn: psycopg.Connection[Any], *, since: datetime, cut: datetime) -> tuple[list[tuple[datetime, str, bool]], dict[str, int]]:
    """THE SEED's reading: every «he is out» of the web in the matches kicked off in ``(since, cut]``, judged against the official
    list as the record judges it (module docstring), with one difference - the player is the one the fact carries, else the one the two
    squads tell from the name it wrote (``fbi.ai.web_players.place``: the facts stored before IA-553 carry none). Once per match, player
    and source: (kick-off, source, did it hold), and how many facts were left out and why. Reads only."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(FACTS_SQL, {"since": since, "cut": cut})
        facts = [dict(r) for r in cur.fetchall()]
        fixtures = sorted({int(r["fixture_id"]) for r in facts})
        teams = sorted({int(t) for r in facts for t in (r["home_team_id"], r["away_team_id"])})
        cur.execute(LISTS_SQL, {"fixtures": fixtures})
        listed = {(int(r["fixture_id"]), str(r["team_side"])): {int(x) for x in r["players"] or []} for r in cur.fetchall()}
        members: dict[int, list[dict[str, Any]]] = defaultdict(list)
        cur.execute(web_players.SQUADS_SQL, {"teams": teams})
        for r in cur.fetchall():
            members[int(r["team_id"])].append(dict(r))
    known: dict[int, web_players.Squads] = {}
    seen: set[tuple[int, int, str]] = set()
    out: list[tuple[datetime, str, bool]] = []
    left: dict[str, int] = defaultdict(int)
    for r in facts:
        fid = int(r["fixture_id"])
        if not all(len(listed.get((fid, side), ())) >= WHOLE_LIST for side in ("home", "away")):
            left["no whole official list"] += 1
            continue
        side = "home" if r["team_id"] == r["home_team_id"] else "away" if r["team_id"] == r["away_team_id"] else None
        if side is None:
            left["of neither team"] += 1
            continue
        player = int(r["told"]) if r["told"] and str(r["told"]).isdigit() else None
        if player is None:
            if fid not in known:
                rows = members.get(int(r["home_team_id"]), []) + members.get(int(r["away_team_id"]), [])
                known[fid] = web_players.squads((int(r["home_team_id"]), str(r["home"])), (int(r["away_team_id"]), str(r["away"])), rows)
            placed = web_players.place(r["player"], r["written"] or "", side=side, known=known[fid])
            player, side = placed.player_id, placed.side
        if player is None:
            left["player not told"] += 1
            continue
        key = (fid, player, str(r["source_domain"]))
        if key in seen:
            left["said again by the same source"] += 1
            continue
        seen.add(key)
        out.append((r["kickoff_at"], str(r["source_domain"]), player not in listed[(fid, side)]))
    return out, dict(left)


def seed_document(judged: Iterable[tuple[datetime, str, bool]], *, cut: datetime) -> dict[str, Any]:
    """The document of a seed (``SEED_FILE``) from facts already judged - (kick-off of the match, source, did it hold), one per match,
    player and source - of the matches kicked off up to ``cut``. Pure; ``parse_seed`` reads it back."""
    days: dict[str, dict[str, list[int]]] = {}
    for kickoff, domain, held in judged:
        if kickoff > cut:
            continue
        got = days.setdefault(kickoff.astimezone(UTC).date().isoformat(), {}).setdefault(domain, [0, 0])
        got[0] += 1
        got[1] += int(held)
    return {"version": SEED_VERSION, "record": VERSION, "cut": cut.astimezone(UTC).isoformat(),
            "days": {day: dict(sorted(per.items())) for day, per in sorted(days.items())}}


__all__ = ["MIN_JUDGED", "MIN_RATE", "RECORD_SQL", "SEED_FILE", "SEED_VERSION", "SETTLED", "VERSION", "WINDOW", "Record", "Seed", "failing",
           "fails", "judged_by_names", "merged", "parse_seed", "record", "seed", "seed_document", "seeded"]
