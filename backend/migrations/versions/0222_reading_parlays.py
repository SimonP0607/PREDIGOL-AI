"""the parlays that are born from the readings of their matches, and two selections of one match in a parlay of one's own (IA-726)

WHY THIS EXISTS
---------------
The owner's tenth axis, 2-ene-2027: a parlay takes what the readings hold and not only the picks - «va a ganar el City. No importa que no tenga valor la cuota» -, one of each total people
ask for (2, 5, 20, 200), over a day and over several, and two things of one match where houses sell them. ``picks.parlays`` cannot keep that: there a parlay is one a day and kind, of
selections that are rows of ``picks.picks``, and the method of before goes on writing it underneath, unseen, as the comparison.

intel.parlay_pool           what each match still to be played can put in a parlay: what the page gives each selection, what every house pays for it and the ideas its reading holds. Written
                            over at each look and deleted once the match has started: it is what the builder reads, and a day's parlays are chosen from.
intel.given_parlays         one row a parlay, as it was given: the day, the total it was made for, the house, what it pays and how likely it is. ``arm`` tells the ones given from the ones
                            drawn at random beside them, that nobody is shown. Ids from 2,000,000,000,000, so that none is one of ``picks.parlays``.
intel.given_parlay_legs     its selections, each with its price, its figures, its idea and the reasons of it.
intel.given_parlay_results  how it goes and how it ended, a row each time one of its selections is decided.

And ``picks.user_parlay_legs`` lets a parlay of one's own hold several selections of one match («uno puede combinar cuantas selecciones uno quiera de un partido»): the constraint that kept one
a match is changed for one that keeps the same selection from being twice. Nothing is let in by it alone: whether two of one match can go together is asked before (``fbi.userdata.records``).

Additive but for that constraint: four new tables, three of them append-only by trigger as the others of Intelligence are. No row written. Privileges: ``deploy/vps/db/grants.sql`` (the worker
writes, the API reads). Downgrade drops the tables only while they are empty, and puts the constraint back only while no parlay needs the new one.

Revision ID: 0222
Revises: 0217
"""

from __future__ import annotations

from alembic import op

revision = "0222"
down_revision = "0217"
branch_labels = None
depends_on = None

KEPT = ("given_parlay_results", "given_parlay_legs", "given_parlays")
TABLES = ("parlay_pool", *KEPT)
ONE_A_MATCH = "user_parlay_legs_user_parlay_id_fixture_id_key"
ONCE_EACH = "user_parlay_legs_once"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.parlay_pool (
            fixture_id BIGINT       PRIMARY KEY REFERENCES core.fixtures(id),
            kickoff_at TIMESTAMPTZ  NOT NULL,
            at         TIMESTAMPTZ  NOT NULL,
            content    JSONB        NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            CONSTRAINT parlay_pool_before_kickoff CHECK (at < kickoff_at)
        );
        CREATE INDEX parlay_pool_kickoff ON intel.parlay_pool (kickoff_at);
        COMMENT ON TABLE intel.parlay_pool IS
          'IA-726: what each match still to be played can put in a parlay, as of its last look: the page''s figure, what every house pays and the ideas its reading holds with their reasons. '
          'Written over at each look and deleted once it has started. What was given is in intel.given_parlays.';

        CREATE TABLE intel.given_parlays (
            id               BIGINT        GENERATED ALWAYS AS IDENTITY (START WITH 2000000000000) PRIMARY KEY,
            day              DATE          NOT NULL,
            kind             TEXT          NOT NULL CHECK (kind IN ('del_dia', 'varios_dias', 'del_partido')),
            size             TEXT          NOT NULL CHECK (size IN ('dos', 'cinco', 'veinte', 'doscientos', 'dos_cosas')),
            arm              TEXT          NOT NULL CHECK (arm IN ('armado', 'control')),
            version          TEXT          NOT NULL CHECK (version ~ '^reading-parlays-v[0-9]+$'),
            known_at         TIMESTAMPTZ   NOT NULL,
            first_kickoff_at TIMESTAMPTZ   NOT NULL,
            last_kickoff_at  TIMESTAMPTZ   NOT NULL,
            bookmaker_id     INTEGER       NOT NULL,
            odds             NUMERIC(10,2) NOT NULL CHECK (odds > 1),
            p_page           NUMERIC(9,8)  NOT NULL CHECK (p_page > 0 AND p_page < 1),
            p_houses         NUMERIC(9,8)  NOT NULL CHECK (p_houses > 0 AND p_houses < 1),
            units            NUMERIC(4,2)  NOT NULL CHECK (units > 0 AND units <= 0.5),
            content          JSONB         NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            code_version     TEXT          NOT NULL,
            created_at       TIMESTAMPTZ   NOT NULL DEFAULT now(),
            CONSTRAINT given_parlays_before_kickoff CHECK (known_at < first_kickoff_at AND first_kickoff_at <= last_kickoff_at),
            CONSTRAINT given_parlays_once UNIQUE (day, size, arm, version)
        );
        CREATE INDEX given_parlays_kickoff ON intel.given_parlays (last_kickoff_at);
        COMMENT ON TABLE intel.given_parlays IS
          'IA-726: a parlay as it was given, one a day and total: the house it is made in, what it pays, how likely it is by the page and by the houses, and the unit it would carry (half of one '
          'at most). arm = control: drawn at random beside it and shown to nobody. In evaluation (FBI_PARLAY_IDEAS): the owner''s preview alone reads it. Append-only.';

        CREATE TABLE intel.given_parlay_legs (
            parlay_id    BIGINT        NOT NULL REFERENCES intel.given_parlays(id),
            leg_no       SMALLINT      NOT NULL CHECK (leg_no BETWEEN 1 AND 20),
            fixture_id   BIGINT        NOT NULL REFERENCES core.fixtures(id),
            kickoff_at   TIMESTAMPTZ   NOT NULL,
            market_key   TEXT          NOT NULL,
            selection    TEXT          NOT NULL,
            line         NUMERIC(6,2)  NOT NULL,
            odds         NUMERIC(8,3)  NOT NULL CHECK (odds > 1),
            p_page       NUMERIC(7,6)  NOT NULL CHECK (p_page > 0 AND p_page < 1),
            p_houses     NUMERIC(7,6)  NOT NULL CHECK (p_houses > 0 AND p_houses < 1),
            houses       SMALLINT      NOT NULL CHECK (houses > 0),
            price_at     TIMESTAMPTZ   NOT NULL,
            idea         TEXT,
            idea_pick_id BIGINT        REFERENCES intel.idea_picks(id),
            content      JSONB         NOT NULL CHECK (jsonb_typeof(content) = 'object'),
            PRIMARY KEY (parlay_id, leg_no),
            CONSTRAINT given_parlay_legs_once UNIQUE (parlay_id, fixture_id, market_key, selection, line)
        );
        CREATE INDEX given_parlay_legs_fixture ON intel.given_parlay_legs (fixture_id);
        COMMENT ON TABLE intel.given_parlay_legs IS
          'IA-726: the selections of a given parlay, each with its price in the house of the parlay, its figures and the idea of its match it says, with the reasons (content). idea null: one '
          'drawn at random. idea_pick_id: it was also a pick. Append-only.';

        CREATE TABLE intel.given_parlay_results (
            id           BIGSERIAL     PRIMARY KEY,
            parlay_id    BIGINT        NOT NULL REFERENCES intel.given_parlays(id),
            status       TEXT          NOT NULL CHECK (status IN ('open', 'won', 'lost', 'void', 'partial_void')),
            profit_units NUMERIC(12,4),
            legs         JSONB         NOT NULL CHECK (jsonb_typeof(legs) = 'array' AND legs <> '[]'::jsonb),
            settled_at   TIMESTAMPTZ   NOT NULL,
            created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
            CONSTRAINT given_parlay_results_decided CHECK ((status = 'open') = (profit_units IS NULL))
        );
        CREATE INDEX given_parlay_results_last ON intel.given_parlay_results (parlay_id, settled_at DESC, id DESC);
        COMMENT ON TABLE intel.given_parlay_results IS
          'IA-726: how a given parlay goes, a row each time one of its selections is decided, each with what the houses gave it at the close: open while it can still be won, and how it ended. '
          'The last one stands; a result the provider corrects is a later row. Append-only.';
    """)
    for table in reversed(KEPT):
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON intel.{table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")
    op.execute(f"ALTER TABLE picks.user_parlay_legs ADD CONSTRAINT {ONCE_EACH} UNIQUE (user_parlay_id, fixture_id, market_key, selection, line)")
    op.execute(f"ALTER TABLE picks.user_parlay_legs DROP CONSTRAINT {ONE_A_MATCH}")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: empty tables are dropped; one with rows stops the downgrade (the code goes back, the tables stay).
    for table in KEPT:
        op.execute(
            "DO $refuse$\nBEGIN\n"
            f"  IF to_regclass('intel.{table}') IS NOT NULL THEN\n"
            f"    IF EXISTS (SELECT 1 FROM intel.{table}) THEN\n"
            f"      RAISE EXCEPTION '0222 downgrade refused: intel.{table} holds rows (IA-726); the tables stay';\n"
            "    END IF;\n"
            "  END IF;\n"
            "END\n$refuse$"
        )
    op.execute("""
        DO $refuse$
        BEGIN
          IF EXISTS (SELECT 1 FROM picks.user_parlay_legs GROUP BY user_parlay_id, fixture_id HAVING count(*) > 1) THEN
            RAISE EXCEPTION '0222 downgrade refused: a parlay of a reader holds two selections of one match (IA-726)';
          END IF;
        END
        $refuse$
    """)
    op.execute(f"ALTER TABLE picks.user_parlay_legs ADD CONSTRAINT {ONE_A_MATCH} UNIQUE (user_parlay_id, fixture_id)")
    op.execute(f"ALTER TABLE picks.user_parlay_legs DROP CONSTRAINT {ONCE_EACH}")
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS intel.{table}")
