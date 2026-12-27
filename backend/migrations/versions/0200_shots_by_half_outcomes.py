"""market.fixture_outcomes learns the shots and the shots on target of each half (sixth axis of the owner, IA-568)

WHY THIS EXISTS
---------------
PrediGol states how many shots each half of a match will have (``fbi.market.half_counts``), and what it states has to be graded against what
happened. The answer that brings the corners of a half (``GET /fixtures/statistics?half=true``, PM-05-01) brings the shots too, and they have
been kept in ``core.fixture_team_stats_period`` since then: 47,318 of 47,543 matches have the four figures and add up to the total (26 Dec 2026).

WHAT CHANGES
------------
Eight columns are appended to the view, after every existing one (``CREATE OR REPLACE VIEW`` keeps the columns, their order, the grants and the
views that read it): ``shots_1h_*``, ``shots_2h_*``, ``shots_on_target_1h_*`` and ``shots_on_target_2h_*``, home and away. Each figure is KNOWN by
the proof migration 0177 asks of the corners: the four figures came, the halves add up to the match total for that statistic and, for the second
half, there was no extra time. Otherwise NULL, which means «not known», never zero.

The view is the one of 0092 (read from that file, which is never edited) with ONE reading of the statistics by half for the three counts: the
corners' four columns come out of it word for word as 0177 wrote them (``tests/integration/test_shots_halves_db.py`` holds the two definitions
equal), and a match is looked up once, not twice. Additive and idempotent: no table changes, no row is written, ``lock_timeout`` 10 s. Downgrade
drops the view and creates it again as 0177 left it.

Revision ID: 0200
Revises: 0199
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic import op

revision = "0200"
down_revision = "0199"
branch_labels = None
depends_on = None

VIEW = "market.fixture_outcomes"
COUNTS = ("corners", "shots", "shots_on_target")


def _before() -> ModuleType:
    """Migration 0177, which holds the view as it is before this one."""
    spec = importlib.util.spec_from_file_location("migration_0177", Path(__file__).with_name("0177_corners_by_half_outcomes.py"))
    if spec is None or spec.loader is None:  # pragma: no cover - 0177 is never moved
        raise RuntimeError("migration 0177 is not beside this one")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _columns() -> str:
    out = []
    for count in COUNTS:
        for period, known in (("1h", f"c.{count}_known"), ("2h", f"c.{count}_known AND NOT o.extra_time")):
            out += [f"CASE WHEN {known} THEN c.{count}_{period}_{side} END AS {count}_{period}_{side}" for side in ("home", "away")]
    return ",\n       ".join(out)


def _figures() -> str:
    out = []
    for count in COUNTS:
        out.append(f"(count(p.{count}) = 4 AND bool_or(a.fixture_id IS NOT NULL AND '{count}' = ANY(a.sums_ok))) AS {count}_known")
        out += [f"max(p.{count}) FILTER (WHERE p.period = '{period}' AND p.team_side = '{side}') AS {count}_{period}_{side}"
                for period in ("1h", "2h") for side in ("home", "away")]
    return ",\n               ".join(out)


HALVES = f"""
CREATE OR REPLACE VIEW {VIEW} AS
SELECT o.*,
       {_columns()}
  FROM ({{base}}) o
  LEFT JOIN LATERAL (
        SELECT {_figures()}
          FROM core.fixture_team_stats_period p
          LEFT JOIN core.fixture_period_asks a ON a.fixture_id = p.fixture_id
         WHERE p.fixture_id = o.fixture_id AND p.source = 'api-football') c ON true
"""

COMMENT = (
    "One row per finished match: every figure a settlement rule can read (market.settlement_rules.columns). "
    "Goals are the 90-minute score (core.fixture_results), halves from the half-time score (NULL when it is missing or "
    "impossible). Statistics are NULL after extra time. Cards by period come from core.fixture_event_kinds (events-v1); the "
    "match total falls back on the team statistics. Corners (PM-05-03), shots and shots on target (IA-568) by half come from "
    "core.fixture_team_stats_period and are known only when the four figures came and the halves add up to the match total (the "
    "second half also not after extra time). NULL means not known, never zero. A view: no storage, never stale."
)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(HALVES.replace("{base}", _before().base_sql()))
    op.execute(f"COMMENT ON VIEW {VIEW} IS '{COMMENT}'")


def downgrade() -> None:
    before = _before()
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"DROP VIEW IF EXISTS {VIEW}")
    op.execute(before.HALVES.replace("{base}", before.base_sql()))
    op.execute(f"COMMENT ON VIEW {VIEW} IS '{before.COMMENT}'")
