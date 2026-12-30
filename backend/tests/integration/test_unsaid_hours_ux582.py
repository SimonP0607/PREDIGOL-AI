"""UX-582: an hour the league has not said yet is not given as good, by one rule for the page, the phone's calendar, the picture of a match and the Telegram bot.

* A round of four or more, all of it at one moment and more than a week ahead, has no hour yet; one of three has, and so does a round spread over a weekend, or one near.
* A league whose rounds are played like that has it: most of its played rounds began at once.
* What is postponed is out of the count.
* A match says it in its list, its page and its team's; the calendar says «hora por confirmar», and the picture, no hour. What the provider says has no hour (TBD) says
  it too, however near it is. Nothing is asked of the database for the matches of these days."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.repositories.fixtures import FixtureFilter
from fbi.api.services import calendar_feed, matches, share_card
from fbi.core import unsaid_hours
from fbi.core.clock import now
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in

pytestmark = pytest.mark.integration

AT = datetime(2026, 12, 28, 17, 0, tzinfo=UTC)
FAR = datetime(2027, 1, 23, 21, 0, tzinfo=UTC)
FIRST = 7_820_000


class League:
    """One league with its own teams, whose rounds a test writes."""

    def __init__(self, conn: psycopg.Connection[Any], n: int) -> None:
        self.conn, self.n = conn, FIRST + n * 1000
        league = scalar(conn.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, tier, is_tracked) VALUES "
                                     "(%s, 'Primera A', 'Colombia', 'league', 'club', 'domestic_league', 2, true) RETURNING id", (self.n,)))
        self.season = scalar(conn.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2027) RETURNING id", (league,)))
        self.teams = [int(scalar(conn.execute("INSERT INTO core.teams (provider_team_id, name, country) VALUES (%s, %s, 'Colombia') RETURNING id", (self.n + i, f"Club {n}.{i}"))))
                      for i in range(2)]

    def round(self, name: str, *kickoffs: datetime, state: str = "NS") -> list[int]:
        out = []
        for at in kickoffs:
            self.n += 1
            group = {"NS": "scheduled", "TBD": "scheduled", "PST": "postponed"}.get(state, "finished")
            out.append(int(scalar(self.conn.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, "
                                                    "status_group, round) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                                                    (self.n + 500, self.season, *self.teams, at, state, group, name)))))
        return out


def mine(db: psycopg.Connection[Any], at: datetime = AT) -> list[int]:
    """The ones of these leagues: a test of another module may have left its own."""
    ours = {int(r[0]) for r in db.execute("SELECT id FROM core.fixtures WHERE provider_fixture_id >= %s AND provider_fixture_id < %s", (FIRST, FIRST + 100_000)).fetchall()}
    return [i for i in unsaid_hours.read(db, at) if i in ours]


def test_a_whole_round_at_one_hour_far_ahead_has_no_hour_yet(db: psycopg.Connection[Any], seed: Seed) -> None:
    liga = League(db, 1)
    first = liga.round("Apertura - 1", *[FAR] * 4)
    liga.round("Apertura - 2", FAR + timedelta(days=7), FAR + timedelta(days=7), FAR + timedelta(days=7), FAR + timedelta(days=8))  # already shared out
    liga.round("Apertura - 3", *[FAR + timedelta(days=14)] * 3)  # three say nothing
    assert mine(db) == first
    assert mine(db, FAR - timedelta(days=7)) == [], "a week before, the hour written is the one it is played at"
    assert mine(db, FAR - timedelta(days=7, minutes=1)) == first
    # of one season alone, as the bot asks it
    assert unsaid_hours.read(db, AT, season=int(liga.season)) == first and unsaid_hours.read(db, AT, season=-1) == []


def test_one_that_was_postponed_does_not_hide_the_others(db: psycopg.Connection[Any], seed: Seed) -> None:
    liga = League(db, 2)
    first = liga.round("Apertura - 1", *[FAR] * 4)
    moved = liga.round("Apertura - 1", FAR + timedelta(days=3), state="PST")
    assert mine(db) == first and moved[0] not in mine(db)


def test_a_league_that_plays_its_rounds_at_once_has_its_hour(db: psycopg.Connection[Any], seed: Seed) -> None:
    liga = League(db, 3)
    for n, spread in ((1, 0), (2, 0), (3, 1)):  # two of its three played rounds began at once
        day = AT - timedelta(days=7 * n)
        liga.round(f"Regular Season - {n}", day, day, day, day + timedelta(hours=spread), state="FT")
    ahead = liga.round("Regular Season - 20", *[FAR] * 6)
    assert mine(db) == []
    liga.round("Regular Season - 4", *[AT - timedelta(days=30) + timedelta(hours=i) for i in range(4)], state="FT")  # two of four: no longer most of them
    assert mine(db) == ahead


def test_a_match_says_it_in_its_list_its_page_and_its_team_s(db: psycopg.Connection[Any], seed: Seed) -> None:
    liga, moment = League(db, 4), now()
    unsaid = liga.round("Apertura - 1", *[moment + timedelta(days=30)] * 4)
    said = liga.round("Apertura - 2", *[moment + timedelta(days=40, hours=i) for i in range(4)])
    no_hour = liga.round("Apertura - 0", moment + timedelta(days=1), state="TBD")
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    reader = TestClient(app, headers=SAME_SITE)
    listed = reader.get("/api/v1/matches", params={"team_id": liga.teams[0], "limit": 50}).json()["data"]
    assert {m["id"]: m["hour_unsaid"] for m in listed} == {**dict.fromkeys(unsaid + no_hour, True), **dict.fromkeys(said, False)}
    assert [reader.get(f"/api/v1/matches/{i}").json()["data"]["match"]["hour_unsaid"] for i in (unsaid[0], said[0], no_hour[0])] == [True, False, True]
    coming = reader.get(f"/api/v1/teams/{liga.teams[0]}").json()["data"]["upcoming"]
    assert coming and all(m["hour_unsaid"] is (m["id"] not in said) for m in coming)


def test_the_matches_of_these_days_ask_nothing(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    liga, moment = League(db, 5), now()
    liga.round("Apertura - 1", *[moment + timedelta(days=2)] * 4)
    asked: list[datetime] = []

    def read(_conn: object, at: datetime) -> list[int]:
        asked.append(at)
        return []

    monkeypatch.setattr(unsaid_hours, "read", read)
    flt = FixtureFilter(team_id=liga.teams[0])
    assert [m.hour_unsaid for m in matches.page(db, flt, limit=50, offset=0, order="asc").data or []] == [False] * 4 and asked == []
    liga.round("Apertura - 5", moment + timedelta(days=9))
    matches.page(db, flt, limit=50, offset=0, order="asc")
    assert len(asked) == 1


def test_the_calendar_and_the_picture_say_it_too(db: psycopg.Connection[Any], seed: Seed) -> None:
    liga, moment = League(db, 6), now()
    unsaid = liga.round("Apertura - 1", *[moment + timedelta(days=30)] * 4)[0]
    said = liga.round("Apertura - 2", *[moment + timedelta(days=40, hours=i) for i in range(4)])[0]
    events = {e.fixture_id: "\n".join(calendar_feed.vevent(e, at=moment, site="https://example.test")) for e in calendar_feed.events_for(db, liga.teams, at=moment)}
    assert "(hora por confirmar)" in events[unsaid] and "STATUS:TENTATIVE" in events[unsaid]
    assert "hora por confirmar" not in events[said] and "STATUS:CONFIRMED" in events[said]
    cards = [share_card.read(db, i, now=moment) for i in (unsaid, said)]
    assert cards[0] is not None and (cards[0].big, cards[0].small) == ("vs", "Hora por confirmar")
    assert cards[1] is not None and cards[1].small.endswith("m. en Colombia")
