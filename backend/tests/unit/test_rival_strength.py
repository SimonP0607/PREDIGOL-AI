"""RP-6.3: the third of the league a rival stood in at the date of a match (``fbi.stats.rival_strength``) - a rating going into a match counts
only what kicked off before it; a rival or a league that is not rated is not placed and says why; equal ratings share the better rank; the
minimums are the ones the models and the statistics already use; the module only reads."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fbi.backtesting import walkforward
from fbi.stats import rival_strength as rs
from fbi.stats import team

K = datetime(2026, 11, 20, 18, tzinfo=UTC)
"""The kick-off of the match whose rival is placed."""
SRC = Path(rs.__file__)


def history(*ratings: float, last: datetime = K - timedelta(days=3)) -> rs.History:
    """A team's rated matches, one a week, the last one at ``last``, with these ratings after each (oldest first)."""
    n = len(ratings)
    return rs.History(tuple(last - timedelta(days=7 * (n - 1 - k)) for k in range(n)), tuple(float(r) for r in ratings))


def flat(rating: float, n: int = rs.MIN_RATED, **kw: datetime) -> rs.History:
    return history(*([rating] * n), **kw)


def league(ratings: dict[int, rs.History], *, run: tuple[str, int] | None = ("elo-v2.0", 41), teams: set[int] | None = None) -> rs.LeagueStrength:
    return rs.LeagueStrength(7, K, run, frozenset(ratings if teams is None else teams), ratings)


def test_the_minimums_are_the_ones_the_models_and_the_statistics_already_use() -> None:
    assert rs.MIN_RATED == walkforward.MIN_ELO_HISTORY == 10, "a team on fewer rated matches is still mostly the starting value"
    assert rs.MIN_TEAMS == team.MIN_TEAMS == 8, "the teams a league's percentile needs"
    assert rs.THIRDS == ("top", "mid", "bottom") and len(set(rs.REASONS)) == 4


def test_a_rating_going_into_a_match_counts_only_what_kicked_off_strictly_before_it() -> None:
    h = history(1500, 1520, 1490)
    first, second, third = h.kickoffs
    assert h.before(first) == (None, 0), "nothing before its first rated match"
    assert h.before(second) == (1500.0, 1), "the match that kicks off at that moment is not behind it"
    assert h.before(second + timedelta(seconds=1)) == (1520.0, 2)
    assert h.before(third + timedelta(days=400)) == (1490.0, 3)
    assert rs.History().before(K) == (None, 0)


def test_a_match_is_never_part_of_its_own_past_whatever_kick_off_the_ratings_kept() -> None:
    # ten old matches; the ratings kept the eleventh (fixture 77) one hour BEFORE the kick-off the document has for it, and a twelfth after it
    kickoffs = (*[K - timedelta(days=7 * (11 - k)) for k in range(10)], K - timedelta(hours=1), K - timedelta(minutes=30))
    ratings = (*[1500.0] * 10, 1800.0, 1900.0)
    h = rs.History(kickoffs, ratings, {100 + i: i for i in range(10)} | {77: 10, 78: 11})
    assert h.before(K) == (1900.0, 12), "by the clock alone both would be behind it"
    assert h.before(K, fixture_id=77) == (1500.0, 10), "the match itself and what was rated after it are not"
    assert h.before(K, fixture_id=78) == (1800.0, 11)
    assert h.before(K, fixture_id=999) == (1900.0, 12), "a match the ratings do not know changes nothing"
    assert h.before(K - timedelta(hours=2), fixture_id=77) == (1500.0, 10), "kept after the moment asked: the clock already leaves it out"
    assert h.before(K - timedelta(days=30), fixture_id=77) == h.before(K - timedelta(days=30)) == (1500.0, 7), "naming it never brings anything in"
    assert rs.History(kickoffs, ratings).before(K, fixture_id=77) == (1900.0, 12), "without the positions only the clock decides"


def test_naming_the_match_keeps_its_result_out_of_the_rivals_strength_and_out_of_the_leagues() -> None:
    stored_early = K - timedelta(hours=1)

    def played(h: rs.History, rating_after: float) -> rs.History:
        """The same history plus the match itself (fixture 77), kept by the ratings an hour before the kick-off the document has."""
        return rs.History((*h.kickoffs, stored_early), (*h.ratings, rating_after), {77: len(h.kickoffs)})

    ratings = {t: flat(1700 - 20 * t) for t in range(10)}
    ratings[9] = played(ratings[9], 1800.0)  # the rival: the weakest wins this very match and would become the strongest
    lg = league(ratings)
    by_the_clock, named = lg.place(9, K), lg.place(9, K, fixture_id=77)
    assert (by_the_clock.rank, by_the_clock.third) == (1, "top")
    assert (named.rank, named.third, named.rating) == (10, "bottom", 1520.0), "placed with the strength it took into the match"

    ratings = {t: flat(1700 - 20 * t) for t in range(10)}
    ratings[5] = played(ratings[5], 1400.0)  # the other side of that match: it loses it and would drop below team 6
    lg = league(ratings)
    assert (lg.place(6, K).rank, lg.place(6, K, fixture_id=77).rank) == (6, 7), "nor does the match move the league the rival is ranked in"


@pytest.mark.parametrize(("teams", "sizes"), [(8, (3, 3, 2)), (9, (3, 3, 3)), (10, (4, 3, 3)), (11, (4, 4, 3)), (18, (6, 6, 6)), (20, (7, 7, 6)),
                                               (24, (8, 8, 8))])
def test_the_thirds_of_a_league_in_order_and_never_two_apart(teams: int, sizes: tuple[int, int, int]) -> None:
    thirds = [rs.third_of(rank, teams) for rank in range(1, teams + 1)]
    assert tuple(thirds.count(t) for t in rs.THIRDS) == sizes
    assert thirds == sorted(thirds, key=rs.THIRDS.index), "a stronger team is never in a weaker third"
    assert max(sizes) - min(sizes) <= 1 and sizes[0] >= sizes[1] >= sizes[2]


def test_a_rank_outside_the_league_is_an_error_not_a_third() -> None:
    for rank, teams in ((0, 10), (11, 10), (1, 0)):
        with pytest.raises(ValueError, match="rank"):
            rs.third_of(rank, teams)


def test_a_rival_is_placed_among_the_rated_teams_of_its_league() -> None:
    lg = league({t: flat(1700 - 20 * t) for t in range(10)})  # team 0 the strongest ... team 9 the weakest
    placed = [lg.place(t, K) for t in range(10)]
    assert [p.rank for p in placed] == list(range(1, 11)) and all(p.rated_teams == 10 and p.reason is None for p in placed)
    assert [p.third for p in placed] == ["top"] * 4 + ["mid"] * 3 + ["bottom"] * 3
    assert placed[3].rating == 1640.0


def test_without_a_run_nothing_is_placed() -> None:
    lg = league({t: flat(1700 - 20 * t) for t in range(10)}, run=None)
    assert lg.run_id is None
    assert lg.place(0, K) == rs.Placement(None, rs.NO_RUN)


def test_the_run_is_cited_by_its_version_and_its_number() -> None:
    assert league({}, run=("elo-v2.0", 412)).run_id == "elo-v2.0:412"


def test_a_rival_without_a_rating_or_on_few_matches_is_not_placed_and_says_which() -> None:
    ratings = {t: flat(1700 - 20 * t) for t in range(10)}
    ratings[10] = flat(1900, rs.MIN_RATED - 1)
    ratings[11] = flat(1900, rs.MIN_RATED)
    lg = league(ratings)
    assert lg.place(99, K) == rs.Placement(None, rs.RIVAL_UNRATED), "a team the Elo has never seen"
    few = lg.place(10, K)
    assert (few.third, few.reason, few.rating) == (None, rs.RIVAL_FEW_MATCHES, 1900.0), "nine rated matches: still mostly the starting value"
    assert lg.place(11, K).third == "top", "ten are enough"
    assert lg.place(0, K).rated_teams == 11, "and the team on nine matches is not one of the league's rated teams"


def test_the_tenth_match_must_be_behind_the_kick_off() -> None:
    ratings = {t: flat(1700 - 20 * t) for t in range(10)}
    ratings[10] = flat(1900, rs.MIN_RATED, last=K)  # its tenth rated match kicks off at the same moment
    lg = league(ratings)
    assert lg.place(10, K).reason == rs.RIVAL_FEW_MATCHES
    assert lg.place(10, K + timedelta(minutes=1)).third == "top"


def test_the_thirds_need_eight_rated_teams() -> None:
    seven = league({t: flat(1700 - 20 * t) for t in range(7)})
    short = seven.place(0, K)
    assert (short.third, short.reason, short.rank, short.rated_teams) == (None, rs.FEW_TEAMS, None, 7)
    eight = league({t: flat(1700 - 20 * t) for t in range(8)})
    assert [eight.place(t, K).third for t in range(8)] == ["top"] * 3 + ["mid"] * 3 + ["bottom"] * 2
    unrated_do_not_count = league({**{t: flat(1700 - 20 * t) for t in range(7)}, 7: flat(1500, 3), 8: rs.History()})
    assert unrated_do_not_count.place(0, K).reason == rs.FEW_TEAMS


def test_equal_ratings_share_the_better_rank() -> None:
    ratings = {t: flat(1700 - 20 * t) for t in range(9)}
    ratings[9] = flat(1700 - 20 * 3)  # the same rating as team 3
    lg = league(ratings)
    a, b = lg.place(3, K), lg.place(9, K)
    assert (a.rank, b.rank) == (4, 4) and a.third == b.third == "top"
    assert lg.place(4, K).rank == 6, "the next one counts both"


def test_the_strength_is_the_one_going_into_that_match_not_a_later_one() -> None:
    ratings = {t: flat(1700 - 20 * t, last=K - timedelta(days=60)) for t in range(10)}
    climbs = K - timedelta(days=10)
    ratings[9] = rs.History((*ratings[9].kickoffs, climbs), (*ratings[9].ratings, 1800.0))  # the weakest wins big ten days before
    lg = league(ratings)
    before, after = lg.place(9, climbs), lg.place(9, K)
    assert (before.third, before.rank) == ("bottom", 10), "at the kick-off of the match that moved it, it had not moved yet"
    assert (after.third, after.rank) == ("top", 1)
    assert (lg.place(3, climbs).third, lg.place(3, K).third) == ("top", "mid"), "and a team it overtook drops a rank"


def test_a_rival_from_outside_the_season_is_still_ranked_against_the_league() -> None:
    ratings = {t: flat(1700 - 20 * t) for t in range(10)}
    ratings[50] = flat(1705)
    lg = league(ratings, teams=set(range(10)))
    guest = lg.place(50, K)
    assert (guest.rank, guest.rated_teams, guest.third) == (1, 11, "top")
    assert lg.place(0, K).rated_teams == 10, "and it is not one of the league's teams for anybody else"


def test_it_only_reads_and_only_the_two_tables_it_names() -> None:
    text = SRC.read_text(encoding="utf-8")
    statements = [rs.RUN_SQL, rs.TEAMS_SQL, rs.HISTORY_SQL]
    assert all(s.lstrip().upper().startswith(("SELECT", "WITH")) for s in statements)
    assert not re.search(r"\b(INSERT|UPDATE|DELETE|TRUNCATE|ALTER|DROP|CREATE)\b", "\n".join(statements).upper())
    assert sorted(set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_]+\.[a-z_]+)", "\n".join(statements)))) == sorted(rs.TABLES)
    assert text.count(".execute(") == 3 and "commit" not in text, "three reads and nothing else"
    assert "computed_at <= %(at)s" in rs.RUN_SQL and "kickoff_at < %(at)s" in rs.HISTORY_SQL, "nothing computed or played after the moment asked"


def test_it_imports_nothing_that_calculates_decides_or_forecasts() -> None:
    imports = re.findall(r"^(?:from|import)\s+(fbi[\w.]*)", SRC.read_text(encoding="utf-8"), flags=re.M)
    assert imports == [], f"the strength is read from stored ratings with no help from the engines: {imports}"
