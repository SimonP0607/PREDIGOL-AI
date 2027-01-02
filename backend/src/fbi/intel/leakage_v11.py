"""Data-leakage audit - ``leak-audit-v11`` (IA-662 and IA-663, the owner's eighth axis): four rules of v9 said again, without the things v9 takes for a leak that are
not one.

WHY. Reading the nights of 17 to 30 Dec 2026 one by one: ``scenarios_known`` flagged 172 checks, ``tactics_known`` 127 on one night and 14 on four others,
``forecast_known`` 27 on five and ``h2h_known`` one, and none was a packet that read anything from after its moment.

* THE PLACE AMONG CLUBS LEVEL ON POINTS. Since 22 Dec a packet states the official order of clubs level on points where the provider's is known not to be it (IA-495,
  ``fbi.competitions.standing_order``). v9 asks for the provider's own ``rank``, so a side told as fifth where the provider files it sixth, with the same points and the
  same games of the same snapshot, is a violation every night: 6, 15, 22, 34, 29, 29, 19 and 18.
* A MATCH READ AGAIN BY ANOTHER JOB. v9 knows one re-read, the post-match job's (``core.detail_asks``). On 27 Dec at 22:22 UTC the loading of new leagues read the
  details of their past matches; at 22:24:53 the packets of 26 matches were built citing them; and from 22:27 the same loading read the same matches again in larger
  bundles, which moved ``fetched_at`` of their line-ups and rewrote their events. The matches had been played between 14 Nov and 26 Dec.
* A HALF-TIME SCORE THAT CAME, OR WENT, AFTER THE PACKET (IA-663). On 19 Dec the provider gave the score at the break of a match with its result, took it away
  that night and gave it back two mornings later. The packets of the next match of that side, built meanwhile, counted the matches with a score at the break that the
  table held then - one more, and then one fewer, than it held when the night read them: three checks of the night of the 19th, eight of the 20th and one of the 21st.
* A FORECAST BEING WRITTEN (IA-663). The pass that states PrediGol's forecasts stamps them with the moment it began and writes them in the one commit it ends with, two
  minutes later at the median and up to seven. A packet built meanwhile carries the forecast before it, and v9 finds a newer one "known" by then: 15, 7, 1, 1 and 3.
* A MEETING READ AGAIN (IA-663). The head-to-head says whether a coach had changed since a meeting when a line-up of it was fetched by the packet's moment. The
  post-match job reads a match again 26 hours after its kick-off, which moves ``fetched_at``: a packet built between the two, for sides that had met the day before, is
  one check of 17 Dec.

WHAT. It runs every night AFTER v9 and v10, over the same Bogotá day, and writes its own rows to ``intel.audit_checks`` with its own version. v9 is not changed, not run
again and its rows are never recomputed. The rules keep their names, so the newest row of a night and rule - this one - is what a reader of the audit is shown; Gate B
reads none of them (``fbi.ai.gate_b.AUDIT_RULES``). Each has its companions, which are never a violation: how many checks were explained, so that a night is not clean
in silence (as ``final_started_explained`` of v10).

    scenarios_known               as v9's: the snapshot is of before the packet's moment and the kick-off; each side's team, points and games played are a row of
                                  ``core.standings`` of that snapshot and group; and the reading of a second leg is the arithmetic of its aggregate. THE PLACE: the
                                  provider's ``rank``, or - EXPLAINED - a place the points give at that snapshot: no better than one more than the clubs of the group
                                  with more points, no worse than one more than the ones with as many or more (``fbi.intel.scenarios._best_worst``, the same
                                  interval the block itself is held to). A place outside it is a violation, as are points or games the snapshot does not hold.
    scenarios_rank_explained      ``n_checked`` is the number of sides explained that way and its examples are packet ids. Never a violation.
    tactics_known                 as v9's, check by check. A row written after the packet's moment - the line-up of a match the block says it read the sheet of,
                                  the events of one it says it read events of - also counts as read by then, EXPLAINED, when the match had its result by the moment
                                  and its details were in the store by then: for a sheet, a line-up of that side first seen by the moment (``first_seen_at``); for
                                  either, a body of the provider's details (``/fixtures?ids=``) that names the match, fetched between its kick-off and the moment
                                  (``raw.ingestion_payloads``, which keeps a body under the first run that fetched it). Without that, it is a violation as in v9.
                                  And the matches with a score at the break: the number the table holds today, or - EXPLAINED - the number it held at the moment,
                                  which is today's less the matches whose score at the break came after it and plus the ones whose score at the break was taken
                                  away after it (``core.fixture_result_revisions``: what the first change of the score observed after the moment found at the
                                  break is what the match had then). Any other number is a violation, as are the goals of the matches read.
    tactics_reread_explained      ``n_checked`` is the number of cited matches explained by a re-read and its examples are packet ids. Never a violation.
    tactics_half_time_explained   ``n_checked`` is the number of sides explained by a score at the break that came or went after the moment. Never a violation.
    forecast_known                as v9's: the forecast a packet carries is of before its moment and is a row of ``models.match_forecasts`` with that model. A newer
                                  one of the same market and line, stated by the moment, is a violation unless - EXPLAINED - the pass that stated each of them
                                  (``raw.ingestion_runs``, the ``pick_pipeline`` whose ``at`` is the forecast's ``known_at``) had not closed by the moment: nothing
                                  a pass writes can be read before the commit it ends with. A forecast no pass of that moment answers for is a violation.
    forecast_pass_open_explained  ``n_checked`` is the number of markets explained that way and its examples are packet ids. Never a violation.
    h2h_known                     as v9's, check by check. A meeting the block says a coach had or had not changed since, with no line-up of it fetched by the
                                  moment, is EXPLAINED when a line-up of it was first seen by then (``first_seen_at``, which a re-read does not move).
    h2h_reread_explained          ``n_checked`` is the number of meetings explained that way and its examples are packet ids. Never a violation.

What stays a violation: a snapshot, a result, a match or a forecast of after the moment; another team's match; a sample that is not the last ten; goals the matches read
did not have; a forecast that was there to be read. And one thing that is not a leak and cannot be told from one yet: a match the provider files under ANOTHER CLUB
after the moment (22 Dec, a friendly it had given to Cruz Azul and gave to Cruz Azul Hidalgo three days later) - nothing keeps the clubs a match had before.
Nothing here writes but ``audit_day``'s rows (the caller commits).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.ai.calendar import day_bounds
from fbi.intel import h2h, tactics
from fbi.intel.leakage import FINISHED, PACKETS, _int, _reread

VERSION: Final = "leak-audit-v11"
BASE_VERSION: Final = "leak-audit-v9"
"""The audit whose two rules v11 says again (``fbi.intel.leakage.VERSION``; a test holds the two equal)."""
DETAILS: Final = "/fixtures"
"""The provider's request that brings the events and the line-ups of a match (``fbi.providers.api_football``: «/fixtures?ids=»)."""
SCORE: Final = "score"
"""The kind of a row of ``core.fixture_result_revisions`` that a change of the score writes (``core.log_result_revision``, migration 0080); the other kind is a
change of the match's status."""

_LEVEL: Final = """(SELECT count(*) FROM core.standings o WHERE o.competition_season_id = st.competition_season_id AND o.snapshot_at = st.snapshot_at
                          AND o.group_key = st.group_key AND o.team_id <> st.team_id AND o.points {than} st.points)"""
"""How many other clubs of the same table have more points (``>``), or as many or more (``>=``)."""

SCENARIOS: Final = f"""
WITH p AS ({PACKETS}), b AS (
    SELECT p.id AS packet_id, p.fixture_id, p.as_of, (p.content #>> '{{fixture,kickoff_at}}')::timestamptz AS kickoff,
           (p.content #>> '{{scenarios,table,snapshot_at}}')::timestamptz AS snap,
           p.content #>> '{{scenarios,table,group}}' AS grp, p.content #> '{{scenarios,table}}' AS tbl
      FROM p WHERE jsonb_typeof(p.content #> '{{scenarios,table}}') = 'object'),
s AS (
    SELECT b.packet_id, b.fixture_id, b.snap, b.grp, {_int("b.tbl", "{side,team_id}", side=True)} AS team, {_int("b.tbl", "{side,rank_now}", side=True)} AS place,
           {_int("b.tbl", "{side,points_now}", side=True)} AS points, {_int("b.tbl", "{side,played}", side=True)} AS played
      FROM b CROSS JOIN (VALUES ('home'), ('away')) AS v(side) WHERE jsonb_typeof(b.tbl -> v.side) = 'object'),
t AS (
    SELECT b.packet_id, CASE WHEN b.snap IS NULL OR b.snap > b.as_of OR b.snap > b.kickoff THEN 'bad' ELSE 'ok' END AS verdict FROM b
    UNION ALL
    SELECT s.packet_id,
           CASE WHEN st.team_id IS NULL OR s.place IS NULL THEN 'bad'
                WHEN st.rank = s.place THEN 'ok'
                WHEN s.place >= 1 + {_LEVEL.format(than=">")} AND s.place <= 1 + {_LEVEL.format(than=">=")} THEN 'explained'
                ELSE 'bad' END AS verdict
      FROM s LEFT JOIN core.fixtures g ON g.id = s.fixture_id
      LEFT JOIN core.standings st ON st.competition_season_id = g.competition_season_id AND st.team_id = s.team AND st.snapshot_at = s.snap
                                 AND st.group_key = s.grp AND st.points = s.points AND st.played = s.played),
l AS (
    SELECT p.id AS packet_id, {_int("p.content", "{scenarios,tie,lead_home_side}")} AS lead,
           {_int("p.content", "{scenarios,tie,aggregate_before,home_side}")} AS ah,
           {_int("p.content", "{scenarios,tie,aggregate_before,away_side}")} AS aa,
           {_int("p.content", "{phase,tie,aggregate_before,home_side}")} AS ph,
           {_int("p.content", "{phase,tie,aggregate_before,away_side}")} AS pa,
           {_int("p.content", "{scenarios,tie,home_side,ahead_if_margin_at_least}")} AS h_ahead,
           {_int("p.content", "{scenarios,tie,home_side,level_if_margin}")} AS h_level,
           {_int("p.content", "{scenarios,tie,home_side,behind_if_margin_at_most}")} AS h_behind,
           {_int("p.content", "{scenarios,tie,away_side,ahead_if_margin_at_least}")} AS a_ahead,
           {_int("p.content", "{scenarios,tie,away_side,level_if_margin}")} AS a_level,
           {_int("p.content", "{scenarios,tie,away_side,behind_if_margin_at_most}")} AS a_behind
      FROM p WHERE p.content #>> '{{scenarios,tie,kind}}' = 'second_leg'
               AND jsonb_typeof(p.content #> '{{scenarios,tie,aggregate_before}}') = 'object'),
k AS (
    SELECT l.packet_id,
           CASE WHEN (l.ah IS DISTINCT FROM l.ph OR l.aa IS DISTINCT FROM l.pa OR l.lead IS DISTINCT FROM l.ah - l.aa
                      OR l.h_ahead IS DISTINCT FROM 1 - l.lead OR l.h_level IS DISTINCT FROM -l.lead
                      OR l.h_behind IS DISTINCT FROM -l.lead - 1 OR l.a_ahead IS DISTINCT FROM l.lead + 1
                      OR l.a_level IS DISTINCT FROM l.lead OR l.a_behind IS DISTINCT FROM l.lead - 1) THEN 'bad' ELSE 'ok' END AS verdict
      FROM l)
SELECT c.verdict, count(*) AS n, (array_agg(DISTINCT c.packet_id))[1:5] AS examples
  FROM (SELECT * FROM t UNION ALL SELECT * FROM k) c GROUP BY c.verdict
"""
"""v9's ``scenarios_known`` with a verdict in the place of its yes or no: the three parts are v9's, and only the place of a side has a third answer."""

_BODY: Final = f"""EXISTS (SELECT 1 FROM raw.ingestion_payloads ip
                            WHERE ip.endpoint = '{DETAILS}' AND ip.http_status = 200 AND ip.fetched_at <= m.as_of AND ip.fetched_at >= m.played_at
                              AND (ip.params ->> 'ids') IS NOT NULL
                              AND m.provider_fixture_id::text = ANY (string_to_array(ip.params ->> 'ids', '-')))"""
"""A body of the match's details fetched between its kick-off and the packet's moment: the newest first (the index of the endpoint by its moment), so one read minutes
before the packet is found at once; only a match with none is looked for all the way back to its kick-off."""

TACTICS: Final = f"""
WITH p AS ({PACKETS}), b AS (
    SELECT p.id AS packet_id, p.as_of, (p.content #>> '{{fixture,kickoff_at}}')::timestamptz AS kickoff, v.side,
           CASE WHEN (p.content #>> ARRAY['fixture', v.side, 'id']) ~ '^[0-9]{{1,15}}$'
                THEN (p.content #>> ARRAY['fixture', v.side, 'id'])::bigint END AS team,
           p.content #> ARRAY['dossier', 'tactics', v.side] AS blk
      FROM p CROSS JOIN (VALUES ('home'), ('away')) AS v(side)
     WHERE jsonb_typeof(p.content #> ARRAY['dossier', 'tactics', v.side, 'fixtures']) = 'array'),
f AS (
    SELECT b.packet_id, b.side, b.team, b.kickoff, b.as_of, b.blk,
           CASE WHEN (x #>> '{{}}') ~ '^[0-9]{{1,15}}$' THEN (x #>> '{{}}')::bigint END AS fid
      FROM b CROSS JOIN LATERAL jsonb_array_elements(b.blk -> 'fixtures') AS x),
e AS (
    SELECT b.packet_id, b.side, b.team,
           CASE WHEN (x #>> '{{}}') ~ '^[0-9]{{1,15}}$' THEN (x #>> '{{}}')::bigint END AS fid
      FROM b CROSS JOIN LATERAL jsonb_array_elements(
               CASE WHEN jsonb_typeof(b.blk #> '{{read,events}}') = 'array' THEN b.blk #> '{{read,events}}'
                    ELSE '[]'::jsonb END) AS x),
s AS (
    SELECT e.packet_id, e.side,
           sum(CASE WHEN g.home_team_id = e.team THEN r.reg_goals_home ELSE r.reg_goals_away END) AS gf,
           sum(CASE WHEN g.home_team_id = e.team THEN r.reg_goals_away ELSE r.reg_goals_home END) AS ga
      FROM e JOIN core.fixtures g ON g.id = e.fid JOIN core.fixture_results r ON r.fixture_id = g.id GROUP BY 1, 2),
fl AS (
    SELECT f.packet_id, f.side, array_agg(f.fid) FILTER (WHERE f.fid IS NOT NULL) AS fids, min(g2.kickoff_at) AS first_kick
      FROM f LEFT JOIN core.fixtures g2 ON g2.id = f.fid GROUP BY f.packet_id, f.side),
ht AS (
    SELECT f.packet_id, f.side, count(*) AS n
      FROM f JOIN core.fixture_results r ON r.fixture_id = f.fid
     WHERE r.ht_goals_home IS NOT NULL AND r.ht_goals_away IS NOT NULL GROUP BY f.packet_id, f.side),
hl AS (
    SELECT f.packet_id, f.side,
           count(*) FILTER (WHERE r.ht_goals_home IS NOT NULL AND r.ht_goals_away IS NOT NULL AND NOT was.had) AS came,
           count(*) FILTER (WHERE (r.ht_goals_home IS NULL OR r.ht_goals_away IS NULL) AND was.had) AS went
      FROM f JOIN core.fixture_results r ON r.fixture_id = f.fid
     CROSS JOIN LATERAL (SELECT (v.old_state ->> 'ht_goals_home') IS NOT NULL AND (v.old_state ->> 'ht_goals_away') IS NOT NULL AS had
                           FROM core.fixture_result_revisions v
                          WHERE v.fixture_id = f.fid AND v.kind = '{SCORE}' AND v.observed_at > f.as_of
                          ORDER BY v.observed_at, v.id LIMIT 1) was
     GROUP BY f.packet_id, f.side),
m AS (
    SELECT f.packet_id, f.as_of, f.fid, g.provider_fixture_id, g.kickoff_at AS played_at,
           CASE WHEN g.home_team_id = f.team THEN 'home' ELSE 'away' END AS team_side,
           (g.id IS NULL OR f.team IS NULL OR NOT (g.home_team_id = f.team OR g.away_team_id = f.team)
            OR g.kickoff_at >= f.kickoff OR g.kickoff_at < f.kickoff - interval '{tactics.WINDOW.days} days'
            OR r.settled_at IS NULL OR r.settled_at > f.as_of) AS wrong_match,
           (COALESCE((f.blk #> '{{read,events}}') @> to_jsonb(f.fid), false)
            AND NOT EXISTS (SELECT 1 FROM core.fixture_events ev
                             WHERE ev.fixture_id = f.fid AND (ev.fetched_at <= f.as_of OR {_reread("ev")}))) AS events_late,
           (COALESCE((f.blk #> '{{read,sheets}}') @> to_jsonb(f.fid), false)
            AND NOT EXISTS (SELECT 1 FROM core.fixture_lineups l
                             WHERE l.fixture_id = f.fid AND (l.fetched_at <= f.as_of OR {_reread("l")})
                               AND l.team_side = CASE WHEN g.home_team_id = f.team THEN 'home' ELSE 'away' END)) AS sheet_late
      FROM f LEFT JOIN core.fixtures g ON g.id = f.fid LEFT JOIN core.fixture_results r ON r.fixture_id = f.fid),
c AS (
    SELECT m.packet_id,
           CASE WHEN m.wrong_match THEN 'bad'
                WHEN NOT m.events_late AND NOT m.sheet_late THEN 'ok'
                WHEN CASE WHEN m.events_late THEN {_BODY} ELSE true END
                 AND CASE WHEN NOT m.sheet_late THEN true
                          WHEN EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = m.fid AND l.team_side = m.team_side
                                          AND l.first_seen_at <= m.as_of) THEN true
                          ELSE {_BODY} END THEN 'explained'
                ELSE 'bad' END AS verdict
      FROM m
    UNION ALL
    SELECT b.packet_id,
           CASE WHEN (b.team IS NULL OR jsonb_array_length(b.blk -> 'fixtures') > {tactics.N}
                      OR {_int("b.blk", "{n}")} IS DISTINCT FROM jsonb_array_length(b.blk -> 'fixtures')
                      OR NOT COALESCE((b.blk -> 'fixtures') @> COALESCE(b.blk #> '{{read,events}}', '[]'::jsonb)
                                      AND (b.blk -> 'fixtures') @> COALESCE(b.blk #> '{{read,sheets}}', '[]'::jsonb), false)
                      OR COALESCE({_int("b.blk", "{goals,total_for}")}, 0) IS DISTINCT FROM COALESCE(s.gf, 0)
                      OR COALESCE({_int("b.blk", "{goals,total_against}")}, 0) IS DISTINCT FROM COALESCE(s.ga, 0)) THEN 'bad'
                WHEN NOT (COALESCE({_int("b.blk", "{with_the_score,half_time,n}")}, 0) IS DISTINCT FROM COALESCE(ht.n, 0)) THEN 'ok'
                WHEN COALESCE({_int("b.blk", "{with_the_score,half_time,n}")}, 0) = COALESCE(ht.n, 0) - COALESCE(hl.came, 0) + COALESCE(hl.went, 0) THEN 'half_time'
                ELSE 'bad' END
      FROM b LEFT JOIN s ON s.packet_id = b.packet_id AND s.side = b.side
             LEFT JOIN ht ON ht.packet_id = b.packet_id AND ht.side = b.side
             LEFT JOIN hl ON hl.packet_id = b.packet_id AND hl.side = b.side
    UNION ALL
    SELECT b.packet_id,
           CASE WHEN EXISTS (SELECT 1 FROM core.fixtures g JOIN core.fixture_results r ON r.fixture_id = g.id
                              WHERE (g.home_team_id = b.team OR g.away_team_id = b.team) AND g.kickoff_at < b.kickoff
                                AND g.kickoff_at >= b.kickoff - interval '{tactics.WINDOW.days} days' AND r.settled_at <= b.as_of
                                AND g.id <> ALL (COALESCE(fl.fids, ARRAY[]::bigint[]))
                                AND (jsonb_array_length(b.blk -> 'fixtures') < {tactics.N} OR g.kickoff_at > fl.first_kick)) THEN 'bad' ELSE 'ok' END
      FROM b LEFT JOIN fl ON fl.packet_id = b.packet_id AND fl.side = b.side)
SELECT c.verdict, count(*) AS n, (array_agg(DISTINCT c.packet_id))[1:5] AS examples FROM c GROUP BY c.verdict
"""
"""v9's ``tactics_known``, check by check (a cited match; the sample and the goals of a side; a known match left out), with a verdict in the place of its yes or no. A
cited match whose one fault is a row written after the moment has a third answer, and the body is looked for only then; and a side whose one fault is the number of
matches with a score at the break has another (``half_time``), when the number told is the one the table held at the moment: today's, less the scores at the break
that came after it, plus the ones that were taken away after it."""

PASS: Final = "pick_pipeline"
"""The job that states PrediGol's forecast of a match (``fbi.picks.pipeline.run_pipeline``). It stamps every forecast of a pass with the moment the pass began
(``known_at``, the ``at`` of its row of ``raw.ingestion_runs``) and writes them all in the one commit the pass ends with, so nobody can read them before the pass
closes (``finished_at``, written right after that commit)."""

_OPEN: Final = f"""EXISTS (SELECT 1 FROM raw.ingestion_runs j
                            WHERE j.job_type = '{PASS}' AND j.started_at >= n.known_at - interval '1 minute' AND j.started_at <= n.known_at + interval '1 minute'
                              AND CASE WHEN (j.params ->> 'at') ~ '^[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}T[0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}([.][0-9]{{1,6}})?[+]00:00$'
                                       THEN (j.params ->> 'at')::timestamptz END = n.known_at
                              AND (j.finished_at IS NULL OR j.finished_at > m.as_of))"""
"""The pass that stated the forecast ``n`` - the one whose ``at`` is the forecast's ``known_at``, to the microsecond - had not closed by the packet's moment."""

_NEWER: Final = """SELECT 1 FROM models.match_forecasts n
                                  WHERE n.fixture_id = m.fixture_id AND n.version = m.version AND n.market_key = m.market
                                    AND n.line = m.line AND n.known_at > m.known_at AND n.known_at <= m.as_of"""
"""v9's own words for a forecast of the same market and line stated after the one the packet carries and by the packet's moment."""

FORECAST: Final = f"""
WITH p AS ({PACKETS}), m AS (
    SELECT p.id AS packet_id, p.fixture_id, p.as_of, p.content #>> '{{forecast,version}}' AS version,
           x ->> 'market' AS market, (x ->> 'line')::numeric AS line, (x ->> 'known_at')::timestamptz AS known_at,
           x ->> 'model' AS model
      FROM p CROSS JOIN LATERAL jsonb_array_elements(
             CASE WHEN jsonb_typeof(p.content #> '{{forecast,markets}}') = 'array'
                  THEN p.content #> '{{forecast,markets}}' ELSE '[]'::jsonb END) AS x
     WHERE jsonb_typeof(x) = 'object'),
c AS (
    SELECT m.packet_id,
           CASE WHEN (m.known_at IS NULL OR m.known_at > m.as_of
                      OR NOT EXISTS (SELECT 1 FROM models.match_forecasts f
                                      WHERE f.fixture_id = m.fixture_id AND f.version = m.version AND f.market_key = m.market
                                        AND f.line = m.line AND f.known_at = m.known_at AND f.model_name = m.model)) THEN 'bad'
                WHEN NOT EXISTS ({_NEWER}) THEN 'ok'
                WHEN NOT EXISTS ({_NEWER} AND NOT {_OPEN}) THEN 'explained'
                ELSE 'bad' END AS verdict
      FROM m)
SELECT c.verdict, count(*) AS n, (array_agg(DISTINCT c.packet_id))[1:5] AS examples FROM c GROUP BY c.verdict
"""
"""v9's ``forecast_known`` with a verdict in the place of its yes or no. The forecast a packet carries is of before its moment and is a row of the table, as in v9; a
newer one of the same market and line has a third answer when the pass that stated every such forecast was still open at the packet's moment."""

H2H: Final = f"""
WITH p AS ({PACKETS}), b AS (
    SELECT p.id AS packet_id, p.as_of, p.content -> 'h2h' AS blk,
           (p.content #>> '{{fixture,kickoff_at}}')::timestamptz AS kickoff,
           CASE WHEN (p.content #>> '{{fixture,home,id}}') ~ '^[0-9]{{1,15}}$' THEN (p.content #>> '{{fixture,home,id}}')::bigint END AS home_id,
           CASE WHEN (p.content #>> '{{fixture,away,id}}') ~ '^[0-9]{{1,15}}$' THEN (p.content #>> '{{fixture,away,id}}')::bigint END AS away_id
      FROM p WHERE jsonb_typeof(p.content #> '{{h2h,meetings}}') = 'array'),
m AS (
    SELECT b.packet_id, b.as_of, b.kickoff, b.home_id, b.away_id,
           CASE WHEN (x ->> 'fixture_id') ~ '^[0-9]{{1,15}}$' THEN (x ->> 'fixture_id')::bigint END AS leg,
           CASE WHEN (x ->> 'days_ago') ~ '^[0-9]{{1,6}}$' THEN (x ->> 'days_ago')::int END AS days_ago,
           (jsonb_typeof(x #> '{{coach_changed,home}}') = 'boolean'
            OR jsonb_typeof(x #> '{{coach_changed,away}}') = 'boolean') AS coach_claim
      FROM b CROSS JOIN LATERAL jsonb_array_elements(b.blk -> 'meetings') AS x WHERE jsonb_typeof(x) = 'object'),
ml AS (
    SELECT m.packet_id, array_agg(m.leg) FILTER (WHERE m.leg IS NOT NULL) AS legs, min(g2.kickoff_at) AS first_kick
      FROM m LEFT JOIN core.fixtures g2 ON g2.id = m.leg GROUP BY m.packet_id),
c AS (
    SELECT m.packet_id,
           CASE WHEN (g.id IS NULL OR g.kickoff_at >= m.kickoff OR r.settled_at IS NULL OR r.settled_at > m.as_of
                      OR NOT (g.status_short = ANY({FINISHED}))
                      OR NOT ((g.home_team_id = m.home_id AND g.away_team_id = m.away_id)
                              OR (g.home_team_id = m.away_id AND g.away_team_id = m.home_id))
                      OR m.days_ago IS DISTINCT FROM floor(extract(epoch FROM (m.kickoff - g.kickoff_at)) / 86400)::int) THEN 'bad'
                WHEN NOT COALESCE(m.coach_claim, false)
                  OR EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = m.leg AND l.fetched_at <= m.as_of) THEN 'ok'
                WHEN EXISTS (SELECT 1 FROM core.fixture_lineups l WHERE l.fixture_id = m.leg AND l.first_seen_at <= m.as_of) THEN 'explained'
                ELSE 'bad' END AS verdict
      FROM m LEFT JOIN core.fixtures g ON g.id = m.leg LEFT JOIN core.fixture_results r ON r.fixture_id = m.leg
    UNION ALL
    SELECT b.packet_id,
           CASE WHEN EXISTS (SELECT 1 FROM core.fixtures g JOIN core.fixture_results r ON r.fixture_id = g.id
                              WHERE ((g.home_team_id = b.home_id AND g.away_team_id = b.away_id)
                                     OR (g.home_team_id = b.away_id AND g.away_team_id = b.home_id))
                                AND g.kickoff_at < b.kickoff AND r.settled_at <= b.as_of AND g.status_short = ANY({FINISHED})
                                AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL
                                AND g.id <> ALL (COALESCE(ml.legs, ARRAY[]::bigint[]))
                                AND (jsonb_array_length(b.blk -> 'meetings') < {h2h.N} OR g.kickoff_at > ml.first_kick)) THEN 'bad' ELSE 'ok' END
      FROM b LEFT JOIN ml ON ml.packet_id = b.packet_id)
SELECT c.verdict, count(*) AS n, (array_agg(DISTINCT c.packet_id))[1:5] AS examples FROM c GROUP BY c.verdict
"""
"""v9's ``h2h_known``, check by check (a cited meeting; a known meeting left out), with a verdict in the place of its yes or no. Only a meeting whose one fault is that
no line-up of it says a moment of before the packet's has a third answer: a line-up of it first seen by then."""

RULES: Final[tuple[tuple[str, tuple[tuple[str, str], ...], str], ...]] = (
    ("scenarios_known", (("explained", "scenarios_rank_explained"),), SCENARIOS),
    ("tactics_known", (("explained", "tactics_reread_explained"), ("half_time", "tactics_half_time_explained")), TACTICS),
    ("forecast_known", (("explained", "forecast_pass_open_explained"),), FORECAST),
    ("h2h_known", (("explained", "h2h_reread_explained"),), H2H),
)
"""Each rule, the answers of its statement that are neither ``ok`` nor ``bad`` with the companion each is counted under, and its statement, in the order the night
writes them."""
RULE_NAMES: Final = tuple(name for rule, companions, _sql in RULES for name in (rule, *(companion for _answer, companion in companions)))


def verdicts(conn: psycopg.Connection[Any], sql: str, start: datetime, end: datetime, *, answers: tuple[str, ...] = ("explained",)
             ) -> dict[str, tuple[int, list[int]]]:
    """How many checks of a rule ended ``ok``, ``bad`` and each of its other ``answers`` on a day, with up to five packets of each. An answer the statement gives
    and the rule does not name is a violation: nothing is explained under a name nobody declared."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"start": start, "end": end})
        found = {str(r["verdict"]): (int(r["n"]), [int(i) for i in r["examples"] or ()]) for r in cur.fetchall()}
    out = {v: found.pop(v, (0, [])) for v in ("ok", *answers, "bad")}
    for n, examples in found.values():
        out["bad"] = (out["bad"][0] + n, sorted({*out["bad"][1], *examples})[:5])
    return out


def audit_day(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> dict[str, dict[str, Any]]:
    """Run the rules of v11 over the Bogotá ``day`` and write one row per rule and companion (``version = 'leak-audit-v11'``). The caller commits."""
    start, end = day_bounds(day)
    out: dict[str, dict[str, Any]] = {}
    with conn.cursor() as cur:
        for rule, companions, sql in RULES:
            found = verdicts(conn, sql, start, end, answers=tuple(answer for answer, _companion in companions))
            out[rule] = {"checked": sum(n for n, _examples in found.values()), "violations": found["bad"][0], "examples": found["bad"][1]}
            names = [rule]
            for answer, companion in companions:
                out[companion] = {"checked": found[answer][0], "violations": 0, "examples": found[answer][1]}
                names.append(companion)
            for name in names:
                cur.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s)", (day, at, VERSION, name, out[name]["checked"], out[name]["violations"], Jsonb(out[name]["examples"])))
    return out
