"""The lists of a match the provider gave the other way round, found and kept (``sides-v2``, BE-136): every way they came in production (measured on
24-dic-2026), what is not one of them, since when each is known, and the views that give the four tables with the side right."""

from __future__ import annotations

import random
from collections.abc import Collection
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.people import player_history as ph
from fbi.people import side_corrections as sc
from fbi.people import sides
from fbi.people.side_corrections import Correction
from tests.integration.helpers import must_be_rejected_saying, scalar
from tests.integration.test_player_history_store import T0, World, world  # noqa: F401  (the fixture and the data)

MATCH = 20
"""The day of the match under test, after T0."""
KICKOFF = T0 + timedelta(days=MATCH)
S, L, K = sides.STATISTICS, sides.LINEUPS, sides.COACHES
G, C, U, R = sides.GOALS, sides.CARDS, sides.SUBSTITUTIONS, sides.REVIEWS
E = frozenset({G, C, U})
"""The kinds of events ``Pair.play`` gives a match."""


@dataclass
class Pair:
    """Two clubs of eleven men and a substitute who never gets on, and the matches between them and against others."""

    world: World
    national: bool = False
    home: int = 0
    away: int = 0
    men: dict[int, list[int]] = field(default_factory=dict)
    bench: dict[int, int] = field(default_factory=dict)
    coach: dict[int, int] = field(default_factory=dict)
    size: int = 11

    def __post_init__(self) -> None:
        kind = "National" if self.national else "Club"
        self.home, self.away = self.world.team(f"Home {kind}", self.national), self.world.team(f"Away {kind}", self.national)
        for team in (self.home, self.away):
            self.men[team] = [self.world.player() for _ in range(self.size)]
            self.bench[team] = self.world.player()
            self.coach[team] = int(scalar(self.world.db.execute("INSERT INTO core.coaches (provider_coach_id, name) VALUES (%s, %s) RETURNING id",
                                                                      (9_000_000 + team, f"Coach of {team}"))))

    @property
    def everyone(self) -> list[int]:
        return [p for team in self.men for p in (*self.men[team], self.bench[team])]

    def play(self, home: int, away: int, day: int, *, turned: Collection[str] = (), without: Collection[str] = (), status: str = "finished",
             told: int = 99) -> int:
        """A match with its lists - the statistics, the sheets with their coaches, and of each side a goal, a card and four substitutions -, except the ones
        it came ``without``; the ``turned`` ones give each team the men of the other. The statistics name the first ``told`` men of each side. A team that is
        not one of the two plays with men nobody else has, and no coach."""
        fid = self.world.fixture(home, away, day, status=status, national=self.national)
        eleven = {side: self.men.get(team) or [self.world.player() for _ in range(self.size)] for side, team in (("home", home), ("away", away))}
        for n, side in enumerate(sides.SIDES):
            players, team = eleven[side], {"home": home, "away": away}[side]
            put = {block: sides.other(side) if block in turned else side for block in sides.BLOCKS}
            if L not in without:
                self.world.lineup(fid, put[L], [(p, True) for p in players] + ([(self.bench[team], False)] if team in self.bench else []))
            if S not in without:
                self.world.stats(fid, put[S], [(p, 90, False) for p in players[:told]])
            for k, (block, man, kind, detail) in enumerate(((G, players[0], "Goal", "Normal Goal"), (C, players[1], "Card", "Yellow Card"),
                                                           *((U, man, "subst", None) for man in players[2:6]))):
                if block not in without:
                    self.event(fid, 10 * n + k, put[block], man, kind, detail)
        if L not in without and K not in without:
            for side, team in (("home", home), ("away", away)):
                if team in self.coach:
                    self.world.db.execute("UPDATE core.fixture_lineups SET coach_id = %s, coach_name = 'Coach of ' || %s, provider_coach_id = %s "
                                          "WHERE fixture_id = %s AND team_side = %s",
                                          (self.coach[team], str(team), team, fid, sides.other(side) if K in turned else side))
        return fid

    def event(self, fixture: int, seq: int, side: str | None, man: int, kind: str = "Goal", detail: str | None = "Normal Goal") -> None:
        self.world.db.execute(
            "INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, provider_player_id, event_type, detail, payload_hash, fetched_at) "
            "VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s, now())", (fixture, seq, seq + 1, side, man, kind, detail, self.world.seed.payload_hash))

    def others(self, *days: int) -> None:
        """Both of them play somebody else on each of these days, and every list of those matches comes as it should."""
        for day in days:
            self.play(self.home, self.world.team("Third", self.national), day)
            self.play(self.world.team("Fourth", self.national), self.away, day)

    def learn(self, day: int = MATCH - 1) -> None:
        """What the history knows at the end of that day (the pass that wrote it had not seen the match)."""
        ph.build(self.world.db, apply=True, sweep=True, now=T0 + timedelta(days=day))

    def found(self, *fixtures: int) -> dict[tuple[int, str], tuple[str, int, int, datetime]]:
        """What the rule says of these matches (of every match, when none is given): the reason, the men, the ones apart and since when."""
        return {k: (c.reason, c.men, c.apart, c.known_from) for k, c in sc.wanted(self.world.db, list(fixtures) or None).items()}


def score(pair: Pair, fixture: int, home: int, away: int, *, pens: tuple[int, int] | tuple[None, None] = (None, None)) -> None:
    pair.world.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, pen_home, pen_away) VALUES (%s, %s, %s, %s, %s) "
                          "ON CONFLICT (fixture_id) DO UPDATE SET goals_home = EXCLUDED.goals_home, goals_away = EXCLUDED.goals_away, "
                          "pen_home = EXCLUDED.pen_home, pen_away = EXCLUDED.pen_away", (fixture, home, away, *pens))


@pytest.fixture()
def pair(world: World) -> Pair:  # noqa: F811
    """Two clubs that have played others before the match under test, and the history has them."""
    pair = Pair(world)
    pair.others(5, 10)
    pair.learn()
    return pair


# ── the ways they came in production ─────────────────────────────────────────────────────────────────────────────────────


def test_the_lists_of_an_ordinary_match_are_as_they_should_be(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH)
    assert pair.found(fid) == {} and pair.found() == {}


def test_statistics_the_other_way_round_and_nothing_else(pair: Pair) -> None:
    """Manchester City - Newcastle and Arsenal - Chelsea of February 2026 (matches 36777 and 36776): the sheets were right, so the rule of before turned
    THEM. The men's other matches say which of the two lists is wrong."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={S})
    assert pair.found(fid) == {(fid, S): (sc.BY_MATCHES, 22, 22, KICKOFF)}, "the sheets agree with the statistics once these are right; so do the events"


def test_statistics_and_sheets_the_other_way_round_with_the_events_right(pair: Pair) -> None:
    """The six matches of the EFL Trophy of 6-oct-2026: the two lists agree with each other, so nothing in the match contradicts them but the events."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L})
    assert pair.found(fid) == {(fid, S): (sc.BY_MATCHES, 22, 22, KICKOFF), (fid, L): (sc.BY_STATISTICS, 22, 22, KICKOFF)}


def test_every_list_the_other_way_round(pair: Pair) -> None:
    """Oxford - Cheltenham of 10-nov-2026 (match 24620), with the coaches right."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L, *E})
    assert pair.found(fid) == {(fid, S): (sc.BY_MATCHES, 22, 22, KICKOFF), (fid, L): (sc.BY_STATISTICS, 22, 22, KICKOFF),
                               (fid, G): (sc.BY_LISTS, 2, 2, KICKOFF), (fid, C): (sc.BY_LISTS, 2, 2, KICKOFF), (fid, U): (sc.BY_LISTS, 8, 8, KICKOFF)}


def test_the_sheets_and_the_substitutions_the_other_way_round_with_the_goals_and_the_cards_right(pair: Pair) -> None:
    """How it comes most often: 371 of the 391 matches with the sheets turned found in production on 24-dic-2026. The score agrees with the goals."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, U})
    pair.event(fid, 90, "home", pair.men[pair.home][6])
    score(pair, fid, 2, 1)
    assert pair.found(fid) == {(fid, L): (sc.BY_STATISTICS, 22, 22, KICKOFF), (fid, U): (sc.BY_LISTS, 8, 8, KICKOFF)}


def test_sheets_coaches_and_events_the_other_way_round_with_the_statistics_right(pair: Pair) -> None:
    """Borussia Dortmund - Bayern of 30-sep-2020 (match 109678), 2-3: with the goals turned the score is right."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, K, *E})
    pair.event(fid, 90, "home", pair.men[pair.away][6])
    score(pair, fid, 1, 2)
    assert pair.found(fid) == {(fid, L): (sc.BY_STATISTICS, 22, 22, KICKOFF), (fid, K): (sc.BY_MATCHES, 2, 2, KICKOFF),
                               (fid, G): (sc.BY_LISTS, 3, 3, KICKOFF), (fid, C): (sc.BY_LISTS, 2, 2, KICKOFF), (fid, U): (sc.BY_LISTS, 8, 8, KICKOFF)}


def test_when_the_score_says_the_goals_are_right_nothing_of_the_match_is_turned(pair: Pair) -> None:
    """UCD - Drogheda of 7-nov-2026 (match 4568492): the provider changed the order of the two teams that very day and gave the score, the goals, the sheets and
    the coaches in the order of before. Turning the lists would leave the men right and the match won by the team that lost it."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, K, *E})
    pair.event(fid, 90, "home", pair.men[pair.away][6])
    db, both = pair.world.db, {(fid, block) for block in (L, K, *E)}
    assert set(pair.found(fid)) == both, "while it is played there is no score to say it"
    sc.refresh(db, apply=True)
    for goals in ((2, 2), (1, 2), (3, 1)):
        score(pair, fid, *goals)
        assert set(pair.found(fid)) == both, f"{goals}: a draw, the goals turned, or another count"
    score(pair, fid, 2, 1)
    report = sc.refresh(db, fixtures=[fid], apply=True)
    assert (report.deleted, report.against_the_score, dict(report.turned)) == (5, [fid], {}) and sc.stored(db) == {}
    assert report.as_dict()["against_the_score"] == [fid]


def test_a_shoot_out_says_it_too_and_an_own_goal_counts_for_the_team_that_gets_it(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, G, U})
    for seq, side in enumerate(("home", "home", "away"), start=60):
        man = pair.men[pair.away if side == "home" else pair.home][seq - 55]
        pair.world.db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, provider_player_id, event_type, detail, comments, "
                              "payload_hash, fetched_at) VALUES (%s, 'api-football', %s, 120, %s, %s, 'Goal', 'Penalty', 'Penalty Shootout', %s, now())",
                              (fid, seq, side, man, pair.world.seed.payload_hash))
    score(pair, fid, 1, 1, pens=(1, 2))
    assert (fid, G) in pair.found(fid)
    score(pair, fid, 1, 1, pens=(2, 1))
    assert pair.found(fid) == {}
    other = pair.play(pair.home, pair.away, MATCH + 1, turned={L, G, U})
    pair.event(other, 70, "home", pair.men[pair.home][7], detail="Own Goal")
    score(pair, other, 2, 1)
    assert pair.found(other) == {}, "a goal of each side and one the home side was given"
    db = pair.world.db
    db.execute("UPDATE core.fixture_events SET fixture_id = %s, seq = seq + 100 WHERE fixture_id = %s AND comments = 'Penalty Shootout'", (other, fid))
    score(pair, other, 2, 1, pens=(2, 1))
    assert pair.found(other) == {}, "a second leg won and then lost on penalties: they are not goals of the match"


def test_the_sheets_of_a_match_with_no_statistics_are_read_by_their_mens_other_matches(pair: Pair) -> None:
    """The qualifying rounds of the Conference League of July 2025, which no rule reached."""
    fid = pair.play(pair.home, pair.away, MATCH, turned={L}, without={S})
    assert pair.found(fid) == {(fid, L): (sc.BY_MATCHES, 24, 24, KICKOFF)}, "the substitutes who never got on too"
    both = pair.play(pair.home, pair.away, MATCH + 1, turned={L, U}, without={S})
    assert set(pair.found(both)) == {(both, L), (both, U)}, "and the substitutions by those sheets"


def test_statistics_with_too_few_men_known_from_other_matches_go_with_the_sheets(world: World) -> None:  # noqa: F811
    """Six men of the match have played no other with either club: nothing says of the statistics, which name only them, that they are the other way
    round, but the rest of the sheets do."""
    pair = Pair(world)
    pair.others(5, 10)
    pair.learn()
    new = {team: [world.player() for _ in range(3)] for team in (pair.home, pair.away)}
    for team, newcomers in new.items():
        pair.men[team] = newcomers + pair.men[team][:8]
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L}, without=E, told=3)
    assert pair.found(fid) == {(fid, L): (sc.BY_MATCHES, 18, 18, KICKOFF), (fid, S): (sc.BY_LISTS, 6, 6, KICKOFF)}


def test_a_national_side_is_told_by_the_caps_of_its_men(world: World) -> None:  # noqa: F811
    pair = Pair(world, national=True)
    pair.others(5, 10)
    pair.learn()
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L, *E})
    assert {k: v[:3] for k, v in pair.found(fid).items() if k[1] in (S, L)} == {(fid, S): (sc.BY_MATCHES, 22, 22), (fid, L): (sc.BY_STATISTICS, 22, 22)}, \
        "nothing in the match contradicts itself"
    ph.build(world.db, apply=True, sweep=True, now=KICKOFF + timedelta(days=1))
    assert {p: c[0] for p, c in world.caps(fid).items()} == {p: team for team in pair.men for p in (*pair.men[team], pair.bench[team])}


# ── the events, kind by kind ────────────────────────────────────────────────────────────────────────────────────────────────


def test_in_a_match_with_a_list_the_other_way_round_one_man_is_enough_for_a_kind_of_events(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={L}, without=E)
    ours, theirs = pair.men[pair.home], pair.men[pair.away]
    pair.event(fid, 1, "away", ours[0])
    pair.event(fid, 2, "home", ours[1], "Card", "Yellow Card")
    pair.event(fid, 3, "away", ours[2], "Card", "Yellow Card")
    pair.event(fid, 4, "home", theirs[3], "Var", "Goal cancelled")
    pair.event(fid, 5, None, ours[8], "subst", None)
    assert {k: v[1:3] for k, v in pair.found(fid).items() if k[1] != L} == {(fid, G): (1, 1), (fid, R): (1, 1)}, \
        "one card on each side says nothing; an event on no side is not asked"


def test_a_man_with_two_events_is_one_man_and_one_only_in_the_sheets_is_told_by_them(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={L}, without=E)
    for seq, man in enumerate((*pair.men[pair.home][:2], pair.men[pair.home][0], pair.bench[pair.home])):
        pair.event(fid, seq, "away", man, "Card", "Yellow Card")
    assert pair.found(fid)[(fid, C)] == (sc.BY_LISTS, 3, 3, KICKOFF), "the substitute is in the sheets alone, which are turned"


def test_the_events_of_a_match_whose_lists_are_right_need_five_men(pair: Pair) -> None:
    """Pyramids - Ceramica Cleopatra (match 7090847): only the cards were the other way round, eight of eight."""
    few = pair.play(pair.home, pair.away, MATCH, without={C})
    ours, theirs = pair.men[pair.home], pair.men[pair.away]
    for seq, (side, man) in enumerate((*(("away", m) for m in ours[:2]), *(("home", m) for m in theirs[:2])), start=30):
        pair.event(few, seq, side, man, "Card", "Yellow Card")
    assert pair.found(few) == {} == pair.found()
    pair.event(few, 40, "home", theirs[2], "Card", "Red Card")
    assert pair.found(few) == pair.found() == {(few, C): (sc.BY_LISTS, 5, 5, KICKOFF)}
    other = pair.play(pair.home, pair.away, MATCH + 1, turned={G, C})
    assert pair.found(other) == {}, "two goals and two cards"
    pair.event(other, 50, "away", ours[7], "Card", "Yellow Card")
    since = KICKOFF + timedelta(days=1)
    assert pair.found(other) == {(other, G): (sc.BY_LISTS, 2, 2, since), (other, C): (sc.BY_LISTS, 3, 3, since)}, "five men between the two kinds"
    mess = pair.play(pair.home, pair.away, MATCH + 2, turned={G}, without={C})
    for seq, (side, man) in enumerate((*(("away", m) for m in ours[1:4]), *(("home", m) for m in ours[4:9])), start=30):
        pair.event(mess, seq, side, man, "Card", "Yellow Card")
    assert pair.found(mess) == {}, "three cards of eight on the other side are not a kind turned, so two goals are alone"


def test_a_match_with_its_events_the_other_way_round_and_its_lists_right(pair: Pair) -> None:
    """Rosario Central - River Plate of 23-dic-2023 (match 7082797): the substitutions are enough to say it, so the two goals are too."""
    fid = pair.play(pair.home, pair.away, MATCH, turned=E)
    assert pair.found(fid) == pair.found() == {(fid, G): (sc.BY_LISTS, 2, 2, KICKOFF), (fid, C): (sc.BY_LISTS, 2, 2, KICKOFF), (fid, U): (sc.BY_LISTS, 8, 8, KICKOFF)}


def test_an_own_goal_is_filed_under_the_team_that_gets_it(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={L}, without=E)
    for n, man in enumerate(pair.men[pair.home][:5]):
        pair.event(fid, n, "away", man, detail="Own Goal")
    assert set(pair.found(fid)) == {(fid, L)}, "five own goals, each under the other team, as they should be"
    other = pair.play(pair.home, pair.away, MATCH + 1, turned={L}, without=E)
    pair.event(other, 1, "home", pair.men[pair.home][0], detail="Own Goal")
    assert pair.found(other)[(other, G)] == (sc.BY_LISTS, 1, 1, KICKOFF + timedelta(days=1)), "and one under his own"


def test_events_against_lists_nothing_answers_for_do_not_say_which_of_the_two_is_wrong(world: World) -> None:  # noqa: F811
    pair = Pair(world)
    lists, events = pair.play(pair.home, pair.away, MATCH, turned={S, L}), pair.play(pair.home, pair.away, MATCH + 7, turned=E)
    pair.learn(MATCH + 8)
    assert pair.found() == {}, "the two matches look alike: their men are on one side in the lists and on the other in the events"
    pair.others(MATCH + 10)
    pair.learn(MATCH + 11)
    since = KICKOFF + timedelta(days=10)
    assert {k: (v[0], v[3]) for k, v in pair.found().items()} == {(lists, S): (sc.BY_MATCHES, since), (lists, L): (sc.BY_STATISTICS, since),
                                                                  **{(events, k): (sc.BY_LISTS, since) for k in E}}


# ── the coaches ─────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_one_coach_of_the_rival_moves_both_unless_the_other_is_with_his_team(pair: Pair) -> None:
    db = pair.world.db
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, K})
    db.execute("UPDATE core.fixture_lineups SET coach_id = NULL WHERE fixture_id = %s AND team_side = 'home'", (fid,))
    assert pair.found(fid)[(fid, K)] == (sc.BY_MATCHES, 1, 1, KICKOFF)
    db.execute("UPDATE core.fixture_lineups SET coach_id = %s WHERE fixture_id = %s AND team_side = 'away'", (pair.coach[pair.away], fid))
    assert set(pair.found(fid)) == {(fid, L)}, "with his team: he stays"
    db.execute("UPDATE core.fixture_lineups SET coach_id = %s WHERE fixture_id = %s AND team_side = 'home'", (pair.coach[pair.away], fid))
    assert (fid, K) not in pair.found(fid), "one with the rival and one with his own say nothing"
    db.execute("UPDATE core.fixture_lineups SET coach_id = NULL WHERE fixture_id = %s", (fid,))
    assert (fid, K) not in pair.found(fid)


def test_the_coaches_of_a_sheet_that_is_right_are_not_asked(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={K})
    assert pair.found(fid) == {} == pair.found()


def test_a_coach_told_by_a_later_match_is_known_since_it(world: World) -> None:  # noqa: F811
    pair = Pair(world)
    pair.play(pair.home, world.team("Third", False), 5, without={K})
    pair.play(world.team("Fourth", False), pair.away, 5, without={K})
    pair.learn()
    fid = pair.play(pair.home, pair.away, MATCH, turned={L, K})
    assert (fid, K) not in pair.found(fid)
    pair.play(pair.away, pair.home, MATCH + 2)
    assert (fid, K) not in pair.found(fid), "a second leg between the same two is no witness of a coach either"
    pair.others(MATCH + 6)
    assert pair.found(fid)[(fid, K)] == (sc.BY_MATCHES, 2, 2, KICKOFF + timedelta(days=6)) and pair.found(fid)[(fid, L)][3] == KICKOFF


# ── since when it is known ──────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_match_with_nothing_before_it_is_settled_by_the_ones_after_and_is_known_since_the_one_that_completed_it(world: World) -> None:  # noqa: F811
    """The first match of a season: until its men play another one nobody can say it (a reader that asks what was known then must leave it out)."""
    pair = Pair(world)
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L})
    pair.learn(MATCH + 1)
    assert pair.found(fid) == {}, "nothing is known of these men but this match, and it says both things of nobody"
    pair.others(MATCH + 3, MATCH + 9)
    pair.learn(MATCH + 10)
    completed = KICKOFF + timedelta(days=3)
    assert pair.found(fid) == {(fid, S): (sc.BY_MATCHES, 22, 22, completed), (fid, L): (sc.BY_STATISTICS, 22, 22, completed)}


def test_what_the_matches_before_say_is_known_at_the_kick_off_whatever_comes_later(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={S})
    at_once = pair.found(fid)
    pair.others(MATCH + 3)
    pair.learn(MATCH + 4)
    assert pair.found(fid) == at_once == {(fid, S): (sc.BY_MATCHES, 22, 22, KICKOFF)}


def test_a_second_leg_between_the_same_two_is_no_witness(world: World) -> None:  # noqa: F811
    """The provider crosses both legs alike, so one would say that the other is right; and one that came right does not settle its neighbour either."""
    pair = Pair(world)
    first, second = pair.play(pair.home, pair.away, MATCH, turned={S, L}), pair.play(pair.away, pair.home, MATCH + 7, turned={S, L})
    pair.learn(MATCH + 8)
    assert pair.found() == {}, "nothing but the two legs is known of these men"
    pair.others(MATCH + 10)
    pair.learn(MATCH + 11)
    since = KICKOFF + timedelta(days=10)
    assert pair.found() == {(f, b): (r, 22, 22, since) for f in (first, second) for b, r in ((S, sc.BY_MATCHES), (L, sc.BY_STATISTICS))}


def test_a_match_that_has_not_started_says_nothing_of_another(world: World) -> None:  # noqa: F811
    """The sheets of a match come an hour before it, and it may still be postponed."""
    pair = Pair(world)
    fid = pair.play(pair.home, pair.away, MATCH, turned={S})
    pair.learn(MATCH + 1)
    for home, away in ((pair.home, world.team("Third", False)), (world.team("Fourth", False), pair.away)):
        pair.play(home, away, MATCH + 3, status="scheduled", without={S, *E})
    assert sc.verdicts(world.db, S, [fid]) == {}
    world.db.execute("UPDATE core.fixtures SET status_group = 'live' WHERE status_group = 'scheduled' AND kickoff_at = %s", (KICKOFF + timedelta(days=3),))
    assert sc.verdicts(world.db, S, [fid]) == {fid: sides.Verdict(22, 22, True, KICKOFF + timedelta(days=3))}


def test_a_man_who_was_with_the_rival_more_than_a_year_ago_is_no_witness(world: World) -> None:  # noqa: F811
    assert (sc.HORIZON.days, sc.SOON_DAYS, sc.SUSPECT_MEN) == (400, 60, 4)
    pair = Pair(world)
    pair.others(MATCH - 401)
    fid = pair.play(pair.home, pair.away, MATCH, turned={S})
    assert sc.verdicts(world.db, S, [fid]) == {}
    pair.others(MATCH - 400)
    assert sc.verdicts(world.db, S, [fid]) == {fid: sides.Verdict(22, 22, True, KICKOFF)}


# ── what is not a list the other way round ──────────────────────────────────────────────────────────────────────────────────


def test_a_match_right_after_half_a_team_changed_clubs_is_asked_about_and_left_as_it_is(pair: Pair) -> None:
    """Five men of the away side came from the home one the week before: their last match was with the rival, and the other seventeen say it is right."""
    movers = pair.men[pair.home][:5]
    pair.men[pair.home][:5] = [pair.world.player() for _ in range(5)]
    pair.men[pair.away][:5] = movers
    fid = pair.play(pair.home, pair.away, MATCH)
    assert sc.suspects(pair.world.db, S, [fid]) == {fid} == sc.suspects(pair.world.db, L, [fid])
    report = sc.Report()
    assert sc.wanted(pair.world.db, [fid], report) == {} and report.suspects == 1 and report.doubtful == 0


# ── a pass ───────────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_pass_keeps_what_it_finds_and_the_next_one_writes_nothing(pair: Pair) -> None:
    db = pair.world.db
    fid, fine = pair.play(pair.home, pair.away, MATCH, turned={S, L, U}), pair.play(pair.away, pair.home, MATCH + 2)
    assert sc.never_built(db)
    dry = sc.refresh(db, apply=False)
    assert (dry.written, dry.deleted, dry.looked_at, dry.suspects) == (3, 0, None, 1) and dict(dry.turned) == {S: 1, L: 1, U: 1} and sc.never_built(db)
    first = sc.refresh(db, apply=True)
    assert (first.written, first.deleted) == (3, 0) and first.changed and not sc.never_built(db)
    assert sc.stored(db, [fid]) == {(fid, S): Correction(fid, S, sc.BY_MATCHES, 22, 22, KICKOFF), (fid, L): Correction(fid, L, sc.BY_STATISTICS, 22, 22, KICKOFF),
                                    (fid, U): Correction(fid, U, sc.BY_LISTS, 8, 8, KICKOFF)}
    assert sc.stored(db, [fine]) == {} and sc.stored(db) == sc.stored(db, [fid])
    assert sc.counts(db) == {"lineups.statistics": 1, "statistics.matches": 1, "substitutions.lists": 1}
    built = db.execute("SELECT DISTINCT built_at, version FROM core.side_corrections").fetchall()
    again = sc.refresh(db, apply=True)
    assert not again.changed and again.as_dict() | {"seconds": 0} == {"looked_at": None, "suspects": 1, "turned": {L: 1, S: 1, U: 1}, "doubtful": 0,
                                                                     "against_the_score": [], "written": 0, "deleted": 0, "seconds": 0}
    assert db.execute("SELECT DISTINCT built_at, version FROM core.side_corrections").fetchall() == built and built[0][1] == "sides-v2"
    ph.build(db, apply=True, sweep=True, now=KICKOFF + timedelta(days=3))
    assert not sc.refresh(db, apply=True).changed, "nor does the history that is built with them"
    db.execute("UPDATE core.side_corrections SET version = 'sides-v1'")
    assert sc.never_built(db) and sc.refresh(db, apply=True).written == 3 and not sc.never_built(db), "another version: every row again"


def test_a_list_the_provider_sends_again_the_right_way_round_loses_its_row(pair: Pair) -> None:
    db = pair.world.db
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L})
    other = pair.play(pair.away, pair.home, MATCH + 2, turned={L})
    sc.refresh(db, apply=True)
    assert set(sc.stored(db)) == {(fid, S), (fid, L), (other, L)}
    db.execute("UPDATE core.fixture_player_stats SET team_side = CASE team_side WHEN 'home' THEN 'away' ELSE 'home' END WHERE fixture_id = %s", (fid,))
    report = sc.refresh(db, fixtures=[fid], apply=True)
    assert (report.written, report.deleted, report.looked_at) == (0, 1, 1), "the sheets are still the other way round, by the same men"
    assert set(sc.stored(db)) == {(fid, L), (other, L)}, "and nothing is said of a match the pass was not given"


def test_a_corrected_match_is_asked_even_when_nothing_points_at_it_any_more(pair: Pair) -> None:
    """What points at a match is the history of its men, which is rebuilt; the rule reads the matches themselves."""
    db = pair.world.db
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L, *E})
    sc.refresh(db, apply=True)
    db.execute("DELETE FROM core.player_spells")
    assert sc.suspects(db, S, [fid]) == set() == sc.suspects(db, L, [fid])
    assert not sc.refresh(db, fixtures=[fid], apply=True).changed and set(sc.stored(db)) == {(fid, b) for b in (S, L, *E)}


def test_the_matches_a_pass_looks_at(pair: Pair) -> None:
    db, now = pair.world.db, KICKOFF + timedelta(hours=5)
    long_ago = pair.play(pair.home, pair.away, MATCH - 91)
    old, today = pair.play(pair.home, pair.away, MATCH - 12, turned={S}), pair.play(pair.away, pair.home, MATCH)
    waiting = pair.play(pair.home, pair.away, MATCH + 1, status="scheduled", without={S, *E})
    window = {"since": now - timedelta(days=3), "until": now + timedelta(days=1)}
    recent = sc.recent_matches(db, **window)
    assert today in recent and not {old, long_ago, waiting} & set(recent)

    def aged(*, but: str | None = None) -> None:
        """Everything was stored long ago and looked at after, but that table of the old match, which came again since."""
        for table in ("fixture_player_stats", "fixture_events", "fixture_lineups"):
            db.execute(f"UPDATE core.{table} SET fetched_at = %s", (now - timedelta(days=30),))
        db.execute("UPDATE core.side_corrections SET built_at = %s", (now - timedelta(days=20),))
        if but is not None:
            db.execute(f"UPDATE core.{but} SET fetched_at = %s WHERE fixture_id = %s", (now - timedelta(days=10), old))

    sc.refresh(db, apply=True)
    aged()
    assert old not in sc.recent_matches(db, **window), "a corrected match that is still as it was read"
    swept = sc.sweep_matches(db, now=now)
    assert {old, today} <= set(swept) and not {long_ago, waiting} & set(swept) and swept == sorted(set(swept)), "ninety days"
    for table in ("fixture_player_stats", "fixture_events", "fixture_lineups"):
        aged(but=table)
        assert old in sc.recent_matches(db, **window), f"the provider has sent {table} again"
        aged()
        db.execute(f"UPDATE core.{table} SET fetched_at = %s WHERE fixture_id = %s", (now - timedelta(days=2), long_ago))
        assert long_ago in sc.sweep_matches(db, now=now), f"{table} of an old match stored lately"
    his = pair.men[pair.home][0]
    assert {old, today, waiting, long_ago} <= set(sc.matches_of(db, [his])) and len(sc.matches_of(db, [his])) == 6
    assert sc.matches_of(db, []) == [] == sc.matches_of(db, [0])


def test_the_first_pass_looks_at_every_match_and_the_ones_after_at_the_recent_ones(pair: Pair) -> None:
    db = pair.world.db
    old = pair.play(pair.home, pair.away, 12, turned={S})
    db.execute("DELETE FROM core.side_corrections")
    first = ph.build(db, apply=True, now=KICKOFF)
    assert first.sides.looked_at is None and set(sc.stored(db)) == {(old, S)}, "no correction was kept: every match is looked at"
    new = pair.play(pair.away, pair.home, MATCH, turned={L})
    second = ph.build(db, apply=True, now=KICKOFF + timedelta(hours=4))
    assert second.sides.looked_at is not None and set(sc.stored(db)) == {(old, S), (new, L)}
    third = ph.build(db, apply=True, sweep=True, now=KICKOFF + timedelta(hours=9))
    assert third.sides.looked_at is not None and third.sides.looked_at > second.sides.looked_at and not third.sides.changed
    man = pair.men[pair.home][0]
    assert [(r[1], r[6]) for r in pair.world.spells(man)] == [(pair.world.provider(pair.home), 4)], "one club, whatever side each list put him on"


def test_the_first_step_alone_by_hand(pair: Pair) -> None:
    db = pair.world.db
    one, other = pair.play(pair.home, pair.away, MATCH, turned={S}), pair.play(pair.away, pair.home, MATCH + 1, turned={L})
    assert ph.correct_sides(db, fixtures=[one]).written == 1 and set(sc.stored(db)) == {(one, S)}
    assert ph.correct_sides(db).written == 1 and set(sc.stored(db)) == {(one, S), (other, L)}


def test_the_answer_does_not_depend_on_the_order_the_rows_were_written_in(world: World) -> None:  # noqa: F811
    rng = random.Random(136)
    pair = Pair(world)
    pair.others(5, 10)
    pair.learn()
    for men in pair.men.values():
        rng.shuffle(men)
    fid = pair.play(pair.home, pair.away, MATCH, turned={S, L, U})
    assert {k: v[1:] for k, v in pair.found(fid).items()} == {(fid, S): (22, 22, KICKOFF), (fid, L): (22, 22, KICKOFF), (fid, U): (8, 8, KICKOFF)}


# ── the table and the views ─────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("column", "value", "says"), [("source", "espn", "side_corrections_source_check"), ("block", "scores", "side_corrections_block_check"),
                                                       ("reason", "someone", "side_corrections_reason_check"), ("apart", 0, "side_corrections_men_check"),
                                                       ("apart", 23, "side_corrections_men_check"), ("version", " ", "side_corrections_version_check")])
def test_the_table_takes_only_what_the_rule_writes(pair: Pair, column: str, value: Any, says: str) -> None:
    row = {"fixture_id": pair.play(pair.home, pair.away, MATCH), "source": "api-football", "block": S, "reason": "matches", "men": 22, "apart": 20,
           "known_from": KICKOFF, "version": "sides-v2"}
    with must_be_rejected_saying(pair.world.db, says) as cur:
        cur.execute("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version) VALUES (%(fixture_id)s, %(source)s, "
                    "%(block)s, %(reason)s, %(men)s, %(apart)s, %(known_from)s, %(version)s)", {**row, column: value})


@pytest.mark.parametrize("table", ["fixture_player_stats", "fixture_lineup_players", "fixture_events", "fixture_lineups"])
def test_a_view_has_the_columns_of_its_table_and_the_same_types(db: psycopg.Connection[Any], table: str) -> None:
    sql = "SELECT column_name, data_type, numeric_precision, numeric_scale FROM information_schema.columns WHERE table_schema = 'core' AND table_name = %s"
    of_table, of_view = ({r[0]: tuple(r[1:]) for r in db.execute(sql, (name,)).fetchall()} for name in (table, f"{table}_sided"))
    left_out = {"fixture_events": {"provider_team_id"}}.get(table, set())   # it says the side again, as it came
    assert of_view == {k: v for k, v in of_table.items() if k not in left_out} and left_out <= of_table.keys() and len(of_table) > 5, \
        "a column added to the table has to be added to the view"


def test_the_views_give_the_lists_with_the_side_right_and_the_rest_as_it_came(pair: Pair) -> None:
    db = pair.world.db
    fid, fine = pair.play(pair.home, pair.away, MATCH, turned={S, L, U}), pair.play(pair.away, pair.home, MATCH + 2)
    pair.event(fid, 30, None, pair.men[pair.home][5], "Var", "Goal cancelled")

    def sides_of(relation: str) -> dict[tuple[int, int, int], str | None]:
        n = "seq" if "events" in relation else "0"
        return {(int(f), int(p), int(k)): s for f, p, k, s in db.execute(
            f"SELECT fixture_id, provider_player_id, {n}, team_side FROM core.{relation} WHERE fixture_id = ANY(%s)", ([fid, fine],)).fetchall()}

    truth = {(fid, p): side for side, team in (("home", pair.home), ("away", pair.away)) for p in (*pair.men[team], pair.bench[team])}
    truth |= {(fine, p): side for side, team in (("home", pair.away), ("away", pair.home)) for p in (*pair.men[team], pair.bench[team])}
    before = {t: sides_of(f"{t}_sided") for t in ("fixture_player_stats", "fixture_lineup_players", "fixture_events")}
    assert before == {t: sides_of(t) for t in before}, "with nothing kept a view says what its table says"
    sc.refresh(db, apply=True)
    for table, rows in before.items():
        now = sides_of(f"{table}_sided")
        assert now == {k: truth[k[:2]] if s is not None else None for k, s in rows.items()}, table
        assert sides_of(table) == rows, "the provider's rows stay as they came"


@pytest.mark.parametrize(("kept", "home", "away"), [
    ((), ("4-3-3", "Ana"), ("5-3-2", "Berta")), ((L,), ("5-3-2", "Ana"), ("4-3-3", "Berta")),
    ((L, K), ("5-3-2", "Berta"), ("4-3-3", "Ana")), ((K,), ("4-3-3", "Berta"), ("5-3-2", "Ana"))])
def test_the_formation_goes_with_its_eleven_and_the_coach_when_his_own_row_says_so(pair: Pair, kept: tuple[str, ...], home: tuple[str, str],
                                                                                  away: tuple[str, str]) -> None:
    db = pair.world.db
    fid = pair.play(pair.home, pair.away, MATCH)
    db.execute("UPDATE core.fixture_lineups SET formation = CASE team_side WHEN 'home' THEN '4-3-3' ELSE '5-3-2' END, "
               "coach_name = CASE team_side WHEN 'home' THEN 'Ana' ELSE 'Berta' END, provider_coach_id = CASE team_side WHEN 'home' THEN 11 ELSE 22 END, "
               "coach_id = CASE team_side WHEN 'home' THEN %s ELSE %s END::bigint WHERE fixture_id = %s", (pair.coach[pair.home], pair.coach[pair.away], fid))
    for block in kept:
        db.execute("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version) "
                   "VALUES (%s, 'api-football', %s, 'matches', 2, 2, now(), 'sides-v2')", (fid, block))
    ids = {"Ana": (11, pair.coach[pair.home]), "Berta": (22, pair.coach[pair.away])}
    rows = db.execute("SELECT team_side, formation, coach_name, provider_coach_id, coach_id FROM core.fixture_lineups_sided WHERE fixture_id = %s", (fid,)).fetchall()
    assert sorted(rows, reverse=True) == [("home", *home, *ids[home[1]]), ("away", *away, *ids[away[1]])]


def test_a_match_that_is_deleted_takes_its_corrections_with_it(pair: Pair) -> None:
    fid = pair.play(pair.home, pair.away, MATCH, turned={S})
    sc.refresh(pair.world.db, fixtures=[fid], apply=True)
    assert sc.stored(pair.world.db, [fid])
    pair.world.db.execute("DELETE FROM core.fixtures WHERE id = %s", (fid,))
    assert sc.stored(pair.world.db, [fid]) == {}
