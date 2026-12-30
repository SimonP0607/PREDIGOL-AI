"""A match in play, every 20 seconds instead of every 60 (BE-153; the owner, 28 Dec 2026: «el directo cada 20 segundos»). ``FBI_LIVE_SCORE``, off by default.

The follow (``fbi.ingestion.live_match``) reads every match in play once a minute, so a goal waited up to a minute to be stored. Reading everything three times
as often would write the statistics, the line-ups and the players of every match three times a minute for the two or three things that change in between. So,
while the switch is on, the job wakes every ``WAKE`` and begins with ONE request, ``/fixtures?live=all``: the status, the score and the events of every match in play
in the world, however many they are. That list is compared with what we hold, and

* once a minute, as always, every match in play is read whole;
* between two of those, only the matches where something moved: the status, the score, a card, a change of players, or that they left the list (they ended).

The list is never stored and nothing is written from it. What is stored comes from the follow's own request (``/fixtures?ids=``) and goes through its own writers.

A READING FROM BEFORE. The provider answers from several copies that are not always of the same moment. On 28 Dec 2026 ``/fixtures?ids=`` said 1-1 and, 25 seconds later,
0-0 again, while the list said 1-1 both times. In the 30 days before, the stored score of a match went back 772 times, and in 218 of them (3,190 matches) the
goal was there again within five minutes, two on average: the reader saw a goal go and come back. So a reading with fewer goals than the list says at that same
moment is declined - nothing of it is stored, the match stays what it was - and the match is asked for again at the next wake-up. A goal can also be taken away:
fewer goals than we hold are believed when the list says so twice in a row, and a read that says fewer than the list ``BEHIND_MAX`` times in a row is believed too.
Twice means two answers, or three wake-ups: with 40 matches in play, four in ten get the very answer of the one before, and on 29 Dec 2026 an answer from before, given twice,
took two goals away for 20 seconds (BE-157).

What it costs: one request every 20 seconds while a match we follow is in play (at most 4,320 a day) and one more for each 20 matches where something moved.
What it keeps between two wake-ups is in memory (``LiveScore``): a restart of the worker forgets it and begins with a whole pass.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.core.errors import ProviderError
from fbi.core.logging import get_logger
from fbi.ingestion.live_match import (
    LIVE_JOB,
    LiveMatchReport,
    LiveMatchState,
    capture_live_matches,
    iter_live_states,
)
from fbi.providers.base import RawResponse
from fbi.providers.quota import bind_usage_job

log = get_logger(__name__)

JOB: Final = "live_score"
"""The ledger's name of a read of only the matches where something moved, and of the requests of the list."""
WAKE: Final = timedelta(seconds=20)
"""The provider refreshes its matches in play every 15 seconds: asking sooner than that would answer the same."""
ASKS_MAX: Final = 3
"""Times one and the same change is asked for: if by then the read does not say it, the minute's pass goes on alone."""
BEHIND_MAX: Final = 3
"""Readings from before declined in a row for one match (a minute of wake-ups)."""
FEWER_ANSWERS: Final = 2
FEWER_LOOKS: Final = 3
"""Different answers of the list, or wake-ups with the same one, that say fewer goals than we hold before they are believed."""

Events = tuple[str, ...]
_ENDED: Final = "ended"

HELD_SQL: Final = """
SELECT f.provider_fixture_id, COALESCE(s.status_short, f.status_short), s.goals_home, s.goals_away
  FROM core.fixtures f
  LEFT JOIN LATERAL (SELECT l.status_short, l.goals_home, l.goals_away FROM core.fixture_live_states l
                      WHERE l.fixture_id = f.id ORDER BY l.observed_at DESC LIMIT 1) s ON true
 WHERE f.id = ANY(%s)
"""


@dataclass(frozen=True, slots=True)
class Score:
    """The status and the score of a match, as they are held."""

    status: str
    home: int
    away: int


@dataclass(frozen=True, slots=True)
class Said:
    """What the list says of one match."""

    state: LiveMatchState
    events: Events

    @property
    def score(self) -> Score:
        return Score(self.state.status_short, self.state.goals_home or 0, self.state.goals_away or 0)


def _entries(body: Mapping[str, Any]) -> Iterable[tuple[LiveMatchState, dict[str, Any]]]:
    for entry in body.get("response") or []:
        for state in iter_live_states({"response": [entry]}):
            yield state, entry


def events_of(entry: Mapping[str, Any]) -> Events:
    """What a match's list of events says, whatever the order it comes in: a card, a change, a goal, and a correction of any of them."""
    said = []
    for event in entry.get("events") or []:
        if not isinstance(event, dict):
            continue
        time, team, player, other = (part if isinstance(part := event.get(key), dict) else {} for key in ("time", "team", "player", "assist"))
        said.append(repr((event.get("type"), event.get("detail"), time.get("elapsed"), time.get("extra"), team.get("id"), player.get("id"), other.get("id"))))
    return tuple(sorted(said))


def read_list(body: Mapping[str, Any], wanted: Collection[int]) -> dict[int, Said]:
    """The provider's id of each match of ours on the list -> what it says. A reading that cannot be (``LiveMatchState.impossible``) says nothing."""
    return {state.provider_fixture_id: Said(state, events_of(entry)) for state, entry in _entries(body)
            if state.provider_fixture_id in wanted and state.impossible() is None}


def held_scores(conn: psycopg.Connection, fixture_ids: Sequence[int]) -> dict[int, Score]:
    """The provider's id -> the status and score a reader sees now."""
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(HELD_SQL, (list(fixture_ids),))
        return {int(pid): Score(str(status), int(home or 0), int(away or 0)) for pid, status, home, away in cur.fetchall()}


class LiveScore:
    """What one wake-up leaves for the next one. One per worker; the job never runs twice at a time."""

    def __init__(self) -> None:
        self._whole_at: datetime | None = None
        self._listed: frozenset[int] = frozenset()
        self._events: dict[int, Events] = {}
        self._asked: dict[int, tuple[object, int]] = {}
        self._fewer: dict[int, tuple[Score, int, int]] = {}
        self._behind: dict[int, int] = {}
        self._goals: dict[int, int] = {}
        self._answer: str | None = None

    def whole_due(self, at: datetime, *, every: timedelta) -> bool:
        """Whether this wake-up reads every match, and notes that it does. Half a wake-up early is on time: the timer that arrives a moment before the
        minute would otherwise wait for the next one."""
        if self._whole_at is not None and timedelta(0) <= at - self._whole_at < every - WAKE / 2:
            return False
        self._whole_at = at
        return True

    def forget_all_but(self, provider_ids: Collection[int]) -> None:
        """A match we no longer follow leaves nothing behind."""
        for memory in (self._events, self._asked, self._fewer, self._behind, self._goals):
            for pid in [p for p in memory if p not in provider_ids]:
                memory.pop(pid)

    def moved(self, matches: Sequence[tuple[int, int]], said: Mapping[int, Said], held: Mapping[int, Score], *, answer: str | None = None) -> list[tuple[int, int]]:
        """Of the matches we follow, the ones to read now. It also notes the goals each one has by now (``at_least``). ``answer``: the print of the list, which
        tells one given again from another one."""
        due = []
        self._goals = {}
        again = answer is not None and answer == self._answer
        self._answer = answer
        for fixture_id, pid in matches:
            wants = self._change(pid, said.get(pid), held.get(pid), again=again)
            if wants is None:
                self._asked.pop(pid, None)
                continue
            before, times = self._asked.get(pid, (None, 0))
            times = times + 1 if before == wants else 1
            if times <= ASKS_MAX:
                self._asked[pid] = (wants, times)
                due.append((fixture_id, pid))
        self._listed = frozenset(said)
        return due

    def _change(self, pid: int, said: Said | None, held: Score | None, *, again: bool = False) -> object | None:
        """What the list says that we do not hold yet, or None. ``again``: the list is the very answer of the wake-up before."""
        if said is None:
            # On the list before and not any more: it has ended. It is asked for until what we hold says so (a match that is over is not followed).
            return _ENDED if pid in self._listed or self._asked.get(pid, (None, 0))[0] == _ENDED else None
        score = said.score
        self._goals[pid] = said.state.goals
        if held is not None and said.state.goals < held.home + held.away:
            before, looks, answers = self._fewer.get(pid, (None, 0, 0))
            looks, answers = (looks + 1, answers + (not again)) if before == score else (1, 1)
            self._fewer[pid] = (score, looks, answers)
            if answers < FEWER_ANSWERS and looks < FEWER_LOOKS:  # a goal taken away, or a list from before: another answer tells
                self._goals[pid] = held.home + held.away
                return None
        else:
            self._fewer.pop(pid, None)
        same_events = pid not in self._events or self._events[pid] == said.events
        return None if score == held and same_events else (score, said.events)

    def without_the_list(self) -> None:
        """The provider did not answer the list: no match is held to a number of goals."""
        self._goals = {}

    def at_least(self) -> dict[int, int]:
        """The goals each match has by now, for its reading to be held to them (``capture_live_matches``)."""
        return {pid: goals for pid, goals in self._goals.items() if self._behind.get(pid, 0) < BEHIND_MAX}

    def read(self, provider_ids: Sequence[int], raw: RawResponse, run_id: int | None) -> None:
        """A batch was read (``on_batch``): the events it said of each match, and whether it was from before."""
        for state, entry in _entries(raw.body):
            pid = state.provider_fixture_id
            self._events[pid] = events_of(entry)
            if state.goals < self._goals.get(pid, 0):
                self._behind[pid] = self._behind.get(pid, 0) + 1
            else:
                self._behind.pop(pid, None)


MEMORY: Final = LiveScore()
"""The worker's."""


async def follow(conn: psycopg.Connection, provider: Any, matches: list[tuple[int, int]], *, whole: bool, at: datetime | None = None,
                 max_requests: int = 10, memory: LiveScore | None = None) -> LiveMatchReport:
    """One wake-up over ``matches`` (``fixtures_to_follow``): the list, and then every match (``whole``) or the ones where something moved. Without the list - the
    provider did not answer it - a whole pass is the follow as it always was, and between two of them there is nothing to do until the next wake-up."""
    memory = MEMORY if memory is None else memory
    memory.forget_all_but({pid for _, pid in matches})
    if not matches:
        return LiveMatchReport()
    bind_usage_job(JOB)
    conn.commit()  # only reads so far: nothing is left open while the provider answers
    moved: list[tuple[int, int]] = []
    try:
        listed = await provider.fetch_live_fixtures()
        said = read_list(listed.body, {pid for _, pid in matches})
    except ProviderError as exc:
        log.warning("live_score.list_failed", error=str(exc)[:200], whole=whole)
        memory.without_the_list()
    else:
        moved = memory.moved(matches, said, held_scores(conn, [fid for fid, _ in matches]), answer=listed.payload_hash)
        conn.commit()
    due = matches if whole else moved
    if not due:
        return LiveMatchReport()
    return await capture_live_matches(conn, provider, at=at, max_requests=max_requests, matches=due, job_type=LIVE_JOB if whole else JOB,
                                      on_batch=memory.read, at_least=memory.at_least())
