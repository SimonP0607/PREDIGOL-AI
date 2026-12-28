"""IA-634: the lists of a match with the side right, as of a moment (``fbi.core.sided``; ``sides-v2``, BE-136).

A reader of a moment reads the table with the side turned only by the corrections that could be known by then. So, of a match whose lists came the
other way round and whose correction is known since its kick-off:

* asked at the kick-off or later, ``as_of`` says what the view says, row by row;
* asked before, it says what the provider gave - the table, as it is;
* and it gives the view's columns, in the view's order, whatever the moment.

And every reader of a moment (``readers``) reads a match the provider gave the other way round as if it had come right once that could be known, and as
the provider gave it before.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import collectors, evidence, minutes_facts, people_facts, team_bank, unified_research
from fbi.core import sided
from fbi.evidence import engine
from fbi.factlinks import store
from fbi.intel import dossier, h2h, national, tactics
from fbi.news import sweep
from tests.integration.helpers import scalar
from tests.integration.test_player_history_store import T0, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_side_corrections import MATCH, Pair
from tests.integration.test_sided_readers_be136 import (  # noqa: F401  (the match of the two, and the provider's mistake)
    EVERY_EVENT,
    SETS,
    SRC,
    K,
    L,
    S,
    keep,
    pair,
    turn,
)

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


# ── the readers of a moment ──────────────────────────────────────────────────────────────────────

@dataclass
class Asked:
    """A query of a reader of a moment, with what it is asked besides the moment."""

    sql: str
    params: Mapping[str, Any]
    lists: frozenset[str]
    """The lists whose side it reads."""


SHEETS = frozenset({L, K})
APART = {"tactics.CROSSED_SQL"}
"""It looks for sheets the other way round: of a match as it should be it says nothing (``test_a_sheet_put_right_is_no_longer_a_crossed_one``)."""


def readers(p: Pair, fid: int) -> dict[str, Asked]:
    """Every query of ``src/fbi`` written with ``sided.as_of``, asked about the match of the two."""
    some, both, since = {"fixtures": [fid]}, [p.home, p.away], T0 + timedelta(days=MATCH - 5)
    mine = {"team": p.home, "since": since}
    return {
        "tactics.EVENTS_SQL": Asked(tactics.EVENTS_SQL, some, EVERY_EVENT),
        "tactics.SHEETS_SQL": Asked(tactics.SHEETS_SQL, some, SHEETS),
        "dossier.EVENTS_SQL": Asked(dossier.EVENTS_SQL, some, EVERY_EVENT),
        "dossier.LINEUPS_SQL": Asked(dossier.LINEUPS_SQL, some, SHEETS),
        "dossier.PLAYERS_SQL": Asked(dossier.PLAYERS_SQL, some, frozenset({S})),
        "h2h.BENCH_OF_MEETINGS_SQL": Asked(h2h.BENCH_OF_MEETINGS_SQL, some, frozenset({K})),
        "h2h.BENCH_NOW_SQL": Asked(h2h.BENCH_NOW_SQL, {"teams": both, "window": 60}, frozenset({K})),
        "national.SHEET_SQL": Asked(national.SHEET_SQL, {"fixture": fid, "side": "home"}, frozenset({L})),
        "evidence.TEAM_LINEUPS_SQL": Asked(evidence.TEAM_LINEUPS_SQL, {"teams": both, "since": since}, frozenset({L})),
        "minutes_facts.APPEARANCES_SQL": Asked(minutes_facts.APPEARANCES_SQL, mine, frozenset({L, S})),
        "people_facts.FORMATIONS_SQL": Asked(people_facts.FORMATIONS_SQL, {"team": p.home, "window": 10}, frozenset({L})),
        "team_bank.LISTS_SQL": Asked(team_bank.LISTS_SQL, some, frozenset({L})),
        "unified_research.ROSTER_SQL": Asked(unified_research.ROSTER_SQL, {"team": p.home, "provider_team": None, "season": 2026}, frozenset({L})),
        "unified_research.COACH_SQL": Asked(unified_research.COACH_SQL, {"team": p.home}, frozenset({K})),
        "collectors.NEWS_COACH_SQL": Asked(collectors.NEWS_COACH_SQL, mine, frozenset({K})),
        "engine.SHEETS_SQL": Asked(engine.SHEETS_SQL, some, frozenset({L})),
        "store.PEOPLE_SQL": Asked(store.PEOPLE_SQL, {"teams": both, "days": 180}, frozenset({L})),
        "sweep.STARTS_SQL": Asked(sweep.STARTS_SQL, {**mine, "player": p.men[p.home][1], "lists": 10}, frozenset({L})),
        "sweep.LED_SQL": Asked(sweep.LED_SQL, mine, frozenset({K})),
    }


def _told(db: psycopg.Connection[Any], asked: Mapping[str, Asked], at: datetime) -> dict[str, list[str]]:
    return {name: sorted(repr(r) for r in db.execute(a.sql, {"kickoff": at, "before": at, **a.params, "at": at}).fetchall()) for name, a in asked.items()}


def _played(p: Pair) -> tuple[int, datetime, datetime, datetime]:
    """The match of the two, its lists fetched two hours after it began; a moment before its correction could be known, and one after."""
    fid, kickoff = _match(p)
    for table in (sided.EVENTS, sided.LINEUPS, sided.STATISTICS):
        p.world.db.execute(f"UPDATE {table} SET fetched_at = %s WHERE fixture_id = %s", (kickoff + timedelta(hours=2), fid))
    return fid, kickoff + timedelta(days=5), kickoff + timedelta(days=10), kickoff + timedelta(days=30)


def _known_from(db: psycopg.Connection[Any], fid: int, lists: frozenset[str], at: datetime) -> None:
    keep(db, fid, lists)
    db.execute("UPDATE core.side_corrections SET known_from = %s WHERE fixture_id = %s", (at, fid))


def test_every_query_of_a_moment_is_in_this_file(pair: Pair) -> None:  # noqa: F811
    found = set()
    for path in sorted(SRC.rglob("*.py")):
        name = None
        for line in path.read_text(encoding="utf-8").splitlines():
            started = re.match(r"(\w+)(?:: Final(?:\[.*\])?)? = f?\"\"\"|def (\w+)", line)
            name = (started.group(1) or started.group(2)) if started else name
            if "{sided.as_of(" in line and path.name != "sided.py":
                found.add(f"{path.stem}.{name}")
    assert found == readers(pair, 0).keys() | APART


@pytest.mark.parametrize("lists", SETS, ids=lambda s: "+".join(sorted(s)))
def test_a_reader_of_a_moment_reads_the_side_as_it_could_be_known_then(pair: Pair, lists: frozenset[str]) -> None:  # noqa: F811
    db, (fid, before, known, after) = pair.world.db, _played(pair)
    asked = readers(pair, fid)
    right = _told(db, asked, after)
    assert all(right.values()) and _told(db, asked, before) == right, "every query says something of the match"
    turn(db, fid, lists)
    given = _told(db, asked, after)
    if len(lists) == 1:
        assert {name for name, a in asked.items() if a.lists & lists and given[name] == right[name]} == set(), "each notices the mistake in the lists it reads"
    _known_from(db, fid, lists, known)
    assert _told(db, asked, after) == right, "as if it had come right"
    assert _told(db, asked, before) == given, "before it could be known: as the provider gave it"


def test_a_sheet_put_right_is_no_longer_a_crossed_one(pair: Pair) -> None:  # noqa: F811
    """``tactics.crossed_sheets`` finds by the statistics the sheets nobody has put right yet: the dossier leaves their eleven out. From the moment a
    correction is known, whichever of the two lists it was, the two agree and the eleven is read."""
    db, (fid, before, known, after) = pair.world.db, _played(pair)
    assert tactics.crossed_sheets(db, [fid], at=after) == frozenset()
    for wrong in (L, S):
        turn(db, fid, {wrong})
        assert tactics.crossed_sheets(db, [fid], at=after) == {fid}
        _known_from(db, fid, frozenset({wrong}), known)
        assert [sorted(tactics.crossed_sheets(db, [fid], at=at)) for at in (before, after)] == [[fid], []]
        db.execute("DELETE FROM core.side_corrections WHERE fixture_id = %s", (fid,))
        turn(db, fid, {wrong})
