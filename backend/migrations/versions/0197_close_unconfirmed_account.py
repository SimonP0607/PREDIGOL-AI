"""Closing an account that never confirmed its address is a function of the owner (SEG-020, H-BD-04)

WHY THIS EXISTS
---------------
The messenger closes the accounts that registered and never confirmed their address, seven days later (UX-038, ``FBI_SIGNUP_PURGE``, off
today: ``dry``). It did it with an UPDATE of ``auth.users``: address, name, password hash, state. The messenger now has its own user of the
database (``predigol_messenger``, db/grants.sql) and that user must not be able to write a password hash or a state on anybody's account, so
the one change it needs becomes a function that can make no other - the way of ``customer.purge_lifecycle`` (SEG-008, migration 0193).

WHAT CHANGES
------------
``auth.close_unconfirmed(user_id, before, password_hash)`` (SECURITY DEFINER, ``search_path`` fixed, EXECUTE for nobody but what
``grants.sql`` gives): closes ONE account, and only one that registered by itself, never confirmed its address and is older than ``before``
- never one younger than seven days, whatever it is asked. It does what the code did, together or not at all: the row stays with the address
masked, the names and the mobile gone and a password nobody knows; its links stop working; its queued messages are suppressed; one line in
the security trail. True when it closed it, false when the account is not one of those.

No table is touched and no row is written: one CREATE FUNCTION. Downgrade drops it (the older code does not know it).

Revision ID: 0197
Revises: 0196
"""

from alembic import op

revision = "0197"
down_revision = "0196"
branch_labels = None
depends_on = None

FUNCTION = """
CREATE FUNCTION auth.close_unconfirmed(p_user_id bigint, p_before timestamptz, p_password_hash text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $fn$
BEGIN
  UPDATE auth.users
     SET email = 'deleted-' || id || '@deleted.invalid', display_name = 'deleted-' || id, password_hash = p_password_hash, status = 'deleted',
         first_name = NULL, last_name = NULL, phone_e164 = NULL, email_verified_at = NULL, updated_at = now()
   WHERE id = p_user_id AND status = 'pending' AND origin = 'signup' AND created_at < least(p_before, now() - interval '7 days');
  IF NOT FOUND THEN
    RETURN false;
  END IF;
  UPDATE auth.account_tokens SET revoked_at = now(), revoked_reason = 'account_closed'
   WHERE user_id = p_user_id AND used_at IS NULL AND revoked_at IS NULL;
  UPDATE customer.messages_outbox SET status = 'suppressed', last_error = 'the account was closed', updated_at = now()
   WHERE user_id = p_user_id AND status = 'queued';
  INSERT INTO auth.audit_events (action, target_user_id, detail) VALUES ('signup.unconfirmed_closed', p_user_id, '{}'::jsonb);
  RETURN true;
END
$fn$;
COMMENT ON FUNCTION auth.close_unconfirmed(bigint, timestamptz, text) IS
  'SEG-020: closes one account that registered by itself and never confirmed its address, older than p_before and never younger than seven '
  'days: masked, its links and queued messages stopped, one line in the security trail. The only change of an account the messenger makes.';
REVOKE ALL ON FUNCTION auth.close_unconfirmed(bigint, timestamptz, text) FROM PUBLIC;
"""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(FUNCTION)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP FUNCTION IF EXISTS auth.close_unconfirmed(bigint, timestamptz, text)")
