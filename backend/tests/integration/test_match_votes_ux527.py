"""«¿Quién gana?» (UX-527) through the API and a real database.

* Before voting nothing of the others is told; after, the readers' count - their share from twenty -, PrediGol's forecast and the houses.
* A vote is changed until the match starts and never after; a match that is not going to be played as it was takes none.
* The duel: the finished matches both said something of, at ninety minutes; PrediGol's call is what it said before the match.
* In «Solo fútbol» the houses are not sent; the export tells the votes and anonymising the account deletes them.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.services import votes as svc
from fbi.api.switches import WELLBEING
from fbi.auth import service, throttle
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from fbi.customer import votes as store
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from tests.integration.conftest import Seed
from tests.integration.helpers import forget_memberships, forget_sign_in_failures, scalar
from tests.integration.signed_in import SAME_SITE

pytestmark = pytest.mark.integration

READER = "lectora.ux527@example.org"
OTHER = "otro.ux527@example.org"
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
AT = datetime(2026, 12, 28, 15, 0, tzinfo=UTC)
COMING, STARTED, POSTPONED, WON, DRAWN, EXTRA, SILENT, AWARDED = range(8)


def _match(conn: psycopg.Connection[Any], seed: Seed, n: int, kickoff: datetime, group: str, short: str, score: tuple[int, int] | None = None,
           extra: tuple[int, int] | None = None) -> int:
    fid = int(scalar(conn.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (7_727_000 + n, seed.season_id, seed.home_team_id, seed.away_team_id, kickoff, group, short))))
    if score:
        eh, ea = extra or (None, None)
        conn.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, et_goals_home, et_goals_away) "
                     "VALUES (%s, %s, %s, %s, %s, %s, %s)", (fid, *score, score[0] - (eh or 0), score[1] - (ea or 0), eh, ea))
    return fid


def _forecast(conn: psycopg.Connection[Any], seed: Seed, fid: int, known_at: datetime, home: str, draw: str, away: str) -> None:
    found = conn.execute("SELECT id FROM intel.calibrators WHERE version = 'ux527'").fetchone()
    calibrator = found[0] if found else scalar(conn.execute(
        "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) VALUES "
        "('1X2', 'dixon_coles', 'logit2', 'ux527', '{}'::jsonb, %s, %s, 500, 'h', '{}'::jsonb, '{}'::jsonb) RETURNING id", (AT, AT)))
    for selection, p in (("Home", home), ("Draw", draw), ("Away", away)):
        conn.execute("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
                     "data_cutoff_ts, p_model, p, calibration, calibrator_id, basis, input_hash, code_version) VALUES ('forecast-v1', %s, %s, 'RESULT', "
                     "'1X2', %s, 0, 'dixon_coles', %s, %s, %s, %s, 'CALIBRATED', %s, 'champion', %s, 'c')",
                     (known_at, fid, selection, seed.model_version_id, known_at, Decimal(p), Decimal(p), calibrator, f"ux527-{fid}-{known_at:%d%H}"))


@pytest.fixture(scope="module")
def world(migrated_database: str, seed: Seed) -> Iterator[list[int]]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    reset_cache()
    reset_session_settings()
    hour, day = timedelta(hours=1), timedelta(days=1)
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        forget_memberships(conn)
        conn.execute("DELETE FROM auth.users WHERE email = ANY(%s)", ([READER, OTHER],))
        ids = [_match(conn, seed, COMING, AT + 6 * hour, "scheduled", "NS"), _match(conn, seed, STARTED, AT - hour, "live", "2H"),
               _match(conn, seed, POSTPONED, AT + day, "postponed", "PST"), _match(conn, seed, WON, AT - day, "finished", "FT", (2, 1)),
               _match(conn, seed, DRAWN, AT - 2 * day, "finished", "FT", (0, 0)),
               # level at ninety, won in extra time: for the vote, a draw
               _match(conn, seed, EXTRA, AT - 3 * day, "finished", "AET", (3, 2), (1, 0)),
               _match(conn, seed, SILENT, AT - 4 * day, "finished", "FT", (0, 2)), _match(conn, seed, AWARDED, AT - 5 * day, "finished", "AWD", (3, 0))]
        _forecast(conn, seed, ids[COMING], AT - day, "0.40", "0.30", "0.30")
        _forecast(conn, seed, ids[COMING], AT - hour, "0.46", "0.28", "0.26")
        _forecast(conn, seed, ids[STARTED], AT - 3 * hour, "0.20", "0.30", "0.50")
        for n, split in ((WON, ("0.50", "0.30", "0.20")), (DRAWN, ("0.50", "0.30", "0.20")), (EXTRA, ("0.34", "0.34", "0.32")),
                         (AWARDED, ("0.60", "0.20", "0.20"))):
            kickoff = scalar(conn.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (ids[n],)))
            _forecast(conn, seed, ids[n], kickoff - 2 * hour, *split)
    for email in (READER, OTHER):
        service.create_user_unattended(email=email, display_name=email.split("@")[0], role="USER", password=PASSWORD, language="es",
                                       timezone="America/Bogota")
    yield ids
    with psycopg.connect(migrated_database, autocommit=True) as conn:  # the files after this one empty the accounts
        conn.execute("DELETE FROM customer.match_votes")
        conn.execute("DELETE FROM customer.wellbeing")
    mp.undo()
    reset_cache()
    reset_session_settings()


def prices(fixture_id: int) -> CurrentBook:
    at = AT - timedelta(hours=1)
    odds = {"Home": Decimal("2.10"), "Draw": Decimal("3.40"), "Away": Decimal("3.60")}
    rows = [CurrentQuote(bookmaker_id=n, bookmaker=f"Casa {n}", bet_id=bet, family="result", period=period, subject="match", kind="one_x_two",
                         has_line=False, market_key="1X2", provider_name="", selection=s, line=Decimal(0), odds=x if bet == 1 else Decimal(9), captured_at=at,
                         since=at) for bet, period in ((1, "FT"), (13, "1H")) for s, x in odds.items() for n in (1, 2, 3)]
    return CurrentBook(fixture_id=fixture_id, kickoff_at=AT + timedelta(hours=6), in_force=cast(Any, None), quotes=tuple(rows))


@pytest.fixture()
def fresh(world: list[int], migrated_database: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    throttle.reset_all()
    forget_sign_in_failures()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("DELETE FROM customer.match_votes")
        conn.execute("DELETE FROM customer.wellbeing")
    monkeypatch.setattr(svc, "book", lambda conn, fixture_id: prices(fixture_id))
    set_clock(FrozenClock(AT))
    yield
    set_clock(SystemClock())


def client(email: str = READER) -> TestClient:
    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


def read(c: TestClient, fid: int) -> dict[str, Any]:
    r = c.get(f"/api/v1/matches/{fid}/vote")
    assert r.status_code == 200, r.text
    return dict(r.json()["data"])


def vote(c: TestClient, fid: int, choice: str) -> dict[str, Any]:
    r = c.put(f"/api/v1/matches/{fid}/vote", json={"choice": choice})
    assert r.status_code == 200, r.text
    return dict(r.json()["data"])


def said(dsn: str, votes: dict[int, str], email: str = READER) -> None:
    """What the reader said of matches that have started since."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        for fid, choice in votes.items():
            conn.execute("INSERT INTO customer.match_votes (user_id, fixture_id, choice, created_at, updated_at) SELECT id, %s, %s, %s, %s FROM auth.users "
                         "WHERE email = %s", (fid, choice, AT - timedelta(days=9), AT - timedelta(days=9), email))


def test_nobody_copies_and_then_everybodys_view(world: list[int], fresh: None) -> None:
    c = client()
    before = read(c, world[COMING])
    assert (before["open"], before["mine"], before["views"], before["result"], before["predigol"]) == (True, None, None, None, None)
    assert before["duel"] == {"votes": 0, "compared": 0, "reader": 0, "predigol": 0, "needed": 10}
    after = vote(c, world[COMING], "home")
    assert after["mine"] == "home" and after["views"]["predigol"] == {"home": 0.46, "draw": 0.28, "away": 0.26}, "its newest forecast"
    assert after["views"]["readers"] == {"total": 1, "split": None, "needed": 20}, "one vote is no share"
    houses = after["views"]["houses"]
    assert houses["home"] > houses["draw"] > houses["away"] and abs(sum(houses.values()) - 1) < 0.001, "the result's prices, without the margin"
    assert read(client(OTHER), world[COMING])["views"] is None, "another reader has not voted: they are told nothing"


def test_a_vote_is_changed_until_the_match_starts(world: list[int], fresh: None, migrated_database: str) -> None:
    c = client()
    vote(c, world[COMING], "home")
    vote(client(OTHER), world[COMING], "away")
    changed = vote(c, world[COMING], "draw")
    assert changed["mine"] == "draw" and changed["views"]["readers"]["total"] == 2, "it is one vote, not two"
    with psycopg.connect(migrated_database) as conn:
        assert store.counts(conn, world[COMING]) == {"home": 0, "draw": 1, "away": 1}
    for n in (STARTED, POSTPONED, WON):
        r = c.put(f"/api/v1/matches/{world[n]}/vote", json={"choice": "home"})
        assert r.status_code == 409 and r.json()["error"]["code"] == "match_started", n
    set_clock(FrozenClock(AT + timedelta(hours=6)))
    assert c.put(f"/api/v1/matches/{world[COMING]}/vote", json={"choice": "home"}).status_code == 409, "at the kick-off it closes"
    assert read(c, world[COMING])["mine"] == "draw"
    assert c.put("/api/v1/matches/987654321/vote", json={"choice": "home"}).status_code == 404 and c.get("/api/v1/matches/987654321/vote").status_code == 404
    assert c.put(f"/api/v1/matches/{world[COMING]}/vote", json={"choice": "nobody"}).status_code == 422


def test_from_twenty_votes_the_readers_have_a_share(world: list[int], fresh: None, migrated_database: str) -> None:
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        for n in range(20):
            conn.execute("INSERT INTO auth.users (email, display_name, password_hash, role, status) SELECT %s, %s, password_hash, role, status "
                         "FROM auth.users WHERE email = %s", (f"votante{n}.ux527@example.org", f"votante {n}", READER))
            said(migrated_database, {world[STARTED]: "home" if n < 11 else "draw" if n < 15 else "away"}, f"votante{n}.ux527@example.org")
    seen = read(client(), world[STARTED])
    assert seen["open"] is False and seen["mine"] is None, "once it started, everybody sees it"
    assert seen["views"]["readers"] == {"total": 20, "split": {"home": 0.55, "draw": 0.2, "away": 0.25}, "needed": 20}
    assert seen["views"]["predigol"] == {"home": 0.2, "draw": 0.3, "away": 0.5} and seen["views"]["houses"] is None, "no price in play"
    assert seen["result"] is None and seen["predigol"] is None


def test_the_duel_counts_what_both_said_at_ninety_minutes(world: list[int], fresh: None, migrated_database: str) -> None:
    said(migrated_database, {world[COMING]: "home", world[WON]: "home", world[DRAWN]: "draw", world[EXTRA]: "draw", world[SILENT]: "away",
                             world[AWARDED]: "home"})
    c = client()
    won = read(c, world[WON])
    assert (won["mine"], won["result"], won["predigol"]) == ("home", "home", "home")
    # PrediGol said the home side in the three: right once. Without its forecast, or without a winner on the pitch, a match is not compared
    assert won["duel"] == {"votes": 6, "compared": 3, "reader": 3, "predigol": 1, "needed": 10}
    extra = read(c, world[EXTRA])
    assert extra["result"] == "draw" and extra["predigol"] == "home", "the first of two equal ones, as the page says"
    silent = read(c, world[SILENT])
    assert silent["result"] == "away" and silent["predigol"] is None and silent["views"]["predigol"] is None
    assert read(c, world[AWARDED])["result"] is None


def test_in_solo_futbol_the_houses_are_not_sent(world: list[int], fresh: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(WELLBEING, "1")
    c = client()
    assert vote(c, world[COMING], "home")["views"]["houses"] is not None
    assert c.put("/api/v1/me/wellbeing", json={"football_only": True}).status_code == 200
    seen = read(c, world[COMING])
    assert seen["views"]["houses"] is None and seen["views"]["predigol"] is not None and seen["mine"] == "home"


def test_the_export_tells_the_votes_and_anonymising_the_account_deletes_them(world: list[int], fresh: None, migrated_database: str) -> None:
    from fbi.customer import privacy

    vote(client(), world[COMING], "away")
    with psycopg.connect(migrated_database) as conn:
        user = int(scalar(conn.execute("SELECT id FROM auth.users WHERE email = %s", (READER,))))
        found = privacy.export(conn, user)["match_votes"]
        assert len(found) == 1 and found[0]["choice"] == "away" and {"home", "away", "kickoff_at"} <= set(found[0])
        store.forget(conn, user)
        assert store.total_of(conn, user) == 0
        conn.rollback()


def test_without_an_account_there_is_no_vote(world: list[int], fresh: None) -> None:
    assert TestClient(create_app(), headers=SAME_SITE).get(f"/api/v1/matches/{world[COMING]}/vote").status_code == 401
