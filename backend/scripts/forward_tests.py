"""The tests of the picks and of the page's figure that only matches still to be played can answer, each judged by itself on the first Monday that has its sample (IA-724). Reading only.

    python -m scripts.forward_tests     # how far each one is, and how many selections there are to measure the risks of a pick; nothing of how any of it goes

The protocols (``fbi.research.protocol``) that wait for a sample had nobody to judge them the day it came: somebody had to remember. The learning report of each Monday
(``scripts.learning_report``) does it now. Each test is asked as its own script asks it, by its own code, and it is asked twice at most: once with its sample and, where that says nothing,
once more with the larger one. What was answered stays answered, and is told once.

A test that cannot be read this Monday keeps where it was and is asked again the next one: it never holds the report back.

It decides nothing: what passes waits for the owner, and what does not leaves everything as it is. Exit 0 when every test could be read, 1 when one could not."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Final, Literal

import psycopg
from psycopg.rows import dict_row

from fbi.core.calendar import day_start, local_day
from fbi.core.config import settings
from fbi.parlays import one_match
from fbi.picks.ideas import catalogue, measure, units
from fbi.picks.parlays import forward as parlays
from fbi.research import fresh_figure, pick_risks, protocol, units_forward
from scripts import ia_counts_ahead, ia_fresh_figure, ia_pick_ideas, ia_units

READ_ONLY: Final = "-c TimeZone=UTC -c default_transaction_read_only=on -c statement_timeout=300000"
Conn = psycopg.Connection[dict[str, Any]]
State = Literal["en_marcha", "pasa", "no_pasa", "sin_respuesta"]
"""It has not its sample yet, it met what it asked, it did not, or twice asked nobody knows."""
VERDICTS: Final[Mapping[str, str]] = {"PASA": "pasa", "NO PASA": "no_pasa", "INCONCLUSO": "inconcluso", "SIGUE": "inconcluso", "pasa": "pasa", "no_pasa": "no_pasa", "inconcluso": "inconcluso"}
"""What each judge calls its answer."""
NOT_YET: Final = "sin_muestra"


@dataclass(frozen=True, slots=True)
class Seen:
    """What there is of a test: how many of what it asks, in how many days, and its judge. ``judge(taken)``: the answer of the look that comes after the ones taken, None without its sample."""

    have: int
    days: int
    judge: Callable[[int], dict[str, Any] | None]


@dataclass(frozen=True, slots=True)
class Forward:
    protocol: str
    counts: str
    """Under what name its answer says of how many it was."""
    sizes: tuple[int, int]
    """What each of its two looks asks for."""
    days: tuple[int, int] | None
    """And in how many days, where its protocol says so."""
    read: Callable[[Conn, datetime], Seen]


def _verdict(found: Mapping[str, Any]) -> dict[str, Any] | None:
    return None if found["verdict"] == NOT_YET else dict(found)


def _hour(conn: Conn, at: datetime) -> Seen:
    found = fresh_figure.read(conn, since=datetime.fromisoformat(ia_fresh_figure.SINCE).replace(tzinfo=UTC), until=at)
    there = fresh_figure.progress(found)
    return Seen(there["matches"], there["days"], lambda taken: _verdict(fresh_figure.judge(found, widened=taken > 0)))


def _picks(version: str, key: str) -> Callable[[Conn, datetime], Seen]:
    """The picks born from the reading of their match; the ones of the corners, the cards and the shots apart."""

    def read(conn: Conn, at: datetime) -> Seen:
        rows = [r for r in conn.execute(ia_pick_ideas.KEPT_SQL, {"versions": [version], "since": ia_pick_ideas.SINCE}).fetchall() if r["kickoff_at"] < at]
        done = ia_pick_ideas.settled(rows)
        whole = [r for r in done if r.closing is not None]

        def judge(taken: int) -> dict[str, Any] | None:
            return None if measure.ready(done, taken=taken) is None else measure.verdict(done, seed=protocol.require(key).seed, taken=taken, protocol=key)

        return Seen(len(whole), len({r.day for r in whole}), judge)

    return read


def _counts_ahead(conn: Conn, at: datetime) -> Seen:
    _, chosen = ia_counts_ahead.chosen(conn, status="finished", since=ia_counts_ahead.SINCE, until=at - ia_counts_ahead.SETTLED_AFTER)
    rows = ia_counts_ahead.graded(conn, chosen)
    days = len({r.day for r in rows})

    def judge(taken: int) -> dict[str, Any] | None:
        asked, least, reach = ia_counts_ahead.LOOKS[taken]
        return ia_counts_ahead.reading(rows, look=taken + 1, reach=reach) if len(rows) >= asked and days >= least else None

    return Seen(len(rows), days, judge)


def _prices(conn: Conn, at: datetime) -> Seen:
    rows = ia_units.prices(conn, day_start(date.fromisoformat(ia_units.SINCE)), at)
    return Seen(len(rows), len({r.day for r in rows}), lambda taken: _verdict(units_forward.judge_prices(rows, widened=taken > 0)))


def _reasons(conn: Conn, at: datetime) -> Seen:
    rows = [r for r in units_forward.read_picks(conn, rule=units.RULE) if r.closing is not None]
    return Seen(len(rows), len({r.day for r in rows}), lambda taken: _verdict(units_forward.judge_reasons(rows, widened=taken > 0)))


def _shares(conn: Conn, at: datetime) -> Seen:
    rows = units_forward.read_picks(conn, rule=units.RULE)
    return Seen(len(rows), len({r.day for r in rows}), lambda taken: _verdict(units_forward.judge_shares(rows, widened=taken > 0)))


def _parlays(conn: Conn, at: datetime) -> Seen:
    until = min(local_day(at), parlays.waiting(conn) or local_day(at))
    rows = [r for r in parlays.read(conn) if r.day < until]
    there = parlays.counted(rows)
    return Seen(len(there), len({r.day for r in there}), lambda taken: _verdict(parlays.judge(rows, widened=taken > 0)))


def _one_match(conn: Conn, at: datetime) -> Seen:
    rows = one_match.read(conn, since=day_start(one_match.SINCE), until=at)
    return Seen(len(rows), len({r.day for r in rows}), lambda taken: _verdict(one_match.judge(rows, widened=taken > 0)))


TESTS: Final[tuple[Forward, ...]] = (
    Forward(fresh_figure.PROTOCOL, "matches", (fresh_figure.MIN_MATCHES, fresh_figure.WIDENED), (fresh_figure.MIN_DAYS, fresh_figure.MIN_DAYS), _hour),
    Forward(measure.PROTOCOL, "size", measure.LOOKS, (measure.MIN_DAYS, measure.MIN_DAYS), _picks(catalogue.VERSION, measure.PROTOCOL)),
    Forward(measure.COUNTS_PROTOCOL, "size", measure.LOOKS, (measure.MIN_DAYS, measure.MIN_DAYS), _picks(catalogue.COUNTS_VERSION, measure.COUNTS_PROTOCOL)),
    Forward(ia_counts_ahead.PROTOCOL, "matches", (ia_counts_ahead.LOOKS[0][0], ia_counts_ahead.LOOKS[1][0]), (ia_counts_ahead.LOOKS[0][1], ia_counts_ahead.LOOKS[1][1]), _counts_ahead),
    Forward(units_forward.PRICES, "selections", units_forward.PRICES_ASKED, (units_forward.PRICES_DAYS, units_forward.PRICES_DAYS), _prices),
    Forward(units_forward.REASONS, "picks", units_forward.REASONS_ASKED, None, _reasons),
    Forward(units_forward.SHARES, "picks", units_forward.SHARES_ASKED, None, _shares),
    Forward(parlays.PROTOCOL, "parlays", parlays.ASKED, (parlays.DAYS, parlays.DAYS), _parlays),
    Forward(one_match.PROTOCOL, "matches", one_match.ASKED, (one_match.DAYS, one_match.DAYS), _one_match))
"""In the order they are told: the page's figure, its picks, the prices of the corners, the cards and the shots, the units, the parlays, and several things of one match."""


def before(earlier: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """Where the last report that had them left each test. ``earlier``: the reports of before, the oldest first."""
    return next(({str(t["protocol"]): t for t in r["tests"]} for r in reversed(earlier) if r.get("tests")), {})


def _row(t: Forward, *, looks: int, state: State, have: int, days: int, answer: Mapping[str, Any] | None = None) -> dict[str, Any]:
    step = min(looks, 1) if state == "en_marcha" else max(0, looks - 1)
    return {"protocol": t.protocol, "looks": looks, "state": state, "have": have, "asked": t.sizes[step], "days": days, "asked_days": None if t.days is None else t.days[step],
            "answer": None if answer is None else dict(answer)}


def ask(t: Forward, conn: Conn, at: datetime, was: Mapping[str, Any] | None) -> dict[str, Any]:
    """Where a test stands on a Monday. ``answer``: what it said this very Monday and of how many (``n``), None on any other."""
    looks = 0 if was is None else int(was["looks"])
    if was is not None and was["state"] != "en_marcha":
        return {**was, "answer": None}
    seen = t.read(conn, at)
    found = seen.judge(looks)
    if found is None:
        return _row(t, looks=looks, state="en_marcha", have=seen.have, days=seen.days)
    verdict, looks = VERDICTS[str(found["verdict"])], looks + 1
    state: State = "pasa" if verdict == "pasa" else "no_pasa" if verdict == "no_pasa" else "en_marcha" if looks < len(t.sizes) else "sin_respuesta"
    return _row(t, looks=looks, state=state, have=seen.have, days=seen.days, answer={**found, "verdict": verdict, "n": int(found[t.counts])})


def asked(conn: Conn, at: datetime, earlier: Sequence[Mapping[str, Any]], *, tests: Sequence[Forward] = TESTS) -> tuple[list[dict[str, Any]], list[str]]:
    """(where every test stands, the ones that could not be read). Only the days of Bogotá that are over by ``at`` are read, so that a sample is the same at whatever hour it is asked; and a
    test that could not be read stays where it was."""
    was, out, failed = before(earlier), [], []
    whole = day_start(local_day(at))
    for t in tests:
        try:
            out.append(ask(t, conn, whole, was.get(t.protocol)))
        except Exception as exc:
            failed.append(f"{t.protocol}: {type(exc).__name__}")
            out.append({**was[t.protocol], "answer": None} if t.protocol in was else _row(t, looks=0, state="en_marcha", have=0, days=0))
    return out, failed


def main(argv: Sequence[str] | None = None) -> int:
    argparse.ArgumentParser(prog="forward_tests", description=(__doc__ or "").split("\n")[0]).parse_args(argv)
    at = day_start(local_day(datetime.now(UTC)))
    with psycopg.connect(settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row, autocommit=True) as conn:
        rows, failed = asked(conn, at, [])
        risks = pick_risks.progress(pick_risks.read(conn, until=at))
    for r in rows:
        sys.stdout.write(json.dumps({k: r[k] for k in ("protocol", "have", "asked", "days", "asked_days")} | {"ready": r["answer"] is not None}, ensure_ascii=False) + "\n")
    sys.stdout.write(json.dumps({"protocol": pick_risks.PROTOCOL, **risks}, ensure_ascii=False) + "\n")
    sys.stderr.write("".join(f"{f}\n" for f in failed))
    return 1 if failed else 0


__all__ = ["READ_ONLY", "TESTS", "Forward", "Seen", "State", "ask", "asked", "before"]


if __name__ == "__main__":
    raise SystemExit(main())
