"""The scoreboard of the two versions (IA-564): the family as it is and the family with its level re-adjusted, after the matches.

WHAT IS COMPARED. The last row each version stored before the kick-off, for the matches of a window that have finished, PAIRED: the
same match, the same market, the same line and the same selection in both - a market only one of the two stated is counted apart and
never graded, so neither is read on matches the other did not see. What happened comes through the families' own door
(``fbi.families.score``: the counts once they are known, the arithmetic that settles a bet on them).

WHAT IT SAYS, family by family and market by market:

    the gap        what was said against what happened, per line (the mean of the probabilities against the frequency), and the mean and
                   the largest of those gaps over the lines with enough matches
    the log loss   per row, of each version, and their difference with its standard error CLUSTERED BY MATCH (the lines of one match move
                   together, so its rows are not independent)

An «Under» is the complement of the «Over» of its line and adds nothing, so it is not read; the three outcomes of a result or of a
double chance are.

THE VERDICT, written before any week was read. For a family the levelled version «gana» when it has ``MIN_MATCHES`` matches or more,
its mean gap is smaller than the family's and its log loss is not worse than the family's by more than one standard error; with fewer
matches it says «sin muestra» whatever the numbers are. It is a reading for the owner's decision, not a promotion: nothing reads it.

It reads only: no provider request, no language model, and nothing it prints goes into a model, a price or a pick.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.families import forecast as family
from fbi.families import score
from fbi.familylevel.level import VERSION, model_of

MIN_ROWS: Final = 50
"""A line read on fewer matches than this does not enter the mean gap of its market (its own row still says what it did)."""
MIN_MATCHES: Final = 200
"""A family with fewer paired matches than this gets no verdict."""
UNDER: Final = "Under"
WINS, NOT_YET, DOES_NOT = "gana", "sin muestra", "no gana"

LEVELS_SQL: Final = """
SELECT r.name AS model, v.hyperparameters AS hyper, v.created_at
  FROM models.model_versions v JOIN models.model_registry r ON r.id = v.model_id
 WHERE r.name = ANY(%(models)s) AND v.hyperparameters->>'level_version' = %(version)s
   AND (v.hyperparameters->>'level_block')::timestamptz >= %(since)s
 ORDER BY (v.hyperparameters->>'level_block')::timestamptz, r.name, v.created_at
"""
"""The record of each week: the versions of the levelled models, which hold the factors they stated with."""

PairKey = tuple[int, str, str, Decimal, str]
"""A paired row: the match, the family, the market, the line and the selection."""


def _log_loss(p: float, won: int) -> float:
    return -math.log(p if won else 1.0 - p)


def clustered(by_match: Mapping[int, Sequence[float]]) -> tuple[float, float | None]:
    """The mean of the values of every row and its standard error with the rows of one match taken together (None with one match)."""
    rows = sum(len(v) for v in by_match.values())
    mean = sum(sum(v) for v in by_match.values()) / rows
    matches = len(by_match)
    if matches < 2:
        return mean, None
    spread = sum((sum(v) - mean * len(v)) ** 2 for v in by_match.values())
    return mean, math.sqrt(matches / (matches - 1) * spread) / rows


def verdict(matches: int, gap_family: float | None, gap_level: float | None, diff: float, se: float | None) -> str:
    """The verdict of a family (see the module): «gana», «no gana» or «sin muestra»."""
    if matches < MIN_MATCHES or gap_family is None or gap_level is None or se is None:
        return NOT_YET
    return WINS if gap_level < gap_family and diff <= se else DOES_NOT


def pair(as_is: Sequence[score.Row], levelled: Sequence[score.Row]) -> tuple[dict[PairKey, tuple[score.Row, score.Row]], int, int]:
    """The rows both versions stated, by (match, family, market, line, selection), and how many only one of them did."""
    families = {s.model: s.key for s in family.SPECS}
    levels = {model_of(s): s.key for s in family.SPECS}
    ours = {(r.fixture_id, families[r.model], r.key, r.line, r.selection): r for r in as_is if r.model in families}
    theirs = {(r.fixture_id, levels[r.model], r.key, r.line, r.selection): r for r in levelled if r.model in levels}
    both = ours.keys() & theirs.keys()
    return {k: (ours[k], theirs[k]) for k in sorted(both)}, len(ours) - len(both), len(theirs) - len(both)


def compare(as_is: Sequence[score.Row], levelled: Sequence[score.Row], counts: Mapping[int, Mapping[str, int | None]]) -> dict[str, Any]:
    """The two versions on the rows both stated, graded with ``counts`` (pure). ``families``: per family its matches, rows, log loss of
    each and the difference (level minus family: negative is better), the markets and every line; ``left_out``: what was not graded."""
    pairs, family_only, level_only = pair(as_is, levelled)
    graded, left = score.grade([f for f, _ in pairs.values()], counts)
    won = {(g.row.fixture_id, g.row.key, g.row.line, g.row.selection): g.won for g in graded}
    by_family: dict[str, list[tuple[PairKey, float, float, int]]] = defaultdict(list)
    for key, (ours, theirs) in pairs.items():
        result = won.get((key[0], key[2], key[3], key[4]))
        if result is None or key[4] == UNDER:
            continue
        by_family[key[1]].append((key, ours.p, theirs.p, result))
    families: dict[str, Any] = {}
    for name, rows in sorted(by_family.items()):
        lines: dict[tuple[str, Decimal, str], list[tuple[float, float, int]]] = defaultdict(list)
        diffs: dict[int, list[float]] = defaultdict(list)
        market_diffs: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
        for key, p_family, p_level, result in rows:
            lines[(key[2], key[3], key[4])].append((p_family, p_level, result))
            d = _log_loss(p_level, result) - _log_loss(p_family, result)
            diffs[key[0]].append(d)
            market_diffs[key[2]][key[0]].append(d)
        read: list[dict[str, Any]] = []
        for (market, line, selection), members in sorted(lines.items()):
            n = len(members)
            happened = sum(m[2] for m in members) / n
            said_family, said_level = sum(m[0] for m in members) / n, sum(m[1] for m in members) / n
            read.append({"key": market, "line": float(line), "selection": selection, "n": n, "family": said_family, "level": said_level,
                         "happened": happened, "gap_family": abs(said_family - happened), "gap_level": abs(said_level - happened)})
        markets: list[dict[str, Any]] = []
        for market in sorted({str(x["key"]) for x in read}):
            enough = [x for x in read if x["key"] == market and x["n"] >= MIN_ROWS]
            diff, se = clustered(market_diffs[market])
            markets.append({"key": market, "lines": len([x for x in read if x["key"] == market]), "lines_read": len(enough),
                            "matches": len(market_diffs[market]), "rows": sum(len(v) for v in market_diffs[market].values()),
                            "gap_family": None if not enough else sum(x["gap_family"] for x in enough) / len(enough),
                            "gap_level": None if not enough else sum(x["gap_level"] for x in enough) / len(enough),
                            "worst_family": None if not enough else max(x["gap_family"] for x in enough),
                            "worst_level": None if not enough else max(x["gap_level"] for x in enough),
                            "log_loss_diff": diff, "log_loss_diff_se": se})
        enough_all = [x for x in read if x["n"] >= MIN_ROWS]
        gap_family = None if not enough_all else sum(x["gap_family"] for x in enough_all) / len(enough_all)
        gap_level = None if not enough_all else sum(x["gap_level"] for x in enough_all) / len(enough_all)
        diff, se = clustered(diffs)
        n_rows = len(rows)
        families[name] = {
            "matches": len(diffs), "rows": n_rows, "lines_read": len(enough_all),
            "log_loss_family": sum(_log_loss(p, w) for _, p, _, w in rows) / n_rows,
            "log_loss_level": sum(_log_loss(p, w) for _, _, p, w in rows) / n_rows,
            "log_loss_diff": diff, "log_loss_diff_se": se, "gap_family": gap_family, "gap_level": gap_level,
            "verdict": verdict(len(diffs), gap_family, gap_level, diff, se), "markets": markets, "lines": read}
    return {"version": VERSION, "paired_rows": len(pairs), "family_only": family_only, "level_only": level_only, "left_out": dict(left),
            "families": families}


def levels(conn: psycopg.Connection[Any], *, since: datetime, specs: Sequence[family.Spec] = family.SPECS) -> list[dict[str, Any]]:
    """The level of each week from ``since`` on, as it was recorded: the family, the Monday the week began and the factors of each count.
    ``specs``: the families' own or the counts no family states (``fbi.familylevel.own.SPECS``, IA-567)."""
    names = {model_of(s): s.key for s in specs}
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(LEVELS_SQL, {"models": list(names), "version": VERSION, "since": since})
        return [{"family": names[str(r["model"])], "block": str(dict(r["hyper"])["level_block"])[:10], "level": dict(r["hyper"])["level"],
                 "recorded_at": r["created_at"].isoformat()} for r in cur.fetchall()]


def read(conn: psycopg.Connection[Any], *, now: datetime, days: int = 14, wait_hours: float = 30.0) -> dict[str, Any]:
    """The scoreboard of the matches that kicked off in the last ``days`` days, leaving out the last ``wait_hours`` hours (the statistics
    of the cards settle some 26 hours after a match, and a count read before that is short), and the levels recorded in that time."""
    until = now - timedelta(hours=wait_hours)
    since = now - timedelta(days=days)
    as_is = score.load_forecasts(conn, since=since, until=until, version=family.VERSION)
    levelled = score.load_forecasts(conn, since=since, until=until, version=VERSION)
    counts = score.load_counts(conn, score.measures_to_read(r.key for r in levelled), since=since, until=until) if levelled else {}
    report = compare(as_is, levelled, counts)
    report["window"] = {"since": since.isoformat(), "until": until.isoformat(), "days": days, "wait_hours": wait_hours}
    report["levels"] = levels(conn, since=since - timedelta(days=7))
    return report


__all__ = [
    "DOES_NOT",
    "LEVELS_SQL",
    "MIN_MATCHES",
    "MIN_ROWS",
    "NOT_YET",
    "WINS",
    "clustered",
    "compare",
    "levels",
    "pair",
    "read",
    "verdict",
]
