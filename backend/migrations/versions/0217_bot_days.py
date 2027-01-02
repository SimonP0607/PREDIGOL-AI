"""What the readers' bot is asked, in figures: how many questions a day and what they were about (UX-605)

WHY THIS EXISTS
---------------
On 30 Dec 2026 the owner approved the boards «El mega bot de PrediGol»: the readers' bot stops sending notices and becomes their help centre, with
eleven doors. In them he was promised two things that need a place of their own: that what a reader writes to it is not kept, and that «Tu semana»
tells him how many questions it answered, what they were about and how many nobody understood, so that the answers that are missing get written.

WHAT CHANGES
------------
- ``customer.bot_days``: a day in Bogotá, a door and how many. One row for each door of each day, added to as they come. Never whose question it
  was, nor a word of it: with a figure nobody can tell who asked, so there is nothing here to hand over or to forget with an account.

Downgrade: the figures go. They can be counted again only from now on.
"""

from alembic import op

revision = "0217"
down_revision = "0216"
branch_labels = None
depends_on = None

TOPICS = ("account", "membership", "football", "picks", "odds", "learn", "games", "notices", "trouble", "care", "person", "unknown")


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    topics = ", ".join(f"'{t}'" for t in TOPICS)
    op.execute(f"""
        CREATE TABLE customer.bot_days (
            day   DATE    NOT NULL,
            topic TEXT    NOT NULL CHECK (topic IN ({topics})),
            n     INTEGER NOT NULL CHECK (n > 0),
            PRIMARY KEY (day, topic)
        );
        COMMENT ON TABLE customer.bot_days IS
            'How many questions the readers'' bot answered each day and about what (UX-605): figures, never whose they were nor their words.';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE customer.bot_days")
