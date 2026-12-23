"""IA-521: WHAT IS OF ONE SIDE, WRITTEN BY THE CODE AT THE END OF THAT SIDE'S PARAGRAPH. What a side has done against the clubs that are
today where its rival is in the table (``packet.record_against``, ``story.record_facts``), what its own line-ups say of a short rest
(``minutes_facts.rotation_pairs``, ``story.calendar_facts``), the formation of its last match sheet against the one it uses most
(``story.formation_facts``) and the round of its next match (``job._next_round``) - and where a chronicle writes them
(``job.side_told``, ``job.code_told``, ``job.validate``). Facts with their sample, never what they would do to a side. Pure: no
database, no model."""

from __future__ import annotations

import copy
import re
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import minutes_facts, packet, views
from fbi.api.services import reading, story
from fbi.narrative import job as un

from .test_calendar_told_ia520 import AWAY, HOME, content, note, nxt, side
from .test_user_narrative import BY_MODEL, CAPS, FACTS, LIV, MU, good, inp

# ── the thirds of a table ──────────────────────────────────────────────────────────────────

def test_a_table_is_cut_in_whole_ranks_and_the_middle_keeps_what_is_left() -> None:
    assert [packet.table_third(r, 20) for r in (1, 6, 7, 14, 15, 20)] == [
        ("top", 1, 6), ("top", 1, 6), ("middle", 7, 14), ("middle", 7, 14), ("bottom", 15, 20), ("bottom", 15, 20)]
    assert packet.table_third(8, 24) == ("top", 1, 8) and packet.table_third(9, 24) == ("middle", 9, 16)
    assert packet.table_third(3, 9) == ("top", 1, 3) and packet.table_third(7, 9) == ("bottom", 7, 9)
    assert packet.table_third(4, 10) == ("middle", 4, 7), "ten clubs: three, four and three"
    assert packet.RECORD_TEAMS == 9 and packet.table_third(1, 8) is None, "a table of eight has no thirds to tell"
    assert packet.table_third(0, 20) is None and packet.table_third(21, 20) is None


RANKS = {team: team for team in range(1, 21)}  # twenty clubs: club n is n-th
ROW = {"home_wins": 2, "away_wins": 1, "home_draws": 1, "away_draws": 1, "home_losses": 1, "away_losses": 2}  # 3 wins, 2 draws, 3 defeats
RESULTS = [(10, 1, 0, 2), (2, 10, 1, 1), (10, 3, 2, 0), (4, 10, 3, 1),  # club 10 against the first four: L, D, W, L
           (10, 15, 1, 0), (16, 10, 0, 0), (10, 17, 0, 1), (18, 10, 0, 1)]  # and against four of the last six: W, D, L, W


def test_the_record_is_of_the_clubs_that_are_today_in_the_rivals_third() -> None:
    top = packet.record_against(10, 5, RANKS, RESULTS, ROW)
    assert top == {"third": "top", "first": 1, "last": 6, "teams": 20, "own": False, "played": 4, "wins": 1, "draws": 1, "losses": 2}
    bottom = packet.record_against(10, 19, RANKS, RESULTS, ROW)
    assert bottom == {"third": "bottom", "first": 15, "last": 20, "teams": 20, "own": False, "played": 4, "wins": 2, "draws": 1,
                      "losses": 1}
    assert packet.record_against(10, 12, RANKS, RESULTS, ROW) is None, "it has played none of the clubs of the middle"
    met = packet.record_against(10, 3, RANKS, RESULTS, ROW)
    assert met is not None and met["played"] == 4, "the rival's own match of the stage is one of them"
    # the side is itself in that third: its own row is never one of its matches
    mine = packet.record_against(2, 1, RANKS, [(2, 10, 1, 1), (2, 1, 0, 1), (5, 2, 0, 2)],
                                 {"home_wins": 0, "away_wins": 1, "home_draws": 1, "away_draws": 0, "home_losses": 1, "away_losses": 0})
    assert mine == {"third": "top", "first": 1, "last": 6, "teams": 20, "own": True, "played": 2, "wins": 1, "draws": 0, "losses": 1}


def test_nothing_is_added_up_from_results_that_are_not_the_matches_the_table_counts() -> None:
    assert packet.record_against(10, 5, RANKS, RESULTS[:-1], ROW) is None, "a result is missing"
    assert packet.record_against(10, 5, RANKS, [*RESULTS, (10, 6, 1, 0)], ROW) is None, "one too many: another stage's, or abandoned"
    assert packet.record_against(10, 5, RANKS, RESULTS, {**ROW, "home_wins": None}) is None, "a row with no counts says nothing"
    assert packet.record_against(10, 5, {**RANKS, 20: 19}, RESULTS, ROW) is None, "two clubs on one rank: not a table to cut in thirds"
    assert packet.record_against(10, 21, RANKS, RESULTS, ROW) is None and packet.record_against(21, 5, RANKS, RESULTS, ROW) is None
    assert packet.record_against(10, 10, RANKS, RESULTS, ROW) is None
    small = {team: team for team in range(1, 9)}
    assert packet.record_against(5, 1, small, [(5, 1, 0, 1)],
                                 {"home_wins": 0, "away_wins": 0, "home_draws": 0, "away_draws": 0, "home_losses": 1, "away_losses": 0}) is None


# ── the record, as a fact and as a sentence ────────────────────────────────────────────────

def block(**sides: Any) -> dict[str, Any]:
    return {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "table_record": {"version": packet.TABLE_RECORD, **sides}}


def record(third: str = "top", first: int = 1, last: int = 6, *, wins: int = 1, draws: int = 1, losses: int = 4, own: bool = False,
           teams: int = 20) -> dict[str, Any]:
    return {"third": third, "first": first, "last": last, "teams": teams, "own": own, "played": wins + draws + losses, "wins": wins,
            "draws": draws, "losses": losses}


def sentence(fact: story.Fact, lang: str = "es") -> str | None:
    written = un._calendar_written([fact], apart=True)[fact.code]
    if not written:
        return None
    es, en, _refs = written[0]
    return es if lang == "es" else en


def test_the_record_is_a_fact_from_five_matches() -> None:
    assert story.RECORD_MIN == 5
    found = story.record_facts(block(home=record(), away=record("bottom", 15, 20, wins=2, draws=1, losses=1)))
    assert [(f.ref, f.section, f.code) for f in found] == [("P:table_record.home", "home", story.RECORD_CODE)], "four matches are not told"
    assert found[0].params == {"side": "home", "team": HOME, "rival": AWAY, "third": "top", "first": 1, "last": 6, "own": False,
                               "played": 6, "wins": 1, "draws": 1, "losses": 4, "points": 4}
    for broken in (record("upper"), {**record(), "played": 7}, {**record(), "wins": -1, "losses": 6}, {**record(), "last": 21},
                   {**record(), "first": 0}, {**record(), "draws": None}, "top", None):
        assert story.record_facts(block(home=broken)) == [], broken
    assert story.record_facts({"table_record": {"home": record()}}) == [], "a match whose sides have no name"
    assert story.record_facts({}) == []


def test_the_sentence_says_the_places_the_matches_and_how_they_ended() -> None:
    top, = story.record_facts(block(home=record()))
    assert sentence(top) == (f"Ante los equipos que hoy ocupan los 6 primeros puestos, como {AWAY}, {HOME} ha sumado 4 puntos en 6 "
                             "partidos: 1 victoria, 1 empate y 4 derrotas.")
    assert sentence(top, "en") == (f"Against the sides now in the top 6 places, such as {AWAY}, {HOME} have taken 4 points from 6 "
                                   "matches: 1 win, 1 draw and 4 defeats.")
    own, = story.record_facts(block(away=record("bottom", 17, 24, wins=3, draws=2, losses=1, own=True, teams=24)))
    assert sentence(own) == (f"Ante los otros equipos que hoy ocupan los 8 últimos puestos, como {HOME}, {AWAY} ha sumado 11 puntos en "
                             "6 partidos: 3 victorias, 2 empates y 1 derrota.")
    assert sentence(own, "en") == (f"Against the other sides now in the bottom 8 places, such as {HOME}, {AWAY} have taken 11 points "
                                   "from 6 matches: 3 wins, 2 draws and 1 defeat.")
    middle, = story.record_facts(block(home=record("middle", 7, 14, wins=0, draws=1, losses=4)))
    assert sentence(middle) == (f"Ante los equipos que hoy van del 7.º al 14.º puesto, como {AWAY}, {HOME} ha sumado 1 punto en 5 "
                                "partidos: 1 empate y 4 derrotas.")
    assert sentence(middle, "en") == (f"Against the sides now between 7th and 14th place, such as {AWAY}, {HOME} have taken 1 point "
                                      "from 5 matches: 1 draw and 4 defeats.")
    every, = story.record_facts(block(home=record(wins=5, draws=0, losses=0)))
    assert sentence(every) == (f"Ante los equipos que hoy ocupan los 6 primeros puestos, como {AWAY}, {HOME} ha sumado 15 puntos en 5 "
                               "partidos: 5 victorias."), "what did not happen is not listed"
    none, = story.record_facts(block(home=record(wins=0, draws=0, losses=5)))
    assert sentence(none) == (f"Ante los equipos que hoy ocupan los 6 primeros puestos, como {AWAY}, {HOME} ha sumado 0 puntos en 5 "
                              "partidos: 5 derrotas.")


# ── what its line-ups say of a short rest ──────────────────────────────────────────────────

def game(day: float, starters: range) -> minutes_facts.Game:
    base = datetime(2026, 6, 1, 15, tzinfo=UTC)
    return minutes_facts.Game(fixture_id=int(day * 10), kickoff_at=base + timedelta(days=day), starters=frozenset(starters), minutes={})


def test_the_pairs_are_of_matches_in_a_row_with_a_full_line_up() -> None:
    games = [game(0, range(11)), game(3, range(5, 16)), game(10, range(5, 16)), game(13.9, range(8, 19)),
             game(20, range(8, 18)), game(21, range(8, 19))]  # the match of day 20 has ten starters on its sheet
    kickoff = datetime(2026, 6, 1, 15, tzinfo=UTC) + timedelta(days=30)
    short, longer = minutes_facts.rotation_pairs(games, kickoff)
    assert short == [6, 8] and longer == [11, 11], "0→3 and 10→13,9 are four days or fewer; a sheet that is not full is no match of a pair"
    assert minutes_facts.rotation_pairs(games, datetime(2026, 6, 1, 15, tzinfo=UTC) + timedelta(days=5)) == ([6], []), \
        "only the matches before this one"
    assert minutes_facts.rotation_pairs([], kickoff) == ([], [])
    fact = minutes_facts.rotation_fact(games, kickoff, 3.0, "X")
    assert fact is None, "two pairs a side: the private fact needs three"


def rotation(short: int = 15, longer: int = 13, kept_short: int = 72, kept_longer: int = 104) -> dict[str, Any]:
    return {"version": minutes_facts.VERSION, "short": short, "longer": longer, "kept_short": kept_short, "kept_longer": kept_longer}


def turn(c: dict[str, Any]) -> list[dict[str, Any]]:
    return [dict(f.params) for f in story.calendar_facts(c) if f.code == story.CALENDAR_ROTATION_CODE]


def with_rotation(rest: float = 3.8, *, whole: bool = True, **history: int) -> dict[str, Any]:
    return content(side(rest, 1, 2), side(7.0), whole=(whole, True),
                   notes={"home": {**note(whole=whole, at_home=True), "rotation": rotation(**history)}})


def test_a_history_of_rotation_is_told_from_five_times_a_side_and_a_starter_and_a_half_fewer() -> None:
    assert (story.ROTATION_PAIRS, story.ROTATION_DROP, story.ROTATION_REST) == (5, 1.5, 4.0) and packet.ROTATION_REST == 4.0
    assert minutes_facts.SHORT_REST.total_seconds() == story.ROTATION_REST * 86_400 and story.ROTATION_DROP == minutes_facts.DROP
    assert turn(with_rotation()) == [{"side": "home", "team": HOME, "days": 4, "short": 15, "longer": 13, "repeated_short": 4.8,
                                      "repeated_longer": 8.0}]
    assert turn(with_rotation(short=4, kept_short=19, longer=10, kept_longer=74)) == [], "four times after a short rest: not told"
    assert turn(with_rotation(short=9, kept_short=30, longer=4, kept_longer=30)) == [], "four times after a longer one: not told"
    assert turn(with_rotation(short=10, kept_short=53, longer=15, kept_longer=102)) != [], "5,3 against 6,8: a starter and a half"
    assert turn(with_rotation(short=10, kept_short=54, longer=15, kept_longer=102)) == [], "5,4 against 6,8: less than that"
    assert turn(with_rotation(short=14, kept_short=109, longer=12, kept_longer=88)) == [], "a side that repeats more after a short rest"
    assert turn(with_rotation(4.2)) == [], "more than four days since its last match: its history of short rests is not this match's"
    assert turn(with_rotation(0.3)) == [], "less than half a day: a calendar that does not read as one"
    assert turn(with_rotation(whole=False)) == [], "a calendar that may miss a match"
    assert turn(with_rotation(kept_short=200)) == [], "more starters repeated than a side has"
    assert turn(content(side(3.0), side(7.0))) == [], "no history in the packet"
    # a mean is rounded once, from the whole numbers: 209 starters in 47 pairs is 4,4468 - 4,4, not the 4,5 of a mean rounded twice
    assert turn(with_rotation(short=47, kept_short=209, longer=30, kept_longer=240))[0]["repeated_short"] == 4.4


def test_the_sentence_of_the_rotation_says_what_its_line_ups_did_and_never_what_it_will_do() -> None:
    fact = next(f for f in story.calendar_facts(with_rotation()) if f.code == story.CALENDAR_ROTATION_CODE)
    assert fact.ref == "P:calendar_notes.home.rotation"
    assert sentence(fact) == (f"{HOME} juega con 4 días de descanso: en los últimos seis meses, las 15 veces que tuvo 4 días o menos "
                              "repitió de media 4,8 de los 11 titulares del partido anterior; con más descanso, 8,0.")
    assert sentence(fact, "en") == (f"{HOME} play on 4 days' rest: in the last six months, the 15 times they had 4 days or fewer they "
                                    "kept 4.8 of the previous match's 11 starters on average; with more rest, 8.0.")
    one = next(f for f in story.calendar_facts(with_rotation(1.2)) if f.code == story.CALENDAR_ROTATION_CODE)
    assert str(sentence(one)).startswith(f"{HOME} juega con 1 día de descanso: ")
    assert str(sentence(one, "en")).startswith(f"{HOME} play on 1 day's rest: ")
    for lang in ("es", "en"):
        assert re.search(r"rotar|rotará|will rotate|rotation|probable|likely", str(sentence(fact, lang)), re.IGNORECASE) is None


# ── the formation of its last match ────────────────────────────────────────────────────────

def tactics(**sides: dict[str, Any]) -> dict[str, Any]:
    return {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}},
            "dossier": {"tactics": {s: {"formations": forms} for s, forms in sides.items()}}}


def forms(n: int = 9, main: str = "4-2-3-1", count: int = 7, last: str = "3-4-2-1") -> dict[str, Any]:
    return {"n": n, "main": main, "main_count": count, "last": last, "distinct": 2, "changes": 1, "counts": {main: count, last: n - count}}


def test_a_formation_is_told_when_the_last_sheet_has_another_than_the_one_of_seven_in_ten() -> None:
    assert (story.FORMATION_MIN, story.FORMATION_SHARE) == (6, 0.7)
    found = story.formation_facts(tactics(home=forms(), away=forms(last="4-2-3-1")))
    assert [(f.ref, f.section, f.code, dict(f.params)) for f in found] == [
        ("P:dossier.tactics.home.formations", "home", story.FORMATION_CODE,
         {"side": "home", "team": HOME, "last": "3-4-2-1", "main": "4-2-3-1", "main_count": 7, "n": 9})], "the usual one again is no news"
    assert sentence(found[0]) == (f"En su último partido con formación registrada, {HOME} salió con un 3-4-2-1; en 7 de los 8 "
                                  "anteriores usó el 4-2-3-1."), "of the sheets before it: the last one is not one of the seven"
    assert sentence(found[0], "en") == (f"In their last match with a recorded formation, {HOME} lined up in a 3-4-2-1; in 7 of the 8 "
                                        "before it they used a 4-2-3-1.")
    always, = story.formation_facts(tactics(home=forms(n=6, count=5)))
    assert sentence(always) == f"En su último partido con formación registrada, {HOME} salió con un 3-4-2-1; en los 5 anteriores usó el 4-2-3-1."
    assert sentence(always, "en") == (f"In their last match with a recorded formation, {HOME} lined up in a 3-4-2-1; in the 5 before it "
                                      "they used a 4-2-3-1.")
    assert story.formation_facts(tactics(home=forms(n=5, count=4))) == [], "five sheets with a formation: no usual one"
    assert story.formation_facts(tactics(home=forms(n=10, count=6))) == [], "six in ten: a side that changes"
    assert story.formation_facts(tactics(home=forms(n=10, count=7))) != []
    assert story.formation_facts(tactics(home={"n": 0})) == [] and story.formation_facts(tactics(home=forms(count=9))) == []
    assert story.formation_facts({"dossier": {"tactics": {"home": {"formations": forms()}}}}) == [], "a side with no name"
    assert story.formation_facts({}) == []
    # the API reads the packet's projection, which carries the formations and nothing else of the tactics
    assert "'tactics'" in reading.PACKET_SQL and "'formations'" in reading.PACKET_SQL


# ── the round of the next match ────────────────────────────────────────────────────────────

def ahead(label: str | None, *, league: int | None = 2, season: int | None = 2026, kind: str | None = "continental",
          competition: str = "UEFA Champions League") -> dict[str, Any]:
    return {"team": HOME, "days": 3, "competition": competition, "home": False, "opponent": "Liverpool", "round": label,
            "league": league, "season": season, "type": kind}


@pytest.mark.parametrize(("label", "es", "en"), [
    ("Round of 16", "octavos de final", "round of 16"),
    ("Quarter-finals", "cuartos de final", "quarter-finals"),
    ("Semi-finals", "semifinales", "semi-finals"),
    ("Final", "final", "final"),
    ("League Stage - 6", "jornada 6", "matchday 6"),
    ("Regular Season - 19", "jornada 19", "matchday 19"),
])
def test_the_round_of_the_next_match_is_called_by_its_name(label: str, es: str, en: str) -> None:
    assert un._next_round(ahead(label)) == (es, en)
    assert un._calendar_next(ahead(label)) == (
        f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League, {es}).",
        f"{HOME} play again 3 days later, away to Liverpool (UEFA Champions League, {en}).")


def test_a_round_nobody_can_call_by_a_name_is_not_told() -> None:
    plain = (f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League).",
             f"{HOME} play again 3 days later, away to Liverpool (UEFA Champions League).")
    for label in (None, "", "  ", "Zona Norte"):
        assert un._next_round(ahead(label)) is None and un._calendar_next(ahead(label)) == plain, label
    assert un._calendar_next({**ahead("Round of 16"), "opponent": None}) == (
        f"{HOME} vuelve a jugar 3 días después (UEFA Champions League, octavos de final).",
        f"{HOME} play again 3 days later (UEFA Champions League, round of 16).")
    assert un._next_round(ahead("Round of 16", league=None, season=None)) == ("octavos de final", "round of 16"), \
        "with no rules to ask, the label's own name"
    # a league's «Final» is its promotion play-off more often than its final: named only by the rules that say what it is
    assert un._next_round(ahead("Promotion Play-offs - Final", league=40, kind="domestic_league")) == (
        "final del playoff de ascenso", "final of the promotion play-offs")
    assert un._next_round(ahead("Final", league=999_999, kind="domestic_league")) is None
    for unknown in (ahead("Final", league=999_999, kind=None), ahead("Final", league=None, season=None, kind=None),
                    ahead("Round of 16", league=None, season=None, kind=None)):
        assert un._next_round(unknown) is None, "a competition of a kind nobody knows is read as a league"
    assert un._next_round(ahead("Regular Season - 7", league=999_999, kind=None)) == ("jornada 7", "matchday 7")


def test_the_fact_of_the_next_match_carries_its_round() -> None:
    c = content(notes={"home": note(at_home=True, ahead={**nxt(3.0), "round": " Round of 16 ", "league": 2, "season": 2026})})
    fact, = (f for f in story.calendar_facts(c) if f.code == story.CALENDAR_NEXT_CODE)
    assert fact.params == {"side": "home", "team": HOME, "days": 3, "competition": "UEFA Champions League", "home": False,
                           "opponent": "Liverpool", "round": "Round of 16", "league": 2, "season": 2026, "type": "continental"}
    assert sentence(fact) == f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League, octavos de final)."
    old = content(notes={"home": note(at_home=True, ahead=nxt(3.0))})  # a packet of before IA-521: no round, the sentence of IA-520
    fact, = (f for f in story.calendar_facts(old) if f.code == story.CALENDAR_NEXT_CODE)
    assert sentence(fact) == f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League)."


# ── where a chronicle writes them ──────────────────────────────────────────────────────────

def everything() -> dict[str, Any]:
    """A match with every fact of IA-520 and IA-521: the home side on a short rest, in its third match of the week, with a history of
    rotation, another formation in its last sheet, a run at home, a cup match three days later and a record against the top six;
    the away side with a record against the bottom six and a run away."""
    c = content(side(3.8, 2, 3), side(7.1, 0, 2), flags=["home_rest_disadvantage"],
                notes={"home": {**note(before=2, at_home=True, ahead={**nxt(3.0), "round": "Round of 16", "league": 2, "season": 2026}),
                                "rotation": rotation()},
                       "away": note(before=3, at_home=False)})
    c["dossier"] = tactics(home=forms())["dossier"]
    c["table_record"] = {"version": packet.TABLE_RECORD, "home": record(), "away": record("bottom", 15, 20, wins=3, draws=1, losses=1)}
    return c


REST = f"{HOME} llega con 4 días de descanso y {AWAY}, con 7."
RECORD_HOME = (f"Ante los equipos que hoy ocupan los 6 primeros puestos, como {AWAY}, {HOME} ha sumado 4 puntos en 6 partidos: 1 victoria, "
               "1 empate y 4 derrotas.")
RECORD_AWAY = (f"Ante los equipos que hoy ocupan los 6 últimos puestos, como {HOME}, {AWAY} ha sumado 10 puntos en 5 partidos: 3 "
               "victorias, 1 empate y 1 derrota.")
BUSY = f"Es el tercer partido de {HOME} en una semana."
ROTATION = (f"{HOME} juega con 4 días de descanso: en los últimos seis meses, las 15 veces que tuvo 4 días o menos repitió de media 4,8 de "
            "los 11 titulares del partido anterior; con más descanso, 8,0.")
FORMATION = f"En su último partido con formación registrada, {HOME} salió con un 3-4-2-1; en 7 de los 8 anteriores usó el 4-2-3-1."
RUN_HOME = f"Es el tercer partido seguido de {HOME} como local."
RUN_AWAY = f"Es el cuarto partido seguido de {AWAY} como visitante."
NEXT = f"{HOME} vuelve a jugar 3 días después, como visitante ante Liverpool (UEFA Champions League, octavos de final)."


def the_facts(c: dict[str, Any]) -> tuple[story.Fact, ...]:
    return (*story.calendar_facts(c), *story.formation_facts(c), *story.record_facts(c))


def texts(sentences: list[dict[str, Any]]) -> list[str]:
    assert all(x["by"] == un.BY_CODE and x["refs"] for x in sentences)
    return [x["text"] for x in sentences]


def test_each_side_is_told_its_own_three_at_most_and_the_lead_keeps_the_rest_of_the_two() -> None:
    assert un.SIDE_CAP == 3 and set(un._SIDE_KEPT) == set(un._SIDE_CODES)
    assert set(un._SIDE_CODES) == {*story.CALENDAR_CODES, story.FORMATION_CODE, story.RECORD_CODE, story.FACED_CODE,
                                   story.STANDOUT_CODE} - {story.CALENDAR_REST_CODE}  # IA-534: the last two
    of = inp(home=HOME, away=AWAY, facts=the_facts(everything()))
    told = un.side_told(of)
    assert texts(told["home"]["es"]) == [RECORD_HOME, ROTATION, NEXT], "the next match, the rotation and the record are kept first"
    assert texts(told["away"]["es"]) == [RECORD_AWAY, RUN_AWAY]
    assert [len(told[s]["en"]) for s in ("home", "away")] == [3, 2]
    assert [x["refs"] for x in told["home"]["es"]] == [["P:table_record.home"], ["P:calendar_notes.home.rotation"],
                                                      ["P:calendar_notes.home.next"]]
    assert texts(un.calendar_told(of, sides_apart=True)["es"]) == [REST], "what is of the match"
    # every sentence a side can be told, in the order it is written
    for dropped, kept in (((story.CALENDAR_NEXT_CODE, story.CALENDAR_ROTATION_CODE, story.RECORD_CODE), [BUSY, FORMATION, RUN_HOME]),
                          ((story.CALENDAR_NEXT_CODE,), [RECORD_HOME, BUSY, ROTATION]),
                          ((story.RECORD_CODE, story.CALENDAR_BUSY_CODE), [ROTATION, FORMATION, NEXT])):
        fewer = inp(home=HOME, away=AWAY, facts=tuple(f for f in the_facts(everything()) if f.code not in dropped))
        assert texts(un.side_told(fewer)["home"]["es"]) == kept, dropped
    assert un.side_told(inp(home=HOME, away=AWAY, facts=the_facts(everything()), version=BY_MODEL)) == {
        s: {"es": [], "en": []} for s in ("home", "away")}, "a version whose model tells the table writes nothing"


def test_two_sides_on_the_same_count_are_told_each_in_its_paragraph() -> None:
    c = content(side(3.0, 2, 3), side(3.2, 2, 3), notes={"home": note(before=2, at_home=True), "away": note(before=2, at_home=False)})
    of = inp(home=HOME, away=AWAY, facts=the_facts(c))
    assert texts(un.calendar_told(of)["es"]) == ["Es el tercer partido de los dos equipos en una semana.",
                                                f"Es el tercer partido seguido de {HOME} como local y de {AWAY} como visitante."]
    told = un.side_told(of)
    assert texts(told["home"]["es"]) == [f"Es el tercer partido de {HOME} en una semana.", f"Es el tercer partido seguido de {HOME} como local."]
    assert texts(told["away"]["es"]) == [f"Es el tercer partido de {AWAY} en una semana.",
                                         f"Es el tercer partido seguido de {AWAY} como visitante."]
    assert texts(told["away"]["en"]) == [f"It is the third match in a week for {AWAY}.",
                                         f"It is the third match in a row as the away side for {AWAY}."]


def test_a_chronicle_with_no_paragraph_for_each_side_keeps_the_calendar_in_its_lead() -> None:
    of = inp(home=HOME, away=AWAY, facts=the_facts(everything()))
    assert texts(un.calendar_told(of)["es"]) == [REST, ROTATION, NEXT], "three at most, and never the record"
    assert un.sides_apart(of, un.SECTIONS) is True
    assert un.sides_apart(of, ("lead", "body")) is False, "the paragraph chronicle"
    without = inp(home=HOME, away=AWAY, facts=the_facts(everything()), caps={k: v for k, v in CAPS.items() if k != "away"})
    assert un.sides_apart(without, un.SECTIONS) is False, "one side with no paragraph: the lead tells the calendar whole"
    assert texts(un.code_told(without, sides_apart=un.sides_apart(without, un.SECTIONS))["es"])[-3:] == [REST, ROTATION, NEXT]
    assert texts(un.code_told(of, sides_apart=True)["es"]) == [REST]


def renamed(c: dict[str, Any]) -> tuple[story.Fact, ...]:
    """The facts of ``everything`` for the two sides of the shared good chronicle."""
    swap = {HOME: MU, AWAY: LIV}
    return tuple(story.Fact(f.ref, f.section, f.code, {k: swap.get(v, v) if isinstance(v, str) else v for k, v in f.params.items()})
                 for f in the_facts(c))


def test_a_chronicle_ends_each_sides_paragraph_with_the_codes_own_and_keeps_them_apart_from_the_models() -> None:
    extra = renamed(everything())
    verdict = un.validate(un.NarrativeOut.model_validate(good()), inp(facts=(*FACTS, *extra)))
    assert verdict.ok and verdict.content is not None, verdict.problems
    plain = un.validate(un.NarrativeOut.model_validate(good()), inp())
    assert plain.content is not None
    for lang in ("es", "en"):
        by_key = {sec["key"]: sec["sentences"] for sec in verdict.content[lang]}
        before = {sec["key"]: sec["sentences"] for sec in plain.content[lang]}
        assert [x.get("by") for x in by_key["home"]] == [None] * 3 + [un.BY_CODE] * 3, "after the model's own, the code's three"
        assert [x.get("by") for x in by_key["away"]] == [None] * 2 + [un.BY_CODE] * 2
        assert by_key["home"][:3] == before["home"] and by_key["away"][:2] == before["away"], "the model's sentences are untouched"
        assert [x.get("by") for x in by_key["summary"]][len(before["summary"]):] == [un.BY_CODE], "the rest of the two sides, in the lead"
        assert by_key["h2h"] == before["h2h"] and by_key["risks"] == before["risks"]
    home = [x["text"] for x in {sec["key"]: sec["sentences"] for sec in verdict.content["es"]}["home"]][3:]
    assert home == [x.replace(HOME, MU).replace(AWAY, LIV) for x in (RECORD_HOME, ROTATION, NEXT)]
    lead = {sec["key"]: sec["sentences"] for sec in verdict.content["es"]}["summary"][-1]["text"]
    assert lead == REST.replace(HOME, MU).replace(AWAY, LIV)
    # read back as the answer it was, the code's sentences are left out of every paragraph
    again = un._stored_out(verdict.content)
    assert again is not None and again.es.home == un.NarrativeOut.model_validate(good()).es.home
    assert again.es.away == un.NarrativeOut.model_validate(good()).es.away
    # and checked again with the same facts it stands the same: nothing is written twice
    twice = un.validate(again, inp(facts=(*FACTS, *extra)))
    assert twice.content == verdict.content


def test_they_are_facts_only_the_code_tells() -> None:
    for code in (story.RECORD_CODE, story.FORMATION_CODE, story.CALENDAR_ROTATION_CODE):
        assert code in story.CODE_ONLY and code in un.NOT_SENT
    assert "table_record" in views.CODE_BLOCKS and "table_record" in reading.PACKET_BLOCKS
    assert "table_record" not in views.model_view({"table_record": {}, "schedule": {}})
    c = everything()
    whole, bare = story.story_facts(c, [], []), story.story_facts(content(), [], [])
    assert {story.RECORD_CODE, story.FORMATION_CODE, story.CALENDAR_ROTATION_CODE} <= {f.code for f in whole.facts}
    assert whole.unranked == bare.unranked, "the story a model is sent is the same with them and without"
    assert whole.hash != bare.hash and dict(whole.caps) == dict(bare.caps), "and no paragraph is longer for them"


def test_every_sentence_is_free_of_the_words_no_chronicle_may_say_and_says_the_same_numbers_in_both_languages() -> None:
    seen = 0
    cases: list[story.Fact] = []
    for third, first, last in (("top", 1, 6), ("middle", 7, 14), ("bottom", 15, 20)):
        for w, d, lo in ((5, 0, 0), (0, 0, 5), (1, 1, 4), (2, 3, 1), (0, 6, 0)):
            for own in (False, True):
                cases += story.record_facts(block(home=record(third, first, last, wins=w, draws=d, losses=lo, own=own)))
    histories: tuple[dict[str, Any], ...] = ({}, {"short": 5, "kept_short": 20, "longer": 5, "kept_longer": 40},
                                            {"short": 30, "kept_short": 99})
    for rest in (1.0, 2.6, 4.0):
        for history in histories:
            cases += [f for f in story.calendar_facts(with_rotation(rest, **history)) if f.code == story.CALENDAR_ROTATION_CODE]
    cases += story.formation_facts(tactics(home=forms(), away=forms(10, "4-4-2", 8, "5-3-2")))
    for label in ("Round of 16", "Final", "League Stage - 6", None):
        c = content(notes={"home": note(at_home=True, ahead={**nxt(2.0), "round": label, "league": 2, "season": 2026})})
        cases += [f for f in story.calendar_facts(c) if f.code == story.CALENDAR_NEXT_CODE]
    for fact in cases:
        written = un._calendar_written([fact], apart=True)[fact.code]
        assert len(written) == 1, fact
        es, en, refs = written[0]
        seen += 1
        assert refs == [fact.ref]
        for lang, text in (("es", es), ("en", en)):
            assert un.FORBIDDEN[lang].search(un.fold(text)) is None, text
            assert text.endswith(".") and "  " not in text and "None" not in text, text
        # «octavos de final» is "round of 16": the name of a round, not a figure
        digits = [sorted(re.findall(r"\d+", t.replace(",", ".").replace("round of 16", ""))) for t in (es, en)]
        assert digits[0] == digits[1], (es, en)
    assert seen > 40


def test_the_shared_chronicle_is_not_changed_by_the_tests() -> None:
    assert copy.deepcopy(good()) == good()
