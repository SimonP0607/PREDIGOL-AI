"""IA-635 on a real database: a pass reads a match from its packet, its forecast and its prices, keeps the reading and the picks it gives with the page's own figure,
says nothing when nothing changed, looks at each pick again - its price, its line-ups, its reasons -, settles it, and never writes over what it said."""

from __future__ import annotations

import copy
from collections.abc import Callable
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from scripts import ia_pick_ideas as tool

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Probability
from fbi.api.contracts.reading import NarrativeSection, NarrativeSentence, ReadingNarrative
from fbi.api.deps import get_db
from fbi.api.services import explanation, idea_picks, market_probs, product, records
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reading as reading_service
from fbi.api.switches import READER_LINES
from fbi.market import in_force
from fbi.odds.quote_current import CurrentBook, CurrentQuote, InForce
from fbi.picks.daily import DAY_TZ
from fbi.picks.ideas import answers, criteria, job, measure, reviews, store
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import sheet as sheet_module
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_match_forecast import AT, KO, SHEET, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import _matches, _teams, history
from tests.unit.idea_matches import league_match, met

pytestmark = pytest.mark.integration

LATER = timedelta(hours=2)
Odds = dict[tuple[str, str], tuple[str, str, str]]
USUAL: Odds = {("1X2", "Home"): ("2.05", "2.00", "1.95"), ("1X2", "Draw"): ("3.70", "3.60", "3.60"), ("1X2", "Away"): ("4.00", "3.90", "3.80"),
               ("OU", "Over"): ("1.66", "1.62", "1.60"), ("OU", "Under"): ("2.40", "2.35", "2.30")}
"""What three houses pay: the home win at 2,05 with the page at 50 %, over 2.5 goals at 1,66 with it at 62 %."""
SAID: dict[tuple[str, str], dict[str, float]] = {("1X2", "0"): {"Home": 0.484, "Draw": 0.269, "Away": 0.247}, ("OU", "2.5"): {"Over": 0.591, "Under": 0.409}}
"""What those three houses say together: the page's figure was made with it, and they have not moved since (IA-712)."""
BETS = {"1X2": (1, "result", "one_x_two", False, "0"), "OU": (5, "goals", "over_under", True, "2.5"), "CORNERS_OU": (45, "corners", "over_under", True, "9.5")}


def packet() -> dict[str, Any]:
    """The home side is the better one and the two make goals: the contrary of the example of the analysis, which is what the forecast of these tests says."""
    c = league_match()
    c["fixture"] |= {"home": {"name": "Manchester United"}, "away": {"name": "Liverpool"}}
    c["form"]["home"] |= {"sequence": "WWDWWL", "ppg": 2.17}
    c["form"]["away"] |= {"sequence": "LLDLLL", "ppg": 0.17}
    c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 2.1, "xg_against": 1.3, "over_2_5": 7}
    c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 1.2, "xg_against": 2.0, "over_2_5": 8}
    c["dossier"]["players"]["home"] = [{"id": 7, "name": "Bruno Fernandes", "goals": 6, "minutes": 860, "apps": 10}]
    c["h2h"] = met((2, 0), (1, 1), (3, 1))
    return c


class Houses:
    """The prices in force, as the test last set them."""

    def __init__(self) -> None:
        self.odds: Odds = dict(USUAL)
        self.asked_at = AT - timedelta(minutes=20)

    def book(self, conn: object, fixture_id: int, *, shown: bool = False) -> CurrentBook:
        quotes = tuple(
            CurrentQuote(bookmaker_id=n, bookmaker=f"Casa {n}", bet_id=BETS[m][0], family=BETS[m][1], period="FT", subject="match", kind=BETS[m][2], has_line=BETS[m][3],
                         market_key=m if m in ("1X2", "OU") else None, provider_name="", selection=s, line=Decimal(BETS[m][4]), odds=Decimal(o), captured_at=AT - timedelta(hours=9), since=AT - timedelta(hours=9))
            for (m, s), three in self.odds.items() for n, o in enumerate(three, start=1))
        return CurrentBook(fixture_id=fixture_id, kickoff_at=KO, in_force=InForce("priced", checked_at=self.asked_at), quotes=quotes)


class Match:
    def __init__(self, db: psycopg.Connection[Any], fid: int, houses: Houses) -> None:
        self.db, self.fid, self.houses = db, fid, houses

    def packet(self, content: dict[str, Any], at: datetime) -> None:
        self.db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content, missing) VALUES (%s, 'packet-v8', %s, %s, %s, %s, '{}')",
                        (self.fid, at, at + timedelta(minutes=1), f"{int(at.timestamp()):064x}", Jsonb(content)))

    def run(self, at: datetime) -> job.Report:
        self.houses.asked_at = at - timedelta(minutes=20)
        return job.run_pass(self.db, at=at, code_version="test", fixture_ids=[self.fid], commit=False)

    def ends(self, home: int, away: int) -> None:
        self.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (self.fid,))
        self.db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (self.fid,))
        self.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)", (self.fid, home, away, KO + timedelta(hours=2)))

    def settle(self, at: datetime) -> job.Report:
        return job.run_pass(self.db, at=at, code_version="test", fixture_ids=[], commit=False)

    def rows(self, table: str, order: str = "id") -> list[dict[str, Any]]:
        with self.db.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SELECT * FROM intel.{table} ORDER BY {order}")
            return cur.fetchall()

    def life(self) -> dict[str, list[tuple[str, str, str | None]]]:
        """Each pick by its idea: what happened to it, what made it be looked at and why."""
        names = {r["id"]: r["idea"] for r in self.rows("idea_picks")}
        out: dict[str, list[tuple[str, str, str | None]]] = {n: [] for n in names.values()}
        for e in self.rows("idea_pick_events"):
            out[names[e["pick_id"]]].append((e["event"], e["moved_by"], e["reason"]))
        return out


def sheets(db: psycopg.Connection[Any], seed: Seed, *, older: int = 7) -> None:
    """The last ten matches of each side with their sheet of statistics, as the packet of these tests says they have: a pass counts the ones that are there (IA-642)."""
    for team in (seed.home_team_id, seed.away_team_id):
        rival = int(scalar(db.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (%s, 'Rival de antes') RETURNING id", (next(_teams),))))
        for i in range(older):
            kickoff = AT - timedelta(days=60 + 7 * i)
            fid = int(scalar(db.execute(
                "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
                "VALUES (%s, %s, %s, %s, %s, 'FT', 'finished') RETURNING id", (next(_matches), seed.season_id, team, rival, kickoff))))
            db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 1, 1, %s)", (fid, kickoff + timedelta(hours=2)))
        db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, fetched_at, shots, shots_on_target, corners, payload_hash) "
                   "SELECT f.id, s.side, 'api-football', f.kickoff_at + interval '3 hours', 12, 4, 5, %s FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id "
                   "CROSS JOIN (VALUES ('home'), ('away')) AS s(side) WHERE %s IN (f.home_team_id, f.away_team_id) ON CONFLICT DO NOTHING", (seed.payload_hash, team))


def match_with_figures(world: World) -> int:  # noqa: F811
    """A match with its three core markets forecast: the page's figure is the model's own - its champion gives the houses no weight - and was made with what they still say."""
    fid = world.fixture()
    for model in ("poisson", "dixon_coles"):
        world.predict_all(fid, model)
    for (market, line), probs in SHEET.items():
        world.champion(market, "dixon_coles", "logit2", {"a": 0.0, "b": 1.0, "c": 0.0})
        world.consensus(fid, market, line, SAID.get((market, line), probs), as_of=AT - timedelta(minutes=40))
    world.write(fid)
    return fid


@pytest.fixture()
def match(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "1")
    monkeypatch.setenv(READER_LINES, "off")
    houses = Houses()
    monkeypatch.setattr(in_force, "book", houses.book)
    fid = match_with_figures(world)
    history(db, seed)
    sheets(db, seed)
    made = Match(db, fid, houses)
    made.packet(packet(), AT - timedelta(hours=1))
    return made


def test_a_pass_keeps_the_reading_and_gives_a_pick_an_idea_with_the_page_s_own_figure(match: Match) -> None:
    report = match.run(AT)
    assert (report.looked, report.readings, report.given, report.failed, report.unbacked) == (1, 1, 2, 0, [])
    picks = {r["idea"]: r for r in match.rows("idea_picks")}
    assert {n: (p["market_key"], p["selection"], str(p["line"]), str(p["odds"]), p["bookmaker"], str(p["min_odds"]), p["houses"], p["band"], p["scope"]) for n, p in picks.items()} == {
        "superior:home": ("1X2", "Home", "0.00", "2.050", "Casa 1", "2.00", 3, "prioridad", "pick"),
        "abierto": ("OU", "Over", "2.50", "1.660", "Casa 1", "1.62", 3, "prioridad", "pick")}
    assert min(p["id"] for p in picks.values()) >= 1_000_000_000_000, "never an id of ``picks.picks``"
    quotes = in_force.unify(match.houses.book(match.db, match.fid).quotes)
    page = {(m.unit, s.selection): s.model for m in market_probs.build(match.db, match.fid, at=AT, quotes=quotes).markets.items for s in m.selections}
    for p in picks.values():
        figure = page[p["market_key"], p["selection"]]
        assert isinstance(figure, Probability) and float(p["p_page"]) == pytest.approx(figure.value) and p["content"]["pick"]["pct"] == figure.pct
        assert len(p["content"]["answers"]) == 10 and 4 <= len(p["content"]["text"]) <= 6 and p["content"]["against"] == []
    reading = match.rows("pick_readings")[0]
    assert reading["outcome"] == "pick" and [i["idea"] for i in reading["ideas"]] == ["superior:home", "superior:away", "abierto", "cerrado"]
    assert {p["reading_id"] for p in picks.values()} == {reading["id"]}
    assert match.life() == {"superior:home": [("publicado", "pase", None)], "abierto": [("publicado", "pase", None)]}
    assert int(scalar(match.db.execute("SELECT count(*) FROM picks.picks"))) == 0, "the method of before is not touched"


def test_a_look_that_finds_nothing_new_keeps_nothing_but_the_price_of_now(match: Match) -> None:
    match.run(AT)
    match.houses.odds[("1X2", "Home")] = ("2.10", "2.00", "1.95")
    report = match.run(AT + LATER)
    assert report.looked == 1 and report.rows == 0
    assert len(match.rows("pick_readings")) == 1 and len(match.rows("idea_pick_events")) == 2
    names = {r["id"]: r["idea"] for r in match.rows("idea_picks")}
    assert {(names[r["pick_id"]], str(r["odds"]), str(r["p_page"]), r["at"]) for r in match.rows("idea_pick_now", "pick_id")} == {
        ("superior:home", "2.100", "0.500000", AT + LATER), ("abierto", "1.660", "0.620000", AT + LATER)}


def test_a_look_knows_whether_the_last_one_had_the_figure_of_the_page(match: Match) -> None:
    match.run(AT)
    assert {h.idea: h.unsaid for h in store.held(match.db, match.fid)} == {"superior:home": False, "abierto": False}
    match.db.execute("UPDATE intel.idea_pick_now SET p_page = NULL WHERE pick_id = (SELECT min(pick_id) FROM intel.idea_pick_now)")
    match.db.execute("UPDATE intel.idea_pick_now SET p_page = NULL, odds = NULL, bookmaker = NULL WHERE pick_id = (SELECT max(pick_id) FROM intel.idea_pick_now)")
    assert sorted(h.unsaid for h in store.held(match.db, match.fid)) == [False, True], "one nobody prices says nothing either way"


def test_a_price_under_the_least_withdraws_a_pick_and_one_that_is_back_confirms_it(match: Match) -> None:
    match.run(AT)
    match.houses.odds[("1X2", "Home")] = ("1.98", "1.97", "1.95")
    assert match.run(AT + LATER).rows == 0, "one per cent under fair is the noise of a price"
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT + 2 * LATER)
    match.run(AT + 3 * LATER)
    match.houses.odds[("1X2", "Home")] = ("2.02", "2.00", "1.95")
    match.run(AT + 4 * LATER)
    assert match.life()["superior:home"] == [("publicado", "pase", None), ("retirado", "cuota", "precio_corto"), ("confirmado", "cuota", None)]
    withdrawn = next(e for e in match.rows("idea_pick_events") if e["event"] == "retirado")
    assert (str(withdrawn["odds"]), str(withdrawn["p_page"])) == ("1.900", "0.500000") and len(match.rows("idea_picks")) == 2, "it is the same pick, as it was given"


def test_the_official_line_ups_confirm_a_pick_or_withdraw_it(match: Match) -> None:
    match.run(AT)
    match.packet(lined_up(), AT + LATER)
    match.run(AT + LATER + timedelta(minutes=5))
    match.run(AT + LATER + timedelta(minutes=20))
    assert match.life() == {n: [("publicado", "pase", None), ("confirmado", "alineacion", None)] for n in ("superior:home", "abierto")}


def lined_up(*home: int, base: Callable[[], dict[str, Any]] = packet) -> dict[str, Any]:
    """The same match with its official line-ups in: the scorer and these of the home side."""
    c = base()
    c["lineups"] = {"confirmed": True, "home": {"starters": [7, *home, *range(100, 110 - len(home))]}, "away": {"starters": list(range(200, 211))}}
    return c


def test_a_pick_given_with_the_line_ups_in_is_not_confirmed_with_them_a_quarter_of_an_hour_later(match: Match) -> None:
    match.packet(lined_up(), AT - timedelta(minutes=30))
    match.run(AT)
    assert match.run(AT + timedelta(minutes=15)).rows == 0
    assert match.life() == {n: [("publicado", "pase", None)] for n in ("superior:home", "abierto")} and all(h.with_lineups for h in store.held(match.db, match.fid))


def test_the_line_ups_say_whether_the_one_in_doubt_starts(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    def doubtful() -> dict[str, Any]:
        c = packet()
        c["absences"]["home"]["players"] = [{"player_id": 55, "name": "Luke Shaw", "type": "Questionable", "reason": "Injury", "key": True}]
        return c

    match.packet(doubtful(), AT - timedelta(minutes=30))
    match.run(AT)
    first = asked(match, monkeypatch, "/picks", fixture_id=match.fid)["picks"][0]
    waits = "Falta la alineación oficial y Luke Shaw está en duda: cuando salga, lo volvemos a mirar."
    assert first["market_key"] == "1X2" and first["why"]["full"]["sentences"][-1]["es"] == waits
    match.packet(lined_up(55, base=doubtful), AT + LATER)
    match.run(AT + LATER + timedelta(minutes=5))
    kept = next(r for r in match.rows("idea_picks") if r["idea"] == "superior:home")
    assert kept["content"]["text"][-1]["es"] == waits, "what was said is never written over"
    at, says = AT + LATER + timedelta(minutes=10), f"Confirmado con la alineación oficial: Luke Shaw ({first['home']['name']}) es titular."
    assert asked(match, monkeypatch, "/picks", at=at, fixture_id=match.fid)["picks"][0]["why"]["full"]["sentences"][-1]["es"] == says
    sheet = next(p for p in private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=at).json()["data"]["picks"]["items"] if p["id"] == kept["id"])
    assert (sheet["life"][-1]["text"]["es"], sheet["text"][-1]["es"], sheet["stands"]) == (says, says, "confirmado")
    assert "Luke Shaw" not in str(sheet["risks"]) and sheet["answers"][9]["key"] == "unknown" and "alineaciones" not in str(sheet["answers"][9]["lines"])


def test_a_pick_whose_reasons_are_gone_is_withdrawn_and_says_why(match: Match) -> None:
    match.run(AT)
    gone = packet()
    gone["absences"]["home"]["players"] = [
        {"player_id": 7, "name": "Bruno Fernandes", "type": "Missing Fixture", "reason": "Red Card", "key": True},
        *({"player_id": 30 + i, "name": f"Titular {i}", "type": "Missing Fixture", "reason": "Injury", "key": True} for i in range(3))]
    gone["stakes"]["home"]["pressure"], gone["stakes"]["away"]["pressure"] = "settled", "relegation"
    match.packet(gone, AT + LATER)
    match.run(AT + LATER + timedelta(minutes=5))
    assert match.life()["superior:home"] == [("publicado", "pase", None), ("retirado", "noticia", "en_contra")]
    assert match.life()["abierto"][-1][0] in ("publicado", "confirmado"), "the other idea does not lean on them"
    assert len(match.rows("pick_readings")) == 2, "what the match says now is kept too"


def test_a_match_about_to_start_gives_no_new_pick(match: Match) -> None:
    report = match.run(KO - timedelta(minutes=10))
    assert report.looked == 1 and report.given == 0 and match.rows("idea_picks") == []


def test_every_pick_is_settled_once_and_again_when_the_result_is_corrected(match: Match) -> None:
    match.run(AT)
    match.db.execute("INSERT INTO market.market_consensus (fixture_id, market_key, selection, line, as_of, devig_method, p_fair, n_bookmakers, overround, best_odds, best_bookmaker_id) "
                     "SELECT %s, '1X2', 'Home', 0, %s, 'shin', 0.53, 5, 0.05, 1.9, id FROM market.bookmakers LIMIT 1", (match.fid, KO - timedelta(minutes=6)))
    match.ends(2, 0)
    for hours in (3, 4):
        match.settle(KO + timedelta(hours=hours))
    names = {r["id"]: r["idea"] for r in match.rows("idea_picks")}
    found = {names[r["pick_id"]]: r for r in match.rows("idea_pick_results")}
    assert len(match.rows("idea_pick_results")) == 2 and {n: (r["status"], str(r["profit_units"])) for n, r in found.items()} == {
        "superior:home": ("win", "1.0500"), "abierto": ("loss", "-1.0000")}
    assert float(found["superior:home"]["closing_fair"]) == 0.53 and found["superior:home"]["detail"]["clv"] == pytest.approx(2.05 * 0.53 - 1)
    match.ends(2, 1)
    match.settle(KO + timedelta(hours=5))
    last = [(names[r["pick_id"]], r["status"]) for r in match.rows("idea_pick_results")]
    assert last == [("superior:home", "win"), ("abierto", "loss"), ("abierto", "win")], "what was said before stays, and the last one stands"


def test_each_reason_is_graded_once_when_the_statistics_of_the_match_are_in(match: Match) -> None:
    match.run(AT)
    match.ends(2, 0)
    match.settle(KO + timedelta(hours=3))
    assert match.settle(KO + timedelta(hours=7)).graded == 0 and match.rows("idea_reason_grades") == [], "its statistics may still come"
    payload = scalar(match.db.execute("SELECT hash FROM raw.ingestion_payloads LIMIT 1"))
    for side, xg, sot in (("home", 1.9, 6), ("away", 0.7, 2)):
        match.db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, shots, shots_on_target, expected_goals, payload_hash, fetched_at) "
                         "VALUES (%s, %s, 'api-football', 12, %s, %s, %s, %s)", (match.fid, side, sot, xg, payload, KO + timedelta(hours=2)))
    assert (match.settle(KO + timedelta(hours=8)).graded, match.settle(KO + timedelta(hours=9)).graded) == (2, 0)
    names = {r["id"]: r["idea"] for r in match.rows("idea_picks")}
    found = {(names[g["pick_id"]], g["code"]): (g["went"], g["seen"]) for g in match.rows("idea_reason_grades") if g["speaks"] == "for"}
    assert found["superior:home", "chances_ahead"] == (True, True) and found["superior:home", "form_good"] == (True, None)
    assert found["abierto", "goals_seen"] == (False, False) and found["abierto", "chances_total"] == (False, False)


def test_a_match_whose_statistics_never_came_is_graded_without_them(match: Match) -> None:
    match.run(AT)
    match.ends(2, 1)
    match.settle(KO + timedelta(hours=3))
    assert match.settle(KO + timedelta(hours=37)).graded == 2
    assert {(g["code"], g["seen"]) for g in match.rows("idea_reason_grades") if g["code"] in ("chances_ahead", "goals_seen")} == {("chances_ahead", None), ("goals_seen", True)}


@pytest.mark.parametrize("table", ["pick_readings", "idea_picks", "idea_pick_events"])
def test_nothing_that_was_said_is_written_over(match: Match, table: str) -> None:
    match.run(AT)
    for sql in (f"UPDATE intel.{table} SET created_at = now()", f"DELETE FROM intel.{table}"):
        with pytest.raises(psycopg.errors.CheckViolation, match="append-only"), match.db.transaction():
            match.db.execute(sql)


def test_a_match_with_no_packet_has_nothing_to_read(match: Match, world: World) -> None:  # noqa: F811
    assert sheet_module.read(match.db, world.fixture(), at=AT) is None


def test_the_matches_of_the_next_two_days_are_looked_at_by_how_near_they_are(match: Match, world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    assert job.due(match.db, AT) == [match.fid]
    match.run(AT)
    assert job.due(match.db, AT + timedelta(minutes=15)) == [match.fid], "it has a pick: its figure and its price are never older than a pass"
    assert job.due(match.db, KO + timedelta(minutes=1)) == [] and job.due(match.db, KO - timedelta(hours=49)) == []


def test_a_match_without_a_pick_waits_by_how_near_it_is(match: Match) -> None:
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.houses.odds[("OU", "Over")] = ("1.50", "1.48", "1.47")
    assert match.run(AT).given == 0
    assert job.due(match.db, AT + timedelta(hours=1)) == [], "a match of tomorrow, four hours later at the soonest"
    assert job.due(match.db, AT + timedelta(hours=4)) == [match.fid]
    match.run(KO - timedelta(hours=2))
    assert job.due(match.db, KO - timedelta(hours=2) + timedelta(minutes=15)) == [match.fid], "in its last three hours, on every pass"


def test_whose_turn_it_is_is_kept_for_the_next_process(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    """Each pass is a process of its own: what it looked at is in the database, also when it found nothing to say; and a match that failed is asked again."""
    def looks() -> list[tuple[int, datetime]]:
        return [(r["fixture_id"], r["looked_at"]) for r in match.rows("pick_looks", "fixture_id")]

    monkeypatch.setattr(job, "look", lambda *_a, **_k: None)  # no story to tell yet: no reading is kept
    assert match.run(AT).looked == 0 and match.rows("pick_readings") == [] and looks() == [(match.fid, AT)]
    assert job.due(match.db, AT + timedelta(hours=1)) == [] and job.due(match.db, AT + timedelta(hours=4)) == [match.fid]

    def broken(*_a: Any, **_k: Any) -> None:
        raise LookupError("a shape nobody expected")

    monkeypatch.setattr(job, "look", broken)
    report = match.run(AT + timedelta(hours=4))
    assert report.failed == 1 and report.errors == [f"{match.fid}: LookupError: a shape nobody expected"] and report.as_log()["errors"] == report.errors
    assert looks() == [(match.fid, AT)] and job.due(match.db, AT + timedelta(hours=4, minutes=15)) == [match.fid], "it was not looked at: it is asked again"
    match.settle(KO + timedelta(minutes=1))
    assert looks() == [], "once it has started it is nobody's turn"


@pytest.mark.parametrize(("word", "is_"), [("", "off"), ("off", "off"), ("1", "off"), ("shadow", "shadow"), (" ON ", "on")])
def test_the_switch(word: str, is_: str) -> None:
    assert job.mode({job.SWITCH: word} if word else {}) == is_


def test_a_pick_of_a_number_that_is_not_in_its_data_is_not_given(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    real: Callable[..., dict[str, Any]] = answers.content

    def wrong(*a: Any, **k: Any) -> dict[str, Any]:
        kept = copy.deepcopy(real(*a, **k))
        kept["text"][0]["es"] = "Vemos superior al local: ganó 77 partidos."
        return kept
    monkeypatch.setattr(answers, "content", wrong)
    report = match.run(AT)
    assert report.given == 0 and len(report.unbacked) == 2 and report.unbacked[0].endswith(":77") and match.rows("idea_picks") == []


def test_what_is_kept_of_an_event_is_what_the_next_look_compares_with(match: Match) -> None:
    match.run(AT)
    held = store.held(match.db, match.fid)
    assert {h.idea: (h.event, h.stands, h.with_lineups, h.detail["who_plays"]) for h in held} == {
        "superior:home": ("publicado", True, False, []), "abierto": ("publicado", True, False, [])}
    seen = job.look(match.db, match.fid, at=AT, priced=True)
    assert seen is not None and [reviews.review(h, seen.choices, seen.sheet, seen.board, at=AT) for h in held] == [None, None]


# ── the owner's view ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────

def asked(match: Match, monkeypatch: pytest.MonkeyPatch, path: str, *, at: datetime = AT + timedelta(minutes=30), role: str = "SUPER_ADMIN", mode: str = "on", **q: Any) -> dict[str, Any]:
    """What the API answers at a moment to the owner's preview (or to a reader, without it)."""
    monkeypatch.setenv(job.SWITCH, mode)
    monkeypatch.setattr(product, "clock_now", lambda: at)
    monkeypatch.setattr(records, "clock_now", lambda: at)
    clear_cache()
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: match.db
    params = {**q, **({"preview": "shadow"} if role == "SUPER_ADMIN" else {})}
    r = TestClient(app, headers=SAME_SITE).get(f"/api/v1{path}", params=params)
    assert r.status_code == 200, r.text
    return dict(r.json()["data"]) if isinstance(r.json()["data"], dict) else {"items": r.json()["data"]}


def test_the_owner_sees_the_picks_born_from_a_reading_and_a_reader_none(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    board = asked(match, monkeypatch, "/picks")
    assert board["source"] == "shadow_preview" and [(p["market_key"], p["selection"], p["model"], p["user_status"]) for p in board["picks"]] == [
        ("1X2", "Home", cat.VERSION, "EVALUATION"), ("OU", "Over", cat.VERSION, "EVALUATION")], "in the order of their reasons"
    win = board["picks"][0]
    assert (float(win["p_model"]), float(win["best_odds"]), win["bookmaker"], win["value_now"], win["freshness"]) == (0.5, 2.05, "Casa 1", True, "fresh")
    assert win["why"]["es"].startswith("Liverpool") and "full" not in win["why"] and win["why"]["has_full"] is True
    one = asked(match, monkeypatch, "/picks", fixture_id=match.fid)["picks"][0]["why"]["full"]["sentences"]
    assert 4 <= len(one) <= 6 and [s["side"] for s in one].count("against") == 1 and one[0]["side"] == "for" and all(s["refs"] for s in one[:2])
    assert asked(match, monkeypatch, "/picks", role="USER")["picks"] == [], "the owner's ninth decision"
    assert asked(match, monkeypatch, "/picks", mode="shadow")["picks"] == [], "kept, and shown to nobody"


def test_a_withdrawn_pick_leaves_the_board_and_the_filters_are_the_page_s(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    assert [p["market_key"] for p in asked(match, monkeypatch, "/picks", market="OU")["picks"]] == ["OU"]
    assert [p["market_key"] for p in asked(match, monkeypatch, "/picks", min_odds="1.8")["picks"]] == ["1X2"]
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT + LATER)
    left = asked(match, monkeypatch, "/picks", at=AT + LATER + timedelta(minutes=5))
    assert [p["market_key"] for p in left["picks"]] == ["OU"] and left["markets"] == ["OU"]


def test_the_day_s_five_are_the_ones_with_most_behind_them(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    day = KO.astimezone(DAY_TZ).date().isoformat()
    the_set = asked(match, monkeypatch, "/daily", day=day)["set"]
    assert the_set["rule_version"] == cat.VERSION and the_set["status"] == "BUILDING"
    assert [(i["rank"], i["market_key"], i["status"], i["why"]["es"] is not None) for i in the_set["items"]] == [(1, "1X2", "PENDING", True), (2, "OU", "PENDING", True)]
    assert asked(match, monkeypatch, "/daily", day=day, role="USER")["set"] is None


def test_a_pick_whose_match_started_stays_as_it_was_taken_with_its_result(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    match.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (match.fid,))
    match.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 2, 0, %s)", (match.fid, KO + timedelta(hours=2)))
    job.run_pass(match.db, at=KO + timedelta(hours=3), code_version="test", fixture_ids=[], commit=False)
    after = KO + timedelta(hours=3, minutes=5)
    found = asked(match, monkeypatch, "/picks/started", at=after)["items"]
    assert [(p["market_key"], float(p["odds_taken"]), float(p["p_model"]), p["result_status"], float(p["profit_units"])) for p in found] == [
        ("1X2", 2.05, 0.5, "win", 1.05), ("OU", 1.66, 0.62, "loss", -1.0)]
    assert asked(match, monkeypatch, "/picks", at=after, fixture_id=match.fid)["started"][0]["why"]["full"] is not None


def test_every_door_to_why_this_pick_answers_for_the_owner_and_for_nobody_else(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    """The match's page, the day's cards and the pick's own page ask GET /picks/{id}/explanation: it answers with the pick's own justification while it stands."""
    def why(at: datetime, *, role: str = "SUPER_ADMIN", mode: str = "on") -> Any:
        monkeypatch.setenv(job.SWITCH, mode)
        monkeypatch.setattr(explanation, "clock_now", lambda: at)
        clear_cache()
        app = signed_in(create_app(), role)
        app.dependency_overrides[get_db] = lambda: match.db
        return TestClient(app, headers=SAME_SITE).get(f"/api/v1/picks/{win['id']}/explanation", params={"preview": "shadow"} if role == "SUPER_ADMIN" else {})

    match.run(AT)
    win = next(r for r in match.rows("idea_picks") if r["idea"] == "superior:home")
    soon = AT + timedelta(minutes=30)
    e = why(soon).json()["data"]
    assert (e["pick_id"], e["version"], e["market_key"], e["selection"], e["user_status"], e["started"], e["day"]) == (win["id"], cat.VERSION, "1X2", "Home", "EVALUATION", False, None)
    assert {k: float(e["market"][k]) for k in ("p_model", "published_odds", "odds_now")} == {"p_model": 0.5, "published_odds": 2.05, "odds_now": 2.05} and e["market"]["value_now"] is True
    told = {s["key"]: [x["text"] for x in s["sentences"]] for s in e["narrative"]["es"]}
    assert e["narrative"]["level"] == "basic" and list(told) == ["home", "risks"] and len(told["home"]) >= 2
    assert told["risks"][-1] == "Falta la alineación oficial: cuando salga, lo volvemos a mirar."
    assert [why(soon, role="USER").status_code, why(soon, mode="shadow").status_code, why(soon, mode="off").status_code] == [404, 404, 404]
    started = why(KO + timedelta(minutes=20)).json()["data"]
    assert (started["started"], started["market"]["odds_now"], started["market"]["value_now"]) == (True, None, None)
    assert [x["text"] for x in started["narrative"]["es"][1]["sentences"]][-1] == "El partido empezó antes de que pudiéramos mirarlo con la alineación oficial."
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT + LATER)
    assert why(AT + LATER + timedelta(minutes=5)).status_code == 404, "one that was withdrawn is on no page"


# ── the contract for the pick's own sheet (C-19) ───────────────────────────────────────────────────────────────────────────────────────

def private(match: Match, monkeypatch: pytest.MonkeyPatch, path: str, *, at: datetime, mode: str = "shadow", role: str = "SUPER_ADMIN") -> Any:
    monkeypatch.setenv(job.SWITCH, mode)
    monkeypatch.setattr(idea_picks, "now", lambda: at)
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: match.db
    return TestClient(app, headers=SAME_SITE).get(f"/api/v1/admin/intelligence{path}")


def test_the_sheet_of_a_pick_tells_its_ten_answers_and_its_whole_life(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT + LATER)
    at = AT + LATER + timedelta(minutes=5)
    for path in ("/idea-picks", f"/matches/{match.fid}/idea-picks"):
        body = private(match, monkeypatch, path, at=at).json()["data"]
        found = {p["selection"]["market_key"]: p for p in body["picks"]["items"]}
        assert (body["contract"], body["catalogue"], body["projection"]) == ("C-19", cat.VERSION, "private") and body["front"] == [found["OU"]["id"]]
        assert (found["1X2"]["stands"], found["1X2"]["now"]["pays"], found["1X2"]["now"]["odds"], found["1X2"]["selection"]["odds"]) == ("retirado", False, 1.9, 2.05)
        assert [s["text"]["es"] for s in found["1X2"]["life"]] == ["Publicado, a la espera de la alineación oficial.", "Retirado: la cuota bajó a 1,90 y lo justo es 2,00."]
        assert (found["OU"]["stands"], found["OU"]["selection"]["figure"]["pct"], found["OU"]["now"]["pct"]) == ("a_la_espera", 62, 62)
        assert all(len(p["answers"]) == 10 and p["reasons"] for p in found.values())
    assert [(i["idea"]["key"], i["outcome"]) for i in body["reading"]["ideas"]] == [("superior", "pick"), ("superior", "sin_pick"), ("abierto", "pick"), ("cerrado", "sin_pick")]


def test_a_pick_of_any_day_is_found_by_its_number(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    """Its page opens with the number alone, and the list only goes a day and a half back."""
    match.run(AT)
    numbers, days_later = {r["idea"]: r["id"] for r in match.rows("idea_picks")}, KO + timedelta(days=5)
    assert private(match, monkeypatch, "/idea-picks", at=days_later).json()["data"]["picks"]["items"] == []
    of_the_match = private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=days_later).json()["data"]
    for number in numbers.values():
        found = private(match, monkeypatch, f"/idea-picks/{number}", at=days_later).json()["data"]
        assert found == of_the_match and number in [p["id"] for p in found["picks"]["items"]]
    assert {k: found["picks"]["items"][0]["match"]["competition"][k] for k in ("country", "flag_url")} == dict(zip(("country", "flag_url"), match.db.execute(
        "SELECT c.country, c.flag_url FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions c ON c.id = cs.competition_id "
        "WHERE f.id = %s", (match.fid,)).fetchone() or (), strict=True))
    assert private(match, monkeypatch, "/idea-picks/999", at=days_later).status_code == 404
    assert private(match, monkeypatch, f"/idea-picks/{numbers['abierto']}", at=days_later, mode="off").status_code == 404
    assert private(match, monkeypatch, f"/idea-picks/{numbers['abierto']}", at=days_later, role="USER").status_code == 403


def test_a_match_with_a_clear_reading_and_no_pick_says_why(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT)
    body = private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=AT + timedelta(minutes=5)).json()["data"]
    said = {(i["idea"]["key"], i["idea"]["side"]): i["why_text"] for i in body["reading"]["ideas"]}
    assert said["superior", "home"]["es"] == "Lectura clara, sin pick: la mejor cuota es 1,90 y lo justo es 2,00." and said["abierto", None] is None


def test_the_sheets_are_the_owner_s_alone_and_there_are_none_while_nothing_is_kept(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    at = AT + timedelta(minutes=5)
    assert private(match, monkeypatch, "/idea-picks", at=at, role="USER").status_code == 403
    assert private(match, monkeypatch, "/idea-picks", at=at, mode="off").status_code == 404
    assert private(match, monkeypatch, "/matches/999999999/idea-picks", at=at).status_code == 404


# ── the script that tries it on production, over a read only connection ──────────────────────────────────────────────

def test_the_script_reads_the_matches_ahead_and_the_ones_already_played(match: Match) -> None:
    ahead = tool._rows(match.db, tool.AHEAD_SQL, {"at": AT, "until": KO, "only": None, "limit": 60, "skip": 0})
    assert [r["id"] for r in ahead] == [match.fid] and tool._rows(match.db, tool.AHEAD_SQL, {"at": AT, "until": KO, "only": match.fid + 1, "limit": 60, "skip": 0}) == []
    seen = tool.over(match.db, ahead, AT)[0]
    assert {i["idea"]: i["outcome"] for i in seen["ideas"]} == {"superior:home": "pick", "superior:away": "sin_pick", "abierto": "pick", "cerrado": "sin_pick"}
    assert [len(p["content"]["answers"]) for p in seen["picks"]] == [10, 10] and all(p["unbacked"] == [] for p in seen["picks"]) and "score" not in seen
    assert match.rows("pick_readings") == [] and match.rows("idea_picks") == [], "it writes nothing"
    match.ends(2, 0)
    played = tool._rows(match.db, tool.PAST_SQL, {"since": KO - timedelta(days=1), "until": KO + timedelta(hours=1), "limit": 300, "skip": 0})
    match.houses.asked_at = KO - timedelta(minutes=20)
    past = tool.over(match.db, played, None)
    assert past[0]["score"] == [2, 0] and past[0]["read_at"] == (KO - tool.BEFORE).isoformat()
    assert [(r.idea, r.won, r.closing) for r in tool.simulated(past)] == [("superior:home", True, None), ("abierto", False, None)]
    assert "2-0" in tool.tell(past[0]) and tool.counted(past)["given"] == 2


def test_the_script_reads_the_picks_kept_as_the_protocol_does(match: Match) -> None:
    match.run(AT)
    asked = {"versions": [cat.VERSION], "since": AT - timedelta(days=1)}
    waiting = tool._rows(match.db, tool.KEPT_SQL, asked)
    assert tool.progress(waiting) == {"protocol": measure.PROTOCOL, "given": 2, "settled": 0, "with_close": 0, "days": 0, "needs": {"picks": [200, 400], "days": 21}}
    match.ends(2, 0)
    match.settle(KO + timedelta(hours=3))
    done = tool.settled(tool._rows(match.db, tool.KEPT_SQL, asked))
    assert [(r.idea, r.won, r.stood, r.odds, round(r.said, 2)) for r in done] == [("superior:home", True, True, 2.05, 0.5), ("abierto", False, True, 1.66, 0.62)]
    assert tool._rows(match.db, tool.KEPT_SQL, asked | {"since": AT + timedelta(days=1)}) == []


def state_again(match: Match, *, known_at: datetime, created_at: datetime, over: float) -> None:
    """A second pass of the forecasts says another figure of over and under 2.5 goals: of the moment it began, written when it ended."""
    for selection, p in (("Over", over), ("Under", 1 - over)):
        match.db.execute(
            "INSERT INTO models.match_forecasts (version, known_at, created_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, data_cutoff_ts, p_model, p, "
            "p_push, calibration, calibrator_id, basis, input_hash, code_version) SELECT version, %s, %s, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
            "%s, %s, %s, p_push, calibration, calibrator_id, basis, input_hash, code_version FROM models.match_forecasts "
            "WHERE fixture_id = %s AND market_key = 'OU' AND line = 2.5 AND selection = %s ORDER BY known_at DESC, id DESC LIMIT 1",
            (known_at, created_at, known_at, p, p, match.fid, selection))


def kept_when(match: Match, known_at: str, created_at: str) -> None:
    """The forecasts of the match as if they had been made and written at other moments: the table is append-only, and a test's are written by the clock of today."""
    match.db.execute("SET session_replication_role = replica")
    match.db.execute(f"UPDATE models.match_forecasts SET known_at = {known_at}, created_at = {created_at} WHERE fixture_id = %s", (match.fid,))
    match.db.execute("SET session_replication_role = DEFAULT")


def test_what_the_axis_is_closed_with_is_asked_of_the_picks_kept(match: Match, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    match.run(AT)
    for side in ("home", "away"):
        match.db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)",
                         (match.fid, side, seed.payload_hash, KO - criteria.NOTICE + timedelta(minutes=1)))
    late = criteria.of(match.db, since=AT - timedelta(days=1), at=KO)
    assert late["lineups"]["of"] == 0, "no pass comes round between them and the start"
    match.db.execute("DELETE FROM core.fixture_lineups WHERE fixture_id = %s", (match.fid,))
    for side in ("home", "away"):
        match.db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)",
                         (match.fid, side, seed.payload_hash, AT + LATER))
    unread = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER)
    assert unread["lineups"]["share"] == 0.0, "IA-653: a pick nobody looked at with them counts, whether or not a packet was built with them"
    match.packet(lined_up(), AT + LATER)
    missed = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER)
    assert missed["lineups"] == {"of": 2, "right": 0, "share": 0.0, "wrong": [str(r["id"]) for r in match.rows("idea_picks")]} and not missed["met"]
    match.run(AT + LATER + timedelta(minutes=5))
    whole = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER + timedelta(minutes=10))
    assert whole["met"] and {k: whole[k]["share"] for k in ("repeated", "page", "answers", "reasons", "lineups", "chronicle")} == {
        "repeated": 1.0, "page": 1.0, "answers": 1.0, "reasons": 1.0, "lineups": 1.0, "chronicle": None}, "there is no chronicle of this match to ask"
    assert (whole["picks"], whole["matches"], whole["page"]["of"]) == (2, 1, 2)
    kept_when(match, "known_at - interval '1 hour'", "known_at - interval '1 hour'")
    state_again(match, known_at=AT - timedelta(minutes=5), created_at=AT + timedelta(minutes=5), over=0.4)
    written_later = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER + timedelta(minutes=10))
    assert written_later["page"] == {"of": 2, "right": 2, "share": 1.0, "wrong": []}, "a forecast that was still being written is not what the page showed"
    kept_when(match, "known_at", "known_at")
    another = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER + timedelta(minutes=10))
    assert another["page"]["right"] == 1 and "/ 0.4000" in another["page"]["wrong"][0] and not another["met"], "one the page did show, and the pick did not say"

    def expects_the_contrary(conn: object, basis: object, *, preview: bool) -> ReadingNarrative:
        said = NarrativeSection(key="outlook", sentences=[NarrativeSentence(text="Lo más probable es la victoria de Liverpool: unas 5 de cada 10 veces.", refs=["P:forecast.1X2"])])
        return ReadingNarrative(version="user-narrative-v3", written_at=AT, data_at=AT, es=[said], en=[])

    monkeypatch.setattr(reading_service, "narrative_for", expects_the_contrary)
    parted = criteria.of(match.db, since=AT - timedelta(days=1), at=AT + LATER + timedelta(minutes=10))
    assert parted["chronicle"]["of"] == 2 and len(parted["chronicle"]["wrong"]) == 1 and "superior:home" in parted["chronicle"]["wrong"][0] and not parted["met"]
    assert criteria.of(match.db, since=AT + timedelta(days=1), at=AT)["met"] is False, "with no pick there is nothing met"
