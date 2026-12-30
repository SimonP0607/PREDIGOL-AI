"""«Goles de tus equipos»: each goal and the end of a match, while it is played (UX-594)

WHY THIS EXISTS
---------------
The notices on a reader's devices and in their Telegram told of line-ups, of the day's picks and of how what they saved ended, and never
of a goal. Since 28 Dec 2026 the matches in play are read every twenty seconds (BE-153), so a goal can be told while it is news.

WHAT CHANGES
------------
- ``customer.push_notices.category`` accepts ``goals``, and ``customer.preferences.push_off`` too: on until the reader switches it off, as
  every other but the ones they ring themselves.
- ``customer.match_alerts.goals``: the bell of a match, also for its goals and its end. A match already in play has nothing to be told
  before it starts, so ``minutes_before`` may be empty then, and one of the two is always there.

Nothing is written and no row changes: the column has a constant default. The checks are replaced under ``lock_timeout = '10s'``, as in
0201: a wait longer than that for the lock fails the revision whole. The three tables are small.

Downgrade: only while no notice of this kind is kept, nobody left the category and no bell rings for the goals alone.
"""

from alembic import op

revision = "0216"
down_revision = "0215"
branch_labels = None
depends_on = None

LEFT_BEFORE = ("result", "lineup", "digest", "account", "picks", "pools")
CATEGORIES_BEFORE = (*LEFT_BEFORE, "reminder", "test")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _checks(categories: tuple[str, ...], left: tuple[str, ...]) -> str:
    return f"""
        ALTER TABLE customer.push_notices
            DROP CONSTRAINT push_notices_category_check,
            ADD CONSTRAINT push_notices_category_check CHECK (category IN ({_in(categories)}));
        ALTER TABLE customer.preferences
            DROP CONSTRAINT preferences_push_off_check,
            ADD CONSTRAINT preferences_push_off_check CHECK (push_off <@ ARRAY[{_in(left)}]::text[]);
    """


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(_checks((*CATEGORIES_BEFORE, "goals"), (*LEFT_BEFORE, "goals")))
    op.execute("""
        ALTER TABLE customer.match_alerts
            ADD COLUMN goals BOOLEAN NOT NULL DEFAULT false,
            ALTER COLUMN minutes_before DROP NOT NULL,
            ADD CONSTRAINT match_alerts_rings_for_something CHECK (goals OR minutes_before IS NOT NULL);
        COMMENT ON COLUMN customer.match_alerts.goals IS
            'Also each goal of the match and its end (UX-594), at any hour: the reader asked for this match.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM customer.push_notices WHERE category = 'goals')
               OR EXISTS (SELECT 1 FROM customer.preferences WHERE 'goals' = ANY(push_off))
               OR EXISTS (SELECT 1 FROM customer.match_alerts WHERE minutes_before IS NULL) THEN
                RAISE EXCEPTION 'readers have notices, choices or bells for goals: the code goes back, the tables stay';
            END IF;
        END $$;
        ALTER TABLE customer.match_alerts
            DROP CONSTRAINT match_alerts_rings_for_something,
            ALTER COLUMN minutes_before SET NOT NULL,
            DROP COLUMN goals;
    """)
    op.execute(_checks(CATEGORIES_BEFORE, LEFT_BEFORE))
