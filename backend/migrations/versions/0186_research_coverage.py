"""The register of what was researched, match by match and pass by pass (plan RP-5.3, ``research-coverage-v1``): ``ai.research_coverage``, append-only

WHY THIS EXISTS
---------------
Whether a match was searched on the web, when, how many pages were read and what came out of it could only be rebuilt, match by match, from the counts of
its passes (the owner's diagnosis of IA-019 does it on demand). And why a pass did NOT search was a local of the pass, lost unless the match had asked
for research. Nothing answered «which matches with a market were researched yesterday, and why not the others?», and a text could say a match had been
investigated without anything to check it against (findings H12 and H33: two circuits without a link; 61 % of the matches without a search).

WHAT CHANGES (one new table; ``lock_timeout`` 10 s; nothing else is touched)
* ``ai.research_coverage``: one row per match, day and pass (``first``, ``pre``, ``final``), written when the cycle that ran the pass ends, and one row
  ``none`` for a match that had a market and kicked off without any pass. Each says the level of the match in the order of research (A to D), when, whether
  the web was read, how many searches were answered and pages read, the new web facts by category and, when it was not read, why.
* **Append-only** (``ai.refuse_change``, as every table of the plan), unique by match, day and pass: the writer is idempotent and never rewrites a row.
* Nothing reads it to decide: no cycle, pick, forecast or page. The writer runs only with ``FBI_RESEARCH_COVERAGE=on`` (off by default).

Downgrade drops the table.

Revision ID: 0186
Revises: 0185
"""

from __future__ import annotations

from alembic import op

revision = "0186"
down_revision = "0185"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("""
        CREATE TABLE ai.research_coverage (
            id            BIGSERIAL    PRIMARY KEY,
            fixture_id    BIGINT       NOT NULL REFERENCES core.fixtures (id),
            day           DATE         NOT NULL,
            pass          TEXT         NOT NULL CHECK (pass IN ('first', 'pre', 'final', 'none')),
            level         TEXT         NOT NULL CHECK (level IN ('A', 'B', 'C', 'D')),
            kickoff_at    TIMESTAMPTZ  NOT NULL,
            at            TIMESTAMPTZ  NOT NULL,
            searched      BOOLEAN      NOT NULL,
            reason        TEXT         CHECK (reason ~ '^[a-z_]{3,40}$'),
            searches      INTEGER      NOT NULL CHECK (searches >= 0),
            sources_read  INTEGER      CHECK (sources_read >= 0),
            facts         JSONB        NOT NULL CHECK (jsonb_typeof(facts) = 'object'),
            version       TEXT         NOT NULL CHECK (length(btrim(version)) > 0),
            recorded_at   TIMESTAMPTZ  NOT NULL,
            CONSTRAINT research_coverage_one_per_pass UNIQUE (fixture_id, day, pass),
            CONSTRAINT research_coverage_reason_iff_not_searched CHECK (searched = (reason IS NULL)),
            CONSTRAINT research_coverage_none_read_nothing CHECK (pass <> 'none' OR (NOT searched AND searches = 0)),
            CONSTRAINT research_coverage_unsearched_read_nothing CHECK (searched OR searches = 0)
        )""")
    op.execute("CREATE INDEX research_coverage_by_day ON ai.research_coverage (day)")
    op.execute("CREATE TRIGGER research_coverage_append_only BEFORE UPDATE OR DELETE ON ai.research_coverage "
               "FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()")
    op.execute("""
        COMMENT ON TABLE ai.research_coverage IS
        'RP-5.3 (research-coverage-v1): what was researched. One row per match, day and pass, and one row none for a match with a market that had no pass:
         its level, when, whether the web was read, searches answered, pages read (NULL: not counted), new web facts by category and, when it was not read,
         why. Written at the end of the cycle with FBI_RESEARCH_COVERAGE=on; append-only; no decision, pick or page reads it.'""")


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute("DROP TABLE IF EXISTS ai.research_coverage")
