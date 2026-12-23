"""UX-357 against a real database: the pass gives a goalkeeper the goals he let in by the score, the same his matches show (UX-355)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg

from fbi.api.cache import clear as clear_cache
from fbi.api.services import player_matches
from fbi.stats import data as sd
from fbi.stats import player as sp

from .conftest import Seed
from .test_goals_let_in_db_ux355 import AT, world
from .test_stats_documents_db import _season


def test_the_pass_and_his_matches_say_the_same(db: psycopg.Connection[Any], seed: Seed) -> None:
    clear_cache()
    keeper, fixtures = world(db, seed)
    cs = db.execute("SELECT competition_season_id FROM core.fixtures WHERE id = %s", (fixtures[0],)).fetchone()
    data = sd.load_season(db, _season(db, int(cs[0])))  # type: ignore[index]
    mine = sorted((p for p in data.players if p.player_id == keeper), key=lambda p: p.kickoff_at)
    assert [p.against for p in mine] == [2] * 6
    assert [p.counts["goals_conceded"] for p in mine] == [2.0, 2.0, None, 2.0, 2.0, 2.0], "the match he shared is not measured"
    page = player_matches.build(db, keeper, at=AT + timedelta(days=1))
    season = next(s for s in page.splits if s.key == "season")
    assert next(f for f in season.figures if f.key == "goals_conceded").per90 == sp.value_of(sp.METRICS["goals_conceded"], mine).value == 2.0
    share = sp.value_of(sp.METRICS["save_pct"], mine).value
    assert share is not None and next(r for r in season.ratios if r.key == "save_pct").value == round(share, 3) == 60.0
