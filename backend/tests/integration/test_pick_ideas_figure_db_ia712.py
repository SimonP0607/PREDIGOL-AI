"""IA-712 on a real database: what the houses gave a selection when the page's figure of it was made is read beside what they give it now; while they are a point and a half under, the idea gives
no pick, and with the next figure it is asked again. And what the first rule gave goes on its way - looked at, told and settled - while its ideas give no other pick."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.services import idea_board, idea_picks
from fbi.chronicle import seal_job
from fbi.picks.daily import product_day
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import day, job, prices
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import LATER, SAID, Match, asked, match  # noqa: F401  (the fixture and its match)

pytestmark = pytest.mark.integration

DOWN = {("1X2", "Home"): ("2.15", "2.10", "2.05"), ("1X2", "Away"): ("3.60", "3.55", "3.50")}
"""The houses come down on the home side: it pays more, and it is worth less."""


def why(m: Match, idea: str, at: Any) -> str | None:
    seen = job.look(m.db, m.fid, at=at, priced=True)
    assert seen is not None
    return next(c.why_not for c in seen.choices if c.idea.name == idea)


def test_what_the_houses_gave_it_when_its_figure_was_made_is_read_beside_what_they_give_it_now(match: Match) -> None:  # noqa: F811
    board = prices.read(match.db, match.fid, at=AT)
    assert {k[:2]: round(p.behind or 0, 2) for k, p in board.prices.items()} == {("1X2", "Home"): 0, ("1X2", "Draw"): 0, ("1X2", "Away"): 0, ("OU", "Over"): 0, ("OU", "Under"): 0}
    match.houses.odds |= DOWN
    moved = prices.read(match.db, match.fid, at=AT)
    home, over = moved.get("1X2", "Home"), moved.get("OU", "Over", 2.5)
    assert home is not None and over is not None and home.houses is not None and home.behind == pytest.approx(SAID["1X2", "0"]["Home"] - home.houses) and home.stale and not over.stale
    assert home.page == pytest.approx(0.5) and home.over_fair is not None and home.over_fair > 0.07, "by the figure of before it seems to pay seven per cent more than its worth"


def test_a_pick_waits_for_the_figure_that_knows_what_the_houses_say_now(match: Match, world: World) -> None:  # noqa: F811
    match.houses.odds |= DOWN
    report = match.run(AT)
    assert (report.given, report.why_not["cifra_atrasada"]) == (1, 1) and match.life() == {"abierto": [("publicado", "pase", None)]}, "the goals have not moved"
    told = idea_picks.build(match.db, moment=AT, fixture_id=match.fid).reading
    assert next(i.why_text.es for i in told.ideas if i.why_not == "cifra_atrasada").startswith("Las casas le bajaron 2,")  # type: ignore[union-attr]
    assert match.run(AT + LATER).given == 0, "nobody has made another figure: it still waits"
    later = AT + 2 * LATER
    now = prices.read(match.db, match.fid, at=later)
    world.consensus(match.fid, "1X2", "0", {s: float(now.prices["1X2", s, Decimal(0)].houses or 0) for s in ("Home", "Draw", "Away")}, as_of=later)
    world.champion("1X2", "dixon_coles", "logit2", {"a": 0.0, "b": 1.0, "c": 0.0}, known_at=AT + LATER, promoted=AT + LATER)
    world.write(match.fid, later)
    assert match.run(later + timedelta(minutes=10)).given == 1 and match.life()["superior:home"] == [("publicado", "pase", None)]
    given = next(r for r in match.rows("idea_picks") if r["idea"] == "superior:home")
    assert (str(given["odds"]), given["version"]) == ("2.150", cat.VERSION)


def of_the_first_rule(db: psycopg.Connection[Any]) -> None:
    """What there was when the rule changed: the readings and the picks of ``ideas-v1``."""
    for table in ("pick_readings", "idea_picks"):
        db.execute(f"ALTER TABLE intel.{table} DISABLE TRIGGER {table}_append_only")
        db.execute(f"UPDATE intel.{table} SET version = %s WHERE version = %s", (cat.FIRST, cat.VERSION))
        db.execute(f"ALTER TABLE intel.{table} ENABLE TRIGGER {table}_append_only")


def test_what_the_first_rule_gave_goes_on_its_way_and_its_ideas_give_no_other_pick(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    of_the_first_rule(match.db)
    assert job.due(match.db, AT + timedelta(minutes=20)) == [match.fid], "a match with a pick is looked at on every pass, whatever the rule that gave it"
    report = match.run(AT + LATER)
    assert (report.given, report.readings) == (0, 1), "the match is read with the rule in force, and nothing is given twice"
    assert {r["version"] for r in match.rows("idea_picks")} == {cat.FIRST} and [r["version"] for r in match.rows("pick_readings")] == [cat.FIRST, cat.VERSION]

    at = AT + LATER + timedelta(minutes=5)
    sheet = idea_picks.build(match.db, moment=at, fixture_id=match.fid)
    assert len(sheet.picks.items) == 2 and [i.idea.key for i in sheet.reading.ideas] == ["superior", "superior", "abierto", "cerrado"], "one reading of the match, the last"  # type: ignore[union-attr]
    board = asked(match, monkeypatch, "/picks", at=at)
    assert [p["model"] for p in board["picks"]] == [cat.FIRST] * 2 and len(board["top"]) == 2 and board["markets"] == ["1X2", "OU"]
    the_set = idea_board.day_set(match.db, product_day(KO), moment=at)
    assert the_set is not None and [i.model for i in the_set.items] == [cat.FIRST] * 2
    told = day.told(match.db, product_day(KO), moment=at)
    assert (len(told.standing), told.matches, told.without) == (2, 1, ())
    with match.db.cursor() as cur:
        cur.execute(seal_job.READINGS_SQL, {"f": match.fid, "kickoff": KO, "at": at})
        assert [r[1] for r in cur.fetchall()] == [cat.VERSION], "the seal keeps the one in force of each catalogue"

    match.houses.odds["1X2", "Home"] = ("1.90", "1.88", "1.87")
    match.run(AT + 2 * LATER)
    assert match.life()["superior:home"][-1] == ("retirado", "cuota", "precio_corto")
    match.ends(2, 1)
    assert match.settle(KO + timedelta(hours=3)).settled == 2, "and it is settled like any other"
