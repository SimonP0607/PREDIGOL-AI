"""The phases of a cup (plan PM, PM-02-07; BE-067): the qualifying rounds, the league or group stage and the knock-out rounds, from the round
labels ``fbi.competitions.stages`` reads. The availability matrix grades each one (``fbi.coverage.job``), C-16 serves the match's own
(``fbi.coverage.resolve``) and the statistics by half are asked by it (``fbi.ingestion.period_stats``, BE-148)."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Final

from fbi.competitions import stages

PHASE_ALL: Final = "todas"
"""Every phase together: every competition season has it; a cup's phases (PM-02-07) are cells besides it."""
PHASE_PRE: Final = "previa"
"""Qualifying rounds, and the knock-out rounds played before a cup's league or group stage starts (the Champions League's play-offs)."""
PHASE_LEAGUE: Final = "liga_o_grupos"
"""The league stage or the group stage."""
PHASE_KNOCKOUT: Final = "eliminatoria"
"""The knock-out rounds after the league or group stage (all of them in a cup without one: the FA Cup's rounds proper)."""
CUP_PHASES: Final[tuple[str, ...]] = (PHASE_PRE, PHASE_LEAGUE, PHASE_KNOCKOUT)

ROUNDS_SQL: Final = ("SELECT competition_season_id, id, round, kickoff_at FROM core.fixtures "
                     "WHERE competition_season_id = ANY(%s) AND kickoff_at IS NOT NULL")
"""Every match of the cup seasons (played or not: a stage's start is its first kick-off), for ``cup_phases``."""


def cup_phases(rounds: Iterable[tuple[int, str | None, datetime]]) -> dict[int, str]:
    """The phase of each match of one cup season (``fixture id -> phase key``) from its round labels, read by
    ``fbi.competitions.stages`` (the one reader of a label; nothing is re-read here): a league or group stage is ``liga_o_grupos``, a
    qualifying round ``previa``, a knock-out round ``previa`` when it started before the first league or group stage and
    ``eliminatoria`` otherwise. A friendly or an unread label has no phase (it counts only in ``todas``). Empty when the season has
    fewer than two phases: its ``todas`` already says everything."""
    seen = list(rounds)
    numbered = {stages.stage_of(r) for _, r, _ in seen if stages.match_day_of(r) is not None}
    first: dict[str, datetime] = {}
    for _, label, kickoff in seen:
        stage = stages.stage_of(label)
        if stage not in first or kickoff < first[stage]:
            first[stage] = kickoff
    kinds = {st: stages.classify(st, numbered=st in numbered).kind for st in first if st}
    league_start = min((first[st] for st, k in kinds.items() if k == "league"), default=None)

    def phase(stage: str) -> str | None:
        kind = kinds.get(stage)
        if kind == "league":
            return PHASE_LEAGUE
        if kind == "qualifying":
            return PHASE_PRE
        if kind == "knockout":
            return PHASE_PRE if league_start is not None and first[stage] < league_start else PHASE_KNOCKOUT
        return None

    out = {fid: p for fid, label, _ in seen if (p := phase(stages.stage_of(label))) is not None}
    return out if len(set(out.values())) >= 2 else {}
