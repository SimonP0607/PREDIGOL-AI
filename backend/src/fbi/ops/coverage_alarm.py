"""THE DAILY ALARM OF THE READERS' CHRONICLE COVERAGE AND ITS COST (IA-392; master plan of 10-dic-2026, front 10, 10.2: «cobertura y coste
en el informe diario, con alarma»).

Until now the coverage of a day (``fbi.api.services.chronicle_coverage``, IA-341) was read by hand from this conversation, and nothing
said when a day fell short: a day of 2026-12-05 told 143 of 288 matches (50 %) because the readers' daily ceiling was spent, and it was
seen hours later. This is the judgement of one closed Bogotá day against what the plan asks, in code, for the worker's daily
``coverage_check``: each alarm is an error line of its run, so the run is ``failed`` and says why, in the book of runs and in the
console - the way ``stall_check`` says a stage of the learning cycle stopped (``fbi.ops.freshness``).

The alarms, and only these:

    coverage_low   fewer than ``MIN_SHARE`` of the day's matches had a chronicle accepted before kick-off (the plan's floor is 97 %
                   with the three levels; with the model's chronicle alone the measured days of 7 to 14-dic were 94 % to 99 %)
    never_tried    a match with a story to tell that the job never reached (the plan: «0 partidos sin intento»)
    cost_high      the cost per match told above ``COST_FACTOR`` times the median of the days before (when there are at least
                   ``MIN_DAYS_BEFORE`` with a cost): a prompt, a retry loop or a price that changed

It decides nothing, changes nothing and calls no model: it reads the day's figures it is given. Pure."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median
from typing import Any, Final

VERSION: Final = "coverage-alarm-v1"
MIN_SHARE: Final = 0.95
COST_FACTOR: Final = 2.0
MIN_DAYS_BEFORE: Final = 3


@dataclass(frozen=True, slots=True)
class Alarm:
    key: str
    text_es: str


def _int(x: Any) -> int:
    return int(x) if isinstance(x, int | float) else 0


def judge(day: Mapping[str, Any], before: Sequence[Mapping[str, Any]]) -> list[Alarm]:
    """The alarms of one closed day (a day of ``chronicle_coverage.of_days``), its cost read against the ``before`` days. A day with no
    match has none. Pure."""
    eligible, told = _int(day.get("eligible")), _int(day.get("told"))
    if eligible == 0:
        return []
    out: list[Alarm] = []
    share = told / eligible
    if share < MIN_SHARE:
        out.append(Alarm("coverage_low", f"{told} de {eligible} partidos con crónica aceptada antes del pitido ({share:.0%}; "
                                         f"el mínimo es el {MIN_SHARE:.0%})"))
    never = _int((day.get("not_told") or {}).get("never_tried"))
    if never:
        out.append(Alarm("never_tried", f"{never} partido{'s' if never != 1 else ''} con historia que el trabajo nunca intentó"))
    costs = [float(d["cost_per_told"]) for d in before if isinstance(d.get("cost_per_told"), int | float) and d["cost_per_told"] > 0]
    per = day.get("cost_per_told")
    if isinstance(per, int | float) and len(costs) >= MIN_DAYS_BEFORE and per > COST_FACTOR * median(costs):
        out.append(Alarm("cost_high", f"US$ {per:.4f} por partido con crónica, más de {COST_FACTOR:g} veces la mediana de los "
                                      f"{len(costs)} días anteriores (US$ {median(costs):.4f})"))
    return out
