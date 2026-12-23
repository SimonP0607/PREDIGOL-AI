"""IA-529: a past match is told as it ended. «Su último resultado fue un empate 1-1 como visitante ante el Antequera en la Copa del Rey» was the match in which
Villarreal went out on penalties; «empató 2-2 como visitante con el Sestao River», the one Espanyol lost 4-3 in extra time."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import as_ended, views
from fbi.api.services import match_intelligence, reading, story
from fbi.api.services.story import Result, result_facts
from fbi.intel import dossier, h2h
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_extra_time_told_ia527 import A, B, met
from .test_user_narrative import F, inp

AT = datetime(2026, 12, 20, 18, tzinfo=UTC)
ANTEQUERA = Result("home", "Villarreal", "Antequera", "away", 1, 1, "Copa del Rey", shootout=(2, 4))
ELCHE = Result("home", "Villarreal", "Elche", "home", 2, 0, "La Liga")
SESTAO = Result("home", "Villarreal", "Sestao River", "away", 3, 4, "Copa del Rey", extra_time=True)
GIRONA = Result("home", "Villarreal", "Girona", "home", 2, 2, "Copa del Rey", extra_time=True, shootout=(5, 4))
MALAGA = Result("away", "Real Betis", "Málaga", "home", 0, 0, "Copa del Rey", shootout=(3, 1))


# ── the facts ────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_a_result_says_how_it_was_settled_and_only_when_ninety_minutes_did_not() -> None:
    out, usual, late, both, _ = (dict(f.params) for f in result_facts([ANTEQUERA, ELCHE, SESTAO, GIRONA, MALAGA]))
    assert (out["outcome"], out["shootout"], out["shootout_for"], out["shootout_against"]) == ("D", "lost", 2, 4) and "after_extra_time" not in out
    assert set(usual) == {"side", "team", "opponent", "venue", "goals_for", "goals_against", "outcome", "competition", "order"}, "no key more: the same story"
    assert (late["outcome"], late["after_extra_time"]) == ("L", True) and "shootout" not in late
    assert (both["outcome"], both["shootout"], both["after_extra_time"]) == ("D", "won", True)


def test_a_meeting_says_who_won_its_shoot_out() -> None:
    def told(*meetings: h2h.Meeting) -> list[dict[str, Any]]:
        block = h2h.weigh(meetings, h2h.Situation(A, B, AT)).as_packet()
        return [dict(f.params) for f in story.meeting_facts({"h2h": block, "fixture": {"home": {"name": "Villarreal"}, "away": {"name": "Betis"}}})]
    (ours,) = told(met(100, final=(1, 1), pens=(4, 2)))
    assert (ours["winner"], ours["shootout"], ours["shootout_home"], ours["shootout_away"]) == ("draw", "home", 4, 2)
    (theirs,) = told(met(100, home=B, final=(1, 1), pens=(4, 2)))
    assert (theirs["shootout"], theirs["shootout_home"], theirs["shootout_away"], theirs["home_was"]) == ("away", 2, 4, "away")
    (none,) = told(met(100, final=(1, 1)))
    assert "shootout" not in none


# ── the figures: the form, the record at a ground, the runs ──────────────────────────────────────────────────────────

def row(days: int, home: int, reg: tuple[int, int], final: tuple[int, int] | None = None) -> dict[str, Any]:
    end = reg if final is None else final
    return {"kickoff_at": AT - timedelta(days=days), "home_team_id": home, "away_team_id": B if home == A else A, "reg_goals_home": reg[0], "reg_goals_away": reg[1],
            "goals_home": end[0], "goals_away": end[1]}


PAST = [row(3, A, (1, 1), (2, 1)), row(9, B, (0, 0)), row(15, A, (2, 0)), row(20, B, (3, 1)), row(27, A, (0, 1)), row(33, B, (1, 1), (1, 2)), row(40, A, (1, 1))]
"""Team A's last matches, newest first: won 2-1 in extra time at home; 0-0 away; 2-0; lost 3-1 away; lost 0-1; won 2-1 away in extra time; 1-1."""


def counted(letters: str) -> dict[str, Any]:
    return {"teams": {"home": {"n": len(letters), "results": letters, "home": {"n": 4, "wins": 1, "draws": 2, "losses": 1},
                               "streaks": {"unbeaten": 3, "winless": 2}}}}


def test_the_figures_count_a_match_won_in_extra_time_as_won() -> None:
    told = as_ended.block({"home": A, "away": B}, {"home": as_ended.played(PAST)}, form_n=6, dossier=counted("DDWLLDD"))
    assert told is not None and told["version"] == as_ended.VERSION and "away" not in told
    assert told["home"]["form"]["sequence"] == "WLLWDW" and told["home"]["form"]["n"] == 6, "oldest first, as the packet's own form"
    assert told["home"]["venue"] == {"n": 4, "wins": 2, "draws": 1, "losses": 1}
    assert told["home"]["streaks"] == {"unbeaten": 3, "winless": 0}
    away = as_ended.block({"home": B, "away": A}, {"away": as_ended.played(PAST)}, form_n=6, dossier={"teams": {"away": {"results": "DDWLLDD"}}})
    assert away is not None and away["away"]["venue"] == {"n": 3, "wins": 1, "draws": 1, "losses": 1}, "the visitor's record is its matches away"


def test_nothing_is_said_when_extra_time_changed_nothing_or_the_matches_are_others() -> None:
    plain = as_ended.played([row(3, A, (1, 1)), row(9, B, (0, 2))])
    assert as_ended.block({"home": A, "away": B}, {"home": plain, "away": ()}, form_n=6, dossier=counted("DW")) is None, "a shoot-out is a draw here"
    # the dossier counts other matches (one has no score after 90 minutes): its record and its runs stay, the form is the packet's own list
    other = as_ended.block({"home": A, "away": B}, {"home": as_ended.played(PAST)}, form_n=6, dossier=counted("DDWLLDW"))
    assert other is not None and set(other["home"]) == {"form"}
    # a second leg won 2-1 after 90 minutes and 3-1 in the end: the goals change, the record does not
    leg = as_ended.block({"home": A, "away": B}, {"home": as_ended.played([row(3, A, (2, 1), (3, 1))])}, form_n=6, dossier=counted("W"))
    assert leg is not None and set(leg["home"]) == {"form"} and leg["home"]["form"]["gf_pg"] == 3.0
    # older than the form: only the record and the runs
    late = as_ended.block({"home": A, "away": B}, {"home": as_ended.played(PAST[3:] + PAST[:1])}, form_n=2, dossier=counted("LLDDD"))
    assert late is not None and set(late["home"]) == {"venue", "streaks"}


CONTENT: dict[str, Any] = {
    "fixture": {"home": {"id": A, "name": "Villarreal"}, "away": {"id": B, "name": "Real Betis"}},
    "form": {"home": {"n": 6, "sequence": "DLLWDD", "ppg": 0.83, "gf_pg": 1.0, "ga_pg": 1.0}, "away": {"n": 6, "sequence": "WWWDLL", "ppg": 1.67, "gf_pg": 1.0, "ga_pg": 1.0}},
    "dossier": {"teams": {"home": {"n": 7, "home": {"n": 4, "wins": 1, "draws": 2, "losses": 1}, "streaks": {"unbeaten": 0, "winless": 4}},
                          "away": {"n": 7, "away": {"n": 3, "wins": 1, "draws": 1, "losses": 1}, "streaks": {"unbeaten": 5, "winless": 0}}}}}
ENDED = {"version": as_ended.VERSION, "home": {"form": {"n": 6, "sequence": "WLLWDW", "ppg": 1.67, "gf_pg": 1.33, "ga_pg": 1.17},
                                               "venue": {"n": 4, "wins": 2, "draws": 1, "losses": 1}, "streaks": {"unbeaten": 5, "winless": 0}}}


def test_the_reader_is_told_them_everywhere_and_a_packet_without_them_reads_as_before() -> None:
    def facts(content: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
        r = reading.Reading()
        reading.data(r, content)
        return {(f.code, str(f.params.get("side"))): dict(f.params) for f in r.sections["data"]}
    before, after = facts(CONTENT), facts({**CONTENT, "as_ended": ENDED})
    assert before["form", "home"]["sequence"] == "DLLWDD" and ("streak_winless", "home") in before
    assert after["form", "home"]["sequence"] == "WLLWDW" and after["form", "home"]["ppg"] == 1.67
    assert (after["venue_record", "home"]["wins"], after["venue_record", "home"]["draws"]) == (2, 1)
    assert ("streak_winless", "home") not in after and after["streak_unbeaten", "home"]["n"] == 5
    assert {k: v for k, v in before.items() if k[1] == "away"} == {k: v for k, v in after.items() if k[1] == "away"}
    # the match centre's form is the same one
    fx = {"home_team_id": A, "home_name": "Villarreal", "away_team_id": B, "away_name": "Real Betis"}
    form = {f.side: f.sequence for f in match_intelligence.form({**CONTENT, "as_ended": ENDED}, fx, AT)}
    assert form == {"home": "WLLWDW", "away": "WWWDLL"}


def test_only_code_reads_the_block() -> None:
    assert "as_ended" in views.CODE_BLOCKS and "as_ended" in reading.PACKET_BLOCKS and "as_ended" in reading.LEG_SQL
    assert "as_ended" not in views.model_view({**CONTENT, "as_ended": ENDED})
    from fbi.ai import packet

    assert packet.PAST_N == dossier.N, "the record and the runs are of the dossier's matches"


# ── the words ────────────────────────────────────────────────────────────────────────────────────────────────────────

FACTS = tuple(result_facts([ANTEQUERA, ELCHE, SESTAO, GIRONA, MALAGA]))
OF = inp(news=(), home="Villarreal", away="Real Betis", facts=FACTS)


def why(text: str, lang: str, *refs: str, section: str = "home", of: Any = OF) -> str:
    return un.check_sentence(un.SentenceOut(text=text, refs=list(refs)), lang=lang, section=section, inp=of) or ""


R1, R2, R3, R4, AWAY = "P:results.home.1", "P:results.home.2", "P:results.home.3", "P:results.home.4", "P:results.away.1"


@pytest.mark.parametrize(("text", "lang", "refs"), [
    ("Su último resultado fue un empate 1-1 como visitante ante el Antequera en la Copa del Rey, y cayó en los penaltis (2-4).", "es", (R1,)),
    ("Quedó eliminado de la Copa del Rey en los penaltis tras empatar 1-1 en el campo del Antequera.", "es", (R1,)),
    ("El Antequera lo eliminó en los penaltis tras un empate 1-1.", "es", (R1,)),
    ("Antes empató 1-1 con el Antequera y cayó en los penaltis, ganó 2-0 al Elche en casa y perdió 3-4 con el Sestao River tras la prórroga.", "es", (R1, R2, R3)),
    ("Cayó 4-3 en la prórroga ante el Sestao River en la Copa del Rey.", "es", (R3,)),
    ("Perdió 3-4 como visitante ante el Sestao River en la Copa del Rey.", "es", (R3,)),
    ("Empató 2-2 en casa con el Girona en la Copa del Rey tras la prórroga, y ganó en los penaltis (5-4).", "es", (R4,)),
    ("Eliminó al Girona en los penaltis (5-4) tras empatar 2-2 en casa.", "es", (R4,)),
    ("Its latest match was a 1-1 draw away to Antequera in the Copa del Rey, lost on penalties (2-4).", "en", (R1,)),
    ("Villarreal went out of the Copa del Rey on penalties (2-4) after a 1-1 draw at Antequera, and before that beat Elche 2-0 at home.", "en", (R1, R2)),
    ("It knocked out Girona on penalties (5-4) after a 2-2 draw at home.", "en", (R4,)),
    ("Marcó de penalti en la victoria 2-0 ante el Elche en casa.", "es", (R2,))])
def test_the_true_ways_to_tell_it_pass(text: str, lang: str, refs: tuple[str, ...]) -> None:
    assert why(text, lang, *refs) == ""


@pytest.mark.parametrize(("text", "lang", "refs", "says"), [
    ("Su último resultado fue un empate 1-1 como visitante ante el Antequera en la Copa del Rey.", "es", (R1,), "without saying so"),
    ("Its latest match was a 1-1 draw away to Antequera in the Copa del Rey.", "en", (R1,), "without saying so"),
    ("Antes empató 1-1 con el Antequera y ganó 2-0 al Elche en casa.", "es", (R1, R2), "without saying so"),
    ("Empató 1-1 con el Antequera y ganó en los penaltis (4-2).", "es", (R1,), "wrong winner"),
    ("It beat Antequera on penalties after a 1-1 draw.", "en", (R1,), "wrong winner"),
    ("El Girona lo eliminó en los penaltis tras un 2-2.", "es", (R4,), "wrong winner"),
    ("Ganó 2-0 al Elche en los penaltis.", "es", (R2,), "no match it cites is known to have had"),
    ("Perdió 2-4 ante el Antequera en la Copa del Rey.", "es", (R1,), "a score that none of the matches"),
    ("Empató 3-3 con el Sestao River tras la prórroga.", "es", (R3,), "a score that none of the matches")])
def test_the_false_ones_do_not(text: str, lang: str, refs: tuple[str, ...], says: str) -> None:
    assert says in why(text, lang, *refs)


def test_a_meeting_is_told_with_its_shoot_out() -> None:
    m = F("P:h2h.meeting.1", "h2h", "h2h_meeting", home="Villarreal", away="Real Betis", goals_home=1, goals_away=1, winner="draw", home_was="home",
          months_ago=5, competition="Copa del Rey", after_extra_time=None, shootout="home", shootout_home=4, shootout_away=2)
    of = inp(news=(), home="Villarreal", away="Real Betis", facts=(m,))
    assert why("Su último enfrentamiento, hace 5 meses, terminó 1-1 y lo ganó Villarreal en los penaltis (4-2).", "es", m.ref, section="h2h", of=of) == ""
    assert "wrong winner" in why("Su último enfrentamiento, hace 5 meses, terminó 1-1 y lo ganó Betis en los penaltis (4-2).", "es", m.ref, section="h2h", of=of)
    assert "without saying so" in why("Su último enfrentamiento, hace 5 meses, terminó 1-1.", "es", m.ref, section="h2h", of=of)
    assert un.settled_said(m.params, "Villarreal", "Real Betis") == ("y lo ganó Villarreal en los penaltis (4-2)", "and Villarreal won it on penalties (4-2)")


def test_the_model_is_given_the_words() -> None:
    given = [un.spelled_out(f, "Villarreal", "Real Betis") for f in FACTS]
    assert (given[0]["decided_es"], given[0]["decided_en"]) == ("y cayó en los penaltis (2-4)", "and lost on penalties (2-4)")
    assert "decided_es" not in given[1] and given[2]["decided_es"] == "tras la prórroga"
    assert un.settled_said(FACTS[0].params) == ("y cayó en los penaltis (2-4)", "and lost on penalties (2-4)")
    assert un.settled_said(FACTS[1].params) is None
    assert un.settled_said(FACTS[2].params) == ("tras la prórroga", "after extra time")
    assert un.settled_said(FACTS[3].params) == ("tras la prórroga, y ganó en los penaltis (5-4)", "after extra time, and won on penalties (5-4)")
    assert "after 90 minutes" not in un.SYSTEM and "[decided_es]" in un.SYSTEM


def test_the_basic_chronicle_tells_it_too() -> None:
    def latest(r: Result) -> tuple[str, str]:
        told = basic._latest(result_facts([r]))
        assert told is not None
        of = inp(news=(), home="Villarreal", away="Real Betis", facts=tuple(result_facts([r])))
        for text, lang in ((told[0], "es"), (told[1], "en")):
            assert why(text, lang, *told[2], of=of) == "", text
        return told[0], told[1]
    assert latest(ANTEQUERA) == ("Su último partido, 1-1 como visitante ante Antequera, lo perdió en los penaltis (2-4).",
                                 "Its latest match, 1-1 away against Antequera, was lost on penalties (2-4).")
    assert latest(SESTAO) == ("Su último partido fue una derrota 3-4 como visitante ante Sestao River, tras la prórroga.",
                              "Its latest match was a 3-4 defeat away against Sestao River, after extra time.")
    assert latest(GIRONA)[0] == "Su último partido, 2-2 en casa ante Girona tras la prórroga, lo ganó en los penaltis (5-4)."
    assert latest(ELCHE)[0] == "Su último partido fue una victoria 2-0 en casa ante Elche."
