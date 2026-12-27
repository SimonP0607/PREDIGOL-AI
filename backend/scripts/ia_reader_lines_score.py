"""What the board of prices tells a reader, against what happened (sixth axis, IA-571, ``reader_lines-v1``). Read only.

    python -m scripts.ia_reader_lines_score --days 7
    python -m scripts.ia_reader_lines_score --days 7 --json
    python -m scripts.ia_reader_lines_score --days 7 --match off      # the corners, the cards and the shots without their match (IA-582, IA-578); ``on``: with it

Each finished match of the window is read again as of its kick-off with the function the board uses (``fbi.api.services.reader_lines.read``) and
every line that passed the measurement is graded, priced or not, with the settlement rule of its market. It is the check of
``fbi/market/reader_lines.json`` on matches that file never saw: a market whose distance leaves its limits here is one to measure again.
What a reader was told as «less than 1 %» or «more than 99 %» (IA-597) is graded apart, market by market, every score up to ten goals a side included.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.api.repositories import Conn
from fbi.api.services import forecast as forecast_service
from fbi.api.services import reader_lines
from fbi.core.config import settings
from fbi.market import reader_lines as rl
from fbi.market.catalogue import market_key_for
from fbi.market.rules import Rule, rule_for
from fbi.odds.quote_taxonomy import BetSpec, catalogue_specs
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
MATCHES_SQL: Final = """
SELECT f.id, f.kickoff_at FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
 WHERE c.is_tracked AND f.status_group = 'finished' AND f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
 ORDER BY f.kickoff_at, f.id
"""
OUTCOMES_SQL: Final = "SELECT o.* FROM market.fixture_outcomes o WHERE o.fixture_id = ANY(%(ids)s::bigint[])"
BATCH: Final = 200


@dataclass(frozen=True, slots=True)
class Asked:
    """One figure of the file: a market, a line, an outcome, and what grades it."""

    unit: str
    line: Decimal
    selection: str
    spec: BetSpec
    rule: Rule


@dataclass(slots=True)
class Tally:
    said: list[float] = field(default_factory=list)
    happened: list[float] = field(default_factory=list)

    def add(self, p: float, won: bool) -> None:
        self.said.append(p)
        self.happened.append(float(won))

    def as_dict(self) -> dict[str, float | int]:
        n = len(self.said)
        p, y = sum(self.said) / n, sum(self.happened) / n
        return {"graded": n, "said": round(p, 4), "happened": round(y, 4), "distance": round(p - y, 4),
                "error": round(math.sqrt(sum(x * (1 - x) for x in self.said)) / n, 4)}


def graded_units() -> dict[str, tuple[BetSpec, Rule]]:
    """What the catalogue can grade: the unit of a market -> its bet and its settlement rule."""
    specs: dict[str, tuple[BetSpec, Rule]] = {}
    for spec in catalogue_specs():
        key, rule = market_key_for(spec), rule_for(spec)
        if key is not None and rule is not None:
            specs.setdefault(key, (spec, rule))
    return specs


def asked(gate: rl.Gate) -> list[Asked]:
    """Every figure the gate lets through whose market the catalogue can grade, the bets the page reads off the book alone included. Of a market of
    two outcomes, the one that was measured."""
    specs = graded_units()

    def told(unit: str, line: Decimal, selection: str) -> bool:
        return gate.allows_one(unit, line, selection) if unit in rl.OPEN_UNITS else gate.allows(unit, line)

    return [Asked(unit, line, selection, *specs[unit]) for unit, line, selection in sorted(gate.shapes) if unit in specs and told(unit, line, selection)]


SCORES: Final = tuple(f"{h}:{a}" for h in range(11) for a in range(11))


def at_an_end(gate: rl.Gate) -> list[Asked]:
    """What may be told as «less than 1 %» or «more than 99 %»: every line that was measured of the markets where the saying holds, and every score."""
    specs = graded_units()
    keys = {k for k in gate.shapes if k[0] in gate.ends} | {(unit, rl.ZERO, s) for unit in gate.ends if unit.startswith("CS") for s in SCORES}
    return [Asked(unit, line, selection, *specs[unit]) for unit, line, selection in sorted(keys) if unit in specs]


def grade_the_ends(lines: reader_lines.ReaderLines, wanted: Iterable[Asked], outcome: Mapping[str, Any], into: Mapping[str, Tally]) -> None:
    """What was told as hardly ever, against what happened; «more than 99 %» is the same said of the other side."""
    for a in wanted:
        fig = lines.end(a.unit, a.selection, a.line)
        if fig is None:
            continue
        status = settle_numbers(a.rule, a.spec.kind, a.spec.subject, a.selection, a.line, outcome)
        if status in (Status.WIN, Status.LOSS):
            low = fig.p < 0.5
            into[a.unit].add(fig.p if low else 1.0 - fig.p, (status == Status.WIN) is low)


def grade(lines: reader_lines.ReaderLines, wanted: Iterable[Asked], outcome: Mapping[str, Any], into: Mapping[tuple[str, Decimal, str], Tally]) -> int:
    """The figures of one match against what it gave; how many were graded. A bet given back, or one its columns cannot grade, is not counted."""
    n = 0
    for a in wanted:
        fig = lines.figure(a.unit, a.selection, a.line)
        if fig is None:
            continue
        status = settle_numbers(a.rule, a.spec.kind, a.spec.subject, a.selection, a.line, outcome)
        if status in (Status.WIN, Status.LOSS):
            into[(a.unit, a.line, a.selection)].add(fig.p, status == Status.WIN)
            n += 1
    return n


def score(conn: Conn, *, since: datetime, until: datetime, gate: rl.Gate | None = None, match: bool | None = None) -> dict[str, Any]:
    """``match``: whether the counts are read off the ones stated with their match (None: as ``FBI_FAMILY_MATCH`` says)."""
    chosen = gate or rl.load()
    wanted, hardly = asked(chosen), at_an_end(chosen)
    tallies: dict[tuple[str, Decimal, str], Tally] = defaultdict(Tally)
    ends: dict[str, Tally] = defaultdict(Tally)
    matches = conn.execute(MATCHES_SQL, {"since": since, "until": until}).fetchall()
    read = with_figures = 0
    for i in range(0, len(matches), BATCH):
        part = matches[i:i + BATCH]
        outcomes = {r["fixture_id"]: r for r in conn.execute(OUTCOMES_SQL, {"ids": [m["id"] for m in part]}).fetchall()}
        for m in part:
            if m["id"] not in outcomes:
                continue
            read += 1
            stated = [r for r in forecast_service.stated_rows(conn, m["id"], at=m["kickoff_at"]) if r["calibration"] == forecast_service.CALIBRATED]
            lines = reader_lines.read(conn, m["id"], at=m["kickoff_at"], stated=stated, gate=chosen, match=match)
            with_figures += bool(lines is not None and grade(lines, wanted, outcomes[m["id"]], tallies))
            if lines is not None:
                grade_the_ends(lines, hardly, outcomes[m["id"]], ends)
    by_unit: dict[str, Tally] = defaultdict(Tally)
    for (unit, _, _), t in tallies.items():
        by_unit[unit].said += t.said
        by_unit[unit].happened += t.happened
    return {"version": rl.VERSION, "since": since.isoformat(), "until": until.isoformat(), "matches": len(matches), "read": read, "with_figures": with_figures,
            "markets": {u: t.as_dict() for u, t in sorted(by_unit.items())}, "ends": {u: t.as_dict() for u, t in sorted(ends.items())},
            "lines": [{"unit": u, "line": float(ln), "selection": s, **t.as_dict()} for (u, ln, s), t in sorted(tallies.items())]}


def _points(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",")


def table(report: Mapping[str, Any]) -> str:
    out = [f"Partidos terminados: {report['matches']} · leídos: {report['read']} · con cifras al lado de sus cuotas: {report['with_figures']}",
           f"{'mercado':20} {'cifras':>8} {'dijimos':>8} {'ocurrió':>8} {'distancia':>10}"]
    for unit, t in report["markets"].items():
        out.append(f"{unit:20} {t['graded']:>8} {_points(t['said']):>8} {_points(t['happened']):>8} {_points(t['distance']):>10}")
    if report["ends"]:
        out.append(f"{'«menos del 1 %»':20} {'cifras':>8} {'dijimos':>8} {'ocurrió':>8}   (en tanto por ciento; «más del 99 %» cuenta por su contrario)")
        out += [f"{unit:20} {t['graded']:>8} {100 * t['said']:>8.2f} {100 * t['happened']:>8.2f}".replace(".", ",") for unit, t in report["ends"].items()]
    return "\n".join(out)


def main(argv: Sequence[str] | None = None, *, now: datetime | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_reader_lines_score", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--days", type=float, default=7.0, help="the kick-offs of the last DAYS days (default 7)")
    ap.add_argument("--wait-hours", type=float, default=30.0, help="leave out the matches of the last hours (default 30: the cards settle a day after a match)")
    ap.add_argument("--match", choices=("on", "off"), help="the corners, the cards and the shots with their match or without it (default: what FBI_FAMILY_MATCH says)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the reading as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    args = ap.parse_args(argv)
    until = (now or datetime.now(UTC)) - timedelta(hours=args.wait_hours)
    try:
        with psycopg.connect(args.dsn or settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row, autocommit=True) as conn:
            report = score(conn, since=until - timedelta(days=args.days), until=until, match=None if args.match is None else args.match == "on")
    except psycopg.Error as exc:
        print(f"no se pudo leer: {type(exc).__name__}", file=sys.stderr)
        return CANNOT
    print(json.dumps(report, ensure_ascii=False) if args.as_json else table(report))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
