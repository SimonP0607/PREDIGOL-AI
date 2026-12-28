"""The probability beside every price, on a real database (sixth axis, IA-571): what a match has stored - its calibrated forecast, the families
with the level of the week, the lines the owner signed - is what C-14 says beside each of its prices, and only on the lines that passed.
Off, C-14 answers as it did. Nothing else of PrediGol reads these figures."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any, cast

import pytest

from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.intelligence.base import Probability
from fbi.api.services import availability_shadow, market_probs, reader_lines
from fbi.api.services import forecast as forecast_service
from fbi.api.services.availability import parlay_rules
from fbi.api.services.market_status import load_catalogue
from fbi.api.switches import READER_LINES
from fbi.families import rows
from fbi.families.fit import NO_DISPERSION, Dispersion, prediction
from fbi.market import reader_lines as rl
from fbi.odds.quote_current import CurrentBook, CurrentQuote
from tests.integration.conftest import Seed
from tests.integration.test_pick_states import NOW, World, client, data, world  # noqa: F401  (``world`` is the fixture)

pytestmark = pytest.mark.integration
D = Decimal
STATED = {"1X2": {"Home": "0.470000", "Draw": "0.262000", "Away": "0.268000"}, "OU": {"Over": "0.561000", "Under": "0.439000"},
          "BTTS": {"Yes": "0.520000", "No": "0.480000"}}
# (bet, family, period, subject, kind, the pipeline's own key, selections, lines)
BETS: tuple[tuple[int, str, str, str, str, str | None, tuple[str, ...], tuple[str, ...]], ...] = (
    (1, "result", "FT", "match", "one_x_two", "1X2", ("Home", "Draw", "Away"), ("0",)), (12, "result", "FT", "match", "double_chance", None, ("1X", "12", "X2"), ("0",)),
    (4, "result", "FT", "match", "asian_handicap", "AH", ("Home", "Away"), ("-0.5", "-1", "-1.25")), (5, "goals", "FT", "match", "over_under", "OU", ("Over", "Under"), ("1.5", "2.5", "3", "3.25", "9.5")),
    (6, "goals_half", "1H", "match", "over_under", None, ("Over", "Under"), ("0.5", "1")), (45, "corners", "FT", "match", "over_under", None, ("Over", "Under"), ("9.5", "10", "11.5")),
    (80, "cards", "FT", "match", "over_under", None, ("Over", "Under"), ("4.5",)))


def quotes(fixture_id: int) -> CurrentBook:
    at = NOW - timedelta(hours=1)
    return CurrentBook(fixture_id=fixture_id, kickoff_at=NOW + timedelta(hours=8), in_force=cast(Any, None), quotes=tuple(
        CurrentQuote(bookmaker_id=n, bookmaker=f"Casa {n}", bet_id=bet, family=family, period=period, subject=subject, kind=kind, has_line=lines != ("0",),
                     market_key=key, provider_name="", selection=s, line=-D(ln) if kind == "asian_handicap" and s == "Away" else D(ln), odds=D("1.9"), captured_at=at, since=at)
        for bet, family, period, subject, kind, key, sels, lines in BETS for ln in lines for s in sels for n in (1, 2, 3)))


def long_shots(book: CurrentBook) -> CurrentBook:
    """The same prices with over and under 9.5 goals as the houses pay them."""
    pays = {"Over": D(100), "Under": D("1.01")}
    return replace(book, quotes=tuple(replace(q, odds=pays[q.selection]) if q.line == D("9.5") and q.bet_id == 5 else q for q in book.quotes))


def store(w: World, seed: Seed, version: str, market: str, probs: dict[str, Any], *, line: str = "0", calibrated: bool = False, hours_ago: float = 2) -> None:
    """One set as its writer leaves it: all its outcomes at once, with a calibrator exactly when it is calibrated."""
    calibrator = None
    if calibrated:
        calibrator = w.db.execute(
            "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, gate) "
            "VALUES (%s, 'dixon_coles', 'logit2', 'ia571', '{}'::jsonb, %s, %s, 500, 'h', '{}'::jsonb, '{}'::jsonb) RETURNING id",
            (market, NOW - timedelta(days=3), NOW - timedelta(days=3))).fetchone()[0]  # type: ignore[index]
    for selection, p in probs.items():
        w.db.execute(
            "INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, model_version_id, data_cutoff_ts, "
            "p_model, p, calibration, calibrator_id, basis, input_hash, code_version, figure_label, cal_method, cal_intercept, cal_w_model, cal_w_market) VALUES (%s, %s, %s, 'GOALS', "
            "%s, %s, %s, 'dixon_coles', %s, %s, %s, %s, %s, %s, %s, 'ia571', 'ia571', %s, %s, %s, %s, %s)",
            (version, NOW - timedelta(hours=hours_ago), w.fixtures["A"], market, selection, D(line), seed.model_version_id, NOW - timedelta(days=1), D(str(round(float(p), 6))),
             D(str(round(float(p), 6))), "CALIBRATED" if calibrated else "UNCALIBRATED", calibrator, "champion" if calibrated else "no_champion",
             "calibrated_with_market" if calibrated else "raw", *(("logit2", 0, 0, 1) if calibrated else (None,) * 4)))


def store_forecast(w: World, seed: Seed, *markets: str) -> None:
    for m in markets or tuple(STATED):
        store(w, seed, forecast_service.VERSION, m, STATED[m], line="2.5" if m == "OU" else "0", calibrated=True)


CORNERS = prediction(5.1, 4.4, Dispersion(0.095, 0.1, 0.021))
HALF = prediction(0.6, 0.4, NO_DISPERSION)


def store_families(w: World, seed: Seed, version: str = reader_lines.LEVEL_ORIGIN) -> None:
    w.db.execute("INSERT INTO market.markets (key, name, n_outcomes, has_line, is_exclusive) VALUES ('CORNERS_OU', 'Corners', 2, true, true), ('OU_1H', 'Goals 1H', 2, true, "
                 "true) ON CONFLICT DO NOTHING")
    for m in (*rows.count_markets(CORNERS, prefix="CORNERS", total_lines=rows.CORNERS_TOTAL_LINES, side_lines=(4.5,), available=frozenset({"CORNERS_OU"})),
              *rows.half_markets(HALF, period="1H", total_lines=(0.5, 1.5), side_lines=(0.5,), available=frozenset({"OU_1H"}))):
        store(w, seed, version, m.market_key, dict(m.outcomes), line=str(m.line))


Read = Callable[..., dict[tuple[str, str, float], Probability]]
MEASURED = rl.load


class Open(rl.Gate):
    """Every line passed and none is corrected: what is read, whatever the last measurement let through."""

    def allows(self, unit: str, line: Decimal) -> bool:
        return True


@pytest.fixture()
def marks(world: World, monkeypatch: pytest.MonkeyPatch) -> Read:  # noqa: F811
    monkeypatch.setattr(market_probs, "book_in_force", lambda conn, fixture_id, **_: quotes(fixture_id))
    monkeypatch.setenv("FBI_MARKET_PROBS", "1")
    monkeypatch.setenv(READER_LINES, "on")
    monkeypatch.setattr(rl, "load", Open)

    def read(**kw: Any) -> dict[tuple[str, str, float], Probability]:
        clear_cache()
        answer = market_probs.build(world.db, world.fixtures["A"], at=NOW, **kw)
        return {(m.unit, s.selection, s.line): s.model for m in answer.markets.items for s in m.selections if isinstance(s.model, Probability)}
    return read


PAGE = {("1X2", "Home", 0.0), ("1X2", "Draw", 0.0), ("1X2", "Away", 0.0), ("OU", "Over", 2.5), ("OU", "Under", 2.5)}


def test_off_a_reader_gets_what_the_page_states_and_nothing_else(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setattr(rl, "load", MEASURED)
    on = marks()
    assert len(on) > len(PAGE), "the measurement that travels with the code lets lines through"
    monkeypatch.delenv(READER_LINES)
    off = marks()
    assert set(off) == PAGE and {k: on[k] for k in off} == off, "the figures of the page are the same, seal and all, with the lines on"
    monkeypatch.setenv(READER_LINES, "on")
    monkeypatch.setenv("FBI_MARKET_PROBS", "0")
    assert set(marks()) == PAGE, "the lines answer only while the board of prices is open"


def test_a_count_that_is_off_in_the_competition_of_the_match_is_not_said_there(world: World, seed: Seed, marks: Read,  # noqa: F811
                                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    store_forecast(world, seed)
    store_families(world, seed)
    before = marks()
    ((competition,),) = world.db.execute("SELECT cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = %s",
                                         (world.fixtures["A"],)).fetchall()
    monkeypatch.setattr(rl, "load", lambda: Open(quiet=frozenset({("CORNERS", int(competition)), ("CARDS", 987_654)})))
    after = marks()
    assert any(k[0].startswith("CORNERS") for k in before) and after == {k: p for k, p in before.items() if not k[0].startswith("CORNERS")}, (
        "its corners are shown with their price alone; everything else is as it was")


def test_on_every_price_of_a_measured_line_has_its_probability(world: World, seed: Seed, marks: Read) -> None:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    found = marks()
    mine = {k: p for k, p in found.items() if k not in PAGE}
    assert mine and all(p.origin == reader_lines.ORIGIN and p.calibration == "calibrada" for p in mine.values())
    assert found[("DC", "1X", 0.0)].value == pytest.approx(0.732) and found[("AH", "Home", -0.5)].value == pytest.approx(0.47)
    assert found[("AH", "Home", -1.25)].value + found[("AH", "Away", 1.25)].value == pytest.approx(1.0, abs=1e-6)
    over = [found[("OU", "Over", x)].value for x in (1.5, 2.5, 3.0, 3.25)]
    assert over[0] > over[1] == 0.561 and over[0] > over[2] > over[3], "one distribution of goals behind them all"
    assert ("OU", "Over", 9.5) not in found, "it would read «0 %»"
    raw = dict(next(m for m in rows.count_markets(CORNERS, prefix="CORNERS", total_lines=(11.5,), side_lines=(), available=frozenset({"CORNERS_OU"}))).outcomes)
    assert found[("CORNERS_OU", "Over", 11.5)].value == pytest.approx(raw["Over"], abs=2e-6)
    whole = found[("CORNERS_OU", "Over", 10.0)].value
    assert found[("CORNERS_OU", "Over", 9.5)].value > whole * 0.9 and whole + found[("CORNERS_OU", "Under", 10.0)].value == pytest.approx(1.0, abs=1e-6)
    half = found[("OU_1H", "Over", 0.5)].value
    assert ("OU_1H", "Over", 1.0) in found and not any(k[0] == "CARDS_OU" for k in found), "no family stored the cards of this match"
    assert 0.5 < half < over[0] and half != pytest.approx(1 - float(HALF.pmf_total[0]), abs=1e-3), "a half is read off the match, not off its family"


def test_both_teams_to_score_comes_off_the_same_goals_on_the_page_and_in_mercados(world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """IA-624: with the switch of the lines, the forecast of the page says it off the goals that say its result and its total, and so does Mercados."""
    store_forecast(world, seed)
    url = f"/api/v1/matches/{world.fixtures['A']}/forecast"

    def told() -> dict[tuple[str, str], str]:
        clear_cache()
        return {(m["market"], o["selection"]): o["probability"] for m in data(client(world.db), url)["forecast"]["data"] for o in m["outcomes"]}

    monkeypatch.setenv(READER_LINES, "off")
    before = told()
    assert before[("BTTS", "Yes")] == STATED["BTTS"]["Yes"]
    monkeypatch.setenv("FBI_MARKET_PROBS", "1")
    monkeypatch.setenv(READER_LINES, "on")
    after = told()
    whole = reader_lines.whole_match({(m, s, rl.line_of("2.5" if m == "OU" else 0)): (float(p), NOW) for m, ps in STATED.items() if m != "BTTS" for s, p in ps.items()},
                                     home_by=rl.load().home_by)
    assert whole is not None and float(after[("BTTS", "Yes")]) == pytest.approx(whole.goals.both_score("Yes") or 0.0, abs=1e-6)
    assert float(after[("BTTS", "Yes")]) != pytest.approx(0.52, abs=1e-3) and float(after[("BTTS", "Yes")]) + float(after[("BTTS", "No")]) == pytest.approx(1.0, abs=2e-6)
    assert {k: v for k, v in after.items() if k[0] != "BTTS"} == {k: v for k, v in before.items() if k[0] != "BTTS"}, "and nothing else of the page moves"
    monkeypatch.setattr(market_probs, "book_in_force", lambda conn, fixture_id, **_: replace(quotes(fixture_id), quotes=tuple(
        replace(q, bet_id=8, family="goals", kind="both_teams_score", market_key="BTTS", selection=s)
        for q, s in zip(quotes(fixture_id).quotes[:6], ("Yes", "No") * 3, strict=True))))
    clear_cache()
    both = next(m for m in market_probs.build(world.db, world.fixtures["A"], at=NOW).markets.items if m.unit == "BTTS")
    assert {x.selection: x.model.value for x in both.selections if isinstance(x.model, Probability)} == {s: float(after[("BTTS", s)]) for s in ("Yes", "No")}


def test_a_price_that_hardly_ever_comes_in_is_told_under_one_in_a_hundred(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """IA-597: the page writes «<1 %» and «>99 %» of a figure that travels as nought or a hundred whole points; every other price is as it was."""
    store_forecast(world, seed)
    store_families(world, seed)
    without = marks()
    assert ("OU", "Over", 9.5) not in without and ("OU", "Under", 9.5) not in without
    monkeypatch.setattr(rl, "load", lambda: Open(ends={"OU": (0.001, 4357)}))
    assert marks() == without, "at 1.9 the house says it comes in half of the times: nothing is told beside that price"
    monkeypatch.setattr(market_probs, "book_in_force", lambda conn, fixture_id, **_: long_shots(quotes(fixture_id)))
    told = marks()
    under, over = told[("OU", "Over", 9.5)], told[("OU", "Under", 9.5)]
    assert under.pct == 0 and 0 < under.value < 0.005 and over.pct == 100 and under.value + over.value == pytest.approx(1.0, abs=1e-6)
    assert under.origin == reader_lines.ORIGIN and under.calibration == "calibrada"
    assert {k: p for k, p in told.items() if k in without} == without and set(told) - set(without) == {("OU", "Over", 9.5), ("OU", "Under", 9.5)}
    clear_cache()
    body = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}/market-probs")
    goals = next(m for m in body["markets"]["items"] if m["unit"] == "OU")
    assert next(x for x in goals["selections"] if x["selection"] == "Over" and x["line"] == 9.5)["model"]["pct"] == 0


def test_the_state_of_the_market_stays_and_a_reader_reads_the_figure_without_an_interval(world: World, seed: Seed, marks: Read) -> None:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    marks()
    clear_cache()
    body = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}/market-probs")
    by = {m["unit"]: m for m in body["markets"]["items"]}
    corners = by["CORNERS_OU"]
    assert corners["state"] == "en_calibracion" and corners["model_origin"] == "reader_lines-v1" and by["OU"]["model_origin"] == "forecast-v1"
    s = next(x for x in corners["selections"] if x["selection"] == "Over" and x["line"] == 11.5)
    assert s["model"]["calibration"] == "calibrada" and s["model"]["interval_pct"] == {"missing_reason": "sin_datos"} and s["figure_base"] == "calibrated_no_market"
    assert "model_shadow" not in s and s["parlay"]["allowed"] is False, "what may go into Mi parlay is decided by its own rule, not by this"
    goals = next(x for x in by["OU"]["selections"] if x["selection"] == "Over" and x["line"] == 3.0)
    assert goals["figure_base"] == "calibrated_with_market", "it is read off a forecast that also reads the price"


def test_what_the_owner_signed_is_said_with_what_was_measured_here_and_on_the_page(
        world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """IA-579: a signed line and Mercados say the same number, the measured one; where nothing measured says it, both say the signed one."""
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setattr(forecast_service, "family_calibrators", lambda conn, at: ({"CORNERS": (0.3, 0.9)}, {}))
    monkeypatch.setattr(forecast_service, "_count_champions", lambda conn, at: {"CORNERS": (0.3, 0.9)})
    monkeypatch.setattr(forecast_service, "FAMILY_COUNT_LINES", {"CORNERS": frozenset({D("9.5")})})
    monkeypatch.setitem(cast(Any, forecast_service.FAMILY_OF_COUNT_KEY), "CORNERS_OU", "CORNERS")
    without = marks()[("CORNERS_OU", "Over", 9.5)].value
    store(world, seed, forecast_service.FAMILY_VERSION, "CORNERS_OU", {"Over": 0.41, "Under": 0.59}, line="9.5")
    signed = forecast_service.count_calibrated(0.41, 0.3, 0.9)
    assert marks()[("CORNERS_OU", "Over", 9.5)].value == without != pytest.approx(signed, abs=1e-3)

    def on_the_page() -> dict[str, tuple[float, str | None]]:
        found = forecast_service.match_forecast(world.db, world.fixtures["A"], preview=False, at=NOW).data
        assert found is not None and found.families is not None and found.families.data is not None
        return {o.selection: (round(float(o.probability), 6), ln.basis) for m in found.families.data if m.market == "CORNERS_OU" for ln in m.lines for o in ln.outcomes}

    monkeypatch.setenv(forecast_service.FAMILY_SWITCH, "1")
    assert on_the_page()["Over"] == (round(without, 6), "verified"), "one bet, one figure"
    monkeypatch.setenv("FBI_READER_LINES", "off")
    assert on_the_page()["Over"] == (round(signed, 6), "champion"), "while Mercados says nothing of it, the page says what was signed"
    monkeypatch.setenv("FBI_READER_LINES", "on")
    monkeypatch.setattr(rl, "load", rl.Gate)
    assert on_the_page()["Over"] == (round(signed, 6), "champion"), "and a line that did not pass keeps the number it was signed with"
    ((competition,),) = world.db.execute(reader_lines.COMPETITION_SQL, {"f": world.fixtures["A"]}).fetchall()
    monkeypatch.setattr(rl, "load", lambda: Open(quiet=frozenset({("CORNERS", int(competition))})))
    assert on_the_page() == {}, "a count that is off in this competition is not said anywhere"


def test_a_match_whose_data_is_not_fit_has_no_lines(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    store_families(world, seed)
    assert {k[0] for k in marks()} == {"CORNERS_OU"}, "without a calibrated forecast, nothing of the goals"
    monkeypatch.setattr(forecast_service, "NOT_FIT", frozenset({None, "PRODUCT_ONLY", "INSUFFICIENT"}))
    assert marks() == {}


def test_what_readers_may_not_see_is_not_beside_the_prices(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "0")
    assert marks() == {}


def test_the_nightly_comparison_with_the_matrix_reads_the_forecast_alone(world: World, seed: Seed, marks: Read, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """The matrix authorises the published forecast's markets; a line is let through by its own measurement, so it is no discrepancy."""
    store_forecast(world, seed)
    store_families(world, seed)
    monkeypatch.setattr("fbi.coverage.resolve.book", lambda conn, fixture_id: quotes(fixture_id))
    policy = market_probs.parlay_policy()

    def found() -> set[tuple[str, str]]:
        clear_cache()
        return {(f.module, f.subject) for f in availability_shadow.compare_match(
            world.db, world.fixtures["A"], at=NOW, catalogue=load_catalogue(), rules=parlay_rules(), parlay_on=policy.enabled,
            state_of=policy.state_of, users=True) if f.module == "probabilidad"}

    on = found()
    monkeypatch.delenv(READER_LINES)
    assert on == found()
