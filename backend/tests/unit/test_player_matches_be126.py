"""BE-126: a player's matches of one competition season - every sheet read with the rule of BE-125 and the splits that add them up -
without a database: the figures, the folding of a season into team sheets, the sums, the ratios and the switch."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.contracts.player_matches import MIN_MINUTES, MatchFigures
from fbi.api.problem import ApiError
from fbi.api.services import player_matches as svc
from fbi.people import player_sheet as ps
from fbi.statmath import formulas as fx
from fbi.stats import data as sd
from fbi.stats import player as sp
from fbi.stats.data import PlayerLine

T0 = datetime(2034, 3, 1, 18, tzinfo=UTC)


def row(fixture: int = 1, *, side: str = "home", day: int | None = None, **given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(svc.STATS_COLUMNS)
    out.update(fixture_id=fixture, team_side=side, kickoff_at=T0 + timedelta(days=fixture if day is None else day))
    out.update(given)
    return out


def extras(**given: Any) -> dict[str, Any]:
    out: dict[str, Any] = dict.fromkeys(svc.EXTRA_COLUMNS)
    out.update(given)
    return out


FIRST = {"goals": T0, "shots_total": T0, "passes_total": T0, "offsides": T0}


def test_the_figures_of_a_sheet_are_the_fields_of_the_contract() -> None:
    got = svc.figures_of(row(passes_total=20), extras(), True, FIRST)
    assert set(got) == set(MatchFigures.model_fields) == set(svc.FIGURES)
    assert len(svc.FIGURES) == 27


def test_a_detailed_sheet_reads_the_null_as_zero_from_the_first_match() -> None:
    got = svc.figures_of(row(5, passes_total=20, goals=None, shots_total=None, passes_accuracy_pct=17), extras(offsides=None), True, FIRST)
    assert got["goals"] == 0.0 and got["shots_total"] == 0.0 and got["offsides"] == 0.0
    assert got["tackles"] is None, "a counter the season never records"
    assert got["passes_accurate"] == 17.0, "the provider's accuracy is a count when it is at most the passes"
    early = svc.figures_of(row(5, passes_total=20, goals=None), None, True, {"goals": T0 + timedelta(days=9)})
    assert early["goals"] is None, "before the season's first match with goals"
    assert early["offsides"] is None, "no extras for him: nothing invented"


def test_a_sheet_without_detail_stays_not_measured() -> None:
    got = svc.figures_of(row(5, goals=None, shots_total=None), extras(offsides=None), False, FIRST)
    assert got["goals"] is None and got["shots_total"] is None and got["offsides"] is None


def test_the_season_folded_into_team_sheets_gives_the_first_matches_of_the_pass() -> None:
    """What ``season_firsts`` asks the database for (one line per team sheet: a counter has a value when any player has one) gives the
    first matches C-13's pass reads from every player's line."""
    lines = []
    for k in range(1, 13):
        for p in range(4):
            side = "home" if p < 2 else "away"
            detailed = not (k == 2 and side == "away")
            counts: dict[str, float | None] = dict.fromkeys(sd.PLAYER_COUNTS)
            counts.update(passes_total=float(10 + p) if detailed else None,
                          goals=1.0 if (k, p) == (4, 1) else None, saves=2.0 if (k >= 7 and p == 3) else None,
                          shots_on=0.0 if (k, p) == (1, 0) else None, red_cards=1.0 if (k, p) == (2, 3) else None)
            lines.append(PlayerLine(k, T0 + timedelta(days=k), 100 + p, f"J{p}", side, 90, True, "M", None, counts))
    expected = ps.first_matches(lines, ps.detailed_sides(lines))
    folded: dict[tuple[int, str], ps.SideSheet] = {}
    for line in lines:
        key = (line.fixture_id, line.team_side)
        before = folded.get(key)
        merged = {c: (1.0 if line.counts.get(c) is not None or (before and before.counts.get(c) is not None) else None)
                  for c in ps.ZERO_COUNTS}
        folded[key] = ps.SideSheet(line.fixture_id, line.team_side, line.kickoff_at, merged)
    sides = list(folded.values())
    assert ps.first_matches(sides, ps.detailed_sides(sides)) == expected
    assert expected["goals"] == T0 + timedelta(days=4) and expected["saves"] == T0 + timedelta(days=7)
    assert "red_cards" not in expected, "the only red card is on a sheet without detail"


def line(minutes: int | None = 90, *, started: bool = True, venue: str = "home", **figures: float | None) -> svc.Line:
    out: dict[str, float | None] = dict.fromkeys(svc.FIGURES)
    out.update(figures)
    return svc.Line(minutes, started, venue, out)


def test_a_split_sums_each_figure_over_the_matches_that_measure_it() -> None:
    lines = [line(90, goals=1, shots_total=4, shots_on_target=2), line(45, goals=0, shots_total=1, shots_on_target=0),
             line(90, goals=None, shots_total=None, shots_on_target=None), line(80, goals=2, shots_total=3, shots_on_target=3)]
    s = svc.split_of("season", lines)
    assert s.matches == 4 and s.minutes == 305
    goals = next(f for f in s.figures if f.key == "goals")
    assert goals.total == 3 and goals.matches_with_data == 3 and goals.minutes_with_data == 215
    assert goals.per_match == 1.0 and goals.per90 == 1.256 and goals.short_sample is True, "3 * 90 / 215; under 450 minutes"
    tackles = next(f for f in s.figures if f.key == "tackles")
    assert tackles.total is None and tackles.per90 is None and tackles.matches_with_data == 0
    ratios = {r.key: r for r in s.ratios}
    assert ratios["shots_on_target_pct"].value == 62.5 and ratios["shots_on_target_pct"].denominator == 8
    assert ratios["conversion_pct"].value == 37.5 and ratios["conversion_pct"].matches_with_data == 3
    assert ratios["save_pct"].value is None and ratios["save_pct"].matches_with_data == 0


def test_the_save_share_counts_saves_and_goals_conceded() -> None:
    ratios = {r.key: r for r in svc.split_of("season", [line(saves=3, goals_conceded=1), line(saves=0, goals_conceded=0)]).ratios}
    assert ratios["save_pct"].value == 75.0 and ratios["save_pct"].denominator == 4 and ratios["save_pct"].matches_with_data == 2


def test_the_seven_splits_in_order() -> None:
    lines = [line(90, started=k % 3 != 0, venue="home" if k % 2 else "away", goals=float(k)) for k in range(12)]
    splits = {s.key: s for s in svc.splits_of(lines)}
    assert list(splits) == ["season", "last5", "last10", "home", "away", "starter", "bench"]
    assert splits["season"].matches == 12 and splits["last5"].matches == 5 and splits["last10"].matches == 10
    assert next(f for f in splits["last5"].figures if f.key == "goals").total == 0 + 1 + 2 + 3 + 4, "the latest first"
    assert splits["home"].matches == 6 and splits["away"].matches == 6
    assert splits["starter"].matches == 8 and splits["bench"].matches == 4
    assert next(f for f in splits["season"].figures if f.key == "goals").short_sample is False, f"1080 minutes >= {MIN_MINUTES}"


def test_a_season_that_does_not_say_who_played_has_totals_alone() -> None:
    """UX-385: of a league without line-ups only the matches whose goals name him are known; what his sheets of a few of them add up to is
    not his season's."""
    lines = [line(90, goals=2, yellow_cards=0, shots_total=4, shots_on_target=2, passes_total=20), line(None, goals=1, yellow_cards=1)]
    s = next(x for x in svc.splits_of(lines, whole=False) if x.key == "season")
    assert (s.matches, s.minutes) == (None, None)
    by = {f.key: f for f in s.figures}
    assert (by["goals"].total, by["yellow_cards"].total) == (3, 1), "every match that has one names its men"
    assert all(f.per_match is None and f.per90 is None for f in s.figures) and all(r.value is None for r in s.ratios)
    assert by["shots_total"].total is None and by["passes_total"].total is None
    known = next(x for x in svc.splits_of(lines) if x.key == "season")
    assert (known.matches, known.minutes) == (2, 90)
    assert next(f for f in known.figures if f.key == "goals").per90 == 2.0, "over the match whose minutes are known"


def test_the_season_per_90_is_the_figure_of_c13() -> None:
    lines = sd.zero_filled([
        PlayerLine(k, T0 + timedelta(days=k), 7, "Delantero", "home", 90 if k % 4 else 30, True, "F", None,
                   {**dict.fromkeys(sd.PLAYER_COUNTS), "passes_total": 20.0, "goals": 1.0 if k % 3 == 0 else None,
                    "shots_on": 1.0 if k % 2 == 0 else None, "duels_total": 4.0, "duels_won": 1.0 if k % 5 == 0 else None})
        for k in range(1, 15)])
    sheet = [svc.Line(x.minutes, True, "home", {svc.FIELD_OF.get(c, c): v for c, v in x.counts.items()}) for x in lines]
    s = {f.key: f for f in svc.split_of("season", sheet).figures}
    for metric, field in (("goals", "goals"), ("shots_on_target", "shots_on_target")):
        assert s[field].per90 == fx.half_up(sp.value_of(sp.METRICS[metric], lines).value or 0.0, 3), metric
    duels = next(r for r in svc.split_of("season", sheet).ratios if r.key == "duels_won_pct")
    assert duels.value == fx.half_up(sp.value_of(sp.METRICS["duels_won_pct"], lines).value or 0.0, 3)


@pytest.mark.parametrize(("accuracy", "passes"), [(17, 20), (20, 20), (85, 40), (100, 40), (150, 40), (None, 20), (5, 0), (5, None)])
def test_accurate_passes_read_the_way_c13_reads_them(accuracy: float | None, passes: float | None) -> None:
    counts: dict[str, float | None] = {"passes_accuracy_pct": accuracy, "passes_total": passes}
    c13 = sp.value_of(sp.METRICS["pass_accuracy"], [PlayerLine(1, T0, 1, "J", "home", 90, True, "M", None, counts)]).value
    got = ps.accurate_passes(accuracy, passes)
    if c13 is None:
        assert got is None
    else:
        assert passes is not None and got is not None and 100.0 * got / passes == pytest.approx(c13)


def test_the_route_is_closed_while_profiles_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_PROFILES", "0")
    with pytest.raises(ApiError) as e:
        svc.public(None, 1)  # type: ignore[arg-type]
    assert e.value.status == 404
