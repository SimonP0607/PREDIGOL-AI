"""A reader can keep the bookmakers they play at: «Mis casas» (plan de correcciones UX, AP-P10; DM-08; BE-132)

WHY THIS EXISTS
---------------
Mercados and Cuotas show the best price of a market and the bookmaker that offers it. A reader who plays at two houses has to
look for them in every line. «Mis casas» lets them say which houses they play at, so the page can add «En tus casas: 1,90»
under a best price that is not theirs and «No está en tus casas» on a market none of them offers - without hiding anything.
The lawyer's question and the owner's signature (DM-08, 17-dic-2026) cover naming and highlighting bookmakers before readers.

WHAT CHANGES
------------
- ``customer.favorites`` takes a new kind, ``bookmaker``, with its own column ``bookmaker_id`` (a row of ``market.bookmakers``;
  a bookmaker that disappears takes the favourite with it). ``ref_id`` is the same id, as for a league, a team or a player, so
  the unique index over one row per reader and favourite (``favorites_one_per_reader``) already holds it. The new branch
  also says ``ref_id IS NOT NULL``: a CHECK lets a NULL comparison through, and a house row without its id would escape that
  index.
- The shape CHECK (``favorites_kind_shape``) says what each kind carries - its own column and no other. It is replaced by the
  same CHECK plus the new kind and the new column.
- The limit (10 houses) and the houses a reader may choose (the ones with a closing price in a match of the last 30 days, plus
  the ones they already keep) live in ``fbi.customer.favorites`` and change without a migration.

Never a betting profile: only the names of the houses, never what the reader stakes there or how much. The houses order and
mark what the reader is shown; they never change a pick, a probability, a state or a price.

Nothing else changes: the API's role already inserts and deletes on the table (db/grants.sql), the worker of PrediGol
Intelligence still cannot read it, an account's anonymisation (A7) deletes by ``user_id``, whatever the kind, and the account's
data download lists every kind with its name.

On a live database the table is altered under ``lock_timeout = '10s'`` (the rule of 0111, 0112, 0115, 0119, 0120, 0122 and
0131): a wait longer than that for its lock fails the revision whole. It holds readers' favourites, a few rows each.

Downgrade: only while no reader keeps a bookmaker. With them the code goes back and the column stays (the older code reads the
other kinds and ignores this one).
"""

from alembic import op

revision = "0196"
down_revision = "0195"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(r"""
        ALTER TABLE customer.favorites
            ADD COLUMN bookmaker_id INTEGER REFERENCES market.bookmakers(id) ON DELETE CASCADE;

        ALTER TABLE customer.favorites DROP CONSTRAINT favorites_kind_shape;
        ALTER TABLE customer.favorites ADD CONSTRAINT favorites_kind_shape CHECK (
            (kind = 'league' AND league_id IS NOT NULL AND team_id IS NULL AND player_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND bookmaker_id IS NULL AND ref_id = league_id)
         OR (kind = 'team' AND team_id IS NOT NULL AND league_id IS NULL AND player_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND bookmaker_id IS NULL AND ref_id = team_id)
         OR (kind = 'player' AND player_id IS NOT NULL AND league_id IS NULL AND team_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND bookmaker_id IS NULL AND ref_id = player_id)
         OR (kind = 'market' AND market_key IS NOT NULL AND league_id IS NULL AND team_id IS NULL
                AND player_id IS NULL AND catalog_key IS NULL AND bookmaker_id IS NULL AND ref_id IS NULL)
         OR (kind = 'catalog' AND catalog_key IS NOT NULL AND length(catalog_key) BETWEEN 3 AND 80
                AND league_id IS NULL AND team_id IS NULL AND player_id IS NULL AND market_key IS NULL
                AND bookmaker_id IS NULL AND ref_id IS NULL)
         OR (kind = 'bookmaker' AND bookmaker_id IS NOT NULL AND league_id IS NULL AND team_id IS NULL
                AND player_id IS NULL AND market_key IS NULL AND catalog_key IS NULL AND ref_id IS NOT NULL
                AND ref_id = bookmaker_id)
        );

        COMMENT ON TABLE customer.favorites IS
          'What a reader follows (plan UX, A13, 3.1, CUOTAS BE-025 and AP-P10 BE-132): leagues, teams, players, the five classic '
          'markets, markets of the catalogue and the bookmakers they play at («Mis casas»). They order, filter and mark what the '
          'reader is shown, never a pick, a probability, a state or a price. The limits live in fbi.customer.favorites. Deleted '
          'when the account is anonymised (A7).';
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(r"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM customer.favorites WHERE kind = 'bookmaker') THEN
                RAISE EXCEPTION 'customer.favorites holds readers'' bookmakers: the code goes back, the column stays';
            END IF;
        END $$;

        ALTER TABLE customer.favorites DROP CONSTRAINT favorites_kind_shape;
        ALTER TABLE customer.favorites ADD CONSTRAINT favorites_kind_shape CHECK (
            (kind = 'league' AND league_id IS NOT NULL AND team_id IS NULL AND player_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND ref_id = league_id)
         OR (kind = 'team' AND team_id IS NOT NULL AND league_id IS NULL AND player_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND ref_id = team_id)
         OR (kind = 'player' AND player_id IS NOT NULL AND league_id IS NULL AND team_id IS NULL
                AND market_key IS NULL AND catalog_key IS NULL AND ref_id = player_id)
         OR (kind = 'market' AND market_key IS NOT NULL AND league_id IS NULL AND team_id IS NULL
                AND player_id IS NULL AND catalog_key IS NULL AND ref_id IS NULL)
         OR (kind = 'catalog' AND catalog_key IS NOT NULL AND length(catalog_key) BETWEEN 3 AND 80
                AND league_id IS NULL AND team_id IS NULL AND player_id IS NULL AND market_key IS NULL
                AND ref_id IS NULL)
        );
        ALTER TABLE customer.favorites DROP COLUMN bookmaker_id;

        COMMENT ON TABLE customer.favorites IS
          'What a reader follows (plan UX, A13, 3.1 and CUOTAS BE-025): leagues, teams, players, the five classic markets '
          'and markets of the catalogue. They order and filter what the reader is shown, never a pick, a probability, a '
          'state or a price. The limits live in fbi.customer.favorites. Deleted when the account is anonymised (A7).';
    """)
