-- What the worker and the API may do in the database - least privilege, never a superuser for the application.
--
--   fbi              OWNS the database and every object in it: migrations, backups, maintenance. NOSUPERUSER.
--   predigol_worker  the worker: reads and writes every data schema (core, market, features, models, picks, raw,
--                    audit, analytics ...). No DDL, nothing in auth or customer, never the migration ledger.
--   predigol_api     the API: reads what it shows; writes only accounts (auth, their one-use links included -
--                    plan UX, A7), the customer's own data (customer: consents, privacy requests - A4; the
--                    messages to readers and their choices - A5; product analytics - A6; the membership - A8), a
--                    user's own records (picks.user_*) and the Admin Console's few tables (AI layer, research
--                    decisions, the evidence-ledger verdicts, the AI decision layer's run requests). Never ai.*
--                    results: those are the worker's, append-only. Nor what only the messenger writes (SEG-023):
--                    the job ledger, the analytics' daily aggregate, the readers' states of the day, what is
--                    deleted past its retention.
--   predigol_messenger  the messenger (plan UX, A5; SEG-020), LOGIN, created by bin/db-roles.sh: the queue of messages and of
--                    notices on devices, the owner's notices, its own cycles in the job ledger, the retention of the
--                    readers' data. Nothing by default: only the block at the end of this file, by column where a table
--                    holds more than it needs. It never reads a password hash, a second factor or a session.
--   predigol_readonly  the diagnostic account of the server (SEG-025; S4, P5), LOGIN, created by `predigolctl diag on`: it reads what the
--                    manifest below classes as football's, PrediGol's own work or the ledger, and the audit tables that name nobody.
--                    Never an account, a reader's data or a notice; it writes nothing anywhere.
--   predigol_rollback  (NOLOGIN, created by the operator: db/roles.sql) the automatic roll-back of an agent's promotion:
--                    reads intel.promotions and inserts into it, nothing else anywhere. Which row it may insert is the
--                    row policy of migration 0111, not this file: the worker reaches the role with SET ROLE.
--   predigol_learning  (NOLOGIN, created by the operator: db/roles.sql) the Learning Analyst (phase 5): reads and inserts hypotheses
--                    (analytics.research_hypotheses) and nothing else anywhere - in particular nothing in intel.promotions.
--
-- Run as the owner after EVERY migration (bin/predigolctl does: deploy, import). Idempotent. A table a future
-- migration adds is covered at once by the default privileges below, and re-granted explicitly the next run.
--
-- THE MANIFEST (SEG-008, H-BD-05), at the end of this file, is the last word: every table, view and materialized view of the
-- application is listed there with its class and exactly what the worker and the API may do with it, and that is applied after
-- everything above. A migration that adds a table adds its line in the same change: tests/integration/test_db_roles.py fails while a
-- relation of the database is not in the manifest, and while what a role can do is not what its line says.
-- The roles themselves are created once, by db/initdb/10-predigol-roles.sh, when the data folder is new.

DO $grants$
DECLARE
  s text;
BEGIN
  FOR s IN
    SELECT nspname FROM pg_namespace
    WHERE nspname NOT LIKE 'pg\_%' AND nspname <> 'information_schema'
  LOOP
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO predigol_api, predigol_worker', s);
    EXECUTE format('GRANT SELECT ON ALL TABLES IN SCHEMA %I TO predigol_api', s);
    EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA %I GRANT SELECT ON TABLES TO predigol_api', s);
    IF s = 'auth' THEN
      EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA auth FROM predigol_worker';
      EXECUTE 'REVOKE USAGE ON SCHEMA auth FROM predigol_worker';
    ELSIF s = 'customer' THEN
      -- The customer's own data (plan UX, A4) is treated as auth is: the worker of PrediGol Intelligence never reads
      -- it. Its sequences and the default privileges too, so a table a later migration adds never reaches the worker,
      -- even after a run of an older version of this file.
      EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA customer FROM predigol_worker';
      EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA customer FROM predigol_worker';
      EXECUTE 'ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA customer REVOKE ALL ON TABLES FROM predigol_worker';
      EXECUTE 'ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA customer REVOKE ALL ON SEQUENCES FROM predigol_worker';
      EXECUTE 'REVOKE USAGE ON SCHEMA customer FROM predigol_worker';
    ELSIF s = ANY (ARRAY['ai', 'analytics', 'audit', 'core', 'features', 'intel', 'market', 'models', 'news', 'picks', 'public', 'raw']) THEN
      -- The data schemas the worker works in (SEG-008, H-BD-05). A schema that is not in this list - a new one - gives the worker
      -- nothing by default: its tables reach the worker only through the manifest at the end of this file.
      EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA %I TO predigol_worker', s);
      EXECUTE format('GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA %I TO predigol_worker', s);
      EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA %I '
                     'GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO predigol_worker', s);
      EXECUTE format('ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA %I '
                     'GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO predigol_worker', s);
    END IF;
  END LOOP;
END
$grants$;

-- The migration ledger: read by both (the health check shows the revision), written only by the owner.
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON public.alembic_version FROM predigol_worker, predigol_api;

-- The incident register (S3, bin/incident-dump.sh and bin/incident.sh): the owner role writes and reads it; the application never does. The loop above
-- hands the API SELECT and the worker every privilege on every table of every schema, so for these objects it is taken back, after every migration.
DO $incidents$
BEGIN
  IF to_regclass('audit.incident_events') IS NOT NULL THEN
    REVOKE ALL ON audit.incident_events FROM predigol_api, predigol_worker;
    REVOKE ALL ON SEQUENCE audit.incident_events_id_seq FROM predigol_api, predigol_worker;
  END IF;
  IF to_regclass('audit.incidents') IS NOT NULL THEN
    REVOKE ALL ON audit.incidents FROM predigol_api, predigol_worker;
  END IF;
END
$incidents$;

-- The use of the provider and the size of the database (plan PM, PM-01-02, migration 0168). The loop above already gives the API SELECT
-- (the console reads the three) and the worker everything; here it is narrowed to what each one does:
--   raw.provider_endpoint_usage, raw.provider_minute_daily  the worker adds counts and summaries (INSERT, UPDATE); it never deletes one.
--   audit.db_size_history                                   written by the owner alone (bin/storage-report.sh); the application only reads.
DO $provider_usage$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['raw.provider_endpoint_usage', 'raw.provider_minute_daily'] LOOP
    IF to_regclass(t) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', t;
      CONTINUE;
    END IF;
    EXECUTE format('GRANT SELECT, INSERT, UPDATE ON %s TO predigol_worker', t);
    EXECUTE format('REVOKE DELETE, TRUNCATE ON %s FROM predigol_worker', t);
  END LOOP;
  IF to_regclass('audit.db_size_history') IS NULL THEN
    RAISE NOTICE 'grants: audit.db_size_history does not exist (yet) - skipped';
  ELSE
    REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON audit.db_size_history FROM predigol_api, predigol_worker;
    GRANT SELECT ON audit.db_size_history TO predigol_api, predigol_worker;
  END IF;
END
$provider_usage$;

-- The availability matrix (plan PM, PM-02-02, migration 0169). The loop above already gives the API SELECT (the resolver and C-16 read
-- the five) and the worker everything; here it is narrowed to what the nightly batch and the shadow comparison do:
--   analytics.coverage_cells, analytics.market_availability,
--   analytics.coverage_fixture_facts                                   the worker writes and rewrites its cells (INSERT, UPDATE); it never deletes one.
--   analytics.coverage_changes, analytics.availability_discrepancies  append-only: the worker adds rows (INSERT), never edits or deletes one.
DO $availability$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['analytics.coverage_cells', 'analytics.market_availability', 'analytics.coverage_fixture_facts'] LOOP
    IF to_regclass(t) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', t;
      CONTINUE;
    END IF;
    EXECUTE format('GRANT SELECT, INSERT, UPDATE ON %s TO predigol_worker', t);
    EXECUTE format('REVOKE DELETE, TRUNCATE ON %s FROM predigol_worker', t);
    EXECUTE format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON %s FROM predigol_api', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['analytics.coverage_changes', 'analytics.availability_discrepancies'] LOOP
    IF to_regclass(t) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', t;
      CONTINUE;
    END IF;
    EXECUTE format('GRANT SELECT, INSERT ON %s TO predigol_worker', t);
    EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON %s FROM predigol_worker', t);
    EXECUTE format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON %s FROM predigol_api', t);
    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO predigol_worker', pg_get_serial_sequence(t, 'id'));
  END LOOP;
END
$availability$;

-- The market's margin and dispersion by competition, market and day (plan PM, PM-05-07, migration 0170). The loop above already gives the
-- API SELECT (the console reads it) and the worker everything; here it is narrowed to what the nightly batch does:
--   market.league_daily_stats   the worker writes and rewrites a day's rows (INSERT, UPDATE: late prices measure a day again); it never deletes one.
DO $league_daily$
BEGIN
  IF to_regclass('market.league_daily_stats') IS NULL THEN
    RAISE NOTICE 'grants: market.league_daily_stats does not exist (yet) - skipped';
  ELSE
    GRANT SELECT, INSERT, UPDATE ON market.league_daily_stats TO predigol_worker;
    REVOKE DELETE, TRUNCATE ON market.league_daily_stats FROM predigol_worker;
    REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON market.league_daily_stats FROM predigol_api;
  END IF;
END
$league_daily$;

-- The private evaluation of the models by competition and coverage level, and the weekly board (plan PM, PM-12-06 and PM-12-01, migration
-- 0172). The loop above already gives the API SELECT (the owner's board reads them) and the worker everything; here it is narrowed to
-- what the weekly batch does:
--   analytics.evaluation_reports, analytics.evaluation_segments   append-only: the worker adds rows (INSERT), never edits or deletes one.
DO $evaluation_board$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['analytics.evaluation_reports', 'analytics.evaluation_segments'] LOOP
    IF to_regclass(t) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', t;
      CONTINUE;
    END IF;
    EXECUTE format('GRANT SELECT, INSERT ON %s TO predigol_worker', t);
    EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON %s FROM predigol_worker', t);
    EXECUTE format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON %s FROM predigol_api', t);
    EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO predigol_worker', pg_get_serial_sequence(t, 'id'));
  END LOOP;
END
$evaluation_board$;

-- The team statistics by half and the register of what was asked for them (plan PM, PM-05-01 and PM-05-02, migration 0175). The loop above
-- already gives the API SELECT (the Match Center and the settlement read them) and the worker everything; here it is narrowed to what the
-- closing pass and the night-time fill do:
--   core.fixture_team_stats_period, core.fixture_period_asks   the worker adds a match's rows and rewrites them when it asks again
--                                                              (INSERT, UPDATE); it never deletes one.
DO $period_stats$
DECLARE
  t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['core.fixture_team_stats_period', 'core.fixture_period_asks'] LOOP
    IF to_regclass(t) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', t;
      CONTINUE;
    END IF;
    EXECUTE format('GRANT SELECT, INSERT, UPDATE ON %s TO predigol_worker', t);
    EXECUTE format('REVOKE DELETE, TRUNCATE ON %s FROM predigol_worker', t);
    EXECUTE format('REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON %s FROM predigol_api', t);
  END LOOP;
END
$period_stats$;

-- The API's writes. In auth, what it writes on each table is the manifest's (SEG-008, H-BD-03: it never deletes an account, a
-- role or a line of the security trail, nor edits the roles); a table a later migration adds gets INSERT by default and nothing more
-- until the manifest says so.
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA auth TO predigol_api;
ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA auth GRANT INSERT ON TABLES TO predigol_api;
ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA auth REVOKE UPDATE, DELETE ON TABLES FROM predigol_api;
ALTER DEFAULT PRIVILEGES FOR ROLE fbi IN SCHEMA auth GRANT USAGE, SELECT ON SEQUENCES TO predigol_api;

DO $api_writes$
DECLARE
  t text;
  seq regclass;
BEGIN
  FOREACH t IN ARRAY ARRAY[
    -- the customer's own data (fbi.customer, plan UX, A4): a consent and a request's message are never edited or
    -- deleted (the tables' own triggers refuse it too); a request's status changes
    'customer.consents:INSERT', 'customer.support_tickets:INSERT, UPDATE', 'customer.ticket_messages:INSERT',
    -- the messages to readers and their choices (fbi.messaging, plan UX, A5): a queued message's fate changes, it
    -- is never deleted (the table's own triggers refuse it too); the owner's notices of what a reader has just done
    -- (the worker's notifier sends them)
    'customer.messages_outbox:INSERT, UPDATE',
    -- a reader's choices; deleted with the rest of what the reader keeps when their account is anonymised at their
    -- request, with the owner's confirmation (fbi.auth.anonymize, plan UX, A7)
    'customer.preferences:INSERT, UPDATE, DELETE',
    -- what a reader has seen of the welcome tour and the guides (fbi.customer.guides, UX-032): deleted with the rest of
    -- what the reader keeps when their account is anonymised
    'customer.guide_progress:INSERT, UPDATE, DELETE',
    'audit.notifications:INSERT',
    -- the calls to endpoints on their way out, a count per day and kind of caller (fbi.api.services.deprecated, BE-033)
    'audit.deprecated_api_use:INSERT, UPDATE',
    -- product analytics (fbi.customer.events, plan UX, A6): the API records a reader's events. The daily aggregate and
    -- what is deleted past its retention are the messenger's (its block, at the end)
    'customer.product_events:INSERT',
    -- the membership (fbi.customer.membership, plan UX, A8): the owner's payments, periods and their events, and the
    -- messenger's notices of a period's end - recorded, never edited or deleted (the tables' own triggers refuse it)
    'customer.payments:INSERT', 'customer.membership_periods:INSERT', 'customer.membership_events:INSERT',
    -- the coupons of the membership (fbi.customer.discounts, UX-005): the owner creates one and may disable it (the only
    -- change its own trigger allows, once); a reader holding one is recorded, never edited or deleted
    'customer.coupons:INSERT, UPDATE', 'customer.coupon_redemptions:INSERT',
    -- a reader's favourite leagues and teams (fbi.customer.favorites, plan UX, A13): chosen or removed, never edited but for the bell of a
    -- team (one column, after the manifest); deleted with the rest of what the reader keeps when the account is anonymised (A7)
    'customer.favorites:INSERT, DELETE',
    -- what readers think of PrediGol (fbi.customer.feedback, plan UX, B6): the survey answered or closed, «¿Te sirvió?»
    -- answered and changed; deleted when the account is anonymised (A7) and, once the owner switches the purge on, by the
    -- messenger past its 24 months
    'customer.feedback:INSERT, UPDATE, DELETE',
    -- the readers' notices on their devices (fbi.customer.push and fbi.messaging.push_jobs, plan UX, B7): a browser allowed
    -- and revoked (never edited otherwise), a match's bell rung, changed and taken away, the queue written and its fate
    -- recorded; all deleted when the account is anonymised (A7) and, once the owner switches the purge on, by the messenger
    -- (notices past 90 days, revoked browsers past 30)
    'customer.push_subscriptions:INSERT, UPDATE, DELETE', 'customer.match_alerts:INSERT, UPDATE, DELETE',
    'customer.push_notices:INSERT, UPDATE, DELETE',
    -- the owner's communiqués (fbi.customer.announcements, plan UX, 4.3): written and published from the console, hidden again
    -- (never deleted: a trigger refuses it); what was done to each is a line of the record, append-only
    'customer.announcements:INSERT, UPDATE', 'customer.announcement_log:INSERT',
    -- a reader's request for access, «ya pagué» (plan del flujo de usuario, tramo 1, UX-027): made by the reader, decided by the
    -- owner (status, decision), blanked of the payer's name and note when the account is anonymised; never deleted (a trigger
    -- refuses it) and never edited once decided
    'customer.payment_requests:INSERT, UPDATE',
    -- a reader's secret calendar link of the teams they follow (Plan Maestro PM, PM-14-06, migration 0171): made, revoked (a new one
    -- revokes the previous), its last reading noted at most once an hour; deleted when the account is anonymised (A7). Only the
    -- SHA-256 of the secret is stored; the worker never reads customer
    'customer.calendar_feeds:INSERT, UPDATE, DELETE',
    -- a reader's «solo fútbol» mode and voluntary pause (Plan Maestro PM, PM-14-07, migration 0176): chosen by the reader, read by the
    -- API for every request that shows a price; deleted when the account is anonymised (A7). The worker never reads customer
    'customer.wellbeing:INSERT, UPDATE, DELETE',
    -- «El reto del día» (UX-526, migration 0202): the hidden player of each day, written once by the API and never changed; and what each
    -- reader tried, deleted when the account is anonymised (A7)
    'customer.daily_challenges:INSERT', 'customer.challenge_plays:INSERT, UPDATE, DELETE',
    -- «¿Quién gana?» (UX-527, migration 0203): a reader's vote in a match, changed until it starts; deleted when the account is
    -- anonymised (A7)
    'customer.match_votes:INSERT, UPDATE, DELETE',
    -- «La polla» (UX-563, migration 0213): the groups of readers, who is in each, the score each one says of a match until it starts - deleted, or handed to
    -- who stays, when the account is anonymised (A7) -, and PrediGol's own score of a match that started, written once
    'customer.pools:INSERT, UPDATE, DELETE', 'customer.pool_members:INSERT, UPDATE, DELETE', 'customer.score_guesses:INSERT, UPDATE, DELETE',
    'customer.pool_calls:INSERT',
    -- PrediGol on Telegram (UX-537, migration 0210): a reader's chat linked with a one-use code (its SHA-256 only), its notices switched, unlinked; deleted
    -- when the account is anonymised (A7). Which bot it is, the messenger writes
    'customer.telegram_links:INSERT, UPDATE, DELETE',
    -- and its group (UX-538, migration 0211): the one the owner made, noted when Telegram says the bot is in it; and who asked to join, is in or was put
    -- out, as Telegram tells it. What is written there is the messenger's
    'customer.telegram_group:INSERT, UPDATE, DELETE', 'customer.telegram_group_members:INSERT, UPDATE, DELETE',
    -- whom the owner put out of it, by their account (UX-564, migration 0214): until he lets them back, or the account is anonymised
    'customer.telegram_group_put_out:INSERT, UPDATE, DELETE',
    -- how many questions the bot answers each day and about what (UX-605, migration 0217): figures added to as they come, never whose
    'customer.bot_days:INSERT, UPDATE',
    -- a user's own records (fbi.userdata)
    'picks.user_picks:INSERT, UPDATE, DELETE', 'picks.user_parlays:INSERT, DELETE', 'picks.user_parlay_legs:INSERT',
    -- the AI layer and the owner's research decisions (fbi.analyst, fbi.research.evolution)
    'analytics.ai_runs:INSERT, UPDATE', 'analytics.ai_claims:INSERT', 'analytics.ai_reports:INSERT',
    'analytics.ai_pick_flags:INSERT', 'analytics.research_hypotheses:INSERT, UPDATE',
    -- the owner's "run now" for the AI decision layer: a queued request the worker picks up (fbi.ai.cycle)
    'ai.run_requests:INSERT',
    -- the owner's verdict on an evidence-ledger entry (Admin Console, Data truth)
    'audit.evidence_ledger:UPDATE',
    -- the owner's decisions in the referee queue: merge, undo, split, reject, reopen, rename (fbi.people.referees). A person
    -- moves aliases between referees and decides pairs; the rules' own pass (the worker) is the only one that makes aliases.
    'core.referees:INSERT, UPDATE', 'core.referee_aliases:UPDATE', 'core.referee_candidates:INSERT, UPDATE, DELETE',
    'core.referee_events:INSERT, UPDATE',
    -- the owner's moderation of the news from the console (fbi.news.moderation, IA-102): a withdrawal, a putting back, an approval
    -- or a request recorded is a new version of the story and a line of the register; both tables are append-only (their trigger
    -- refuses UPDATE and DELETE)
    'news.stories:INSERT', 'news.moderation_log:INSERT'
  ]
  LOOP
    IF to_regclass(split_part(t, ':', 1)) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', split_part(t, ':', 1);
      CONTINUE;
    END IF;
    EXECUTE format('GRANT %s ON %s TO predigol_api', split_part(t, ':', 2), split_part(t, ':', 1));
    FOR seq IN
      SELECT d.objid::regclass FROM pg_depend d JOIN pg_class c ON c.oid = d.objid
      WHERE d.refobjid = split_part(t, ':', 1)::regclass AND c.relkind = 'S' AND d.deptype IN ('a', 'i')
    LOOP
      EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO predigol_api', seq);
    END LOOP;
  END LOOP;
END
$api_writes$;

-- The automatic roll-back of an agent's promotion (Plan Maestro IA, sections 25 and 32). The role does not exist until the operator
-- creates it (db/roles.sql), so until then there is nothing to grant. It gets nothing by default: only what is named here.
DO $rollback$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_rollback') THEN
    RAISE NOTICE 'grants: the role predigol_rollback does not exist (yet) - skipped (db/roles.sql creates it)';
    RETURN;
  END IF;
  IF to_regclass('intel.promotions') IS NULL THEN
    RAISE NOTICE 'grants: intel.promotions does not exist (yet) - skipped';
    RETURN;
  END IF;
  GRANT USAGE ON SCHEMA intel TO predigol_rollback;
  GRANT SELECT, INSERT ON intel.promotions TO predigol_rollback;
  EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO predigol_rollback', pg_get_serial_sequence('intel.promotions', 'id'));
END
$rollback$;

-- The Learning Analyst (Plan Maestro IA, phase 5): the same way - nothing until the operator creates the role, and then only the hypotheses table
-- (and its sequence). It has no privilege on intel.promotions and no schema but analytics; the worker reaches the role with SET ROLE and holds none
-- of its privileges until it asks.
DO $learning$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'predigol_learning') THEN
    RAISE NOTICE 'grants: the role predigol_learning does not exist (yet) - skipped (db/roles.sql creates it)';
    RETURN;
  END IF;
  IF to_regclass('analytics.research_hypotheses') IS NULL THEN
    RAISE NOTICE 'grants: analytics.research_hypotheses does not exist (yet) - skipped';
    RETURN;
  END IF;
  GRANT USAGE ON SCHEMA analytics TO predigol_learning;
  GRANT SELECT, INSERT ON analytics.research_hypotheses TO predigol_learning;
  EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO predigol_learning', pg_get_serial_sequence('analytics.research_hypotheses', 'id'));
END
$learning$;

-- The deletion of a reader's states of the day when their account is anonymised (SEG-008, migration 0193), as a function of the owner. The API
-- calls it and nobody else may. The other one, their 24 months' retention, is the messenger's (its block, at the end).
DO $lifecycle_functions$
BEGIN
  IF to_regprocedure('customer.forget_lifecycle(bigint)') IS NULL THEN
    RAISE NOTICE 'grants: customer.forget_lifecycle does not exist (yet) - skipped';
  ELSE
    REVOKE ALL ON FUNCTION customer.forget_lifecycle(bigint), customer.purge_lifecycle(date) FROM PUBLIC, predigol_api;
    GRANT EXECUTE ON FUNCTION customer.forget_lifecycle(bigint) TO predigol_api;
  END IF;
END
$lifecycle_functions$;

-- THE MANIFEST (SEG-008, H-BD-05): every relation of the application, one line each - 'schema.relation  class  worker  api' - sorted
-- by name. Applied last, on the relation and on its partitions: each role gets exactly the privileges of its column and nothing else
-- on the relation (a REVOKE of the rest, then a GRANT), plus the use of the relation's own sequences where it may INSERT.
--
--   class   futbol      football data, public or operational (fixtures, prices, statistics, providers' runs)
--           interno     PrediGol's own work: models, picks, IA and analytics
--           auditoria   records of what was done (quality, truth, incidents, notices)
--           usuario     holds an account's id or its own records outside auth and customer (picks.user_*)
--           cliente     the customer schema: a reader's data; the worker never reads it
--           credencial  the auth schema: accounts, sessions, links, the security trail; the worker never reads it
--           sistema     the migration ledger
--   worker, api  the letters of PostgreSQL's privileges, in this order: a INSERT, r SELECT, w UPDATE, d DELETE; '-' nothing.
--
-- How a line is chosen: what the code really does with the relation (who inserts, updates, deletes), never more. A view is read
-- (r): an automatically updatable view writes its table with the owner's privileges, so the worker writing through one would get past
-- the line of the table. The history of picks and predictions (picks.picks and what hangs from it, models.predictions, core.fixtures,
-- which cascades into both) is never deleted by the worker (H-BD-02); only the owner may.
-- A relation of the database that is not here keeps the defaults above and draws a WARNING; the test fails on it.
DO $manifest$
DECLARE
  manifest constant text[] := ARRAY[
-- manifest:begin
    'ai.agent_runs                         interno     arwd  r',
    'ai.agent_tasks                        interno     arwd  r',
    'ai.analyses                           interno     arwd  r',
    'ai.batch_items                        interno     arwd  r',
    'ai.batches                            interno     arwd  r',
    'ai.budget_alerts                      interno     arwd  r',
    'ai.budget_alerts_all                  interno     r     r',
    'ai.change_applications                interno     arwd  r',
    'ai.change_proposals                   interno     arwd  r',
    'ai.change_signatures                  interno     arwd  r',
    'ai.chronicle_reviews                  interno     arwd  r',
    'ai.chronicles                         interno     arwd  r',
    'ai.correlation_estimates              interno     arwd  r',
    'ai.council_reduced                    interno     arwd  r',
    'ai.cycles                             interno     arwd  r',
    'ai.daily_reviews                      interno     arwd  r',
    'ai.day_plans                          interno     arwd  r',
    'ai.domain_rules                       interno     arwd  r',
    'ai.envelope_alerts                    interno     arwd  r',
    'ai.evidence                           interno     arwd  r',
    'ai.evidence_translations              interno     arwd  r',
    'ai.feature_gates                      interno     arwd  r',
    'ai.fixture_passes                     interno     arwd  r',
    'ai.learning_notes                     interno     arwd  r',
    'ai.limit_hits                         interno     arwd  r',
    'ai.match_analyses                     interno     arwd  r',
    'ai.match_briefs                       interno     arwd  r',
    'ai.match_packets                      interno     arwd  r',
    'ai.match_runs                         interno     arwd  r',
    'ai.match_state                        interno     r     r',
    'ai.memory_events                      interno     arwd  r',
    'ai.parlay_explanations                interno     arwd  r',
    'ai.parlay_lab_combos                  interno     arwd  r',
    'ai.parlay_lab_hypotheses              interno     arwd  r',
    'ai.parlay_lab_legs                    interno     arwd  r',
    'ai.parlay_lab_reports                 interno     arwd  r',
    'ai.parlay_lab_settlements             interno     arwd  r',
    'ai.parlay_lab_waves                   interno     arwd  r',
    'ai.pick_explanations                  interno     arwd  r',
    'ai.pick_postmortems                   interno     arwd  r',
    'ai.pick_reviews                       interno     arwd  r',
    'ai.postmortem_narratives              interno     arwd  r',
    'ai.postmortems                        interno     arwd  r',
    'ai.protocol_signatures                interno     arwd  r',
    'ai.replay_assessments                 interno     arwd  r',
    'ai.replay_bank_items                  interno     arwd  r',
    'ai.replay_results                     interno     arwd  r',
    'ai.replay_runs                        interno     arwd  r',
    'ai.research_cache                     interno     arwd  r',
    'ai.research_coverage                  interno     arwd  r',
    'ai.run_requests                       interno     arwd  ar',
    'ai.shadow_assignments                 interno     arwd  r',
    'ai.shadow_reports                     interno     arwd  r',
    'ai.source_credibility                 interno     arwd  r',
    'ai.source_policy_log                  interno     arwd  r',
    'ai.source_registry                    interno     arwd  r',
    'ai.source_registry_versions           interno     arwd  r',
    'ai.source_signoffs                    interno     arwd  r',
    'ai.source_stats                       interno     arwd  r',
    'ai.sources                            interno     arwd  r',
    'ai.usage                              interno     arwd  r',
    'ai.usage_scoped                       interno     r     r',
    'ai.user_narratives                    interno     arwd  r',
    'ai.user_usage                         interno     arwd  r',
    'analytics.ai_claims                   interno     arwd  ar',
    'analytics.ai_pick_flags               interno     arwd  ar',
    'analytics.ai_reports                  interno     arwd  ar',
    'analytics.ai_runs                     interno     arwd  arw',
    'analytics.availability_discrepancies  interno     ar    r',
    'analytics.backtest_comparisons        interno     arwd  r',
    'analytics.backtest_runs               interno     arwd  r',
    'analytics.backtest_samples            interno     arwd  r',
    'analytics.backtest_sessions           interno     arwd  r',
    'analytics.bankroll_ledger             interno     arwd  r',
    'analytics.baseline_evaluations        interno     arwd  r',
    'analytics.competition_data_scores     interno     arwd  r',
    'analytics.coverage_cells              interno     arw   r',
    'analytics.coverage_changes            interno     ar    r',
    'analytics.coverage_fixture_facts      interno     arw   r',
    'analytics.evaluation_reports          interno     ar    r',
    'analytics.evaluation_segments         interno     ar    r',
    'analytics.experiment_verdicts         interno     arwd  r',
    'analytics.experiment_verdicts_latest  interno     r     r',
    'analytics.experiments                 interno     arwd  r',
    'analytics.fixture_validation          interno     arwd  r',
    'analytics.market_availability         interno     arw   r',
    'analytics.market_baseline             interno     arwd  r',
    'analytics.model_ready_fixtures        interno     r     r',
    'analytics.neutral_rule_promotion      interno     arwd  r',
    'analytics.neutral_rule_runs           interno     arwd  r',
    'analytics.promoted_forecast_spec      interno     arwd  r',
    'analytics.research_hypotheses         interno     arwd  arw',
    'analytics.research_memory             interno     arwd  r',
    'analytics.stat_documents              interno     arwd  r',
    'analytics.stat_runs                   interno     arwd  r',
    'audit.data_quality_checks             auditoria   arwd  r',
    'audit.data_quality_codes              auditoria   arwd  r',
    'audit.data_quality_issues             auditoria   arwd  r',
    'audit.data_repairs                    auditoria   arwd  r',
    'audit.dataset_versions                auditoria   arwd  r',
    'audit.db_size_history                 auditoria   r     r',
    'audit.decision_audit                  auditoria   arwd  r',
    'audit.deprecated_api_use              auditoria   arwd  arw',
    'audit.evidence_ledger                 auditoria   arwd  rw',
    'audit.incident_events                 auditoria   -     -',
    'audit.incidents                       auditoria   -     -',
    'audit.notifications                   auditoria   arwd  ar',
    'audit.open_quality_issues             auditoria   r     r',
    'audit.owner_side                      auditoria   arw   -',
    'audit.settled_detail_changes          auditoria   arwd  r',
    'audit.storage_cleanups                auditoria   arwd  r',
    'audit.truth_findings                  auditoria   arwd  r',
    'audit.truth_runs                      auditoria   arwd  r',
    'audit.truth_v2_runs                   auditoria   arwd  r',
    'auth.account_tokens                   credencial  -     arw',
    'auth.audit_events                     credencial  -     ar',
    'auth.recovery_codes                   credencial  -     arwd',
    'auth.roles                            credencial  -     r',
    'auth.sessions                         credencial  -     arwd',
    'auth.users                            credencial  -     arw',
    'core.calendar_fetches                 futbol      arwd  r',
    'core.calendar_matches                 futbol      arwd  r',
    'core.calendar_matches_latest          futbol      r     r',
    'core.coach_career_corrections         futbol      arwd  r',
    'core.coach_careers                    futbol      arwd  r',
    'core.coach_careers_audited            futbol      r     r',
    'core.coach_careers_latest             futbol      r     r',
    'core.coach_profiles                   futbol      arwd  r',
    'core.coach_profiles_latest            futbol      r     r',
    'core.coach_spells                     futbol      r     r',
    'core.coaches                          futbol      arwd  r',
    'core.competition_rules                futbol      arwd  r',
    'core.competition_seasons              futbol      arwd  r',
    'core.competition_stages               futbol      arwd  r',
    'core.competitions                     futbol      arwd  r',
    'core.context_checks                   futbol      arwd  r',
    'core.countries                        futbol      arwd  r',
    'core.countries_latest                 futbol      r     r',
    'core.detail_asks                      futbol      arwd  r',
    'core.detail_completeness              futbol      r     r',
    'core.entity_aliases                   futbol      arwd  r',
    'core.entity_aliases_live              futbol      r     r',
    'core.entity_id_loads                  futbol      arwd  r',
    'core.entity_identity_decisions        futbol      arwd  r',
    'core.entity_identity_queue            futbol      arwd  r',
    'core.entity_identity_queue_open       futbol      r     r',
    'core.entity_identity_queue_seen       futbol      arwd  r',
    'core.entity_identity_retirements      futbol      arwd  r',
    'core.entity_ids                       futbol      arwd  r',
    'core.entity_ids_live                  futbol      r     r',
    'core.fixture_detail_coverage          futbol      arwd  r',
    'core.fixture_event_kinds              futbol      arwd  r',
    'core.fixture_events                   futbol      arwd  r',
    'core.fixture_events_sided             futbol      r     r',
    'core.fixture_facts                    futbol      arwd  r',
    'core.fixture_facts_latest             futbol      r     r',
    'core.fixture_kickoff_changes          futbol      arwd  r',
    'core.fixture_lineup_arrivals          futbol      arwd  r',
    'core.fixture_lineup_players           futbol      arwd  r',
    'core.fixture_lineup_players_sided     futbol      r     r',
    'core.fixture_lineups                  futbol      arwd  r',
    'core.fixture_lineups_sided            futbol      r     r',
    'core.fixture_live_states              futbol      arwd  r',
    'core.fixture_officials                futbol      arwd  r',
    'core.fixture_period_asks              futbol      arw   r',
    'core.fixture_player_extras            futbol      arwd  r',
    'core.fixture_player_extras_latest     futbol      r     r',
    'core.fixture_player_stats             futbol      arwd  r',
    'core.fixture_player_stats_sided       futbol      r     r',
    'core.fixture_referees                 futbol      r     r',
    'core.fixture_result_revisions         futbol      arwd  r',
    'core.fixture_results                  futbol      arwd  r',
    'core.fixture_team_stats               futbol      arwd  r',
    'core.fixture_team_stats_period        futbol      arw   r',
    'core.fixture_venue_class              futbol      arwd  r',
    'core.fixture_venue_links              futbol      arwd  r',
    'core.fixture_venue_resolved           futbol      r     r',
    'core.fixtures                         futbol      arw   r',
    'core.person_sidelined                 futbol      arwd  r',
    'core.person_sidelined_latest          futbol      r     r',
    'core.person_trophies                  futbol      arwd  r',
    'core.person_trophies_latest           futbol      r     r',
    'core.player_absences                  futbol      arwd  r',
    'core.player_availability_obs          futbol      arwd  r',
    'core.player_career_stats              futbol      arw   r',
    'core.player_national_caps             futbol      arwd  r',
    'core.player_season_stats              futbol      arwd  r',
    'core.player_season_stats_latest       futbol      r     r',
    'core.player_spells                    futbol      arwd  r',
    'core.player_team_seasons              futbol      arwd  r',
    'core.player_team_seasons_latest       futbol      r     r',
    'core.player_transfers                 futbol      arwd  r',
    'core.player_transfers_latest          futbol      r     r',
    'core.players                          futbol      arwd  r',
    'core.provider_predictions             futbol      arwd  r',
    'core.provider_predictions_latest      futbol      r     r',
    'core.referee_aliases                  futbol      arwd  rw',
    'core.referee_candidates               futbol      arwd  arwd',
    'core.referee_events                   futbol      arwd  arw',
    'core.referees                         futbol      arwd  arw',
    'core.reference_checks                 futbol      arwd  r',
    'core.search_entries                   futbol      r     r',
    'core.season_current_round             futbol      arwd  r',
    'core.season_leaders                   futbol      arwd  r',
    'core.season_leaders_latest            futbol      r     r',
    'core.season_rounds                    futbol      arwd  r',
    'core.season_rounds_latest             futbol      r     r',
    'core.side_corrections                 futbol      arwd  r',
    'core.squad_members                    futbol      arwd  r',
    'core.standings                        futbol      arwd  r',
    'core.team_aliases                     futbol      arwd  r',
    'core.team_calendar                    futbol      r     r',
    'core.team_kind                        futbol      arwd  r',
    'core.team_season_memberships          futbol      arwd  r',
    'core.team_season_stats                futbol      arwd  r',
    'core.team_season_stats_latest         futbol      r     r',
    'core.teams                            futbol      arwd  r',
    'core.ties                             futbol      arwd  r',
    'core.venue_geo                        futbol      arwd  r',
    'core.venue_geo_live                   futbol      r     r',
    'core.venue_geo_loads                  futbol      arwd  r',
    'core.venue_review_decisions           futbol      arwd  r',
    'core.venue_review_open                futbol      r     r',
    'core.venue_review_queue               futbol      arwd  r',
    'core.venues                           futbol      arwd  r',
    'customer.activity_daily               cliente     -     r',
    'customer.announcement_log             cliente     -     ar',
    'customer.announcements                cliente     -     arw',
    'customer.bot_days                     cliente     -     arw',
    'customer.calendar_feeds               cliente     -     arwd',
    'customer.challenge_plays              cliente     -     arwd',
    'customer.consents                     cliente     -     ar',
    'customer.coupon_redemptions           cliente     -     ar',
    'customer.coupons                      cliente     -     arw',
    'customer.daily_challenges             cliente     -     ar',
    'customer.favorites                    cliente     -     ard',
    'customer.feedback                     cliente     -     arwd',
    'customer.guide_progress               cliente     -     arwd',
    'customer.lifecycle_snapshots          cliente     -     r',
    'customer.live_membership_periods      cliente     -     r',
    'customer.match_alerts                 cliente     -     arwd',
    'customer.match_votes                  cliente     -     arwd',
    'customer.membership_events            cliente     -     ar',
    'customer.membership_periods           cliente     -     ar',
    'customer.messages_outbox              cliente     -     arw',
    'customer.payment_requests             cliente     -     arw',
    'customer.payments                     cliente     -     ar',
    'customer.pool_calls                   cliente     -     ar',
    'customer.pool_members                 cliente     -     arwd',
    'customer.pools                        cliente     -     arwd',
    'customer.preferences                  cliente     -     arwd',
    'customer.product_events               cliente     -     ar',
    'customer.push_notices                 cliente     -     arwd',
    'customer.push_subscriptions           cliente     -     arwd',
    'customer.score_guesses                cliente     -     arwd',
    'customer.support_tickets              cliente     -     arw',
    'customer.telegram_bot                 cliente     -     r',
    'customer.telegram_group               cliente     -     arwd',
    'customer.telegram_group_members       cliente     -     arwd',
    'customer.telegram_group_posts         cliente     -     r',
    'customer.telegram_group_put_out       cliente     -     arwd',
    'customer.telegram_links               cliente     -     arwd',
    'customer.ticket_messages              cliente     -     ar',
    'customer.wellbeing                    cliente     -     arwd',
    'features.elo_ratings                  futbol      arwd  r',
    'features.feature_registry             futbol      arwd  r',
    'features.feature_sets                 futbol      arwd  r',
    'features.feature_values               futbol      arwd  r',
    'features.fixture_features             futbol      arwd  r',
    'intel.agent_attributions              interno     arwd  r',
    'intel.audit_checks                    interno     arwd  r',
    'intel.calibrator_evaluations          interno     arwd  r',
    'intel.calibrators                     interno     arwd  r',
    'intel.capabilities                    interno     arwd  r',
    'intel.capability_transitions          interno     arwd  r',
    'intel.club_sheets                     interno     arwd  r',
    'intel.context_factors                 interno     arwd  r',
    'intel.context_factors_latest          interno     r     r',
    'intel.count_calibrator_signatures     interno     arwd  r',
    'intel.count_calibrators               interno     arwd  r',
    'intel.daily_reports                   interno     arwd  r',
    'intel.day_selections                  interno     arwd  r',
    'intel.decision_outcomes               interno     arwd  r',
    'intel.decision_real_close             interno     arwd  r',
    'intel.decision_v2_moments             interno     arwd  r',
    'intel.decisions                       interno     arwd  r',
    'intel.decisions_v2                    interno     arwd  r',
    'intel.entity_memory                   interno     arwd  r',
    'intel.entity_memory_latest            interno     r     r',
    'intel.eval_facts                      interno     arwd  r',
    'intel.eval_runs                       interno     arwd  r',
    'intel.eval_source_lists               interno     arwd  r',
    'intel.eval_sources                    interno     arwd  r',
    'intel.eval_verdicts                   interno     arwd  r',
    'intel.family_memory                   interno     arwd  r',
    'intel.family_memory_latest            interno     r     r',
    'intel.family_postmortems              interno     arwd  r',
    'intel.given_parlay_legs               interno     ar    r',
    'intel.given_parlay_results            interno     ar    r',
    'intel.given_parlays                   interno     ar    r',
    'intel.idea_pick_events                interno     ar    r',
    'intel.idea_pick_now                   interno     arw   r',
    'intel.idea_pick_results               interno     ar    r',
    'intel.idea_picks                      interno     ar    r',
    'intel.idea_reason_grades              interno     ar    r',
    'intel.ladder_shadow                   interno     arwd  r',
    'intel.ladder_shadow_matches           interno     arwd  r',
    'intel.learning_reports                interno     ar    r',
    'intel.lineup_dependencies             interno     arwd  r',
    'intel.lineup_estimates                interno     arwd  r',
    'intel.market_registry                 interno     arwd  r',
    'intel.match_account_looks             interno     arw   r',
    'intel.match_accounts                  interno     ar    r',
    'intel.match_knowledge                 interno     arwd  r',
    'intel.match_knowledge_latest          interno     r     r',
    'intel.match_postmortems               interno     arwd  r',
    'intel.match_seals                     interno     arw   r',
    'intel.outcome_calibrator_signatures   interno     arwd  r',
    'intel.outcome_calibrators             interno     arwd  r',
    'intel.parlay_pool                     interno     arwd  r',
    'intel.parlay_v6_legs                  interno     arwd  r',
    'intel.parlays_v6                      interno     arwd  r',
    'intel.pick_looks                      interno     arwd  r',
    'intel.pick_readings                   interno     ar    r',
    'intel.player_forecasts                interno     arwd  r',
    'intel.postmortems                     interno     arwd  r',
    'intel.private_alerts                  interno     arwd  r',
    'intel.promotions                      interno     arwd  r',
    'intel.runs                            interno     arwd  r',
    'intel.scenario_readings               interno     arwd  r',
    'intel.selection_evaluations           interno     arwd  r',
    'intel.selection_lifecycle             interno     arwd  r',
    'intel.selection_postmortems           interno     r     r',
    'intel.selection_settlements           interno     arwd  r',
    'intel.starter_forecasts               interno     arwd  r',
    'market.book_asks                      futbol      arwd  r',
    'market.book_current                   futbol      arwd  r',
    'market.bookmakers                     futbol      arwd  r',
    'market.catalogue_runs                 futbol      arwd  r',
    'market.exchange_book                  futbol      arw   r',
    'market.exchange_matches               futbol      arw   r',
    'market.exchange_prices                futbol      ar    r',
    'market.exchange_reads                 futbol      ar    r',
    'market.final_prematch_checks          futbol      arwd  r',
    'market.final_prematch_odds            futbol      arwd  r',
    'market.fixture_outcomes               futbol      r     r',
    'market.historical_odds                futbol      arwd  r',
    'market.league_daily_stats             futbol      arw   r',
    'market.live_fixture_current           futbol      arwd  r',
    'market.live_odds_current              futbol      arwd  r',
    'market.market_consensus               futbol      arwd  r',
    'market.market_definitions             futbol      arwd  r',
    'market.market_families                futbol      arwd  r',
    'market.markets                        futbol      arwd  r',
    'market.near_close_consensus           futbol      arwd  r',
    'market.near_close_lineage             futbol      r     r',
    'market.near_close_snapshots           futbol      arwd  r',
    'market.odds_asks                      futbol      arwd  r',
    'market.odds_extractions               futbol      arwd  r',
    'market.odds_mapping_seen              futbol      arwd  r',
    'market.odds_quotes                    futbol      arwd  r',
    'market.odds_snapshots                 futbol      arwd  r',
    'market.prediction_quotes              futbol      arwd  r',
    'market.prediction_reads               futbol      arwd  r',
    'market.provider_catalogue_changes     futbol      arwd  r',
    'market.provider_markets               futbol      arwd  r',
    'market.settlement_rules               futbol      arwd  r',
    'market.v_latest_odds                  futbol      r     r',
    'models.calibrators                    futbol      arwd  r',
    'models.match_forecasts                futbol      arwd  r',
    'models.model_registry                 futbol      arwd  r',
    'models.model_versions                 futbol      arwd  r',
    'models.predictions                    futbol      arw   r',
    'news.feed_reads                       interno     arwd  r',
    'news.feeds                            interno     arwd  r',
    'news.item_entities                    interno     arwd  r',
    'news.item_story                       interno     arwd  r',
    'news.items                            interno     arwd  r',
    'news.moderation_log                   usuario     arwd  ar',
    'news.stories                          interno     arwd  ar',
    'news.story_texts                      interno     arwd  r',
    'picks.daily_set_items                 interno     arw   r',
    'picks.daily_sets                      interno     arw   r',
    'picks.daily_shown                     interno     r     r',
    'picks.parlay_legs                     interno     arw   r',
    'picks.parlays                         interno     arw   r',
    'picks.pick_candidates                 interno     arw   r',
    'picks.pick_events                     interno     arw   r',
    'picks.pick_line_value                 interno     arw   r',
    'picks.pick_results                    interno     arw   r',
    'picks.picks                           interno     arw   r',
    'picks.resettlements                   interno     arw   r',
    'picks.settlement_latency              interno     arw   r',
    'picks.user_parlay_legs                usuario     arwd  ar',
    'picks.user_parlays                    usuario     arwd  ard',
    'picks.user_picks                      usuario     arwd  arwd',
    'picks.v_pick_record                   interno     r     r',
    'public.alembic_version                sistema     r     r',
    'raw.backfill_tasks                    futbol      arwd  r',
    'raw.ingestion_payloads                futbol      arwd  r',
    'raw.ingestion_runs                    futbol      arwd  r',
    'raw.league_coverage                   futbol      arwd  r',
    'raw.migration_plans                   futbol      arwd  r',
    'raw.provider_endpoint_usage           futbol      arw   r',
    'raw.provider_minute_daily             futbol      arw   r',
    'raw.provider_minute_usage             futbol      arwd  r',
    'raw.provider_quota                    futbol      arwd  r',
    'raw.provider_reported_quota           futbol      arwd  r',
    'raw.worker_heartbeats                 futbol      arwd  r'
-- manifest:end
  ];
  letters constant text[] := ARRAY['a', 'r', 'w', 'd'];
  names constant text[] := ARRAY['INSERT', 'SELECT', 'UPDATE', 'DELETE'];
  roles constant text[] := ARRAY['predigol_worker', 'predigol_api'];
  -- The diagnostic account (SEG-025), on a server that has it. It reads a relation because of its class: a new one of a reader's or of the accounts is closed to it
  -- the day it is written in the manifest, and one that is not there gives it nothing. Of the audit class, only what names nobody.
  diag constant oid := to_regrole('predigol_readonly');
  diag_classes constant text[] := ARRAY['futbol', 'interno', 'sistema'];
  diag_audit constant text[] := ARRAY['audit.data_quality_checks', 'audit.data_quality_codes', 'audit.data_quality_issues', 'audit.data_repairs',
    'audit.dataset_versions', 'audit.db_size_history', 'audit.decision_audit', 'audit.deprecated_api_use', 'audit.evidence_ledger',
    'audit.open_quality_issues', 'audit.settled_detail_changes', 'audit.storage_cleanups', 'audit.truth_findings', 'audit.truth_runs', 'audit.truth_v2_runs'];
  diag_reads boolean;
  entry text;
  f text[];
  rel regclass;
  target regclass;
  seq regclass;
  i int;
  k int;
  granted text[];
  refused text[];
  listed text[] := '{}';
BEGIN
  FOREACH entry IN ARRAY manifest LOOP
    f := regexp_split_to_array(btrim(entry), '\s+');
    IF array_length(f, 1) <> 4 OR f[2] NOT IN ('futbol', 'interno', 'auditoria', 'usuario', 'cliente', 'credencial', 'sistema')
       OR f[3] !~ '^(-|a?r?w?d?)$' OR f[4] !~ '^(-|a?r?w?d?)$' THEN
      RAISE EXCEPTION 'grants: malformed manifest line «%»', entry;
    END IF;
    listed := listed || f[1];
    rel := to_regclass(f[1]);
    IF rel IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', f[1];
      CONTINUE;
    END IF;
    FOR i IN 1..2 LOOP
      granted := '{}';
      refused := ARRAY['TRUNCATE', 'REFERENCES', 'TRIGGER'];
      FOR k IN 1..4 LOOP
        IF strpos(f[2 + i], letters[k]) > 0 THEN
          granted := granted || names[k];
        ELSE
          refused := refused || names[k];
        END IF;
      END LOOP;
      FOR target IN
        WITH RECURSIVE tree(oid) AS (
          SELECT rel::oid UNION ALL SELECT h.inhrelid FROM pg_inherits h JOIN tree ON h.inhparent = tree.oid
        )
        SELECT tree.oid::regclass FROM tree
      LOOP
        EXECUTE format('REVOKE %s ON %s FROM %I', array_to_string(refused, ', '), target, roles[i]);
        IF cardinality(granted) > 0 THEN
          EXECUTE format('GRANT %s ON %s TO %I', array_to_string(granted, ', '), target, roles[i]);
        END IF;
      END LOOP;
      FOR seq IN
        SELECT d.objid::regclass FROM pg_depend d JOIN pg_class c ON c.oid = d.objid
        WHERE d.refobjid = rel AND c.relkind = 'S' AND d.deptype IN ('a', 'i')
      LOOP
        IF strpos(f[2 + i], 'a') > 0 THEN
          EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %s TO %I', seq, roles[i]);
        ELSIF roles[i] = 'predigol_api' THEN   -- it inserts nothing there: no numbers either (SEG-023)
          EXECUTE format('REVOKE ALL ON SEQUENCE %s FROM predigol_api', seq);
        END IF;
      END LOOP;
    END LOOP;
    IF diag IS NOT NULL THEN
      diag_reads := f[2] = ANY (diag_classes) OR f[1] = ANY (diag_audit);
      FOR target IN
        WITH RECURSIVE tree(oid) AS (
          SELECT rel::oid UNION ALL SELECT h.inhrelid FROM pg_inherits h JOIN tree ON h.inhparent = tree.oid
        )
        SELECT tree.oid::regclass FROM tree
      LOOP
        EXECUTE format('REVOKE ALL ON %s FROM predigol_readonly', target);
        IF diag_reads THEN
          EXECUTE format('GRANT SELECT ON %s TO predigol_readonly', target);
        END IF;
      END LOOP;
      IF diag_reads THEN
        EXECUTE format('GRANT USAGE ON SCHEMA %I TO predigol_readonly', split_part(f[1], '.', 1));
      END IF;
    END IF;
  END LOOP;
  FOR target IN
    SELECT c.oid::regclass FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname NOT LIKE 'pg\_%' AND n.nspname <> 'information_schema' AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
      AND NOT c.relispartition AND n.nspname || '.' || c.relname <> ALL (listed)
      AND NOT EXISTS (SELECT 1 FROM pg_depend e WHERE e.classid = 'pg_class'::regclass AND e.objid = c.oid AND e.deptype = 'e')
  LOOP
    RAISE WARNING 'grants: % is not in the manifest - it keeps the default privileges of its schema (add its line)', target;
  END LOOP;
END
$manifest$;

-- After the manifest, which takes every UPDATE on the table away: the API masks the address of an anonymised account in the security
-- trail (fbi.auth.anonymize) and changes nothing else of it - the column alone, and the table's trigger (migration 0193) accepts only
-- 'deleted-<id>@deleted.invalid' for an address that is still that account's (SEG-008, H-BD-03).
DO $audit_trail$
BEGIN
  IF to_regclass('auth.audit_events') IS NULL THEN
    RAISE NOTICE 'grants: auth.audit_events does not exist (yet) - skipped';
  ELSE
    GRANT UPDATE (email) ON auth.audit_events TO predigol_api;
  END IF;
END
$audit_trail$;

-- After the manifest as well: what a reader wants told of a team they follow (customer.favorites.notify, migration 0136; notices, 0216) is the one thing of a
-- favourite that a reader edits. The API had never been given that column, so the bell answered 500 to every reader from 15 Nov 2026 until SEG-019: the tests
-- signed in as the owner.
DO $favorites_bell$
DECLARE
  one text;
BEGIN
  FOREACH one IN ARRAY ARRAY['notify', 'notices'] LOOP
    IF EXISTS (SELECT 1 FROM pg_attribute WHERE attrelid = to_regclass('customer.favorites') AND attname = one AND NOT attisdropped) THEN
      EXECUTE format('GRANT UPDATE (%I) ON customer.favorites TO predigol_api', one);
    ELSE
      RAISE NOTICE 'grants: customer.favorites.% does not exist (yet) - skipped', one;
    END IF;
  END LOOP;
END
$favorites_bell$;

-- The messenger (SEG-020, H-BD-04): its own user of the database. Until it existed the messenger signed in as the API, and whoever took it had what the API has: the
-- password hashes, the second factors, the sessions and the console's writes. It gets nothing by default, here or from a later migration: only what its loop does
-- (fbi.messaging.runner), one line per table, and by column where the table holds more than it needs. Whatever it had and is no longer written here goes first.
-- tests/integration/as_the_messenger.py runs its jobs with this role: a job that needs one more thing fails in CI until its line says so.
DO $messenger$
DECLARE
  may constant text[] := ARRAY[
-- messenger:begin
    -- whom to write to, in which language and at what hour. Never the password, the second factor, the names, the mobile or the sign-ins
    'auth.users: SELECT (id, email, display_name, role, status, language, timezone, created_at, origin)',
    -- the one-use links: made as their e-mail leaves (fbi.auth.tokens.arm); the rows past their 30 days, deleted. It cannot ask for a new link.
    -- address (UX-544): where the two e-mails of a change of address go, read and never written; the row goes whole when nobody needs it any more
    'auth.account_tokens: SELECT (id, user_id, purpose, nonce, created_at, sent_at, expires_at, used_at, revoked_at, address), UPDATE (token_hash, sent_at, expires_at), DELETE',
    -- the queue of messages and that of the notices on devices: written, sent, closed; the notices past their 90 days, deleted
    'customer.messages_outbox: SELECT, INSERT, UPDATE',
    'customer.push_notices: SELECT, INSERT, UPDATE, DELETE',
    'customer.push_subscriptions: SELECT, UPDATE, DELETE',
    -- what a reader chose, follows and accepted
    'customer.preferences: SELECT',
    'customer.consents: SELECT',
    'customer.favorites: SELECT',
    'customer.match_alerts: SELECT',
    'customer.wellbeing: SELECT (user_id, football_only, paused_until)',
    -- the readers' chat with the bot (UX-537): whose each member of the group is, and the owner's; and the bot it registers. No notice goes there any more
    -- (UX-594). Never the code of a link
    'customer.telegram_links: SELECT (user_id, chat_id, linked_at, blocked_at)',
    'customer.telegram_bot: SELECT, INSERT, UPDATE',
    -- the group (UX-538): prepared, written in once a day of each kind, and whoever's membership ended taken out of it. The day's challenge: only that there is one
    'customer.telegram_group: SELECT, UPDATE',
    'customer.telegram_group_members: SELECT, INSERT, UPDATE, DELETE',
    'customer.telegram_group_posts: SELECT, INSERT, UPDATE, DELETE',
    'customer.telegram_group_put_out: SELECT (user_id)',
    -- how many questions the bot answered in the week and about what (UX-605): for «Tu semana». Figures, never whose they were
    'customer.bot_days: SELECT',
    'customer.daily_challenges: SELECT (day)',
    -- «La polla» (UX-563): of which matches a reader has said no score, where they stood when a round ended (UX-594) and where they ended. Never a score, nor
    -- whose group it is nor its link
    'customer.pools: SELECT (id, name, official, competition_season_id, tournament, round, predigol, since, closed_at, ended_at, last_round, last_round_at)',
    'customer.pool_members: SELECT (pool_id, user_id, out_at, place, last_place)',
    'customer.score_guesses: SELECT (user_id, fixture_id)',
    -- the end of a membership: read, and the notice of it recorded
    'customer.live_membership_periods: SELECT',
    'customer.membership_events: SELECT, INSERT',
    -- the owner's notices: how many tickets wait and since when, never what they say
    'customer.support_tickets: SELECT',
    'customer.ticket_messages: SELECT (id, ticket_id, author, at, channel)',
    -- how many payments wait for him, for his morning's message (UX-536): never whose, how much nor with which receipt
    'customer.payment_requests: SELECT (id, status, created_at)',
    -- what came in a week, for his Monday (UX-603): how much and when, never whose nor with which receipt
    'customer.payments: SELECT (amount, currency, recorded_at)',
    'audit.notifications: SELECT, INSERT',
    -- how the readers are now, written over for what he asks his bot (UX-603): counts. Of the other parts, nothing
    'audit.owner_side: SELECT (part), INSERT, UPDATE',
    -- the product analytics' daily aggregate, each reader's state of the day, and what is deleted past its retention (FBI_EVENTS_PURGE)
    'customer.product_events: SELECT, INSERT, DELETE',
    'customer.activity_daily: SELECT, INSERT, DELETE',
    'customer.lifecycle_snapshots: SELECT, INSERT',
    'customer.feedback: SELECT (id, user_id, kind, score, created_at, updated_at), DELETE',
    -- the match a notice names, and what the reader saved for it
    'core.fixtures: SELECT',
    'core.fixture_lineups: SELECT',
    'core.teams: SELECT',
    'core.competition_seasons: SELECT',
    -- (which competitions PrediGol follows, for the group's list of the day, UX-538)
    'core.competitions: SELECT (id, provider_league_id, is_tracked)',
    -- (which selection it was and the score, UX-517: never its price, its bookmaker or what it paid; the penalties a match was decided on, UX-594)
    'core.fixture_results: SELECT (fixture_id, reg_goals_home, reg_goals_away, et_goals_home, pen_home, pen_away)',
    -- (what happens in a match in play, UX-594: its score, who scored, who was sent off; and a match that changed its hour)
    'core.fixture_live_states: SELECT (fixture_id, observed_at, status_short, elapsed, extra, goals_home, goals_away)',
    'core.fixture_events: SELECT (fixture_id, seq, minute, extra_minute, team_side, player_name, event_type, detail, comments, fetched_at)',
    'core.fixture_kickoff_changes: SELECT (fixture_id, observed_at, before_kickoff, after_kickoff)',
    -- (that the chronicle of a match is there, UX-594: never what it says)
    'ai.user_narratives: SELECT (fixture_id, version, status)',
    'picks.user_picks: SELECT (id, user_id, fixture_id, market_key, selection, line, status, settled_at)',
    'picks.user_parlays: SELECT (id, user_id, name, status, settled_at)',
    'picks.user_parlay_legs: SELECT (user_parlay_id, leg_no, status, fixture_id)',
    -- how many picks a day has and of which matches, for «Hoy hay picks» (UX-521): never which selection it is nor its price
    'picks.daily_shown: SELECT',
    -- its cycles in the job ledger, and the synthetic journey's, which it watches
    'raw.ingestion_runs: SELECT, INSERT, UPDATE'
-- messenger:end
  ];
  calls constant text[] := ARRAY['customer.purge_lifecycle(date)', 'auth.close_unconfirmed(bigint, timestamptz, text)'];
  who oid := to_regrole('predigol_messenger');
  had record;
  entry text;
  rel regclass;
  seq regclass;
BEGIN
  IF who IS NULL THEN
    RAISE NOTICE 'grants: the role predigol_messenger does not exist (yet) - skipped (bin/db-roles.sh creates it)';
    RETURN;
  END IF;
  FOR had IN
    SELECT format('%s%s', CASE c.relkind WHEN 'S' THEN 'SEQUENCE ' ELSE '' END, c.oid::regclass) AS what
      FROM pg_class c
     WHERE EXISTS (SELECT 1 FROM aclexplode(c.relacl) a WHERE a.grantee = who)
        OR EXISTS (SELECT 1 FROM pg_attribute t, aclexplode(t.attacl) a WHERE t.attrelid = c.oid AND a.grantee = who)
    UNION ALL
    SELECT format('SCHEMA %I', n.nspname) FROM pg_namespace n WHERE EXISTS (SELECT 1 FROM aclexplode(n.nspacl) a WHERE a.grantee = who)
    UNION ALL
    SELECT format('FUNCTION %s', p.oid::regprocedure) FROM pg_proc p WHERE EXISTS (SELECT 1 FROM aclexplode(p.proacl) a WHERE a.grantee = who)
  LOOP
    EXECUTE format('REVOKE ALL ON %s FROM predigol_messenger', had.what);
  END LOOP;
  FOREACH entry IN ARRAY may LOOP
    rel := to_regclass(split_part(entry, ':', 1));
    IF rel IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', split_part(entry, ':', 1);
      CONTINUE;
    END IF;
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO predigol_messenger', split_part(entry, '.', 1));
    EXECUTE format('GRANT %s ON %s TO predigol_messenger', split_part(entry, ':', 2), rel);
    IF split_part(entry, ':', 2) ~ '\mINSERT\M' THEN
      FOR seq IN
        SELECT d.objid::regclass FROM pg_depend d JOIN pg_class c ON c.oid = d.objid
        WHERE d.refobjid = rel AND c.relkind = 'S' AND d.deptype IN ('a', 'i')
      LOOP
        EXECUTE format('GRANT USAGE ON SEQUENCE %s TO predigol_messenger', seq);
      END LOOP;
    END IF;
  END LOOP;
  FOREACH entry IN ARRAY calls LOOP
    IF to_regprocedure(entry) IS NULL THEN
      RAISE NOTICE 'grants: % does not exist (yet) - skipped', entry;
    ELSE
      EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC', to_regprocedure(entry));
      EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO predigol_messenger', to_regprocedure(entry));
    END IF;
  END LOOP;
END
$messenger$;
