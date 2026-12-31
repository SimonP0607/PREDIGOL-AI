"""What the board of prices tells a reader, against what happened (sixth axis, IA-571, ``reader_lines-v1``). Read only.

    python -m scripts.ia_reader_lines_score --days 7
    python -m scripts.ia_reader_lines_score --days 7 --json
    python -m scripts.ia_reader_lines_score --days 7 --match off      # the corners, the cards and the shots without their match (IA-582, IA-578); ``on``: with it
    python -m scripts.ia_reader_lines_score --days 7 --houses         # and beside what the houses said of the same selections just before the kick-off (IA-681)
    python -m scripts.ia_reader_lines_score --days 7 --houses --figures > week.jsonl    # every figure on a line of its own, to cut the week any other way

Each finished match of the window is read again as of its kick-off with the function the board uses (``fbi.api.services.reader_lines.read``) and
every line that passed the measurement is graded, priced or not, with the settlement rule of its market. It is the check of
``fbi/market/reader_lines.json`` on matches that file never saw: a market whose distance leaves its limits here is one to measure again.
What a reader was told as «less than 1 %» or «more than 99 %» (IA-597) is graded apart, market by market, every score up to ten goals a side included.

``--houses`` (IA-681, the owner's sixth axis: «lo que dijimos, lo que ocurrió y lo que decían las casas»): of the figures three houses or more also priced, their own probability - the last
prices before the kick-off with the margin taken out, as ``fbi.families.versus`` reads them - on the same matches and the same selections, and who was nearer (log loss), with an error that
counts the match and not the line: the lines of one match are not independent. The result, the goals and both sides scoring already weigh the houses' price (their calibrators read it), so
being near them there is no feat; the counts and the halves do not.

``bands`` (IA-681): tenth by tenth of what was said, whatever the market. A market whose outcomes exclude each other always says and gives the same in all - the outcomes of a match add up to one -,
so its row of the table by markets tells nothing by itself: whether 30 % comes in three times out of ten is read here.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when it ran, 2 when it cannot.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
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
from fbi.families import versus
from fbi.market import reader_lines as rl
from fbi.market.catalogue import market_key_for
from fbi.market.rules import Rule, rule_for
from fbi.odds.quote_taxonomy import BetSpec, catalogue_specs
from fbi.picks.count_settlement import settle_numbers
from fbi.picks.settlement import Status

OK, CANNOT = 0, 2
CLOSE: Final = "close"
"""The moment the houses are read at: their last price before the kick-off (``versus.REFERENCES``)."""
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


@dataclass(frozen=True, slots=True)
class Said:
    """One figure of one match with what happened: to set it beside what the houses said."""

    fixture_id: int
    unit: str
    line: Decimal
    selection: str
    p: float
    won: int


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


def grade(lines: reader_lines.ReaderLines, wanted: Iterable[Asked], outcome: Mapping[str, Any], into: Mapping[tuple[str, Decimal, str], Tally], *,
          fixture_id: int = 0, kept: list[Said] | None = None) -> int:
    """The figures of one match against what it gave; how many were graded. A bet given back, or one its columns cannot grade, is not counted. ``kept``: where each one is left."""
    n = 0
    for a in wanted:
        fig = lines.figure(a.unit, a.selection, a.line)
        if fig is None:
            continue
        status = settle_numbers(a.rule, a.spec.kind, a.spec.subject, a.selection, a.line, outcome)
        if status in (Status.WIN, Status.LOSS):
            into[(a.unit, a.line, a.selection)].add(fig.p, status == Status.WIN)
            if kept is not None:
                kept.append(Said(fixture_id, a.unit, a.line, a.selection, fig.p, int(status == Status.WIN)))
            n += 1
    return n


def by_band(kept: Iterable[Said]) -> list[dict[str, float | int]]:
    """Tenth by tenth of the probability that was told: how many figures and matches, what was said, what happened, how far apart and the error of that - of the match, not of the line: the
    lines of a match are not independent -, never less than what chance alone would do to figures that are right (what hardly ever happens did not happen: that is not a figure without error)."""
    tenths: dict[int, list[Said]] = defaultdict(list)
    for s in kept:
        tenths[min(int(s.p * 10), 9)].append(s)
    out: list[dict[str, float | int]] = []
    for tenth, members in sorted(tenths.items()):
        n = len(members)
        away = sum(m.p - m.won for m in members) / n
        by_match: dict[int, float] = defaultdict(float)
        for m in members:
            by_match[m.fixture_id] += m.p - m.won - away
        out.append({"from": tenth / 10, "graded": n, "matches": len(by_match), "said": round(sum(m.p for m in members) / n, 4), "happened": round(sum(m.won for m in members) / n, 4),
                    "distance": round(away, 4), "error": round(math.sqrt(max(sum(v * v for v in by_match.values()), sum(m.p * (1 - m.p) for m in members))) / n, 4)})
    return out


def figures(kept: Iterable[Said], fair: Mapping[versus.FairKey, tuple[float, int]]) -> Iterator[list[Any]]:
    """Every figure as it is printed: match, market, line, outcome, what was said, whether it happened, what the houses said just before the kick-off and how many they were (None, 0: no price)."""
    for s in kept:
        p, books = fair.get((CLOSE, s.fixture_id, s.unit, s.line, s.selection), (None, 0))
        yield [s.fixture_id, s.unit, float(s.line), s.selection, round(s.p, 5), s.won, None if p is None else round(p, 5), books]


def against(kept: Iterable[Said], fair: Mapping[versus.FairKey, tuple[float, int]]) -> dict[str, Any]:
    """The figures the houses priced too, in all and market by market: what the page said, what they said, what happened and the log loss of each. ``nearer`` is above zero when the page was
    the nearer one."""
    members = [versus.Pair("page", CLOSE, s.unit, s.fixture_id, s.p, found[0], s.won, found[1], s.line, s.selection) for s in kept
               if versus.comparable(s.line) and (found := fair.get((CLOSE, s.fixture_id, s.unit, s.line, s.selection))) is not None and found[1] >= versus.MIN_BOOKS]

    def told(pairs: Sequence[versus.Pair]) -> dict[str, float | int]:
        b = versus.block(pairs)
        return {"graded": b["n"], "matches": b["fixtures"], "said": round(b["mean_p_model"], 4), "houses": round(b["mean_p_market"], 4), "happened": round(b["observed"], 4),
                "loss": round(b["log_loss_model"], 5), "houses_loss": round(b["log_loss_market"], 5), "nearer": round(b["market_minus_model"], 5), "error": round(b["se"], 5),
                "books": round(b["mean_books"], 1)}

    by_unit: dict[str, list[versus.Pair]] = defaultdict(list)
    for m in members:
        by_unit[m.key].append(m)
    return {"all": told(members) if members else None, "markets": {unit: told(pairs) for unit, pairs in sorted(by_unit.items())}}


def houses_of(conn: Conn, kept: Sequence[Said], *, since: datetime) -> dict[versus.FairKey, tuple[float, int]]:
    """What the houses said of the markets a fair price can be read of, for the matches that were told something."""
    kinds = {unit: spec.kind for unit, (spec, _) in graded_units().items()}
    keys = sorted({s.unit for s in kept if kinds.get(s.unit) in versus.OUTCOMES})
    return versus.read_prices(conn, fixtures={s.fixture_id for s in kept}, keys=keys, since=since)[0]


def score(conn: Conn, *, since: datetime, until: datetime, gate: rl.Gate | None = None, match: bool | None = None, houses: bool = False,
          each: Callable[[list[Any]], None] | None = None) -> dict[str, Any]:
    """``match``: whether the counts are read off the ones stated with their match (None: as ``FBI_FAMILY_MATCH`` says). ``houses``: beside what they said. ``each``: who is handed every
    figure."""
    chosen = gate or rl.load()
    wanted, hardly = asked(chosen), at_an_end(chosen)
    tallies: dict[tuple[str, Decimal, str], Tally] = defaultdict(Tally)
    ends: dict[str, Tally] = defaultdict(Tally)
    kept: list[Said] = []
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
            with_figures += bool(lines is not None and grade(lines, wanted, outcomes[m["id"]], tallies, fixture_id=int(m["id"]), kept=kept))
            if lines is not None:
                grade_the_ends(lines, hardly, outcomes[m["id"]], ends)
    by_unit: dict[str, Tally] = defaultdict(Tally)
    for (unit, _, _), t in tallies.items():
        by_unit[unit].said += t.said
        by_unit[unit].happened += t.happened
    fair = houses_of(conn, kept, since=since) if houses else {}
    if each is not None:
        for figure in figures(kept, fair):
            each(figure)
    return {"version": rl.VERSION, "since": since.isoformat(), "until": until.isoformat(), "matches": len(matches), "read": read, "with_figures": with_figures,
            "markets": {u: t.as_dict() for u, t in sorted(by_unit.items())}, "bands": by_band(kept), "ends": {u: t.as_dict() for u, t in sorted(ends.items())},
            "lines": [{"unit": u, "line": float(ln), "selection": s, **t.as_dict()} for (u, ln, s), t in sorted(tallies.items())]} | (
        {"houses": against(kept, fair)} if houses else {})


def _points(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",")


def table(report: Mapping[str, Any]) -> str:
    out = [f"Partidos terminados: {report['matches']} · leídos: {report['read']} · con cifras al lado de sus cuotas: {report['with_figures']}",
           f"{'mercado':20} {'cifras':>8} {'dijimos':>8} {'ocurrió':>8} {'distancia':>10}"]
    for unit, t in report["markets"].items():
        out.append(f"{unit:20} {t['graded']:>8} {_points(t['said']):>8} {_points(t['happened']):>8} {_points(t['distance']):>10}")
    if report["bands"]:
        out.append(f"{'dijimos entre':20} {'cifras':>8} {'dijimos':>8} {'ocurrió':>8} {'distancia':>10} {'error':>7} {'partidos':>9}")
        for b in report["bands"]:
            low = round(100 * b["from"])
            told = f"{low} y {low + 10} %"
            out.append(f"{told:20} {b['graded']:>8} {_points(b['said']):>8} {_points(b['happened']):>8} {_points(b['distance']):>10} {_points(b['error']):>7} {b['matches']:>9}")
    if report["ends"]:
        out.append(f"{'«menos del 1 %»':20} {'cifras':>8} {'dijimos':>8} {'ocurrió':>8}   (en tanto por ciento; «más del 99 %» cuenta por su contrario)")
        out += [f"{unit:20} {t['graded']:>8} {100 * t['said']:>8.2f} {100 * t['happened']:>8.2f}".replace(".", ",") for unit, t in report["ends"].items()]
    beside = report.get("houses")
    if beside and beside["all"]:
        out.append(f"{'al lado de las casas':20} {'cifras':>8} {'dijimos':>8} {'casas':>8} {'ocurrió':>8} {'más cerca':>10} {'error':>7}   (milésimas; por encima de cero, nosotros)")
        out += [f"{unit:20} {t['graded']:>8} {_points(t['said']):>8} {_points(t['houses']):>8} {_points(t['happened']):>8} " + f"{1000 * t['nearer']:>+10.1f} {1000 * t['error']:>7.1f}".replace(".", ",")
                for unit, t in (("todas", beside["all"]), *beside["markets"].items())]
    return "\n".join(out)


def main(argv: Sequence[str] | None = None, *, now: datetime | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ia_reader_lines_score", description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--days", type=float, default=7.0, help="the kick-offs of the last DAYS days (default 7)")
    ap.add_argument("--wait-hours", type=float, default=30.0, help="leave out the matches of the last hours (default 30: the cards settle a day after a match)")
    ap.add_argument("--match", choices=("on", "off"), help="the corners, the cards and the shots with their match or without it (default: what FBI_FAMILY_MATCH says)")
    ap.add_argument("--houses", action="store_true", help="and beside what three houses or more said of the same selections just before the kick-off")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the reading as JSON")
    ap.add_argument("--figures", action="store_true", help="print every figure on a line of its own and, last, the reading as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    args = ap.parse_args(argv)
    until = (now or datetime.now(UTC)) - timedelta(hours=args.wait_hours)
    try:
        with psycopg.connect(args.dsn or settings.database.psycopg_url, options=READ_ONLY, row_factory=dict_row, autocommit=True) as conn:
            report = score(conn, since=until - timedelta(days=args.days), until=until, match=None if args.match is None else args.match == "on",
                           houses=args.houses, each=(lambda figure: print(json.dumps(figure, ensure_ascii=False))) if args.figures else None)
    except psycopg.Error as exc:
        print(f"no se pudo leer: {type(exc).__name__}", file=sys.stderr)
        return CANNOT
    print(json.dumps(report, ensure_ascii=False) if args.as_json or args.figures else table(report))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
