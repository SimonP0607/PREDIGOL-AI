"""SQL for the Match Center detail, Live, Players and Admin endpoints."""

from __future__ import annotations

from fbi.ai.absences import one_name
from fbi.core import match_state
from fbi.people.spells import POSSIBLE_DATE_SQL

FIXTURE = """
SELECT f.id, f.kickoff_at, f.status_group, f.round, f.competition_season_id, f.home_team_id, f.away_team_id,
       th.name AS home, ta.name AS away, th.provider_team_id AS home_pid, ta.provider_team_id AS away_pid,
       cs.season, c.provider_league_id, c.country AS competition_country, r.goals_home, r.goals_away
  FROM core.fixtures f
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE f.id = %(f)s
"""

STAGE_AND_TIE = """
SELECT s.stage, s.kind, s.role, s.round_key, s.is_replay, s.ordinal,
       t.id AS tie_id, t.format, t.status, t.legs, t.team_a_id, t.team_b_id, t.aggregate_a, t.aggregate_b,
       t.winner_team_id, t.decided_by, t.shootout_a, t.shootout_b, t.winner_check
  FROM core.fixtures f
  JOIN core.competition_stages s ON s.id = f.stage_id
  LEFT JOIN core.ties t ON t.id = f.tie_id
 WHERE f.id = %(f)s
"""
"""The stage of the match and the tie it is a leg of, as the worker stored them (``fbi.competitions.builder``). The page may
show a finished tie's outcome: it is a reader of what happened. A pre-match reader never comes through here - it goes through
``fbi.competitions.context``."""

TIE_LEGS = f"""
SELECT g.id AS fixture_id, g.leg, g.kickoff_at, g.home_team_id, g.away_team_id, th.name AS home, ta.name AS away,
       g.status_short AS status, g.status_group, r.goals_home, r.goals_away,
       {match_state.extra_time_sql("g", "r")} AS extra_time,
       r.pen_home AS shootout_home, r.pen_away AS shootout_away
  FROM core.fixtures g
  JOIN core.teams th ON th.id = g.home_team_id
  JOIN core.teams ta ON ta.id = g.away_team_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = g.id
 WHERE g.tie_id = %(tie)s
 ORDER BY g.kickoff_at, g.id
"""

MATCH_PLAYER_SEASONS = """
SELECT s.provider_player_id, s.provider_team_id, s.appearances, s.lineups, s.minutes, s.goals, s.assists,
       s.yellow_cards, s.red_cards, s.observed_at
  FROM core.player_season_stats_latest s
 WHERE s.provider_league_id = %(league)s AND s.season = %(season)s
   AND s.provider_team_id IN (%(home_pid)s, %(away_pid)s) AND s.provider_player_id = ANY(%(players)s)
"""
"""The provider's season aggregate of each player of the match, for the team he plays for here, in this competition
(REVIEW point 7: who is missing, and how much he plays)."""

TEAM_PLAYED = """
SELECT count(*) FILTER (WHERE f.home_team_id = %(home)s OR f.away_team_id = %(home)s) AS home,
       count(*) FILTER (WHERE f.home_team_id = %(away)s OR f.away_team_id = %(away)s) AS away
  FROM core.fixtures f
 WHERE f.competition_season_id = %(cs)s AND f.status_group = 'finished' AND f.kickoff_at < %(ko)s
   AND (f.home_team_id IN (%(home)s, %(away)s) OR f.away_team_id IN (%(home)s, %(away)s))
"""

TEAM_STATS = """
WITH src AS (
    SELECT source FROM core.fixture_team_stats WHERE fixture_id = %(f)s AND team_side IN ('home', 'away')
     GROUP BY source ORDER BY (source = 'api-football') DESC, count(*) DESC, max(fetched_at) DESC LIMIT 1
)
SELECT team_side AS side, shots, shots_on_target, shots_off_target, shots_blocked, shots_inside_box,
       shots_outside_box, corners, fouls, offsides, yellow_cards, red_cards, saves, possession_pct, passes,
       passes_accurate, expected_goals, goals_prevented, fetched_at, s.source
  FROM core.fixture_team_stats s JOIN src USING (source)
 WHERE s.fixture_id = %(f)s AND s.team_side IN ('home', 'away')
 ORDER BY team_side DESC
"""
"""One source per match: API-Football first (it has possession, xG and passes), football-data.co.uk only when it is
all there is. Both are stored for 5.329 matches (11 Oct 2026); before this the page got four rows for two teams and
could show the second source's empty possession and xG."""

EVENTS = """
SELECT e.seq, e.minute, e.extra_minute, e.team_side AS side, e.player_name AS player, p.id AS player_id,
       e.assist_name AS assist, a.id AS assist_id, e.event_type AS type, e.detail, e.comments,
       e.provider_player_id AS first, e.provider_assist_id AS second
  FROM core.fixture_events_sided e
  LEFT JOIN core.players p ON p.provider_player_id = e.provider_player_id
  LEFT JOIN core.players a ON a.provider_player_id = e.provider_assist_id
 WHERE e.fixture_id = %(f)s
 ORDER BY e.minute, COALESCE(e.extra_minute, 0), e.seq
"""

LINEUPS = """
SELECT l.team_side AS side, l.formation, l.coach_name AS coach, l.provider_coach_id AS coach_provider_id,
       cp.photo_url AS coach_photo_url
  FROM core.fixture_lineups_sided l
  LEFT JOIN core.coach_profiles_latest cp ON cp.provider_coach_id = l.provider_coach_id AND l.provider_coach_id > 0
 WHERE l.fixture_id = %(f)s AND l.team_side IN ('home', 'away') ORDER BY l.team_side DESC
"""

LINEUP_PLAYERS = """
SELECT lp.team_side AS side, lp.provider_player_id, p.id AS player_id, lp.player_name AS name,
       lp.shirt_number AS number, lp.position, lp.grid, lp.is_starter AS starter, p.photo_url
  FROM core.fixture_lineup_players_sided lp
  LEFT JOIN core.players p ON p.provider_player_id = lp.provider_player_id
 WHERE lp.fixture_id = %(f)s
 ORDER BY lp.team_side DESC, lp.is_starter DESC, lp.grid NULLS LAST, lp.shirt_number NULLS LAST
"""

RATING_NOTE = """The provider sends a rating of 0 for a player it did not rate (4 Oct 2026: 13,788 match rows, 999 of
them with minutes - UEFA Champions League 2026 qualifiers among them) and averages those zeros into its season
rating (Reinaldo, 2026: 3.98 = (0 + 0 + 7.3 + 6.3 + 6.3) / 5). Rows keep the value as sent; every product
read shows no rating for a 0 (NULLIF) and averages only real ratings."""

PLAYER_STATS = """
SELECT ps.provider_player_id, p.id AS player_id, ps.team_side AS side, ps.player_name AS name, ps.minutes,
       NULLIF(ps.rating, 0) AS rating, ps.goals, ps.assists, ps.shots_total AS shots, ps.shots_on,
       ps.passes_total AS passes,
       ps.passes_key AS key_passes, ps.tackles, ps.yellow_cards, ps.red_cards, ps.saves,
       ps.duels_total, ps.duels_won, ps.dribbles_attempts, ps.dribbles_success, ps.fouls_drawn, ps.goals_conceded,
       ps.is_substitute AS substitute, p.photo_url, x.position_played, x.offsides, x.dribbled_past,
       x.penalties_won, x.penalties_committed, x.penalties_saved
  FROM core.fixture_player_stats_sided ps
  LEFT JOIN core.players p ON p.provider_player_id = ps.provider_player_id
  LEFT JOIN core.fixture_player_extras_latest x
         ON x.fixture_id = ps.fixture_id AND x.provider_player_id = ps.provider_player_id
 WHERE ps.fixture_id = %(f)s AND ps.team_side IN ('home', 'away')
 ORDER BY ps.team_side DESC, ps.minutes DESC NULLS LAST, NULLIF(ps.rating, 0) DESC NULLS LAST
"""

ABSENCES = f"""
WITH latest AS (
    SELECT k.payload_hash FROM core.context_checks k JOIN core.fixtures f ON f.competition_season_id = k.competition_season_id
     WHERE f.id = %(f)s AND k.dataset = 'injuries'
)
SELECT CASE a.provider_team_id WHEN %(home_pid)s THEN 'home' WHEN %(away_pid)s THEN 'away' END AS side,
       {one_name("a.player_name", "p.name")} AS player, p.id AS player_id, a.absence_type AS type, a.reason, p.photo_url,
       p.position, a.fetched_at, a.provider_player_id
  FROM core.player_absences a
  LEFT JOIN core.players p ON p.provider_player_id = a.provider_player_id
 WHERE a.fixture_id = %(f)s
   AND (NOT %(current_only)s
        OR (EXISTS (SELECT 1 FROM latest) AND a.payload_hash = (SELECT payload_hash FROM latest))
        OR (NOT EXISTS (SELECT 1 FROM latest)
            AND a.fetched_at = (SELECT max(b.fetched_at) FROM core.player_absences b WHERE b.fixture_id = %(f)s)))
 ORDER BY 1 DESC NULLS LAST, a.player_name
"""
"""The absences of a match. Before it is over, only the provider's CURRENT list: a season's injuries come in one
/injuries answer (fbi.ingestion.context_refresh) and a player the newest answer no longer names has recovered or
was never out - 44 such rows were shown on upcoming matches on 11 Oct 2026. After the match, every row reported
for it, as the record of who was missing."""

FIXTURE_FACTS = """
SELECT referee, referee_country, home_winner, away_winner, first_half_at, second_half_at, observed_at, payload_hash,
       normalizer_version
  FROM core.fixture_facts_latest WHERE fixture_id = %(f)s
"""

STANDING_ROWS = """
SELECT s.team_id, s.group_key, t.name AS team, t.logo_url AS team_logo, s.rank, s.points, s.played, s.wins,
       s.draws, s.losses, s.goals_for, s.goals_against, s.form, s."group", s.description
  FROM core.standings s JOIN core.teams t ON t.id = s.team_id
 WHERE s.competition_season_id = %(cs)s AND s.snapshot_at = %(at)s AND s.team_id = ANY(%(teams)s)
"""
"""Both teams' rows of one snapshot; ``fbi.competitions.tables.match_tables`` says which table each
row must come from (until 4 Oct 2026 this query took each team's newest row across ALL the season's
tables with DISTINCT ON (team): a Clausura row for one side and an Apertura row for the other)."""

TABLE_CHECKED = """
SELECT checked_at FROM core.context_checks WHERE competition_season_id = %(cs)s AND dataset = 'standings'
"""

SEASON_HAS_TABLE = "SELECT EXISTS (SELECT 1 FROM core.standings WHERE competition_season_id = %(cs)s) AS has_table"

FORM = """
SELECT f.id AS fixture_id, f.kickoff_at,
       CASE WHEN f.home_team_id = %(team)s THEN ta.name ELSE th.name END AS opponent,
       CASE WHEN f.home_team_id = %(team)s THEN 'H' ELSE 'A' END AS venue,
       CASE WHEN f.home_team_id = %(team)s THEN r.goals_home ELSE r.goals_away END AS goals_for,
       CASE WHEN f.home_team_id = %(team)s THEN r.goals_away ELSE r.goals_home END AS goals_against
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s)
   AND f.status_group = 'finished' AND f.kickoff_at < %(ko)s
   AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
 ORDER BY f.kickoff_at DESC LIMIT 6
"""

H2H_SITUATION = """
SELECT c.id AS competition_id, c.competition_type AS competition_kind, c.provider_league_id,
       (f.is_neutral OR c.neutral_venue OR COALESCE(k.neutral, false)) AS is_neutral
  FROM core.fixtures f
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN core.fixture_venue_class k ON k.fixture_id = f.id AND k.rule_version = %(rule)s
 WHERE f.id = %(f)s
"""
"""What the head-to-head weighs a meeting against (``fbi.intel.h2h``): the competition of the match, its kind, and whether it is
played on neutral ground by the rule in force. The meetings themselves are read by ``fbi.intel.h2h`` - the same function the AI
packet reads - not by a query of the page's own: until plan F6 the page counted the final score (extra time in) of the last eight
matches stored as finished, and the packet the 90-minute score of the last eight with a result, so a 2-2 that went to penalties was
a draw in one and a win in the other."""

QUIET_BOOK_MINUTES = 20
"""How long the prices of a match stay still, past its 90th minute, before what the odds feed says of it is no longer believed."""

ODDS_STATE_HOLDS = f"""(fx.kickoff_at > %(at)s - interval '{int(match_state.LIVE_STALE_AFTER.total_seconds() // 60)} minutes'
       AND NOT COALESCE(starts_with(lower(o.status_long), 'second half') AND o.elapsed_minute >= 90
                        AND (SELECT max(q.changed_at) FROM market.live_odds_current q WHERE q.fixture_id = o.fixture_id)
                            < %(at)s - interval '{QUIET_BOOK_MINUTES} minutes', false))"""
"""Whether the odds feed's word that a match (``o``, of the fixture ``fx``) is being played is still good. The feed can leave a match that
ended in its list for hours, read again every few seconds as if it went on: Cartaginés - Saprissa, the final of Costa Rica, was on Inicio and
on «En vivo» at the 99th minute four hours after its kick-off (31 Dec 2026, UX-613), and no other source followed it. It is not believed longer
than any match lasts, nor when no price has moved for a while past the 90th minute of the second half: in the last minutes of a match they never
stop. Extra time has its own name in the feed, and only the first rule."""

LIVE_STATES = f"""
SELECT observed_at, 'fixture_feed' AS source, status_short AS status, elapsed, extra, goals_home, goals_away, true AS holds
  FROM core.fixture_live_states WHERE fixture_id = %(f)s
UNION ALL
SELECT o.captured_at, 'odds_feed', COALESCE(o.status_long, '?'), o.elapsed_minute, NULL, o.score_home, o.score_away, {ODDS_STATE_HOLDS}
  FROM market.live_fixture_current o JOIN core.fixtures fx ON fx.id = o.fixture_id WHERE o.fixture_id = %(f)s
ORDER BY 1 DESC LIMIT 400
"""
"""The match as it was played comes from the fixture feed, kept permanently (core.fixture_live_states). The odds
feed adds at most ONE row - its state now, while the match is in the live book: since revision 0068 the in-play
book keeps no history. ``holds``: whether that row is still good (``ODDS_STATE_HOLDS``)."""

LIVE_LATEST_QUOTES = """
SELECT o.market_key, o.provider_bet_id, o.selection, o.line, o.odds_decimal AS odds, o.is_suspended AS suspended,
       o.is_main_line AS main_line, o.changed_at AS captured_at, o.changed_minute AS minute
  FROM market.live_odds_current o
 WHERE o.fixture_id = %(f)s AND o.changed_at > %(since)s
"""
"""The in-play prices being quoted NOW (market.live_odds_current), each with the instant and minute its price was
set. Empty once the match has left the live book: in-play prices are shown while the match is played and not kept
afterwards (revision 0068)."""

LIVE_MOVEMENT = """
SELECT market_key, selection, line, changed_at AS captured_at, changed_minute AS minute,
       CASE WHEN changed_score_home IS NULL THEN NULL ELSE changed_score_home || '-' || changed_score_away END AS score,
       previous_odds, odds_decimal AS odds,
       CASE WHEN change_kind = 'moved' THEN odds_decimal - previous_odds END AS delta,
       change_kind AS kind
  FROM market.live_odds_current
 WHERE fixture_id = %(f)s AND market_key IS NOT NULL AND change_kind <> 'offered'
 ORDER BY changed_at DESC LIMIT %(limit)s
"""
"""The LAST change of each of our markets' selections still in the book - which price moved, from what, at which
minute and score - newest first. One row per selection at most: the in-play book keeps the price a key replaced,
not a series (revision 0068)."""

# ── Live board ─────────────────────────────────────────────────────────────

CLOSED = ", ".join(f"'{code}'" for code in sorted(match_state.OVER | match_state.POSTPONED))
"""The fixture feed's closing statuses (finished, cancelled, abandoned, not played, postponed): once the feed says one
of them the match is not in play, whatever the odds feed still lists for a few minutes. The same codes on the
fixture itself (``core.fixtures.status_short``, e.g. PST) close it too: the provider's fixture data is the source that
wins over the odds feed, which keeps pricing a match the provider has already postponed (UX-080)."""

LIVE_BOARD = f"""
WITH feed AS (
    SELECT DISTINCT ON (fixture_id) fixture_id, observed_at AS at, status_short AS status, elapsed, extra,
           goals_home, goals_away
      FROM core.fixture_live_states WHERE observed_at > %(at)s - interval '4 hours'
     ORDER BY fixture_id, observed_at DESC
), odds AS (
    SELECT fixture_id, captured_at AS at, status_long, elapsed_minute, score_home,
           score_away, is_finished, markets_offered, values_suspended
      FROM market.live_fixture_current WHERE captured_at > %(at)s - interval '30 minutes'
), live AS (
    SELECT fixture_id FROM feed WHERE status IN ('1H','HT','2H','ET','BT','P','LIVE','INT','SUSP')
    UNION
    SELECT o.fixture_id
      FROM odds o
      JOIN core.fixtures fx ON fx.id = o.fixture_id
      LEFT JOIN feed fd ON fd.fixture_id = o.fixture_id
     WHERE NOT COALESCE(o.is_finished, false) AND o.at > %(at)s - interval '5 minutes'
       AND fx.kickoff_at <= %(at)s AND {ODDS_STATE_HOLDS}
       AND COALESCE(fd.status, '') <> ALL (ARRAY[{CLOSED}])
       AND COALESCE(fx.status_short, '') <> ALL (ARRAY[{CLOSED}])
)
SELECT f.id AS fixture_id, f.kickoff_at, c.name AS competition, c.country, c.country_code,
       c.id AS competition_id, c.logo_url AS competition_logo, c.flag_url AS competition_flag,
       th.id AS home_id, th.name AS home_name, th.logo_url AS home_logo,
       ta.id AS away_id, ta.name AS away_name, ta.logo_url AS away_logo,
       EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = f.id) AS has_lineups,
       EXISTS (SELECT 1 FROM core.fixture_player_stats ps WHERE ps.fixture_id = f.id) AS has_player_stats,
       feed.at AS feed_at, feed.status AS feed_status, feed.elapsed AS feed_elapsed, feed.extra AS feed_extra,
       feed.goals_home AS feed_gh, feed.goals_away AS feed_ga,
       odds.at AS odds_at, odds.status_long AS odds_status, odds.elapsed_minute AS odds_elapsed,
       odds.score_home AS odds_gh, odds.score_away AS odds_ga, odds.markets_offered, odds.values_suspended
  FROM live
  JOIN core.fixtures f ON f.id = live.fixture_id
  JOIN core.teams th ON th.id = f.home_team_id
  JOIN core.teams ta ON ta.id = f.away_team_id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
  LEFT JOIN feed ON feed.fixture_id = f.id
  LEFT JOIN odds ON odds.fixture_id = f.id
 ORDER BY c.tier NULLS LAST, c.name, f.kickoff_at, f.id
"""

LIVE_BOARD_EVENTS = """
SELECT e.fixture_id, e.seq, e.minute, e.extra_minute, e.team_side AS side, e.player_name AS player,
       p.id AS player_id, e.assist_name AS assist, e.event_type AS type, e.detail, e.comments
  FROM core.fixture_events_sided e
  LEFT JOIN core.players p ON p.provider_player_id = e.provider_player_id
 WHERE e.fixture_id = ANY(%(ids)s) AND e.event_type IN ('Goal', 'Card', 'Var')
 ORDER BY e.fixture_id, e.minute, COALESCE(e.extra_minute, 0), e.seq
"""

LIVE_BOARD_STATS = """
SELECT DISTINCT ON (fixture_id, team_side)
       fixture_id, team_side AS side, shots, shots_on_target, shots_off_target, shots_blocked, shots_inside_box,
       shots_outside_box, corners, fouls, offsides, yellow_cards, red_cards, saves, possession_pct, passes,
       passes_accurate, expected_goals, goals_prevented, fetched_at, source
  FROM core.fixture_team_stats WHERE fixture_id = ANY(%(ids)s) AND team_side IN ('home', 'away')
 ORDER BY fixture_id, team_side DESC, (source = 'api-football') DESC, fetched_at DESC
"""

LIVE_BOARD_ODDS = """
SELECT o.fixture_id, o.market_key, o.provider_bet_id, o.selection, o.line, o.odds_decimal AS odds,
       o.is_suspended AS suspended, o.is_main_line AS main_line, o.changed_at AS captured_at,
       o.changed_minute AS minute
  FROM market.live_odds_current o
  JOIN market.live_fixture_current s ON s.fixture_id = o.fixture_id
 WHERE o.fixture_id = ANY(%(ids)s) AND s.captured_at > %(at)s - interval '30 minutes'
   AND o.market_key IN ('1X2', 'OU') AND COALESCE(o.is_main_line, o.market_key = '1X2')
 ORDER BY o.fixture_id, o.provider_bet_id, o.selection, o.line
"""

LIVE_FEEDS = """
SELECT (SELECT max(observed_at) FROM core.fixture_live_states) AS fixture_feed_at,
       (SELECT max(captured_at) FROM market.live_fixture_current) AS odds_feed_at,
       (SELECT count(*) FROM market.live_fixture_current
         WHERE captured_at > %(at)s - interval '5 minutes') AS priced
"""

# ── Players ────────────────────────────────────────────────────────────────

# A player's figures and his three teams (data truth audit V2, 4 Oct 2026):
# * an appearance is a match he PLAYED (minutes > 0): the provider lists unused substitutes in
#   /fixtures/players with no minutes, and counting those rows called a bench an appearance;
# * club = the club whose newest squad (/players/squads) lists him, else the club of his last
#   appearance; national_team likewise among national sides; last_team = his last appearance,
#   whoever it was for. The old single "team" was the last appearance - Spain, Norway, England
#   after an international window.
PLAYER_AGG = """
SELECT count(*) FILTER (WHERE ps.minutes > 0)::int AS apps, sum(ps.minutes)::int AS minutes,
       sum(ps.goals)::int AS goals, sum(ps.assists)::int AS assists,
       round(avg(NULLIF(ps.rating, 0)) FILTER (WHERE ps.minutes > 0), 2) AS avg_rating,
       max(f.kickoff_at) FILTER (WHERE ps.minutes > 0) AS last_played,
       (array_agg(t.id ORDER BY f.kickoff_at DESC) FILTER (WHERE ps.minutes > 0))[1] AS last_team_id,
       (array_agg(t.id ORDER BY f.kickoff_at DESC)
            FILTER (WHERE ps.minutes > 0 AND NOT COALESCE(k.is_national, t.is_national, false)))[1] AS last_club_id,
       (array_agg(t.id ORDER BY f.kickoff_at DESC)
            FILTER (WHERE ps.minutes > 0 AND COALESCE(k.is_national, t.is_national, false)))[1] AS last_national_id
  FROM core.fixture_player_stats_sided ps JOIN core.fixtures f ON f.id = ps.fixture_id
  JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE ps.provider_player_id = p.provider_player_id AND f.kickoff_at > %(since)s
"""

SQUAD_OF = """
SELECT m.team_id FROM core.squad_members m JOIN core.teams st ON st.id = m.team_id
  LEFT JOIN core.team_kind sk ON sk.team_id = st.id
 WHERE m.provider_player_id = p.provider_player_id AND COALESCE(sk.is_national, st.is_national, false) = {national}
   AND m.last_seen_at = st.squad_checked_at
 ORDER BY m.last_seen_at DESC LIMIT 1
"""

TEAMS_OF_PLAYER = """
  LEFT JOIN LATERAL (""" + SQUAD_OF.format(national="false") + """) sq ON true
  LEFT JOIN LATERAL (""" + SQUAD_OF.format(national="true") + """) nsq ON true
  LEFT JOIN core.teams club ON club.id = COALESCE(sq.team_id, a.last_club_id)
  LEFT JOIN core.teams nat ON nat.id = COALESCE(nsq.team_id, a.last_national_id)
  LEFT JOIN core.teams last ON last.id = a.last_team_id
  LEFT JOIN core.team_kind ck ON ck.team_id = club.id
  LEFT JOIN core.team_kind nk ON nk.team_id = nat.id
"""
"""National or club is PrediGol's classification (core.team_kind: from the competitions a side plays), the
provider's flag where there is none yet - the provider flags some youth national sides as clubs."""

PLAYER_TEAMS_COLUMNS = """
       club.id AS team_id, club.name AS team, club.logo_url AS team_logo, nat.logo_url AS national_team_logo,
       CASE WHEN sq.team_id IS NOT NULL THEN 'squad' WHEN a.last_club_id IS NOT NULL THEN 'appearances' END
           AS club_source,
       nat.id AS national_team_id, nat.name AS national_team, last.id AS last_team_id, last.name AS last_team"""

PLAYERS_FOUND = """
SELECT p.id, p.provider_player_id, p.name, p.nationality, p.position, p.birth_date, p.photo_url,""" + PLAYER_TEAMS_COLUMNS + """,
       COALESCE(a.apps, 0) AS apps, a.minutes, a.goals, a.assists, a.avg_rating, a.last_played
  FROM unnest(%(ids)s::bigint[]) WITH ORDINALITY AS found(id, place)
  JOIN core.players p ON p.id = found.id
  LEFT JOIN LATERAL (""" + PLAYER_AGG + """) a ON true""" + TEAMS_OF_PLAYER + """
 ORDER BY found.place
"""
"""The players of a search, in its order, each with his figures. The search picks them first (``PLAYERS_NAMED`` or the reader's own index,
``search_v2``): until UX-374 every player whose name held the letters was added up before the first 50 were taken, and «son» - Johnson,
Andersson, Sonny… - ran out of its ten seconds."""

PLAYERS_NAMED = """
SELECT p.id FROM core.players p
 WHERE p.name ILIKE %(like)s OR p.lastname ILIKE %(like)s
 ORDER BY p.name, p.id
 LIMIT %(limit)s OFFSET %(offset)s
"""
"""Without the search index (``core.search_entries``), or for letters inside a word, which it does not look for: the names that hold them."""

TEAM_LIST_MATCHES = """
-- The matches a club's list adds up: this season's (the one of its last match in its domestic league), friendlies apart. Where no squad is
-- stored, and for a national side, all of the window. ``league``: that season of its domestic league.
WITH team AS (
    SELECT t.id, t.squad_checked_at, COALESCE(k.is_national, t.is_national, false) AS national
      FROM core.teams t LEFT JOIN core.team_kind k ON k.team_id = t.id
     WHERE t.id = %(team)s
), listed AS (
    SELECT 1 FROM core.squad_members m JOIN team ON team.id = m.team_id WHERE m.last_seen_at = team.squad_checked_at AND NOT team.national LIMIT 1
), league AS (
    SELECT cs.id, cs.season
      FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.status_group = 'finished'
       AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(at)s AND c.competition_type = 'domestic_league'
     ORDER BY f.kickoff_at DESC LIMIT 1
)
SELECT f.id, CASE WHEN f.home_team_id = %(team)s THEN 'home' ELSE 'away' END AS side, (SELECT id FROM league) AS league
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  JOIN core.competitions c ON c.id = cs.competition_id
 WHERE (f.home_team_id = %(team)s OR f.away_team_id = %(team)s) AND f.kickoff_at > %(since)s AND f.kickoff_at <= %(at)s
   AND (NOT EXISTS (SELECT 1 FROM listed)
        OR (c.type <> 'friendly' AND cs.season = COALESCE((SELECT season FROM league), cs.season)))
"""

PLAYERS_OF_TEAM = """
-- A club's squad NOW: the provider's newest answer, read as SQUAD_OF reads it. Where no squad is stored, and for a national side, it is who
-- has played for it (``played``, from its matches: ``fbi.api.services.player_appearances``); a club's list then leaves out the men whom
-- another club lists today.
WITH team AS (
    SELECT t.id, t.name, t.logo_url, t.squad_checked_at, COALESCE(k.is_national, t.is_national, false) AS national
      FROM core.teams t LEFT JOIN core.team_kind k ON k.team_id = t.id
     WHERE t.id = %(team)s
), listed AS (
    SELECT m.provider_player_id, m.shirt_number, m.position
      FROM core.squad_members m JOIN team ON team.id = m.team_id
     WHERE m.last_seen_at = team.squad_checked_at AND NOT team.national
), members AS (
    SELECT l.provider_player_id, l.shirt_number, l.position FROM listed l
    UNION ALL
    SELECT a.provider_player_id, NULL, NULL
      FROM unnest(%(played)s::int[]) AS a(provider_player_id) CROSS JOIN team
     WHERE NOT EXISTS (SELECT 1 FROM listed)
       AND (team.national OR NOT EXISTS (
            SELECT 1 FROM core.squad_members m JOIN core.teams st ON st.id = m.team_id
              LEFT JOIN core.team_kind sk ON sk.team_id = st.id
             WHERE m.provider_player_id = a.provider_player_id AND m.team_id <> team.id
               AND m.last_seen_at = st.squad_checked_at AND NOT COALESCE(sk.is_national, st.is_national, false)))
)
SELECT p.id, p.provider_player_id, p.name, p.nationality, COALESCE(p.position, m.position) AS position, p.birth_date, p.photo_url,
       team.id AS team_id, team.name AS team, team.logo_url AS team_logo, NULL::text AS national_team_logo,
       CASE WHEN EXISTS (SELECT 1 FROM listed) THEN 'squad' ELSE 'appearances' END AS club_source, NULL::bigint AS national_team_id,
       NULL::text AS national_team, NULL::bigint AS last_team_id, NULL::text AS last_team, m.shirt_number
  FROM members m CROSS JOIN team JOIN core.players p ON p.provider_player_id = m.provider_player_id
"""

PLAYERS_ACTIVE = """
WITH recent AS (
    SELECT ps.provider_player_id, count(*)::int AS apps, sum(ps.minutes)::int AS minutes,
           sum(ps.goals)::int AS goals, sum(ps.assists)::int AS assists,
           round(avg(NULLIF(ps.rating, 0)), 2) AS avg_rating,
           max(f.kickoff_at) AS last_played,
           (array_agg(t.id ORDER BY f.kickoff_at DESC))[1] AS last_team_id,
           (array_agg(t.id ORDER BY f.kickoff_at DESC)
                FILTER (WHERE NOT COALESCE(k.is_national, t.is_national, false)))[1] AS last_club_id,
           (array_agg(t.id ORDER BY f.kickoff_at DESC)
                FILTER (WHERE COALESCE(k.is_national, t.is_national, false)))[1] AS last_national_id
      FROM core.fixtures f JOIN core.fixture_player_stats_sided ps ON ps.fixture_id = f.id
      JOIN core.teams t ON t.id = CASE ps.team_side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END
      LEFT JOIN core.team_kind k ON k.team_id = t.id
     WHERE f.kickoff_at > %(recent)s AND f.kickoff_at <= %(at)s AND ps.minutes > 0
     GROUP BY ps.provider_player_id
)
SELECT p.id, p.provider_player_id, p.name, p.nationality, p.position, p.birth_date, p.photo_url,""" + PLAYER_TEAMS_COLUMNS + """,
       a.apps, a.minutes, a.goals, a.assists, a.avg_rating, a.last_played
  FROM recent a JOIN core.players p ON p.provider_player_id = a.provider_player_id""" + TEAMS_OF_PLAYER + """
 ORDER BY a.goals DESC NULLS LAST, a.avg_rating DESC NULLS LAST, p.name
 LIMIT %(limit)s OFFSET %(offset)s
"""

PLAYER_NUMBER = "SELECT p.provider_player_id FROM core.players p WHERE p.id = %(id)s"

PLAYER_FILE = """
SELECT p.id, p.provider_player_id, p.name, p.nationality, p.position, p.birth_date, p.photo_url, p.firstname,
       p.lastname, p.height_cm, p.weight_kg,""" + PLAYER_TEAMS_COLUMNS + """
  FROM core.players p
 {last}""" + TEAMS_OF_PLAYER + """
 WHERE p.id = %(id)s
"""

PLAYER = PLAYER_FILE.format(last="""CROSS JOIN (SELECT %(last_team)s::bigint AS last_team_id, %(last_club)s::bigint AS last_club_id,
                   %(last_national)s::bigint AS last_national_id) a""")
"""A player's file and his teams. The ones of his last matches come from ``fbi.api.services.player_appearances``, which has just read them all;
until UX-389 this query added his sheets up again, a third of what his page read from the disk, and what it gave was thrown away."""

PLAYER_BY_SHEETS = PLAYER_FILE.format(last="LEFT JOIN LATERAL (" + PLAYER_AGG + ") a ON true")
"""The same for a reader that has not read his matches (C-09, ``fbi.api.services.profiles``): his last teams, from his sheets after ``since``."""

PLAYER_ABSENCES = """
SELECT a.fixture_id, f.kickoff_at, a.absence_type AS type, a.reason
  FROM core.player_absences a LEFT JOIN core.fixtures f ON f.id = a.fixture_id
 WHERE a.provider_player_id = %(pid)s
 ORDER BY f.kickoff_at DESC NULLS LAST LIMIT 25
"""

PLAYER_TRANSFERS = f"""
SELECT CASE WHEN {POSSIBLE_DATE_SQL.format(day="x.transfer_date", born="p.birth_date")} THEN x.transfer_date END AS transfer_date, x.type, ti.id AS team_in_id, x.team_in_id AS team_in_provider_id, x.team_in_name AS team_in,
       tout.id AS team_out_id, x.team_out_id AS team_out_provider_id, x.team_out_name AS team_out,
       x.observed_at, x.payload_hash, x.normalizer_version
  FROM core.player_transfers_latest x
  LEFT JOIN core.teams ti ON ti.provider_team_id = x.team_in_id
  LEFT JOIN core.teams tout ON tout.provider_team_id = x.team_out_id
  LEFT JOIN core.players p ON p.provider_player_id = x.provider_player_id
 WHERE x.provider_player_id = %(pid)s
 ORDER BY x.ordinal
"""
"""A date that cannot be true is not said: the move stays without one."""

PLAYER_SIDELINED = """
SELECT type, start_date AS start, end_date AS "end", observed_at, payload_hash, normalizer_version
  FROM core.person_sidelined_latest WHERE person_kind = 'player' AND provider_person_id = %(pid)s ORDER BY ordinal
"""

PLAYER_TROPHIES = """
SELECT t.league, t.country, t.season, t.place, t.observed_at, t.payload_hash, t.normalizer_version
  FROM core.person_trophies_latest t
 WHERE t.person_kind = 'player' AND t.provider_person_id = %(pid)s
   AND NOT (t.season IS NULL AND EXISTS (
        SELECT 1 FROM core.person_trophies_latest d
         WHERE d.person_kind = t.person_kind AND d.provider_person_id = t.provider_person_id AND d.season IS NOT NULL
           AND d.league IS NOT DISTINCT FROM t.league AND d.country IS NOT DISTINCT FROM t.country
           AND d.place IS NOT DISTINCT FROM t.place))
 ORDER BY t.ordinal
"""
"""The provider's trophies, without its group rows: /trophies follows the dated entries of a competition and
place with one more entry whose season is null (4 Oct 2026: 672 of 1,285 groups, never a group on its own) - a
summary of the group, not another trophy. Stored as sent; a season-less entry with no dated sibling is shown."""

PERSON_CHECKS = """
SELECT feed, max(checked_at) AS checked_at FROM core.reference_checks
 WHERE target = %(key)s AND feed IN ('sidelined_players', 'trophies_players', 'players_teams') GROUP BY feed
"""

PLAYER_PROVIDER_SEASONS = """
SELECT s.season, s.provider_league_id, c.id AS competition_id, c.name AS competition, s.provider_team_id,
       t.id AS team_id, t.name AS team, COALESCE(k.is_national, t.is_national) AS national, s.appearances, s.lineups,
       s.minutes, s.goals, s.assists, s.yellow_cards, s.red_cards, NULLIF(s.rating, 0) AS rating, s.observed_at,
       s.payload_hash, s.normalizer_version
  FROM core.player_season_stats_latest s
  LEFT JOIN core.competitions c ON c.provider_league_id = s.provider_league_id
  LEFT JOIN core.teams t ON t.provider_team_id = s.provider_team_id
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE s.provider_player_id = %(pid)s
 ORDER BY s.season DESC, s.appearances DESC NULLS LAST, c.name, s.provider_team_id
"""
"""The provider's season aggregates of a player (newest row per player, competition, season and team). A rating of 0
is the provider's "not rated", shown as none."""

PLAYER_CAREER = """
SELECT x.provider_team_id, t.id AS team_id, COALESCE(x.team_name, t.name) AS team,
       COALESCE(x.team_logo, t.logo_url) AS team_logo, COALESCE(k.is_national, t.is_national) AS national, x.seasons,
       x.observed_at, x.payload_hash, x.normalizer_version
  FROM core.player_team_seasons_latest x
  LEFT JOIN core.teams t ON t.provider_team_id = x.provider_team_id
  LEFT JOIN core.team_kind k ON k.team_id = t.id
 WHERE x.provider_player_id = %(pid)s
 ORDER BY x.ordinal
"""

PLAYER_SPELLS = """
SELECT s.provider_team_id, t.id AS team_id, COALESCE(t.name, s.team_name) AS team, s.valid_from, s.valid_to, s.source,
       s.matches, s.last_evidence, s.via
  FROM core.player_spells s
  LEFT JOIN core.teams t ON t.provider_team_id = s.provider_team_id
 WHERE s.provider_player_id = %(pid)s
 ORDER BY s.ordinal DESC
"""
"""The player's streaks at clubs (``fbi.people.spells``), newest first."""

PLAYER_NATIONAL_CAPS = """
SELECT c.fixture_id, f.kickoff_at, c.team_id, t.name AS team, o.id AS opponent_id, o.name AS opponent, comp.name AS competition,
       c.is_starter, c.appeared, c.minutes,
       CASE WHEN r.fixture_id IS NULL THEN NULL WHEN f.home_team_id = c.team_id THEN r.goals_home ELSE r.goals_away END AS goals_for,
       CASE WHEN r.fixture_id IS NULL THEN NULL WHEN f.home_team_id = c.team_id THEN r.goals_away ELSE r.goals_home END AS goals_against
  FROM core.player_national_caps c
  JOIN core.fixtures f ON f.id = c.fixture_id
  JOIN core.teams t ON t.id = c.team_id
  LEFT JOIN core.teams o ON o.id = CASE WHEN f.home_team_id = c.team_id THEN f.away_team_id ELSE f.home_team_id END
  LEFT JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  LEFT JOIN core.competitions comp ON comp.id = cs.competition_id
  LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
 WHERE c.provider_player_id = %(pid)s
 ORDER BY f.kickoff_at DESC, c.fixture_id DESC
 LIMIT 200
"""
"""The player's matches with a senior national team (``fbi.people.caps``), newest first."""

REFERENCE_SEASONS = """
SELECT cs.id, cs.season, cs.is_current,
       EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished') AS played
  FROM core.competition_seasons cs WHERE cs.competition_id = %(c)s
 ORDER BY (EXISTS (SELECT 1 FROM core.season_leaders l WHERE l.competition_season_id = cs.id)
           OR EXISTS (SELECT 1 FROM core.season_rounds r WHERE r.competition_season_id = cs.id)) DESC,
          cs.is_current DESC, cs.season DESC
"""

COMPETITION_LEADERS = """
WITH reads AS (
SELECT k.list, (SELECT max(x.observed_at) FROM core.season_leaders x
                 WHERE x.competition_season_id = %(cs)s AND x.list = k.list) AS observed_at
  FROM unnest(ARRAY['topscorers', 'topassists', 'topyellowcards', 'topredcards']) AS k(list)
), season AS MATERIALIZED (
SELECT f.id FROM core.fixtures f WHERE f.competition_season_id = %(cs)s
), unrated AS MATERIALIZED (
SELECT ps.provider_player_id, count(*)::int AS n
  FROM season s JOIN core.fixture_player_stats ps ON ps.fixture_id = s.id
 WHERE ps.rating = 0 AND ps.minutes > 0
 GROUP BY ps.provider_player_id
)
SELECT l.list, l.ordinal + 1 AS rank, l.provider_player_id, p.id AS player_id, l.player_name AS name,
       coalesce(l.photo_url, p.photo_url) AS photo_url, t.id AS team_id, l.provider_team_id, l.team_name AS team,
       t.logo_url AS team_logo, l.appearances, l.minutes, l.goals, l.assists, l.penalties_scored, l.yellow_cards,
       l.yellowred_cards, l.red_cards, NULLIF(l.rating, 0) AS rating, coalesce(u.n, 0) AS unrated_matches,
       l.observed_at, l.payload_hash, l.normalizer_version
  FROM reads r
  JOIN core.season_leaders l ON l.competition_season_id = %(cs)s AND l.list = r.list AND l.observed_at = r.observed_at
  LEFT JOIN core.players p ON p.provider_player_id = l.provider_player_id
  LEFT JOIN core.teams t ON t.provider_team_id = l.provider_team_id
  LEFT JOIN unrated u ON u.provider_player_id = l.provider_player_id
 ORDER BY l.list, l.ordinal
"""
"""Each list as last read (UX-361). Its newest read comes from the index, not from every read of the season as
``core.season_leaders_latest`` does, and the matches without a rating are counted once, over the season's own sheets: each leader's
whole career used to be read for it, and the page of a big league waited 5 to 9 seconds for its scorers."""

LEADER_PEOPLE = """
SELECT p.provider_player_id, p.id AS player_id, p.name, p.photo_url FROM core.players p WHERE p.provider_player_id = ANY(%(ids)s)
"""

LEADER_CLUBS = """
SELECT t.id AS team_id, t.provider_team_id, t.name AS team, t.logo_url AS team_logo FROM core.teams t WHERE t.id = ANY(%(ids)s)
"""
"""IA-503: who the men of the lists counted from the matches are (``fbi.knowledge.season_leaders``), and their clubs."""

COMPETITION_ROUNDS = """
SELECT ordinal, round, dates, observed_at, payload_hash, normalizer_version
  FROM core.season_rounds
 WHERE competition_season_id = %(cs)s
   AND observed_at = (SELECT max(x.observed_at) FROM core.season_rounds x WHERE x.competition_season_id = %(cs)s)
 ORDER BY ordinal
"""

CURRENT_ROUNDS = """
SELECT rounds, observed_at FROM core.season_current_round WHERE competition_season_id = %(cs)s
 ORDER BY observed_at DESC LIMIT 1
"""

STAGE_CALENDAR = """
SELECT (cs.id = %(cs)s) AS now, f.round, f.home_team_id, f.away_team_id, f.status_group
  FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
 WHERE f.status_group <> 'cancelled'
   AND (cs.id = %(cs)s OR cs.id = (
        SELECT p.id FROM core.competition_seasons p JOIN core.competition_seasons mine ON mine.id = %(cs)s
         WHERE p.competition_id = mine.competition_id AND p.season < mine.season ORDER BY p.season DESC LIMIT 1))
"""
"""PM-05-08 (BE-121): every match of the season and of the season before it, by its round - the calendar a league stage has. The same
matches as ``fbi.ai.packet.STAGE_SQL`` (IA-347), so that «Jornada X de Y» and the chronicle agree on whether a calendar is whole. A
cancelled match is no part of a calendar."""

REFERENCE_CHECK = """
SELECT max(checked_at) AS checked_at FROM core.reference_checks WHERE feed = %(feed)s AND target = %(key)s
"""

PROVIDER_PREDICTIONS = """
SELECT observed_at, winner_team_id, winner_name, winner_comment, win_or_draw, under_over, goals_home, goals_away,
       advice, percent_home, percent_draw, percent_away, comparison, payload_hash, normalizer_version
  FROM core.provider_predictions WHERE fixture_id = %(f)s ORDER BY observed_at
"""

PREDICTION_CHECKS = """
SELECT count(*) AS n FROM core.reference_checks
 WHERE feed = 'predictions' AND target LIKE 'fixture:' || %(pf)s || ':%%'
"""

# ── Admin ──────────────────────────────────────────────────────────────────

ADMIN_FACTS = """
SELECT (SELECT version_num FROM public.alembic_version LIMIT 1) AS schema_revision,
       pg_database_size(current_database()) AS database_bytes
"""

BACKFILL_PROGRESS = """
SELECT kind, count(*)::int AS total,
       count(*) FILTER (WHERE status = 'done')::int AS done,
       count(*) FILTER (WHERE status = 'pending')::int AS pending,
       count(*) FILTER (WHERE status = 'running')::int AS running,
       count(*) FILTER (WHERE status = 'failed')::int AS failed,
       count(*) FILTER (WHERE status NOT IN ('done', 'pending', 'running', 'failed'))::int AS other,
       max(completed_at) AS last_completed_at
  FROM raw.backfill_tasks GROUP BY kind ORDER BY kind
"""

CAPTURES = """
WITH day AS (
    SELECT count(*) AS n, count(*) FILTER (WHERE captured_at > %(at)s - interval '1 hour') AS last_hour, max(captured_at) AS newest
      FROM market.odds_snapshots WHERE captured_at > %(at)s - interval '24 hours'
)
SELECT
  (SELECT last_hour FROM day) AS prematch_1h,
  (SELECT n FROM day) AS prematch_24h,
  coalesce((SELECT newest FROM day),
           (SELECT max(captured_at) FROM market.odds_snapshots WHERE captured_at > %(at)s - interval '7 days')) AS prematch_last,
  (SELECT count(*) FROM market.live_odds_current) AS live_quotes_now,
  (SELECT max(captured_at) FROM market.live_fixture_current) AS live_last,
  (SELECT count(*) FROM market.live_fixture_current
    WHERE captured_at > %(at)s - interval '5 minutes') AS live_priced_now,
  coalesce((SELECT max(finished_at) FROM raw.ingestion_runs
             WHERE job_type = 'live_odds_capture' AND status = 'completed' AND started_at > %(at)s - interval '24 hours'),
           (SELECT max(finished_at) FROM raw.ingestion_runs
             WHERE job_type = 'live_odds_capture' AND status = 'completed')) AS live_tick_last,
  (SELECT count(*) FROM core.fixture_live_states WHERE observed_at > %(at)s - interval '24 hours') AS match_states_24h,
  (SELECT max(observed_at) FROM core.fixture_live_states) AS match_states_last,
  (SELECT count(*) FROM core.fixtures WHERE kickoff_at BETWEEN %(at)s AND %(at)s + interval '7 days') AS upcoming_7d,
  (SELECT count(*) FROM core.fixtures WHERE status_group = 'finished') AS finished_total,
  (SELECT count(*) FROM core.fixtures WHERE status_group = 'scheduled' AND kickoff_at < %(at)s - interval '3 hours'
     AND kickoff_at > %(at)s - interval '7 days') AS awaiting_result,
  (SELECT count(*) FROM models.predictions WHERE created_at > %(at)s - interval '24 hours') AS predictions_24h,
  (SELECT count(*) FROM picks.pick_candidates WHERE evaluated_at > %(at)s - interval '24 hours') AS candidates_24h
"""
"""UX-369: the prices of the last day are read once (they were read three times, the last one over a week), and the last in-play
capture is looked for among the runs of the last day: the week and the whole ledger are read only when that day has none."""

RECENT_ERRORS = """
SELECT id AS run_id, job_type, status, started_at, last_error AS error
  FROM raw.ingestion_runs
 WHERE started_at > %(at)s - interval '72 hours' AND status IN ('failed', 'partial', 'aborted', 'interrupted', 'stale')
 ORDER BY started_at DESC LIMIT 30
"""

QUALITY_COUNTS = """
SELECT severity, count(*)::int AS n, max(last_seen_at) AS at
  FROM audit.data_quality_issues WHERE status = 'open' GROUP BY severity
"""


COMPETITION_SEASONS = """
SELECT cs.id, cs.season FROM core.competition_seasons cs
 WHERE cs.competition_id = %(c)s
   AND EXISTS (SELECT 1 FROM core.standings s WHERE s.competition_season_id = cs.id)
 ORDER BY cs.season DESC
"""

COMPETITION_ROUND_KEY = """
SELECT c.provider_league_id, c.competition_type FROM core.competitions c WHERE c.id = %(c)s
"""
"""IA-504: what the rounds of a competition are named with (``fbi.api.services.round_names``)."""

COMPETITION_ZONE_KEY = """
SELECT c.provider_league_id, c.country FROM core.competitions c WHERE c.id = %(c)s
"""
"""IA-391: what a competition's table zones are read with - the provider's league id (``fbi.ai.context.REVIEWED_ZONES``) and the
country (its confederation, ``fbi.competitions.confederation``)."""

COMPETITION_TABLE = """
SELECT s.group_key, s.rank, s.team_id, t.name AS team, t.logo_url AS team_logo, s.played, s.wins, s.draws,
       s.losses, s.goals_for, s.goals_against, s.points, s.form, s."group", s.goals_diff, s.description,
       s.zone_status, s.home_played, s.home_wins, s.home_draws, s.home_losses, s.home_goals_for,
       s.home_goals_against, s.away_played, s.away_wins, s.away_draws, s.away_losses, s.away_goals_for,
       s.away_goals_against
  FROM core.standings s JOIN core.teams t ON t.id = s.team_id
 WHERE s.competition_season_id = %(cs)s AND s.snapshot_at = %(at)s
 ORDER BY s.group_key, s.rank NULLS LAST, t.name
"""
"""One snapshot's rows of every table; the service keeps each table apart (``group_key``)."""
