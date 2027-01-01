"""How the season of a competition ends, as its page reads it (UX-635): the engine's own figures of a made-up league (the season of IA-696's tests),
in the order of a page; nothing when the season is over, when the count is old or when there is none; and the competition says whether it has one."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import catalog
from fbi.api.services import season_outlook as svc
from fbi.competitions import scenario_store as store
from fbi.competitions import season_outlook as so
from tests.integration.test_season_outlook_db_ia696 import (  # noqa: F401 - a fixture
    AT,
    CLUBS,
    COMP,
    LEAGUE,
    NOW,
    SECOND,
    SIMS,
    season,
)

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _this_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_API_CACHE", "0")
    monkeypatch.setattr(svc, "_now", lambda: AT + timedelta(hours=1))
    monkeypatch.setattr(so, "ENOUGH", 10)  # of the few seasons a test plays out


def figures(db: psycopg.Connection[Any]) -> None:
    store.rebuild(db, LEAGUE, 2026, now=AT, sims=SIMS, limit=3)
    prepared = store.prepare(db, LEAGUE, 2026, at=AT, sims=SIMS)
    assert prepared is not None and store.write(db, store.compute(prepared), code_version="test") is not None


def test_the_page_gets_each_club_with_its_lines_its_points_and_its_next_match(season: psycopg.Connection[Any]) -> None:  # noqa: F811
    assert svc.public(season, COMP).data is None and not svc.told(season, COMP), "no figures yet"
    figures(season)
    told = svc.public(season, COMP).data
    assert told is not None and svc.told(season, COMP) and svc.public(season, SECOND).data is None
    assert (told.competition.name, told.season, told.as_of, told.seasons_played) == ("La Liga", 2026, AT, SIMS)
    [table] = told.tables
    assert (table.played, table.left, len(table.teams)) == (190, 190, 20)
    assert [(x.kind, x.label.es) for x in table.lines][:2] == [("champion", "Campeón"), ("continental", "Champions League")]
    assert table.lines[-1].kind == "relegation" and all(x.label.es and x.label.en for x in table.lines)
    for club in table.teams:
        assert len(club.lines) == len(table.lines) and club.places is not None and sum(club.places) == pytest.approx(1, abs=0.01)
        assert club.ends_with is not None and club.ends_with.low <= club.ends_with.mid <= club.ends_with.high
        assert club.next is not None and club.next.rival.id != club.team.id and club.next.kickoff_at > AT
        for shares in (club.next.win, club.next.draw, club.next.loss):
            assert shares is None or len(shares) == len(table.lines)
    assert sum(x.lines[0].share or 0 for x in table.teams) == pytest.approx(1, abs=0.01), "one champion"


def test_the_race_has_the_clubs_with_most_of_the_title_day_by_day_and_its_measure(season: psycopg.Connection[Any]) -> None:  # noqa: F811
    figures(season)
    told = svc.public(season, COMP).data
    assert told is not None
    [table] = told.tables
    assert table.race is not None and table.record is not None
    assert [d.isoformat() for d in table.race.days] == ["2026-08-14", "2026-08-15", "2026-08-22", "2026-12-20"]
    first = max(table.teams, key=lambda x: x.lines[0].share or 0)
    share = first.lines[0].share
    assert share is not None and table.race.clubs[0].team_id == first.team.id and table.race.clubs[0].shares[-1] == share
    assert 1 <= len(table.race.clubs) <= svc.IN_THE_RACE and all(len(c.shares) == 4 for c in table.race.clubs)
    now = [c.shares[-1] or 0 for c in table.race.clubs]
    assert now == sorted(now, reverse=True) and min(now) >= svc.AT_LEAST
    assert table.record.low <= share * 100 < table.record.high and (table.record.seasons, table.record.leagues) == (292, 141)


def test_an_old_count_and_a_season_that_is_over_are_not_told(season: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    figures(season)
    # a match was played after the count, and ended more than a day ago: the count does not know it
    season.execute("UPDATE core.fixtures SET kickoff_at = %s, status_short = 'FT', status_group = 'finished' WHERE id = "
                   "(SELECT id FROM core.fixtures WHERE competition_season_id = %s AND status_group = 'scheduled' ORDER BY kickoff_at LIMIT 1)",
                   (AT + timedelta(hours=3), NOW))
    monkeypatch.setattr(svc, "_now", lambda: AT + timedelta(hours=20))
    assert svc.told(season, COMP), "it has just ended: the next count has it"
    monkeypatch.setattr(svc, "_now", lambda: AT + timedelta(hours=40))
    assert not svc.told(season, COMP) and svc.public(season, COMP).data is None


def test_the_competition_says_whether_its_season_s_end_can_be_told(season: psycopg.Connection[Any]) -> None:  # noqa: F811
    assert catalog.competition_detail(season, COMP).data.outlook is False  # type: ignore[union-attr]
    figures(season)
    assert catalog.competition_detail(season, COMP).data.outlook is True  # type: ignore[union-attr]
    assert len(CLUBS) == 20


def test_a_line_nobody_named_is_not_shown_and_the_race_needs_two_days() -> None:
    zones = [{"kind": "champion", "label": {"es": "Campeón", "en": "Champion"}}, {"kind": "next_phase", "label": None}]
    day = {"day": AT.date(), "content": {"tables": [{"key": "a", "zones": zones, "teams": [{"team": 1, "zones": [0.6, 0.2]}]}]}}
    assert svc.race([day], "a", [1]) is None, "a line needs two points"
    after = {"day": (AT + timedelta(days=1)).date(), "content": {"tables": [{"key": "a", "zones": zones, "teams": [{"team": 1, "zones": [None, 1.0]}]}]}}
    assert svc.race([day, after], "a", [1]) is None, "inside the knock-outs nothing is said of the title"
    assert svc.race([day, day], "b", [1]) is None
