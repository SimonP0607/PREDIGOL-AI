"""How long a man on the list of absences has not played for his team (PM-05-06, BE-141): ``idle-v1``.

The list says who is out and why, not since when, and the provider's own periods do not say it either: it leaves old ones open for good
(UX-343). In production, on 24-dic-2026, 159 of the absences of the next seven days were of a man who had played for his team: the newest period
of 35 of them had begun before a match he did play, and 13 had none. The matches of his team do tell it: they are counted back from this one until
one he played in.

* **He played** as his own page counts it (``player_appearances``, UX-379): minutes in the provider's sheet or, where his side has none, the
  eleven, the substitutions and the goals of the events.
* **A match may not tell** whether he played: it has neither a sheet nor a line-up, or it has a line-up without a single substitution and he was on
  the bench. It is counted apart (``unknown``): he may be in it.
* **It is about matches, not about his health.** He may have been on the bench before he was out: nobody is said to be injured since a day.
* The matches are the finished ones of his team that we follow, before this one, of the last ``WINDOW`` and no more than ``MATCHES``.

Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

from fbi.api.cache import kept
from fbi.api.repositories import Conn, fetch_all
from fbi.api.services import player_appearances as appearances
from fbi.knowledge import events as ev

VERSION: Final = "idle-v1"
WINDOW: Final = timedelta(days=400)
"""A season and the one before it began: who has not played in it is said to have played none of the matches counted, not that he never did."""
MATCHES: Final = 60
KEPT_SECONDS: Final = 300
"""The matches before a kick-off do not change while it is played: only a correction of the provider does."""

MATCHES_SQL: Final = """
WITH m AS MATERIALIZED (
  SELECT f.id AS fixture_id, f.kickoff_at, f.status_short, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side
    FROM core.fixtures f
   WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.status_group = 'finished' AND f.kickoff_at < %(before)s
     AND f.kickoff_at >= %(since)s
   ORDER BY f.kickoff_at DESC, f.id DESC LIMIT %(limit)s
)
SELECT m.*, s.sheet, s.played, l.eleven, l.started, l.bench
  FROM m
 CROSS JOIN LATERAL (SELECT count(*) > 0 AS sheet, array_agg(x.provider_player_id) FILTER (WHERE x.provider_player_id = ANY(%(men)s)) AS played
                       FROM core.fixture_player_stats_sided x
                      WHERE x.fixture_id = m.fixture_id AND x.source = 'api-football' AND x.team_side = m.side AND x.minutes > 0) s
 CROSS JOIN LATERAL (SELECT bool_or(x.is_starter) IS TRUE AS eleven,
                            array_agg(x.provider_player_id) FILTER (WHERE x.is_starter AND x.provider_player_id = ANY(%(men)s)) AS started,
                            array_agg(x.provider_player_id) FILTER (WHERE NOT x.is_starter AND x.provider_player_id = ANY(%(men)s)) AS bench
                       FROM core.fixture_lineup_players_sided x
                      WHERE x.fixture_id = m.fixture_id AND x.source = 'api-football' AND x.team_side = m.side) l
 ORDER BY m.kickoff_at DESC, m.fixture_id DESC
"""
"""The last matches of a team before a moment, newest first, and what the sheet and the line-up of its side say of some men."""


@dataclass(frozen=True, slots=True)
class Told:
    """A match of the team: which of some men played it, and of which it does not tell."""

    kickoff_at: datetime
    played: frozenset[int]
    silent: frozenset[int]


@dataclass(frozen=True, slots=True)
class Idle:
    """What the matches of his team before this one say of a man."""

    last_played_at: datetime | None
    """The kick-off of the last one he played; None: none of the ones counted."""
    missed: int
    """The ones since then without him; 0: he played the last one."""
    unknown: int
    """The ones since then that do not tell whether he played."""


def tell(match: Mapping[str, Any], read: Iterable[ev.Event], men: frozenset[int]) -> Told:
    """A line of ``MATCHES_SQL`` read; ``read``: its events, asked only where his side has no sheet. Pure."""
    if match["sheet"]:
        return Told(match["kickoff_at"], frozenset(match["played"] or ()), frozenset())
    told = list(read)
    played = frozenset(match["started"] or ()) | {i for i, side in appearances.named_men(told).items() if side == match["side"] and i in men}
    if not match["eleven"]:
        return Told(match["kickoff_at"], played, men - played)
    changed = any(e.kind == ev.SUBSTITUTION and e.side == match["side"] for e in told)
    return Told(match["kickoff_at"], played, frozenset() if changed else frozenset(match["bench"] or ()) - played)


def count(matches: Iterable[Told], numbers: Collection[int]) -> Idle:
    """Of one man, by all his numbers, over the matches of his team, newest first. Pure."""
    missed = unknown = 0
    for m in matches:
        if not m.played.isdisjoint(numbers):
            return Idle(m.kickoff_at, missed, unknown)
        if m.silent.isdisjoint(numbers):
            missed += 1
        else:
            unknown += 1
    return Idle(None, missed, unknown)


def _read(conn: Conn, team_id: int, before: datetime, men: Mapping[int, frozenset[int]]) -> dict[int, Idle]:
    every = frozenset(i for numbers in men.values() for i in numbers)
    rows = fetch_all(conn, MATCHES_SQL, {"team": team_id, "before": before, "since": before - WINDOW, "limit": MATCHES, "men": sorted(every)})
    if not rows:
        return {}
    sources = appearances.sources(conn, [int(r["fixture_id"]) for r in rows if not r["sheet"]])
    matches = [tell(r, () if r["sheet"] else sources.read(r), every) for r in rows]
    return {man: count(matches, numbers) for man, numbers in men.items()}


def of_team(conn: Conn, team_id: int, before: datetime, men: Mapping[int, frozenset[int]]) -> dict[int, Idle]:
    """How long each of ``men`` (the provider's number -> all the numbers he has) had not played for a team at a kick-off; nobody without a match
    of the team to count."""
    if not men:
        return {}
    return kept("idle", (team_id, before), frozenset(men.items()), lambda _: KEPT_SECONDS, lambda: _read(conn, team_id, before, men))


__all__ = ["KEPT_SECONDS", "MATCHES", "VERSION", "WINDOW", "Idle", "Told", "count", "of_team", "tell"]
