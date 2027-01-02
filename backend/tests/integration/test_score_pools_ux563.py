"""«La polla» (UX-563) through the API and a real database.

* A group: made by a reader, entered by its link - which says nobody's name -, named again, somebody put out and let back, left, closed.
* A score: one for each match and reader, good for all their groups, until the match starts; the others are told it only then.
* The table: three points for the exact score and one for the outcome, at ninety minutes; the exact ones go before; whoever is level shares the place.
* PrediGol: its own group, opened when a tournament is known; its own score, the likeliest of its last forecast before the match, written once.
* The end of a group, where each one ended, the copy of a reader's data and an account that goes.
"""

from __future__ import annotations

import itertools
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.routers import pools as router
from fbi.api.services import pool_keeper
from fbi.auth import service, throttle
from fbi.auth.settings import reset as reset_session_settings
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from fbi.customer import pools as store
from fbi.statmath.score_game import Score, Tally, total, worth
from tests.integration.conftest import Seed
from tests.integration.helpers import forget_memberships, forget_sign_in_failures, scalar
from tests.integration.signed_in import SAME_SITE

pytestmark = pytest.mark.integration

LAURA, CAMILO, JULI = ("laura.ux563@example.org", "camilo.ux563@example.org", "juli.ux563@example.org")
NAMES = {LAURA: "Laura M.", CAMILO: "Camilo R.", JULI: "Juli"}
PASSWORD = "Quiet-harbour-2026-long"  # gitleaks:allow - the password of the test accounts this module creates
AT = datetime(2027, 2, 5, 20, 0, tzinfo=UTC)
"""A Friday, 3:00 p. m. in Bogotá."""
HOUR, DAY = timedelta(hours=1), timedelta(days=1)
FOUR, FIVE = "Regular Season - 4", "Regular Season - 5"


NUMBERS: Iterator[int] = itertools.count(7_763_000)


class World:
    def __init__(self, dsn: str, seed: Seed) -> None:
        self.dsn, self.seed, self.season = dsn, seed, seed.season_id

    def run(self, sql: str, params: Any = None) -> Any:
        with psycopg.connect(self.dsn, autocommit=True) as conn:
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else None

    def match(self, kickoff: datetime, label: str = FOUR, *, group: str = "scheduled", short: str = "NS", score: tuple[int, int] | None = None,
              season: int | None = None) -> int:
        fid = int(self.run("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short, round) "
                           "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                           (next(NUMBERS), season or self.season, self.seed.home_team_id, self.seed.away_team_id, kickoff, group, short, label))[0][0])
        if score is not None:
            self.ends(fid, score, short=short)
        return fid

    def ends(self, fid: int, score: tuple[int, int], *, extra: tuple[int, int] | None = None, short: str = "FT") -> None:
        eh, ea = extra or (None, None)
        self.run("UPDATE core.fixtures SET status_group = 'finished', status_short = %s WHERE id = %s", ("AET" if extra else short, fid))
        self.run("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away, et_goals_home, et_goals_away) "
                 "VALUES (%s, %s, %s, %s, %s, %s, %s)", (fid, score[0] + (eh or 0), score[1] + (ea or 0), *score, eh, ea))

    def starts(self, fid: int) -> None:
        self.run("UPDATE core.fixtures SET status_group = 'live', status_short = '1H' WHERE id = %s", (fid,))

    def calls(self, fid: int, home: int, away: int) -> None:
        """PrediGol's score, as the keeper would have written it."""
        self.run("INSERT INTO customer.pool_calls (fixture_id, home, away, known_at) VALUES (%s, %s, %s, %s)", (fid, home, away, AT))

    def forecast(self, fid: int, known_at: datetime, figures: dict[tuple[str, str, str], str], calibration: str = "CALIBRATED") -> None:
        held = self.run("SELECT id FROM intel.calibrators WHERE version = 'ux563'")
        calibrator = held[0][0] if held else self.run(
            "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) VALUES "
            "('1X2', 'dixon_coles', 'logit2', 'ux563', '{}'::jsonb, %s, %s, 500, 'h', '{}'::jsonb, '{}'::jsonb) RETURNING id", (AT - 30 * DAY, AT - 30 * DAY))[0][0]
        for (market, selection, line), p in figures.items():
            self.run("INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
                     "data_cutoff_ts, p_model, p, calibration, calibrator_id, basis, input_hash, code_version) VALUES ('forecast-v1', %s, %s, %s, "
                     "%s, %s, %s, 'dixon_coles', %s, %s, %s, %s, %s, %s, %s, %s, 'c')",
                     (known_at, fid, "RESULT" if market == "1X2" else "GOALS", market, selection, Decimal(line), self.seed.model_version_id, known_at, Decimal(p), Decimal(p),
                      calibration, calibrator if calibration == "CALIBRATED" else None, "champion" if calibration == "CALIBRATED" else "needs_price", f"ux563-{fid}-{known_at:%d%H%M}"))

    def account(self, email: str) -> int:
        return int(self.run("SELECT id FROM auth.users WHERE email = %s", (email,))[0][0])


FIGURES = {("1X2", "Home", "0"): "0.52", ("1X2", "Draw", "0"): "0.26", ("1X2", "Away", "0"): "0.22", ("OU", "Over", "2.5"): "0.48", ("OU", "Under", "2.5"): "0.52",
           ("BTTS", "Yes", "0"): "0.50", ("BTTS", "No", "0"): "0.50"}
"""The seven figures the page of a match states."""


@pytest.fixture(scope="module")
def accounts(migrated_database: str, seed: Seed) -> Iterator[str]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    mp.setenv("FBI_AUTH_MFA_ROLES", "")
    reset_cache()
    reset_session_settings()
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        forget_memberships(conn)
        conn.execute("DELETE FROM auth.users WHERE email = ANY(%s)", (list(NAMES),))
    for email, name in NAMES.items():
        service.create_user_unattended(email=email, display_name=name, role="USER", password=PASSWORD, language="es", timezone="America/Bogota")
    yield migrated_database
    with psycopg.connect(migrated_database, autocommit=True) as conn:  # the files after this one empty the accounts
        _empty(conn)
    mp.undo()
    reset_cache()
    reset_session_settings()


def _empty(conn: psycopg.Connection[Any]) -> None:
    conn.execute("DELETE FROM customer.pools")
    conn.execute("DELETE FROM customer.score_guesses")
    conn.execute("DELETE FROM customer.pool_calls")
    # the ones with a forecast stay: a forecast is never deleted
    conn.execute("UPDATE core.fixtures SET status_group = 'cancelled', status_short = 'CANC' WHERE provider_fixture_id BETWEEN 7763000 AND 7763999")
    conn.execute("DELETE FROM core.fixtures f WHERE f.provider_fixture_id BETWEEN 7763000 AND 7763999 "
                 "AND NOT EXISTS (SELECT 1 FROM models.match_forecasts m WHERE m.fixture_id = f.id)")


@pytest.fixture()
def world(accounts: str, seed: Seed) -> Iterator[World]:
    throttle.reset_all()
    forget_sign_in_failures()
    router.ASKED.clear("testclient")
    with psycopg.connect(accounts, autocommit=True) as conn:
        _empty(conn)
        conn.execute("UPDATE auth.users SET display_name = v.name FROM (VALUES (%s, %s), (%s, %s), (%s, %s)) AS v(email, name) WHERE auth.users.email = v.email",
                     tuple(itertools.chain.from_iterable(NAMES.items())))
        conn.execute("UPDATE core.competitions SET is_tracked = true WHERE id = %s", (seed.competition_id,))
    set_clock(FrozenClock(AT))
    yield World(accounts, seed)
    set_clock(SystemClock())


def client(email: str = LAURA) -> TestClient:
    c = TestClient(create_app(), headers=SAME_SITE)
    r = c.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return c


def read(c: TestClient, path: str) -> Any:
    r = c.get(f"/api/v1/pools{path}")
    assert r.status_code == 200, r.text
    return r.json()["data"]


def refused(r: Any) -> tuple[int, str]:
    return r.status_code, r.json()["error"]["code"]


def make(c: TestClient, w: World, name: str = "La polla de la oficina", **more: Any) -> int:
    r = c.post("/api/v1/pools", json={"name": name, "competition_id": w.seed.competition_id, "only_round": False, **more})
    assert r.status_code == 201, r.text
    return int(r.json()["data"]["id"])


def enter(c: TestClient, code: str) -> int:
    r = c.post(f"/api/v1/pools/invites/{code}")
    assert r.status_code == 200, r.text
    return int(r.json()["data"]["id"])


def say(c: TestClient, fid: int, home: int, away: int) -> Any:
    return c.put(f"/api/v1/pools/scores/{fid}", json={"home": home, "away": away})


def test_a_group_is_made_and_entered_by_its_link(world: World) -> None:
    first, second = world.match(AT + 4 * HOUR), world.match(AT + DAY)
    world.match(AT + 7 * DAY + HOUR, FIVE)
    laura = client()
    empty = read(laura, "")
    assert (empty["pools"], empty["missing"], empty["official"], empty["seen_as"], empty["must_name"]) == ([], None, None, "Laura M.", False)
    (option,) = read(laura, "/options")["options"]
    assert (option["competition"]["id"], option["round"], option["tournament"], option["followed"]) == (world.seed.competition_id, FOUR, None, True)
    pool = make(laura, world, "  La polla   de la oficina ")
    sheet = read(laura, f"/{pool}")
    assert sheet["pool"]["name"] == "La polla de la oficina" and sheet["pool"]["mine"] and sheet["pool"]["players"] == 2, "Laura and PrediGol"
    assert [(r["round"], r["matches"], r["missing"]) for r in sheet["rounds"]] == [(FOUR, 2, 2), (FIVE, 1, 1)] and sheet["round"] == FOUR
    assert [(m["fixture_id"], m["state"], m["said"], m["score"], m["points"]) for m in sheet["matches"]] == [(first, "ahead", None, None, None), (second, "ahead", None, None, None)]
    code = sheet["code"]
    said = TestClient(create_app()).get(f"/api/v1/pools/invites/{code}")
    assert said.status_code == 200 and said.json()["data"]["people"] == 1 and "Laura" not in said.text, "a link says nobody's name"
    assert {t["id"] for t in said.json()["data"]["teams"]} == {world.seed.home_team_id, world.seed.away_team_id}
    camilo = client(CAMILO)
    assert camilo.get(f"/api/v1/pools/{pool}").status_code == 404, "nobody reads a group they are not in"
    assert enter(camilo, code) == pool == enter(camilo, code), "twice is once"
    listed = read(camilo, "")
    assert [(p["id"], p["people"], p["place"], p["missing"]) for p in listed["pools"]] == [(pool, 2, None, 2)], "the next seven days"
    assert listed["missing"] == {"count": 2, "first_at": "2027-02-06T00:00:00Z", "pool_id": pool, "round": FOUR}
    assert TestClient(create_app()).get("/api/v1/pools/invites/aaaaaaaaaaaa").status_code == 404
    assert client(JULI).post("/api/v1/pools/invites/aaaaaaaaaaaa").status_code == 404


def test_one_score_for_every_group_until_the_match_starts(world: World) -> None:
    fid, other = world.match(AT + 4 * HOUR), world.match(AT + DAY)
    laura = client()
    assert refused(say(laura, fid, 2, 1)) == (409, "not_in_a_pool")
    office, cousins = make(laura, world), make(laura, world, "Los primos", only_round=True)
    assert say(laura, fid, 1, 1).status_code == 200 and say(laura, fid, 2, 1).json()["data"] == {"fixture_id": fid, "said": {"home": 2, "away": 1}}
    for pool in (office, cousins):
        assert read(laura, f"/{pool}")["matches"][0]["said"] == {"home": 2, "away": 1}, pool
    assert read(laura, f"/{cousins}")["pool"]["round"] == FOUR
    assert say(laura, fid, 21, 0).status_code == 422 and refused(say(laura, 987654321, 1, 0)) == (404, "not_found")
    assert refused(laura.get(f"/api/v1/pools/{office}/matches/{fid}")) == (409, "match_not_started"), "nobody sees another's before"
    set_clock(FrozenClock(AT + 4 * HOUR))
    assert refused(say(laura, fid, 0, 0)) == (409, "match_started"), "at its time it closes, whatever the data says yet"
    assert [m["state"] for m in read(laura, f"/{office}")["matches"]] == ["closed", "ahead"]
    world.run("UPDATE core.fixtures SET status_group = 'postponed', status_short = 'PST' WHERE id = %s", (other,))
    assert refused(say(laura, other, 1, 0)) == (409, "match_started"), "put off: it waits for its new day"
    world.run("UPDATE core.fixtures SET status_group = 'scheduled', status_short = 'NS', kickoff_at = %s WHERE id = %s", (AT + 20 * DAY, other))
    assert say(laura, other, 1, 0).status_code == 200, "with a new day it takes scores again"


def _played(w: World) -> tuple[int, list[int], dict[str, TestClient]]:
    """Two rounds that ended, of three readers and PrediGol: Laura, Camilo and Juli in Laura's group."""
    fids = [w.match(AT + HOUR), w.match(AT + 2 * HOUR), w.match(AT + 8 * DAY, FIVE)]
    who = {e: client(e) for e in NAMES}
    pool = make(who[LAURA], w)
    code = read(who[LAURA], f"/{pool}")["code"]
    for e in (CAMILO, JULI):
        enter(who[e], code)
    #                        first (2-1)  second (0-0)  third (1-3)
    for e, said in ((LAURA, [(2, 1), (1, 0), (0, 2)]), (CAMILO, [(1, 0), (0, 0), (2, 2)]), (JULI, [(3, 1), (1, 1), (1, 3)])):
        for fid, s in zip(fids, said, strict=True):
            assert say(who[e], fid, *s).status_code == 200
    for fid, s, call in zip(fids, ((2, 1), (0, 0), (1, 3)), ((1, 1), (1, 1), (1, 2)), strict=True):
        w.ends(fid, s)
        w.calls(fid, *call)
    set_clock(FrozenClock(AT + 9 * DAY))
    return pool, fids, who


def test_the_table_and_what_each_one_said(world: World) -> None:
    pool, fids, who = _played(world)
    table = read(who[LAURA], f"/{pool}/table")
    # Laura 3 + 0 + 1, Camilo 1 + 3 + 0, Juli 1 + 1 + 3, PrediGol 0 + 1 + 1; after the first round, Laura and Camilo 3 and 4, Juli 2, PrediGol 1
    assert [(r["place"], r["name"], r["points"], r["exact"], r["move"], r["me"], r["predigol"]) for r in table["rows"]] == [
        (1, "Juli", 5, 1, "up", False, False), (2, "Camilo R.", 4, 1, "down", False, False), (2, "Laura M.", 4, 1, "same", True, False), (4, "", 2, 0, "same", False, True)]
    assert (table["rounds"], table["players"], table["me"]) == (2, 4, None)
    assert table["last"] == {"round": FIVE, "round_name": None, "points": 1, "exact": 0, "place": 2}
    assert [p["place"] for p in read(who[JULI], "")["pools"]] == [1]
    game = read(who[CAMILO], f"/{pool}/matches/{fids[0]}")
    assert game["match"]["score"] == {"home": 2, "away": 1} and game["match"]["points"] == 1
    assert [(r["name"], r["said"], r["points"], r["me"]) for r in game["rows"]] == [
        ("Laura M.", {"home": 2, "away": 1}, 3, False), ("Camilo R.", {"home": 1, "away": 0}, 1, True), ("Juli", {"home": 3, "away": 1}, 1, False),
        ("", {"home": 1, "away": 1}, 0, False)] and game["split"] == {"home": 3, "draw": 1, "away": 0}
    assert read(who[LAURA], f"/{pool}?round={FOUR}")["matches"][0]["points"] == 3 and who[LAURA].get(f"/api/v1/pools/{pool}/matches/987654321").status_code == 404


def test_only_what_is_decided_on_the_pitch_at_ninety_minutes_counts(world: World) -> None:
    extra, awarded, before = world.match(AT + HOUR), world.match(AT + 2 * HOUR), world.match(AT - HOUR)
    laura = client()
    pool = make(laura, world)
    assert refused(say(laura, before, 1, 0)) == (409, "match_started") and {m["fixture_id"] for m in read(laura, f"/{pool}")["matches"]} == {extra, awarded}
    assert say(laura, extra, 1, 1).status_code == 200 and say(laura, awarded, 3, 0).status_code == 200
    world.ends(extra, (1, 1), extra=(1, 0))
    world.ends(awarded, (3, 0), short="AWD")
    world.run("UPDATE core.fixtures SET status_group = 'cancelled' WHERE id = %s", (awarded,))
    set_clock(FrozenClock(AT + DAY))
    assert [(m["state"], m["points"]) for m in read(laura, f"/{pool}")["matches"]] == [("finished", 3), ("void", None)], "a draw at ninety, won in extra time"
    me = next(r for r in read(laura, f"/{pool}/table")["rows"] if r["me"])
    assert (me["points"], me["exact"]) == (3, 1)


def test_the_sums_of_the_database_are_the_rule_of_the_code(world: World) -> None:
    """Every score of up to three goals against every other: ``TALLY_SQL`` and ``score_game.worth`` say the same."""
    scores = [(home, away) for home in range(4) for away in range(4)]
    laura = client()
    world.match(AT + HOUR)
    pool = make(laura, world)
    user, want = world.account(LAURA), []
    for said in scores:
        for final in scores[:: 3]:
            fid = world.match(AT + 2 * HOUR, group="finished", short="FT", score=final)
            world.run("INSERT INTO customer.score_guesses (user_id, fixture_id, home, away) VALUES (%s, %s, %s, %s)", (user, fid, *said))
            want.append(worth(Score(*said), Score(*final)))
    with psycopg.connect(world.dsn) as conn:
        (member,) = store.members(conn, pool)
        assert store.tallies(conn, pool) == {member: {FOUR: total(want)}} and total(want) != Tally()


def test_who_made_it_looks_after_it(world: World) -> None:
    world.match(AT + HOUR)
    laura, camilo, juli = (client(e) for e in NAMES)
    pool = make(laura, world)
    code = read(laura, f"/{pool}")["code"]
    enter(camilo, code)
    enter(juli, code)
    people = read(camilo, f"/{pool}/people")["people"]
    assert [(p["name"], p["owner"], p["me"], p["out"]) for p in people] == [("Laura M.", True, False, False), ("Camilo R.", False, True, False), ("Juli", False, False, False)]
    his = people[1]["member"]
    assert refused(camilo.patch(f"/api/v1/pools/{pool}", json={"name": "La mía"})) == (404, "not_found"), "not theirs"
    assert laura.patch(f"/api/v1/pools/{pool}", json={"name": "Oficina 2027"}).status_code == 204 and read(juli, f"/{pool}")["pool"]["name"] == "Oficina 2027"
    assert refused(laura.patch(f"/api/v1/pools/{pool}", json={"name": "Entra a bit.ly/xyz"})) == (422, "name_goes_elsewhere")
    assert refused(laura.patch(f"/api/v1/pools/{pool}", json={"name": "La polla de Pred1Gol"})) == (422, "name_of_the_house"), "PrediGol's own is another (UX-569)"
    assert laura.patch(f"/api/v1/pools/{pool}/people/{his}", json={"out": True}).status_code == 204
    assert camilo.get(f"/api/v1/pools/{pool}").status_code == 404 and refused(camilo.post(f"/api/v1/pools/invites/{code}")) == (403, "put_out")
    assert [p["name"] for p in read(juli, f"/{pool}/people")["people"]] == ["Laura M.", "Juli"], "only who made it is told who was put out"
    assert [(p["name"], p["out"]) for p in read(laura, f"/{pool}/people")["people"]][-1] == ("Camilo R.", True)
    assert laura.patch(f"/api/v1/pools/{pool}/people/{his}", json={"out": False}).status_code == 204 and read(camilo, f"/{pool}")["pool"]["people"] == 3
    mine = read(laura, f"/{pool}/people")["people"][0]["member"]
    assert refused(laura.patch(f"/api/v1/pools/{pool}/people/{mine}", json={"out": True})) == (409, "not_oneself")
    assert refused(laura.delete(f"/api/v1/pools/{pool}/people/me")) == (409, "owner_closes") and juli.delete(f"/api/v1/pools/{pool}/people/me").status_code == 204
    assert enter(juli, code) == pool, "who left comes back by the link"
    assert laura.post(f"/api/v1/pools/{pool}/close").status_code == 204
    assert read(camilo, "")["pools"][0]["state"] == "closed" and read(camilo, "")["missing"] is None
    assert laura.delete(f"/api/v1/pools/{pool}/people/me").status_code == 204, "once it is over she may go"
    assert world.run("SELECT owner_id FROM customer.pools WHERE id = %s", (pool,)) == [(world.account(CAMILO),)], "whoever has been in it the longest keeps it"
    newcomer = client(JULI)
    assert newcomer.delete(f"/api/v1/pools/{pool}/people/me").status_code == 204 and refused(newcomer.post(f"/api/v1/pools/invites/{code}")) == (409, "pool_over")


def test_a_link_that_got_away_is_changed(world: World) -> None:
    """UX-569, asked by Security: before, a link that got away left putting people out one by one."""
    world.match(AT + HOUR)
    laura, camilo, juli = (client(e) for e in NAMES)
    pool = make(laura, world)
    before = read(laura, f"/{pool}")["code"]
    enter(camilo, before)
    assert refused(camilo.post(f"/api/v1/pools/{pool}/link")) == (404, "not_found"), "only whoever made it"
    assert laura.post(f"/api/v1/pools/{pool}/link").status_code == 204
    after = read(laura, f"/{pool}/people")["code"]
    assert after != before and read(camilo, f"/{pool}")["pool"]["people"] == 2, "who is in it stays"
    assert refused(juli.post(f"/api/v1/pools/invites/{before}")) == (404, "not_found")
    assert TestClient(create_app()).get(f"/api/v1/pools/invites/{before}").status_code == 404
    assert enter(juli, after) == pool
    assert laura.post(f"/api/v1/pools/{pool}/close").status_code == 204
    assert refused(laura.post(f"/api/v1/pools/{pool}/link")) == (409, "pool_over")


def test_the_limits_and_the_name_others_see(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    world.match(AT + HOUR)
    laura, camilo, juli = (client(e) for e in NAMES)
    pool = make(laura, world)
    code = read(laura, f"/{pool}")["code"]
    monkeypatch.setattr(store, "MOST_PEOPLE", 2)
    monkeypatch.setattr(store, "MOST_MADE", 1)
    enter(camilo, code)
    assert refused(juli.post(f"/api/v1/pools/invites/{code}")) == (409, "pool_full")
    body = {"name": "Otra", "competition_id": world.seed.competition_id, "only_round": False}
    assert refused(laura.post("/api/v1/pools", json=body)) == (409, "too_many_made")
    assert refused(camilo.post("/api/v1/pools", json={**body, "competition_id": 987654321})) == (409, "nothing_to_play")
    assert refused(camilo.post("/api/v1/pools", json={**body, "name": " a "})) == (422, "invalid_name")
    assert refused(camilo.post("/api/v1/pools", json={**body, "name": "La polla de PrediGol"})) == (422, "name_of_the_house"), "the open one is PrediGol's"
    world.run("UPDATE auth.users SET display_name = %s WHERE email = %s", ("juli.ux563-2", JULI))
    unnamed = client(JULI)
    assert read(unnamed, "")["must_name"] is True, "what goes before the @ of her address"
    assert refused(unnamed.post("/api/v1/pools", json=body)) == (409, "name_needed") == refused(unnamed.post(f"/api/v1/pools/invites/{code}"))
    world.run("UPDATE auth.users SET display_name = %s WHERE email = %s", ("Soporte PrediGol", JULI))
    passing = client(JULI)
    assert read(passing, "")["must_name"] is True and refused(passing.post(f"/api/v1/pools/invites/{code}")) == (409, "name_needed"), "nor one nobody may take (SEG-044)"
    world.run("UPDATE auth.users SET display_name = %s WHERE email = %s", ("juli.ux563-2", JULI))
    anybody = TestClient(create_app())
    assert [anybody.get(f"/api/v1/pools/invites/{code}").status_code for _ in range(61)][-2:] == [200, 429], "sixty links in five minutes"


def test_predigols_own_group_and_its_own_scores(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pool_keeper, "A_ROUND", 3)
    league = int(world.run("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) VALUES "
                           "(239, 'Primera A', 'Colombia', 'league', 'club', 'domestic_league', true) ON CONFLICT (provider_league_id) DO UPDATE SET is_tracked = true RETURNING id")[0][0])
    season = int(world.run("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2027, true) ON CONFLICT (competition_id, season) "
                           "DO UPDATE SET is_current = true RETURNING id", (league,))[0][0])
    fids = [world.match(AT + n * DAY, f"Apertura - {n}", season=season) for n in (1, 2, 3)]
    world.match(AT + 150 * DAY, "Clausura - 1", season=season)
    with psycopg.connect(world.dsn) as conn:
        assert pool_keeper.ready(conn) == {"opened": 1, "calls": 0, "ended": 0, "rounds": 0}, "the Apertura, with its first matches; of the Clausura there is one so far"
        assert pool_keeper.ready(conn)["opened"] == 0, "once"
        started = [world.match(AT + n * DAY, "Clausura - 2", season=season) for n in (151, 152)]
        world.run("UPDATE core.fixtures SET status_group = 'finished' WHERE id = %s", (started[0],))
        assert pool_keeper.ready(conn)["opened"] == 0, "of one that is being played it takes many more ahead: nobody enters at its end"
        world.run("UPDATE core.fixtures SET status_group = 'cancelled' WHERE id = ANY(%s)", (started,))
    laura = client()
    offer = read(laura, "")["official"]
    assert (offer["name"], offer["tournament"], offer["official"], offer["people"], offer["mine"]) == ("La polla de PrediGol", "Apertura", True, 0, False)
    pool = enter(laura, offer["code"])
    assert read(laura, "")["official"] is None and [m["fixture_id"] for m in read(laura, f"/{pool}?round=Apertura - 1")["matches"]] == fids[:1]
    assert len(read(laura, f"/{pool}")["rounds"]) == 3, "the Clausura is another"
    people = read(laura, f"/{pool}/people")
    assert (people["people"], people["most"]) == ([], None), "nobody reads the list of the readers"
    # its score: the likeliest by the last forecast before the match, and none without the seven figures or with one that is not calibrated
    kickoff = AT + DAY
    world.forecast(fids[0], kickoff - 5 * HOUR, FIGURES)
    world.forecast(fids[0], kickoff + HOUR, {**FIGURES, ("1X2", "Home", "0"): "0.05", ("1X2", "Away", "0"): "0.69"})
    world.forecast(fids[1], AT + 2 * DAY - 5 * HOUR, FIGURES, calibration="UNCALIBRATED")
    set_clock(FrozenClock(AT + 2 * DAY + HOUR))
    for fid in fids[:2]:
        world.starts(fid)
    assert say(laura, fids[2], 1, 0).status_code == 200
    game = read(laura, f"/{pool}/matches/{fids[0]}")
    assert next(r["said"] for r in game["rows"] if r["predigol"]) == {"home": 1, "away": 0}, "the likeliest score of its figures"
    with psycopg.connect(world.dsn) as conn:
        assert pool_keeper.ready(conn)["calls"] == 1, "the first was written when somebody asked"
        held = store.calls(conn, fids)
        assert set(held) == set(fids[:2]) and held[fids[0]].score is not None and held[fids[1]].score is None
        found = pool_keeper.likeliest(conn, fids[0], at=kickoff)
        assert found is not None and found == (held[fids[0]].score, kickoff - 5 * HOUR), "what it knew before the match, not after"


def test_a_round_ends_and_where_each_one_who_played_it_stands_is_written(world: World) -> None:
    pool, fids, _who = _played(world)
    world.run("DELETE FROM customer.score_guesses WHERE user_id = %s AND fixture_id = %s", (world.account(CAMILO), fids[2]))
    with psycopg.connect(world.dsn) as conn:
        assert pool_keeper.ready(conn)["rounds"] == 1 and pool_keeper.ready(conn)["rounds"] == 0, "once"
    assert world.run("SELECT last_round, ended_at FROM customer.pools WHERE id = %s", (pool,)) == [(FIVE, None)]
    held = dict(world.run("SELECT user_id, last_place FROM customer.pool_members WHERE pool_id = %s", (pool,)))
    assert held == {world.account(JULI): 1, world.account(LAURA): 2, world.account(CAMILO): None}, "of the round he said nothing of, nothing is told to him"
    assert [p["place"] for p in read(client(CAMILO), "")["pools"]] == [2], "his place of today is the table's, as before"


def test_a_group_ends_with_its_last_match(world: World) -> None:
    pool, fids, who = _played(world)
    # the last day the data gives a season is the one of the last match known so far: it says nothing
    world.run("UPDATE core.competition_seasons SET end_date = %s WHERE id = %s", ((AT + 8 * DAY).date(), world.season))
    try:
        with psycopg.connect(world.dsn) as conn:
            assert pool_keeper.ready(conn)["ended"] == 0, "nothing says that the league is over"
            world.run("UPDATE core.fixtures SET round = 'Final' WHERE id = %s", (fids[2],))
            assert pool_keeper.ready(conn)["ended"] == 1 and pool_keeper.ready(conn)["ended"] == 0
    finally:
        world.run("UPDATE core.competition_seasons SET end_date = NULL WHERE id = %s", (world.season,))
    assert [(p["state"], p["place"]) for e in (JULI, CAMILO, LAURA) for p in read(who[e], "")["pools"]] == [("ended", 1), ("ended", 2), ("ended", 2)]
    code = read(who[LAURA], f"/{pool}")["code"]
    assert TestClient(create_app()).get(f"/api/v1/pools/invites/{code}").json()["data"]["state"] == "ended"


def test_the_copy_of_their_data_and_an_account_that_goes(world: World) -> None:
    from fbi.customer import privacy

    pool, fids, _who = _played(world)
    laura = world.account(LAURA)
    with psycopg.connect(world.dsn) as conn:
        found = privacy.export(conn, laura)["score_pools"]
        assert [(g["name"], g["made_by_you"]) for g in found["groups"]] == [("La polla de la oficina", True)]
        assert [(s["home_goals"], s["away_goals"]) for s in found["scores"]] == [(2, 1), (1, 0), (0, 2)] and "Camilo" not in str(found)
        store.forget(conn, laura)
        assert store.said_by(conn, laura, fids) == {} and store.mine(conn, laura) == []
        assert scalar(conn.execute("SELECT owner_id FROM customer.pools WHERE id = %s", (pool,))) == world.account(CAMILO), "it passes to who has been in it the longest"
        for e in (CAMILO, JULI):
            store.forget(conn, world.account(e))
        assert conn.execute("SELECT count(*) FROM customer.pools").fetchone() == (0,), "and goes with the last one"
        conn.rollback()
