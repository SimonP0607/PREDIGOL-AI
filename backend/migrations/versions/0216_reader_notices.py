"""The readers' notices, in depth: how much, of which team, of which match, and at what hours (UX-594)

WHY THIS EXISTS
---------------
The notices on a reader's devices told of line-ups, of the day's picks and of how what they saved ended, and never of a goal; from the
fourth of a day on, the others were lost; and there was one choice for every team. Since 28 Dec 2026 the matches in play are read every
twenty seconds (BE-153), so a goal can be told while it is news. The owner approved the whole of it on 30 Dec 2026.

WHAT CHANGES
------------
- ``customer.preferences``: ``notice_level`` («Lo importante», «Todo», «Elijo yo»). ``push_off`` accepts the new kinds: it is what «Elijo
  yo» leaves out, and says nothing under the other two. The reader's own quiet hours use at last ``quiet_from`` and ``quiet_to``, whole
  hours that 0096 made and nothing had written: empty, from 22:00 to 07:00.
- ``customer.favorites.notices``: what a reader wants of ONE team; empty, the same as of the others. ``notify`` goes on meaning «nothing
  of this one».
- ``customer.match_alerts``: the bell of a match is also for its goals and its end (``goals``), for its start and half-time (``more``), or
  to hear nothing of it (``muted``); ``minutes_before`` may then be empty.
- ``customer.push_notices``: the new categories; which match it is about (``fixture_id``), its minute and its line in «Avisos»
  (``moment``, ``line``); whether it arrives without a sound (``silent``); and whether a goal waits for its scorer (``unnamed``).
- ``customer.pools``: the last round of a group that was played whole and since when (``last_round``, ``last_round_at``), and in
  ``customer.pool_members`` where each one who played it stood then (``last_place``): the API writes it, the messenger tells it, and neither a
  score nor whose it is leaves the API.

WHAT IS WRITTEN
---------------
A reader who had switched a category off keeps exactly what they had: «Elijo yo», without the kinds that did not exist and that nobody
gets unless they ask («Empieza el partido», «Descanso», «La crónica», «El reto del día»). Everybody else starts with «Lo importante».
No other row changes: the columns have constant defaults. The checks are replaced under ``lock_timeout = '10s'``, as in 0201: a wait
longer than that for the lock fails the revision whole. The six tables are small.

Downgrade: only while no reader has chosen anything of this and no notice of the new kinds is kept.
"""

from alembic import op

revision = "0216"
down_revision = "0219"
branch_labels = None
depends_on = None

LEFT_BEFORE = ("result", "lineup", "digest", "account", "picks", "pools")
CATEGORIES_BEFORE = (*LEFT_BEFORE, "reminder", "test")
OF_A_TEAM = ("lineup", "start", "goals", "reds", "half", "end", "story")
LEFT = (*LEFT_BEFORE, "start", "goals", "reds", "half", "end", "story", "saved_goals", "challenge")
CATEGORIES = (*LEFT, "change", "security", "reminder", "test")
ONLY_IF_ASKED = ("start", "half", "story", "challenge")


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
    op.execute(_checks(CATEGORIES, LEFT))
    op.execute(f"""
        ALTER TABLE customer.preferences
            ADD COLUMN notice_level TEXT NOT NULL DEFAULT 'important'
                CONSTRAINT preferences_notice_level_check CHECK (notice_level IN ('important', 'all', 'mine'));
        UPDATE customer.preferences SET notice_level = 'mine', push_off = push_off || ARRAY[{_in(ONLY_IF_ASKED)}]::text[]
         WHERE push_off <> '{{}}';
        COMMENT ON COLUMN customer.preferences.notice_level IS
            'How much a reader is told on their devices (UX-594): what matters, everything, or what push_off does not leave out.';
        COMMENT ON COLUMN customer.preferences.quiet_from IS
            'The first of the hours in which nothing arrives on their devices, in their zone (UX-594); null, 22. The same as quiet_to: none.';

        ALTER TABLE customer.favorites
            ADD COLUMN notices TEXT[]
                CONSTRAINT favorites_notices_check CHECK (notices IS NULL OR (kind = 'team' AND notices <@ ARRAY[{_in(OF_A_TEAM)}]::text[]));
        COMMENT ON COLUMN customer.favorites.notices IS
            'What a reader wants told of this team (UX-594); null, the same as of the others.';

        ALTER TABLE customer.match_alerts
            ADD COLUMN goals BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN more BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN muted BOOLEAN NOT NULL DEFAULT false,
            ALTER COLUMN minutes_before DROP NOT NULL,
            ADD CONSTRAINT match_alerts_says_something CHECK (muted <> (goals OR more OR minutes_before IS NOT NULL));
        COMMENT ON COLUMN customer.match_alerts.goals IS 'Also each goal of the match and its end, at any hour: the reader asked for it.';
        COMMENT ON COLUMN customer.match_alerts.more IS 'Also when it starts and its half-time.';
        COMMENT ON COLUMN customer.match_alerts.muted IS 'Nothing of this match, even if the reader follows its teams or saved something in it.';

        ALTER TABLE customer.push_notices
            ADD COLUMN fixture_id BIGINT,
            ADD COLUMN moment TEXT CONSTRAINT push_notices_moment_check CHECK (char_length(moment) BETWEEN 1 AND 12),
            ADD COLUMN line TEXT CONSTRAINT push_notices_line_check CHECK (char_length(line) BETWEEN 1 AND 160),
            ADD COLUMN silent BOOLEAN NOT NULL DEFAULT false,
            ADD COLUMN unnamed BOOLEAN NOT NULL DEFAULT false;
        CREATE INDEX push_notices_of_a_match ON customer.push_notices (fixture_id, user_id) WHERE fixture_id IS NOT NULL;
        COMMENT ON COLUMN customer.push_notices.fixture_id IS
            'The match it is about (core.fixtures.id, not declared: it would lock a table that is written all day): on a device one takes the place of the '
            'last one, and «Avisos» shows them together.';

        ALTER TABLE customer.pools
            ADD COLUMN last_round TEXT,
            ADD COLUMN last_round_at TIMESTAMPTZ,
            ADD CONSTRAINT pools_last_round_check CHECK ((last_round IS NULL) = (last_round_at IS NULL));
        ALTER TABLE customer.pool_members
            ADD COLUMN last_place INTEGER CONSTRAINT pool_members_last_place_check CHECK (last_place > 0);
        COMMENT ON COLUMN customer.pools.last_round IS 'The last round of its matches that was played whole (UX-594).';
        COMMENT ON COLUMN customer.pool_members.last_place IS 'Where who played that round stood when it ended; null for who said no score of it.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM customer.push_notices WHERE category <> ALL (ARRAY[{_in(CATEGORIES_BEFORE)}]))
               OR EXISTS (SELECT 1 FROM customer.preferences WHERE notice_level <> 'important' OR quiet_from IS NOT NULL)
               OR EXISTS (SELECT 1 FROM customer.favorites WHERE notices IS NOT NULL)
               OR EXISTS (SELECT 1 FROM customer.match_alerts WHERE minutes_before IS NULL OR goals OR more) THEN
                RAISE EXCEPTION 'readers have notices or choices of the new kinds: the code goes back, the tables stay';
            END IF;
        END $$;
        ALTER TABLE customer.pool_members DROP COLUMN last_place;
        ALTER TABLE customer.pools DROP CONSTRAINT pools_last_round_check, DROP COLUMN last_round, DROP COLUMN last_round_at;
        DROP INDEX customer.push_notices_of_a_match;
        ALTER TABLE customer.push_notices
            DROP COLUMN fixture_id, DROP COLUMN moment, DROP COLUMN line, DROP COLUMN silent, DROP COLUMN unnamed;
        ALTER TABLE customer.match_alerts
            DROP CONSTRAINT match_alerts_says_something,
            ALTER COLUMN minutes_before SET NOT NULL,
            DROP COLUMN goals, DROP COLUMN more, DROP COLUMN muted;
        ALTER TABLE customer.favorites DROP COLUMN notices;
        ALTER TABLE customer.preferences DROP COLUMN notice_level;
        COMMENT ON COLUMN customer.preferences.quiet_from IS NULL;
    """)
    op.execute(_checks(CATEGORIES_BEFORE, LEFT_BEFORE))
