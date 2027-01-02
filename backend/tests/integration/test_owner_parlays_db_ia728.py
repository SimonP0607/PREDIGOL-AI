"""IA-728 on a real database: of each selection of the owner's parlays, what the houses and the page gave it when he made the parlay and before its match, and who was missing on its side."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.ops import owner_lessons as ol
from fbi.ops import owner_parlays as op
from tests.integration.test_match_forecast import (  # noqa: F401  (the fixture and the data)
    AT,
    KO,
    World,
    world,
)
from tests.integration.test_pick_risks_db_ia724 import (  # noqa: F401  (the fixture)
    as_written,
    champions,
    figured,
    keep,
    packet,
)

pytestmark = pytest.mark.integration

MADE = AT + timedelta(minutes=30)


def his(db: psycopg.Connection[Any], legs: list[dict[str, Any]], *, status: str = "LOST", at: datetime = MADE) -> tuple[int, int]:
    """A parlay of an account, as the page keeps it. Returns the account and the parlay."""
    user = db.execute("INSERT INTO auth.users (email, display_name, password_hash) VALUES ('ia728@test.local', 'IA-728', '$argon2id$x') "
                      "ON CONFLICT (email) DO UPDATE SET display_name = 'IA-728' RETURNING id").fetchone()
    assert user is not None
    made = db.execute("INSERT INTO picks.user_parlays (user_id, status, combined_odds, profit_units, created_at, validation) VALUES (%s, %s, 4, %s, %s, '{}') RETURNING id",
                      (user[0], status, None if status == "BUILDING" else -1, at)).fetchone()
    assert made is not None
    for n, x in enumerate(legs, 1):
        db.execute("INSERT INTO picks.user_parlay_legs (user_parlay_id, leg_no, fixture_id, market_key, selection, line, odds, snapshot, status, settled_at) VALUES (%s, %s, %s, %s, %s, %s, 2, %s, %s, %s)",
                   (made[0], n, x["fixture"], x.get("market", "1X2"), x.get("selection", "Home"), x.get("line", 0), Jsonb(x.get("snapshot", {})), x.get("status", "LOSS"),
                    None if x.get("status") == "PENDING" else KO + timedelta(hours=3)))
    return int(user[0]), int(made[0])


def side_out(home: int, away: int) -> dict[str, Any]:
    return packet(absences={"home": {"key_out": home, "players": []}, "away": {"key_out": away, "players": []}})


def test_each_selection_comes_with_what_was_known_when_he_made_it_and_before_its_match(champions: World) -> None:  # noqa: F811
    db = champions.db
    fid = figured(champions)
    as_written(db)
    champions.consensus(fid, "1X2", "0", {"Home": 0.41, "Draw": 0.30, "Away": 0.29}, as_of=KO - timedelta(hours=1))
    champions.consensus(fid, "1X2", "0", {"Home": 0.99, "Draw": 0.005, "Away": 0.005}, as_of=KO + timedelta(minutes=5))
    keep(db, fid, side_out(0, 1))
    keep(db, fid, side_out(2, 1), at=KO - timedelta(hours=2))
    user, _ = his(db, [{"fixture": fid}, {"fixture": fid, "selection": "Away"}, {"fixture": fid, "market": "OU", "selection": "Over", "line": "2.5"}])
    (got,) = op.load(db, user, until=KO + timedelta(days=1))
    home, away, goals = got.legs
    assert (home.match, home.houses, home.close, home.out_then, home.out_later) == (fid, 0.52, 0.41, False, True), "never what came after the kick-off"
    assert home.page is not None and 0 < home.page < 1 and ol.signs_of(home) == ["casas", "baja_despues"] and home.name.startswith("Gana ")
    assert (away.houses, away.close, away.out_then) == (0.22, 0.29, True) and ol.signs_of(away) == ["baja"]
    assert (goals.houses, goals.out_then, goals.name, goals.status) == (0.53, None, f"Más de 2,5 goles en {home.name.removeprefix('Gana ')} {op.DASH} {away.name.removeprefix('Gana ')}", "LOSS") and goals.line is not None and float(goals.line) == 2.5


def test_what_he_was_told_when_he_made_it_stands_where_nobody_had_asked_the_houses_and_two_of_a_match_are_one_bet(champions: World) -> None:  # noqa: F811
    db = champions.db
    alone, pair = champions.fixture(), champions.fixture()
    together = {"together": {"legs": [2, 3], "factor": "0.8"}, "p_fair": "0.6"}
    user, made = his(db, [{"fixture": alone, "snapshot": {"p_fair": "0.35"}}, {"fixture": pair, "snapshot": together, "status": "WIN"},
                          {"fixture": pair, "market": "BTTS", "selection": "Yes", "snapshot": together, "status": "WIN"}])
    (got,) = op.load(db, user, until=KO + timedelta(days=1))
    assert [(x.houses, x.close, x.page, x.out_then, x.together, x.factor) for x in got.legs] == [(0.35, None, None, None, (), 1.0), *[(0.6, None, None, None, (2, 3), 0.8)] * 2]
    assert [(len(b.legs), round(b.p, 6)) for b in ol.bets(got)] == [(1, 0.35), (2, 0.45)] and [(p.id, x.match) for p, x in ol.alone([got])] == [(made, alone)]


def test_only_the_parlays_of_that_account_made_before_that_moment_are_read(champions: World) -> None:  # noqa: F811
    db = champions.db
    fid = champions.fixture()
    user, first = his(db, [{"fixture": fid}])
    his(db, [{"fixture": fid}], at=MADE + timedelta(days=3))
    his(db, [{"fixture": fid, "status": "PENDING"}], status="BUILDING")
    assert [p.id for p in op.load(db, user, until=MADE + timedelta(days=2))] == [first] and op.load(db, user + 1, until=KO + timedelta(days=9)) == []
    report = op.report(op.load(db, user, until=KO + timedelta(days=9)), at=KO + timedelta(days=9))
    assert report.counted == 2 and report.body.endswith(op.FOOT)
