"""RP-4.3, second tranche: the minutes of the usual starters and the probable rotation (``fbi.ai.minutes_facts``). The line-ups are built by hand so every
number is known: a usual starter is the one who opened at least 60 % of the last five matches with a full line-up, the minutes count only the 14 days before the
match and only matches with statistics, the rotation needs the rest to be short AND the team's own history to show the drop, it is never said without enough pairs,
and it can only be «probable». The database side is ``tests/integration/test_minutes_facts_db.py``."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fbi.ai import calendar_facts as cf
from fbi.ai import factor_schema
from fbi.ai import minutes_facts as mf
from fbi.ai import stakes_facts as sf

KICKOFF = datetime(2026, 11, 28, 20, tzinfo=UTC)
XI = tuple(range(1, 12))


def game(fid: int, days_before: float, starters: tuple[int, ...] = XI, *, minutes: int | None = 90) -> mf.Game:
    return mf.Game(fid, KICKOFF - timedelta(days=days_before), frozenset(starters),
                   {} if minutes is None else dict.fromkeys(starters, minutes))


def test_a_usual_starter_opened_at_least_sixty_percent_of_the_last_five_full_lineups() -> None:
    games = [game(i, 30 - 5 * i, XI if i < 4 else (*range(1, 10), 20, 21)) for i in range(1, 6)]
    found = mf.usual_starters(games, KICKOFF)
    assert found is not None
    players, recent = found
    assert len(recent) == 5 and players == frozenset(range(1, 12)), "20 and 21 started only 2 of 5, 10 and 11 started 3 of 5"


def test_fewer_than_three_full_lineups_say_nothing() -> None:
    assert mf.usual_starters([game(1, 5), game(2, 10)], KICKOFF) is None
    short = mf.Game(3, KICKOFF - timedelta(days=3), frozenset(range(1, 10)), {})
    assert mf.usual_starters([game(1, 5), game(2, 10), short], KICKOFF) is None, "a line-up of nine is not a full line-up"
    assert mf.minutes_fact([game(1, 5), game(2, 10)], KICKOFF, "Leones") is None


def test_the_minutes_count_only_the_fortnight_before_and_only_matches_with_statistics() -> None:
    games = [game(1, 20), game(2, 12, minutes=90), game(3, 6, minutes=60), game(4, 3, minutes=None), game(5, 1, minutes=90)]
    fact = mf.minutes_fact(games, KICKOFF, "Leones")
    assert fact is not None
    calc = fact.calculation
    assert calc["usual_starters"] == 11 and calc["matches_in_14d"] == 3 and calc["fixtures_in_14d"] == [2, 3, 5]
    assert calc["mean_minutes"] == 240.0 and calc["heavy_180_or_more"] == 11 and calc["max_minutes"] == calc["min_minutes"] == 240
    assert "sus 11 titulares habituales" in fact.claim and "240,0 minutos de media en los 14 días anteriores, en 3 partidos con estadísticas" in fact.claim
    assert "11 de ellos jugó 180 minutos o más" in fact.claim and fact.certainty is None and fact.kind == "schedule"
    assert not any(w in fact.claim for w in ("cansad", "fatiga", "desgaste"))


def test_without_a_match_of_the_fortnight_with_statistics_there_is_no_minutes_fact() -> None:
    assert mf.minutes_fact([game(1, 30), game(2, 25), game(3, 20), game(4, 3, minutes=None)], KICKOFF, "Leones") is None


def test_a_match_played_after_the_kickoff_asked_is_never_used() -> None:
    games = [game(1, 30), game(2, 25), game(3, 20), game(4, 2), game(5, -1)]
    fact = mf.minutes_fact(games, KICKOFF, "Leones")
    assert fact is not None and fact.calculation["fixtures_in_14d"] == [4]


def history(short_repeat: int, long_repeat: int, *, short_n: int = 3, long_n: int = 3) -> list[mf.Game]:
    """Pairs of full line-ups: ``short_n`` pairs 3 days apart that repeat ``short_repeat`` starters and ``long_n`` pairs 7 days apart that repeat ``long_repeat``."""
    games: list[mf.Game] = []
    day, current = 170.0, set(XI)
    spec = [(3.0, short_repeat)] * short_n + [(7.0, long_repeat)] * long_n
    games.append(mf.Game(0, KICKOFF - timedelta(days=day), frozenset(current), {}))
    fresh = 100
    for fid, (gap, repeat) in enumerate(spec, start=1):
        day -= gap
        kept = sorted(current)[:repeat]
        new = set(kept) | set(range(fresh, fresh + 11 - repeat))
        fresh += 20
        games.append(mf.Game(fid, KICKOFF - timedelta(days=day), frozenset(new), {}))
        current = new
    return games


def test_a_probable_rotation_needs_a_short_rest_and_the_pattern_in_the_teams_own_history() -> None:
    games = history(short_repeat=7, long_repeat=10)
    fact = mf.rotation_fact(games, KICKOFF, 3.0, "Leones")
    assert fact is not None and fact.certainty == "probable" and fact.kind == "rotation" and fact.story == "rotation"
    assert fact.calculation["pairs_short"] == 3 and fact.calculation["pairs_longer"] == 3
    assert fact.calculation["mean_repeated_short"] == 7.0 and fact.calculation["mean_repeated_longer"] == 10.0 and fact.calculation["difference"] == 3.0
    assert "rotación probable" in fact.claim and "7,0 de 11 titulares" in fact.claim and "no una alineación anunciada" in fact.claim
    assert mf.rotation_fact(games, KICKOFF, 5.0, "Leones") is None, "the rest before this match is longer than 4 days"
    assert mf.rotation_fact(games, KICKOFF, None, "Leones") is None, "no calendar, no rest: nothing is said"


def test_the_history_must_show_a_drop_of_one_and_a_half_starters_with_at_least_three_pairs_each_way() -> None:
    assert mf.rotation_fact(history(9, 10), KICKOFF, 3.0, "Leones") is None, "a drop of one starter is not a pattern"
    assert mf.rotation_fact(history(7, 10), KICKOFF, 3.0, "Leones") is not None
    assert mf.rotation_fact(history(8, 10, short_n=2), KICKOFF, 3.0, "Leones") is None, "two short pairs are too few"
    assert mf.rotation_fact(history(7, 10, long_n=2), KICKOFF, 3.0, "Leones") is None, "two long pairs are too few"
    assert mf.rotation_fact(history(10, 7), KICKOFF, 3.0, "Leones") is None, "more rotation with more rest is the opposite of the pattern"


def test_the_rotation_is_an_informacion_probable_and_never_a_confirmed_fact() -> None:
    assert factor_schema.category_of("PROBABLE", "own_calc", None, "probable") == "informacion_probable"
    assert factor_schema.category_of("CONFIRMED", "own_calc", None, "probable") == "informacion_probable"
    assert factor_schema.category_of("PROBABLE", "own_calc") == "hecho_confirmado", "the calculated facts of before are untouched"
    assert factor_schema.category_of("PROBABLE", "web", "media", "probable") == "informacion_probable"
    assert factor_schema.category_of("RUMOR", "web", "social", "probable") == "rumor", "only our own calculation can say it of itself"


def side(story: mf.Derived) -> cf.SideFact:
    match = sf.Match(10, KICKOFF, 1, 2)
    return cf.SideFact(match, 1, "home", story.claim, story.calculation, story.kind, story.claim_type, story.story, story.certainty)


def test_both_facts_become_complete_items_of_their_own_story_and_the_rotation_says_it_is_probable() -> None:
    at = KICKOFF - timedelta(days=2)
    minutes = mf.minutes_fact([game(1, 30), game(2, 25), game(3, 20), game(4, 3)], KICKOFF, "Leones")
    rotation = mf.rotation_fact(history(7, 10), KICKOFF, 3.0, "Leones")
    assert minutes is not None and rotation is not None
    a, b = cf.item_of(side(minutes), at=at), cf.item_of(side(rotation), at=at)
    for item in (a, b):
        assert item.origin == "own_calc" and item.fact_schema == factor_schema.VERSION and item.fresh_until == KICKOFF and item.side == "home"
        assert factor_schema.missing(item.fact_view()) == [], "complete in the seven attributes"
    assert (a.kind, a.claim_type, a.story_key) == ("schedule", "SCHEDULE", "minutes:10:1") and a.attributes["calculation"] == mf.VERSION
    assert "certainty" not in a.attributes
    assert (b.kind, b.claim_type, b.story_key) == ("rotation", "OTHER", "rotation:10:1") and b.attributes["certainty"] == "probable"
    assert b.confidence < a.confidence and b.relevance <= a.relevance


def test_no_fact_names_a_player_or_judges_the_condition_of_the_team() -> None:
    minutes = mf.minutes_fact([game(1, 30), game(2, 25), game(3, 20), game(4, 3)], KICKOFF, "Leones")
    rotation = mf.rotation_fact(history(7, 10), KICKOFF, 3.0, "Leones")
    assert minutes is not None and rotation is not None
    for fact in (minutes, rotation):
        assert len(fact.claim) <= mf.MAX_CLAIM and "player" not in str(fact.calculation.keys())
        assert not any(w in fact.claim.lower() for w in ("cansad", "fatiga", "lesion", "lesión", "probabilidad de ganar"))


# ── IA-523: a line-up sheet the provider filed under the other team ─────────────────────────────────────────────────────────────────

RIVAL = tuple(range(101, 112))
RESERVES = tuple(range(201, 212))


def filed(fid: int, days_before: float, own: tuple[int, ...], theirs: tuple[int, ...], *, minutes: int = 90) -> mf.Game:
    """A match as the provider filed it: the eleven under the team, the eleven under its rival, and the minutes of each."""
    return mf.Game(fid, KICKOFF - timedelta(days=days_before), frozenset(own), dict.fromkeys(own, minutes), frozenset(theirs), dict.fromkeys(theirs, minutes - 1))


def test_the_rows_say_which_sheet_each_player_was_filed_under() -> None:
    at = KICKOFF - timedelta(days=3)
    rows = [{"fixture_id": 7, "kickoff_at": at, "player": p, "starter": True, "minutes": 90, "own": True} for p in XI]
    rows += [{"fixture_id": 7, "kickoff_at": at, "player": p, "starter": p != 111, "minutes": None, "own": False} for p in RIVAL]
    (got,) = mf.games_of(rows)
    assert got.starters == frozenset(XI) and got.theirs == frozenset(RIVAL) - {111} and got.full and not got.swapped
    assert got.minutes == dict.fromkeys(XI, 90) and got.their_minutes == {}, "a player without a statistics row has no minutes, on either sheet"
    (old,) = mf.games_of([{"fixture_id": 7, "kickoff_at": at, "player": 1, "starter": True, "minutes": 90}])
    assert old.starters == {1} and old.theirs == frozenset(), "a row that does not say whose sheet it is of is of the team's own"


def test_a_sheet_filed_under_the_rival_is_read_from_the_other_one() -> None:
    """Wycombe - Bristol Rovers, EFL Trophy, 6-oct-2026: the eleven filed under Wycombe was Bristol Rovers'."""
    mine = (*XI[:9], 301, 302)
    games = [filed(1, 20, XI, RESERVES), filed(2, 13, XI, RESERVES), filed(3, 10, RIVAL, mine), filed(4, 6, XI, RESERVES), filed(5, 2, XI, RESERVES)]
    assert mf.rotation_pairs(games, KICKOFF) == ([0, 0, 11], [11]), "as filed: no starter repeated into the match, none out of it"
    got = mf.straightened(games)
    assert [g.swapped for g in got] == [False, False, True, False, False]
    assert got[2].starters == frozenset(mine) and got[2].theirs == frozenset(RIVAL) and got[2].fixture_id == 3
    assert got[2].minutes == dict.fromkeys(mine, 89) and got[2].their_minutes == dict.fromkeys(RIVAL, 90), "the minutes go with their sheet"
    assert mf.rotation_pairs(got, KICKOFF) == ([9, 9, 11], [11]), "nine of its eleven had started the match before, and nine started the next"
    assert [g for i, g in enumerate(got) if i != 2] == [g for i, g in enumerate(games) if i != 2], "no other match is touched"


def test_a_real_change_of_the_whole_eleven_is_left_alone() -> None:
    """A cup night with the reserves: nobody of the usual eleven on either sheet."""
    games = [filed(1, 20, XI, RIVAL), filed(2, 13, XI, RIVAL), filed(3, 10, RESERVES, tuple(range(401, 412))), filed(4, 6, XI, RIVAL)]
    assert mf.straightened(games) == games
    assert mf.rotation_pairs(mf.straightened(games), KICKOFF) == ([0, 0], [11])


def test_a_sheet_is_only_the_rivals_with_both_halves_of_the_evidence() -> None:
    around = [filed(1, 20, XI, RESERVES), filed(2, 13, XI, RESERVES), filed(4, 6, XI, RESERVES)]

    def third(own: tuple[int, ...], theirs: tuple[int, ...]) -> bool:
        return mf.straightened([*around[:2], filed(3, 10, own, theirs), around[2]])[2].swapped

    assert third(RIVAL, XI) and third((*RIVAL[:9], 1, 2), (*XI[:6], *range(501, 506)))
    assert not third((*RIVAL[:8], 1, 2, 3), XI), "three of the eleven filed under the team are its own: not a sheet of the rival"
    assert not third(RIVAL, (*XI[:5], *range(501, 507))), "five of the other sheet are the team's: not enough to call it the team's"
    assert not third(XI, RIVAL) and not third(XI, XI)
    assert mf.REVERSED_OWN == 2 and mf.REVERSED_THEIRS == 6 and mf.WITNESSES == 3


def test_a_match_needs_two_full_line_ups_around_it_and_they_may_be_the_ones_after() -> None:
    wrong = filed(1, 20, RIVAL, XI)
    assert not mf.straightened([wrong, filed(2, 13, XI, RESERVES)])[0].swapped, "one match around it says too little"
    assert mf.straightened([wrong, filed(2, 13, XI, RESERVES), filed(3, 10, XI, RESERVES)])[0].swapped, "the first match of the history, told by the next two"
    short = filed(2, 13, XI[:9], RESERVES)
    assert not mf.straightened([wrong, short, filed(3, 10, XI, RESERVES)])[0].swapped, "a line-up that is not of eleven is no witness"
    far = [wrong, *(filed(i, 20 - i, RESERVES, RIVAL) for i in range(2, 5)), filed(5, 3, XI, RESERVES), filed(6, 1, XI, RESERVES)]
    assert not mf.straightened(far)[0].swapped, "only the three matches after it are asked"


def test_two_matches_on_the_wrong_side_are_both_read_right() -> None:
    """Mansfield Town had two (6-oct and 10-nov-2026): each is told by the matches around it, as they were filed."""
    games = [filed(1, 40, XI, RESERVES), filed(2, 37, RIVAL, XI), filed(3, 33, XI, RESERVES), filed(4, 30, XI, RESERVES), filed(5, 27, RESERVES, XI),
             filed(6, 23, XI, RIVAL), filed(7, 20, XI, RIVAL)]
    got = mf.straightened(games)
    assert [g.swapped for g in got] == [False, True, False, False, True, False, False]
    assert mf.rotation_pairs(games, KICKOFF) == ([0, 0, 11, 0, 0, 11], [])
    assert mf.rotation_pairs(got, KICKOFF) == ([11] * 6, [])


def test_the_version_says_the_reading_changed() -> None:
    assert mf.VERSION == "minutes-facts-v2" and "minutes-facts-v2" in mf.SOURCE_NAME and "team_side" in mf.APPEARANCES_SQL
    assert "AS own" in mf.APPEARANCES_SQL and "AND lp.team_side = CASE" not in mf.APPEARANCES_SQL, "both sheets are read"
