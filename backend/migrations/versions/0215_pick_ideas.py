"""the picks that are born from the reading of their match: what was read, what was given, what was seen later and how it ended (IA-635)

WHY THIS EXISTS
---------------
The owner's seventh axis, approved whole on 28-dic-2026: a pick is born from the reading of its match and not from the distance between a model and a price, says one
idea with one market and one line, carries the figure of the page, answers ten questions and is looked at again until the match starts - «confirmado, cambiado o
retirado», with every step in sight and nothing written over. ``picks.picks`` cannot keep that: a row there is one candidate of one model version, and the method of
before goes on writing it underneath, unseen, as the comparison.

intel.pick_readings       one row each time a look at a match says something new: the four ideas, what speaks for and against each, and why there was no pick.
intel.idea_picks          one row a pick: the idea, the market, the figure of the page, the price, and everything it was justified with (``content``). Its ids start
                          at 1,000,000,000,000 so that none is ever one of ``picks.picks``. ``scope`` tells a pick from a price over 3,00, kept to be studied.
intel.idea_pick_events    what each later look found, when, and what made it look.
intel.idea_pick_now       the figure of the page and the price of each pick at the last look, written over on every look: what a board shows without asking again.
                          It says nothing the other tables do not say of what happened.
intel.idea_pick_results   how it ended, and what its price was worth at the close.
intel.idea_reason_grades  what became of each of its reasons in the match: whether it ended where the reason pointed, and whether the fact was seen in it.
intel.pick_looks          when each match still to be played was last looked at, whatever was found: whose turn it is. Each pass is a process of its own (PM-13-05), so
                          it cannot be remembered in memory. Written over, and gone once its match has started.

Additive only: seven new tables; the five that are kept, append-only by trigger as the others of Intelligence are. No row written, no existing table changed. Privileges:
``deploy/vps/db/grants.sql`` (the worker writes, the API reads). Downgrade drops them only while they are empty.

Revision ID: 0215
Revises: 0213
"""

from __future__ import annotations

from alembic import op

revision = "0215"
down_revision = "0213"
branch_labels = None
depends_on = None

KEPT = ("idea_reason_grades", "idea_pick_results", "idea_pick_events", "idea_picks", "pick_readings")
TABLES = ("pick_looks", "idea_pick_now", *KEPT)


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE intel.pick_readings (
            id           BIGSERIAL    PRIMARY KEY,
            fixture_id   BIGINT       NOT NULL REFERENCES core.fixtures(id),
            version      TEXT         NOT NULL CHECK (version ~ '^(ideas|counts)-v[0-9]+$'),
            known_at     TIMESTAMPTZ  NOT NULL,
            kickoff_at   TIMESTAMPTZ  NOT NULL,
            packet_id    BIGINT       NOT NULL CHECK (packet_id > 0),
            data_at      TIMESTAMPTZ  NOT NULL,
            outcome      TEXT         NOT NULL CHECK (outcome IN ('pick', 'estudio', 'sin_pick')),
            ideas        JSONB        NOT NULL CHECK (jsonb_typeof(ideas) = 'array' AND ideas <> '[]'::jsonb),
            digest       TEXT         NOT NULL CHECK (digest ~ '^[0-9a-f]{64}$'),
            code_version TEXT         NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT pick_readings_before_kickoff CHECK (known_at < kickoff_at),
            CONSTRAINT pick_readings_once UNIQUE (fixture_id, version, known_at)
        );
        CREATE INDEX pick_readings_kickoff ON intel.pick_readings (kickoff_at);
        COMMENT ON TABLE intel.pick_readings IS
          'IA-635: what the reading of a match says of each idea of the catalogue - the reasons for and against it, by layer - and what became of it. A row when '
          'something changes. Append-only.';

        CREATE TABLE intel.idea_picks (
            id           BIGINT       GENERATED ALWAYS AS IDENTITY (START WITH 1000000000000) PRIMARY KEY,
            reading_id   BIGINT       NOT NULL REFERENCES intel.pick_readings(id),
            fixture_id   BIGINT       NOT NULL REFERENCES core.fixtures(id),
            version      TEXT         NOT NULL CHECK (version ~ '^(ideas|counts)-v[0-9]+$'),
            idea         TEXT         NOT NULL,
            family       TEXT         NOT NULL,
            scope        TEXT         NOT NULL CHECK (scope IN ('pick', 'estudio')),
            known_at     TIMESTAMPTZ  NOT NULL,
            kickoff_at   TIMESTAMPTZ  NOT NULL,
            market_key   TEXT         NOT NULL,
            selection    TEXT         NOT NULL,
            line         NUMERIC(6,2) NOT NULL,
            p_page       NUMERIC(7,6) NOT NULL CHECK (p_page > 0 AND p_page < 1),
            p_page_at    TIMESTAMPTZ  NOT NULL,
            figure_base  TEXT,
            p_houses     NUMERIC(7,6) CHECK (p_houses > 0 AND p_houses < 1),
            houses       SMALLINT     NOT NULL CHECK (houses > 0),
            odds         NUMERIC(8,3) NOT NULL CHECK (odds > 1),
            second_odds  NUMERIC(8,3) CHECK (second_odds > 1),
            bookmaker_id INTEGER      NOT NULL,
            bookmaker    TEXT         NOT NULL,
            price_at     TIMESTAMPTZ  NOT NULL,
            min_odds     NUMERIC(8,2) NOT NULL CHECK (min_odds > 1),
            band         TEXT         NOT NULL CHECK (band IN ('prioridad', 'alta', 'estudio')),
            strength     INTEGER      NOT NULL,
            content      JSONB        NOT NULL CHECK (jsonb_typeof(content) = 'object' AND content <> '{}'::jsonb),
            code_version TEXT         NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT idea_picks_before_kickoff CHECK (known_at < kickoff_at),
            CONSTRAINT idea_picks_studied_over_three CHECK ((scope = 'estudio') = (band = 'estudio')),
            CONSTRAINT idea_picks_once UNIQUE (fixture_id, version, idea, scope)
        );
        CREATE INDEX idea_picks_kickoff ON intel.idea_picks (kickoff_at, scope);
        COMMENT ON TABLE intel.idea_picks IS
          'IA-635: a pick as it was given: one idea of a match, one market, one line, the figure of the page and the price of that moment, with its ten answers in '
          'content. One an idea and match: what happens to it later is an event. In evaluation (FBI_PICK_IDEAS): the owner''s preview alone reads it. Append-only.';

        CREATE TABLE intel.idea_pick_events (
            id          BIGSERIAL    PRIMARY KEY,
            pick_id     BIGINT       NOT NULL REFERENCES intel.idea_picks(id),
            at          TIMESTAMPTZ  NOT NULL,
            event       TEXT         NOT NULL CHECK (event IN ('publicado', 'confirmado', 'cambiado', 'retirado')),
            moved_by    TEXT         NOT NULL CHECK (moved_by IN ('pase', 'noticia', 'alineacion', 'cuota', 'dato')),
            reason      TEXT,
            p_page      NUMERIC(7,6),
            p_houses    NUMERIC(7,6),
            odds        NUMERIC(8,3),
            houses      SMALLINT,
            price_at    TIMESTAMPTZ,
            detail      JSONB        NOT NULL DEFAULT '{}'::jsonb,
            replaced_by BIGINT       REFERENCES intel.idea_picks(id),
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
            CONSTRAINT idea_pick_events_once UNIQUE (pick_id, at)
        );
        COMMENT ON TABLE intel.idea_pick_events IS
          'IA-635: the life of a pick, step by step: given, confirmed, changed for another or withdrawn; when, why and what made it be looked at. The last one says how '
          'it stands. Append-only.';

        CREATE TABLE intel.idea_pick_now (
            pick_id   BIGINT       PRIMARY KEY REFERENCES intel.idea_picks(id),
            at        TIMESTAMPTZ  NOT NULL,
            p_page    NUMERIC(7,6),
            p_houses  NUMERIC(7,6),
            odds      NUMERIC(8,3) CHECK (odds > 1),
            bookmaker TEXT,
            houses    SMALLINT,
            price_at  TIMESTAMPTZ
        );
        COMMENT ON TABLE intel.idea_pick_now IS
          'IA-635: the page''s figure and the best price of a pick at the last look (every 15 minutes until its match starts); written over. Null odds: nobody prices '
          'it now.';

        CREATE TABLE intel.idea_pick_results (
            id           BIGSERIAL     PRIMARY KEY,
            pick_id      BIGINT        NOT NULL REFERENCES intel.idea_picks(id),
            status       TEXT          NOT NULL CHECK (status IN ('win', 'half_win', 'push', 'half_loss', 'loss', 'void')),
            profit_units NUMERIC(10,4) NOT NULL,
            basis        TEXT          NOT NULL,
            closing_fair NUMERIC(7,6)  CHECK (closing_fair > 0 AND closing_fair < 1),
            closing_at   TIMESTAMPTZ,
            detail       JSONB         NOT NULL DEFAULT '{}'::jsonb,
            settled_at   TIMESTAMPTZ   NOT NULL,
            created_at   TIMESTAMPTZ   NOT NULL DEFAULT now(),
            CONSTRAINT idea_pick_results_once UNIQUE (pick_id, settled_at)
        );
        COMMENT ON TABLE intel.idea_pick_results IS
          'IA-635: how a pick ended, by the settlement rules of every other pick, and what the houses gave it at the close. A corrected result is a later row. '
          'Append-only.';

        CREATE TABLE intel.idea_reason_grades (
            id        BIGSERIAL    PRIMARY KEY,
            pick_id   BIGINT       NOT NULL REFERENCES intel.idea_picks(id),
            speaks    TEXT         NOT NULL CHECK (speaks IN ('for', 'against')),
            place     SMALLINT     NOT NULL CHECK (place >= 0),
            code      TEXT         NOT NULL,
            layer     TEXT         NOT NULL,
            side      TEXT         CHECK (side IN ('home', 'away')),
            points    TEXT         NOT NULL CHECK (points IN ('home', 'away', 'draw', 'open', 'closed', 'more', 'fewer')),
            weight    SMALLINT     NOT NULL CHECK (weight IN (1, 2)),
            went      BOOLEAN,
            seen      BOOLEAN,
            found     JSONB        NOT NULL DEFAULT '{}'::jsonb,
            graded_at TIMESTAMPTZ  NOT NULL,
            CONSTRAINT idea_reason_grades_once UNIQUE (pick_id, speaks, place)
        );
        COMMENT ON TABLE intel.idea_reason_grades IS
          'IA-635: what became of each reason of a pick once its match is over. went: the match ended where it pointed. seen: the fact itself was seen in the match. '
          'Null when the match does not say it. The raw material of what is learnt from the picks: one match proves nothing. Append-only.';

        CREATE TABLE intel.pick_looks (
            fixture_id BIGINT      PRIMARY KEY REFERENCES core.fixtures(id),
            looked_at  TIMESTAMPTZ NOT NULL
        );
        COMMENT ON TABLE intel.pick_looks IS
          'IA-635: when each match still to be played was last looked at for its picks, whatever was found; written over, and deleted once it has started. It says '
          'whose turn it is and nothing else.';
    """)
    for table in reversed(KEPT):
        op.execute(f"CREATE TRIGGER {table}_append_only BEFORE UPDATE OR DELETE ON intel.{table} FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was gathered: empty tables are dropped; one with rows stops the downgrade (the code goes back, the tables stay).
    for table in KEPT:
        op.execute(
            "DO $refuse$\nBEGIN\n"
            f"  IF to_regclass('intel.{table}') IS NOT NULL THEN\n"
            f"    IF EXISTS (SELECT 1 FROM intel.{table}) THEN\n"
            f"      RAISE EXCEPTION '0215 downgrade refused: intel.{table} holds rows (IA-635); the tables stay';\n"
            "    END IF;\n"
            "  END IF;\n"
            "END\n$refuse$"
        )
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS intel.{table}")
