"""how a season ends, as of each day: what the matches left say of every club of a table (IA-696)

WHY THIS EXISTS
---------------
The owner's yes of 31-dic-2026 to «Cómo termina la temporada». The scenarios engine already plays out the matches left of every season it reads, every hour, and kept of it
only the share of each objective inside a private reading (``intel.scenario_readings``). A page needs more - every zone of the regulation and every place, between which
points, and the same with each result of the next match -, and the same on each day gone by, to draw the line of the season.

intel.season_outlooks   one row a reading that played a season out: what was known at ``as_of`` and the figures of every table that can have them (``content.tables``), with the
                        ones that cannot and why (``content.without``). The newest ``as_of`` of a season is the one of now; the newest of each day is its line.
                        ``rebuilt``: a past day worked out later, with the results of that day and nothing after. ``sims``: the seasons played out, 0 when nothing was left
                        to play. Append-only.

Additive only: one new table. No row written, no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` (the worker writes, the API reads).
Downgrade drops it only while it is empty.

Revision ID: 0221
Revises: 0219
"""

from __future__ import annotations

from alembic import op

revision = "0221"
down_revision = "0219"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.season_outlooks (
            id                     BIGSERIAL    PRIMARY KEY,
            competition_season_id  BIGINT       NOT NULL REFERENCES core.competition_seasons(id),
            league_id              INTEGER      NOT NULL,
            season                 INTEGER      NOT NULL,
            as_of                  TIMESTAMPTZ  NOT NULL,
            made_at                TIMESTAMPTZ  NOT NULL DEFAULT now(),
            rebuilt                BOOLEAN      NOT NULL,
            version                TEXT         NOT NULL CHECK (version ~ '^season-outlook-v[0-9]+$'),
            model                  TEXT         NOT NULL CHECK (model ~ '^season-strengths-v[0-9]+$'),
            sims                   INTEGER      NOT NULL CHECK (sims >= 0),
            input_hash             TEXT         NOT NULL CHECK (input_hash ~ '^[0-9a-f]{64}$'),
            content                JSONB        NOT NULL CHECK (jsonb_typeof(content->'tables') = 'array' AND content->'tables' <> '[]'::jsonb),
            code_version           TEXT,
            CONSTRAINT season_outlooks_known_before_made CHECK (as_of <= made_at + interval '5 minutes')
        );
        CREATE INDEX season_outlooks_newest ON intel.season_outlooks (competition_season_id, as_of DESC, id DESC);
        COMMENT ON TABLE intel.season_outlooks IS
          'IA-696: how each season ends as of a moment - of every club, in how many of a hundred seasons played out from there it ends in each zone and each place, between which '
          'points, and the same with each result of its next match. rebuilt: a past day worked out later with the results of that day. Append-only.';
        CREATE TRIGGER season_outlooks_append_only BEFORE UPDATE OR DELETE ON intel.season_outlooks FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was said: an empty table is dropped; one with rows stops the downgrade (the code goes back, the table stays).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        "  IF EXISTS (SELECT 1 FROM intel.season_outlooks) THEN\n"
        "    RAISE EXCEPTION '0221 downgrade refused: intel.season_outlooks holds rows (IA-696); the table stays';\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute("DROP TABLE IF EXISTS intel.season_outlooks")
