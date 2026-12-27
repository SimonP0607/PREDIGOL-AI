"""The address of an account changed by the owner, once whoever asked confirms it from the new one (UX-544)

WHY THIS EXISTS
---------------
Nobody could change the address of an account: a reader who lost their mailbox lost their account with it. The owner asks for the change from the reader's
file; the new address gets a one-use link and the account changes only when that link is confirmed, so a mistyped letter locks nobody out. The address in
use is told at once, with a link of its own that keeps things as they are.

WHAT CHANGES
------------
- ``auth.account_tokens.purpose`` admits ``email_change`` (the link that confirms the new address) and ``email_keep`` (the link «No fui yo» of the notice to
  the address in use).
- ``auth.account_tokens.address``: where the e-mail of that row goes when it is not the address of the account. The messenger reads it from here and never
  from its queue, whose parameters hold no address: whoever took the API could not send our e-mails to whomever they like (Security, 26 Dec 2026). An
  ``email_change`` holds the address asked for while it is open and loses it when it is confirmed or annulled; one that nobody confirmed is deleted when it
  expires. An ``email_keep`` holds the former address only once the account has changed, to tell it, and is deleted a day later.
- ``revoked_reason`` admits why such a link stopped working: ``cancelled`` (the owner), ``refused`` («No fui yo»), ``address_taken`` (the address got an
  account meanwhile) and ``email_changed`` (every other link of an account whose address changed).

Additive: no row is written or changed. Privileges: ``deploy/vps/db/grants.sql`` - the messenger may read ``address`` and nothing more of this.

Downgrade: the requests of a day still open are lost (each account keeps the address it has).

Revision ID: 0211
Revises: 0210
"""

from __future__ import annotations

from alembic import op

revision = "0211"
down_revision = "0210"
branch_labels = None
depends_on = None

T = "auth.account_tokens"
PURPOSES = ("invite", "reset", "unlock", "verify")
NEW_PURPOSES = ("email_change", "email_keep")
REASONS = ("superseded", "password_changed", "account_closed", "too_many_codes")
NEW_REASONS = ("cancelled", "refused", "address_taken", "email_changed")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def _checks(purposes: tuple[str, ...], reasons: tuple[str, ...]) -> str:
    return f"""
        ALTER TABLE {T} DROP CONSTRAINT account_tokens_purpose_check;
        ALTER TABLE {T} ADD CONSTRAINT account_tokens_purpose_check CHECK (purpose IN ({_in(purposes)}));
        ALTER TABLE {T} DROP CONSTRAINT account_tokens_revoked_reason_check;
        ALTER TABLE {T} ADD CONSTRAINT account_tokens_revoked_reason_check CHECK (revoked_reason IN ({_in(reasons)}));
    """


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(_checks(PURPOSES + NEW_PURPOSES, REASONS + NEW_REASONS))
    op.execute(f"""
        ALTER TABLE {T} ADD COLUMN address TEXT CHECK (length(address) BETWEEN 3 AND 254);
        ALTER TABLE {T} ADD CONSTRAINT account_tokens_address_while_needed CHECK (
            CASE purpose
                WHEN 'email_change' THEN (address IS NOT NULL) = (used_at IS NULL AND revoked_at IS NULL)
                WHEN 'email_keep' THEN address IS NULL OR revoked_reason = 'email_changed'
                ELSE address IS NULL
            END);
        COMMENT ON COLUMN {T}.address IS
          'UX-544: where the e-mail of this row goes when it is not the address of the account: the one asked for, until it is confirmed, annulled or expired; '
          'the former one, for a day, once the account has changed. The messenger reads it from here, never from its queue.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        DELETE FROM {T} WHERE purpose IN ({_in(NEW_PURPOSES)});
        UPDATE {T} SET revoked_reason = 'superseded' WHERE revoked_reason IN ({_in(NEW_REASONS)});
        ALTER TABLE {T} DROP CONSTRAINT account_tokens_address_while_needed;
        ALTER TABLE {T} DROP COLUMN address;
    """)
    op.execute(_checks(PURPOSES, REASONS))
