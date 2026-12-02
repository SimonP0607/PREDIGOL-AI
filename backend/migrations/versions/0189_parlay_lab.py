"""The permanent parlay laboratory (IA-257, owner's brief of 2 Dec 2026): four append-only tables in the ``ai`` schema.

WHY THIS EXISTS
---------------
The product's parlays are few (19 built in 30 days) and a handful of observations cannot say what combines well. The laboratory registers, every
day, many candidate combinations - 2 to 5 legs, several bands of odds, one match or several - exactly as they were when drawn, settles them after
the matches and measures them, so patterns can be studied on a sample instead of guessed. It is internal and in shadow: nothing here is published or
recommended, no money is involved, and the "return" it computes is per nominal unit and hypothetical.

WHAT CHANGES
------------
- ``ai.parlay_lab_waves``: one row per generation wave (``UNIQUE (rule_version, day, slot)``): the pool it drew from, the budgets, the seed, how many
  combinations, how long it took, why it stopped.
- ``ai.parlay_lab_combos``: one row per combination (``UNIQUE (rule_version, combo_key)``; the key is a hash of the legs and their odds, so the same
  combination is never registered twice and a new price is a new combination): legs, structure, scope, band of combined odds, odds, the joint probability
  and how it was obtained (``product_independent``: an assumption; ``not_computed``: legs that depend on each other), whether it is ``eligible`` under
  the product's structural rules or exploratory (with the reasons), the dependence by pair and the stratum it filled.
- ``ai.parlay_lab_legs``: the legs as they were (odds, probabilities, number of bookmakers, price time). ``known_at`` < ``kickoff_at``: a leg drawn
  after its match began cannot exist.
- ``ai.parlay_lab_settlements``: one row per combination once every leg has a final result, with the outcome and the hypothetical profit per unit.

All four refuse UPDATE and DELETE (``ai.refuse_change()``): a registered combination is never altered, and odds or selections are never changed after a
result. Nothing reads these tables to decide, price or publish. The worker writes them only under ``FBI_PARLAY_LAB=shadow`` (off by default). No model is
called and nothing is spent. The migration writes no data.

Downgrade: drops the four tables.

Revision ID: 0189
Revises: 0188
"""

from __future__ import annotations

from alembic import op

revision = "0189"
down_revision = "0188"
branch_labels = None
depends_on = None

STRUCTURES = ("distinct", "same_match")
SCOPES = ("same_day", "multiday")
METHODS = ("product_independent", "not_computed")
RESULTS = ("won", "lost", "void", "partial_void")
TABLES = ("parlay_lab_settlements", "parlay_lab_legs", "parlay_lab_combos", "parlay_lab_waves")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(rf"""
        CREATE TABLE ai.parlay_lab_waves (
            id             BIGSERIAL    PRIMARY KEY,
            rule_version   TEXT         NOT NULL CHECK (rule_version ~ '^parlay-lab-v[0-9]+$'),
            day            DATE         NOT NULL,
            slot           INTEGER      NOT NULL CHECK (slot BETWEEN 0 AND 23),
            generated_at   TIMESTAMPTZ  NOT NULL,
            window_from    TIMESTAMPTZ  NOT NULL,
            window_to      TIMESTAMPTZ  NOT NULL CHECK (window_to > window_from),
            pool_size      INTEGER      NOT NULL CHECK (pool_size >= 0),
            pool_used      INTEGER      NOT NULL CHECK (pool_used >= 0),
            fixtures       INTEGER      NOT NULL CHECK (fixtures >= 0),
            attempts       INTEGER      NOT NULL CHECK (attempts >= 0),
            n_combos       INTEGER      NOT NULL CHECK (n_combos >= 0),
            n_eligible     INTEGER      NOT NULL CHECK (n_eligible >= 0 AND n_eligible <= n_combos),
            seconds        NUMERIC(8,3) NOT NULL CHECK (seconds >= 0),
            stopped_by     TEXT         NOT NULL CHECK (stopped_by IN ('quota', 'time')),
            budgets        JSONB        NOT NULL CHECK (jsonb_typeof(budgets) = 'object'),
            by_stratum     JSONB        NOT NULL CHECK (jsonb_typeof(by_stratum) = 'object'),
            code_version   TEXT,
            CONSTRAINT parlay_lab_waves_once UNIQUE (rule_version, day, slot)
        );

        CREATE TABLE ai.parlay_lab_combos (
            id               BIGSERIAL     PRIMARY KEY,
            wave_id          BIGINT        NOT NULL REFERENCES ai.parlay_lab_waves(id),
            rule_version     TEXT          NOT NULL CHECK (rule_version ~ '^parlay-lab-v[0-9]+$'),
            combo_key        TEXT          NOT NULL CHECK (combo_key ~ '^[0-9a-f]{{40}}$'),
            n_legs           INTEGER       NOT NULL CHECK (n_legs BETWEEN 2 AND 5),
            structure        TEXT          NOT NULL CHECK (structure IN ({_in(STRUCTURES)})),
            scope            TEXT          NOT NULL CHECK (scope IN ({_in(SCOPES)})),
            band             TEXT          NOT NULL,
            stratum          TEXT          NOT NULL,
            combined_odds    NUMERIC(14,4) NOT NULL CHECK (combined_odds > 1),
            p_joint          NUMERIC(9,8)  CHECK (p_joint IS NULL OR (p_joint > 0 AND p_joint < 1)),
            p_joint_low      NUMERIC(9,8)  CHECK (p_joint_low IS NULL OR (p_joint_low > 0 AND p_joint_low < 1)),
            p_joint_method   TEXT          NOT NULL CHECK (p_joint_method IN ({_in(METHODS)})),
            ev               NUMERIC(12,6),
            eligible         BOOLEAN       NOT NULL,
            exploratory_reasons JSONB      NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(exploratory_reasons) = 'array'),
            dependence       JSONB         NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(dependence) = 'array'),
            first_kickoff    TIMESTAMPTZ   NOT NULL,
            last_kickoff     TIMESTAMPTZ   NOT NULL,
            known_at         TIMESTAMPTZ   NOT NULL,
            CONSTRAINT parlay_lab_combos_once UNIQUE (rule_version, combo_key),
            CONSTRAINT parlay_lab_combos_before CHECK (known_at < first_kickoff AND first_kickoff <= last_kickoff),
            CONSTRAINT parlay_lab_combos_joint CHECK ((p_joint IS NULL) = (p_joint_method = 'not_computed')),
            CONSTRAINT parlay_lab_combos_eligible CHECK (NOT eligible OR (structure = 'distinct' AND p_joint IS NOT NULL))
        );
        CREATE INDEX ai_parlay_lab_combos_wave ON ai.parlay_lab_combos (wave_id);
        CREATE INDEX ai_parlay_lab_combos_kickoff ON ai.parlay_lab_combos (last_kickoff);

        CREATE TABLE ai.parlay_lab_legs (
            id             BIGSERIAL     PRIMARY KEY,
            combo_id       BIGINT        NOT NULL REFERENCES ai.parlay_lab_combos(id),
            leg_no         INTEGER       NOT NULL CHECK (leg_no BETWEEN 1 AND 5),
            pick_id        BIGINT        NOT NULL REFERENCES picks.picks(id),
            fixture_id     BIGINT        NOT NULL REFERENCES core.fixtures(id),
            kickoff_at     TIMESTAMPTZ   NOT NULL,
            market_key     TEXT          NOT NULL,
            selection      TEXT          NOT NULL,
            line           NUMERIC(6,2)  NOT NULL DEFAULT 0,
            odds           NUMERIC(10,4) NOT NULL CHECK (odds > 1),
            n_bookmakers   INTEGER,
            p_model        NUMERIC(7,6)  NOT NULL CHECK (p_model > 0 AND p_model < 1),
            p_low          NUMERIC(7,6),
            p_high         NUMERIC(7,6),
            p_market       NUMERIC(7,6),
            price_at       TIMESTAMPTZ,
            bookmaker      TEXT,
            model          TEXT,
            known_at       TIMESTAMPTZ   NOT NULL,
            CONSTRAINT parlay_lab_legs_no UNIQUE (combo_id, leg_no),
            CONSTRAINT parlay_lab_legs_before CHECK (known_at < kickoff_at)
        );
        CREATE INDEX ai_parlay_lab_legs_fixture ON ai.parlay_lab_legs (fixture_id);
        CREATE INDEX ai_parlay_lab_legs_pick ON ai.parlay_lab_legs (pick_id);

        CREATE TABLE ai.parlay_lab_settlements (
            id             BIGSERIAL     PRIMARY KEY,
            combo_id       BIGINT        NOT NULL UNIQUE REFERENCES ai.parlay_lab_combos(id),
            result         TEXT          NOT NULL CHECK (result IN ({_in(RESULTS)})),
            n_won          INTEGER       NOT NULL CHECK (n_won >= 0),
            n_lost         INTEGER       NOT NULL CHECK (n_lost >= 0),
            n_void         INTEGER       NOT NULL CHECK (n_void >= 0),
            profit_units   NUMERIC(14,4) NOT NULL,
            leg_results    JSONB         NOT NULL CHECK (jsonb_typeof(leg_results) = 'array'),
            settle_version TEXT          NOT NULL CHECK (settle_version ~ '^parlay-lab-settle-v[0-9]+$'),
            known_at       TIMESTAMPTZ   NOT NULL
        );
        COMMENT ON TABLE ai.parlay_lab_waves IS
          'IA-257: one generation wave of the parlay laboratory (pool, budgets, seed, count, time); shadow only (FBI_PARLAY_LAB); append-only.';
        COMMENT ON TABLE ai.parlay_lab_combos IS
          'IA-257: a candidate combination as it was drawn (never altered; a new price is a new combination); not a recommendation; append-only.';
        COMMENT ON TABLE ai.parlay_lab_legs IS
          'IA-257: the legs of a laboratory combination as they were when drawn, always before their match; append-only.';
        COMMENT ON TABLE ai.parlay_lab_settlements IS
          'IA-257: the outcome of a laboratory combination once every leg has a final result; the profit is per nominal unit and hypothetical; append-only.';
    """)
    for table in reversed(TABLES):
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON ai.{table} "
                   "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS ai.{table}")
