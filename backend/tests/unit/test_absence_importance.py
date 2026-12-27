"""IA-275 (second audit, C-13): the absences that weigh most, by one rule on the server. Pure."""

from __future__ import annotations

from datetime import UTC, datetime

from fbi.api.contracts.center import Absence, MatchPlayerSeason
from fbi.api.services import absence_importance as imp
from fbi.api.services.center import _with_importance

AT = datetime(2026, 12, 4, tzinfo=UTC)


def season(lineups: int, goals: int, matches: int = 12) -> MatchPlayerSeason:
    return MatchPlayerSeason(appearances=lineups, lineups=lineups, minutes=lineups * 90, goals=goals, assists=0, yellow_cards=0,
                             red_cards=0, team_matches=matches, observed_at=AT)


def test_keeper_scorer_and_starter_in_that_order_and_nothing_without_the_season() -> None:
    got = imp.marks([("Missing Fixture", "Goalkeeper", season(12, 0)), ("Missing Fixture", "Attacker", season(10, 7)),
                     ("Questionable", "Midfielder", season(3, 1)), ("Missing Fixture", "Defender", None)])
    assert got == [["keeper", "starter"], ["scorer", "starter"], [], []]
    assert imp.marks([("x", "Goalkeeper", season(2, 0))]) == [[]], "a reserve goalkeeper is not the first choice"
    assert imp.marks([("x", "Attacker", season(1, 0))]) == [[]], "no goals: no scorer"
    # IA-589 (UX): «Su goleador» with one goal - a scorer has three at least
    assert imp.SCORER_LEAST == 3 and imp.VERSION == "absence-importance-v2"
    assert [imp.marks([("x", "Attacker", season(2, n))])[0] for n in (1, 2, 3)] == [[], [], ["scorer"]]


def test_the_match_centre_marks_each_side_on_its_own() -> None:
    def a(side: str, name: str, pos: str, s: MatchPlayerSeason | None) -> Absence:
        return Absence(side=side, player=name, player_id=1, type="Missing Fixture", reason=None, position=pos, season=s)  # type: ignore[arg-type]

    rows = [a("home", "Kane", "Attacker", season(11, 14)), a("away", "Uno", "Attacker", season(2, 3)), a("home", "Musiala", "Midfielder", season(9, 6))]
    out = _with_importance(rows, [x.season for x in rows])
    assert [x.importance for x in out] == [["scorer", "starter"], ["scorer"], ["starter"]]
    # the marks are the ones of the seasons given, whatever season the row shows: which one weighs, ``center._weighed`` says (UX-408)
    assert [x.importance for x in _with_importance(rows, [None, season(2, 3), season(9, 6)])] == [[], ["scorer"], ["scorer", "starter"]]
