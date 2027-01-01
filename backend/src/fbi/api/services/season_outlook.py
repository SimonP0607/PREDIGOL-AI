"""How the season of a competition ends, as its page tells it (UX-635). ``GET /competitions/{id}/season-outlook``.

The figures are Intelligence's (``fbi.competitions.season_outlook``, IA-696 and IA-699): the matches left, played out ten thousand times with what was
known at ``as_of``. Here nothing is computed again: they are put in the order of a page.

* **Which season**: the newest one with figures, while some table of it has matches left. A season that ended is told by who was champion.
* **What is not told**: a line nobody has named, a table that is over, and the whole answer when a match that ended more than a day ago is not in the
  figures: an old count is worse than none.
* **A share is not a proof**: «ya es campeón» only with ``decided``.
* **The race**: the share of the title, day by day, of the clubs that have most of it now.
* **The measure** of what is said of the first club, from the examination of finished seasons (``record``).

Kept 300 s per competition. Reads only; asks nobody outside. No price and no pick.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.common import TeamRef
from fbi.api.contracts.player_leaders import LeadersCompetition
from fbi.api.contracts.season_outlook import (
    LineLabel,
    OutlookLine,
    OutlookNext,
    OutlookPoints,
    OutlookRace,
    OutlookRecord,
    OutlookShare,
    OutlookTable,
    OutlookTeam,
    RaceClub,
    SeasonOutlookOut,
)
from fbi.api.envelope import Envelope, ok
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.competitions import season_outlook as so

CACHE_SECONDS: Final = 300
IN_THE_RACE: Final = 4
AT_LEAST: Final = 0.01
"""Of the title, to be in its race."""

SEASON_SQL: Final = """
SELECT cs.id, cs.season, c.id AS competition_id, c.name, c.country, c.provider_league_id AS league
  FROM core.competitions c JOIN core.competition_seasons cs ON cs.competition_id = c.id
 WHERE c.id = %(c)s AND EXISTS (SELECT 1 FROM intel.season_outlooks o WHERE o.competition_season_id = cs.id)
 ORDER BY cs.season DESC LIMIT 1
"""
UNKNOWN_SQL: Final = """
SELECT EXISTS (SELECT 1 FROM core.fixtures WHERE competition_season_id = %(cs)s AND status_group = 'finished'
                AND kickoff_at > %(at)s AND kickoff_at < %(now)s - interval '30 hours') AS old
"""
TEAMS_SQL: Final = "SELECT id, name, provider_team_id, logo_url FROM core.teams WHERE id = ANY(%(ids)s)"
NEXT_SQL: Final = """
SELECT id, kickoff_at, home_team_id, away_team_id FROM core.fixtures WHERE id = ANY(%(ids)s) AND status_group = 'scheduled' AND kickoff_at > %(now)s
"""


def _now() -> datetime:
    return datetime.now(UTC)


def newest(conn: Conn, competition_id: int) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """The season told and its newest row, with a table still being played; None when there is nothing to tell."""
    season = fetch_one(conn, SEASON_SQL, {"c": competition_id})
    row = None if season is None else so.newest(conn, int(season["id"]))
    if season is None or row is None or not any(t["left"] for t in row["content"]["tables"]):
        return None
    old = fetch_one(conn, UNKNOWN_SQL, {"cs": season["id"], "at": row["as_of"], "now": _now()})
    return None if old is not None and old["old"] else (dict(season), row)


def race(days: Sequence[Mapping[str, Any]], key: str, clubs: Sequence[int]) -> OutlookRace | None:
    """The share of the title of each club, day by day, in the table with this key; the days on which nothing was said of it are left out. Pure."""
    seen: list[tuple[Any, dict[int, float | None]]] = []
    for row in days:
        table = next((t for t in row["content"]["tables"] if t["key"] == key), None)
        i = None if table is None else next((i for i, z in enumerate(table["zones"]) if z["kind"] == "champion"), None)
        if table is None or i is None:
            continue
        shares = {int(t["team"]): t["zones"][i] for t in table["teams"]}
        if any(shares.get(c) is not None for c in clubs):
            seen.append((row["day"], shares))
    if len(seen) < 2:
        return None
    return OutlookRace(days=[d for d, _ in seen], clubs=[RaceClub(team_id=c, shares=[s.get(c) for _, s in seen]) for c in clubs])


def measure(by: str, share: float) -> OutlookRecord | None:
    """What came of the clubs given about as much of the title in the seasons of the examination. Pure, but for the file it reads."""
    record = so.record(by)  # type: ignore[arg-type]
    said = min(share * 100, 99.9)
    band = next((b for b in record.get("bands", {}).get("champion", []) if b["from"] <= said < b["to"]), None)
    if band is None:
        return None
    return OutlookRecord(low=band["from"], high=band["to"], happened=band["happened"], seasons=record.get("seasons") or record.get("tables") or 0,
                         leagues=record["leagues"])


def _table(t: Mapping[str, Any], days: Sequence[Mapping[str, Any]], teams: Mapping[int, TeamRef], matches: Mapping[int, Mapping[str, Any]]) -> OutlookTable:
    told = [i for i, z in enumerate(t["zones"]) if z["label"] is not None]
    lines = [OutlookLine(kind=z["kind"], label=LineLabel(**z["label"]), first=z["first"], last=z["last"], conditional=z["conditional"], by=z["by"])
             for z in (t["zones"][i] for i in told)]

    def after(shares: Sequence[float | None] | None) -> list[float | None] | None:
        return None if shares is None else [shares[i] for i in told]

    def following(team: int, n: Mapping[str, Any] | None) -> OutlookNext | None:
        match = None if n is None else matches.get(int(n["fixture"]))
        if n is None or match is None or all(n[k] is None for k in so.RESULTS):
            return None
        rival = teams[int(match["away_team_id"] if n["home"] else match["home_team_id"])]
        return OutlookNext(match_id=int(match["id"]), kickoff_at=match["kickoff_at"], home=n["home"], rival=rival,
                           win=after(n["win"]), draw=after(n["draw"]), loss=after(n["loss"]))

    rows = [OutlookTeam(team=teams[int(r["team"])], place=r["place"], points=r["points"], played=r["played"], left=r["left"], second_team=r["second_team"],
                        lines=[OutlookShare(share=r["zones"][i], decided=r["decided"][i]) for i in told], places=r["places"],
                        ends_with=None if r["ends_with"] is None else OutlookPoints(**r["ends_with"]), next=following(int(r["team"]), r["next"]))
            for r in t["teams"] if int(r["team"]) in teams]
    title = next((i for i, x in enumerate(lines) if x.kind == "champion"), None)
    first = [] if title is None else sorted(((x.lines[title].share or 0.0, -(x.place or 99), x.team.id) for x in rows), reverse=True)
    runners = [team for share, _, team in first[:IN_THE_RACE] if share >= AT_LEAST]
    return OutlookTable(
        key=t["key"], name=t["name"], group=t["group"], has_split=t["has_split"], played=t["played"], left=t["left"], lines=lines, teams=rows,
        race=race(days, t["key"], runners) if runners else None,
        record=measure(lines[title].by, first[0][0]) if title is not None and runners else None)


@shared(CACHE_SECONDS, stale=STALE_LONG)
def public(conn: Conn, competition_id: int) -> Envelope[SeasonOutlookOut | None]:
    found = newest(conn, competition_id)
    if found is None:
        return ok(None)
    season, row = found
    tables = [t for t in row["content"]["tables"] if t["left"]]
    fixtures = [int(r["next"]["fixture"]) for t in tables for r in t["teams"] if r["next"] is not None]
    matches = {int(m["id"]): m for m in fetch_all(conn, NEXT_SQL, {"ids": fixtures, "now": _now()})}
    ids = {int(r["team"]) for t in tables for r in t["teams"]} | {int(m[k]) for m in matches.values() for k in ("home_team_id", "away_team_id")}
    teams = {int(r["id"]): TeamRef(**r) for r in fetch_all(conn, TEAMS_SQL, {"ids": sorted(ids)})}
    days = so.line(conn, int(season["id"]))
    return ok(SeasonOutlookOut(
        version=row["version"], competition=LeadersCompetition(id=season["competition_id"], name=season["name"], country=season["country"]),
        season=season["season"], as_of=row["as_of"], seasons_played=row["sims"], tables=[_table(t, days, teams, matches) for t in tables]))


@shared(CACHE_SECONDS, stale=STALE_LONG)
def told(conn: Conn, competition_id: int) -> bool:
    """Whether its page has something to tell of how its season ends."""
    return newest(conn, competition_id) is not None
