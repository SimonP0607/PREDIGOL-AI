"""PrediGol's group in Telegram: the group, who is in it by their membership, and what the bot writes there each day (UX-538)

WHY THIS EXISTS
---------------
The owner asked on 26 Dec 2026 for a group with a bot and on 27 Dec decided who may be in it: the readers with an active membership. The bot opens the door,
prepares the topics, writes the day's matches, a vote and the challenge, and takes out whoever's membership ended.

customer.telegram_group
-----------------------
One row: the group the owner made. ``topics`` is the number of each topic by its name here (news, today, challenge, help) and ``rules_id`` the pinned message, kept
as they are made so that trying again never makes them twice. ``invite_link`` asks to join. ``missing``: what Telegram said was not there yet (the topics, a
permission), as the owner was told; ``ready_at``: since when it is offered.

customer.telegram_group_members
-------------------------------
Whoever asked to join: the number of their chat and whether they wait for a membership (``asked``), are in, were taken out when it ended (``out``) or were put
out by the owner (``banned``). No name and nothing of what they write. The owner's guests have no row. It is not tied to the account: when the link of a chat
goes, the row says who has to be taken out, and then goes too.

customer.telegram_group_posts
-----------------------------
What was written each day, once: the message, and for the vote its match and how it ended.

Additive: three new tables; no row written or changed. Privileges: ``deploy/vps/db/grants.sql`` - the API opens the door and the messenger prepares the
group, writes in it and looks after it; the worker sees none of it. Downgrade drops them only while there is no group.

Revision ID: 0208
Revises: 0207
"""

from __future__ import annotations

from alembic import op

revision = "0208"
down_revision = "0207"
branch_labels = None
depends_on = None

GROUP = "customer.telegram_group"
MEMBERS = "customer.telegram_group_members"
POSTS = "customer.telegram_group_posts"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {GROUP} (
            only_one    BOOLEAN     PRIMARY KEY DEFAULT true CHECK (only_one),
            chat_id     BIGINT      NOT NULL CHECK (chat_id < 0),
            added_at    TIMESTAMPTZ NOT NULL,
            topics      JSONB       NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(topics) = 'object'),
            rules_id    BIGINT      CHECK (rules_id > 0),
            invite_link TEXT        CHECK (invite_link LIKE 'https://t.me/%'),
            tried_at    TIMESTAMPTZ,
            missing     TEXT[]      NOT NULL DEFAULT '{{}}',
            ready_at    TIMESTAMPTZ,
            told        BOOLEAN     NOT NULL DEFAULT false,
            CHECK (ready_at IS NULL OR invite_link IS NOT NULL)
        );
        COMMENT ON TABLE {GROUP} IS
          'UX-538: the owner''s group in Telegram, its topics, its pinned rules and the link that asks to join. No row, no group.';
        CREATE TABLE {MEMBERS} (
            chat_id BIGINT      PRIMARY KEY CHECK (chat_id > 0),
            state   TEXT        NOT NULL CHECK (state IN ('asked', 'in', 'out', 'banned')),
            since   TIMESTAMPTZ NOT NULL
        );
        COMMENT ON TABLE {MEMBERS} IS
          'UX-538: whoever asked to join the group, by the number of their chat: waiting, in, taken out when the membership ended or put out by the owner. '
          'Never a name nor a message. An unlinked or anonymised account leaves the group and its row goes.';
        CREATE TABLE {POSTS} (
            day        DATE        NOT NULL,
            kind       TEXT        NOT NULL CHECK (kind IN ('today', 'vote', 'challenge', 'welcome', 'news')),
            written_at TIMESTAMPTZ NOT NULL,
            message_id BIGINT      CHECK (message_id > 0),
            about      TEXT,
            fixture_id BIGINT      REFERENCES core.fixtures(id) ON DELETE SET NULL,
            closes_at  TIMESTAMPTZ,
            closed_at  TIMESTAMPTZ,
            votes      INTEGER[]   CHECK (cardinality(votes) = 3),
            PRIMARY KEY (day, kind),
            CHECK ((fixture_id IS NULL AND closes_at IS NULL) OR kind = 'vote')
        );
        COMMENT ON TABLE {POSTS} IS
          'UX-538: what the bot wrote in the group each day, once. message_id is null when there was nothing to write. votes: home, draw, away, when the match began.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never loses the group: with one there, the code goes back and the tables stay.
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF EXISTS (SELECT 1 FROM {GROUP}) THEN\n"
        "    RAISE EXCEPTION '0208 downgrade refused: PrediGol has a group in Telegram (UX-538); the tables stay';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute(f"DROP TABLE IF EXISTS {POSTS}")
    op.execute(f"DROP TABLE IF EXISTS {MEMBERS}")
    op.execute(f"DROP TABLE IF EXISTS {GROUP}")
