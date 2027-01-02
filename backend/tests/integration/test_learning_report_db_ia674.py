"""IA-674 on a real database: the report of a Monday reads the newest firm account of each match of its week and the seal it was made against, is made once, is never written over, and only
the owner is shown it."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.app import create_app
from fbi.api.contracts.intelligence.learning_report import LearningReport
from fbi.api.deps import get_db
from fbi.api.security import optional_principal
from fbi.api.services.aftermath import account, learning, seal
from fbi.chronicle import learning_job as job
from fbi.core.calendar import day_start
from fbi.intel import calibration_watch
from fbi.research import exp_protocol
from fbi.research.protocol import fingerprint
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, principal
from tests.unit.account_matches import content as seal_content
from tests.unit.account_matches import the_account

pytestmark = pytest.mark.integration

MONDAY = date(2027, 1, 18)
AT = day_start(MONDAY) + timedelta(hours=7, minutes=15)
END = day_start(date(2027, 1, 17))
ACCOUNT = the_account()
SEAL = seal_content()


class Week:
    """Finished matches of the seeded league, with their seals and their accounts."""

    def __init__(self, db: psycopg.Connection[Any], seed: Seed) -> None:
        self.db, self.seed, self.n = db, seed, 0

    def match(self, kickoff: datetime, *, stages: tuple[str, ...] = (account.PROVISIONAL, account.FIRM), happened: bool = True, sealed: bool = True) -> int:
        self.n += 1
        fid = int(scalar(self.db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at, status_group, status_short) "
            "VALUES (%s, %s, %s, %s, %s, 'finished', 'FT') RETURNING id", (674_000 + self.n, self.seed.season_id, self.seed.home_team_id, self.seed.away_team_id, kickoff))))
        seal_id = None
        if sealed:
            seal_id = scalar(self.db.execute(
                "INSERT INTO intel.match_seals (fixture_id, kickoff_at, first_sealed_at, sealed_at, version, complete, content, digest, code_version) "
                "VALUES (%s, %s, %s, %s, %s, true, %s, %s, 'prueba') RETURNING id",
                (fid, kickoff, kickoff - timedelta(minutes=45), kickoff - timedelta(minutes=5), seal.VERSION, Jsonb(SEAL), seal.digest(SEAL))))
        for i, stage in enumerate(stages):
            what = {**ACCOUNT, "expected": [{**e, "happened": happened if stage != account.PROVISIONAL else None} for e in ACCOUNT["expected"]]}
            self.db.execute("INSERT INTO intel.match_accounts (fixture_id, kickoff_at, stage, version, seal_id, made_at, data_at, unexpected, least_p, content, changes, digest, code_version) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, true, 0.17, %s, '[]', %s, 'prueba')",
                            (fid, kickoff, stage, account.VERSION, seal_id, kickoff + timedelta(hours=3 + 24 * i), kickoff + timedelta(hours=2 + 24 * i), Jsonb(what), seal.digest(what)))
        return fid


@pytest.fixture()
def week(db: psycopg.Connection[Any], seed: Seed) -> Week:
    return Week(db, seed)


def make(db: psycopg.Connection[Any], at: datetime = AT) -> job.Made:
    return job.make(db, at=at, code_version="prueba")


def test_it_reads_the_newest_firm_account_of_each_match_of_the_week(db: psycopg.Connection[Any], week: Week) -> None:
    inside = [week.match(END - timedelta(hours=1)), week.match(END - timedelta(days=6, hours=23))]
    week.match(END + timedelta(hours=1))                                   # Sunday: it has no firm account on Monday morning, and is of the next report
    week.match(END - timedelta(days=2), stages=(account.PROVISIONAL,))     # nobody made its firm one
    late = week.match(END - timedelta(days=3), stages=(account.PROVISIONAL, account.FIRM, account.CORRECTED), sealed=False)
    held = job.accounts(db, END - timedelta(days=7), END)
    assert {a.match for a in held} == {*inside, late} and {a.seal is None for a in held if a.match == late} == {True}
    assert all(e["happened"] is True for a in held for e in a.content["expected"]), "never the provisional one"
    rows = {str(t.group).split(":")[0] for a in held if a.match != late for t in learning.told(a)}
    assert {"tramo", "liga", "cronica", "once", "inesperado"} <= rows, "the seal is read for what was said of the men and of each idea"
    made = make(db)
    assert made.content["accounts"] == {"matches": 3, "with_figures": 3, "unexpected": 3, "usual": 0.0822} and made.week == MONDAY


def test_it_is_made_once_and_never_written_over(db: psycopg.Connection[Any], week: Week) -> None:
    week.match(END - timedelta(days=1))
    first = make(db)
    assert (first.kept, first.rows) == (True, 1) and first.content["conclusions"], "what the studies of the axis found is told in the first one"
    told = [c["key"] for c in (*first.content["conclusions"], *first.content["held_back"]) if c["key"].startswith("estudio:")]
    assert told and len(told) == len(set(told)), "each once, as it stands (IA-703)"
    week.match(END - timedelta(days=2))
    again = make(db, AT + timedelta(days=3))
    assert (again.kept, again.content) == (False, first.content), "any day of the same week it is the report of that Monday"
    row = db.execute("SELECT week, since, until, conclusions, digest FROM intel.learning_reports").fetchall()
    assert row == [(MONDAY, END - timedelta(days=7), END, len(first.content["conclusions"]), seal.digest(first.content))]
    with pytest.raises(psycopg.Error, match="append-only"), db.transaction():
        db.execute("UPDATE intel.learning_reports SET conclusions = 0")


def test_what_was_told_one_monday_is_not_told_the_next(db: psycopg.Connection[Any], week: Week) -> None:
    week.match(END - timedelta(days=1))
    first = make(db)
    second = make(db, AT + timedelta(days=7))
    assert second.kept and second.week == MONDAY + timedelta(days=7)
    assert not {(c["key"], c["rung"]) for c in second.content["conclusions"]} & {(c["key"], c["rung"]) for c in first.content["conclusions"]}


def test_a_verdict_a_withdrawal_and_the_hypotheses_are_read(db: psycopg.Connection[Any]) -> None:
    protocol = exp_protocol.EXPERIMENTS["EXP-E4"]
    db.execute("INSERT INTO analytics.experiment_verdicts (experiment, protocol_version, protocol_fingerprint, verdict, reason, n, mean, low, high, computed_at, recorded_at, recorded_by) "
               "VALUES ('EXP-E4', %s, %s, 'abandono', 'no mejora al de ahora', 4153, 0.002, 0.001, 0.003, %s, %s, 'system')", (protocol.version, fingerprint(protocol), END, END))
    seen = {"n": 3000, "matches": 1500, "said": 0.55, "happened": 0.5, "off": True, "worse": False}
    for gate, criteria in ((calibration_watch.VERSION, {"watch": seen}), ("gate-c-v2", {"replaced_by": 7})):
        db.execute("INSERT INTO intel.promotions (at, entity, market_key, model_name, from_role, to_role, gate_version, criteria, reason, decided_by) "
                   "VALUES (%s, 'calibrator', 'BTTS', 'dixon_coles', 'CHAMPION', 'RETIRED', %s, %s, 'prueba', 'system')", (END, gate, Jsonb(criteria)))
    for i, (status, by) in enumerate((("PROPOSED", None), ("ACCEPTED", None), ("ARCHIVED", "rule"), ("ARCHIVED", 7))):
        db.execute("INSERT INTO analytics.research_hypotheses (proposed_by, title, hypothesis, rationale, status, created_at, decided_at, stage_history) "
                   "VALUES ('ai', %s, 'x', 'x', %s, %s, %s, %s)",
                   (f"Hipótesis {i}", status, END - timedelta(days=30), None if status == "PROPOSED" else END - timedelta(days=2), Jsonb([{"by": by}])))
    content = make(db).content
    every = [*content["conclusions"], *content["held_back"]]  # five a Monday, and the studies of these days are more: the alarm's may be told the next one
    told = {c["key"].split(":")[0]: c for c in every}
    assert told["prueba"]["es"] == "El modelo nuevo de tarjetas no acierta más que el que usa la página." and told["alarma"]["figures"] == {"n": 3000, "matches": 1500, "said": 0.55, "happened": 0.5}
    assert sum(1 for c in every if c["key"].startswith("alarma")) == 1, "a correction that leaves for a better one is not the alarm's doing"
    assert (content["counts"]["waiting"], content["counts"]["in_test"], content["counts"]["archived"]) == (1, 1, 1)


def test_the_sample_of_a_verdict_is_told_in_matches_whatever_its_test_counts(db: psycopg.Connection[Any]) -> None:
    """IA-688: EXP-E9 counts days and EXP-E11 forecasts; the report says how many matches are behind them."""
    for key, n, population in (("EXP-E9", 56, {"matches_judged": 2310}), ("EXP-E10", 1612, {"looked": True})):
        protocol = exp_protocol.EXPERIMENTS[key]
        db.execute("INSERT INTO analytics.experiment_verdicts (experiment, protocol_version, protocol_fingerprint, verdict, reason, n, mean, low, high, population, computed_at, recorded_at, "
                   "recorded_by) VALUES (%s, %s, %s, 'abandono', 'la variable no aporta', %s, 0.002, 0.001, 0.003, %s, %s, %s, 'system')",
                   (key, protocol.version, fingerprint(protocol), n, Jsonb(population), END, END))
    told = {c["key"].split(":")[1]: c["sample_es"] for c in make(db).content["conclusions"] if c["key"].startswith("prueba:")}
    assert told == {key: f"{n} partidos, con la prueba escrita antes de mirarlos" for key, n in (("EXP-E9", "2.310"), ("EXP-E10", "1.612"))}


def test_a_look_writes_nothing(db: psycopg.Connection[Any], week: Week) -> None:
    week.match(END - timedelta(days=1))
    assert job.make(db, at=AT, code_version="look", keep=False).kept is False
    assert scalar(db.execute("SELECT count(*) FROM intel.learning_reports")) == 0


def ask(db: psycopg.Connection[Any], query: str = "", role: str = "SUPER_ADMIN") -> Any:
    app = create_app()
    app.dependency_overrides[optional_principal] = lambda: principal(role)

    def connection() -> Any:
        with db.cursor(row_factory=dict_row):
            yield db

    app.dependency_overrides[get_db] = connection
    return TestClient(app, headers=SAME_SITE).get(f"/api/v1/admin/intelligence/learning{query}")


def test_the_owner_reads_any_of_them_and_nobody_else_does(db: psycopg.Connection[Any], week: Week) -> None:
    assert ask(db).status_code == 404, "there is none yet"
    fid = week.match(END - timedelta(days=1))
    make(db)
    make(db, AT + timedelta(days=7))
    newest = LearningReport.model_validate(ask(db).json()["data"])
    assert newest.week == MONDAY + timedelta(days=7) and newest.weeks == [MONDAY + timedelta(days=7), MONDAY]
    first = LearningReport.model_validate(ask(db, f"?week={MONDAY}").json()["data"])
    assert first.week == MONDAY and [c.rung for c in first.conclusions.items][:2] == ["prueba", "adelante"] and first.head.es.startswith("Del 10 de enero al 16 de enero: 1 partido con cuenta; 1 inesperado (100 de cada 100;")
    listed, = first.unexpected.items
    assert (listed.match.fixture_id, listed.pct, listed.match.kickoff_at) == (fid, round(100 * ACCOUNT["surprise"]["least"]["p"]), END - timedelta(days=1)) and listed.what.es and listed.match.home.name
    assert newest.unexpected.items == [], "that match is not of the week after"
    assert ask(db, "?week=2027-01-19").status_code == 404 and ask(db, role="USER").status_code == 403
