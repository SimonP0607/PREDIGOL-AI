"""IA-634: the lists of a match with the side right, as of a moment (``fbi.core.sided``; ``sides-v2``, BE-136).

A reader of a moment reads the table with the side turned only by the corrections that could be known by then. So, of a match whose lists came the
other way round and whose correction is known since its kick-off:

* asked at the kick-off or later, ``as_of`` says what the view says, row by row;
* asked before, it says what the provider gave - the table, as it is;
* and it gives the view's columns, in the view's order, whatever the moment.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.core import sided
from tests.integration.helpers import scalar
from tests.integration.test_player_history_store import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_side_corrections import Pair
from tests.integration.test_sided_readers_be136 import SETS, keep, pair, turn  # noqa: F401  (the match of the two, and the provider's mistake)

pytestmark = pytest.mark.integration
TABLES = tuple(sided.COLUMNS)


def _match(p: Pair) -> tuple[int, datetime]:
    db = p.world.db
    fid = int(scalar(db.execute("SELECT max(id) FROM core.fixtures WHERE home_team_id = %s AND away_team_id = %s", (p.home, p.away))))
    return fid, scalar(db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))


def _rows(db: psycopg.Connection[Any], relation: str, table: str, fid: int, params: dict[str, Any] | None = None) -> list[str]:
    columns = ", ".join(f"q.{c}" for c in sided.COLUMNS[table])
    return sorted(repr(r) for r in db.execute(f"SELECT {columns} FROM {relation} q WHERE q.fixture_id = %(f)s", {"f": fid, **(params or {})}).fetchall())


def test_it_gives_the_columns_of_the_view_in_its_order(world: World) -> None:  # noqa: F811
    for table in TABLES:
        mine = world.db.execute(f"SELECT * FROM {sided.as_of(table, 'at')} q LIMIT 0", {"at": datetime.now().astimezone()}).description
        view = world.db.execute(f"SELECT * FROM {sided.today(table)} LIMIT 0").description
        assert mine is not None and view is not None
        assert tuple(c.name for c in mine) == tuple(c.name for c in view) == sided.COLUMNS[table]


@pytest.mark.parametrize("lists", SETS, ids=lambda s: "+".join(sorted(s)))
def test_a_correction_turns_the_side_from_the_moment_it_could_be_known(pair: Pair, lists: frozenset[str]) -> None:  # noqa: F811
    db = pair.world.db
    fid, kickoff = _match(pair)
    right = {t: _rows(db, t, t, fid) for t in TABLES}
    assert all(right.values()), "the match has rows in the four lists"
    for t in TABLES:  # nothing to correct: the table, whatever the moment
        assert _rows(db, sided.as_of(t, "at"), t, fid, {"at": kickoff}) == right[t]

    turn(db, fid, lists)
    given = {t: _rows(db, t, t, fid) for t in TABLES}
    assert given != right
    keep(db, fid, lists)  # known since the kick-off
    for t in TABLES:
        view = _rows(db, sided.today(t), t, fid)
        assert view == right[t], "the view reads it as if it had come right"
        for at in (kickoff, kickoff + timedelta(days=30)):
            assert _rows(db, sided.as_of(t, "at"), t, fid, {"at": at}) == view
        assert _rows(db, sided.as_of(t, "at"), t, fid, {"at": kickoff - timedelta(seconds=1)}) == given[t], "before it could be known: as the provider gave it"


def test_only_the_four_lists_and_only_the_name_of_a_parameter() -> None:
    for bad in ("core.fixtures", "core.fixture_lineups_sided", "fixture_lineups"):
        with pytest.raises(ValueError, match="four lists"):
            sided.as_of(bad, "at")
        with pytest.raises(ValueError, match="four lists"):
            sided.today(bad)
    for bad in ("%(at)s", "now()", "at; DROP", ""):
        with pytest.raises(ValueError, match="parameter"):
            sided.as_of(sided.LINEUPS, bad)
    assert sided.today(sided.EVENTS) == "core.fixture_events_sided"
    assert "known_from <= %(cutoff)s" in sided.as_of(sided.STATISTICS, "cutoff") and "provider_team_id" not in sided.as_of(sided.EVENTS, "at")
