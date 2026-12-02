"""The explanation of a parlay, kept BEFORE ITS FIRST MATCH (IA-259, plan piece RP-7): one append-only table, ``ai.parlay_explanations``

WHY THIS EXISTS
---------------
IA-254 keeps the explanation of each pick when it is first seen, because the statistics and the prices of that moment are gone a day later. A parlay
is the same: what it risked, which of its selections was the weakest and which checks it met are known only with the prices and the explanations of
its picks as they were BEFORE the matches. ``parlay-explanation-v1`` (IA-251) writes that explanation from the stored parlay; this table keeps it the
first time a parlay is READY and none of its matches has started, so that the answer to «why were these selections combined and what did the
combination risk?» is the one that was true then, not a rebuild.

WHAT CHANGES
------------
- ``ai.parlay_explanations``: one row per parlay (``UNIQUE (parlay_id)``: the first copy is the original and is never replaced) with the parlay
  and its kind, when it was ready, when the row was built, the kick-off of its first match (``ready_at <= built_at < first_kickoff_at``, checked by
  the table), the verdict (``combinable`` or ``no_combinable``), the checks that failed and the ones that could not be measured, «1 in N», the
  selections as they were (market, selection, odds, lower probability, the verdict of the pick's explanation) and the explanation as JSON. Append-only:
  ``ai.refuse_change()`` refuses UPDATE and DELETE.

Nothing reads it to decide, price or publish; no reader sees it. The worker writes it only under ``FBI_PARLAY_EXPLANATIONS=shadow`` (off by default).
No model is called and nothing is spent. No data is written by the migration.

Downgrade: drops the table.

Revision ID: 0190
Revises: 0189
"""

from __future__ import annotations

from alembic import op

revision = "0190"
down_revision = "0189"
branch_labels = None
depends_on = None

VERDICTS = ("combinable", "no_combinable")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE ai.parlay_explanations (
            id               BIGSERIAL    PRIMARY KEY,
            parlay_id        BIGINT       NOT NULL UNIQUE REFERENCES picks.parlays(id),
            kind             TEXT         NOT NULL,
            source           TEXT         NOT NULL,
            ready_at         TIMESTAMPTZ  NOT NULL,
            built_at         TIMESTAMPTZ  NOT NULL,
            first_kickoff_at TIMESTAMPTZ  NOT NULL,
            version          TEXT         NOT NULL CHECK (version ~ '^parlay-explanation-v[0-9]+$'),
            verdict          TEXT         NOT NULL CHECK (verdict IN ({_in(VERDICTS)})),
            n_legs           SMALLINT     NOT NULL CHECK (n_legs >= 2),
            one_in           INTEGER      CHECK (one_in IS NULL OR one_in >= 1),
            failed           JSONB        NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(failed) = 'array'),
            unmeasured       JSONB        NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(unmeasured) = 'array'),
            legs             JSONB        NOT NULL CHECK (jsonb_typeof(legs) = 'array'),
            explanation      JSONB        NOT NULL CHECK (jsonb_typeof(explanation) = 'object'),
            notes            JSONB        NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(notes) = 'object'),
            code_version     TEXT,
            CHECK (ready_at <= built_at),
            CHECK (built_at < first_kickoff_at)
        );
        CREATE INDEX ai_parlay_explanations_built ON ai.parlay_explanations (built_at DESC);
        COMMENT ON TABLE ai.parlay_explanations IS
          'IA-259: the explanation of a parlay (parlay-explanation-v1) kept the first time it is READY and before its first match, in shadow only '
          '(FBI_PARLAY_EXPLANATIONS); one row per parlay, append-only; no reader reads it.';
    """)
    op.execute("CREATE TRIGGER parlay_explanations_append_only BEFORE UPDATE OR DELETE ON ai.parlay_explanations "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS ai.parlay_explanations")
