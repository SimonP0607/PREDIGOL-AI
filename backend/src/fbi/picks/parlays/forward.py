"""Whether what is said of the parlays of the readings comes true (``SA-IA726-PARLAYS``, IA-726). Reading only.

The criterion is the owner's, of 27 November 2026, and its arithmetic the one written then (``fbi.parlays.acceptance``): how likely a parlay is said to be may be two points at most over how often
such parlays come in, with an interval that holds zero, in thirty days and a hundred parlays. A new way of making them opens a new window, and this is it.

It is asked of the ones that can answer: those of about 2, of about 5 and the two things of one match. One of 20 comes in once in twenty times and one of 200 once in two hundred: a hundred of them
say nothing, and putting them in would only make the sample look large. How they go is told beside, and decides nothing. Nor does the comparison with the ones drawn at random, which is what will
say whether the reasons of the readings know something the price does not.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row

from fbi.parlays import acceptance
from fbi.picks.parlays import rules

PROTOCOL: Final = "SA-IA726-PARLAYS"
COUNTED: Final = ("dos", "cinco", "dos_cosas")
ASKED: Final = (100, 200)
"""The parlays of the first look, and of the one widening."""
DAYS: Final = 30

GIVEN_SQL: Final = """
SELECT g.id, g.day, g.size, g.arm, g.odds::float8 AS odds, g.p_page::float8 AS page, g.p_houses::float8 AS houses, last.status, last.profit_units::float8 AS profit, last.legs,
       (SELECT jsonb_agg(jsonb_build_object('no', l.leg_no, 'page', l.p_page, 'houses', l.p_houses, 'odds', l.odds) ORDER BY l.leg_no)
          FROM intel.given_parlay_legs l WHERE l.parlay_id = g.id) AS selections
  FROM intel.given_parlays g
  JOIN LATERAL (SELECT x.status, x.profit_units, x.legs FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.version = %(version)s AND last.status IN ('won', 'lost')
 ORDER BY g.day, g.id
"""
"""The ones that are decided: one of which something was given back is of other selections than the ones that were said, and is left out."""
WAITING_SQL: Final = """
SELECT min(g.day) AS day
  FROM intel.given_parlays g
  LEFT JOIN LATERAL (SELECT x.status FROM intel.given_parlay_results x WHERE x.parlay_id = g.id ORDER BY x.settled_at DESC, x.id DESC LIMIT 1) last ON true
 WHERE g.version = %(version)s AND g.arm = 'armado' AND g.size = ANY(%(counted)s) AND COALESCE(last.status, 'open') = 'open'
"""


@dataclass(frozen=True, slots=True)
class Selection:
    page: float
    houses: float
    odds: float
    won: bool | None
    """None: not decided yet, in a parlay that another one has already lost."""
    closing: float | None


@dataclass(frozen=True, slots=True)
class Ended:
    day: date
    size: str
    arm: str
    odds: float
    page: float
    houses: float
    won: bool
    selections: tuple[Selection, ...]

    @property
    def profit(self) -> float:
        return self.odds - 1 if self.won else -1.0

    @property
    def failed(self) -> int:
        return sum(1 for s in self.selections if s.won is False)


def _selections(r: Mapping[str, Any]) -> tuple[Selection, ...]:
    how = {int(x["no"]): x for x in r["legs"]}
    return tuple(Selection(float(s["page"]), float(s["houses"]), float(s["odds"]), {"win": True, "loss": False}.get(str(how.get(int(s["no"]), {}).get("status"))),
                           how.get(int(s["no"]), {}).get("close")) for s in r["selections"])


def ended(rows: Iterable[Mapping[str, Any]]) -> list[Ended]:
    return [Ended(r["day"], str(r["size"]), str(r["arm"]), float(r["odds"]), float(r["page"]), float(r["houses"]), r["status"] == "won", _selections(r)) for r in rows]


def read(conn: psycopg.Connection[Any], *, version: str = rules.VERSION) -> list[Ended]:
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(GIVEN_SQL, {"version": version})
        return ended(cur.fetchall())


def waiting(conn: psycopg.Connection[Any], *, version: str = rules.VERSION) -> date | None:
    """The first day with a parlay of the ones that count still to be decided. One is lost with its first selection that fails and won only with the last that comes in: from that day on the
    lost ones are known before the won ones, and the days are not looked at."""
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(WAITING_SQL, {"version": version, "counted": list(COUNTED)})
        row = cur.fetchone()
    return None if row is None else row["day"]


def counted(rows: Iterable[Ended]) -> list[Ended]:
    """The ones the criterion is asked of, in the order they were given."""
    return [r for r in rows if r.arm == "armado" and r.size in COUNTED]


def first(rows: Sequence[Ended], asked: int) -> list[Ended] | None:
    """The first days that hold so many, whole; None when there are not as many, or as many days."""
    taken: list[Ended] = []
    for r in counted(rows):
        if len(taken) >= asked and len({t.day for t in taken}) >= DAYS and r.day != taken[-1].day:
            break
        taken.append(r)
    return taken if len(taken) >= asked and len({t.day for t in taken}) >= DAYS else None


def judge(rows: Sequence[Ended], *, widened: bool = False) -> dict[str, Any]:
    """The criterion applied once to the first hundred, and once more to the first two hundred if the first says nothing."""
    taken = first(rows, ASKED[widened])
    if taken is None:
        return {"verdict": "sin_muestra", "parlays": len(counted(rows))}
    found = acceptance.judge_window([{"day": r.day, "status": "WON" if r.won else "LOST", "p_joint": r.page} for r in taken], acceptance.SAID, since=taken[0].day)
    assert found.optimism is not None and found.low is not None and found.high is not None
    verdict = "pasa" if found.verdict == "cumple" else "no_pasa" if not found.low <= 0 <= found.high else "inconcluso"
    return {"verdict": verdict, "parlays": len(taken), "days": found.days, "said": round(100 * sum(r.page for r in taken) / len(taken), 2), "came_in": sum(r.won for r in taken),
            "over": round(100 * found.optimism, 2), "low": round(100 * found.low, 2), "high": round(100 * found.high, 2)}


def by_size(rows: Sequence[Ended], arm: str = "armado") -> dict[str, dict[str, float | int]]:
    """How the ones of each total went: told, and it decides nothing."""
    out: dict[str, dict[str, float | int]] = {}
    for size in (s.name for s in rules.SIZES):
        of = [r for r in rows if r.size == size and r.arm == arm]
        if of:
            out[size] = {"parlays": len(of), "won": sum(r.won for r in of), "expected": round(sum(r.page for r in of), 2), "units": round(sum(r.profit for r in of), 2),
                         "by_one": sum(1 for r in of if r.failed == 1)}
    return out


def chosen_against_drawn(rows: Sequence[Ended]) -> dict[str, dict[str, float | int]]:
    """Of the selections themselves, chosen by their reasons or drawn at random: how many came in and how many the houses expected."""
    out: dict[str, dict[str, float | int]] = {}
    for arm in ("armado", "control"):
        of = [s for r in rows if r.arm == arm for s in r.selections if s.won is not None]
        if of:
            out[arm] = {"selections": len(of), "won": sum(bool(s.won) for s in of), "houses": round(sum(s.houses for s in of), 1), "page": round(sum(s.page for s in of), 1)}
    return out


__all__ = ["ASKED", "COUNTED", "DAYS", "PROTOCOL", "Ended", "Selection", "by_size", "chosen_against_drawn", "counted", "ended", "first", "judge", "read", "waiting"]
