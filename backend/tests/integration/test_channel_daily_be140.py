"""BE-140 on the real schema: which matches the channel's morning message reads, and that a day's message leaves once (``fbi.notify.channel_daily``
with the worker's job and its row in the ledger)."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any

import psycopg
import pytest
from apps.worker import scheduler

from fbi.core.logging import configure
from fbi.notify import channel_daily as cd
from fbi.notify.service import ChannelError

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
DAY = date(2033, 3, 9)


class World:
    """Two competitions that are followed, one that is not, and a match on every edge of the two days (Bogotá is five hours behind UTC)."""

    def __init__(self, db: psycopg.Connection[Any]) -> None:
        self.db, self.n = db, 990140000
        self.league = self.season("Primera A", "Colombia", 239_140, followed=True)
        self.nations = self.season("Copa America", "World", 9_140, followed=True)
        self.other = self.season("Not followed", "Fiji", 990_140, followed=False)

    def season(self, name: str, country: str, league: int, *, followed: bool) -> int:
        cid = scalar(self.db.execute(
            "INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked, tier) "
            "VALUES (%s, %s, %s, 'league', 'club', 'domestic_league', %s, 1) RETURNING id", (league, name, country, followed)))
        return int(scalar(self.db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2033) RETURNING id", (cid,))))

    def team(self, name: str, national: bool) -> int:
        self.n += 1
        return int(scalar(self.db.execute("INSERT INTO core.teams (provider_team_id, name, is_national) VALUES (%s, %s, %s) RETURNING id",
                                          (self.n, name, national))))

    def match(self, season: int, name: str, kickoff: datetime, status: str = "NS", group: str = "scheduled", *, national: bool = False,
              goals: tuple[int, int] | None = None, penalties: tuple[int | None, int | None] = (None, None)) -> int:
        self.n += 1
        fid = int(scalar(self.db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
            (self.n, season, self.team(name, national), self.team("Brazil" if national else f"{name} rival", national), kickoff, status, group))))
        if goals is not None:
            self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, %s, %s, %s, %s)",
                            (fid, *goals, *penalties))
        return fid


def at(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2033, 3, day, hour, minute, tzinfo=UTC)


def test_it_reads_the_two_days_of_colombia_of_what_is_followed(db: psycopg.Connection[Any], seed: Seed) -> None:
    w = World(db)
    w.match(w.league, "Too old", at(8, 4, 59), "FT", "finished", goals=(9, 9))
    first = w.match(w.league, "First of yesterday", at(8, 5), "FT", "finished", goals=(2, 0))
    last = w.match(w.league, "Last of yesterday", at(9, 4, 59), "PEN", "finished", goals=(1, 1), penalties=(3, 4))
    w.match(w.league, "Put off yesterday", at(8, 20), "PST", "postponed")
    w.match(w.league, "Without its result", at(8, 21), "FT", "finished")
    w.match(w.league, "Given by a court, never played", at(8, 22), "AWD", "finished", goals=(3, 0))
    dawn = w.match(w.nations, "Colombia", at(9, 5), "FT", "finished", national=True, goals=(3, 1))
    night = w.match(w.league, "Tonight", at(10, 1, 15))
    put_off = w.match(w.league, "Put off today", at(9, 20), "PST", "postponed")
    w.match(w.league, "Called off today", at(9, 20), "CANC", "cancelled")
    w.match(w.league, "Tomorrow", at(10, 5))
    w.match(w.other, "Nobody follows it", at(9, 20))
    day = cd.load(db, day=DAY)
    assert {m.id for m in day.yesterday} == {first, last} and {m.id for m in day.today} == {dawn, night, put_off}
    title, text = cd.compose(day)
    assert title == "PrediGol · miércoles 9 de marzo"
    for line in ("Copa América", "• Colombia 3-1 Brasil, final", "Primera A (Colombia)", f"• 8:15 p. m. · Tonight {cd.DASH} Tonight rival",
                 f"• Put off today {cd.DASH} Put off today rival, aplazado", "• First of yesterday 2-0 First of yesterday rival",
                 "• Last of yesterday 1-1 Last of yesterday rival (penales: 3-4)"):
        assert line in text.splitlines(), line


class Channel:
    def __init__(self) -> None:
        self.silent, self.taken = False, list[str]()

    def send(self, title: str, body: str) -> None:
        if self.silent:
            raise ChannelError("telegram unreachable (ConnectTimeout)", again=True)
        self.taken.append(title)

    def close(self) -> None:
        return None


@pytest.fixture
def ledger(migrated_database: str) -> Iterator[psycopg.Connection[Any]]:
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        yield conn
        conn.execute("DELETE FROM raw.ingestion_runs WHERE job_name = %s", (cd.JOB,))


def test_the_days_message_leaves_once_and_a_silent_channel_is_tried_again(ledger: psycopg.Connection[Any], migrated_database: str,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    configure("INFO")  # the worker's logging: an error-level line inside the pass is an error of its row
    channel = Channel()
    monkeypatch.setattr(scheduler, "_connect", lambda: psycopg.connect(migrated_database))
    monkeypatch.setattr(cd, "channel_from_env", lambda: channel)
    monkeypatch.setattr(cd, "due", lambda moment: True)
    channel.silent = True
    scheduler._channel_daily_now()
    channel.silent = False
    scheduler._channel_daily_now()
    scheduler._channel_daily_now()
    assert len(channel.taken) == 1
    rows = ledger.execute("SELECT status, rows_written, last_error, params->>'skipped' FROM raw.ingestion_runs WHERE job_name = %s ORDER BY id",
                          (cd.JOB,)).fetchall()
    assert [(r[0], r[1], r[3]) for r in rows] == [("failed", 0, None), ("completed", 1, None), ("completed", 0, "ya enviado hoy")]
    assert rows[0][2] == "ops.channel_daily.failed: telegram unreachable (ConnectTimeout)"
