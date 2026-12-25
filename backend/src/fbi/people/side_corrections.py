"""The lists of a match the provider gave the other way round, found and kept: ``core.side_corrections`` (``sides-v2``, BE-136).

``fbi.people.sides`` says when a list of a match - the player statistics, the squad sheets, their coaches, each kind of its events - is the other way round;
this module reads what the rule needs, asks it, and keeps the answer: one row per list that is, with the reason, how many men said so and since when it
could be known. The provider's rows are not touched. The views ``core.fixture_player_stats_sided``, ``core.fixture_lineups_sided``,
``core.fixture_lineup_players_sided`` and ``core.fixture_events_sided`` are those tables with the side already right: a reader of today takes it from
them. One that asks what was known at a past moment reads the table, and leaves out the rows whose ``known_from`` is not before it.

WHAT IT LOOKS AT
----------------
* **The statistics and the sheets, by their men's other matches** (``sides.judge``). Asking that of every man of every match would read each career as many
  times as matches it has, so the matches worth asking about are found first (``SUSPECTS_SQL``, ``SUSPECT_NATIONS_SQL``): the ones with ``SUSPECT_MEN`` men
  or more listed against a club ``core.player_spells`` has them at (that day, or from the weeks after), or against the national side they have caps for.
  The history may be a few hours old: what it says of the days before a match does not come from that match (``spells-v2``).
* **The sheets, by the statistics of the same match** once these are right, and by their men's other matches where the match has none.
* **The coaches of a turned sheet, by their other matches**: only of a turned one, because everywhere else they are where they should be.
* **The events, kind by kind, by the lists** once these are right: of a match with a list turned, and of one whose events contradict its lists (``MIXED_SQL``)
  when their men's other matches answer for these.
* **The score** (``SCORE_SQL``), last: where turning the goals would give the match to the team that lost it, nothing of the match is turned.

WHICH MATCHES
-------------
The first pass of a database looks at every match (some minutes in production). After it nothing old changes by itself, so the scheduled pass looks at the
matches of the last days and at the corrected ones the provider has sent again, and the daily sweep at the last ``SWEEP`` too (a match nothing before it
settles is settled by the ones after) and at the lists stored lately, whatever the match's age (a backfill). A pass leaves the rows of the matches it is
given as the rule says now, so a list the provider sends again the right way round loses its row. Two passes in a row write nothing. 0 provider requests.
"""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final, NamedTuple

import psycopg

from fbi.people import sides

VERSION: Final = sides.TURNED_VERSION
SOURCE: Final = "api-football"
HORIZON: Final = timedelta(days=400)
"""How far from a match a man's other matches are looked for."""
SOON_DAYS: Final = 60
"""A club he is at within this many days after a match makes him worth asking about: his first match may be the one that is wrong."""
SUSPECT_MEN: Final = 4
"""Men listed against their own team that make a match worth asking about: the fewest that can turn a list (four in five)."""
SWEEP: Final = timedelta(days=90)
"""How far back the daily sweep looks at every match."""
STORED_LATELY: Final = timedelta(days=3)
"""... and the lists stored in these days, of a match of any age."""

BY_MATCHES: Final = "matches"
"""Their men's other matches say it."""
BY_STATISTICS: Final = "statistics"
"""The statistics of the same match say it of its sheets."""
BY_LISTS: Final = "lists"
"""The other lists of the match say it: of its events, or of its statistics when their men have too few other matches and the sheets' have them."""
REASONS: Final = (BY_MATCHES, BY_STATISTICS, BY_LISTS)

TABLES: Final[Mapping[str, str]] = {sides.STATISTICS: "core.fixture_player_stats", sides.LINEUPS: "core.fixture_lineup_players"}
"""The lists that place a man on a side."""


# ── the matches worth asking about ──────────────────────────────────────────────────────────────────────────────────────────

_DAY: Final = "(f.kickoff_at AT TIME ZONE 'UTC')::date"
_RIVAL: Final = "CASE x.team_side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END"
SUSPECTS_SQL: Final = f"""
SELECT x.fixture_id
  FROM {{table}} x
  JOIN core.fixtures f ON f.id = x.fixture_id AND f.status_group IN ('live', 'finished')
  JOIN core.teams t ON t.id = {_RIVAL}
  JOIN core.player_spells s ON s.provider_player_id = x.provider_player_id AND s.provider_team_id = t.provider_team_id
   AND s.valid_from <= {_DAY} + {SOON_DAYS} AND (s.valid_to IS NULL OR s.valid_to >= {_DAY})
 WHERE x.source = 'api-football' AND x.provider_player_id > 0 AND {{scope}}
 GROUP BY x.fixture_id HAVING count(DISTINCT x.provider_player_id) >= {SUSPECT_MEN}
"""
"""The matches with men of a list on the side of the rival of the club their history has them at."""
SUSPECT_NATIONS_SQL: Final = f"""
WITH n AS MATERIALIZED (SELECT DISTINCT team_id FROM core.player_national_caps)
SELECT x.fixture_id
  FROM core.fixtures f JOIN n h ON h.team_id = f.home_team_id JOIN n a ON a.team_id = f.away_team_id
  JOIN {{table}} x ON x.fixture_id = f.id
  JOIN core.player_national_caps c ON c.provider_player_id = x.provider_player_id AND c.team_id = {_RIVAL} AND c.fixture_id <> x.fixture_id
 WHERE f.status_group IN ('live', 'finished') AND x.source = 'api-football' AND x.provider_player_id > 0 AND {{scope}}
 GROUP BY x.fixture_id HAVING count(DISTINCT x.provider_player_id) >= {SUSPECT_MEN}
"""
"""The same of the national sides, by the caps of their men in other matches."""
MIXED_SQL: Final = f"""
SELECT x.fixture_id
  FROM {{table}} x
  JOIN core.fixture_events e ON e.fixture_id = x.fixture_id AND e.source = x.source AND e.provider_player_id = x.provider_player_id AND e.team_side <> x.team_side
 WHERE x.source = 'api-football' AND x.provider_player_id > 0 AND e.event_type IN ('Goal', 'Card', 'subst') AND e.detail IS DISTINCT FROM 'Own Goal'
   AND {{scope}}
 GROUP BY x.fixture_id HAVING count(DISTINCT x.provider_player_id) >= {sides.MIN_MEN}
"""
"""The matches whose events name enough men on the other side than a list puts them on, as both came."""

# ── what the rule needs ─────────────────────────────────────────────────────────────────────────────────────────────────

_NEAR: Final = """
    SELECT g.kickoff_at, {{weight}} AS weight, CASE t.team_side WHEN 'home' THEN g.home_team_id ELSE g.away_team_id END AS team,
           CASE t.team_side WHEN 'home' THEN g.away_team_id ELSE g.home_team_id END AS against
      FROM {{table}} t JOIN core.fixtures g ON g.id = t.fixture_id
     WHERE t.provider_player_id = men.man AND t.source = 'api-football' AND g.status_group IN ('live', 'finished') AND {when}"""
_WHEN: Final[Mapping[str, str]] = {
    "before": "g.kickoff_at < men.kickoff_at AND g.kickoff_at >= men.kickoff_at - %(horizon)s",
    "after": "g.kickoff_at > men.kickoff_at AND g.kickoff_at <= men.kickoff_at + %(horizon)s"}
_ORDER: Final[Mapping[str, str]] = {"before": "DESC", "after": "ASC"}


def _witness_sql(block: str, when: str) -> str:
    """The men of a list of some matches, each with his nearest other match (``when``: before or after it) with one of the two teams, against anybody
    else: which of the two he played it with. His statistics of that match go before its sheet."""
    near = "\n    UNION ALL".join(_NEAR.format(when=_WHEN[when]).format(weight=n, table=TABLES[b]) for n, b in enumerate((sides.STATISTICS, sides.LINEUPS)))
    return f"""
WITH men AS (
  SELECT x.fixture_id, x.provider_player_id AS man, x.team_side AS side, f.kickoff_at,
         CASE x.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS own, {_RIVAL} AS rival
    FROM {TABLES[block]} x JOIN core.fixtures f ON f.id = x.fixture_id
   WHERE x.fixture_id = ANY(%(fixtures)s) AND x.source = 'api-football' AND x.provider_player_id > 0
)
SELECT men.fixture_id, men.man, men.side, men.kickoff_at, w.apart, w.kickoff_at AS at
  FROM men LEFT JOIN LATERAL (
    SELECT n.team = men.rival AS apart, n.kickoff_at FROM ({near}
    ) n
     WHERE n.team IN (men.own, men.rival) AND n.against NOT IN (men.own, men.rival)
     ORDER BY n.kickoff_at {_ORDER[when]}, n.weight LIMIT 1) w ON true
"""


BEFORE_SQL: Final[Mapping[str, str]] = {b: _witness_sql(b, "before") for b in TABLES}
AFTER_SQL: Final[Mapping[str, str]] = {b: _witness_sql(b, "after") for b in TABLES}


def _coach_near(when: str) -> str:
    return f"""LEFT JOIN LATERAL (
    SELECT n.team = men.rival AS apart, n.kickoff_at
      FROM (SELECT g.kickoff_at, CASE o.team_side WHEN 'home' THEN g.home_team_id ELSE g.away_team_id END AS team,
                   CASE o.team_side WHEN 'home' THEN g.away_team_id ELSE g.home_team_id END AS against
              FROM core.fixture_lineups o JOIN core.fixtures g ON g.id = o.fixture_id
             WHERE o.coach_id = men.coach_id AND o.source = 'api-football' AND g.status_group IN ('live', 'finished') AND {_WHEN[when]}) n
     WHERE n.team IN (men.own, men.rival) AND n.against NOT IN (men.own, men.rival)
     ORDER BY n.kickoff_at {_ORDER[when]} LIMIT 1) {when}_ ON true"""


COACHES_SQL: Final = f"""
WITH men AS (
  SELECT x.fixture_id, x.coach_id, f.kickoff_at, CASE x.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS own, {_RIVAL} AS rival
    FROM core.fixture_lineups x JOIN core.fixtures f ON f.id = x.fixture_id
   WHERE x.fixture_id = ANY(%(fixtures)s) AND x.source = 'api-football' AND x.coach_id IS NOT NULL
)
SELECT men.fixture_id, before_.apart, after_.apart, after_.kickoff_at
  FROM men
  {_coach_near('before')}
  {_coach_near('after')}
"""
"""The coaches of the sheets of some matches, each with his nearest other matches with one of the two teams, as the men are asked."""
SHEETS_SQL: Final = """
SELECT x.fixture_id, f.kickoff_at, count(*) AS men, count(*) FILTER (WHERE s.team_side <> x.team_side) AS apart
  FROM core.fixture_lineup_players x
  JOIN core.fixture_player_stats s ON s.fixture_id = x.fixture_id AND s.source = x.source AND s.provider_player_id = x.provider_player_id
  JOIN core.fixtures f ON f.id = x.fixture_id
 WHERE x.source = 'api-football' AND x.provider_player_id > 0 AND {scope}
 GROUP BY x.fixture_id, f.kickoff_at
HAVING count(*) FILTER (WHERE s.team_side <> x.team_side) > 0 OR x.fixture_id = ANY(%(turned)s)
"""
"""The men of the squad sheets of a match its statistics name too, and how many of them these put on the other side, as both came: of the matches
where they disagree about someone, and of the ones whose statistics are ``turned``."""
EVENTS_SQL: Final = """
WITH x AS (
  SELECT DISTINCT e.fixture_id, e.event_type, e.provider_player_id AS man,
         CASE WHEN e.event_type = 'Goal' AND e.detail = 'Own Goal' THEN CASE e.team_side WHEN 'home' THEN 'away' ELSE 'home' END ELSE e.team_side END AS side
    FROM core.fixture_events e
   WHERE e.fixture_id = ANY(%(fixtures)s) AND e.source = 'api-football' AND e.provider_player_id > 0 AND e.team_side IS NOT NULL
     AND e.event_type = ANY(%(kinds)s)
)
SELECT x.fixture_id, x.event_type, count(t.team_side) AS told, count(*) FILTER (WHERE t.team_side <> x.side) AS told_apart,
       count(l.team_side) AS listed, count(*) FILTER (WHERE l.team_side <> x.side) AS listed_apart
  FROM x
  LEFT JOIN core.fixture_player_stats t ON t.fixture_id = x.fixture_id AND t.source = 'api-football' AND t.provider_player_id = x.man
  LEFT JOIN LATERAL (
    SELECT min(p.team_side) AS team_side FROM core.fixture_lineup_players p
     WHERE t.team_side IS NULL AND p.fixture_id = x.fixture_id AND p.source = 'api-football' AND p.provider_player_id = x.man HAVING count(*) = 1) l ON true
 GROUP BY x.fixture_id, x.event_type
"""
"""The men each kind of events of a match names, and the side the statistics - or, of a man they do not name, the sheets - put them on, as all came."""
SCORE_SQL: Final = """
SELECT r.fixture_id
  FROM core.fixture_results r
  JOIN LATERAL (
    SELECT count(*) FILTER (WHERE e.team_side = 'home' AND NOT e.shootout) AS home, count(*) FILTER (WHERE e.team_side = 'away' AND NOT e.shootout) AS away,
           count(*) FILTER (WHERE e.team_side = 'home' AND e.shootout) AS pen_home, count(*) FILTER (WHERE e.team_side = 'away' AND e.shootout) AS pen_away
      FROM (SELECT g.team_side, COALESCE(g.comments, '') = 'Penalty Shootout' AS shootout FROM core.fixture_events g
             WHERE g.fixture_id = r.fixture_id AND g.source = 'api-football' AND g.event_type = 'Goal' AND g.detail IN ('Normal Goal', 'Penalty', 'Own Goal')) e) n ON true
 WHERE r.fixture_id = ANY(%(fixtures)s)
   AND ((r.goals_home <> r.goals_away AND (n.home, n.away) = (r.goals_home, r.goals_away)) OR (r.goals_home = r.goals_away AND (n.pen_home, n.pen_away) = (r.pen_home, r.pen_away)))
"""
"""The matches somebody won - in play or on penalties - whose goals, on the sides they came on, add up to the score."""

# ── which matches ────────────────────────────────────────────────────────────────────────────────────────────────────────

RECENT_SQL: Final = """
SELECT f.id FROM core.fixtures f WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND f.status_group IN ('live', 'finished')
UNION
SELECT c.fixture_id FROM core.side_corrections c
 WHERE EXISTS (SELECT 1 FROM core.fixture_player_stats s WHERE s.fixture_id = c.fixture_id AND s.fetched_at > c.built_at)
    OR EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = c.fixture_id AND l.fetched_at > c.built_at)
    OR EXISTS (SELECT 1 FROM core.fixture_events e WHERE e.fixture_id = c.fixture_id AND e.fetched_at > c.built_at)
"""
"""The matches played in a window, and the corrected ones the provider has sent again."""
STORED_LATELY_SQL: Final = """
SELECT s.fixture_id FROM core.fixture_player_stats s WHERE s.fetched_at >= %(stored)s
UNION SELECT l.fixture_id FROM core.fixture_lineups l WHERE l.fetched_at >= %(stored)s
UNION SELECT e.fixture_id FROM core.fixture_events e WHERE e.fetched_at >= %(stored)s
"""
"""The matches whose lists were stored lately."""
OF_PLAYERS_SQL: Final = """
SELECT fixture_id FROM core.fixture_lineup_players WHERE provider_player_id = ANY(%(players)s) AND provider_player_id > 0
UNION SELECT fixture_id FROM core.fixture_player_stats WHERE provider_player_id = ANY(%(players)s) AND provider_player_id > 0
"""
STORED_SQL: Final = """
SELECT fixture_id, block, reason, men, apart, known_from, version FROM core.side_corrections
 WHERE source = 'api-football' AND (%(fixtures)s::bigint[] IS NULL OR fixture_id = ANY(%(fixtures)s))
"""


class Correction(NamedTuple):
    """A list of a match that is the other way round: a row of ``core.side_corrections``."""

    fixture_id: int
    block: str
    reason: str
    men: int
    """The men that say it: the ones of the list with a witness."""
    apart: int
    """Of them, the ones it puts on the other side."""
    known_from: datetime
    version: str = VERSION


Key = tuple[int, str]
"""(match, list)."""


@dataclass(slots=True)
class Report:
    """What a pass found and wrote."""

    looked_at: int | None = None
    """The matches it was given; None: all."""
    suspects: int = 0
    turned: Counter[str] = field(default_factory=Counter)
    """The lists that are the other way round, by list, among those matches."""
    against_the_score: list[int] = field(default_factory=list)
    """The matches whose men say one thing and whose score says the other: none of their lists is turned, and a person has to look at them."""
    doubtful: int = 0
    """The matches whose sheets and statistics disagree about some man, and neither list is the other way round."""
    written: int = 0
    deleted: int = 0
    seconds: float = 0.0

    @property
    def changed(self) -> bool:
        return bool(self.written or self.deleted)

    def as_dict(self) -> dict[str, Any]:
        return {"looked_at": self.looked_at, "suspects": self.suspects, "turned": dict(sorted(self.turned.items())), "doubtful": self.doubtful,
                "against_the_score": self.against_the_score, "written": self.written, "deleted": self.deleted, "seconds": round(self.seconds, 1)}


def _scope(fixtures: Sequence[int] | None) -> tuple[str, dict[str, Any]]:
    return ("true", {}) if fixtures is None else ("x.fixture_id = ANY(%(fixtures)s)", {"fixtures": list(fixtures)})


def recent_matches(conn: psycopg.Connection[Any], *, since: datetime, until: datetime) -> list[int]:
    """The matches a scheduled pass looks at."""
    return [int(r[0]) for r in conn.execute(RECENT_SQL, {"since": since, "until": until}).fetchall()]


def sweep_matches(conn: psycopg.Connection[Any], *, now: datetime) -> list[int]:
    """The matches the daily sweep looks at."""
    lately = {int(r[0]) for r in conn.execute(STORED_LATELY_SQL, {"stored": now - STORED_LATELY}).fetchall()}
    return sorted(lately.union(recent_matches(conn, since=now - SWEEP, until=now + timedelta(days=1))))


def matches_of(conn: psycopg.Connection[Any], players: Sequence[int]) -> list[int]:
    return [int(r[0]) for r in conn.execute(OF_PLAYERS_SQL, {"players": list(players)}).fetchall()]


def never_built(conn: psycopg.Connection[Any]) -> bool:
    """No correction of this version is stored: the pass must look at every match."""
    return conn.execute("SELECT 1 FROM core.side_corrections WHERE version = %s LIMIT 1", (VERSION,)).fetchone() is None


# ── what the lists say ──────────────────────────────────────────────────────────────────────────────────────────────────


def _found(conn: psycopg.Connection[Any], sql: str, block: str, fixtures: Sequence[int] | None) -> set[int]:
    scope, params = _scope(fixtures)
    return {int(r[0]) for r in conn.execute(sql.format(table=TABLES[block], scope=scope), params).fetchall()}


def suspects(conn: psycopg.Connection[Any], block: str, fixtures: Sequence[int] | None) -> set[int]:
    """The matches (among ``fixtures``; None: all) with men of a list on the side of the rival of their team."""
    return _found(conn, SUSPECTS_SQL, block, fixtures) | _found(conn, SUSPECT_NATIONS_SQL, block, fixtures)


def verdicts(conn: psycopg.Connection[Any], block: str, fixtures: Collection[int]) -> dict[int, sides.Verdict]:
    """What the other matches of their men say of a list of these matches; nothing of one without enough of them. The matches after are read only for
    the ones the matches before do not settle."""
    if not fixtures:
        return {}
    men: dict[int, dict[tuple[int, str], sides.Witness]] = defaultdict(dict)
    kickoffs: dict[int, datetime] = {}
    for fixture, man, side, kickoff, apart, _ in conn.execute(BEFORE_SQL[block], {"fixtures": sorted(fixtures), "horizon": HORIZON}).fetchall():
        men[int(fixture)][(int(man), str(side))] = sides.Witness(str(side), before=apart)
        kickoffs[int(fixture)] = kickoff
    open_ = [f for f, his in men.items() if sum(w.before is not None for w in his.values()) < sides.MIN_MEN]
    if open_:
        for fixture, man, side, _, apart, at in conn.execute(AFTER_SQL[block], {"fixtures": open_, "horizon": HORIZON}).fetchall():
            seen = men[int(fixture)][(int(man), str(side))]
            men[int(fixture)][(int(man), str(side))] = sides.Witness(seen.side, seen.before, apart, at)
    found = {f: sides.judge(his.values(), kickoffs[f]) for f, his in men.items()}
    return {f: v for f, v in found.items() if v is not None}


def wanted(conn: psycopg.Connection[Any], fixtures: Sequence[int] | None = None, report: Report | None = None, *,
           kept: Collection[int] = ()) -> dict[Key, Correction]:
    """The lists of these matches (None: of every match) that are the other way round, by the rule and the facts of now. The matches in ``kept`` are asked
    whether or not something points at them."""
    report = report if report is not None else Report()
    mixed = {f for block in TABLES for f in _found(conn, MIXED_SQL, block, fixtures)}
    asked = {block: suspects(conn, block, fixtures) | mixed | set(kept) for block in TABLES}
    report.suspects = len(set().union(*asked.values()))
    sound: dict[int, datetime] = {}
    """The matches with a list that their men's other matches say is as it should be, and since when they say it."""
    statistics = _by_matches(conn, sides.STATISTICS, asked[sides.STATISTICS], sound)
    lineups: dict[int, Correction] = {}

    # the sheets: the statistics of their match say it, once these are right
    scope, params = _scope(fixtures)
    settled: set[int] = set()
    for fixture, kickoff, men, apart in _against_statistics(conn, scope, params, statistics):
        if men >= sides.MIN_MEN:
            settled.add(fixture)
        told = statistics.get(fixture)
        against = men - apart if told is not None else apart
        if sides.is_crossed(men, against):
            lineups[fixture] = Correction(fixture, sides.LINEUPS, BY_STATISTICS, men, against, told.known_from if told is not None else kickoff)
        elif against:
            report.doubtful += 1

    # and where they do not, their men's other matches. Statistics that say the same of those men, and had too few of them to be asked, go with the sheets
    alone = _by_matches(conn, sides.LINEUPS, asked[sides.LINEUPS] - settled, sound)
    lineups.update(alone)
    for fixture, _, men, apart in _against_statistics(conn, "x.fixture_id = ANY(%(turned)s)", {}, alone):
        if fixture not in statistics and sides.is_crossed(men, men - apart):
            statistics[fixture] = Correction(fixture, sides.STATISTICS, BY_LISTS, men, men - apart, alone[fixture].known_from)

    answered = {f: at for f, at in sound.items() if f in mixed or f in kept}
    rest = (*_coaches(conn, lineups), *_events(conn, statistics, lineups, answered))
    out = {(c.fixture_id, c.block): c for c in (*statistics.values(), *lineups.values(), *rest)}
    report.against_the_score = _against_the_score(conn, {f for f, block in out if block == sides.GOALS})
    out = {k: c for k, c in out.items() if c.fixture_id not in report.against_the_score}
    report.turned = Counter(c.block for c in out.values())
    return out


def _by_matches(conn: psycopg.Connection[Any], block: str, fixtures: Collection[int], sound: dict[int, datetime]) -> dict[int, Correction]:
    """The matches whose list is the other way round by their men's other matches; the ones whose list is as it should be go to ``sound``."""
    found = verdicts(conn, block, fixtures)
    sound.update({f: v.known_from for f, v in found.items() if not v.turned and f not in sound})
    return {f: Correction(f, block, BY_MATCHES, v.men, v.apart, v.known_from) for f, v in found.items() if v.turned}


def _against_statistics(conn: psycopg.Connection[Any], scope: str, params: Mapping[str, Any],
                        turned: Collection[int]) -> list[tuple[int, datetime, int, int]]:
    """``SHEETS_SQL``: (match, kick-off, men, apart)."""
    rows = conn.execute(SHEETS_SQL.format(scope=scope), {**params, "turned": sorted(turned)}).fetchall()
    return [(int(f), k, int(men), int(apart)) for f, k, men, apart in rows]


def _coaches(conn: psycopg.Connection[Any], lineups: Mapping[int, Correction]) -> list[Correction]:
    """The turned sheets whose coaches came with the men: one of the two at least was with the rival in his nearest other match, and none with his own."""
    votes: dict[int, list[tuple[bool, datetime | None]]] = defaultdict(list)
    if lineups:
        for fixture, before, after, at in conn.execute(COACHES_SQL, {"fixtures": sorted(lineups), "horizon": HORIZON}).fetchall():
            if before is not None or after is not None:
                votes[int(fixture)].append((bool(before), None) if before is not None else (bool(after), at))
    return [Correction(f, sides.COACHES, BY_MATCHES, len(his), len(his), max([lineups[f].known_from, *(at for _, at in his if at is not None)]))
            for f, his in votes.items() if all(apart for apart, _ in his)]


def _against_the_score(conn: psycopg.Connection[Any], fixtures: Collection[int]) -> list[int]:
    """Of the matches whose goals would be turned, the ones where that would give the match to the team that lost it."""
    return sorted(int(r[0]) for r in conn.execute(SCORE_SQL, {"fixtures": sorted(fixtures)}).fetchall()) if fixtures else []


def _events(conn: psycopg.Connection[Any], statistics: Mapping[int, Correction], lineups: Mapping[int, Correction],
            sound: Mapping[int, datetime]) -> list[Correction]:
    """The kinds of events of each match that name their men on the other side than its lists, once these are right: matches with a list turned, or whose
    lists are ``sound``: their men's other matches answer for one. Where nothing answers for the lists, events that contradict them do not say which of
    the two is wrong."""
    kinds: dict[int, list[tuple[str, int, int]]] = defaultdict(list)
    fixtures = statistics.keys() | lineups.keys() | sound.keys()
    if fixtures:
        rows = conn.execute(EVENTS_SQL, {"fixtures": sorted(fixtures), "kinds": list(sides.KINDS)}).fetchall()
        for fixture, kind, told, told_apart, listed, listed_apart in rows:
            f = int(fixture)
            apart = (told - told_apart if f in statistics else told_apart) + (listed - listed_apart if f in lineups else listed_apart)
            kinds[f].append((sides.KINDS[kind], int(told + listed), int(apart)))
    out: list[Correction] = []
    for f, his in kinds.items():
        turned = [by[f].known_from for by in (statistics, lineups) if f in by]
        other = [(block, men, apart) for block, men, apart in his if sides.is_crossed(men, apart, least=1)]
        if turned or sum(men for _, men, _ in other) >= sides.MIN_MEN:
            out += [Correction(f, block, BY_LISTS, men, apart, max(turned) if turned else sound[f]) for block, men, apart in other]
    return out


# ── the table ────────────────────────────────────────────────────────────────────────────────────────────────────────────


def stored(conn: psycopg.Connection[Any], fixtures: Sequence[int] | None = None) -> dict[Key, Correction]:
    rows = conn.execute(STORED_SQL, {"fixtures": None if fixtures is None else list(fixtures)}).fetchall()
    return {(int(r[0]), str(r[1])): Correction(int(r[0]), str(r[1]), str(r[2]), int(r[3]), int(r[4]), r[5], str(r[6])) for r in rows}


def refresh(conn: psycopg.Connection[Any], *, fixtures: Sequence[int] | None = None, apply: bool) -> Report:
    """A pass over these matches (None: all): their rows are left as the rule says now. Without ``apply`` nothing is written and the report says what
    would be."""
    started = time.monotonic()
    report = Report(looked_at=None if fixtures is None else len(set(fixtures)))
    have = stored(conn, fixtures)
    want = wanted(conn, fixtures, report, kept={f for f, _ in have})
    gone = [k for k in have if k not in want]
    changed = [c for k, c in want.items() if have.get(k) != c]
    report.written, report.deleted = len(changed), len(gone)
    if apply:
        with conn.cursor() as cur:
            if gone:
                cur.executemany("DELETE FROM core.side_corrections WHERE fixture_id = %s AND block = %s AND source = 'api-football'", gone)
            if changed:
                cur.executemany(
                    "INSERT INTO core.side_corrections (fixture_id, block, reason, men, apart, known_from, version, source) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, 'api-football') ON CONFLICT (fixture_id, source, block) DO UPDATE SET "
                    "reason = EXCLUDED.reason, men = EXCLUDED.men, apart = EXCLUDED.apart, known_from = EXCLUDED.known_from, "
                    "version = EXCLUDED.version, built_at = now()", changed)
    report.seconds = time.monotonic() - started
    return report


COUNTS_SQL: Final = "SELECT block, reason, count(*) FROM core.side_corrections GROUP BY block, reason ORDER BY block, reason"


def counts(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """The rows stored, by list and reason (``lineups.statistics``)."""
    return {f"{block}.{reason}": int(n) for block, reason, n in conn.execute(COUNTS_SQL).fetchall()}
