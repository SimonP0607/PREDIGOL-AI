"""«Hoy hay picks» for every reader who receives notices (UX-535)

WHY THIS EXISTS
---------------
The day's picks were told only to whoever asked for them (0201): ``customer.preferences.push_on`` named them. The owner decided on 26 Dec
2026 that every reader who receives notices gets this one too, like the others: on until the reader switches it off.

WHAT CHANGES
------------
- ``customer.preferences.push_off`` accepts ``picks``: a reader who does not want the notice leaves it as any other.
- ``push_on`` is written and read by nobody from now on. It stays while the version that reads it may still be running, and what it holds
  is not touched.

No row changes: the new check accepts everything the old one did. It is replaced under ``lock_timeout = '10s'``, as in 0201: a wait longer
than that for the lock fails the revision whole. The table is small.

Downgrade: only while nobody has left the notice. After that the code goes back and the check stays.
"""

from alembic import op

revision = "0204"
down_revision = "0203"
branch_labels = None
depends_on = None

BEFORE = ("result", "lineup", "digest", "account")
"""What a reader could leave until now (0104)."""
CATEGORIES = (*BEFORE, "picks")


def _check(values: tuple[str, ...]) -> str:
    names = ", ".join(f"'{v}'" for v in values)
    return f"CHECK (push_off <@ ARRAY[{names}]::text[])"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        ALTER TABLE customer.preferences
            DROP CONSTRAINT preferences_push_off_check,
            ADD CONSTRAINT preferences_push_off_check {_check(CATEGORIES)};
        COMMENT ON COLUMN customer.preferences.push_on IS
            'Unused since UX-535: until then, the notices the reader had asked for (UX-521).';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM customer.preferences WHERE 'picks' = ANY(push_off)) THEN
                RAISE EXCEPTION 'a reader left the notice of the day''s picks: the code goes back, the check stays';
            END IF;
        END $$;
        ALTER TABLE customer.preferences
            DROP CONSTRAINT preferences_push_off_check,
            ADD CONSTRAINT preferences_push_off_check {_check(BEFORE)};
        COMMENT ON COLUMN customer.preferences.push_on IS
            'The notices on devices the reader asked for (UX-521): off until they say so. push_off names the ones they left.';
    """)
