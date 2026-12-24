"""Points a match the provider filed under the wrong teams, or in the wrong order, at the two that played it.

    python -m scripts.reassign_fixture_teams --fixture 118562 --home 530 --away 548 --reason "..." --source https://...          # dry run
    python -m scripts.reassign_fixture_teams --fixture 118562 --home 530 --away 548 --reason "..." --source https://... --apply  # write it

24 Dec 2026 (BE-137): in seven matches the goals, as they came, give the score, and their scorers are the other team's (``against_the_score`` of
``python -m scripts.player_history sides``). In five of them the provider had changed the order of the two teams and not the score, so the page said the
loser won: the final of the 2020 Copa del Rey, the last match of the 2026 Irish league. In another the teams were two others. The score is right; what is
wrong is who the home side is. This writes only that:

* one match a run, already played, named by its ``core.fixtures`` id, and the two ``core.teams`` that played it, home first;
* only when its goals, as they came, give its score, and the men listed on the side of the scorers say so: the nearest other match of each one with either
  of the two teams. It takes five men who have one and four in five of them on the side they are asked to be (``fbi.people.sides``); anything else is refused;
* one ``audit.data_repairs`` row (rule ``fixture_teams_reassigned``): the pair the provider gives it, the pair it gets, why, and where it was read. From
  then on the sync keeps the teams while the provider repeats its pair, and files its lists by it (``fbi.ingestion.match_teams``).

A second run finds nothing to do. Nothing is deleted; the score, the goals, the prices and the picks are not touched - they follow the order the match had
when it was played. A list that did not (the statistics of the Irish one) is then the other way round, and the rule of the sides corrects it on its next pass. To undo it, set the two teams back to the row's ``before_value``. What was computed with the wrong teams (the
documents of the season, a rating) is computed again by its own job."""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import psycopg

from fbi.core.config import settings
from fbi.core.logging import configure as configure_logging
from fbi.core.version import code_version
from fbi.ingestion import match_teams
from fbi.people import sides

NEAR = timedelta(days=400)
MATCH_SQL = """
SELECT f.provider_fixture_id, f.kickoff_at, f.status_group, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away, c.name
  FROM core.fixtures f LEFT JOIN core.fixture_results r ON r.fixture_id = f.id
  JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id
 WHERE f.id = %s
"""
TEAMS_SQL = "SELECT id, name FROM core.teams WHERE id = ANY(%s)"
GOALS_SQL = """
SELECT count(*) FILTER (WHERE team_side = 'home'), count(*) FILTER (WHERE team_side = 'away') FROM core.fixture_events
 WHERE fixture_id = %s AND event_type = 'Goal' AND detail IN ('Normal Goal', 'Penalty', 'Own Goal') AND COALESCE(comments, '') <> 'Penalty Shootout'
"""
"""The goals of each side as they came: a goal is of the team that got it, an own goal too."""
MEN_SQL = """
WITH lists AS (
    SELECT 'statistics' AS list, provider_player_id AS man, team_side AS side FROM core.fixture_player_stats WHERE fixture_id = %(match)s AND provider_player_id > 0
    UNION ALL
    SELECT 'sheets', provider_player_id, team_side FROM core.fixture_lineup_players WHERE fixture_id = %(match)s AND provider_player_id > 0),
with_the_goals AS (
    SELECT l.list FROM lists l
      JOIN core.fixture_events e ON e.fixture_id = %(match)s AND e.event_type = 'Goal' AND e.detail <> 'Own Goal' AND e.provider_player_id = l.man
     GROUP BY 1 HAVING count(*) FILTER (WHERE l.side = e.team_side) > count(*) FILTER (WHERE l.side <> e.team_side)),
men AS (SELECT DISTINCT man, side FROM lists WHERE list IN (SELECT list FROM with_the_goals))
SELECT m.side, near.team, count(*)
  FROM men m
  CROSS JOIN LATERAL (
      SELECT CASE o.side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END AS team
        FROM (SELECT l.fixture_id, l.team_side AS side FROM core.fixture_lineup_players_sided l WHERE l.provider_player_id = m.man
              UNION
              SELECT p.fixture_id, p.team_side FROM core.fixture_player_stats_sided p WHERE p.provider_player_id = m.man) o
        JOIN core.fixtures f ON f.id = o.fixture_id
       WHERE f.id <> %(match)s AND f.kickoff_at BETWEEN %(since)s AND %(until)s
         AND CASE o.side WHEN 'home' THEN f.home_team_id ELSE f.away_team_id END = ANY(%(teams)s)
         AND CASE o.side WHEN 'home' THEN f.away_team_id ELSE f.home_team_id END <> ALL(%(teams)s)
       ORDER BY abs(extract(epoch FROM f.kickoff_at - %(at)s)), f.id LIMIT 1) near
 GROUP BY 1, 2
"""
"""For each side of the match, how many of its men had their nearest other match with each of the two teams (against a third). The sides are the ones of
the lists that go with the goals, because the score does: in the Irish one the sheets and the goals kept the old order and the statistics did not."""
UPDATE_SQL = "UPDATE core.fixtures SET home_team_id = %s, away_team_id = %s, updated_at = now() WHERE id = %s AND home_team_id = %s AND away_team_id = %s"
AUDIT_SQL = ("INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason, evidence) "
             "VALUES (%s, 'core.fixtures', %s, %s, %s, %s, %s, %s, %s)")


@dataclass
class Plan:
    fixture: int
    asked: match_teams.Pair
    provider: int = 0
    now: match_teams.Pair = (0, 0)
    named: match_teams.Pair = (0, 0)
    """The pair the provider gives it: the one it has, but in a match corrected before."""
    names: dict[int, str] = field(default_factory=dict)
    title: str = ""
    score: str = ""
    agree: int = 0
    men: int = 0
    refused: list[str] = field(default_factory=list)
    written: bool = False

    @property
    def done(self) -> bool:
        return not self.refused and self.now == self.asked

    def line(self, pair: match_teams.Pair) -> str:
        return f"{self.names.get(pair[0], pair[0])} {self.score} {self.names.get(pair[1], pair[1])}"


def build_plan(conn: psycopg.Connection[Any], fixture: int, home: int, away: int) -> Plan:
    plan = Plan(fixture, (home, away))
    row = conn.execute(MATCH_SQL, (fixture,)).fetchone()
    if row is None:
        plan.refused.append(f"core.fixtures {fixture} does not exist")
        return plan
    provider, at, status, was_home, was_away, goals_home, goals_away, competition = row
    plan.provider, plan.now = int(provider), (int(was_home), int(was_away))
    last = match_teams.corrections(conn, [fixture]).get(fixture)
    plan.named = last.named if last is not None and last.played == plan.now else plan.now
    plan.title = f"{competition}, {at:%Y-%m-%d}"
    plan.score = f"{goals_home}-{goals_away}" if goals_home is not None and goals_away is not None else "v"
    plan.names = {int(i): str(n) for i, n in conn.execute(TEAMS_SQL, ([*plan.now, home, away],)).fetchall()}
    if home == away:
        plan.refused.append("--home and --away are the same team")
    plan.refused.extend(f"core.teams {team} does not exist" for team in dict.fromkeys(plan.asked) if team not in plan.names)
    if status != "finished":
        plan.refused.append(f"the match is not over ({status}): the provider may still correct it")
    if plan.refused or plan.done:
        return plan
    goals = conn.execute(GOALS_SQL, (fixture,)).fetchone()
    if goals != (goals_home, goals_away):
        plan.refused.append(f"its goals, as they came, do not give the score: {goals and goals[0]}-{goals and goals[1]}")
        return plan
    for side, team, men in conn.execute(MEN_SQL, {"match": fixture, "teams": [home, away], "at": at, "since": at - NEAR, "until": at + NEAR}).fetchall():
        plan.men += int(men)
        plan.agree += int(men) if int(team) == (home if side == "home" else away) else 0
    if plan.men < sides.MIN_MEN or plan.agree * 100 < plan.men * sides.APART_PERCENT:
        plan.refused.append(f"the men of its lists do not say so: {plan.agree} of the {plan.men} with another match of one of the two are on the side asked")
    return plan


def reassign(conn: psycopg.Connection[Any], fixture: int, home: int, away: int, *, reason: str, source: str, apply: bool) -> Plan:
    plan = build_plan(conn, fixture, home, away)
    if apply and not plan.refused and not plan.done:
        with conn.cursor() as cur:
            cur.execute(UPDATE_SQL, (home, away, fixture, *plan.now))
            if cur.rowcount == 1:
                cur.execute(AUDIT_SQL, (match_teams.RULE, fixture, plan.provider, match_teams.FIELD, match_teams.written(plan.named), match_teams.written(plan.asked), reason,
                                        f"{source}; {plan.agree} of {plan.men} men of its lists; {plan.line(plan.now)} -> {plan.line(plan.asked)}; code {code_version()}"))
                plan.written = True
            else:
                plan.refused.append("its teams changed since they were read: nothing written, run it again")
    if plan.written:
        conn.commit()
    else:
        conn.rollback()
    return plan


def main(argv: list[str] | None = None) -> int:
    configure_logging(settings.runtime.log_level)
    ap = argparse.ArgumentParser(prog="reassign_fixture_teams", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixture", type=int, required=True, metavar="CORE_FIXTURE_ID")
    ap.add_argument("--home", type=int, required=True, metavar="CORE_TEAM_ID", help="the team that played as the home side")
    ap.add_argument("--away", type=int, required=True, metavar="CORE_TEAM_ID", help="the team that played as the away side")
    ap.add_argument("--reason", required=True, help="why the teams were wrong: written into the audit row")
    ap.add_argument("--source", required=True, help="where it was read (a page of the match): written into the audit row")
    ap.add_argument("--apply", action="store_true", help="write it (default: dry run)")
    args = ap.parse_args(argv)
    with psycopg.connect(settings.database.psycopg_url) as conn:
        plan = reassign(conn, args.fixture, args.home, args.away, reason=args.reason, source=args.source, apply=args.apply)
    if plan.title:
        print(f"{plan.title}: core.fixtures {plan.fixture} (provider {plan.provider})")
        print(f"  now:   {plan.line(plan.now)}")
        print(f"  asked: {plan.line(plan.asked)} ({plan.agree} of {plan.men} men of its lists say so)")
    for why in plan.refused:
        print(f"REFUSED {why}")
    if plan.refused:
        print("nothing written")
        return 2
    if plan.done:
        print("nothing to do: it has those teams")
    else:
        print("written" if plan.written else "dry run: nothing written; re-run with --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
