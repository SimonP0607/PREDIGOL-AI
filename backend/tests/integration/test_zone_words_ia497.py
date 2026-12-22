"""IA-497 against a real database: a table the provider words in no way carries, for every reader, what its rulebook says each place gives - the
page of the competition, the match's packet and the chronicle's sentences -, and the morning watch says when what is told of a place is not
what the season's rulebook says.

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.ai import competition_watch
from fbi.ai import context as ctx
from fbi.api.services import center
from fbi.api.services import story as story_service
from fbi.competitions import rules as rl
from fbi.competitions import standing_order as so
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_packet_settled_ia347 import START, WEEK, League, double
from tests.integration.test_table_moves_ia354 import built

pytestmark = pytest.mark.integration

ROUND = "Caf Confederation Cup"


def group_of_four(db: psycopg.Connection[Any]) -> tuple[League, int, datetime]:
    """Group B of the CAF Confederation Cup after three of its six rounds, worded in no way (9, 6, 2 and 0 points), and the 3rd's match of the
    fourth at home to the 2nd."""
    lg = League(db, 20, 4)
    pairs = double(list(lg.team))
    lg.before(ROUND, pairs)
    games = lg.rounds(lg.cs, ROUND, pairs, START, 3)
    ko = START + 3 * WEEK
    at = ko - timedelta(days=2)
    lg.table(at, "Group B", [(n, n, points, 3, None) for n, points in zip(lg.team, (9, 6, 2, 0), strict=True)])
    return lg, games[4][0], ko


def test_a_group_with_no_words_tells_who_goes_through(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)  # the rules production reads
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)
    monkeypatch.setenv(ctx.PLACES_SWITCH, "on")
    monkeypatch.setenv("FBI_COMPETITION_TABLES", "1")
    lg, fixture, ko = group_of_four(db)
    page = center.competition_table(db, lg.comp, season=2026).data
    assert page is not None and [t.zones_reviewed for t in page.tables] == [True]
    assert [(r.rank, r.zone, r.place) for r in page.tables[0].rows] == [
        (1, "playoff", "playoff"), (2, "playoff", "playoff"), (3, None, None), (4, None, None)], "the first two of each group go through"

    low = built(db, fixture, ko)
    side_of = {team: n for n, team in lg.team.items()}
    home, away = (side_of[int(low.content["fixture"][side]["id"])] for side in ("home", "away"))
    ranks = {"home": home, "away": away}
    for side, rank in ranks.items():
        st = low.content["stakes"][side]
        assert (st["rank"], st["zone"]) == (rank, "playoff" if rank <= 2 else None)
        if rank > 2:
            assert (st["zone_above"], st["gap_up"]) == ("playoff", 6 - {3: 2, 4: 0}[rank])
    names = {side: low.content["fixture"][side]["name"] for side in ("home", "away")}
    facts = (*story_service.reading_facts(low.content), *story_service.rank_facts(low.content))
    inp = un.NarrativeInput(fixture_id=1, packet_id=1, data_at=ko, story_hash="a" * 64, home=names["home"], away=names["away"],
                            competition="-", facts=tuple(facts), news=(), caps={"summary": 2, "home": 3, "away": 3})
    said = {3: "es 3.º en la tabla, a 4 puntos de la zona de clasificación a la siguiente fase.",
            4: "es 4.º en la tabla, a 6 puntos de la zona de clasificación a la siguiente fase.",
            2: "es 2.º, en zona de clasificación a la siguiente fase.", 1: "es 1.º, en zona de clasificación a la siguiente fase."}
    told = [s["text"] for s in un.code_told(inp)["es"]]
    assert told[:2] == [f"{names[side]} {said[rank]}" for side, rank in ranks.items()]

    monkeypatch.delenv("FBI_COMPETITION_TABLES")  # the tables of the regulation switched off: positions, and no zone
    page = center.competition_table(db, lg.comp, season=2026).data
    assert page is not None and [t.zones_reviewed for t in page.tables] == [False] and {r.zone for r in page.tables[0].rows} == {None}
    off = built(db, fixture, ko).content["stakes"]
    assert {off[side]["zone"] for side in ranks} | {off[side]["zone_above"] for side in ranks} == {None}


def test_only_the_tables_a_rulebook_lists_are_touched(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_COMPETITION_TABLES", "1")
    lg, _fixture, ko = group_of_four(db)
    at = ko - timedelta(days=2)
    lg.table(at, "Ranking of third-placed teams", [(n, n, 9 - n, 3, "Next round") for n in lg.team])
    places = so.places(db, lg.cs, at, league=20, season=2026)
    assert {key for key, _team in places} == {"Group B"}
    assert {places[("Group B", lg.team[n])].words for n in (1, 2)} == {"Next Round"} and places[("Group B", lg.team[3])].words is None
    assert so.places(db, lg.cs, at, league=20, season=2025) == {}, "a season with no rulebook"


LIGA = """
schema: competition-rules/1
league_id: 99974
competition: Liga
country: Nowhere
version: 1
seasons: [2026]
sources:
  - {publisher: Liga, title: Reglamento, url: "https://example.org/r.pdf", checked_at: 2026-12-22, applies_to: season 2026/27, articles: "1"}
tournaments:
  - key: season
    name: Liga
    phases:
      - key: league
        name: Liga
        format: league
        rounds: ["Regular Season - *"]
        teams: 6
        schedule: double_round_robin
        ranking: {tiebreakers: [goal_difference]}
        zones:
          - {kind: champion, from: 1, to: 1}
          - {kind: relegation_playoff, from: 5, to: 5}
          - {kind: relegation, last: 1}
"""


def test_the_watch_says_a_place_told_that_is_not_the_regulations(db: psycopg.Connection[Any], seed: Seed, tmp_path: Path) -> None:
    lg = League(db, 99974, 6)
    lg.rounds(lg.cs, "Regular Season", double(list(lg.team)), START, 3)
    now = START + 2 * WEEK + timedelta(days=2)
    folder = tmp_path / "99974_liga"
    folder.mkdir()
    (folder / "v1.yaml").write_text(LIGA, encoding="utf-8")
    library = rl.Library(files=rl.load_files(tmp_path), coverage=rl.library().coverage)
    words = {1: "Promotion - Champions League", 5: "Relegation - Segunda", 6: "Relegation - Segunda"}
    lg.table(now - timedelta(days=1), "Liga", [(n, n, 12 - n, 3, words.get(n)) for n in lg.team])
    found = competition_watch.zone_items(db, at=now, library=library)
    assert [(w.league_id, w.finding) for w in found] == [(99974, "zones_differ")]
    assert found[0].detail == "«Liga», 5.º (abajo): descenso directo en lo que se cuenta, promoción por la permanencia en el reglamento"
    assert "se cuenta un puesto que no es el del reglamento" in found[0].line()

    db.execute("UPDATE core.standings SET description = 'Liga (Relegation)' WHERE competition_season_id = %s AND rank = 5", (lg.cs,))
    assert competition_watch.zone_items(db, at=now, library=library) == [], "the provider's words for a relegation play-off"
