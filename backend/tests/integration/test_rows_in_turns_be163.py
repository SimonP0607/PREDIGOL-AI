"""BE-163: reading in turns gives the same rows, in the same order, as reading them in one go."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row, tuple_row

from fbi.core.turns import ROWS_A_TURN, InTurns

ROWS = "SELECT g AS id, 'P ' || g AS name, NULLIF(mod(g, 3), 0) AS goals, now() AS at FROM generate_series(1, %s) g"


def read(conn: psycopg.Connection[Any], factory: type[psycopg.Cursor[Any]], rows: Any, n: int, *, first: int = 0) -> list[Any]:
    with factory(conn, row_factory=rows) as cur:
        cur.execute(ROWS, (n,))
        ahead = [cur.fetchone() for _ in range(first)]
        return [ahead, cur.fetchall(), cur.fetchone(), cur.rowcount]


@pytest.mark.parametrize("n", [0, 1, ROWS_A_TURN - 1, ROWS_A_TURN, ROWS_A_TURN + 1, 2 * ROWS_A_TURN, 2 * ROWS_A_TURN + 7])
def test_the_rows_are_the_same(db: psycopg.Connection[Any], n: int) -> None:
    for rows in (tuple_row, dict_row):
        whole = read(db, psycopg.Cursor, rows, n)
        assert read(db, InTurns, rows, n) == whole and len(whole[1]) == n
    if n > 2:
        assert read(db, InTurns, tuple_row, n, first=2) == read(db, psycopg.Cursor, tuple_row, n, first=2), "and from where it was"


def test_no_lot_is_larger_than_a_turn(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    lots: list[int] = []
    real = psycopg.Cursor.fetchmany

    def counted(self: Any, size: int = 0) -> Any:
        rows = real(self, size)
        lots.append(len(rows))
        return rows

    monkeypatch.setattr(psycopg.Cursor, "fetchmany", counted)
    db.cursor_factory = InTurns
    assert len(db.execute(ROWS, (3 * ROWS_A_TURN + 10,)).fetchall()) == 3 * ROWS_A_TURN + 10
    assert lots == [ROWS_A_TURN, ROWS_A_TURN, ROWS_A_TURN, 10]


def test_a_query_without_rows_says_so_as_always(db: psycopg.Connection[Any]) -> None:
    with InTurns(db) as cur:
        cur.execute("SET LOCAL statement_timeout = '5s'")
        with pytest.raises(psycopg.ProgrammingError):
            cur.fetchall()
