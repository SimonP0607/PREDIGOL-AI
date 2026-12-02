"""The explanation of a pick, kept AT THE MOMENT IT WAS CHOSEN (IA-254, plan piece RP-7): one append-only table, ``ai.pick_explanations``

WHY THIS EXISTS
---------------
IA-251 explains a pick in six parts from the plan of six questions as of the pick's own moment. The first reading in production (1 Dec 2026, 50
picks of parlays) found that 49 of 50 could not be rebuilt: the statistics documents are replaced by every nightly pass and the prices in force are
today's, so a pick explained a day later has lost the facts it was chosen with. The original evidence of a pick before kick-off is therefore kept
only if it is written WHEN the pick is first seen. This table keeps it: the explanation (both languages), the basic chronicle of the match (both
languages), what could be read and what was missing, and the moment it was built, which is always before kick-off.

WHAT CHANGES
------------
- ``ai.pick_explanations``: one row per pick (``UNIQUE (pick_id)``: the first copy is the original and is never replaced) with the pick and its
  fixture, when it was decided, when the row was built (``built_at`` < kick-off, checked by the table), the verdict (``explicable``,
  ``en_conflicto``, ``sin_respaldo``), the conflicts, whether any statistics document of that moment could be read (``rebuildable``), the
  explanation as JSON, the basic chronicle as JSON when it could be made, the notes of what was read, and the code version. Append-only:
  ``ai.refuse_change()`` refuses UPDATE and DELETE.

Nothing reads it to decide, price or publish; no reader sees it. The worker writes it only under ``FBI_PICK_EXPLANATIONS=shadow`` (off by default). No
model is called and nothing is spent. No data is written by the migration.

Downgrade: drops the table.

Revision ID: 0188
Revises: 0187
"""

from __future__ import annotations

from alembic import op

revision = "0188"
down_revision = "0187"
branch_labels = None
depends_on = None

VERDICTS = ("explicable", "en_conflicto", "sin_respaldo")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE ai.pick_explanations (
            id             BIGSERIAL    PRIMARY KEY,
            pick_id        BIGINT       NOT NULL UNIQUE REFERENCES picks.picks(id),
            fixture_id     BIGINT       NOT NULL REFERENCES core.fixtures(id),
            decided_at     TIMESTAMPTZ  NOT NULL,
            built_at       TIMESTAMPTZ  NOT NULL,
            kickoff_at     TIMESTAMPTZ  NOT NULL,
            version        TEXT         NOT NULL CHECK (version ~ '^pick-explanation-v[0-9]+$'),
            basic_version  TEXT         CHECK (basic_version IS NULL OR basic_version ~ '^basic-chronicle-v[0-9]+$'),
            plan_hash      TEXT         NOT NULL CHECK (plan_hash ~ '^[0-9a-f]{{64}}$'),
            verdict        TEXT         NOT NULL CHECK (verdict IN ({_in(VERDICTS)})),
            conflicts      JSONB        NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(conflicts) = 'array'),
            rebuildable    BOOLEAN      NOT NULL,
            explanation    JSONB        NOT NULL CHECK (jsonb_typeof(explanation) = 'object'),
            basic          JSONB        CHECK (basic IS NULL OR jsonb_typeof(basic) = 'object'),
            notes          JSONB        NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(notes) = 'object'),
            code_version   TEXT,
            CHECK (decided_at <= built_at),
            CHECK (built_at < kickoff_at),
            CHECK ((basic IS NULL) = (basic_version IS NULL))
        );
        CREATE INDEX ai_pick_explanations_fixture ON ai.pick_explanations (fixture_id);
        CREATE INDEX ai_pick_explanations_built ON ai.pick_explanations (built_at DESC);
        COMMENT ON TABLE ai.pick_explanations IS
          'IA-254: the explanation of a pick (pick-explanation-v1) and the basic chronicle of its match, kept the first time the pick is seen, before '
          'kick-off, in shadow only (FBI_PICK_EXPLANATIONS); one row per pick, append-only; no reader reads it.';
    """)
    op.execute("CREATE TRIGGER pick_explanations_append_only BEFORE UPDATE OR DELETE ON ai.pick_explanations "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS ai.pick_explanations")
