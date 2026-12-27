"""«¿Quién gana?»: a reader's vote in a match (UX-527)

WHY THIS EXISTS
---------------
On the page of each match a reader says who wins, once, until it starts; then they see what the other readers, PrediGol and the houses
think, and at the end who was right more often, they or PrediGol. The owner approved the module on 26 Dec 2026.

customer.match_votes
--------------------
One row per reader and match: ``choice`` (home, draw or away, at ninety minutes) and when it was made and last changed. Nobody is told
another's vote: only how many there are of each. It changes no forecast, no pick and no price: nothing of PrediGol Intelligence reads
``customer``. Whether a match may still be voted is a rule of the code, not of the table. Deleted when the account is anonymised (A7).

Additive only: one new table in ``customer`` with foreign keys to ``auth.users`` (ON DELETE RESTRICT: an account is anonymised, never
deleted) and to ``core.fixtures`` (ON DELETE CASCADE, as ``customer.match_alerts``). No row written, no existing table changed. Privileges:
``deploy/vps/db/grants.sql`` - the API reads and writes it; neither the worker nor the messenger sees it. Downgrade drops it only while it
is empty.

Revision ID: 0203
Revises: 0202
"""

from __future__ import annotations

from alembic import op

revision = "0203"
down_revision = "0202"
branch_labels = None
depends_on = None

TABLE = "customer.match_votes"


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE {TABLE} (
            user_id    BIGINT      NOT NULL REFERENCES auth.users(id) ON DELETE RESTRICT,
            fixture_id BIGINT      NOT NULL REFERENCES core.fixtures(id) ON DELETE CASCADE,
            choice     TEXT        NOT NULL CHECK (choice IN ('home', 'draw', 'away')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (user_id, fixture_id),
            CHECK (updated_at >= created_at)
        );
        CREATE INDEX match_votes_fixture ON {TABLE} (fixture_id, choice);
        COMMENT ON TABLE {TABLE} IS
          'UX-527: who a reader said wins each match, at ninety minutes, until it started. Told to nobody one by one: only how many there '
          'are of each. Deleted when the account is anonymised (A7).';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes a reader's vote: an empty table is dropped; one with rows stops the downgrade (the code goes back, the table stays).
    op.execute(
        "DO $refuse$\nBEGIN\n"
        f"  IF to_regclass('{TABLE}') IS NOT NULL THEN\n"
        f"    IF EXISTS (SELECT 1 FROM {TABLE}) THEN\n"
        f"      RAISE EXCEPTION '0203 downgrade refused: {TABLE} holds readers'' votes (UX-527); the table stays';\n"
        "    END IF;\n"
        "  END IF;\n"
        "END\n$refuse$"
    )
    op.execute(f"DROP TABLE IF EXISTS {TABLE}")
