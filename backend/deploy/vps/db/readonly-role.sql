-- predigol_readonly: the database login of the diagnostic account (SEG-025; S4, piece P5). Run as the superuser `postgres`, connected to the database `postgres`,
-- ONLY by bin/diag-account.sh (and the test that proves it), which sets these psql variables first - nothing travels on a command line:
--   db      the application's database (fbi)
--   create  true when the role does not exist yet            pw  the password's SCRAM verifier (the script computes it: the server never sees the clear text)
--   rotate  true to give an existing role a new password
-- Idempotent: the attributes below are put back on every run, so a hand edit does not stay. What the role may READ is db/grants.sql (it runs after this).
--
-- The role owns nothing, belongs to no role (no pg_read_all_stats: another session's query text may hold an e-mail address), and in the application's database
-- creates nothing (no TEMPORARY, no CREATE on any schema) and writes nothing. The settings below are defaults for its sessions, wide enough for a measurement
-- (bin/diag-measure: half an hour, two connections each); the limits that hold are the missing privileges, ten connections at most, the space of its temporary files
-- (only a superuser can change it), and the ones bin/predigol-diag-shell puts on every question: ten seconds.

\if :create
  CREATE ROLE predigol_readonly LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT CONNECTION LIMIT 10 PASSWORD :'pw';
\endif
\if :rotate
  ALTER ROLE predigol_readonly PASSWORD :'pw';
\endif

ALTER ROLE predigol_readonly WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT CONNECTION LIMIT 10;
ALTER ROLE predigol_readonly SET default_transaction_read_only = on;
ALTER ROLE predigol_readonly SET statement_timeout = '15min';
ALTER ROLE predigol_readonly SET lock_timeout = '2s';
ALTER ROLE predigol_readonly SET idle_in_transaction_session_timeout = '10min';
ALTER ROLE predigol_readonly SET temp_file_limit = '2GB';
ALTER ROLE predigol_readonly SET max_parallel_workers_per_gather = 0;
ALTER ROLE predigol_readonly SET application_name = 'predigol-diag';
COMMENT ON ROLE predigol_readonly IS 'PrediGol, diagnostic account: SELECT on what is not a person''s (db/grants.sql); no accounts, no writes';

-- nothing to a stranger, CONNECT to this role (the initdb script already took the database away from PUBLIC)
REVOKE ALL ON DATABASE :"db" FROM predigol_readonly;
GRANT CONNECT ON DATABASE :"db" TO predigol_readonly;
