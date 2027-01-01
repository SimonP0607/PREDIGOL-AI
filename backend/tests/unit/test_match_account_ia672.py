"""IA-672, the account of a match: what was expected beside what happened, with the figures of the seal and nothing worked out again; the rule of the unexpected, fixed; the owner's
eight questions answered with a fact or with «no se sabe»; and the hypotheses apart. No sentence says why a match ended as it did."""

from __future__ import annotations

import itertools
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.services import idea_picks
from fbi.api.services.aftermath import account, happened, ideas, lines, played, say, seal, surprise
from fbi.chronicle import account_job
from fbi.knowledge import events as ev
from fbi.market.rules import RULES_BY_KEY

from .account_matches import (
    AWAY,
    HOME,
    KICKOFF,
    NAMES,
    NEXT,
    OUTCOME,
    READ,
    STATS,
    TEAMS,
    absence,
    content,
    event,
    finished,
    the_account,
    what,
)

DAY = timedelta(days=1)


# ── what happened ─────────────────────────────────────────────────────────────

def test_what_happened_is_told_with_its_minute_its_man_and_the_score_after_it() -> None:
    h = what()
    assert h["result"] == {"home": 2, "away": 1, "winner": "home", "half_time": {"home": 1, "away": 0}, "decided_by": "regulation"}
    assert [(e["kind"], e["minute"], e["side"], (e["player"] or {})["name"], (e["other"] or {}).get("name"), e["score"]) for e in h["events"]] == [
        ("goal", 9, "home", "Teo Rial", "Bruno Oca", [1, 0]), ("sub", 20, "away", "Elías Norte", "Beto Lira", [1, 0]), ("penalty_missed", 34, "away", "Iván Ferro", None, [1, 0]),
        ("red", 58, "away", "Dani Cruz", None, [1, 0]), ("sub", 61, "home", "Nico Faro", "Teo Rial", [1, 0]), ("goal", 77, "home", "Nico Faro", None, [2, 0]),
        ("own_goal", 90, "away", "Lino Vara", None, [2, 1])], "who came on goes first, and an own goal counts for the side it counts for"
    assert happened.value(h["stats"], "xg", "away") == 2.1 and happened.value(h["stats"], "passes", "home") is None
    assert h["story"]["minutes"]["away"] == 0 and h["story"]["first_goal"]["minute"] == 9
    assert [m["name"] for m in h["men"]["away"]] == ["Iván Ferro", "Dani Cruz", "Elías Norte"], "the ones who began go first, and a man without minutes did nothing"
    assert h["men"]["home"][1] == {"id": 9, "name": "Teo Rial", "started": True, "minutes": 61, "goals": 1, "shots": 2, "on_target": 2, "rating": 7.8}


def test_what_the_provider_does_not_say_is_never_a_nought() -> None:
    h = what(events=None, stats={})
    assert h["events"] is None and h["stats"] == [] and h["story"] is None
    assert what(half=None)["result"]["half_time"] is None


@pytest.mark.parametrize(("name", "written"), [
    ("hamza bouhadi", "Hamza Bouhadi"), ("A. N&apos;Diaye", "A. N'Diaye"), ("Van der Berg", "Van der Berg"), ("Brandon·Singh Khela", "Brandon Singh Khela"),
    ("Marcel·lí Rius", "Marcel·lí Rius"), ("", None), (None, None)])
def test_a_man_s_name_as_it_is_written(name: str | None, written: str | None) -> None:
    assert happened.named(name) == written


# ── line by line ──────────────────────────────────────────────────────────────

def test_each_line_of_the_seal_is_settled_with_its_own_rule() -> None:
    assert lines.grades(content(), OUTCOME) == {
        "result_1x2.FT.match": {"Home": "W", "Draw": "L", "Away": "L"}, "goals_over_under.FT.match": {"Over": "WWw", "Under": "LLl"}, "goals_btts.FT.match": {"Yes": "W", "No": "L"},
        "corners_over_under.FT.match": {"Over": "W", "Under": "L"}, "cards_over_under.FT.match": {"Over": "W", "Under": "L"}}, "a letter a line, in the order of the seal"
    unknown = lines.grades(content(), {**OUTCOME, "corners_ft_home": None})
    assert unknown["corners_over_under.FT.match"] == {"Over": "-", "Under": "-"}


@pytest.mark.parametrize(("line", "selection", "goals", "said"), [
    ("2.5", "Over", (2, 1), "W"), ("2.5", "Under", (2, 1), "L"), ("3", "Over", (2, 1), "P"), ("2.75", "Over", (2, 1), "w"), ("2.75", "Under", (2, 1), "l"), ("3.25", "Under", (2, 1), "w"),
    ("2.5", "Over", (None, None), "-")])
def test_a_quarter_line_wins_by_half_and_one_nobody_counted_is_never_lost(line: str, selection: str, goals: tuple[Any, Any], said: str) -> None:
    outcome = {"goals_ft_home": goals[0], "goals_ft_away": goals[1]}
    assert lines.letter(RULES_BY_KEY["goals_ft@v1"], "over_under", "match", selection, Decimal(line), outcome) == said
    assert lines.letter(None, "over_under", "match", selection, Decimal(line), outcome) == "-"


def test_a_market_counts_the_likelier_side_of_each_of_its_lines() -> None:
    """1X2: Puerto Azul, 61, no. Goals: more than 1.5 (79) yes, more than 2.5 (58) yes, 2.75 at 50 each (the first of the two) by half: yes. Both score, 52, yes. Corners, 63, yes. Cards, 62, no."""
    kept = the_account()["lines"]
    by_unit = {m["unit"]: (m["told"], m["happened"], m["expected"]) for m in kept["markets"]}
    assert by_unit == {"1X2": (1, 0, 0.61), "OU": (3, 3, 1.87), "BTTS": (1, 1, 0.52), "CORNERS_OU": (1, 1, 0.63), "CARDS_OU": (1, 0, 0.62)}
    assert (kept["told"], kept["happened"], kept["expected"]) == (7, 5, 4.25)
    without = the_account(outcome={**OUTCOME, "cards_lines_ft_home": None, "cards_lines_ft_away": None})["lines"]
    assert "CARDS_OU" not in {m["unit"] for m in without["markets"]}, "a count nobody made is not told of, and it is not a failure"


def test_what_the_page_tells_by_its_name_beside_what_there_was() -> None:
    told = {e["market"]: e for e in the_account()["expected"]}
    assert {k: (e["happened"], e["found"], e["in_chronicle"]) for k, e in told.items()} == {
        "1X2": (False, "home", True), "OU": (True, 3, True), "BTTS": (True, "yes", False), "corners": (True, 11, True), "cards": (False, 5, False), "goals_1h": (True, 1, False)}
    assert told["1X2"]["houses"] == {"p": 5500, "books": 9} and told["goals_1h"]["houses"] is None, "no price of it was kept"
    assert [e["p"] for e in told.values()] == [6100, 5800, 5200, 6300, 6200, 7300], "each figure is the one of the seal"


# ── who played ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("man", "fate"), [(9, "titular"), (14, "entro"), (12, "suplente"), (13, "no_convocado")])
def test_a_man_s_match_is_one_word(man: int, fate: str) -> None:
    assert HOME.fate(man) == fate
    assert played.Squad().fate(man) == "no_se_sabe" and played.Squad(HOME.eleven).fate(13) == "no_se_sabe", "without the list nobody is told to have missed a match"


@pytest.mark.parametrize(("level", "fate", "held"), [
    ("out", "no_convocado", True), ("out", "suplente", True), ("out", "entro", False), ("out", "titular", False), ("back", "titular", True), ("back", "no_convocado", False),
    ("doubt", "titular", None), ("out", "no_se_sabe", None)])
def test_what_was_said_of_a_man_held_or_not(level: str, fate: str, held: bool | None) -> None:
    assert played.held(level, fate) is held


def test_the_eleven_expected_against_the_official_one() -> None:
    p = the_account()["played"]
    home, away = p["home"], p["away"]
    assert (home["eleven"]["right"], [m["id"] for m in home["eleven"]["missed"]], [m["id"] for m in home["eleven"]["instead"]]) == (10, [13], [11])
    assert (away["eleven"]["right"], [(m["name"], m["fate"]) for m in away["eleven"]["missed"]]) == (9, [("Ugo Mar", "no_convocado"), ("Mario Soto", "suplente")])
    assert [m["name"] for m in away["unannounced"]] == ["Ugo Mar"] and [m["name"] for m in home["unannounced"]] == ["Omar Luz"]
    assert [(c["minute"], c["on"]["name"], c["off"]["name"], c["score"]) for c in home["changes"]] == [(61, "Nico Faro", "Teo Rial", [1, 0])]
    assert p["goals_by_substitutes"] == [{"side": "home", "player": {"id": 14, "name": "Nico Faro"}, "minute": 77, "came_on": 61}], "an own goal is nobody's who came on"
    assert {a["name"]: (a["level"], a["fate"], a["held"]) for a in p["absences"]} == {
        "Lucas Prado": ("out", "no_convocado", True), "Gael Roca": ("out", "no_convocado", True), "Mario Soto": ("doubt", "suplente", None)}


# ── one man under two numbers (IA-676): what was seen in the matches of 29 to 31 December 2026 ───────────────────────────────────────────

LISTED = {1: "A. Amer", 2: "M. El Aash", 3: "M. Abdelaati", 4: "Pieter Jacobsz", 5: "Z. Tarek", 6: "B. Lawal", 7: "A. K. Traore", 8: "K. Ramadan"}


@pytest.mark.parametrize(("name", "man"), [
    ("Abdel Rahman Amer", 1), ("Mostafa Mahmoud Al Aash", 2), ("Mohamed Abdel Aati", 3), ("P. Jacobsz", 4), ("Abdoul Karim Traoré", 7), ("Khaled Abo Ziada", None), ("Ahmed Magdy", None)])
def test_a_man_with_minutes_and_in_no_list_is_the_one_of_it_who_goes_by_his_name(name: str, man: int | None) -> None:
    assert played.twins(LISTED, range(1, 8), {90: (name, False)}) == ({} if man is None else {90: man})


def test_the_only_one_who_began_and_the_only_one_of_the_eleven_without_figures_are_one() -> None:
    eleven, own = range(1, 8), {m: (n, True) for m, n in LISTED.items() if m not in (6, 8)}
    assert played.twins(LISTED, eleven, {**own, 90: ("Mohammed Olabosun Lawal", True)}) == {90: 6}
    assert played.twins(LISTED, eleven, {**own, 90: ("Mohammed Olabosun Lawal", False)}) == {}, "who came on is not looked for among the eleven"
    assert played.twins(LISTED, eleven, {**own, 90: ("Ragab Omran", True), 91: ("Zaghloul Mohamed", True)}) == {}, "two, and nobody can tell which"
    assert played.twins(LISTED, eleven, {90: ("Zeyad Tarek", True), 91: ("Ziad Tarek", True)}) == {}, "two for one of the list"
    assert played.twins({}, (), {90: ("Abdel Rahman Amer", True)}) == {} and played.twins(LISTED, eleven, own) == {}


def test_who_was_seen_in_the_eleven_and_began_under_his_other_number_was_right() -> None:
    """«Faltó C. Taylor; en su lugar, C. Taylor»: seventeen sides of 153 said so."""
    squad = replace(HOME, eleven=(HOME.eleven - {9}) | {99}, twins={9: 99})
    names = {**NAMES, 99: NAMES[9]}
    home = the_account(after=played.After({"home": squad, "away": played.Squad()}, names))["played"]["home"]
    assert (home["eleven"]["right"], [m["id"] for m in home["eleven"]["missed"]], [m["id"] for m in home["eleven"]["instead"]]) == (10, [13], [11])
    assert squad.fate(9) == "titular" and squad.fate(99) == "titular"


def test_a_fact_of_the_reading_knows_a_man_by_any_of_his_numbers() -> None:
    """The reading had the goalkeeper out by the number of his figures, and he came on under the one of the list."""
    def held(squad: played.Squad) -> list[bool]:
        read = the_account(after=played.After({"home": squad, "away": AWAY}, NAMES))["reading"]
        return [f["came_true"] for i in read for way in ("for", "against") for f in i[way] if f["code"] in ("absent", "keeper_out")]

    came_on = replace(HOME, bench=HOME.bench | {900}, on=HOME.on | {900})
    assert held(came_on) == [True] * 4 and held(replace(came_on, twins={90: 900})) == [False] * 4
    assert HOME.every(HOME.eleven) == HOME.eleven and replace(HOME, twins={90: 900}).every(HOME.eleven) == HOME.eleven


def test_who_began_by_his_figures_and_is_in_no_list_is_not_told_to_have_missed_it() -> None:
    squad = replace(HOME, eleven=(HOME.eleven - {9}) | {99}, began=frozenset({9}))
    home = the_account(after=played.After({"home": squad, "away": played.Squad()}, NAMES))["played"]["home"]
    assert (home["eleven"]["right"], [m["id"] for m in home["eleven"]["missed"]], home["eleven"]["instead"]) == (10, [13], []), "in whose place nobody can tell"


def test_a_man_said_to_be_out_or_seen_in_doubt_is_not_missing_unannounced() -> None:
    said = content(absences=[absence(40, "away")])
    assert the_account(said)["played"]["away"]["unannounced"] == []
    seen = content()
    seen["line_ups"]["away"]["expected"]["eleven"] = [[m, 6900 if m == 40 else p] for m, p in seen["line_ups"]["away"]["expected"]["eleven"]]
    assert the_account(seen)["played"]["away"]["unannounced"] == [], "it was not sure enough of him"
    assert the_account(after=played.After({"home": HOME}, NAMES))["played"]["away"] == {
        "official": False, "eleven": None, "unannounced": [], "changes": the_account()["played"]["away"]["changes"]}


# ── the reading, the picks and the chronicle ────────────────────────────────────────────────

def test_which_ideas_held_and_which_of_their_facts_were_seen() -> None:
    read = {(i["idea"], i["side"]): i for i in the_account()["reading"]}
    away = read[("superior", "away")]
    assert away["held"] is False and away["gave_a_pick"] is True and read[("abierto", None)]["held"] is True
    chances = next(f for f in away["for"] if f["code"] == "chances_ahead")
    assert chances["came_true"] is True and chances["went"] is False, "it made more chances, and lost"
    assert all(f["es"] and f["en"] for i in read.values() for f in (*i["for"], *i["against"]))


def test_a_match_measures_the_same_facts_for_the_account_and_for_the_picks() -> None:
    assert ideas.MEASURED == idea_picks.MEASURED


def test_how_the_chronicle_had_been_made_and_how_much_of_it_held() -> None:
    made = the_account()["chronicle"]
    assert (made["by"], made["hours_before"], made["sentences"], made["with_news"], made["outlets"]) == ("modelo", 5.5, 31, 3, 2)
    assert (made["written"], made["refused"], made["sentences_refused"], made["with_line_ups"]) == (4, 1, 2, False), "it was written before the line-ups were in"
    assert made["announced"] == [2, 3], "Puerto Azul did not win; there were three goals or more, and nine corners or more"
    assert made["men"] == [2, 2], "a doubt is a doubt"
    assert the_account(content(chronicle=seal.nobody("sin_cronica")))["chronicle"] is None


def test_each_pick_with_how_it_ended() -> None:
    (pick,) = the_account()["picks"]
    assert (pick["id"], pick["result"], pick["profit"], pick["clv"], pick["stands"], pick["p"]) == (901, "loss", -1.0, 0.031, True, 6100)


# ── the unexpected ───────────────────────────────────────────────────────────────

def test_a_match_is_unexpected_when_something_happened_that_the_page_gave_one_time_in_five_or_less() -> None:
    s = the_account()["surprise"]
    assert (s["unexpected"], s["least"], s["favourite"], s["about"]) == (True, {"market": "1X2", "selection": "Home", "p": 0.17}, {"side": "away", "p": 0.61, "houses": 0.55}, "away")


@pytest.mark.parametrize(("home", "unexpected"), [(2000, True), (2049, True), (2050, False)])
def test_the_edge_of_the_rule_is_the_figure_the_page_shows(home: int, unexpected: bool) -> None:
    given = content()
    given["stated"][0]["p"]["Home"] = home
    assert the_account(given)["surprise"]["unexpected"] is unexpected


def test_only_a_calibrated_figure_can_say_that_a_match_was_not_expected() -> None:
    given = content()
    for s in given["stated"]:
        s["calibrated"] = False
    s = the_account(given)["surprise"]
    assert s["unexpected"] is None and s["least"] is None and s["favourite"] is None and s["hypotheses"] == []


def answers(**changes: Any) -> dict[str, tuple[str, dict[str, Any]]]:
    seal_content = changes.pop("content", None)
    return {q["key"]: (q["answer"], q["facts"]) for q in the_account(seal_content, **changes)["surprise"]["questions"]}


def test_the_eight_questions_of_the_owner_in_his_order() -> None:
    a = answers()
    assert tuple(a) == surprise.QUESTIONS == tuple(say.ASKED) and len(a) == 8
    assert {k: v[0] for k, v in a.items()} == {"expulsiones": "si", "bajas": "si", "gol_temprano": "si", "domino": "si", "pocas_ocasiones": "si", "senales": "no", "cifra_inflada": "si",
                                               "variable": "no_se_sabe"}
    assert a["bajas"][1]["unannounced"] == [{"id": 40, "name": "Ugo Mar"}] and a["bajas"][1]["key"] == [], "the absence that was announced does not weigh in the side"
    assert [n["kind"] for n in a["variable"][1]["noted"]] == ["early_change", "penalty_missed", "own_goal"]


def test_a_question_nobody_can_answer_says_so() -> None:
    a = answers(content=content(absences=seal.missing("no_se_pudo_leer"), reading=[]), events=None, stats={}, after=played.After())
    assert {k: v[0] for k, v in a.items() if k != "cifra_inflada"} == dict.fromkeys(set(surprise.QUESTIONS) - {"cifra_inflada"}, "no_se_sabe") | {"senales": a["senales"][0]}
    lost = surprise.Match(content(), OUTCOME, what(), the_account()["played"], None)
    assert surprise.surprise(lost)["questions"][5]["answer"] == "no_se_sabe", "no reading of it was kept"


@pytest.mark.parametrize(("away", "answer"), [({"shots": 18, "shots_on_target": 2, "expected_goals": 2.1}, "a_medias"), ({"shots": 6, "shots_on_target": 2, "expected_goals": 0.4}, "no")])
def test_a_side_that_had_more_of_everything_dominated(away: dict[str, float], answer: str) -> None:
    assert answers(stats={"home": STATS["home"], "away": {**STATS["away"], **away}})["domino"][0] == answer


def test_with_the_ball_alone_nobody_dominates() -> None:
    assert answers(stats={side: {"possession_pct": v} for side, v in (("home", 25.0), ("away", 75.0))})["domino"][0] == "no_se_sabe"


@pytest.mark.parametrize(("goals", "xg", "on_target", "answer", "es"), [
    (1, 2.3, 3, "no", "No: Costa Verde marcó un gol y sus ocasiones daban para 2,30. Tuvo 3 tiros al arco."),
    (2, 0.86, 8, "si", "Sí: Costa Verde marcó 2 goles y sus ocasiones daban para 0,86. Tuvo 8 tiros al arco."),
    (1, 0.6, 1, "si", "Sí: Costa Verde marcó un gol y sus ocasiones daban para 0,60. Tuvo un tiro al arco."),
    (2, 1.74, 7, "no", "No: Costa Verde marcó 2 goles y sus ocasiones daban para 1,74. Tuvo 7 tiros al arco."),
    (1, 0.97, 2, "no", "No: Costa Verde marcó un gol y sus ocasiones daban para 0,97. Tuvo 2 tiros al arco."),
    (1, 0.53, 6, "si", "Sí: Costa Verde marcó un gol y sus ocasiones daban para 0,53. Tuvo 6 tiros al arco."),
    (1, None, 2, "si", "Sí: Costa Verde marcó un gol con 2 tiros al arco."),
    (3, None, 7, "no", "No fueron pocas: Costa Verde tuvo 7 tiros al arco y marcó 3 goles."),
    (0, 0.14, 0, "no", "Costa Verde no marcó. Sus ocasiones daban para 0,14. No tuvo tiros al arco."),
    (0, None, 3, "no", "Costa Verde no marcó. Tuvo 3 tiros al arco.")])
def test_a_rival_makes_the_most_of_few_chances_when_it_scores_more_than_they_were_worth(goals: int, xg: float | None, on_target: int, answer: str, es: str) -> None:
    """IA-676, read in the accounts of 29 to 31 December 2026: «Sí: Tottenham marcó un gol con 3 tiros al arco. Sus ocasiones daban para 2,3.»"""
    given = answers(events=[], score=(goals, 0), half=(0, 0), stats={"home": {**STATS["home"], "shots_on_target": on_target, "expected_goals": xg}, "away": STATS["away"]})["pocas_ocasiones"]
    assert (given[0], say.answered({"key": "pocas_ocasiones", "answer": given[0], "facts": given[1]}, TEAMS)[0]) == (answer, es)


def test_an_own_goal_is_nobody_s_chance() -> None:
    own = answers(events=[event(0, 40, "home", "Goal", "Own Goal", 40)], score=(1, 0), half=(1, 0),
                  stats={"home": {**STATS["home"], "shots_on_target": 1, "expected_goals": 0.2}, "away": STATS["away"]})["pocas_ocasiones"]
    assert own[0] == "no" and (own[1]["goals"], own[1]["own"]) == (0, 1)
    assert say.answered({"key": "pocas_ocasiones", "answer": "no", "facts": own[1]}, TEAMS)[0] == (
        "Costa Verde no marcó. Sus ocasiones daban para 0,20. Tuvo un tiro al arco. Un autogol de Puerto Azul.")


def test_where_nobody_lists_who_is_out_nobody_knows() -> None:
    a = answers(content=content(absences=[]), after=played.After())["bajas"]
    assert a[0] == "no_se_sabe" and say.answered({"key": "bajas", "answer": a[0], "facts": a[1]}, TEAMS)[0] == (
        "No se sabe: de ninguno de los dos se conocía una baja, y la alineación oficial no llegó.")
    known = {"side": "away", "out": 1, "key": [], "unannounced": [], "line_up_known": True, "rival_out": 1}
    assert say.answered({"key": "bajas", "answer": "no", "facts": known}, TEAMS)[0] == "Ninguna de peso. Una baja conocida en Puerto Azul y una en Costa Verde."


def signal(points: str, went: bool, weight: int = 1, family: str = "resultado", es: str = "un dato") -> dict[str, Any]:
    return {"family": family, "points": points, "went": went, "weight": weight, "es": es, "en": "a fact", "code": "x", "side": None}


def test_the_signs_are_the_ones_about_what_happened() -> None:
    """Of a surprise in the result the facts about the goals say nothing."""
    base = surprise.Match(content(), OUTCOME, what(), the_account()["played"], [signal("away", False, 2), signal("home", True), signal("open", True, 9, "goles")])
    answer, facts = (q := surprise.surprise(base)["questions"][5])["answer"], q["facts"]
    assert (answer, facts["there"], facts["elsewhere"]) == ("no", 1, 1)


@pytest.mark.parametrize(("home", "away", "answer", "to"), [(3, 3, "a_medias", None), (3, 4, "a_medias", None), (1, 4, "no", "away"), (5, 0, "no", "home")])
def test_of_a_draw_is_told_which_side_the_signs_pointed_to(home: int, away: int, answer: str, to: str | None) -> None:
    drawn, even = {**OUTCOME, "goals_ft_home": 1, "goals_ft_away": 1}, content()
    even["stated"][0]["p"] = {"Home": 2000, "Draw": 1800, "Away": 6200}
    m = surprise.Match(even, drawn, what(score=(1, 1)), the_account()["played"], [signal("home", False, home), signal("away", False, away)] if home and away else [signal("home", False, home)])
    q = surprise.surprise(m)["questions"][5]
    assert (q["answer"], q["facts"]["to"]) == (answer, to)


# ── the hypotheses ─────────────────────────────────────────────────────────────

def test_the_hypotheses_go_apart_and_each_with_how_often_the_same_is_seen() -> None:
    s = the_account()["surprise"]
    assert [h["key"] for h in s["hypotheses"]] == ["favourite_sent_off", "early_goal_against", "rival_over_its_chances", "favourite_under_its_chances", "scored_with_few_on_target"], \
        "the favourite had more chances, so that is not one of them"
    table = surprise.rates()["favourite"]["50"]["facts"]
    for h in s["hypotheses"]:
        assert h["clear"] is False and h["ended"] == "lost" and [h["won"]["seen"], h["won"]["of"]] == table[h["key"]][0]


def test_nothing_is_supposed_of_a_match_that_went_as_expected() -> None:
    won = {**OUTCOME, "goals_ft_home": 0, "goals_ft_away": 2}
    s = the_account(outcome=won, score=(0, 2), half=(0, 1), events=[event(0, 9, "away", "Goal", "Normal Goal", 7), event(1, 80, "away", "Goal", "Normal Goal", 7)])["surprise"]
    assert s["unexpected"] is False and s["hypotheses"] == [] and s["facts"]["early_goal_against"] is False
    assert len(s["questions"]) == 8, "the questions are asked of every match: one side alone explains nothing"


def test_each_hypothesis_was_measured_among_the_favourites_that_won_drew_and_lost() -> None:
    kept = surprise.rates()
    assert kept["matches"] == 6301 and kept["unexpected"]["at_most_20"] == 518
    for favourite in kept["favourite"].values():
        assert set(surprise.HYPOTHESES) <= favourite["facts"].keys()
        assert all(len(row) == 3 and all(0 <= seen <= of and of >= 30 for seen, of in row) for row in favourite["facts"].values())
    assert set(say.SEEN) == set(surprise.HYPOTHESES)


def test_how_often_a_figure_happens_is_told_with_enough_matches_or_not_at_all() -> None:
    matches, happened_, _said = surprise.rates()["bands"]["1X2"]["0.6"]
    assert surprise.band("1X2", 0.67) == surprise.band("1X2", 0.6) == {"matches": matches, "happened": happened_} and matches == 892
    assert surprise.band("BTTS", 0.71) is None and surprise.band("OU", 0.05) is None and surprise.band("corners", 0.64) is not None and surprise.band("nadie", 0.5) is None


def test_the_week_counts_both_sides() -> None:
    drew = the_account()["surprise"]
    found = surprise.count([drew, {**drew, "unexpected": False}, {**drew, "unexpected": None}])
    assert (found["unexpected"], found["others"]) == (1, 1) and found["answers"]["expulsiones"] == {"unexpected": {"si": 1}, "others": {"si": 1}}
    assert found["noted"]["own_goal"] == {"unexpected": 1, "others": 1} and found["noted"]["penalty_goal"] == {"unexpected": 0, "others": 0}


# ── the words ────────────────────────────────────────────────────────────────

def every_sentence() -> list[str]:
    """Every sentence of the account of this match and of its variants: with each thing seen, not seen and not known."""
    out: list[str] = []
    bare: dict[str, Any] = {"events": None, "stats": {}, "after": played.After()}
    quiet = {"events": [], "stats": {"home": {**STATS["home"], "shots_on_target": 0, "corners": 0}, "away": {**STATS["away"], "corners": 1}}, "score": (0, 0), "half": (0, 0),
             "outcome": {**OUTCOME, "goals_ft_home": 0, "goals_ft_away": 0}}
    for changes in ({}, bare, quiet, {"events": [event(0, 40, "away", "Goal", "Penalty", 7), event(1, 44, "home", "Var", "Goal cancelled", 9)], "score": (0, 1), "half": (0, 1)}):
        s = the_account(**changes)["surprise"]
        for q in s["questions"]:
            out += [*say.ASKED[q["key"]], *say.answered(q, TEAMS)]
        for h in s["hypotheses"]:
            out += say.supposed(h, TEAMS, s["about"])
    for key, ended, clear in itertools.product(surprise.HYPOTHESES, ("drew", "lost"), (True, False)):
        row = {end: {"seen": 9, "of": of} for end, of in (("won", 200), ("drew", 20), ("lost", 200))}
        out += say.supposed({"key": key, "clear": clear, "ended": ended, **row}, TEAMS, "away")
    out += [*say.UNPROVEN, *say.NOBODY_KNOWS]
    return out


def test_no_sentence_says_why() -> None:
    told = every_sentence()
    assert len(told) > 100 and all(told)
    assert [(t, say.causal(t)) for t in told if say.causal(t)] == []
    assert not [t for t in told if "None" in t or "{" in t or "  " in t]


@pytest.mark.parametrize("sentence", [
    "Perdió porque recibió un gol temprano.", "Jugó con uno menos y por eso empató.", "Se debió a la expulsión, debido a que quedó con diez.", "Ganó gracias a su arquero.",
    "Tuvo mala suerte.", "Mereció ganar.", "La expulsión explica la derrota.", "La baja provocó la derrota.", "They lost because of the red card.", "It was bad luck.",
    "They deserved to win.", "The early goal led to the defeat.", "Due to the absence they drew."])
def test_a_sentence_that_would_say_why_is_found(sentence: str) -> None:
    assert say.causal(sentence)


def test_the_words_of_the_eight_answers() -> None:
    told = {q["key"]: say.answered(q, TEAMS) for q in the_account()["surprise"]["questions"]}
    assert told["expulsiones"][0] == "Sí: Dani Cruz, de Puerto Azul, en el minuto 58, con 1-0."
    assert told["bajas"][0] == "Sí: Ugo Mar no estuvo en la lista de Puerto Azul, y nadie lo había anunciado."
    assert told["gol_temprano"][0] == "Sí: Costa Verde marcó en el minuto 9. Al descanso iban 1-0."
    assert told["domino"][0] == ("Sí. Tiró 18 veces contra 7, y 5 al arco contra 3. Sus ocasiones daban para 2,10 goles y las del rival, para 0,90. Tuvo la pelota el 62 % del tiempo y sacó 9 córners "
                                 "contra 2. Nunca estuvo por delante.")
    assert told["pocas_ocasiones"][0] == "Sí: Costa Verde marcó 2 goles y sus ocasiones daban para 0,90. Tuvo 3 tiros al arco."
    assert told["senales"][0].startswith("No: ") and told["senales"][0].endswith("Las casas le daban un 18 % a que ganara Costa Verde.")
    assert told["cifra_inflada"][0].startswith("Sí frente a las casas: la página le daba un 61 % a Puerto Azul y las casas, un 55 %.")
    assert told["variable"][0] == ("No se sabe. Queda anotado, de lo que pasó, lo que nadie mira antes de un partido: Beto Lira (Puerto Azul), titular, salió en el minuto 20; Iván Ferro (Puerto Azul) "
                                   "falló un penalti en el minuto 34, con 1-0; Lino Vara (Costa Verde) marcó en su propio arco en el minuto 90+3."), (
        "the added time as in the list of goals (IA-702)")
    assert "Costa Verde marcó al menos un gol más de los que daban sus ocasiones. Se ve en" in say.supposed(the_account()["surprise"]["hypotheses"][2], TEAMS, "away")[0]


DRAW: dict[str, Any] = {"market": "1X2", "selection": "Draw", "p": 0.2}


def signs(answer: str, what: dict[str, Any] = DRAW, **facts: Any) -> str:
    told = {"what": what, "houses": None, "told": 8, "there": 0, "elsewhere": 0, "sides": None, "main": [], **facts}
    return say.answered({"key": "senales", "answer": answer, "facts": told}, TEAMS)[0]


def test_the_signs_are_counted_and_weighed() -> None:
    """The weight decides, and what is counted says so when it does not go with it (IA-676: «Apuntaban a Treasure Beach: 4 datos a su favor y 4 a favor de Humble Lion»)."""
    assert signs("no", sides={"home": 4, "away": 4}, to="away") == (
        "No: apuntaban a Puerto Azul, con cuatro datos de antes del partido a su favor y cuatro a favor de Costa Verde, de menos peso.")
    assert signs("no", sides={"home": 1, "away": 4}, to="away") == "No: apuntaban a Puerto Azul, con cuatro datos de antes del partido a su favor y uno a favor de Costa Verde."
    assert signs("a_medias", sides={"home": 1, "away": 0}, to=None) == "Casi no había: un dato de antes del partido a favor de Costa Verde y ninguno a favor de Puerto Azul."
    assert signs("a_medias", sides={"home": 3, "away": 4}, to=None) == "Iban repartidas: tres datos de antes del partido a favor de Costa Verde y cuatro a favor de Puerto Azul."
    assert signs("si", there=1, elsewhere=2) == "Sí: un dato de antes del partido apuntaba al empate y dos a otra cosa, de menos peso."


@pytest.mark.parametrize(("market", "selection", "es", "en"), [
    ("1X2", "Draw", "al empate", "the draw"), ("1X2", "Home", "a que ganara Costa Verde", "Costa Verde winning"), ("BTTS", "Yes", "a que marcaran los dos", "both scoring"),
    ("BTTS", "No", "a que no marcaran los dos", "not both scoring"), ("OU", "Under", "a menos de 2,5 goles", "under 2.5 goals")])
def test_what_happened_is_named_and_never_what_happened(market: str, selection: str, es: str, en: str) -> None:
    """IA-702, read in the first accounts: «un dato apuntaba a lo que pasó… A lo que pasó, las casas le daban un 43 %», of a 1-0, and nobody could tell of what."""
    what = {"market": market, "selection": selection, "p": 0.3}
    assert signs("si", what, there=4, elsewhere=0, houses=0.43) == f"Sí: cuatro datos de antes del partido apuntaban {es} y ninguno a otra cosa. Las casas le daban un 43 % {es}."
    assert signs("no", what, there=2, elsewhere=12) == f"No: 12 datos de antes del partido apuntaban a otra cosa y dos {es}."
    told = say.answered({"key": "senales", "answer": "si", "facts": {"what": what, "houses": 0.43, "told": 1, "there": 1, "elsewhere": 0, "sides": None, "main": []}}, TEAMS)[1]
    assert told == f"Yes: one fact from before the match pointed to {en} and none elsewhere. The houses gave {en} 43%."


def test_who_was_missing_is_told_as_it_is_said() -> None:
    def missing(**facts: Any) -> tuple[str, str]:
        return say.answered({"key": "bajas", "answer": "si", "facts": {"side": "home", "out": 0, "key": [], "unannounced": [], "line_up_known": True, "rival_out": 0, **facts}}, TEAMS)

    men = [{"id": i, "name": n} for i, n in enumerate(("N. Pijnaker", "R. Wynne", None, None), 1)]
    assert missing(key=men[:2], out=2)[0] == "Sí: Costa Verde no tuvo a N. Pijnaker ni a R. Wynne, de los que más pesan en el equipo."
    assert missing(key=men, out=4)[0] == "Sí: Costa Verde no tuvo a N. Pijnaker, a R. Wynne ni a dos titulares habituales, de los que más pesan en el equipo."
    assert missing(key=men[:1], out=1, unannounced=men[1:2]) == (
        "Sí: Costa Verde no tuvo a N. Pijnaker, de los que más pesan en el equipo. R. Wynne no estuvo en la lista de Costa Verde, y nadie lo había anunciado.",
        "Yes: Costa Verde were without N. Pijnaker, among those who weigh most in the side. R. Wynne was not in the squad of Costa Verde, and nobody had said so.")
    assert missing(out=2) == ("Ninguna de peso. Dos bajas conocidas en Costa Verde y ninguna en Puerto Azul.", "Nobody who weighs much. Two known absences at Costa Verde and none at Puerto Azul.")
    assert missing(rival_out=3)[0] == "Ninguna de peso. Ninguna baja conocida en Costa Verde y tres en Puerto Azul."


@pytest.mark.parametrize(("answer", "es"), [("si", "Sí. "), ("no", "No. "), ("a_medias", "A medias. "), ("no_se_sabe", "No se sabe. ")])
def test_whether_it_dominated_is_answered_before_the_figures(answer: str, es: str) -> None:
    facts = {"side": "home", "shots": [14, 12], "on_target": [4, 4], "xg": [1.47, 0.66], "minutes_ahead": 30}
    assert say.answered({"key": "domino", "answer": answer, "facts": facts}, TEAMS)[0] == (
        f"{es}Tiró 14 veces contra 12, y 4 al arco contra 4. Sus ocasiones daban para 1,47 goles y las del rival, para 0,66. Estuvo por delante 30 minutos.")


def test_a_man_nobody_names_is_a_man_of_his_side() -> None:
    red = {"side": "away", "minute": 59, "player": {"id": 1, "name": None}, "score": [1, 0]}
    late = {**red, "minute": 45, "extra": 3}
    assert say.answered({"key": "expulsiones", "answer": "si", "facts": {"red": [late]}}, TEAMS) == (
        "Sí: un jugador de Puerto Azul, en el minuto 45+3, con 1-0.", "Yes: a player of Puerto Azul, in minute 45+3, at 1-0.")
    first = {"first_goal": {"side": "away", "minute": 45, "extra": 2}, "half_time": {"home": 0, "away": 1}}
    assert say.answered({"key": "gol_temprano", "answer": "no", "facts": first}, TEAMS)[0] == "No. El primero fue de Puerto Azul, en el minuto 45+2. Al descanso iban 0-1."
    assert say.answered({"key": "expulsiones", "answer": "si", "facts": {"red": [red]}}, TEAMS)[0] == "Sí: un jugador de Puerto Azul, en el minuto 59, con 1-0."


@pytest.mark.parametrize(("market", "outcome", "line", "es"), [
    ("1X2", "draw", None, "empate"), ("1X2", "home", None, "gana Costa Verde"), ("BTTS", "no", None, "no marcan los dos"), ("OU", "under", 2.5, "menos de 2,5 goles"),
    ("corners", "over", 9.5, "más de 9,5 córners"), ("goals_1h", "under", 1.5, "un gol o ninguno antes del descanso")])
def test_what_was_expected_by_its_name(market: str, outcome: str, line: float | None, es: str) -> None:
    assert say.thing(market, outcome, line, TEAMS)[0] == es


@pytest.mark.parametrize(("market", "found", "es"), [
    ("1X2", "draw", "empataron"), ("1X2", "away", "ganó Puerto Azul"), ("BTTS", "yes", "marcaron los dos"), ("OU", 0, "ningún gol"), ("OU", 1, "un gol"), ("cards", 1, "una tarjeta"),
    ("corners", 11, "11 córners"), ("goals_1h", 0, "ningún gol antes del descanso")])
def test_what_there_was_by_its_name(market: str, found: str | int, es: str) -> None:
    assert say.was(market, found, TEAMS)[0] == es


# ── the sheet ────────────────────────────────────────────────────────────────

def test_a_match_without_a_seal_has_only_what_happened() -> None:
    bare = account.account(None, finished())
    assert bare["seal"] == account.NO_SEAL and bare["expected"] == [] and bare["lines"] is None and bare["reading"] is None and bare["surprise"] is None
    assert bare["happened"]["result"]["home"] == 2 and bare["played"]["home"]["official"] is True and bare["played"]["home"]["eleven"] is None


def test_what_is_not_as_it_was_leaves_its_trace() -> None:
    first = the_account(outcome={**OUTCOME, "cards_lines_ft_home": None, "cards_lines_ft_away": None})
    then = the_account(stats={"home": {**STATS["home"], "shots": 8}, "away": STATS["away"]})
    found = {c["what"]: (c["was"], c["now"]) for c in account.changes(first, then)}
    assert found == {"expected.cards": (None, False), "stats.shots.home": (7, 8), "lines.told": (6, 7)}
    assert account.changes(None, then) == [] and account.changes(then, then) == []


# ── when ─────────────────────────────────────────────────────────────────────

SETTLED = KICKOFF + timedelta(minutes=128)


def row(**changes: Any) -> dict[str, Any]:
    return {"kickoff_at": KICKOFF, "settled_at": SETTLED, "stats_at": None, "events_at": None, "revised_at": None, "looked_at": None, "error": None, "stages": []} | changes


@pytest.mark.parametrize(("given", "at", "stage"), [
    (row(), SETTLED + timedelta(minutes=79), None), (row(), SETTLED + timedelta(minutes=80), "provisional"),
    (row(stats_at=READ, events_at=READ), READ + timedelta(minutes=19), None), (row(stats_at=READ, events_at=READ), READ + timedelta(minutes=20), "provisional"),
    (row(stats_at=SETTLED - timedelta(minutes=9), events_at=None), SETTLED + timedelta(minutes=30), None),
    (row(stats_at=READ, stages=["provisional"], looked_at=READ), READ + timedelta(hours=6), None),
    (row(stats_at=NEXT, events_at=NEXT, stages=["provisional"], looked_at=READ), NEXT + timedelta(minutes=19), None),
    (row(stats_at=NEXT, events_at=NEXT, stages=["provisional"], looked_at=READ), NEXT + timedelta(minutes=20), "firme"),
    (row(stats_at=NEXT, events_at=READ, stages=["provisional"], looked_at=READ), NEXT + timedelta(minutes=30), None),
    (row(stats_at=READ, events_at=READ, stages=["provisional"], looked_at=READ), KICKOFF + timedelta(hours=28), "firme"),
    (row(), KICKOFF + timedelta(hours=30), "firme"),
    (row(stats_at=NEXT, stages=["provisional", "firme"], looked_at=NEXT + timedelta(minutes=21)), NEXT + DAY, None),
    (row(stats_at=NEXT + DAY, stages=["firme"], looked_at=NEXT + timedelta(minutes=21)), NEXT + DAY, "corregida"),
    (row(stats_at=NEXT, revised_at=NEXT + DAY, stages=["firme"], looked_at=NEXT + timedelta(minutes=21)), NEXT + DAY, "corregida"),
    (row(stats_at=NEXT + DAY, stages=["firme"], looked_at=NEXT + 2 * DAY), NEXT + 2 * DAY, None),
    (row(looked_at=SETTLED + timedelta(minutes=85), error="KeyError: 'x'"), SETTLED + timedelta(minutes=100), None),
    (row(looked_at=SETTLED + timedelta(minutes=85), error="KeyError: 'x'"), SETTLED + timedelta(minutes=145), "provisional")])
def test_which_account_a_match_asks_for(given: dict[str, Any], at: datetime, stage: str | None) -> None:
    assert account_job.stage_of(given, at) == stage


@pytest.mark.parametrize(("word", "mode"), [(None, "on"), ("", "on"), ("on", "on"), ("off", "off"), ("0", "off"), ("OFF", "off")])
def test_it_is_on_unless_somebody_says_off(word: str | None, mode: str) -> None:
    assert account_job.mode({} if word is None else {account_job.SWITCH: word}) == mode


def test_the_shoot_out_is_not_in_the_story_and_the_goals_of_extra_time_are_not_in_the_ninety_minutes() -> None:
    kinds = {e["kind"] for e in what()["events"]}
    assert ev.SHOOTOUT_GOAL not in happened.TOLD and kinds <= happened.TOLD
    m = ideas.match_of({**what(), "result": {**what()["result"], "decided_by": "penalties"}}, on_the_pitch=HOME.eleven | AWAY.eleven, started=HOME.eleven | AWAY.eleven)
    assert m is not None and m.stats == {} and m.started is not None, "the statistics of a match with extra time are of more than ninety minutes"
    assert ideas.match_of({**what(), "result": None}, on_the_pitch=(), started=()) is None
    assert replace(m, home=3).home == 3
