"""BE-164: while the matches in play are read and stored, the other jobs of the worker give way ten times sooner, and only then."""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Iterator

import pytest
from apps.worker import scheduler

from fbi.core.turns import SHORTEST_TURN_SECONDS, TURN_SECONDS, shortest_turns

SHORTEST = pytest.approx(SHORTEST_TURN_SECONDS)
OF_THE_WORKER = pytest.approx(TURN_SECONDS)


@pytest.fixture(autouse=True)
def the_turns_of_the_worker() -> Iterator[None]:
    before = sys.getswitchinterval()
    sys.setswitchinterval(TURN_SECONDS)
    yield
    sys.setswitchinterval(before)


def test_the_turn_goes_back_to_what_it_was_also_when_the_block_fails() -> None:
    with shortest_turns():
        assert sys.getswitchinterval() == SHORTEST
    assert sys.getswitchinterval() == OF_THE_WORKER
    with pytest.raises(ValueError, match="the source"), shortest_turns():
        raise ValueError("the source")
    assert sys.getswitchinterval() == OF_THE_WORKER


def test_when_two_overlap_it_goes_back_with_the_last_one() -> None:
    one, other = shortest_turns(), shortest_turns()
    one.__enter__()
    other.__enter__()
    one.__exit__(None, None, None)
    assert sys.getswitchinterval() == SHORTEST, "the other one has not finished"
    other.__exit__(None, None, None)
    assert sys.getswitchinterval() == OF_THE_WORKER, "and not to the turn it found"


async def test_the_live_goes_before_the_others_from_its_connection_to_its_end(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[float] = []

    def connection() -> contextlib.AbstractContextManager[object]:
        seen.append(sys.getswitchinterval())
        return contextlib.nullcontext(object())

    def nobody_plays(*_a: object, **_kw: object) -> list[tuple[int, int]]:
        seen.append(sys.getswitchinterval())
        return []

    monkeypatch.setattr(scheduler, "_connect", connection)
    monkeypatch.setattr("fbi.ingestion.live_match.fixtures_to_follow", nobody_plays)
    monkeypatch.setattr("fbi.ingestion.live_match.prematch_lineups_due", nobody_plays)
    await scheduler._live_match_tick()
    assert seen == [SHORTEST] * 3
    assert sys.getswitchinterval() == OF_THE_WORKER, "nothing in play: the others have their turns back at once"
