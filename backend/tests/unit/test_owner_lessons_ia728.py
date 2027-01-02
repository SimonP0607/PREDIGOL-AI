"""IA-728, what the owner's parlays teach: the several selections of a match are one bet, what chance leaves by itself is never a lesson, and of each one that fell by a single selection whether
there had been a sign of it."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.ops import owner_lessons as ol
from fbi.ops import owner_parlays as op

D = Decimal
DAY = datetime(2026, 12, 1, 20, tzinfo=UTC)
AT = datetime(2027, 1, 4, 13, 5, tzinfo=UTC)
"""A Monday: the week before is 28 December to 3 January."""


def leg(match: int, status: str = "WIN", *, market: str = "1X2", chosen: str = "Home", odds: str = "2.00", houses: float | None = 0.5, line: str = "0", **also: Any) -> ol.Leg:
    return ol.Leg(market, D(odds), status, match=match, selection=chosen, line=D(line), houses=houses, **also)


def parlay(n: int, *legs: ol.Leg, at: datetime = DAY, units: str | None = None) -> ol.Parlay:
    lost = any(x.status in ol.MISS for x in legs)
    return ol.Parlay(n, at, "LOST" if lost else "WON", D(units) if units is not None else D(-1) if lost else D(str(round(ol.paid(ol.Parlay(n, at, "WON", D(0), legs)), 4))), legs)


def many(n: int, *, came: float, houses: float = 0.5, seed: int = 3, **also: Any) -> list[ol.Parlay]:
    """Parlays of one selection, each of a match of its own."""
    rng = random.Random(seed)
    return [parlay(i, leg(i, "WIN" if rng.random() < came else "LOSS", houses=houses, **also)) for i in range(n)]


def test_the_several_of_a_match_are_one_bet_as_likely_as_the_houses_pay_it() -> None:
    of_one: dict[str, Any] = {"together": (1, 2), "factor": 0.8}
    p = parlay(1, leg(7, houses=0.5, **of_one), leg(7, houses=0.6, market="OU", chosen="Over", line="2.5", odds="1.60", **of_one), leg(8, houses=0.4, odds="2.40"))
    first, second = ol.bets(p)
    assert len(first.legs) == 2 and first.p == pytest.approx(0.5 * 0.6 / 0.8) and second.p == 0.4, "what goes together comes in more often than multiplying says"
    assert ol.paid(p) == pytest.approx(2.0 * 1.6 * 0.8 * 2.4 - 1) and ol.expected([p]) == pytest.approx(0.375 * 0.4)
    given_back = parlay(2, leg(7, "VOID", **of_one), leg(7, houses=0.6, market="OU", chosen="Over", line="2.5", odds="1.60", **of_one), leg(8, houses=0.4, odds="2.40"))
    assert [b.p for b in ol.bets(given_back)] == [0.6, 0.4] and ol.paid(given_back) == pytest.approx(1.6 * 2.4 - 1)
    both_missed = parlay(3, leg(7, "LOSS", **of_one), leg(7, "LOSS", market="OU", chosen="Over", line="2.5", **of_one), leg(8))
    assert [(a.id, x.match) for a, x in ol.alone([both_missed])] == [(3, 7)], "two selections of a match that fail together are one bet that fell"


def test_it_says_how_often_chance_alone_leaves_as_much() -> None:
    even = ol.luck(many(200, came=0.5))
    assert even is not None and 5 < even[1] < 95
    better, worse = ol.luck(many(200, came=0.75)), ol.luck(many(200, came=0.25))
    assert better is not None and worse is not None and better == (True, 0.0) and worse == (False, 0.0)
    assert ol.luck([]) is None and ol.luck(many(60, came=0.5)) == ol.luck(many(60, came=0.5)), "the same parlays give the same answer"


def test_a_selection_in_several_parlays_is_drawn_once() -> None:
    """Ten parlays with the same one are won or lost together: chance leaves plus ten or minus ten half of the times each, and never the middle."""
    same = [parlay(i, leg(1, "WIN")) for i in range(10)]
    told = ol.luck(same)
    assert told is not None and told[0] is True and told[1] == pytest.approx(50, abs=3)
    apart = ol.luck([parlay(i, leg(i, "WIN")) for i in range(10)])
    assert apart is not None and apart[1] < 1


def test_each_selection_is_counted_once_and_a_group_beside_what_the_houses_gave_it() -> None:
    ps = [parlay(1, leg(1, houses=0.6), leg(2, "LOSS", chosen="Away", houses=0.3)), parlay(2, leg(1, houses=0.9), leg(3, market="AH", chosen="Away", line="0.5", houses=0.55), at=DAY + timedelta(days=1))]
    each = ol.once(ps)
    assert [(x.match, x.houses) for x in each] == [(1, 0.6), (2, 0.3), (3, 0.55)], "as it was the first time he put it"
    assert {(g.name, g.hits, g.n, g.said) for g in ol.groups(each, ol.kind_of)} == {("gana el local", 1, 1, 0.6), ("gana el visitante", 0, 1, 0.3), ("hándicap asiático", 1, 1, 0.55)}
    assert ol.groups([leg(1, odds="1.29"), leg(2, odds="1.30")], lambda x: ol.band_of(x.odds))[0].n == 1


def test_what_chance_leaves_by_itself_is_not_a_lesson() -> None:
    def group(hits: int, n: int, name: str = "más goles") -> ol.Group:
        return ol.Group(name, hits, n, 0.55 * n, 0.55 * 0.45 * n)

    assert ol.away([group(8, 20)]) == [], "15 points under over twenty: until 2 January 2027 five were a lesson"
    assert [g.name for g in ol.away([group(40, 120)])] == ["más goles"] and ol.away([group(19, 19)]) == [], "nineteen are not looked at, whatever they say"
    close = group(54, 120)
    assert close.chance < 0.05 and ol.away([close]) == [close] and ol.away([close], [group(66, 120, str(i)) for i in range(9)]) == [], "looking at ten groups, one of them is like that by chance"


def failed(i: int, **signs: Any) -> ol.Parlay:
    return parlay(i, leg(1000 + i, "LOSS", **signs), leg(2000 + i))


def test_a_sign_seen_as_often_in_the_ones_that_came_in_is_no_sign() -> None:
    down: dict[str, Any] = {"houses": 0.5, "close": 0.45}
    alike = [failed(i, **(down if i % 5 == 0 else {})) for i in range(30)] + [parlay(100 + i, leg(5000 + i, **(down if i % 5 == 0 else {}))) for i in range(150)]
    found = {s.key: s for s in ol.signs(alike)}
    assert (found["casas"].failed, found["casas"].of_failed, found["casas"].came, found["casas"].of_came) == (6, 30, 30, 180) and ol.telling(list(found.values())) == []
    told = [failed(i, **(down if i % 2 == 0 else {})) for i in range(30)] + [parlay(100 + i, leg(5000 + i, **(down if i % 25 == 0 else {}))) for i in range(150)]
    assert [s.key for s in ol.telling(ol.signs(told))] == ["casas"]
    assert ol.telling(ol.signs(told[:8])) == [], "eight that fell by one are not asked"


@pytest.mark.parametrize(("known", "signs"), [
    ({"houses": 0.5, "close": 0.48}, ["casas"]), ({"houses": 0.5, "close": 0.49}, []), ({"houses": 0.5, "page": 0.47}, ["pagina"]), ({"houses": None, "close": 0.1, "page": 0.1}, []),
    ({"out_then": True, "out_later": True}, ["baja"]), ({"out_then": False, "out_later": True}, ["baja_despues"]), ({"out_then": None, "out_later": True}, []), ({}, [])])
def test_what_counts_as_a_sign(known: dict[str, Any], signs: list[str]) -> None:
    assert ol.signs_of(leg(1, **known)) == signs


def test_the_repeated_ones_take_several_parlays_with_them() -> None:
    same = leg(1, "LOSS")
    ps = [parlay(i, same, leg(10 + i)) for i in range(4)] + [parlay(20 + i, leg(2), leg(30 + i, "LOSS")) for i in range(3)] + [parlay(40, leg(3, "LOSS")), parlay(41, leg(3, "LOSS"))]
    assert ol.repeated(ps) == ol.Repeated(2, 1, 4), "in two parlays is not a habit"


def test_the_report_says_the_chance_the_signs_and_what_can_be_seen() -> None:
    down: dict[str, Any] = {"houses": 0.5, "close": 0.44, "name": "Gana Costa Verde"}
    ps = [*(failed(i) for i in range(12)), *(parlay(100 + i, leg(5000 + i), leg(6000 + i)) for i in range(4)),
          parlay(300, leg(1, "LOSS", odds="1.85", **down), leg(3001), leg(3002), leg(3003), at=datetime(2026, 12, 30, 20, tzinfo=UTC))]
    body = op.report(ps, at=AT).body
    assert "Las casas esperaban 4,1 ganados, y van 4. Si tienen razón, terminar así de " in body and " de cada 100 veces." in body
    assert "· 2: 4 de 16 (4,0 esperaban las casas), 0,00 u\n· 4: 0 de 1 (0,1 esperaban las casas), -1,00 u" in body
    assert "Selecciones acertadas, cada una una vez:\n· gana el local: 64 % de 36 (las casas decían 50 %)" in body and "Por cuota:\n· de 1,60 a 2,19: 64 % de 36 (las casas decían 50 %)" in body
    assert "Cayeron por una sola 13 de tus 13 perdidos. Las casas esperaban 8,3." in body
    assert "· las casas le bajaron 2 puntos o más antes de empezar: 1 de 13, y 0 de 23\n" in body and "de lo que da el azar: es la variabilidad normal." in body
    assert "Esta semana cayeron por una sola:\n· Gana Costa Verde a cuota 1,85, en uno de 4: las casas le bajaron 2 puntos o más antes de empezar." in body
    assert "Lo que se ve:\n· Ningún tipo de selección ni de cuota se aparta de las casas más de lo que da el azar." in body and body.endswith(op.FOOT)


def test_a_message_that_does_not_fit_loses_whole_blocks_and_never_its_foot() -> None:
    blocks = ["cabeza", "a" * 2000, "b" * 2000, op.FOOT]
    assert op._fit(list(blocks)) == "\n\n".join([blocks[0], blocks[1], op.FOOT]) and op._fit(["cabeza", op.FOOT]) == f"cabeza\n\n{op.FOOT}"


@pytest.mark.parametrize(("key", "family"), [
    ("1X2", "resultado (1X2)"), ("1X2_1H", "resultado (1X2)"), ("OU", "goles más/menos"), ("OU_HOME_2H", "goles más/menos"),
    ("BTTS", "ambos marcan"), ("DC", "doble oportunidad"), ("DNB_1H", "empate no apuesta"), ("CORNERS_1X2", "córners"),
    ("YELLOW_OU", "tarjetas"), ("CARDS_OU_AWAY", "tarjetas"), ("HTFT", "descanso/final"), ("PLAYER_GOALS", "otros mercados"),
])
def test_every_market_key_has_one_family(key: str, family: str) -> None:
    assert ol.family_of(key) == family


def test_the_price_bands_cover_every_price_once() -> None:
    assert [ol.band_of(D(x)) for x in ("1.01", "1.29", "1.30", "1.59", "1.60", "2.19", "2.20", "9.5")] == [
        "menos de 1,30", "menos de 1,30", "de 1,30 a 1,59", "de 1,30 a 1,59", "de 1,60 a 2,19", "de 1,60 a 2,19", "2,20 o más",
        "2,20 o más"]
    assert ol.band_of(None) is None
