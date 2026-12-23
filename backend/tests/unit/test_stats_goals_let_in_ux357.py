"""UX-357: C-13 reads a goalkeeper's goals conceded from the score where the provider leaves them NULL, instead of the 0 of BE-125: his
figure per 90 and his share of saves count every goal (``fbi.stats.data.zero_filled`` with ``fbi.people.player_sheet.let_in``)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from fbi.stats import data as sd
from fbi.stats import player as sp
from fbi.stats.data import PlayerLine

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)


def line(fixture: int, player: int, position: str | None = "G", *, minutes: int = 90, against: int | None = None, profile: str | None = None,
         **given: float | None) -> PlayerLine:
    counts: dict[str, float | None] = dict.fromkeys(sd.PLAYER_COUNTS)
    counts.update(passes_total=20.0)
    counts.update(given)
    return PlayerLine(fixture, T0 + timedelta(days=fixture), player, f"Jugador {player}", "home", minutes, True, position, profile, counts, against)


def test_the_score_says_what_the_provider_left_empty() -> None:
    got = sd.zero_filled([line(1, 1, against=2, goals_conceded=2.0, saves=3.0), line(2, 1, against=3), line(3, 1, against=0), line(2, 2, "D", against=3)])
    assert [g.counts["goals_conceded"] for g in got] == [2.0, 3.0, 0.0, 0.0], "written, the score twice, and who did not keep goal"
    assert got[1].counts["saves"] == 0.0, "the rest of his sheet reads as in BE-125"


def test_it_stays_not_measured_when_the_goal_was_shared_or_there_is_no_score() -> None:
    got = sd.zero_filled([line(1, 1, against=2, goals_conceded=2.0), line(2, 1, minutes=60, against=3), line(2, 2, minutes=30, against=3), line(3, 1)])
    assert [g.counts["goals_conceded"] for g in got] == [2.0, None, None, None]


def test_it_stays_not_measured_for_who_came_on_or_was_sent_off() -> None:
    """Intelligence's condition (23-dic-2026): he started, was not changed nor sent off, and no other goalkeeper of his side has minutes."""
    came_on = replace(line(2, 1, against=3), starter=False)
    got = sd.zero_filled([line(1, 1, against=2, goals_conceded=2.0, red_cards=0.0), came_on, line(3, 1, against=1, red_cards=1.0)])
    assert [g.counts["goals_conceded"] for g in got] == [2.0, None, None]


def test_the_file_says_who_kept_goal_when_the_sheet_does_not() -> None:
    got = sd.zero_filled([line(1, 1, against=1, goals_conceded=1.0), line(2, 1, None, against=4, profile="Goalkeeper"),
                          line(2, 2, None, against=4, profile="Defender")])
    assert [g.counts["goals_conceded"] for g in got] == [1.0, 4.0, 0.0]


def test_his_figures_count_every_goal() -> None:
    lines = sd.zero_filled([line(k, 1, against=a, saves=s, goals_conceded=float(a) if k == 1 else None)
                            for k, (a, s) in enumerate(((1, 3.0), (3, 0.0), (2, 4.0), (1, 3.0), (0, 1.0)), start=1)])
    conceded = sp.value_of(sp.METRICS["goals_conceded"], lines)
    share = sp.value_of(sp.METRICS["save_pct"], lines)
    assert conceded.value == 1.4 and conceded.used == 5
    assert share.value is not None and round(share.value, 3) == 61.111 and share.used == 5, "11 saves of 18; v2 said 1 of 12 conceded"
