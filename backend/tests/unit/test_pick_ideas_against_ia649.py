"""IA-649: the sheet of a pick tells everything the page of its match says against it - its rival well ahead in the table, the meetings its rival won - and it moves
nothing of the method; a side is «superior» only with something of its own; and of the houses that pay the same the pick names the one Mercados does."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.api.contracts.intelligence.base import Missing
from fbi.market import in_force
from fbi.picks.ideas import answers, choose, grade, prices, reasons
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import HOME_BETTER

from .idea_matches import AT, absent, board_of, met, result, sheet_of

Change = Callable[[dict[str, Any]], None]
NAMES = ("Kilmarnock", "Falkirk")


def rival_down(c: dict[str, Any]) -> None:
    """30 Dec 2026: Falkirk took 3 of the last 18 points, lack four starters and make fewer chances than they allow; Kilmarnock have won 2 of their 10 matches at home."""
    c["form"]["away"] |= {"sequence": "LDDDLL", "ppg": 0.5}
    c["dossier"]["teams"]["away"]["streaks"] = {"unbeaten": 0, "winless": 6}
    c["dossier"]["teams"]["away"]["all"] |= {"xg_for": 1.52, "xg_against": 2.1}
    c["dossier"]["teams"]["home"]["all"] |= {"xg_for": 2.08, "xg_against": 1.51}
    c["absences"]["away"]["players"] = [absent(f"Titular {i}", player_id=10 + i, key=True) for i in range(4)]
    c["standings"]["home"] |= {"home_record": [2, 2, 6]}


def leaks(c: dict[str, Any]) -> None:
    """Kilmarnock allow the most goals of their table: their statistics say as much against them as their chances for them."""
    c["table_form"] = {"home": {"standout": {"metric": "goals_against", "end": "most", "value": 2.1, "next": 1.8, "total": 42, "n": 20, "teams": 12}}}


def well_below(c: dict[str, Any]) -> None:
    c["standings"]["home"] |= {"rank": 12, "points": 18, "played": 20}
    c["standings"]["away"] |= {"rank": 5, "points": 27, "played": 20}


def lost_the_four(c: dict[str, Any]) -> None:
    c["h2h"] = met((0, 3), (1, 5), (1, 2), (0, 1))


def of(*changes: Change, names: tuple[str, str] = NAMES) -> tuple[choose.Choice, dict[str, Any]]:
    sheet = sheet_of(*changes, names=names)
    board = board_of(*result(0.47, 0.25, 0.28, odds=(2.17, 3.8, 3.26)))
    choice = next(c for c in choose.decide(reasons.readings(sheet), sheet, board, at=AT) if c.idea.name == HOME_BETTER.name)
    return choice, answers.content(choice, sheet)


def told(kept: dict[str, Any], role: str, lang: str = "es") -> list[str]:
    return [t[lang] for t in kept["text"] if t["role"] == role]


def test_what_the_page_says_against_a_pick_is_told_with_it() -> None:
    choice, kept = of(rival_down, leaks, well_below, lost_the_four)
    assert choice.outcome == "pick"
    assert told(kept, "against") == ["En contra: Kilmarnock ganó solo 2 de sus 10 partidos en casa esta temporada; Falkirk es 5.º con 27 puntos y Kilmarnock, 12.º con 18; "
                                     "y Falkirk ganó los últimos 4 cruces entre los dos."]
    assert told(kept, "against", "en") == ["Against it: Kilmarnock won only 2 of their 10 matches at home this season; Falkirk are 5th with 27 points and Kilmarnock 12th with 18; "
                                           "and Falkirk won the last 4 meetings between the two."]
    fifth = next(a for a in kept["answers"] if a["key"] == "against")["es"]
    assert fifth[2:4] == ["Falkirk es 5.º con 27 puntos y Kilmarnock, 12.º con 18.", "Falkirk ganó los últimos 4 cruces entre los dos."]
    assert fifth[4:] == ["No encontramos nada en contra en el formato del torneo, lo que se juega cada uno y las noticias."], "what is told against it is not quiet"
    assert answers.unbacked(kept) == [] and 4 <= len(kept["text"]) <= 6


def test_it_moves_nothing_of_the_method() -> None:
    before, _ = of(rival_down, leaks)
    after, kept = of(rival_down, leaks, well_below, lost_the_four)
    for x in ("outcome", "strength", "evidence", "unmet"):
        assert getattr(after, x) == getattr(before, x), x
    assert (after.reading.layers_for, after.reading.layers_against) == (before.reading.layers_for, before.reading.layers_against)
    assert [s.code for s in after.reading.speaks_against] == [s.code for s in before.reading.speaks_against]
    assert [a["weight"] for a in kept["against"]][-2:] == [0, 0] and cat.VERSION == "ideas-v1", "the method is the registered one: this only says more of what it gives"


def test_what_was_told_and_not_weighed_is_not_graded() -> None:
    _, kept = of(rival_down, leaks, well_below, lost_the_four)
    graded = grade.grades(kept, grade.Played(2, 0))
    assert sorted(g.code for g in graded if g.speaks == "against") == ["ground_bad", "stands_out"]
    assert all(g.weight in (1, 2) for g in graded), "the table of the grades takes no other weight"
    assert [g.place for g in graded if g.speaks == "for"] == list(range(len(kept["reasons"]))), "and the place of each is the one it has in what is kept"


def test_a_side_is_the_better_one_only_with_something_of_its_own_and_not_under_its_rival() -> None:
    def in_form(c: dict[str, Any]) -> None:
        rival_down(c)
        c["form"]["home"] |= {"sequence": "WWDWWW", "ppg": 2.67}

    _, below = of(in_form, well_below)
    assert below["idea"]["es"] == "el partido favorece a Kilmarnock" and below["idea"]["en"] == "the match favours Kilmarnock"
    assert below["answers"][1]["es"][0] == "La idea es que el partido favorece a Kilmarnock, y se dice con «gana Kilmarnock»."
    _, better = of(in_form)
    assert better["idea"]["es"] == "Kilmarnock es superior" and better["answers"][1]["es"][0] == "La idea es que Kilmarnock es superior, y se dice con «gana Kilmarnock»."


def test_a_side_that_comes_badly_is_not_called_the_better_one() -> None:
    """IA-652: the pick of Crystal Palace - Bournemouth (30 Dec 2026) said «Vemos a Bournemouth superior» of a side with 1 point of the last 18, in the same page as its chronicle."""
    def comes(sequence: str, ppg: float) -> Callable[[dict[str, Any]], None]:
        def put(c: dict[str, Any]) -> None:
            c["form"]["home"] |= {"sequence": sequence, "ppg": ppg}
        return put

    choice, badly = of(rival_down, comes("LDLLLL", 0.17))
    assert choice.outcome == "pick" and "form_bad" in {s.code for s in choice.reading.speaks_against}, (choice.why_not, choice.reading)
    assert badly["idea"]["es"] == "el partido favorece a Kilmarnock" and told(badly, "idea")[0].startswith("La lectura del partido favorece a Kilmarnock: ")
    _, well = of(rival_down, comes("WWDWWW", 2.67))
    assert well["idea"]["es"] == "Kilmarnock es superior"


@pytest.mark.parametrize("fixture_id", [4242, 4243])
def test_nor_do_its_ways_of_saying_it_call_it_so(fixture_id: int) -> None:
    """The first sentence has two ways of being said, by the number of the match: one of them is «Vemos a Kilmarnock superior»."""
    choice, _ = of(rival_down, leaks, well_below)
    sheet = sheet_of(rival_down, leaks, well_below, names=NAMES)
    apart = reasons.told_apart(sheet, choice.reading)
    first = answers.justification(choice, sheet, [], [], fixture_id, None, apart)[0]
    assert first["es"].startswith("La lectura del partido favorece a Kilmarnock: ") and first["en"].startswith("The reading of the match favours Kilmarnock: ")


def test_the_fact_of_its_own_that_lets_it_be_given_is_told() -> None:
    """Its layer says as much against it as for it, so it was not among the reasons: the sheet named only what was wrong with the rival."""
    choice, kept = of(rival_down, leaks)
    assert choice.reading.of_its_own and "estadistica" not in choice.reading.layers_for
    assert [s.side for s in choice.reading.ordered()] == ["away"] * len(choice.reading.ordered()), "what it named before"
    assert [r["code"] for r in kept["reasons"]][:3] == ["form_bad", "absent", "chances_ahead"]
    assert "Kilmarnock crea ocasiones para 2,08 goles por partido y concede para 1,51; Falkirk, para 1,52 y 2,1" in told(kept, "reason")[1]


@pytest.mark.parametrize(("change", "codes"), [
    (lambda c: None, []),  # one place and one point apart
    (well_below, ["table_gap"]),
    (lambda c: c["standings"]["away"].update(rank=5, points=24, played=20) or c["standings"]["home"].update(rank=12, points=20, played=20), []),  # a point every five matches
    (lambda c: c["standings"]["away"].update(rank=9, points=27, played=20) or c["standings"]["home"].update(rank=11, points=18, played=20), []),  # two places
    (lambda c: c["standings"]["away"].update(rank=5, points=34, played=20) or c["standings"]["home"].update(rank=12, points=18, played=20), []),  # far apart: it is weighed already
    (lambda c: c.update(h2h=met((0, 1))), []),  # one meeting is not a record
    (lambda c: c.update(h2h=met((0, 1), (0, 2))), ["met_won"]),
    (lambda c: c.update(h2h=met((0, 1), (0, 0), (0, 2))), ["met_won"]),
    (lambda c: c.update(h2h=met((0, 1), (0, 0))), []),
    (lambda c: c.update(h2h=met((1, 0), (2, 0), (3, 1))), []),  # the side of the idea won them: it is not against it
    (lambda c: c.update(h2h=met((0, 3), (1, 5), (1, 2), (0, 1), (0, 2))), []),  # five: the method weighs them already
])
def test_when_it_is_told(change: Change, codes: list[str]) -> None:
    sheet = sheet_of(change, names=NAMES)
    reading = next(r for r in reasons.readings(sheet) if r.idea.name == HOME_BETTER.name)
    found = reasons.told_apart(sheet, reading)
    assert [s.code for s in found] == codes and all(s.weight == 0 and s.points == "away" for s in found)


def test_the_goals_and_the_counts_have_no_side_to_be_told_against() -> None:
    sheet = sheet_of(well_below, lost_the_four, names=NAMES)
    assert all(reasons.told_apart(sheet, r) == () for r in reasons.readings(sheet) if r.idea.side is None or r.idea.apart)


def test_an_inter_that_won_them_is_said_as_it_sounds() -> None:
    _, kept = of(rival_down, leaks, well_below, lost_the_four, names=("Lecce", "Inter"))
    assert told(kept, "against")[0].endswith("; e Inter ganó los últimos 4 cruces entre los dos.")


def test_of_the_houses_that_pay_the_same_the_pick_names_the_one_mercados_does(monkeypatch: pytest.MonkeyPatch) -> None:
    """«2,17 en Pinnacle» in the pick, and «Dafabet · 2,17» in the market sheet of the same match."""
    def quote(odds: str, name: str, i: int) -> Any:
        return SimpleNamespace(odds=Decimal(odds), bookmaker=name, bookmaker_id=i, selection="Home", line=Decimal(0), captured_at=AT - timedelta(minutes=9))

    nothing = Missing(missing_reason="sin_datos")
    name = ".".join(("result_1x2", "FT", "match"))
    market = SimpleNamespace(key=name, unit="1X2", state="evaluable",
                             selections=[SimpleNamespace(selection="Home", line=0.0, model=nothing, implied=nothing, figure_base=None)])
    monkeypatch.setattr(in_force, "key_of", lambda q: name)
    marks: Any = SimpleNamespace(markets=SimpleNamespace(items=[market]))
    found = prices.board_of([quote("2.17", "Pinnacle", 4), quote("2.17", "Dafabet", 9), quote("2.15", "Bet365", 8)], marks, asked_at=None).get("1X2", "Home")
    assert found is not None and (found.bookmaker, found.odds, found.second, found.books) == ("Dafabet", Decimal("2.17"), Decimal("2.17"), 3)
