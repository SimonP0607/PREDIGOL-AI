"""Only the owner may use the maintenance switch, and the security trail is append-only for the application (SEG-008: H-BD-01, H-BD-03)

WHY THIS EXISTS
---------------
Every append-only guard of the database (``ai.refuse_change``, ``intel.refuse_change``, ``customer.payment_requests_guard`` ... 15
trigger functions today) let a row through when ``fbi.<x>_maintenance`` was ``'on'``. PostgreSQL lets ANY role set a variable of its
own prefix (``SET LOCAL fbi.ai_maintenance = 'on'``), so the worker - or the API in ``customer`` - could rewrite or delete the history
the guards exist for: the IA's decisions, the agents' promotions, what a reader declared in a «ya pagué» (audit of 18-nov-2026, H-BD-01).
And ``auth.audit_events`` - failed sign-ins, lockouts, role changes - had no guard at all: the API could delete or rewrite it (H-BD-03).

WHAT CHANGES
------------
- ``public.maintenance_switch_on(setting, relation)``: the switch is on AND the role is the owner of the guarded table - the session's
  role (the owner's maintenance, the migrations, and the cascades the owner sets off), or the current role in a function of the owner
  called directly (``pg_trigger_depth() = 1``: the two functions below). A cascade that the worker sets off runs as the table's owner but
  deeper than 1, from a session that is not the owner's: refused.
- The 15 guards ask that function instead of reading the variable. They are rewritten from their own definition: the one expression
  ``coalesce(current_setting('fbi.<x>_maintenance', true), '') = 'on'`` becomes ``public.maintenance_switch_on('fbi.<x>_maintenance',
  TG_RELID)``; nothing else of a guard changes. A guard a later migration writes must ask the function too
  (``tests/integration/test_db_roles.py`` fails on one that reads the variable itself).
- ``customer.forget_lifecycle(user_id)`` and ``customer.purge_lifecycle(before)``: the only two deletions of
  ``customer.lifecycle_snapshots`` the API makes (the anonymisation, A7; the 24 months' retention, B11), as functions of the owner
  (SECURITY DEFINER, ``search_path`` fixed, EXECUTE for nobody but what ``grants.sql`` gives the API). The retention never deletes a
  day younger than 730 days, whatever it is asked.
- ``auth.audit_events``: a trigger refuses any UPDATE or DELETE of a role that is not the owner, except the anonymisation's mask - the
  address of an account, still that account's, becoming ``deleted-<id>@deleted.invalid``, nothing else of the row changing.
  ``grants.sql`` leaves the API INSERT and UPDATE of that one column.

WHY THE SWITCH IS SET IN THE BODY (SEG-011, 7-dic-2026)
------------------------------------------------------
The first version put ``SET fbi.customer_maintenance = 'on'`` in the two functions' definitions. Since PostgreSQL 15 a ``SET``
clause of ``CREATE FUNCTION`` on a placeholder variable (``fbi.*``, which no extension registers) needs a superuser or a
``GRANT SET ON PARAMETER``: production's owner ``fbi`` is NOSUPERUSER, so the deploy of 6-dic failed here twice ("permission denied
to set parameter") and rolled back whole, while the CI - whose ``fbi`` is the image's superuser - passed. The body now sets it with
``set_config(..., true)`` (allowed to any role for its own placeholder, local to the transaction) and puts the previous value back
before returning; a value left in the API's transaction would not count anyway (``maintenance_switch_on`` accepts it only for the
owner). The CI now also migrates with an owner that is not a superuser (``backend.yml``).

No table is rewritten and no row is written: ``CREATE OR REPLACE FUNCTION`` and one ``CREATE TRIGGER`` (a short lock on
``auth.audit_events``, bounded by ``lock_timeout``). Downgrade puts the guards back as they were and drops what this adds.

Revision ID: 0193
Revises: 0192
"""

from __future__ import annotations

from alembic import op

revision = "0193"
down_revision = "0192"
branch_labels = None
depends_on = None

OLD = r"coalesce\(current_setting\(('fbi\.[a-z_]+_maintenance'), true\), ''\) = 'on'"
NEW = r"public\.maintenance_switch_on\(('fbi\.[a-z_]+_maintenance'), TG_RELID\)"
GUARDS = 15
"""The guards that read the variable at 0192 (``ai`` 3, ``analytics`` 1, ``core`` 4, ``customer`` 5, ``intel`` 1, ``models`` 1)."""

HELPER = """
CREATE FUNCTION public.maintenance_switch_on(setting text, rel oid) RETURNS boolean
LANGUAGE sql STABLE
SET search_path = pg_catalog, pg_temp
AS $fn$
  SELECT coalesce(current_setting(setting, true), '') = 'on'
     AND EXISTS (
           SELECT 1 FROM pg_class c
            WHERE c.oid = rel
              AND (pg_has_role(session_user, c.relowner, 'USAGE')
                   OR (pg_has_role(current_user, c.relowner, 'USAGE') AND pg_trigger_depth() = 1)))
$fn$;
COMMENT ON FUNCTION public.maintenance_switch_on(text, oid) IS
  'SEG-008 (H-BD-01): the maintenance switch of an append-only guard counts only for the owner of the guarded table: its session, or a '
  'function of the owner called directly. Every guard asks this instead of reading fbi.<x>_maintenance itself.';
"""

LIFECYCLE = """
CREATE FUNCTION customer.forget_lifecycle(p_user_id bigint) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $fn$
DECLARE
  n integer;
  prev text := current_setting('fbi.customer_maintenance', true);
BEGIN
  PERFORM set_config('fbi.customer_maintenance', 'on', true);
  DELETE FROM customer.lifecycle_snapshots WHERE user_id = p_user_id;
  GET DIAGNOSTICS n = ROW_COUNT;
  PERFORM set_config('fbi.customer_maintenance', coalesce(prev, ''), true);
  RETURN n;
END
$fn$;
COMMENT ON FUNCTION customer.forget_lifecycle(bigint) IS
  'SEG-008: the anonymisation of an account (A7) deletes its states of the day; the only way the API deletes one for an account.';
REVOKE ALL ON FUNCTION customer.forget_lifecycle(bigint) FROM PUBLIC;

CREATE FUNCTION customer.purge_lifecycle(p_before date) RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $fn$
DECLARE
  n integer;
  prev text := current_setting('fbi.customer_maintenance', true);
BEGIN
  PERFORM set_config('fbi.customer_maintenance', 'on', true);
  DELETE FROM customer.lifecycle_snapshots
   WHERE day < least(p_before, (now() AT TIME ZONE 'America/Bogota')::date - 730);
  GET DIAGNOSTICS n = ROW_COUNT;
  PERFORM set_config('fbi.customer_maintenance', coalesce(prev, ''), true);
  RETURN n;
END
$fn$;
COMMENT ON FUNCTION customer.purge_lifecycle(date) IS
  'SEG-008: the 24 months'' retention of the states of the day (B11): days before p_before, never one younger than 730 days.';
REVOKE ALL ON FUNCTION customer.purge_lifecycle(date) FROM PUBLIC;
"""

AUDIT_TRAIL = r"""
CREATE FUNCTION auth.audit_events_guard() RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog, pg_temp
AS $fn$
BEGIN
  IF pg_has_role(current_user, (SELECT c.relowner FROM pg_class c WHERE c.oid = TG_RELID), 'USAGE') THEN
    RETURN COALESCE(NEW, OLD);
  END IF;
  IF TG_OP = 'UPDATE'
     AND NEW.email ~ '^deleted-[0-9]{1,18}@deleted\.invalid$'
     AND OLD.email IS NOT NULL
     AND (to_jsonb(NEW) - 'email') = (to_jsonb(OLD) - 'email')
     AND EXISTS (SELECT 1 FROM auth.users u
                  WHERE u.id = substring(NEW.email FROM '^deleted-([0-9]+)@')::bigint AND u.email = OLD.email) THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'auth.audit_events: the security trail is append-only for the application (% refused)', TG_OP
    USING ERRCODE = 'check_violation';
END
$fn$;
COMMENT ON FUNCTION auth.audit_events_guard() IS
  'SEG-008 (H-BD-03): only the owner changes or deletes a line of the security trail; the application may only mask the address of an '
  'account being anonymised (deleted-<id>@deleted.invalid), nothing else of the line.';
CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE ON auth.audit_events
  FOR EACH ROW EXECUTE FUNCTION auth.audit_events_guard();
"""


def _rewrite(pattern: str, replacement: str, expected: int) -> str:
    """Rewrites every trigger function whose body matches ``pattern`` from its own definition, and refuses if they are not
    ``expected`` (a guard was added or changed since this was written: look at it before rewriting it blindly)."""
    return f"""
DO $rewrite$
DECLARE
  fn oid;
  n int := 0;
BEGIN
  FOR fn IN
    SELECT p.oid FROM pg_proc p
     WHERE p.prorettype = 'trigger'::regtype AND p.prosrc ~ $re${pattern}$re$
     ORDER BY p.oid
  LOOP
    EXECUTE regexp_replace(pg_get_functiondef(fn), $re${pattern}$re$, $re${replacement}$re$, 'g');
    n := n + 1;
  END LOOP;
  IF n <> {expected} THEN
    RAISE EXCEPTION '0193: % guard functions match, % expected - review them before this migration rewrites them', n, {expected};
  END IF;
  IF EXISTS (SELECT 1 FROM pg_proc p WHERE p.prorettype = 'trigger'::regtype AND p.prosrc ~ $re${pattern}$re$) THEN
    RAISE EXCEPTION '0193: a guard still matches after the rewrite';
  END IF;
END
$rewrite$;
"""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(HELPER)
    op.execute(_rewrite(OLD, r"public.maintenance_switch_on(\1, TG_RELID)", GUARDS))
    op.execute(LIFECYCLE)
    op.execute(AUDIT_TRAIL)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TRIGGER IF EXISTS audit_events_append_only ON auth.audit_events")
    op.execute("DROP FUNCTION IF EXISTS auth.audit_events_guard()")
    op.execute("DROP FUNCTION IF EXISTS customer.purge_lifecycle(date)")
    op.execute("DROP FUNCTION IF EXISTS customer.forget_lifecycle(bigint)")
    op.execute(_rewrite(NEW, r"coalesce(current_setting(\1, true), '') = 'on'", GUARDS))
    op.execute("DROP FUNCTION IF EXISTS public.maintenance_switch_on(text, oid)")
