"""The messenger's notices on devices (plan UX, B7; section 34; UX-594): the jobs that write them and ``dispatch``, which sends them.

    pick_result_alerts  a saved pick or parlay settled in the last day: «Ganado · Más de 2,5 goles» over the score of the match
    lineup_alerts       both line-ups of a match of a team the reader follows, in the three hours before it starts
    change_alerts       a match of theirs that changed its hour, got the one nobody had said, or was put off
    story_alerts        the chronicle of a match of theirs, on the day it is played
    live_notices        what happens in a match in play, on every tick, because it is news for a minute: that it begins, each goal, the one taken
                        back, a man sent off, the half-time and the end - for who follows one of its teams, saved something in it or rang its bell
    name_scorers        a goal told before anybody had said who scored it: its notice is written again, without a sound
    match_reminders     the bell the reader rang: «Empieza en 30 minutos», at that minute (quiet hours or not)
    digest              once a day, from 09:00 in the reader's zone: the matches of their teams and leagues today
    challenge_today     once a day, at the same hour: the day's challenge
    picks_today         once a day (UX-521): how many picks there are and the first match, as soon as there are
    pool_notices        «La polla» (UX-563): the scores a reader has still to say, once a round and at most once a day, and where they ended
    membership          the cover ends within a day (the e-mails of A8 go on: the important never depends on push only)
    dispatch            every tick: what is due, to every live device of its reader, with the rules of ``fbi.customer.push`` - the
                        quiet hours and what they left - and the push services' answers (404 or 410: the device is gone). Of a match, one
                        takes the place of the one before; the results that end together go in one

A job writes only for readers with a live device (or «Avisos») who want it, and each notice once (``dedup_key``). Nothing
here reads PrediGol Intelligence: what the reader saved, what they follow, the match's public facts.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, time, timedelta
from itertools import groupby
from time import monotonic
from typing import Any, Final, Literal
from urllib.parse import urlsplit

import httpx
import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.core import calendar, match_state, selection_words, unsaid_hours
from fbi.customer import membership, pools, wellbeing
from fbi.customer import push as rules
from fbi.messaging import push as protocol
from fbi.messaging import push_texts as texts
from fbi.messaging.clock import Locale, TimeFormat, time_format_of
from fbi.messaging.match_events import OTHER, Goal, Side, goals_of, minute_words, sent_off
from fbi.statmath.player_path import TRIES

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
ROUND_S: Final = 30.0
"""How long a round goes on; what is left goes in the next one, a quarter of a minute away. With a push service that does not answer, each phone
cost its ten seconds: fifty of them, and a goal was told eight minutes late to everybody (UX-641, seen by Security)."""

LIVE_DEVICE = "EXISTS (SELECT 1 FROM customer.push_subscriptions s WHERE s.user_id = {u} AND s.revoked_at IS NULL)"
"""Somewhere to receive it: a browser they allowed."""
CATEGORY_ON = ("coalesce((SELECT CASE chosen.notice_level WHEN 'all' THEN true WHEN 'mine' THEN %(category)s <> ALL(chosen.push_off) ELSE %(matters)s END "
               "FROM customer.preferences chosen WHERE chosen.user_id = {u}), %(matters)s)")
"""Whether a reader wants a kind of notice, as ``fbi.customer.push.Choices.wants`` says it (a test asks both the same). Its table has a name no other query
uses: ``{u}`` may be the ``p.user_id`` of whoever asks."""


def _sides(r: dict[str, Any], locale: Locale) -> tuple[str, str]:
    """The two sides as the page names them: a national one by its country's name in the reader's language."""
    return (texts.team(str(r["home"]), national=bool(r["home_national"]), locale=locale),
            texts.team(str(r["away"]), national=bool(r["away_national"]), locale=locale))


def _for(u: str) -> str:
    """Whom a notice is decided for: a reader with the category on and a live device - or, while the inbox is on
    (``%(inbox)s``, FBI_INBOX), with the category on alone: the notice is then kept for their «Avisos» even though no device
    can receive it (the dispatch drops it as ``no_device``; plan maestro UX/UI 2026, decision 1)."""
    return f"({LIVE_DEVICE.format(u=u)} OR %(inbox)s) AND {CATEGORY_ON.format(u=u)}"


def _asks(category: str, **more: Any) -> dict[str, Any]:
    """What ``_for`` needs to know of a category, with the rest of a query's parameters."""
    return {"category": category, "matters": category in rules.IMPORTANT, "inbox": rules.inbox_on(), **more}


def _of(fixture_id: int, w: texts.Words, moment: str | None = None, *, unnamed: bool = False) -> rules.Of:
    return rules.Of(fixture_id, moment, w.line, unnamed)


@dataclass
class JobsReport:
    results: int = 0
    lineups: int = 0
    changes: int = 0
    stories: int = 0
    reminders: int = 0
    digests: int = 0
    challenges: int = 0
    picks: int = 0
    pools: int = 0
    membership: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return (self.results + self.lineups + self.changes + self.stories + self.reminders + self.digests + self.challenges + self.picks + self.pools
                + self.membership)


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
    params = _asks("result", since=at - RESULT_WINDOW, at=at)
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


# ── who is told of a match ────────────────────────────────────────────────────────────

@dataclass(frozen=True, slots=True)
class Fan:
    """A reader a match may be told to: what they want of each of its teams, whether they rang its bell or saved something in it, and how they read."""

    user_id: int
    locale: Locale
    zone: str
    form: TimeFormat
    mine: rules.Choices
    home: frozenset[str]
    """What they want told of the home team; empty, when they do not follow it or asked for silence."""
    away: frozenset[str]
    rung: bool
    more: bool
    saved: bool
    awake: bool
    """The match began outside their quiet hours: what happens in it is told until it ends."""

    def follows(self, topic: str) -> bool:
        return topic in self.home or topic in self.away

    def told(self, topic: str) -> bool:
        """Of something that happens in the match: asked for with the bell, at any hour; by following a team, if it did not begin at night."""
        asked = self.rung if topic in ("goals", "end") else self.more if topic in ("start", "half") else False
        return asked or (self.awake and self.follows(topic))


@dataclass(frozen=True, slots=True)
class Match:
    """A match as a notice names it."""

    id: int
    kickoff_at: datetime
    row: dict[str, Any]

    def sides(self, locale: Locale) -> tuple[str, str]:
        return _sides(self.row, locale)


MATCHES_SQL = """
SELECT f.id, f.kickoff_at, th.name AS home, ta.name AS away, th.is_national AS home_national, ta.is_national AS away_national, r.pen_home, r.pen_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = ANY(%(fixtures)s)
"""
FANS_SQL = f"""
WITH m AS (SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id FROM core.fixtures f WHERE f.id = ANY(%(fixtures)s)),
     who AS (SELECT m.id AS fixture_id, v.user_id FROM m JOIN customer.favorites v ON v.kind = 'team' AND v.notify AND v.team_id IN (m.home_team_id, m.away_team_id)
             UNION SELECT b.fixture_id, b.user_id FROM customer.match_alerts b WHERE b.fixture_id = ANY(%(fixtures)s) AND NOT b.muted
             UNION SELECT u.fixture_id, u.user_id FROM picks.user_picks u WHERE u.fixture_id = ANY(%(fixtures)s) AND u.status = 'PENDING'
             UNION SELECT l.fixture_id, y.user_id FROM picks.user_parlay_legs l JOIN picks.user_parlays y ON y.id = l.user_parlay_id
                    WHERE l.fixture_id = ANY(%(fixtures)s) AND l.status = 'PENDING' AND y.status IN ('READY', 'ACTIVE'))
SELECT m.id AS fixture_id, m.kickoff_at, a.id AS user_id, a.language, a.timezone, p.time_format, {rules.CHOICES},
       h.notify AS home_notify, h.notices AS home_notices, g.notify AS away_notify, g.notices AS away_notices,
       coalesce(b.goals, false) AS rung, coalesce(b.more, false) AS more,
       (EXISTS (SELECT 1 FROM picks.user_picks u WHERE u.user_id = a.id AND u.fixture_id = m.id AND u.status = 'PENDING')
        OR EXISTS (SELECT 1 FROM picks.user_parlay_legs l JOIN picks.user_parlays y ON y.id = l.user_parlay_id
                    WHERE y.user_id = a.id AND l.fixture_id = m.id AND l.status = 'PENDING' AND y.status IN ('READY', 'ACTIVE'))) AS saved
  FROM who w
  JOIN m ON m.id = w.fixture_id
  JOIN auth.users a ON a.id = w.user_id AND a.status = 'active'
  LEFT JOIN customer.preferences p ON p.user_id = a.id
  LEFT JOIN customer.favorites h ON h.user_id = a.id AND h.kind = 'team' AND h.team_id = m.home_team_id
  LEFT JOIN customer.favorites g ON g.user_id = a.id AND g.kind = 'team' AND g.team_id = m.away_team_id
  LEFT JOIN customer.match_alerts b ON b.user_id = a.id AND b.fixture_id = m.id
 WHERE b.muted IS NOT TRUE AND ({LIVE_DEVICE.format(u='a.id')} OR %(inbox)s)
 ORDER BY m.id, a.id
"""


def _about(conn: psycopg.Connection[Any], fixtures: Collection[int], at: datetime) -> tuple[dict[int, Match], dict[int, list[Fan]]]:
    """The matches by id and, of each, who may be told of it."""
    if not fixtures:
        return {}, {}
    params = {"fixtures": sorted(fixtures), "inbox": rules.inbox_on()}
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(FANS_SQL, params).fetchall()
        if not rows:
            return {}, {}
        matches = {int(r["id"]): Match(int(r["id"]), r["kickoff_at"], r) for r in cur.execute(MATCHES_SQL, params).fetchall()}
    # «Solo fútbol» and the pause (PM-14-07): what they saved is a pick, and they asked to see none
    quiet = wellbeing.hidden_prices(conn, at) if any(r["saved"] for r in rows) else frozenset()
    fans: dict[int, list[Fan]] = {}
    for r in rows:
        mine = rules.choices_of(r)
        home, away = (rules.team_topics(mine, notify=bool(r[f"{side}_notify"]), notices=r[f"{side}_notices"]) for side in ("home", "away"))
        fans.setdefault(int(r["fixture_id"]), []).append(Fan(
            int(r["user_id"]), texts.locale_of(r["language"]), str(r["timezone"] or "America/Bogota"), time_format_of(r["time_format"]), mine, home, away,
            bool(r["rung"]), bool(r["more"]), bool(r["saved"]) and int(r["user_id"]) not in quiet and mine.wants("saved_goals"),
            rules.quiet_until(r["kickoff_at"], r["timezone"], mine.quiet) is None))
    return matches, fans


# ── before the match ──────────────────────────────────────────────────────────────────

LINEUPS_SQL = """
SELECT f.id FROM core.fixtures f
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
   AND (SELECT count(DISTINCT l.team_side) FROM core.fixture_lineups l WHERE l.fixture_id = f.id) = 2
"""


def lineup_alerts(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    done = 0
    found = [int(r[0]) for r in conn.execute(LINEUPS_SQL, {"at": at, "until": at + LINEUP_AHEAD}).fetchall()]
    matches, fans = _about(conn, found, at)
    for fixture, m in matches.items():
        for r in fans.get(fixture, []):
            if not r.follows("lineup"):
                continue
            w = texts.lineups(*m.sides(r.locale), m.kickoff_at, r.zone, r.locale, r.form)
            done += rules.queue(conn, user_id=r.user_id, category="lineup", key=f"lineup:{fixture}", title=w.title, body=w.body, url=f"/matches/{fixture}#lineups", at=at,
                                expires_at=m.kickoff_at, zone=r.zone, quiet=r.mine.quiet, match=_of(fixture, w)) is not None
    return done


CHANGE_NEWS: Final = timedelta(hours=12)
"""How long a change of hour is news: what is seen at night waits for the morning."""
CHANGE_AHEAD: Final = timedelta(days=14)
CHANGE_LEAST: Final = timedelta(minutes=15)
"""A kick-off put back a few minutes on the day is not told."""
CHANGES_SQL = """
SELECT DISTINCT ON (c.fixture_id) c.fixture_id, c.before_kickoff, c.after_kickoff,
       (SELECT count(*) FROM core.fixtures o WHERE o.competition_season_id = f.competition_season_id AND o.round = f.round AND o.id <> f.id
           AND (o.kickoff_at = c.before_kickoff OR EXISTS (SELECT 1 FROM core.fixture_kickoff_changes x WHERE x.fixture_id = o.id AND x.before_kickoff = c.before_kickoff))) AS together
  FROM core.fixture_kickoff_changes c
  JOIN core.fixtures f ON f.id = c.fixture_id AND f.kickoff_at = c.after_kickoff AND f.status_short = 'NS'
 WHERE c.observed_at > %(since)s AND c.observed_at <= %(at)s AND c.after_kickoff > %(at)s AND LEAST(c.before_kickoff, c.after_kickoff) < %(until)s
 ORDER BY c.fixture_id, c.observed_at DESC
"""
"""``together``: how many others of its round were at that same moment. A league writes a whole round on one hour until it shares it out (``fbi.core.unsaid_hours``)."""
PUT_OFF_SQL = """
SELECT f.id FROM core.fixtures f
 WHERE f.status_short = ANY(%(off)s) AND f.updated_at > %(since)s AND f.kickoff_at > %(at)s - interval '1 day' AND f.kickoff_at < %(until)s
"""


def change_alerts(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """A match of theirs that is played at another moment, or that was put off without a new one: to who follows one of its teams or rang its bell."""
    done = 0
    params = {"at": at, "since": at - CHANGE_NEWS, "until": at + CHANGE_AHEAD, "off": sorted(match_state.POSTPONED)}
    with conn.cursor(row_factory=dict_row) as cur:
        moved = {int(r["fixture_id"]): r for r in cur.execute(CHANGES_SQL, params).fetchall() if abs(r["after_kickoff"] - r["before_kickoff"]) >= CHANGE_LEAST}
        off = {int(r["id"]) for r in cur.execute(PUT_OFF_SQL, params).fetchall()}
    if any(r["after_kickoff"] - at > unsaid_hours.NEAR for r in moved.values()):  # from one hour nobody has said to another
        unsaid = set(unsaid_hours.read(conn, at))
        moved = {i: r for i, r in moved.items() if i not in unsaid}
    matches, fans = _about(conn, moved.keys() | off, at)
    for fixture, m in matches.items():
        c = moved.get(fixture)
        for r in fans.get(fixture, []):
            if not (r.follows("lineup") or r.rung):
                continue
            if c is None:
                w, key = texts.put_off(*m.sides(r.locale), r.locale), f"change:{fixture}:off:{int(m.kickoff_at.timestamp())}"
            else:
                before = None if int(c["together"]) + 1 >= unsaid_hours.LEAST else c["before_kickoff"]
                w = texts.hour_changed(*m.sides(r.locale), c["after_kickoff"], before, at, r.zone, r.locale, r.form)
                key = f"change:{fixture}:{int(c['after_kickoff'].timestamp())}"
            done += rules.queue(conn, user_id=r.user_id, category="change", key=key, title=w.title, body=w.body, url=f"/matches/{fixture}", at=at,
                                expires_at=max(m.kickoff_at, at + CHANGE_NEWS) if c is None else m.kickoff_at, zone=r.zone, quiet=r.mine.quiet, match=_of(fixture, w)) is not None
    return done


STORY_VERSIONS: Final = ("user-narrative-v3", "user-narrative-v0")
"""The chronicles a reader is shown (``fbi.api.services.reading``, which this side never loads: tests/unit/test_push_rules.py asks both)."""
STORY_AHEAD: Final = timedelta(hours=12)
"""The first chronicle of a match is written days before it: it is told on the day of the match, not then."""
STORY_LEAD: Final = timedelta(minutes=30)
STORIES_SQL = """
SELECT f.id FROM core.fixtures f
 WHERE f.status_group = 'scheduled' AND f.kickoff_at > %(lead)s AND f.kickoff_at <= %(ahead)s
   AND EXISTS (SELECT 1 FROM ai.user_narratives n WHERE n.fixture_id = f.id AND n.status = 'ok' AND n.version = ANY(%(versions)s))
"""
"""That there is one, and never what it says (``ai.user_narratives``)."""


def story_alerts(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    done = 0
    found = [int(r[0]) for r in conn.execute(STORIES_SQL, {"lead": at + STORY_LEAD, "ahead": at + STORY_AHEAD, "versions": list(STORY_VERSIONS)}).fetchall()]
    matches, fans = _about(conn, found, at)
    for fixture, m in matches.items():
        for r in fans.get(fixture, []):
            if not r.follows("story"):
                continue
            w = texts.story(*m.sides(r.locale), m.kickoff_at, at, r.zone, r.locale, r.form)
            done += rules.queue(conn, user_id=r.user_id, category="story", key=f"story:{fixture}", title=w.title, body=w.body, url=f"/matches/{fixture}#analysis", at=at,
                                expires_at=m.kickoff_at, zone=r.zone, quiet=r.mine.quiet, match=_of(fixture, w), silent=True) is not None
    return done


# ── while it is played ────────────────────────────────────────────────────────────────

NEWS: Final = timedelta(minutes=5)
"""What happens in a match is told while it is news: one read longer ago (the messenger was being changed) is not told late."""
NEWS_EXPIRES: Final = timedelta(minutes=10)
NAMES_WAIT: Final = timedelta(minutes=8)
"""How long a goal waits for who scored it: after it, the notice stays as it was told."""
CARD_OLD: Final = 8
"""The list of events is written again whole each time it changes: a man sent off more minutes ago than these was told then, or not at all."""
ENDED: Final = sorted(match_state.FINISHED)
LATELY: Final = timedelta(hours=4)

MOVES_SQL = """
SELECT s.fixture_id, s.observed_at, s.status_short, s.elapsed, s.extra, s.goals_home, s.goals_away,
       b.status_short AS status_before, b.goals_home AS home_before, b.goals_away AS away_before
  FROM core.fixture_live_states s
  JOIN LATERAL (SELECT x.status_short, x.goals_home, x.goals_away FROM core.fixture_live_states x
                 WHERE x.fixture_id = s.fixture_id AND x.observed_at < s.observed_at ORDER BY x.observed_at DESC LIMIT 1) b ON true
 WHERE s.observed_at > %(since)s AND s.observed_at <= %(at)s AND s.goals_home IS NOT NULL AND s.goals_away IS NOT NULL
   AND ((s.goals_home, s.goals_away) IS DISTINCT FROM (coalesce(b.goals_home, 0), coalesce(b.goals_away, 0))
        OR (s.status_short IS DISTINCT FROM b.status_short AND s.status_short = ANY(%(marks)s)))
 ORDER BY s.observed_at, s.fixture_id
 LIMIT 500
"""
"""What moved in the matches in play: a score that is not the one read before, the start, the half-time or the end."""
CARDS_SQL = """
SELECT DISTINCT e.fixture_id, s.elapsed, s.goals_home, s.goals_away
  FROM core.fixtures f
  JOIN core.fixture_events e ON e.fixture_id = f.id AND e.event_type = 'Card' AND lower(e.detail) IN ('red card', 'second yellow card') AND e.fetched_at > %(since)s
  JOIN LATERAL (SELECT x.elapsed, x.goals_home, x.goals_away FROM core.fixture_live_states x WHERE x.fixture_id = f.id ORDER BY x.observed_at DESC LIMIT 1) s ON true
 WHERE f.status_group = 'live' AND f.kickoff_at > %(lately)s
"""
EVENTS_SQL = """
SELECT fixture_id, seq, minute, extra_minute, team_side, player_name, event_type, detail, comments FROM core.fixture_events
 WHERE fixture_id = ANY(%(fixtures)s) AND event_type IN ('Goal', 'Card')
"""


def _events(conn: psycopg.Connection[Any], fixtures: Collection[int]) -> dict[int, list[dict[str, Any]]]:
    of: dict[int, list[dict[str, Any]]] = {}
    with conn.cursor(row_factory=dict_row) as cur:
        for e in cur.execute(EVENTS_SQL, {"fixtures": sorted(fixtures)}).fetchall():
            of.setdefault(int(e["fixture_id"]), []).append(e)
    return of


@dataclass(frozen=True, slots=True)
class Move:
    """One reading of a match that brought something to tell."""

    match: Match
    goals: tuple[int, int]
    before: tuple[int, int]
    at: datetime
    minute: str | None
    status: str
    status_before: str

    @property
    def over(self) -> bool:
        """It ended - and not one of the ends the provider says for a moment, minutes after the start (``match_state.final_is_plausible``)."""
        return self.status in ENDED and self.status_before not in ENDED and match_state.final_is_plausible(self.status, self.match.kickoff_at, self.at)

    @property
    def began(self) -> bool:
        return self.status == "1H" and self.status_before in match_state.SCHEDULED

    @property
    def paused(self) -> bool:
        return self.status == "HT" and self.status_before != "HT"

    def scorer(self, r: Fan) -> Side | None:
        """The side of the goal. Both scored between two readings: the one of the reader's team is said, and the score says the rest."""
        by_home, by_away = self.goals[0] > self.before[0], self.goals[1] > self.before[1]
        if not (by_home or by_away):
            return None
        return "home" if by_home and not (by_away and "goals" in r.away and "goals" not in r.home) else "away"

    @property
    def taken_back(self) -> Side | None:
        return "home" if self.goals[0] < self.before[0] else "away" if self.goals[1] < self.before[1] else None


def live_notices(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """What happens in the matches in play, once per reader and per reading that brought it."""
    with conn.cursor(row_factory=dict_row) as cur:
        moved = cur.execute(MOVES_SQL, {"since": at - NEWS, "at": at, "marks": ["1H", "HT", *ENDED]}).fetchall()
        cards = cur.execute(CARDS_SQL, {"since": at - NEWS, "lately": at - LATELY}).fetchall()
    fixtures = {int(r["fixture_id"]) for r in (*moved, *cards)}
    matches, fans = _about(conn, fixtures, at)
    if not fans:
        return 0
    events, done = _events(conn, fans.keys()), 0
    for m in moved:
        fixture = int(m["fixture_id"])
        if fixture not in fans:
            continue
        move = Move(matches[fixture], (int(m["goals_home"]), int(m["goals_away"])), (int(m["home_before"] or 0), int(m["away_before"] or 0)), m["observed_at"],
                    minute_words(m["elapsed"], m["extra"]), str(m["status_short"]), str(m["status_before"]))
        scorers = goals_of(events.get(fixture, []), move.goals)
        done += sum(_tell(conn, r, move, scorers, at=at) for r in fans[fixture])
    for c in cards:
        fixture = int(c["fixture_id"])
        score = None if c["goals_home"] is None or c["goals_away"] is None else (int(c["goals_home"]), int(c["goals_away"]))
        for card in sent_off(events.get(fixture, [])):
            if c["elapsed"] is None or int(c["elapsed"]) - card.minute > CARD_OLD:
                continue
            key = f"reds:{fixture}:{card.side}:{card.minute}:{hashlib.sha256((card.name or '').encode()).hexdigest()[:8]}"
            for r in fans.get(fixture, []):
                if r.told("reds"):
                    w = texts.red_card(*matches[fixture].sides(r.locale), score, card, r.locale)
                    done += _in_play(conn, r, "reds", key, w, matches[fixture], card.at, at=at)
    return done


def _in_play(conn: psycopg.Connection[Any], r: Fan, category: rules.Category, key: str, w: texts.Words, m: Match, moment: str | None, *, at: datetime,
             lasts: timedelta = NEWS_EXPIRES, silent: bool = False, unnamed: bool = False) -> int:
    return int(rules.queue(conn, user_id=r.user_id, category=category, key=key, title=w.title, body=w.body, url=f"/matches/{m.id}", at=at, expires_at=at + lasts, zone=r.zone,
                           match=_of(m.id, w, moment, unnamed=unnamed), silent=silent) is not None)


def _tell(conn: psycopg.Connection[Any], r: Fan, move: Move, scorers: Sequence[Goal] | None, *, at: datetime) -> int:
    """A reading of a match, to one reader: how it ended or what it brought - and what each asked for, nothing else."""
    m, (home, away) = move.match, move.match.sides(r.locale)
    if move.over and r.told("end"):
        shots = m.row["pen_home"], m.row["pen_away"]
        pens = (int(shots[0]), int(shots[1])) if move.status == "PEN" and None not in shots else None
        return _in_play(conn, r, "end", f"end:{m.id}", texts.match_over(home, away, move.goals, pens, scorers, r.locale), m, None, at=at, lasts=RESULT_WINDOW)
    done = 0
    if move.began and r.told("start"):
        w = texts.started(home, away, told=r.told("goals"), locale=r.locale)
        done += _in_play(conn, r, "start", f"start:{m.id}", w, m, None, at=at, silent=True)
    if move.goals != move.before and (r.told("goals") or (r.saved and r.awake)):
        category: rules.Category = "goals" if r.told("goals") else "saved_goals"
        key = f"goals:{m.id}:{int(move.at.timestamp())}:{move.goals[0]}-{move.goals[1]}"
        back, side = move.taken_back, move.scorer(r)
        if side is None and back is not None:
            done += _in_play(conn, r, category, key, texts.goal_taken_back(home, away, move.goals, back, at=move.minute, locale=r.locale), m, move.minute, at=at)
        elif side is not None:
            theirs = "goals" in (r.home if side == "home" else r.away)
            w = texts.goal(home, away, move.goals, side, theirs=theirs, at=move.minute, scorers=scorers, saved=category == "saved_goals", locale=r.locale)
            done += _in_play(conn, r, category, f"{key}:{side}", w, m, move.minute, at=at, unnamed=scorers is None)
    if move.paused and r.told("half"):
        done += _in_play(conn, r, "half", f"half:{m.id}", texts.half_time(home, away, move.goals, scorers, r.locale), m, "45'", at=at, silent=True)
    return done


UNNAMED_SQL = """
SELECT n.id, n.fixture_id, n.category, n.dedup_key, n.moment, n.status, a.language FROM customer.push_notices n JOIN auth.users a ON a.id = n.user_id
 WHERE n.unnamed AND n.fixture_id IS NOT NULL AND n.created_at > %(since)s
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices o WHERE o.user_id = n.user_id AND o.fixture_id = n.fixture_id AND o.id > n.id)
 ORDER BY n.id LIMIT 500
"""
"""The goals told without who scored them that are still the last thing their reader was told of the match."""


def name_scorers(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The list of events came: the notice of the goal is written again with who scored it, and arrives in the place of the first one, without a sound."""
    with conn.cursor(row_factory=dict_row) as cur:
        waiting = cur.execute(UNNAMED_SQL, {"since": at - NAMES_WAIT}).fetchall()
    if not waiting:
        return 0
    fixtures = {int(n["fixture_id"]) for n in waiting}
    events, done = _events(conn, fixtures), 0
    with conn.cursor(row_factory=dict_row) as cur:
        matches = {int(r["id"]): r for r in cur.execute(MATCHES_SQL, {"fixtures": sorted(fixtures)}).fetchall()}
    for n in waiting:
        *_, score, side = str(n["dedup_key"]).split(":")
        goals = (int(score.split("-")[0]), int(score.split("-")[1]))
        scorers = goals_of(events.get(int(n["fixture_id"]), []), goals)
        if scorers is None or side not in OTHER or next((g.name for g in reversed(scorers) if g.side == side), None) is None:
            continue
        locale = texts.locale_of(n["language"])
        w = texts.goal(*_sides(matches[int(n["fixture_id"])], locale), goals, "home" if side == "home" else "away", theirs=False, at=n["moment"], scorers=scorers,
                       saved=n["category"] == "saved_goals", locale=locale)
        done += conn.execute("""
            UPDATE customer.push_notices SET body = %s, line = %s, unnamed = false, silent = silent OR status = 'sent',
                   not_before = CASE WHEN status = 'sent' THEN %s ELSE not_before END, expires_at = CASE WHEN status = 'sent' THEN %s ELSE expires_at END,
                   sent_at = NULL, devices = NULL, status = CASE WHEN status = 'sent' THEN 'queued' ELSE status END WHERE id = %s
        """, (w.body[:300], (w.line or "")[:160] or None, at, at + NEWS_EXPIRES, n["id"])).rowcount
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
                       zone=r["timezone"], not_before=r["kickoff_at"] - timedelta(minutes=minutes), match=_of(int(r["fixture_id"]), w)):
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
        readers = cur.execute(DIGEST_READERS_SQL, _asks("digest")).fetchall()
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


CHALLENGE_READERS_SQL = f"""
SELECT a.id, a.email, a.role, a.language, a.timezone FROM auth.users a
 WHERE a.status = 'active' AND {_for('a.id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = a.id AND n.dedup_key = %(key)s)
"""


def challenge_today(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The day's challenge (UX-526), once, in the morning of whoever asked for it: not to an account that cannot open it."""
    day = calendar.local_day(at)
    if conn.execute("SELECT 1 FROM customer.daily_challenges WHERE day = %s", (day,)).fetchone() is None:
        return 0
    key, done = f"challenge:{day.isoformat()}", 0
    with conn.cursor(row_factory=dict_row) as cur:
        readers = [r for r in cur.execute(CHALLENGE_READERS_SQL, _asks("challenge", key=key)).fetchall()
                   if DIGEST_FROM <= at.astimezone(rules.zone_of(r["timezone"])).time() < DIGEST_UNTIL and rules.local_day(at, r["timezone"]) == day]
    limited = {u for u, m in membership.of_many(conn, readers, at).items() if m.limited} if readers else set()
    for r in readers:
        if int(r["id"]) in limited:
            continue
        w = texts.challenge(TRIES, texts.locale_of(r["language"]))
        expires = datetime.combine(day, DIGEST_EXPIRES, tzinfo=rules.zone_of(r["timezone"])).astimezone(UTC)
        done += rules.queue(conn, user_id=int(r["id"]), category="challenge", key=key, title=w.title, body=w.body, url="/reto", at=at, expires_at=expires, zone=r["timezone"],
                            silent=True) is not None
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
SELECT a.id, a.email, a.role, a.language, a.timezone, p.time_format, {rules.CHOICES}
  FROM auth.users a LEFT JOIN customer.preferences p ON p.user_id = a.id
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
        readers = cur.execute(PICKS_READERS_SQL, _asks("picks", key=key)).fetchall()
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
        quiet_hours = rules.choices_of(r).quiet
        arrives = rules.quiet_until(at, zone, quiet_hours) or at
        today = rules.local_day(arrives, zone)
        ahead = [p for p in picks if p["kickoff_at"] > arrives and rules.local_day(p["kickoff_at"], zone) == today]
        if not ahead:
            continue
        locale = texts.locale_of(r["language"])
        w = texts.picks_today(len(ahead), *_sides(ahead[0], locale), ahead[0]["kickoff_at"], zone, locale, time_format_of(r["time_format"]))
        if rules.queue(conn, user_id=user_id, category="picks", key=key, title=w.title, body=w.body, url="/picks", at=at,
                       expires_at=ahead[0]["kickoff_at"], zone=zone, quiet=quiet_hours):
            done += 1
    return done


POOL_LEAD: Final = timedelta(hours=6)
"""How long before the first match without a score a reader is told of it."""
POOL_EVENING: Final = timedelta(hours=2)
"""How long before the quiet hours they are told instead of one whose hour falls in them: at eight, of the ones that begin at ten."""
POOL_LOOK: Final = timedelta(hours=18)
"""How far to look for that match: from the evening before to one that starts just before one in the afternoon."""
POOL_READERS_SQL = f"""
SELECT a.id, a.email, a.role, a.language, a.timezone, p.time_format, {rules.CHOICES}
  FROM auth.users a LEFT JOIN customer.preferences p ON p.user_id = a.id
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
POOL_ROUND_KEY: Final = "'pools:round:' || p.competition_season_id || ':' || left(encode(sha256(convert_to(p.last_round, 'UTF8')), 'hex'), 12)"
"""Once per reader and round of a competition, whatever the groups they are in."""
POOL_ENDS_SQL = f"""
SELECT p.id, p.name, m.user_id, m.place, a.email, a.role, a.language, a.timezone, p.ended_at,
       (SELECT count(*) FROM customer.pool_members o WHERE o.pool_id = p.id AND o.out_at IS NULL) + p.predigol::int AS players
  FROM customer.pools p
  JOIN customer.pool_members m ON m.pool_id = p.id AND m.out_at IS NULL AND m.place IS NOT NULL
  JOIN auth.users a ON a.id = m.user_id AND a.status = 'active'
 WHERE p.ended_at > %(since)s AND p.ended_at <= %(at)s AND {_for('m.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = m.user_id AND n.dedup_key = 'pools:end:' || p.id)
"""


POOL_ROUNDS_SQL = f"""
SELECT p.id, p.name, p.last_round, p.last_round_at, m.user_id, m.last_place, a.email, a.role, a.language, a.timezone, {POOL_ROUND_KEY} AS key,
       (SELECT count(*) FROM customer.pool_members o WHERE o.pool_id = p.id AND o.out_at IS NULL) + p.predigol::int AS players
  FROM customer.pools p
  JOIN customer.pool_members m ON m.pool_id = p.id AND m.out_at IS NULL AND m.last_place IS NOT NULL
  JOIN auth.users a ON a.id = m.user_id AND a.status = 'active'
 WHERE p.last_round_at > %(since)s AND p.last_round_at <= %(at)s AND p.ended_at IS NULL AND p.closed_at IS NULL AND {_for('m.user_id')}
   AND NOT EXISTS (SELECT 1 FROM customer.wellbeing w WHERE w.user_id = m.user_id AND w.paused_until > %(at)s)
   AND NOT EXISTS (SELECT 1 FROM customer.push_notices n WHERE n.user_id = m.user_id AND n.dedup_key = {POOL_ROUND_KEY})
 ORDER BY m.user_id, key, p.official, p.id
"""
"""Where each one who played the last round of a group stands (UX-594), as the API's keeper left it (``fbi.api.services.pool_keeper``)."""
NUMBERED: Final = re.compile(r" - \d+$")
"""«Apertura - 4», «Regular Season - 12»: a match day, and not a round of a cup."""


def pool_hour(first: datetime, zone: str | None, quiet: rules.Quiet = rules.NIGHT) -> datetime:
    """When a reader is told of the scores they have still to say, by when the first match starts: ``POOL_LEAD`` before, or two hours before the
    quiet hours that moment falls in begin - what waited for their end would arrive too late, or to a match that started."""
    moment = first - POOL_LEAD
    if rules.quiet_until(moment, zone, quiet) is None:
        return moment
    local = moment.astimezone(rules.zone_of(zone))
    began = datetime.combine(local.date() - timedelta(days=quiet.start > local.time()), quiet.start, tzinfo=local.tzinfo)
    return (began - POOL_EVENING).astimezone(UTC)


def pool_notices(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """«La polla» (UX-563): the scores a reader has still to say of the next seven days, once for each round and at most once a day; where they stand when a
    round ends (UX-594); and, once a group ends, where they ended. Not to an account that cannot open it, nor in a pause."""
    params = _asks("pools", at=at)
    with conn.cursor(row_factory=dict_row) as cur:
        soon = {int(r["user_id"]) for r in cur.execute(pools.MISSING_SQL, {"user": None, "at": at, "until": at + POOL_LOOK}).fetchall()}
        readers = cur.execute(POOL_READERS_SQL, {**params, "users": sorted(soon)}).fetchall() if soon else []
        rounds = [r for r in cur.execute(POOL_ROUNDS_SQL, {**params, "since": at - RESULT_WINDOW}).fetchall() if int(r["players"]) > 1]
        ends = cur.execute(POOL_ENDS_SQL, {**params, "since": at - RESULT_WINDOW}).fetchall()
    accounts = [*readers, *({**r, "id": r["user_id"]} for r in (*rounds, *ends))]
    limited = {u for u, m in membership.of_many(conn, accounts, at).items() if m.limited} if accounts else set()
    done = 0
    for r in readers:
        user_id, zone = int(r["id"]), r["timezone"]
        if user_id in limited:
            continue
        with conn.cursor(row_factory=dict_row) as cur:
            rows = cur.execute(pools.MISSING_SQL, {"user": user_id, "at": at, "until": at + pools.AHEAD}).fetchall()
        if not rows or at < pool_hour(rows[0]["kickoff_at"], zone, rules.choices_of(r).quiet):
            continue
        first, quiet = rows[0], rules.choices_of(r).quiet
        key = f"pools:missing:{first['competition_season_id']}:{hashlib.sha256(str(first['round']).encode()).hexdigest()[:12]}"
        start, end = rules.day_bounds(rules.local_day(at, zone), zone)
        if conn.execute(POOL_TOLD_SQL, {"u": user_id, "key": key, "start": start, "end": end}).fetchone() is not None:
            continue
        with conn.cursor(row_factory=dict_row) as cur:
            match = cur.execute(POOL_MATCH_SQL, (first["fixture_id"],)).fetchone()
        assert match is not None
        locale = texts.locale_of(r["language"])
        arrives = rules.quiet_until(at, zone, quiet) or at
        w = texts.pool_missing(len({m["fixture_id"] for m in rows}), *_sides(match, locale), first["kickoff_at"], zone, locale, time_format_of(r["time_format"]),
                               today=rules.local_day(first["kickoff_at"], zone) == rules.local_day(arrives, zone))
        if rules.queue(conn, user_id=user_id, category="pools", key=key, title=w.title, body=w.body, url=f"/polla/{first['pool_id']}", at=at,
                       expires_at=first["kickoff_at"], zone=zone, quiet=quiet):
            done += 1
    for (user_id, key), found in groupby(rounds, key=lambda r: (int(r["user_id"]), str(r["key"]))):
        if user_id in limited:
            continue
        mine = list(found)
        one = mine[0]
        w = texts.pool_round([(str(r["name"]), int(r["last_place"]), int(r["players"])) for r in mine], numbered=NUMBERED.search(one["last_round"]) is not None,
                             locale=texts.locale_of(one["language"]))
        if rules.queue(conn, user_id=user_id, category="pools", key=key, title=w.title, body=w.body, url=f"/polla/{one['id']}#tab=tabla" if len(mine) == 1 else "/polla",
                       at=at, expires_at=one["last_round_at"] + timedelta(days=1), zone=one["timezone"]):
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
SELECT a.id, a.email, a.role, a.language, a.timezone, {rules.CHOICES} FROM auth.users a LEFT JOIN customer.preferences p ON p.user_id = a.id
 WHERE a.status = 'active' AND {_for('a.id')}
   AND (SELECT max(ends_at) FROM customer.live_membership_periods p WHERE p.user_id = a.id) > %(at)s
   AND (SELECT max(ends_at) FROM customer.live_membership_periods p WHERE p.user_id = a.id) <= %(until)s
"""


def membership_tomorrow(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """The cover ends within a day: one notice per period (the e-mails of A8 go on regardless)."""
    with conn.cursor(row_factory=dict_row) as cur:
        users = cur.execute(MEMBERSHIP_SQL, _asks("account", at=at, until=at + timedelta(days=1))).fetchall()
    if not users:
        return 0
    by_id = {int(u["id"]): u for u in users}
    done = 0
    for user_id, m in membership.of_many(conn, users, at).items():
        if m.period_id is None or m.ends_at is None or m.state in ("suspended", "exempt", "none"):
            continue
        u = by_id[user_id]
        # said for the moment it arrives: one decided at night waits for the morning (the quiet hours)
        quiet = rules.choices_of(u).quiet
        arrives = rules.quiet_until(at, u["timezone"], quiet) or at
        w = texts.membership_ends(trial=m.kind == "trial", locale=texts.locale_of(u["language"]),
                                  today=rules.local_day(arrives, u["timezone"]) >= rules.local_day(m.ends_at, u["timezone"]))
        if rules.queue(conn, user_id=user_id, category="account", key=f"account:membership:{m.period_id}",
                       title=w.title, body=w.body, url="/profile#membership", at=at, expires_at=m.ends_at,
                       zone=u["timezone"], quiet=quiet):
            done += 1
    return done


JOBS = (("results", pick_result_alerts), ("lineups", lineup_alerts), ("changes", change_alerts), ("stories", story_alerts), ("reminders", match_reminders),
        ("digests", digest), ("challenges", challenge_today), ("picks", picks_today), ("pools", pool_notices), ("membership", membership_tomorrow))


def _somewhere() -> bool:
    """Whether a notice can reach anybody: a device or the reader's «Avisos»."""
    return rules.available() or rules.inbox_on()


def live_now(conn: psycopg.Connection[Any], *, at: datetime) -> int:
    """On every tick: what happened in the matches in play, and who scored the goals that were told without it."""
    return live_notices(conn, at=at) + name_scorers(conn, at=at) if _somewhere() else 0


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


DUE_SQL = f"""
SELECT n.id, n.user_id, n.category, n.dedup_key, n.title, n.body, n.url, n.created_at, n.expires_at, n.fixture_id, n.silent, a.timezone, a.language, {rules.CHOICES}
  FROM customer.push_notices n JOIN auth.users a ON a.id = n.user_id
  LEFT JOIN customer.preferences p ON p.user_id = n.user_id
 WHERE n.status = 'queued' AND n.not_before <= %s
 ORDER BY n.not_before, n.id
 LIMIT %s
 FOR UPDATE OF n SKIP LOCKED
"""


def _sent_today(conn: psycopg.Connection[Any], user_id: int, zone: str | None, at: datetime) -> int:
    start, end = rules.day_bounds(rules.local_day(at, zone), zone)
    row = conn.execute("SELECT count(*) FROM customer.push_notices WHERE user_id = %s AND status = 'sent' "
                       "AND category <> ALL(%s) AND sent_at >= %s AND sent_at < %s",
                       (user_id, list(rules.UNCOUNTED), start, end)).fetchone()
    return int(row[0]) if row else 0


def _drop(conn: psycopg.Connection[Any], notice_id: int, why: str) -> None:
    conn.execute("UPDATE customer.push_notices SET status = 'dropped', dropped = %s WHERE id = %s", (why, notice_id))


def dispatch(conn: psycopg.Connection[Any], *, at: datetime, client: httpx.Client | None = None, vapid: protocol.Vapid | None = None,
             limit: int = BATCH) -> DispatchReport:
    """What is due, notice by notice (each committed on its own); of a reader, the results that ended together in one. Nothing while no device
    can be reached."""
    return _dispatch(conn, DispatchReport(), at=at, client=client, vapid=vapid, limit=limit)


def _dispatch(conn: psycopg.Connection[Any], report: DispatchReport, *, at: datetime, client: httpx.Client | None, vapid: protocol.Vapid | None,
              limit: int) -> DispatchReport:
    if not rules.available():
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
    key = vapid or protocol.vapid_from_env()
    if key is None:
        return report
    with conn.cursor(row_factory=dict_row) as cur:
        due = cur.execute(DUE_SQL, (at, limit)).fetchall()
    if not due:
        conn.commit()  # nothing locked is kept: the next tick looks again
        return report
    own = client is None
    http = client or httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)
    silent: set[str] = set()
    until, groups = monotonic() + ROUND_S, _together(due)
    try:
        for i, (n, others) in enumerate(groups):
            if i and monotonic() >= until:
                log.warning("push.round_cut", left=len(groups) - i, silent=sorted(silent))
                break
            _one(conn, http, key, n, at, report, others, silent)
            conn.commit()
    finally:
        if own:
            http.close()
    return report


JOINED: Final = timedelta(hours=2)
"""Results this close are told together, the ones already told too: «Terminaron 3 de tus picks» takes the place of the one of an hour ago."""


def _together(due: Sequence[dict[str, Any]]) -> list[tuple[dict[str, Any], list[dict[str, Any]]]]:
    """Each notice with the ones that go with it: of a reader, the results that are due at once; every other, alone."""
    alone: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    results: dict[int, list[dict[str, Any]]] = {}
    for n in due:
        if n["category"] != "result":
            alone.append((n, []))
            continue
        group = results.setdefault(int(n["user_id"]), [])
        group.append(n)
        if len(group) == 1:
            alone.append((n, group))
    return [(n, [o for o in others if o is not n]) for n, others in alone]


TOLD_SQL = """
SELECT dedup_key, title FROM customer.push_notices WHERE user_id = %s AND category = 'result' AND status = 'sent' AND sent_at > %s ORDER BY id
"""


def _ended_together(conn: psycopg.Connection[Any], results: Sequence[dict[str, Any]], at: datetime) -> texts.Words | None:
    """What the results that ended together say in one notice, with the ones of the last two hours; None when there is only one."""
    told = conn.execute(TOLD_SQL, (results[0]["user_id"], at - JOINED)).fetchall()
    every = [*((str(k), str(t)) for k, t in told), *((str(n["dedup_key"]), str(n["title"])) for n in results)]
    outcomes = [o for _, title in every if (o := texts.outcome_of(title)) is not None]
    if len(every) < 2 or len(outcomes) != len(every):
        return None
    parlays = sum(k.startswith("result:parlay:") for k, _ in every)
    return texts.several_ended(len(every) - parlays, parlays, outcomes, texts.locale_of(results[0]["language"]))


ACTIONS: Final[dict[Locale, tuple[str, str]]] = {"es": ("Ver el partido", "Silenciar este partido"), "en": ("See the match", "Mute this match")}
"""The two buttons of a match's notice, where the browser shows them (Android and computers): the second one asks the server for silence from the
service worker (web/public/sw.js), which has the reader's session."""


def _payload(conn: psycopg.Connection[Any], n: dict[str, Any], w: texts.Words | None, at: datetime) -> dict[str, Any]:
    """What a device gets. Of a match, the last one takes the place of the one before: they do not pile up on a locked phone."""
    user, zone, fixture = int(n["user_id"]), n["timezone"], n["fixture_id"]
    category = str(n["category"])
    tag = f"match:{fixture}" if fixture is not None else f"result:{rules.local_day(at, zone).isoformat()}" if category == "result" else n["dedup_key"]
    out: dict[str, Any] = {"title": n["title"] if w is None else w.title, "body": n["body"] if w is None else w.body, "url": n["url"] if w is None else "/my-picks",
                           "tag": tag, "category": category, "silent": bool(n["silent"])}
    if fixture is not None:
        see, mute = ACTIONS[texts.locale_of(n["language"])]
        out |= {"match": int(fixture), "actions": [{"action": "open", "title": see}, {"action": "mute", "title": mute}]}
    if rules.inbox_on():
        out["badge"] = rules.inbox_unread(conn, user, at=at)
    return out


def _one(conn: psycopg.Connection[Any], http: httpx.Client, vapid: protocol.Vapid, n: dict[str, Any], at: datetime, report: DispatchReport,
         others: Sequence[dict[str, Any]], silent: set[str]) -> None:
    """One notice, with the ones that go in it (``others``): what is decided of the first is decided of all of them. ``silent``: the push services
    that did not answer in this round; their phones are not asked again in it, and it is not counted against them."""
    category, zone, group = str(n["category"]), n["timezone"], [n, *others]
    ids, mine = [int(x["id"]) for x in group], rules.choices_of(n)

    def drop(why: str) -> None:
        for i in ids:
            _drop(conn, i, why)
            report.drop(why)

    expires = max(x["expires_at"] for x in group)
    if at >= expires:
        drop("expired")
        return
    if n["fixture_id"] is None and not mine.wants(rules.topic_of(category)):  # of a match, who wants what was decided when it was written: a team, a bell
        drop("category_off")
        return
    if category not in rules.ANY_HOUR:
        wait = rules.quiet_until(at, zone, mine.quiet)
        if wait is not None:
            if wait >= expires:
                drop("expired")
            else:
                conn.execute("UPDATE customer.push_notices SET not_before = %s WHERE id = ANY(%s)", (wait, ids))
            return
    if category not in rules.UNCOUNTED and _sent_today(conn, int(n["user_id"]), zone, at) >= rules.SAFETY_CAP:
        drop("daily_cap")
        return
    with conn.cursor(row_factory=dict_row) as cur:
        devices = cur.execute("SELECT id, endpoint, p256dh, auth FROM customer.push_subscriptions WHERE user_id = %s AND revoked_at IS NULL ORDER BY id",
                              (n["user_id"],)).fetchall()
    if not devices:
        drop("no_device")
        return
    payload = _payload(conn, n, _ended_together(conn, group, at) if category == "result" else None, at)
    ttl = int(max(60, min((expires - at).total_seconds(), 86_400)))
    urgency: Literal["low", "normal", "high"] = "low" if n["silent"] else "high" if category in (*rules.IN_PLAY, "reminder", "account", "security", "test") else "normal"
    sent, later = 0, 0
    for d in devices:
        service = urlsplit(d["endpoint"]).netloc
        if service in silent:
            later += 1
            continue
        result = send(http, endpoint=d["endpoint"], device_key=d["p256dh"], auth_secret=d["auth"],
                      payload=payload, vapid=vapid, ttl=ttl, urgency=urgency)
        if result.outcome == "later" and not result.status:  # nobody answered: it is the service, not this phone
            silent.add(service)
            later += 1
            continue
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
        conn.execute("UPDATE customer.push_notices SET status = 'sent', sent_at = %s, devices = %s WHERE id = ANY(%s)", (at, sent, ids))
        report.sent += len(ids)
        report.devices += sent
    elif later and at + RETRY_IN < expires:
        conn.execute("UPDATE customer.push_notices SET not_before = %s WHERE id = ANY(%s)", (at + RETRY_IN, ids))
        report.later += len(ids)
    else:
        drop("failed")
