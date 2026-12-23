-- The roles that only the DATABASE SUPERUSER can create, for a cluster that already exists (a new one gets them from
-- db/initdb/10-predigol-roles.sh, which carries the same statements). Idempotent.
--
--   predigol_rollback   NOLOGIN. The automatic roll-back of an agent's promotion (Plan Maestro IA, sections 25 and 32). It reads
--                       intel.promotions and writes ONE kind of row in it: the demotion, by the system, of the agent that is the
--                       champion of a family right now. The row policy of migration 0111 says exactly which row, and grants.sql
--                       gives the role its privileges. The worker reaches it with SET ROLE: the membership carries SET and not
--                       INHERIT, so the worker does not get the role's privileges until it asks for them, and then it has ONLY
--                       those - it cannot promote, and it cannot write any other entity.
--   predigol_learning   NOLOGIN. The Learning Analyst (la-v1, Plan Maestro IA phase 5): the hypotheses it proposes are written as this role. It
--                       reads and inserts into analytics.research_hypotheses and has nothing else anywhere: it cannot write intel.promotions
--                       (it has no privilege on it, and the row policy of migration 0111 would refuse it anyway), so an analyst that is mistaken or
--                       manipulated can propose a hypothesis and cannot promote anything. Reached with SET ROLE, as predigol_rollback is. A cluster
--                       where this role does not exist yet still runs the analyst as the worker, which cannot sign an agent promotion either.
--
--   predigol_messenger  LOGIN (SEG-020). The messenger: it sends the readers' e-mails and the notices on their devices, and until this role existed it signed
--                       in as the API, with everything the API may do: the password hashes, the sessions, the console. What it needs is in
--                       grants.sql. Created without a password: bin/db-roles.sh gives it the one of predigol.env.
--
-- Run it as the superuser, inside the database container, from the checkout (the same way grants.sql travels, on stdin):
--
--   docker compose ... exec -T postgres psql -U postgres -d fbi -v ON_ERROR_STOP=1 -qX -f - < db/roles.sql
--
-- then apply the grants (predigolctl grants).

DO $roles$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_worker') THEN
    RAISE EXCEPTION 'the role predigol_worker does not exist: this is not a PrediGol cluster';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_rollback') THEN
    CREATE ROLE predigol_rollback NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_learning') THEN
    CREATE ROLE predigol_learning NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_messenger') THEN
    CREATE ROLE predigol_messenger LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
END
$roles$;
COMMENT ON ROLE predigol_rollback IS 'PrediGol: writes only the automatic demotion of a champion agent in intel.promotions (reached with SET ROLE)';
GRANT predigol_rollback TO predigol_worker WITH INHERIT FALSE, SET TRUE;
COMMENT ON ROLE predigol_learning IS 'PrediGol: the Learning Analyst writes only hypotheses (analytics.research_hypotheses), never a promotion (reached with SET ROLE)';
GRANT predigol_learning TO predigol_worker WITH INHERIT FALSE, SET TRUE;
COMMENT ON ROLE predigol_messenger IS 'PrediGol messenger: the queue of messages and notices, the retention of the readers'' data; no password hash, no session, no console';
DO $connect$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_database WHERE datname = 'fbi') THEN   -- (a test cluster has another name for it)
    GRANT CONNECT ON DATABASE fbi TO predigol_messenger;
  END IF;
END
$connect$;
ALTER ROLE predigol_messenger SET idle_in_transaction_session_timeout = '60s';
ALTER ROLE predigol_messenger SET statement_timeout = '30s';

-- PostgreSQL writes down every query that takes two seconds (log_min_duration_statement) and the plan of the ones that take five (auto_explain), with the values
-- that travelled in it. From the API and the messenger those are an address, an IP or what a reader wrote (SEG-023; H-BD-08): the log keeps the query and leaves its
-- values out. The worker's - matches, prices - stay: they are what explains a slow one.
ALTER ROLE predigol_api SET log_parameter_max_length = 0;
ALTER ROLE predigol_messenger SET log_parameter_max_length = 0;
ALTER ROLE predigol_api SET auto_explain.log_parameter_max_length = 0;
ALTER ROLE predigol_messenger SET auto_explain.log_parameter_max_length = 0;
