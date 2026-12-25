"""The matches a person pointed at the teams that played them (``scripts.reassign_fixture_teams``, BE-137).

The provider changed the teams of a few matches: the order of the two, so that the score, the sheets and the goals - which kept the old one - say the
winner lost (the 2020 Copa del Rey final), or the teams themselves. The correction is on the match, ``core.fixtures``, and leaves one row of
``audit.data_repairs``: the pair the provider gives it and the pair it has, as ``home v away`` of ``core.teams``. Whatever the provider sends of that
match still names its pair, and its lists are filed by it: the home block of the payload is the home side's, under the wrong team. So who files a
payload asks here how the provider calls the two sides. The day it names them right, the sync writes a row that says so, and nothing is special any more."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

RULE: Final = "fixture_teams_reassigned"
FIELD: Final = "home_team_id/away_team_id"
Pair = tuple[int, int]
"""Home and away, ``core.teams`` ids."""


@dataclass(frozen=True, slots=True)
class Correction:
    named: Pair
    """The pair the provider gives the match: ``before_value``, also in a match corrected twice."""
    played: Pair
    """The teams a person put: ``after_value``. The correction holds while the match has them."""


def written(pair: Pair) -> str:
    return f"{pair[0]} v {pair[1]}"


def _read(text: str) -> Pair:
    home, away = text.split(" v ")
    return int(home), int(away)


CORRECTIONS_SQL: Final = f"""
SELECT DISTINCT ON (d.entity_id) d.entity_id, d.before_value, d.after_value FROM audit.data_repairs d
 WHERE d.rule = '{RULE}' AND d.entity = 'core.fixtures' AND d.entity_id = ANY(%s)
 ORDER BY d.entity_id, d.id DESC
"""


def corrections(conn: psycopg.Connection[Any], fixtures: Iterable[int]) -> dict[int, Correction]:
    """The last correction of each of those ``core.fixtures`` that has one."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(CORRECTIONS_SQL, (sorted(set(fixtures)),))
        return {int(f): Correction(_read(before), _read(after)) for f, before, after in cur.fetchall()}


AGREED_SQL: Final = f"""
INSERT INTO audit.data_repairs (rule, entity, entity_id, provider_ref, field, before_value, after_value, reason, evidence)
VALUES ('{RULE}', 'core.fixtures', %s, %s, '{FIELD}', %s, %s, 'the provider names the teams that played it', %s)
"""


def agreed(cur: psycopg.Cursor[Any], fixture: int, provider_fixture_id: int, pair: Pair, *, evidence: str | None) -> None:
    """The provider names, at last, the teams a person put: from now on its lists are filed by those."""
    cur.execute(AGREED_SQL, (fixture, provider_fixture_id, written(pair), written(pair), evidence))


AS_THE_PROVIDER_NAMES_THEM: Final = f"""
  LEFT JOIN LATERAL (
      SELECT split_part(d.before_value, ' v ', 1)::bigint AS home, split_part(d.before_value, ' v ', 2)::bigint AS away
        FROM audit.data_repairs d
       WHERE d.entity = 'core.fixtures' AND d.entity_id = f.id AND d.rule = '{RULE}'
         AND d.after_value = f.home_team_id || ' v ' || f.away_team_id
       ORDER BY d.id DESC LIMIT 1) named ON true
  JOIN core.teams th ON th.id = COALESCE(named.home, f.home_team_id)
  JOIN core.teams ta ON ta.id = COALESCE(named.away, f.away_team_id)
"""
"""``th`` and ``ta``, the teams under which the provider files the home and the away side of the match ``f``: its own two, but in a match a person
corrected."""
