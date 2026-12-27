"""What matches whose two sides came alike in the corners, the cards, the shots or the goals of the first half went on to be (IA-590;
``config/chronicle/count_patterns.yaml``). Read only; 0 provider requests.

    python -m scripts.count_patterns measure                       # counts it again and prints the file's body, with each half apart
    python -m scripts.count_patterns measure --rows matches.jsonl  # ... from the rows of ``ROWS_SQL`` already read, one JSON object a line
    python -m scripts.count_patterns check                         # the file as the chronicle reads it today: exits 1 when it tells nothing

``measure`` writes nothing: a person reads the two halves - a pattern that holds in one and not in the other is not one - and pastes the body into the
file. Every match is counted as the packet's block counts it (``fbi.ai.count_form``): the line of its competition from its matches of the year before,
and each side's last ten with that count, played before it."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict, deque
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.ai import count_form as cf
from fbi.api.services import count_patterns as cp
from fbi.api.services.market_patterns import MAX_AGE_DAYS
from fbi.core.config import settings
from fbi.core.match_state import extra_time_sql

SINCE: Final = date(2024, 7, 1)
SETTLED: Final = timedelta(hours=3)
"""How long after its kick-off a match counts among the ones played: nobody knew its count before."""
ROWS_SQL: Final = f"""
WITH played AS (
  SELECT f.id, f.kickoff_at, f.home_team_id AS h, f.away_team_id AS a, cs.competition_id AS c, co.is_tracked AS t,
         r.ht_goals_home + r.ht_goals_away AS g1, {extra_time_sql("f", "r")} AS et
    FROM core.fixtures f JOIN core.fixture_results r ON r.fixture_id = f.id
    JOIN core.competition_seasons cs ON cs.id = f.competition_season_id JOIN core.competitions co ON co.id = cs.competition_id
   WHERE f.status_group = 'finished' AND f.kickoff_at >= %(from)s AND f.kickoff_at < %(until)s
), own AS (
  SELECT DISTINCT ON (s.fixture_id, s.team_side) s.fixture_id, s.team_side, s.corners, s.shots, s.yellow_cards AS y, s.red_cards AS r
    FROM core.fixture_team_stats s JOIN played p ON p.id = s.fixture_id
   ORDER BY s.fixture_id, s.team_side, (s.source = 'api-football') DESC, s.fetched_at DESC
)
SELECT p.id, extract(epoch FROM p.kickoff_at)::bigint AS k, p.h, p.a, p.c, p.t, p.g1, CASE WHEN NOT p.et THEN x.corners + z.corners END AS co,
       CASE WHEN NOT p.et THEN x.shots + z.shots END AS sh, coalesce(x.y, 0) + coalesce(z.y, 0) + coalesce(x.r, 0) + coalesce(z.r, 0) AS ca,
       (NOT p.et AND x.y IS NOT NULL AND z.y IS NOT NULL) AS ck
  FROM played p LEFT JOIN own x ON x.fixture_id = p.id AND x.team_side = 'home' LEFT JOIN own z ON z.fixture_id = p.id AND z.team_side = 'away'
 ORDER BY p.kickoff_at, p.id
"""
"""Every finished match with its four counts, both sides together, the oldest first - of one that went to extra time, the goals of the first half."""
KEY_OF: Final[Mapping[str, str]] = {"corners": "co", "cards": "ca", "shots": "sh", "goals_1h": "g1"}


def value(row: Mapping[str, Any], count: str) -> int | None:
    if count == "cards" and not row.get("ck"):
        return None
    x = row.get(KEY_OF[count])
    return None if x is None else int(x)


def walk(rows: Iterable[Mapping[str, Any]], count: str, *, since: datetime) -> list[tuple[datetime, str, float, bool]]:
    """Every match since ``since`` of a competition PrediGol follows whose two sides point the same way in a count: (its kick-off, which way, the share
    of its competition's matches that go that way, whether it did). The rows come the oldest first. Pure."""
    last: dict[int, deque[tuple[datetime, int]]] = defaultdict(lambda: deque(maxlen=cf.N))
    year: dict[int, deque[tuple[datetime, int]]] = defaultdict(deque)
    waiting: deque[tuple[datetime, int, int, int, int]] = deque()
    out: list[tuple[datetime, str, float, bool]] = []
    for r in rows:
        total = value(r, count)
        if total is None:
            continue
        at = datetime.fromtimestamp(int(r["k"]), UTC)
        while waiting and waiting[0][0] <= at - SETTLED:
            when, c, h, a, v = waiting.popleft()
            last[h].append((when, v))
            last[a].append((when, v))
            year[c].append((when, v))
        home, away, comp = int(r["h"]), int(r["a"]), int(r["c"])
        q = year[comp]
        while q and q[0][0] < at - timedelta(days=cf.DAYS):
            q.popleft()
        if at >= since and r.get("t") and len(q) >= cf.MIN_MATCHES and all(
                len(last[t]) == cf.N and last[t][0][0] >= at - timedelta(days=cf.WITHIN) for t in (home, away)):
            found = cf.central(v for _, v in q)
            if found is not None:
                line, n, over = found
                sides = {name: cf.side([v for _, v in reversed(last[t])], line) for name, t in (("home", home), ("away", away))}
                pointed = cf.way({"league": {"n": n, "over": over}, **sides})
                if pointed is not None:
                    many = pointed[0] == "many"
                    out.append((at, pointed[0], over / n if many else 1 - over / n, (total > line) == many))
        waiting.append((at, comp, home, away, total))
    return out


def counted(found: Sequence[tuple[datetime, str, float, bool]]) -> dict[str, dict[str, float]]:
    """{many | few: {matches, positive, usual}}. Pure."""
    out: dict[str, dict[str, float]] = {}
    for way in cf.WAYS:
        mine = [x for x in found if x[1] == way]
        out[way] = {"matches": len(mine), "positive": sum(x[3] for x in mine), "usual": round(sum(x[2] for x in mine), 1)}
    return out


def _share(found: Sequence[tuple[datetime, str, float, bool]]) -> str:
    n = len(found)
    return f"{100 * sum(x[3] for x in found) / n:.1f} % of {n} (usual {100 * sum(x[2] for x in found) / n:.1f})" if n else "no matches"


def halves(found: Mapping[str, Sequence[tuple[datetime, str, float, bool]]], half: datetime) -> list[str]:
    """Each pattern in each half of the time counted, next to what is usual where those matches were played. Pure."""
    return [f"#   {count} {way}: " + " and ".join(_share([x for x in xs if x[1] == way and (x[0] >= half) is later]) for later in (False, True))
            for count, xs in found.items() for way in cf.WAYS]


def body(found: Mapping[str, Mapping[str, Mapping[str, float]]], *, since: date, on: date) -> str:
    lines = [f"version: {cp.VERSION}", f"measured_on: {on.isoformat()}", f"since: {since.isoformat()}", f"days: {cf.DAYS}",
             f"league_min: {cf.MIN_MATCHES}", f"n: {cf.N}", f"many: {cf.MANY}", f"few: {cf.FEW}", f"apart: {cf.APART}", "counts:"]
    for count in cf.COUNTS:
        cells = ", ".join(f"{way}: {{matches: {int(x['matches'])}, positive: {int(x['positive'])}, usual: {x['usual']}}}"
                          for way, x in found[count].items())
        lines.append(f"  {count}: {{{cells}}}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scripts.count_patterns", description=(__doc__ or "").split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    measure = sub.add_parser("measure")
    measure.add_argument("--since", type=date.fromisoformat, default=SINCE)
    measure.add_argument("--rows", help="the rows of ROWS_SQL already read, one JSON object a line")
    sub.add_parser("check")
    args = ap.parse_args(argv)
    today = datetime.now(UTC).date()
    if args.cmd == "check":
        try:
            file = cp.patterns_file()
        except (OSError, ValueError) as exc:
            print(f"the file does not load: {type(exc).__name__}: {exc}"[:300])
            return 1
        print(f"measured on {file.measured_on}, since {file.since}: told for {MAX_AGE_DAYS - (today - file.measured_on).days} more days")
        said = 0
        for count in cf.COUNTS:
            for way in cf.WAYS:
                got = cp.told(count, way, on=today, file=file)
                said += got is not None
                print(f"  {count} {way}: " + ("not told" if got is None else f"{got.of_100} of 100 over {got.matches} matches; usual {got.usual_of_100}"))
        return 0 if said else 1
    since = datetime.combine(args.since, time(), tzinfo=UTC)
    if args.rows:
        with open(args.rows, encoding="utf-8") as f:
            rows: list[Mapping[str, Any]] = [json.loads(line) for line in f if line.startswith("{")]
    else:
        with psycopg.connect(settings.database.psycopg_url, row_factory=dict_row, options="-c default_transaction_read_only=on") as conn:
            rows = list(conn.execute(ROWS_SQL, {"from": since - timedelta(days=cf.DAYS + cf.WITHIN), "until": datetime.now(UTC)}).fetchall())
    found: dict[str, list[tuple[datetime, str, float, bool]]] = {count: walk(rows, count, since=since) for count in cf.COUNTS}
    times = sorted(x[0] for xs in found.values() for x in xs)
    lines = Counter(count for count, xs in found.items() for _ in xs)
    print(f"# {len(rows)} matches read; two sides the same way: " + ", ".join(f"{k} {v}" for k, v in lines.items()))
    print("# each half of the time counted apart (earlier and later):")
    print("\n".join(halves(found, times[len(times) // 2])) if times else "#   nothing")
    print(body({count: counted(xs) for count, xs in found.items()}, since=args.since, on=today))
    return 0


if __name__ == "__main__":
    sys.exit(main())
