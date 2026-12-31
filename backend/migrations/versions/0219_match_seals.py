"""the seal of a match, its account, the sheet of a club and the Monday report: what the learning from every match is made of (IA-668)

WHY THIS EXISTS
---------------
The owner's eighth axis, approved whole on 31-dic-2026: «1. Registre el pronóstico antes del partido. 2. Congele su versión y datos disponibles. 3. Espere al
resultado oficial. 4. Liquide cada mercado correctamente. 5. Compare predicción y realidad…» Of what a page says only three markets were kept as they stood before
the match, the rest was worked out again afterwards; and what a match left was written nowhere as one thing.

intel.match_seals       everything the page of a match said at the last look before its kick-off, one row a match and kick-off. It is written over while the match has not
                        started and NEVER afterwards: the trigger refuses it by the clock of the database, whoever asks, and refuses a deletion always.
intel.match_accounts    what happened in it beside what the seal said: a provisional one about an hour after the end, the firm one on the next day, and a corrected one
                        when what the provider says of the match changes later. Each is a row of its own and ``changes`` says what is not as in the one before: append-only.
intel.match_account_looks   when each finished match was last looked at for its account, whatever came of it: what keeps a pass from asking again for what has not changed.
intel.club_sheets       the memory of a club in a competition and a season, made again when a match of it ends. Written over: it is worked out of matches that stay where they
                        are, as of any day.
intel.learning_reports  the report of each Monday, five conclusions at most (the table refuses a sixth). Append-only.

Additive only: five new tables, one function. No row written, no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` (the worker writes, the API reads).
Downgrade drops them only while they are empty.

Revision ID: 0219
Revises: 0215
"""

from __future__ import annotations

from alembic import op

revision = "0219"
down_revision = "0215"
branch_labels = None
depends_on = None

KEPT = ("match_accounts", "learning_reports", "match_seals")
"""In the order they can be dropped: an account points at its seal."""
TABLES = ("club_sheets", "match_account_looks", *KEPT)
APPEND_ONLY = ("match_accounts", "learning_reports")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.match_seals (
            id              BIGSERIAL    PRIMARY KEY,
            fixture_id      BIGINT       NOT NULL REFERENCES core.fixtures(id),
            kickoff_at      TIMESTAMPTZ  NOT NULL,
            first_sealed_at TIMESTAMPTZ  NOT NULL,
            sealed_at       TIMESTAMPTZ  NOT NULL,
            looks           SMALLINT     NOT NULL DEFAULT 1 CHECK (looks > 0),
            version         TEXT         NOT NULL CHECK (version ~ '^seal-v[0-9]+$'),
            complete        BOOLEAN      NOT NULL,
            content         JSONB        NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            digest          TEXT         NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
            code_version    TEXT         NOT NULL,
            created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT match_seals_before_kickoff CHECK (sealed_at < kickoff_at AND first_sealed_at <= sealed_at),
            CONSTRAINT match_seals_once UNIQUE (fixture_id, kickoff_at)
        );
        CREATE INDEX match_seals_kickoff ON intel.match_seals (kickoff_at);
        COMMENT ON TABLE intel.match_seals IS
          'IA-668: everything the page of a match said at the last look before its kick-off - the figure beside every price, the reading, the picks, the chronicle, who '
          'was out, the line-ups -, with the version of each account. Written over until the kick-off and never after it (trigger). Never deleted.';

        CREATE FUNCTION intel.refuse_after_kickoff() RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                RAISE EXCEPTION '%.% is never deleted: a seal is the evidence of what was said before a match', TG_TABLE_SCHEMA, TG_TABLE_NAME
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            IF clock_timestamp() >= OLD.kickoff_at THEN
                RAISE EXCEPTION '%.%: the seal of match % is not touched once its kick-off has passed', TG_TABLE_SCHEMA, TG_TABLE_NAME, OLD.fixture_id
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            IF NEW.id <> OLD.id OR NEW.fixture_id <> OLD.fixture_id OR NEW.kickoff_at <> OLD.kickoff_at OR NEW.first_sealed_at <> OLD.first_sealed_at THEN
                RAISE EXCEPTION '%.%: a seal does not change of match', TG_TABLE_SCHEMA, TG_TABLE_NAME USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            RETURN NEW;
        END
        $fn$;
        CREATE TRIGGER match_seals_until_kickoff BEFORE UPDATE OR DELETE ON intel.match_seals FOR EACH ROW EXECUTE FUNCTION intel.refuse_after_kickoff();

        CREATE TABLE intel.match_accounts (
            id           BIGSERIAL    PRIMARY KEY,
            fixture_id   BIGINT       NOT NULL REFERENCES core.fixtures(id),
            kickoff_at   TIMESTAMPTZ  NOT NULL,
            stage        TEXT         NOT NULL CHECK (stage IN ('provisional', 'firme', 'corregida')),
            version      TEXT         NOT NULL CHECK (version ~ '^account-v[0-9]+$'),
            seal_id      BIGINT       REFERENCES intel.match_seals(id),
            made_at      TIMESTAMPTZ  NOT NULL,
            data_at      TIMESTAMPTZ  NOT NULL,
            unexpected   BOOLEAN,
            least_p      NUMERIC(7,6) CHECK (least_p >= 0 AND least_p <= 1),
            content      JSONB        NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            changes      JSONB        NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(changes) = 'array'),
            digest       TEXT         NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
            code_version TEXT         NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT match_accounts_after_kickoff CHECK (made_at > kickoff_at),
            CONSTRAINT match_accounts_judged_with_a_figure CHECK ((unexpected IS NULL) = (least_p IS NULL))
        );
        CREATE UNIQUE INDEX match_accounts_once ON intel.match_accounts (fixture_id, kickoff_at, version, stage) WHERE stage <> 'corregida';
        CREATE INDEX match_accounts_latest ON intel.match_accounts (fixture_id, made_at DESC, id DESC);
        CREATE INDEX match_accounts_kickoff ON intel.match_accounts (kickoff_at);
        COMMENT ON TABLE intel.match_accounts IS
          'IA-668: the account of a match once it is over: what happened, line by line what the seal said of it, the chronicle and the picks, who played, and whether it '
          'was unexpected (something came true that the page gave one time in five or less: least_p). Null unexpected: nothing was said of it before. Facts and '
          'hypotheses apart, and no sentence says why a match ended so. Append-only.';

        CREATE TABLE intel.match_account_looks (
            fixture_id  BIGINT       PRIMARY KEY REFERENCES core.fixtures(id),
            kickoff_at  TIMESTAMPTZ  NOT NULL,
            looked_at   TIMESTAMPTZ  NOT NULL,
            looks       INTEGER      NOT NULL DEFAULT 1 CHECK (looks > 0),
            error       TEXT,
            CONSTRAINT match_account_looks_after_kickoff CHECK (looked_at > kickoff_at)
        );
        COMMENT ON TABLE intel.match_account_looks IS
          'IA-672: when a finished match was last looked at for its account, whether or not it left one, and why not when it could not be read (error). Written over: it says '
          'when to look again and nothing else.';

        CREATE TABLE intel.club_sheets (
            team_id        BIGINT      NOT NULL REFERENCES core.teams(id),
            competition_id BIGINT      NOT NULL REFERENCES core.competitions(id),
            season         INTEGER     NOT NULL,
            version        TEXT        NOT NULL CHECK (version ~ '^club-sheet-v[0-9]+$'),
            as_of          TIMESTAMPTZ NOT NULL,
            made_at        TIMESTAMPTZ NOT NULL,
            matches        INTEGER     NOT NULL CHECK (matches >= 0),
            content        JSONB       NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            digest         TEXT        NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
            code_version   TEXT        NOT NULL,
            PRIMARY KEY (team_id, competition_id, season, version)
        );
        COMMENT ON TABLE intel.club_sheets IS
          'IA-668: the memory of a club in a competition and a season, line by line with its sample, what is usual in its league and whether it is a tendency, a hint or '
          'has no sample. As of as_of. Written over: every line is worked out of matches that stay where they are. It moves no probability.';

        CREATE TABLE intel.learning_reports (
            id           BIGSERIAL    PRIMARY KEY,
            week         DATE         NOT NULL CHECK (extract(isodow FROM week) = 1),
            version      TEXT         NOT NULL CHECK (version ~ '^learning-report-v[0-9]+$'),
            since        TIMESTAMPTZ  NOT NULL,
            until        TIMESTAMPTZ  NOT NULL,
            made_at      TIMESTAMPTZ  NOT NULL,
            conclusions  SMALLINT     NOT NULL CHECK (conclusions BETWEEN 0 AND 5),
            content      JSONB        NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            digest       TEXT         NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
            code_version TEXT         NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT learning_reports_window CHECK (since < until AND until <= made_at),
            CONSTRAINT learning_reports_once UNIQUE (week, version)
        );
        COMMENT ON TABLE intel.learning_reports IS
          'IA-668: what the matches of a week left, told to the owner on its Monday: five conclusions at most, each with its sample and the rung of the ladder it is on. '
          'Append-only.';
    """)
    for table in APPEND_ONLY:
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON intel.{table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: empty tables are dropped; one with rows stops the downgrade (the code goes back, the tables stay).
    for table in KEPT:
        op.execute(
            "DO $refuse$\nBEGIN\n"
            f"  IF to_regclass('intel.{table}') IS NOT NULL THEN\n"
            f"    IF EXISTS (SELECT 1 FROM intel.{table}) THEN\n"
            f"      RAISE EXCEPTION '0219 downgrade refused: intel.{table} holds rows (IA-668); the tables stay';\n"
            "    END IF;\n"
            "  END IF;\n"
            "END\n$refuse$"
        )
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS intel.{table}")
    op.execute("DROP FUNCTION IF EXISTS intel.refuse_after_kickoff()")
