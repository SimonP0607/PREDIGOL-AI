"""RP-3.6 (IA-240): the stored forecasts of the players against what they did (``player-forecast-check-v1``), pure part. The reading on the
real schema is in ``tests/integration/test_player_forecast_check.py``."""

from __future__ import annotations

import inspect
import json
import re
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_player_markets as script

from fbi.playermarkets import forecast_check as fc
from fbi.players import families, history

T0 = datetime(2026, 11, 1, tzinfo=UTC)
T1 = datetime(2026, 12, 1, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[2]


def row(stat: str, line: str, p: str, count: int | None, *, has_row: bool = True) -> dict[str, Any]:
    return {"stat": stat, "line": Decimal(line), "p_over": Decimal(p), "has_row": has_row, "count": count}


# ── the words of the check are the engine's and the table's ──────────────────────────────────────────────


def test_what_is_judged_is_named_as_the_table_and_the_engine_name_it() -> None:
    migration = (ROOT / "migrations" / "versions" / "0163_player_forecasts.py").read_text(encoding="utf-8")
    assert f'"{fc.EVALUATION}"' in migration.split("EVALUATIONS = ")[1].split("\n")[0], "E4: the last evaluation before the match"
    assert f'"{fc.BASIS}"' in migration.split("BASES = ")[1].split("\n")[0]
    assert fc.STATS == families.STATS and len(fc.STATS) == 7, "the seven statistics the engine forecasts"
    assert fc.MIN_CELL == 200, "the plan's floor for a cell"
    read = inspect.getsource(history)
    assert "cards = None if yellow is None and red is None else int(yellow or 0) + int(red or 0)" in read, "the engine's reading of a booking"
    assert "s.goals, s.assists, s.shots_total, s.shots_on, s.fouls_committed, s.yellow_cards, s.red_cards, s.saves" in read
    sql = " ".join(fc.ROWS_SQL.split()) + " "
    for stat, column in {"goals": "s.goals", "assists": "s.assists", "shots": "s.shots_total", "shots_on": "s.shots_on",
                         "fouls": "s.fouls_committed", "saves": "s.saves"}.items():
        assert f"WHEN '{stat}' THEN {column} " in sql, stat
    assert ("WHEN 'cards' THEN CASE WHEN s.yellow_cards IS NULL AND s.red_cards IS NULL THEN NULL "
            "ELSE coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0) END END AS count") in sql
    which = " ".join(fc.WHICH.split())
    assert which.split("WHERE ")[1] in sql, "the versions are counted over exactly the rows that are judged"
    assert f"pf.evaluation = '{fc.EVALUATION}' AND pf.lineup_confirmed AND pf.start_basis = '{fc.BASIS}'" in which
    assert "f.status_group = 'finished'" in which and "f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s" in which


# ── a cell ───────────────────────────────────────────────────────────────────────────────────────────────


def test_a_cell_says_what_was_said_what_happened_and_how_far_apart() -> None:
    c = fc.Cell().plus(0.8, True).plus(0.6, False).plus(0.4, True).plus(0.2, False)
    assert (c.n, c.hits) == (4, 2) and c.said == pytest.approx(0.5) and c.happened == 0.5 and c.gap_points == pytest.approx(0.0)
    assert c.brier == pytest.approx((0.04 + 0.36 + 0.36 + 0.04) / 4)
    over = fc.Cell().plus(0.9, False).plus(0.7, False)
    assert over.gap_points == pytest.approx(80.0), "said 80 %, happened 0 %: the engine said more than happened"
    low, high = c.interval or (0, 0)
    assert 0 < low < 0.5 < high < 1
    empty = fc.Cell()
    assert (empty.said, empty.happened, empty.gap_points, empty.brier, empty.interval, empty.enough) == (None, None, None, None, None, False)


def test_a_cell_is_read_from_two_hundred_cases() -> None:
    cell = fc.Cell()
    for _ in range(fc.MIN_CELL - 1):
        cell = cell.plus(0.5, True)
    assert cell.n == 199 and not cell.enough
    assert cell.plus(0.5, False).enough


@pytest.mark.parametrize(("p", "band"), [("0", 0), ("0.0999", 0), ("0.1", 1), ("0.2999", 2), ("0.3", 3), ("0.6", 6), ("0.7", 7), ("0.8999", 8),
                                         ("0.9", 9), ("0.9999", 9), ("1", 9)])
def test_a_probability_falls_in_the_band_that_starts_at_it(p: str, band: int) -> None:
    assert fc.band_of(Decimal(p)) == band and fc.band_of(float(p)) == band


# ── the table ────────────────────────────────────────────────────────────────────────────────────────────


def test_a_forecast_is_judged_by_the_count_over_its_line_or_counted_as_not_judged() -> None:
    rows = [row("shots", "0.5", "0.8", 2), row("shots", "0.5", "0.6", 0), row("shots", "1.5", "0.5", 2), row("shots", "1.5", "0.4", 1),
            row("shots", "2.5", "0.2", 2), row("cards", "0.5", "0.3", 1), row("goals", "0.5", "0.25", None, has_row=False),
            row("cards", "0.5", "0.1", None), row("fouls", "0.5", "0.4", None), row("goals", "0.5", "0.2", 0)]
    c = fc.tally(rows, version="player-engine-v2", versions={"player-engine-v2": 10, "player-engine-v1": 3})
    assert list(c.by_line) == [("goals", Decimal("0.5")), ("shots", Decimal("0.5")), ("shots", Decimal("1.5")), ("shots", Decimal("2.5")),
                               ("cards", Decimal("0.5"))], "in the order of the engine's statistics, then by line"
    assert {k: (v.n, v.hits) for k, v in c.by_line.items()} == {
        ("goals", Decimal("0.5")): (1, 0), ("shots", Decimal("0.5")): (2, 1), ("shots", Decimal("1.5")): (2, 1),
        ("shots", Decimal("2.5")): (1, 0), ("cards", Decimal("0.5")): (1, 1)}, "over is MORE than the line: one shot does not go over 1.5"
    assert {k: (v.n, v.hits) for k, v in c.by_stat.items()} == {"goals": (1, 0), "shots": (5, 2), "cards": (1, 1)}
    assert c.by_stat["shots"].said == pytest.approx(0.5) and list(c.by_stat) == ["goals", "shots", "cards"]
    assert {k: (v.n, v.hits) for k, v in c.by_band.items()} == {("goals", 2): (1, 0), ("shots", 2): (1, 0), ("shots", 4): (1, 0), ("shots", 5): (1, 1),
                                                                  ("shots", 6): (1, 0), ("shots", 8): (1, 1), ("cards", 3): (1, 1)}
    assert c.unjudged == {"goals": fc.Unjudged(1, 0), "fouls": fc.Unjudged(0, 1), "cards": fc.Unjudged(0, 1)}
    assert c.judged == 7 and c.measured == () and c.version == "player-engine-v2" and list(c.versions) == ["player-engine-v1", "player-engine-v2"]


def test_a_statistic_is_measured_when_one_of_its_lines_has_the_sample() -> None:
    rows = [row("shots", "0.5", "0.5", n % 2) for n in range(fc.MIN_CELL)] + [row("shots", "1.5", "0.2", 0) for _ in range(50)] \
        + [row("fouls", "0.5", "0.5", 1) for _ in range(fc.MIN_CELL - 1)] + [row("fouls", "1.5", "0.5", 1) for _ in range(fc.MIN_CELL - 1)]
    c = fc.tally(rows, version="player-engine-v2", versions={})
    assert c.measured == ("shots",), "fouls has 398 cases and no line with 200: its lines are not added up to reach the floor"
    assert c.by_line[("shots", Decimal("0.5"))].enough and not c.by_line[("shots", Decimal("1.5"))].enough


def test_the_newest_version_is_by_its_number_never_by_its_count() -> None:
    assert fc.newest({"player-engine-v2": 5000, "player-engine-v10": 1, "player-engine-v9": 7}) == "player-engine-v10"
    assert fc.newest({}) is None and fc.newest({"something-else": 9}) is None
    assert fc.newest({"player-engine-v2": 1, "player-engine-v2-beta": 99}) == "player-engine-v2"


# ── the report ───────────────────────────────────────────────────────────────────────────────────────────


def test_the_report_says_the_indicator_first_and_marks_the_cells_it_must_not_be_read_from() -> None:
    rows = [row("shots", "0.5", "0.6", n % 2) for n in range(fc.MIN_CELL)] + [row("shots", "1.5", "0.3", 0), row("goals", "0.5", "0.2", None, has_row=False)]
    c = fc.tally(rows, version="player-engine-v2", versions={"player-engine-v2": 202, "player-engine-v1": 40})
    r = script.calibration_report(c, start=T0, end=T1)
    json.dumps(r)
    assert list(r)[:6] == ["version", "from", "to", "min_cell", "stats_measured", "stats_measured_count"]
    assert (r["stats_measured"], r["stats_measured_count"], r["stats_total"], r["judged"], r["engine_version"]) == (["shots"], 1, 7, 201, "player-engine-v2")
    first = r["by_line"][0]
    assert (first["stat"], first["line"], first["n"], first["enough"]) == ("shots", "0.5", 200, True)
    assert first["said"] == pytest.approx(0.6) and first["happened"] == 0.5 and first["gap_points"] == pytest.approx(10.0)
    assert r["by_line"][1]["enough"] is False and r["unjudged"] == {"goals": {"no_stats_row": 1, "count_not_reported": 0}}
    assert {b["band"] for b in r["by_band"]} == {"0.6-0.7", "0.3-0.4"}
    text = script.calibration_text(r)
    assert "Estadísticas con calibración medida (alguna línea con 200 casos o más): 1 de 7 (tiros)" in text
    assert "línea 0.5: 200 casos · dicho 60.0 % · ocurrió 50.0 % (IC 95 %:" in text and "diferencia +10.0 puntos\n" in text
    assert "línea 1.5: 1 casos" in text and text.count("[menos de 200 casos: no leer]") == 2, "the small line and its band"
    assert "otras versiones en la ventana, sin juzgar: player-engine-v1 (40)" in text
    assert "Sin contrastar en goles: 1 sin fila de estadísticas del jugador · 0 con el dato sin informar por el proveedor" in text
    assert set(script.STAT_ES) == set(fc.STATS)


def test_no_stored_forecast_says_there_is_nothing_to_measure() -> None:
    r = script.calibration_report(fc.tally([], version=None, versions={}), start=T0, end=T1)
    text = script.calibration_text(r)
    assert (r["stats_measured_count"], r["engine_version"], r["judged"]) == (0, None, 0)
    assert "0 de 7" in text and "nada que medir" in text and "%" not in text


# ── what it must never become ────────────────────────────────────────────────────────────────────────────


def test_the_check_only_reads_gives_no_verdict_and_only_its_command_imports_it() -> None:
    code = inspect.getsource(fc)
    body = code.split('"""', 2)[2]
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE)\b", body)
    assert set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+\.[a-z_]+)", code)) == {"intel.player_forecasts", "core.fixtures", "core.fixture_player_stats"}
    imports = {line.strip() for line in code.splitlines() if line.startswith(("from fbi", "import fbi"))}
    assert imports == {"from fbi.statmath import formulas as fx"}, "nothing of the engine, of a decision or of a page"
    for word in ("calibrated", "verdict", "MODELABLE", "pass", "fail"):
        assert not re.search(rf"\b{word}\b\s*[=:(]", body), f"{word}: the check gives a table, never a judgement"
    users = sorted(str(p.relative_to(ROOT)) for root in ("src", "apps", "scripts") for p in (ROOT / root).rglob("*.py")
                   if re.search(r"\bforecast_check\b", p.read_text(encoding="utf-8")))
    assert users == ["scripts/ia_player_markets.py"]
    assert "default_transaction_read_only=on" in inspect.getsource(script.main)
