"""The search index changes only where a name changed, and a short query reads it without the table (IA-530, AD-I01)

WHY THIS EXISTS
---------------
``core.search_entries`` (0145) carries ``indexed_at = now()`` in every row, and ``REFRESH … CONCURRENTLY`` writes again each row that is not equal to
the one it had: all of them, 1,076,022 on 23-dec-2026, every night, for a view in which a few names a day change. It takes three minutes, its write-ahead
log goes out to the external copy since the point-in-time recovery is on, and the rows end up in no order at all (``pg_stats.correlation`` of ``name_key``
0.016): the 27,265 names that begin with «ma» are in 12,324 pages, so the first search of two letters after a while reads them one by one from the disk
(reported by UX on 22-dec-2026).

WHAT CHANGES
------------
The same view, with the same rows and columns, but ``indexed_at`` is empty: a nightly refresh writes the rows whose name, label or popularity changed and
leaves the rest where they are. When it was last refreshed is the moment of the ``ANALYZE`` the refresh ends with (``pg_stat_all_tables.last_analyze``,
``scripts.search_index``). The column stays because the code of before reads it: between this migration and the restart of the API, and after going back to
that code, a search answers as always.

The index of the first pass (names that begin with the query) carries the rest of the row (INCLUDE): a short query is answered from it alone, whose
entries ARE in the order of the names. The other three indexes are the ones there were.

The new view is built beside the old one and takes its name at the end, with its permissions: the search answers from the old rows meanwhile. Built with
its data only when the old one had them. Nothing else reads the view (C-10). Downgrade does the same the other way round.

Revision ID: 0198
Revises: 0197
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from alembic import op

revision = "0198"
down_revision = "0197"
branch_labels = None
depends_on = None

VIEW = "core.search_entries"
STAMP = """           ::smallint AS alias_rank,
       now() AS indexed_at
"""
"""The last two columns of the view of 0145, as they are written there."""
KEPT = "kind, entity_id, label, sublabel, popularity, matched_name, alias_type, alias_rank"
"""What a hit is made of (``fbi.api.repositories.search_v2.ENTITIES_SQL``): in the index, so that the table is not read."""


def _first() -> ModuleType:
    """The migration that created the view: its definition is written once."""
    path = Path(__file__).with_name("0145_search_index.py")
    spec = importlib.util.spec_from_file_location("search_index_0145", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _swap(entries: str, indexes: tuple[str, ...], comment: str) -> None:
    """Builds the view of ``entries`` beside the one there is, with its indexes and permissions, and gives it the name. ``entries`` and ``indexes`` name
    the view ``core.search_entries``, and ``entries`` ends ``WITH NO DATA``: it is filled here, when the old one was."""
    names = [index.split(" INDEX ", 1)[1].split(" ", 1)[0] for index in indexes]
    op.execute(entries.replace(VIEW, f"{VIEW}_next", 1))
    for name, index in zip(names, indexes, strict=True):
        op.execute(index.replace(f" INDEX {name} ON {VIEW} ", f" INDEX {name}_next ON {VIEW}_next ", 1))
    op.execute(f"""
        DO $do$
        DECLARE given record;
        BEGIN
            FOR given IN SELECT r.rolname, a.privilege_type FROM pg_class c CROSS JOIN LATERAL aclexplode(c.relacl) a JOIN pg_roles r ON r.oid = a.grantee
                          WHERE c.oid = '{VIEW}'::regclass AND a.grantee <> c.relowner LOOP
                EXECUTE format('GRANT %s ON {VIEW}_next TO %I', given.privilege_type, given.rolname);
            END LOOP;
            IF (SELECT c.relispopulated FROM pg_class c WHERE c.oid = '{VIEW}'::regclass) THEN
                REFRESH MATERIALIZED VIEW {VIEW}_next;
                ANALYZE {VIEW}_next;
            END IF;
        END $do$""")
    op.execute(f"DROP MATERIALIZED VIEW {VIEW}")
    op.execute(f"ALTER MATERIALIZED VIEW {VIEW}_next RENAME TO search_entries")
    for name in names:
        op.execute(f"ALTER INDEX core.{name}_next RENAME TO {name}")
    op.execute(f"COMMENT ON MATERIALIZED VIEW {VIEW} IS '{comment}'")


COMMENT = """AD-I01 (IA-078, IA-530): one row per (kind, entity, name key) - every name of every team (kind team or national_team), player, competition,
coach, referee (active) and stadium: own names, core.team_aliases, core.referee_aliases and core.entity_aliases_live (IA-071). label/sublabel are what a
hit shows; popularity = matches in tracked competitions (400 days back, 60 ahead) of the entity, of the current team of a player or coach, or 1000 for a
tracked competition; alias_rank orders official < full/short < code/nickname < transliteration/localized < rest. Refreshed by python -m
scripts.search_index refresh (CONCURRENTLY after the first time), which ends with an ANALYZE: pg_stat_all_tables.last_analyze is when, and indexed_at is
always empty. Read only by GET /api/v1/search/v2 (C-10)."""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("SET LOCAL statement_timeout = '15min'")
    first = _first()
    entries: str = first.ENTRIES_SQL
    assert entries.count(STAMP) == 1
    head, body = entries.split(f"CREATE MATERIALIZED VIEW {VIEW} AS\n", 1)
    body = body.replace(STAMP, STAMP.replace("now()", "NULL::timestamptz")).strip().removesuffix("WITH NO DATA")
    ordered = f"{head}CREATE MATERIALIZED VIEW {VIEW} AS\nSELECT x.* FROM (\n{body}\n) x\n ORDER BY x.name_key COLLATE \"C\"\nWITH NO DATA"
    prefix = f"CREATE INDEX search_entries_prefix ON {VIEW} (name_key text_pattern_ops) INCLUDE ({KEPT})"
    _swap(ordered, tuple(prefix if " search_entries_prefix " in i else i for i in first.INDEXES), COMMENT)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("SET LOCAL statement_timeout = '15min'")
    first = _first()
    _swap(first.ENTRIES_SQL, first.INDEXES, "AD-I01 (IA-078): the search index of revision 0145; indexed_at = when it was refreshed.")
