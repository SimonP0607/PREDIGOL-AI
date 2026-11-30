"""RP-6.3, the cut that was missing: the matches of a document's own series split by the third of the league the rival stood in at the date of
each match - each third with its sample and its figures per match; one under the minimum is insufficient and keeps its figures; one with no
match has none; a match whose rival cannot be placed is left out and counted with its reason; nothing is filled in and nothing is forecast."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from fbi.stats import cuts, cuts_report, team
from fbi.stats import reading as rd
from fbi.stats import rival_strength as rs

from .test_stats_cuts import HALVES, NOW, doc

RUN = ("elo-v2.0", 41)
START = datetime(2026, 8, 1, 18, tzinfo=UTC)
"""The series' first kick-off; every team's rated history ends before it."""
TOP, MID, BOTTOM = (0, 1, 2, 3), (4, 5, 6), (7, 8, 9)
"""Ten rated teams, 0 the strongest: with ten, ranks 1-4, 5-7 and 8-10."""


def flat(rating: float, n: int = rs.MIN_RATED) -> rs.History:
    return rs.History(tuple(START - timedelta(days=7 * (n - k)) for k in range(n)), tuple([float(rating)] * n))


def strength(histories: dict[int, rs.History] | None = None, *, run: tuple[str, int] | None = RUN, season: int = 7) -> rs.LeagueStrength:
    histories = {t: flat(1700 - 20 * t) for t in range(10)} if histories is None else histories
    return rs.LeagueStrength(season, NOW, run, frozenset(histories), histories)


def point(rival: int, day: int, goals_for: int, goals_against: int, *, xg: tuple[float, float] | None = (1.2, 0.9), **over: Any) -> dict[str, Any]:
    missing = {"missing_reason": "sin_datos"}
    base: dict[str, Any] = {"fixture_id": 1000 + day, "kickoff_at": (START + timedelta(days=day)).isoformat().replace("+00:00", "Z"),
                            "opponent": {"id": rival, "name": f"Rival {rival}"}, "home": day % 2 == 0, "goals_for": goals_for,
                            "goals_against": goals_against, "xg_for": xg[0] if xg else missing, "xg_against": xg[1] if xg else missing,
                            "xg_for_avg5": missing, "xg_against_avg5": missing}
    return base | over


def whole(series: list[Any]) -> rd.Document:
    return doc("all", len(series), halves=HALVES, body={"series": series})


SERIES = [point(0, 1, 0, 2), point(1, 2, 1, 1), point(2, 3, 2, 1), point(3, 4, 0, 0),       # the strongest third: 0-2, 1-1, 2-1, 0-0
          point(4, 5, 3, 0), point(5, 6, 1, 2),                                             # the middle third: 3-0, 1-2
          point(7, 7, 4, 1), point(8, 8, 2, 2), point(9, 9, 1, 0), point(7, 10, 5, 0)]      # the weakest third: 4-1, 2-2, 1-0, 5-0


def test_the_series_is_split_by_the_third_of_the_rival_with_each_thirds_sample_and_figures() -> None:
    d = whole(SERIES)
    split, thirds = cuts.rival_cuts(d, strength())
    assert [c.name for c in thirds] == list(cuts.RIVAL_THIRDS) == ["rival_top", "rival_mid", "rival_bottom"]
    top, mid, bottom = thirds
    assert (top.sample, mid.sample, bottom.sample) == (4, 2, 4)
    assert (top.state, mid.state, bottom.state) == ("ok", cuts.INSUFFICIENT, "ok"), "two matches are under the minimum of three"
    assert top.values == {"goals_for": 0.75, "goals_against": 1.0, "points": 1.25, "wins": 1.0, "draws": 2.0, "losses": 1.0, "xg_for": 1.2,
                          "xg_against": 0.9, "xg_matches": 4.0}
    assert mid.values["goals_for"] == 2.0 and mid.values["points"] == 1.5, "an insufficient third keeps its figures"
    assert (bottom.values["goals_for"], bottom.values["goals_against"], bottom.values["points"]) == (3.0, 0.75, 2.5)
    assert (bottom.values["wins"], bottom.values["draws"], bottom.values["losses"]) == (3.0, 1.0, 0.0)
    assert all((c.document_id, c.computed_at, c.basis) == (d.document_id, d.computed_at, "elo-v2.0:41") for c in (split, *thirds)), \
        "every cut cites the document and the run of the strength it stands on"
    assert (split.name, split.sample, split.state, split.reason) == ("rival_strength", 10, "ok", None)
    assert split.values == {"matches": 10.0, "placed": 10.0, "top": 4.0, "mid": 2.0, "bottom": 4.0}
    assert all(c.facts == () for c in thirds), "a third is a description: it carries no trend and no forecast"


def test_a_third_with_no_match_has_no_figures_and_says_so() -> None:
    _split, thirds = cuts.rival_cuts(whole([point(0, 1, 1, 0), point(1, 2, 1, 0), point(2, 3, 0, 0)]), strength())
    top, mid, bottom = thirds
    assert top.state == "ok" and top.sample == 3
    for empty in (mid, bottom):
        assert (empty.sample, empty.state, empty.reason, dict(empty.values)) == (0, "sin_datos", cuts.NO_MATCHES, {}), "never a zero"
    assert cuts.available(list(thirds)) == 1


def test_the_minimum_can_be_asked_for() -> None:
    _split, thirds = cuts.rival_cuts(whole(SERIES), strength(), min_sample=5)
    assert [c.state for c in thirds] == [cuts.INSUFFICIENT] * 3 and thirds[0].values["goals_for"] == 0.75
    _split, thirds = cuts.rival_cuts(whole(SERIES), strength(), min_sample=2)
    assert [c.state for c in thirds] == ["ok"] * 3


def test_a_match_whose_rival_cannot_be_placed_is_left_out_and_counted_with_its_reason() -> None:
    histories = {t: flat(1700 - 20 * t) for t in range(10)}
    histories[20] = flat(1650, rs.MIN_RATED - 1)  # a promoted side on nine rated matches
    series = [*SERIES, point(20, 11, 3, 3), point(21, 12, 6, 0), point(20, 13, 0, 1)]
    split, thirds = cuts.rival_cuts(whole(series), strength(histories))
    assert split.values == {"matches": 13.0, "placed": 10.0, "top": 4.0, "mid": 2.0, "bottom": 4.0, rs.RIVAL_FEW_MATCHES: 2.0,
                            rs.RIVAL_UNRATED: 1.0}
    assert (split.sample, split.state) == (10, "ok")
    assert [c.sample for c in thirds] == [4, 2, 4] and thirds[0].values["goals_for"] == 0.75, "the 6-0 against an unrated side moves no third"


def test_the_split_stands_on_the_matches_it_placed_not_on_the_length_of_the_series() -> None:
    series = [point(0, 1, 1, 0), point(4, 2, 1, 0), point(21, 3, 1, 0), point(22, 4, 1, 0), point(23, 5, 1, 0)]
    split, thirds = cuts.rival_cuts(whole(series), strength())
    assert (split.sample, split.state, split.values["matches"], split.values[rs.RIVAL_UNRATED]) == (2, cuts.INSUFFICIENT, 5.0, 3.0)
    assert [c.sample for c in thirds] == [1, 1, 0]


def test_the_minimum_asked_of_a_team_reaches_its_thirds() -> None:
    docs = {"all": whole(SERIES), "home": doc("home", 10), "away": doc("away", 10)}
    assert [c.state for c in cuts.team_cuts(docs, strength=strength(), min_sample=5).rival_thirds] == [cuts.INSUFFICIENT] * 3
    assert [c.state for c in cuts.team_cuts(docs, strength=strength(), min_sample=2).rival_thirds] == ["ok"] * 3


def test_without_a_run_nothing_is_placed_and_the_reason_is_the_run() -> None:
    split, thirds = cuts.rival_cuts(whole(SERIES), strength(run=None))
    assert thirds == ()
    assert (split.sample, split.state, split.reason, split.basis) == (0, "sin_datos", rs.NO_RUN, None)
    assert split.values == {"matches": 10.0, "placed": 0.0, "top": 0.0, "mid": 0.0, "bottom": 0.0, rs.NO_RUN: 10.0}


def test_when_nothing_is_placed_the_reason_is_the_one_most_matches_have() -> None:
    few = {t: flat(1700 - 20 * t, 3) for t in range(10)}
    split, thirds = cuts.rival_cuts(whole([point(0, 1, 1, 0), point(1, 2, 1, 0), point(99, 3, 1, 0)]), strength(few))
    assert thirds == () and (split.state, split.reason) == ("sin_datos", rs.RIVAL_FEW_MATCHES)
    assert split.values[rs.RIVAL_FEW_MATCHES] == 2.0 and split.values[rs.RIVAL_UNRATED] == 1.0


def test_a_league_with_too_few_rated_teams_is_not_cut() -> None:
    seven = {t: flat(1700 - 20 * t) for t in range(7)}
    split, thirds = cuts.rival_cuts(whole([point(0, 1, 1, 0), point(1, 2, 1, 0)]), strength(seven))
    assert thirds == () and split.reason == rs.FEW_TEAMS and split.values[rs.FEW_TEAMS] == 2.0


def test_the_third_is_the_one_the_rival_stood_in_at_the_date_of_each_match() -> None:
    histories = {t: flat(1700 - 20 * t) for t in range(10)}
    climbs = START + timedelta(days=5)
    histories[9] = rs.History((*histories[9].kickoffs, climbs), (*histories[9].ratings, 1800.0))  # the weakest becomes the strongest on day 5
    series = [point(9, 2, 3, 0), point(9, 5, 2, 0), point(9, 8, 0, 1)]  # before it, at that very kick-off, after it
    split, thirds = cuts.rival_cuts(whole(series), strength(histories))
    top, _mid, bottom = thirds
    assert (bottom.sample, bottom.values["goals_for"]) == (2, 2.5), "the match that moved its rating was played against the old strength"
    assert (top.sample, top.values["goals_against"], top.values["losses"]) == (1, 1.0, 1.0)
    assert split.values["placed"] == 3.0


def test_the_match_is_named_so_its_own_result_never_reaches_the_strength_of_its_rival() -> None:
    histories = {t: flat(1700 - 20 * t) for t in range(10)}
    stored = START + timedelta(days=2) - timedelta(hours=1)  # the ratings kept the match of day 2 an hour before the document's kick-off
    histories[9] = rs.History((*histories[9].kickoffs, stored), (*histories[9].ratings, 1800.0), {1002: len(histories[9].kickoffs)})
    _split, thirds = cuts.rival_cuts(whole([point(9, 2, 0, 3), point(9, 8, 0, 1)]), strength(histories))
    top, _mid, bottom = thirds
    assert (bottom.sample, bottom.values["goals_against"]) == (1, 3.0), "the 0-3 was lost to the weakest side of the league, as it stood then"
    assert (top.sample, top.values["goals_against"]) == (1, 1.0), "and the return, to the strongest"
    for unnamed in (None, "1002", True):
        _split, thirds = cuts.rival_cuts(whole([point(9, 2, 0, 3, fixture_id=unnamed), point(9, 8, 0, 1)]), strength(histories))
        assert thirds[0].sample == 2, "a point that does not name its match is placed by the clock alone; it is still a match"


def test_expected_goals_follow_the_documents_own_coverage_rule() -> None:
    assert cuts.XG_COVERAGE == team.COVERAGE == 0.8
    five = [point(0, 1, 1, 0, xg=(1.0, 0.5)), point(1, 2, 1, 0, xg=(2.0, 1.5)), point(2, 3, 1, 0, xg=(1.5, 1.0)), point(3, 4, 1, 0, xg=(0.5, 2.0)),
            point(0, 5, 1, 0, xg=None)]
    _split, thirds = cuts.rival_cuts(whole(five), strength())
    top = thirds[0]
    assert (top.sample, top.values["xg_matches"], top.values["xg_for"], top.values["xg_against"]) == (5, 4.0, 1.25, 1.25), \
        "four of five report them: the mean of those four, with how many they are"
    five[3] = point(3, 4, 1, 0, xg=None)
    _split, thirds = cuts.rival_cuts(whole(five), strength())
    assert not {"xg_for", "xg_against", "xg_matches"} & set(thirds[0].values), "three of five is under the coverage: not given, never a zero"
    assert thirds[0].values["goals_for"] == 1.0
    half = [point(0, 1, 1, 0, xg=None, xg_for=1.4), point(1, 2, 1, 0), point(2, 3, 1, 0), point(3, 4, 1, 0), point(0, 5, 1, 0)]
    _split, thirds = cuts.rival_cuts(whole(half), strength())
    assert thirds[0].values["xg_matches"] == 4.0, "a match with only one side's expected goals is not a measured match"


def test_the_figures_are_rounded_half_up_to_three_places_like_the_documents() -> None:
    sixteen = [point(t % 4, day, 1 if day == 1 else 0, 0, xg=None) for day, t in enumerate(range(16), start=1)]
    _split, thirds = cuts.rival_cuts(whole(sixteen), strength())
    top = thirds[0]
    assert top.sample == 16 and top.values["goals_for"] == 0.063, "1/16 = 0.0625 rounds up, as in the documents (not to the even 0.062)"
    assert top.values["points"] == 1.125  # one win and fifteen goalless draws: 18 points of 16 matches
    three = [point(0, 1, 2, 0), point(1, 2, 0, 0), point(2, 3, 0, 1)]
    _split, thirds = cuts.rival_cuts(whole(three), strength())
    assert (thirds[0].values["goals_for"], thirds[0].values["goals_against"], thirds[0].values["points"]) == (0.667, 0.333, 1.333)


@pytest.mark.parametrize("broken", [
    "not a point", {"fixture_id": 1}, point(0, 1, 1, 0, opponent=None), point(0, 1, 1, 0, opponent={"name": "sin id"}),
    point(0, 1, 1, 0, opponent={"id": "7"}), point(0, 1, 1, 0) | {"goals_for": None}, point(0, 1, 1, 0) | {"goals_against": True},
    point(0, 1, 1, 0) | {"goals_for": 1.0}, point(0, 1, 1, 0, kickoff_at="ayer"), point(0, 1, 1, 0, kickoff_at="2026-08-02T18:00:00"),
    point(0, 1, 1, 0, kickoff_at=None)])
def test_a_point_that_does_not_say_who_when_and_the_score_is_counted_never_repaired(broken: Any) -> None:
    split, thirds = cuts.rival_cuts(whole([*SERIES, broken]), strength())
    assert split.values[cuts.UNREADABLE] == 1.0 and split.values["matches"] == 11.0 and split.values["placed"] == 10.0
    assert [c.sample for c in thirds] == [4, 2, 4]


def test_with_only_the_documents_the_cut_still_says_it_is_not_in_them() -> None:
    c = cuts.team_cuts({"all": whole(SERIES)})
    assert (c.rival_strength.state, c.rival_strength.reason, c.rival_thirds) == ("sin_datos", cuts.NOT_IN_DOCUMENTS, ())


def test_a_document_without_a_series_is_not_cut() -> None:
    bodies: tuple[dict[str, Any], ...] = ({}, {"series": []}, {"series": {"missing_reason": "sin_datos"}})
    for body in bodies:
        split, thirds = cuts.rival_cuts(doc("all", 12, body=body), strength())
        assert thirds == () and (split.state, split.reason, split.sample) == ("sin_datos", cuts.NO_SERIES, 0)


def test_a_document_that_is_not_in_force_is_not_cut_and_cites_nothing() -> None:
    statuses: tuple[rd.Status, ...] = ("after_cutoff", "no_document")
    for status in statuses:
        refused = rd.Document(status, "team", 9, 7, "season", "all")
        split, thirds = cuts.rival_cuts(refused, strength())
        assert thirds == ()
        assert (split.state, split.reason, split.sample, split.document_id, split.computed_at, dict(split.values), split.basis) == \
            ("sin_documento", status, 0, None, None, {}, None)


def test_the_strength_of_another_season_cannot_cut_a_document() -> None:
    with pytest.raises(ValueError, match="season 8 cannot cut a document of season 7"):
        cuts.rival_cuts(whole(SERIES), strength(season=8))


def test_only_the_series_of_the_whole_is_split_never_the_one_of_a_venue() -> None:
    home_only = cuts.team_cuts({"home": doc("home", 10, halves=HALVES, body={"series": SERIES})}, strength=strength())
    assert (home_only.rival_strength.state, home_only.rival_strength.reason, home_only.rival_thirds) == ("sin_documento", "no_document", ())
    assert home_only.halves.sample == 18, "the halves keep their old fallback"
    both = cuts.team_cuts({"all": whole(SERIES), "home": doc("home", 10), "away": doc("away", 10)}, strength=strength())
    assert [c.sample for c in both.rival_thirds] == [4, 2, 4] and both.home.sample == 10 and both.rival_strength.sample == 10
    assert cuts.available([both.home, both.away, both.halves, *both.rival_thirds]) == 5


def test_the_six_cuts_of_the_report_and_a_team_as_plain_data() -> None:
    assert cuts_report.CUT_NAMES == ("home", "away", "halves", "rival_top", "rival_mid", "rival_bottom")
    both = cuts.team_cuts({"all": whole(SERIES), "home": doc("home", 10), "away": doc("away", 2)}, strength=strength())
    assert list(cuts_report.named(both)) == list(cuts_report.CUT_NAMES)
    out = cuts_report.team_json(both)
    assert out["available"] == 4, "away is under the minimum and so is the middle third"
    assert out["cuts"]["rival_top"] == {"sample": 4, "state": "ok", "reason": None, "document_id": both.rival_thirds[0].document_id,
                                        "computed_at": NOW.isoformat(), "basis": "elo-v2.0:41", "values": dict(both.rival_thirds[0].values)}
    assert out["rival_strength"]["values"]["placed"] == 10.0 and out["scope"] == "season"
    alone = cuts.team_cuts({"all": whole(SERIES)})
    assert list(cuts_report.named(alone)) == ["home", "away", "halves"], "a third that was not cut is absent, not empty"


def test_the_cuts_module_reads_the_strength_and_never_the_engines() -> None:
    text = Path(cuts.__file__).read_text(encoding="utf-8")
    assert re.findall(r"^from fbi[\w.]* import .*$", text, flags=re.M) == [
        "from fbi.statmath import formulas as fx", "from fbi.stats import facts, reading, rival_strength, team",
        "from fbi.stats.reading import Document", "from fbi.stats.rival_strength import LeagueStrength"]
    assert ".execute(" not in text and "INSERT" not in text and "UPDATE" not in text, "the cuts arrange what the readers read"
    assert cuts.VERSION == "stats-cuts-v2"
