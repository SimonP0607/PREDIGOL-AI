"""What each regulation says comes after a table (IA-699), as the calculation plays it out: every league that splits is read from its rulebook; every phase of
knock-outs written for the calculation says what its rulebook says, round by round; and who goes up is who finished above, or won the play-off."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np
import pytest
from pydantic import ValidationError

from fbi.competitions import after_the_table as at
from fbi.competitions import rules as rl
from fbi.competitions import season_finals as sf
from fbi.competitions import season_strengths as ss
from fbi.competitions.reserves import RESERVES_GO_UP
from tests.unit.test_season_finals_ia699 import SIMS, Fixed, share, strengths, table

FINALS = [(spec, league) for spec in at.loaded().finals for league in spec.leagues]
LEVEL = {("extra_time", "penalties"): "extra_time", ("better_league_position",): "better", ("extra_time", "better_league_position"): "extra_time_better",
         ("penalties",): "penalties"}


def of(league: int, season: int, ref: str) -> at.After:
    answer = rl.rules_for(league, season)
    assert isinstance(answer, rl.Coded)
    return at.every(answer.rules)[ref]


@pytest.mark.parametrize(("spec", "league"), FINALS, ids=[f"{league}-{spec.tournaments[0]}" for spec, league in FINALS])
def test_the_knock_outs_written_for_the_calculation_say_what_the_regulation_says(spec: at.FinalSpec, league: int) -> None:
    for season in spec.seasons:
        answer = rl.rules_for(league, season)
        assert isinstance(answer, rl.Coded), "a league with its regulation"
        for name in spec.tournaments:
            tournament = next(t for t in answer.rules.tournaments if t.key == name)
            phase = next(p for p in tournament.phases if p.key == spec.phase)
            later = [p for p in tournament.phases[tournament.phases.index(phase) + 1:] if p.knockout is not None and p.key != "playout"]
            assert phase.teams is not None and phase.format == "league"
            # who plays it: the places the table sends on, and no other
            sent = {p for z in phase.zones if z.kind in ("next_phase", "playoff_place") for p in z.positions(phase.teams)}
            enter = {p for r in spec.rounds for p in r.enter}
            own = {p for g in at.every(answer.rules)[f"{name}.{phase.key}"].groups for p in range(g.first, g.last + 1)}
            assert enter == sent - own or (not sent and league == 43), "the National League gives its play-off places in prose"
            # the rounds: a phase of the regulation can hold two of them (the liguilla, the play-off of the J2)
            rounds, n = list(spec.rounds), 0
            per = {262: [2, 1], 263: [2, 1], 99: [2], 145: [2]}.get(league) or ([1, 1, 1] if len(later) == 3 else [1] * len(later))
            if league == 162 and len(later) == 2:
                per = [1, 2]  # its second version has no final: the winner of the semi-finals was already known
            assert sum(per) == len(rounds)
            for many, p in zip(per, later, strict=True):
                assert p.knockout is not None
                for r in rounds[n:n + many]:
                    last = n + many == len(rounds) and r is rounds[-1]
                    assert r.legs == p.knockout.legs, f"{p.key}: matches of a tie"
                    decides = tuple(x for x in p.knockout.level if x not in ("points_over_legs", "aggregate"))
                    assert r.level == LEVEL[decides] if decides else spec.assumed is not None, f"{p.key}: what decides a level tie"
                    assert r.neutral == (p.knockout.home == "neutral") or (spec.assumed is not None and last and p.knockout.home is None), f"{p.key}: the ground"
                    if p.knockout.pairing == "bracket" and len(r.enter):
                        assert r.pairs == "bracket", f"{p.key}: who meets whom"
                n += many
    assert spec.decides == ("promotion" if any(z.kind == "promotion" for z in phase.zones) else "title")


def test_every_league_that_splits_is_read_from_its_regulation() -> None:
    found = {(f.rules.league_id, ref): a for f in rl.library().files if f.rules.state == "coded" and max(f.rules.seasons) >= 2026
             for ref, a in at.every(f.rules).items() if a.groups}
    assert len(found) >= 18
    for (league, ref), a in found.items():
        places = [p for g in a.groups for p in range(g.first, g.last + 1)]
        assert len(places) == len(set(places)) and len(a.groups) == len(a.group_phases), league
        assert any(p.kind == "champion" and (p.first, p.last) == (1, 1) for p in a.places) or a.decides == "title", f"{league} {ref}: who is the champion"
        assert all(1 <= p.first <= p.last <= max(places) for p in a.places)
    scotland = found[(179, "season.first_stage")]
    assert scotland.groups == (sf.Group(1, 6, 1, "all"), sf.Group(7, 12, 1, "all")) and set(scotland.group_phases) == {"season.split"}
    assert [(p.kind, p.first, p.last) for p in scotland.places] == [("champion", 1, 1), ("relegation_playoff", 11, 11), ("relegation", 12, 12)]
    assert found[(283, "season.regular")].groups == (sf.Group(1, 6, 2, "half_up", goals=False), sf.Group(7, 16, 1, "half_up", goals=False)), "Romania: half the points, no goals"
    assert found[(310, "season.regular")].groups[1].legs == 3, "Albania: nine matches among four"
    czech = found[(345, "season.zakladni_cast")]
    assert [(g.first, g.last) for g in czech.groups] == [(1, 6), (11, 16)], "the seventh to the tenth play something else"
    bulgaria = found[(172, "season.regular")]
    assert [(p.kind, p.first, p.last) for p in bulgaria.places if p.kind.startswith("releg")] == [("relegation_playoff", 12, 13), ("relegation", 14, 14)], "of its group: 4, 5 and 6"


def test_a_table_can_be_followed_by_knock_outs_and_by_a_group() -> None:
    """Ecuador 2027: the first twelve play for the title and the last four not to go down."""
    a = of(242, 2027, "serie_a.fase_regular")
    assert (a.decides, a.enter, [(g.first, g.last) for g in a.groups]) == ("title", range(1, 13), [(13, 16)])
    assert [(p.kind, p.first, p.last) for p in a.places] == [("relegation", 15, 16)]
    assert "serie_a.cuadrangular" not in a.knockout_phases and len(a.knockout_phases) == 4


def test_a_table_that_decides_everything_has_nothing_after_it() -> None:
    answer = rl.rules_for(140, 2026)
    assert isinstance(answer, rl.Coded) and at.every(answer.rules) == {}
    for league in (62, 79, 80, 253):  # a play-off with a club of another division, a bracket by conferences: not told
        other = rl.rules_for(league, 2026)
        assert isinstance(other, rl.Coded) and at.every(other.rules) == {}


BASE: dict[str, Any] = {"leagues": [1], "seasons": [2026], "tournaments": ["season"], "phase": "league", "decides": "title", "says": "art. 1"}


@pytest.mark.parametrize("rounds", [
    [{"places": [1, 3], "level": "better"}],                                                                    # three clubs
    [{"places": [1, 4], "level": "better"}],                                                                    # two winners
    [{"places": [3, 6], "level": "better"}, {"places": [3, 4], "level": "better"}, {"level": "better"}],        # a place twice
    [{"places": [5, 6], "level": "better"}, {"places": [1, 1], "level": "better"}],                             # the third and the fourth, nowhere
    [{"places": [1, 2]}],                                                                                       # nothing decides it
    [{"places": [1, 4], "level": "better"}, {"leader": True, "level": "better"}],                               # two waiting for the leader
    [{"places": [1, 2], "level": "better"}, {"places": [3, 10], "groups": 2}]])                                 # groups after a tie
def test_rounds_that_do_not_fit_are_refused(rounds: list[dict[str, Any]]) -> None:
    with pytest.raises(ValidationError):
        at.FinalSpec.model_validate({**BASE, "rounds": rounds})


def test_colombias_format_can_be_written() -> None:
    spec = at.FinalSpec.model_validate({**BASE, "rounds": [{"places": [1, 8], "groups": 2}, {"level": "penalties"}]})
    assert spec.played == (sf.Groups(8, 2), sf.Ties((), 2, "seeds", "penalties")) and at.After(rounds=spec.played).enter == range(1, 9)


def test_who_goes_up_is_who_finished_above_or_won_the_play_off() -> None:
    a = of(141, 2026, "season.league")
    assert (a.decides, a.enter, a.target) == ("promotion", range(3, 7), "Primera División")
    seasons = ss.Seasons(strengths(0.02), sims=SIMS, seed=6)
    up = at.winner(a, table(), seasons, first_week=1)
    assert up.shape == (12, SIMS) and (up.sum(axis=0) == 3).all() and up[:2].all() and not up[6:].any()
    assert all(0 < np.mean(up[i]) < 1 for i in range(2, 6))
    second = at.winner(a, table(), seasons, first_week=1, barred={102, 103})
    assert not second[1].any() and not second[2].any() and second[[0, 3]].all() and not second[8:].any() and (second.sum(axis=0) == 3).all(), "the places go down two"


def test_a_lead_of_more_than_fourteen_points_goes_up_without_a_play_off() -> None:
    """Serie B, C.U. 25/A."""
    a = of(136, 2026, "season.league")
    points = np.array([80, 78, 75, 61, 60, 59, 58, 57, 40, 39, 38, 37])
    seasons = Fixed(strengths(0.0), sims=40, seed=1)
    assert a.gap == 14 and at.winner(a, table(points, 40), ss.Seasons(strengths(0.0), sims=40, seed=1), first_week=1)[2].mean() < 1, "fourteen is not more than fourteen"
    points[3] = 60
    assert at.winner(a, table(points, 40), ss.Seasons(strengths(0.0), sims=40, seed=1), first_week=1)[2].all()
    assert at.winner(replace(a, gap=None), table(points, 40), seasons, first_week=1)[2].all(), "and the better of them wins it anyway when it always wins"


def test_costa_ricas_leader_waits_for_the_winner() -> None:
    a = of(162, 2026, "clausura.regular")
    won = share(np.argmax(at.winner(a, table(), ss.Seasons(strengths(0.0), sims=SIMS, seed=7), first_week=1), axis=0))
    assert sum(won[:4]) == 1 and won[0] > 0.5 > won[1], "the leader needs one of two: to win the semi-finals, or the last match"


def test_the_clubs_that_cannot_go_up_are_read_season_by_season() -> None:
    """A league season where a second team may go up is read again every year (``fbi.competitions.reserves``)."""
    assert all(season == 2026 for _, season in RESERVES_GO_UP)
