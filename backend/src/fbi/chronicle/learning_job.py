"""The report of each Monday (IA-674): what the accounts of the week leave to learn, kept in ``intel.learning_reports`` and sent to the owner. Started by the worker, in a process of its
own (``scripts.learning_report``, PM-13-05).

The week told goes from Sunday to Saturday, in his calendar: on Monday morning the matches of Saturday night have their firm account, and the ones of Sunday do not yet. A report is
made once and never written over (append-only): running it again the same Monday says the one that was made, and sends nothing.

It reads the accounts and the seals they were made against, the verdicts of the tests, the corrections the alarm withdrew, the hypotheses by where they stand and what waits for his
signature. What is asked of the matches themselves - the tests that wait for a sample and, once a month, the risks of a pick - comes already asked (``Measured``, IA-724): it takes minutes to
read and it may fail, and the report is made all the same. Database only: no provider and no language model, and nothing it says moves a probability, a threshold or a pick.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from fbi.api.services import competition_words
from fbi.api.services.aftermath import account, both, facts, learning, seal
from fbi.core.calendar import day_start, local_day
from fbi.intel import calibration_watch
from fbi.research import cycle_state, exp_protocol, learned

JOB: Final = "learning_report"
SWITCH: Final = "FBI_LEARNING_REPORT"
HOUR, MINUTE = 12, 15
"""UTC, on Mondays: a quarter past seven in the morning for him."""
BEGAN: Final = date(2026, 12, 31)
"""The day the first match was sealed: nothing of before is in a report."""

ACCOUNTS_SQL: Final = """
SELECT DISTINCT ON (a.fixture_id) a.fixture_id, a.kickoff_at, cs.competition_id, jsonb_build_object('expected', a.content->'expected', 'reading', a.content->'reading',
         'played', jsonb_build_object('home', jsonb_build_object('eleven', a.content#>'{played,home,eleven}'), 'away', jsonb_build_object('eleven', a.content#>'{played,away,eleven}')),
         'surprise', a.content->'surprise', 'happened', jsonb_build_object('result', a.content#>'{happened,result}')) AS content,
       CASE WHEN s.id IS NOT NULL THEN jsonb_build_object('stated', s.content->'stated', 'line_ups', s.content->'line_ups') END AS seal
  FROM intel.match_accounts a JOIN core.fixtures f ON f.id = a.fixture_id AND f.kickoff_at = a.kickoff_at JOIN core.competition_seasons cs ON cs.id = f.competition_season_id
  LEFT JOIN intel.match_seals s ON s.id = a.seal_id
 WHERE a.kickoff_at >= %(since)s AND a.kickoff_at < %(until)s AND a.version = %(version)s AND a.stage <> %(provisional)s
 ORDER BY a.fixture_id, a.made_at DESC, a.id DESC
"""
"""The newest firm account of each match, and of its seal what was said."""
NAMES_SQL: Final = "SELECT id, name, country FROM core.competitions WHERE id = ANY(%(ids)s::bigint[])"
VERDICTS_SQL: Final = """
SELECT v.id, v.experiment, v.verdict, coalesce((v.population->>'matches_judged')::int, v.n) AS n, v.mean, v.low, v.high, v.recorded_at AS at
  FROM analytics.experiment_verdicts v WHERE v.recorded_at >= %(since)s AND v.recorded_at < %(at)s ORDER BY v.id
"""
"""The verdicts of the week. The report says how many matches there are behind each: a sample of selections, of cases or of days says them apart (``matches_judged``)."""
WITHDRAWN_SQL: Final = """
SELECT p.id, p.market_key AS market, p.criteria->'watch' AS criteria FROM intel.promotions p
 WHERE p.entity = 'calibrator' AND p.gate_version = %(alarm)s AND p.to_role = 'RETIRED' AND p.criteria ? 'watch' AND p.at >= %(since)s AND p.at < %(at)s ORDER BY p.id
"""
"""What the alarm withdrew, with what it had seen. A correction that leaves because a better one came is not its doing."""
HYPOTHESES_SQL: Final = """
SELECT count(*) FILTER (WHERE h.status = 'PROPOSED') AS waiting, count(*) FILTER (WHERE h.status = ANY(%(testing)s)) AS in_test,
       count(*) FILTER (WHERE h.status = 'ARCHIVED' AND h.decided_at >= %(since)s AND h.stage_history->-1->>'by' = 'rule') AS archived
  FROM analytics.research_hypotheses h
"""
HIS_YES_SQL: Final = "SELECT count(*) AS n FROM ai.change_proposals p WHERE NOT EXISTS (SELECT 1 FROM ai.change_signatures s WHERE s.proposal_id = p.id)"
EARLIER_SQL: Final = "SELECT r.week, r.content FROM intel.learning_reports r WHERE r.version = %(version)s ORDER BY r.week"
KEEP_SQL: Final = """
INSERT INTO intel.learning_reports (week, version, since, until, made_at, conclusions, content, digest, code_version)
VALUES (%(week)s, %(version)s, %(since)s, %(until)s, %(at)s, %(conclusions)s, %(content)s, %(digest)s, %(code)s) ON CONFLICT (week, version) DO NOTHING RETURNING id
"""


def mode(env: Mapping[str, str] | None = None) -> str:
    """``on`` unless the switch says ``off``: the owner asked for the report on 31-dic-2026 and it costs nothing."""
    word = (os.environ if env is None else env).get(SWITCH, "on").strip().lower()
    return "off" if word in ("off", "0", "no", "false") else "on"


def week_of(at: datetime) -> date:
    """The Monday of his week."""
    day = local_day(at)
    return day - timedelta(days=day.weekday())


def ends(week: date) -> datetime:
    """The last moment the report of a Monday knows of: the end of Saturday."""
    return day_start(week - timedelta(days=1))


@dataclass(frozen=True, slots=True)
class Measured:
    """What was asked of the matches themselves, and not of their accounts (``scripts.learning_report.asked``)."""

    tests: Sequence[Mapping[str, Any]] = ()
    risks: Mapping[str, Any] | None = None
    lab: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class Made:
    week: date
    content: dict[str, Any]
    kept: bool
    """False: the report of this Monday was already there, and this is the one that was."""

    @property
    def rows(self) -> int:
        return int(self.kept)


def _rows(conn: psycopg.Connection[Any], sql: str, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def accounts(conn: psycopg.Connection[Any], since: datetime, until: datetime) -> list[learning.Account]:
    return [learning.Account(int(r["fixture_id"]), r["kickoff_at"], int(r["competition_id"]), r["content"], r["seal"])
            for r in _rows(conn, ACCOUNTS_SQL, {"since": since, "until": until, "version": account.VERSION, "provisional": account.PROVISIONAL})]


def names(conn: psycopg.Connection[Any], of: Sequence[learning.Account]) -> dict[int, tuple[str, str]]:
    """Each competition by the page's name and its country, in Spanish and in English: there are nine Premier Leagues."""
    found = _rows(conn, NAMES_SQL, {"ids": sorted({a.competition for a in of})})
    return {int(r["id"]): competition_words.listed(r["name"], r["country"]) for r in found}


def kept(conn: psycopg.Connection[Any], week: date) -> dict[str, Any] | None:
    """The report of a Monday, when it was made."""
    found = _rows(conn, "SELECT r.content FROM intel.learning_reports r WHERE r.week = %(week)s AND r.version = %(version)s", {"week": week, "version": learning.VERSION})
    return dict(found[0]["content"]) if found else None


def earlier(conn: psycopg.Connection[Any], week: date) -> list[dict[str, Any]]:
    """The reports of the Mondays before one, the oldest first."""
    return [r["content"] for r in _rows(conn, EARLIER_SQL, {"version": learning.VERSION}) if r["week"] < week]


def given(conn: psycopg.Connection[Any], week: date, at: datetime, measured: Measured) -> learning.Given:
    """Everything the report of a Monday is made of."""
    until, began = ends(week), day_start(BEGAN)
    before = earlier(conn, week)
    waiting, _ = learning.standing(before, until)
    asking = facts.looked(before)[0] < len(facts.LOOKS) or not both.looked(before)[1]  # while a test of its own is being asked, every match counts
    since = began if asking else max(began, min([until - learning.WINDOW, *(o.until for o in waiting)]))
    held = accounts(conn, since, until)
    titles = {key: p.title for key, p in exp_protocol.EXPERIMENTS.items()}
    verdicts = [{**r, "title": titles.get(r["experiment"], r["experiment"])} for r in _rows(conn, VERDICTS_SQL, {"since": began, "at": at})]
    testing = [cycle_state.ACCEPTED, cycle_state.RUNNING, cycle_state.SHADOW]
    counts = {**_rows(conn, HYPOTHESES_SQL, {"testing": testing, "since": until - timedelta(days=7)})[0], "his_yes": _rows(conn, HIS_YES_SQL, {})[0]["n"]}
    return learning.Given(week, until, held, names(conn, held), learned.standing(s for s in learned.STUDIES if s.on < week), verdicts, _rows(conn, WITHDRAWN_SQL, {"since": began, "at": at, "alarm": calibration_watch.VERSION}), before,
                          {k: int(v) for k, v in counts.items()}, measured.tests, measured.risks, measured.lab)


def make(conn: psycopg.Connection[Any], *, at: datetime, code_version: str, keep: bool = True, measured: Measured | None = None) -> Made:
    """The report of the Monday of ``at``: the one that is kept, or a new one. ``measured``: what the matches themselves answered; nothing of it without it."""
    week = week_of(at)
    if (there := kept(conn, week)) is not None:
        return Made(week, there, False)
    content = learning.report(given(conn, week, at, measured or Measured()))
    if not keep:
        return Made(week, content, False)
    until = ends(week)
    row = conn.execute(KEEP_SQL, {"week": week, "version": learning.VERSION, "since": until - timedelta(days=7), "until": until, "at": at, "conclusions": len(content["conclusions"]),
                                  "content": Jsonb(content), "digest": seal.digest(content), "code": code_version}).fetchone()
    return Made(week, content, row is not None)


__all__ = ["BEGAN", "HOUR", "JOB", "MINUTE", "SWITCH", "Made", "Measured", "accounts", "earlier", "ends", "given", "kept", "make", "mode", "week_of"]
