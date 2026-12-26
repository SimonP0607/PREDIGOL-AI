"""The sheet of a match (sixth axis, IA-559, ``sheet-v1``): every market, line and selection with its price, PrediGol's figure, its own odds
and its class. Read-only.

    python -m scripts.ia_market_sheet show --fixture 7890
    python -m scripts.ia_market_sheet show --fixture 7890 --fixture 23951 --errors errors.json --json
    python -m scripts.ia_market_sheet show --fixture 7890 --catalogue catalogue.json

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

The connection is READ ONLY with a 95-second statement timeout; nothing is asked of a provider or a model and nothing is written. Exit 0 with
a report, 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Final

import psycopg

from fbi.api.problem import ApiError
from fbi.api.services import market_sheet, market_status
from fbi.forecasting.single_figure import line_of

OK, CANNOT = 0, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_market_sheet", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("show",))
    ap.add_argument("--fixture", type=int, action="append", required=True, help="a match (repeat for several)")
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


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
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
