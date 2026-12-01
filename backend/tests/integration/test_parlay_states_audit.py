"""RP-11.2 (IA-243) on a real database: the audit of the settlement states and the dependence of the parlays ``parlay-v6`` kept
(``intel.parlays_v6`` and ``intel.parlay_v6_legs``), read by the shadow's own command. Reading only: the test checks that nothing is written."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_parlays_v6 as script

from fbi.parlays import correlation, states_audit
from fbi.parlays.correlation import Estimate

from .conftest import Seed
from .test_ai_research_entities import AT, World, build

pytestmark = pytest.mark.integration

WRITER = "decision-v2-shadow-v1"
LAST = date(2026, 11, 30)
KICKOFF = datetime(2026, 11, 29, 20, 0, tzinfo=AT.tzinfo)


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> Iterator[World]:
    """Alfa - Beta and Gama - Alfa, both on the same day of one competition: two matches ``icc-v1`` counts together."""
    yield build(db, kickoff_a=KICKOFF, kickoff_b=KICKOFF + timedelta(hours=2))


class Shadow:
    """Parlays written straight into the shadow's tables, as ``parlay-v6`` keeps them (the tables take inserts only)."""

    def __init__(self, world: World) -> None:
        self.world = world
        self.n = 0

    def parlay(self, day: date, legs: list[tuple[int, str, str, str, float, float]], *, product: float | None = None, kind: str = "daily",
               writer: str = WRITER, dependence: list[dict[str, Any]] | None = None, n_legs: int | None = None, outcome: str = "built",
               kickoff_b: datetime | None = None) -> int:
        db = self.world.db
        built = outcome == "built"
        joint = None if not built else 0.2
        row = db.execute(
            "INSERT INTO intel.parlays_v6 (writer, rule_version, kind, day, outcome, none_reason, max_legs, n_legs, n_candidates, window_from, window_to, "
            "combined_odds, p_joint, p_joint_low, p_product, dependence, known_at) VALUES (%s, 'parlay-v6', %s, %s, %s, %s, 3, %s, 5, %s, %s, %s, %s, %s, %s, "
            "%s, %s) RETURNING id",
            (writer, kind, day, outcome, None if built else "sin_candidatos", (len(legs) if n_legs is None else n_legs) if built else 0,
             KICKOFF - timedelta(days=1), KICKOFF + timedelta(days=1), 4.0 if built else None, joint, None if joint is None else joint - 0.05,
             product, Jsonb(dependence or []), KICKOFF - timedelta(hours=6))).fetchone()
        assert row is not None
        for no, (fixture, market, selection, line, p, odds) in enumerate(legs, start=1):
            self.n += 1
            db.execute(
                "INSERT INTO intel.parlay_v6_legs (parlay_id, leg_no, chain_key, confirmed_id, confirmed_at, fixture_id, kickoff_at, market_key, selection, "
                "line, odds, n_bookmakers, p_model, p_low, source, source_id) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 4, %s, %s, "
                "'intel.decisions_v2', %s)",
                (row[0], no, f"chain-{row[0]}-{no}-{self.n:04d}", self.n, KICKOFF - timedelta(hours=7), fixture,
                 KICKOFF if fixture == self.world.a else kickoff_b or KICKOFF + timedelta(hours=2), market, selection, line, odds, p, p - 0.05,
                 self.n))
        return int(row[0])


def audited(world: World, **kw: Any) -> states_audit.Window:
    return states_audit.window(world.db, end=LAST, writer=WRITER, can_push=script.could_push, **kw)


def test_the_kept_parlays_against_the_model_of_states(world: World) -> None:
    w, s = world, Shadow(world)
    correlation.store(w.db, [Estimate("home_win", -0.20, 0.05, 40, 900)], at=AT, since=date(2026, 1, 1), until=date(2026, 11, 1))
    clean = s.parlay(date(2026, 11, 20), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "1X2", "Home", "0", 0.5, 2.1)], product=0.30,
                     dependence=[{"source": "measured_icc", "rho": -0.2}])
    unmeasured = s.parlay(date(2026, 11, 21), [(w.a, "BTTS", "Yes", "0", 0.55, 1.9), (w.b, "OU", "Over", "2.5", 0.5, 2.0)], product=0.275,
                          dependence=[{"source": "unmeasured"}])
    pushing = s.parlay(date(2026, 11, 22), [(w.a, "OU", "Over", "2.0", 0.6, 1.8), (w.b, "1X2", "Home", "0", 0.5, 2.1)], product=0.30)
    same = s.parlay(date(2026, 11, 23), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.a, "OU", "Over", "2.5", 0.55, 1.9)], product=0.36,
                    dependence=[{"source": "score_matrix", "rho": 0.3}])
    wrong = s.parlay(date(2026, 11, 24), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "1X2", "Away", "0", 0.3, 3.4)], product=0.50)
    short = s.parlay(date(2026, 11, 25), [(w.a, "DC", "1X", "0", 0.8, 1.3), (w.b, "DC", "X2", "0", 0.7, 1.4)], product=0.56, n_legs=3)
    s.parlay(date(2026, 11, 26), [], outcome="none")                                                  # no parlay that day
    s.parlay(date(2026, 11, 20), [(w.a, "OU", "Over", "2.0", 0.6, 1.8), (w.b, "OU", "Over", "2.0", 0.5, 2.1)], writer="another-writer")
    s.parlay(LAST + timedelta(days=1), [(w.a, "OU", "Over", "2.0", 0.6, 1.8), (w.b, "OU", "Over", "2.0", 0.5, 2.1)])   # after the window
    s.parlay(LAST - timedelta(days=30), [(w.a, "OU", "Over", "2.0", 0.6, 1.8), (w.b, "OU", "Over", "2.0", 0.5, 2.1)], kind="multiday")  # before it
    first = s.parlay(LAST - timedelta(days=29), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "BTTS", "No", "0", 0.5, 2.1)], product=0.30, kind="multiday")
    last = s.parlay(LAST, [(w.a, "1X2", "Draw", "0", 0.3, 3.3), (w.b, "1X2", "Draw", "0", 0.3, 3.2)], product=0.09)

    win = audited(w)
    a = win.audit
    assert (win.start, win.end, win.writer, win.measured) == (LAST - timedelta(days=29), LAST, WRITER, ("home_win",))
    assert a.parlays == 8, "the built ones of this writer inside the thirty days, both ends included"
    assert a.audited == (clean, unmeasured, wrong, short, first, last) and a.not_one == ()
    assert (a.could_push, a.same_match, a.legs_missing, a.product_differs) == ((pushing,), (same,), (short,), (wrong,))
    assert a.states_with_weight == {"win+loss": 12} and a.cross_family_same_match == 0
    assert a.marks == {"dependiente_negativa": 1, "sin_medida": 5}, "the two home wins of one day; the other pairs have no measure of their market"
    assert a.stored_sources == {"measured_icc": 1, "score_matrix": 1, "unmeasured": 1} and a.criterion_met is False
    assert audited(w, days=1).audit.audited == (last,) and audited(w, days=1).audit.criterion_met is True


def test_legs_kept_on_different_days_share_nothing(world: World) -> None:
    w, s = world, Shadow(world)
    correlation.store(w.db, [Estimate("home_win", -0.20, 0.05, 40, 900)], at=AT, since=date(2026, 1, 1), until=date(2026, 11, 1))
    legs = [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "1X2", "Home", "0", 0.5, 2.1)]
    s.parlay(date(2026, 11, 27), legs, product=0.30)
    assert audited(w).audit.marks == {"dependiente_negativa": 1}, "the same day of one competition"
    s.parlay(date(2026, 11, 28), legs, product=0.30, kickoff_b=KICKOFF + timedelta(days=1))
    assert audited(w).audit.marks == {"dependiente_negativa": 1, "independiente": 1}, "the day is the one the leg was kept with"


def test_two_matches_of_one_day_in_different_competitions_share_nothing(world: World) -> None:
    w, s = world, Shadow(world)
    db = w.db
    correlation.store(db, [Estimate("home_win", -0.20, 0.05, 40, 900)], at=AT, since=date(2026, 1, 1), until=date(2026, 11, 1))
    other = db.execute("INSERT INTO core.competitions (provider_league_id, name, country, type, entity_scope, competition_type, is_tracked) "
                       "VALUES (9820777, 'Otra Liga', 'Chile', 'league', 'club', 'domestic_league', true) RETURNING id").fetchone()
    assert other is not None
    season = db.execute("INSERT INTO core.competition_seasons (competition_id, season, is_current) VALUES (%s, 2026, true) RETURNING id", (other[0],)).fetchone()
    assert season is not None
    db.execute("UPDATE core.fixtures SET competition_season_id = %s WHERE id = %s", (season[0], w.b))
    s.parlay(date(2026, 11, 27), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "1X2", "Home", "0", 0.5, 2.1)], product=0.30)
    assert audited(w).audit.marks == {"independiente": 1}, "the same day, another competition: icc-v1 does not count them together"


def test_it_reads_in_a_read_only_transaction_and_changes_nothing(world: World) -> None:
    w, s = world, Shadow(world)
    s.parlay(date(2026, 11, 20), [(w.a, "1X2", "Home", "0", 0.6, 1.8), (w.b, "1X2", "Home", "0", 0.5, 2.1)], product=0.30)
    db = w.db

    def state() -> tuple[Any, ...]:
        return tuple(db.execute(q).fetchone() for q in ("SELECT count(*), max(id) FROM intel.parlays_v6", "SELECT count(*), max(id) FROM intel.parlay_v6_legs",
                                                         "SELECT count(*) FROM ai.correlation_estimates"))

    before = state()
    db.execute("SET LOCAL transaction_read_only = on")
    win = audited(w)
    assert state() == before and win.audit.criterion_met is True and win.measured == ()
    text = "\n".join(states_audit.lines(win))
    assert "): SE CUMPLE" in text and "Parlays construidos: 1 · con distribución de estados: 1 · que no suman uno: 0" in text
    assert "por su marca: sin_medida 1 (mercados con medida: ninguno)" in text
    with pytest.raises(ValueError, match="at least one day"):
        audited(w, days=0)


def test_the_command_end_to_end(migrated_database: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["--dsn", migrated_database, "states", "--days", "7", "--to", "2026-10-15"]) == 0
    doc = json.loads(capsys.readouterr().out)
    assert (doc["version"], doc["start"], doc["end"], doc["days"], doc["writer"]) == ("parlay-states-audit-v1", "2026-10-09", "2026-10-15", 7, WRITER), \
        "the day it was asked for, not today"
    assert script.main(["--dsn", migrated_database, "states", "--text"]) == 0
    said = capsys.readouterr().out
    assert said.startswith("Auditoría de estados y dependencias de los parlays en sombra · parlay-states-audit-v1") and "Criterio (" in said
    assert script.main(["--dsn", migrated_database, "states"]) == 0
    assert json.loads(capsys.readouterr().out)["days"] == 30, "the plan's thirty days when nothing is asked"
    with pytest.raises(SystemExit):
        script.main(["--dsn", migrated_database, "states", "--days", "0"])
    with psycopg.connect(migrated_database, options=script.READ_ONLY) as as_the_command, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        as_the_command.execute("UPDATE core.fixtures SET kickoff_at = kickoff_at WHERE false")
