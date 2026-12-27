"""PrediGol on Telegram: which private chat is each reader's, and the bot that talks in them (UX-537)

WHY THIS EXISTS
---------------
The owner asked on 26 Dec 2026 for a bot that answers the readers at once: their membership, today's picks and matches, the help's answers, their
notices, and a person when the bot is not enough. It has to know who is on the other side.

customer.telegram_links
-----------------------
One row per reader who asked for the link. ``chat_id`` is the private chat with the bot, written when the reader opens the link of their profile in
Telegram; nothing else of their Telegram is kept - not their name, their user name nor their number. ``code_sha256`` is the one-use code of that
link: 32 random bytes shown once and kept only as their SHA-256, for ten minutes. ``notices``: whether the notices of their devices go to the chat
too. ``blocked_at``: they stopped the bot in Telegram, and nothing is sent until they come back. A chat belongs to one account at a time.

customer.telegram_bot
---------------------
One row: the bot's user name, which the messenger asks Telegram for when it registers the webhook. The page needs it to build the link; without a row
there is no bot and nothing about Telegram is offered.

customer.ticket_messages
------------------------
Its ``channel`` learns ``telegram``: a question a reader writes to the bot is a ticket like the others.

Additive: two new tables and one CHECK that accepts everything it accepted. No row written or changed. Privileges:
``deploy/vps/db/grants.sql`` - the API writes the links; the messenger reads the chat of whom it notifies, notes who stopped the bot and registers
it; the worker sees neither. Downgrade drops the tables only while they hold no linked chat, and puts the CHECK back only while no message came
from Telegram.

Revision ID: 0207
Revises: 0206
"""

from __future__ import annotations

from alembic import op

revision = "0207"
down_revision = "0206"
branch_labels = None
depends_on = None

LINKS = "customer.telegram_links"
BOT = "customer.telegram_bot"
CHANNELS_BEFORE = "'web', 'email', 'whatsapp'"


def _channels(accepted: str) -> str:
    return ("ALTER TABLE customer.ticket_messages DROP CONSTRAINT ticket_messages_channel_check, "
            f"ADD CONSTRAINT ticket_messages_channel_check CHECK (channel IN ({accepted}))")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {LINKS} (
            user_id         BIGINT      PRIMARY KEY REFERENCES auth.users(id) ON DELETE RESTRICT,
            chat_id         BIGINT      UNIQUE CHECK (chat_id > 0),
            linked_at       TIMESTAMPTZ,
            notices         BOOLEAN     NOT NULL DEFAULT true,
            blocked_at      TIMESTAMPTZ,
            code_sha256     TEXT        UNIQUE CHECK (code_sha256 ~ '^[0-9a-f]{{64}}$'),
            code_expires_at TIMESTAMPTZ,
            CHECK ((chat_id IS NULL) = (linked_at IS NULL)),
            CHECK ((code_sha256 IS NULL) = (code_expires_at IS NULL)),
            CHECK (blocked_at IS NULL OR chat_id IS NOT NULL)
        );
        COMMENT ON TABLE {LINKS} IS
          'UX-537: the private Telegram chat of each reader who linked it, and the one-use code of the link (its SHA-256, ten minutes). Nothing '
          'else of their Telegram. Deleted when they unlink it or the account is anonymised (A7).';
        CREATE TABLE {BOT} (
            only_one      BOOLEAN     PRIMARY KEY DEFAULT true CHECK (only_one),
            username      TEXT        NOT NULL CHECK (username ~ '^[A-Za-z][A-Za-z0-9_]{{4,31}}$'),
            registered_at TIMESTAMPTZ NOT NULL
        );
        COMMENT ON TABLE {BOT} IS
          'UX-537: the readers'' bot as Telegram names it, written by the messenger when it registers the webhook. No row, no bot.';
    """)
    op.execute(_channels(f"{CHANNELS_BEFORE}, 'telegram'"))


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never loses a reader's link nor what they wrote: with either there, the code goes back and the tables stay.
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF EXISTS (SELECT 1 FROM {LINKS} WHERE chat_id IS NOT NULL)\n"
        "     OR EXISTS (SELECT 1 FROM customer.ticket_messages WHERE channel = 'telegram') THEN\n"
        "    RAISE EXCEPTION '0207 downgrade refused: readers talk to PrediGol on Telegram (UX-537); the tables stay';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute(_channels(CHANNELS_BEFORE))
    op.execute(f"DROP TABLE IF EXISTS {BOT}")
    op.execute(f"DROP TABLE IF EXISTS {LINKS}")
