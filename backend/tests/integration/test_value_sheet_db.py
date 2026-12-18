"""RP-12.1 against a real database: the readers run on the migrated schema, read only, and the whole sheet builds from them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_value_sheet

from fbi.ai import value_sheet, value_sheet_readers, value_sheet_user_readers
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import RUN_AT

pytestmark = pytest.mark.integration

NARRATIVE_ROW = (
    "INSERT INTO ai.user_narratives (fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, status, content, "
    "rejected, provider, model, attempts, usage_ids, cost_usd) VALUES (%s, %s, %s, 1, %s, %s, %s, %s, %s, '[]', %s, %s, 1, '{}', %s)"
)
CHRONICLE_ROW = (
    "INSERT INTO ai.chronicles (fixture_id, created_at, plan_at, version, plan_version, classes_version, verify_version, plan_hash, "
    "plan, status, content, route, cost_usd) VALUES (%s, %s, %s, 'chronicle-v4', 'content-plan-v1', 'claim-classes-v1', "
    "'chronicle-verify-v1', %s, %s, %s, %s, %s, %s)"
)


def test_the_readers_and_the_sheet_run_on_the_migrated_schema(migrated_database: str) -> None:
    now = datetime.now(UTC)
    with psycopg.connect(migrated_database) as conn:
        c = value_sheet_readers.counts(conn, since=now - timedelta(days=7), until=now)
        assert isinstance(c, value_sheet.Counts)
        doc = ia_value_sheet.build(conn, now=now, days=7)
        conn.rollback()
    assert doc["version"] == "value-sheet-v2" and doc["decides"] is False and len(doc["processes"]) == len(value_sheet.PROCESSES)
    assert doc["days"] == 7 and doc["since"] < doc["until"]


def test_the_useful_chronicles_are_counted_among_the_ones_the_model_wrote(db: psycopg.Connection[Any],
                                                                          world: World) -> None:  # noqa: F811
    """IA-378: the update after the line-up (``route = 'none'``, its base's status, no cost) is no chronicle the model wrote. The sheet
    counted it among the valid ones, and on 14-dic-2026 there were more valid ones (2.104) than written (1.601): it stopped."""
    fid = world.fixture()
    rows = (("batch", "ok", "0.002"), ("batch", "partial", "0.002"), ("batch", "invalid_output", "0.002"),
            ("none", "ok", "0"), ("none", "partial", "0"), ("none", "ok", "0"), ("none", "ok", "0"))
    for i, (route, status, cost) in enumerate(rows):
        content = Jsonb({"es": {}, "en": {}}) if status in ("ok", "partial") else None
        db.execute(CHRONICLE_ROW, (fid, RUN_AT + timedelta(minutes=i), RUN_AT, "a" * 64, Jsonb({}), status, content, route, Decimal(cost)))
    c = value_sheet_readers.counts(db, since=RUN_AT - timedelta(hours=1), until=RUN_AT + timedelta(hours=1))
    assert (c.chronicles_written, c.chronicles_valid) == (3, 2)
    line = next(x for x in value_sheet.sheet({}, {}, c, days=7)["processes"] if x["key"] == "cronica_v4")
    assert line["units"] == 3 and line["useful"] == 2 and line["useful_share"]["counted"] == 2 and line["useful_share"]["cases"] == 3


def test_the_readers_chronicle_counts_the_answers_of_the_model_and_the_accepted_ones_ia387(db: psycopg.Connection[Any],
                                                                                         world: World) -> None:  # noqa: F811
    """IA-387: the readers' chronicle line counts each answer the model gave (a row with its provider: accepted, rejected, invalid or
    failed) and, useful, the accepted ones - never a repass or a carried chronicle (``recheck``) nor the basic one (``template``)."""
    fid = world.fixture()
    rows = (("user-narrative-v3", "ok", "anthropic", "claude-haiku-5-5", "0.004"),
            ("user-narrative-v3", "rejected", "anthropic", "claude-haiku-5-5", "0.004"),
            ("user-narrative-v3", "invalid_output", "anthropic", "claude-haiku-5-5", "0.004"),
            ("user-narrative-v3", "failed", "anthropic", "claude-haiku-5-5", "0"),
            ("user-narrative-v3", "ok", None, "recheck", "0"),
            ("user-narrative-v0", "ok", None, "template", "0"))
    for i, (version, status, provider, model, cost) in enumerate(rows):
        content = Jsonb({"es": [], "en": [], "sources": []}) if status == "ok" else None
        db.execute(NARRATIVE_ROW, (fid, RUN_AT + timedelta(minutes=i), version, RUN_AT, "a" * 64, f"{i:x}" * 64, status, content, provider,
                                   model, Decimal(cost)))
    answers, accepted = value_sheet_user_readers.readers_counts(db, since=RUN_AT - timedelta(hours=1), until=RUN_AT + timedelta(hours=1))
    assert (answers, accepted) == (4, 1)
    c = value_sheet.Counts(readers_answers=answers, readers_accepted=accepted)
    line = next(x for x in value_sheet.sheet({}, {}, c, days=7)["processes"] if x["key"] == "cronica_lectores")
    assert line["units"] == 4 and line["useful"] == 1 and line["useful_share"]["cases"] == 4
