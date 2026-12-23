"""IA-527: an extra time is told only of a match known to have gone to one, and with the score it ended with. The readers' chronicles told «1-1 tras la
prórroga» of cup ties that went straight to penalties, and of ties won 2-1 in the extra time."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services import story
from fbi.core import match_state
from fbi.intel import h2h
from fbi.narrative import job as un

from .test_user_narrative import F, inp

AT = datetime(2026, 12, 20, 18, tzinfo=UTC)
A, B = 1, 2


def met(days: int, *, home: int = A, final: tuple[int, int], reg: tuple[int, int] | None = None, extra_time: bool = False,
        pens: tuple[int, int] | None = None) -> h2h.Meeting:
    reg = final if reg is None else reg
    return h2h.Meeting(fixture_id=days, kickoff_at=AT - timedelta(days=days), home_team_id=home, away_team_id=B if home == A else A, home="H", away="V",
                       competition_id=9, competition="DFB Pokal", competition_kind="domestic_cup", friendly=False, neutral=False,
                       goals_home=final[0], goals_away=final[1], reg_goals_home=reg[0], reg_goals_away=reg[1], extra_time=extra_time,
                       pen_home=None if pens is None else pens[0], pen_away=None if pens is None else pens[1])


def told(*meetings: h2h.Meeting) -> list[dict[str, Any]]:
    block = h2h.weigh(meetings, h2h.Situation(A, B, AT)).as_packet()
    content = {"h2h": block, "fixture": {"home": {"name": "Stuttgart"}, "away": {"name": "SC Freiburg"}}}
    return [dict(f.params) for f in story.meeting_facts(content)]


def test_a_meeting_decided_in_extra_time_is_told_as_it_ended() -> None:
    """Stuttgart - Freiburg, the semi-final of the DFB Pokal: 1-1 after 90 minutes and 2-1 in the end. «Terminó 1-1 en el campo del Stuttgart tras la
    prórroga», said the readers' chronicle of 20-dic-2026."""
    (home,) = told(met(240, final=(2, 1), reg=(1, 1), extra_time=True))
    assert (home["goals_home"], home["goals_away"], home["winner"], home["after_extra_time"]) == (2, 1, "home", True)
    (away,) = told(met(240, home=B, final=(2, 1), reg=(1, 1), extra_time=True))
    assert (away["goals_home"], away["goals_away"], away["winner"], away["home_was"]) == (1, 2, "away", "away")
    # level after it too: the score is one, and the shoot-out decided
    (level,) = told(met(240, final=(2, 2), reg=(1, 1), extra_time=True, pens=(4, 2)))
    assert (level["goals_home"], level["goals_away"], level["winner"], level["after_extra_time"]) == (2, 2, "draw", True)


def test_a_shoot_out_alone_says_nothing_of_an_extra_time() -> None:
    (straight,) = told(met(30, final=(1, 1), pens=(4, 3)))
    assert (straight["goals_home"], straight["goals_away"], straight["winner"], straight["after_extra_time"]) == (1, 1, "draw", None)
    (usual,) = told(met(30, final=(3, 1)))
    assert usual["after_extra_time"] is None and set(straight) - set(usual) == {"shootout", "shootout_home", "shootout_away"}, "IA-529: and who won it"


def test_the_packet_carries_the_final_score_only_where_it_is_another() -> None:
    rows = h2h.weigh([met(10, final=(2, 1), reg=(1, 1), extra_time=True), met(20, final=(0, 0), extra_time=True, pens=(3, 1)), met(30, final=(1, 0))],
                     h2h.Situation(A, B, AT)).as_packet()["meetings"]
    assert [(r["goals_home_side"], r["goals_away_side"], r.get("final_home_side"), r.get("final_away_side")) for r in rows] == [
        (1, 1, 2, 1), (0, 0, None, None), (1, 0, None, None)]


def test_the_page_goes_on_showing_the_shoot_out() -> None:
    rows = h2h.weigh([met(10, final=(1, 1), pens=(4, 3)), met(20, final=(2, 1), reg=(1, 1), extra_time=True), met(30, final=(1, 0))],
                     h2h.Situation(A, B, AT)).as_api()
    assert [(r["after_extra_time"], r["penalties_home"]) for r in rows] == [(True, 4), (True, None), (False, None)]


CUP = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Newcastle", away="Everton", goals_home=1, goals_away=1, winner="draw", home_was="home",
        months_ago=1, competition="League Cup", after_extra_time=None)
PLAYED = F("P:h2h.meeting.2", "h2h", "h2h_meeting", home="Newcastle", away="Everton", goals_home=2, goals_away=1, winner="home", home_was="home",
           months_ago=8, competition="FA Cup", after_extra_time=True)


@pytest.mark.parametrize(("text", "lang", "refs", "ok"), [
    ("El último duelo, hace 1 mes en la League Cup, terminó 1-1 tras la prórroga.", "es", (CUP.ref,), False),
    ("The latest meeting, 1 month ago in the League Cup, ended 1-1 after extra time.", "en", (CUP.ref,), False),
    ("El último duelo, hace 1 mes en la League Cup, terminó 1-1.", "es", (CUP.ref,), True),
    ("Hace 8 meses, en la FA Cup, Newcastle ganó 2-1 en su campo tras la prórroga.", "es", (PLAYED.ref,), True),
    ("Newcastle won 2-1 at home in the FA Cup 8 months ago, after extra time.", "en", (PLAYED.ref,), True)])
def test_a_sentence_tells_only_an_extra_time_its_match_went_to(text: str, lang: str, refs: tuple[str, ...], ok: bool) -> None:
    of = inp(news=(), home="Newcastle", away="Everton", facts=(CUP, PLAYED))
    why = un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section="h2h", inp=of) or ""
    assert ("tells an extra time" in why) is not ok and (not ok or why == ""), why


def test_what_would_follow_a_level_score_today_is_not_judged_here() -> None:
    today = F("P:phase.tie.level", "summary", "tie_level", rule="extra_time")
    assert un._extra_time_problem(un.fold("Si termina empatado, habrá prórroga."), "es", [today]) is None
    assert un._extra_time_problem(un.fold("Ganó 2-1 en casa."), "es", [CUP]) is None


def test_the_rule_asks_for_what_shows_it() -> None:
    sql = match_state.extra_time_sql("g", "x")
    assert "g.status_short = 'AET'" in sql and "x.et_goals_home" in sql and "e.fixture_id = g.id" in sql and "%" not in sql
    assert not hasattr(match_state, "AFTER_EXTRA_TIME"), "ended on penalties was read as gone to extra time"
