"""The parlay laboratory draws 1 to 20 legs (IA-272, plan of the second audit, C-24): only the two checks on the number of legs change.

``ai.parlay_lab_combos.n_legs`` was ``BETWEEN 2 AND 5`` and ``ai.parlay_lab_legs.leg_no`` ``BETWEEN 1 AND 5`` (0189). With
``FBI_PARLAY_LAB_LEGS=shadow`` the generator (``parlay-lab-v2``) draws from one leg (the selections alone, the reference) to twenty. The checks are
replaced by ``BETWEEN 1 AND 20``, added NOT VALID and validated after (every row there is within the new range): nothing is rewritten, the tables
stay append-only.

Downgrade puts the old checks back only while no row is outside them.

Revision ID: 0192
Revises: 0191
"""

from __future__ import annotations

from alembic import op

revision = "0192"
down_revision = "0191"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("ALTER TABLE ai.parlay_lab_combos DROP CONSTRAINT IF EXISTS parlay_lab_combos_n_legs_check")
    op.execute("ALTER TABLE ai.parlay_lab_combos ADD CONSTRAINT parlay_lab_combos_n_legs_check CHECK (n_legs BETWEEN 1 AND 20) NOT VALID")
    op.execute("ALTER TABLE ai.parlay_lab_combos VALIDATE CONSTRAINT parlay_lab_combos_n_legs_check")
    op.execute("ALTER TABLE ai.parlay_lab_legs DROP CONSTRAINT IF EXISTS parlay_lab_legs_leg_no_check")
    op.execute("ALTER TABLE ai.parlay_lab_legs ADD CONSTRAINT parlay_lab_legs_leg_no_check CHECK (leg_no BETWEEN 1 AND 20) NOT VALID")
    op.execute("ALTER TABLE ai.parlay_lab_legs VALIDATE CONSTRAINT parlay_lab_legs_leg_no_check")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("ALTER TABLE ai.parlay_lab_combos DROP CONSTRAINT IF EXISTS parlay_lab_combos_n_legs_check")
    op.execute("ALTER TABLE ai.parlay_lab_combos ADD CONSTRAINT parlay_lab_combos_n_legs_check CHECK (n_legs BETWEEN 2 AND 5)")
    op.execute("ALTER TABLE ai.parlay_lab_legs DROP CONSTRAINT IF EXISTS parlay_lab_legs_leg_no_check")
    op.execute("ALTER TABLE ai.parlay_lab_legs ADD CONSTRAINT parlay_lab_legs_leg_no_check CHECK (leg_no BETWEEN 1 AND 5)")
