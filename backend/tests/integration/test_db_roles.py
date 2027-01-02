"""Least privilege in the database (deploy/vps/db/grants.sql): the worker and the API get exactly what they use, and
the worker, which may not create a partition, carries on when one is missing. Plus the owner's retention job.

The roles are created here as on the server (db/initdb) and dropped afterwards; the owner is the migrations' role.
"""

from __future__ import annotations

import json
import os
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import psycopg
import pytest

from fbi.odds.partitions import ensure_partitions
from tests import db_manifest

GRANTS = Path(__file__).resolve().parents[2] / "deploy" / "vps" / "db" / "grants.sql"
ROLES = ("predigol_worker", "predigol_api", "predigol_messenger", "predigol_readonly")


@pytest.fixture(scope="module")
def granted(migrated_database: str) -> Iterator[str]:
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        owner = conn.execute("SELECT current_user").fetchone()
        assert owner is not None
        if owner[0] != "fbi":
            pytest.skip("grants.sql names the owner 'fbi'; this cluster's migrations ran as another role")
        for role in ROLES:
            conn.execute(f"DO $$ BEGIN CREATE ROLE {role} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        conn.execute(GRANTS.read_text())
        conn.execute(GRANTS.read_text())  # idempotent
    yield migrated_database
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        for role in ROLES:
            conn.execute(f"DROP OWNED BY {role}")
            if not os.environ.get("PYTEST_XDIST_WORKER"):  # there the other files' requests run as these roles (SEG-021)
                conn.execute(f"DROP ROLE IF EXISTS {role}")


def can(conn: psycopg.Connection, role: str, table: str, privilege: str) -> bool:
    row = conn.execute("SELECT has_table_privilege(%s, %s, %s)", (role, table, privilege)).fetchone()
    return bool(row and row[0])


@pytest.mark.parametrize(("role", "table", "privilege", "expected"), [
    ("predigol_worker", "core.fixtures", "INSERT", True),
    ("predigol_worker", "market.odds_snapshots", "INSERT", True),
    ("predigol_worker", "picks.user_picks", "UPDATE", True),          # it settles them
    ("predigol_worker", "raw.ingestion_payloads", "DELETE", True),
    ("predigol_worker", "public.alembic_version", "SELECT", True),
    ("predigol_worker", "public.alembic_version", "UPDATE", False),
    # the use of the provider and the size of the database (PM-01-02, 0168): the worker adds counts and never deletes one; only the
    # owner (the storage report) writes the size; the API reads the three
    ("predigol_worker", "raw.provider_endpoint_usage", "INSERT", True),
    ("predigol_worker", "raw.provider_endpoint_usage", "UPDATE", True),
    ("predigol_worker", "raw.provider_endpoint_usage", "DELETE", False),
    ("predigol_worker", "raw.provider_minute_daily", "INSERT", True),
    ("predigol_worker", "raw.provider_minute_daily", "UPDATE", True),
    ("predigol_worker", "raw.provider_minute_daily", "DELETE", False),
    ("predigol_api", "raw.provider_endpoint_usage", "SELECT", True),
    ("predigol_api", "raw.provider_endpoint_usage", "INSERT", False),
    ("predigol_api", "raw.provider_minute_daily", "SELECT", True),
    ("predigol_api", "audit.db_size_history", "SELECT", True),
    ("predigol_api", "audit.db_size_history", "INSERT", False),
    ("predigol_worker", "audit.db_size_history", "SELECT", True),
    ("predigol_worker", "audit.db_size_history", "INSERT", False),
    ("predigol_worker", "audit.db_size_history", "DELETE", False),
    # the availability matrix (PM-02-02, 0169): the nightly batch writes its cells and never deletes one; the history of the levels and
    # the shadow's discrepancies are append-only; the API reads the four
    ("predigol_worker", "analytics.coverage_cells", "INSERT", True),
    ("predigol_worker", "analytics.coverage_cells", "UPDATE", True),
    ("predigol_worker", "analytics.coverage_cells", "DELETE", False),
    ("predigol_worker", "analytics.market_availability", "UPDATE", True),
    ("predigol_worker", "analytics.market_availability", "DELETE", False),
    ("predigol_worker", "analytics.coverage_fixture_facts", "UPDATE", True),
    ("predigol_worker", "analytics.coverage_fixture_facts", "DELETE", False),
    ("predigol_api", "analytics.coverage_fixture_facts", "SELECT", True),
    ("predigol_api", "analytics.coverage_fixture_facts", "UPDATE", False),
    ("predigol_worker", "analytics.coverage_changes", "INSERT", True),
    ("predigol_worker", "analytics.coverage_changes", "UPDATE", False),
    ("predigol_worker", "analytics.coverage_changes", "DELETE", False),
    ("predigol_worker", "analytics.availability_discrepancies", "INSERT", True),
    ("predigol_worker", "analytics.availability_discrepancies", "UPDATE", False),
    ("predigol_api", "analytics.coverage_cells", "SELECT", True),
    ("predigol_api", "analytics.coverage_cells", "INSERT", False),
    ("predigol_api", "analytics.market_availability", "SELECT", True),
    ("predigol_api", "analytics.coverage_changes", "SELECT", True),
    ("predigol_api", "analytics.coverage_changes", "INSERT", False),
    ("predigol_api", "analytics.availability_discrepancies", "SELECT", True),
    ("predigol_api", "analytics.availability_discrepancies", "UPDATE", False),
    # the market's margin and dispersion by competition and day (PM-05-07, 0170): the nightly batch writes and rewrites a day, never
    # deletes one; the API reads it
    ("predigol_worker", "market.league_daily_stats", "INSERT", True),
    ("predigol_worker", "market.league_daily_stats", "UPDATE", True),
    ("predigol_worker", "market.league_daily_stats", "DELETE", False),
    ("predigol_api", "market.league_daily_stats", "SELECT", True),
    ("predigol_api", "market.league_daily_stats", "INSERT", False),
    # the private evaluation by competition and coverage level, and the weekly board (PM-12-06, PM-12-01, 0172): the weekly batch
    # appends, never edits or deletes; the API reads them
    ("predigol_worker", "analytics.evaluation_reports", "INSERT", True),
    ("predigol_worker", "analytics.evaluation_reports", "UPDATE", False),
    ("predigol_worker", "analytics.evaluation_segments", "INSERT", True),
    ("predigol_worker", "analytics.evaluation_segments", "DELETE", False),
    ("predigol_api", "analytics.evaluation_segments", "SELECT", True),
    ("predigol_api", "analytics.evaluation_reports", "INSERT", False),
    # the team statistics by half and the register of what was asked for them (PM-05-01, PM-05-02, 0175): the worker adds and rewrites a
    # match's rows, never deletes one; the API reads them
    ("predigol_worker", "core.fixture_team_stats_period", "INSERT", True),
    ("predigol_worker", "core.fixture_team_stats_period", "UPDATE", True),
    ("predigol_worker", "core.fixture_team_stats_period", "DELETE", False),
    ("predigol_worker", "core.fixture_period_asks", "INSERT", True),
    ("predigol_worker", "core.fixture_period_asks", "UPDATE", True),
    ("predigol_worker", "core.fixture_period_asks", "DELETE", False),
    ("predigol_api", "core.fixture_team_stats_period", "SELECT", True),
    ("predigol_api", "core.fixture_period_asks", "SELECT", True),
    ("predigol_api", "core.fixture_team_stats_period", "INSERT", False),
    ("predigol_api", "core.fixture_period_asks", "UPDATE", False),
    # the current-price book (BE-010): the worker builds it and purges it, the API reads it
    ("predigol_worker", "market.book_current", "INSERT", True),
    ("predigol_worker", "market.book_current", "UPDATE", True),
    ("predigol_worker", "market.book_current", "DELETE", True),
    ("predigol_api", "market.book_current", "SELECT", True),
    ("predigol_api", "market.book_current", "INSERT", False),
    # the book refreshes' asks and the provider's reported quota (BE-011): the worker writes them, the API reads them
    ("predigol_worker", "market.book_asks", "INSERT", True),
    ("predigol_worker", "market.book_asks", "DELETE", True),
    ("predigol_api", "market.book_asks", "SELECT", True),
    ("predigol_api", "market.book_asks", "INSERT", False),
    ("predigol_worker", "raw.provider_reported_quota", "INSERT", True),
    ("predigol_worker", "raw.provider_reported_quota", "UPDATE", True),
    ("predigol_api", "raw.provider_reported_quota", "SELECT", True),
    ("predigol_api", "raw.provider_reported_quota", "UPDATE", False),
    ("predigol_api", "core.fixtures", "SELECT", True),
    ("predigol_api", "core.fixtures", "INSERT", False),
    ("predigol_api", "market.odds_snapshots", "UPDATE", False),
    ("predigol_api", "models.predictions", "DELETE", False),
    ("predigol_api", "picks.picks", "INSERT", False),
    ("predigol_api", "auth.users", "UPDATE", True),
    ("predigol_api", "auth.audit_events", "INSERT", True),
    ("predigol_api", "auth.recovery_codes", "DELETE", True),
    # the readers' narrative (plan UX, A11): written by the worker (append-only by trigger), read by the API
    ("predigol_worker", "ai.user_narratives", "INSERT", True),
    ("predigol_worker", "ai.evidence_translations", "INSERT", True),
    ("predigol_worker", "ai.user_usage", "INSERT", True),
    ("predigol_api", "ai.user_narratives", "SELECT", True),
    ("predigol_api", "ai.user_narratives", "INSERT", False),
    ("predigol_api", "ai.evidence_translations", "SELECT", True),
    ("predigol_api", "ai.evidence_translations", "INSERT", False),
    ("predigol_api", "ai.user_usage", "SELECT", True),
    ("predigol_api", "ai.user_usage", "INSERT", False),
    ("predigol_api", "picks.user_picks", "INSERT", True),
    ("predigol_api", "picks.user_parlay_legs", "INSERT", True),
    ("predigol_api", "picks.user_parlay_legs", "DELETE", False),  # they go with their parlay
    ("predigol_api", "picks.user_parlays", "UPDATE", False),
    ("predigol_api", "analytics.ai_runs", "UPDATE", True),
    ("predigol_api", "analytics.ai_claims", "INSERT", True),
    ("predigol_api", "analytics.ai_claims", "UPDATE", False),
    ("predigol_api", "analytics.research_memory", "INSERT", False),
    ("predigol_api", "analytics.research_hypotheses", "INSERT", True),
    ("predigol_api", "audit.evidence_ledger", "UPDATE", True),
    ("predigol_api", "audit.evidence_ledger", "INSERT", False),
    ("predigol_api", "public.alembic_version", "UPDATE", False),
    ("predigol_api", "ai.run_requests", "INSERT", True),
    ("predigol_api", "ai.pick_reviews", "SELECT", True),
    ("predigol_api", "ai.pick_reviews", "INSERT", False),
    ("predigol_api", "ai.usage", "INSERT", False),
    ("predigol_api", "ai.match_analyses", "UPDATE", False),
    # the referee queue (plan F3): a person decides pairs and moves aliases; only the worker's pass makes aliases and officials
    ("predigol_api", "core.referees", "UPDATE", True),
    ("predigol_api", "core.referees", "INSERT", True),            # a split makes a referee
    ("predigol_api", "core.referees", "DELETE", False),
    ("predigol_api", "core.referee_aliases", "UPDATE", True),
    ("predigol_api", "core.referee_aliases", "INSERT", False),
    ("predigol_api", "core.referee_aliases", "DELETE", False),
    ("predigol_api", "core.fixture_officials", "SELECT", True),
    ("predigol_api", "core.fixture_officials", "INSERT", False),
    ("predigol_api", "core.fixture_officials", "UPDATE", False),
    ("predigol_api", "core.referee_candidates", "DELETE", True),
    ("predigol_api", "core.referee_events", "INSERT", True),
    ("predigol_api", "core.referee_events", "DELETE", False),
    ("predigol_worker", "core.fixture_officials", "INSERT", True),
    ("predigol_worker", "core.referee_aliases", "INSERT", True),
    ("predigol_worker", "ai.pick_reviews", "INSERT", True),
    ("predigol_worker", "ai.usage", "INSERT", True),
    # Match Knowledge (plan F7): the worker builds it and rewrites what each line of the events is; the API only reads
    ("predigol_api", "intel.match_knowledge", "SELECT", True),
    ("predigol_api", "intel.match_knowledge", "INSERT", False),
    ("predigol_api", "intel.match_knowledge_latest", "SELECT", True),
    ("predigol_api", "core.fixture_event_kinds", "SELECT", True),
    ("predigol_api", "core.fixture_event_kinds", "INSERT", False),
    ("predigol_worker", "intel.match_knowledge", "INSERT", True),
    ("predigol_worker", "core.fixture_event_kinds", "INSERT", True),
    ("predigol_worker", "core.fixture_event_kinds", "DELETE", True),
    # the customer's own data (plan UX, A4): the API writes what the rules allow, the worker sees nothing
    ("predigol_api", "customer.consents", "SELECT", True),
    ("predigol_api", "customer.consents", "INSERT", True),
    ("predigol_api", "customer.consents", "UPDATE", False),
    ("predigol_api", "customer.consents", "DELETE", False),
    ("predigol_api", "customer.support_tickets", "INSERT", True),
    ("predigol_api", "customer.support_tickets", "UPDATE", True),
    ("predigol_api", "customer.support_tickets", "DELETE", False),
    ("predigol_api", "customer.ticket_messages", "INSERT", True),
    ("predigol_api", "customer.ticket_messages", "UPDATE", False),
    ("predigol_worker", "customer.consents", "SELECT", False),
    ("predigol_worker", "customer.support_tickets", "SELECT", False),
    ("predigol_worker", "customer.ticket_messages", "INSERT", False),
    # the messages to readers (plan UX, A5): the API queues them and takes them back, never deletes one; the owner's notices of what a reader
    # has just done. What the messenger writes is its own user's (SEG-020, SEG-023); the worker reads none of the readers' side
    ("predigol_api", "customer.messages_outbox", "INSERT", True),
    ("predigol_api", "customer.messages_outbox", "UPDATE", True),
    ("predigol_api", "customer.messages_outbox", "DELETE", False),
    ("predigol_api", "customer.preferences", "INSERT", True),
    ("predigol_api", "customer.preferences", "UPDATE", True),
    ("predigol_api", "customer.preferences", "DELETE", True),     # A7: anonymising an account removes them
    ("predigol_api", "customer.guide_progress", "INSERT", True),   # UX-032: the guides a reader saw
    ("predigol_api", "customer.guide_progress", "UPDATE", True),
    ("predigol_api", "customer.guide_progress", "DELETE", True),   # anonymising an account removes them
    ("predigol_api", "audit.notifications", "INSERT", True),
    ("predigol_api", "audit.notifications", "UPDATE", False),
    ("predigol_api", "audit.notifications", "DELETE", False),
    ("predigol_api", "raw.ingestion_runs", "SELECT", True),
    ("predigol_api", "raw.ingestion_runs", "INSERT", False),
    ("predigol_api", "raw.ingestion_runs", "UPDATE", False),
    ("predigol_api", "raw.ingestion_runs", "DELETE", False),
    ("predigol_api", "raw.ingestion_payloads", "INSERT", False),
    ("predigol_worker", "customer.messages_outbox", "SELECT", False),
    ("predigol_worker", "customer.preferences", "SELECT", False),
    ("predigol_worker", "audit.notifications", "UPDATE", True),   # its notifier sends the messenger's drafts
    # product analytics (plan UX, A6): the API records, the messenger aggregates and purges (once the owner says so)
    ("predigol_api", "customer.product_events", "INSERT", True),
    ("predigol_api", "customer.product_events", "UPDATE", False),
    ("predigol_api", "customer.product_events", "DELETE", False),
    ("predigol_api", "customer.activity_daily", "SELECT", True),
    ("predigol_api", "customer.activity_daily", "INSERT", False),
    ("predigol_api", "customer.activity_daily", "UPDATE", False),
    ("predigol_api", "customer.activity_daily", "DELETE", False),
    ("predigol_worker", "customer.product_events", "SELECT", False),
    ("predigol_worker", "customer.activity_daily", "SELECT", False),
    # a reader's favourite leagues and teams (plan UX, A13): chosen or removed by the API, never edited; deleted when the
    # account is anonymised; the worker of PrediGol Intelligence never reads them (personalisation never feeds a pick)
    ("predigol_api", "customer.favorites", "SELECT", True),
    ("predigol_api", "customer.favorites", "INSERT", True),
    ("predigol_api", "customer.favorites", "DELETE", True),
    ("predigol_api", "customer.favorites", "UPDATE", False),
    ("predigol_worker", "customer.favorites", "SELECT", False),
    ("predigol_worker", "customer.favorites", "INSERT", False),
    # a reader's secret calendar link (Plan Maestro PM, PM-14-06, migration 0171): made, revoked and touched by the API, deleted
    # when the account is anonymised; the worker of PrediGol Intelligence never reads it
    *(("predigol_api", "customer.calendar_feeds", privilege, True) for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")),
    *(("predigol_worker", "customer.calendar_feeds", privilege, False) for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")),
    # PM-14-07 (0176): a reader's «solo fútbol» mode and pause - the API reads and writes it, the worker never sees it
    *(("predigol_api", "customer.wellbeing", privilege, True) for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")),
    *(("predigol_worker", "customer.wellbeing", privilege, False) for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")),
    # what readers think of PrediGol (plan UX, B6): the API records the survey and «¿Te sirvió?» (a vote changes: UPDATE),
    # deletes them when the account is anonymised; the worker of PrediGol Intelligence never reads them (the opinion never
    # enters the models)
    ("predigol_api", "customer.feedback", "SELECT", True),
    ("predigol_api", "customer.feedback", "INSERT", True),
    ("predigol_api", "customer.feedback", "UPDATE", True),
    ("predigol_api", "customer.feedback", "DELETE", True),
    ("predigol_worker", "customer.feedback", "SELECT", False),
    ("predigol_worker", "customer.feedback", "INSERT", False),
    # each customer's state of the day (plan UX, B11): the messenger writes it once and nobody edits it
    # (the table's trigger refuses it too); the rows go with an anonymised account and past 24 months; the worker of
    # PrediGol Intelligence reads none of it
    ("predigol_api", "customer.lifecycle_snapshots", "SELECT", True),
    ("predigol_api", "customer.lifecycle_snapshots", "INSERT", False),
    ("predigol_api", "customer.lifecycle_snapshots", "DELETE", False),  # SEG-008: only through the owner's function (0193)
    ("predigol_api", "customer.lifecycle_snapshots", "UPDATE", False),
    ("predigol_worker", "customer.lifecycle_snapshots", "SELECT", False),
    ("predigol_worker", "customer.lifecycle_snapshots", "INSERT", False),
    # the readers' notices on their devices (plan UX, B7): the API subscribes and revokes a browser, rings and silences a
    # match's bell and queues the account's notices, and deletes them all with an anonymised account; the worker of PrediGol
    # Intelligence reads none of it
    *(("predigol_api", f"customer.{table}", privilege, True)
      for table in ("push_subscriptions", "match_alerts", "push_notices")
      for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE")),
    *(("predigol_worker", f"customer.{table}", privilege, False)
      for table in ("push_subscriptions", "match_alerts", "push_notices")
      for privilege in ("SELECT", "INSERT", "UPDATE")),
    # an account's one-use links (plan UX, A7): the API issues and redeems them (the messenger arms and purges them); the worker of
    # PrediGol Intelligence sees none of them
    ("predigol_api", "auth.account_tokens", "SELECT", True),
    ("predigol_api", "auth.account_tokens", "INSERT", True),
    ("predigol_api", "auth.account_tokens", "UPDATE", True),
    ("predigol_api", "auth.account_tokens", "DELETE", False),
    ("predigol_worker", "auth.account_tokens", "SELECT", False),
    ("predigol_worker", "auth.account_tokens", "UPDATE", False),
    # A7: what anonymising an account removes or masks, as the API (fbi.auth.anonymize)
    ("predigol_api", "picks.user_picks", "DELETE", True),
    ("predigol_api", "picks.user_parlays", "DELETE", True),
    ("predigol_api", "auth.sessions", "DELETE", True),
    ("predigol_api", "auth.audit_events", "UPDATE", False),       # SEG-008 (H-BD-03): the email column alone, see below
    ("predigol_api", "auth.audit_events", "DELETE", False),
    ("predigol_api", "auth.users", "DELETE", False),
    ("predigol_api", "auth.roles", "UPDATE", False),
    ("predigol_api", "auth.roles", "DELETE", False),
    # SEG-008 (H-BD-02): the history of picks and predictions is never deleted by the worker; it still writes and settles it
    *(("predigol_worker", table, "DELETE", False)
      for table in ("picks.picks", "picks.pick_results", "picks.pick_events", "picks.pick_line_value", "picks.pick_candidates",
                    "picks.parlays", "picks.parlay_legs", "picks.daily_sets", "picks.daily_set_items", "picks.resettlements",
                    "picks.settlement_latency", "models.predictions", "core.fixtures")),
    ("predigol_worker", "picks.picks", "UPDATE", True),
    ("predigol_worker", "picks.pick_results", "INSERT", True),
    ("predigol_worker", "models.predictions", "INSERT", True),
    ("predigol_worker", "core.fixtures", "UPDATE", True),
    # A8: the membership - recorded by the owner's console and the messenger, never edited or deleted; the worker reads
    # none of it
    ("predigol_api", "customer.payments", "INSERT", True),
    ("predigol_api", "customer.payments", "UPDATE", False),
    ("predigol_api", "customer.payments", "DELETE", False),
    ("predigol_api", "customer.membership_periods", "INSERT", True),
    ("predigol_api", "customer.membership_periods", "UPDATE", False),
    ("predigol_api", "customer.membership_events", "INSERT", True),
    ("predigol_api", "customer.membership_events", "DELETE", False),
    ("predigol_worker", "customer.payments", "SELECT", False),
    ("predigol_worker", "customer.membership_periods", "SELECT", False),
    ("predigol_worker", "customer.membership_events", "SELECT", False),
    # UX-005: the coupons - created and disabled (an update the table's trigger limits to that) by the console, a holder
    # recorded and never edited; the worker reads none of it
    ("predigol_api", "customer.coupons", "INSERT", True),
    ("predigol_api", "customer.coupons", "UPDATE", True),
    ("predigol_api", "customer.coupons", "DELETE", False),
    ("predigol_api", "customer.coupon_redemptions", "INSERT", True),
    ("predigol_api", "customer.coupon_redemptions", "UPDATE", False),
    ("predigol_worker", "customer.coupons", "SELECT", False),
    # the owner's communiqués (closing plan 4.3): the API writes and publishes them, never deletes one nor changes the record;
    # the worker reads none
    ("predigol_api", "customer.announcements", "INSERT", True),
    ("predigol_api", "customer.announcements", "UPDATE", True),
    ("predigol_api", "customer.announcements", "DELETE", False),
    ("predigol_api", "customer.announcement_log", "INSERT", True),
    ("predigol_api", "customer.announcement_log", "UPDATE", False),
    ("predigol_api", "customer.announcement_log", "DELETE", False),
    ("predigol_worker", "customer.announcements", "SELECT", False),
    ("predigol_worker", "customer.coupon_redemptions", "SELECT", False),
    # a reader's request for access (tramo 1, UX-027): the API inserts and decides it, never deletes; the worker reads none
    ("predigol_api", "customer.payment_requests", "INSERT", True),
    ("predigol_api", "customer.payment_requests", "UPDATE", True),
    ("predigol_api", "customer.payment_requests", "DELETE", False),
    ("predigol_worker", "customer.payment_requests", "SELECT", False),
])
def test_each_role_gets_exactly_what_it_uses(granted: str, role: str, table: str, privilege: str,
                                            expected: bool) -> None:
    with psycopg.connect(granted) as conn:
        assert can(conn, role, table, privilege) is expected


def test_the_worker_sees_nothing_of_the_accounts(granted: str) -> None:
    with psycopg.connect(granted) as conn:
        row = conn.execute("SELECT has_schema_privilege('predigol_worker', 'auth', 'USAGE')").fetchone()
        assert row == (False,)
        assert not can(conn, "predigol_worker", "auth.users", "SELECT")
    # Plan UX, A7: nor their one-use links - tried as the worker itself, not only asked of the catalog
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("SET ROLE predigol_worker")
        try:
            for table in ("auth.account_tokens", "auth.users"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(f"SELECT 1 FROM {table} LIMIT 1")
        finally:
            conn.execute("RESET ROLE")


def test_the_worker_sees_nothing_of_the_customers_data(granted: str) -> None:
    """Plan UX, A4: the worker of PrediGol Intelligence cannot read the customer schema - not its tables, not its
    sequences, and not a table a later migration adds to it."""
    with psycopg.connect(granted, autocommit=True) as conn:
        row = conn.execute("SELECT has_schema_privilege('predigol_worker', 'customer', 'USAGE')").fetchone()
        assert row == (False,)
        seq = conn.execute("SELECT has_sequence_privilege('predigol_worker', 'customer.consents_id_seq', 'USAGE')"
                           ).fetchone()
        assert seq == (False,)
        assert conn.execute("SELECT has_sequence_privilege('predigol_api', 'customer.consents_id_seq', 'USAGE')"
                            ).fetchone() == (True,)
        conn.execute("CREATE TABLE customer.zz_future_table (id bigserial PRIMARY KEY, v int)")
        try:
            assert can(conn, "predigol_api", "customer.zz_future_table", "SELECT")
            assert not can(conn, "predigol_worker", "customer.zz_future_table", "SELECT")
            assert not can(conn, "predigol_worker", "customer.zz_future_table", "INSERT")
        finally:
            conn.execute("DROP TABLE customer.zz_future_table")
        conn.execute("SET ROLE predigol_worker")
        try:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT 1 FROM customer.consents LIMIT 1")
        finally:
            conn.execute("RESET ROLE")


def test_where_the_api_inserts_nothing_it_takes_no_numbers_either(granted: str) -> None:
    """SEG-023: a permission taken from a role goes with the use of the table's sequence, even one it already had."""
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("GRANT USAGE ON SEQUENCE raw.ingestion_runs_id_seq TO predigol_api")
        conn.execute(GRANTS.read_text(encoding="utf-8"))
        assert conn.execute("SELECT has_sequence_privilege('predigol_api', 'raw.ingestion_runs_id_seq', 'USAGE'), "
                            "has_sequence_privilege('predigol_api', 'audit.notifications_id_seq', 'USAGE')").fetchone() == (False, True)


def test_the_api_numbers_the_readers_devices_and_notices_and_the_worker_cannot(granted: str) -> None:
    """Plan UX, B7: a browser allowed and a notice queued take their numbers from sequences of their own."""
    with psycopg.connect(granted, autocommit=True) as conn:
        for seq in ("customer.push_subscriptions_id_seq", "customer.push_notices_id_seq", "customer.calendar_feeds_id_seq"):
            assert conn.execute("SELECT has_sequence_privilege('predigol_api', %s, 'USAGE')", (seq,)).fetchone() == (True,)
            assert conn.execute("SELECT has_sequence_privilege('predigol_worker', %s, 'USAGE')",
                                (seq,)).fetchone() == (False,)


def test_a_table_a_future_migration_adds_is_covered_by_the_default_privileges(granted: str) -> None:
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("CREATE TABLE core.zz_future_table (id bigserial PRIMARY KEY, v int)")
        try:
            assert can(conn, "predigol_api", "core.zz_future_table", "SELECT")
            assert not can(conn, "predigol_api", "core.zz_future_table", "INSERT")
            assert can(conn, "predigol_worker", "core.zz_future_table", "INSERT")
            seq = conn.execute("SELECT has_sequence_privilege('predigol_worker', "
                               "'core.zz_future_table_id_seq', 'USAGE')").fetchone()
            assert seq == (True,)
        finally:
            conn.execute("DROP TABLE core.zz_future_table")


def test_the_worker_may_not_create_a_partition_and_carries_on(granted: str) -> None:
    with psycopg.connect(granted) as conn:
        conn.execute("SET ROLE predigol_worker")
        far = date(2031, 3, 1)
        assert ensure_partitions(conn, today=far, months_ahead=0) == []
        # the connection is usable afterwards, and nothing was created
        row = conn.execute("SELECT to_regclass('market.odds_snapshots_2031_03')").fetchone()
        assert row == (None,)
        row = conn.execute("SELECT to_regclass('market.odds_quotes_2031_03')").fetchone()
        assert row == (None,)
        conn.execute("RESET ROLE")
    with psycopg.connect(granted) as owner:
        created = ensure_partitions(owner, today=far, months_ahead=0)
        assert created == ["market.odds_snapshots_2031_03", "market.odds_quotes_2031_03"]
        owner.execute("DROP TABLE market.odds_snapshots_2031_03")
        owner.execute("DROP TABLE market.odds_quotes_2031_03")
        owner.commit()


def test_retention_removes_only_old_operational_rows_after_a_fresh_backup(granted: str, tmp_path: Path,
                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    from scripts import db_maintenance

    old = datetime.now(UTC) - timedelta(days=40)
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("DELETE FROM raw.provider_minute_usage")
        conn.execute("INSERT INTO raw.provider_minute_usage (provider, minute, spent) VALUES "
                     "('api-football', %s, 3), ('api-football', now(), 2)", (old,))
    try:
        with psycopg.connect(granted) as conn:
            assert db_maintenance.cmd_retention(conn, confirm=False, backups=tmp_path) == 0
            # no recent backup: refused, nothing removed
            assert db_maintenance.cmd_retention(conn, confirm=True, backups=tmp_path) == 1
            (tmp_path / "predigol-x.dump").write_bytes(b"x")
            (tmp_path / "predigol-x.json").write_text(json.dumps({"created_at": datetime.now(UTC).isoformat()}))
            assert db_maintenance.cmd_retention(conn, confirm=True, backups=tmp_path) == 0
            left = conn.execute("SELECT count(*) FROM raw.provider_minute_usage").fetchone()
            assert left == (1,)
            rec = conn.execute("SELECT rows, verified FROM audit.storage_cleanups WHERE kind = 'retention' "
                               "AND subject = 'raw.provider_minute_usage' ORDER BY id DESC LIMIT 1").fetchone()
            assert rec == (1, True)
    finally:
        # Shared test database: later tests walk the migrations down through 0071, which refuses while
        # 'retention' rows exist (by design). Leave none behind.
        with psycopg.connect(granted, autocommit=True) as conn:
            conn.execute("DELETE FROM audit.storage_cleanups WHERE kind = 'retention'")
            conn.execute("DELETE FROM raw.provider_minute_usage")


def test_the_messenger_does_its_work_with_its_own_user_and_nothing_more(granted: str) -> None:
    """Plan UX, A5 (SECURITY) and SEG-020: the messenger signs in as predigol_messenger - its cycle in the job ledger, the queue, the owner's
    notices - and that user reads no password, no second factor, no session and nothing a reader wrote, changes no account, deletes no message
    and does not touch PrediGol Intelligence; the worker cannot read the queue."""
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from fbi.messaging import notices, outbox
    from fbi.messaging.provider import Outgoing
    from fbi.notify.service import Draft

    class Provider:
        name = "fake"

        def send(self, message: Outgoing) -> str:
            return f"roles-{message.idempotency_key[-6:]}"

    with psycopg.connect(granted) as conn:
        uid = conn.execute("INSERT INTO auth.users (email, display_name, password_hash) VALUES "
                           "('roles.messenger@example.org', 'R', '$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM') "
                           "RETURNING id").fetchone()
        assert uid is not None
        conn.commit()
        try:
            conn.execute("SET ROLE predigol_messenger")
            ledger = RunLedger(conn)
            run_id = ledger.open("messenger_cycle")
            assert outbox.enqueue(conn, user_id=uid[0], template="privacy_request_answered",
                                  params={"request": "privacy_query", "ticket": "1"},
                                  dedup_key="roles:messenger:1") is not None
            conn.commit()
            report = outbox.dispatch(conn, Provider(), at=datetime.now(UTC))
            assert report.sent == 1
            assert notices.write(conn, [Draft("ticket_new", "ticket_new:roles", "t", "b", {"last_id": 0})]) == 1
            ledger.beat(run_id)
            ledger.close(run_id, RunCounters(rows_updated=1))
            for sql in ("SELECT password_hash FROM auth.users", "SELECT totp_secret FROM auth.users", "SELECT * FROM auth.users",
                        "SELECT phone_e164 FROM auth.users", "SELECT 1 FROM auth.sessions", "SELECT 1 FROM auth.recovery_codes",
                        "SELECT 1 FROM auth.audit_events", "SELECT token_hash FROM auth.account_tokens",
                        "UPDATE auth.users SET role = 'SUPER_ADMIN'", "UPDATE auth.users SET status = 'active'", "DELETE FROM auth.users",
                        "INSERT INTO auth.account_tokens (user_id, purpose, nonce) VALUES (1, 'reset', 'x')",
                        "UPDATE auth.account_tokens SET user_id = 1", "INSERT INTO auth.audit_events (action) VALUES ('x')",
                        "SELECT body FROM customer.ticket_messages", "SELECT comment FROM customer.feedback",
                        "INSERT INTO customer.payments (user_id) VALUES (1)", "INSERT INTO customer.membership_periods (user_id) VALUES (1)",
                        "SELECT odds FROM picks.user_picks", "DELETE FROM customer.messages_outbox",
                        "UPDATE audit.notifications SET status = 'sent'", "SELECT 1 FROM picks.picks",
                        "INSERT INTO models.model_registry (name) VALUES ('x')", "SELECT 1 FROM ai.agent_runs",
                        "DELETE FROM raw.ingestion_runs WHERE job_type = 'messenger_cycle'"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute(sql)
                conn.rollback()
                conn.execute("SET ROLE predigol_messenger")
                conn.commit()
            conn.execute("SET ROLE predigol_worker")
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT 1 FROM customer.messages_outbox LIMIT 1")
            conn.rollback()
        finally:
            conn.rollback()
            conn.execute("RESET ROLE")
            conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
            conn.execute("DELETE FROM customer.messages_outbox WHERE dedup_key = 'roles:messenger:1'")
            conn.execute("DELETE FROM audit.notifications WHERE dedup_key = 'ticket_new:roles'")
            conn.execute("DELETE FROM raw.ingestion_runs WHERE job_type = 'messenger_cycle'")
            conn.execute("DELETE FROM auth.users WHERE email = 'roles.messenger@example.org'")
            conn.commit()


MESSENGER_CALLS = {"customer.purge_lifecycle(date)", "auth.close_unconfirmed(bigint,timestamp with time zone,text)"}


def _messenger_block() -> dict[str, dict[str, set[str] | None]]:
    """What the messenger's block of grants.sql says: relation -> privilege -> its columns (None: all of them)."""
    text = GRANTS.read_text(encoding="utf-8").split("-- messenger:begin", 1)[1].split("-- messenger:end", 1)[0]
    block: dict[str, dict[str, set[str] | None]] = {}
    for relation, privileges in re.findall(r"^\s*'([a-z_.]+): ([^']+)',?$", text, re.M):
        assert relation not in block, f"{relation} is there twice"
        block[relation] = {name: {c.strip() for c in columns.split(",")} if columns else None
                           for name, columns in re.findall(r"([A-Z]+)(?: \(([^)]*)\))?", privileges)}
    return block


def _of_the_messenger(conn: psycopg.Connection) -> dict[str, dict[str, set[str]]]:
    return _can_do(conn, "predigol_messenger")


def _can_do(conn: psycopg.Connection, role: str) -> dict[str, dict[str, set[str]]]:
    """What a role can do in fact: relation -> privilege -> columns (a row's DELETE and the like have none)."""
    found: dict[str, dict[str, set[str]]] = {}
    for relation, privilege, column in conn.execute("""
        SELECT n.nspname || '.' || c.relname, p.name, a.attname
          FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace JOIN pg_attribute a ON a.attrelid = c.oid
         CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('REFERENCES')) AS p(name)
         WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND n.nspname NOT LIKE 'pg\\_%%' AND n.nspname <> 'information_schema' AND a.attnum > 0
           AND NOT a.attisdropped AND has_column_privilege(%(role)s, c.oid, a.attnum, p.name)
        UNION ALL
        SELECT n.nspname || '.' || c.relname, p.name, NULL
          FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
         CROSS JOIN (VALUES ('DELETE'), ('TRUNCATE'), ('TRIGGER')) AS p(name)
         WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND n.nspname NOT LIKE 'pg\\_%%' AND n.nspname <> 'information_schema'
           AND has_table_privilege(%(role)s, c.oid, p.name)
    """, {"role": role}).fetchall():
        found.setdefault(relation, {}).setdefault(privilege, set()).update({column} if column else set())
    return found


def test_the_messenger_can_do_exactly_what_its_block_says(granted: str) -> None:
    """SEG-020: nothing by default, nothing by inheritance, by column where the block names them - in every relation of the database."""
    block = _messenger_block()
    assert len(block) >= 25, "the reading of grants.sql found too little: look at it"
    with psycopg.connect(granted) as conn:
        found = _of_the_messenger(conn)
        expected: dict[str, dict[str, set[str]]] = {}
        for relation, privileges in block.items():
            every = {row[0] for row in conn.execute("SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass AND attnum > 0 "
                                                    "AND NOT attisdropped", (relation,)).fetchall()}
            for name, columns in privileges.items():
                assert columns is None or columns <= every, f"{relation} has no {(columns or set()) - every}"
                expected.setdefault(relation, {})[name] = set() if name == "DELETE" else columns if columns is not None else every
        assert found == expected
        schemas = {row[0] for row in conn.execute("SELECT nspname FROM pg_namespace WHERE nspname NOT LIKE 'pg\\_%' AND nspname NOT IN "
                                                  "('information_schema', 'public') AND has_schema_privilege('predigol_messenger', oid, 'USAGE')")}
        assert schemas == {relation.split(".")[0] for relation in block}
        # of the functions that run as the owner, its two; the others run as whoever calls them
        assert {row[0] for row in conn.execute("SELECT oid::regprocedure::text FROM pg_proc WHERE prosecdef AND prorettype <> 'trigger'::regtype "
                                               "AND pronamespace <> 'pg_catalog'::regnamespace AND has_function_privilege('predigol_messenger', oid, 'EXECUTE')")} == MESSENGER_CALLS
        assert conn.execute("SELECT count(*) FROM pg_auth_members WHERE member = 'predigol_messenger'::regrole").fetchone() == (0,)


def test_what_the_messenger_no_longer_needs_goes_with_the_next_run(granted: str) -> None:
    """SEG-020: a line taken out of its block, or a permission somebody gave by hand, does not outlive the next deploy; a new table gives it nothing."""
    with psycopg.connect(granted, autocommit=True) as conn:
        before = _of_the_messenger(conn)
        conn.execute("CREATE TABLE customer.zz_future_table (id bigserial PRIMARY KEY, v int)")
        try:
            assert _of_the_messenger(conn) == before
            conn.execute("GRANT USAGE ON SCHEMA intel TO predigol_messenger")
            conn.execute("GRANT SELECT ON intel.decisions, ai.agent_runs, auth.sessions TO predigol_messenger")
            conn.execute("GRANT UPDATE (password_hash) ON auth.users TO predigol_messenger")
            conn.execute("GRANT USAGE ON SEQUENCE auth.users_id_seq TO predigol_messenger")
            conn.execute("GRANT EXECUTE ON FUNCTION customer.forget_lifecycle(bigint) TO predigol_messenger")
            assert _of_the_messenger(conn) != before
            conn.execute(GRANTS.read_text(encoding="utf-8"))
            assert _of_the_messenger(conn) == before
            assert conn.execute("SELECT has_schema_privilege('predigol_messenger', 'intel', 'USAGE'), "
                                "has_sequence_privilege('predigol_messenger', 'auth.users_id_seq', 'USAGE'), "
                                "has_function_privilege('predigol_messenger', 'customer.forget_lifecycle(bigint)', 'EXECUTE')").fetchone() == (False, False, False)
        finally:
            conn.execute("DROP TABLE customer.zz_future_table")


def test_the_diagnostic_account_reads_by_class_and_nothing_that_names_a_person(granted: str) -> None:
    """SEG-025: the login of `predigolctl diag` reads what the manifest classes as football's, PrediGol's own work or the ledger, and of the audit class only what
    names nobody. It writes nothing, and it runs no function that acts as the owner."""
    declared = re.search(r"diag_audit constant text\[\] := ARRAY\[(.*?)\];", GRANTS.read_text(encoding="utf-8"), re.S)
    assert declared
    audit = set(re.findall(r"'([a-z0-9_.]+)'", declared[1]))
    classes = {line.relation: line.klass for line in db_manifest.lines()}
    assert {classes[relation] for relation in audit} == {"auditoria"}
    assert not audit & {"audit.notifications", "audit.incidents", "audit.incident_events"}, "a notice or an incident may name somebody"
    expected = {relation for relation, klass in classes.items() if klass in ("futbol", "interno", "sistema")} | audit
    with psycopg.connect(granted) as conn:
        found = _can_do(conn, "predigol_readonly")
        assert {privilege for privileges in found.values() for privilege in privileges} == {"SELECT"}
        children = {row[0]: row[1] for row in conn.execute(
            "SELECT i.inhrelid::regclass::text, i.inhparent::regclass::text FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid WHERE c.relkind IN ('r', 'p')").fetchall()}
        assert {children.get(relation, relation) for relation in found} == expected
        personal = {f"{relation}.{column}" for relation, privileges in found.items() for column in privileges["SELECT"] if db_manifest.PERSONAL.match(column)}
        assert personal == set(), "a column with a person's data can be read"
        assert conn.execute("SELECT count(*) FROM pg_proc WHERE prosecdef AND prorettype <> 'trigger'::regtype AND pronamespace <> 'pg_catalog'::regnamespace "
                            "AND has_function_privilege('predigol_readonly', oid, 'EXECUTE')").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM pg_auth_members WHERE member = 'predigol_readonly'::regrole").fetchone() == (0,)
        assert conn.execute("SELECT has_schema_privilege('predigol_readonly', 'auth', 'USAGE'), has_schema_privilege('predigol_readonly', 'customer', 'USAGE')"
                            ).fetchone() == (False, False)


def test_what_somebody_gives_the_diagnostic_account_by_hand_goes_with_the_next_deploy(granted: str) -> None:
    with psycopg.connect(granted, autocommit=True) as conn:
        before = _can_do(conn, "predigol_readonly")
        conn.execute("CREATE TABLE customer.zz_future_table (id bigserial PRIMARY KEY, email text)")
        conn.execute("CREATE TABLE core.zz_future_table (id bigserial PRIMARY KEY, v int)")
        try:
            assert _can_do(conn, "predigol_readonly") == before, "a new table is closed until it is in the manifest"
            conn.execute("GRANT SELECT ON auth.users, picks.user_picks TO predigol_readonly")
            conn.execute("GRANT UPDATE (name) ON core.teams TO predigol_readonly")
            assert _can_do(conn, "predigol_readonly") != before
            conn.execute(GRANTS.read_text(encoding="utf-8"))
            assert _can_do(conn, "predigol_readonly") == before
        finally:
            conn.execute("DROP TABLE customer.zz_future_table")
            conn.execute("DROP TABLE core.zz_future_table")


def test_an_unconfirmed_account_is_closed_only_by_the_owners_function(granted: str) -> None:
    """SEG-020 (migration 0197): the messenger closes an account that registered by itself and never confirmed its address, a week later - and no other,
    whatever it asks for. The application's other roles may not even call it."""
    accounts = {"late": ("pending", "signup", 8), "recent": ("pending", "signup", 6), "active": ("active", "signup", 30), "invited": ("invited", "invite", 30)}
    ids: dict[str, int] = {}
    with psycopg.connect(granted, autocommit=True) as conn:
        try:
            for name, (status, origin, days) in accounts.items():
                row = conn.execute("INSERT INTO auth.users (email, display_name, password_hash, first_name, last_name, phone_e164, status, origin, created_at) "
                                   "VALUES (%s, %s, '$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM', 'Seg', 'Veinte', '+573000000020', %s, %s, "
                                   "now() - make_interval(days => %s)) RETURNING id",
                                   (f"seg020.{name}@example.org", f"seg020-{name}", status, origin, days)).fetchone()
                assert row is not None
                ids[name] = int(row[0])
            conn.execute("INSERT INTO auth.account_tokens (user_id, purpose, nonce) VALUES (%s, 'verify', %s)", (ids["late"], b"n" * 32))
            for role in ("predigol_api", "predigol_worker"):
                conn.execute(f"SET ROLE {role}")
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("SELECT auth.close_unconfirmed(%s, now(), 'x')", (ids["late"],))
                conn.execute("RESET ROLE")
            conn.execute("SET ROLE predigol_messenger")
            unusable = "$argon2id$v=19$m=65536,t=3,p=4$bm9ib2R5$bm9ib2R5"
            closed = {name: conn.execute("SELECT auth.close_unconfirmed(%s, now() + interval '1 year', %s)", (uid, unusable)).fetchone()
                      for name, uid in ids.items()}
            assert closed == {"late": (True,), "recent": (False,), "active": (False,), "invited": (False,)}
            assert conn.execute("SELECT auth.close_unconfirmed(%s, now(), %s)", (ids["late"], unusable)).fetchone() == (False,), "once"
            conn.execute("RESET ROLE")
            states: dict[int, str] = dict(conn.execute("SELECT id, status FROM auth.users WHERE id = ANY(%s)", (list(ids.values()),)).fetchall())
            assert states == {ids["late"]: "deleted", ids["recent"]: "pending", ids["active"]: "active", ids["invited"]: "invited"}
            assert conn.execute("SELECT email, display_name, password_hash FROM auth.users WHERE id = %s", (ids["late"],)).fetchone() == (
                f"deleted-{ids['late']}@deleted.invalid", f"deleted-{ids['late']}", unusable)
            assert conn.execute("SELECT revoked_reason FROM auth.account_tokens WHERE user_id = %s", (ids["late"],)).fetchone() == ("account_closed",)
            assert conn.execute("SELECT action, target_user_id, email FROM auth.audit_events WHERE target_user_id = ANY(%s)",
                                (list(ids.values()),)).fetchall() == [("signup.unconfirmed_closed", ids["late"], None)]
        finally:
            conn.execute("RESET ROLE")
            conn.execute("DELETE FROM auth.audit_events WHERE target_user_id = ANY(%s)", (list(ids.values()),))
            conn.execute("DELETE FROM auth.users WHERE id = ANY(%s)", (list(ids.values()),))


def test_seg010_the_experiments_and_the_weekly_research_do_their_work_as_the_worker_and_nothing_more(granted: str) -> None:
    """SEG-010 (H-NEW-02): the experiments' container and the weekly research connect as ``predigol_worker``, not as the owner. What they
    do works as the worker - the launcher's lock and its row of the book, the survey of every experiment of the plan, a verdict, the tables
    the weekly research writes, a temporary table - and what only the owner could do does not: DDL, switching off the append-only trigger
    of the verdicts, reading the accounts."""
    from fbi.ingestion.ledger import RunCounters, RunLedger
    from fbi.research import exp_conditions, exp_protocol, launcher, verdicts
    from fbi.research.protocol import fingerprint

    at = datetime(2026, 12, 6, 12, tzinfo=UTC)
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("SET ROLE predigol_worker")
        assert launcher.try_lock(conn) is True
        assert launcher.match_hours(conn, at=at) >= 0
    with psycopg.connect(granted) as conn:
        conn.execute("SET ROLE predigol_worker")
        ledger = RunLedger(conn)
        run_id = ledger.open(launcher.JOB_TYPE, params={"job": "seg010"})
        ledger.close(run_id, RunCounters(), notes="seg010")
        before = set(exp_conditions.registered())
        exp_conditions.load_plugins()
        try:
            assert [d.experiment for d in exp_conditions.survey(conn, at=at)] == list(exp_protocol.EXPERIMENTS), "every experiment is read"
        finally:
            for key in set(exp_conditions.registered()) - before:  # leave the registry of counters as the next test expects it
                exp_conditions.unregister(key)
        conn.rollback()
        judgement = exp_protocol.Judgement("exito", "prueba de SEG-010 con el rol del worker, se deshace al final", -0.002, -0.005, 0.0, 1200, 0.01)
        stored = verdicts.record(conn, "EXP-E1", judgement, claimed_fingerprint=fingerprint(exp_protocol.EXPERIMENTS["EXP-E1"]), computed_at=at)
        assert stored.verdict == "exito"
        conn.execute("CREATE TEMP TABLE _seg010 (LIKE models.predictions INCLUDING DEFAULTS) ON COMMIT DROP")  # backtesting.persist
        conn.rollback()
        for statement in ("CREATE TABLE analytics.zz_seg010 (id int)",
                          "ALTER TABLE analytics.experiment_verdicts DISABLE TRIGGER USER",
                          "DROP TABLE analytics.experiment_verdicts",
                          "SELECT 1 FROM auth.users LIMIT 1",
                          "SELECT 1 FROM customer.consents LIMIT 1"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(statement)
            conn.rollback()
    with psycopg.connect(granted, autocommit=True) as owner:
        owner.execute("DELETE FROM raw.ingestion_runs WHERE id = %s", (run_id,))
        for table, privilege in (("analytics.experiments", "INSERT"), ("analytics.experiments", "UPDATE"),
                                 ("analytics.research_hypotheses", "INSERT"), ("analytics.research_memory", "UPDATE"),
                                 ("analytics.backtest_sessions", "INSERT"), ("models.model_versions", "INSERT"),
                                 ("raw.ingestion_runs", "UPDATE")):
            assert can(owner, "predigol_worker", table, privilege), (table, privilege)


# ── SEG-008 (audit of 18-nov-2026, A4) ────────────────────────────────────────────────────────────────────────────────

RELATIONS = r"""
    SELECT n.nspname || '.' || c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
     WHERE n.nspname NOT LIKE 'pg\_%' AND n.nspname <> 'information_schema' AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
       AND NOT c.relispartition
       AND NOT EXISTS (SELECT 1 FROM pg_depend e WHERE e.classid = 'pg_class'::regclass AND e.objid = c.oid AND e.deptype = 'e')
"""


def relations(conn: psycopg.Connection) -> dict[str, str]:
    """Every table, view and materialized view of the application (partitions go with their parent; an extension's own are not ours)."""
    return {str(name): str(kind) for name, kind in conn.execute(RELATIONS).fetchall()}


def unclassified(conn: psycopg.Connection) -> list[str]:
    return sorted(set(relations(conn)) - set(db_manifest.by_relation()))


def effective(conn: psycopg.Connection, role: str, relation: str) -> str:
    """What the role can do with the relation, in the manifest's letters (TRUNCATE, REFERENCES and TRIGGER as upper-case: never)."""
    row = conn.execute("""
        SELECT concat(CASE WHEN has_table_privilege(%(r)s, %(t)s, 'INSERT') THEN 'a' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'SELECT') THEN 'r' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'UPDATE') THEN 'w' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'DELETE') THEN 'd' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'TRUNCATE') THEN 'T' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'REFERENCES') THEN 'R' END,
                      CASE WHEN has_table_privilege(%(r)s, %(t)s, 'TRIGGER') THEN 'X' END)
    """, {"r": role, "t": relation}).fetchone()
    assert row is not None
    return str(row[0]) or "-"


def test_every_relation_of_the_database_is_in_the_manifest(granted: str) -> None:
    """H-BD-05: a migration that adds a table, a view or a schema adds its line to the manifest of grants.sql in the same change - what
    the worker and the API may do with it is decided, not inherited. This is the check that turns CI red when it does not."""
    with psycopg.connect(granted) as conn:
        found = relations(conn)
        missing = unclassified(conn)
        suggestions = [f"'{name}  <class>  {effective(conn, 'predigol_worker', name)}  {effective(conn, 'predigol_api', name)}',"
                       for name in missing]
    assert not missing, ("relations without a line in the manifest of deploy/vps/db/grants.sql (SEG-008); add one each, with the "
                         "class and what the code really does with it - today they have:\n" + "\n".join(suggestions))
    stale = sorted(set(db_manifest.by_relation()) - set(found))
    assert not stale, f"lines of the manifest for relations the migrations no longer make: {stale}"


def test_each_role_can_do_exactly_what_its_line_says(granted: str) -> None:
    """H-BD-05: the manifest is applied last, on each relation and its partitions; nothing else gives a role more."""
    wrong: list[str] = []
    with psycopg.connect(granted) as conn:
        for line in db_manifest.lines():
            targets = [row[0] for row in conn.execute("""
                WITH RECURSIVE tree(oid) AS (SELECT %s::regclass::oid
                                             UNION ALL SELECT h.inhrelid FROM pg_inherits h JOIN tree ON h.inhparent = tree.oid)
                SELECT oid::regclass::text FROM tree
            """, (line.relation,)).fetchall()]
            for target in targets:
                for role in db_manifest.ROLES:
                    if (got := effective(conn, role, target)) != line.letters(role):
                        wrong.append(f"{target} {role}: {got}, the manifest says {line.letters(role)}")
    assert not wrong, "\n".join(wrong)


def test_a_relation_with_personal_data_is_classed_as_such(granted: str) -> None:
    """H-BD-05: a table with an account's id, an address, a phone or an IP is classed usuario, cliente or credencial - never futbol or
    interno, where the worker reads and deletes by default."""
    lines = db_manifest.by_relation()
    wrong: list[str] = []
    with psycopg.connect(granted) as conn:
        rows = conn.execute("""
            SELECT n.nspname || '.' || c.relname, a.attname FROM pg_attribute a
              JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE a.attnum > 0 AND NOT a.attisdropped AND c.relkind IN ('r', 'p', 'v', 'm', 'f') AND NOT c.relispartition
               AND n.nspname NOT IN ('pg_catalog', 'information_schema', 'pg_toast')
        """).fetchall()
    for relation, column in rows:
        line = lines.get(str(relation))
        if line is not None and db_manifest.PERSONAL.match(str(column)) and line.klass not in db_manifest.PERSONAL_CLASSES:
            wrong.append(f"{relation}.{column} is personal data and the relation is classed {line.klass}")
    assert not wrong, "\n".join(sorted(set(wrong)))


def test_the_worker_only_reads_a_view(granted: str) -> None:
    """An automatically updatable view writes its table with the OWNER's privileges: written through, it would get past the table's
    line (a view over picks.picks would delete picks)."""
    lines = db_manifest.by_relation()
    with psycopg.connect(granted) as conn:
        views = [name for name, kind in relations(conn).items() if kind in ("v", "m")]
        assert views
        for name in views:
            assert lines[name].worker in ("-", "r"), name
        conn.execute("SET ROLE predigol_worker")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("DELETE FROM core.coach_spells WHERE false")  # automatically updatable
        conn.rollback()


def test_an_unclassified_table_turns_the_check_red_and_draws_a_warning(granted: str) -> None:
    """What CI does with a migration that forgets its line: the table is found, and grants.sql says so when it runs."""
    warnings: list[str] = []
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.add_notice_handler(lambda d: warnings.append(f"{d.severity}: {d.message_primary}"))
        conn.execute("CREATE TABLE core.zz_unclassified (id bigserial PRIMARY KEY, user_id bigint)")
        try:
            assert unclassified(conn) == ["core.zz_unclassified"]
            conn.execute(GRANTS.read_text())
            assert any(w.startswith("WARNING") and "core.zz_unclassified is not in the manifest" in w for w in warnings), warnings
        finally:
            conn.execute("DROP TABLE core.zz_unclassified")
        assert unclassified(conn) == []


def test_a_new_schema_gives_the_worker_nothing(granted: str) -> None:
    """H-BD-05: the worker gets the schemas it works in, by name; a schema a later migration makes reaches it only through the
    manifest (the audit's example: a «billing» schema readable and deletable by the worker)."""
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("CREATE SCHEMA zz_billing")
        try:
            conn.execute("CREATE TABLE zz_billing.payouts (id bigserial PRIMARY KEY, v int)")
            conn.execute(GRANTS.read_text())
            assert can(conn, "predigol_api", "zz_billing.payouts", "SELECT")
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                assert not can(conn, "predigol_worker", "zz_billing.payouts", privilege), privilege
            assert conn.execute("SELECT has_sequence_privilege('predigol_worker', 'zz_billing.payouts_id_seq', 'USAGE')"
                                ).fetchone() == (False,)
        finally:
            conn.execute("DROP SCHEMA zz_billing CASCADE")


def test_no_guard_reads_the_maintenance_switch_itself(granted: str) -> None:
    """H-BD-01: a guard asks public.maintenance_switch_on (migration 0193), which counts the switch only for the owner. A guard a later
    migration writes with ``current_setting('fbi.<x>_maintenance')`` would give the worker its bypass back: this test names it."""
    with psycopg.connect(granted) as conn:
        readers = [str(r[0]) for r in conn.execute(r"""
            SELECT p.oid::regprocedure FROM pg_proc p
             WHERE p.prorettype = 'trigger'::regtype
               AND p.prosrc ~* 'current_setting\s*\(\s*''fbi\.[a-z_]+_maintenance'''
        """).fetchall()]
    # Only the guards (trigger functions) count: customer.forget_lifecycle and purge_lifecycle read the switch to put its previous
    # value back after setting it themselves (SEG-011); they are the owner's functions, not a guard that a reader could talk past.
        askers = conn.execute("SELECT count(*) FROM pg_proc WHERE prosrc LIKE '%public.maintenance_switch_on(%'").fetchone()
    assert readers == [], f"use public.maintenance_switch_on('fbi.<x>_maintenance', TG_RELID) in: {readers}"
    assert askers is not None and askers[0] >= 15


@contextmanager
def session_of(conn: psycopg.Connection, role: str) -> Iterator[None]:
    """The connection becomes a session OF the role - session_user, not only current_user, as the worker's and the API's own logins
    are on the server (a SET ROLE would leave the owner as the session's user)."""
    row = conn.execute("SELECT rolsuper FROM pg_roles WHERE rolname = session_user").fetchone()
    if not (row and row[0]):
        pytest.skip("SET SESSION AUTHORIZATION needs the cluster's superuser (CI's 'fbi' is one)")
    conn.execute(f"SET SESSION AUTHORIZATION {role}")
    conn.commit()  # a SET is undone by the transaction's rollback: committed, it holds for the session until RESET
    try:
        yield
    finally:
        conn.rollback()
        conn.execute("RESET SESSION AUTHORIZATION")
        conn.commit()


def test_the_maintenance_switch_counts_only_for_the_owner(granted: str) -> None:
    """H-BD-01, the audit's reproduction: the worker sets the switch and still cannot rewrite or delete an append-only row; the owner can."""
    report = "parlay-lab-report-v9999"
    with psycopg.connect(granted) as conn:
        conn.execute("INSERT INTO ai.parlay_lab_reports (rule_version, day, built_at, payload) "
                     "VALUES (%s, DATE '2001-01-01', now(), '{}')", (report,))
        conn.commit()
        try:
            with session_of(conn, "predigol_worker"):
                for sql in ("UPDATE ai.parlay_lab_reports SET payload = '{\"forged\": true}' WHERE rule_version = %s",
                            "DELETE FROM ai.parlay_lab_reports WHERE rule_version = %s"):
                    conn.execute("SET LOCAL fbi.ai_maintenance = 'on'")
                    with pytest.raises(psycopg.errors.CheckViolation):
                        conn.execute(sql, (report,))
                    conn.rollback()
        finally:
            conn.execute("SET LOCAL fbi.ai_maintenance = 'on'")
            assert conn.execute("DELETE FROM ai.parlay_lab_reports WHERE rule_version = %s", (report,)).rowcount == 1
            conn.commit()


def test_a_cascade_the_worker_sets_off_cannot_use_the_switch(granted: str) -> None:
    """H-BD-01: a cascade runs as the table's owner. Set off by the worker (switch on) into an append-only child, it is still refused;
    set off by the owner, it goes through."""
    with psycopg.connect(granted, autocommit=True) as conn:
        conn.execute("""
            CREATE TABLE core.zz_cascade_parent (id int PRIMARY KEY);
            CREATE TABLE ai.zz_cascade_child (id int PRIMARY KEY,
                                              parent int NOT NULL REFERENCES core.zz_cascade_parent ON DELETE CASCADE);
            CREATE TRIGGER zz_append_only BEFORE UPDATE OR DELETE ON ai.zz_cascade_child FOR EACH ROW EXECUTE FUNCTION ai.refuse_change();
            INSERT INTO core.zz_cascade_parent VALUES (1);
            INSERT INTO ai.zz_cascade_child VALUES (1, 1);
        """)
        conn.autocommit = False
        try:
            assert can(conn, "predigol_worker", "core.zz_cascade_parent", "DELETE"), "the parent is the worker's to delete"
            with session_of(conn, "predigol_worker"):
                conn.execute("SET LOCAL fbi.ai_maintenance = 'on'")
                with pytest.raises(psycopg.errors.CheckViolation):
                    conn.execute("DELETE FROM core.zz_cascade_parent WHERE id = 1")
            conn.execute("SET LOCAL fbi.ai_maintenance = 'on'")
            assert conn.execute("DELETE FROM core.zz_cascade_parent WHERE id = 1").rowcount == 1
            conn.commit()
        finally:
            conn.rollback()
            conn.autocommit = True
            conn.execute("DROP TABLE ai.zz_cascade_child; DROP TABLE core.zz_cascade_parent")


def _user(conn: psycopg.Connection, email: str, role: str = "USER") -> int:
    row = conn.execute("INSERT INTO auth.users (email, display_name, password_hash, role) VALUES "
                       "(%s, %s, '$argon2id$v=19$m=65536,t=3,p=4$cm9sZXM$cm9sZXM', %s) RETURNING id",
                       (email, email.split("@")[0], role)).fetchone()
    assert row is not None
    return int(row[0])


def _forget_users(conn: psycopg.Connection, ids: list[int], emails: list[str]) -> None:
    """The owner removes what a test made (the owner may: H-BD-01 and H-BD-03 bind the application, not the owner)."""
    conn.rollback()
    conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
    for table in ("customer.lifecycle_snapshots", "auth.sessions", "auth.account_tokens", "auth.recovery_codes"):
        conn.execute(f"DELETE FROM {table} WHERE user_id = ANY(%s)", (ids,))
    conn.execute("DELETE FROM auth.audit_events WHERE email = ANY(%s) OR actor_user_id = ANY(%s) OR target_user_id = ANY(%s)",
                 (emails, ids, ids))
    conn.execute("DELETE FROM auth.users WHERE id = ANY(%s)", (ids,))
    conn.commit()


def test_the_api_deletes_a_readers_states_only_through_the_owners_functions(granted: str) -> None:
    """H-BD-01 for the one switch the application used: the anonymisation (the API) and the retention (the messenger, SEG-023) of
    customer.lifecycle_snapshots run in functions of the owner; nobody else can delete a state, with or without the switch, and each one calls
    only its own function."""
    from fbi.customer import lifecycle

    email = "roles.lifecycle@example.org"
    with psycopg.connect(granted) as conn:
        uid = _user(conn, email)
        conn.execute("INSERT INTO customer.lifecycle_snapshots (user_id, day, state, reasons) VALUES "
                     "(%s, DATE '2020-01-01', 'invited', ARRAY['account_invited']), (%s, current_date, 'invited', ARRAY['account_invited'])",
                     (uid, uid))
        conn.commit()
        try:
            with session_of(conn, "predigol_api"):
                conn.execute("SET LOCAL fbi.customer_maintenance = 'on'")
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("DELETE FROM customer.lifecycle_snapshots WHERE user_id = %s", (uid,))
                conn.rollback()
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("SELECT customer.purge_lifecycle(DATE '2999-01-01')")
                conn.rollback()
            with session_of(conn, "predigol_messenger"):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("SELECT customer.forget_lifecycle(%s)", (uid,))
                conn.rollback()
                assert lifecycle.purge(conn, at=datetime.now(UTC), mode="on") == lifecycle.PurgeReport("on", 1)  # 2020's
                # the retention never takes a day younger than 730 days, whatever it is asked: today's stays
                assert conn.execute("SELECT customer.purge_lifecycle(DATE '2999-01-01')").fetchone() == (0,)
                conn.commit()
            with session_of(conn, "predigol_api"):
                assert lifecycle.forget(conn, uid) == 1
                conn.commit()
            assert scalar_count(conn, "SELECT count(*) FROM customer.lifecycle_snapshots WHERE user_id = %s", (uid,)) == 0
            with session_of(conn, "predigol_worker"), pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT customer.forget_lifecycle(%s)", (uid,))
        finally:
            _forget_users(conn, [uid], [email])


def scalar_count(conn: psycopg.Connection, sql: str, params: tuple[object, ...]) -> int:
    row = conn.execute(sql, params).fetchone()
    assert row is not None
    return int(row[0])


def test_the_api_cannot_rewrite_the_security_trail(granted: str) -> None:
    """H-BD-03, the audit's reproduction: as the API, a line of auth.audit_events is not deleted nor changed - only its address masked
    as the anonymisation does it, for the account it belongs to; an account and a role are not deleted."""
    email, other = "roles.trail@example.org", "roles.trail.other@example.org"
    with psycopg.connect(granted) as conn:
        uid, oid = _user(conn, email), _user(conn, other)
        conn.commit()
        try:
            with session_of(conn, "predigol_api"):
                row = conn.execute("INSERT INTO auth.audit_events (action, email, ip) VALUES ('login.failed', %s, '203.0.113.9') "
                                   "RETURNING id", (email,)).fetchone()
                assert row is not None
                conn.commit()
                event = row[0]
                for sql, error in (
                    ("DELETE FROM auth.audit_events WHERE id = %(e)s", psycopg.errors.InsufficientPrivilege),
                    ("UPDATE auth.audit_events SET ip = NULL WHERE id = %(e)s", psycopg.errors.InsufficientPrivilege),
                    ("UPDATE auth.audit_events SET email = 'someone@else.org' WHERE id = %(e)s", psycopg.errors.CheckViolation),
                    ("UPDATE auth.audit_events SET email = 'deleted-' || %(o)s || '@deleted.invalid' WHERE id = %(e)s",
                     psycopg.errors.CheckViolation),
                    ("DELETE FROM auth.users WHERE id = %(o)s", psycopg.errors.InsufficientPrivilege),
                    ("DELETE FROM auth.roles WHERE false", psycopg.errors.InsufficientPrivilege),
                ):
                    with pytest.raises(error):
                        conn.execute(sql, {"e": event, "o": oid})
                    conn.rollback()
                masked = f"deleted-{uid}@deleted.invalid"
                assert conn.execute("UPDATE auth.audit_events SET email = %s WHERE email = %s", (masked, email)).rowcount == 1
                conn.commit()
            assert conn.execute("SELECT email, ip FROM auth.audit_events WHERE id = %s", (event,)).fetchone() == (masked,
                                                                                                                 "203.0.113.9")
        finally:
            _forget_users(conn, [uid, oid], [email, other, f"deleted-{uid}@deleted.invalid"])


def test_the_api_turns_the_bell_of_a_followed_team_and_edits_nothing_else_of_it(granted: str) -> None:
    """SEG-019: the bell (fbi.customer.favorites.set_team_notify) answered 500 to every reader, because the API could not update the table and the
    tests of that route run as the owner. It may write that one column."""
    with psycopg.connect(granted) as conn:
        uid = _user(conn, "roles.bell@example.org")
        team = conn.execute("INSERT INTO core.teams (provider_team_id, name) VALUES (990777, 'Bell FC') RETURNING id").fetchone()
        assert team is not None
        conn.execute("INSERT INTO customer.favorites (user_id, kind, ref_id, team_id) VALUES (%s, 'team', %s, %s)", (uid, team[0], team[0]))
        conn.commit()
        try:
            with session_of(conn, "predigol_api"):
                done = conn.execute("UPDATE customer.favorites SET notify = false WHERE user_id = %s AND kind = 'team' AND ref_id = %s",
                                    (uid, team[0]))
                assert done.rowcount == 1
                conn.commit()
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    conn.execute("UPDATE customer.favorites SET created_at = now() WHERE user_id = %s", (uid,))
                conn.rollback()
            assert conn.execute("SELECT ref_id, notify FROM customer.favorites WHERE user_id = %s", (uid,)).fetchall() == [(team[0], False)]
        finally:
            conn.rollback()
            conn.execute("DELETE FROM customer.favorites WHERE user_id = %s", (uid,))
            conn.execute("DELETE FROM core.teams WHERE id = %s", (team[0],))
            conn.commit()
            _forget_users(conn, [uid], ["roles.bell@example.org"])


def test_the_anonymisation_still_works_as_the_api(granted: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """The narrower API (H-BD-01, H-BD-03) still anonymises an account end to end: its states of the day go, the trail is masked."""
    from fbi.auth import anonymize
    from tests.integration.signed_in import principal

    owner_email, gone_email = "roles.owner@example.org", "roles.gone@example.org"
    with psycopg.connect(granted) as conn:
        owner, gone = _user(conn, owner_email, "SUPER_ADMIN"), _user(conn, gone_email)
        conn.execute("INSERT INTO customer.lifecycle_snapshots (user_id, day, state, reasons) "
                     "VALUES (%s, current_date, 'invited', ARRAY['account_invited'])", (gone,))
        conn.execute("INSERT INTO auth.audit_events (action, email) VALUES ('login.failed', %s)", (gone_email,))
        conn.commit()

    @contextmanager
    def as_the_api() -> Iterator[psycopg.Connection]:
        with psycopg.connect(granted) as conn, session_of(conn, "predigol_api"):
            yield conn
            conn.commit()

    monkeypatch.setattr(anonymize, "write_connection", as_the_api)
    try:
        done = anonymize.anonymise(principal("SUPER_ADMIN", user_id=owner), gone, confirm=gone_email, ip=None)
        assert done.trail_rows == 1
        with psycopg.connect(granted) as conn:
            assert scalar_count(conn, "SELECT count(*) FROM customer.lifecycle_snapshots WHERE user_id = %s", (gone,)) == 0
            assert scalar_count(conn, "SELECT count(*) FROM auth.audit_events WHERE email = %s", (gone_email,)) == 0
            assert scalar_count(conn, "SELECT count(*) FROM auth.audit_events WHERE email = %s",
                                (f"deleted-{gone}@deleted.invalid",)) == 1
    finally:
        with psycopg.connect(granted) as conn:
            _forget_users(conn, [owner, gone], [owner_email, gone_email, f"deleted-{gone}@deleted.invalid"])


def test_a_script_of_the_lab_writes_nothing_and_its_gate_writes_what_it_costs(granted: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """SEG-037, the two sides with their own rights: the script of a session reads as predigol_readonly and asks through the gate; the gate, as the worker, leaves one row for
    each call, and the envelope of the LAB counts it as it counts any other."""
    from fbi.ai.config import AiSettings, TierModel
    from fbi.ai.lab_gate import Door, Gate
    from fbi.ai.providers.base import JsonRequest
    from fbi.ai.usage import call_json, lab_spent_month

    model = TierModel("anthropic", "claude-opus-5-5")
    settings = AiSettings(tiers={"analysis": model}, keys={"anthropic": "not-here"}, lab_keys={"anthropic": "not-here"}, monthly_budget=Decimal(185), daily_budget=Decimal(6),
                          lab_monthly_budget=Decimal(15), base_urls={"anthropic": "http://claude"})
    message = {"model": model.model, "stop_reason": "tool_use", "usage": {"input_tokens": 1000, "output_tokens": 1000},
               "content": [{"type": "tool_use", "id": "t1", "name": "submit", "input": {"word": "alfa"}}]}

    with psycopg.connect(granted) as conn:  # one transaction for the two sides, undone at the end: a row of the ledger cannot be deleted
        @contextmanager
        def as_the_worker() -> Iterator[psycopg.Connection]:
            conn.execute("SET ROLE predigol_worker")  # while the script waits for its answer
            yield conn
            conn.execute("SET ROLE predigol_readonly")

        started = datetime.now(UTC)
        gate = Gate(settings, started, Decimal(1), as_the_worker, httpx.MockTransport(lambda _: httpx.Response(200, json=message)))
        door = Door(tmp_path / "claude.sock", gate)
        threading.Thread(target=door.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

        def ask() -> Any:
            return call_json(conn, settings, tier="analysis", purpose="other", request=JsonRequest("s", "u", {"type": "object"}, "submit", max_tokens=2000), at=datetime.now(UTC),
                             prompt_version="t", input_hash="h", lab=True, transport=httpx.HTTPTransport(uds=str(door.server_address)))

        try:
            monkeypatch.setenv("FBI_AI_LEDGER", "gate")
            conn.execute("SET ROLE predigol_readonly")
            done = ask()
            assert done.error is None and done.result is not None and done.result.data == {"word": "alfa"} and done.usage_id == 0
            rows = conn.execute("SELECT scope, workspace, agent, cost_usd, status FROM ai.usage_scoped WHERE at >= %s", (started,)).fetchall()
            assert rows == [("lab", "PREDIGOL-LAB", "lab-gate", Decimal("0.024"), "ok")]
            assert lab_spent_month(conn, datetime.now(UTC)) >= Decimal("0.024")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("INSERT INTO ai.usage (at, purpose, tier, provider, model, status) VALUES (now(), 'other', 'bulk', 'x', 'x', 'ok')")
            gate.usd = Decimal("0.03")  # and what was spent before counts, whoever had asked for it
            assert ask().error == "over_budget"
        finally:
            conn.rollback()
            door.shutdown()
            door.server_close()
