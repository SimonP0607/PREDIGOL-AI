"""The full analysis in shadow (IA-249, RP-7.3) in a real database, with a model that answers what each test needs (no network).

A match PrediGol Intelligence analysed, of research level A or B, gets its plan of six questions and its analysis written section by section and
translated; the result is kept in ``ai.analyses`` (append-only) with the ledger rows of its calls; the same input is never asked twice (not even
when the first attempt failed); nothing is called past the week's cap or the capability's month; a match of another level is not taken; and with
the switch off nothing is read. The transaction is rolled back."""

from __future__ import annotations

import json
from dataclasses import replace
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.ai.providers.base import LlmResult, LlmUsage, ProviderError
from fbi.ai.usage import UsageLedger, shared
from fbi.chronicle import analysis as an
from fbi.chronicle import analysis_job as job
from fbi.chronicle import plan_v2
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import MODEL, RUN_AT, SETTINGS, frozen, match  # noqa: F401
from tests.unit.test_chronicle_analysis import ENGLISH, GOOD, spanish
from tests.unit.test_chronicle_plan_v2 import plan as unit_plan
from tests.unit.test_chronicle_verify import CLAIMS

pytestmark = pytest.mark.integration


class Provider:
    """Answers each step with what the plan supports and a faithful translation of whatever it is sent; remembers what it was asked."""

    name = "anthropic"

    def __init__(self, *, fail: str | None = None) -> None:
        self.asked: list[tuple[str, dict[str, Any]]] = []
        self.fail = fail

    def complete_json(self, model: str, request: Any) -> LlmResult:
        body = json.loads(request.user)
        step = an.TRANSLATION_STEP if request.schema_name == an.TRANSLATION_SCHEMA_NAME else body["section"]["code"]
        self.asked.append((step, body))
        if self.fail in (step, "all"):
            raise ProviderError("unavailable", "provider down")
        data = ({"sentences": [{"n": s["n"], "text": ENGLISH[s["es"]]} for s in body["sentences"]]} if step == an.TRANSLATION_STEP
                else spanish(GOOD[step]))
        return LlmResult(data, LlmUsage(input_tokens=6000, output_tokens=2500), "anthropic", model, 900, "req-test")


def built(fid: int) -> job.Builder:
    """The plan of the unit tests for the match under test (the real loader is read in its own tests): same facts, this match's id."""
    def build(conn: psycopg.Connection[Any], fixture_id: int, at: Any) -> plan_v2.Plan | None:
        return replace(unit_plan(), fixture_id=fixture_id, at=at)
    return build


@pytest.fixture(autouse=True)
def claims(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(job, "claims_of", lambda conn, plan: dict(CLAIMS))


def run(db: psycopg.Connection[Any], provider: Provider, fid: int, **kw: Any) -> job.RunReport:
    db.execute("UPDATE core.competitions SET is_tracked = true")
    return job.run(db, SETTINGS, at=RUN_AT, mode_word="shadow", provider=(provider, MODEL), ledger=UsageLedger(shared(db)),
                   cap=kw.pop("cap", Decimal("4.00")), builder=kw.pop("builder", built(fid)), **kw)


def rows(db: psycopg.Connection[Any], fid: int) -> list[dict[str, Any]]:
    cur = db.execute("SELECT status, research_level, content, incomplete, dropped, metrics, calls, usage_ids, cost_usd, plan_hash, input_hash, "
                     "error, version, plan_version FROM ai.analyses WHERE fixture_id = %s ORDER BY id", (fid,))
    names = [d.name for d in cur.description or []]
    return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]


def test_a_match_of_level_a_is_analysed_whole_and_kept_with_the_ledger_rows_of_its_calls(db: psycopg.Connection[Any], world: World,  # noqa: F811
                                                                                        seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    provider = Provider()
    report = run(db, provider, fid)
    assert report.counts["complete"] == 1 and report.counts["errors"] == 0, report.counts
    assert [step for step, _ in provider.asked] == [an.MATTERS, an.WRONG, an.TRANSLATION_STEP]
    [row] = rows(db, fid)
    assert (row["status"], row["research_level"], row["version"], row["plan_version"]) == ("complete", "A", "analysis-v1", "content-plan-v2")
    assert row["incomplete"] == [] and row["dropped"] == [] and row["calls"] == 3 and row["cost_usd"] > 0 and len(row["usage_ids"]) == 3
    assert set(row["content"]["content"]) == {"es", "en"} and row["content"]["complete"] is True and row["metrics"]["check"] == []
    usage = db.execute("SELECT prompt_version, purpose, input_hash FROM ai.usage WHERE id = ANY(%s) ORDER BY id", (row["usage_ids"],)).fetchall()
    assert [u[0] for u in usage] == ["analysis-section-v1", "analysis-section-v1", "analysis-translation-v1"]
    assert {u[1] for u in usage} == {"match_brief"} and {u[2] for u in usage} == {row["input_hash"]}
    assert job.spent_this_week(db, RUN_AT) == row["cost_usd"], "the week's spend is what the ledger says of the analysis"
    with pytest.raises(psycopg.Error, match="append-only"):
        db.execute("UPDATE ai.analyses SET status = 'failed' WHERE fixture_id = %s", (fid,))


def test_the_same_input_is_never_asked_twice(db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    run(db, Provider(), fid)
    again = Provider()
    assert run(db, again, fid).counts["already_tried"] == 1 and again.asked == [] and len(rows(db, fid)) == 1


def test_an_attempt_that_got_no_answer_is_kept_as_failed_and_is_not_retried_until_the_input_changes(db: psycopg.Connection[Any],
                                                                                                   world: World, seed: Seed,  # noqa: F811
                                                                                                   frozen: None) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    assert run(db, Provider(fail="all"), fid).counts["failed"] == 1
    [row] = rows(db, fid)
    assert row["status"] == "failed" and row["content"] is None and row["calls"] >= 1 and row["error"]
    retry = Provider()
    assert run(db, retry, fid).counts["already_tried"] == 1 and retry.asked == []


def test_a_section_that_gets_no_answer_leaves_the_analysis_incomplete_and_says_where(db: psycopg.Connection[Any], world: World,  # noqa: F811
                                                                                     seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    assert run(db, Provider(fail=an.WRONG), fid).counts["incomplete"] == 1
    [row] = rows(db, fid)
    assert row["status"] == "incomplete" and row["content"]["complete"] is False
    assert any(line.startswith(f"{an.WRONG}:") for line in row["incomplete"]) and row["error"] is not None


def test_nothing_is_called_past_the_weeks_cap_or_the_capabilitys_month(db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
                                                                      frozen: None, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    provider = Provider()
    assert run(db, provider, fid, cap=Decimal("0")).counts["piece_week_cap"] == 1 and provider.asked == [] and rows(db, fid) == []
    monkeypatch.setattr(job, "spent_this_month", lambda conn, at: Decimal("1000"))
    assert run(db, provider, fid).counts["piece_month_cap"] == 1 and provider.asked == [] and rows(db, fid) == []
    assert job.week_cap({"FBI_ANALYSIS_V1_WEEK_USD": "9"}) == Decimal("4.00"), "the environment may only lower the cap"
    assert job.week_cap({"FBI_ANALYSIS_V1_WEEK_USD": "1.5"}) == Decimal("1.5")


def test_a_match_that_is_not_of_level_a_or_b_is_not_taken(db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    db.execute("UPDATE core.competitions SET provider_league_id = 999999, tier = NULL WHERE id = "
               "(SELECT cs.competition_id FROM core.fixtures f JOIN core.competition_seasons cs ON cs.id = f.competition_season_id WHERE f.id = %s)",
               (fid,))
    provider = Provider()
    report = run(db, provider, fid)
    assert report.counts["level_D"] + report.counts["level_C"] == 1 and provider.asked == [] and rows(db, fid) == []


def test_with_the_switch_off_nothing_is_read_and_nothing_is_called(db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
                                                                  frozen: None, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    fid, _packet, _ids = match(db, world, seed)
    monkeypatch.delenv("FBI_ANALYSIS_V1", raising=False)
    provider = Provider()
    report = job.run(db, SETTINGS, at=RUN_AT, provider=(provider, MODEL), builder=built(fid))
    assert (report.mode, report.status, dict(report.counts)) == ("off", "off", {}) and provider.asked == [] and rows(db, fid) == []
    assert job.run_job(db, at=RUN_AT).mode == "off"
    for word in ("", "on", "true", "shadow-off", "1"):
        assert job.mode({"FBI_ANALYSIS_V1": word}) == "off"
    assert job.mode({"FBI_ANALYSIS_V1": " Shadow "}) == "shadow"


def test_a_match_is_attempted_at_most_three_times_a_day_even_when_its_input_keeps_changing(db: psycopg.Connection[Any], world: World,  # noqa: F811
                                                                                          seed: Seed, frozen: None,  # noqa: F811
                                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    fid, _packet, _ids = match(db, world, seed)
    for n in range(job.MAX_PER_DAY):
        monkeypatch.setattr(job, "claims_of", lambda conn, plan, n=n: dict(CLAIMS) | {"E:900": f"otra versión {n}"})
        assert run(db, Provider(fail="all"), fid).counts["failed"] == 1
    monkeypatch.setattr(job, "claims_of", lambda conn, plan: dict(CLAIMS) | {"E:900": "una más"})
    last = Provider()
    assert run(db, last, fid).counts["day_cap"] == 1 and last.asked == [] and len(rows(db, fid)) == job.MAX_PER_DAY
