"""the prices of the prediction markets and the exchanges, in shadow (IA-591)

WHY THIS EXISTS
---------------
The owner asked on 26 Dec 2026 to connect the prediction markets (Kalshi, Polymarket and the ones like them) to the system. Before a reader sees a price
of theirs it has to be known whether they say more than the houses and than PrediGol's own forecast, and for that they have to be gathered: once a day,
through The Odds API, in tables of their own. ``market.odds_snapshots`` is what the page, the picks and the parlays read; none of these goes there.

market.prediction_reads
-----------------------
One row per call - a competition on a day -: when, how it ended, what it cost of the month's credits (their sum is the budget the next call is held to),
how many matches it brought, how many are matches of PrediGol, and the names of the ones that are not.

market.prediction_quotes
------------------------
One row per match and venue of a read: the three prices of the result at ninety minutes, the kind of venue (a prediction market, an exchange, or the
house of reference) and when the venue gave them. ``fixture_id`` is empty for a match PrediGol does not have by those names.

Additive only: two new tables in ``market``, append-only by trigger as the others of Intelligence are, with a foreign key to ``core.fixtures``. No row
written, no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` (the worker writes, the API reads: nothing of a reader does). Downgrade drops
them only while they are empty.

Revision ID: 0205
Revises: 0204
"""

from __future__ import annotations

from alembic import op

revision = "0205"
down_revision = "0204"
branch_labels = None
depends_on = None

TABLES = ("market.prediction_quotes", "market.prediction_reads")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE market.prediction_reads (
            id         BIGSERIAL    PRIMARY KEY,
            read_at    TIMESTAMPTZ  NOT NULL,
            sport_key  TEXT         NOT NULL CHECK (sport_key ~ '^soccer_[a-z0-9_]+$'),
            status     TEXT         NOT NULL CHECK (status IN ('ok', 'failed', 'refused')),
            credits    SMALLINT     NOT NULL CHECK (credits >= 0),
            remaining  INTEGER,
            events     INTEGER      NOT NULL CHECK (events >= 0),
            matched    INTEGER      NOT NULL CHECK (matched BETWEEN 0 AND events),
            unmatched  JSONB        NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(unmatched) = 'array'),
            error      TEXT         CHECK (length(error) <= 200),
            created_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
            UNIQUE (read_at, sport_key),
            CHECK ((status = 'ok') = (error IS NULL))
        );
        COMMENT ON TABLE market.prediction_reads IS
          'IA-591: each call that asked The Odds API for the prices of the prediction markets and the exchanges: a competition on a day, how it ended, what '
          'it cost of the month''s credits and which of its matches PrediGol does not have by those names. Append-only. No reader sees it.';

        CREATE TABLE market.prediction_quotes (
            id          BIGSERIAL     PRIMARY KEY,
            read_id     BIGINT        NOT NULL REFERENCES market.prediction_reads(id),
            fixture_id  BIGINT        REFERENCES core.fixtures(id),
            event_id    TEXT          NOT NULL CHECK (length(event_id) BETWEEN 1 AND 80),
            commence_at TIMESTAMPTZ   NOT NULL,
            home_name   TEXT          NOT NULL,
            away_name   TEXT          NOT NULL,
            venue       TEXT          NOT NULL CHECK (venue ~ '^[a-z0-9_]+$'),
            venue_kind  TEXT          NOT NULL CHECK (venue_kind IN ('prediction', 'exchange', 'reference')),
            home        NUMERIC(9,3)  NOT NULL CHECK (home > 1),
            draw        NUMERIC(9,3)  NOT NULL CHECK (draw > 1),
            away        NUMERIC(9,3)  NOT NULL CHECK (away > 1),
            quoted_at   TIMESTAMPTZ,
            UNIQUE (read_id, event_id, venue)
        );
        CREATE INDEX prediction_quotes_fixture ON market.prediction_quotes (fixture_id, read_id) WHERE fixture_id IS NOT NULL;
        COMMENT ON TABLE market.prediction_quotes IS
          'IA-591: the 1X2 at ninety minutes of a match in a prediction market or an exchange, as one read brought it (market.prediction_reads). In shadow: '
          'no page, no pick and no parlay reads it. Append-only.';
    """)
    for table in TABLES:
        op.execute(f"CREATE TRIGGER {table.split('.')[1]}_append_only BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: empty tables are dropped; one with rows stops the downgrade (the code goes back, the tables stay).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        "  IF to_regclass('market.prediction_reads') IS NOT NULL THEN\n"
        "    IF EXISTS (SELECT 1 FROM market.prediction_reads) THEN\n"
        "      RAISE EXCEPTION '0205 downgrade refused: market.prediction_reads holds reads (IA-591); the tables stay';\n"
        "    END IF;\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table}")
