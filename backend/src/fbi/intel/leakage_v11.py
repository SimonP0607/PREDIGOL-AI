"""Data-leakage audit - ``leak-audit-v11`` (IA-662, the owner's eighth axis): two rules of v9 said again, without the two things v9 takes for a leak that are not one.

WHY. Reading the nights of 22 to 29 Dec 2026 one by one: ``scenarios_known`` flagged 172 checks and ``tactics_known`` 127 on one night, and none was a packet that read
anything from after its moment.

* THE PLACE AMONG CLUBS LEVEL ON POINTS. Since 22 Dec a packet states the official order of clubs level on points where the provider's is known not to be it (IA-495,
  ``fbi.competitions.standing_order``). v9 asks for the provider's own ``rank``, so a side told as fifth where the provider files it sixth, with the same points and the
  same games of the same snapshot, is a violation every night: 6, 15, 22, 34, 29, 29, 19 and 18.
* A MATCH READ AGAIN BY ANOTHER JOB. v9 knows one re-read, the post-match job's (``core.detail_asks``). On 27 Dec at 22:22 UTC the loading of new leagues read the
  details of their past matches; at 22:24:53 the packets of 26 matches were built citing them; and from 22:27 the same loading read the same matches again in larger
  bundles, which moved ``fetched_at`` of their line-ups and rewrote their events. The matches had been played between 14 Nov and 26 Dec.

WHAT. It runs every night AFTER v9 and v10, over the same Bogotá day, and writes its own rows to ``intel.audit_checks`` with its own version. v9 is not changed, not run
again and its rows are never recomputed. The two rules keep their names, so the newest row of a night and rule - this one - is what a reader of the audit is shown; Gate B
reads neither of them (``fbi.ai.gate_b.AUDIT_RULES``). Each has a companion that is never a violation: how many checks were explained, so that a night is not clean in
silence (as ``final_started_explained`` of v10).

    scenarios_known            as v9's: the snapshot is of before the packet's moment and the kick-off; each side's team, points and games played are a row of
                               ``core.standings`` of that snapshot and group; and the reading of a second leg is the arithmetic of its aggregate. THE PLACE: the
                               provider's ``rank``, or - EXPLAINED - a place the points give at that snapshot: no better than one more than the clubs of the group
                               with more points, no worse than one more than the ones with as many or more (``fbi.intel.scenarios._best_worst``, the same interval
                               the block itself is held to). A place outside it is a violation, as are points or games the snapshot does not hold.
    scenarios_rank_explained   ``n_checked`` is the number of sides explained that way and its examples are packet ids. Never a violation.
    tactics_known              as v9's, check by check. A row written after the packet's moment - the line-up of a match the block says it read the sheet of, the
                               events of one it says it read events of - also counts as read by then, EXPLAINED, when the match had its result by the moment and
                               its details were in the store by then: for a sheet, a line-up of that side first seen by the moment (``first_seen_at``); for either,
                               a body of the provider's details (``/fixtures?ids=``) that names the match, fetched between its kick-off and the moment
                               (``raw.ingestion_payloads``, which keeps a body under the first run that fetched it). Without that, it is a violation as in v9.
    tactics_reread_explained   ``n_checked`` is the number of cited matches explained that way and its examples are packet ids. Never a violation.

What stays a violation in both: a snapshot, a result or a match of after the moment; another team's match; a sample that is not the last ten; goals the matches read did
not have. Nothing here writes but ``audit_day``'s rows (the caller commits).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.ai.calendar import day_bounds
from fbi.intel import tactics
from fbi.intel.leakage import PACKETS, _int, _reread

VERSION: Final = "leak-audit-v11"
BASE_VERSION: Final = "leak-audit-v9"
"""The audit whose two rules v11 says again (``fbi.intel.leakage.VERSION``; a test holds the two equal)."""
DETAILS: Final = "/fixtures"
"""The provider's request that brings the events and the line-ups of a match (``fbi.providers.api_football``: «/fixtures?ids=»)."""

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
                      OR COALESCE({_int("b.blk", "{goals,total_against}")}, 0) IS DISTINCT FROM COALESCE(s.ga, 0)
                      OR COALESCE({_int("b.blk", "{with_the_score,half_time,n}")}, 0) IS DISTINCT FROM COALESCE(ht.n, 0)) THEN 'bad' ELSE 'ok' END
      FROM b LEFT JOIN s ON s.packet_id = b.packet_id AND s.side = b.side
             LEFT JOIN ht ON ht.packet_id = b.packet_id AND ht.side = b.side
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
"""v9's ``tactics_known``, check by check (a cited match; the sample and the goals of a side; a known match left out), with a verdict in the place of its yes or no. Only
a cited match whose one fault is a row written after the moment has a third answer, and the body is looked for only then."""

RULES: Final[tuple[tuple[str, str, str], ...]] = (("scenarios_known", "scenarios_rank_explained", SCENARIOS), ("tactics_known", "tactics_reread_explained", TACTICS))
"""Each rule, its companion and its statement, in the order the night writes them."""
RULE_NAMES: Final = tuple(name for rule, companion, _sql in RULES for name in (rule, companion))


def verdicts(conn: psycopg.Connection[Any], sql: str, start: datetime, end: datetime) -> dict[str, tuple[int, list[int]]]:
    """How many checks of a rule ended ``ok``, ``explained`` and ``bad`` on a day, with up to five packets of each."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"start": start, "end": end})
        found = {str(r["verdict"]): (int(r["n"]), [int(i) for i in r["examples"] or ()]) for r in cur.fetchall()}
    return {v: found.get(v, (0, [])) for v in ("ok", "explained", "bad")}


def audit_day(conn: psycopg.Connection[Any], *, day: date, at: datetime) -> dict[str, dict[str, Any]]:
    """Run the rules of v11 over the Bogotá ``day`` and write one row per rule and companion (``version = 'leak-audit-v11'``). The caller commits."""
    start, end = day_bounds(day)
    out: dict[str, dict[str, Any]] = {}
    with conn.cursor() as cur:
        for rule, companion, sql in RULES:
            found = verdicts(conn, sql, start, end)
            (ok, _), (explained, explained_in), (bad, bad_in) = found["ok"], found["explained"], found["bad"]
            out[rule] = {"checked": ok + explained + bad, "violations": bad, "examples": bad_in}
            out[companion] = {"checked": explained, "violations": 0, "examples": explained_in}
            for name in (rule, companion):
                cur.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s)", (day, at, VERSION, name, out[name]["checked"], out[name]["violations"], Jsonb(out[name]["examples"])))
    return out
