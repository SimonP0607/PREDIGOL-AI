"""What there was of each thing the page had told (IA-704, ``fbi.api.services.aftermath.seen``): the figures a match has of it beside what is usually seen, and never why."""

from __future__ import annotations

import itertools
import re
from typing import Any

import pytest

from fbi.api.services.aftermath import say
from fbi.api.services.aftermath import surprise as sp
from fbi.api.services.aftermath.seen import TOLD, WHEN, WHOLE, seen

TEAMS = {"home": "Puerto Azul", "away": "Costa Verde"}


def match(home: int, away: int, *, events: list[dict[str, Any]] | None = None, **figures: Any) -> dict[str, Any]:
    """``figures``: of each, the pair of the two sides."""
    return {"result": {"home": home, "away": away}, "events": [] if events is None else events, "stats": [{"key": k, "home": a, "away": b} for k, (a, b) in figures.items()]}


def event(kind: str, side: str, minute: int = 30) -> dict[str, Any]:
    return {"kind": kind, "side": side, "minute": minute}


def told(market: str, outcome: str, h: dict[str, Any]) -> tuple[str | None, str | None]:
    there, usual = seen({"market": market, "outcome": outcome}, h, TEAMS)
    return None if there is None else there[0], None if usual is None else usual[0]


# ── the goals ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("score", "xg", "close"), [
    ((0, 0), (1.9, 1.01), ", y no entró ninguno."),
    ((1, 0), (1.9, 1.01), ": entraron unos dos menos de los que daban."),
    ((1, 1), (1.9, 1.01), ": entraron más o menos los que daban."),
    ((2, 2), (1.47, 0.66), ": entraron unos dos más de los que daban."),
    ((2, 1), (1.2, 0.8), ": entró uno más de los que daban."),
    ((1, 1), (2.2, 0.8), ": entró uno menos de los que daban."),
])
def test_the_goals_go_beside_what_the_chances_were_worth(score: tuple[int, int], xg: tuple[float, float], close: str) -> None:
    there, _ = told("OU", "over", match(*score, xg=xg, on_target=(6, 3)))
    total = f"{sum(xg):.2f}".replace(".", ",")
    assert there == f"Las ocasiones daban para {total} goles entre los dos, con 9 tiros al arco{close}"


def test_an_own_goal_is_nobodys_chance() -> None:
    one = match(1, 2, xg=(2.1, 0.9), on_target=(5, 3), events=[event("goal", "home"), event("goal", "away"), event("own_goal", "away", 70)])
    assert told("OU", "over", one)[0] == "Las ocasiones daban para 3,00 goles entre los dos, con 8 tiros al arco: entró uno menos de los que daban. Además hubo un autogol."
    only = match(0, 1, xg=(0.7, 0.5), on_target=(2, 1), events=[event("own_goal", "away")])
    assert told("OU", "under", only)[0] == "Las ocasiones daban para 1,20 goles entre los dos, con 3 tiros al arco. El único gol fue un autogol."
    extra = match(1, 1, xg=(0.7, 0.5), on_target=(2, 1), events=[event("own_goal", "away", 104)])
    assert "autogol" not in str(told("OU", "under", extra)[0]), "what comes after the ninety minutes is not of the line"


def test_without_the_chances_there_are_the_shots_on_target_and_without_both_nothing() -> None:
    there, usual = told("OU", "over", match(3, 1, on_target=(6, 3), xg=(1.2, None)))
    assert there == "Hubo 9 tiros al arco entre los dos." and usual is not None and "ocasiones" not in usual and "hay 10,9 tiros al arco; cuando no, 8,0" in usual
    assert told("OU", "over", match(0, 0, on_target=(1, 0)))[0] == "Hubo un solo tiro al arco entre los dos."
    for market, outcome in (("OU", "over"), ("BTTS", "yes"), ("1X2", "home"), ("corners", "over"), ("cards", "under")):
        assert told(market, outcome, match(1, 1)) == (None, None), "a league whose matches nobody measures"
    assert told("goals_1h", "under", match(1, 1, xg=(1.0, 1.0), on_target=(3, 3))) == (None, None), "nobody gives the chances of each half"


def test_a_match_that_went_on_has_the_figures_of_all_of_it_and_they_say_so() -> None:
    """The page had told the ninety minutes, and nobody gives the chances without the extra time: there is no «entraron» nor anything usual to set them against."""
    h = match(1, 1, xg=(2.1, 1.4), on_target=(8, 5), shots=(20, 11), fouls=(16, 15))
    h["result"]["final"] = {"home": 2, "away": 1}
    assert told("OU", "over", h) == (f"Las ocasiones daban para 3,50 goles entre los dos, con 13 tiros al arco. {WHOLE[0]}", None)
    assert told("corners", "over", h) == (f"Hubo 31 tiros entre los dos. {WHOLE[0]}", None) and told("BTTS", "yes", h) == (None, None)


def test_a_match_the_ninety_minutes_did_not_settle_says_how_it_ended_beside_who_the_page_saw_winning() -> None:
    """Kashima took the Emperor's Cup on penalties on 1 January 2027, and its account said «Gana Kashima · no · empataron» and nothing else (IA-710)."""
    final = match(0, 0)
    final["result"] |= {"final": {"home": 0, "away": 0}, "shootout": {"home": 4, "away": 3}}
    assert told("1X2", "home", final) == ("Después, Puerto Azul ganó en los penaltis, 4-3.", None)
    assert seen({"market": "1X2", "outcome": "home"}, final, TEAMS)[0] == ("Después, Puerto Azul ganó en los penaltis, 4-3.", "Puerto Azul then won on penalties, 4-3.")
    assert told("OU", "under", final) == (None, None) and told("BTTS", "yes", final) == (None, None), "it is told once, beside who wins"
    measured = match(1, 1, xg=(2.1, 1.4))
    measured["result"] |= {"final": {"home": 1, "away": 2}}
    there, usual = told("1X2", "home", measured)
    assert there is not None and usual is None
    assert there.startswith("Con el tiempo extra quedó 1-2. ") and there.endswith(WHOLE[0]), "of the extra time the score: in a second leg it does not say who goes through"
    straight = match(1, 1, xg=(2.1, 1.4))  # no extra time was played: the figures are of the ninety minutes, and they are set beside the usual ones
    straight["result"] |= {"shootout": {"home": 2, "away": 4}}
    there, usual = told("1X2", "home", straight)
    assert there is not None and there.startswith("Después, Costa Verde ganó en los penaltis, 4-2. Las ocasiones de Puerto Azul") and WHOLE[0] not in there and usual is not None


def test_what_was_found_is_of_the_ninety_minutes_when_the_match_went_on() -> None:
    went_on = {m: say.was(m, found, TEAMS, went_on=True) for m, found in (("1X2", "draw"), ("BTTS", "no"), ("OU", 0), ("goals_1h", 0), ("corners", 9), ("cards", 4))}
    assert went_on["1X2"] == ("empataron en los 90 minutos", "it was a draw in the 90 minutes")
    assert went_on["BTTS"][0] == "no marcaron los dos en los 90 minutos" and went_on["OU"][0] == "ningún gol en los 90 minutos"
    assert went_on["goals_1h"][0] == "ningún gol antes del descanso" and went_on["corners"][0] == "9 córners" and went_on["cards"][0] == "4 tarjetas"
    assert say.was("1X2", "away", TEAMS) == ("ganó Costa Verde", "Costa Verde won")


def test_a_match_nobody_measured_is_not_one_where_nothing_happened() -> None:
    empty = match(2, 1, xg=(0.0, 0.0), on_target=(0, 0), shots=(0, 0), fouls=(0, 0))
    assert all(told(m, o, empty) == (None, None) for m, o in (("OU", "over"), ("BTTS", "yes"), ("1X2", "home"), ("corners", "over"), ("cards", "over")))
    assert told("OU", "under", match(0, 0, on_target=(0, 0)))[0] == "No hubo tiros al arco."


# ── who scores ────────────────────────────────────────────────────────────────

def test_of_who_scores_it_tells_the_side_that_did_not_or_the_one_with_fewer_chances() -> None:
    figures: dict[str, Any] = {"xg": (1.16, 0.4), "on_target": (5, 1)}
    assert told("BTTS", "yes", match(0, 1, **figures))[0] == "Puerto Azul no marcó, con 5 tiros al arco y ocasiones para 1,16."
    assert told("BTTS", "yes", match(0, 0, **figures))[0] == "Ninguno marcó: Puerto Azul, con 5 tiros al arco y ocasiones para 1,16; Costa Verde, con un tiro al arco y ocasiones para 0,40."
    assert told("BTTS", "no", match(1, 2, **figures))[0] == "Costa Verde, el que tuvo menos ocasiones, marcó dos goles, con un tiro al arco y ocasiones para 0,40."
    assert told("BTTS", "yes", match(2, 0, xg=(1.9, 0.1), on_target=(7, 0)))[0] == "Costa Verde no marcó, sin tiros al arco y con ocasiones para 0,10."
    assert told("BTTS", "yes", match(2, 0, xg=(1.9, 0.1)))[0] == "Costa Verde no marcó, con ocasiones para 0,10."
    assert told("BTTS", "yes", match(2, 0, on_target=(7, 0)))[0] == "Costa Verde no marcó, sin tiros al arco."
    assert told("OU", "under", match(0, 0, xg=(0.3, 0.1), on_target=(0, 0)))[0] == "Las ocasiones daban para 0,40 goles entre los dos, sin tiros al arco, y no entró ninguno."
    own = match(1, 2, events=[event("own_goal", "away")], **figures)
    assert told("BTTS", "no", own)[0] == "Costa Verde, el que tuvo menos ocasiones, marcó un gol y sumó un autogol del rival, con un tiro al arco y ocasiones para 0,40."
    only = match(1, 1, events=[event("own_goal", "away")], **figures)
    assert told("BTTS", "no", only)[0] == "Costa Verde, el que tuvo menos ocasiones, sumó un autogol del rival, con un tiro al arco y ocasiones para 0,40."


def test_the_chances_of_each_go_beside_who_wins_the_expected_one_first() -> None:
    h = match(2, 2, xg=(1.47, 0.66), on_target=(4, 4))
    assert told("1X2", "home", h)[0] == "Las ocasiones de Puerto Azul daban para 1,47 goles y las de Costa Verde, para 0,66."
    assert told("1X2", "away", h)[0] == "Las ocasiones de Costa Verde daban para 0,66 goles y las de Puerto Azul, para 1,47."
    there, usual = told("1X2", "draw", h)
    assert there is not None and there.startswith("Las ocasiones de Puerto Azul") and usual is None, "of a draw seen as likelier nothing was measured"


# ── the corners and the cards ─────────────────────────────────────────────────

def test_the_corners_go_with_the_shots_and_the_cards_with_the_fouls() -> None:
    h = match(1, 1, shots=(14, 12), fouls=(9, 9), events=[event("red", "home", 88)])
    assert told("corners", "over", h)[0] == "Hubo 26 tiros entre los dos." and told("cards", "over", h)[0] == "Hubo 18 faltas entre los dos y una expulsión."
    nobody_listed = {**h, "events": None}
    there, usual = told("cards", "over", nobody_listed)
    assert there == "Hubo 18 faltas entre los dos." and usual is not None and "expulsión" not in usual, "a sending-off nobody could tell is not «none»"


# ── what is usually seen ──────────────────────────────────────────────────────

def test_what_is_usually_seen_is_what_was_measured_with_its_matches() -> None:
    _, usual = told("OU", "over", match(1, 0, xg=(1.0, 1.0), on_target=(3, 3)))
    assert usual == ("Cuando la página ve más probable que haya más de 2,5 goles y los hay, las ocasiones dan para 3,44 de promedio y hay 10,9 tiros al arco; cuando no, para 2,60 y 8,0 "
                     "(3.033 partidos).")
    _, cards = told("cards", "under", match(1, 0, fouls=(12, 12)))
    assert cards == ("Cuando la página ve más probable que las tarjetas no lleguen a la línea y se cumple, hay 23,5 faltas entre los dos de promedio y una expulsión en 13 de cada 100 "
                     "partidos; cuando no, 26,5 y en 35 (9.117 partidos).")


def test_every_figure_it_leans_on_was_measured_in_enough_matches_and_goes_the_way_it_is_told() -> None:
    kept = sp.rates()["seen"]
    assert {(m, side) for m, sides in kept.items() for side in sides} == set(WHEN)
    for market, sides in kept.items():
        for side, figures in sides.items():
            assert set(figures) == {name for name, *_ in TOLD[market]}
            for name, row in figures.items():
                assert min(row["came"][1], row["not"][1]) >= sp.LEAST_MATCHES, (market, side, name)
    more = {("OU", "over"): ("chances", "on_target"), ("BTTS", "yes"): ("chances", "on_target"), ("corners", "over"): ("shots",), ("cards", "over"): ("fouls", "sent_off"), ("1X2", "side"): ("own",)}
    for (market, side), names in more.items():
        assert all(kept[market][side][n]["came"][0] > kept[market][side][n]["not"][0] for n in names)
    fewer = {("OU", "under"): ("chances", "on_target"), ("BTTS", "no"): ("chances", "on_target"), ("corners", "under"): ("shots",), ("cards", "under"): ("fouls", "sent_off"), ("1X2", "side"): ("rival",)}
    for (market, side), names in fewer.items():
        assert all(kept[market][side][n]["came"][0] < kept[market][side][n]["not"][0] for n in names)


# ── no cause, whatever the match ──────────────────────────────────────────────

def test_no_sentence_says_why_nor_leaves_a_hole_whatever_the_match() -> None:
    figures = [{}, {"xg": (0.0, 0.0), "on_target": (0, 0), "shots": (0, 0), "fouls": (0, 0)}, {"xg": (1.0, 0.25)}, {"on_target": (1, 0), "shots": (1, 0), "fouls": (1, 1)},
               {"xg": (3.345, 0.98), "on_target": (11, 1), "shots": (22, 4), "fouls": (14, 17)}]
    lists = [None, [], [event("own_goal", "home")], [event("own_goal", "away"), event("own_goal", "home"), event("red", "away"), event("second_yellow", "home")]]
    things = [("1X2", o) for o in ("home", "draw", "away")] + [(m, o) for m in ("OU", "corners", "cards", "goals_1h") for o in ("over", "under")] + [("BTTS", "yes"), ("BTTS", "no")]
    asked = 0
    for (market, outcome), score, f, listed in itertools.product(things, [(0, 0), (1, 0), (1, 1), (1, 2), (6, 1)], figures, lists):
        own = {s: sum(1 for e in listed or () if e["kind"] == "own_goal" and e["side"] == s) for s in ("home", "away")}
        if own["home"] > score[0] or own["away"] > score[1]:
            continue
        there, usual = seen({"market": market, "outcome": outcome}, {**match(*score, **f), "events": listed}, TEAMS)
        assert there is not None or usual is None, "what is usual is never told alone"
        for pair in (there, usual):
            for text in pair or ():
                asked += 1
                assert not say.causal(text), text
                assert text.endswith(".") and text[0].isupper() and not re.search(r"None|nan|\{|\}|  |\.\.| ,|-\d", text), text
    assert asked > 1000
