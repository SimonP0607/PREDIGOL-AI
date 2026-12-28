"""La polla: groups of readers who say the score of each match and see who gets more right (UX-563)

WHY THIS EXISTS
---------------
The owner approved the module on 27 Dec 2026, for the readers with an active membership, and one of PrediGol's own, open to all of them, in the
Liga BetPlay. No money and no prizes: points alone.

customer.pools
--------------
A group: its name, whose it is - nobody's when it is PrediGol's own (``official``) -, the season it follows, and of it one tournament (Apertura,
Clausura) or one round when it is not the whole of it. ``since``: the matches that start after it count. ``code``: what its link carries.
``closed_at``: its owner ended it before its time. ``ended_at``: its last match was played.

customer.pool_members
---------------------
Who is in each one. ``out_at``: put out by its owner, and the link does not bring them back. ``place``: where they ended, once it ended.

customer.score_guesses
----------------------
The score a reader said of a match, one for all their groups, changed until it starts. Told to nobody until then, and only to who shares a group.

customer.pool_calls
-------------------
PrediGol's own score of a match that started: the one its last forecast before it saw as the likeliest; null when it had none. It is written once.

Nothing of PrediGol Intelligence reads any of this, and it changes no forecast, no pick and no price. Whether a match may still be said, and what
a score is worth (``fbi.statmath.score_game``), are rules of the code.

Additive: four new tables, and the notices accept one more category (``pools``) in both of their lists. No row written or changed; the checks are
replaced under ``lock_timeout = '10s'``, as in 0201 and 0204. Privileges: ``deploy/vps/db/grants.sql`` - the API writes the four; the messenger
reads whom to tell and never what anybody said; the worker sees none. Downgrade only while nobody has a group nor left the notice.

Revision ID: 0213
Revises: 0212
"""

from __future__ import annotations

from alembic import op

revision = "0213"
down_revision = "0212"
branch_labels = None
depends_on = None

POOLS = "customer.pools"
MEMBERS = "customer.pool_members"
GUESSES = "customer.score_guesses"
CALLS = "customer.pool_calls"
MOST_GOALS = 20
"""The most goals of one side anybody may say (``fbi.statmath.score_game.MOST_GOALS``; a test holds them equal)."""

LEFT_BEFORE = ("result", "lineup", "digest", "account", "picks")
"""The notices a reader could leave until now (0204)."""
TOLD_BEFORE = ("result", "lineup", "digest", "reminder", "account", "test", "picks")
"""The categories a notice could be of (0201)."""


def _list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _notices(told: tuple[str, ...], left: tuple[str, ...]) -> str:
    return f"""
        ALTER TABLE customer.push_notices
            DROP CONSTRAINT push_notices_category_check,
            ADD CONSTRAINT push_notices_category_check CHECK (category IN ({_list(told)}));
        ALTER TABLE customer.preferences
            DROP CONSTRAINT preferences_push_off_check,
            ADD CONSTRAINT preferences_push_off_check CHECK (push_off <@ ARRAY[{_list(left)}]::text[]);
    """


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {POOLS} (
            id                    BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            code                  TEXT        NOT NULL UNIQUE CHECK (code ~ '^[a-z0-9]{{12}}$'),
            name                  TEXT        NOT NULL CHECK (char_length(name) BETWEEN 3 AND 40),
            owner_id              BIGINT      REFERENCES auth.users(id) ON DELETE RESTRICT,
            official              BOOLEAN     NOT NULL DEFAULT false,
            competition_season_id BIGINT      NOT NULL REFERENCES core.competition_seasons(id) ON DELETE CASCADE,
            tournament            TEXT        CHECK (char_length(tournament) BETWEEN 1 AND 60),
            round                 TEXT        CHECK (char_length(round) BETWEEN 1 AND 120),
            predigol              BOOLEAN     NOT NULL DEFAULT true,
            since                 TIMESTAMPTZ NOT NULL,
            created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
            closed_at             TIMESTAMPTZ,
            ended_at              TIMESTAMPTZ,
            CHECK (official = (owner_id IS NULL)),
            CHECK (closed_at IS NULL OR closed_at >= created_at),
            CHECK (ended_at IS NULL OR ended_at >= created_at)
        );
        CREATE UNIQUE INDEX pools_official ON {POOLS} (competition_season_id, COALESCE(tournament, '')) WHERE official;
        CREATE INDEX pools_owner ON {POOLS} (owner_id) WHERE owner_id IS NOT NULL;
        CREATE INDEX pools_open ON {POOLS} (competition_season_id) WHERE closed_at IS NULL AND ended_at IS NULL;
        COMMENT ON TABLE {POOLS} IS
          'UX-563: a group of readers who say the score of the matches of a competition. No owner: PrediGol''s own. An anonymised account leaves '
          'its groups to who has been in each the longest, or takes the empty ones with it (A7).';
        CREATE TABLE {MEMBERS} (
            id        BIGINT      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            pool_id   BIGINT      NOT NULL REFERENCES {POOLS}(id) ON DELETE CASCADE,
            user_id   BIGINT      NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
            joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            out_at    TIMESTAMPTZ,
            place     INTEGER     CHECK (place > 0),
            UNIQUE (pool_id, user_id)
        );
        CREATE INDEX pool_members_user ON {MEMBERS} (user_id);
        COMMENT ON TABLE {MEMBERS} IS
          'UX-563: who is in each group. out_at: put out by its owner, and the link does not bring them back. Deleted when the account is '
          'anonymised (A7).';
        CREATE TABLE {GUESSES} (
            user_id    BIGINT      NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
            fixture_id BIGINT      NOT NULL REFERENCES core.fixtures(id) ON DELETE CASCADE,
            home       SMALLINT    NOT NULL CHECK (home BETWEEN 0 AND {MOST_GOALS}),
            away       SMALLINT    NOT NULL CHECK (away BETWEEN 0 AND {MOST_GOALS}),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, fixture_id),
            CHECK (updated_at >= created_at)
        );
        CREATE INDEX score_guesses_fixture ON {GUESSES} (fixture_id);
        COMMENT ON TABLE {GUESSES} IS
          'UX-563: the score a reader said of a match, at ninety minutes, until it started. Told to nobody before, and only to who shares a group '
          'with them. Deleted when the account is anonymised (A7).';
        CREATE TABLE {CALLS} (
            fixture_id BIGINT      PRIMARY KEY REFERENCES core.fixtures(id) ON DELETE CASCADE,
            home       SMALLINT    CHECK (home BETWEEN 0 AND {MOST_GOALS}),
            away       SMALLINT    CHECK (away BETWEEN 0 AND {MOST_GOALS}),
            known_at   TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CHECK (num_nulls(home, away, known_at) IN (0, 3))
        );
        COMMENT ON TABLE {CALLS} IS
          'UX-563: PrediGol''s own score of a match that started, the likeliest by its last forecast before it (known_at). Nulls: it had none.';
    """)
    op.execute(_notices((*TOLD_BEFORE, "pools"), (*LEFT_BEFORE, "pools")))


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes a reader's group nor what they said: with one there, the code goes back and the tables stay.
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF EXISTS (SELECT 1 FROM {POOLS}) OR EXISTS (SELECT 1 FROM {GUESSES})\n"
        "     OR EXISTS (SELECT 1 FROM customer.push_notices WHERE category = 'pools')\n"
        "     OR EXISTS (SELECT 1 FROM customer.preferences WHERE 'pools' = ANY(push_off)) THEN\n"
        "    RAISE EXCEPTION '0213 downgrade refused: readers have a polla, a score or its notices (UX-563); the tables stay';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute(_notices(TOLD_BEFORE, LEFT_BEFORE))
    for table in (CALLS, GUESSES, MEMBERS, POOLS):
        op.execute(f"DROP TABLE IF EXISTS {table}")
