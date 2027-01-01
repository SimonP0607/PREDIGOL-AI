"""When two parts of a match's page do not say the same (IA-650): what the owner is told of it, and when.

The review (``fbi.api.audits.one_account``) reads every half an hour the matches about to be played and keeps in ``intel.audit_checks`` what it compared, what did not
agree and since when. Here that record is only read. Two messages come out of it:

* AT ONCE, when a difference of a match still to be played LASTS. A page is not wrong because its parts part for a while: the analysis is written again within the hour,
  and within ten minutes when the match is about to start (``fbi.ai.last_minute``). It is wrong when nobody puts it right, so a difference is told after ``LASTED`` -
  ``LASTED_NEAR``, two looks in a row, for a match about to start and for the boards of Inicio and Picks, which are written again by nobody. One message a match;
  and one for all of them when they are more than ``ONE_BY_ONE``: then it is not the matches, it is what they share.
* IN THE MORNING, a line of the owner's summary: how many matches were read the day before and in how many something did not agree that long.

It goes as a task that fails (``job_failing``): the task of telling a match in one way."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row

from fbi.notify import service

log = structlog.get_logger(__name__)

VERSIONS: Final = "one-account-%"
SEEN: Final = "matches"
"""The rule of the record that says which matches a look read (``one_account.SEEN``; a test holds the two equal)."""
LASTED: Final = timedelta(minutes=75)
"""The hour in which an analysis is written again, and the ten minutes of its words."""
LASTED_NEAR: Final = timedelta(minutes=25)
NEAR: Final = timedelta(hours=2)
STALE: Final = timedelta(hours=1)
"""A look older than this says nothing of now: whoever does not look does not know."""
ONE_BY_ONE: Final = 3
TOLD: Final = 3
"""The most sentences of a message; how many more there are is said."""

LASTING_SQL: Final = """
WITH last AS (SELECT max(checked_at) AS at FROM intel.audit_checks WHERE version LIKE %(versions)s AND day >= %(day)s AND checked_at <= %(at)s)
SELECT (e.d->>'match')::bigint AS match, e.d->>'home' AS home, e.d->>'away' AS away, (e.d->>'kickoff')::timestamptz AS kickoff, e.d->>'es' AS es
  FROM last JOIN intel.audit_checks c ON c.checked_at = last.at AND c.version LIKE %(versions)s AND c.day >= %(day)s AND c.rule <> %(seen)s
 CROSS JOIN LATERAL jsonb_array_elements(c.examples) AS e(d)
 WHERE last.at > %(at)s - %(stale)s
   AND ((e.d->>'kickoff') IS NULL OR (e.d->>'kickoff')::timestamptz > %(at)s)
   AND last.at - (e.d->>'since')::timestamptz >= CASE WHEN (e.d->>'kickoff') IS NULL OR (e.d->>'kickoff')::timestamptz <= %(at)s + %(near)s THEN %(lasted_near)s ELSE %(lasted)s END
 ORDER BY (e.d->>'kickoff')::timestamptz NULLS FIRST, e.d->>'key'
"""
"""What the last look still found, of what has lasted, the nearest match first."""

DAY_SQL: Final = """
WITH looks AS (SELECT c.checked_at, c.rule, c.examples FROM intel.audit_checks c WHERE c.version LIKE %(versions)s AND c.day = %(day)s), lasting AS (
  SELECT e.d->>'key' AS key, (e.d->>'match')::bigint AS match, min(e.d->>'home') AS home, min(e.d->>'away') AS away, min((e.d->>'kickoff')::timestamptz) AS kickoff,
         max(l.checked_at) AS last_seen, max(l.checked_at) - min((e.d->>'since')::timestamptz) AS lasted
    FROM looks l CROSS JOIN LATERAL jsonb_array_elements(l.examples) AS e(d) WHERE l.rule <> %(seen)s GROUP BY 1, 2
)
SELECT (SELECT count(DISTINCT m.id) FROM looks l CROSS JOIN LATERAL jsonb_array_elements_text(l.examples) AS m(id) WHERE l.rule = %(seen)s) AS seen,
       coalesce((SELECT jsonb_agg(DISTINCT jsonb_build_object('match', x.match, 'home', x.home, 'away', x.away)) FROM lasting x
                  WHERE x.lasted >= CASE WHEN x.kickoff IS NULL OR x.kickoff <= x.last_seen + %(near)s THEN %(lasted_near)s ELSE %(lasted)s END), '[]'::jsonb) AS wrong
"""
"""How many matches the looks of a day read, and in which of them something did not agree for as long as is told at once."""


def _asked(at: datetime) -> dict[str, Any]:
    return {"versions": VERSIONS, "seen": SEEN, "at": at, "stale": STALE, "near": NEAR, "lasted_near": LASTED_NEAR, "lasted": LASTED,
            "day": (at - timedelta(days=1)).astimezone(service.OWNER_ZONE).date()}


def drafts(conn: psycopg.Connection[Any], *, at: datetime) -> list[service.Draft]:
    """The messages of now. Each is told once: its key is the match, or the day when they are many. In a savepoint: a record that cannot be read takes no other
    message of the run with it."""
    try:
        with conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            cur.execute(LASTING_SQL, _asked(at))
            rows = cur.fetchall()
    except psycopg.Error as exc:
        log.error("notify.coherence_unread", error=type(exc).__name__)
        return []
    by: dict[int, list[dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(int(r["match"]), []).append(r)
    if len(by) > ONE_BY_ONE:
        return [_many(by, at)]
    return [_one(match, found, at) for match, found in by.items()]


def _points(sentences: Sequence[str]) -> str:
    more = len(sentences) - TOLD
    rest = [] if more <= 0 else ["y una cosa más." if more == 1 else f"y {more} cosas más."]
    return "\n".join(f"• {s}" for s in [*sentences[:TOLD], *rest])


def _one(match: int, found: Sequence[Mapping[str, Any]], at: datetime) -> service.Draft:
    sentences, kickoff = [str(r["es"]) for r in found], found[0]["kickoff"]
    if kickoff is None:
        return service.Draft("job_failing", f"coherence:boards:{at.astimezone(service.OWNER_ZONE):%Y-%m-%d}", "Inicio y Picks no enseñan lo mismo",
                             f"{_points(sentences)}\nAvísale a Intelligence.", {"coherence": [match], "buttons": service.button("Ver los picks", "/picks")})
    name = f"{found[0]['home']} - {found[0]['away']}"
    return service.Draft("job_failing", f"coherence:{match}", f"Algo no cuadra en {name}",
                         f"Dos partes de su página no dicen lo mismo:\n{_points(sentences)}\nSe juega el {service.owner_time(kickoff)} Avísale a Intelligence.",
                         {"coherence": [match], "buttons": service.button("Ver el partido", f"/matches/{match}")})


def _many(by: Mapping[int, Sequence[Mapping[str, Any]]], at: datetime) -> service.Draft:
    sentences = [f"{r[0]['home']} - {r[0]['away']}: {r[0]['es']}" if r[0]["kickoff"] is not None else str(r[0]["es"]) for r in by.values()]
    more = len(sentences) - TOLD
    return service.Draft("job_failing", f"coherence:many:{at.astimezone(service.OWNER_ZONE):%Y-%m-%d}", f"Algo no cuadra en {len(by)} partidos",
                         "Dos partes de su página no dicen lo mismo:\n" + "\n".join(f"• {s}" for s in sentences[:TOLD])
                         + (f"\nY en {more} más." if more > 0 else "") + "\nAvísale a Intelligence.",
                         {"coherence": sorted(by)[:50], "buttons": service.STATE_BUTTON})


def morning_line(conn: psycopg.Connection[Any], day: date) -> list[str]:
    """What the review found the day before, for the owner's morning; nothing when it did not look."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DAY_SQL, {"versions": VERSIONS, "seen": SEEN, "day": day, "near": NEAR, "lasted_near": LASTED_NEAR, "lasted": LASTED})
        found = cur.fetchone()
    if found is None or not found["seen"]:
        return []
    return [day_words(int(found["seen"]), [f"{w['home']} - {w['away']}" if w["home"] else "Inicio y Picks" for w in found["wrong"]])]


def day_words(seen: int, wrong: Sequence[str]) -> str:
    """«Ayer revisé 148 partidos: crónica, estadísticas, cuotas y picks dijeron lo mismo en todos». Pure."""
    read = "Ayer revisé un partido" if seen == 1 else f"Ayer revisé {seen} partidos"
    if not wrong:
        return f"{read}: la crónica, las estadísticas, las cuotas y los picks dijeron lo mismo{'' if seen == 1 else ' en todos'}."
    where = f"{', '.join(wrong[:TOLD])} y {len(wrong) - TOLD} más" if len(wrong) > TOLD else " y ".join([", ".join(wrong[:-1]), wrong[-1]]) if len(wrong) > 1 else wrong[0]
    return f"{read}. Algo no cuadró en {where}. Avísale a Intelligence."
