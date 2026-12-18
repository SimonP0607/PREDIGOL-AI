"""«Jornada X de Y» of a league stage (plan PM, PM-05-08; BE-121): said only when the provider holds the whole calendar of the stage.

X is the match day being played - the provider's current round of the stage (``core.season_current_round``) - or the stage's last one
once every match of it is decided. Y is the stage's match days. Both come from the round labels of the stored calendar («Regular Season -
17», «Clausura - 11»: ``fbi.competitions.stages.match_day_of``).

Y is given only for a WHOLE calendar (``fbi.ai.context.whole_calendar``, IA-347): as many rounds, for its number of sides, as the same
stage had the season before. The provider publishes some calendars in parts - on 11-dic-2026 it held 16 of the 30 rounds of the UAE's
Division 1 - and «Jornada 16 de 16» there would be false. A stage the season before did not have (a new format, a competition first
followed this season) is not known to be whole, and gets nothing. It is the rule the chronicle follows before it says «Es el último
partido de los dos equipos en la fase» (IA-372), so the page and the chronicle cannot disagree; the matches are counted as the chronicle's
packet counts them (``fbi.ai.packet._stage_size``).

Description, not prediction: no probability, nothing about what a team needs. Pure: rows in, a mapping out; no database, no clock.
It lives with the page and not in ``fbi.competitions``: it reads ``fbi.ai.context``, and ``fbi.competitions`` importing ``fbi.ai``
would close a loop of packages (``tests/unit/test_architecture.py``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

from fbi.ai.context import whole_calendar
from fbi.competitions.stages import match_day_of, stage_of

VERSION: Final = "stage-matchday-v1"
Basis = Literal["current_round", "stage_finished"]


@dataclass(frozen=True, slots=True)
class Matchday:
    current: int
    """X: the match day being played, or the stage's last one when it is over."""
    total: int
    """Y: the match days of the stage in its whole calendar."""
    basis: Basis


def stage_size(matches: Iterable[Mapping[str, Any]]) -> tuple[int | None, int]:
    """The rounds a stage's matches hold - the highest match day their labels number - and how many sides play them."""
    rows = list(matches)
    days = [d for d in (match_day_of(x["round"]) for x in rows) if d is not None]
    sides = {int(t) for x in rows for t in (x["home_team_id"], x["away_team_id"])}
    return (max(days) if days else None), len(sides)


def stage_matchdays(calendar: Iterable[Mapping[str, Any]], current_rounds: Sequence[str]) -> dict[str, Matchday]:
    """Each league stage's «Jornada X de Y», by stage name, for the stages whose calendar is whole and whose match day is known.

    ``calendar``: the season's matches and the season before's - ``now`` true or false - each with ``round``, ``home_team_id``,
    ``away_team_id`` and ``status_group`` (a cancelled match left out, as ``fbi.ai.packet.STAGE_SQL`` leaves it); ``current_rounds``:
    the provider's current round labels of the season. A stage whose current round is not known and that still has a match to decide
    gets nothing: X is never guessed from the results."""
    now: dict[str, list[Mapping[str, Any]]] = {}
    before: dict[str, list[Mapping[str, Any]]] = {}
    for x in calendar:
        (now if x["now"] else before).setdefault(stage_of(x["round"]), []).append(x)
    out: dict[str, Matchday] = {}
    for stage, matches in now.items():
        rounds, sides = stage_size(matches)
        if not stage or rounds is None or not whole_calendar(rounds, sides, *stage_size(before.get(stage, []))):
            continue
        days = [d for d in (match_day_of(r) for r in current_rounds if stage_of(r) == stage) if d is not None]
        basis: Basis
        if days:
            current, basis = max(days), "current_round"
        elif all(x["status_group"] == "finished" for x in matches):
            current, basis = rounds, "stage_finished"
        else:
            continue
        if 1 <= current <= rounds:
            out[stage] = Matchday(current, rounds, basis)
    return out
