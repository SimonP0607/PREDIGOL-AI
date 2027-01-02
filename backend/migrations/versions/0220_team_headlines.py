"""the news of a team, one a day at most: what is told on the phone of whoever follows it (IA-685)

WHY THIS EXISTS
---------------
The owner said yes on 30 Dec 2026 to «Noticias de tu equipo, una al día» on the phone, and UX asked for the headline ready: the team, the day, the text in Spanish and
in English and the page it opens. The stories are in ``news.stories`` already, and choosing among them for each reader who follows something would make the messenger
read the whole store of the news, whose articles, authors and sources are none of its business. So the news pass chooses once for every team a story is about -
without knowing who follows it - and this table keeps it: a row a team and day, and another version only when a bigger story takes its place or its words are put right.

news.team_headlines   append-only, like every table of the schema: the newest version of a team and day is the one in force. A headline whose story no longer stands
                      is not deleted: whoever reads it asks the story (``fbi.newsdesk.team_headline.STANDING_SQL``).

Additive only: one new table. No row written, no existing table changed. Privileges: ``deploy/vps/db/grants.sql`` (the worker writes it, the API reads it; the messenger
gets its line with the notice that reads it). Downgrade drops it only while it is empty.

Revision ID: 0220
Revises: 0222
"""

from __future__ import annotations

from alembic import op

revision = "0220"
down_revision = "0222"
branch_labels = None
depends_on = None

STORY_KEY = "^st-[a-z0-9][a-z0-9-]{3,62}$"
KINDS = ("transfer", "absence", "coach", "discipline", "statement", "stakes", "institutional", "schedule", "opinion", "other")
"""``fbi.news.general.TYPES``: a test holds the two together."""


def upgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    op.execute(f"""
        CREATE TABLE news.team_headlines (
            id           BIGSERIAL    PRIMARY KEY,
            team_id      BIGINT       NOT NULL CHECK (team_id >= 1),
            day          DATE         NOT NULL,
            version      INTEGER      NOT NULL CHECK (version >= 1),
            at           TIMESTAMPTZ  NOT NULL,
            story_key    TEXT         NOT NULL CHECK (story_key ~ '{STORY_KEY}'),
            headline_es  TEXT         NOT NULL CHECK (length(btrim(headline_es)) BETWEEN 5 AND 90),
            headline_en  TEXT         CHECK (length(btrim(headline_en)) BETWEEN 5 AND 90),
            kind         TEXT         NOT NULL CHECK (kind IN ({", ".join(f"'{k}'" for k in KINDS)})),
            certainty    TEXT         NOT NULL CHECK (certainty IN ('CONFIRMED', 'PROBABLE')),
            source       TEXT         NOT NULL CHECK (length(btrim(source)) BETWEEN 1 AND 200),
            outlets      INTEGER      NOT NULL CHECK (outlets >= 1),
            front_page   BOOLEAN      NOT NULL,
            written_by   TEXT         NOT NULL CHECK (written_by ~ '^team-headline-v[0-9]+$'),
            CONSTRAINT team_headlines_once UNIQUE (team_id, day, version),
            CONSTRAINT team_headlines_day_of_bogota CHECK (day = (at AT TIME ZONE 'America/Bogota')::date)
        );
        CREATE INDEX news_team_headlines_story ON news.team_headlines (story_key, team_id);
        COMMENT ON TABLE news.team_headlines IS
          'IA-685: the news of a team, one a day (the day of Bogotá) at most - the newest version of a team and day is in force. PrediGol''s own headline of a story '
          'of the front page (news.stories by story_key, the page it opens), never a rumour. Append-only; whether the story still stands is asked of the story.';
        CREATE TRIGGER team_headlines_append_only BEFORE UPDATE OR DELETE ON news.team_headlines FOR EACH ROW EXECUTE FUNCTION ai.refuse_change()
    """)


def downgrade() -> None:
    op.execute("SET LOCAL lock_timeout = '10s'")
    # Never deletes what was told: an empty table is dropped; one with rows stops the downgrade (the code goes back, the table stays).
    op.execute("""
        DO $refuse$
        BEGIN
          IF to_regclass('news.team_headlines') IS NOT NULL THEN
            IF EXISTS (SELECT 1 FROM news.team_headlines) THEN
              RAISE EXCEPTION '0220 downgrade refused: news.team_headlines holds rows (IA-685); the table stays';
            END IF;
          END IF;
        END
        $refuse$
    """)
    op.execute("DROP TABLE IF EXISTS news.team_headlines")
