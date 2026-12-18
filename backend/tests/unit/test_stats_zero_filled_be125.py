"""BE-125: API-Football's NULL for what a player did not do is read as 0 on a detailed sheet, from the first match of the season in which
the provider records the counter (``fbi.people.player_sheet``, applied by ``fbi.stats.data.zero_filled``); nothing else is filled, and
the player documents count it."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from fbi.api.contracts.intelligence.base import Missing
from fbi.api.contracts.intelligence.stats_profile import PlayerBody, StatFigure
from fbi.people import player_sheet as ps
from fbi.stats import data as sd
from fbi.stats import extras as px
from fbi.stats import player as sp
from fbi.stats.data import PlayerLine, SeasonData
from tests.unit.test_stats_documents import league

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)


def counts(**given: float | None) -> dict[str, float | None]:
    out: dict[str, float | None] = dict.fromkeys(sd.PLAYER_COUNTS)
    out.update(given)
    return out


def line(fixture: int, player: int, side: str = "home", *, minutes: int = 90, day: int | None = None, **given: float | None) -> PlayerLine:
    return PlayerLine(fixture, T0 + timedelta(days=fixture if day is None else day), player, f"Jugador {player}", side, minutes, True, "F",
                      None, counts(**given))


def test_a_null_on_a_detailed_sheet_is_a_zero() -> None:
    lines = [line(1, 10, passes_total=20.0, goals=1.0, shots_total=3.0), line(1, 11, passes_total=None, goals=None, shots_total=None),
             line(2, 10, passes_total=25.0, goals=None, shots_total=None)]
    got = sd.zero_filled(lines)
    assert got[1].counts["goals"] == 0.0 and got[1].counts["shots_total"] == 0.0
    assert got[1].counts["passes_total"] == 0.0, "his side passes: a player without passes made none"
    assert got[2].counts["goals"] == 0.0 and got[2].counts["shots_total"] == 0.0
    assert got[0].counts["goals"] == 1.0 and got[0].counts["shots_total"] == 3.0, "a written value is kept"


def test_a_sheet_without_detail_stays_not_measured() -> None:
    lines = [line(1, 10, passes_total=20.0, goals=1.0), line(2, 10, goals=None), line(2, 11, goals=2.0)]
    got = sd.zero_filled(lines)
    assert got[1].counts["goals"] is None, "nobody of that side has passes in that match: not a detailed sheet"
    assert got[2].counts["goals"] == 2.0


def test_the_detail_is_per_team_and_match() -> None:
    lines = [line(1, 10, "home", passes_total=20.0, goals=1.0), line(1, 20, "away", goals=None, shots_on=None)]
    got = sd.zero_filled(lines)
    assert got[1].counts["goals"] is None and got[1].counts["shots_on"] is None, "the away sheet has no detail of its own"


def test_before_the_first_match_with_the_counter_it_stays_null() -> None:
    """Measured: in the Europa League 2026 the goals conceded arrive from 16-sep, the detailed sheets from 23-jul."""
    lines = [line(k, 1, passes_total=30.0, goals_conceded=(2.0 if k == 3 else None)) for k in range(1, 6)]
    got = sd.zero_filled(lines)
    assert [g.counts["goals_conceded"] for g in got] == [None, None, 2.0, 0.0, 0.0]


def test_the_first_match_is_the_earliest_kickoff_whatever_the_order() -> None:
    lines = [line(9, 1, passes_total=30.0, saves=None), line(5, 1, passes_total=30.0, saves=4.0), line(2, 1, passes_total=30.0, saves=None)]
    got = sd.zero_filled(lines)
    assert [g.counts["saves"] for g in got] == [0.0, 4.0, None]


def test_a_counter_the_season_never_records_is_never_filled() -> None:
    lines = [line(k, p, passes_total=20.0, goals=float(p == 1 and k == 1)) for k in range(1, 4) for p in (1, 2)]
    got = sd.zero_filled(lines)
    assert all(g.counts["tackles"] is None and g.counts["saves"] is None for g in got), "a league that does not record tackles"


def test_a_percentage_is_never_filled() -> None:
    lines = [line(1, 1, passes_total=20.0, passes_accuracy_pct=15.0), line(1, 2, passes_total=None, passes_accuracy_pct=None)]
    got = sd.zero_filled(lines)
    assert got[1].counts["passes_accuracy_pct"] is None and got[1].counts["passes_total"] == 0.0


def test_an_extra_is_filled_only_where_the_provider_sent_it() -> None:
    sent = line(1, 1, passes_total=20.0)
    sent.counts.update(offsides=None, dribbled_past=1.0, penalties_won=None, penalties_committed=None, penalties_saved=None)
    other = line(1, 2, passes_total=18.0)
    other.counts.update(offsides=2.0)
    absent = line(1, 3, passes_total=12.0)
    got = sd.zero_filled([sent, other, absent])
    assert got[0].counts["offsides"] == 0.0 and got[0].counts["dribbled_past"] == 1.0
    assert got[0].counts["penalties_won"] is None, "no player of the season has a penalty won: never recorded"
    assert "offsides" not in got[2].counts, "no extras for him: nothing is invented"


def test_it_is_pure() -> None:
    lines = [line(1, 1, passes_total=20.0, goals=1.0), line(1, 2, passes_total=10.0, goals=None)]
    before = [dict(x.counts) for x in lines]
    got = sd.zero_filled(lines)
    assert [dict(x.counts) for x in lines] == before
    assert got[0] is lines[0], "a line with nothing to fill is the same line"
    assert got[1] is not lines[1] and got[1].fixture_id == 1 and got[1].minutes == 90
    assert sd.zero_filled([]) == []


def test_the_counters_filled_are_every_count_but_the_percentage() -> None:
    read_by_c13 = {c for c in sd.PLAYER_COUNTS if c != "passes_accuracy_pct"} | set(sd.EXTRA_COUNTS)
    assert set(ps.ZERO_COUNTS) == read_by_c13 | {"penalties_scored", "penalties_missed"}, "the two C-13 does not read: the API does"
    assert len(set(ps.ZERO_COUNTS)) == len(ps.ZERO_COUNTS)
    assert set(sd.EXTRA_COUNTS) == {e.column for e in px.PLAYER_EXTRAS}
    assert ps.DETAIL_MARK in ps.ZERO_COUNTS and ps.DETAIL_MARK in sd.PLAYER_COUNTS


def test_the_pieces_of_the_rule_answer_on_their_own() -> None:
    lines = [line(1, 1, passes_total=20.0, goals=1.0), line(2, 1, goals=None), line(3, 1, passes_total=10.0, goals=None)]
    detailed = ps.detailed_sides(lines)
    assert detailed == {(1, "home"), (3, "home")}
    first = ps.first_matches(lines, detailed)
    assert first == {"passes_total": T0 + timedelta(days=1), "goals": T0 + timedelta(days=1)}
    assert ps.zeros(lines[2], detailed, first) == {"goals": 0.0}
    assert ps.zeros(lines[1], detailed, first) == {}, "a sheet without detail: nothing"
    assert ps.zeros(lines[0], detailed, first) == {}, "nothing NULL: nothing"


# ── what the documents read ──────────────────────────────────────────────────────────────────────────────────────────────


def _season(*, filled: bool) -> SeasonData:
    """Twelve forwards, six matches each. The provider writes their first match's zeros, then leaves NULL what they did not do: each
    scores (and hits the target) in his third and sixth matches, and never makes a key pass or a dribble. Detailed sheets: all pass."""
    data = league(teams=4)
    lines = []
    for p in range(12):
        for k in range(6):
            m = data.matches[k]
            scored = 1.0 if k in (2, 5) else (0.0 if k == 0 else None)
            lines.append(PlayerLine(m.fixture_id, m.kickoff_at, 500 + p, f"Jugador {p}", "home", 90, True, "F", None,
                                    counts(goals=scored, assists=0.0, shots_total=2.0, shots_on=scored, passes_total=20.0,
                                           passes_key=0.0 if k == 0 else None, duels_total=10.0, duels_won=5.0, dribbles_attempts=2.0,
                                           dribbles_success=0.0 if k == 0 else None, fouls_drawn=1.0, fouls_committed=1.0,
                                           yellow_cards=0.0, red_cards=0.0)))
    data.players = sd.zero_filled(lines) if filled else lines
    return data


def _figures(data: SeasonData) -> dict[str, StatFigure]:
    body = PlayerBody.model_validate(next(d.body for d in sp.season_documents(data) if d.player_id == 500))
    return {f.key: f for f in body.figures}


def test_the_documents_show_what_was_hidden() -> None:
    before = _figures(_season(filled=False))
    for key in ("goals", "shots_on_target", "key_passes", "dribbles"):
        value = before[key].value
        assert isinstance(value, Missing) and value.missing_reason == "sin_cobertura", key
    after = _figures(_season(filled=True))
    assert after["goals"].value == 0.333 and after["goals"].matches_with_data == 6, "two goals over every minute"
    assert after["shots_on_target"].value == 0.333
    assert after["key_passes"].value == 0.0 and after["dribbles"].value == 0.0
    assert after["shots"].value == 2.0, "a figure without NULLs does not move"


def test_the_rate_counts_every_minute() -> None:
    raw = sp.value_of(sp.METRICS["goals"], _season(filled=False).players[:6])
    assert raw.value == pytest.approx(2 * 90 / 270) and raw.used == 3, "v1: only the three matches with a number"
    filled = sp.value_of(sp.METRICS["goals"], _season(filled=True).players[:6])
    assert filled.value == pytest.approx(2 * 90 / 540) and filled.used == 6


def test_the_last_five_show_a_zero_not_a_dash() -> None:
    body = PlayerBody.model_validate(next(d.body for d in sp.season_documents(_season(filled=True)) if d.player_id == 500))
    goals = [next(v for v in item.values if v.key == "goals").value for item in body.last5]
    assert goals == [0, 1, 0, 0, 1]


def test_the_version_says_the_calculation_changed() -> None:
    assert sp.CALC_VERSION == "player-agg-v2"
