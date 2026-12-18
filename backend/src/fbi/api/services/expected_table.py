"""The expected table of a competition served to readers (plan PM, PM-09-06; BE-124): ``GET /competitions/{id}/expected-table``.

The table is ``fbi.competitions.expected_table`` (BE-083; in ``fbi.stats`` until BE-124): the points each team would have from the provider's xG of its matches already played
(each team's goals Poisson with mean its xG; 3 · P(win) + P(draw) per match), with a 95 % margin, next to the points it got. This module
only serves it:

* **404 while ``FBI_EXPECTED_TABLE`` is off** (the default), like the other readers' switches. The owner signed DM-14 on 17-dic-2026; he
  turns it on in a window of the kit.
* **The season**: the one asked (``season``), else the competition's newest season with a finished match.
* **Rows only when the matrix lets them**: a league whose xG the matrix grades B or better (``visible``); otherwise ``not_available``
  with the reason (``no_es_liga``, ``sin_cobertura``, ``sin_medir``) and no rows, as the module already decides.
* **Never a forecast nor a signal of value**: ``note``, ``formula`` and ``label`` («xG de API-Football») say so. Nothing that decides,
  prices or judges a pick reads it.

As of now, kept 300 s per competition and season (``fbi.api.cache.shared``): its matches change only when a result lands. Reads only;
writes nothing; 0 provider requests.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from fbi.api.cache import shared
from fbi.api.contracts.expected_table import NOTE_ES, ExpectedRow, ExpectedTableOut, ExpectedTeam
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn, fetch_one
from fbi.api.switches import expected_table_on
from fbi.competitions import expected_table as xt

CACHE_SECONDS: Final = 300

SEASON_SQL: Final = """
SELECT cs.id, cs.season FROM core.competition_seasons cs
 WHERE cs.competition_id = %(c)s AND (%(season)s::int IS NULL OR cs.season = %(season)s::int)
   AND (%(season)s::int IS NOT NULL
        OR EXISTS (SELECT 1 FROM core.fixtures f WHERE f.competition_season_id = cs.id AND f.status_group = 'finished'))
 ORDER BY cs.season DESC
 LIMIT 1
"""
"""The season asked, or the competition's newest season with a finished match."""


def _now() -> datetime:
    return datetime.now(UTC)


def _guard() -> None:
    if not expected_table_on():
        raise ApiError(404, "not_found", "not found")


def served(table: xt.ExpectedTable) -> ExpectedTableOut:
    """The reader's contract of a table: its rows only when the gate says ``visible``."""
    doc = table.as_json(exposed=True)
    rows = [ExpectedRow(team=ExpectedTeam(id=r["team_id"], name=r["name"]), matches=r["matches"], xpts=r["xpts"], margin95=r["margin95"],
                        points=r["points"], points_minus_xpts=r["points_minus_xpts"], xg_for=r["xg_for"], xg_against=r["xg_against"],
                        xgd=r["xgd"], goals_for=r["goals_for"], goals_against=r["goals_against"]) for r in doc["rows"]]
    return ExpectedTableOut(
        version="expected-table-v1", label=xt.LABEL, formula=xt.FORMULA, note=NOTE_ES, competition_id=table.competition_id,
        competition_season_id=table.competition_season_id, name=table.name, season=table.season, as_of=table.at,
        xg_level=table.xg_level, visibility=table.visibility,  # type: ignore[arg-type]  # the module's gate returns these four words
        matches=table.matches, without_xg=table.without_xg, rows=rows)


def competition(conn: Conn, competition_id: int, *, season: int | None = None) -> Envelope[ExpectedTableOut]:
    _guard()
    return _cached(conn, competition_id, season)


@shared(CACHE_SECONDS)
def _cached(conn: Conn, competition_id: int, season: int | None) -> Envelope[ExpectedTableOut]:
    row = fetch_one(conn, SEASON_SQL, {"c": competition_id, "season": season})
    if row is None:
        raise ApiError(404, "not_found", "not found")
    at = _now()
    table = xt.expected_table(conn, int(row["id"]), at=at)
    if table is None:
        raise ApiError(404, "not_found", "not found")
    out = served(table)
    if table.visibility != "visible":
        return unavailable(out, table.visibility, status=DataStatus.NOT_AVAILABLE, data_as_of=at)
    return ok(out, data_as_of=at)
