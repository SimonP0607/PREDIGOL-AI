"""IA-637: the sentences the CODE writes of a match, read over matches made at random. On 28-dic-2026 the method that had found ten faults in the picks (IA-635) was run
over the chronicle written by the code: 1,500 matches gave three of its own. «Botafogo-SP es 15.º y Inter es 1.º», «crea ocasiones para 1 goles por partido»; and
its control took away the last match of a side that had gone to penalties, or to extra time, when today's was the second leg of a tie. Here go a hundred of them with a
fixed seed, and each fault with its case."""

from __future__ import annotations

import random
import re
from typing import Any

import pytest

from fbi.api.services import reading as reading_service
from fbi.api.services.story import Result, story_facts
from fbi.core import spoken
from fbi.narrative import basic
from fbi.narrative import counts as cw
from fbi.narrative import job as un

from .idea_matches import league_match, met
from .test_basic_narrative import story, text
from .test_pick_ideas_at_random_ia635 import BADLY, LEANS, TEAMS, _leaning, _side
from .test_table_told_ia351 import table
from .test_user_narrative import FACTS, LIV, MU, F, inp

COMPETITIONS = (("Premier League", "England"), ("Primera A", "Colombia"), ("Serie A", "Italy"), ("Copa Libertadores", "World"), ("FA Cup", "England"))
BADLY_TOLD = re.compile(BADLY.pattern + r"|\b1 (?:victorias|empates|derrotas|wins|draws|defeats)\b|\b0 de (?:los|sus)\b|\b10 de (?:los|sus) (?:últimos )?10\b")


@pytest.fixture(autouse=True)
def as_a_reader_has_it(monkeypatch: pytest.MonkeyPatch) -> None:
    for switch in (reading_service.VOICE_SWITCH, reading_service.OUTLOOK_SWITCH, reading_service.MARKETS_SWITCH):
        monkeypatch.setenv(switch, "on")


def last_match(r: random.Random, side: str, team: str) -> Result:
    scored, conceded = r.choice([0, 0, 1, 1, 2, 3, 5]), r.choice([0, 0, 1, 1, 2, 3])
    kicks = (r.choice([5, 4]), r.choice([3, 2])) if scored == conceded and r.random() < 0.3 else None
    return Result(side, team, r.choice([t for t in TEAMS if t != team]), r.choice(["home", "away"]), scored, conceded, r.choice(COMPETITIONS)[0],
                  extra_time=kicks is not None or r.random() < 0.1, shootout=kicks if kicks is None or r.random() < 0.5 else kicks[::-1])


def chronicle_at_random(r: random.Random, n: int) -> un.Verdict:
    """The chronicle the code writes of a match made at random: its table, its last matches, its absences, its markets, its tie and what may be expected."""
    c, (home, away), (competition, country) = league_match(), r.sample(TEAMS, 2), r.choice(COMPETITIONS)
    _side(r, c, "home", 700)
    _side(r, c, "away", 750)
    c["h2h"] = met(*((r.randint(0, 5), r.randint(0, 5)) for _ in range(r.randint(0, 9))))
    context: dict[str, Any] = r.choice([{}, {}, {"knockout": True}, {"second_leg": {"first_leg_score_home_side": r.randint(0, 4), "first_leg_score_away_side": r.randint(0, 4)}}])
    c["dossier"]["context"] = context
    c["fixture"] |= {"competition": competition, "round": r.choice(["Regular Season - 16", "Quarter-finals", "Final"]), "home": {"name": home}, "away": {"name": away}}
    _leaning(r, c, r.choice(LEANS))
    results = [last_match(r, side, team) for side, team in (("home", home), ("away", away)) for _ in range(r.choice([1, 3, 6]))]
    likely = (un.Likely("1X2", r.choice(["home", "draw", "away"]), r.uniform(0.34, 0.85)), un.Likely("OU", r.choice(["over", "under"]), r.uniform(0.5, 0.85), 2.5),
              un.Likely("BTTS", r.choice(["yes", "no"]), r.uniform(0.5, 0.8)))
    expected = (cw.Expected("corners", r.random() < 0.5, 9.5, r.uniform(0.5, 0.8)), cw.Expected("goals_1h", r.random() < 0.5, 0.5, r.uniform(0.5, 0.8)))
    return basic.told(story(facts=story_facts(c, results, []).facts, home=home, away=away, competition=competition, country=country, fixture_id=n,
                            caps={"summary": 2, "home": 5, "away": 5, "h2h": 2}, forecast=likely, counts=expected, tie={"kind": "second_leg"} if "second_leg" in context else {}))


def test_the_chronicle_of_any_match_reads_well_and_loses_no_sentence_to_its_own_control() -> None:
    r, bad, lost = random.Random(637), [], []
    for n in range(100):
        verdict = chronicle_at_random(r, n)
        assert verdict.ok and verdict.content is not None, verdict.problems
        lost += [p.why for p in verdict.dropped]
        bad += [s["text"] for lang in ("es", "en") for section in verdict.content[lang] for s in section["sentences"] if BADLY_TOLD.search(s["text"])]
    assert (bad, lost) == ([], [])


# ── each fault with its case ─────────────────────────────────────────────────────────────────────

def test_an_i_after_y_is_told_with_e() -> None:
    """A position of each side is one sentence (IA-632), and half of the leagues have an Inter, an Independiente or an Ipswich."""
    def ranked(away: str) -> str:
        told = un.table_told(inp(home=MU, away=away, facts=(*table("home", MU, rank=15), *table("away", away, rank=1))))
        return str(told["es"][0]["text"])

    assert ranked("Inter") == f"En la tabla, {MU} es 15.º e Inter es 1.º."
    assert [ranked(x).split("º ")[1].split(" ")[0] for x in ("Ipswich", "Independiente", "Hibernian", "Íbamos FC", "Ionikos", "Hierro", "Liverpool")] == [*"eeee", *"yyy"]
    rest = un._calendar_rest({"team": MU, "rival": "Independiente", "days": 3, "rival_days": 6})
    assert rest is not None and rest[0] == f"{MU} llega con 3 días de descanso e Independiente, con 6." and rest[1].endswith("and Independiente on 6.")
    assert spoken.both(MU, "Inter") == f"{MU} e Inter" and spoken.both("Inter", MU) == f"Inter y {MU}"
    assert [spoken.o(x) for x in ("Once Caldas", "Osasuna", "Hoffenheim", "Ñublense", "Inter")] == [*"uuu", *"oo"]
    # and in a sentence a model wrote
    assert un.tidy("Botafogo y Inter llegan igualados, y Iago Aspas o Oyarzabal puede decidir.", "es") == "Botafogo e Inter llegan igualados, y Iago Aspas u Oyarzabal puede decidir."
    assert un.tidy("Both Botafogo y Inter", "en") == "Both Botafogo y Inter"


def test_one_goal_a_match_is_one_goal() -> None:
    def chances(made: float, allowed: float = 2.1) -> tuple[str, str]:
        told = un.chances_told(F("P:dossier.teams.home", "home", "xg", side="home", team=MU, xg_for=made, xg_against=allowed, n=10))
        assert told is not None
        return told

    es, en = chances(1.0)
    assert es == f"{MU} concede más de lo que genera: crea ocasiones para 1 gol por partido y permite a sus rivales ocasiones para 2,1, en 10 partidos recientes."
    assert "chances worth 1 goal a match and" in en
    assert ["1,73 goles por partido" in chances(1.73)[0], "0,9 goles por partido" in chances(0.9)[0], "1,01 goles" in chances(1.01)[0]] == [True, True, True]


def test_ten_of_ten_and_none_of_ten_are_told_as_such() -> None:
    assert [cw.in_last(n, 10, 0) for n in (0, 1, 9, 10)] == ["ninguno de los últimos 10", "1 de los últimos 10", "9 de los últimos 10", "los últimos 10"]
    assert [cw.in_last(n, 10, 0, last=False) for n in (0, 9, 10)] == ["ninguno de los 10", "9 de los 10", "los 10"]
    assert [cw.in_last(n, 10, 1) for n in (0, 9, 10)] == ["none of the last 10", "9 of the last 10", "all of the last 10"]

    def goals(home: int, away: int) -> str:
        fact = F("P:market_form.goals", "markets", "market_form", market="goals", home=home, away=away, home_n=10, away_n=10, home_team=MU, away_team=LIV, usual=50, level=50, way=None)
        told = un._market_sentences(fact, friendly=False, before=None, spanned=False, behind=False, went=False, on=None, seed=0)
        assert told is not None
        return told[0][0]

    assert goals(10, 4).endswith(f"hubo más de 2,5 goles en los últimos 10 partidos de {MU} y en 4 de los últimos 10 de {LIV} (en su competición, 50 de cada 100 en el último año).")
    assert f"en 5 de los últimos 10 partidos de {MU} y en ninguno de los últimos 10 de {LIV} (" in goals(5, 0)


def test_what_is_behind_both_scoring_is_told_with_a_verb_where_a_count_is_at_an_end() -> None:
    def behind(*figures: int) -> tuple[str, str]:
        params = dict(zip(("home_scored", "home_conceded", "away_scored", "away_conceded"), figures, strict=True))
        told = un._market_behind(F("P:market_form.btts", "markets", "market_form", market="btts", home_n=10, away_n=10, home_team=MU, away_team=LIV, **params), seed=0)
        assert told is not None
        return told

    assert behind(9, 8, 7, 8)[0] == f"En ese tramo, {MU} marcó en 9 de sus 10 partidos y encajó en 8; {LIV}, en 7 y en 8."
    assert behind(10, 8, 7, 0) == (
        f"En ese tramo, {MU} marcó en sus 10 partidos y encajó en 8; {LIV} marcó en 7 de sus 10 partidos y no encajó en ninguno.",
        f"Over that stretch {MU} scored in all of their 10 matches and conceded in 8; {LIV} scored in 7 of their 10 matches and conceded in none.")
    assert behind(0, 10, 7, 8)[0] == f"En ese tramo, {MU} no marcó en ninguno de sus 10 partidos y encajó en todos; {LIV} marcó en 7 de sus 10 partidos y encajó en 8."


LEG = F("P:dossier.context.second_leg", "summary", "first_leg", home_goals=2, away_goals=1)


def test_a_side_s_last_match_on_penalties_is_told_in_a_second_leg_too() -> None:
    """The control read «penaltis» and «prórroga» as what a result of today is worth in the tie, also of the match the side comes from."""
    def told(*facts: Any, **last: Any) -> list[str]:
        mine = tuple(f if f.ref != "P:results.home.1" else F(f.ref, f.section, f.code, **{**f.params, **last}) for f in FACTS)
        verdict = basic.told(story(facts=(*mine, *facts), caps={"summary": 2, "home": 5, "away": 5, "h2h": 2}, fixture_id=8))
        assert verdict.ok and verdict.content is not None and verdict.dropped == []
        return text(verdict.content, "es", "home")

    kicks: dict[str, Any] = {"goals_for": 1, "goals_against": 1, "outcome": "D", "shootout": "lost", "shootout_for": 2, "shootout_against": 3, "after_extra_time": True}
    assert told(LEG, **kicks)[0] == f"{MU} perdió en los penaltis (2-3) su último partido, un 1-1 en casa ante Fulham tras la prórroga."
    assert told(LEG, after_extra_time=True)[0] == f"{MU} viene de vencer 2-1 a Fulham en casa, tras la prórroga."


@pytest.mark.parametrize(("sentence", "stands"), [
    (f"{MU} ganó en los penaltis (5-4) su último partido, un 1-1 en casa ante Fulham tras la prórroga.", True),
    (f"{MU} ganó en los penaltis (5-4) su último partido y, si empata, hoy habrá penaltis.", False),
    (f"Un empate lleva a {MU} a los penaltis.", False)])
def test_what_today_is_worth_is_still_the_code_s_to_tell(sentence: str, stands: bool) -> None:
    cited = [F("P:results.home.1", "home", "result", side="home", team=MU, opponent="Fulham", venue="home", goals_for=1, goals_against=1, outcome="D", shootout="won",
               shootout_for=5, shootout_against=4, after_extra_time=True)]
    problem = un._tie_problem(un.fold(sentence), "es", cited, inp(facts=(*FACTS, LEG)))
    assert (problem is None) is stands, problem
    assert un._tie_problem(un.fold(sentence), "es", [], inp(facts=(*FACTS, LEG))) is not None, "without the match that did go to them it is of today"
