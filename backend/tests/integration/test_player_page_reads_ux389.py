"""UX-389 against a real database: a man's page reads his matches once - his teams come from them -, and a count of finished matches is kept
until there is another one."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import psycopg
import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.services import center
from fbi.api.services import player_appearances as pa
from fbi.api.services import player_matches as pm

from .test_player_appearances_ux379 import AT, MATE, RIVAL, SCORER, SUB, World, world

pytestmark = pytest.mark.integration
__all__ = ["world"]
GOAL, CHANGE = ("Goal", "Normal Goal"), ("subst", "Substitution 1")


def his_file(w: World, provider: int) -> Any:
    page = center.player(w.db, w.ids[provider], at=AT).data
    assert page is not None
    return page.player


def test_his_teams_are_the_ones_of_his_last_matches(world: World) -> None:
    """Without a squad that lists him: the club of his last line-up, also in a league without sheets; and his national side apart."""
    w = world
    clear_cache()
    one = his_file(w, SCORER)
    assert (one.team, one.club_source, one.last_team, one.national_team) == ("Club EA Sur", "appearances", "Club EA Sur", None)
    side = w.team(979241, "Selección EA")
    w.db.execute("UPDATE core.teams SET is_national = true WHERE id = %s", (side,))
    cup = w.season("Copa de Selecciones EA", 979104, 2034)
    played = w.match(cup, side, w.rival, 1, (1, 0))
    w.lineup(played, "home", [SCORER], [979433])
    w.events(played, (9, "home", *GOAL, SCORER, None), (60, "home", *CHANGE, SCORER, 979433))
    clear_cache()
    one = his_file(w, SCORER)
    assert (one.team, one.last_team, one.national_team) == ("Club EA Sur", "Selección EA", "Selección EA"), "his last match does not change his club"


def test_a_man_who_has_not_played_has_no_figures(world: World) -> None:
    alone = world.player(979481, "N. Nuevo")
    clear_cache()
    page = center.player(world.db, alone, at=AT).data
    assert page is not None and (page.player.apps, page.player.minutes, page.player.goals, page.player.team) == (0, None, None, None)
    assert center.player(world.db, 999_999_999, at=AT).data is None


def test_a_count_is_kept_until_there_is_another_match(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """With the API's memory on: the club's season, the league's and the pages made of them, once; and anew after the next match."""
    monkeypatch.setenv("FBI_API_CACHE", "1")
    clear_cache()
    read: list[int] = []
    real = pa.of_club

    def counting(conn: Any, sides: Mapping[int, str]) -> pa.Club:
        read.append(len(sides))
        return real(conn, sides)
    monkeypatch.setattr(pa, "of_club", counting)
    w = world

    def goals(provider: int) -> int | None:
        page = center.player(w.db, w.ids[provider], at=AT).data
        assert page is not None
        return next(s.goals for s in page.seasons.data if s.competition == "Segunda EA")

    try:
        assert goals(SCORER) == 3
        once = len(read)
        assert (goals(SCORER), goals(MATE), goals(SUB)) == (3, 0, 0)
        assert len(read) == once, "the men of a club share its season"
        five = w.match(w.second, w.club, w.rival, 2, (1, 0))
        w.events(five, (30, "home", *GOAL, SCORER, MATE), (60, "home", *CHANGE, MATE, SUB))
        assert goals(SCORER) == 4 and len(read) > once
        first, newest = pa.season_count(w.db, w.second)
        assert pa.season_count(w.db, w.second)[0] is first and newest is not None, "and so do the pages of a competition"
    finally:
        clear_cache()


def test_an_old_match_with_a_sheet_needs_no_score(db: psycopg.Connection[Any], world: World) -> None:
    """His season of long ago stays as his sheets have it, and each match still says its score in his list."""
    w = world
    clear_cache()
    long_ago = w.match(w.first, w.old, w.rival, 900, (2, 1))
    db.execute("INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, player_name, minutes, is_substitute, passes_total, "
               "goals, assists, rating, payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 'home', 'x', 90, false, 20, 2, 1, 8.0, %s, %s)",
               (long_ago, SCORER, w.h, AT))
    man = pa.of_player(db, SCORER, AT)
    old = next(a for a in man.found if a.fixture_id == long_ago)
    assert (old.figures["goals"], old.figures["assists"], old.row["goals_home"]) == (2, 1, None)
    listed = next(m for m in pm.build(db, w.ids[SCORER], competition_id=w.one("SELECT competition_id FROM core.competition_seasons WHERE id = %s", (w.first,)),
                                      season=2033, at=AT).matches if m.fixture_id == long_ago)
    assert (listed.goals_for, listed.goals_against, listed.result) == (2, 1, "W")
    assert RIVAL in w.ids
