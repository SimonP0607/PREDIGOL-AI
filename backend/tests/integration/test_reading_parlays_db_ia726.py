"""IA-726 on a real database: a look at a match keeps what it can put in a parlay; once, in the morning, the parlays of the day are given and frozen; they are settled as their matches end; and
the owner's preview has them, a reader none."""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from scripts import ia_parlay_ideas as tool

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.services import product, records
from fbi.core.calendar import day_start
from fbi.market.closing_reference import Close
from fbi.ops import owner_stakes
from fbi.picks.ideas import job as picks
from fbi.picks.ideas import settle as of_the_picks
from fbi.picks.parlays import forward, job, pool, rules, settle, store
from fbi.picks.parlays.pool import Idea, Match, Offer
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture)
from tests.integration.test_pick_ideas_db_ia635 import Match as Played
from tests.integration.test_pick_ideas_db_ia635 import match  # noqa: F401  (the fixture: a match read whole)
from tests.integration.test_user_narrative import _teams

pytestmark = pytest.mark.integration

D = Decimal
DAY = date(2026, 10, 5)
MORNING = day_start(DAY) + timedelta(hours=6, minutes=10)
REASONS = ({"es": "Kairat lleva 8 partidos sin perder.", "en": "Kairat are 8 matches unbeaten.", "ref": "P:form.home"}, {"es": "Gana en casa.", "en": "They win at home.", "ref": "P:standings.home"})


def rows(db: psycopg.Connection[Any], table: str, order: str = "id") -> list[dict[str, Any]]:
    with db.cursor(row_factory=dict_row) as cur:
        cur.execute(f"SELECT * FROM intel.{table} ORDER BY {order}")
        return cur.fetchall()


# ── what a look keeps ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_look_keeps_what_its_match_can_put_in_a_parlay_and_the_picks_are_the_same(match: Played, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(rules.SWITCH, "shadow")
    report = match.run(AT)
    assert (report.offered, report.given, report.failed, report.errors) == (1, 2, 0, []) and report.as_log()["offered"] == 1
    (kept,) = rows(match.db, "parlay_pool", "fixture_id")
    m = pool.of_json(match.fid, kept["kickoff_at"], kept["at"], kept["content"])
    assert {o.ref: (o.idea, o.page, o.paid) for o in m.said()} == {
        ("1X2", "Home", D(0)): ("superior:home", 0.5, {1: D("2.05"), 2: D("2.00"), 3: D("1.95")}), ("OU", "Over", D("2.5")): ("abierto", 0.62, {1: D("1.66"), 2: D("1.62"), 3: D("1.60")})}
    picks_ = {(p["market_key"], p["selection"]): float(p["p_page"]) for p in match.rows("idea_picks")}
    assert {(o.market, o.selection): o.page for o in m.said()} == picks_, "one number: the page's, the pick's and the parlay's"
    assert all(i.reasons and not i.waits_for for i in m.ideas.values()) and m.account == (0.5, 0.26, 0.24, 0.62)
    assert not {("1X2", "Away"), ("1X2", "Draw"), ("OU", "Under")} & {(o.market, o.selection) for o in m.offers}, "what its reading speaks against is not there"


def test_with_the_switch_off_nothing_is_kept_and_nothing_else_is_read(match: Played, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.delenv(rules.SWITCH, raising=False)
    report = match.run(AT)
    assert report.offered == 0 and "offered" not in report.as_log() and rows(match.db, "parlay_pool", "fixture_id") == []


def test_what_fails_of_a_parlay_takes_nothing_of_the_picks(match: Played, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(rules.SWITCH, "on")

    def broken(*a: Any, **k: Any) -> Match:
        raise ValueError("a shape nobody expected")

    monkeypatch.setattr(pool, "offered", broken)
    report = match.run(AT)
    assert (report.given, report.failed, report.offered) == (2, 0, 0) and report.errors == [f"{match.fid}: parlays: ValueError: a shape nobody expected"]


# ── the ones of a day ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

class Days:
    """Thirty matches of two days, each with what it offers as a look would have left it."""

    def __init__(self, db: psycopg.Connection[Any], world: World) -> None:  # noqa: F811
        self.db = db
        self.ids: list[int] = []
        db.execute("INSERT INTO market.bookmakers (id, provider_bookmaker_id, name) OVERRIDING SYSTEM VALUE VALUES (9001, 9001, 'Casa Uno'), (9002, 9002, 'Casa Dos') ON CONFLICT DO NOTHING")
        for i in range(30):
            kickoff = MORNING + timedelta(hours=3 + i % 12 + 24 * (i % 2))
            fid = world.fixture(kickoff)
            for column in ("home_team_id", "away_team_id"):
                team = int(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, %s) RETURNING id", (next(_teams), f"{'Local' if column[0] == 'h' else 'Visita'} {i}"))))
                db.execute(f"UPDATE core.fixtures SET {column} = %s WHERE id = %s", (team, fid))
            db.execute("UPDATE core.fixtures SET status_short = 'NS', status_group = 'scheduled' WHERE id = %s", (fid,))
            self.ids.append(fid)
            self.look(fid, kickoff, 0.50 + (i * 7 % 20) / 100)

    def look(self, fid: int, kickoff: datetime, page: float, *, at: datetime = MORNING - timedelta(minutes=30), idea: bool = True, waits_for: tuple[str, ...] = ()) -> None:
        best = D(str(round(0.985 / page, 2)))
        win = Offer("1X2", "Home", D(0), page, page - 0.01, 9, at - timedelta(minutes=5), {9001: best, 9002: (best * D("0.97")).quantize(D("0.01"))}, *(("superior:home", "idea") if idea else (None, None)))
        draw = Offer("1X2", "Draw", D(0), 0.28, 0.28, 9, at - timedelta(minutes=5), {9001: D("3.30"), 9002: D("3.25")})
        store.keep(self.db, Match(fid, kickoff, at, (page, 0.28, round(0.72 - page, 2), 0.5), (page, 0.28, round(0.72 - page, 2), 0.5),
                                  {"superior:home": Idea("superior:home", 120, "alta", REASONS, {"es": "Le falta su goleador.", "en": "Without their scorer.", "ref": "P:absences"}, waits_for)} if idea else {},
                                  (win, draw)))

    def give(self, at: datetime = MORNING) -> dict[str, Any]:
        return job.run(self.db, at=at, code_version="test", commit=False)

    def ends(self, fid: int, home: int, away: int) -> None:
        self.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (fid,))
        self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) SELECT id, %s, %s, kickoff_at + interval '2 hours' FROM core.fixtures WHERE id = %s", (home, away, fid))

    def legs(self, parlay: int) -> list[dict[str, Any]]:
        return [r for r in rows(self.db, "given_parlay_legs", "parlay_id, leg_no") if r["parlay_id"] == parlay]

    def given(self, arm: str = "armado") -> dict[str, dict[str, Any]]:
        return {r["size"]: r for r in rows(self.db, "given_parlays") if r["arm"] == arm}


@pytest.fixture()
def days(db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> Days:  # noqa: F811
    monkeypatch.setenv(rules.SWITCH, "on")
    monkeypatch.setenv(picks.SWITCH, "on")
    return Days(db, world)


def test_the_parlays_of_a_day_are_given_once_and_frozen_beside_their_twins(days: Days) -> None:
    done = days.give()
    assert done["morning"]["missing"] == ["dos_cosas"] and done["morning"]["twins"] == 4 and len(done["morning"]["given"]) == 4
    given = days.given()
    assert {s: (g["kind"], str(g["day"]), g["version"], g["known_at"]) for s, g in given.items()} == {
        s: (k, "2026-10-05", rules.VERSION, MORNING) for s, k in (("dos", "del_dia"), ("cinco", "del_dia"), ("veinte", "varios_dias"), ("doscientos", "varios_dias"))}
    seen: set[int] = set()
    for g in given.values():
        legs = days.legs(g["id"])
        assert g["id"] >= 2_000_000_000_000 and g["units"] <= D("0.5") and g["bookmaker_id"] == 9001
        assert float(g["odds"]) == pytest.approx(math.prod(float(x["odds"]) for x in legs), abs=0.006)
        assert float(g["p_page"]) == pytest.approx(math.prod(float(x["p_page"]) for x in legs), rel=1e-5)
        assert all(x["idea"] == "superior:home" and x["content"]["reasons"][0]["es"].startswith("Kairat") and x["content"]["paid"]["9002"] for x in legs)
        assert set(g["content"]["elsewhere"]) == {"9002"} and 1 <= g["content"]["hardest"] <= len(legs) and not seen & {x["fixture_id"] for x in legs}
        seen |= {x["fixture_id"] for x in legs}
    assert set(days.given("control")) == set(given), "each beside one drawn at random"
    before = rows(days.db, "given_parlays")
    assert "morning" not in days.give(MORNING + timedelta(minutes=15)) and rows(days.db, "given_parlays") == before, "once a day"
    for table in ("given_parlays", "given_parlay_legs"):
        with pytest.raises(psycopg.errors.CheckViolation), days.db.transaction():
            days.db.execute(f"DELETE FROM intel.{table}")


def test_they_are_given_in_the_morning_and_with_matches_just_looked_at(days: Days) -> None:
    assert "morning" not in days.give(MORNING - timedelta(minutes=30)) and "morning" not in days.give(MORNING + timedelta(hours=8))
    days.db.execute("UPDATE intel.parlay_pool SET at = %s", (MORNING - timedelta(hours=6),))
    assert days.give()["morning"] == {"given": [], "missing": [s.name for s in rules.SIZES], "twins": 0}, "nothing looked at six hours ago is used"


def test_a_match_moved_or_started_is_not_used(days: Days) -> None:
    moved, started = days.ids[0], days.ids[2]
    days.db.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at + interval '1 day' WHERE id = %s", (moved,))
    days.db.execute("UPDATE core.fixtures SET status_short = '1H', status_group = 'live' WHERE id = %s", (started,))
    left = {m.fixture_id for m in store.read_pool(days.db, after=MORNING, until=MORNING + rules.WINDOW, looked_since=MORNING - rules.LOOKED_WITHIN)}
    assert left == set(days.ids) - {moved, started}
    days.give()
    assert started not in {r["fixture_id"] for r in rows(days.db, "parlay_pool", "fixture_id")}, "gone once it has started"


def test_a_selection_that_is_a_pick_too_is_bound_to_it(days: Days, match: Played, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(rules.SWITCH, "off")
    match.run(AT)
    assert store.picks_of(days.db, [match.fid]) == {(match.fid, (p["market_key"], p["selection"], p["line"])): p["id"] for p in match.rows("idea_picks")}


# ── how they end ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def closes(monkeypatch: pytest.MonkeyPatch) -> None:
    def closed(_conn: Any, keys: Any) -> dict[Any, Close]:
        return {k: Close(0.60, 9, MORNING, 30) for k in keys}

    monkeypatch.setattr(settle, "closes_of", closed)


def test_a_parlay_is_settled_as_its_matches_end_and_a_row_is_kept_each_time(days: Days, closes: None) -> None:
    days.give()
    two = days.given()["dos"]
    first, second = days.legs(two["id"])[:2]
    after = MORNING + timedelta(hours=30)
    assert "settled" not in days.give(after), "nobody has won or lost anything yet"
    days.ends(first["fixture_id"], 2, 0)
    days.give(after)
    (one,) = [r for r in rows(days.db, "given_parlay_results") if r["parlay_id"] == two["id"]]
    assert (one["status"], one["profit_units"]) == ("open", None) and [x["status"] for x in one["legs"]] == ["win", "pending"]
    assert one["legs"][0]["close"] == 0.6 and one["legs"][0]["clv"] == pytest.approx(float(first["odds"]) * 0.6 - 1, abs=1e-6) and "close" not in one["legs"][1]
    assert "settled" not in days.give(after + timedelta(minutes=15)), "and nothing new is no row"
    days.ends(second["fixture_id"], 1, 0)
    days.give(after + timedelta(hours=1))
    last = [r for r in rows(days.db, "given_parlay_results") if r["parlay_id"] == two["id"]][-1]
    assert (last["status"], last["profit_units"]) == ("won", two["odds"] - 1) and all("close" in x for x in last["legs"])
    found = [r for r in forward.read(days.db) if r.size == "dos" and r.arm == "armado"]
    assert len(found) == 1 and found[0].won and found[0].failed == 0 and found[0].selections[0].closing == 0.6 and found[0].day == DAY


def test_one_lost_selection_loses_it_and_the_others_go_on_being_told(days: Days, closes: None) -> None:
    days.give()
    five = days.given()["cinco"]
    legs = days.legs(five["id"])
    days.ends(legs[0]["fixture_id"], 0, 1)
    days.give(MORNING + timedelta(hours=30))
    for leg in legs[1:]:
        days.ends(leg["fixture_id"], 3, 0)
    days.give(MORNING + timedelta(hours=32))
    told = [r for r in rows(days.db, "given_parlay_results") if r["parlay_id"] == five["id"]]
    assert [(r["status"], r["profit_units"]) for r in told] == [("lost", D(-1)), ("lost", D(-1))] and [x["status"] for x in told[-1]["legs"]] == ["loss", *["win"] * (len(legs) - 1)]
    assert next(r for r in forward.read(days.db) if r.size == "cinco" and r.arm == "armado").failed == 1


def test_a_day_waits_until_all_its_parlays_are_decided(days: Days, closes: None) -> None:
    """One is lost with its first selection that fails and won with the last that comes in: until then a day only knows its lost ones."""
    days.give()
    counted = [p for name, p in days.given().items() if name in forward.COUNTED]
    assert len(counted) >= 2 and forward.waiting(days.db) == DAY
    fixtures = {int(leg["fixture_id"]) for p in counted for leg in days.legs(p["id"])}
    lost = int(days.legs(counted[0]["id"])[0]["fixture_id"])
    days.ends(lost, 0, 5)
    days.give(MORNING + timedelta(hours=30))
    assert forward.read(days.db) and forward.waiting(days.db) == DAY, "one is lost already, and the day still waits for the others"
    for fixture in fixtures - {lost}:
        days.ends(fixture, 3, 0)
    days.give(MORNING + timedelta(hours=72))
    assert forward.waiting(days.db) is None


def test_the_owner_s_units_count_each_whole_as_its_own_settlement_ends_it(days: Days, closes: None) -> None:
    """IA-729. By its last row and on the day of its last match; the ones drawn at random beside them are nobody's."""
    days.give()
    given, until = days.given(), DAY + timedelta(days=2)
    made = {str(x.size): x for x in owner_stakes.load(days.db, until=until)}
    assert list(made) == sorted(given, key=lambda s: (given[s]["last_kickoff_at"], given[s]["id"])) and {x.kind for x in made.values()} == {"parlay"}
    assert all(not x.settled and x.in_steps and (x.id, x.odds, x.units) == (given[s]["id"], given[s]["odds"], given[s]["units"]) for s, x in made.items())
    assert owner_stakes.load(days.db, until=DAY - timedelta(days=1)) == []
    won, lost, back, void = (given[s] for s in ("dos", "cinco", "veinte", "doscientos"))
    for leg in days.legs(won["id"]):
        days.ends(leg["fixture_id"], 2, 0)
    days.ends(days.legs(lost["id"])[0]["fixture_id"], 0, 1)
    gone, *rest = days.legs(back["id"])
    days.db.execute("UPDATE core.fixtures SET status_short = 'CANC', status_group = 'cancelled' WHERE id = ANY(%s)", ([gone["fixture_id"], *(x["fixture_id"] for x in days.legs(void["id"]))],))
    for leg in rest:
        days.ends(leg["fixture_id"], 1, 0)
    days.give(MORNING + timedelta(hours=60))
    ended = {str(x.size): x for x in owner_stakes.load(days.db, until=until)}
    taken = {r["parlay_id"]: (r["status"], r["profit_units"]) for r in rows(days.db, "given_parlay_results")}
    assert [taken[p["id"]][0] for p in (won, lost, back, void)] == ["won", "lost", "partial_void", "void"]
    assert {s: x.settled for s, x in ended.items()} == {"dos": True, "cinco": True, "veinte": True, "doscientos": False}, "one given back whole is not counted"
    assert all(x.profit(D(1)) == taken[x.id][1] for x in ended.values() if x.settled) and ended["veinte"].profit(D(1)) < given["veinte"]["odds"] - 1


def test_the_closes_of_a_parlay_are_the_ones_of_the_picks() -> None:
    assert vars(settle)["closes_of"] is of_the_picks.closes_of


def test_the_script_shows_what_there_is_and_refuses_to_look_before_its_sample(days: Days, closes: None, capsys: pytest.CaptureFixture[str]) -> None:
    assert tool.dry(days.db, MORNING) == tool.OK
    would = capsys.readouterr().out
    assert "30 matches looked at, 30 with reasons" in would and "not enough for: dos_cosas" in would and "[control]" in would and rows(days.db, "given_parlays") == []
    days.give()
    assert tool.kept(days.db, MORNING, 3) == tool.OK
    given = capsys.readouterr().out
    assert "8 parlays in 3 days" in given and "Local " in given and "pending" in given and days.given()["dos"]["odds"].to_eng_string() in would
    assert tool.progress(days.db, MORNING + timedelta(days=4)) == tool.OK and "SA-IA726-PARLAYS: 0 of 100 parlays in 0 of 30 days" in capsys.readouterr().out
    assert tool.look(days.db, MORNING + timedelta(days=4), second=False) == tool.NOT_YET


# ── what the pages show ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

Ask = Callable[..., dict[str, Any]]


@pytest.fixture()
def ask(days: Days, monkeypatch: pytest.MonkeyPatch) -> Ask:
    def asked(path: str, *, at: datetime = MORNING + timedelta(minutes=30), role: str = "SUPER_ADMIN", mode: str = "on", **q: Any) -> dict[str, Any]:
        monkeypatch.setenv(rules.SWITCH, mode)
        for module in (product, records):
            monkeypatch.setattr(module, "clock_now", lambda: at)
        clear_cache()
        app = signed_in(create_app(), role)
        app.dependency_overrides[get_db] = lambda: days.db
        r = TestClient(app, headers=SAME_SITE).get(f"/api/v1{path}", params={**q, **({"preview": "shadow"} if role == "SUPER_ADMIN" else {})})
        assert r.status_code == 200, r.text
        return dict(r.json()["data"])

    return asked


def test_the_owner_has_the_parlays_of_the_day_and_a_reader_none(days: Days, ask: Ask) -> None:
    days.give()
    board = ask("/daily", day="2026-10-05")
    assert [p["reading"]["size"] for p in board["parlays"]] == ["dos", "cinco", "veinte", "doscientos"] and board["daily_parlay"]["reading"]["size"] == "cinco"
    assert board["multiday_parlay"]["reading"]["size"] == "veinte" and board["multiday_parlay"]["kind"] == "multiday"
    five = board["daily_parlay"]
    assert (five["status"], five["progress"], five["rule_version"], five["source"]) == ("READY", "OPEN", rules.VERSION, "evaluation") and five["legs_pending"] == len(five["legs"])
    leg = five["legs"][0]
    assert leg["why_short"]["es"].startswith("Kairat") and leg["why_short"]["against"] is True and leg["p_low"] is None and leg["pick_id"] is None and leg["bookmaker"] == "Casa Uno"
    assert leg["reading_now"] == "holds" and leg["match"]["home"]["name"].startswith("Local")
    of = five["reading"]
    assert of["bookmaker"] == "Casa Uno" and of["one_in"] == round(1 / float(five["p_all_low"])) and [x["bookmaker"] for x in of["elsewhere"]] == ["Casa Dos"] and float(of["units"]) <= 0.5
    for role, mode in (("USER", "on"), ("SUPER_ADMIN", "shadow"), ("SUPER_ADMIN", "off")):
        other = ask("/daily", day="2026-10-05", role=role, mode=mode)
        assert "parlays" not in other and other["daily_parlay"] is None and other["multiday_parlay"] is None, (role, mode)


def test_a_given_parlay_says_when_the_reading_of_a_match_no_longer_holds_it(days: Days, ask: Ask) -> None:
    days.give()
    legs = days.legs(days.given()["cinco"]["id"])
    later = MORNING + timedelta(minutes=25)
    days.look(legs[0]["fixture_id"], legs[0]["kickoff_at"], 0.5, at=later, idea=False)
    days.look(legs[1]["fixture_id"], legs[1]["kickoff_at"], 0.5, at=later, waits_for=("Un goleador",))
    told = [x.get("reading_now") for x in ask("/daily", day="2026-10-05")["daily_parlay"]["legs"]]
    assert told[:2] == ["gone", "waits"] and set(told[2:]) <= {"holds"}
    gone = ask("/daily", day="2026-10-05", at=legs[0]["kickoff_at"] + timedelta(minutes=1))["daily_parlay"]
    assert gone["status"] == "ACTIVE" and "reading_now" not in gone["legs"][0], "once it has started, what the reading says now says nothing of it"


def test_how_the_parlays_went_is_beside_the_owner_s_own(days: Days, ask: Ask, closes: None) -> None:
    days.give()
    for leg in days.legs(days.given()["dos"]["id"]):
        days.ends(leg["fixture_id"], 2, 0)
    days.give(MORNING + timedelta(hours=30))
    board = ask("/daily", day="2026-10-05", at=MORNING + timedelta(hours=31))
    two = board["parlays"][0]
    assert (two["status"], two["progress"], two["legs_pending"]) == ("WON", "WON", 0) and float(two["profit_units"]) == pytest.approx(float(two["combined_odds"]) - 1) and two["settled_at"]
    group = ask("/me/history", at=MORNING + timedelta(hours=31), period="7d", tz="America/Bogota")["groups"]["predigol_parlays"]
    assert (group["total"], group["won"]) == (4, 1)


def test_the_builder_puts_together_what_is_asked_for_in_one_house(days: Days, ask: Ask) -> None:
    made = ask("/parlays/build", hours=24, min_legs=2, max_legs=8, total_odds="5")
    assert made["status"] == "ok" and made["rule_version"] == rules.VERSION and 4.6 <= float(made["combined_odds"]) <= 5.6 and {x["bookmaker"] for x in made["legs"]} == {"Casa Uno"}
    assert made["reading"]["with_reasons"] == len(made["legs"]) and made["reading"]["one_in"] == round(1 / float(made["p_all_low"])) and made["legs"][0]["why"]["es"].startswith("Kairat")
    assert all(x["pick_id"] is None and x["p_low"] is None for x in made["legs"]) and made["filters"]["total_odds"] == "5" and len({x["fixture_id"] for x in made["legs"]}) == len(made["legs"])
    assert made["funnel"]["matches"] == 15 and made["competitions"][0]["matches"] == 15 and made["competitions"][0]["buildable"] is True and made["markets"] == ["1X2"]
    assert made["houses"] == [{"id": 9002, "name": "Casa Dos", "matches": 15}, {"id": 9001, "name": "Casa Uno", "matches": 15}], "the ones it can be asked for (IA-730)"
    other = ask("/parlays/build", hours=24, total_odds="5", max_legs=8, bookmaker_id=9002)
    assert other["reading"]["bookmaker"] == "Casa Dos" and float(other["p_all_low"]) < float(made["p_all_low"]), "it pays less for each, and has to be longer or dearer"
    crazy = ask("/parlays/build", hours=48, min_legs=8, max_legs=20, total_odds="200")
    assert crazy["status"] == "ok" and len(crazy["legs"]) >= 8 and crazy["risk"] == "very_high"
    limit = ask("/parlays/build", hours=24, max_total_odds="3")
    assert float(limit["combined_odds"]) <= 3
    none = ask("/parlays/build", hours=24, min_legs=2, max_legs=2, total_odds="500")
    assert (none["status"], none["reason"], none["legs"]) == ("no_valid_parlay", "total_odds_cap", []) and "reading" not in none
    assert ask("/parlays/build", hours=24, market="BTTS")["reason"] == "no_match" and ask("/parlays/build", hours=24, role="USER")["reason"] == "no_candidates"
    assert "houses" not in ask("/parlays/build", hours=24, role="USER"), "the builder of before asks for none"
    days.db.execute("DELETE FROM intel.parlay_pool")
    empty = ask("/parlays/build", hours=24)
    assert (empty["reason"], empty["houses"]) == ("no_candidates", [])
