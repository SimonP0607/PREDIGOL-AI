"""The champion of a competition (UX-629): who won its last final and how, as its page tells it. ``GET /competitions/{id}/champion``.

* **The final** is the last decided tie (``core.ties``, which the worker writes) of a round that gives a title: by the rulebooks' word or by
  the label's own (``round_names.match_round``). A league whose title is its table's has none: its last match day says it
  (``round_recap``, «lead»).
* **Who won it and how** is the tie's own word: its goals with extra time in, the shoot-out apart. Nothing is told of one whose goals say one
  club and the provider's mark the other: a title given at a desk is not read from the goals.
* **Until when**: until a match of the competition is played after it. From then on what is worth telling is the new tournament.
* **What was said of it** is the forecast each of its matches had, as every list gives it (``match_list.forecasts_of``).

Kept 300 s per competition. Reads only; writes nothing; asks nobody outside. Never a forecast.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.champion import ChampionOut, FinalScore
from fbi.api.contracts.player_leaders import LeadersCompetition
from fbi.api.contracts.round_recap import RecapNext
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.repositories import fixtures as repo
from fbi.api.services import match_list
from fbi.api.services.round_names import match_round
from fbi.api.services.round_recap import recap_match
from fbi.competitions.stages import match_day_of

VERSION: Final = "champion-v1"
CACHE_SECONDS: Final = 300
ADDED_UP: Final = frozenset({"single", "two_legged"})
"""The formats whose goals are the final's: a replay starts again, and a series is counted in games won."""

FINALS_SQL: Final = """
SELECT t.id AS tie, t.format, t.team_a_id, t.winner_team_id, t.aggregate_a, t.aggregate_b, t.decided_by, t.shootout_a, t.shootout_b,
       t.winner_check, f.id, f.round, f.kickoff_at, cs.season, c.id AS competition_id, c.name, c.country, c.competition_type,
       c.provider_league_id AS league
  FROM core.competitions c
  JOIN core.competition_seasons cs ON cs.competition_id = c.id
  JOIN core.competition_stages s ON s.competition_season_id = cs.id
  JOIN core.ties t ON t.stage_id = s.id AND t.status = 'decided' AND t.decided_by IS NOT NULL
  JOIN core.fixtures f ON f.tie_id = t.id
 WHERE c.id = %(c)s AND cs.season >= (SELECT max(season) - 1 FROM core.competition_seasons WHERE competition_id = %(c)s)
 ORDER BY f.kickoff_at DESC, f.id DESC
"""
AFTER_SQL: Final = """
SELECT EXISTS (SELECT 1 FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
                WHERE cs.competition_id = %(c)s AND f.status_group IN ('live', 'finished') AND f.kickoff_at > %(at)s
                  AND f.id <> ALL(%(final)s)) AS played
"""
NEXT_SQL: Final = """
WITH first AS (
  SELECT f.round, f.kickoff_at, f.competition_season_id AS cs
    FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
   WHERE cs.competition_id = %(c)s AND f.status_group = 'scheduled' AND f.kickoff_at > %(now)s AND f.round IS NOT NULL
   ORDER BY f.kickoff_at, f.id LIMIT 1)
SELECT first.round, first.kickoff_at,
       (SELECT count(*) FROM core.fixtures g
         WHERE g.competition_season_id = first.cs AND g.round = first.round AND g.status_group = 'scheduled') AS matches
  FROM first
"""


def _now() -> datetime:
    return datetime.now(UTC)


def gives_the_title(r: Mapping[str, Any]) -> bool:
    """Whether the round of a match gives a title, by its name: what the page of the match says it decided."""
    name = match_round(r["league"], r["season"], r["round"], r["competition_type"], r["kickoff_at"].date())
    return name is not None and name.decides == "title"


def last_final(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """The matches of the last decided final, in the order they were played. ``rows``: the matches of decided ties, the last one first. Pure."""
    tie = next((r["tie"] for r in rows if gives_the_title(r)), None)
    return [r for r in reversed(rows) if tie is not None and r["tie"] == tie]


def score_of(final: Mapping[str, Any], a: str, b: str) -> FinalScore | None:
    """A pair of the tie's figures from the champion's side. Pure."""
    if final[a] is None or final[b] is None:
        return None
    first, second = int(final[a]), int(final[b])
    won_by_a = final["winner_team_id"] == final["team_a_id"]
    return FinalScore(champion=first if won_by_a else second, runner_up=second if won_by_a else first)


def coming(conn: Conn, competition_id: int, at: datetime) -> RecapNext | None:
    row = fetch_one(conn, NEXT_SQL, {"c": competition_id, "now": at})
    if row is None:
        return None
    return RecapNext(round=row["round"], matchday=match_day_of(row["round"]), first_at=row["kickoff_at"], matches=int(row["matches"]))


@shared(CACHE_SECONDS, stale=STALE_LONG)
def champion(conn: Conn, competition_id: int) -> ChampionOut | None:
    matches = last_final(fetch_all(conn, FINALS_SQL, {"c": competition_id}))
    if not matches or matches[-1]["winner_check"] == "contradicted":
        return None
    final, ids = matches[-1], [int(r["id"]) for r in matches]
    after = fetch_one(conn, AFTER_SQL, {"c": competition_id, "at": final["kickoff_at"], "final": ids})
    if after is not None and after["played"]:
        return None
    at = _now()
    listed, _total = repo.list_fixtures(conn, repo.FixtureFilter(fixture_ids=ids), limit=len(ids), offset=0, order="asc")
    forecasts = match_list.forecasts_of(conn, ids, at)
    told = [recap_match(r, at, forecasts.get(int(r["id"]))) for r in listed if r["goals_home"] is not None and r["goals_away"] is not None]
    clubs = {t.id: t for m in told for t in (m.home, m.away)}
    winner = clubs.pop(int(final["winner_team_id"]), None)
    if winner is None or len(clubs) != 1:
        return None
    return ChampionOut(
        version=VERSION,
        competition=LeadersCompetition(id=int(final["competition_id"]), name=str(final["name"]), country=final["country"]),
        season=int(final["season"]), round=str(final["round"]), champion=winner, runner_up=next(iter(clubs.values())),
        decided_by=final["decided_by"], goals=score_of(final, "aggregate_a", "aggregate_b") if final["format"] in ADDED_UP else None,
        shootout=score_of(final, "shootout_a", "shootout_b") if final["decided_by"] == "penalties" else None,
        matches=told, next=coming(conn, competition_id, at))


def public(conn: Conn, competition_id: int) -> Envelope[ChampionOut | None]:
    return ok(champion(conn, competition_id))
