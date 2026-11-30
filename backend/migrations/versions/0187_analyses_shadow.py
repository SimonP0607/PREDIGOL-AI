"""The full analysis of a match, kept in shadow (IA-249, plan piece RP-7.3): one append-only table, ``ai.analyses``

WHY THIS EXISTS
---------------
IA-248 wrote, as a pure module (``fbi.chronicle.analysis``, ``analysis-v1``), the six-question analysis of a match: four sections by template,
two (what matters, what can go wrong) worded by the small model and checked sentence by sentence, then translated and checked again. Nothing
measured it with real matches. This table keeps every attempt so that the share of complete analyses, the sentences dropped and why, the cost and
the parity of the two languages can be read from the database before anybody is shown one word of it.

WHAT CHANGES
------------
- ``ai.analyses``: one row per attempt of a match - the plan (``content-plan-v2``) as JSON and its hash, the research level of the match (A or
  B: the job does not look at the rest), the outcome (``complete``, ``incomplete``, ``failed``), the analysis as JSON (both languages, six
  sections) when one was made, the reasons it is not whole, the sentences dropped with why, the measures, the number of calls, the ledger rows
  of the calls and their cost. Append-only: ``ai.refuse_change()`` refuses UPDATE and DELETE.

Nothing reads it to decide, price or publish; no reader sees it (``FBI_MATCH_INTELLIGENCE`` is off). The worker writes it only under
``FBI_ANALYSIS_V1=shadow`` (off by default). No data is written by the migration.

Downgrade: drops the table.

Revision ID: 0187
Revises: 0186
"""

from __future__ import annotations

from alembic import op

revision = "0187"
down_revision = "0186"
branch_labels = None
depends_on = None

SHA256 = "^[0-9a-f]{64}$"
STATUSES = ("complete", "incomplete", "failed")
LEVELS = ("A", "B")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE ai.analyses (
            id               BIGSERIAL      PRIMARY KEY,
            fixture_id       BIGINT         NOT NULL REFERENCES core.fixtures(id),
            created_at       TIMESTAMPTZ    NOT NULL,
            plan_at          TIMESTAMPTZ    NOT NULL,
            version          TEXT           NOT NULL CHECK (version ~ '^analysis-v[0-9]+$'),
            plan_version     TEXT           NOT NULL CHECK (plan_version ~ '^content-plan-v[0-9]+$'),
            verify_version   TEXT           NOT NULL CHECK (verify_version ~ '^chronicle-verify-v[0-9]+$'),
            research_level   TEXT           NOT NULL CHECK (research_level IN ({_in(LEVELS)})),
            plan_hash        TEXT           NOT NULL CHECK (plan_hash ~ '{SHA256}'),
            input_hash       TEXT           NOT NULL CHECK (input_hash ~ '{SHA256}'),
            plan             JSONB          NOT NULL CHECK (jsonb_typeof(plan) = 'object'),
            status           TEXT           NOT NULL CHECK (status IN ({_in(STATUSES)})),
            content          JSONB          CHECK (content IS NULL OR jsonb_typeof(content) = 'object'),
            incomplete       JSONB          NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(incomplete) = 'array'),
            dropped          JSONB          NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(dropped) = 'array'),
            metrics          JSONB          NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(metrics) = 'object'),
            calls            INTEGER        NOT NULL DEFAULT 0 CHECK (calls >= 0),
            usage_ids        JSONB          NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(usage_ids) = 'array'),
            provider         TEXT,
            model            TEXT,
            cost_usd         NUMERIC(12, 6) NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
            error            TEXT           CHECK (error IS NULL OR length(error) <= 300),
            code_version     TEXT,
            CHECK ((status = 'failed') = (content IS NULL)),
            CHECK (status <> 'complete' OR incomplete = '[]'::jsonb),
            CHECK (status <> 'incomplete' OR incomplete <> '[]'::jsonb),
            CHECK (plan_at <= created_at)
        );
        CREATE INDEX ai_analyses_fixture ON ai.analyses (fixture_id, id DESC);
        CREATE INDEX ai_analyses_created ON ai.analyses (created_at DESC);
        CREATE INDEX ai_analyses_input ON ai.analyses (fixture_id, input_hash);
        COMMENT ON TABLE ai.analyses IS
          'IA-249: the full analysis of a match (analysis-v1: six questions, two languages), one row per attempt, in shadow only '
          '(FBI_ANALYSIS_V1); append-only; no reader reads it.';
    """)
    op.execute("CREATE TRIGGER analyses_append_only BEFORE UPDATE OR DELETE ON ai.analyses "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS ai.analyses")
