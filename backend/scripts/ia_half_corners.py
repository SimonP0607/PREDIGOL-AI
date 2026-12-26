"""The share of a match's corners that falls in its first half, measured again (sixth axis, IA-563). Read only.

    python -m scripts.ia_half_corners measure              # the last 365 days
    python -m scripts.ia_half_corners measure --days 730 --json

The sheet of a match reads the corners of each half off the corners of the match with ONE measured number
(``fbi.market.half_corners.FIRST_HALF_SHARE``). This measures it again on the finished matches whose corners of both halves are known
(``market.fixture_outcomes``: the four figures came and the halves add up to the match's total), so the number is kept honest week by
week: it says the share now, each side's, how much the first half varies around it, and whether it has left the one in use by more than
``half_corners.DRIFT`` - in which case a new version of the number is due, with its measurement, never an edit.

The connection is READ ONLY with a 95-second statement timeout; nothing is written. Exit 0 when the number in use still holds (or the
matches are too few to say), 1 when it has drifted, 2 when it cannot run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any, Final

import psycopg

from fbi.core.config import settings
from fbi.market import half_corners

HOLDS, DRIFTED, CANNOT = 0, 1, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
MATCHES_SQL: Final = """
SELECT o.corners_1h_home, o.corners_1h_away, o.corners_2h_home, o.corners_2h_away
  FROM core.fixtures f JOIN market.fixture_outcomes o ON o.fixture_id = f.id
 WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s
   AND o.corners_1h_home IS NOT NULL AND o.corners_1h_away IS NOT NULL AND o.corners_2h_home IS NOT NULL AND o.corners_2h_away IS NOT NULL
"""
"""The finished matches of the window whose four figures are known (the second half's are not after extra time)."""


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_half_corners", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("measure",))
    ap.add_argument("--days", type=int, default=365, help="how far back the matches are read (default 365: a whole year, so that "
                                                          "the competitions of one season do not lean it)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the measurement as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def as_json(found: half_corners.Measurement, days: int) -> dict[str, Any]:
    def pct(x: float | None) -> float | None:
        return None if x is None else round(100 * x, 2)

    return {"version": half_corners.VERSION, "days": days, "matches": found.matches, "share_pct": pct(found.share),
            "home_pct": pct(found.home), "away_pct": pct(found.away), "spread": None if found.spread is None else round(found.spread, 3),
            "in_use_pct": pct(half_corners.FIRST_HALF_SHARE), "drift_pts": round(100 * half_corners.DRIFT, 2), "enough": found.enough,
            "drift": found.drift}


def _pct(x: float | None) -> str:
    return "sin dato" if x is None else f"{100 * x:.2f} %".replace(".", ",")


def render(found: half_corners.Measurement, days: int) -> str:
    """The owner's lines, in Spanish."""
    in_use = _pct(half_corners.FIRST_HALF_SHARE)
    lines = [f"Reparto de los córners por mitades ({half_corners.VERSION}) · últimos {days} días",
             f"Partidos con los córners de las dos mitades: {found.matches}"]
    if found.share is None:
        return "\n".join([*lines, "Sin partidos con córners por mitad en ese periodo: no se mide nada."])
    spread = "sin dato" if found.spread is None else f"{found.spread:.2f}".replace(".", ",")
    lines += [f"En la 1.ª mitad cae el {_pct(found.share)} de los córners del partido (en uso: {in_use}).",
              f"Local: {_pct(found.home)} · visitante: {_pct(found.away)}.",
              f"Variación de la 1.ª mitad frente a un reparto al azar con ese porcentaje: {spread} veces."]
    if not found.enough:
        lines.append(f"Son menos de {half_corners.MIN_MATCHES} partidos: no alcanza para comparar con la cifra en uso.")
    elif found.drift:
        lines.append(f"Se apartó más de {100 * half_corners.DRIFT:.1f} puntos de la cifra en uso: toca una versión nueva, con su medición."
                     .replace(".", ",", 1))
    else:
        lines.append("La cifra en uso se mantiene.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.days < 1:
        print("--days must be at least 1", file=sys.stderr)
        return CANNOT
    until = datetime.now(UTC)
    try:
        with psycopg.connect(args.dsn or settings.database.psycopg_url, options=READ_ONLY, autocommit=True) as conn:
            rows = conn.execute(MATCHES_SQL, {"since": until - timedelta(days=args.days), "until": until}).fetchall()
    except psycopg.Error as exc:
        print(f"cannot read the matches: {type(exc).__name__}", file=sys.stderr)
        return CANNOT
    found = half_corners.measure((int(a), int(b), int(c), int(d)) for a, b, c, d in rows)
    print(json.dumps(as_json(found, args.days), ensure_ascii=False) if args.as_json else render(found, args.days))
    return DRIFTED if found.drift else HOLDS


if __name__ == "__main__":
    raise SystemExit(main())
