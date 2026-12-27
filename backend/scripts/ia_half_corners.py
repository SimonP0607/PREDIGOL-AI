"""The share of a match's corners or shots that falls in its first half, measured again (sixth axis, IA-563 and IA-568). Read only.

    python -m scripts.ia_half_corners measure                     # the corners of the last 365 days
    python -m scripts.ia_half_corners measure --count shots       # or shots_on_target
    python -m scripts.ia_half_corners measure --days 730 --json

The sheet of a match and the page's figures read a count of each half off the match's with ONE measured number (``fbi.market.half_counts``).
This measures it again on the finished matches whose count of both halves is known (``market.fixture_outcomes``: the four figures came and
the halves add up to the match's total), so the number is kept honest week by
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
from fbi.market import half_corners, half_counts
from fbi.market.rules import OUTCOMES_VIEW

HOLDS, DRIFTED, CANNOT = 0, 1, 2
READ_ONLY: Final = "-c default_transaction_read_only=on -c statement_timeout=95000 -c TimeZone=UTC"
COUNTS: Final = {word: count for count, word in half_counts.MEASURE.items()}
"""The count as it is asked for (``corners``, ``shots``, ``shots_on_target``) -> how the module of the shares names it."""
WORDS: Final = {"CORNERS": "córners", "SHOTS": "tiros", "SOT": "tiros a puerta"}


def matches_sql(measure: str) -> str:
    """The finished matches of the window whose four figures are known (the second half's are not after extra time)."""
    if measure not in COUNTS:
        raise ValueError(f"no count of a half is called {measure!r}")
    figures = [f"o.{measure}_{period}_{side}" for period in ("1h", "2h") for side in ("home", "away")]
    return (f"SELECT {', '.join(figures)} FROM core.fixtures f JOIN {OUTCOMES_VIEW} o ON o.fixture_id = f.id "
            f"WHERE f.kickoff_at >= %(since)s AND f.kickoff_at < %(until)s AND {' AND '.join(f'{x} IS NOT NULL' for x in figures)}")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="ia_half_corners", description=(__doc__ or "").split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("measure",))
    ap.add_argument("--count", choices=tuple(COUNTS), default="corners", help="what is counted (default corners)")
    ap.add_argument("--days", type=int, default=365, help="how far back the matches are read (default 365: a whole year, so that "
                                                          "the competitions of one season do not lean it)")
    ap.add_argument("--json", action="store_true", dest="as_json", help="print the measurement as JSON")
    ap.add_argument("--dsn", help="the database (default: the worker's own)")
    return ap


def as_json(found: half_corners.Measurement, days: int, count: str = "CORNERS") -> dict[str, Any]:
    def pct(x: float | None) -> float | None:
        return None if x is None else round(100 * x, 2)

    in_use = half_counts.FIRST_HALF[count]
    return {"version": half_counts.VERSION, "count": half_counts.MEASURE[count], "days": days, "matches": found.matches,
            "share_pct": pct(found.share), "home_pct": pct(found.home), "away_pct": pct(found.away),
            "spread": None if found.spread is None else round(found.spread, 3), "in_use_pct": pct(in_use["match"]),
            "in_use_home_pct": pct(in_use["home"]), "in_use_away_pct": pct(in_use["away"]), "drift_pts": round(100 * half_corners.DRIFT, 2),
            "enough": found.enough, "drift": half_counts.drifted(count, found)}


def _pct(x: float | None) -> str:
    return "sin dato" if x is None else f"{100 * x:.2f} %".replace(".", ",")


def render(found: half_corners.Measurement, days: int, count: str = "CORNERS") -> str:
    """The owner's lines, in Spanish."""
    in_use, word = half_counts.FIRST_HALF[count], WORDS[count]
    lines = [f"Reparto de los {word} por mitades ({half_counts.VERSION}) · últimos {days} días",
             f"Partidos con los {word} de las dos mitades: {found.matches}"]
    if found.share is None:
        return "\n".join([*lines, f"Sin partidos con {word} por mitad en ese periodo: no se mide nada."])
    spread = "sin dato" if found.spread is None else f"{found.spread:.2f}".replace(".", ",")
    lines += [f"En la 1.ª mitad cae el {_pct(found.share)} de los {word} del partido (en uso: {_pct(in_use['match'])}).",
              f"Local: {_pct(found.home)} (en uso: {_pct(in_use['home'])}) · visitante: {_pct(found.away)} (en uso: {_pct(in_use['away'])}).",
              f"Variación de la 1.ª mitad frente a un reparto al azar con ese porcentaje: {spread} veces."]
    if not found.enough:
        lines.append(f"Son menos de {half_corners.MIN_MATCHES} partidos: no alcanza para comparar con la cifra en uso.")
    elif half_counts.drifted(count, found):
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
            rows = conn.execute(matches_sql(args.count), {"since": until - timedelta(days=args.days), "until": until}).fetchall()
    except psycopg.Error as exc:
        print(f"cannot read the matches: {type(exc).__name__}", file=sys.stderr)
        return CANNOT
    found = half_corners.measure((int(a), int(b), int(c), int(d)) for a, b, c, d in rows)
    count = COUNTS[args.count]
    print(json.dumps(as_json(found, args.days, count), ensure_ascii=False) if args.as_json else render(found, args.days, count))
    return DRIFTED if half_counts.drifted(count, found) else HOLDS


if __name__ == "__main__":
    raise SystemExit(main())
