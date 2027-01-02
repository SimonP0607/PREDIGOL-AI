"""The owner's bot, in one voice: a message that can be written again, and what each side leaves for it (UX-603)

WHY THIS EXISTS
---------------
Four parts of the system wrote to the owner, each at its hour and in its way; a problem was two messages, one when it began and one when it
ended; and the bot only spoke. On 30 Dec 2026 he approved the board «PrediGol avisos, tu día en orden»: one message a day and one a week, a
problem that is one message which turns green when it ends, the picks of the day in one that fills up as they finish, and a bot he can ask.

WHAT CHANGES
------------
- ``audit.notifications``: the number of the message in his chat (``message_id``) and when it was last written again (``edited_at``); and the
  new kinds: ``picks_day``, ``week``, ``release`` and ``exa_cut``.
- ``audit.owner_side``: one row a part, written over. ``readers``, by the messenger: the counts of the readers, which the process that talks to
  the owner may not read (SEG-020). ``server``, by the server's script: last night's copy, the disk and the failures of the week. ``quiet``,
  by the bot: until when he asked for no sound. Counts and hours; never a name, an address or a word of a reader.
- ``customer.telegram_links.notices`` goes: since 0216 no notice of a reader's is sent to Telegram, and nothing reads it.

Downgrade: only while no message of the new kinds is kept. The column that goes comes back with its default, which is what every row had been
given by whoever linked their chat; who had switched it off had switched off something that no longer exists.
"""

from alembic import op

revision = "0218"
down_revision = "0222"  # main already held 0222 (IA-726) when this one went in
branch_labels = None
depends_on = None

KINDS_BEFORE = ("shadow_pick", "pick_settled", "first_capture", "capture_failed", "worker_down", "run_recovered", "job_failing", "ai_budget",
                "outbox_failing", "membership_due", "ticket_new", "privacy_due", "synthetic_failed", "ai_user_budget", "lifecycle_daily",
                "payment_request_new")
KINDS = (*KINDS_BEFORE, "picks_day", "week", "release", "exa_cut")
PARTS = ("readers", "server", "quiet")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _kinds(values: tuple[str, ...]) -> str:
    return f"""
        ALTER TABLE audit.notifications
            DROP CONSTRAINT notifications_kind_check,
            ADD CONSTRAINT notifications_kind_check CHECK (kind IN ({_in(values)})) NOT VALID;
        ALTER TABLE audit.notifications VALIDATE CONSTRAINT notifications_kind_check;
    """


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(_kinds(KINDS))
    op.execute(f"""
        ALTER TABLE audit.notifications
            ADD COLUMN message_id BIGINT CONSTRAINT notifications_message_id_check CHECK (message_id > 0),
            ADD COLUMN edited_at TIMESTAMPTZ;
        COMMENT ON COLUMN audit.notifications.message_id IS 'The message in the owner''s chat, to write it again (UX-603).';

        CREATE TABLE audit.owner_side (
            part    TEXT        PRIMARY KEY CHECK (part IN ({_in(PARTS)})),
            at      TIMESTAMPTZ NOT NULL,
            payload JSONB       NOT NULL CHECK (jsonb_typeof(payload) = 'object')
        );
        COMMENT ON TABLE audit.owner_side IS
            'What each side of PrediGol leaves for the owner''s bot, written over (UX-603): counts and hours, never a reader''s name, address or words.';

        ALTER TABLE customer.telegram_links DROP COLUMN notices;
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM audit.notifications WHERE kind <> ALL (ARRAY[{_in(KINDS_BEFORE)}])) THEN
                RAISE EXCEPTION 'the owner has messages of the new kinds: the code goes back, the tables stay';
            END IF;
        END $$;
        ALTER TABLE customer.telegram_links ADD COLUMN notices BOOLEAN NOT NULL DEFAULT true;
        DROP TABLE audit.owner_side;
        ALTER TABLE audit.notifications DROP COLUMN message_id, DROP COLUMN edited_at;
    """)
    op.execute(_kinds(KINDS_BEFORE))
