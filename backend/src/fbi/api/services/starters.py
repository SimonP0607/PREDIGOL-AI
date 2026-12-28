"""What each man of the official line-ups will do in the match, served (IA-600): the last thing ``family-starters`` said of the match before its kick-off (IA-584,
``intel.starter_forecasts``), of the men who still start it. Read only. Nothing is said before the two line-ups are out, nor of who sits. 404 while
``FBI_STARTERS_READERS`` is off (the default): showing a reader the players is the owner's decision (n.º 7)."""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Final, cast

from fbi.api.cache import shared
from fbi.api.contracts.starters import MatchStarters, StarterChances, StarterLine, StarterStat
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_all, fetch_one
from fbi.api.switches import starters_on

CACHE_SECONDS: Final = 60
VERSION: Final = "starters-v1"
"""``fbi.familylevel.starters.VERSION``: the API reads what is kept, not the package that says it (a test holds the two together)."""
STATS: Final[tuple[StarterStat, ...]] = ("goals", "assists", "shots_on", "fouls", "cards")
POSITIONS: Final = ("G", "D", "M", "F")

FIXTURE_SQL: Final = """
SELECT f.id, f.status_group,
       (SELECT count(DISTINCT l.team_side) FROM core.fixture_lineups l WHERE l.fixture_id = f.id AND l.source = 'api-football') AS sheets
  FROM core.fixtures f WHERE f.id = %(f)s
"""
SAID_SQL: Final = """
SELECT p.team_side AS side, s.provider_player_id, coalesce(nullif(p.player_name, ''), pl.name, '') AS player_name, pl.id AS player_id, s.position, s.stat, s.p_over,
       s.known_at
  FROM intel.starter_forecasts s
  JOIN core.fixture_lineup_players_sided p ON p.fixture_id = s.fixture_id AND p.provider_player_id = s.provider_player_id
   AND p.source = 'api-football' AND p.is_starter
  LEFT JOIN core.players pl ON pl.provider_player_id = s.provider_player_id
 WHERE s.fixture_id = %(f)s AND s.version = %(version)s
   AND s.known_at = (SELECT max(known_at) FROM intel.starter_forecasts WHERE fixture_id = %(f)s AND version = %(version)s)
 ORDER BY s.provider_player_id, s.stat
"""
"""The last pass of the match, of the men the line-up still has from the start: one who fell out of it warming up is not said. Each on the side the line-up of
the page has him on now (IA-634), whatever the provider said when it was written: a man starts for one team only."""


def match(conn: Conn, fixture_id: int) -> Envelope[MatchStarters]:
    if not starters_on():
        raise ApiError(404, "not_found", "not found")
    return _cached(conn, fixture_id)


@shared(CACHE_SECONDS)
def _cached(conn: Conn, fixture_id: int) -> Envelope[MatchStarters]:
    fixture = fetch_one(conn, FIXTURE_SQL, {"f": fixture_id})
    if fixture is None:
        raise ApiError(404, "not_found", "not found")
    rows = fetch_all(conn, SAID_SQL, {"f": fixture_id, "version": VERSION})
    if not rows:
        waiting = int(fixture["sheets"]) < 2 and fixture["status_group"] == "scheduled"
        return unavailable(MatchStarters(fixture_id=fixture_id), "esperando_alineaciones" if waiting else "sin_cifra_de_titulares",
                           status=DataStatus.EMPTY if waiting else DataStatus.NOT_AVAILABLE)
    said_at = rows[0]["known_at"]
    body = MatchStarters(fixture_id=fixture_id, said_at=said_at, **{side: _side([r for r in rows if r["side"] == side]) for side in ("home", "away")})
    return ok(body, data_as_of=said_at)


def _side(rows: list[dict[str, Any]]) -> list[StarterChances]:
    men: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        men[int(r["provider_player_id"])].append(r)
    out = [StarterChances(provider_player_id=man, player_id=said[0]["player_id"], name=str(said[0]["player_name"] or ""),
                          position=cast(Any, said[0]["position"] if said[0]["position"] in POSITIONS else None), lines=lines_of(said))
           for man, said in men.items()]
    return sorted(out, key=lambda m: (POSITIONS.index(m.position) if m.position else len(POSITIONS), m.name, m.provider_player_id))


def lines_of(said: list[dict[str, Any]]) -> list[StarterLine]:
    """The lines of a man in a fixed order. ``p_over`` is kept by the half line («0.5»: one or more). Pure."""
    kept = {str(r["stat"]): r["p_over"] for r in said}
    out: list[StarterLine] = []
    for stat in STATS:
        for line, p in sorted((float(k), float(v)) for k, v in (kept.get(stat) or {}).items()):
            told = round(p, 4)
            out.append(StarterLine(stat=stat, at_least=int(line + 0.5), probability=told, pct=round(100 * told)))
    return out
