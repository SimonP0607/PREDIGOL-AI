"""The sheet of a club (``fbi.stats.club_sheet``): its blocks, its four words, and what the page expected of its matches. The league is invented (``club_matches``)."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fbi.stats import club_history as history
from fbi.stats import club_lines as cl
from fbi.stats import club_sheet

from . import club_matches as cm

NOW, BEFORE = cm.league(cm.SEASON), cm.league(cm.SEASON - 1)
SHEETS = club_sheet.sheets(NOW, BEFORE, cm.days(BEFORE, NOW), cm.said(NOW))
MINE = SHEETS[11]


# ── the four words ────────────────────────────────────────────────────────────────────────────────

def line(distance: float, error: float, halves: tuple[float, float] | None = None) -> cl.Seen:
    return cl.Seen(1.0 + distance, 1.0, distance, error, 20.0, halves or (distance, distance))


@pytest.mark.parametrize(("key", "seen", "word"), [
    ("xg_for", line(0.5, 0.1), "tendencia"),
    ("xg_for", line(0.5, 0.1, (0.9, 0.1)), "indicio"),      # one half of its matches does not say so
    ("over_2_5", line(0.5, 0.1), "indicio"),                # its kind was not proved to go on
    ("without", line(-1.5, 0.3), "indicio"),
    ("when_man_down", line(-1.5, 0.3), "indicio"),
    ("xg_for", line(0.1, 0.1), "normal"),
    ("over_1_5", line(0.0, 0.0), "normal"),                 # the same in the whole league
    ("over_1_5", line(0.2, 0.0), "sin_muestra"),
    ("xg_for", None, "sin_muestra")])
def test_the_four_words(key: str, seen: cl.Seen | None, word: str) -> None:
    assert club_sheet.tag(key, seen) == word


def test_no_line_of_any_club_is_a_tendency_but_the_two_that_were_proved() -> None:
    for sheet in SHEETS.values():
        lines = [r for block in ("rivales", "casa_fuera", "mercados", "condiciones") for r in sheet[block]] + sheet["ausencias"]["men"]
        assert lines and {r["tag"] for r in lines} <= {"indicio", "normal", "sin_muestra"}
    assert [(MINE["ataque_defensa"][k]["tag"], SHEETS[99]["ataque_defensa"][k]["tag"], SHEETS[44]["ataque_defensa"][k]["tag"]) for k in ("chances", "allowed")] == [
        ("tendencia", "tendencia", "normal")] * 2
    assert MINE["ataque_defensa"]["chances"]["proven"] == list(cl.PROVEN["xg_for"]) and SHEETS[44]["ataque_defensa"]["chances"]["proven"] is None, "and it carries its proof"


def test_the_word_of_a_record_says_what_its_two_figures_say() -> None:
    """IA-690: the reader has the club's points in a case and its league's in the same one, and the word is of those two. Without the season before, which weighs in the word and is
    not counted, a hint is 1.96 errors away or more and the usual thing is nearer than that."""
    league = history.placed(history.season(NOW, cm.days(NOW))).sides
    cases = {"alto": league.third == cl.TOP, "medio": league.third == cl.MIDDLE, "bajo": league.third == cl.BOTTOM, "casa": league.home, "fuera": ~league.home,
             "scores_first": league.first == 1, "concedes_first": league.first == -1, "man_down": league.reds >= 1, "short_rest": league.rest <= cl.SHORT_REST}
    words = set()
    for sheet in club_sheet.sheets(NOW, [], cm.days(NOW), {}).values():
        for r in (*sheet["rivales"], *sheet["casa_fuera"], *sheet["condiciones"]):
            of_all = league.points[cases[r.get("third") or r.get("where") or r["key"]]]
            words.add(r["tag"])
            if r["n"] < 5 or r["tag"] == "sin_muestra":
                assert r["tag"] == "sin_muestra" and r["n"] < 5
                continue
            errors = abs(r["points"] - r["usual"]) / (of_all.var() / r["n"]) ** 0.5
            assert (r["tag"] == "indicio") == bool(errors >= cl.ERRORS), r
    assert words == {"indicio", "normal", "sin_muestra"}


# ── the blocks ────────────────────────────────────────────────────────────────────────────────────

def test_every_block_counts_the_matches_of_this_season_and_no_other() -> None:
    assert MINE["matches"] == MINE["record"]["n"] == 18 == sum(MINE["record"][k] for k in ("won", "drawn", "lost"))
    assert [r["third"] for r in MINE["rivales"]] == ["alto", "medio", "bajo"] and sum(r["n"] for r in MINE["rivales"]) == 18
    assert [(r["where"], r["n"]) for r in MINE["casa_fuera"]] == [("casa", 9), ("fuera", 9)]
    assert {r["n"] for r in MINE["mercados"]} == {18} and [r["key"] for r in MINE["mercados"]] == list(club_sheet.MARKETS)
    assert [(b["n"], b["won"]) for b in MINE["ataque_defensa"]["fives"]] == [(3, sum(1 for m in wins(11)[:3] if m)), *((5, sum(wins(11)[i:i + 5])) for i in (3, 8, 13))]
    assert MINE["before"] == {"matches": 18, "counts": True, "restart": None}


def wins(club: int) -> list[bool]:
    return [m.goals[m.clubs.index(club)] > m.goals[1 - m.clubs.index(club)] for m in NOW if club in m.clubs]


def test_what_is_usual_is_what_its_league_does_in_the_same_case() -> None:
    of_home = [3 if m.goals[0] > m.goals[1] else int(m.goals[0] == m.goals[1]) for m in NOW]
    assert MINE["casa_fuera"][0]["usual"] == pytest.approx(sum(of_home) / len(of_home), abs=1e-3)
    over = [sum(m.goals) > 2 for m in NOW]
    assert next(r["usual"] for r in MINE["mercados"] if r["key"] == "over_2_5") == pytest.approx(sum(over) / len(over), abs=1e-3)


def test_corners_and_cards_say_the_level_of_their_league() -> None:
    rows = {r["key"]: r for r in MINE["mercados"]}
    assert (rows["corners_high"]["over"], rows["cards_high"]["over"], rows["over_2_5"]["over"]) == (11, 4, None)
    bare = club_sheet.sheets([replace(m, corners=None, cards=None) for m in NOW], [], cm.days(NOW), {})[11]
    assert [r["key"] for r in bare["mercados"]] == ["over_1_5", "over_2_5", "over_3_5", "both_score", "first_half_goal"], "a league nobody counts them of does not have the line"


def test_the_coach_and_the_numbers_before_him() -> None:
    his = SHEETS[22]["tecnico"]
    assert (his["id"], his["came_in"], his["with_him"]["n"], his["before"]["n"]) == (221, True, 9, 27)
    mine = MINE["tecnico"]
    assert (mine["id"], mine["came_in"], mine["with_him"]["n"], mine["before"], mine["old"]) == (111, False, 36, None, 18)
    assert club_sheet.sheets([replace(m, coaches=(None, None)) for m in NOW], [], cm.days(NOW), {})[11]["tecnico"] is None


def test_with_each_regular_and_without_him() -> None:
    absent = MINE["ausencias"]
    assert absent["line_ups"] == 36 and [m["id"] for m in absent["men"]] == [cm.STAR] and absent["few"] == 10
    star = absent["men"][0]
    assert (star["without"]["n"], star["with_him"]["n"]) == (8, 28) and star["without"]["points"] < star["with_him"]["points"]
    unknown = club_sheet.sheets([replace(m, starters=(frozenset(), frozenset())) for m in NOW], [], cm.days(NOW), {})[11]["ausencias"]
    assert unknown == {"line_ups": 0, "men": [], "few": 0, "old": 0} and absent["old"] == 18


def test_what_the_page_expected_of_its_matches() -> None:
    e = MINE["lo_esperado"]
    assert (e["n"], e["favourite"]["n"]) == (18, 18) and e["happened"] == e["favourite"]["won"] == sum(wins(11))
    assert e["favourite"]["p"] == pytest.approx(0.667, abs=0.001)
    assert all(r["p"] < 0.205 for r in e["unexpected"]) and {r["selection"] for r in e["unexpected"] if r["home"]} <= {"Draw", "Away"}
    assert club_sheet.sheets(NOW, [], cm.days(NOW), {})[11]["lo_esperado"] is None, "of a match nobody forecast nothing is told"


def test_the_favourite_that_loses_is_the_one_that_was_not_expected() -> None:
    m = next(m for m in NOW if m.clubs[0] == 11)
    lost = replace(m, goals=(0, 2), half=(0, 1), first="away")
    e = club_sheet.sheets([lost if x is m else x for x in NOW], [], cm.days(NOW), {m.match: {"1X2": {"Home": 0.68, "Draw": 0.19, "Away": 0.13}, "OU": {"Over": 0.5, "Under": 0.5}}})[11]["lo_esperado"]
    assert e == {"n": 1, "happened": 0, "favourite": {"n": 1, "won": 0, "drawn": 0, "lost": 1, "p": 0.68},
                 "unexpected": [{"match": m.match, "day": m.day, "rival": m.clubs[1], "home": True, "score": [0, 2], "market": "1X2", "selection": "Away", "p": 0.13}]}


# ── which clubs have one ──────────────────────────────────────────────────────────────────────────

def test_a_competition_without_a_table_has_no_sheets() -> None:
    few = [m for m in NOW if set(m.clubs) <= {11, 22, 33, 44, 55, 66, 77}]
    assert club_sheet.sheets(few, [], cm.days(NOW), {}) == {} and history.MIN_CLUBS == 8


def test_a_club_has_a_sheet_from_its_third_match() -> None:
    assert club_sheet.sheets(cm.league(cm.SEASON, 2), [], cm.days(NOW), {}) == {}
    first = club_sheet.sheets(cm.league(cm.SEASON, 3), [], cm.days(NOW), {})
    assert set(first) == set(cm.CLUBS) and first[11]["matches"] == 3 and first[11]["ataque_defensa"]["chances"]["tag"] == "sin_muestra"


def test_the_season_before_gives_the_word_and_never_the_count() -> None:
    """Six matches are too few to say anything; with the season before they are enough, and what is counted is still six."""
    early = cm.league(cm.SEASON, 6)
    alone, both = (club_sheet.sheets(early, before, cm.days(BEFORE, NOW), {})[11]["ataque_defensa"]["chances"] for before in ([], BEFORE))
    assert (alone["tag"], both["tag"]) == ("sin_muestra", "tendencia") and alone["value"] == both["value"] and alone["n"] == both["n"] == 6


def test_a_line_without_a_match_of_this_season_has_no_word() -> None:
    """IA-709: with the chances of the season before alone, twelve tendencies of the first 4,196 sheets had no match behind them."""
    made = club_sheet.sheets([replace(m, chances=None) for m in NOW], BEFORE, cm.days(BEFORE, NOW), cm.said(NOW))
    assert MINE["ataque_defensa"]["chances"]["tag"] == "tendencia", "the same club, with them"
    for name in ("chances", "allowed"):
        r = made[11]["ataque_defensa"][name]
        assert (r["value"], r["n"], r["tag"], r["proven"]) == (None, 0, "sin_muestra", None)
    bare = [r for s in made.values() for block in ("rivales", "casa_fuera", "condiciones") for r in s[block] if not r["n"]]
    assert bare and {r["tag"] for r in bare} == {"sin_muestra"}


def test_only_the_clubs_asked_for() -> None:
    assert set(club_sheet.sheets(NOW, BEFORE, cm.days(BEFORE, NOW), {}, clubs=[11, 99])) == {11, 99}
