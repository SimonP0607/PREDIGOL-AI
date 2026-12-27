"""The sheet of a match (sixth axis, IA-559, ``sheet-v1``): every market, line and selection with its price, PrediGol's figure, its own odds
and its class. Read-only.

    python -m scripts.ia_market_sheet show --fixture 7890
    python -m scripts.ia_market_sheet show --fixture 7890 --fixture 23951 --errors errors.json --json
    python -m scripts.ia_market_sheet show --fixture 7890 --catalogue catalogue.json
    python -m scripts.ia_market_sheet research --hours 48 [--cap 40] [--json]

For each match: what our houses price now (best odds, houses, the probability the odds imply and the market's without the margin), PrediGol's
figure for EVERY line - priced or not - with what it rests on, the odds PrediGol would set (``own``), the lowest odds with value once the
measured error is taken off (``min``) and the class of the owner's point 9.4 the row reaches (``fbi.market.sheet``).

``--errors`` is a JSON list of measured errors for the figures that have no champion of their own - the model's own number of a goals line
without a price, the families: ``{"origin": "family-v1", "unit": "CORNERS_OU", "line": 9.5, "error": 0.025, "n": 1694, "source": "..."}``
(``line`` null: every line of the unit; ``origin`` ``family-v1:signed`` for a signed line). A figure without a measured error has no ``min``.

``--catalogue`` is a measurement of the catalogue of markets taken now (``python -m scripts.ia_market_states report --json``), read
in place of the one the product reads (``market_states.json``, which only changes in a reviewed commit): the sheet then gives each market
the state it has TODAY - a bet the provider's prices are read from since the last snapshot, a market that got its champion - without
touching what a reader sees. Every market is judged again under this code, as the product's own snapshot is.

``research`` (IA-583, class 4 of the owner's point 9.4: «mercados que merecen investigación contextual») reads the matches of the next ``--hours`` and says
of each which markets are worth research and why, the ones with more reasons first: the best odds have value on the cautious figure, the houses' price has
moved in a day, a side is known to be without men who usually play, or one of the teams has a new coach (``fbi.market.sheet.REASONS``). A line without a
sealed figure, or priced by fewer than three houses, is never in it. It spends nothing: it says where spending would have a reason.

The connection is READ ONLY with a 95-second statement timeout; nothing is asked of a provider or a model and nothing is written. Exit 0 with
a report, 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.api.contracts.news import NewsItem
from fbi.api.problem import ApiError
from fbi.api.services import market_sheet, market_status, news
from fbi.core.errors import InvalidDistributionError, InvalidOddsError
from fbi.domain.market_probability import DevigMethod, devig
from fbi.domain.odds import DecimalOdds
from fbi.families import versus
from fbi.familylevel import match_job
from fbi.forecasting.single_figure import line_of
from fbi.market import sheet

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_market_sheet", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("show", "research"))
    ap.add_argument("--fixture", type=int, action="append", help="a match (repeat for several)")
    ap.add_argument("--hours", type=float, default=48.0, help="research: the matches that kick off in the next HOURS (default 48)")
    ap.add_argument("--cap", type=int, default=40, help="research: read this many matches at most, the first to kick off (default 40)")
    ap.add_argument("--errors", help="a JSON file of measured errors (see above)")
    ap.add_argument("--catalogue", help="a measurement of the catalogue of markets to read in place of the product's (see above)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the sheets as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def read_errors(path: str | None) -> market_sheet.Errors:
    """The measured errors of a file; a line that is not a number of at most two decimals is refused, never rounded."""
    if not path:
        return market_sheet.NO_ERRORS
    entries: dict[tuple[str, str, Decimal | None], market_sheet.Measured] = {}
    for item in json.loads(Path(path).read_text(encoding="utf-8")):
        error = float(item["error"])
        if not 0 <= error < 1:
            raise ValueError(f"an error is a probability, not {item['error']!r}")
        line = None if item.get("line") is None else line_of(item["line"])
        entries[(str(item["origin"]), str(item["unit"]), line)] = market_sheet.Measured(
            error, None if item.get("n") is None else int(item["n"]), str(item.get("source") or path))
    return market_sheet.Errors(entries)


def read_catalogue(path: str | None) -> market_status.MarketCatalogue | None:
    """The catalogue of a measurement file, every market judged again under this code; None (the product's own) without one. A file
    of another version of the rules is refused: its states would not mean what this code's do."""
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("catalog_version") != market_status.CATALOG_VERSION:
        raise ValueError(f"the catalogue of {path} is {data.get('catalog_version')!r}, not {market_status.CATALOG_VERSION}")
    return market_status.parse_snapshot(data)


def _num(x: Any, width: int, digits: int = 1) -> str:
    return f"{'-':>{width}}" if x is None else f"{x:>{width}.{digits}f}"


def render(sheets: Sequence[Mapping[str, Any]]) -> str:
    out: list[str] = []
    for s in sheets:
        out.append(f"{s['home']} - {s['away']} · {s['competition']} · {s['kickoff_at']} · datos {s['data_class']} · "
                   f"{len(s['rows'])} filas · clases {s['classes']} · modelos de goles {s['goal_models'] or 'ninguno'}\n")
        b = s.get("possession")
        if b:
            out.append(f"  posesión · el local, {b['home_pct']:.0f} % ({b['between_pct'][0]:.0f} a {b['between_pct'][1]:.0f} en 8 de cada 10) · la tiene más el "
                       f"local {b['more']['home']:.0f} %, iguales {b['more']['level']:.0f} %, el visitante {b['more']['away']:.0f} % · error {b['error_pts']:.1f}\n")
        unit = None
        for r in s["rows"]:
            if r["unit"] != unit:
                unit = r["unit"]
                out.append(f"  {unit} · {r['state']} ({r['state_reason']}) · regla {r['rule'] or '-'}\n")
            p, e = r["price"] or {}, r["estimate"] or {}
            out.append(
                f"    {r['line']:>6.2f} {r['selection']:<6} cuota {_num(p.get('best_odds'), 6, 2)} casas {p.get('books', 0):>2} "
                f"impl {_num(p.get('implied_pct'), 5)} merc {_num(p.get('market_pct'), 5)} | nuestra {_num(e.get('pct'), 5)} "
                f"modelo {_num(e.get('model_pct'), 5)} {'sellada' if e.get('sealed') else 'sin sello' if e else '-':<9} "
                f"error {_num(e.get('error_pts'), 4)} | propia {_num(r['own_odds'], 6, 2)} mín {_num(r['min_odds'], 6, 2)} | "
                f"clase {r['class']} {r['why'] or ''} {','.join(r['risks'])}\n")
    return "".join(out)


# -- what is worth research -------------------------------------------------------------------------------------------------------------------

DAY: Final = timedelta(days=1)
NOW, BEFORE = "now", "before"
UPCOMING_SQL: Final = """
SELECT f.id, f.home_team_id, f.away_team_id FROM core.fixtures f
  JOIN core.competition_seasons s ON s.id = f.competition_season_id JOIN core.competitions c ON c.id = s.competition_id
 WHERE c.is_tracked AND f.status_group = 'scheduled' AND (CASE WHEN %(ids)s::bigint[] IS NULL THEN f.kickoff_at > %(at)s AND f.kickoff_at <= %(until)s
                                                               ELSE f.id = ANY(%(ids)s::bigint[]) END)
 ORDER BY f.kickoff_at, f.id LIMIT %(cap)s
"""


def fair(quotes: Iterable[versus.Quote]) -> dict[versus.FairKey, tuple[float, int]]:
    """The houses' consensus without its margin (Shin, the page's: IA-573) of each selection at each moment, and how many houses make it."""
    shares: dict[versus.FairKey, list[float]] = defaultdict(list)
    for book in versus.complete_books(quotes):
        try:
            found = devig({m.selection: DecimalOdds(Decimal(str(m.odds))) for m in book.quotes}, DevigMethod.SHIN)
        except (InvalidOddsError, InvalidDistributionError):
            continue
        for m in book.quotes:
            shares[(book.ref, book.fixture_id, book.key, book.line, m.selection)].append(float(found[m.selection].probability.value))
    return {k: (sum(v) / len(v), len(v)) for k, v in shares.items()}


def moved(found: Mapping[versus.FairKey, tuple[float, int]], *, books: int = sheet.MIN_BOOKS) -> dict[market_sheet.Key, float]:
    """How many points the consensus of each selection has gone up in the last day; one with fewer than ``books`` houses at either end is left out."""
    out: dict[market_sheet.Key, float] = {}
    for (ref, fixture_id, unit, line, selection), (p, n) in found.items():
        then = found.get((BEFORE, fixture_id, unit, line, selection))
        if ref == NOW and then is not None and min(n, then[1]) >= books:
            out[(unit, selection, line_of(line))] = 100.0 * (p - then[0])
    return out


def read_moves(conn: psycopg.Connection[Any], s: market_sheet.Sheet) -> dict[market_sheet.Key, float]:
    units = sorted({r.unit for r in s.rows if sheet.CALIBRATED in r.verdict.passed and r.price is not None and r.price.books >= sheet.MIN_BOOKS})
    left = s.kickoff_at - s.moment
    if not units or left <= timedelta(0):
        return {}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(versus.QUOTES_SQL, {"refs": [NOW, BEFORE], "leads": [left, left + DAY], "fixtures": [s.fixture_id], "keys": units,
                                        "kinds": list(versus.OUTCOMES), "since": s.kickoff_at - versus.PRICE_WINDOW})
        quotes = [versus.Quote(str(r["ref"]), int(r["fixture_id"]), int(r["bookmaker_id"]), str(r["market_key"]), str(r["kind"]), str(r["selection"]),
                               Decimal(r["line"]), float(r["odds_decimal"])) for r in cur.fetchall()]
    return moved(fair(quotes))


def read_men(conn: psycopg.Connection[Any], sides: Mapping[int, tuple[int, int]], at: datetime) -> dict[int, tuple[float, float]]:
    """The part of the usual minutes of each side that is known to be missing, by the provider's list: match - (home, away). A match whose official sheets
    are in is left out: its figures know them (IA-578)."""
    ids = list(sides)
    sheets = match_job.sheets_of(conn, ids, at)
    absent = {f: men for f, men in match_job.absent_of(conn, ids, at).items() if men and len(sheets.get(f, {})) < 2}
    usual = match_job.usual_of(conn, {t for f in absent for t in sides[f]}, at)

    def part(team: int, men: Collection[int]) -> float:
        found = usual.get(team)
        return 0.0 if found is None else found.of(men)[0]

    return {f: (part(sides[f][0], men), part(sides[f][1], men)) for f, men in absent.items()}


def new_coach(items: Iterable[NewsItem]) -> bool:
    """Whether a source that counts tells of a change on the bench of one of the two teams."""
    return any(i.news_type == "coach" and i.relevance == "high" and i.status in ("CONFIRMED", "PROBABLE") for i in items)


@dataclass(frozen=True, slots=True)
class Worth:
    """What of a match is worth research."""

    match: market_sheet.Sheet
    moves: Mapping[market_sheet.Key, float]
    men: tuple[float, float]
    coach: bool

    @property
    def rows(self) -> list[sheet.Row]:
        return [r for r in self.match.rows if r.verdict.research]

    @property
    def reasons(self) -> Counter[str]:
        """How many lines each reason speaks of."""
        return Counter(x for r in self.rows for x in r.verdict.reasons)


def worth(s: market_sheet.Sheet, *, moves: Mapping[market_sheet.Key, float], men: tuple[float, float], coach: bool) -> Worth:
    """The sheet of a match with every reason to research each of its lines (pure)."""
    whole = {x for x, yes in ((sheet.BY_MEN, max(men) >= sheet.MEN_OUT), (sheet.BY_BENCH, coach)) if yes}
    rows = tuple(sheet.researched(r, {x for x in whole if r.family in sheet.BEARS_ON[x]}
                                  | ({sheet.BY_MOVE} if abs(moves.get((r.unit, r.selection, r.line), 0.0)) >= sheet.MOVED_POINTS else set())) for r in s.rows)
    return Worth(replace(s, rows=rows), moves, men, coach)


def worth_json(w: Worth) -> dict[str, Any]:
    by_unit: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in w.rows:
        points = w.moves.get((r.unit, r.selection, r.line))
        by_unit[r.unit].append({"line": float(r.line), "selection": r.selection, "reasons": list(r.verdict.reasons), "moved_pts": None if points is None else round(points, 1),
                                "pct": None if r.estimate is None or r.estimate.p is None else round(100 * r.estimate.p, 1),
                                "market_pct": None if r.price is None or r.price.p_market is None else round(100 * r.price.p_market, 1),
                                "best_odds": None if r.price is None else r.price.best_odds, "min_odds": r.min_odds, "eligible": r.verdict.eligible})
    return {"fixture_id": w.match.fixture_id, "kickoff_at": w.match.kickoff_at.isoformat(), "home": w.match.home, "away": w.match.away, "competition": w.match.competition,
            "reasons": dict(w.reasons), "men_out": [round(x, 3) for x in w.men], "new_coach": w.coach, "priced_rows": sum(r.price is not None for r in w.match.rows),
            "research_rows": len(w.rows), "markets": dict(sorted(by_unit.items()))}


def render_worth(found: Sequence[Mapping[str, Any]]) -> str:
    out = [f"{len(found)} partidos leídos · {sum(bool(m['reasons']) for m in found)} con algo que investigar\n"]
    for m in found:
        said = " · ".join(f"{x} {n}" for x, n in sorted(m["reasons"].items(), key=lambda x: sheet.REASONS.index(x[0]))) or "nada"
        out.append(f"{m['kickoff_at'][:16]} {m['home']} - {m['away']} ({m['competition']}): {said} | {m['research_rows']} de {m['priced_rows']} cuotas\n")
        for unit, lines in m["markets"].items():
            out.append(f"    {unit}: " + ", ".join(f"{x['selection']} {x['line']:g}" + (f" ({x['moved_pts']:+.1f})" if sheet.BY_MOVE in x["reasons"] else "") for x in lines[:6])
                       + (f" y {len(lines) - 6} más" if len(lines) > 6 else "") + "\n")
    return "".join(out)


def research(conn: psycopg.Connection[Any], *, at: datetime, hours: float, cap: int, fixtures: Sequence[int] | None = None, errors: market_sheet.Errors | None = None,
             catalogue: market_status.MarketCatalogue | None = None) -> list[Worth]:
    """The matches ahead with what of each is worth research, the ones with more kinds of reason first and, of those, the ones with more markets."""
    rows = conn.execute(UPCOMING_SQL, {"at": at, "until": at + timedelta(hours=hours), "ids": None if fixtures is None else list(fixtures), "cap": cap}).fetchall()
    sides = {int(f): (int(h), int(a)) for f, h, a in rows}
    men = read_men(conn, sides, at) if sides else {}
    found = []
    for f in sides:
        s = market_sheet.build(conn, f, at=at, errors=errors or market_sheet.NO_ERRORS, catalogue=catalogue)
        told = news.match_news(conn, f, at=at)
        found.append(worth(s, moves=read_moves(conn, s), men=men.get(f, (0.0, 0.0)), coach=new_coach([] if told.data is None else told.data.items)))
    return sorted(found, key=lambda w: (-len(w.reasons), -len({r.unit for r in w.rows}), w.match.kickoff_at, w.match.fixture_id))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "show" and not args.fixture:
        parser.error("show needs --fixture")
    try:
        errors = read_errors(args.errors)
        catalogue = read_catalogue(args.catalogue)
        if args.dsn:
            dsn = args.dsn
        else:
            from fbi.core.config import settings
            dsn = settings.database.psycopg_url
        at = datetime.now(UTC)
        with psycopg.connect(dsn, options=READ_ONLY) as conn:
            if args.command == "research":
                listed = [worth_json(w) for w in research(conn, at=at, hours=args.hours, cap=args.cap, fixtures=args.fixture, errors=errors, catalogue=catalogue)]
                sys.stdout.write(json.dumps(listed, default=str, ensure_ascii=False) + "\n" if args.as_json else render_worth(listed))
                return OK
            sheets = [market_sheet.as_json(market_sheet.build(conn, fid, at=at, errors=errors, catalogue=catalogue))
                      for fid in args.fixture]
    except (psycopg.Error, ValueError, OSError, KeyError, ApiError) as exc:
        sys.stderr.write(f"cannot run: {type(exc).__name__}: {exc}\n")
        return CANNOT
    if args.as_json:
        sys.stdout.write(json.dumps(sheets, indent=1, default=str, ensure_ascii=False) + "\n")
    else:
        sys.stdout.write(render(sheets))
    return OK


if __name__ == "__main__":
    raise SystemExit(main())
