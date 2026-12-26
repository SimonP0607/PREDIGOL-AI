"""RP-10.2 (IA-236) over the real application and a migrated database: ``POST /api/v1/matches/{id}/reader-odds``.

The prices of an invented match (``tests.reader_odds_cases``: nothing there imports the code) are seeded the way production makes them - a RAW
``/odds`` body read by the real extractor into ``market.odds_quotes``, and the ask of the capture - and a reader asks the route:

    the hundred   the server and the hand formulas agree on the hundred cases (the criterion of the plan), lines with the stake back included,
                  and the sheet of the owner's document is, row by row, what the server answers
    one figure    the fair odds of the comparator are the ones the board of prices (C-14) shows the same reader, selection by selection
    the door      off by default; needs the board's switch too; ``/auth/me`` says it; signed in, same site, 30 a minute per account;
                  403 for a reader in «solo fútbol»
    the reader    what is sent is checked and never repeated; nothing is written to any table and no log line carries the odds or the house
    the clock     after the kick-off, or for a match that is not scheduled, nothing is compared
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

import fbi.api.app as app_module
from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.api.limits import SlidingWindow
from fbi.api.routers import reader_odds as route
from fbi.api.security import optional_principal
from fbi.api.switches import MARKET_PROBS, READER_ODDS
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.customer import wellbeing
from fbi.odds.quote_extract import run_extraction
from fbi.storage.payload_store import PayloadStore
from tests import reader_odds_cases as rc
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, principal
from tests.integration.test_odds_quotes_extract import add_fixture, add_payload

pytestmark = pytest.mark.integration

KO = datetime(2031, 3, 8, 20, 0, tzinfo=UTC)
NOW = KO - timedelta(hours=6)
SEEN = KO - timedelta(hours=10)
PID = 936100
DOC = Path(__file__).resolve().parents[2] / "docs" / "owner" / "IA_236_COMPARADOR_CUOTA_LECTOR.md"
SHEET_FROM, SHEET_TO = "<!-- hoja:inicio -->", "<!-- hoja:fin -->"
WRITE_SHEET = "FBI_WRITE_READER_ODDS_SHEET"
"""Set to 1 to rewrite the sheet of the owner's document with what the server answers now, instead of comparing."""


def client(db: psycopg.Connection[Any], role: str = "USER", user_id: int = 1) -> TestClient:
    app = create_app()
    who = principal(role, user_id=user_id)
    app.dependency_overrides[optional_principal] = lambda: who
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def seeded(db: psycopg.Connection[Any], seed: Seed, root: Path, *, kickoff: datetime = KO, pid: int = PID) -> int:
    """The match and its prices: the provider's body in RAW, read by the extractor, and the ask that brought it."""
    fixture_id = add_fixture(db, seed, pid, kickoff)
    seen = kickoff - (KO - SEEN)
    payload = add_payload(db, seed, PayloadStore(root), rc.body(pid, kickoff.isoformat(), (kickoff - timedelta(days=1)).isoformat()),
                          fixture=pid, fetched_at=seen)
    report = run_extraction(db, root, commit=False, limit=50, since=kickoff - timedelta(days=5), until=kickoff)
    assert report.payloads_ok >= 1, report.as_dict()
    db.execute("INSERT INTO market.odds_asks (provider_fixture_id, asked_at, minutes_to_ko, window_minutes, results, quotes, payload_hash) "
               "VALUES (%s, %s, %s, NULL, 1, 0, %s)", (pid, seen, int((kickoff - seen).total_seconds() // 60), payload))
    return fixture_id


@pytest.fixture()
def match(db: psycopg.Connection[Any], seed: Seed, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    """The invented match six hours before its kick-off, both switches on and a limit no test of the figures reaches."""
    monkeypatch.setenv(READER_ODDS, "1")
    monkeypatch.setenv(MARKET_PROBS, "1")
    monkeypatch.delenv("FBI_WELLBEING", raising=False)
    monkeypatch.setattr(route, "LIMIT", SlidingWindow(per_window=100_000, window_s=60.0))
    fixture_id = seeded(db, seed, tmp_path)
    set_clock(FrozenClock(NOW))
    yield fixture_id
    set_clock(SystemClock())


def url(fixture_id: int) -> str:
    return f"/api/v1/matches/{fixture_id}/reader-odds"


def compare(c: TestClient, fixture_id: int, case: rc.Case) -> dict[str, Any]:
    r = c.post(url(fixture_id), json=case.request)
    assert r.status_code == 200, (case.n, r.status_code, r.text[:300])
    envelope = r.json()
    assert envelope["status"] == "ok"
    data: dict[str, Any] = envelope["data"]
    return data


# ── the hundred cases ───────────────────────────────────────────────────────────────────────────────────


def test_the_server_and_the_formulas_agree_on_the_hundred_cases(db: psycopg.Connection[Any], match: int) -> None:
    c = client(db)
    cases = rc.cases()
    assert len(cases) == 100
    wrong = {case.n: found for case in cases if (found := rc.differences(case, compare(c, match, case)))}
    assert not wrong, wrong


def test_a_line_with_the_stake_back_is_compared_like_any_other_with_its_own_consensus(db: psycopg.Connection[Any], match: int) -> None:
    """Asian handicap -1 (the stake back when the home side wins by one): the away row the provider writes «Away -1» is the away side at +1,
    and its fair odds come from the three houses that price both sides."""
    c = client(db)
    home = compare(c, match, rc.judge(0, rc.AH, "Home", -1.0, 3.07, "Betplay"))
    away = compare(c, match, rc.judge(0, rc.AH, "Away", 1.0, 1.43, "Betplay"))
    assert home["books"] == away["books"] == 3 and home["house"] == away["house"] == "cotizada"
    assert home["fair_probability"] + away["fair_probability"] == pytest.approx(1.0, abs=0.0001), "the two sides of a line share it out"
    assert home["fair_odds"] == pytest.approx(rc.break_even("asian_handicap", "Home", -1.0), rel=0.03), (
        "near its break-even odds: the houses print two decimals and these lay their margin in equal parts")
    assert compare(c, match, rc.judge(0, rc.AH, "Away", -1.0, 1.43, None))["reference"] == "sin_dato", "away -1 is another line, and nobody prices it"


# ── one figure with the board of prices ────────────────────────────────────────────────────────────────────────────


def test_the_fair_odds_are_the_ones_the_board_of_prices_shows_the_same_reader(db: psycopg.Connection[Any], match: int) -> None:
    c = client(db)
    board = c.get(f"/api/v1/matches/{match}/market-probs")
    assert board.status_code == 200, board.text[:300]
    seen = with_fair = 0
    for market in board.json()["data"]["markets"]["items"]:
        for s in market["selections"]:
            got = compare(c, match, rc.judge(0, market["key"], s["selection"], s["line"], 2.0, None))
            implied = s["implied"]
            seen += 1
            if "value" not in implied:
                assert got["reference"] == "sin_dato" and got["fair_odds"] is None, (market["key"], s)
                continue
            fair = implied.get("fair_odds")
            assert got["fair_odds"] == fair, (market["key"], s["selection"], s["line"])
            if fair is None:
                assert got["reference"] == "insuficiente" and implied["books"] < 3
            else:
                with_fair += 1
                assert got["fair_probability"] == implied["value"] and got["reference_age_minutes"] == implied["age_minutes"]
            assert got["books"] == implied["books"]
            assert datetime.fromisoformat(got["reference_as_of"].replace("Z", "+00:00")) == \
                datetime.fromisoformat(implied["as_of"].replace("Z", "+00:00")) == SEEN
    assert seen == len(rc.board()) == 30 and with_fair == 25, "every selection the board shows was compared"


# ── the sheet of the owner's document ────────────────────────────────────────────────────────────────────────────

MARKETS = {"result_1x2.FT.match": "1X2", rc.OU: "Goles", rc.AH: "Hándicap asiático", "result_double_chance.FT.match": "Doble oportunidad",
           "result_draw_no_bet.FT.match": "Empate no apuesta", "goals_btts.FT.match": "Ambos marcan", rc.CORNERS_DC: "Córners, doble oportunidad",
           "corners_over_under.FT.match": "Córners"}
SELECTIONS = {"Home": "Local", "Draw": "Empate", "Away": "Visitante", "Over": "Más de", "Under": "Menos de", "Yes": "Sí", "No": "No"}


def _es(x: float | None, decimals: int) -> str:
    return "—" if x is None else f"{x:.{decimals}f}".replace(".", ",")


def _selection(case: rc.Case) -> str:
    name = SELECTIONS.get(case.selection, case.selection)
    if case.market in (rc.OU, "corners_over_under.FT.match"):
        return f"{name} {_es(case.line, 2).rstrip('0').rstrip(',')}"
    if case.market == rc.AH:
        return f"{name} {'+' if case.line > 0 else ''}{_es(case.line, 2).rstrip('0').rstrip(',')}"
    return name


def sheet_row(case: rc.Case, got: dict[str, Any]) -> str:
    """One line of the sheet: the case, what the definitions give and what the server answered, figure by figure."""
    pairs = (("implied_probability", case.implied, 4), ("fair_odds", case.fair_odds, 3), ("distance_pct", case.distance, 2),
             ("margin_points", case.margin, 2))
    figures = " | ".join(f"{_es(want, d)} · {_es(got[name], d)}" for name, want, d in pairs)
    agree = "sí" if not rc.differences(case, got) else "NO"
    said = got["reference"] if got["status"] == "ok" else got["status"]
    return (f"| {case.n} | {MARKETS[case.market]} | {_selection(case)}{' ↺' if case.refund else ''} | {_es(case.odds, 2)} | "
            f"{(case.house or '—').strip()} → {got['house']} | {got['books']} | {figures} | {said}{', atípica' if got['atypical'] else ''} | {agree} |")


SHEET_HEAD = ("| N.º | Mercado | Selección | Cuota del lector | Casa → estado | Casas | Implícita | Cuota justa | Distancia (%) | Margen (pts) | "
              "Referencia | ¿Coinciden? |\n|---|---|---|---|---|---|---|---|---|---|---|---|")


def test_the_sheet_of_the_owners_document_is_what_the_server_answers(db: psycopg.Connection[Any], match: int) -> None:
    """The sheet of the hundred cases (the closing evidence of RP-10.2) is not a copy that ages: each row is rebuilt from the route's answer
    and must be the row of the document. ``FBI_WRITE_READER_ODDS_SHEET=1`` rewrites it."""
    c = client(db)
    rows = [sheet_row(case, compare(c, match, case)) for case in rc.cases()]
    assert all(row.endswith("| sí |") for row in rows)
    sheet = "\n".join([SHEET_HEAD, *rows])
    text = DOC.read_text(encoding="utf-8")
    before, rest = text.split(SHEET_FROM)
    _, after = rest.split(SHEET_TO)
    if os.environ.get(WRITE_SHEET) == "1":
        DOC.write_text(f"{before}{SHEET_FROM}\n{sheet}\n{SHEET_TO}{after}", encoding="utf-8")
        return
    assert text == f"{before}{SHEET_FROM}\n{sheet}\n{SHEET_TO}{after}", (
        f"the sheet of {DOC.name} is not what the server answers: rewrite it with {WRITE_SHEET}=1")
    assert "**100 de 100**" in text


# ── the door ─────────────────────────────────────────────────────────────────────────────────────────


def test_off_by_default_and_only_with_the_board_open(db: psycopg.Connection[Any], match: int, monkeypatch: pytest.MonkeyPatch) -> None:
    c = client(db)
    case = rc.cases()[0]
    assert c.post(url(match), json=case.request).status_code == 200 and c.get("/api/v1/auth/me").json()["reader_odds"] is True
    for own, boards in ((None, "1"), ("0", "1"), ("maybe", "1"), ("1", None), ("1", "0")):
        for name, value in ((READER_ODDS, own), (MARKET_PROBS, boards)):
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        off = c.post(url(match), json=case.request)
        assert off.status_code == 404 and off.json()["error"]["code"] == "not_found", (own, boards)
        assert c.get("/api/v1/auth/me").json()["reader_odds"] is False, (own, boards)
        assert c.post(url(match), json={"anything": 1}).status_code == 404, "off: not even what was sent is looked at"


def test_signed_in_same_site_an_existing_match_and_thirty_a_minute_for_each_account(db: psycopg.Connection[Any], match: int,
                                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    case = rc.cases()[0]
    anonymous = TestClient(create_app(), headers=SAME_SITE)
    assert anonymous.post(url(match), json=case.request).status_code == 401
    c = client(db)
    assert c.post(url(match), json=case.request, headers={"x-requested-with": ""}).status_code == 403, "a POST from another site"
    gone = c.post(url(scalar(db.execute("SELECT max(id) FROM core.fixtures")) + 1000), json=case.request)
    assert gone.status_code == 404 and gone.json()["error"]["code"] == "not_found"
    assert c.get(url(match)).status_code == 405, "no GET: the odds would travel in the address"

    monkeypatch.setattr(route, "LIMIT", SlidingWindow(per_window=30, window_s=60.0))
    for _ in range(30):
        assert c.post(url(match), json=case.request).status_code == 200
    stopped = c.post(url(match), json=case.request)
    assert stopped.status_code == 429 and stopped.json()["error"]["code"] == "rate_limited" and stopped.headers["retry-after"] == "30"
    assert client(db, user_id=2).post(url(match), json=case.request).status_code == 200, "the limit is each account's"


def test_a_reader_who_chose_to_see_no_price_gets_none_here(db: psycopg.Connection[Any], match: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """«Solo fútbol» (PM-14-07): the call is a price, so the product's own guard answers 403 before the comparator is reached."""
    c = client(db)
    case = rc.cases()[0]
    monkeypatch.setenv("FBI_WELLBEING", "1")
    assert c.post(url(match), json=case.request).status_code == 200, "a reader who chose nothing is not stopped"
    monkeypatch.setattr(wellbeing, "read", lambda conn, user_id: wellbeing.Wellbeing(football_only=True))
    stopped = c.post(url(match), json=case.request)
    assert stopped.status_code == 403 and stopped.json()["error"]["code"] == "wellbeing_active"


# ── the reader's own figure ───────────────────────────────────────────────────────────────────────────────────

MINE = {"market": rc.OU, "selection": "Over", "line": 2.5, "odds": 3.1731, "house": "Betplay"}
"""Odds no price of the board has, and a house: neither may come back or be kept."""


def test_what_the_reader_sends_is_checked_and_never_repeated(db: psycopg.Connection[Any], match: int) -> None:
    c = client(db)
    for bad in ({**MINE, "odds": "tres"}, {**MINE, "odds": 0}, {**MINE, "odds": -3.1731}, {k: v for k, v in MINE.items() if k != "odds"},
                {**MINE, "market": "Goals Over/Under"}, {**MINE, "line": "dos"}, {**MINE, "selection": ""}, {**MINE, "house": "x" * 61},
                {**MINE, "user_id": 9}, {**MINE, "save": True}):
        r = c.post(url(match), json=bad)
        assert r.status_code == 422 and r.json()["error"]["code"] == "invalid", (bad, r.status_code)
        assert "3.1731" not in r.text and "Betplay" not in r.text and "tres" not in r.text, "the problem names the field, never the value"
    r = c.post(url(match), json=MINE)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert "3.1731" not in r.text and "Betplay" not in r.text and "etplay" not in r.text.lower()
    data = r.json()["data"]
    assert data["house"] == "cotizada" and data["implied_probability"] == round(1 / 3.1731, 4)
    assert set(data) == {"version", "status", "reference", "house", "implied_probability", "fair_probability", "fair_odds", "distance_pct",
                         "margin_points", "atypical", "books", "reference_as_of", "reference_age_minutes", "note_es", "note_en"}
    assert data["atypical"] is True, "3.17 on a selection whose fair odds are about 2.02: an outlier to check, with its figures"


class _Recorder:
    """The API's own logger, recorded directly: every call with its level, its event and its fields. ``structlog``'s ``capture_logs`` depends
    on the process-wide configuration, which an earlier test of the same worker may have changed (a cached logger, a raised level)."""

    def __init__(self) -> None:
        self.seen: list[dict[str, Any]] = []

    def __getattr__(self, level: str) -> Any:
        def emit(event: str, **fields: Any) -> None:
            self.seen.append({"event": event, "log_level": level, **fields})
        return emit


def test_nothing_is_written_and_no_log_line_carries_the_odds_or_the_house(db: psycopg.Connection[Any], match: int,
                                                                          monkeypatch: pytest.MonkeyPatch,
                                                                          capfd: pytest.CaptureFixture[str]) -> None:
    """Every table of the database, in the transaction the route runs in: not one row inserted, updated or deleted by a hundred and two calls.
    And the log of those calls holds the method, the path and the status - never what the reader sent: the API's logger is recorded call by
    call, and whatever any other logger printed is read from the process's own output."""
    c = client(db)
    counted = ("SELECT coalesce(sum(n_tup_ins + n_tup_upd + n_tup_del), 0) FROM pg_stat_xact_all_tables "
               "WHERE schemaname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')")
    before = scalar(db.execute(counted))
    log = _Recorder()
    monkeypatch.setattr(app_module, "log", log)
    capfd.readouterr()
    assert c.post(url(match), json=MINE).status_code == 200
    for case in rc.cases():
        compare(c, match, case)
    assert c.post(url(match), json={**MINE, "odds": "3.1731x"}).status_code == 422
    printed = capfd.readouterr()
    assert scalar(db.execute(counted)) == before, "the comparator wrote a row"
    assert before > 0, "the count sees this transaction: the seeded prices are in it"
    assert len(log.seen) == 102 and {e["event"] for e in log.seen} == {"api.request"} and {e["log_level"] for e in log.seen} == {"info"}
    assert {e["path"] for e in log.seen} == {url(match)} and sorted({e["status"] for e in log.seen}) == [200, 422]
    assert all(set(e) == {"event", "log_level", "method", "path", "status", "ms", "request_id"} for e in log.seen), log.seen[0]
    everything = repr(log.seen) + printed.out + printed.err
    for sent in ("3.1731", "Betplay", "BETPLAY", "Rush Bet", "Casa Inventada", "1000.5"):
        assert sent not in everything, sent


# ── the clock ─────────────────────────────────────────────────────────────────────────────────────────


def test_after_the_kick_off_or_for_a_match_that_is_not_scheduled_nothing_is_compared(db: psycopg.Connection[Any], match: int) -> None:
    c = client(db)
    case = rc.cases()[0]
    assert compare(c, match, case)["reference"] == "suficiente"
    for at in (KO, KO + timedelta(minutes=50)):
        set_clock(FrozenClock(at))
        late = compare(c, match, case)
        assert late["reference"] == "fuera_de_plazo" and late["status"] == "ok", at
        assert late["fair_odds"] is None and late["fair_probability"] is None and late["distance_pct"] is None
        assert late["margin_points"] is None and late["books"] == 0 and late["reference_as_of"] is None
        assert late["implied_probability"] == round(1 / case.odds, 4) and "saque" in late["note_es"]
    set_clock(FrozenClock(KO - timedelta(seconds=1)))
    assert compare(c, match, case)["reference"] == "suficiente", "until the kick-off itself"
    set_clock(FrozenClock(NOW))
    db.execute("UPDATE core.fixtures SET status_short = 'PST', status_group = 'postponed' WHERE id = %s", (match,))
    assert compare(c, match, case)["reference"] == "fuera_de_plazo", "postponed: its prices are from before"


def test_the_route_is_in_the_document_of_the_api_with_its_answer(db: psycopg.Connection[Any]) -> None:
    spec = create_app().openapi()
    op = spec["paths"]["/api/v1/matches/{fixture_id}/reader-odds"]
    assert set(op) == {"post"}
    assert re.search(r"ReaderOddsIn", str(op["post"]["requestBody"])) and "ReaderOddsComparison" in str(op["post"]["responses"]["200"])
