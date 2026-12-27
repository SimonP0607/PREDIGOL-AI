"""the prices of the exchanges, read straight from them, beside our matches (IA-603)

WHY THIS EXISTS
---------------
The owner decided on 27 Dec 2026 to connect Kalshi, Polymarket and Smarkets directly. What people pay each other there is not a house's price, and
``market.odds_snapshots`` is what the page's houses, the picks and the parlays read: these have tables of their own.

market.exchange_matches
-----------------------
The matches each exchange has, as it names them, and which of ours each one is (``how`` says by what). One row a match of theirs, brought up to date every time
it is seen. ``asks`` holds the ids its prices are asked by.

market.exchange_book
--------------------
The last reading of one of our matches at an exchange, whole: every selection with what is asked, what is bid and how much can be paid (``body``), its main markets
apart (``main``), and how far its result is from the houses' (``apart``). One row a match and exchange, written over; after the kick-off nobody writes it, so what
stays is the last price before the match.

market.exchange_prices
----------------------
The main markets each time they moved a cent: the result, three lines of goals, both teams to score and the handicaps up to a goal and a half. Append only.

market.exchange_reads
---------------------
A row a pass and exchange: how it ended, how many matches it found, placed and read, the competitions nobody has mapped and the matches of a league we follow that
are not one of ours by those names. Append only.

Additive only: four new tables in ``market`` with foreign keys to ``core.fixtures``. No row written, no existing table changed. Privileges:
``deploy/vps/db/grants.sql`` (the worker writes, the API reads). Downgrade drops them only while they are empty.

Revision ID: 0207
Revises: 0206
"""

from __future__ import annotations

from alembic import op

revision = "0207"
down_revision = "0206"
branch_labels = None
depends_on = None

TABLES = ("market.exchange_reads", "market.exchange_prices", "market.exchange_book", "market.exchange_matches")
APPEND_ONLY = ("market.exchange_reads", "market.exchange_prices")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE market.exchange_matches (
            exchange      TEXT         NOT NULL CHECK (exchange IN ('kalshi', 'polymarket', 'smarkets')),
            ref           TEXT         NOT NULL CHECK (length(ref) BETWEEN 1 AND 120),
            fixture_id    BIGINT       REFERENCES core.fixtures(id),
            how           TEXT         CHECK (how IN ('names', 'half', 'moved')),
            competition   TEXT         NOT NULL,
            home_name     TEXT         NOT NULL,
            away_name     TEXT         NOT NULL,
            starts_at     TIMESTAMPTZ  NOT NULL,
            asks          JSONB        NOT NULL CHECK (jsonb_typeof(asks) = 'object'),
            seen_at       TIMESTAMPTZ  NOT NULL,
            first_seen_at TIMESTAMPTZ  NOT NULL DEFAULT now(),
            PRIMARY KEY (exchange, ref),
            CHECK ((fixture_id IS NULL) = (how IS NULL))
        );
        CREATE INDEX exchange_matches_fixture ON market.exchange_matches (fixture_id, exchange) WHERE fixture_id IS NOT NULL;
        COMMENT ON TABLE market.exchange_matches IS
          'IA-603: the matches Kalshi, Polymarket and Smarkets have, as each names them, and which of ours each one is (fbi.ingestion.exchanges.find). '
          'fixture_id empty: none of ours by those names, or a league that is not followed. Brought up to date each time it is seen.';

        CREATE TABLE market.exchange_book (
            fixture_id  BIGINT        NOT NULL REFERENCES core.fixtures(id),
            exchange    TEXT          NOT NULL CHECK (exchange IN ('kalshi', 'polymarket', 'smarkets')),
            ref         TEXT          NOT NULL,
            kickoff_at  TIMESTAMPTZ   NOT NULL,
            read_at     TIMESTAMPTZ   NOT NULL,
            prices      INTEGER       NOT NULL CHECK (prices >= 0),
            apart       NUMERIC(5,4)  CHECK (apart BETWEEN 0 AND 1),
            main        JSONB         NOT NULL CHECK (jsonb_typeof(main) = 'object'),
            body        JSONB         NOT NULL CHECK (jsonb_typeof(body) = 'object'),
            PRIMARY KEY (fixture_id, exchange),
            CONSTRAINT exchange_book_before_kickoff CHECK (read_at < kickoff_at)
        );
        COMMENT ON TABLE market.exchange_book IS
          'IA-603: the last reading of a match at an exchange, before its kick-off: every selection with the ask, the bid and what can be paid (body, the shape in '
          'fbi.providers.exchanges.base.packed), the main markets apart (main) and how far its result is from the houses'' (apart). Written over by each reading.';

        CREATE TABLE market.exchange_prices (
            id          BIGSERIAL    PRIMARY KEY,
            fixture_id  BIGINT       NOT NULL REFERENCES core.fixtures(id),
            exchange    TEXT         NOT NULL CHECK (exchange IN ('kalshi', 'polymarket', 'smarkets')),
            read_at     TIMESTAMPTZ  NOT NULL,
            kickoff_at  TIMESTAMPTZ  NOT NULL,
            main        JSONB        NOT NULL CHECK (jsonb_typeof(main) = 'object'),
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
            UNIQUE (fixture_id, exchange, read_at),
            CONSTRAINT exchange_prices_before_kickoff CHECK (read_at < kickoff_at)
        );
        COMMENT ON TABLE market.exchange_prices IS
          'IA-603: the main markets of a match at an exchange each time one of them moved a cent: «market|line|selection» -> [ask, bid], chances from 0 to 1. '
          'Append-only: it is what the exchanges are measured with, beside the houses and what happened.';

        CREATE TABLE market.exchange_reads (
            id          BIGSERIAL    PRIMARY KEY,
            exchange    TEXT         NOT NULL CHECK (exchange IN ('kalshi', 'polymarket', 'smarkets')),
            at          TIMESTAMPTZ  NOT NULL,
            status      TEXT         NOT NULL CHECK (status IN ('ok', 'failed', 'refused')),
            looked      BOOLEAN      NOT NULL,
            calls       INTEGER      NOT NULL CHECK (calls >= 0),
            found       INTEGER      NOT NULL CHECK (found >= 0),
            placed      INTEGER      NOT NULL CHECK (placed >= 0),
            read        INTEGER      NOT NULL CHECK (read >= 0),
            prices      INTEGER      NOT NULL CHECK (prices >= 0),
            waiting     INTEGER      NOT NULL CHECK (waiting >= 0),
            unknown     JSONB        NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(unknown) = 'object'),
            unplaced    JSONB        NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(unplaced) = 'array'),
            error       TEXT         CHECK (length(error) <= 200),
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CHECK ((status = 'ok') = (error IS NULL))
        );
        CREATE INDEX exchange_reads_looked ON market.exchange_reads (exchange, at DESC) WHERE looked;
        COMMENT ON TABLE market.exchange_reads IS
          'IA-603: a row a pass and exchange: how it ended, the matches found, placed and read, the competitions nobody has mapped (unknown) and the matches that are '
          'not one of ours by those names (unplaced). Append-only.';
    """)
    for table in APPEND_ONLY:
        op.execute(f"CREATE TRIGGER {table.split('.')[1]}_append_only BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: empty tables are dropped; one with rows stops the downgrade (the code goes back, the tables stay).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        "  IF to_regclass('market.exchange_prices') IS NOT NULL THEN\n"
        "    IF EXISTS (SELECT 1 FROM market.exchange_prices) THEN\n"
        "      RAISE EXCEPTION '0207 downgrade refused: market.exchange_prices holds prices (IA-603); the tables stay';\n"
        "    END IF;\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {table}")
