"""IA-563 (the owner's sixth axis, step 3: «calcular la probabilidad de todo», with a price or without one): the sheet of a match
states the corners of each half - the total and each side's, every half line - off the count the family «corners of the match» stores
and the measured share of a match's corners that falls in its first half (``fbi.market.half_corners``,
``fbi.api.services.market_sheet.half_count_estimate``). Pure: no database."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import psycopg
import pytest
from scipy.stats import binom
from scripts import ia_half_corners as cli
from scripts import ia_market_sheet as report

from fbi.api.services import market_sheet as ms
from fbi.api.services import market_status
from fbi.families import counts, forecast
from fbi.families.fit import Dispersion, Prediction, prediction
from fbi.market import catalogue, half_corners, half_counts, rules
from fbi.market import sheet as s
from fbi.odds.quote_taxonomy import extracted_specs

D = Decimal
AVAILABLE = frozenset(catalogue.key_defs(list(extracted_specs())))
SPREAD = Dispersion(0.06, 0.09, 0.035)
MATCH = prediction(5.6, 4.3, SPREAD)
SWITCH = rules.CORNERS_BY_HALF


def stated(pred: Prediction = MATCH) -> dict[ms.Key, s.Estimate]:
    """What the family stores of the corners of a match, as the sheet holds it: the model's own number of every line, to the six
    decimals of the table, and no line whose figure rounds to a certainty (the table refuses it)."""
    spec = next(x for x in forecast.SPECS if x.key == "corners_ft")
    out: dict[ms.Key, s.Estimate] = {}
    for m in spec.build([pred], AVAILABLE):
        for selection, p in m.outcomes:
            if 0.0 < round(p, 6) < 1.0:
                out[(m.market_key, selection, D(str(m.line)).quantize(D("0.01")))] = s.Estimate(
                    win=round(p, 6), push=0.0, win_model=round(p, 6), sealed=False, basis="no_champion", origin=ms.FAMILY_ORIGIN,
                    model="family-corners_ft", source="family")
    return out


STATED = stated()
COUNTS = ms.match_counts(STATED)
HALVES_OF_THE_CORNERS = {unit: half for unit, half in half_counts.UNITS.items() if half.count == "CORNERS"}


@pytest.fixture
def halves_graded(monkeypatch: pytest.MonkeyPatch) -> None:
    """The second version of the rules of the corners of a half in force, as in production since 25 Nov 2026."""
    monkeypatch.setenv(SWITCH, "on")


def thinned(pmf: np.ndarray, share: float) -> np.ndarray:
    """The part of a count that falls in one half, each unit landing there with probability ``share``: the definition."""
    n = np.arange(pmf.size)
    return pmf @ binom.pmf(n[None, :], n[:, None], share)


def passes(pmf: np.ndarray, line: float) -> float:
    return float(pmf[np.arange(pmf.size) > line].sum())


def test_the_count_is_the_one_the_family_states() -> None:
    assert (half_corners.PHI_FLOOR, half_corners.PHI_CEILING) == (counts.PHI_FLOOR, counts.PHI_CEILING)
    assert half_corners.MAX_CELLS == 60 and half_corners.MAX_CELLS >= counts.MAX_COUNT
    for mean, phi in ((9.9, 0.035), (4.3, 0.09), (2.1, 0.0), (6.0, 0.001), (14.5, 0.3)):
        theirs = counts.normalised(counts.nb_pmf(mean, phi, half_corners.MAX_CELLS))
        assert half_corners.cells(mean, phi) == pytest.approx(list(theirs), abs=1e-12), (mean, phi)
    with pytest.raises(ValueError, match="positive"):
        half_corners.cells(0.0, 0.1)
    with pytest.raises(ValueError, match="negative"):
        half_corners.cells(3.0, -0.1)


def test_the_share_of_the_first_half_is_the_measured_one() -> None:
    """47.25 % of the corners of a match, measured on 47,033 matches (26 Dec 2026). Changing it is a new version, with its
    measurement."""
    assert (half_corners.VERSION, half_corners.FIRST_HALF_SHARE) == ("half-corners-v1", 0.4725)
    assert half_corners.SHARE["1H"] + half_corners.SHARE["2H"] == pytest.approx(1.0) and set(half_corners.SHARE) == set(ms.HALVES)


def test_the_mean_and_the_dispersion_come_back_off_the_stored_ladder() -> None:
    assert set(COUNTS) == {"CORNERS_OU", "CORNERS_OU_HOME", "CORNERS_OU_AWAY"}
    for base, mean, phi in (("CORNERS_OU", 9.9, SPREAD.total), ("CORNERS_OU_HOME", 5.6, SPREAD.home), ("CORNERS_OU_AWAY", 4.3, SPREAD.away)):
        got_mean, got_phi, line = COUNTS[base]
        assert got_mean == pytest.approx(mean, abs=2e-3) and got_phi == pytest.approx(phi, abs=5e-4), base
        assert (line.origin, line.source, line.model) == (ms.FAMILY_ORIGIN, "family", "family-corners_ft")
    # a Poisson count (a dispersion under the floor) comes back as one
    flat = ms.match_counts(stated(prediction(5.0, 4.0, Dispersion(0.0, 0.0, 0.001))))
    assert flat["CORNERS_OU"][0] == pytest.approx(9.0, abs=2e-3) and flat["CORNERS_OU"][1] < half_corners.PHI_FLOOR


def test_a_ladder_that_is_not_such_a_count_is_refused() -> None:
    """Too few lines prove nothing; and lines no negative binomial gives back are not read: the day the family states another kind
    of count, the sheet says nothing of the halves instead of something wrong."""
    lines = {D(n) + D("0.5"): p for n, p in zip(range(4, 19), (0.95, 0.94, 0.93, 0.50, 0.49, 0.48, 0.10, 0.09, 0.08, 0.07, 0.06, 0.05,
                                                            0.04, 0.03, 0.02), strict=True)}
    assert half_corners.recover(lines) is None, "a count with two humps"
    good = {k[2]: e.win_model for k, e in STATED.items() if k[:2] == ("CORNERS_OU", "Over")}
    assert half_corners.recover(good) is not None and len(good) >= 12
    few = dict(list(good.items())[:half_corners.MIN_LINES - 1])
    assert half_corners.recover(few) is None
    assert half_corners.recover({}) is None and half_corners.recover({D("9.5"): 1.0, D("10.5"): 0.0}) is None
    broken = {k: v for k, v in STATED.items() if k[0] != "CORNERS_OU"}
    assert set(ms.match_counts(broken)) == {"CORNERS_OU_HOME", "CORNERS_OU_AWAY"}, "each market on its own lines"
    sealed = {k: (s.Estimate(win=e.win, push=0.0, win_model=e.win_model, sealed=False, basis="ladder", origin=ms.FAMILY_ORIGIN,
                             model=e.model, source=ms.LADDER_SOURCE) if k[0] == "CORNERS_OU" else e) for k, e in STATED.items()}
    assert "CORNERS_OU" not in ms.match_counts(sealed), "only what the family itself stored is read, never a line read off others"


def test_a_half_is_the_count_of_the_match_thinned_by_the_share(halves_graded: None) -> None:
    for unit, spec in HALVES_OF_THE_CORNERS.items():
        full = {"match": MATCH.pmf_total, "home": MATCH.pmf_home, "away": MATCH.pmf_away}[spec.subject]
        exact = thinned(full, half_corners.SHARE[spec.period])
        for line in ms.ladder_of(spec):
            over = ms.half_count_estimate((unit, "Over", line), COUNTS)
            under = ms.half_count_estimate((unit, "Under", line), COUNTS)
            assert over is not None and under is not None
            assert over.win == pytest.approx(passes(exact, float(line)), abs=3e-4), (unit, line)
            assert over.win + under.win == pytest.approx(1.0, abs=1e-12) and (over.push, under.push) == (0.0, 0.0)
            assert (over.sealed, over.basis, over.origin, over.source, over.model) == (False, "no_champion", ms.FAMILY_ORIGIN, "ladder",
                                                                                      "family-corners_ft")
            assert over.win_model == over.win and over.error is None


def test_the_two_halves_add_up_to_the_match() -> None:
    mean, phi, _ = COUNTS["CORNERS_OU"]
    first, second = half_corners.of_half(mean, phi, "1H"), half_corners.of_half(mean, phi, "2H")
    expected = [sum(k * p for k, p in enumerate(half)) for half in (first, second)]
    assert sum(expected) == pytest.approx(mean, abs=1e-6) and expected[0] == pytest.approx(0.4725 * mean, abs=1e-6)
    assert expected[0] < expected[1], "more corners are taken after the break"
    assert sum(first) == pytest.approx(1.0) and half_corners.over(first, D("0.5")) == pytest.approx(1.0 - first[0])


def test_only_the_half_lines_of_those_six_markets_are_read(halves_graded: None) -> None:
    assert sorted(HALVES_OF_THE_CORNERS) == ["CORNERS_OU_1H", "CORNERS_OU_2H", "CORNERS_OU_AWAY_1H", "CORNERS_OU_AWAY_2H",
                                             "CORNERS_OU_HOME_1H", "CORNERS_OU_HOME_2H"]
    assert ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("4.00")), COUNTS) is None, "a whole line: the houses do not settle it alike"
    assert ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("4.25")), COUNTS) is None
    assert ms.half_count_estimate(("CORNERS_OU_1H", "Yes", D("4.50")), COUNTS) is None
    assert ms.half_count_estimate(("CORNERS_OU", "Over", D("9.50")), COUNTS) is None, "the match is the family's to state"
    assert ms.half_count_estimate(("CORNERS_1X2_1H", "Home", D("0.00")), COUNTS) is None
    assert ms.half_count_estimate(("bet_77", "Over", D("4.50")), COUNTS) is None
    assert ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("4.50")), {}) is None, "a match the family said nothing of"
    priced_far = ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("11.50")), COUNTS)
    assert priced_far is not None and 0.0 < priced_far.win < 0.01, "a line a house prices beyond the ladder is read the same way"


def test_every_half_line_is_stated_with_or_without_a_price(halves_graded: None) -> None:
    keys = ms.half_count_keys(COUNTS)
    assert len(keys) == len(set(keys)) == 2 * (8 + 9 + 4 * 6)
    assert {k[2] for k in keys if k[0] == "CORNERS_OU_1H"} == {D(n) + D("0.5") for n in range(1, 9)}
    assert {k[2] for k in keys if k[0] == "CORNERS_OU_2H"} == {D(n) + D("0.5") for n in range(1, 10)}
    assert {k[2] for k in keys if k[0] == "CORNERS_OU_AWAY_2H"} == {D(n) + D("0.5") for n in range(6)}
    assert all(ms.half_count_estimate(k, COUNTS) is not None for k in keys)
    only_total = {k: v for k, v in COUNTS.items() if k == "CORNERS_OU"}
    assert {k[0] for k in ms.half_count_keys(only_total)} == {"CORNERS_OU_1H", "CORNERS_OU_2H"}
    assert ms.half_count_keys({}) == []


def test_the_error_of_a_line_is_the_callers(halves_graded: None) -> None:
    errors = ms.Errors({(ms.FAMILY_ORIGIN, "CORNERS_OU_1H", D("4.50")): ms.Measured(0.0384, 6338, "recorrido de la familia, sep a dic de 2026")})
    over = ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("4.50")), COUNTS, errors)
    under = ms.half_count_estimate(("CORNERS_OU_1H", "Under", D("4.50")), COUNTS, errors)
    other = ms.half_count_estimate(("CORNERS_OU_1H", "Over", D("5.50")), COUNTS, errors)
    assert over is not None and under is not None and other is not None
    assert (over.error, over.error_n, over.error_source) == (0.0384, 6338, "recorrido de la familia, sep a dic de 2026")
    assert under.error == 0.0384 and other.error is None, "one error per market and line, for its two outcomes; never made up"


def test_nothing_is_stated_while_no_rule_can_grade_the_half(monkeypatch: pytest.MonkeyPatch) -> None:
    """``FBI_CORNERS_BY_HALF`` off: the rule in force says the corners of a half do not exist, so a figure could never be checked."""
    monkeypatch.delenv(SWITCH, raising=False)
    assert ms.half_count_rule("CORNERS_OU_1H") is None and ms.own_status("CORNERS_OU_2H") is None
    assert all(ms.half_count_estimate(k, COUNTS) is None for k in ms.half_count_keys(COUNTS))
    monkeypatch.setenv(SWITCH, "on")
    assert ms.half_count_rule("CORNERS_OU_1H") == "corners_1h@v2" and ms.half_count_rule("CORNERS_OU_AWAY_2H") == "corners_2h@v2"
    assert ms.half_count_rule("CORNERS_OU") is None and ms.half_count_rule("OU_1H") is None


def test_a_market_nobody_prices_is_judged_by_the_catalogues_own_rules(halves_graded: None) -> None:
    """The five markets of the corners of a half with no provider bet read: «no ofrecer» because nobody prices them - the one reason
    that does not stop a row of the sheet (the owner, 25 Dec 2026: a probability and PrediGol's own odds for what our houses do not
    carry)."""
    own = ms.own_status("CORNERS_OU_HOME_2H")
    assert own is not None and (own.state, own.reason) == ("no_ofrecer", "sin_cuotas") == (s.NO_OFFER, s.NO_PRICES)
    assert market_status.REASONS[own.reason] == own.state and not s.never_offered(own.state, own.reason)
    entry = own.entry
    assert (entry.key, entry.family, entry.period, entry.subject, entry.kind, entry.rule_key) == (
        "CORNERS_OU_HOME_2H", "corners", "2H", "home", "over_under", "corners_2h@v2")
    assert ms.own_status("AH_1H") is None and ms.own_status("CORNERS_OU") is None and ms.own_status("bet_77") is None
    assert ms.NOT_IN_CATALOGUE in market_status.REASONS
    unknown = market_status.load_catalogue().status("CORNERS_OU_HOME_2H")
    assert unknown.reason == ms.NOT_IN_CATALOGUE, "the catalogue holds no such key: no provider bet of it is read"


def test_the_rows_of_a_half_are_with_data_and_never_a_pick(halves_graded: None) -> None:
    cat = market_status.load_catalogue()
    estimates = dict(STATED)
    for k in ms.half_count_keys(COUNTS):
        found = ms.half_count_estimate(k, COUNTS, ms.Errors({(ms.FAMILY_ORIGIN, k[0], k[2]): ms.Measured(0.03, 6338, "medido")}))
        assert found is not None
        estimates[k] = found
    rows = {(r.unit, r.selection, r.line): r for r in ms.assemble(priced={}, estimates=estimates, cat=cat, data_fit=True)}
    for unit, spec in HALVES_OF_THE_CORNERS.items():
        if cat.status(unit).reason != ms.NOT_IN_CATALOGUE:
            continue  # the first half's total, once the catalogue holds the provider's bet 77: its state is the catalogue's
        row = rows[(unit, "Over", ms.ladder_of(spec)[2])]
        assert (row.state, row.state_reason, row.rule_key) == ("no_ofrecer", "sin_cuotas", f"corners_{spec.period.lower()}@v2")
        assert (row.family, row.period, row.subject, row.kind) == ("corners", spec.period, spec.subject, "over_under")
        assert (row.verdict.klass, row.verdict.why, row.verdict.eligible, row.verdict.research) == (s.WITH_DATA, s.WHY_UNSEALED, False, False)
        assert row.price is None and row.own_odds == round(1 / row.estimate.win, 3) and row.min_odds is not None  # type: ignore[union-attr]
        assert s.RISK_FROM_MATRIX in row.risks


# -- the share, measured again (scripts.ia_half_corners) ----------------------------------------------------------------------------------

STEADY = [(3, 2, 3, 2)] * 69 + [(2, 2, 3, 3)] * 31
"""A hundred matches of ten corners, 469 of the thousand in the first half."""


def test_the_share_is_measured_again_and_a_drift_is_said() -> None:
    found = half_corners.measure(STEADY * 24)
    assert (found.matches, found.enough, found.drift) == (2400, True, False)
    assert found.share == pytest.approx(0.469) and found.home == pytest.approx(269 / 569) and found.away == pytest.approx(200 / 431)
    assert found.spread is not None and 0.0 < found.spread < 1.0, "these matches vary less than a coin would"
    moved = half_corners.measure([(3, 3, 2, 2)] * 2000)
    assert moved.share == pytest.approx(0.6) and moved.drift and moved.spread == pytest.approx(0.0)
    few = half_corners.measure([(3, 3, 2, 2)] * 1999)
    assert not few.enough and not few.drift, "too few matches to say the share moved"
    edge = half_corners.measure([(5, 5, 5, 5)] * 2000)
    assert edge.share == 0.5 and edge.drift and abs(0.5 - half_corners.FIRST_HALF_SHARE) > half_corners.DRIFT
    near = half_corners.measure([(47, 0, 53, 0)] * 2000)
    assert near.share == pytest.approx(0.47) and not near.drift and near.away is None, "a side without a corner has no share"
    assert cli.build_parser().parse_args(["measure"]).days == 365, "a whole year: a few months lean with who is playing"
    nothing = half_corners.measure([])
    assert (nothing.matches, nothing.share, nothing.spread, nothing.enough, nothing.drift) == (0, None, None, False, False)
    assert (half_corners.DRIFT, half_corners.MIN_MATCHES) == (0.005, 2000)


class Reading:
    """A connection that answers the one statement of the measurement."""

    def __init__(self, rows: list[tuple[int, int, int, int]], seen: dict[str, Any]) -> None:
        self.rows, self.seen = rows, seen

    def __enter__(self) -> Reading:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> Reading:
        self.seen.update(sql=sql, params=params)
        return self

    def fetchall(self) -> list[tuple[int, int, int, int]]:
        return self.rows


def run(monkeypatch: pytest.MonkeyPatch, rows: list[tuple[int, int, int, int]], *args: str) -> tuple[int, dict[str, Any]]:
    seen: dict[str, Any] = {}

    def connect(dsn: str, **kwargs: Any) -> Reading:
        seen.update(dsn=dsn, **kwargs)
        return Reading(rows, seen)

    monkeypatch.setattr(psycopg, "connect", connect)
    return cli.main(["measure", "--dsn", "postgresql://x/y", *args]), seen


def test_the_command_reads_only_and_says_whether_the_number_in_use_holds(monkeypatch: pytest.MonkeyPatch,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    code, seen = run(monkeypatch, STEADY * 24, "--days", "90")
    out = capsys.readouterr().out
    assert code == cli.HOLDS and "La cifra en uso se mantiene." in out and "(en uso: 47,25 %)" in out and "46,90 %" in out
    assert "2400" in out and "últimos 90 días" in out
    assert "default_transaction_read_only=on" in seen["options"] and "statement_timeout=95000" in seen["options"] and seen["autocommit"]
    sql = " ".join(seen["sql"].split())
    assert "market.fixture_outcomes" in sql and sql.startswith("SELECT") and not any(w in sql.upper() for w in ("INSERT", "UPDATE", "DELETE"))
    assert (seen["params"]["until"] - seen["params"]["since"]).days == 90

    code, _ = run(monkeypatch, [(3, 3, 2, 2)] * 2000, "--json")
    said = json.loads(capsys.readouterr().out)
    assert code == cli.DRIFTED and said["drift"] is True and said["share_pct"] == 60.0 and said["in_use_pct"] == 47.25
    assert (said["version"], said["count"]) == ("half-counts-v1", "corners") and said["matches"] == 2000 and said["drift_pts"] == 0.5

    code, _ = run(monkeypatch, [(3, 3, 2, 2)] * 10)
    assert code == cli.HOLDS and "no alcanza para comparar" in capsys.readouterr().out
    code, _ = run(monkeypatch, [])
    assert code == cli.HOLDS and "no se mide nada" in capsys.readouterr().out
    assert "más de 0,5 puntos" in cli.render(half_corners.measure([(3, 3, 2, 2)] * 2000), 30)


def test_the_command_says_when_it_cannot_run(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    def refuse(dsn: str, **kwargs: Any) -> Reading:
        raise psycopg.OperationalError("no route")

    monkeypatch.setattr(psycopg, "connect", refuse)
    assert cli.main(["measure", "--dsn", "postgresql://x/y"]) == cli.CANNOT
    assert "cannot read the matches" in capsys.readouterr().err
    assert cli.main(["measure", "--days", "0"]) == cli.CANNOT


# -- the sheet under a measurement of the catalogue taken now (scripts.ia_market_sheet --catalogue) -------------------------------------

def test_the_sheet_can_read_a_catalogue_measured_now_without_touching_the_products(tmp_path: Path) -> None:
    """The product's snapshot only changes in a reviewed commit (a state a reader sees). The owner's sheet may read a fresh
    measurement instead: there the provider's bet 77 is the total corners of the first half, with its rule."""
    assert report.read_catalogue(None) is None, "without a file, the product's own catalogue"
    stored = json.loads(market_status.SNAPSHOT.read_text(encoding="utf-8"))
    measured = dict(stored)
    measured["markets"] = [m for m in stored["markets"] if 77 not in m["bet_ids"]] + [{
        "key": "CORNERS_OU_1H", "name": "Total Corners (1st Half)", "family": "corners", "period": "1H", "subject": "match",
        "kind": "over_under", "bet_ids": [77], "extracted": True, "rule_key": "corners_1h@v2", "rule_reason": "ok",
        "state": "evaluable", "reason": "completo",  # forged on purpose: a file is never trusted
        "evidence": {"priced_fixtures": 151, "books_median": 4.0, "fixtures_3_books": 125, "books_max": 5, "priced_finished": 10,
                     "settleable": 3, "model_fixtures": 0, "champions": [], "rule_registered": True, "discovery_fixtures": 534.0,
                     "discovery_books": 4.0}}]
    path = tmp_path / "catalogue.json"
    path.write_text(json.dumps(measured), encoding="utf-8")
    cat = report.read_catalogue(str(path))
    assert cat is not None
    found = cat.for_bet(77)
    assert (found.key, found.entry.rule_key) == ("CORNERS_OU_1H", "corners_1h@v2")
    assert (found.state, found.reason) == ("necesita_datos", "liquidacion_sin_muestra"), "judged again under this code, whatever it says"
    assert cat.status("1X2").state == market_status.load_catalogue().status("1X2").state

    other = tmp_path / "other.json"
    other.write_text(json.dumps(measured | {"catalog_version": "market-states-v0"}), encoding="utf-8")
    with pytest.raises(ValueError, match="market-states-v1"):
        report.read_catalogue(str(other))
    args = report.build_parser().parse_args(["show", "--fixture", "1", "--catalogue", str(path)])
    assert args.catalogue == str(path) and report.build_parser().parse_args(["show", "--fixture", "1"]).catalogue is None


TWO_PASSES = {D("1.5"): 0.857421, D("2.5"): 0.70284, D("3.5"): 0.522205, D("4.5"): 0.356432, D("5.5"): 0.221, D("6.5"): 0.1309, D("7.5"): 0.0733, D("8.5"): 0.0403, D("9.5"): 0.0171,
              D("10.5"): 0.0083}
"""The corners of Stoke City at West Brom as they were stored on 1 Jan 2027: three lines of the pass of 31 Dec at 07:44 and the others of 28 and 30 Dec."""


def test_a_ladder_of_two_passes_whose_central_line_sits_off_is_read_all_the_same() -> None:
    """IA-708: without its count there was no «más córners» of the match, nor a handicap, and a pick stood on it."""
    found = half_corners.recover(TWO_PASSES)
    assert found is not None
    pmf = half_corners.cells(*found)
    assert max(abs(half_corners.over(pmf, ln) - p) for ln, p in TWO_PASSES.items()) <= half_corners.TOLERANCE and 3.8 < found[0] < 4.0


def test_a_ladder_that_is_read_off_its_central_line_says_what_it_said() -> None:
    """The second way is only for the ladders the first one gives nothing of: no figure of the page moves."""
    pmf = half_corners.cells(4.9, 0.08)
    ladder = {D(k) + D("0.5"): round(half_corners.over(pmf, D(k) + D("0.5")), 6) for k in range(1, 11)}
    found = half_corners.recover(ladder)
    assert found is not None and found[0] == pytest.approx(4.9, abs=1e-3) and found[1] == pytest.approx(0.08, abs=1e-3)
    assert half_corners.recover({ln: p + (0.03 if i % 2 else -0.03) for i, (ln, p) in enumerate(ladder.items())}) is None, "another kind of count is still no count"
