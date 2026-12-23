"""IA-534 (the owner's third axis, 23-dic-2026, level A of the chronicle: «rivales enfrentados y dificultad de esos partidos»,
«estadísticas que realmente merecen atención»): the packet's ``table_form`` block - for each side of a match whose two sides are in
one table of its own stage:

``faced`` - its last ``FACED_N`` matches of that stage: the places its rivals hold TODAY in that table (``ranks``, the best first),
the rows of the table (``teams``) and how those matches ended (``wins``, ``draws``, ``losses``). A result against the leader and one
against the last side are not the same result, and until now the chronicle told them the same way. Only for a side that has played
``FACED_N`` and whose stored results are, win for win, the matches its row of the table counts (as ``fbi.ai.packet.record_against``):
a result that is missing, or one of another stage, is never added up.

``standout`` - the ONE figure in which the side is alone at an end of the table (``end``: ``most`` or ``least``), the first it has
of ``STANDOUT_ORDER``: goals scored and conceded a match, by the table's own rows; corners taken and shots on target made and faced
a match, by the provider's statistics of the stage's matches. A figure is compared only when EVERY side of the table has it from
``STANDOUT_MIN`` matches - and, for the statistics, from ``STANDOUT_SHARE`` of the matches it has played: a table where the provider
gives the statistics of some matches only ranks nobody. Alone means strictly beyond the side next to it (``next``), also once both
are rounded to what a reader is shown. Cards and total shots are left out: the two sources that give them do not agree
(``docs/owner/IA_534_RIVALES_Y_ESTADISTICAS_QUE_DESTACAN.md``).

A block ONLY CODE READS (``fbi.ai.views.CODE_BLOCKS``), like ``table_record``: no model is given it and it is no fact of the
structured reading; the chronicle's story reads it for sentences the code writes (``fbi.api.services.story.form_facts``). It describes
what a side has done and no experiment has shown it predicts anything. The packet's version is what it was: a packet with no such
block reads as before. Pure but for ``STAGE_SQL``, which the packet's builder runs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from typing import Any, Final

VERSION: Final = "table-form-v1"
FACED_N: Final = 5
"""The matches of the stage whose rivals are told: the five a reader calls a side's run."""
TEAMS_MIN: Final = 9
"""The rows a table needs (``fbi.ai.packet.RECORD_TEAMS``): in a group of four every rival is the leader or the last side."""
STANDOUT_MIN: Final = 8
"""The matches a figure a match is told from: fewer are a start of season, not a figure."""
STANDOUT_SHARE: Final = Fraction(4, 5)
"""The share of a side's matches of the stage the provider must give the statistics of, for every side of the table."""
METRICS: Final = ("goals_for", "goals_against", "corners", "sot_for", "sot_against")
STANDOUT_ORDER: Final[tuple[tuple[str, str], ...]] = (
    ("goals_for", "most"), ("goals_against", "least"), ("goals_against", "most"), ("goals_for", "least"), ("corners", "most"),
    ("sot_for", "most"), ("sot_against", "least"), ("corners", "least"), ("sot_against", "most"), ("sot_for", "least"))
"""Which figure is told of a side that is alone at an end of more than one: the goals before what leads to them."""

STAGE_SQL: Final = """
SELECT f.kickoff_at, f.round, f.home_team_id, f.away_team_id, r.goals_home, r.goals_away,
       h.corners AS corners_home, a.corners AS corners_away, h.shots_on_target AS sot_home, a.shots_on_target AS sot_away
  FROM core.fixtures f
  JOIN core.fixture_results r ON r.fixture_id = f.id AND r.settled_at <= %(at)s
  LEFT JOIN LATERAL (SELECT s.corners, s.shots_on_target FROM core.fixture_team_stats s
                      WHERE s.fixture_id = f.id AND s.team_side = 'home' AND s.fetched_at <= %(at)s
                      ORDER BY (s.source = 'api-football') DESC, s.fetched_at DESC LIMIT 1) h ON true
  LEFT JOIN LATERAL (SELECT s.corners, s.shots_on_target FROM core.fixture_team_stats s
                      WHERE s.fixture_id = f.id AND s.team_side = 'away' AND s.fetched_at <= %(at)s
                      ORDER BY (s.source = 'api-football') DESC, s.fetched_at DESC LIMIT 1) a ON true
 WHERE f.competition_season_id = %(season)s AND f.kickoff_at < %(kickoff)s AND f.status_short = ANY(%(decided)s)
   AND r.goals_home IS NOT NULL AND r.goals_away IS NOT NULL
"""
"""Every match of the season that counts (``fbi.competitions.season_tables.DECIDED``) before this one, with the result and the two
sides' corners and shots on target stored by the packet's moment - by its round, so that only those of the table's own stage are
read. The statistics as ``fbi.ai.packet.TEAM_STATS_SQL`` reads them: the provider's own before the other source's, the newest."""


@dataclass(frozen=True, slots=True)
class Figure:
    """What a side has of something in the matches it is counted from."""

    total: int
    n: int

    @property
    def each(self) -> Fraction:
        return Fraction(self.total, self.n)

    @property
    def shown(self) -> float:
        """A match, as a reader is shown it: two decimals."""
        return round(float(self.each), 2)


Match = tuple[datetime, int, int, int, int]
"""A match of the stage: when it kicked off, the home side, the away side and the goals of each."""


def _whole(x: Any) -> int | None:
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


def rivals_faced(team: int, ranks: Mapping[int, int], matches: Sequence[Match], row: Mapping[str, Any]) -> dict[str, Any] | None:
    """The ``faced`` of ``team``, or None. ``ranks`` is the table (club: rank), ``matches`` the decided matches of the table's stage,
    ``row`` the side's row of the table. None when the ranks do not run from one to the table's size, when the side is not in it, when
    its results are not win for win the matches the row counts, when it has not played ``FACED_N`` or one of those rivals is not in
    the table. Pure."""
    teams = len(ranks)
    counts = [row.get(k) for k in ("home_wins", "away_wins", "home_draws", "away_draws", "home_losses", "away_losses")]
    if teams < TEAMS_MIN or sorted(ranks.values()) != list(range(1, teams + 1)) or team not in ranks or any(c is None for c in counts):
        return None
    played = sorted(((when, a if h == team else h, (gh, ga) if h == team else (ga, gh)) for when, h, a, gh, ga in matches
                     if team in (h, a) and h != a), key=lambda x: x[0], reverse=True)

    def tally(scores: Sequence[tuple[int, int]]) -> tuple[int, int, int]:
        return sum(1 for f, g in scores if f > g), sum(1 for f, g in scores if f == g), sum(1 for f, g in scores if f < g)

    hw, aw, hd, ad, hl, al = (int(c) for c in counts if c is not None)
    if tally([score for _, _, score in played]) != (hw + aw, hd + ad, hl + al):
        return None  # the results stored are not the matches the table counts: nothing is added up
    last = played[:FACED_N]
    if len(last) < FACED_N or any(other not in ranks for _, other, _ in last):
        return None
    wins, draws, losses = tally([score for _, _, score in last])
    return {"n": FACED_N, "ranks": sorted(ranks[other] for _, other, _ in last), "teams": teams, "wins": wins, "draws": draws,
            "losses": losses}


def figures(ranks: Mapping[int, int], rows: Mapping[int, Mapping[str, Any]], matches: Sequence[Mapping[str, Any]]
            ) -> dict[str, dict[int, Figure]]:
    """Each figure of ``METRICS`` for the sides of the table that have it: the goals from the table's own rows (``rows``), the
    statistics from the stage's matches (``matches``, rows of ``STAGE_SQL``). Pure."""
    out: dict[str, dict[int, Figure]] = {m: {} for m in METRICS}
    for team in ranks:
        row = rows.get(team) or {}
        played, scored, conceded = (_whole(row.get(k)) for k in ("played", "goals_for", "goals_against"))
        if played is not None and played >= STANDOUT_MIN and scored is not None and conceded is not None:
            out["goals_for"][team], out["goals_against"][team] = Figure(scored, played), Figure(conceded, played)
    decided: dict[int, int] = {}
    seen: dict[str, dict[int, list[int]]] = {m: {} for m in ("corners", "sot_for", "sot_against")}
    for m in matches:
        sides = ((int(m["home_team_id"]), m.get("corners_home"), m.get("sot_home"), m.get("sot_away")),
                 (int(m["away_team_id"]), m.get("corners_away"), m.get("sot_away"), m.get("sot_home")))
        for team, corners, made, faced in sides:
            decided[team] = decided.get(team, 0) + 1
            for metric, value in (("corners", corners), ("sot_for", made), ("sot_against", faced)):
                if (v := _whole(value)) is not None:
                    seen[metric].setdefault(team, []).append(v)
    for metric, by_team in seen.items():
        for team in ranks:
            values = by_team.get(team, [])
            if len(values) >= STANDOUT_MIN and len(values) >= STANDOUT_SHARE * decided.get(team, 0):
                out[metric][team] = Figure(sum(values), len(values))
    return out


def _next(team: int, of: Mapping[int, Figure], end: str) -> Figure | None:
    """The side next to ``team`` at that end of a figure when ``team`` is alone there, also as a reader is shown the two."""
    others = [f for t, f in of.items() if t != team]
    if not others:
        return None
    nearest = max(others, key=lambda f: f.each) if end == "most" else min(others, key=lambda f: f.each)
    mine = of[team]
    beyond = mine.each > nearest.each and mine.shown > nearest.shown if end == "most" else \
        mine.each < nearest.each and mine.shown < nearest.shown
    return nearest if beyond else None


def standout(team: int, found: Mapping[str, Mapping[int, Figure]], teams: int) -> dict[str, Any] | None:
    """The ``standout`` of ``team``: the first figure of ``STANDOUT_ORDER`` every side of the table has and in which it is alone at
    that end, or None. Pure."""
    for metric, end in STANDOUT_ORDER:
        of = found.get(metric) or {}
        if len(of) != teams or team not in of:
            continue
        nearest = _next(team, of, end)
        if nearest is not None:
            return {"metric": metric, "end": end, "value": of[team].shown, "total": of[team].total, "n": of[team].n,
                    "next": nearest.shown, "teams": teams}
    return None


def block(home: int, away: int, ranks: Mapping[int, int], rows: Mapping[int, Mapping[str, Any]],
          matches: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The ``table_form`` block of a match between ``home`` and ``away``, or None when neither side has anything to tell. ``ranks``
    is the table of the match's stage, ``rows`` its rows by club, ``matches`` the decided matches of that stage. Pure."""
    teams = len(ranks)
    if teams < TEAMS_MIN or sorted(ranks.values()) != list(range(1, teams + 1)) or home not in ranks or away not in ranks or home == away:
        return None
    found = figures(ranks, rows, matches)
    results: list[Match] = [(m["kickoff_at"], int(m["home_team_id"]), int(m["away_team_id"]), int(m["goals_home"]), int(m["goals_away"]))
                            for m in matches]
    out: dict[str, Any] = {}
    for side, team in (("home", home), ("away", away)):
        mine: dict[str, Any] = {}
        if team in rows and (faced := rivals_faced(team, ranks, results, rows[team])) is not None:
            mine["faced"] = faced
        if (best := standout(team, found, teams)) is not None:
            mine["standout"] = best
        if mine:
            out[side] = mine
    return {"version": VERSION, **out} if out else None
