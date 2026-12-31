"""Taking turns inside one process (BE-160, BE-163, BE-164).

Python runs one thread at a time, and the worker and the API have many: a job that computes for minutes beside the live, which sends hundreds of short
orders to the database; the keeper of the console's heavy answers beside a reader who opens a match. Three things make the others wait:

* The turn. A thread that waits asks for it after ``TURN_SECONDS``. Python's own is five times that, and the live asks hundreds of times in each pass.
* The rows. The one that runs lets go between two steps of Python, and what psycopg does in a single step of its own it does to the end. ``fetchall`` is
  one: it turns every row of the answer into Python's before anybody else moves. ``InTurns`` is the cursor that turns them ``ROWS_A_TURN`` at a time: the
  same rows, in the same order, with a step between two lots.
* The sweep. Python looks for objects nobody holds any more, and a whole sweep looks at every object there is with everybody stopped: 0.2 to 0.5 seconds
  on the server. It began one whenever a job had read a hundred thousand rows. Now it counts ``SWEEP_EVERY`` new objects, and not 700, before each small
  sweep, and a whole one comes after a hundred of those.

Measured on the server on 31 Dec 2026, reading the 322,000 matches of the history and their shots, as the picks do: nine stops of more than a tenth of a
second, the longest of 0.86, became one of 0.17, and the reading itself went from 10.5 seconds to 7.3.

And one job goes before the others: the one that reads the matches in play. Storing 123 of them sends 2,700 orders, it waits for a turn in each, and with
several jobs computing at once the turn comes round to it after all of them. While it works (``shortest_turns``) the turn is ten times shorter still.
"""

from __future__ import annotations

import gc
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Final

import psycopg
from psycopg.rows import Row

TURN_SECONDS: Final = 0.001
"""How long a thread that computes keeps the interpreter while another one waits for it."""
SHORTEST_TURN_SECONDS: Final = 0.0001
"""The same inside ``shortest_turns``. Not for ever: with four jobs computing, turns this short all day would cost each of them a third of its pace."""
ROWS_A_TURN: Final = 500
"""Rows turned into Python's in one go: two or three thousandths of a second."""
SWEEP_EVERY: Final = 10_000
"""New objects before a small sweep of the memory; Python's own number is 700. What nobody holds is freed at once all the same: the sweep is only for
objects that hold each other."""


def take_short_turns() -> None:
    """For this whole process, from here on."""
    sys.setswitchinterval(TURN_SECONDS)
    gc.set_threshold(SWEEP_EVERY, 10, 10)


_lock: Final = threading.Lock()
_turn_before: list[float] = []
"""One entry for each ``shortest_turns`` that is running. The first is the turn there was, and it is the last one out."""


@contextmanager
def shortest_turns() -> Iterator[None]:
    """While the block runs, a thread that waits has the interpreter in a tenth of ``TURN_SECONDS``. The turn is the whole process's, so when two blocks
    overlap it goes back to what it was with the last one that ends."""
    with _lock:
        _turn_before.append(sys.getswitchinterval())
        sys.setswitchinterval(SHORTEST_TURN_SECONDS)
    try:
        yield
    finally:
        with _lock:
            before = _turn_before.pop()
            if not _turn_before:
                sys.setswitchinterval(before)


class InTurns(psycopg.Cursor[Row]):
    """A cursor whose ``fetchall`` lets the other threads run between two lots of rows."""

    def fetchall(self) -> list[Row]:
        rows = self.fetchmany(ROWS_A_TURN)
        last = len(rows)
        while last == ROWS_A_TURN:
            more = self.fetchmany(ROWS_A_TURN)
            rows += more
            last = len(more)
        return rows
