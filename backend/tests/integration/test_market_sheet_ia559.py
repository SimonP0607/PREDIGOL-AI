"""IA-559 on a real database (the owner's sixth axis): the sheet of a match is read from what the pipeline already stored - the goal model's
seven rows, the houses' consensus the calibrators read, the champions in force, the families' forecasts - and from the prices in force, and
states every line of the ladder whether a house prices it or not. It writes nothing."""

# ruff: noqa: F811  (pytest fixtures imported from test_match_forecast are used by name as parameters)
from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_market_sheet as report

import fbi.api.services.market_sheet as ms
from fbi.api.problem import ApiError
from fbi.familylevel import match_job, squad
from fbi.forecasting import score_matrix as sm
from fbi.market import sheet as s
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from fbi.odds.quote_taxonomy import sync_definitions
from tests.integration.test_match_forecast import AT, CUT, World, world  # noqa: F401

from .test_decision_v2_replay import writes
from .test_single_figure_parity import LA, LH, RHO, predict_from_matrix

pytestmark = pytest.mark.integration

PRICED_AT = AT - timedelta(minutes=30)
HOUSES = (901, 902, 903)


def champion(w: World, market: str, model: str, params: dict[str, float], *, ece: float, n: int) -> None:
    """A champion with the walk-forward figures a real fit carries (``intel.calibration.WalkForward.as_json``)."""
    known = AT - timedelta(days=3)
    row = w.db.execute(
        "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) "
        "VALUES (%s, %s, 'logit2', 'test', %s, %s, %s, 500, 'h', %s, '{}'::jsonb) RETURNING id",
        (market, model, Jsonb(params), known, known, Jsonb({"logloss_cal": 0.66, "ece_cal": ece, "n": n}))).fetchone()
    assert row is not None
    w.db.execute(
        "INSERT INTO intel.promotions (at, entity, market_key, model_name, entity_id, from_role, to_role, gate_version, criteria, reason, "
        "decided_by) VALUES (%s, 'calibrator', %s, %s, %s, NULL, 'CHAMPION', 'calib-gate-v1', '{}'::jsonb, 'test', 'system')",
        (AT - timedelta(days=2), market, model, row[0]))


def quote(house: int, bet: int, family: str, kind: str, key: str | None, selection: str, line: str, odds: str) -> CurrentQuote:
    return CurrentQuote(bookmaker_id=house, bookmaker=f"Casa {house}", bet_id=bet, family=family, period="FT", subject="match", kind=kind,
                        has_line=kind != "one_x_two", market_key=key, provider_name=key or f"bet {bet}", selection=selection,
                        line=Decimal(line), odds=Decimal(odds), captured_at=PRICED_AT, since=PRICED_AT)


def book(fid: int) -> CurrentBook:
    """Three houses on the result and on «más/menos de 2,5»; two on the corners at 9,5; one on a penalty missed (never offered)."""
    quotes: list[CurrentQuote] = []
    for n, house in enumerate(HOUSES):
        for sel, odds in (("Home", ("2.05", "2.10", "2.08")), ("Draw", ("3.60", "3.50", "3.55")), ("Away", ("3.80", "3.75", "3.70"))):
            quotes.append(quote(house, 1, "result", "one_x_two", "1X2", sel, "0", odds[n]))
        for sel, odds in (("Over", ("1.90", "1.92", "1.95")), ("Under", ("1.95", "1.93", "1.90"))):
            quotes.append(quote(house, 5, "goals", "over_under", "OU", sel, "2.5", odds[n]))
    for house in HOUSES[:2]:
        quotes += [quote(house, 45, "corners", "over_under", None, "Over", "9.5", "1.85"),
                   quote(house, 45, "corners", "over_under", None, "Under", "9.5", "1.95")]
    quotes.append(quote(HOUSES[0], 100, "special", "both_teams_score", None, "Yes", "0", "7.50"))
    return CurrentBook(fixture_id=fid, kickoff_at=AT, in_force=None, quotes=tuple(quotes))  # type: ignore[arg-type]


FAMILY_SQL = (
    "INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, "
    "data_cutoff_ts, p_model, p, p_push, calibration, basis, input_hash, code_version) "
    "VALUES ('family-v1', %s, %s, %s, %s, %s, %s, 'nb2', %s, %s, %s, %s, 0, 'UNCALIBRATED', 'no_champion', 'h', 'test')")


def scene(w: World, monkeypatch: pytest.MonkeyPatch) -> int:
    """A match the goal model forecast before any line was quoted beyond its own (Dixon-Coles: the seven rows, two totals and two
    handicaps), a champion of the result and one of the goals with their measured error, the consensus the calibrators read, the families'
    corners at 9,5 and yellow cards at 2,5, and the prices of ``book``."""
    fid = w.fixture()
    predict_from_matrix(w, fid)
    champion(w, "1X2", "dixon_coles", {"a": 0.0, "b": 0.6, "c": 0.4}, ece=0.012, n=5641)
    champion(w, "OU", "dixon_coles", {"a": 0.0, "b": 0.5, "c": 0.5}, ece=0.0034, n=27479)
    w.consensus(fid, "1X2", "0", {"Home": 0.47, "Draw": 0.27, "Away": 0.26}, as_of=AT - timedelta(minutes=40))
    w.consensus(fid, "OU", "2.5", {"Over": 0.52, "Under": 0.48}, as_of=AT - timedelta(minutes=40))
    w.db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive, line_is_signed) VALUES "
                 "('CORNERS_OU', 'Corners', 2, true, true, false), ('YELLOW_OU', 'Yellow cards', 2, true, true, false) ON CONFLICT DO NOTHING")
    for family, key, line, over in (("CORNERS", "CORNERS_OU", "9.5", "0.52"), ("YELLOW", "YELLOW_OU", "2.5", "0.80")):
        for sel, p in (("Over", Decimal(over)), ("Under", 1 - Decimal(over))):
            w.db.execute(FAMILY_SQL, (AT - timedelta(hours=2), fid, family, key, sel, Decimal(line), w.version["poisson"], CUT, p, p))
    monkeypatch.setattr(ms, "book_in_force", lambda conn, fixture_id, **_: book(fixture_id) if fixture_id == fid else None)
    return fid


def by_key(found: ms.Sheet) -> dict[tuple[str, str, Decimal], s.Row]:
    return {(r.unit, r.selection, r.line): r for r in found.rows}


def test_the_sheet_states_every_line_priced_or_not_and_writes_nothing(db: psycopg.Connection[Any], world: World,
                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    before = writes(db)
    found = ms.build(db, fid, at=AT)
    assert writes(db) == before, "the sheet wrote nothing"
    rows = by_key(found)
    assert (found.version, found.data_fit, found.goal_models) == ("sheet-v1", True, ("dixon_coles",))

    # the result: three houses, a champion, the catalogue holds it evaluable - eligible, with the champion's own measured error
    home = rows[("1X2", "Home", Decimal("0.00"))]
    assert home.price is not None and (home.price.best_odds, home.price.books, home.price.market_books, home.price.age_minutes) == (2.10, 3, 3, 30)
    assert home.estimate is not None and home.estimate.sealed and (home.estimate.error, home.estimate.error_n) == (0.012, 5641)
    assert home.verdict.eligible and home.verdict.klass == s.ELIGIBLE and home.state == "evaluable"
    assert home.price.p_market is not None and 0.45 < home.price.p_market < home.price.p_implied
    cautious = min(home.estimate.win, home.price.p_market) - 0.012
    assert home.min_odds == round(1 / cautious, 3) and home.own_odds == round(1 / home.estimate.win, 3)

    # every line of the ladder, though the model stored two totals and two handicaps: the rest comes from its own matrix
    matrix = sm.derive(sm.build(sm.Params(LH, LA, RHO, "dixon_coles", None)), ou_lines=ms.OU_LADDER)
    for line in ms.OU_LADDER:
        over = rows[("OU", "Over", line.quantize(Decimal("0.01")))]
        assert over.estimate is not None and over.estimate.win_model == pytest.approx(matrix[("OU", "Over", line)].win, abs=2e-5), line
    far = rows[("OU", "Over", Decimal("6.50"))]
    assert far.price is None and far.estimate is not None and (far.estimate.sealed, far.estimate.basis, far.estimate.source) == (
        False, "needs_price", "matrix")
    assert (far.verdict.klass, far.verdict.why, far.min_odds) == (s.WITH_DATA, s.WHY_UNSEALED, None), "no measured error: no lowest odds"
    assert far.own_odds == round(1 / far.estimate.win, 3) and s.RISK_FROM_MATRIX in far.risks
    assert {line for (unit, sel, line) in rows if unit == "AH" and sel == "Home"} >= {x.quantize(Decimal("0.01")) for x in ms.AH_LADDER}
    assert rows[("OU_HOME", "Over", Decimal("1.50"))].verdict.klass == s.WITH_DATA

    # an event of the result that no house prices: the 1X2's figure and its error - calibrated, without a price in our houses
    dnb = rows[("DNB", "Home", Decimal("0.00"))]
    assert dnb.estimate is not None and dnb.estimate.sealed and dnb.estimate.error == 0.012 and dnb.estimate.push > 0
    assert (dnb.verdict.klass, dnb.verdict.why) == (s.CALIBRATED, s.WHY_NO_PRICE)
    assert dnb.own_odds == round((1 - dnb.estimate.push) / dnb.estimate.win, 3) and s.RISK_PUSH in dnb.risks

    # the families: the corners priced by two houses and not signed; the yellow cards, a signed line no house of ours prices
    corners = rows[("CORNERS_OU", "Over", Decimal("9.50"))]
    assert corners.price is not None and corners.price.books == 2 and corners.estimate is not None and not corners.estimate.sealed
    assert (corners.verdict.klass, corners.verdict.passed) == (s.WITH_DATA, frozenset({s.AVAILABLE, s.WITH_DATA}))
    yellow = rows[("YELLOW_OU", "Over", Decimal("2.50"))]
    assert yellow.price is None and yellow.estimate is not None and yellow.estimate.sealed and yellow.estimate.basis == "verified"
    assert (yellow.verdict.klass, yellow.verdict.why, yellow.own_odds) == (s.CALIBRATED, s.WHY_NO_PRICE, 1.25)

    # a market that can never be evaluated: listed, never classed above 6
    missed = next(r for r in found.rows if r.unit == "bet_100")
    assert (missed.verdict.klass, missed.verdict.why, missed.estimate) == (s.NOT_RECOMMENDED, s.WHY_NOT_OFFERED, None)


def test_the_errors_the_caller_measured_give_the_lines_without_a_champion_their_lowest_odds(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    errors = ms.Errors({(ms.FIGURE_ORIGIN, "OU", Decimal("6.50")): ms.Measured(0.0065, 1789, "dixon_coles sin calibrar"),
                        (ms.FAMILY_ORIGIN, "CORNERS_OU", None): ms.Measured(0.0371, 1683, "family-v1 sin calibrar"),
                        (f"{ms.FAMILY_ORIGIN}:{ms.SIGNED}", "YELLOW_OU", None): ms.Measured(0.0311, 1692, "family-v1 firmada")})
    rows = by_key(ms.build(db, fid, at=AT, errors=errors))
    far = rows[("OU", "Over", Decimal("6.50"))]
    assert far.estimate is not None and far.min_odds == round(1 / (far.estimate.win - 0.0065), 3)
    corners = rows[("CORNERS_OU", "Over", Decimal("9.50"))]
    assert corners.estimate is not None and corners.price is not None and corners.price.p_market is not None
    assert corners.min_odds == round(1 / (min(0.52, corners.price.p_market) - 0.0371), 3)
    assert rows[("YELLOW_OU", "Over", Decimal("2.50"))].min_odds == round(1 / (0.80 - 0.0311), 3)
    assert rows[("OU", "Over", Decimal("7.50"))].min_odds is None, "a line nobody measured still has none"


def test_a_match_whose_data_is_not_fit_has_prices_and_no_figure(db: psycopg.Connection[Any], world: World,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    world.data_class("PRODUCT_ONLY")
    found = ms.build(db, fid, at=AT)
    assert not found.data_fit and found.goal_models == ()
    assert {r.verdict.klass for r in found.rows} == {s.NOT_RECOMMENDED}
    assert all(r.estimate is None and r.price is not None for r in found.rows)
    assert {r.verdict.why for r in found.rows} == {s.WHY_DATA_NOT_FIT, s.WHY_NOT_OFFERED}


def test_the_report_is_plain_data_and_a_table_and_a_match_that_does_not_exist_is_said(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    fid = scene(world, monkeypatch)
    data = ms.as_json(ms.build(db, fid, at=AT))
    assert json.loads(json.dumps(data))["classes"]["elegible"] >= 3
    assert sum(1 for r in data["rows"] if r["eligible"]) == data["classes"]["elegible"]
    text = report.render([data])
    assert "YELLOW_OU" in text and "clase 5" in text and "clase 6 no_se_ofrece" in text
    with pytest.raises(ApiError):
        ms.build(db, 2_000_000_000, at=AT)


def test_what_of_a_match_is_worth_research_is_read_off_its_prices_its_absences_and_its_news(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """IA-583: the goals moved four points in a day and the result did not; half the usual side of the home team is known to be out; and nothing is written."""
    fid = scene(world, monkeypatch)
    kickoff = db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)).fetchall()[0][0]
    sync_definitions(db, names={})
    db.execute("UPDATE market.market_definitions SET market_key = 'OU' WHERE provider_bet_id = 5 AND scope = 'prematch'")
    db.execute("UPDATE market.market_definitions SET market_key = '1X2' WHERE provider_bet_id = 1 AND scope = 'prematch'")
    extraction = db.execute("INSERT INTO market.odds_extractions (payload_hash, extractor_version, provider_fixture_id, fetched_at, stamped_by, status) "
                            "VALUES (%s, 'qx-test', 1, %s, 'fetch', 'ok') RETURNING id", (world.seed.payload_hash, AT - timedelta(days=2))).fetchall()[0][0]
    houses = [r[0] for r in db.execute("INSERT INTO market.bookmakers (provider_bookmaker_id, name) VALUES (989583, 'A'), (989584, 'B'), (989585, 'C') RETURNING id").fetchall()]

    def quoted(bet: int, line: str, odds: dict[str, str], when: Any) -> None:
        for house in houses:
            for selection, price in odds.items():
                db.execute("INSERT INTO market.odds_quotes (fixture_id, bookmaker_id, definition_id, selection, line, odds_decimal, captured_at, minutes_to_ko, extraction_id) "
                           "SELECT %s, %s, d.id, %s, %s, %s, %s, 60, %s FROM market.market_definitions d WHERE d.provider_bet_id = %s AND d.scope = 'prematch'",
                           (fid, house, selection, line, price, when, extraction, bet))

    db.execute("UPDATE core.competitions SET is_tracked = true")
    quoted(5, "2.5", {"Over": "2.05", "Under": "1.80"}, AT - timedelta(hours=30))
    quoted(5, "2.5", {"Over": "1.88", "Under": "1.95"}, AT - timedelta(hours=1))
    quoted(1, "0", {"Home": "2.10", "Draw": "3.50", "Away": "3.75"}, AT - timedelta(hours=30))
    monkeypatch.setattr(match_job, "sheets_of", lambda conn, ids, at: {})
    monkeypatch.setattr(match_job, "absent_of", lambda conn, ids, at: {fid: {1, 2}})
    monkeypatch.setattr(match_job, "usual_of", lambda conn, teams, at: {t: squad.Usual(12, {1: (0.1, 0.0), 2: (0.1, 0.0)}) for t in list(teams)[:1]})
    before = writes(db)
    (found,) = report.research(db, at=AT, hours=48, cap=5)
    assert writes(db) == before and found.match.fixture_id == fid and found.match.kickoff_at == kickoff and max(found.men) == pytest.approx(0.2) and not found.coach
    rows = by_key(found.match)
    over, home = rows[("OU", "Over", Decimal("2.5"))], rows[("1X2", "Home", Decimal(0))]
    assert found.moves[("OU", "Over", Decimal("2.5"))] == pytest.approx(4.2, abs=0.6) and found.moves[("1X2", "Home", Decimal(0))] == pytest.approx(0.0)
    assert s.BY_MOVE in over.verdict.reasons and s.BY_MEN in over.verdict.reasons and s.BY_MOVE not in home.verdict.reasons and s.BY_MEN in home.verdict.reasons
    assert all(not r.verdict.research for r in found.match.rows if r.family == "cards")
    said = report.worth_json(found)
    assert said["reasons"][s.BY_MOVE] == 2 and set(said["markets"]) == {"1X2", "OU"} and "faltan_habituales" in report.render_worth([said])
    assert report.research(db, at=AT, hours=0.0, cap=5) == [], "no match in no time"
    with pytest.raises(SystemExit):
        report.main(["show"])
    assert "show needs --fixture" in capsys.readouterr().err
