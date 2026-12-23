"""IA-520: A PACKET IS THE PACKET OF A DATE. ``reading.built_for_another_date`` says whether a packet was built for a kick-off more than a
day from the one its match has now - the packet of a match that was moved, which no reading may tell as today's. Pure."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from fbi.api.services import reading

KICKOFF = datetime(2026, 12, 29, 12, 55, tzinfo=UTC)


@pytest.mark.parametrize(("said", "another"), [
    ("2026-12-29T12:55:00+00:00", False),
    ("2026-12-29T15:45:00+00:00", False),  # a television slot
    ("2026-12-28T12:55:00+00:00", False),  # a day: the edge is not another date
    ("2026-12-28T12:54:00+00:00", True),
    ("2026-12-30T13:00:00+00:00", True),  # put off to the next day
    ("2026-11-01T15:35:00+00:00", True),  # Sharjah FC - Al Nasr, moved from 1-nov to 29-dic-2026
    ("2026-12-29T07:55:00-05:00", False),  # the same moment, said in Bogotá's time
])
def test_a_kick_off_more_than_a_day_from_the_matchs_is_another_date(said: str, another: bool) -> None:
    assert reading.MOVED.total_seconds() == 86_400
    assert reading.built_for_another_date({"kickoff_at": said}, KICKOFF) is another


@pytest.mark.parametrize("fixture", [None, {}, {"kickoff_at": None}, {"kickoff_at": "pronto"}, {"kickoff_at": 20261229},
                                     {"kickoff_at": "2026-11-01T15:35:00"}, "2026-11-01T15:35:00+00:00"])
def test_a_packet_that_does_not_say_its_kick_off_is_read_as_before(fixture: object) -> None:
    assert reading.built_for_another_date(fixture, KICKOFF) is False
