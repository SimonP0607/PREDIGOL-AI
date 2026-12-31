"""AI_MATCH_PACKET: everything a review may know about a match at one moment - and where each part came from.

``build_packet(conn, fixture_id, at=...)`` reads only what was recorded at or before ``at`` (results
settled by then, prices captured by then, standings snapshots taken by then, absences fetched by
then, evidence retrieved by then) - so a packet built for a past moment is what a reviewer could
really have known, and the reviewer can be backtested on history. The two known exceptions are
stated in the packet itself: a fixture's own attributes (round, venue) are its current values, and
kick-off changes are listed as recorded.

Nothing is estimated to fill a gap: a missing block is named in ``missing`` and left out.

Identical inputs give an identical ``packet_hash`` (canonical JSON, sorted keys; no "age" fields -
ages are computed when the packet is read), so a packet is stored once and every review points at
the exact packet it read.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row, tuple_row
from psycopg.types.json import Jsonb

from fbi.ai import (
    absence_cause,
    absence_word,
    as_ended,
    count_form,
    market_form,
    match_stakes,
    match_stakes_store,
    minutes_facts,
    news_certainty,
    table_form,
)
from fbi.ai import context as ctx
from fbi.ai.absences import absences_as_of, checked_at_as_of
from fbi.ai.calendar import local_day
from fbi.ai.evidence import STALE_AFTER
from fbi.ai.news_certainty import before
from fbi.ai.pricing import approx_tokens
from fbi.catalog.neutral_store import rule_in_force
from fbi.competitions import context as phase_context
from fbi.competitions import standing_order
from fbi.competitions import team_calendar as tc
from fbi.competitions.confederation import confederation
from fbi.competitions.season_tables import DECIDED
from fbi.competitions.stages import match_day_of, stage_of
from fbi.competitions.tables import match_tables
from fbi.core.env import environment
from fbi.intel import factors, scenarios
from fbi.intel.h2h import head_to_head
from fbi.people.officials import referee_as_of
from fbi.people.two_numbers import in_match
from fbi.venues import trips

PACKET_VERSION = "packet-v8"
"""v8 (plan F6, pre-match v3): the ``h2h`` block is the weighted head-to-head of ``fbi.intel.h2h`` (``h2h-v2``), the one the
match page reads too. The last eight meetings that were played to a result (``FT`` / ``AET`` / ``PEN``), kicked off before the match
and had their result recorded by the packet's moment, each with the weight it has for THIS match (how recent, the same competition
or kind, the same ground, the same coaches on the benches) - fixed round numbers, not fitted, written in the block - the
effective sample size, the record in regulation time and the same record weighted, and ``status`` (``DESCRIPTIVE`` until an
experiment shows it adds anything: ``intel.context_factors``). ``n`` and ``home_view`` are what the block always carried. The
dossier is ``dossier-v4``. The ``scenarios`` block (``fbi.intel.scenarios``, ``scenarios-v1``): what the match alone does to the table of
its own stage (the points and the interval of places of both sides after each result, every other team keeping its points) and, for the
second leg of a tie, the margin with which each side is ahead, level or behind on aggregate after 90 minutes - arithmetic, not
probability; ``DESCRIPTIVE``. Absent when there is neither a table of the match's own stage nor a tie. And ``dossier.tactics``
(``fbi.intel.tactics``, ``tactics-v1``): per side, from its last ten matches, the formations and changes of eleven, the goals by quarter of
an hour with the late ones apart, the results by who scores first and by the half-time score, and the first substitution by the score -
each with its sample size, and with the matches it could not read (events that do not give the score, squad sheets the provider crossed,
no list at all) counted, not guessed; ``DESCRIPTIVE``. A squad sheet the provider crossed no longer gives the ``coach`` block a formation.
The ``status`` of those three blocks is read from the registry (``factors``, ``fbi.intel.factors``): for each context factor - the
head-to-head, the scenarios, the tactics, rest and congestion - the version of the code that computes it, the block that carries it, its
status as of the packet's moment (``DESCRIPTIVE`` unless a person validated THAT version citing an experiment) and the decision behind
it. A registry that cannot be read leaves every factor ``DESCRIPTIVE`` and says so (``factors.error``, ``missing``).
v7 (plan F4): the ``schedule`` block is read from each team's calendar in EVERY competition (``fbi.competitions.team_calendar``),
as it stood at the packet's moment, not only from the competitions PrediGol follows. Where a team's own list was read recently
and has no doubt in it (``schedule.calendar.<side>.complete``) its ``rest_days``, ``matches_last_7d/14d/30d`` and ``next_match``
are the team's real figures (``outside_last_14d`` says how many of the fortnight's matches were in a competition PrediGol does
not follow); where it was not, they are the same bounds as in v6 (rest at most, matches at least) and the side says why
(``never_fetched``, ``stale``, ``unconfirmed_match``). ``recent`` (the last three matches played) and ``upcoming`` (the next two
within the week) name the competition of each, whether PrediGol follows it and whether the team was at home - and carry no
score and no opponent. The flags say a side is at a disadvantage only when BOTH calendars are whole. A calendar that could not
be read is ``schedule: {"error": ...}`` and named in ``missing``.
v6 (plan F5): the ``forecast`` block - what PrediGol itself stated about the match by the packet's moment
(``models.match_forecasts``): per core market the probability of each outcome with the interval the model measured, whether it
was ``CALIBRATED`` (a champion calibrator exists) or ``UNCALIBRATED`` (the model's own number; ``basis`` says why) and which
outcome is the likely one. It is a probability, not a price: it carries no odds and no edge, and the review and the brief are told
that the likely outcome is not the best paid one. A match PrediGol made no forecast for (or had not yet by the moment) has no
block and no ``missing`` entry - the forecast is derived from ``models``, which names itself when it is absent; a forecast that
could not be read is ``{"error": ...}`` and named in ``missing``. Only sets with ``known_at`` at or before the moment are read, the
newest of each market, so a packet built for a past moment is the forecast a reader could really have had.
v5 (plan F3): the referee is a person (``fbi.people``). ``fixture.referee`` is his name, ``fixture.referee_id`` his id and
``fixture.referee_seen_at`` the moment of the provider's observation the answer comes from, all read AS OF the packet's moment
(``fbi.people.officials``): the newest thing the provider had said by then, and nothing when it had taken the referee off the
match. The dossier is ``dossier-v3``: his matches are counted under every spelling the provider used for him. A match the
identity has not seen yet, or whose newest observation it has not caught up with (the pass runs hourly), keeps the string the
provider wrote (``referee_id`` null, ``dossier.referee.identity == "text"``): never a person who is no longer the one named.
The players are persons too: in a national-team match ``dossier.national`` says, for the eleven, the club he plays for on the day
(``core.player_spells``), his form there and his record for the country (``core.player_national_caps``), all as of the moment.
v4 (plan F2): the ``phase`` block (``fbi.competitions.context``): the stage of the round and, for a leg of a tie, the tie
as it could be seen BEFORE the match - the earlier legs that had a result at the packet's moment, the aggregate of those and what
the first 90 minutes of this match do to it (never the winner, the aggregate or the way a tie was decided: those include this
very match). ``fixture.stage`` is read by the one classifier of round labels, not a regular expression of its own, and the
dossier is ``dossier-v2``. The ``standings`` block is the table of the MATCH'S OWN stage as it stood at the packet's moment
(``fbi.competitions.tables.match_tables``, the mapping the match page uses, cut at that moment): each side says which
``stage`` and ``group`` its row ranks and why that table was chosen (``selection``: ``fixture_stage``, ``phase_league_stage``
or ``previous_stage``). Before v4 each team got the newest row of any table of the season and the table whose name sorted last
won, so a championship-round match was described with the regular-season table; ``stakes`` are computed only from the match's own
stage (``remaining`` counts the matches the team has left in THAT stage) and are ``None`` for a knock-out round, which shows the
table of the stage before it as context only. A stage with no table of its own is ``missing: standings``, never another
stage's table.
v2 (13 Oct 2026): the ``dossier`` block (``fbi.intel.dossier``): teams in depth, coaches, key players, the
referee, the competitive context, how much the head-to-head is worth.
v3 (plan F0): the ``schedule`` block says what its numbers are (``schedule.calendar``): rest and congestion are read from
the competitions we follow, so the rest is an upper bound and the matches in 14 days a lower bound; the rest-difference
flags (``*_rest_disadvantage``), which are false whenever a side played a competition we do not follow, are no longer
emitted, only ``*_short_rest`` (defect 10). The ``absences`` block is the latest /injuries answer AS OF the packet's
moment (``fbi.ai.absences``): a player the newest answer no longer names has recovered and is not listed, and a row
refreshed after the moment does not hide what was known at it (defect 8)."""
CORE_KEYS: tuple[tuple[str, str, Decimal], ...] = (
    ("1X2", "Home", Decimal(0)), ("1X2", "Draw", Decimal(0)), ("1X2", "Away", Decimal(0)),
    ("OU", "Over", Decimal("2.5")), ("OU", "Under", Decimal("2.5")),
    ("BTTS", "Yes", Decimal(0)), ("BTTS", "No", Decimal(0)),
)
MODELS = ("dixon_coles", "poisson", "elo_ologit")
FORM_N = 6
PAST_N = 10
"""IA-529: the past matches read of each side: the form counts the first ``FORM_N`` and ``fbi.ai.as_ended`` the ones the dossier does
(``fbi.intel.dossier.N``)."""
STATS_N = 10
PRICE_LOOKBACK = timedelta(hours=36)
P = 3
"""Decimals kept for a probability in a packet: finer changes are noise to a review and would only make a
new packet (a new row) without a new context."""
OPENING_LOOKBACK = timedelta(days=7)

FIXTURE_SQL = """
SELECT f.id, f.provider_fixture_id, f.kickoff_at, f.round, f.status_short, f.status_group,
       (f.is_neutral OR c.neutral_venue OR COALESCE(k.neutral, false)) AS is_neutral,
       f.venue_name, COALESCE(v.city, f.venue_city) AS venue_city, v.country AS venue_country,
       f.home_team_id, f.away_team_id, th.name AS home_name, ta.name AS away_name,
       th.provider_team_id AS home_provider_id, ta.provider_team_id AS away_provider_id,
       th.country AS home_country, ta.country AS away_country,
       vh.city AS home_base_city, vh.country AS home_base_country, va.city AS away_base_city,
       va.country AS away_base_country,
       c.id AS competition_id, c.name AS competition, c.country AS competition_country, c.type AS competition_type,
       c.competition_type AS competition_kind, c.tier AS competition_tier, c.provider_league_id,
       cs.id AS season_id, cs.season
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.venues v ON v.id = f.venue_id
  LEFT JOIN core.venues vh ON vh.id = th.venue_id
  LEFT JOIN core.venues va ON va.id = ta.venue_id
  LEFT JOIN core.fixture_venue_class k ON k.fixture_id = f.id AND k.rule_version = %(rule)s
 WHERE f.id = %(fixture)s
"""

KICKOFF_CHANGES_SQL = """
SELECT observed_at, before_kickoff, after_kickoff FROM core.fixture_kickoff_changes
 WHERE fixture_id = %(fixture)s AND observed_at <= %(at)s ORDER BY observed_at
"""

STANDINGS_SQL = """
SELECT st.team_id, st.group_key, st.rank, st.points, st.played, st.goals_diff, st.form, st.description,
       st.snapshot_at, st.home_played, st.home_wins, st.home_draws, st.home_losses, st.away_played, st.away_wins,
       st.away_draws, st.away_losses, st.goals_for, st.goals_against, t.name AS team_name
  FROM core.standings st LEFT JOIN core.teams t ON t.id = st.team_id
 WHERE st.competition_season_id = %(season)s AND st.snapshot_at = %(snapshot)s AND st.group_key = ANY(%(keys)s)
"""
"""The rows of the tables ``fbi.competitions.tables.match_tables`` chose for the match, in the one snapshot it chose (taken by the
packet's moment). Never "each team's newest row": a season with a regular season and a championship round, or an Apertura and a
Clausura, has several tables with the same teams."""

TABLE_MOVES: Final = "table-moves-v1"
"""IA-354: the packet's ``table_moves`` block - for each side and each of its results in this match, its place in the table of the
match's own stage with the two sides on their new points and every other side on today's, read by the stakes themselves
(``fbi.ai.context.after_match``). A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``): no model is given it - not the pick
reviewer, whose view and whose hash are what they were without it; not the brief; not the agents, whose package names its blocks -
and it is no fact of the structured reading. The chronicle's story reads it for a sentence the code writes
(``fbi.api.services.story.move_facts``). The packet's version is what it was: a packet with no such block reads as before."""
TABLE_SECURED: Final = "table-secured-v1"
"""IA-376: the packet's ``table_secured`` block - for each side whose place in the competition's own next phase is proved one way or
the other, whether it can no longer finish outside it (``fbi.ai.context.next_phase_secured``: every match left counted, ties against
the claim). Present only when a side has secured it. A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``table_moves``:
no model is given it and it is no fact of the structured reading; the chronicle's story reads it for a sentence the code writes
(``fbi.api.services.story.secured_facts``). The packet's version is what it was: a packet with no such block reads as before."""
TABLE_ENOUGH: Final = "table-enough-v1"
"""IA-389: the packet's ``table_enough`` block - for each side playing its last match of the stage that has not already secured the
places of the competition's own next phase, the least result of this match that would put it through whatever the other matches give:
``draw`` (a win would too) or ``win`` (``fbi.ai.context.next_phase_with``: every match left counted, ties against the claim). Present only
when a side has one. A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``table_secured``: no model is given it and it is no
fact of the structured reading; the chronicle's story reads it for a sentence the code writes (``fbi.api.services.story.enough_facts``).
The packet's version is what it was: a packet with no such block reads as before."""
TABLE_GAMES: Final = "table-games-v1"
"""IA-515: the packet's ``table_games`` block - for each side, the matches it has played in the table of the match's own stage
(``played``), how many MORE than it each club its distances are measured to has played (``above``: the last club of the zone above;
``below``: the first of the zone below; ``leader``: the first of the table; ``second``: the second, for the first alone -
``fbi.ai.context.Stakes.games``, the very rows ``stakes`` took its distances from), which of those clubs is the other side of the match
(``rival``), its matches of the stage on a calendar known to be whole (``matches``) and whether the table counts three points a win
(``three``). A block ONLY CODE READS
(``fbi.ai.views.CODE_BLOCKS``), like ``table_enough``: no model is given it and it is no fact of the structured reading; the chronicle's
story reads it for what the code writes next to a distance («con un partido menos»), of two sides that have not played the same
matches and of the matches a side has left (``fbi.api.services.story.games_facts``, ``played_facts``, ``left_facts``). The packet's
version is what it was: a packet with no such block reads as before."""
CALENDAR_NOTES: Final = "calendar-notes-v3"
"""IA-520: the packet's ``calendar_notes`` block - for each side, from the same calendar ``schedule`` is read from (every competition the
provider lists for the team, as known at the packet's moment): whether that calendar is whole (``whole``), the matches in a row it has
just played on the same side of the fixture list as this one - at home when it is the home side, away when it is the away side -
(``run``: ``home``, ``before`` and ``bounded``, False when every match of the calendar's window was on that side and the run may be
longer) and its next match within the week (``next``: the days after this one, the competition and its kind, whether it is at home,
the opponent, and ``other``: it is another competition than this match's). A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``),
like ``table_games``: no model is given it and it is no fact of the structured reading; the chronicle's story reads it for sentences
the code writes (``fbi.api.services.story.calendar_facts``). It describes the calendar and no experiment has shown it predicts
anything. The packet's version is what it was: a packet with no such block reads as before.

v2 (IA-521): ``next`` also carries the provider's label of the next match's round and the competition's provider id and season
(``round``, ``league``, ``season``: what its rules call the round, ``fbi.competitions.round_words``); and a side that comes to the
match ``ROTATION_REST`` days or fewer after its previous one, with a whole calendar, carries what its own line-ups of the last 180
days say of the starters it repeats after a short rest (``rotation``: ``fbi.ai.minutes_facts.rotation_pairs`` - how many times it
played four days or fewer after its previous match and how many with more rest, ``short`` and ``longer``, and the starters of the
previous match it repeated in all of each, ``kept_short`` and ``kept_longer``: whole numbers, so that a mean is rounded once, by who
tells it). What that history says is the story's to decide (``fbi.api.services.story.calendar_facts``).

v3 (IA-524): how far from its own ground the side plays, in a straight line (``trip``: ``km``, the two grounds, and ``neutral``;
``fbi.venues.trips``: only of a club whose home and of a match whose ground are known for sure) and, for a side that comes to the match
``ROTATION_REST`` days or fewer after its previous one, how far from it that one was (``came``: the same, its days and its
competition). Not in the packet's ``travel``, which a model reads: a distance is a fact of geography the code tells, and no
experiment has shown it predicts anything."""
TABLE_RECORD: Final = "table-record-v1"
"""IA-521 (the owner's second axis, 5.2: «rendimiento frente a equipos de características similares»): the packet's ``table_record`` block
- for each side, what it has done in this stage against the clubs that are TODAY in the third of the table its rival is in (``third``:
``top``, ``middle`` or ``bottom``; the ranks it goes from and to, ``first`` and ``last``; the rows of the table, ``teams``; whether the
side itself is in that third, ``own``): the matches played against them (``played``) and how they ended (``wins``, ``draws``,
``losses``), the rival's own match of this stage among them when they have already met. Thirds are whole ranks: the first
``teams // 3``, the last ``teams // 3`` and the ones between (``table_third``), in a table of ``RECORD_TEAMS`` rows or more.

Only from what squares: the table of the match's OWN stage with both sides in it, ranks that run from one to its size, three points
a win (``three_points_a_win``), the matches of that stage decided by the packet's moment (``fbi.competitions.season_tables.DECIDED``:
played to the end or decided off the pitch) - and a side whose stored results are not, win for win, the matches its row of the table
counts has no record (``record_against``): a result that is missing, or one of another stage, is never added up.

A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``table_games``: no model is given it and it is no fact of the
structured reading; the chronicle's story reads it for a sentence the code writes (``fbi.api.services.story.record_facts``). It
describes what a side has done and no experiment has shown it predicts anything. The packet's version is what it was: a packet with
no such block reads as before."""
RECORD_TEAMS: Final = 9
"""IA-521: the rows a table needs for its thirds to be told (three clubs each at least)."""
ROTATION_REST: Final = 4.0
"""IA-521: the rest, in days, at or under which a side's history of rotation is read (``fbi.ai.minutes_facts.SHORT_REST``)."""
MAX_ODD_ROWS: Final = 2
"""IA-354: the rows of a table whose points may differ from three a win and one a draw (a deduction) before the table is taken
for one that counts points another way - and never more than one row in four."""


log = structlog.get_logger(__name__)

_UNREVIEWED_TOLD: dict[tuple[int, int], str] = {}
"""IA-375: league season -> the Bogota day this process last wrote that its zones are not told (once a day per season, not per packet)."""


def _unreviewed(league_season: tuple[int, int], f: Mapping[str, Any], at: datetime) -> None:
    """IA-375: writes down, once a day per league season, that a table of a season nobody reviewed was read without its zones - the list
    of seasons to read against their rules (``ctx.REVIEWED_ZONES``)."""
    day = local_day(at).isoformat()
    if _UNREVIEWED_TOLD.get(league_season) == day:
        return
    _UNREVIEWED_TOLD[league_season] = day
    log.info("ai.packet.zones_unreviewed", league=league_season[0], season=league_season[1],
             competition=f.get("competition"), country=f.get("competition_country"))


_CHANGED_TOLD: dict[tuple[int, int, str, tuple[tuple[int, str], ...]], str] = {}
"""IA-379: (league, season, table, its words now) -> the Bogota day this process last wrote that the table's words are no longer the reviewed
ones (once a day per table and wording, not per packet)."""


def _words_changed(league_season: tuple[int, int], group: str, rows: Sequence[ctx.TableRow], f: Mapping[str, Any],
                   at: datetime) -> None:
    """IA-379: writes down, once a day per table and wording, that a reviewed season's table no longer carries the words its review read
    (``fbi.ai.reviewed_words``) and was read without its zones - with the words it carries now, for whoever reads it again."""
    words = ctx.words_of(rows)
    key = (league_season[0], league_season[1], group, words)
    day = local_day(at).isoformat()
    if _CHANGED_TOLD.get(key) == day:
        return
    _CHANGED_TOLD[key] = day
    log.info("ai.packet.zones_words_changed", league=league_season[0], season=league_season[1], table=group,
             competition=f.get("competition"), country=f.get("competition_country"),
             words=[f"{rank}: {description}" for rank, description in words])


def three_points_a_win(rows: Sequence[Mapping[str, Any]]) -> bool:
    """IA-354: whether a table counts three points a win and one a draw, by its own rows (home and away wins and draws against
    points). A row without those counts says nothing, and a table with none of them is not known to; a few odd rows are deductions
    (``MAX_ODD_ROWS``, one row in four at most): points halved at a split, a point for a shoot-out or two a win leave most rows odd."""
    odd = known = 0
    for r in rows:
        counts = [r.get(k) for k in ("home_wins", "home_draws", "away_wins", "away_draws", "points")]
        if any(c is None for c in counts):
            continue
        hw, hd, aw, ad, points = (int(c) for c in counts if c is not None)
        known += 1
        odd += points != 3 * (hw + aw) + hd + ad
    return known > 0 and odd <= min(MAX_ODD_ROWS, known // 4)


REMAINING_SQL = """
SELECT f.round FROM core.fixtures f
 WHERE f.competition_season_id = %(season)s AND (f.home_team_id = %(team)s OR f.away_team_id = %(team)s)
   AND ((f.kickoff_at >= %(kickoff)s AND f.status_group IN ('scheduled', 'live')) OR f.status_group = 'postponed')
"""
"""The rounds of the matches the team has left from this one on (this one included). What is still to play is what the TABLE's
stage still has: the Clausura matches already scheduled are not points the Apertura table can still give. IA-347: a postponed match
is still to be played, whatever its first date was - 65 matches of the sixty days to 11-dic-2026 stood postponed, each of them three
points the side could still gain and the count did not have (La Liga, the Eredivisie and League One read a match short)."""

RECORD_SQL = """
SELECT f.round, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
 WHERE f.competition_season_id = %(season)s AND f.kickoff_at < %(kickoff)s AND f.status_short = ANY(%(decided)s)
   AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
   AND (f.home_team_id = ANY(%(teams)s) OR f.away_team_id = ANY(%(teams)s))
"""
"""IA-521: the matches of the season the two sides have played and that count (``season_tables.DECIDED``), with the result stored by
the packet's moment - by their round, so that only those of the table's own stage are read (``record_against``)."""

STAGE_SQL = """
SELECT (cs.id = %(season)s) AS now, f.round, f.home_team_id, f.away_team_id, f.kickoff_at, f.status_group
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE f.status_group <> 'cancelled'
   AND (cs.id = %(season)s OR cs.id = (
        SELECT p.id FROM core.competition_seasons p JOIN core.competition_seasons mine ON mine.id = %(season)s
         WHERE p.competition_id = mine.competition_id AND p.season < mine.season ORDER BY p.season DESC LIMIT 1))
"""
"""Every match of the season and of the season before it, by its round: the calendar a stage has (IA-347, ``_stage_size`` against
``ctx.whole_calendar``) and who plays whom in it (IA-348, ``ctx.own_group``). A cancelled match is no part of a calendar."""

PAST_SQL = """
SELECT f.id, f.kickoff_at, f.home_team_id, f.away_team_id, r.reg_goals_home, r.reg_goals_away, r.goals_home, r.goals_away,
       c.name AS competition
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at < %(kickoff)s
   AND f.kickoff_at >= %(kickoff)s - interval '400 days'
   AND r.settled_at <= %(at)s AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
 ORDER BY f.kickoff_at DESC
 LIMIT %(limit)s
"""

ELO_RUN_SQL = """
WITH RECURSIVE runs AS (
    (SELECT elo_version, run_id, computed_at FROM features.elo_ratings ORDER BY elo_version DESC, run_id DESC LIMIT 1)
    UNION ALL
    SELECT nxt.elo_version, nxt.run_id, nxt.computed_at FROM runs, LATERAL (
        SELECT e.elo_version, e.run_id, e.computed_at FROM features.elo_ratings e
         WHERE (e.elo_version, e.run_id) < (runs.elo_version, runs.run_id)
         ORDER BY e.elo_version DESC, e.run_id DESC LIMIT 1) nxt
)
SELECT elo_version, run_id FROM runs WHERE computed_at <= %(at)s LIMIT 1
"""
"""Runs are whole recomputations (one computed_at each): walk them newest first on the primary key
instead of scanning half a million rows for the newest computed_at."""

ELO_SQL = """
SELECT DISTINCT ON (team_id) team_id, fixture_id, kickoff_at, rating_before, rating_after
  FROM features.elo_ratings
 WHERE elo_version = %(version)s AND run_id = %(run)s AND team_id = ANY(%(teams)s) AND kickoff_at <= %(kickoff)s
 ORDER BY team_id, kickoff_at DESC
"""

TEAM_STATS_SQL = """
WITH past AS (
    SELECT f.id, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side
      FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
     WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at < %(kickoff)s
       AND f.kickoff_at >= %(kickoff)s - interval '400 days' AND r.settled_at <= %(at)s
     ORDER BY f.kickoff_at DESC LIMIT %(limit)s
), stats AS (
    SELECT DISTINCT ON (s.fixture_id, s.team_side) s.fixture_id, s.team_side, s.shots, s.shots_on_target,
           s.expected_goals, s.possession_pct, s.corners
      FROM core.fixture_team_stats s JOIN past ON past.id = s.fixture_id
     WHERE s.fetched_at <= %(at)s
     ORDER BY s.fixture_id, s.team_side, (s.source = 'api-football') DESC, s.fetched_at DESC
)
SELECT count(DISTINCT p.id) FILTER (WHERE own.fixture_id IS NOT NULL) AS n,
       avg(own.shots) AS shots, avg(own.shots_on_target) AS sot, avg(own.expected_goals) AS xg,
       count(own.expected_goals) AS n_xg, avg(own.possession_pct) AS possession, avg(own.corners) AS corners,
       avg(opp.shots) AS shots_against, avg(opp.shots_on_target) AS sot_against, avg(opp.expected_goals) AS xg_against
  FROM past p
  LEFT JOIN stats own ON own.fixture_id = p.id AND own.team_side = p.side
  LEFT JOIN stats opp ON opp.fixture_id = p.id AND opp.team_side <> p.side
"""

SQUAD_STATS_SQL = """
WITH squad AS (
    SELECT DISTINCT s.provider_player_id FROM core.player_season_stats s
     WHERE s.provider_team_id = %(provider_team)s AND s.season = %(season)s AND s.provider_league_id = %(league)s
       AND s.observed_at <= %(at)s
    UNION
    SELECT m.provider_player_id FROM core.squad_members m WHERE m.team_id = %(team)s
), latest AS (
    SELECT DISTINCT ON (s.provider_player_id, s.provider_league_id)
           s.provider_player_id, s.provider_league_id, s.minutes, s.appearances, s.goals, s.assists, s.rating,
           s.position
      FROM core.player_season_stats s JOIN squad q ON q.provider_player_id = s.provider_player_id
     WHERE s.provider_team_id = %(provider_team)s AND s.season = %(season)s AND s.observed_at <= %(at)s
     ORDER BY s.provider_player_id, s.provider_league_id, s.observed_at DESC
)
SELECT l.provider_player_id, max(p.name) AS name, max(COALESCE(l.position, p.position)) AS position,
       sum(COALESCE(l.minutes, 0))::int AS minutes, sum(COALESCE(l.appearances, 0))::int AS appearances,
       sum(COALESCE(l.goals, 0))::int AS goals, sum(COALESCE(l.assists, 0))::int AS assists,
       avg(l.rating) AS rating
  FROM latest l LEFT JOIN core.players p ON p.provider_player_id = l.provider_player_id
 GROUP BY l.provider_player_id
"""


def spoken_of(content: Mapping[str, Any]) -> dict[str, dict[int, str | None]]:
    """The men the packet has something to say of before the official line-ups are in, by side and by their number: the ones who weighed
    most in the last matches of the side and the ones who are out or in doubt."""
    out: dict[str, dict[int, str | None]] = {}
    for side in ("home", "away"):
        weighed = ((content.get("dossier") or {}).get("players") or {}).get(side) or []
        absent = ((content.get("absences") or {}).get(side) or {}).get("players") or []
        out[side] = {int(n): p.get("name") for p, n in (*((p, p.get("id")) for p in weighed), *((p, p.get("player_id")) for p in absent)) if n}
    return out


def squad_of(rows: Iterable[Mapping[str, Any]]) -> list[ctx.PlayerSeason]:
    """The players of a side with their season (``SQUAD_STATS_SQL``), for ``ctx.importance``: who is a usual starter and who keeps its goal."""
    return [ctx.PlayerSeason(int(r["provider_player_id"]), r["name"], r["position"], int(r["minutes"] or 0), int(r["appearances"] or 0), int(r["goals"] or 0),
                             int(r["assists"] or 0), None if r["rating"] is None else float(r["rating"])) for r in rows]


LINEUPS_SQL = """
SELECT l.team_side, l.formation, l.coach_name, l.fetched_at, l.payload_hash,
       array_agg(lp.provider_player_id ORDER BY lp.provider_player_id) FILTER (WHERE lp.is_starter) AS starters,
       jsonb_object_agg(lp.provider_player_id, lp.player_name) FILTER (WHERE lp.provider_player_id > 0) AS listed
  FROM core.fixture_lineups l
  LEFT JOIN core.fixture_lineup_players lp ON lp.fixture_id = l.fixture_id AND lp.team_side = l.team_side
       AND lp.source = l.source
 WHERE l.fixture_id = %(fixture)s AND l.fetched_at <= %(at)s
 GROUP BY l.team_side, l.formation, l.coach_name, l.fetched_at, l.payload_hash
"""

CONSENSUS_SQL = """
SELECT DISTINCT ON (m.market_key, m.selection, m.line)
       m.market_key, m.selection, m.line, m.p_fair, m.best_odds, b.name AS bookmaker, m.n_bookmakers, m.overround,
       m.dispersion, m.as_of
  FROM market.market_consensus m LEFT JOIN market.bookmakers b ON b.id = m.best_bookmaker_id
 WHERE m.fixture_id = %(fixture)s AND m.devig_method = 'shin' AND m.as_of <= %(at)s AND m.as_of >= %(since)s
 ORDER BY m.market_key, m.selection, m.line, m.as_of DESC
"""

OPENING_SQL = """
SELECT DISTINCT ON (m.market_key, m.selection, m.line) m.market_key, m.selection, m.line, m.p_fair, m.as_of
  FROM market.market_consensus m
 WHERE m.fixture_id = %(fixture)s AND m.devig_method = 'shin' AND m.as_of <= %(at)s AND m.as_of >= %(since)s
 ORDER BY m.market_key, m.selection, m.line, m.as_of
"""

PREDICTIONS_SQL = """
WITH newest AS (
    SELECT DISTINCT ON (r.name) r.name AS model, p.model_version_id, p.data_cutoff_ts
      FROM models.predictions p JOIN models.model_versions v ON v.id = p.model_version_id
      JOIN models.model_registry r ON r.id = v.model_id
     WHERE p.fixture_id = %(fixture)s AND p.backtest_session_id IS NULL AND p.data_cutoff_ts <= %(at)s
       AND r.name = ANY(%(models)s)
     ORDER BY r.name, p.data_cutoff_ts DESC, p.model_version_id DESC
)
SELECT n.model, p.model_version_id, p.data_cutoff_ts, p.market_key, p.selection, p.line, p.p_calibrated, p.p_lo,
       p.p_hi, p.p_push
  FROM models.predictions p JOIN newest n ON n.model_version_id = p.model_version_id
       AND n.data_cutoff_ts = p.data_cutoff_ts
 WHERE p.fixture_id = %(fixture)s AND p.backtest_session_id IS NULL
"""

FORECAST_VERSION = "forecast-v1"
"""``fbi.forecasting.match_forecast.VERSION`` (a test holds the two equal: this module does not import the worker's)."""
FORECAST_ORDER = {"1X2": 0, "OU": 1, "BTTS": 2}

FORECAST_SQL = """
WITH last AS (
    SELECT market_key, line, max(known_at) AS k
      FROM models.match_forecasts
     WHERE fixture_id = %(fixture)s AND version = %(version)s AND known_at <= %(at)s
     GROUP BY 1, 2
)
SELECT x.market_key, x.line, x.model_name, x.calibration, x.basis, x.known_at, x.data_cutoff_ts, x.selection,
       x.p, x.p_lo, x.p_hi
  FROM models.match_forecasts x JOIN last l ON l.market_key = x.market_key AND l.line = x.line AND l.k = x.known_at
 WHERE x.fixture_id = %(fixture)s AND x.version = %(version)s
 ORDER BY x.market_key, x.line, x.id
"""

QUALITY_SQL = """
SELECT (SELECT jsonb_build_object('class', s.class, 'score', s.score, 'computed_at', s.computed_at)
          FROM analytics.competition_data_scores s
         WHERE s.competition_season_id = %(season)s AND s.computed_at <= %(at)s
         ORDER BY s.computed_at DESC LIMIT 1) AS competition_score,
       (SELECT jsonb_build_object('state', v.state, 'validated_at', v.validated_at)
          FROM analytics.fixture_validation v WHERE v.fixture_id = %(fixture)s) AS fixture_validation
"""

EVIDENCE_SQL = """
SELECT e.id, e.kind, e.claim, e.team_id, e.provider_player_id, e.status, e.status_reason, e.origin, e.source_tier, e.source_name,
       e.source_url, e.published_at, e.retrieved_at, e.confidence, e.relevance, e.attributes
  FROM ai.evidence e
 WHERE (e.fixture_id = %(fixture)s OR (e.fixture_id IS NULL AND e.team_id = ANY(%(teams)s)))
   AND e.retrieved_at <= %(at)s AND e.status <> 'OUTDATED'
   AND (e.subject_type IS NULL OR (%(typed)s AND COALESCE(e.published_at, e.retrieved_at) > %(at)s - %(stale)s))
   AND NOT (e.attributes ? 'news_type')
 ORDER BY e.relevance DESC, e.retrieved_at DESC, e.id
 LIMIT 40
"""
"""A claim typed by research v2 (``subject_type`` not NULL) is shown only when the builder was told to (``PacketBuilder.typed_evidence``: research v2 is
``on``, ``fbi.ai.gates.typed_visible``) and only while it is not older than ``STALE_AFTER`` - by its own date, the page's, or the day it was read.
What v1 wrote and the provider's reports have no ``subject_type``: they are read exactly as before.

IA-555: what the reader of the news wrote (``attributes.news_type``, ``fbi.ai.news_reader``) is NOT part of the packet. The brief, the
reviews, the agents and the chronicle read the packet, and none of them has been measured with a coach's statement or a signing among
its forty items - where each one would take the place of an absence. The match's Noticias tab reads them from the table; a chronicle
will when its sample is approved (the fifth axis, Muestra 4) and a pick when it is measured that they tell it something (the seventh)."""

NEWS_CERTAINTY: Final = news_certainty.BLOCK
"""IA-554 (the owner's fifth axis, step 3): the packet's block that says how sure a reader is told each piece of news is - by the id
of the item, its status by the measured record of its source (``fbi.ai.evidence``), only where that is not the status the rules before
IA-554 give. The ``evidence`` block keeps THAT one (``fbi.ai.news_certainty.before``): it is what the brief, the reviews and the agents have
always read, and what a pick should read of the record is the owner's seventh axis, measured. Only code reads this block
(``fbi.ai.views.CODE_BLOCKS``): the chronicle's news and the story a reader is shown, through ``fbi.ai.news_certainty``."""

OTHER_SIDE: Final = "IA-360"
"""IA-360 (the v4 LAB of IA-355, 13-dic-2026): «Maxime Estève y Castello Lukeba aparecen como bajas de RB Leipzig W», in the readers'
chronicle of Stuttgart W - RB Leipzig W, from a bundesliga.com article on the MEN's RB Leipzig that research had joined to the women's side.
In 60 days of the tracked women's competitions, 13 claims joined to a women's side named a player of the squad of the club's men's side
(the team of the same name without « W», in the same country) and none of hers: all 13 were about the men (Hoffenheim, RB Leipzig,
Werder Bremen, Toulouse). Such a claim is left out of the packet - and so of every reader of it: the reading, the chronicles, the review.
A surname both squads have (Lauren James and Reece James, Irene Paredes and Pau Cubarsí Paredes) with a player of the women's squad named
keeps the claim: 22 of them in those days, all about the women. A side whose club has no men's team here, or no squad, is read as before."""
MENS_SIDE: Final[dict[int, str]] = {1674: "Lyon"}
"""IA-510: the men's side of a club whose women's side is called otherwise, by the provider's id of the women's: OL Lyonnes, of Lyon."""
OTHER_SIDE_SQL = """
SELECT t.id AS team,
       ARRAY(SELECT sm.player_name FROM core.squad_members sm WHERE sm.team_id = t.id) AS own,
       ARRAY(SELECT sm.player_name FROM core.squad_members sm WHERE sm.team_id = m.id) AS theirs
  FROM core.teams t
  JOIN core.teams m ON m.name = coalesce(%(mens)s::jsonb ->> t.provider_team_id::text, regexp_replace(t.name, ' W$', ''))
                    AND m.id <> t.id AND m.country IS NOT DISTINCT FROM t.country
 WHERE t.id = ANY(%(teams)s) AND t.name ~ ' W$'
"""


def _folded(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def surnames(names: Sequence[Any]) -> frozenset[str]:
    """IA-360: the last word of each name of a squad (folded, at least four letters): «C. Lukeba» -> «lukeba»."""
    out = set()
    for name in names:
        words = re.findall(r"[^\W\d_]+", _folded(str(name or "")))
        if words and len(words[-1]) >= 4:
            out.add(words[-1])
    return frozenset(out)


def of_the_other_side(claim: str, own: frozenset[str], theirs: frozenset[str]) -> bool:
    """IA-360: a claim joined to a women's side that names a player of the club's men's squad and none of hers."""
    text = _folded(claim)

    def named(names: frozenset[str]) -> bool:
        return any(re.search(rf"(?<![^\W_]){re.escape(n)}(?![^\W_])", text) for n in names)

    return named(theirs - own) and not named(own)



@dataclass
class Packet:
    fixture_id: int
    as_of: datetime
    content: dict[str, Any]
    sources: list[dict[str, Any]] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)
    version: str = PACKET_VERSION

    @property
    def hash(self) -> str:
        return content_hash({"v": self.version, "content": self.content, "missing": sorted(self.missing)})

    @property
    def approx_tokens(self) -> int:
        return approx_tokens(canonical(self.content))


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=_default, ensure_ascii=False)


def _default(o: Any) -> Any:
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, Decimal):
        return str(o)
    return str(o)


def table_third(rank: int, teams: int) -> tuple[str, int, int] | None:
    """IA-521: the third of a table of ``teams`` rows a rank is in, with the ranks it goes from and to - the first ``teams // 3`` rows
    (``top``), the last ``teams // 3`` (``bottom``) and the ones between (``middle``); None in a table of fewer than ``RECORD_TEAMS``
    rows or for a rank that is not one of it. Pure."""
    if teams < RECORD_TEAMS or not 1 <= rank <= teams:
        return None
    size = teams // 3
    if rank <= size:
        return "top", 1, size
    if rank > teams - size:
        return "bottom", teams - size + 1, teams
    return "middle", size + 1, teams - size


def record_against(team: int, rival: int, ranks: Mapping[int, int], results: Sequence[tuple[int, int, int, int]],
                   row: Mapping[str, Any]) -> dict[str, Any] | None:
    """IA-521: what ``team`` has done against the clubs of the third of the table ``rival`` is in (``TABLE_RECORD``), or None.
    ``ranks`` is the table (club: rank), ``results`` the decided matches of the table's stage the team played (home, away, goals of
    each), ``row`` its row of the table. None when the ranks do not run from one to the table's size, when a side is not in it, when
    the results are not win for win the matches the row counts, or when it has played none of those clubs. Pure."""
    teams = len(ranks)
    if sorted(ranks.values()) != list(range(1, teams + 1)) or team not in ranks or rival not in ranks or team == rival:
        return None
    third = table_third(ranks[rival], teams)
    counts = [row.get(k) for k in ("home_wins", "away_wins", "home_draws", "away_draws", "home_losses", "away_losses")]
    if third is None or any(c is None for c in counts):
        return None
    name, first, last = third
    played = [(a if h == team else h, (gh, ga) if h == team else (ga, gh)) for h, a, gh, ga in results if team in (h, a) and h != a]

    def tally(scores: Sequence[tuple[int, int]]) -> tuple[int, int, int]:
        return sum(1 for f, g in scores if f > g), sum(1 for f, g in scores if f == g), sum(1 for f, g in scores if f < g)

    hw, aw, hd, ad, hl, al = (int(c) for c in counts if c is not None)
    if tally([score for _, score in played]) != (hw + aw, hd + ad, hl + al):
        return None  # the results stored are not the matches the table counts: nothing is added up
    wins, draws, losses = tally([score for other, score in played if first <= ranks.get(other, 0) <= last])
    if not wins + draws + losses:
        return None
    return {"third": name, "first": first, "last": last, "teams": teams, "own": first <= ranks[team] <= last,
            "played": wins + draws + losses, "wins": wins, "draws": draws, "losses": losses}


def _stage_size(matches: list[dict[str, Any]]) -> tuple[int | None, int]:
    """IA-347: the rounds a stage's matches hold - the highest match day their labels number - and how many sides play them."""
    days = [d for d in (match_day_of(x["round"]) for x in matches) if d is not None]
    return (max(days) if days else None), len({int(t) for x in matches for t in (x["home_team_id"], x["away_team_id"])})


def _stage_matches(matches: list[dict[str, Any]], at: datetime) -> tuple[dict[int, int], dict[int, int]]:
    """IA-376: each side's matches of a stage on the calendar and, of those, the ones not played by ``at`` - a match is played when it
    kicked off by ``at`` and is finished; a postponed, a scheduled or a live one is still to play."""
    total: dict[int, int] = {}
    unplayed: dict[int, int] = {}
    for x in matches:
        later = x.get("status_group") != "finished" or x.get("kickoff_at") is None or x["kickoff_at"] > at
        for t in (int(x["home_team_id"]), int(x["away_team_id"])):
            total[t] = total.get(t, 0) + 1
            if later:
                unplayed[t] = unplayed.get(t, 0) + 1
    return total, unplayed


def content_hash(value: Any) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _f(x: Any, places: int = 4) -> float | None:
    return None if x is None else round(float(x), places)


def _ts(x: datetime | None) -> str | None:
    return None if x is None else x.isoformat()


def _calendar_entry(m: tc.Match, kickoff: datetime, *, ahead: bool) -> dict[str, Any]:
    """One match of a team's calendar as the packet says it: when, in which competition, whether PrediGol follows it and whether
    the team was at home. No score and no opponent: the packet's ``form`` block has the results of the competitions it follows,
    and what a calendar adds is how crowded the days around the match are."""
    days = ((m.kickoff_at - kickoff) if ahead else (kickoff - m.kickoff_at)).total_seconds() / 86400
    return {"provider_fixture_id": m.provider_fixture_id, "kickoff_at": _ts(m.kickoff_at),
            "days_after" if ahead else "days_before": round(days, 1), "competition": m.competition,
            "type": m.competition_type, "followed": m.followed, "home": m.home}


def _calendar_notes(played: Sequence[tc.Match], nxt: tc.Match | None, kickoff: datetime, *, at_home: bool, whole: bool,
                    league: Any, competition: Any) -> dict[str, Any]:
    """One side of ``CALENDAR_NOTES``: ``played`` - its matches played before this one, newest first -, ``nxt`` - its next match within
    the week, or None. ``run.before``: how many of the last ones in a row it played on the side it plays this one (``at_home``);
    ``bounded``: the run ends on a match on the other side, so it is no longer than that. ``next.other``: by the provider's id of the
    competition when both are known, else by its name. Pure."""
    before = 0
    for m in played:
        if m.home != at_home:
            break
        before += 1
    ahead = None
    if nxt is not None:
        other = nxt.league_id != league if nxt.league_id is not None and league is not None else nxt.competition != competition
        ahead = {"days": round((nxt.kickoff_at - kickoff).total_seconds() / 86400, 1), "competition": nxt.competition,
                 "type": nxt.competition_type, "home": nxt.home, "opponent": nxt.opponent, "other": bool(other),
                 "round": nxt.round, "league": nxt.league_id, "season": nxt.season}
    return {"whole": whole, "run": {"home": at_home, "before": before, "bounded": before < len(played)}, "next": ahead}


def _rows(conn: psycopg.Connection[Any], sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def _row(conn: psycopg.Connection[Any], sql: str, params: dict[str, Any]) -> dict[str, Any] | None:
    rows = _rows(conn, sql, params)
    return rows[0] if rows else None


class PacketBuilder:
    """Builds packets for many fixtures with the per-run lookups (the Elo run) done once."""

    def __init__(self, conn: psycopg.Connection[Any], *, typed_evidence: bool = False, proofs: match_stakes_store.Budget | None = None) -> None:
        self.conn = conn
        self.typed_evidence = typed_evidence
        """Whether the claims of research v2 are part of the packet's ``evidence`` block (research v2 ``on``; shadow shows none)."""
        self.proofs = proofs
        """IA-639: what the builder may spend reading again the proofs of a season that moved since the engine did (the cycle's); None: nothing."""
        self._elo_run: dict[datetime, tuple[str, int] | None] = {}
        self._grounds: dict[int, trips.Ground] | None = None
        """IA-524: every stadium with coordinates, read once a run (``_trip``)."""
        self._list_fails: dict[tuple[int, date], frozenset[absence_word.Kind]] = {}
        """IA-647: what the provider's list of absences fails in, by season of a competition and day (``absence_word.record``)."""

    def _elo_version(self, at: datetime) -> tuple[str, int] | None:
        key = at.replace(minute=0, second=0, microsecond=0)
        if key not in self._elo_run:
            row = _row(self.conn, ELO_RUN_SQL, {"at": at})
            self._elo_run[key] = None if row is None else (str(row["elo_version"]), int(row["run_id"]))
        return self._elo_run[key]

    def _referee(self, fixture_id: int, at: datetime) -> tuple[str | None, int | None, datetime | None]:
        """(name, id, the provider's observation it comes from) of the referee AS OF ``at`` (``fbi.people.officials``): the person
        when the identity has the answer, the string the provider wrote when it has not caught up yet, nobody when the provider
        had not said or had taken him off - never a guess."""
        ref = referee_as_of(self.conn, fixture_id, at)
        return ref.name, ref.referee_id, ref.seen_at

    # ── the blocks ──────────────────────────────────────────────────────────
    def build(self, fixture_id: int, *, at: datetime, extra_keys: list[tuple[str, str, Decimal]] | None = None
              ) -> Packet | None:
        conn = self.conn
        rule = rule_in_force(conn)
        f = _row(conn, FIXTURE_SQL, {"fixture": fixture_id, "rule": rule})
        if f is None:
            return None
        kickoff: datetime = f["kickoff_at"]
        home, away = int(f["home_team_id"]), int(f["away_team_id"])
        sources: list[dict[str, Any]] = [{"block": "fixture", "table": "core.fixtures", "note": "current values"}]
        missing: list[str] = []
        content: dict[str, Any] = {}
        stands, factors_error = self._factors(at, missing)

        referee_name, referee_id, referee_seen = self._referee(fixture_id, at)
        changes = _rows(conn, KICKOFF_CHANGES_SQL, {"fixture": fixture_id, "at": at})
        content["fixture"] = {
            "id": fixture_id, "provider_fixture_id": f["provider_fixture_id"], "kickoff_at": _ts(kickoff),
            "competition": f["competition"], "competition_country": f["competition_country"],
            "competition_type": f["competition_type"], "competition_tier": f["competition_tier"],
            "season": f["season"], "round": f["round"], "stage": phase_context.coarse_stage(f["round"]),
            "venue": f["venue_name"], "venue_city": f["venue_city"], "venue_country": f["venue_country"],
            "neutral": bool(f["is_neutral"]), "status": f["status_short"],
            "referee": referee_name, "referee_id": referee_id, "referee_seen_at": _ts(referee_seen),
            "home": {"id": home, "name": f["home_name"], "country": f["home_country"]},
            "away": {"id": away, "name": f["away_name"], "country": f["away_country"]},
            "kickoff_changes": [{"observed_at": _ts(c["observed_at"]), "before": _ts(c["before_kickoff"]),
                                 "after": _ts(c["after_kickoff"])} for c in changes],
        }
        if changes:
            sources.append({"block": "fixture.kickoff_changes", "table": "core.fixture_kickoff_changes",
                            "as_of": _ts(changes[-1]["observed_at"])})

        content["phase"], tie = self._phase(fixture_id, at, sources, missing)
        (content["standings"], content["stakes"], table_effect, moves, certain, enough, games,
         record, lately) = self._standings(f, at, sources, missing)
        if moves is not None:  # IA-354: what each result of this match alone would make of each side's place in the table
            content["table_moves"] = moves
            sources.append({"block": "table_moves", "derived_from": ["standings"], "as_of": _ts(at), "version": TABLE_MOVES})
        if certain is not None:  # IA-376: a side that can no longer finish outside the places of the competition's next phase
            content["table_secured"] = certain
            sources.append({"block": "table_secured", "derived_from": ["standings"], "as_of": _ts(at), "version": TABLE_SECURED})
        if enough is not None:  # IA-389: the least result of its last match that puts a side through, whatever the others give
            content["table_enough"] = enough
            sources.append({"block": "table_enough", "derived_from": ["standings"], "as_of": _ts(at), "version": TABLE_ENOUGH})
        if games is not None:  # IA-515: the matches played by each side and by the clubs its distances are measured to
            content["table_games"] = games
            sources.append({"block": "table_games", "derived_from": ["standings"], "as_of": _ts(at), "version": TABLE_GAMES})
        if record is not None:  # IA-521: what each side has done against the clubs of the third of the table its rival is in
            content["table_record"] = record
            sources.append({"block": "table_record", "derived_from": ["standings"], "table": "core.fixture_results", "as_of": _ts(at),
                            "version": TABLE_RECORD})
        if lately is not None:  # IA-534: where the rivals of each side's last matches are in the table, and the figure it stands alone in
            content["table_form"] = lately
            sources.append({"block": "table_form", "derived_from": ["standings"], "table": "core.fixture_results", "as_of": _ts(at),
                            "version": table_form.VERSION})
        proved = self._match_stakes(f, fixture_id, at)
        if proved is not None:  # IA-517: what each result of the match decides for each side, proved by the scenarios engine
            content["match_stakes"] = proved
            sources.append({"block": "match_stakes", "table": "intel.scenario_readings", "as_of": proved["computed_at"],
                            "reading": proved["reading"], "version": match_stakes.VERSION})
        block = scenarios.scenarios_block(table_effect, scenarios.tie_reading(tie), status=stands[factors.SCENARIOS].status)
        if block is not None:
            content["scenarios"] = block
            sources.append({"block": "scenarios", "derived_from": ["standings", "phase"], "as_of": _ts(at),
                            "version": scenarios.VERSION})
        content["form"], past = {}, {}
        for side, team in (("home", home), ("away", away)):
            past[side] = _rows(conn, PAST_SQL, {"team": team, "kickoff": kickoff, "at": at, "limit": PAST_N})
            content["form"][side] = ctx.form(team, [ctx.PastMatch(r["kickoff_at"], r["home_team_id"], r["away_team_id"],
                                                                   int(r["reg_goals_home"]), int(r["reg_goals_away"]))
                                                     for r in past[side][:FORM_N]])
        if not content["form"]["home"].get("n") and not content["form"]["away"].get("n"):
            missing.append("form")
        else:
            sources.append({"block": "form", "table": "core.fixture_results", "as_of": _ts(at)})
        content["schedule"], notes = self._schedule(f, at, sources, missing)
        if notes is not None:  # IA-520: each side's run at home or away and its next match, for sentences the code writes
            content["calendar_notes"] = notes
            sources.append({"block": "calendar_notes", "derived_from": ["schedule"], "as_of": _ts(at), "version": CALENDAR_NOTES})

        h2h = head_to_head(conn, home_team_id=home, away_team_id=away, kickoff=kickoff, at=at,
                           competition_id=int(f["competition_id"]), competition_kind=f["competition_kind"],
                           provider_league_id=f["provider_league_id"], neutral=bool(f["is_neutral"]), rule=rule)
        content["h2h"] = h2h.as_packet(status=stands[factors.H2H].status)
        if not h2h.n:
            missing.append("h2h")
        else:
            sources.append({"block": "h2h", "tables": ["core.fixtures", "core.fixture_results", "core.fixture_lineups"],
                            "as_of": _ts(at), "version": h2h.version})

        content["elo"] = self._elo(f, at, sources, missing)
        from fbi.intel.dossier import VERSION as DOSSIER_VERSION
        from fbi.intel.dossier import build_dossier, finite

        try:  # in a savepoint: a dossier that cannot be read never costs the rest of the packet
            with conn.transaction():
                content["dossier"] = finite(build_dossier(
                    conn, f, at=at, elo=self._elo_version(at), referee=referee_name, referee_id=referee_id,
                    h2h=h2h, tactics_status=stands[factors.TACTICS].status))
            sources.append({"block": "dossier", "tables": ["core.fixture_team_stats", "core.fixture_events",
                                                           "core.fixture_lineups", "core.fixture_lineup_players",
                                                           "core.fixture_results", "core.fixture_player_stats",
                                                           "core.fixture_facts", "core.fixture_officials",
                                                           "core.referee_aliases", "core.player_spells",
                                                           "core.player_national_caps", "features.elo_ratings"],
                            "as_of": _ts(at), "version": DOSSIER_VERSION})
        except psycopg.Error as exc:
            content["dossier"] = {"version": DOSSIER_VERSION, "error": type(exc).__name__}
            missing.append("dossier")
        ended = as_ended.block({"home": home, "away": away}, {side: as_ended.played(rows) for side, rows in past.items()}, form_n=FORM_N,
                               dossier=content["dossier"])
        if ended is not None:  # IA-529: the figures a reader is told of a side whose matches went to extra time
            content["as_ended"] = ended
            sources.append({"block": "as_ended", "table": "core.fixture_results", "as_of": _ts(at), "version": as_ended.VERSION})
        try:  # IA-538: what is usual in the match's own competition, for the paragraph of the markets to watch. In a savepoint
            with conn.transaction():
                content["market_form"] = market_form.block(conn, competition_id=int(f["competition_id"]), kickoff=kickoff, at=at)
            sources.append({"block": "market_form", "table": "core.fixture_results", "as_of": _ts(at), "version": market_form.VERSION})
        except psycopg.Error as exc:  # what cannot be read is not told: the paragraph waits for the next packet
            log.warning("packet.market_form_failed", fixture_id=fixture_id, error=type(exc).__name__)
        try:  # IA-590: and the corners, the cards, the shots and the goals of the first half of the two sides, against their competition's line
            with conn.transaction():
                content["count_form"] = count_form.block(conn, competition_id=int(f["competition_id"]), home_id=home, away_id=away, kickoff=kickoff,
                                                         at=at)
            sources.append({"block": "count_form", "table": "core.fixture_team_stats", "as_of": _ts(at), "version": count_form.VERSION})
        except psycopg.Error as exc:
            log.warning("packet.count_form_failed", fixture_id=fixture_id, error=type(exc).__name__)
        content["stats"] = {}
        for side, team in (("home", home), ("away", away)):
            s = _row(conn, TEAM_STATS_SQL, {"team": team, "kickoff": kickoff, "at": at, "limit": STATS_N}) or {}
            content["stats"][side] = {k: _f(v, 2) for k, v in s.items() if k not in ("n", "n_xg")} | \
                {"n": int(s.get("n") or 0), "n_xg": int(s.get("n_xg") or 0)}
        if not any(content["stats"][s]["n"] for s in ("home", "away")):
            missing.append("stats")
        else:
            sources.append({"block": "stats", "table": "core.fixture_team_stats", "as_of": _ts(at)})

        content["absences"] = self._absences(f, at, sources, missing)
        try:  # IA-587: why the ones the provider only calls «Inactive» are out, as the press already read for this match tells it. In a savepoint
            with conn.transaction():
                causes = absence_cause.block(conn, fixture_id, content["absences"], at=at)
            if causes is not None:
                content["absence_causes"] = causes
                sources.append({"block": "absence_causes", "table": "ai.evidence", "as_of": _ts(at), "version": absence_cause.VERSION})
        except psycopg.Error as exc:  # what cannot be read is not told
            log.warning("packet.absence_causes_failed", fixture_id=fixture_id, error=type(exc).__name__)
        content["lineups"] = self._lineups(fixture_id, at, sources, missing, spoken_of(content))
        content["travel"] = ctx.travel(f["venue_city"], f["venue_country"], f["away_base_city"],
                                       f["away_base_country"], neutral=bool(f["is_neutral"]))
        content["market"] = self._market(fixture_id, at, extra_keys or [], sources, missing, kickoff=kickoff)
        content["models"] = self._models(fixture_id, at, content["market"], extra_keys or [], sources, missing)
        forecast = self._forecast(fixture_id, at, sources, missing)
        if forecast is not None:
            content["forecast"] = forecast
        quality = self._quality(f, at, content, sources)
        content["quality"] = quality
        certainty: dict[str, str] = {}
        content["evidence"] = self._evidence(fixture_id, home, away, at, sources, certainty)
        if certainty:  # IA-554: only code reads it (``NEWS_CERTAINTY``)
            content[NEWS_CERTAINTY] = certainty
            sources.append({"block": NEWS_CERTAINTY, "table": "ai.evidence", "derived_from": ["evidence"]})
        content["factors"] = factors.block(stands, error=factors_error)
        sources.append({"block": "factors", "table": "intel.context_factors", "as_of": _ts(at), "version": factors.VERSION})
        return Packet(fixture_id, at, content, sources, sorted(set(missing)), quality)

    def _factors(self, at: datetime, missing: list[str]) -> tuple[dict[str, factors.Standing], str | None]:
        """The status of every context factor as of ``at`` (``fbi.intel.factors``). In a savepoint: a registry that cannot be read
        never costs the rest of the packet - every factor is then DESCRIPTIVE, the status they are born with, and the block says why."""
        try:
            with self.conn.transaction():
                return factors.standings(self.conn, at=at), None
        except psycopg.Error as exc:
            missing.append("factors")
            return factors.unread(), type(exc).__name__

    def _schedule(self, f: dict[str, Any], at: datetime, sources: list[dict[str, Any]], missing: list[str]
                  ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """Each side's rest, congestion and next matches from its calendar in EVERY competition as it stood at ``at`` (plan F4,
        ``fbi.competitions.team_calendar``): the matches of the competitions PrediGol follows and the rest of what the provider
        lists for the team. ``calendar`` says, side by side, whether the list is whole (read recently, nothing unconfirmed) and
        so whether the figures are the team's real ones or the bounds they were in packet-v6; the rest-gap flags are only claimed
        when both calendars are whole. In a savepoint: a calendar that cannot be read never costs the rest of the packet.
        IA-520: and, from the same calendars, the block only code reads (``CALENDAR_NOTES``) - None when they could not be read."""
        kickoff: datetime = f["kickoff_at"]
        try:
            with self.conn.transaction():
                cals = {side: tc.load(self.conn, team_id=int(f[f"{side}_team_id"]), at=at, kickoff=kickoff)
                        for side in ("home", "away")}
        except psycopg.Error as exc:
            missing.append("schedule")
            return {"error": type(exc).__name__}, None
        out: dict[str, Any] = {}
        notes: dict[str, Any] = {"version": CALENDAR_NOTES}
        states: dict[str, dict[str, Any]] = {}
        for side, cal in cals.items():
            state = cal.state(kickoff)
            states[side] = {"complete": state.complete, "reason": state.reason, "fetched_at": _ts(state.fetched_at),
                            "age_hours": state.age_hours}
            previous, nxt = cal.previous(kickoff), cal.next_after(kickoff)
            out[side] = {
                "previous_kickoff": None if previous is None else _ts(previous.kickoff_at),
                "rest_days": cal.rest_days(kickoff),
                "matches_last_7d": len(cal.played_within(kickoff, tc.WEEK)),
                "matches_last_14d": len(cal.played_within(kickoff, tc.FORTNIGHT)),
                "matches_last_30d": len(cal.played_within(kickoff, tc.MONTH)),
                "outside_last_14d": cal.outside_within(kickoff, tc.FORTNIGHT),
                "recent": [_calendar_entry(m, kickoff, ahead=False) for m in cal.recent(kickoff)],
                "next_match": None if nxt is None else _calendar_entry(nxt, kickoff, ahead=True),
                "upcoming": [_calendar_entry(m, kickoff, ahead=True) for m in cal.upcoming(kickoff)],
            }
            notes[side] = _calendar_notes(cal.played_before(kickoff), nxt, kickoff, at_home=side == "home", whole=state.complete,
                                          league=f.get("provider_league_id"), competition=f.get("competition"))
            rest = out[side]["rest_days"]
            if state.complete and rest is not None and rest <= ROTATION_REST:  # IA-521: what its line-ups say of a short rest
                rotation = self._rotation(int(f[f"{side}_team_id"]), kickoff, at)
                if rotation is not None:
                    notes[side]["rotation"] = rotation
                if previous is not None and (came := self._came(previous, at)) is not None:  # IA-524: how far away that match was
                    notes[side]["came"] = {**came, "days": rest, "competition": previous.competition}
        for side, trip in self._trips(int(f["id"]), at).items():  # IA-524: how far from its own ground each side plays
            notes[side]["trip"] = trip.as_dict()
        out["calendar"] = ctx.calendar_scope(states["home"], states["away"])
        rests = (out["home"]["rest_days"], out["away"]["rest_days"])
        out["flags"] = ctx.rest_flags(*rests) if out["calendar"]["complete"] else ctx.rest_flags_recorded(*rests)
        sources.append({"block": "schedule", "tables": list(tc.TABLES), "as_of": _ts(at), "version": tc.VERSION,
                        "fetched_at": {side: s["fetched_at"] for side, s in states.items()}})
        return out, notes

    def _trips(self, fixture_id: int, at: datetime) -> dict[str, trips.Trip]:
        """IA-524: how far from its own ground each side of a match plays (``fbi.venues.trips``), empty when nothing of it is known for sure.
        In a savepoint: what cannot be read is not told."""
        try:
            with self.conn.transaction():
                if self._grounds is None:
                    self._grounds = trips.grounds(self.conn)
                return trips.load(self.conn, fixture_id, at, self._grounds) if self._grounds else {}
        except psycopg.Error:
            return {}

    def _came(self, previous: tc.Match, at: datetime) -> dict[str, Any] | None:
        """IA-524: how far from its own ground a side played its previous match, or None when that match is not one of ours."""
        row = _row(self.conn, "SELECT id FROM core.fixtures WHERE provider_fixture_id = %(p)s", {"p": previous.provider_fixture_id})
        trip = None if row is None else self._trips(int(row["id"]), at).get("home" if previous.home else "away")
        return None if trip is None else trip.as_dict()

    def _rotation(self, team: int, kickoff: datetime, at: datetime) -> dict[str, Any] | None:
        """IA-521: what the side's own line-ups of the last 180 days say of the starters it repeats after a short rest
        (``fbi.ai.minutes_facts.rotation_pairs``), or None when it has no two matches in a row with a full line-up. In a savepoint:
        what cannot be read is not told."""
        try:
            with self.conn.transaction():
                games = minutes_facts.load(self.conn, team_id=team, at=at, kickoff=kickoff)
        except psycopg.Error:
            return None
        short, longer = minutes_facts.rotation_pairs(games, kickoff)
        if not short and not longer:
            return None
        return {"version": minutes_facts.VERSION, "short": len(short), "longer": len(longer), "kept_short": sum(short),
                "kept_longer": sum(longer)}

    def _phase(self, fixture_id: int, at: datetime, sources: list[dict[str, Any]], missing: list[str]
               ) -> tuple[dict[str, Any] | None, phase_context.TieAsOf | None]:
        """The stage of the round and, for a leg of a tie, the tie as seen before the match (``fbi.competitions.context``:
        the legs that had a result at ``at``, nothing that came out of the tie). In a savepoint: a phase that cannot be read
        never costs the rest of the packet. The tie comes back as well, for ``fbi.intel.scenarios``."""
        try:
            with self.conn.transaction():
                phase = phase_context.phase_as_of(self.conn, fixture_id, at=at)
        except psycopg.Error:
            missing.append("phase")
            return None, None
        if phase is None:  # the competition season was never built: said, not guessed
            missing.append("phase")
            return None, None
        sources.append({"block": "phase", "tables": list(phase_context.TABLES), "as_of": _ts(at),
                        "version": phase_context.VERSION})
        return phase.as_json(), phase.tie

    def _match_stakes(self, f: dict[str, Any], fixture_id: int, at: datetime) -> dict[str, Any] | None:
        """IA-517: the engine's proofs for this match (``fbi.ai.match_stakes_store``), or None. It never stops a packet: what cannot be read is
        not told."""
        try:
            with self.conn.transaction():
                return match_stakes_store.block(self.conn, fixture_id, int(f["home_team_id"]), int(f["away_team_id"]),
                                                league=f["provider_league_id"], season=f["season"],
                                                competition_season_id=int(f["season_id"]), at=at, budget=self.proofs)
        except (psycopg.Error, ValueError, KeyError, TypeError):
            return None

    def _standings(self, f: dict[str, Any], at: datetime, sources: list[dict[str, Any]], missing: list[str]
                   ) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None,
                              dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None,
                              dict[str, Any] | None]:
        """Each side's row in the table of the match's own stage, from the newest snapshot taken by ``at``
        (``fbi.competitions.tables``: the mapping the match page uses, cut at this moment). A match whose stage has no table
        says so: it is never described with another stage's table. What a position is worth (``stakes``) is computed only
        from the match's own stage; a knock-out round shows the table of the stage before it as context and no stakes. The
        third value is what the match alone does to that table (``fbi.intel.scenarios``): only for the match's own stage and
        only when both sides are in the same group. The fourth (IA-354): each side's place after each result of the match as the
        stakes would read it (``ctx.after_match``), under the same conditions and only in a table of three points a win. The fifth
        (IA-376): whether each side can no longer finish outside the places of the competition's own next phase
        (``ctx.next_phase_secured``) - only from the match's own stage, a calendar known to be whole and a table of three points a
        win. The sixth (IA-389): for a side playing its last match of the stage that has not secured them, the least result of this
        match that would put it there whatever the others give (``ctx.next_phase_with``), under the same conditions. The seventh
        (IA-515): the matches each side with stakes has played and those of the clubs its distances are measured to (``TABLE_GAMES``).
        The eighth (IA-521): what each side has done against the clubs of the third of the table its rival is in (``TABLE_RECORD``).
        The ninth (IA-534): where the rivals of each side's last matches are in the table today, and the figure in which it is alone
        at an end of it (``fbi.ai.table_form``)."""
        home, away = int(f["home_team_id"]), int(f["away_team_id"])
        try:
            with self.conn.transaction():
                found = match_tables(self.conn, int(f["season_id"]), f["round"], f["kickoff_at"], home, away,
                                     not_after=at)
        except psycopg.Error:
            found = None
        if found is None or not found.choice.keys:
            missing.append("standings")
            return None, None, None, None, None, None, None, None, None
        keys = sorted(set(found.choice.keys.values()))
        rows = standing_order.reorder(  # IA-495: the official order of level clubs where the provider's is known not to be it
            self.conn, _rows(self.conn, STANDINGS_SQL, {"season": f["season_id"], "snapshot": found.snapshot_at, "keys": keys}),
            cs_id=int(f["season_id"]), at=found.snapshot_at, league=f["provider_league_id"], season=f["season"])
        mine = {(int(r["team_id"]), str(r["group_key"])): r for r in rows}
        own = found.choice.reason == "fixture_stage"
        places_on = ctx.places_mode() != "off"  # IA-267: stakes-v6 rides the packet in shadow and on
        out: dict[str, Any] = {}
        stakes: dict[str, Any] = {}
        calendar = _rows(self.conn, STAGE_SQL, {"season": f["season_id"]}) if own else []
        groups: dict[str, list[ctx.TableRow]] = {}
        read: dict[str, dict[str, Any]] = {}
        secured: dict[str, bool] = {}
        enough: dict[str, str] = {}
        games: dict[str, Any] = {}
        for side, team in (("home", home), ("away", away)):
            group = found.choice.keys.get(team)
            r = None if group is None else mine.get((team, group))
            if group is None or r is None:
                continue
            filed = [ctx.TableRow(int(x["team_id"]), int(x["rank"]), int(x["points"] or 0), int(x["played"] or 0),
                                  x["description"]) for x in rows if x["group_key"] == group]
            stage = found.maps[group].stage
            of_stage = [x for x in calendar if stage_of(x["round"]) == stage]
            # IA-348: several groups filed under one name are read as the side's own group, by who plays whom in the stage - or not read
            table = ctx.own_group(filed, team, [(int(x["home_team_id"]), int(x["away_team_id"])) for x in of_stage if x["now"]])
            # IA-358: a zone the provider words that the competition does not have this season is not read
            league_season = (int(f["provider_league_id"] or 0), int(f["season"] or 0))
            if not ctx.zones_reviewed(league_season):  # IA-375: a season nobody read against its rules tells no zone, only positions
                table = ctx.without_zones(table, ctx.ZONE_KINDS)
                _unreviewed(league_season, f, at)
            elif not ctx.words_reviewed(league_season, group, filed):
                # IA-379: nor does a reviewed season whose provider words this table otherwise than its review read
                table = ctx.without_zones(table, ctx.ZONE_KINDS)
                _words_changed(league_season, group, filed, f, at)
            table = ctx.without_zones(table, ctx.WITHHELD_ZONES.get(league_season, frozenset()))
            # IA-362: a zone the provider words on more places than the regulations give keeps only its own places
            table = ctx.with_zone_places(table, ctx.ZONE_PLACES.get(league_season, {}))
            groups[side] = table
            st = None
            if own and table:
                left = [x["round"] for x in _rows(self.conn, REMAINING_SQL, {
                    "season": f["season_id"], "team": team, "kickoff": f["kickoff_at"]})]
                conf = confederation(f.get("competition_country"))
                members = {x.team_id for x in table}
                # IA-316: a reserve side of the table takes no promotion place; it goes to the next side that can go up
                ineligible = frozenset(int(x["team_id"]) for x in rows if x["group_key"] == group and int(x["team_id"]) in members
                                       and ctx.cannot_go_up(x.get("team_name"), league_season))
                whole = ctx.whole_calendar(*_stage_size([x for x in of_stage if x["now"]]),
                                           *_stage_size([x for x in of_stage if not x["now"]]))  # IA-347
                still = sum(1 for x in left if stage_of(x) == stage)
                st = ctx.stakes(table, team, still, with_places=places_on,
                                uefa=conf == "UEFA", confederation=conf, ineligible=ineligible, whole=whole)
                if st is not None and ctx.cannot_go_up(f.get(f"{side}_name"), league_season):
                    st = ctx.without_promotion(st)  # IA-312: a reserve side cannot go up to its first team's league
                if st is not None:
                    read[side] = {"remaining": still, "confederation": conf, "ineligible": ineligible,
                                  "reserve": ctx.cannot_go_up(f.get(f"{side}_name"), league_season),
                                  "three": three_points_a_win([x for x in rows if x["group_key"] == group])}
                    counted = _stage_matches([x for x in of_stage if x["now"]], at) if whole else None
                    games[side] = {**st.games(away if side == "home" else home),  # IA-515
                                   "matches": None if counted is None else counted[0].get(team), "three": read[side]["three"]}
                    if counted is not None and read[side]["three"]:  # IA-376: whether the side can still finish outside its next phase's places
                        total, unplayed = counted
                        done = ctx.next_phase_secured(table, team, total, unplayed)
                        if done is not None:
                            secured[side] = done
                        if done is not True and still == 1:  # IA-389: what its last match of the stage must give, whatever the others do
                            rival = away if side == "home" else home
                            for word, gain in (("draw", ctx.DRAW), ("win", ctx.WIN)):
                                if ctx.next_phase_with(table, team, rival, total, unplayed, gain=gain) is True:
                                    enough[side] = word
                                    break
            out[side] = {"rank": r["rank"], "points": r["points"], "played": r["played"], "goals_diff": r["goals_diff"],
                         "form": r["form"], "description": r["description"], "group": group, "teams": len(table) or len(filed),
                         "stage": stage, "selection": found.choice.reason,
                         "home_record": [r["home_wins"], r["home_draws"], r["home_losses"]],
                         "away_record": [r["away_wins"], r["away_draws"], r["away_losses"]]}
            stakes[side] = None if st is None else st.as_json()
        if not out:
            missing.append("standings")
            return None, None, None, None, None, None, None, None, None
        sources.append({"block": "standings", "table": "core.standings", "as_of": _ts(found.snapshot_at),
                        "tables": keys, "selection": found.choice.reason})
        effect = None
        shared = found.choice.keys.get(home)
        if own and shared is not None and shared == found.choice.keys.get(away) and any(x.team_id == away for x in groups.get("home", ())):
            effect = scenarios.table_effect(groups["home"], home, away, snapshot_at=found.snapshot_at, group=shared)
        moves = None
        if effect is not None and not effect.get("unavailable") and set(read) == {"home", "away"} and all(r["three"] for r in read.values()):
            # IA-354: only where the arithmetic of the match is already offered (the own stage, both sides in one table whose
            # ranks follow its points), both sides have their stakes and the table counts three points a win
            sides = {side: ctx.after_match(groups[side], team, other, read[side]["remaining"], with_places=places_on,
                                           uefa=read[side]["confederation"] == "UEFA", confederation=read[side]["confederation"],
                                           ineligible=read[side]["ineligible"], reserve=read[side]["reserve"])
                     for side, team, other in (("home", home, away), ("away", away, home))}
            if all(sides.values()):
                moves = {"version": TABLE_MOVES, "basis": "this_match_alone", "group": shared, **sides}
        certain = {"version": TABLE_SECURED, "basis": "whole_calendar", **secured} if any(secured.values()) else None
        least = {"version": TABLE_ENOUGH, "basis": "whole_calendar", **enough} if enough else None
        played = {"version": TABLE_GAMES, **games} if games else None
        record = lately = None
        if own and shared is not None and shared == found.choice.keys.get(away) and any(x.team_id == away for x in groups.get("home", ())):
            of_group = [x for x in rows if x["group_key"] == shared]
            record = self._table_record(f, at, groups["home"], of_group, found.maps[shared].stage)
            lately = self._table_form(f, at, groups["home"], of_group, found.maps[shared].stage)
        return out, stakes, effect, moves, certain, least, played, record, lately

    def _table_record(self, f: dict[str, Any], at: datetime, table: Sequence[ctx.TableRow], rows: Sequence[Mapping[str, Any]],
                      stage: Any) -> dict[str, Any] | None:
        """IA-521: the ``table_record`` block of a match whose two sides are in one table of its own stage (``TABLE_RECORD``), or None
        when neither side has a record that squares. In a savepoint: what cannot be read is not told."""
        home, away = int(f["home_team_id"]), int(f["away_team_id"])
        if len(table) < RECORD_TEAMS or not three_points_a_win(rows):
            return None
        try:
            with self.conn.transaction():
                found = _rows(self.conn, RECORD_SQL, {"season": f["season_id"], "kickoff": f["kickoff_at"], "at": at,
                                                      "decided": sorted(DECIDED), "teams": [home, away]})
        except psycopg.Error:
            return None
        results = [(int(x["home_team_id"]), int(x["away_team_id"]), int(x["goals_home"]), int(x["goals_away"]))
                   for x in found if stage_of(x["round"]) == stage]
        ranks = {x.team_id: x.rank for x in table}
        mine = {int(x["team_id"]): x for x in rows}
        out = {side: got for side, team, rival in (("home", home, away), ("away", away, home))
               if team in mine and (got := record_against(team, rival, ranks, results, mine[team])) is not None}
        return {"version": TABLE_RECORD, **out} if out else None

    def _table_form(self, f: dict[str, Any], at: datetime, table: Sequence[ctx.TableRow], rows: Sequence[Mapping[str, Any]],
                    stage: Any) -> dict[str, Any] | None:
        """IA-534: the ``table_form`` block of a match whose two sides are in one table of its own stage (``fbi.ai.table_form``), or
        None when neither side has anything to tell - under the conditions of ``_table_record``. In a savepoint: what cannot be read
        is not told."""
        if len(table) < RECORD_TEAMS or not three_points_a_win(rows):
            return None
        try:
            with self.conn.transaction():
                found = _rows(self.conn, table_form.STAGE_SQL, {"season": f["season_id"], "kickoff": f["kickoff_at"], "at": at,
                                                                "decided": sorted(DECIDED)})
        except psycopg.Error:
            return None
        return table_form.block(int(f["home_team_id"]), int(f["away_team_id"]), {x.team_id: x.rank for x in table},
                                {int(x["team_id"]): x for x in rows}, [x for x in found if stage_of(x["round"]) == stage])

    def _elo(self, f: dict[str, Any], at: datetime, sources: list[dict[str, Any]], missing: list[str]
             ) -> dict[str, Any] | None:
        run = self._elo_version(at)
        if run is None:
            missing.append("elo")
            return None
        rows = _rows(self.conn, ELO_SQL, {"version": run[0], "run": run[1], "teams": [f["home_team_id"],
                                                                                          f["away_team_id"]],
                                          "kickoff": f["kickoff_at"]})
        by_team = {int(r["team_id"]): r for r in rows}
        out: dict[str, Any] = {"version": run[0]}
        for side, team in (("home", f["home_team_id"]), ("away", f["away_team_id"])):
            r = by_team.get(int(team))
            if r is None:
                out[side] = None
                continue
            rating = r["rating_before"] if r["fixture_id"] == f["id"] else r["rating_after"]
            out[side] = _f(rating, 1)
        if out.get("home") is None or out.get("away") is None:
            missing.append("elo")
        else:
            out["diff"] = round(out["home"] - out["away"], 1)
            sources.append({"block": "elo", "table": "features.elo_ratings", "version": run[0], "run_id": run[1]})
        return out

    def _absences(self, f: dict[str, Any], at: datetime, sources: list[dict[str, Any]], missing: list[str]
                  ) -> dict[str, Any]:
        """Who the provider's list has out or in doubt, each as what is known of him by now (IA-647, ``fbi.ai.absence_word``): the ones of the official squad are
        nobody's absence, and who is told as certain by the list alone, against the press of the match or against its own record, is a doubt. An entry whose
        word is not the list's says so: ``listed_as``, the provider's, and ``word``, why."""
        rows = absences_as_of(self.conn, int(f["id"]), at)  # the latest answer as of `at`, not every row ever written
        checked = checked_at_as_of(self.conn, int(f["season_id"]), at)
        known = self._who_plays(f, at) if rows else absence_word.Known()
        out: dict[str, Any] = {"checked": checked is not None}
        for side, team, provider_team in (("home", f["home_team_id"], f["home_provider_id"]),
                                          ("away", f["away_team_id"], f["away_provider_id"])):
            players = squad_of(_rows(self.conn, SQUAD_STATS_SQL, {"provider_team": provider_team, "team": team, "season": f["season"],
                                                                  "league": f["provider_league_id"], "at": at}))
            weights = ctx.importance(players)
            listed: list[dict[str, Any]] = []
            for r in rows:
                if r["provider_team_id"] != provider_team:
                    continue
                said, why = absence_word.word(int(r["provider_player_id"]), r["player_name"], side, r["reason"],
                                              doubtful=absence_word.is_doubt(r["absence_type"]), known=known)
                if said == "plays":
                    continue
                told = absence_word.told_type(r["absence_type"], said)
                info = weights.get(int(r["provider_player_id"]))
                listed.append({"player_id": r["provider_player_id"], "name": r["player_name"], "type": told,
                               "reason": r["reason"],
                               "key": bool(info and info["key"]), "first_choice_gk": bool(info and info["first_choice_gk"]),
                               "minutes_share": info["minutes_share"] if info else None,
                               "ga_share": info["ga_share"] if info else None,
                               "weight": ctx.absence_weight(info, told)}
                              | ({} if told == r["absence_type"] else {"listed_as": r["absence_type"], "word": why}))
            listed.sort(key=lambda x: -x["weight"])
            out[side] = {"players": listed, "weight": round(sum(x["weight"] for x in listed), 3),
                         "key_out": sum(1 for x in listed if x["key"] and not str(x["type"] or "").startswith("Quest")),
                         "squad_known": len(players)}
        if rows or checked:
            sources.append({"block": "absences", "table": "core.player_availability_obs",
                            "as_of": _ts(max(r["fetched_at"] for r in rows)) if rows else None,
                            "checked_at": _ts(checked), "version": absence_word.VERSION,
                            "payload_hashes": sorted({r["payload_hash"] for r in rows})[:5]})
        if not checked and not rows:
            missing.append("absences")
        return out

    def _who_plays(self, f: dict[str, Any], at: datetime) -> absence_word.Known:
        """What the press, the official squads and the record of the provider's list say of who plays a match (IA-647). In a savepoint: what cannot be read
        leaves the list as it is."""
        season = (int(f["season_id"]), at.date())
        try:
            with self.conn.transaction():
                if season not in self._list_fails:
                    self._list_fails[season] = absence_word.record(self.conn, season[0], at=at)
                return absence_word.known_of(self.conn, int(f["id"]), at=at, failed=self._list_fails[season])
        except psycopg.Error as exc:
            log.warning("packet.absence_word_failed", fixture_id=f["id"], error=type(exc).__name__)
            return absence_word.Known()

    def _lineups(self, fixture_id: int, at: datetime, sources: list[dict[str, Any]], missing: list[str],
                 known: Mapping[str, Mapping[int, str | None]]) -> dict[str, Any]:
        """The official line-ups that are in. ``known``: the men the packet speaks of, by side; one of them whom the list has under
        another number of the provider is written with the one he goes by here (IA-679), so that nobody who starts is told not to."""
        rows = _rows(self.conn, LINEUPS_SQL, {"fixture": fixture_id, "at": at})
        if not rows:
            missing.append("lineups")
            return {"confirmed": False}
        out: dict[str, Any] = {"confirmed": True}
        renumbered: dict[str, dict[str, int]] = {}
        for r in rows:
            goes_by = in_match(self.conn, {int(k): v for k, v in (r["listed"] or {}).items()}, known.get(r["team_side"], {}))
            out[r["team_side"]] = {"formation": r["formation"], "coach": r["coach_name"],
                                   "starters": [goes_by.get(int(x), int(x)) for x in (r["starters"] or [])]}
            if goes_by:
                renumbered[r["team_side"]] = {str(k): v for k, v in sorted(goes_by.items())}
        sources.append({"block": "lineups", "table": "core.fixture_lineups",
                        "as_of": _ts(max(r["fetched_at"] for r in rows)),
                        "payload_hashes": sorted({r["payload_hash"] for r in rows if r["payload_hash"]})}
                       | ({"renumbered": renumbered} if renumbered else {}))
        return out

    def _market(self, fixture_id: int, at: datetime, extra: list[tuple[str, str, Decimal]],
                sources: list[dict[str, Any]], missing: list[str], *, kickoff: datetime) -> dict[str, Any]:
        wanted = {(m, s, Decimal(str(line))) for m, s, line in (*CORE_KEYS, *extra)}
        rows = _rows(self.conn, CONSENSUS_SQL, {"fixture": fixture_id, "at": at, "since": at - PRICE_LOOKBACK})
        # the opening is the first consensus in the week before kick-off: a fixed reference, not a sliding one
        opening = {(r["market_key"], r["selection"], Decimal(r["line"])): r for r in
                   _rows(self.conn, OPENING_SQL, {"fixture": fixture_id, "at": at,
                                                  "since": kickoff - OPENING_LOOKBACK})}
        out: dict[str, Any] = {"selections": []}
        latest: datetime | None = None
        for r in rows:
            key = (r["market_key"], r["selection"], Decimal(r["line"]))
            if key not in wanted:
                continue
            o = opening.get(key)
            out["selections"].append({
                "market": key[0], "selection": key[1], "line": str(key[2]), "p_fair": _f(r["p_fair"], P),
                "best_odds": _f(r["best_odds"], 2), "bookmaker": r["bookmaker"], "n_bookmakers": r["n_bookmakers"],
                "overround": _f(r["overround"], P), "dispersion": _f(r["dispersion"], P),
                "opening_p_fair": _f(o["p_fair"], P) if o else None, "opening_as_of": _ts(o["as_of"]) if o else None,
                "movement": (ctx.movement(_f(o["p_fair"], P), _f(r["p_fair"], P))
                             if o and o["as_of"] < r["as_of"] else None),
            })
            latest = r["as_of"] if latest is None or r["as_of"] > latest else latest
        out["selections"].sort(key=lambda s: (s["market"], s["line"], s["selection"]))
        out["observed"] = bool(out["selections"])
        if not out["selections"]:
            missing.append("market")
        else:
            sources.append({"block": "market", "table": "market.market_consensus", "method": "shin",
                            "as_of": _ts(latest)})
        return out

    def _models(self, fixture_id: int, at: datetime, market: dict[str, Any], extra: list[tuple[str, str, Decimal]],
                sources: list[dict[str, Any]], missing: list[str]) -> dict[str, Any]:
        wanted = {(m, s, Decimal(str(line))) for m, s, line in (*CORE_KEYS, *extra)}
        fair = {(s["market"], s["selection"], Decimal(s["line"])): s["p_fair"] for s in market.get("selections", [])}
        rows = _rows(self.conn, PREDICTIONS_SQL, {"fixture": fixture_id, "at": at, "models": list(MODELS)})
        out: dict[str, Any] = {}
        cutoffs: dict[str, str | None] = {}
        versions: dict[str, int] = {}
        for r in rows:
            key = (r["market_key"], r["selection"], Decimal(r["line"]))
            if key not in wanted:
                continue
            p = _f(r["p_calibrated"], P)
            entry = {"market": key[0], "selection": key[1], "line": str(key[2]), "p": p, "p_lo": _f(r["p_lo"], P),
                     "p_hi": _f(r["p_hi"], P), "p_push": _f(r["p_push"], P),
                     "fair_odds": None if not p else round(1 / p, 2)}
            pf = fair.get(key)
            if p is not None and pf is not None:
                entry["edge_vs_market"] = round(p - pf, P)
            model = out.setdefault(r["model"], {"selections": []})
            cutoffs[r["model"]] = _ts(r["data_cutoff_ts"])
            versions[r["model"]] = r["model_version_id"]
            model["selections"].append(entry)
        for m in out.values():
            m["selections"].sort(key=lambda s: (s["market"], s["line"], s["selection"]))
        if not out:
            missing.append("models")
        else:
            # the version and the cut-off are provenance: a refit that gives the same numbers is the same context
            sources.append({"block": "models", "table": "models.predictions", "versions": dict(sorted(versions.items())),
                            "data_cutoff_ts": dict(sorted(cutoffs.items()))})
        return out

    def _forecast(self, fixture_id: int, at: datetime, sources: list[dict[str, Any]], missing: list[str]
                  ) -> dict[str, Any] | None:
        """What PrediGol stated about the match by ``at`` (plan F5): the newest set of each market written at or before it.

        No odds and no edge: a forecast is a probability, and what is well paid is the ``market`` and ``models`` blocks' to say.
        None when there is no forecast (nothing to name as missing: see the packet's docstring); an error is named, in a
        savepoint, so that a forecast that cannot be read never costs the rest of the packet."""
        try:
            with self.conn.transaction():
                rows = _rows(self.conn, FORECAST_SQL, {"fixture": fixture_id, "at": at, "version": FORECAST_VERSION})
        except psycopg.Error as exc:
            missing.append("forecast")
            return {"version": FORECAST_VERSION, "error": type(exc).__name__}
        if not rows:
            return None
        grouped: dict[tuple[str, Decimal], list[dict[str, Any]]] = {}
        for r in rows:
            grouped.setdefault((str(r["market_key"]), Decimal(r["line"])), []).append(r)
        markets: list[dict[str, Any]] = []
        for (market, line), rs in sorted(grouped.items(), key=lambda kv: (FORECAST_ORDER.get(kv[0][0], 99), kv[0][1])):
            best = max(rs, key=lambda r: r["p"])  # the first of them if two tie
            first = rs[0]
            markets.append({
                "market": market, "line": str(line), "model": first["model_name"], "calibration": first["calibration"],
                "basis": first["basis"], "known_at": _ts(first["known_at"]), "data_cutoff_at": _ts(first["data_cutoff_ts"]),
                "likely": best["selection"],
                "outcomes": [{"selection": r["selection"], "p": _f(r["p"], P), "p_lo": _f(r["p_lo"], P),
                              "p_hi": _f(r["p_hi"], P)} for r in rs]})
        sources.append({"block": "forecast", "table": "models.match_forecasts", "version": FORECAST_VERSION,
                        "known_at": {f"{m['market']}@{m['line']}": m["known_at"] for m in markets}})
        return {"version": FORECAST_VERSION, "markets": markets}

    def _quality(self, f: dict[str, Any], at: datetime, content: dict[str, Any], sources: list[dict[str, Any]]
                 ) -> dict[str, Any]:
        q = _row(self.conn, QUALITY_SQL, {"season": f["season_id"], "fixture": f["id"], "at": at}) or {}
        out = {"competition_score": q.get("competition_score"), "fixture_validation": q.get("fixture_validation"),
               "lineups_confirmed": bool(content["lineups"].get("confirmed"))}
        sources.append({"block": "quality", "table": "analytics.competition_data_scores"})
        return out

    def _evidence(self, fixture_id: int, home: int, away: int, at: datetime, sources: list[dict[str, Any]],
                  certainty: dict[str, str] | None = None) -> list[dict[str, Any]]:
        """The ``evidence`` block: every item with the status the rules before IA-554 give it (``fbi.ai.news_certainty.before``) - what the
        brief, the reviews and the agents read. ``certainty`` is filled with the status a reader is told, by item id, where it is
        another one (``NEWS_CERTAINTY``)."""
        rows = _rows(self.conn, EVIDENCE_SQL, {"fixture": fixture_id, "teams": [home, away], "at": at, "typed": self.typed_evidence,
                                               "stale": STALE_AFTER})
        squads: dict[int, tuple[frozenset[str], frozenset[str]]] = {}
        for x in _rows(self.conn, OTHER_SIDE_SQL, {"teams": [home, away], "mens": Jsonb(MENS_SIDE)}):  # IA-360
            own, theirs = squads.get(int(x["team"]), (frozenset(), frozenset()))
            squads[int(x["team"])] = (own | surnames(x["own"] or []), theirs | surnames(x["theirs"] or []))
        other = [int(r["id"]) for r in rows if r["team_id"] in squads and r["claim"]
                 and of_the_other_side(str(r["claim"]), *squads[int(r["team_id"])])]
        rows = [r for r in rows if int(r["id"]) not in other]
        if other:
            sources.append({"block": "evidence", "of_the_other_side": other})
        if certainty is not None:  # IA-554: what a reader is told of each item, where it is not what the reviews read
            certainty.update({str(int(r["id"])): str(r["status"]) for r in rows
                              if before(str(r["status"]), r["status_reason"]) != r["status"]})
        out = [{"id": int(r["id"]), "kind": r["kind"], "claim": r["claim"],
                "side": "home" if r["team_id"] == home else "away" if r["team_id"] == away else None,
                "player_id": r["provider_player_id"], "status": before(str(r["status"]), r["status_reason"]), "origin": r["origin"],
                "tier": r["source_tier"],
                "source": r["source_name"], "url": r["source_url"], "published_at": _ts(r["published_at"]),
                "retrieved_at": _ts(r["retrieved_at"]), "confidence": _f(r["confidence"], 3),
                "relevance": _f(r["relevance"], 3)} for r in rows]
        if out:
            sources.append({"block": "evidence", "table": "ai.evidence", "ids": [e["id"] for e in out]})
        return out


def build_packet(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime,
                 extra_keys: list[tuple[str, str, Decimal]] | None = None) -> Packet | None:
    return PacketBuilder(conn).build(fixture_id, at=at, extra_keys=extra_keys)


NEWEST_PACKET_SQL = ("SELECT id, packet_hash FROM ai.match_packets WHERE fixture_id = %s "
                     "ORDER BY as_of DESC, id DESC LIMIT 1")

STABLE_STORE_SWITCH = "FBI_PACKET_STORE_STABLE"
"""PM-13-03 (BE-065). A packet is stored again whenever its hash changes, and the hash changed at EVERY build: the ``schedule`` block
carries ``calendar.home.age_hours`` and ``calendar.away.age_hours`` (hours since each side's calendar was read, to a tenth), against
this module's own rule that a packet has no age fields. On 20-nov-2026, 695 of the 1,496 newest packets (46.5 %) differed from their
fixture's previous one in those two numbers alone; a played match had 65 versions in the 7 days before, ~12.9 kB each (2.8 GB in all).

``on``: before inserting, the packet is compared with its fixture's newest stored one leaving out those two age fields
(``stable_hash``); when they are the same, the stored packet is reused and its id returned, as when the whole hash is the same. Its
``age_hours`` is then the age at the time it was stored: the age when it is read is ``as_of`` minus ``fetched_at``, which the packet
carries. Nothing a review, a brief or a model reads is built differently: the builder does not change, and the packet the pass reads is
the one it built. ``off`` (the default, and anything not listed as on): as before. Nothing stored is changed or deleted (the table is
append-only). The worker needs a restart to read it."""

AGE_FIELDS: tuple[tuple[str, ...], ...] = (("schedule", "calendar", "home", "age_hours"), ("schedule", "calendar", "away", "age_hours"),
                                             ("match_stakes", "reading"), ("match_stakes", "computed_at"))
"""The fields that measure time since a read rather than describe the match: left out of the comparison of ``FBI_PACKET_STORE_STABLE``.
IA-639: which reading of the scenarios engine a packet took and when that was made too. The engine writes a reading whenever a match of the
season kicks off or its model learns a result, with the same things proved: what tells two apart is ``match_stakes.proofs``."""

NEWEST_CONTENT_SQL = "SELECT packet_version, content, missing FROM ai.match_packets WHERE id = %s"

_reused_at: dict[int, datetime] = {}
"""fixture -> the newest build answered with an already stored packet (``FBI_PACKET_STORE_STABLE``), in this process. The cycle's
cadence reads the newest stored ``as_of``; a reused packet does not move it, so the cycle asks for this too (``last_built``)."""


def stable_store_enabled() -> bool:
    return environment().get(STABLE_STORE_SWITCH, "off").strip().lower() in {"1", "on", "true", "yes"}


def _without_age(content: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(canonical(content))
    for path in AGE_FIELDS:
        node: Any = out
        for key in path[:-1]:
            node = node.get(key) if isinstance(node, dict) else None
        if isinstance(node, dict):
            node.pop(path[-1], None)
    return out


def stable_hash(version: str, content: dict[str, Any], missing: list[str]) -> str:
    """The packet's hash without its age fields (``AGE_FIELDS``): equal for two packets that differ only in how old a read was."""
    return content_hash({"v": version, "content": _without_age(content), "missing": sorted(missing)})


def last_built(fixture_id: int, stored_as_of: datetime | None) -> datetime | None:
    """When the fixture's packet was last built, for the cycle's cadence: the newest stored ``as_of`` or, with
    ``FBI_PACKET_STORE_STABLE`` on, a later build of this process answered with that stored packet. Off: ``stored_as_of``."""
    reused = _reused_at.get(fixture_id) if stable_store_enabled() else None
    if reused is None or (stored_as_of is not None and stored_as_of >= reused):
        return stored_as_of
    return reused


REUSE_MEMORY = timedelta(days=2)
"""How long ``_reused_at`` remembers a build: longer than any cadence of the cycle (3 hours), so pruning never moves one."""


def _note_reuse(fixture_id: int, at: datetime) -> None:
    _reused_at[fixture_id] = at
    if len(_reused_at) > 5000:
        for fid in [f for f, seen in _reused_at.items() if at - seen > REUSE_MEMORY]:
            del _reused_at[fid]


def _same_without_age(cur: psycopg.Cursor[Any], packet_id: int, packet: Packet) -> bool:
    cur.execute(NEWEST_CONTENT_SQL, (packet_id,))
    row = cur.fetchone()
    if row is None:
        return False
    version, content, missing = row
    return stable_hash(str(version), dict(content or {}), list(missing or [])) == stable_hash(packet.version, packet.content, packet.missing)


def store_packet(conn: psycopg.Connection[Any], packet: Packet, *, built_at: datetime) -> int:
    """The packet's row id: the newest stored one when its content is the same, a new row otherwise (so the
    newest row is always the current context, even when an earlier content comes back). With ``FBI_PACKET_STORE_STABLE`` on, "the
    same" leaves out the age fields (``AGE_FIELDS``)."""
    h = packet.hash
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(NEWEST_PACKET_SQL, (packet.fixture_id,))
        newest = cur.fetchone()
        if newest is not None and newest[1] == h:
            if stable_store_enabled():
                _note_reuse(packet.fixture_id, max(built_at, packet.as_of))
            return int(newest[0])
        if newest is not None and stable_store_enabled() and _same_without_age(cur, int(newest[0]), packet):
            _note_reuse(packet.fixture_id, max(built_at, packet.as_of))
            return int(newest[0])
        cur.execute(
            "INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, sources, "
            "missing, quality, approx_tokens) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id",
            (packet.fixture_id, packet.version, packet.as_of, max(built_at, packet.as_of), h, Jsonb(_jsonable(packet.content)),
             Jsonb(_jsonable(packet.sources)), packet.missing, Jsonb(_jsonable(packet.quality)), packet.approx_tokens))
        row = cur.fetchone()
    assert row is not None
    return int(row[0])


LOAD_PACKET_SQL = ("SELECT fixture_id, packet_version, as_of, content, sources, missing, quality FROM ai.match_packets "
                   "WHERE id = %s")


def load_packet(conn: psycopg.Connection[Any], packet_id: int) -> Packet | None:
    """A stored packet as it was read (``store_packet`` writes its content as canonical JSON): what a review that was asked for
    earlier - a Message Batch's - is validated against when its answer arrives."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LOAD_PACKET_SQL, (packet_id,))
        row = cur.fetchone()
    if row is None:
        return None
    return Packet(fixture_id=int(row["fixture_id"]), as_of=row["as_of"], content=dict(row["content"] or {}),
                  sources=list(row["sources"] or []), missing=list(row["missing"] or []),
                  quality=dict(row["quality"] or {}), version=str(row["packet_version"]))


def _jsonable(value: Any) -> Any:
    return json.loads(canonical(value))
