"""The pass that makes the account of the matches that are over (IA-672): the provisional one about an hour after the end, the firm one the next day, and a corrected one when
what the provider says of the match changes afterwards. Started by the worker every five minutes, only when a match asks for it, in a process of its own (``scripts.match_account``).

WHEN
    provisional    once the result is in and the match has been read again after it, ``SETTLING`` later; without that reading, ``WAIT`` after the result: it says what there is.
    firme          ``SETTLING`` after everything was read again on the next day, some twenty-six hours after the kick-off; and ``FIRM_BY`` after the kick-off whatever happened.
    corregida      until ``LOOKS_BACK`` after the kick-off, when the match is read or its result corrected again and the account is no longer the one it told.

``SETTLING`` is for the picks: the pass that settles them comes every quarter of an hour and reads the same statistics.

Every figure of before comes from the seal; everything of after is read with the functions its own page reads it with. The accounts begin with the seals: of a match that started
before the first of them nothing was kept, and there is nothing to set what happened against. Database only: no provider is asked and no language model.

It writes ``intel.match_accounts``, and in ``intel.match_account_looks`` when each match was last looked at, whatever came of it: that is what keeps the next pass from asking again
for what has not changed. A match whose facts have a shape nobody expected leaves its error there, is asked for again ``AGAIN`` later and does not stop the others.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.services import absence_list, reading
from fbi.api.services.aftermath import account, happened, played, seal
from fbi.api.services.aftermath.account import CORRECTED, FIRM, FIRM_BY, PROVISIONAL, Finished, Pick
from fbi.core.clock import now
from fbi.knowledge import events as ev
from fbi.knowledge import layers, reader

log = structlog.get_logger(__name__)

JOB: Final = "match_account"
SWITCH: Final = "FBI_MATCH_ACCOUNT"
EVERY_MINUTES: Final = 5
SETTLING: Final = timedelta(minutes=20)
"""After a match is read again, the picks are settled on it within the quarter of an hour."""
WAIT: Final = timedelta(minutes=80)
"""How long after the result a match is waited for to be read again."""
NEXT_DAY: Final = timedelta(hours=25)
"""A reading of the match this long after its kick-off is the one of the next day."""
AGAIN: Final = timedelta(hours=1)
"""How long until a match that could not be looked at is asked for again."""
LOOKS_BACK: Final = timedelta(days=7)
SECONDS: Final = 150.0
"""What a pass may take before it leaves the rest to the next one."""
LOCK: Final = 672_2026
TOLD: Final = (layers.C1_RESULT, layers.C2_TEAM_STATS, layers.C3_EVENTS, layers.C4_PLAYERS)
"""The layers of the match the account tells: when they were last read is what its ``data_at`` says."""
UNREADABLE: Final = (psycopg.Error, ValueError, LookupError, ArithmeticError, TypeError, AttributeError, AssertionError)

DUE_SQL: Final = """
SELECT f.id, f.kickoff_at, r.settled_at, s.id AS seal_id, l.looked_at, l.error,
       (SELECT max(t.fetched_at) FROM core.fixture_team_stats t WHERE t.fixture_id = f.id) AS stats_at,
       (SELECT max(e.fetched_at) FROM core.fixture_events e WHERE e.fixture_id = f.id) AS events_at,
       (SELECT max(v.observed_at) FROM core.fixture_result_revisions v WHERE v.fixture_id = f.id) AS revised_at,
       ARRAY(SELECT a.stage FROM intel.match_accounts a WHERE a.fixture_id = f.id AND a.kickoff_at = f.kickoff_at AND a.version = %(version)s) AS stages
  FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
  LEFT JOIN intel.match_seals s ON s.fixture_id = f.id AND s.kickoff_at = f.kickoff_at
  LEFT JOIN intel.match_account_looks l ON l.fixture_id = f.id AND l.kickoff_at = f.kickoff_at
 WHERE f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(at)s AND f.kickoff_at >= (SELECT min(x.kickoff_at) FROM intel.match_seals x)
   AND r.reg_goals_home IS NOT NULL AND r.reg_goals_away IS NOT NULL AND EXISTS (SELECT 1 FROM ai.match_packets p WHERE p.fixture_id = f.id)
 ORDER BY f.kickoff_at, f.id
"""
SEAL_SQL: Final = "SELECT id, sealed_at, complete, content FROM intel.match_seals WHERE id = %(id)s"
OUTCOME_SQL: Final = "SELECT o.* FROM market.fixture_outcomes o WHERE o.fixture_id = %(f)s"
SQUADS_SQL: Final = """
SELECT p.team_side AS side, p.provider_player_id AS man, p.is_starter, p.player_name AS name FROM core.fixture_lineup_players_sided p
 WHERE p.fixture_id = %(f)s AND p.source = 'api-football' AND p.team_side IN ('home', 'away') AND p.provider_player_id IS NOT NULL
 ORDER BY 1, 2
"""
MEN_SQL: Final = """
SELECT s.provider_player_id, s.team_side AS side, s.player_name AS name, s.minutes, NULLIF(s.rating, 0) AS rating, s.goals, s.assists, s.shots_total AS shots, s.shots_on,
       s.fouls_committed AS fouls, s.yellow_cards, s.red_cards, s.saves, coalesce(s.is_substitute, false) AS substitute, s.passes_total AS passes, s.passes_key, s.tackles,
       s.duels_total, s.duels_won, s.dribbles_success
  FROM core.fixture_player_stats_sided s
 WHERE s.fixture_id = %(f)s AND s.team_side IN ('home', 'away') AND s.provider_player_id IS NOT NULL
 ORDER BY 2, 1
"""
NAMES_SQL: Final = "SELECT provider_player_id AS man, name FROM core.players WHERE provider_player_id = ANY(%(men)s::bigint[]) AND name IS NOT NULL"
READINGS_SQL: Final = """
SELECT r.id, r.version, r.known_at, r.ideas, (SELECT jsonb_object_agg(c.key, c.value->'line') FROM jsonb_each(p.content#>'{count_form,counts}') c) AS lines
  FROM intel.pick_readings r LEFT JOIN ai.match_packets p ON p.id = r.packet_id WHERE r.id = ANY(%(ids)s::bigint[]) ORDER BY r.version DESC
"""
"""What each reading said, with the line of the competition of each count (``fbi.ai.count_form``) as the packet it was read off had it."""
RESULTS_SQL: Final = """
SELECT DISTINCT ON (r.pick_id) r.pick_id, r.status, r.profit_units, r.detail FROM intel.idea_pick_results r WHERE r.pick_id = ANY(%(ids)s::bigint[])
 ORDER BY r.pick_id, r.settled_at DESC, r.id DESC
"""
ATTEMPTS_SQL: Final = """
SELECT count(*) FILTER (WHERE n.status = 'ok') AS written, count(*) FILTER (WHERE n.status <> 'ok') AS refused, coalesce(sum(jsonb_array_length(n.rejected)), 0) AS sentences
  FROM ai.user_narratives n WHERE n.fixture_id = %(f)s AND n.created_at < %(kickoff)s AND n.version = %(version)s
"""
LISTED_SQL: Final = "SELECT min(coalesce(l.first_seen_at, l.fetched_at)) AS at FROM core.fixture_lineups l WHERE l.fixture_id = %(f)s AND l.source = 'api-football'"
SAID_SQL: Final = """
WITH shown AS (
    SELECT n.id, n.version, n.reading_hash, n.packet_id, n.content, coalesce((n.content#>>'{rechecked,at}')::timestamptz, n.created_at) AS at
      FROM ai.user_narratives n WHERE n.fixture_id = %(f)s AND n.status = 'ok' AND n.version = ANY(%(versions)s)),
newest AS (
    SELECT DISTINCT ON (s.version) s.version, s.packet_id, s.content FROM shown s
     WHERE s.at < %(until)s AND s.reading_hash = (SELECT x.reading_hash FROM shown x WHERE x.at < %(until)s ORDER BY x.at DESC, x.id DESC LIMIT 1)
     ORDER BY s.version, s.at DESC, s.id DESC)
SELECT w.content->'es' AS es, p.content->'absences' AS absences, p.content->'evidence' AS evidence, p.content->'news_certainty' AS certainty
  FROM newest w LEFT JOIN ai.match_packets p ON p.id = w.packet_id
 WHERE NOT (w.content ? 'withdrawn') ORDER BY (w.version = %(full)s) DESC LIMIT 1
"""
"""The chronicle that was on the page at a moment, as the page chooses it (``fbi.api.services.reading``): the one of the last story there was by then, the model's before the code's.
One the checks made from another (``rechecked``) keeps the hour of that one, and was on the page from its own."""
LAST_SQL: Final = """
SELECT content, digest, stage FROM intel.match_accounts WHERE fixture_id = %(f)s AND kickoff_at = %(kickoff)s AND version = %(version)s ORDER BY made_at DESC, id DESC LIMIT 1
"""
KEEP_SQL: Final = """
INSERT INTO intel.match_accounts (fixture_id, kickoff_at, stage, version, seal_id, made_at, data_at, unexpected, least_p, content, changes, digest, code_version)
VALUES (%(f)s, %(kickoff)s, %(stage)s, %(version)s, %(seal)s, %(at)s, %(data_at)s, %(unexpected)s, %(least)s, %(content)s, %(changes)s, %(digest)s, %(code)s)
ON CONFLICT DO NOTHING RETURNING id
"""
LOOKED_SQL: Final = """
INSERT INTO intel.match_account_looks AS l (fixture_id, kickoff_at, looked_at, error) VALUES (%(f)s, %(kickoff)s, %(at)s, %(error)s)
ON CONFLICT (fixture_id) DO UPDATE SET kickoff_at = EXCLUDED.kickoff_at, looked_at = EXCLUDED.looked_at, looks = l.looks + 1, error = EXCLUDED.error
"""


def mode(env: Mapping[str, str] | None = None) -> str:
    """``on`` unless the switch says ``off``: the owner approved the account on 31-dic-2026 and it costs nothing."""
    word = (os.environ if env is None else env).get(SWITCH, "on").strip().lower()
    return "off" if word in ("off", "0", "no", "false") else "on"


def stage_of(row: Mapping[str, Any], at: datetime) -> str | None:
    """Which account a finished match asks for at ``at``; None when none."""
    have, looked = set(row["stages"] or ()), row["looked_at"]
    if row["error"] is not None and looked is not None and at < looked + AGAIN:
        return None
    read = [x for x in (row["stats_at"], row["events_at"]) if x is not None]
    settled = bool(read) and at >= max(read) + SETTLING
    if FIRM not in have:
        if at >= row["kickoff_at"] + FIRM_BY or (settled and min(read) >= row["kickoff_at"] + NEXT_DAY):
            return FIRM
        if have:
            return None
        return PROVISIONAL if at >= row["settled_at"] + WAIT or (settled and max(read) >= row["settled_at"]) else None
    news = [x for x in (*read, row["revised_at"]) if x is not None]
    return CORRECTED if looked is not None and news and max(news) > looked else None


def due(conn: psycopg.Connection[Any], at: datetime) -> list[tuple[dict[str, Any], str]]:
    """The matches that ask for an account now, the oldest first, each with the one it asks for."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(DUE_SQL, {"since": at - LOOKS_BACK, "at": at, "version": account.VERSION})
        rows = cur.fetchall()
    return [(r, stage) for r in rows if (stage := stage_of(r, at)) is not None]


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _expected_men(content: Mapping[str, Any] | None) -> set[int]:
    if content is None or seal.is_empty(content.get("line_ups")):
        return set()
    return {int(man) for side in ("home", "away") for man, _ in ((content["line_ups"].get(side) or {}).get("expected") or {}).get("eleven", ())}


def _after(conn: psycopg.Connection[Any], fixture_id: int, content: Mapping[str, Any] | None, men: Sequence[Mapping[str, Any]], listed: Sequence[ev.Event]) -> played.After:
    """Who was in each squad and who came on, by the minutes of each man and by the list of changes: either says it."""
    sheet = _rows(conn, SQUADS_SQL, {"f": fixture_id})
    had_minutes = {int(m["provider_player_id"]) for m in men if (m["minutes"] or 0) > 0} | {int(e.assist_id) for e in listed if e.kind == ev.SUBSTITUTION and e.assist_id is not None}
    names = {int(r["man"]): str(happened.named(r["name"])) for r in sheet if r["name"]}
    unnamed = _expected_men(content) - names.keys()
    if unnamed:
        names |= {int(r["man"]): str(happened.named(r["name"])) for r in _rows(conn, NAMES_SQL, {"men": sorted(unnamed)})}
    squads = {}
    for side in happened.SIDES:
        of_it = {int(r["man"]): r["name"] for r in sheet if r["side"] == side}
        eleven = frozenset(int(r["man"]) for r in sheet if r["side"] == side and r["is_starter"])
        figures = {int(m["provider_player_id"]): (m["name"], not m["substitute"]) for m in men if m["side"] == side and m["minutes"]}
        twins = played.twins(of_it, eleven, figures) if of_it else {}
        began = frozenset(man for man, (_, first) in figures.items() if first and man not in of_it and man not in twins)
        on = frozenset(twins.get(man, man) for man in (of_it.keys() | figures.keys()) & had_minutes)
        squads[side] = played.Squad(eleven, frozenset(of_it) - eleven, on - eleven - began, twins, began)
    return played.After(squads, names)


def _once(men: Sequence[Mapping[str, Any]], after: played.After) -> list[Mapping[str, Any]]:
    """The figures of each man once, under the number the list has of him (``played.twins``): the provider gives some twice, one row like the other."""
    own = {(m["side"], int(m["provider_player_id"])) for m in men if m["minutes"]}
    out: list[Mapping[str, Any]] = []
    for m in men:
        man = after.squad(m["side"]).man(int(m["provider_player_id"]))
        if man == int(m["provider_player_id"]):
            out.append(m)
        elif (m["side"], man) not in own:
            out.append({**m, "provider_player_id": man})
    return out


def _said(conn: psycopg.Connection[Any], fixture_id: int, kickoff: datetime) -> list[dict[str, Any]]:
    """Who the chronicle had out, in doubt or back just before the official line-ups were in (IA-718): after them nobody can be wrong, for the page reads it off them."""
    listed = _rows(conn, LISTED_SQL, {"f": fixture_id})[0]["at"]
    until = kickoff if listed is None else min(listed, kickoff)
    versions = [reading.NARRATIVE_VERSION, reading.BASIC_NARRATIVE_VERSION]
    row = next(iter(_rows(conn, SAID_SQL, {"f": fixture_id, "until": until, "versions": versions, "full": reading.NARRATIVE_VERSION})), None)
    if row is None:
        return []
    es = row["es"] or ()
    return played.said_of_men(es, row["absences"], absence_list.of_the_news(conn, played.news_cited(es), row["evidence"] or (), row["certainty"]))


@dataclass(frozen=True, slots=True)
class Taken:
    content: dict[str, Any]
    data_at: datetime
    seal_id: int | None


def look(conn: psycopg.Connection[Any], fixture_id: int, *, seal_id: int | None = None, content: Mapping[str, Any] | None = None) -> Taken:
    """The account of a match with what is known of it now. ``content``: a seal handed over, for the laboratory; otherwise the one of ``seal_id``."""
    if content is None and seal_id is not None:
        content = _rows(conn, SEAL_SQL, {"id": seal_id})[0]["content"]
    read = reader.read(conn, [fixture_id])[fixture_id]
    known = layers.build(read.inputs)
    outcome = _rows(conn, OUTCOME_SQL, {"f": fixture_id})
    men = _rows(conn, MEN_SQL, {"f": fixture_id})
    after = _after(conn, fixture_id, content, men, known.events)
    kickoff, what = read.inputs.fixture.kickoff_at, happened.happened(read.inputs, known, _once(men, after))
    if what["result"] is None:
        raise ValueError("a match without its result has no account")
    ids = [] if content is None or not isinstance(content.get("reading"), list) else [int(r["id"]) for r in content["reading"]]
    picks = [] if content is None or not isinstance(content.get("picks"), list) else [int(p["id"]) for p in content["picks"]]
    told = None if content is None or seal.is_empty(content.get("chronicle")) else content["chronicle"]
    attempts = _rows(conn, ATTEMPTS_SQL, {"f": fixture_id, "kickoff": kickoff, "version": told["version"]})[0] if told is not None else {}
    finished = Finished(
        kickoff_at=kickoff, happened=what, outcome=outcome[0] if outcome else {}, after=after,
        readings=_rows(conn, READINGS_SQL, {"ids": ids}) if ids else (),
        results={int(r["pick_id"]): Pick(int(r["pick_id"]), str(r["status"]), float(r["profit_units"]), None if (r["detail"] or {}).get("clv") is None else float(r["detail"]["clv"]))
                 for r in (_rows(conn, RESULTS_SQL, {"ids": picks}) if picks else ())},
        attempts={k: int(v) for k, v in attempts.items()}, said=() if told is None else _said(conn, fixture_id, kickoff))
    read_at = max(datetime.fromisoformat(at) for name in TOLD if (at := known.layers[name].get("known_at")) is not None)
    return Taken(account.account(content, finished), read_at, seal_id)


def keep(conn: psycopg.Connection[Any], fixture_id: int, kickoff: datetime, stage: str, taken: Taken, *, at: datetime, code_version: str) -> int | None:
    """Writes the account; None when it says nothing the last one did not (a correction that corrects nothing)."""
    last = next(iter(_rows(conn, LAST_SQL, {"f": fixture_id, "kickoff": kickoff, "version": account.VERSION})), None)
    digest = seal.digest(taken.content)
    if stage == CORRECTED and last is not None and last["digest"] == digest:
        return None
    came = taken.content["surprise"]
    said = None if came is None or came["least"] is None else came
    row = conn.execute(KEEP_SQL, {
        "f": fixture_id, "kickoff": kickoff, "stage": stage, "version": account.VERSION, "seal": taken.seal_id, "at": at, "data_at": taken.data_at,
        "unexpected": None if said is None else said["unexpected"], "least": None if said is None else said["least"]["p"], "content": Jsonb(taken.content),
        "changes": Jsonb(account.changes(None if last is None else last["content"], taken.content)), "digest": digest, "code": code_version}).fetchone()
    return None if row is None else int(row[0] if not isinstance(row, Mapping) else row["id"])


def looked(conn: psycopg.Connection[Any], fixture_id: int, kickoff: datetime, *, at: datetime, error: str | None = None) -> None:
    """Writes down that a match was looked at, and why nothing came of it when nothing could."""
    conn.execute(LOOKED_SQL, {"f": fixture_id, "kickoff": kickoff, "at": at, "error": error})


@dataclass
class Report:
    due: int = 0
    made: dict[str, int] = field(default_factory=dict)
    unexpected: int = 0
    without_seal: int = 0
    same: int = 0
    """Looked at again after a new reading, and nothing of the account had changed."""
    left: int = 0
    failed: int = 0
    skipped: str | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def rows(self) -> int:
        return sum(self.made.values())

    def as_log(self) -> dict[str, Any]:
        return {"due": self.due, "made": self.made, "unexpected": self.unexpected, "without_seal": self.without_seal, "same": self.same, "left": self.left, "failed": self.failed,
                "errors": self.errors[:3], **({} if self.skipped is None else {"skipped": self.skipped})}


def run_pass(conn: psycopg.Connection[Any], *, code_version: str, clock: Callable[[], datetime] = now, timer: Callable[[], float] = time.monotonic, seconds: float = SECONDS,
             commit: bool = True) -> Report:
    """One pass: the accounts that are due, the oldest match first, each match in one snapshot. ``commit``: False leaves the caller's transaction as its own (tests)."""
    report = Report()
    got = conn.execute("SELECT pg_try_advisory_lock(%s)", (LOCK,)).fetchone()
    if not got or not (got[0] if not isinstance(got, Mapping) else next(iter(got.values()))):
        report.skipped = "another pass is running"
        return report
    began = timer()
    try:
        asked = due(conn, clock())
        if commit:
            conn.commit()  # each match is a transaction of its own
        report.due = len(asked)
        for n, (row, stage) in enumerate(asked):
            if timer() - began > seconds:
                report.left = len(asked) - n
                break
            fixture_id, kickoff, at = int(row["id"]), row["kickoff_at"], clock()
            try:
                with conn.transaction():
                    taken = look(conn, fixture_id, seal_id=row["seal_id"])
                    made = keep(conn, fixture_id, kickoff, stage, taken, at=at, code_version=code_version)
                    looked(conn, fixture_id, kickoff, at=at)
            except UNREADABLE as exc:
                error = f"{type(exc).__name__}: {exc}"[:200]
                report.failed += 1
                report.errors.append(f"{fixture_id}: {error}")
                log.warning("match_account.match_failed", fixture_id=fixture_id, error=error)
                with conn.transaction():
                    looked(conn, fixture_id, kickoff, at=at, error=error)
                continue
            if made is None:
                report.same += 1
                continue
            report.made[stage] = report.made.get(stage, 0) + 1
            report.without_seal += row["seal_id"] is None
            report.unexpected += bool(taken.content["surprise"] and taken.content["surprise"]["unexpected"])
    finally:
        if commit:
            conn.rollback()  # what was left half done; what was written is already committed
        conn.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))
        if commit:
            conn.commit()
    return report


__all__ = ["AGAIN", "EVERY_MINUTES", "JOB", "LOCK", "SETTLING", "SWITCH", "WAIT", "Report", "Taken", "due", "keep", "look", "looked", "mode", "run_pass", "stage_of"]
