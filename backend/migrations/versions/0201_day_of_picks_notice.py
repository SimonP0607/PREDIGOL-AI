"""«Hoy hay picks»: a notice a reader asks for (UX-521)

WHY THIS EXISTS
---------------
The notices on a reader's devices (0104) had four categories, all of them on until the reader switches one off. The owner approved a
fifth on 26 Dec 2026, the day's picks, for whoever asks for it: once a day, and only on a day with picks. A category that is off until
it is switched on cannot be told by ``push_off``, which names what a reader left.

WHAT CHANGES
------------
- ``customer.push_notices.category`` accepts ``picks``.
- ``customer.preferences.push_on``: the notices the reader asked for. Empty for everybody: nobody is told until they say so.
- ``picks.daily_shown``: the picks of each day a reader is shown - the ``qualified`` set, without the ones the AI's review rejected or
  downgraded (``fbi.picks.user_status``, UX-039) - as the day, the place and the match, and nothing else of them. The messenger reads
  this and not the set: it never learns a selection, a price or a probability (SEG-020). A test compares the view with that rule.

Nothing is written and no row changes: the column has a constant default. The checks are replaced under ``lock_timeout = '10s'``, as in
0123: a wait longer than that for the lock fails the revision whole. Both tables are small.

Downgrade: only while no notice of this kind is kept and nobody asked for it. With them the code goes back and the list stays.
"""

from alembic import op

revision = "0201"
down_revision = "0200"
branch_labels = None
depends_on = None

CATEGORIES_BEFORE = ("result", "lineup", "digest", "reminder", "account", "test")
CATEGORIES = (*CATEGORIES_BEFORE, "picks")
ASKED = ("picks",)
"""The categories that are off until the reader asks for them (fbi.customer.push.ASKED)."""


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        ALTER TABLE customer.push_notices
            DROP CONSTRAINT push_notices_category_check,
            ADD CONSTRAINT push_notices_category_check CHECK (category IN ({_in(CATEGORIES)}));
        ALTER TABLE customer.preferences
            ADD COLUMN push_on TEXT[] NOT NULL DEFAULT '{{}}',
            ADD CONSTRAINT preferences_push_on_check CHECK (push_on <@ ARRAY[{_in(ASKED)}]::text[]);
        COMMENT ON COLUMN customer.preferences.push_on IS
            'The notices on devices the reader asked for (UX-521): off until they say so. push_off names the ones they left.';
        CREATE VIEW picks.daily_shown AS
            SELECT s.day, i.rank, i.fixture_id
              FROM picks.daily_sets s JOIN picks.daily_set_items i ON i.set_id = s.id
             WHERE s.source = 'qualified'
               AND COALESCE(i.inputs->'ai'->>'decision', '') NOT IN ('REJECT', 'DOWNGRADE');
        COMMENT ON VIEW picks.daily_shown IS
            'The picks of each day a reader is shown: the day, the place and the match, never the selection nor a price (UX-521; '
            'the rule is fbi.picks.user_status). Read by the messenger for «Hoy hay picks».';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM customer.push_notices WHERE category = 'picks')
               OR EXISTS (SELECT 1 FROM customer.preferences WHERE push_on <> '{{}}') THEN
                RAISE EXCEPTION 'customer.push_notices holds notices of the day''s picks or a reader asked for them: '
                                'the code goes back, the list stays';
            END IF;
        END $$;
        DROP VIEW picks.daily_shown;
        ALTER TABLE customer.preferences DROP COLUMN push_on;
        ALTER TABLE customer.push_notices
            DROP CONSTRAINT push_notices_category_check,
            ADD CONSTRAINT push_notices_category_check CHECK (category IN ({_in(CATEGORIES_BEFORE)}));
    """)
