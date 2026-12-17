"""Branch D in the calibrators fitted on every outcome (IA-475, AD-B14): the CHECK of one column, and nothing else

WHY THIS EXISTS
---------------
AD-B14 (IA-410, measured on 16-dec-2026 at 05:04 UTC) passed two lines of ``family-v1`` with ``outcome-cal-v1``, its branch D: the
total corners at 9.5 and the away team's yellow cards at 2.5. The owner signed the eight lines AD-B14 passed on 17-dec-2026 («Firmo
AD-B14»). Before a reader may see a calibrated figure of those two, the calibrator is fitted every day in shadow, like the four of AD-B11
(IA-408), and its fits go to the same append-only table. Revision 0194 only takes the branches of AD-B11 (``CHECK (branch IN ('A',
'B'))``), so a fit of branch D would be refused.

WHAT CHANGES
------------
- ``intel.outcome_calibrators.branch`` also takes ``'D'`` (``outcome_calibrators_branch_check``). Same table, same triggers, same grants;
  no data is written. Nothing reads branch D for a reader until a later change, behind its own switch, does.

Downgrade: back to A and B. The constraint is validated, so it is refused while a fit of branch D exists (the table is append-only).

Revision ID: 0195
Revises: 0194
"""

from alembic import op

revision = "0195"
down_revision = "0194"
branch_labels = None
depends_on = None


def _branches(*branches: str) -> str:
    return ", ".join(f"'{b}'" for b in branches)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("ALTER TABLE intel.outcome_calibrators DROP CONSTRAINT outcome_calibrators_branch_check")
    op.execute(f"ALTER TABLE intel.outcome_calibrators ADD CONSTRAINT outcome_calibrators_branch_check CHECK (branch IN ({_branches('A', 'B', 'D')}))")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("ALTER TABLE intel.outcome_calibrators DROP CONSTRAINT outcome_calibrators_branch_check")
    op.execute(f"ALTER TABLE intel.outcome_calibrators ADD CONSTRAINT outcome_calibrators_branch_check CHECK (branch IN ({_branches('A', 'B')}))")
