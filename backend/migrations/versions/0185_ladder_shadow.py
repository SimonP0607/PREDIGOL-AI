"""The shadow of the coherent line ladder (plan RP-2.2, ``LAD-P1``): the stored figure and the projected ones side by side, one photograph per match, append-only

WHY THIS EXISTS
---------------
``fbi.forecasting.ladder`` says what the figures of a goals market would be if its lines were one distribution; ``fbi.forecasting.ladder_eval`` fixes, before any
window is measured, when that answer may replace the stored one. To judge it on what happened there must be, for each match, the figures AS THEY WERE a few hours
before kick-off, the projection of the same figures, and nothing that was learned afterwards. This migration is that store; nothing reads it but the report of the criterion.

WHAT CHANGES (two new tables; ``lock_timeout`` 10 s; nothing else is touched)
* ``intel.ladder_shadow``: one row per figure of a line (market, selection, line): the stored figure (win, push, interval) and its projection under each of the two
  readings (``half``, ``pooled``) with how each was obtained (``half``, ``derived`` or ``kept``).
* ``intel.ladder_shadow_matches``: one row per match: when the figures were taken, how many, and the violations of the battery (by test) of the stored set and of each
  projection, so that «how many refused matches become publishable» needs no recomputation.
* **Append-only** (``intel.refuse_change``, as every table of the plan): the job takes ONE photograph of a match, between 3 and 4.5 hours before kick-off, and never
  rewrites it; a pass that finds the match already photographed leaves it as it is.

Downgrade drops both tables.

Revision ID: 0185
Revises: 0184
"""

from __future__ import annotations

from alembic import op

revision = "0185"
down_revision = "0184"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.ladder_shadow_matches (
            fixture_id          BIGINT           PRIMARY KEY REFERENCES core.fixtures (id),
            kickoff_at          TIMESTAMPTZ      NOT NULL,
            taken_at            TIMESTAMPTZ      NOT NULL,
            version             TEXT             NOT NULL CHECK (length(btrim(version)) > 0),
            figures             INTEGER          NOT NULL CHECK (figures >= 0),
            stored_violations   JSONB            NOT NULL CHECK (jsonb_typeof(stored_violations) = 'object'),
            half_violations     JSONB            NOT NULL CHECK (jsonb_typeof(half_violations) = 'object'),
            pooled_violations   JSONB            NOT NULL CHECK (jsonb_typeof(pooled_violations) = 'object'),
            CONSTRAINT ladder_shadow_matches_taken_before_kickoff CHECK (taken_at < kickoff_at)
        )""")
    op.execute("""
        CREATE TABLE intel.ladder_shadow (
            fixture_id   BIGINT           NOT NULL REFERENCES core.fixtures (id),
            market       TEXT             NOT NULL,
            selection    TEXT             NOT NULL,
            line         NUMERIC(6, 2)    NOT NULL,
            kickoff_at   TIMESTAMPTZ      NOT NULL,
            taken_at     TIMESTAMPTZ      NOT NULL,
            win          DOUBLE PRECISION NOT NULL CHECK (win BETWEEN 0 AND 1),
            push         DOUBLE PRECISION NOT NULL CHECK (push BETWEEN 0 AND 1),
            lo           DOUBLE PRECISION,
            hi           DOUBLE PRECISION,
            half_win     DOUBLE PRECISION NOT NULL CHECK (half_win BETWEEN 0 AND 1),
            half_push    DOUBLE PRECISION NOT NULL CHECK (half_push BETWEEN 0 AND 1),
            half_kind    TEXT             NOT NULL CHECK (half_kind IN ('half', 'derived', 'kept', 'none')),
            pooled_win   DOUBLE PRECISION NOT NULL CHECK (pooled_win BETWEEN 0 AND 1),
            pooled_push  DOUBLE PRECISION NOT NULL CHECK (pooled_push BETWEEN 0 AND 1),
            pooled_kind  TEXT             NOT NULL CHECK (pooled_kind IN ('half', 'derived', 'kept', 'none')),
            PRIMARY KEY (fixture_id, market, selection, line)
        )""")
    op.execute("CREATE INDEX ladder_shadow_by_kickoff ON intel.ladder_shadow (kickoff_at)")
    for table in ("ladder_shadow", "ladder_shadow_matches"):
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON intel.{table} FOR EACH ROW EXECUTE FUNCTION intel.refuse_change()")
    op.execute("""
        COMMENT ON TABLE intel.ladder_shadow IS
        'LAD-P1: each figure of a goals or handicap line as stored, and as the coherent ladder would give it (readings half and pooled), photographed once, 3 to 4.5 hours before the match,
         and never rewritten. Read only by the report of the criterion; no decision, pick or page reads it.'""")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS intel.ladder_shadow")
    op.execute("DROP TABLE IF EXISTS intel.ladder_shadow_matches")
