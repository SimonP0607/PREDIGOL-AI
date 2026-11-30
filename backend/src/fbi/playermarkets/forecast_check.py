"""Whether the stored forecasts of the players happened (plan RP-3.6, finding H10, ``player-forecast-check-v1``). READ ONLY.

``player-engine-v2`` keeps every forecast it makes (``intel.player_forecasts``, IA-129) and nothing had ever set them against what the
players then did: seven statistics forecast, none with its calibration measured. This module does the plan's first steps for those
forecasts, with nothing switched on:

1. it crosses each stored forecast with the player's own count in that match (``core.fixture_player_stats``);
2. it sets the frequency that was SAID (the mean of ``p_over``) against the one that HAPPENED (the share whose count went over the line),
   by statistic and line, and by bands of the probability said;
3. it gives the sample of every cell and marks the ones under ``MIN_CELL`` (200: the plan's number).

WHAT IS JUDGED - declared here before any stored forecast was read, so that the rule cannot move with what is found:

* the forecasts of the last evaluation before the match (``E4``: twenty to ten minutes before the kick-off) of a player the OFFICIAL sheet
  had in the eleven (``lineup_confirmed`` and ``start_basis = 'confirmed_starter'``). The plan asks for confirmed starters only: whether a
  player starts is the other half of the engine and is measured apart;
* of matches that finished, by their kick-off;
* of ONE version of the engine at a time - the newest in the window unless one is named: a forecast is unique by version, and two versions
  of one player and line are not two cases;
* the outcome is the provider's count, with the engine's own reading of it (``fbi.players.history``; a test holds the two together):
  goals, assists, shots (``shots_total``), shots on target, fouls (``fouls_committed``), cards (yellow plus red) and saves. A player with no
  row of statistics in the match, or whose count the provider did not report (NULL: never a zero), is NOT judged; both are counted.

WHAT IT IS NOT. No verdict («calibrated» or not), no threshold of quality and no decision: a table for a person to read, with its samples.
It imports nothing of the engine, nothing imports it but its command, and the player markets stay off for every reader.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.statmath import formulas as fx

VERSION: Final = "player-forecast-check-v1"
MIN_CELL: Final = 200
"""The plan's floor for a cell to be read: under it the cell is marked, never hidden."""
EVALUATION: Final = "E4"
BASIS: Final = "confirmed_starter"
STATS: Final = ("goals", "assists", "shots", "shots_on", "fouls", "cards", "saves")
BANDS: Final = 10
"""Bands of the probability said: [0, 0.1), [0.1, 0.2) ... [0.9, 1]."""
ENGINE: Final = re.compile(r"^player-engine-v(\d+)$")


@dataclass(frozen=True, slots=True)
class Cell:
    """A set of judged forecasts: how many, what was said, what happened."""

    n: int = 0
    said_sum: float = 0.0
    hits: int = 0
    squared: float = 0.0

    def plus(self, p: float, over: bool) -> Cell:
        return Cell(self.n + 1, self.said_sum + p, self.hits + int(over), self.squared + (p - float(over)) ** 2)

    @property
    def said(self) -> float | None:
        return None if self.n == 0 else self.said_sum / self.n

    @property
    def happened(self) -> float | None:
        return None if self.n == 0 else self.hits / self.n

    @property
    def gap_points(self) -> float | None:
        """Said minus happened, in points of probability: positive when the engine said more than happened."""
        return None if self.n == 0 else 100.0 * (self.said_sum - self.hits) / self.n

    @property
    def brier(self) -> float | None:
        return None if self.n == 0 else self.squared / self.n

    @property
    def interval(self) -> tuple[float, float] | None:
        """The Wilson interval (95 %) of what happened: where the frequency said should fall if the forecasts were right. The cases of one
        match are not independent (several players, several lines of one player), so it is NARROWER than it should be: good to rule out,
        not to affirm."""
        return None if self.n == 0 else fx.wilson(self.hits, self.n)

    @property
    def enough(self) -> bool:
        return self.n >= MIN_CELL


def band_of(p: Decimal | float) -> int:
    """The band of a probability said: 0 for [0, 0.1) ... 9 for [0.9, 1]. In decimal arithmetic: 0.3 is in the band that starts at 0.3."""
    return min(max(int(Decimal(str(p)) * BANDS), 0), BANDS - 1)


@dataclass(frozen=True, slots=True)
class Unjudged:
    """The forecasts that could not be set against a count: the player has no row of statistics in the match, or the provider did not
    report that count."""

    no_row: int = 0
    no_count: int = 0


@dataclass(frozen=True, slots=True)
class Check:
    version: str | None
    versions: Mapping[str, int]
    """Every version of the engine with forecasts of starters in the window, and how many: only ``version`` is judged."""
    by_line: Mapping[tuple[str, Decimal], Cell]
    by_band: Mapping[tuple[str, int], Cell]
    by_stat: Mapping[str, Cell]
    unjudged: Mapping[str, Unjudged]

    @property
    def measured(self) -> tuple[str, ...]:
        """The statistics with at least one line read on ``MIN_CELL`` cases or more: the plan's indicator counts these, of seven."""
        return tuple(s for s in STATS if any(cell.enough for (stat, _), cell in self.by_line.items() if stat == s))

    @property
    def judged(self) -> int:
        return sum(c.n for c in self.by_stat.values())


def tally(rows: Sequence[Mapping[str, Any]], *, version: str | None, versions: Mapping[str, int]) -> Check:
    """The table of the stored forecasts of one version against the counts (pure)."""
    by_line: dict[tuple[str, Decimal], Cell] = defaultdict(Cell)
    by_band: dict[tuple[str, int], Cell] = defaultdict(Cell)
    by_stat: dict[str, Cell] = defaultdict(Cell)
    no_row: dict[str, int] = defaultdict(int)
    no_count: dict[str, int] = defaultdict(int)
    for r in rows:
        stat = str(r["stat"])
        if not r["has_row"]:
            no_row[stat] += 1
            continue
        if r["count"] is None:
            no_count[stat] += 1
            continue
        line, p = Decimal(str(r["line"])), float(r["p_over"])
        over = Decimal(int(r["count"])) > line
        by_line[(stat, line)] = by_line[(stat, line)].plus(p, over)
        band = band_of(Decimal(str(r["p_over"])))
        by_band[(stat, band)] = by_band[(stat, band)].plus(p, over)
        by_stat[stat] = by_stat[stat].plus(p, over)
    order = {s: i for i, s in enumerate(STATS)}
    return Check(version=version, versions=dict(sorted(versions.items())),
                 by_line=dict(sorted(by_line.items(), key=lambda kv: (order.get(kv[0][0], len(order)), kv[0][1]))),
                 by_band=dict(sorted(by_band.items(), key=lambda kv: (order.get(kv[0][0], len(order)), kv[0][1]))),
                 by_stat=dict(sorted(by_stat.items(), key=lambda kv: order.get(kv[0], len(order)))),
                 unjudged={s: Unjudged(no_row[s], no_count[s]) for s in STATS if no_row[s] or no_count[s]})


def newest(versions: Mapping[str, int]) -> str | None:
    """The newest version of the engine among the ones that have forecasts: by its number, never by its count."""
    numbered = [(int(m.group(1)), v) for v in versions if (m := ENGINE.match(v))]
    return max(numbered)[1] if numbered else None


# ── reading ──────────────────────────────────────────────────────────────────────────────────────────────

WHICH: Final = f"""
  FROM intel.player_forecasts pf JOIN core.fixtures f ON f.id = pf.fixture_id
 WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND f.status_group = 'finished'
   AND pf.evaluation = '{EVALUATION}' AND pf.lineup_confirmed AND pf.start_basis = '{BASIS}'
"""
VERSIONS_SQL: Final = f"SELECT pf.version, count(*) AS n {WHICH} GROUP BY pf.version"
ROWS_SQL: Final = f"""
SELECT pf.stat, pf.line, pf.p_over, (s.fixture_id IS NOT NULL) AS has_row,
       CASE pf.stat WHEN 'goals' THEN s.goals WHEN 'assists' THEN s.assists WHEN 'shots' THEN s.shots_total WHEN 'shots_on' THEN s.shots_on
                    WHEN 'fouls' THEN s.fouls_committed WHEN 'saves' THEN s.saves
                    WHEN 'cards' THEN CASE WHEN s.yellow_cards IS NULL AND s.red_cards IS NULL THEN NULL
                                           ELSE coalesce(s.yellow_cards, 0) + coalesce(s.red_cards, 0) END END AS count
  FROM intel.player_forecasts pf JOIN core.fixtures f ON f.id = pf.fixture_id
  LEFT JOIN core.fixture_player_stats s ON s.fixture_id = pf.fixture_id AND s.provider_player_id = pf.provider_player_id
 WHERE f.kickoff_at >= %(start)s AND f.kickoff_at < %(end)s AND f.status_group = 'finished'
   AND pf.evaluation = '{EVALUATION}' AND pf.lineup_confirmed AND pf.start_basis = '{BASIS}' AND pf.version = %(version)s
"""


def check(conn: psycopg.Connection[Any], *, start: datetime, end: datetime, version: str | None = None) -> Check:
    """The stored forecasts of the confirmed starters of the finished matches that kicked off in ``[start, end)``, against their counts.
    ``version``: the engine's version to judge; the newest in the window by default. Reads; writes nothing."""
    if end <= start:
        raise ValueError("the window ends after it starts")
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(VERSIONS_SQL, {"start": start, "end": end})
        versions = {str(r["version"]): int(r["n"]) for r in cur.fetchall()}
        chosen = version if version is not None else newest(versions)
        rows: list[dict[str, Any]] = []
        if chosen is not None:
            cur.execute(ROWS_SQL, {"start": start, "end": end, "version": chosen})
            rows = [dict(r) for r in cur.fetchall()]
    return tally(rows, version=chosen, versions=versions)


__all__ = ["BANDS", "BASIS", "EVALUATION", "MIN_CELL", "STATS", "VERSION", "Cell", "Check", "Unjudged", "band_of", "check", "newest", "tally"]
