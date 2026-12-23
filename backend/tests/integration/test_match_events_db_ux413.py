"""UX-413: the page of a match says who goes off and who comes on, read from a real database: with a line-up, without one, and where the
provider wrote the two men the other way round. The transaction is rolled back after every test."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services.center import match_center

from .conftest import Seed
from .knowledge_world import FETCHED, KICKOFF, World, goal, sub

pytestmark = pytest.mark.integration


def changes(db: psycopg.Connection[Any], fid: int) -> list[tuple[int, str | None, str | None]]:
    center = match_center(db, fid).data
    assert center is not None
    return [(e.minute, e.player, e.assist) for e in center.events.data if e.type == "subst"]


def test_the_golden_match_as_its_events_say_it(db: psycopg.Connection[Any], seed: Seed) -> None:
    fid = World(db, seed).golden()  # 80': 503 off, 504 on
    assert changes(db, fid) == [(80, "Man 503", "Man 504")]


def test_without_a_line_up_and_turned_round(db: psycopg.Connection[Any], seed: Seed) -> None:
    world = World(db, seed)
    fid = world.match(KICKOFF)
    world.events(fid, [goal(0, 9, "home", 501), sub(1, 60, "home", 501, 504), sub(2, 70, "home", 505, 504), goal(3, 75, "away", 601),
                       sub(4, 80, "away", 606, 601)], fetched=FETCHED)
    assert changes(db, fid) == [(60, "Man 501", "Man 504"), (70, "Man 504", "Man 505"), (80, "Man 601", "Man 606")]


def test_both_men_carry_our_number(db: psycopg.Connection[Any], seed: Seed) -> None:
    world = World(db, seed)
    fid = world.golden()
    ours = {n: db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s) ON CONFLICT (provider_player_id) DO UPDATE "
                          "SET name = EXCLUDED.name RETURNING id", (n, f"Man {n}")).fetchone() for n in (503, 504)}
    center = match_center(db, fid).data
    assert center is not None
    (e,) = [x for x in center.events.data if x.type == "subst"]
    assert (e.player_id, e.assist_id) == tuple(row[0] for row in ours.values() if row)
