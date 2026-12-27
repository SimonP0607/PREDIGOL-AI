"""The shots and the shots on target of each half, and the fouls of the match (sixth axis, IA-568). Pure: no database.

The split of a count between the halves is the corners' (tests/unit/test_half_corners_ia563.py); here: that the three counts share it, that each has
its own measured share, that the page's figures and the owner's sheet read a half off the match the same way, and the command that measures a
share again."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import numpy as np
import psycopg
import pytest
from scipy.stats import binom
from scripts import ia_half_corners as cli

from fbi.api.services import market_sheet as ms
from fbi.api.services import reader_lines as service
from fbi.families.fit import Dispersion, prediction
from fbi.familylevel import own
from fbi.market import half_corners, half_counts, sheet
from fbi.market import reader_lines as rl
from fbi.market.catalogue import market_key_for
from fbi.market.rules import RULES_BY_MEASURE, rule_for
from fbi.odds.quote_taxonomy import extracted_specs
from tests.unit.test_reader_lines_ia571 import sets_of

D = Decimal
SPREAD = Dispersion(0.055, 0.062, 0.016)
MATCH = prediction(14.6, 12.4, SPREAD)


def thinned(pmf: Any, share: float) -> np.ndarray[Any, Any]:
    """The count of a half, taken shot by shot: each of the match's falls in it with probability ``share``."""
    n = np.arange(len(pmf))
    return np.array([float((np.asarray(pmf) * binom.pmf(k, n, share)).sum()) for k in n])


def test_the_three_counts_have_their_six_markets_and_their_own_share() -> None:
    assert len(half_counts.UNITS) == 18 and {h.count for h in half_counts.UNITS.values()} == {"CORNERS", "SHOTS", "SOT"}
    for unit, half in half_counts.UNITS.items():
        assert unit == half.unit == f"{half.base}_{half.period}" and half.base.startswith(f"{half.count}_OU")
        other = half_counts.UNITS[f"{half.base}_{'2H' if half.period == '1H' else '1H'}"]
        assert half.share + other.share == pytest.approx(1.0) and 0.44 < min(half.share, other.share) < 0.5, "a little less than half before the break"
        rule = RULES_BY_MEASURE[half.measure]
        assert rule.period == half.period and rule.measure == half.measure
    assert {half_counts.UNITS[f"CORNERS_OU{s}_1H"].share for s in ("", "_HOME", "_AWAY")} == {half_corners.FIRST_HALF_SHARE}, "as it was measured"
    shots = [half_counts.UNITS[f"SHOTS_OU{s}_1H"].share for s in ("_AWAY", "", "_HOME")]
    assert shots == sorted(shots) and len(set(shots)) == 3, "the home side shoots more of its own before the break than the away side does"


def test_a_half_is_the_count_of_the_match_thinned() -> None:
    stated = {D(n) + D("0.5"): float(MATCH.pmf_total[n + 1:].sum()) for n in range(17, 34)}
    lines = [D("7.5"), D("12.5"), D("18.5")]
    for unit in ("SHOTS_OU_1H", "SHOTS_OU_2H"):
        half = half_counts.UNITS[unit]
        said, exact = half_counts.read_off(half, stated, lines), thinned(MATCH.pmf_total, half.share)
        for line in lines:
            assert said[line] == pytest.approx(float(exact[int(line) + 1:].sum()), abs=1e-3), (unit, line)
    assert half_counts.read_off(half_counts.UNITS["SHOTS_OU_1H"], {D("17.5"): 0.9, D("18.5"): 0.2, D("19.5"): 0.19, D("20.5"): 0.18}, lines) == {}, (
        "chances that are not those of such a count: nothing is read off them")
    assert half_counts.read_off(half_counts.UNITS["SHOTS_OU_1H"], {}, lines) == {}


def test_the_page_and_the_sheet_read_a_half_the_same_way() -> None:
    match = prediction(5.1, 4.2, Dispersion(0.08, 0.09, 0.05))
    spec = next(s for s in own.SPECS if s.family == "SOT")
    markets = spec.build([match], frozenset({"SOT_OU", "SOT_OU_HOME", "SOT_OU_AWAY"}))
    unit = half_counts.UNITS["SOT_OU_HOME_2H"]
    passed = frozenset({(unit.unit, D("2.50"))})
    page = service.ReaderLines(gate=rl.Gate(passed=passed), stated={}, signed={}, counts=sets_of(markets))
    figure = page.figure(unit.unit, "Over", D("2.5"))
    exact = thinned(match.pmf_home, unit.share)
    assert figure is not None and figure.p == pytest.approx(float(exact[3:].sum()), abs=1e-3)
    under = page.figure(unit.unit, "Under", D("2.5"))
    assert under is not None and under.p == pytest.approx(1 - figure.p) and page.figure(unit.unit, "Over", D("3.5")) is None, "a line that did not pass"
    estimates = {(m.market_key, s, D(str(m.line)).quantize(D("0.01"))): sheet.Estimate(
        win=p, push=0.0, win_model=p, sealed=False, basis="no_champion", origin=ms.OWN_ORIGIN, model="family-shots_on_target_ft-level", source="family")
        for m in markets for s, p in m.outcomes}
    counts = ms.match_counts(estimates)
    assert set(counts) == {"SOT_OU", "SOT_OU_HOME", "SOT_OU_AWAY"}
    of_sheet = ms.half_count_estimate((unit.unit, "Over", D("2.50")), counts)
    assert of_sheet is not None and of_sheet.win == pytest.approx(figure.p, abs=1e-9) and of_sheet.origin == ms.OWN_ORIGIN and not of_sheet.sealed
    keys = ms.half_count_keys(counts)
    assert len(keys) == len(set(keys)) == 2 * (7 + 2 * 5 + 8 + 2 * 6) and all(ms.half_count_estimate(k, counts) is not None for k in keys)


def test_every_line_the_sheet_states_of_a_half_was_judged() -> None:
    judged = {(unit, line) for unit, line, _ in rl.load().errors}
    for unit, half in half_counts.UNITS.items():
        assert {(unit, rl.line_of(x)) for x in ms.ladder_of(half)} <= judged, unit


def test_the_fouls_are_the_providers_own_bets() -> None:
    specs = [s for s in extracted_specs() if s.family == "fouls"]
    assert {market_key_for(s) for s in specs} == {"FOULS_OU", "FOULS_OU_HOME", "FOULS_OU_AWAY", "FOULS_1X2"}
    assert {(r := rule_for(s)) and r.key for s in specs} == {"fouls_ft@v1"}
    fouls = next(s for s in own.SPECS if s.family == "FOULS")
    said = fouls.build([prediction(12.3, 11.8, Dispersion(0.03, 0.03, 0.03))], frozenset({"FOULS_OU", "FOULS_OU_HOME", "FOULS_OU_AWAY", "FOULS_1X2"}))
    assert {m.market_key for m in said} == {"FOULS_OU", "FOULS_OU_HOME", "FOULS_OU_AWAY", "FOULS_1X2"}
    judged = {(unit, line) for unit, line, _ in rl.load().errors}
    assert {(m.market_key, rl.line_of(m.line)) for m in said} <= judged, "a line outside the measurement is not stated"


class Reading:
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


def measured(monkeypatch: pytest.MonkeyPatch, rows: list[tuple[int, int, int, int]], *args: str) -> tuple[int, str]:
    seen: dict[str, Any] = {}
    monkeypatch.setattr(psycopg, "connect", lambda dsn, **_: Reading(rows, seen))
    return cli.main(["measure", "--dsn", "postgresql://x/y", *args]), str(seen.get("sql"))


def test_the_share_of_each_count_is_measured_again(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    holds = [(6, 5, 7, 6)] * 1200 + [(7, 5, 8, 6)] * 1200  # home 13 of 28 (46.4 %), away 10 of 22 (45.5 %), 23 of 50
    code, sql = measured(monkeypatch, holds, "--count", "shots")
    out = capsys.readouterr().out
    assert code == cli.HOLDS and "shots_1h_home" in sql and "corners" not in sql and "tiros" in out and "(en uso: 45,80 %)" in out
    lopsided = [(8, 3, 7, 7)] * 2400  # the total holds within half a point, the sides do not
    code, sql = measured(monkeypatch, lopsided, "--count", "shots_on_target", "--json")
    said = json.loads(capsys.readouterr().out)
    assert code == cli.DRIFTED and said["drift"] and said["count"] == "shots_on_target" and "shots_on_target_2h_away" in sql
    assert (said["in_use_pct"], said["in_use_home_pct"], said["in_use_away_pct"]) == (45.3, 45.5, 45.05)
    with pytest.raises(ValueError, match="fouls"):
        cli.matches_sql("fouls")
