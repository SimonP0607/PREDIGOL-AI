"""The questions of the parlay laboratory, asked once a week of combinations that share no match (IA-727, ``fbi.parlaylab.answers``). Reading only.

    python -m scripts.lab_answers     # how many combinations each question has on each side, and in how many days; nothing of how any of it goes

The learning report of each Monday (``scripts.learning_report``) asks them and keeps what it was told: an answer given is not asked again. Beside them goes how each kind of combination went in
the last ``TABLE``. Exit 0 when they could be read."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.core.calendar import local_day
from fbi.core.config import settings
from fbi.parlaylab import answers
from fbi.parlaylab.patterns import Hypothesis
from fbi.picks import parlay_lab_report
from fbi.picks import parlay_lab_store as store

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=300000"
TABLE: Final = timedelta(days=60)
Conn = psycopg.Connection[Any]


def last(earlier: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """Where each question was the last Monday they were asked. ``earlier``: the reports of before, the oldest first."""
    return next(({str(q["key"]): q for q in r["lab"]["questions"]} for r in reversed(earlier) if r.get("lab")), {})


def read(conn: Conn, at: datetime, kept: Mapping[str, Mapping[str, Any]]) -> tuple[list[Hypothesis], list[dict[str, Any]], date]:
    """The questions, every combination that can count for the ones still open or for the table, and the last day that is whole."""
    questions = parlay_lab_report.hypotheses_from(store.load_hypotheses(conn))
    until = local_day(at - answers.WAIT)
    since = min([at - answers.WAIT - TABLE, *(h.registered_at for h in answers.still_open(questions, kept))])
    return questions, store.load_settled(conn, since=since, until=until), until


def asked(conn: Conn, at: datetime, earlier: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """Every question with where it stands, and how each kind of combination went; None while the laboratory has no question."""
    kept = last(earlier)
    questions, rows, until = read(conn, at, kept)
    if not questions:
        return None
    recent = [r for r in rows if r["day"] > until - TABLE]
    return {"version": answers.VERSION, "until": until.isoformat(), "questions": answers.answers(questions, rows, until=until, kept=kept), "table": answers.table(recent, until=until)}


def main(argv: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(prog="lab_answers", description=(__doc__ or "").split("\n")[0]).parse_args(argv)
    at = datetime.now(UTC)
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
        questions, rows, until = read(conn, at, {})
    print(f"{len(rows)} combinations settled up to {until}")
    for h in questions:
        days, enough = answers.sample(h, rows, until=until)
        print(f"{h.key}: {sum(len(g) for _, g, _ in days)} and {sum(len(b) for _, _, b in days)} of {answers.MIN_CLUSTERS_TEST}, in {len(days)} of {answers.MIN_DAYS} days{' - it can be answered' if enough else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
