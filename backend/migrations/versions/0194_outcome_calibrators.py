"""The calibrators fitted on every outcome and the owner's signature (IA-408, AD-B11): two append-only tables, and nothing else

WHY THIS EXISTS
---------------
``outcome-cal-v1`` (``fbi.research.outcome_cal``) calibrates the model's figure of a market and line with a ``platt`` fitted on every
outcome of every finished match, in a rolling window of 28 days. Its verdict comes from the preregistered protocol ``AD-B11``: on
16-dec-2026 it passed in total goals at 2.5 and both teams to score with no price at all, and in the highest scoring half (of the match
and of the away team). It does NOT go to ``intel.calibrators``: the readers of that table take the newest fit of a (market, model) of
ANY version as the best fit INVESTIGATION shows (``calibration.LATEST_FIT_SQL``), and they would read this one as one of theirs. It has
its own table, and its role its own record: nothing is promoted except by the owner's signature.

WHAT CHANGES
------------
- ``intel.outcome_calibrators``: one row per daily fit of a market and line - its parameters (intercept and slope per outcome it fits),
  the moment it knew (``known_at``, the start of the Bogotá day), the window and sample it was fitted on, the verdict of the protocol and
  the protocol's stamp. Append-only (``ai.refuse_change()``).
- ``intel.outcome_calibrator_signatures``: the owner's word on a market and line of a version - CHAMPION (its newest fit may calibrate
  that figure) or RETIRED - with who signed and the signature text. Append-only. The database refuses a CHAMPION for a market and line
  with no fit whose verdict is PASA (``intel.outcome_signature_needs_pass()``).

Nothing reads them to decide, publish or price; no reader of the product reads them until a later change, behind its own switch, does.
No data is written by the migration.

Downgrade: drops the two tables and the function.

Revision ID: 0194
Revises: 0193
"""

from alembic import op

revision = "0194"
down_revision = "0193"
branch_labels = None
depends_on = None

VERDICTS = ("PASA", "NO PASA", "PENDIENTE")
ROLES = ("CHAMPION", "RETIRED")


def _words(words: tuple[str, ...]) -> str:
    return ", ".join("'" + w.replace("'", "''") + "'" for w in words)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE intel.outcome_calibrators (
            id              BIGSERIAL     PRIMARY KEY,
            version         TEXT          NOT NULL CHECK (version ~ '^outcome-cal-v[0-9]+$'),
            branch          TEXT          NOT NULL CHECK (branch IN ('A', 'B')),
            source_version  TEXT          NOT NULL CHECK (length(btrim(source_version)) > 0),
            market_key      TEXT          NOT NULL REFERENCES market.markets(key),
            line            NUMERIC(6,2)  NOT NULL DEFAULT 0,
            method          TEXT          NOT NULL CHECK (method IN ('platt', 'platt-ovr')),
            params          JSONB         NOT NULL CHECK (jsonb_typeof(params) = 'object'),
            known_at        TIMESTAMPTZ   NOT NULL,
            fitted_at       TIMESTAMPTZ   NOT NULL,
            train_from      DATE,
            train_to        DATE,
            n_train         INTEGER       NOT NULL CHECK (n_train >= 0),
            days_train      INTEGER       NOT NULL CHECK (days_train >= 0),
            train_hash      TEXT          NOT NULL CHECK (length(train_hash) > 0),
            verdict         TEXT          NOT NULL CHECK (verdict IN ({_words(VERDICTS)})),
            protocol        JSONB         NOT NULL CHECK (protocol ? 'fingerprint'),
            code_version    TEXT,
            created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),
            UNIQUE (version, market_key, line, known_at),
            CHECK (fitted_at >= known_at),
            CHECK (train_to IS NULL OR train_from <= train_to)
        );
        CREATE INDEX intel_outcome_calibrators_market ON intel.outcome_calibrators (version, market_key, line, known_at DESC);
        COMMENT ON TABLE intel.outcome_calibrators IS
          'IA-408: outcome-cal-v1, the calibrator of the model''s figure of one market and line fitted on every outcome of every finished '
          'match of a rolling window of 28 days (only matches that kicked off at least 3 hours before known_at); verdict and protocol '
          'from the preregistered protocol AD-B11. Append-only. Its role is the newest row of intel.outcome_calibrator_signatures.';

        CREATE TABLE intel.outcome_calibrator_signatures (
            id          BIGSERIAL     PRIMARY KEY,
            version     TEXT          NOT NULL CHECK (version ~ '^outcome-cal-v[0-9]+$'),
            market_key  TEXT          NOT NULL REFERENCES market.markets(key),
            line        NUMERIC(6,2)  NOT NULL DEFAULT 0,
            role        TEXT          NOT NULL CHECK (role IN ({_words(ROLES)})),
            protocol    JSONB         NOT NULL CHECK (protocol ? 'fingerprint'),
            signed_by   TEXT          NOT NULL CHECK (length(signed_by) BETWEEN 2 AND 80),
            signature   TEXT          NOT NULL CHECK (length(signature) BETWEEN 10 AND 600),
            at          TIMESTAMPTZ   NOT NULL,
            created_at  TIMESTAMPTZ   NOT NULL DEFAULT now()
        );
        CREATE INDEX intel_outcome_calibrator_signatures_market
            ON intel.outcome_calibrator_signatures (version, market_key, line, at DESC);
        COMMENT ON TABLE intel.outcome_calibrator_signatures IS
          'IA-408: the owner''s signature on a market and line of outcome-cal: CHAMPION (its newest fit known at a moment may calibrate '
          'that figure) or RETIRED. Append-only; a CHAMPION needs a fit with the verdict PASA (outcome_signature_needs_pass).';

        CREATE FUNCTION intel.outcome_signature_needs_pass() RETURNS trigger LANGUAGE plpgsql AS $fn$
        BEGIN
            IF NEW.role = 'CHAMPION' AND NOT EXISTS (
                SELECT 1 FROM intel.outcome_calibrators c
                 WHERE c.version = NEW.version AND c.market_key = NEW.market_key AND c.line = NEW.line AND c.verdict = 'PASA') THEN
                RAISE EXCEPTION 'an outcome calibrator becomes CHAMPION only with the verdict PASA of its protocol';
            END IF;
            RETURN NEW;
        END
        $fn$;
    """)
    op.execute("CREATE TRIGGER outcome_calibrators_append_only BEFORE UPDATE OR DELETE ON intel.outcome_calibrators "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")
    op.execute("CREATE TRIGGER outcome_calibrator_signatures_append_only BEFORE UPDATE OR DELETE ON intel.outcome_calibrator_signatures "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")
    op.execute("CREATE TRIGGER outcome_calibrator_signatures_pass BEFORE INSERT ON intel.outcome_calibrator_signatures "
               "FOR EACH ROW EXECUTE FUNCTION intel.outcome_signature_needs_pass()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS intel.outcome_calibrator_signatures")
    op.execute("DROP TABLE IF EXISTS intel.outcome_calibrators")
    op.execute("DROP FUNCTION IF EXISTS intel.outcome_signature_needs_pass()")
