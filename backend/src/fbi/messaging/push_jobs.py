"""The messenger's notices on devices (plan UX, B7; section 34): the jobs that write them and ``dispatch``, which sends them.

    pick_result_alerts  a saved pick or parlay settled in the last day: «Ganado · Más de 2,5 goles» over «Local 3-1 Visitante.»
    lineup_alerts       both line-ups of a match of a team the reader follows, in the three hours before it starts
    goal_notices        each goal of a match in play and its end (UX-594), for who follows one of its teams or rang its bell for them; on
                        every tick, because a goal is news for a minute
    match_reminders     the bell the reader rang: «Empieza en 30 minutos», at that minute (quiet hours or not)
    digest              once a day, from 09:00 in the reader's zone: the matches of their teams and leagues today
    picks_today         once a day (UX-521): how many picks there are and the first match, as soon as there are
    pool_notices        «La polla» (UX-563): the scores a reader has still to say, once a round and at most once a day, and where they ended
    membership          the cover ends within a day (the e-mails of A8 go on: the important never depends on push only)
    dispatch            every tick: what is due, to every live device of its reader, with the rules of
                        ``fbi.customer.push`` - quiet hours, the daily ceiling, the categories switched off - and the push
                        services' answers (404 or 410: the device is gone); and to their Telegram chat, if they linked it
                        and want their notices there (UX-537): one more place, with the same rules

A job writes only for readers with a live device or chat and the category on, and each notice once (``dedup_key``). Nothing
here reads PrediGol Intelligence: what the reader saved, what they follow, the match's public facts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from html import escape
from typing import Any, Final, Literal

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core import calendar, selection_words
from fbi.customer import membership, pools, wellbeing
from fbi.customer import push as rules
from fbi.customer import telegram as links
from fbi.customer.bot_say import Key, Say
from fbi.customer.bot_texts import words
from fbi.messaging import push as protocol
from fbi.messaging import push_texts as texts
from fbi.messaging import telegram
from fbi.messaging.clock import Locale, time_format_of

log = structlog.get_logger("messaging.push")

RESULT_WINDOW: Final = timedelta(days=1)
LINEUP_AHEAD: Final = timedelta(hours=3)
REMINDER_LEAD: Final = timedelta(minutes=10)
"""A reminder is queued up to this long before its minute; the dispatch (every tick) sends it at the minute."""
DIGEST_FROM: Final = time(9, 0)
DIGEST_UNTIL: Final = time(12, 0)
DIGEST_EXPIRES: Final = time(20, 0)
MAX_FAILURES: Final = 20
RETRY_IN: Final = timedelta(minutes=5)
BATCH: Final = 50
TIMEOUT_S: Final = 10.0

LIVE_DEVICE = ("(EXISTS (SELECT 1 FROM customer.push_subscriptions s WHERE s.user_id = {u} AND s.revoked_at IS NULL) "
               "OR EXISTS (SELECT 1 FROM customer.telegram_links g WHERE g.user_id = {u} AND g.chat_id IS NOT NULL AND g.notices AND g.blocked_at IS NULL))")
"""Somewhere to receive it: a browser they allowed, or their Telegram chat."""
CATEGORY_ON = ("NOT EXISTS (SELECT 1 FROM customer.preferences p WHERE p.user_id = {u} AND %(category)s = ANY(p.push_off))")


def _sides(r: dict[str, Any], locale: Locale) -> tuple[str, str]:
    """The two sides as the page names them: a national one by its country's name in the reader's language."""
    return (texts.team(str(r["home"]), national=bool(r["home_national"]), locale=locale),
            texts.team(str(r["away"]), national=bool(r["away_national"]), locale=locale))


def _for(u: str) -> str:
    """Whom a notice is decided for: a reader with the category on and a live device - or, while the inbox is on
    (``%(inbox)s``, FBI_INBOX), with the category on alone: the notice is then kept for their «Avisos» even though no device
    can receive it (the dispatch drops it as ``no_device``; plan maestro UX/UI 2026, decision 1)."""
    return f"({LIVE_DEVICE.format(u=u)} OR %(inbox)s) AND {CATEGORY_ON.format(u=u)}"


@dataclass
class JobsReport:
    results: int = 0
    lineups: int = 0
    reminders: int = 0
    digests: int = 0
    picks: int = 0
    pools: int = 0
    membership: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.results + self.lineups + self.reminders + self.digests + self.picks + self.pools + self.membership


RESULTS_SQL = f"""
SELECT u.id, u.user_id, u.status, u.settled_at, u.market_key, u.selection, u.line, th.name AS home, ta.name AS away,
       th.is_national AS home_national, ta.is_national AS away_national, u.fixture_id, a.language, a.timezone,
       r.reg_goals_home, r.reg_goals_away, r.et_goals_home IS NOT NULL AS extra
  FROM picks.user_picks u
  JOIN auth.users a ON a.id = u.user_id AND a.status = 'active'
  JOIN core.fixtures f ON f.id = u.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = u.fixture_id
 WHERE u.status <> 'PENDING' AND u.settled_at > %(since)s AND u.settled_at <= %(at)s AND {_for('u.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = u.user_id AND n.dedup_key = 'result:pick:' || u.id)
 ORDER BY u.settled_at, u.id
 LIMIT 500
"""

PARLAYS_SQL = f"""
SELECT p.id, p.user_id, p.status, p.settled_at, p.name, a.language, a.timezone,
       ARRAY(SELECT l.status FROM picks.user_parlay_legs l WHERE l.user_parlay_id = p.id ORDER BY l.leg_no) AS legs
  FROM picks.user_parlays p
  JOIN auth.users a ON a.id = p.user_id AND a.status = 'active'
 WHERE p.status IN ('WON', 'LOST', 'VOID', 'PARTIAL_VOID') AND p.settled_at > %(since)s AND p.settled_at <= %(at)s
   AND {_for('p.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = p.user_id AND n.dedup_key = 'result:parlay:' || p.id)
 ORDER BY p.settled_at, p.id
 LIMIT 500
"""


def _score(r: dict[str, Any]) -> texts.Score | None:
    if r["reg_goals_home"] is None or r["reg_goals_away"] is None:
        return None
    return texts.Score(int(r["reg_goals_home"]), int(r["reg_goals_away"]), extra=bool(r["extra"]))


def pick_result_alerts(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    done = 0
    params = {"since": at - RESULT_WINDOW, "at": at, "category": "result", "inbox": rules.inbox_on()}
    with conn.cursor(row_factory=dict_row) as cur:
        picks = cur.execute(RESULTS_SQL, params).fetchall()
        parlays = cur.execute(PARLAYS_SQL, params).fetchall()
    # «Solo fútbol» and the pause (PM-14-07): a result of a saved pick or parlay is a pick and a parlay - not for a reader who sees none
    quiet = wellbeing.hidden_prices(conn, at)
    picks = [r for r in picks if int(r["user_id"]) not in quiet]
    parlays = [r for r in parlays if int(r["user_id"]) not in quiet]
    for r in picks:
        locale = texts.locale_of(r["language"])
        home, away = _sides(r, locale)
        said = selection_words.whole(str(r["market_key"]), str(r["selection"]), r["line"], home=home, away=away, lang=locale)
        w = texts.pick_result(str(r["status"]), said, home, away, _score(r), locale)
        if rules.queue(conn, user_id=int(r["user_id"]), category="result", key=f"result:pick:{r['id']}", title=w.title,
                       body=w.body, url=f"/matches/{r['fixture_id']}#postmatch", at=at,
                       expires_at=r["settled_at"] + RESULT_WINDOW, zone=r["timezone"]):
            done += 1
    for r in parlays:
        w = texts.parlay_result(str(r["status"]), r["name"], r["legs"], texts.locale_of(r["language"]))
        if rules.queue(conn, user_id=int(r["user_id"]), category="result", key=f"result:parlay:{r['id']}", title=w.title,
                       body=w.body, url=f"/my-picks#parlay-{r['id']}", at=at, expires_at=r["settled_at"] + RESULT_WINDOW,
                       zone=r["timezone"]):
            done += 1
    return done


LINEUPS_SQL = f"""
SELECT DISTINCT v.user_id, f.id AS fixture_id, f.kickoff_at, th.name AS home, ta.name AS away,
       th.is_national AS home_national, ta.is_national AS away_national, a.language, a.timezone,
       (SELECT p.time_format FROM customer.preferences p WHERE p.user_id = v.user_id) AS time_format
  FROM customer.favorites v
  JOIN core.fixtures f ON f.home_team_id = v.team_id OR f.away_team_id = v.team_id
  JOIN auth.users a ON a.id = v.user_id AND a.status = 'active'
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE v.kind = 'team' AND v.notify AND f.status_group = 'scheduled' AND f.kickoff_at > %(at)s
   AND f.kickoff_at <= %(until)s
   AND (SELECT count(DISTINCT l.team_side) FROM core.fixture_lineups l WHERE l.fixture_id = f.id) = 2
   AND {_for('v.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = v.user_id AND n.dedup_key = 'lineup:' || f.id)
 LIMIT 2000
"""


def lineup_alerts(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    done = 0
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(LINEUPS_SQL, {"at": at, "until": at + LINEUP_AHEAD, "category": "lineup", "inbox": rules.inbox_on()}).fetchall()
    for r in rows:
        locale = texts.locale_of(r["language"])
        w = texts.lineups(*_sides(r, locale), r["kickoff_at"], r["timezone"], locale, time_format_of(r["time_format"]))
        if rules.queue(conn, user_id=int(r["user_id"]), category="lineup", key=f"lineup:{r['fixture_id']}", title=w.title,
                       body=w.body, url=f"/matches/{r['fixture_id']}#lineups", at=at, expires_at=r["kickoff_at"],
                       zone=r["timezone"]):
            done += 1
    return done


GOAL_NEWS: Final = timedelta(minutes=5)
"""A goal is told while it is news: one read longer ago (the messenger was being changed) is not told late."""
GOAL_EXPIRES: Final = timedelta(minutes=10)
ENDED: Final = ("FT", "AET", "PEN")

GOALS_SQL = """
SELECT s.fixture_id, s.observed_at, s.status_short, s.elapsed, s.extra, s.goals_home, s.goals_away,
       b.status_short AS status_before, b.goals_home AS home_before, b.goals_away AS away_before
  FROM core.fixture_live_states s
  JOIN LATERAL (SELECT x.status_short, x.goals_home, x.goals_away FROM core.fixture_live_states x
                 WHERE x.fixture_id = s.fixture_id AND x.observed_at < s.observed_at ORDER BY x.observed_at DESC LIMIT 1) b ON true
 WHERE s.observed_at > %(since)s AND s.observed_at <= %(at)s AND s.goals_home IS NOT NULL AND s.goals_away IS NOT NULL
   AND ((s.goals_home, s.goals_away) IS DISTINCT FROM (coalesce(b.goals_home, 0), coalesce(b.goals_away, 0))
        OR (s.status_short = ANY(%(ended)s) AND b.status_short <> ALL(%(ended)s)))
 ORDER BY s.observed_at, s.fixture_id
 LIMIT 500
"""
"""What moved in the matches in play: a score that is not the one read before, or the end."""

GOAL_READERS_SQL = f"""
SELECT f.id AS fixture_id, f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national,
       a.id AS user_id, a.language, a.timezone, mine.home AS home_mine, mine.away AS away_mine,
       EXISTS (SELECT 1 FROM customer.match_alerts m WHERE m.user_id = a.id AND m.fixture_id = f.id AND m.goals) AS rung,
       r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN LATERAL (SELECT v.user_id FROM customer.favorites v WHERE v.kind = 'team' AND v.notify AND v.team_id IN (f.home_team_id, f.away_team_id)
                UNION SELECT m.user_id FROM customer.match_alerts m WHERE m.fixture_id = f.id AND m.goals) w ON true
  JOIN auth.users a ON a.id = w.user_id AND a.status = 'active'
  JOIN LATERAL (SELECT coalesce(bool_or(v.team_id = f.home_team_id), false) AS home, coalesce(bool_or(v.team_id = f.away_team_id), false) AS away
                  FROM customer.favorites v WHERE v.user_id = a.id AND v.kind = 'team' AND v.notify
                   AND v.team_id IN (f.home_team_id, f.away_team_id)) mine ON true
 WHERE f.id = ANY(%(fixtures)s) AND {_for('a.id')}
 ORDER BY f.id, a.id
"""


def goal_notices(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """Each goal and the end, once per reader and per reading that brought it. A match that began inside the reader's quiet hours is told only to who
    rang its bell; one that began before them, until it ends."""
    with conn.cursor(row_factory=dict_row) as cur:
        moved = cur.execute(GOALS_SQL, {"since": at - GOAL_NEWS, "at": at, "ended": list(ENDED)}).fetchall()
        if not moved:
            return 0
        readers = cur.execute(GOAL_READERS_SQL, {"fixtures": sorted({int(m["fixture_id"]) for m in moved}), "category": "goals",
                                                 "inbox": rules.inbox_on()}).fetchall()
    of: dict[int, list[dict[str, Any]]] = {}
    for r in readers:
        if r["rung"] or rules.quiet_until(r["kickoff_at"], r["timezone"]) is None:
            of.setdefault(int(r["fixture_id"]), []).append(r)
    done = 0
    for m in moved:
        fixture = int(m["fixture_id"])
        goals = (int(m["goals_home"]), int(m["goals_away"]))
        before = (int(m["home_before"] or 0), int(m["away_before"] or 0))
        over = m["status_short"] in ENDED and m["status_before"] not in ENDED
        key = f"goals:{fixture}:{'end' if over else int(m['observed_at'].timestamp())}"
        for r in of.get(fixture, []):
            locale = texts.locale_of(r["language"])
            home, away = _sides(r, locale)
            if over:
                pens = (int(r["pen_home"]), int(r["pen_away"])) if m["status_short"] == "PEN" and None not in (r["pen_home"], r["pen_away"]) else None
                w = texts.match_over(home, away, goals, pens, locale)
            elif sum(goals) < sum(before):
                w = texts.goal_taken_back(home, away, goals, elapsed=m["elapsed"], extra=m["extra"], locale=locale)
            else:
                by_home, by_away = goals[0] > before[0], goals[1] > before[1]
                # both scored between two readings: the one of the reader's team is said, and the score says the rest
                at_home = by_home and not (by_away and r["away_mine"] and not r["home_mine"])
                w = texts.goal(home, away, goals, home if at_home else away, theirs=bool(r["home_mine"] if at_home else r["away_mine"]),
                               elapsed=m["elapsed"], extra=m["extra"], locale=locale)
            if rules.queue(conn, user_id=int(r["user_id"]), category="goals", key=key, title=w.title, body=w.body, url=f"/matches/{fixture}",
                           at=at, expires_at=at + (RESULT_WINDOW if over else GOAL_EXPIRES), zone=r["timezone"]):
                done += 1
    return done


REMINDERS_SQL = f"""
SELECT m.user_id, m.fixture_id, m.minutes_before, f.kickoff_at, th.name AS home, ta.name AS away,
       th.is_national AS home_national, ta.is_national AS away_national, a.language, a.timezone
  FROM customer.match_alerts m
  JOIN core.fixtures f ON f.id = m.fixture_id
  JOIN auth.users a ON a.id = m.user_id AND a.status = 'active'
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s
   AND f.kickoff_at - make_interval(mins => m.minutes_before) <= %(lead)s
   AND {LIVE_DEVICE.format(u='m.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = m.user_id
                    AND n.dedup_key = 'reminder:' || m.fixture_id || ':' || m.minutes_before)
"""


def match_reminders(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    done = 0
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(REMINDERS_SQL, {"at": at, "lead": at + REMINDER_LEAD}).fetchall()
    for r in rows:
        minutes = int(r["minutes_before"])
        locale = texts.locale_of(r["language"])
        w = texts.reminder(minutes, *_sides(r, locale), locale)
        if rules.queue(conn, user_id=int(r["user_id"]), category="reminder", key=f"reminder:{r['fixture_id']}:{minutes}",
                       title=w.title, body=w.body, url=f"/matches/{r['fixture_id']}", at=at, expires_at=r["kickoff_at"],
                       zone=r["timezone"], not_before=r["kickoff_at"] - timedelta(minutes=minutes)):
            done += 1
    return done


DIGEST_READERS_SQL = f"""
SELECT a.id AS user_id, a.language, a.timezone,
       (SELECT p.time_format FROM customer.preferences p WHERE p.user_id = a.id) AS time_format
  FROM auth.users a
 WHERE a.status = 'active' AND {_for('a.id')}
   AND EXISTS (SELECT 1 FROM customer.favorites v WHERE v.user_id = a.id)
"""

DIGEST_MATCHES_SQL = """
SELECT f.id, f.kickoff_at, th.name AS home, ta.name AS away,
       th.is_national AS home_national, ta.is_national AS away_national,
       f.home_team_id = ANY(mine.teams) AS home_mine, f.away_team_id = ANY(mine.teams) AS away_mine, count(*) OVER () AS total
  FROM core.fixtures f
  CROSS JOIN (SELECT ARRAY(SELECT v.team_id FROM customer.favorites v
                            WHERE v.user_id = %(u)s AND v.kind = 'team' AND v.notify) AS teams) mine
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND f.kickoff_at > %(at)s AND f.status_group = 'scheduled'
   AND (f.home_team_id = ANY(mine.teams) OR f.away_team_id = ANY(mine.teams)
        OR EXISTS (SELECT 1 FROM customer.favorites v WHERE v.user_id = %(u)s AND v.kind = 'league'
                    AND v.league_id = cs.competition_id))
 ORDER BY (f.home_team_id = ANY(mine.teams) OR f.away_team_id = ANY(mine.teams)) DESC, f.kickoff_at, f.id
 LIMIT 50
"""
"""The day's matches of what the reader follows: their teams' first, then their leagues', each in the order they start."""


def _teams_today(matches: list[dict[str, Any]], locale: Locale) -> list[str]:
    """The reader's teams that play today, once each, in the order they start."""
    names: list[str] = []
    for m in matches:
        for mine, name in zip((m["home_mine"], m["away_mine"]), _sides(m, locale), strict=True):
            if mine and name not in names:
                names.append(name)
    return names


def digest(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The day's summary: from 09:00 to 12:00 in the reader's zone, once a day, when their teams or leagues play."""
    done = 0
    with conn.cursor(row_factory=dict_row) as cur:
        readers = cur.execute(DIGEST_READERS_SQL, {"category": "digest", "inbox": rules.inbox_on()}).fetchall()
    for r in readers:
        zone = r["timezone"]
        local = at.astimezone(rules.zone_of(zone))
        if not DIGEST_FROM <= local.time() < DIGEST_UNTIL:
            continue
        day = local.date()
        key = f"digest:{day.isoformat()}"
        seen = conn.execute("SELECT 1 FROM customer.push_notices WHERE user_id = %s AND dedup_key = %s",
                            (r["user_id"], key)).fetchone()
        if seen:
            continue
        start, end = rules.day_bounds(day, zone)
        with conn.cursor(row_factory=dict_row) as cur:
            matches = cur.execute(DIGEST_MATCHES_SQL, {"start": start, "end": end, "at": at, "u": r["user_id"]}).fetchall()
        if not matches:
            continue
        first = matches[0]
        locale = texts.locale_of(r["language"])
        w = texts.digest(_teams_today(matches, locale), *_sides(first, locale), int(first["total"]) - 1, first["kickoff_at"], zone, locale,
                         time_format_of(r["time_format"]))
        expires = datetime.combine(day, DIGEST_EXPIRES, tzinfo=rules.zone_of(zone)).astimezone(UTC)
        if rules.queue(conn, user_id=int(r["user_id"]), category="digest", key=key, title=w.title, body=w.body,
                       url="/home", at=at, expires_at=expires, zone=zone):
            done += 1
    return done


PICKS_SQL = """
SELECT d.fixture_id, f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national
  FROM picks.daily_shown d
  JOIN core.fixtures f ON f.id = d.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE d.day = %(day)s AND f.kickoff_at > %(at)s AND f.status_group = 'scheduled'
 ORDER BY f.kickoff_at, d.rank
"""
"""The day's picks a reader is shown whose match is still to start: the match and nothing of the pick (``picks.daily_shown``)."""

PICKS_READERS_SQL = f"""
SELECT a.id, a.email, a.role, a.language, a.timezone,
       (SELECT p.time_format FROM customer.preferences p WHERE p.user_id = a.id) AS time_format
  FROM auth.users a
 WHERE a.status = 'active' AND {_for('a.id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = a.id AND n.dedup_key = %(key)s)
"""


def picks_today(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """«Hoy hay picks» (UX-521): once a day to every reader who did not leave it (UX-535: until then, to who had asked), as soon as the day
    has a pick whose match is still to start. Not in «solo fútbol» or a pause, nor to an account that cannot open Picks. A second pick of
    the day is not told again."""
    day = calendar.local_day(at)
    key = f"picks:{day.isoformat()}"
    with conn.cursor(row_factory=dict_row) as cur:
        picks = cur.execute(PICKS_SQL, {"day": day, "at": at}).fetchall()
        if not picks:
            return 0
        readers = cur.execute(PICKS_READERS_SQL, {"category": "picks", "inbox": rules.inbox_on(), "key": key}).fetchall()
    quiet = wellbeing.hidden_prices(conn, at)
    readers = [r for r in readers if int(r["id"]) not in quiet]
    if not readers:
        return 0
    accounts = membership.of_many(conn, readers, at)
    done = 0
    for r in readers:
        user_id, zone = int(r["id"]), r["timezone"]
        if user_id in accounts and accounts[user_id].limited:
            continue
        # told for the moment it arrives (the quiet hours): the ones still to start then, and that are today where the reader is
        arrives = rules.quiet_until(at, zone) or at
        today = rules.local_day(arrives, zone)
        ahead = [p for p in picks if p["kickoff_at"] > arrives and rules.local_day(p["kickoff_at"], zone) == today]
        if not ahead:
            continue
        locale = texts.locale_of(r["language"])
        w = texts.picks_today(len(ahead), *_sides(ahead[0], locale), ahead[0]["kickoff_at"], zone, locale, time_format_of(r["time_format"]))
        if rules.queue(conn, user_id=user_id, category="picks", key=key, title=w.title, body=w.body, url="/picks", at=at,
                       expires_at=ahead[0]["kickoff_at"], zone=zone):
            done += 1
    return done


POOL_LEAD: Final = timedelta(hours=6)
"""How long before the first match without a score a reader is told of it."""
POOL_EVENING: Final = time(20, 0)
"""When they are told instead, the evening before, of one whose hour falls in the quiet hours."""
POOL_LOOK: Final = timedelta(hours=18)
"""How far to look for that match: from the evening before to one that starts just before two in the afternoon."""
POOL_READERS_SQL = f"""
SELECT a.id, a.email, a.role, a.language, a.timezone,
       (SELECT p.time_format FROM customer.preferences p WHERE p.user_id = a.id) AS time_format
  FROM auth.users a
 WHERE a.status = 'active' AND a.id = ANY(%(users)s) AND {_for('a.id')}
   AND NOT EXISTS (SELECT 1 FROM customer.wellbeing w WHERE w.user_id = a.id AND w.paused_until > %(at)s)
"""
"""Nobody is asked to say a score in the pause they asked for."""
POOL_MATCH_SQL = """
SELECT th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national
  FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id JOIN core.teams ta ON ta.id = f.away_team_id WHERE f.id = %s
"""
POOL_TOLD_SQL = """
SELECT 1 FROM customer.push_notices WHERE user_id = %(u)s AND category = 'pools'
   AND (dedup_key = %(key)s OR (dedup_key LIKE 'pools:missing:%%' AND created_at >= %(start)s AND created_at < %(end)s)) LIMIT 1
"""
POOL_ENDS_SQL = f"""
SELECT p.id, p.name, m.user_id, m.place, a.email, a.role, a.language, a.timezone, p.ended_at,
       (SELECT count(*) FROM customer.pool_members o WHERE o.pool_id = p.id AND o.out_at IS NULL) + p.predigol::int AS players
  FROM customer.pools p
  JOIN customer.pool_members m ON m.pool_id = p.id AND m.out_at IS NULL AND m.place IS NOT NULL
  JOIN auth.users a ON a.id = m.user_id AND a.status = 'active'
 WHERE p.ended_at > %(since)s AND p.ended_at <= %(at)s AND {_for('m.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = m.user_id AND n.dedup_key = 'pools:end:' || p.id)
"""


def pool_hour(first: datetime, zone: str | None) -> datetime:
    """When a reader is told of the scores they have still to say, by when the first match starts: ``POOL_LEAD`` before, or the evening before the
    quiet hours that moment falls in - what waited for their end would arrive too late, or to a match that started."""
    tz = rules.zone_of(zone)
    local = (first - POOL_LEAD).astimezone(tz)
    if rules.QUIET_END <= local.time() < rules.QUIET_START:
        return first - POOL_LEAD
    day = local.date() if local.time() >= rules.QUIET_START else local.date() - timedelta(days=1)
    return datetime.combine(day, POOL_EVENING, tzinfo=tz).astimezone(UTC)


def pool_notices(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """«La polla» (UX-563): the scores a reader has still to say of the next seven days, once for each round and at most once a day; and, once a group
    ends, where they ended. Not to an account that cannot open it, nor in a pause."""
    params: dict[str, Any] = {"at": at, "category": "pools", "inbox": rules.inbox_on()}
    with conn.cursor(row_factory=dict_row) as cur:
        soon = {int(r["user_id"]) for r in cur.execute(pools.MISSING_SQL, {"user": None, "at": at, "until": at + POOL_LOOK}).fetchall()}
        readers = cur.execute(POOL_READERS_SQL, {**params, "users": sorted(soon)}).fetchall() if soon else []
        ends = cur.execute(POOL_ENDS_SQL, {**params, "since": at - RESULT_WINDOW}).fetchall()
    limited = {u for u, m in membership.of_many(conn, [*readers, *({**r, "id": r["user_id"]} for r in ends)], at).items() if m.limited} if readers or ends else set()
    done = 0
    for r in readers:
        user_id, zone = int(r["id"]), r["timezone"]
        if user_id in limited:
            continue
        with conn.cursor(row_factory=dict_row) as cur:
            rows = cur.execute(pools.MISSING_SQL, {"user": user_id, "at": at, "until": at + pools.AHEAD}).fetchall()
        if not rows or at < pool_hour(rows[0]["kickoff_at"], zone):
            continue
        first = rows[0]
        key = f"pools:missing:{first['competition_season_id']}:{hashlib.sha256(str(first['round']).encode()).hexdigest()[:12]}"
        start, end = rules.day_bounds(rules.local_day(at, zone), zone)
        if conn.execute(POOL_TOLD_SQL, {"u": user_id, "key": key, "start": start, "end": end}).fetchone() is not None:
            continue
        with conn.cursor(row_factory=dict_row) as cur:
            match = cur.execute(POOL_MATCH_SQL, (first["fixture_id"],)).fetchone()
        assert match is not None
        locale = texts.locale_of(r["language"])
        arrives = rules.quiet_until(at, zone) or at
        w = texts.pool_missing(len({m["fixture_id"] for m in rows}), *_sides(match, locale), first["kickoff_at"], zone, locale, time_format_of(r["time_format"]),
                               today=rules.local_day(first["kickoff_at"], zone) == rules.local_day(arrives, zone))
        if rules.queue(conn, user_id=user_id, category="pools", key=key, title=w.title, body=w.body, url=f"/polla/{first['pool_id']}", at=at,
                       expires_at=first["kickoff_at"], zone=zone):
            done += 1
    for r in ends:
        if int(r["user_id"]) in limited or int(r["players"]) < 2:
            continue
        w = texts.pool_ended(str(r["name"]), int(r["place"]), int(r["players"]), texts.locale_of(r["language"]))
        if rules.queue(conn, user_id=int(r["user_id"]), category="pools", key=f"pools:end:{r['id']}", title=w.title, body=w.body, url=f"/polla/{r['id']}#tab=tabla", at=at,
                       expires_at=r["ended_at"] + timedelta(days=2), zone=r["timezone"]):
            done += 1
    return done


MEMBERSHIP_SQL = f"""
SELECT a.id, a.email, a.role, a.language, a.timezone FROM auth.users a
 WHERE a.status = 'active' AND {_for('a.id')}
   AND (SELECT max(ends_at) FROM customer.live_membership_periods p WHERE p.user_id = a.id) > %(at)s
   AND (SELECT max(ends_at) FROM customer.live_membership_periods p WHERE p.user_id = a.id) <= %(until)s
"""


def membership_tomorrow(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The cover ends within a day: one notice per period (the e-mails of A8 go on regardless)."""
    with conn.cursor(row_factory=dict_row) as cur:
        users = cur.execute(MEMBERSHIP_SQL, {"at": at, "until": at + timedelta(days=1), "category": "account", "inbox": rules.inbox_on()}).fetchall()
    if not users:
        return 0
    by_id = {int(u["id"]): u for u in users}
    done = 0
    for user_id, m in membership.of_many(conn, users, at).items():
        if m.period_id is None or m.ends_at is None or m.state in ("suspended", "exempt", "none"):
            continue
        u = by_id[user_id]
        # said for the moment it arrives: one decided at night waits for the morning (the quiet hours)
        arrives = rules.quiet_until(at, u["timezone"]) or at
        w = texts.membership_ends(trial=m.kind == "trial", locale=texts.locale_of(u["language"]),
                                  today=rules.local_day(arrives, u["timezone"]) >= rules.local_day(m.ends_at, u["timezone"]))
        if rules.queue(conn, user_id=user_id, category="account", key=f"account:membership:{m.period_id}",
                       title=w.title, body=w.body, url="/profile#membership", at=at, expires_at=m.ends_at,
                       zone=u["timezone"]):
            done += 1
    return done


JOBS = (("results", pick_result_alerts), ("lineups", lineup_alerts), ("reminders", match_reminders),
        ("digests", digest), ("picks", picks_today), ("pools", pool_notices), ("membership", membership_tomorrow))


def _somewhere() -> bool:
    """Whether a notice can reach anybody: a device, the reader's «Avisos» or their Telegram."""
    return rules.available() or rules.inbox_on() or links.token() is not None


def goals_now(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    return goal_notices(conn, at=at) if _somewhere() else 0


def collect(conn: psycopg.Connection[Any], *, at: datetime) -> JobsReport:
    """Every job once (the start of a messenger cycle). Each one's failure is recorded and the others go on; nothing is
    written while push is not available."""
    report = JobsReport()
    if not _somewhere():
        return report
    for name, job in JOBS:
        try:
            setattr(report, name, job(conn, at=at))
            conn.commit()
        except Exception as exc:  # one job's failure stops neither the others nor the cycle
            conn.rollback()
            report.errors.append(f"push_{name}: {type(exc).__name__}"[:200])
            log.error("push.job_failed", job=name, error=type(exc).__name__)
    return report


# ── dispatch ──────────────────────────────────────────────────────────────────────────

Outcome = Literal["sent", "gone", "too_large", "later", "refused"]
"""The push service's answer: 201 sent; 404 or 410 the subscription is gone (revoked, never tried again); 413 too large;
429 and 5xx try later; anything else refused."""


@dataclass(frozen=True)
class Delivery:
    outcome: Outcome
    status: int
    retry_after: int | None = None


def send(client: httpx.Client, *, endpoint: str, device_key: str, auth_secret: str, payload: dict[str, Any],
         vapid: protocol.Vapid, ttl: int, urgency: Literal["low", "normal", "high"] = "normal",
         topic: str | None = None) -> Delivery:
    """One notice to one device. Never raises for an answer of the push service: the outcome says what to do."""
    if not protocol.allowed_endpoint(endpoint):
        return Delivery("refused", 0)
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    try:
        body = protocol.encrypt(data, device_key, auth_secret)
    except protocol.PushError:
        return Delivery("too_large" if len(data) > protocol.MAX_PAYLOAD else "refused", 0)
    headers = {"TTL": str(max(0, ttl)), "Urgency": urgency, "Content-Encoding": "aes128gcm",
               "Content-Type": "application/octet-stream", "Authorization": protocol.vapid_authorization(endpoint, vapid)}
    if topic:
        headers["Topic"] = topic[:32]
    try:
        r = client.post(endpoint, content=body, headers=headers)
    except httpx.HTTPError:
        return Delivery("later", 0)
    if r.status_code in (200, 201, 202):
        return Delivery("sent", r.status_code)
    if r.status_code in (404, 410):
        return Delivery("gone", r.status_code)
    if r.status_code == 413:
        return Delivery("too_large", r.status_code)
    if r.status_code == 429 or r.status_code >= 500:
        raw = r.headers.get("retry-after", "")
        return Delivery("later", r.status_code, int(raw) if raw.isdigit() else None)
    return Delivery("refused", r.status_code)



@dataclass
class DispatchReport:
    sent: int = 0
    devices: int = 0
    dropped: dict[str, int] = field(default_factory=dict)
    later: int = 0
    gone: int = 0

    def drop(self, why: str) -> None:
        self.dropped[why] = self.dropped.get(why, 0) + 1


DUE_SQL = """
SELECT n.id, n.user_id, n.category, n.dedup_key, n.title, n.body, n.url, n.expires_at, a.timezone, a.language,
       COALESCE(p.push_off, '{}') AS push_off, g.chat_id
  FROM customer.push_notices n JOIN auth.users a ON a.id = n.user_id
  LEFT JOIN customer.preferences p ON p.user_id = n.user_id
  LEFT JOIN customer.telegram_links g ON g.user_id = n.user_id AND g.notices AND g.blocked_at IS NULL
 WHERE n.status = 'queued' AND n.not_before <= %s
 ORDER BY n.not_before, n.id
 LIMIT %s
 FOR UPDATE OF n SKIP LOCKED
"""


def _sent_today(conn: psycopg.Connection[Any], user_id: int, zone: str | None, at: datetime) -> int:
    start, end = rules.day_bounds(rules.local_day(at, zone), zone)
    row = conn.execute("SELECT count(*) FROM customer.push_notices WHERE user_id = %s AND status = 'sent' "
                       "AND category = ANY(%s) AND sent_at >= %s AND sent_at < %s",
                       (user_id, list(rules.CAPPED), start, end)).fetchone()
    return int(row[0]) if row else 0


def _drop(conn: psycopg.Connection[Any], notice_id: int, why: str) -> None:
    conn.execute("UPDATE customer.push_notices SET status = 'dropped', dropped = %s WHERE id = %s", (why, notice_id))


OPENS: Final[dict[str, str]] = {"picks": "k_see_picks", "result": "k_see_mine", "goals": "k_see_match", "lineup": "k_see_match", "reminder": "k_see_match", "digest": "k_see_matches", "pools": "k_see_pool",
                                "account": "k_profile", "test": "k_open"}
"""What the button of a notice says in Telegram, by its category: on a device the whole notice is the button."""


def in_chat(n: dict[str, Any]) -> Say:
    """A notice as the reader's chat gets it: the same words, and the page it opens as a button."""
    t = words(texts.locale_of(n["language"]))
    return Say(int(n["chat_id"]), f"<b>{escape(n['title'], quote=False)}</b>\n{escape(n['body'], quote=False)}",
               [[Key(t[OPENS.get(str(n["category"]), "k_open")], page=n["url"], main=True)]])


def dispatch(conn: psycopg.Connection[Any], *, at: datetime, client: httpx.Client | None = None,
             vapid: protocol.Vapid | None = None, bot: telegram.Telegram | None = None, limit: int = BATCH) -> DispatchReport:
    """What is due, notice by notice (each committed on its own). Nothing while neither a device nor a chat can be reached."""
    report = DispatchReport()
    chats = bot or telegram.from_env()
    try:
        return _dispatch(conn, report, at=at, client=client, vapid=vapid, chats=chats, limit=limit)
    finally:
        if bot is None and chats is not None:
            chats.close()


def _dispatch(conn: psycopg.Connection[Any], report: DispatchReport, *, at: datetime, client: httpx.Client | None, vapid: protocol.Vapid | None,
              chats: telegram.Telegram | None, limit: int) -> DispatchReport:
    if not rules.available() and chats is None:
        # no device can be reached at all (no key, or FBI_PUSH=0): while the inbox is on, what was decided is kept for
        # «Avisos» and closed as it would be for a reader without a device
        if rules.inbox_on():
            closed = conn.execute(
                "UPDATE customer.push_notices SET status = 'dropped', dropped = 'no_device' "
                "WHERE status = 'queued' AND not_before <= %s", (at,)).rowcount
            for _ in range(max(closed, 0)):
                report.drop("no_device")
            conn.commit()
        return report
    key = (vapid or protocol.vapid_from_env()) if rules.available() else None
    if key is None and chats is None:
        return report
    with conn.cursor(row_factory=dict_row) as cur:
        due = cur.execute(DUE_SQL, (at, limit)).fetchall()
    if not due:
        conn.commit()  # nothing locked is kept: the next tick looks again
        return report
    own = client is None
    http = client or httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)
    try:
        for n in due:
            _one(conn, http, key, n, at, report, chats)
            conn.commit()
    finally:
        if own:
            http.close()
    return report


def _to_chat(conn: psycopg.Connection[Any], chats: telegram.Telegram | None, n: dict[str, Any], at: datetime) -> telegram.Sent | None:
    """The same notice in the reader's chat; None without one. A reader who stopped the bot is noted, and nothing more goes there until they come back."""
    if chats is None or n["chat_id"] is None:
        return None
    sent = chats.send(in_chat(n))
    if sent == "stopped":
        conn.execute("UPDATE customer.telegram_links SET blocked_at = %s WHERE chat_id = %s", (at, n["chat_id"]))
    return sent


def _one(conn: psycopg.Connection[Any], http: httpx.Client, vapid: protocol.Vapid | None, n: dict[str, Any], at: datetime,
         report: DispatchReport, chats: telegram.Telegram | None = None) -> None:
    category, zone = str(n["category"]), n["timezone"]
    if at >= n["expires_at"]:
        _drop(conn, n["id"], "expired")
        report.drop("expired")
        return
    if category in n["push_off"]:
        _drop(conn, n["id"], "category_off")
        report.drop("category_off")
        return
    if category not in rules.ANY_HOUR:
        wait = rules.quiet_until(at, zone)
        if wait is not None:
            if wait >= n["expires_at"]:
                _drop(conn, n["id"], "expired")
                report.drop("expired")
            else:
                conn.execute("UPDATE customer.push_notices SET not_before = %s WHERE id = %s", (wait, n["id"]))
            return
    if category in rules.CAPPED and _sent_today(conn, int(n["user_id"]), zone, at) >= rules.DAILY_CAP:
        _drop(conn, n["id"], "daily_cap")
        report.drop("daily_cap")
        return
    with conn.cursor(row_factory=dict_row) as cur:
        devices = [] if vapid is None else cur.execute("SELECT id, endpoint, p256dh, auth FROM customer.push_subscriptions "
                                                       "WHERE user_id = %s AND revoked_at IS NULL ORDER BY id", (n["user_id"],)).fetchall()
    chat = _to_chat(conn, chats, n, at)
    if not devices and chat in (None, "stopped"):
        _drop(conn, n["id"], "no_device")
        report.drop("no_device")
        return
    # of a match, the last goal takes the place of the one before: they do not pile up on a locked phone
    tag = str(n["dedup_key"]).rsplit(":", 1)[0] if category == "goals" else n["dedup_key"]
    payload = {"title": n["title"], "body": n["body"], "url": n["url"], "tag": tag, "category": category}
    ttl = int(max(60, min((n["expires_at"] - at).total_seconds(), 86_400)))
    urgency: Literal["low", "normal", "high"] = "high" if category in ("goals", "reminder", "account", "test") else "normal"
    sent, later = int(chat == "sent"), int(chat == "later")
    for d in devices:
        assert vapid is not None  # without PrediGol's key no device was read
        result = send(http, endpoint=d["endpoint"], device_key=d["p256dh"], auth_secret=d["auth"],
                      payload=payload, vapid=vapid, ttl=ttl, urgency=urgency)
        if result.outcome == "sent":
            sent += 1
            conn.execute("UPDATE customer.push_subscriptions SET last_ok_at = %s, failures = 0 WHERE id = %s", (at, d["id"]))
        elif result.outcome == "gone":
            report.gone += 1
            conn.execute("UPDATE customer.push_subscriptions SET revoked_at = %s, revoked_reason = 'gone' "
                         "WHERE id = %s AND revoked_at IS NULL", (at, d["id"]))
        else:
            # A failure more; the twentieth in a row revokes the device ('failing') - and a device revoked now is not
            # one to try again in five minutes.
            row = conn.execute("""
                UPDATE customer.push_subscriptions SET failures = failures + 1,
                       revoked_at = CASE WHEN failures + 1 >= %s THEN %s END,
                       revoked_reason = CASE WHEN failures + 1 >= %s THEN 'failing' END
                 WHERE id = %s AND revoked_at IS NULL
             RETURNING revoked_at IS NULL
            """, (MAX_FAILURES, at, MAX_FAILURES, d["id"])).fetchone()
            if result.outcome == "later" and row is not None and row[0]:
                later += 1
    if sent:
        conn.execute("UPDATE customer.push_notices SET status = 'sent', sent_at = %s, devices = %s WHERE id = %s",
                     (at, sent, n["id"]))
        report.sent += 1
        report.devices += sent
    elif later and at + RETRY_IN < n["expires_at"]:
        conn.execute("UPDATE customer.push_notices SET not_before = %s WHERE id = %s", (at + RETRY_IN, n["id"]))
        report.later += 1
    else:
        _drop(conn, n["id"], "failed")
        report.drop("failed")
