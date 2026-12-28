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
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.contracts.intelligence.base import Probability
from fbi.api.services import forecast as forecast_service
from fbi.api.services import market_probs
from fbi.api.switches import READER_LINES
from fbi.market import in_force
from fbi.odds.quote_current import CurrentBook, CurrentQuote, InForce
from fbi.picks.ideas import job, reviews, store
from fbi.picks.ideas import sheet as sheet_module
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_reading_api import match_with_forecast
from tests.integration.test_user_narrative import history
from tests.unit.idea_matches import league_match, met

pytestmark = pytest.mark.integration

LATER = timedelta(hours=2)
Odds = dict[tuple[str, str], tuple[str, str, str]]
USUAL: Odds = {("1X2", "Home"): ("2.05", "2.00", "1.95"), ("1X2", "Draw"): ("3.70", "3.60", "3.60"), ("1X2", "Away"): ("4.00", "3.90", "3.80"),
               ("OU", "Over"): ("1.66", "1.62", "1.60"), ("OU", "Under"): ("2.40", "2.35", "2.30")}
"""What three houses pay: the home win at 2,05 with the page at 50 %, over 2.5 goals at 1,66 with it at 62 %."""
BETS = {"1X2": (1, "result", "one_x_two", False, "0"), "OU": (5, "goals", "over_under", True, "2.5")}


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
                         market_key=m, provider_name="", selection=s, line=Decimal(BETS[m][4]), odds=Decimal(o), captured_at=AT - timedelta(hours=9), since=AT - timedelta(hours=9))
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


@pytest.fixture()
def match(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "1")
    monkeypatch.setenv(READER_LINES, "off")
    monkeypatch.setattr(job, "_looked", {})
    houses = Houses()
    monkeypatch.setattr(in_force, "book", houses.book)
    fid = match_with_forecast(world)
    history(db, seed)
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
        assert len(p["content"]["answers"]) == 10 and 4 <= len(p["content"]["text"]["es"]) <= 6 and p["content"]["against"] == []
    reading = match.rows("pick_readings")[0]
    assert reading["outcome"] == "pick" and [i["idea"] for i in reading["ideas"]] == ["superior:home", "superior:away", "abierto", "cerrado"]
    assert {p["reading_id"] for p in picks.values()} == {reading["id"]}
    assert match.life() == {"superior:home": [("publicado", "pase", None)], "abierto": [("publicado", "pase", None)]}
    assert int(scalar(match.db.execute("SELECT count(*) FROM picks.picks"))) == 0, "the method of before is not touched"


def test_a_look_that_finds_nothing_new_writes_nothing(match: Match) -> None:
    match.run(AT)
    report = match.run(AT + LATER)
    assert report.looked == 1 and report.rows == 0
    assert len(match.rows("pick_readings")) == 1 and len(match.rows("idea_pick_events")) == 2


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
    lined_up = packet()
    lined_up["lineups"] = {"confirmed": True, "home": {"starters": [7, *range(100, 110)]}, "away": {"starters": list(range(200, 211))}}
    match.packet(lined_up, AT + LATER)
    match.run(AT + LATER + timedelta(minutes=5))
    match.run(AT + LATER + timedelta(minutes=20))
    assert match.life() == {n: [("publicado", "pase", None), ("confirmado", "alineacion", None)] for n in ("superior:home", "abierto")}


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

    def ends(home: int, away: int) -> None:
        match.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (match.fid,))
        match.db.execute("DELETE FROM core.fixture_results WHERE fixture_id = %s", (match.fid,))
        match.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)", (match.fid, home, away, KO + timedelta(hours=2)))

    ends(2, 0)
    for hours in (3, 4):
        job.run_pass(match.db, at=KO + timedelta(hours=hours), code_version="test", fixture_ids=[], commit=False)
    names = {r["id"]: r["idea"] for r in match.rows("idea_picks")}
    found = {names[r["pick_id"]]: r for r in match.rows("idea_pick_results")}
    assert len(match.rows("idea_pick_results")) == 2 and {n: (r["status"], str(r["profit_units"])) for n, r in found.items()} == {
        "superior:home": ("win", "1.0500"), "abierto": ("loss", "-1.0000")}
    assert float(found["superior:home"]["closing_fair"]) == 0.53 and found["superior:home"]["detail"]["clv"] == pytest.approx(2.05 * 0.53 - 1)
    ends(2, 1)
    job.run_pass(match.db, at=KO + timedelta(hours=5), code_version="test", fixture_ids=[], commit=False)
    last = [(names[r["pick_id"]], r["status"]) for r in match.rows("idea_pick_results")]
    assert last == [("superior:home", "win"), ("abierto", "loss"), ("abierto", "win")], "what was said before stays, and the last one stands"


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
    assert job.due(match.db, AT + timedelta(hours=1)) == [], "a match of tomorrow, four hours later at the soonest"
    assert job.due(match.db, AT + timedelta(hours=4)) == [match.fid]
    assert job.due(match.db, KO - timedelta(hours=2)) == [match.fid]
    match.run(KO - timedelta(hours=2))
    assert job.due(match.db, KO - timedelta(hours=2) + timedelta(minutes=15)) == [match.fid], "in its last three hours, on every pass"
    assert job.due(match.db, KO + timedelta(minutes=1)) == [] and job.due(match.db, KO - timedelta(hours=49)) == []


@pytest.mark.parametrize(("word", "is_"), [("", "off"), ("off", "off"), ("1", "off"), ("shadow", "shadow"), (" ON ", "on")])
def test_the_switch(word: str, is_: str) -> None:
    assert job.mode({job.SWITCH: word} if word else {}) == is_


def test_a_pick_of_a_number_that_is_not_in_its_data_is_not_given(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    real: Callable[..., dict[str, Any]] = job.answers.content

    def wrong(*a: Any, **k: Any) -> dict[str, Any]:
        kept = copy.deepcopy(real(*a, **k))
        kept["text"]["es"][0] = "Vemos superior al local: ganó 77 partidos."
        return kept
    monkeypatch.setattr(job.answers, "content", wrong)
    report = match.run(AT)
    assert report.given == 0 and len(report.unbacked) == 2 and report.unbacked[0].endswith(":77") and match.rows("idea_picks") == []


def test_what_is_kept_of_an_event_is_what_the_next_look_compares_with(match: Match) -> None:
    match.run(AT)
    held = store.held(match.db, match.fid)
    assert {h.idea: (h.event, h.stands, h.with_lineups, h.detail["who_plays"]) for h in held} == {
        "superior:home": ("publicado", True, False, []), "abierto": ("publicado", True, False, [])}
    seen = job.look(match.db, match.fid, at=AT, priced=True)
    assert seen is not None and [reviews.review(h, seen.choices, seen.sheet, seen.board, at=AT) for h in held] == [None, None]
