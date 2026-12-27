"""what each man who starts a match will do in it, in shadow (IA-584)

WHY THIS EXISTS
---------------
The owner's sixth axis asks for the markets of the players «únicamente con datos y alineaciones suficientes». Measured on 115,807 starts already played, the
count of a side in its match times the part of it that a man takes times his minutes says well whether a man of the official sheet scores, gives an assist, has
shots on target, commits fouls or sees a card (``fbi.familylevel.starters``). Before a reader sees one of those figures the owner decides (n.º 7), and until he
does they are kept here with the moment they were said, to be set against what happened.

intel.starter_forecasts
-----------------------
One row per man who starts, count and moment: what his side was said to count and by which version, his part of it, the minutes he plays when he starts, the mean
those three give, and the chance of passing each line after the correction of the week (``model_version_id`` says which). ``intel.player_forecasts`` keeps what
another engine says at two fixed moments, one row a line, with the chance that a man starts in it; here every man has started, and a match is said again when
its sheet is corrected.

Additive only: a new table, append-only by trigger as the others of Intelligence are, with foreign keys to the match, the team and the version. No row written,
no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` (the worker writes, the API reads). Downgrade drops it only while it is empty.

Revision ID: 0206
Revises: 0205
"""

from __future__ import annotations

from alembic import op

revision = "0206"
down_revision = "0205"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.starter_forecasts (
            id                 BIGSERIAL     PRIMARY KEY,
            fixture_id         BIGINT        NOT NULL REFERENCES core.fixtures(id),
            team_id            BIGINT        NOT NULL REFERENCES core.teams(id),
            side               TEXT          NOT NULL CHECK (side IN ('home', 'away')),
            provider_player_id INTEGER       NOT NULL CHECK (provider_player_id > 0),
            position           TEXT          NOT NULL CHECK (position IN ('G', 'D', 'M', 'F', '?')),
            stat               TEXT          NOT NULL CHECK (stat IN ('goals', 'assists', 'shots_on', 'fouls', 'cards')),
            known_at           TIMESTAMPTZ   NOT NULL,
            kickoff_at         TIMESTAMPTZ   NOT NULL,
            side_mean          NUMERIC(8,4)  NOT NULL CHECK (side_mean > 0),
            part               NUMERIC(7,6)  NOT NULL CHECK (part >= 0 AND part <= 1),
            minutes            NUMERIC(5,1)  NOT NULL CHECK (minutes > 0 AND minutes <= 130),
            mean               NUMERIC(9,5)  NOT NULL CHECK (mean >= 0),
            p_over             JSONB         NOT NULL CHECK (jsonb_typeof(p_over) = 'object' AND p_over <> '{}'::jsonb),
            past_matches       SMALLINT      NOT NULL CHECK (past_matches >= 0),
            side_version       TEXT          NOT NULL,
            version            TEXT          NOT NULL CHECK (version ~ '^starters-v[0-9]+$'),
            model_version_id   BIGINT        NOT NULL REFERENCES models.model_versions(id),
            input_hash         TEXT          NOT NULL CHECK (input_hash ~ '^[0-9a-f]{64}$'),
            code_version       TEXT          NOT NULL,
            created_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
            CONSTRAINT starter_forecasts_before_kickoff CHECK (known_at < kickoff_at),
            CONSTRAINT starter_forecasts_once UNIQUE (fixture_id, provider_player_id, stat, version, known_at)
        );
        CREATE INDEX starter_forecasts_kickoff ON intel.starter_forecasts (kickoff_at);
        COMMENT ON TABLE intel.starter_forecasts IS
          'IA-584: what each man of the official sheet is said to do when he starts (a goal, an assist, shots on target, fouls, a card): the count of his side '
          'in the match x his part of it x his minutes, corrected every week. In shadow (FBI_FAMILY_STARTERS): no page, no pick and no parlay reads it. '
          'Append-only.';
    """)
    op.execute("CREATE TRIGGER starter_forecasts_append_only BEFORE UPDATE OR DELETE ON intel.starter_forecasts FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: an empty table is dropped; one with rows stops the downgrade (the code goes back, the table stays).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        "  IF to_regclass('intel.starter_forecasts') IS NOT NULL THEN\n"
        "    IF EXISTS (SELECT 1 FROM intel.starter_forecasts) THEN\n"
        "      RAISE EXCEPTION '0206 downgrade refused: intel.starter_forecasts holds forecasts (IA-584); the table stays';\n"
        "    END IF;\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute("DROP TABLE IF EXISTS intel.starter_forecasts")
