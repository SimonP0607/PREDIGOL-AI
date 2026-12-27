"""raw.backfill_tasks accepts every expansion tier to come, up to 99 (IA-604)

WHY THIS EXISTS
---------------
The expansion batches of ``config/expansion.yaml`` take the tier 4 + N, and the check of ``raw.backfill_tasks.tier`` ends at 13, the tier of
batch 9 (0178, which had widened the 1 to 9 of 0023). The 112 competitions Kalshi, Polymarket or Smarkets show and PrediGol did not follow (the
owner, 27 Dec 2026) are the batches 10 to 13, tiers 14 to 17: without this the history of the first of them (``python -m scripts.migration seed
--tiers 14 --depth 3``) is refused by ``backfill_tasks_tier_check`` on its first row.

WHAT CHANGES
------------
The same check, named as it was, now reads ``tier BETWEEN 1 AND 99``: a batch more is a line of a file, not a migration. It is wider, never
narrower: every row that satisfied the old check satisfies the new one, and the code that ran before keeps working (it writes no tier above 13).
The new check is added ``NOT VALID`` and validated at once (a scan that takes a ``SHARE UPDATE EXCLUSIVE`` lock, not one that blocks reads or
writes); ``lock_timeout`` is 10 s. No row is read or written, no table or column is added or dropped. Downgrade puts back the 1 to 13 range, which
is refused (the check would fail on its own validation) while any row of tier 14 or above exists: a downgrade never deletes the history it holds.

Revision ID: 0208
Revises: 0207
"""

from __future__ import annotations

from alembic import op

revision = "0208"
down_revision = "0207"
branch_labels = None
depends_on = None

TABLE = "raw.backfill_tasks"
CONSTRAINT = "backfill_tasks_tier_check"


def _swap(upper: int) -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"ALTER TABLE {TABLE} DROP CONSTRAINT IF EXISTS {CONSTRAINT}")
    op.execute(f"ALTER TABLE {TABLE} ADD CONSTRAINT {CONSTRAINT} CHECK (tier BETWEEN 1 AND {upper}) NOT VALID")
    op.execute(f"ALTER TABLE {TABLE} VALIDATE CONSTRAINT {CONSTRAINT}")


def upgrade() -> None:
    _swap(99)


def downgrade() -> None:
    """The range of 0178. It fails, on purpose, if a task of tier 14 or above exists: a downgrade never deletes history."""
    _swap(13)
