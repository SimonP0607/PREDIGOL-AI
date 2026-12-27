"""IA-568 on a real database: ``market.fixture_outcomes`` carries the shots and the shots on target of each half, read from what PM-05-01 kept and
only when they can be trusted, like the corners of a half - whose own four columns come out of the new reading as they came out of the old one."""

from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

import psycopg
import pytest

from fbi.market.rules import RULES_BY_MEASURE
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status
from tests.integration.test_corners_halves_db import ask_one
from tests.integration.test_period_stats_db import (  # noqa: F401
    body_of,
    conn,
    switch,
)

pytestmark = pytest.mark.integration
NAMES = {"corners": "Corner Kicks", "shots": "Total Shots", "shots_on_target": "Shots on Goal"}
COLUMNS = tuple(f"{count}_{period}_{side}" for count in NAMES for period in ("1h", "2h") for side in ("home", "away"))
VERSIONS = Path(__file__).resolve().parents[2] / "migrations" / "versions"


def figure(body: dict[str, Any], team: int, block: str, name: str) -> int:
    return int(next(i["value"] for i in body["response"][team][block] if i["type"] == name))


def outcome(c: psycopg.Connection, fid: int, view: str = "market.fixture_outcomes", columns: tuple[str, ...] = COLUMNS) -> dict[str, Any]:
    row = c.execute(f"SELECT {', '.join(columns)} FROM {view} o WHERE fixture_id = %s", (fid,)).fetchone()
    assert row is not None
    return dict(zip(columns, row, strict=True))


def migration(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name[:4], VERSIONS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
@pytest.mark.parametrize(("answer", "n"), [("typical", 80), ("no_fouls", 81), ("kleague", 82), ("libertadores", 83)])
async def test_the_shots_of_each_half_are_what_the_answer_says(conn: psycopg.Connection, answer: str, n: int) -> None:  # noqa: F811
    body = body_of(answer, 1, 2)
    fid = await ask_one(conn, n, body)
    ok = set(conn.execute("SELECT sums_ok FROM core.fixture_period_asks WHERE fixture_id = %s", (fid,)).fetchone()[0])  # type: ignore[index]
    got = outcome(conn, fid)
    assert {"shots", "shots_on_target"} & ok, "the real answers give at least one of the two whole"
    for count, name in NAMES.items():
        for period in ("1h", "2h"):
            for team, side in enumerate(("home", "away")):
                said = got[f"{count}_{period}_{side}"]
                assert said == (figure(body, team, f"statistics_{period}", name) if count in ok else None), (count, period, side)


@pytest.mark.asyncio
async def test_a_half_is_graded_and_one_the_match_contradicts_is_not_known(conn: psycopg.Connection) -> None:  # noqa: F811
    body = body_of("typical", 1, 2)
    fid = await ask_one(conn, 84, body)
    got = outcome(conn, fid)
    total = got["shots_1h_home"] + got["shots_1h_away"]
    rule = RULES_BY_MEASURE["shots_1h"]
    assert settle_numbers(rule, "over_under", "match", "Over", Decimal(total) - Decimal("0.5"), got) == Status.WIN
    assert settle_numbers(rule, "over_under", "match", "Over", Decimal(total) + Decimal("0.5"), got) == Status.LOSS
    conn.execute("UPDATE core.fixtures SET status_short = 'AET' WHERE id = %s", (fid,))
    late = outcome(conn, fid)
    assert late["shots_1h_home"] == got["shots_1h_home"] and late["shots_2h_home"] is None and late["shots_on_target_2h_away"] is None
    for item in body["response"][0]["statistics"]:
        if item["type"] == "Total Shots":
            item["value"] = 99  # the halves say another number
    other = await ask_one(conn, 85, body)
    said = outcome(conn, other)
    assert said["shots_1h_home"] is None and said["shots_2h_away"] is None and said["shots_on_target_1h_home"] is not None, "each count by its own proof"


@pytest.mark.asyncio
async def test_the_corners_come_out_of_the_new_reading_as_they_came_out_of_the_old_one(conn: psycopg.Connection) -> None:  # noqa: F811
    ids = [await ask_one(conn, 86, body_of("typical", 1, 2)), await ask_one(conn, 87, body_of("sum_off", 1, 2))]
    before = migration("0177_corners_by_half_outcomes")
    body = before.HALVES.replace("{base}", before.base_sql()).split("AS\n", 1)[1]
    names = [d.name for d in conn.execute("SELECT * FROM market.fixture_outcomes LIMIT 0").description or ()]
    old = [d.name for d in conn.execute(f"SELECT * FROM ({body}) q LIMIT 0").description or ()]
    assert names[:len(old)] == old and names[len(old):] == list(COLUMNS[4:]), "the eight new columns come after every one there was"
    for fid in ids:
        assert outcome(conn, fid, columns=tuple(old)) == outcome(conn, fid, f"({body})", tuple(old))


def test_the_migration_goes_back_to_the_view_it_found(monkeypatch: pytest.MonkeyPatch) -> None:
    now, before = migration("0200_shots_by_half_outcomes"), migration("0177_corners_by_half_outcomes")
    assert (now.revision, now.down_revision) == ("0200", "0199") and now._before().HALVES == before.HALVES
    ran: list[str] = []
    monkeypatch.setattr(now, "op", type("Op", (), {"execute": staticmethod(ran.append)}))
    now.downgrade()
    assert ran[1] == "DROP VIEW IF EXISTS market.fixture_outcomes" and ran[2] == before.HALVES.replace("{base}", before.base_sql())
    assert before.COMMENT in ran[3]
