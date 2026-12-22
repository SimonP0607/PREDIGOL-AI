"""UX-345: what a player did in one match, for his card in the line-ups (lámina J05) - the empty counters of a sheet with player
statistics are read as the 0 they are, with this match as the only evidence (``fbi.api.services.player_lines``)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fbi.api.contracts.center import PlayerLine
from fbi.api.services.player_lines import COUNTERS, player_lines
from fbi.people import player_sheet as ps

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)


def row(pid: int, side: str = "home", *, minutes: int | None = 90, **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(PlayerLine.model_fields)
    out.update(provider_player_id=pid, side=side, name=f"Jugador {pid}", minutes=minutes, substitute=False)
    out.update(given)
    return out


def read(*rows: dict[str, Any]) -> dict[int, PlayerLine]:
    return {line.provider_player_id: line for line in player_lines(rows, fixture_id=1, kickoff_at=T0)}


def test_what_he_did_not_do_is_a_zero_when_the_match_records_it() -> None:
    got = read(row(1, passes=40, shots=3, goals=0, duels_total=9, duels_won=5), row(2, passes=31, goals=0))
    assert (got[2].shots, got[2].duels_total, got[2].duels_won) == (0, 0, 0)
    assert (got[1].shots, got[1].goals, got[1].duels_won) == (3, 0, 5), "a written value is kept"


def test_the_other_side_records_it_too_but_each_sheet_needs_its_own_detail() -> None:
    got = read(row(1, passes=40, shots=3), row(2, "away", passes=20), row(3, "away", passes=None))
    assert got[2].shots == 0, "the match records shots: someone of the other side has them"
    assert (got[3].shots, got[3].passes) == (0, 0), "his side has the detail: he played and made none"
    bare = read(row(1, passes=40, shots=3), row(2, "away"), row(3, "away"))
    assert bare[2].shots is None and bare[2].passes is None, "nobody of that side has passes: not measured"


def test_a_counter_nobody_has_in_the_match_stays_not_measured() -> None:
    got = read(row(1, passes=40), row(2, passes=12))
    assert got[1].fouls_drawn is None and got[1].saves is None


def test_who_did_not_play_the_rating_and_the_extras_are_never_filled() -> None:
    got = read(row(1, passes=40, shots=3, goals=1, rating=Decimal("7.4"), offsides=2),
               row(2, minutes=None), row(3, minutes=0), row(4, passes=10))
    for bench in (got[2], got[3]):
        assert bench.shots is None and bench.goals is None and bench.passes is None
    assert got[4].rating is None and got[4].offsides is None and got[4].penalties_won is None
    assert got[4].goals == 0


def test_a_match_without_player_statistics_gives_no_line() -> None:
    assert player_lines([], fixture_id=1, kickoff_at=T0) == []


def test_every_counter_of_the_line_is_one_the_rule_knows() -> None:
    assert set(COUNTERS) <= set(PlayerLine.model_fields)
    assert set(COUNTERS.values()) <= set(ps.ZERO_COUNTS)
    assert len(set(COUNTERS.values())) == len(COUNTERS)
