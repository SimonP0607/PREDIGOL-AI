"""«El reto del día»: the hidden player of each day and what each reader tried (UX-526)

WHY THIS EXISTS
---------------
A game of one minute, the same for everybody and a new one each day: a player told by his clubs, one at a time, and five tries to say who
he is. The owner approved the module on 26 Dec 2026. Two things have to be kept: who the player of the day is - the nightly rebuild of the
players' histories must not change him, nor his clues, in the middle of the day, and he is not repeated within a year -, and what each
reader tried, so that a game goes on from the phone to the computer.

customer.daily_challenges
-------------------------
One row per day, of Colombia: the player and the clues as they were when he was chosen (``clues``: position, date of birth, country and
clubs with their years). Written by the API, by itself, and never changed (INSERT only). Football facts, nothing of any reader.

customer.challenge_plays
------------------------
One row per reader and day they played: the players they tried, in order, and whether one was the right one. Nothing else: no times of
each try, no device. Deleted when the account is anonymised (A7).

Additive only: two new tables in ``customer``; the foreign keys go to ``core.players`` (ON DELETE CASCADE, as ``customer.favorites``: a player
taken out of the base takes his day with him) and to ``auth.users`` (ON DELETE RESTRICT: an account is anonymised, never deleted). No row
written, no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` - the API reads and writes them; the worker never reads
``customer``; the messenger is given neither. Downgrade drops them only while nobody has played.

Revision ID: 0202
Revises: 0201
"""

from __future__ import annotations

from alembic import op

revision = "0202"
down_revision = "0201"
branch_labels = None
depends_on = None

DAYS = "customer.daily_challenges"
PLAYS = "customer.challenge_plays"
TRIES = 5
"""As ``fbi.statmath.player_path.TRIES`` on the day this was written."""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {DAYS} (
            day        DATE        PRIMARY KEY,
            player_id  BIGINT      NOT NULL REFERENCES core.players(id) ON DELETE CASCADE,
            clues      JSONB       NOT NULL CHECK (jsonb_typeof(clues) = 'object'),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now()
        );
        CREATE INDEX daily_challenges_player ON {DAYS} (player_id);
        COMMENT ON TABLE {DAYS} IS
          'UX-526: the hidden player of each day (of Colombia) and his clues as they were when he was chosen. Never changed.';
        CREATE TABLE {PLAYS} (
            user_id     BIGINT      NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
            day         DATE        NOT NULL REFERENCES {DAYS}(day) ON DELETE CASCADE,
            tried       BIGINT[]    NOT NULL DEFAULT '{{}}',
            solved      BOOLEAN     NOT NULL DEFAULT false,
            finished_at TIMESTAMPTZ,
            created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, day),
            CONSTRAINT challenge_plays_tries CHECK (cardinality(tried) <= {TRIES}),
            CONSTRAINT challenge_plays_finished CHECK ((finished_at IS NOT NULL) = (solved OR cardinality(tried) = {TRIES}))
        );
        CREATE INDEX challenge_plays_day ON {PLAYS} (day);
        COMMENT ON TABLE {PLAYS} IS
          'UX-526: the players a reader tried in a day''s challenge, in order, and whether one was the right one. Nothing else is kept. '
          'Deleted when the account is anonymised (A7).';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what a reader did: with plays kept, the code goes back and the tables stay.
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF to_regclass('{PLAYS}') IS NOT NULL THEN\n"
        f"    IF EXISTS (SELECT 1 FROM {PLAYS}) THEN\n"
        f"      RAISE EXCEPTION '0202 downgrade refused: {PLAYS} holds what readers played (UX-526); the tables stay';\n"
        "    END IF;\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute(f"DROP TABLE IF EXISTS {PLAYS}")
    op.execute(f"DROP TABLE IF EXISTS {DAYS}")
