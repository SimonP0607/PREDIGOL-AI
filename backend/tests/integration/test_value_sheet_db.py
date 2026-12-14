"""RP-12.1 against a real database: the readers run on the migrated schema, read only, and the whole sheet builds from them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_value_sheet

from fbi.ai import value_sheet, value_sheet_readers
from tests.integration.test_match_forecast import World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import RUN_AT

pytestmark = pytest.mark.integration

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
    assert doc["version"] == "value-sheet-v1" and doc["decides"] is False and len(doc["processes"]) == len(value_sheet.PROCESSES)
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
    line = next(x for x in value_sheet.sheet({}, {}, c, days=7)["processes"] if x["key"] == "cronicas")
    assert line["units"] == 3 and line["useful"] == 2 and line["useful_share"]["counted"] == 2 and line["useful_share"]["cases"] == 3
