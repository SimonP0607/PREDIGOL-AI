"""Whom the owner put out of PrediGol's group in Telegram, by their account; and up to where a question is in his chat (UX-564)

WHY THIS EXISTS
---------------
Security asked for both on 27 Dec 2026, when it reviewed the readers' bot (SEG-043).

customer.telegram_group_put_out
-------------------------------
Somebody the owner put out of the group stayed out by the number of their chat alone: with another Telegram and the same account of PrediGol they were back in a minute.
Now the account is what is out, until the owner lets them back: ``chat_id`` is the chat he put out, the one Telegram knows. It goes with the account when it is
anonymised.

customer.support_tickets.owner_has
----------------------------------
A question to the bot goes to the owner's chat at once. If Telegram did not take that message nobody told him: his other bot thought he had read it there. It holds the
last of the ticket's messages that is in his chat; of what came after it, his other bot tells him.

Additive: one new table and one empty column. Privileges: ``deploy/vps/db/grants.sql`` - the API writes both; the messenger reads who is out and what the owner has; the
worker sees neither. Downgrade only while nobody is out: with somebody in the table, the code goes back and the table stays.

Revision ID: 0214
Revises: 0213
"""

from __future__ import annotations

from alembic import op

revision = "0214"
down_revision = "0213"
branch_labels = None
depends_on = None

PUT_OUT = "customer.telegram_group_put_out"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {PUT_OUT} (
            user_id BIGINT      PRIMARY KEY REFERENCES auth.users(id) ON DELETE RESTRICT,
            chat_id BIGINT      NOT NULL CHECK (chat_id > 0),
            since   TIMESTAMPTZ NOT NULL
        );
        CREATE INDEX telegram_group_put_out_chat ON {PUT_OUT} (chat_id);
        COMMENT ON TABLE {PUT_OUT} IS
          'UX-564: the accounts the owner put out of the group in Telegram, with the chat he put out, until he lets them back. Deleted when the account is anonymised (A7).';
        ALTER TABLE customer.support_tickets ADD COLUMN owner_has BIGINT CHECK (owner_has > 0);
        COMMENT ON COLUMN customer.support_tickets.owner_has IS
          'UX-564: the last of its messages (customer.ticket_messages.id) that is in the owner''s chat in Telegram. NULL: none is.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF EXISTS (SELECT 1 FROM {PUT_OUT}) THEN\n"
        "    RAISE EXCEPTION '0214 downgrade refused: somebody is out of the group in Telegram (UX-564); the table stays';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute("ALTER TABLE customer.support_tickets DROP COLUMN IF EXISTS owner_has")
    op.execute(f"DROP TABLE IF EXISTS {PUT_OUT}")
