"""The division each side of a cup tie plays in (IA-505; the owner's second axis, «qué se juega cada partido»: «Copas: … la división de cada
equipo»).

A cup puts a club of the third division in front of one of the first, and it is the first thing its press tells. Of the chronicles of cup ties
read on 22-dic-2026, 22 had sides of different divisions and said nothing of it. It is known: the league each club plays in is in our calendar -
the competitions PrediGol follows (``core.fixtures``) or, for the rest, the matches the provider lists for the club (``core.calendar_matches``) -
and the division of each league is in ``config/competitions/sheets.yaml`` (the leagues followed) and ``lower_divisions.yaml`` (the ones below).

``of_sides`` reads the league of each side NEAR the match: its next league match within ``AHEAD`` or, when none is listed, the last one within
``BACK``. A club whose league is over, or has not published its calendar, has no division here - it may have gone up or down since -, and neither
has a reserve side that plays in an academy league. Men's leagues of a country's pyramid only: never a state championship of Brazil.

Reads the calendar; writes nothing; 0 requests to the provider.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Final, Literal

import psycopg
import yaml
from psycopg.rows import tuple_row
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fbi.competitions import sheet

VERSION: Final = "side-division-v1"
LOWER_FILE: Final = Path(__file__).resolve().parents[3] / "config" / "competitions" / "lower_divisions.yaml"
AHEAD: Final = timedelta(days=75)
"""How far ahead a side's next league match may be: the winter break of the leagues that have one is shorter."""
BACK: Final = timedelta(days=30)


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class LowerLeague(_Model):
    country: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=2, max_length=120)
    division: int = Field(ge=2, le=12)
    ids: tuple[int, ...] = Field(min_length=1)
    source: str = Field(pattern=r"^https://[^\s]+$", max_length=300)


class LowerDivisions(_Model):
    schema_: Literal["lower-divisions/1"] = Field(alias="schema")
    checked_at: date
    review_by: date
    leagues: tuple[LowerLeague, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _once(self) -> LowerDivisions:
        ids = [i for x in self.leagues for i in x.ids]
        if len(set(ids)) != len(ids):
            raise ValueError("a league id is listed twice")
        return self


@lru_cache(maxsize=1)
def lower() -> LowerDivisions:
    return LowerDivisions.model_validate(yaml.safe_load(LOWER_FILE.read_text(encoding="utf-8")))


@lru_cache(maxsize=1)
def divisions() -> dict[int, int]:
    """The provider's id of every men's league whose division is known -> its division. A league followed is the sheets' to say."""
    out = {i: x.division for x in lower().leagues for i in x.ids}
    out.update({e.league_id: e.division for e in sheet.loaded().by_id.values()
                if e.kind == "league" and e.pyramid == "men" and e.scope == "national" and e.division is not None})
    return out


LEAGUE_SQL: Final = """
WITH side AS (SELECT id, provider_team_id FROM core.teams WHERE id = ANY(%(teams)s)), played AS (
    SELECT s.id AS team_id, c.provider_league_id AS league, f.kickoff_at
      FROM side s
      JOIN core.fixtures f ON f.home_team_id = s.id OR f.away_team_id = s.id
      JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
      JOIN core.competitions c ON c.id = cs.competition_id
     WHERE f.kickoff_at >= %(lo)s AND f.kickoff_at < %(hi)s AND c.provider_league_id = ANY(%(leagues)s)
    UNION ALL
    SELECT s.id, m.provider_league_id, m.kickoff_at
      FROM side s
      JOIN core.calendar_matches m ON m.home_provider_team_id = s.provider_team_id OR m.away_provider_team_id = s.provider_team_id
     WHERE m.kickoff_at >= %(lo)s AND m.kickoff_at < %(hi)s AND m.provider_league_id = ANY(%(leagues)s))
SELECT DISTINCT ON (team_id) team_id, league FROM played
 ORDER BY team_id, (kickoff_at >= %(at)s) DESC, abs(extract(epoch FROM kickoff_at - %(at)s)), league
"""
"""The league of each side near a match: the one of its next league match, or of its last one."""


def of_sides(conn: psycopg.Connection[Any], home: int, away: int, *, kickoff: datetime) -> tuple[int | None, int | None]:
    """The division of the home and of the away side around a match; None for the one that is not known."""
    known = divisions()
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(LEAGUE_SQL, {"teams": [home, away], "leagues": list(known), "at": kickoff, "lo": kickoff - BACK, "hi": kickoff + AHEAD})
        league = {int(team): int(found) for team, found in cur.fetchall()}
    return known.get(league.get(home, 0)), known.get(league.get(away, 0))


__all__ = ["AHEAD", "BACK", "VERSION", "LowerDivisions", "divisions", "lower", "of_sides"]
