"""RP-3.6 (IA-240) on the real schema: the stored forecasts of the players (``intel.player_forecasts``) against their counts.

One finished match A in December 2032 with forecasts of the newest engine (v2) at E4 for five confirmed starters, and what each then did:

    11   shots 2            lines 0.5, 1.5 and 2.5: over, over, not over
    12   shots 0, a yellow  shots 0.5: not over; cards 0.5 (yellow 1, red not reported): over
    13   nothing reported   cards 0.5 and fouls 0.5: the count is NULL - not judged, never a zero
    14   no row at all      goals 0.5: not judged
    16   a keeper, 3 saves  saves 2.5: over; saves 3.5: not over

and what must stay out: the same player at E1, a man the estimate (not the sheet) gave as a starter, one the sheet put on the bench, a
forecast of the older engine, a match that has not finished and matches at the edges of the window. Nothing is written by the check; the
transaction is rolled back.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from scripts import ia_player_markets as script

from fbi.playermarkets import forecast_check as fc

from .conftest import Seed
from .helpers import scalar

pytestmark = pytest.mark.integration
START = datetime(2032, 12, 1, tzinfo=UTC)
END = datetime(2032, 12, 8, tzinfo=UTC)
KICK = datetime(2032, 12, 3, 20, 0, tzinfo=UTC)
FAMILY = {"goals": "player_goals", "assists": "player_assists", "shots": "player_shots", "shots_on": "player_shots_on", "fouls": "player_fouls",
          "cards": "player_cards", "saves": "keeper_saves"}
V2, V1 = "player-engine-v2", "player-engine-v1"


def match(db: psycopg.Connection[Any], seed: Seed, n: int, kickoff: datetime, *, finished: bool = True) -> int:
    return int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_short, status_group) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (7352000 + n, seed.season_id, seed.home_team_id, seed.away_team_id, kickoff, "FT" if finished else "NS", "finished" if finished else "scheduled"))))


def forecast(db: psycopg.Connection[Any], seed: Seed, fixture: int, kickoff: datetime, player: int, stat: str, line: str, p: str, *,
             evaluation: str = "E4", basis: str = "confirmed_starter", confirmed: bool = True, version: str = V2) -> None:
    """One stored forecast, with the columns the table asks for. An official basis has a start probability of 0 or 1."""
    p_start = {"confirmed_starter": "1", "confirmed_bench": "0", "not_in_lineup": "0"}.get(basis, "0.7")
    p_play = "1" if basis == "confirmed_starter" else "0.8"
    db.execute(
        "INSERT INTO intel.player_forecasts (fixture_id, team_id, opponent_id, provider_player_id, evaluation, known_at, kickoff_at, position, "
        "family, stat, line, p_over, p_over_if_plays, mean, p_start, p_sub, p_play, minutes_start, minutes_sub, expected_minutes, per90, player_per90, "
        "prior_per90, opponent_factor, nineties, phi, start_basis, start_sample, lineup_confirmed, seal, tail, history_matches, version, "
        "estimate_version, input_hash) VALUES (%s, %s, %s, %s, %s, %s, %s, 'F', %s, %s, %s, %s, %s, 0.8, %s, 0.05, %s, 80, 20, 69, 1.0, 1.1, 0.9, 1.0, "
        "12.5, 0.1, %s, 10, %s, 'sin_calibrar', 0, 40, %s, 'lineup-estimate-v1', repeat('a', 64))",
        (fixture, seed.home_team_id, seed.away_team_id, player, evaluation, kickoff - timedelta(minutes=15 if evaluation == "E4" else 900), kickoff,
         FAMILY[stat], stat, Decimal(line), Decimal(p), Decimal(p), Decimal(p_start), Decimal(p_play), basis, confirmed, version))


def did(db: psycopg.Connection[Any], seed: Seed, fixture: int, player: int, **counts: int | None) -> None:
    columns = ["shots_total", "shots_on", "goals", "assists", "saves", "fouls_committed", "yellow_cards", "red_cards"]
    db.execute(
        f"INSERT INTO core.fixture_player_stats (fixture_id, source, provider_player_id, team_side, minutes, {', '.join(columns)}, payload_hash, "
        f"fetched_at) VALUES (%s, 'api-football', %s, 'home', 90, {', '.join(['%s'] * len(columns))}, %s, %s)",
        (fixture, player, *[counts.get(c) for c in columns], seed.payload_hash, KICK + timedelta(hours=3)))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> dict[str, int]:
    a = match(db, seed, 1, KICK)
    for line, p in (("0.5", "0.8"), ("1.5", "0.5"), ("2.5", "0.2")):
        forecast(db, seed, a, KICK, 11, "shots", line, p)
    forecast(db, seed, a, KICK, 12, "shots", "0.5", "0.6")
    forecast(db, seed, a, KICK, 12, "cards", "0.5", "0.3")
    forecast(db, seed, a, KICK, 13, "cards", "0.5", "0.1")
    forecast(db, seed, a, KICK, 13, "fouls", "0.5", "0.4")
    forecast(db, seed, a, KICK, 14, "goals", "0.5", "0.25")
    forecast(db, seed, a, KICK, 16, "saves", "2.5", "0.55")
    forecast(db, seed, a, KICK, 16, "saves", "3.5", "0.35")
    did(db, seed, a, 11, shots_total=2, shots_on=1, goals=0, assists=0, fouls_committed=1, yellow_cards=0, red_cards=0)
    did(db, seed, a, 12, shots_total=0, yellow_cards=1)
    did(db, seed, a, 13)
    did(db, seed, a, 16, saves=3)
    # what stays out
    forecast(db, seed, a, KICK, 11, "shots", "0.5", "0.99", evaluation="E1")
    forecast(db, seed, a, KICK, 15, "shots", "0.5", "0.9", basis="minutos_recientes", confirmed=False)
    forecast(db, seed, a, KICK, 17, "shots", "0.5", "0.9", basis="confirmed_bench")
    did(db, seed, a, 15, shots_total=4)
    did(db, seed, a, 17, shots_total=4)
    forecast(db, seed, a, KICK, 11, "shots", "0.5", "0.1", version=V1)
    b = match(db, seed, 2, KICK + timedelta(hours=2), finished=False)
    forecast(db, seed, b, KICK + timedelta(hours=2), 21, "shots", "0.5", "0.9")
    did(db, seed, b, 21, shots_total=5)
    return {"A": a, "B": b}


def test_the_stored_forecasts_of_the_confirmed_starters_against_what_they_did(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    c = fc.check(db, start=START, end=END)
    assert c.version == V2 and c.versions == {V1: 1, V2: 10}, "the newest engine is judged; the older one is said, with its count"
    assert {k: (v.n, v.hits) for k, v in c.by_line.items()} == {
        ("shots", Decimal("0.5")): (2, 1), ("shots", Decimal("1.5")): (1, 1), ("shots", Decimal("2.5")): (1, 0),
        ("cards", Decimal("0.5")): (1, 1), ("saves", Decimal("2.5")): (1, 1), ("saves", Decimal("3.5")): (1, 0)}
    shots = c.by_stat["shots"]
    assert (shots.n, shots.hits) == (4, 2) and shots.said == pytest.approx(0.525) and shots.gap_points == pytest.approx(2.5)
    assert c.by_line[("shots", Decimal("0.5"))].said == pytest.approx(0.7), "0.8 and 0.6: not E1's 0.99, the estimate's or the bench's 0.9, nor v1's 0.1"
    assert c.unjudged == {"goals": fc.Unjudged(1, 0), "fouls": fc.Unjudged(0, 1), "cards": fc.Unjudged(0, 1)}, \
        "14 has no row; 13's fouls and cards were not reported: a NULL is never a zero"
    assert {k: v.n for k, v in c.by_band.items()} == {("shots", 8): 1, ("shots", 6): 1, ("shots", 5): 1, ("shots", 2): 1, ("cards", 3): 1,
                                                      ("saves", 5): 1, ("saves", 3): 1}
    assert c.judged == 7 and c.measured == ()


def test_a_yellow_with_the_red_not_reported_is_one_card_and_both_missing_is_no_count(db: psycopg.Connection[Any], world: dict[str, int],
                                                                                      seed: Seed) -> None:
    """The engine's own reading of a booking (``fbi.players.history``): yellow plus red, a missing one taken as none unless both are."""
    forecast(db, seed, world["A"], KICK, 18, "cards", "0.5", "0.2")
    forecast(db, seed, world["A"], KICK, 19, "cards", "1.5", "0.05")
    did(db, seed, world["A"], 18, red_cards=0)
    did(db, seed, world["A"], 19, yellow_cards=1, red_cards=1)
    c = fc.check(db, start=START, end=END)
    assert (c.by_line[("cards", Decimal("0.5"))].n, c.by_line[("cards", Decimal("0.5"))].hits) == (2, 1), "12 was booked; 18 was not (red 0, yellow missing)"
    assert (c.by_line[("cards", Decimal("1.5"))].n, c.by_line[("cards", Decimal("1.5"))].hits) == (1, 1), "a yellow and a red are two"
    assert c.unjudged["cards"] == fc.Unjudged(0, 1)


def test_another_version_is_judged_only_when_it_is_named(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    old = fc.check(db, start=START, end=END, version=V1)
    assert old.version == V1 and {k: (v.n, v.hits) for k, v in old.by_line.items()} == {("shots", Decimal("0.5")): (1, 1)}
    assert old.by_stat["shots"].said == pytest.approx(0.1) and old.versions == {V1: 1, V2: 10}
    nobody = fc.check(db, start=START, end=END, version="player-engine-v9")
    assert (nobody.version, nobody.judged, nobody.by_line) == ("player-engine-v9", 0, {})


def test_a_match_belongs_to_the_window_by_its_kick_off_and_only_when_it_finished(db: psycopg.Connection[Any], world: dict[str, int],
                                                                                 seed: Seed) -> None:
    assert fc.check(db, start=KICK, end=KICK + timedelta(seconds=1)).judged == 7, "from the first instant of the window"
    assert fc.check(db, start=KICK - timedelta(days=1), end=KICK).judged == 0, "and not at its last"
    assert fc.check(db, start=KICK + timedelta(seconds=1), end=END).versions == {}, "B is inside and has not finished: nothing of it is read"
    db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (world["B"],))
    later = fc.check(db, start=KICK + timedelta(seconds=1), end=END)
    assert later.judged == 1 and later.by_line[("shots", Decimal("0.5"))].hits == 1
    empty = fc.check(db, start=START - timedelta(days=30), end=START)
    assert (empty.version, empty.versions, empty.judged) == (None, {}, 0)
    with pytest.raises(ValueError, match="ends after it starts"):
        fc.check(db, start=END, end=START)


def test_the_check_writes_nothing(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    def state() -> tuple[Any, ...]:
        return tuple(db.execute(f"SELECT count(*), coalesce(sum(hashtext(t::text)::bigint), 0) FROM {table} t").fetchone()
                     for table in ("intel.player_forecasts", "core.fixture_player_stats", "core.fixtures"))

    before = state()
    script.calibration_report(fc.check(db, start=START, end=END), start=START, end=END)
    assert state() == before


def test_the_report_of_the_world_and_what_the_command_refuses(db: psycopg.Connection[Any], world: dict[str, int],
                                                              capsys: pytest.CaptureFixture[str]) -> None:
    r = script.calibration_report(fc.check(db, start=START, end=END), start=START, end=END)
    json.dumps(r)
    assert (r["stats_measured_count"], r["stats_total"], r["engine_version"], r["judged"], r["engine_versions"]) == (0, 7, V2, 7, {V1: 1, V2: 10})
    assert [(c["stat"], c["line"], c["n"]) for c in r["by_line"]] == [("shots", "0.5", 2), ("shots", "1.5", 1), ("shots", "2.5", 1),
                                                                      ("cards", "0.5", 1), ("saves", "2.5", 1), ("saves", "3.5", 1)]
    text = script.calibration_text(r)
    assert "calibración medida (alguna línea con 200 casos o más): 0 de 7\n" in text and "Versión juzgada: player-engine-v2 · pronósticos contrastados: 7" in text
    assert "  tiros:\n    todas las líneas: 4 casos · dicho 52.5 % · ocurrió 50.0 %" in text and "diferencia +2.5 puntos  [menos de 200 casos: no leer]" in text
    assert "Sin contrastar en goles: 1 sin fila de estadísticas del jugador" in text and "Sin contrastar en faltas: 0 sin fila" in text
    assert "paradas:" in text and "tarjetas:" in text
    assert script.main(["calibration", "--from", "2032-12-08", "--to", "2032-12-01"]) == script.CANNOT and "--to must be after --from" in capsys.readouterr().err
    assert script.main(["calibration", "--from", "2032-12-01", "--to", "2032-12-08", "--dsn",
                        "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"]) == script.CANNOT
    assert "cannot run" in capsys.readouterr().err
