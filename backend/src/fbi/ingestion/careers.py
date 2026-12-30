"""What each player did in every season of his career, not only in the ones PrediGol follows (BE-152; the owner, 28 Dec 2026: «las cifras de cada jugador en todas sus
temporadas»). ``FBI_PLAYER_CAREERS``, off by default.

The clubs of a player's career are known season by season (``core.player_team_seasons``, 36,502 players); what he did there, only in the competitions and seasons we
follow. On 28 Dec 2026 the figures of 314,746 (player, club, season) were missing, in 50,362 seasons of a club.

HOW IT ASKS. One request a player and season would be 224,000. A club's season comes in pages of 20 players, 2.3 pages on average, with every competition it played, so a
club is asked whole when ``TOGETHER`` or more of our players are missing in that season of it, and a player alone - all his clubs of that season in one request - otherwise:
some 95,000 requests in all. Only finished seasons: the ones in play are the weekly sweep's (``core.player_season_stats``).

WHERE IT WAITS. In the queue of the history (``raw.backfill_tasks``, kind ``player_careers``), so a restart loses nothing and nothing is asked twice; but in a run and a lane
of its own, after the history of that hour and with what is left of its requests. It stops for the day when fewer than ``FLOOR`` of the day's budget are left: the matches
in play stop at 3,000 and the prices at 6,000, so they never notice it.

WHAT IT KEEPS (``core.player_career_stats``). One row per player, season, club and competition, only of the players whose career we know - a club's page brings the other
ones too, which stay in the stored answer - and only where he played: a season on the bench says nothing. What the weekly sweep already has is not written twice.
A figure that cannot be (13 minutes less than none, three times in 47,710 answers) is not recorded: the table refuses it, and with it went the page of the other 19 (BE-157).
"""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.ingestion.season_stats import player_season_rows
from fbi.providers.lanes import QUIET_END, QUIET_START

KIND: Final = "player_careers"
"""The queue's kind, and the ledger's name of its runs (``job_type``)."""
VERSION: Final = "careers-1"
TIER: Final = 90
"""Behind every other unit of the queue, whoever reads it."""
TOGETHER: Final = 3
"""Players of ours missing in one season of a club from which the club is asked whole: its season is 2.3 pages on average, so two players cost less one by one."""
OLDEST: Final = 1990
FLOOR: Final = 15_000
"""Requests of the day's own budget it never touches."""
BATCH: Final = 5_000
FIGURES: Final[tuple[str, ...]] = ("appearances", "lineups", "minutes", "goals", "assists", "yellow_cards", "red_cards", "penalties_scored", "goals_conceded", "saves", "rating")
RATING_MAX: Final = 10
AGAIN_AFTER: Final = timedelta(days=1)
"""A unit that failed three times is asked once more when nothing else waits and this long has passed: what stopped it may have been ours, and a release since then."""


def enabled() -> bool:
    """``FBI_PLAYER_CAREERS``, read at each pass."""
    return os.environ.get("FBI_PLAYER_CAREERS", "0").strip().lower() in {"1", "on", "true", "yes"}


def awake(at: datetime) -> bool:
    """Not during the server's nightly copies (``fbi.providers.lanes.QUIET_START``): it is a fill, and it waits an hour."""
    return not QUIET_START <= at.astimezone(UTC).time() < QUIET_END


def last_finished(at: datetime) -> int:
    """The newest season every competition has finished by ``at``. A season bears the year it begins in, and the European ones end in June: until August, the one before last."""
    return at.year - (1 if at.month >= 8 else 2)


MISSING_SQL: Final = """
WITH career AS (
    SELECT x.provider_player_id AS player, x.provider_team_id AS team, s AS season, max(x.observed_at) AS told
      FROM core.player_team_seasons_latest x CROSS JOIN LATERAL unnest(x.seasons) s
     WHERE x.provider_team_id > 0 AND s BETWEEN %(oldest)s AND %(last)s
     GROUP BY 1, 2, 3
), held AS (
    SELECT provider_player_id AS player, provider_team_id AS team, season FROM core.player_career_stats
    UNION
    SELECT provider_player_id, provider_team_id, season FROM core.player_season_stats
), asked AS (
    SELECT batch_key, season, min(completed_at) AS done_at FROM raw.backfill_tasks WHERE kind = %(kind)s AND COALESCE(page, 1) = 1 GROUP BY 1, 2
)
SELECT c.player, c.team, c.season, club.batch_key IS NOT NULL AS club_asked
  FROM career c
  LEFT JOIN held h USING (player, team, season)
  LEFT JOIN asked him ON him.batch_key = 'player:' || c.player AND him.season = c.season
  LEFT JOIN asked club ON club.batch_key = 'team:' || c.team AND club.season = c.season
 WHERE h.player IS NULL AND him.batch_key IS NULL AND (club.batch_key IS NULL OR club.done_at < c.told)
"""
"""The seasons of our players' careers without a figure that nobody has asked for. A club that was asked answered for the players we knew then: one whose career came later
is asked alone. What was asked and did not come is not asked again: the source does not have it."""


@dataclass(frozen=True, slots=True)
class Unit:
    """One thing to ask: a season of a club, or of a player."""

    season: int
    team: int | None
    player: int | None
    priority: int
    """The queue takes the lowest first: the newest season, and in it the clubs with most of our players missing."""

    @property
    def key(self) -> str:
        return f"team:{self.team}" if self.team is not None else f"player:{self.player}"

    @property
    def params(self) -> dict[str, int]:
        return {"team": self.team, "season": self.season, "page": 1} if self.team is not None else {"id": int(self.player or 0), "season": self.season}


MEN_MAX: Final = 100


def units_of(missing: Iterable[tuple[int, int, int, bool]], *, newest: int) -> list[Unit]:
    """(player, club, season, the club was asked) -> what to ask, in order. Pure."""
    rows = list(missing)
    waiting = Counter((team, season) for _, team, season, asked in rows if not asked)
    clubs = {k for k, men in waiting.items() if men >= TOGETHER}
    alone = {(player, season) for player, team, season, asked in rows if asked or (team, season) not in clubs}

    def priority(season: int, men: int) -> int:
        return (newest - season) * MEN_MAX + MEN_MAX - min(men, MEN_MAX)

    found = [Unit(season, team, None, priority(season, waiting[team, season])) for team, season in clubs]
    found += [Unit(season, None, player, priority(season, 1)) for player, season in alone]
    return sorted(found, key=lambda u: (u.priority, u.team is None, u.team or 0, u.player or 0))


AGAIN_SQL: Final = """
UPDATE raw.backfill_tasks SET status = 'pending', attempts = 0, started_at = NULL, updated_at = %(at)s
 WHERE kind = %(kind)s AND status = 'failed' AND updated_at < %(before)s
"""


def seed(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Put in the queue what is missing and nobody asked for, and what failed more than a day ago. Nothing while some of it still waits, or when a unit was already added
    today: reading what is missing takes some four seconds. Returns the units added."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute("SELECT count(*) FILTER (WHERE status IN ('pending', 'running')), max(created_at) FROM raw.backfill_tasks WHERE kind = %s", (KIND,))
        waiting, newest = cur.fetchone() or (0, None)
        if waiting:
            conn.commit()
            return 0
        cur.execute(AGAIN_SQL, {"kind": KIND, "at": at, "before": at - AGAIN_AFTER})
        again = max(cur.rowcount, 0)
        if newest is not None and newest.date() == at.date():
            conn.commit()
            return again
        cur.execute("SET LOCAL statement_timeout = '120s'")
        newest_season = last_finished(at)
        cur.execute(MISSING_SQL, {"oldest": OLDEST, "last": newest_season, "kind": KIND})
        units = units_of(((int(a), int(b), int(c), bool(d)) for a, b, c, d in cur.fetchall()), newest=newest_season)
        added = again
        for start in range(0, len(units), BATCH):
            part = units[start:start + BATCH]
            cur.execute(
                "INSERT INTO raw.backfill_tasks (kind, provider_league_id, season, priority, endpoint, params, page, batch_key, tier, created_at) "
                "SELECT %s, 0, u.season, u.priority, '/players', u.params::jsonb, u.page, u.key, %s, %s "
                "  FROM unnest(%s::int[], %s::int[], %s::text[], %s::int[], %s::text[]) AS u(season, priority, params, page, key) ON CONFLICT DO NOTHING",
                (KIND, TIER, at, [u.season for u in part], [u.priority for u in part], [json.dumps(u.params) for u in part],
                 [1 if u.team is not None else None for u in part], [u.key for u in part]))
            added += max(cur.rowcount, 0)
    conn.commit()
    return added


KNOWN_SQL: Final = "SELECT DISTINCT provider_player_id FROM core.player_team_seasons WHERE provider_player_id = ANY(%s)"
SWEPT_SQL: Final = """
SELECT DISTINCT provider_player_id, season, provider_team_id, provider_league_id FROM core.player_season_stats
 WHERE provider_player_id = ANY(%s) AND season = ANY(%s)
"""
_COLUMNS: Final = ("provider_player_id", "season", "provider_team_id", "provider_league_id", *FIGURES, "fetched_at", "payload_hash", "normalizer_version")
WRITE_SQL: Final = f"""
INSERT INTO core.player_career_stats ({", ".join(_COLUMNS)}) VALUES ({", ".join(["%s"] * len(_COLUMNS))})
ON CONFLICT (provider_player_id, season, provider_team_id, provider_league_id) DO UPDATE
   SET {", ".join(f"{c} = EXCLUDED.{c}" for c in _COLUMNS[4:])}
 WHERE EXCLUDED.fetched_at >= player_career_stats.fetched_at
"""


def _figure(name: str, value: Any) -> Any:
    """What the source says, or None when it cannot be: nobody plays -13 minutes, and no mark is over 10. A mark of 0 is none given."""
    if value is None or value < 0 or (name == "rating" and not 0 < value <= RATING_MAX):
        return None
    return value


def rows_of(body: Mapping[str, Any]) -> dict[tuple[int, int, int, int], tuple[Any, ...]]:
    """(player, season, club, competition) -> his figures, of an answer of ``/players``: where he played. Pure."""
    out: dict[tuple[int, int, int, int], tuple[Any, ...]] = {}
    for keys, values in player_season_rows(body):
        figures = {c: _figure(c, values[c]) for c in FIGURES}
        if not any(figures[c] for c in ("appearances", "lineups", "minutes")):
            continue
        out[keys["provider_player_id"], keys["season"], keys["provider_team_id"], keys["provider_league_id"]] = tuple(figures[c] for c in FIGURES)
    return out


def apply(conn: psycopg.Connection[Any], body: Mapping[str, Any], *, payload_hash: str, fetched_at: datetime) -> int:
    """Keep what an answer says of the players whose career we know. The rows written."""
    said = rows_of(body)
    if not said:
        return 0
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(KNOWN_SQL, (sorted({k[0] for k in said}),))
        known = {int(r[0]) for r in cur.fetchall()}
        cur.execute(SWEPT_SQL, (sorted(known), sorted({k[1] for k in said})))
        swept = {(int(a), int(b), int(c), int(d)) for a, b, c, d in cur.fetchall()}
        rows = [(*key, *figures, fetched_at, payload_hash, VERSION) for key, figures in sorted(said.items()) if key[0] in known and key not in swept]
        if rows:
            cur.executemany(WRITE_SQL, rows)
    return len(rows)


def pages_after(body: Mapping[str, Any]) -> Sequence[int]:
    """The other pages of the season of a club whose first one this answer is. Pure."""
    paging = body.get("paging")
    total = paging.get("total") if isinstance(paging, Mapping) else None
    return range(2, total + 1) if isinstance(total, int) and not isinstance(total, bool) else ()
