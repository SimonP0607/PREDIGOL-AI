"""The pre-registered hypotheses and the daily reports of the parlay laboratory (IA-260, plan pieces RP-9 and RP-11): two append-only tables.

WHY THIS EXISTS
---------------
The laboratory (IA-257) registers hundreds of combinations a day, but they come from the same few dozen matches, so no figure over them is evidence
until a hypothesis has been written down BEFORE its data exists and judged only on what happened after. Two tables make that auditable:

- ``ai.parlay_lab_hypotheses``: one row per hypothesis (``UNIQUE (key)``): what group is compared with what baseline, on which metric, in which expected
  direction, with its moment of registration and the hash of its definition. A hypothesis is never edited or deleted (``ai.refuse_change()``); to change
  one, register another with a new key. Only the combinations known after ``registered_at`` count for it.
- ``ai.parlay_lab_reports``: one row per product day (``UNIQUE (rule_version, day)``): the evaluation of the laboratory as it was at ``built_at``
  (overall figures, groups, effective sample, hypotheses and their rung). History cannot be rewritten: the day's report is written once.

Nothing reads them to decide, price or publish; no reader sees them. The worker writes them only under ``FBI_PARLAY_LAB=shadow``. No model is called
and nothing is spent. The migration writes no data.

Downgrade: drops both tables.

Revision ID: 0191
Revises: 0190
"""

from __future__ import annotations

from alembic import op

revision = "0191"
down_revision = "0190"
branch_labels = None
depends_on = None

METRICS = ("hit_rate", "optimism", "roi")
DIRECTIONS = ("greater", "less", "different")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE ai.parlay_lab_hypotheses (
            id              BIGSERIAL    PRIMARY KEY,
            key             TEXT         NOT NULL UNIQUE CHECK (key ~ '^[a-z0-9_]{{3,80}}$'),
            title           TEXT         NOT NULL,
            statement       TEXT         NOT NULL,
            metric          TEXT         NOT NULL CHECK (metric IN ({_in(METRICS)})),
            direction       TEXT         NOT NULL CHECK (direction IN ({_in(DIRECTIONS)})),
            group_filter    JSONB        NOT NULL CHECK (jsonb_typeof(group_filter) = 'object'),
            baseline_filter JSONB        NOT NULL CHECK (jsonb_typeof(baseline_filter) = 'object'),
            related         JSONB        NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(related) = 'array'),
            definition_sha  TEXT         NOT NULL CHECK (definition_sha ~ '^[0-9a-f]{{64}}$'),
            rule_version    TEXT         NOT NULL CHECK (rule_version ~ '^parlay-lab-patterns-v[0-9]+$'),
            registered_at   TIMESTAMPTZ  NOT NULL,
            code_version    TEXT
        );
        COMMENT ON TABLE ai.parlay_lab_hypotheses IS
          'IA-260: pre-registered hypotheses of the parlay laboratory; only combinations known after registered_at count for each; append-only.';
        CREATE TABLE ai.parlay_lab_reports (
            id           BIGSERIAL    PRIMARY KEY,
            rule_version TEXT         NOT NULL CHECK (rule_version ~ '^parlay-lab-report-v[0-9]+$'),
            day          DATE         NOT NULL,
            built_at     TIMESTAMPTZ  NOT NULL,
            payload      JSONB        NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
            code_version TEXT,
            UNIQUE (rule_version, day)
        );
        COMMENT ON TABLE ai.parlay_lab_reports IS
          'IA-260: the daily evaluation of the parlay laboratory as it was when built (one per product day); append-only.';
    """)
    for table in ("parlay_lab_hypotheses", "parlay_lab_reports"):
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON ai.{table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS ai.parlay_lab_reports")
    op.execute("DROP TABLE IF EXISTS ai.parlay_lab_hypotheses")
