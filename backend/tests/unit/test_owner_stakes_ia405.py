"""IA-405, and IA-722 since 1-jan-2027: the units of the picks (``stake-v2``) told to the owner beside one fixed unit (``fbi.ops.owner_stakes``, pure) and the worker job."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.contracts.intelligence.stakes import PARLAY_MAX_UNITS, STAKE_UNITS
from fbi.ops import owner_stakes as os_
from fbi.parlays.settlement_states import STATES
from fbi.picks.ideas import units
from fbi.picks.parlays import rules
from fbi.research import units_forward

AT = datetime(2027, 1, 11, 18, 10, tzinfo=UTC)  # Monday 11-jan, 13:10 in Bogotá
LESS = "\u2212"


def row(i: int, day: date, kind: str, unit: str, legs: list[tuple[str, str | None]], role: str = "CHAMPION") -> dict[str, Any]:
    odds = Decimal(1)
    for o, _ in legs:
        odds *= Decimal(o)
    return {"id": i, "day": day, "kind": kind, "odds": odds, "stake_units": Decimal(unit), "legs": [{"odds": o, "result": r, "calibrator_role": role} for o, r in legs]}


def pick(i: int, day: date, unit: str, odds: str, result: str | None) -> dict[str, Any]:
    return row(i, day, "pick", unit, [(odds, result)])


def test_the_steps_the_factors_and_the_sample_are_the_ones_of_their_owners() -> None:
    assert tuple(float(x) for x in os_.STEPS) == STAKE_UNITS and float(os_.PARLAY_MAX) == PARLAY_MAX_UNITS
    assert set(units.STEPS) <= set(STAKE_UNITS) and set(os_.FACTORS) == set(STATES)
    assert units_forward.SHARES_ASKED[0] == os_.MIN_LINES


def test_a_pick_and_a_parlay_return_by_their_legs() -> None:
    win, loss, push = os_.lines_of([pick(1, date(2027, 1, 5), "0.5", "1.80", "win"), pick(2, date(2027, 1, 5), "1", "2.00", "loss"),
                                    row(3, date(2027, 1, 5), "parlay", "0.25", [("1.50", "win"), ("2.00", "push")])])
    assert win.profit(Decimal(1)) == Decimal("0.80") and win.profit(win.units) == Decimal("0.400")
    assert loss.profit(Decimal(1)) == Decimal(-1)
    assert push.profit(Decimal("0.25")) == Decimal("0.1250"), "a pushed leg gives its stake back: 1,50 on 0,25"
    half = os_.lines_of([pick(4, date(2027, 1, 5), "1", "1.90", "half_win")])[0]
    assert half.profit(Decimal(1)) == Decimal("0.45")
    assert [x.in_steps for x in os_.lines_of([pick(5, date(2027, 1, 5), u, "1.9", None) for u in ("1", "0.5", "0.25", "0", "0.3", "1.5")])] == [True, True, True, True, False, False]


def test_the_totals_compare_one_fixed_unit_with_the_unit_of_each() -> None:
    lines = os_.lines_of([pick(1, date(2027, 1, 4), "0.5", "2.00", "win"), pick(2, date(2027, 1, 5), "1", "2.00", "loss"), pick(3, date(2027, 1, 6), "0", "1.90", "loss"),
                          pick(4, date(2027, 1, 7), "1", "2.00", None)])
    t = os_.Totals.of(lines)
    assert (t.lines, t.staked_fixed, t.profit_fixed) == (3, Decimal(3), Decimal(-1)), "one whose match is not over is not counted"
    assert (t.staked_variable, t.profit_variable) == (Decimal("1.5"), Decimal("-0.50"))
    assert (t.fall_fixed, t.fall_variable) == (Decimal(2), Decimal(1)), "from the high after the first"


@pytest.mark.parametrize(("results", "fall"), [([], "0"), (["1", "2"], "0"), (["-1", "-1", "3", "-1"], "2"), (["1", "-0.5", "0.2", "-1", "4"], "1.3")])
def test_the_most_that_was_lost_from_a_high(results: list[str], fall: str) -> None:
    assert os_.deepest(Decimal(x) for x in results) == Decimal(fall)


def test_the_report_says_the_week_the_whole_and_how_many_are_left() -> None:
    lines = os_.lines_of([pick(1, date(2027, 1, 2), "1", "1.90", "win"), pick(2, date(2027, 1, 3), "0.25", "2.10", "loss"), pick(3, date(2027, 1, 5), "0.5", "1.80", "win"),
                          pick(4, date(2027, 1, 9), "0", "1.70", "loss"), pick(5, date(2027, 1, 12), "0.5", "1.70", None)])
    title, text, counted = os_.report(lines, at=AT)
    assert (title, counted) == ("Tus picks, con su unidad", 4)
    assert text == ("Semana del 4 al 10 de enero: 2 terminados.\n"
                    "• Con su unidad: +0,4, con 0,5 puestas, +80 de cada 100.\n"
                    f"• A una unidad cada uno: {LESS}0,2, con 2 puestas, {LESS}10 de cada 100.\n"
                    "\n"
                    "Desde el 2 de enero: 4 terminados.\n"
                    "• Con su unidad: +1,05, con 1,75 puestas, +60 de cada 100.\n"
                    f"• A una unidad cada uno: {LESS}0,3, con 4 puestas, {LESS}7,5 de cada 100.\n"
                    "• Lo más que se ha caído: 0,25 con su unidad y 1,2 a una cada uno.\n"
                    "\n"
                    "Por unidad\n"
                    "• A 1: 1, 1 ganado.\n"
                    "• A 0,5: 1, 1 ganado.\n"
                    "• A 0,25: 1, 0 ganados.\n"
                    "• Sin lugar ese día: 1, 0 ganados.\n"
                    "\n"
                    "Es pronto para sacar conclusiones: faltan 396 picks terminados.\n"
                    "Solo lo ves tú, y no se mueve dinero.")


def parlay(i: int, day: date, size: str, unit: str, odds: str, result: str | None) -> dict[str, Any]:
    return {**row(i, day, "parlay", unit, [(odds, result)]), "size": size}


def test_the_parlays_are_told_apart_by_what_each_was_made_for_and_change_no_figure_of_the_picks() -> None:
    """IA-729. One of 200 is lost almost always: added to the rest it says nothing of any of them."""
    alone = [pick(1, date(2027, 1, 5), "1", "1.90", "win"), pick(2, date(2027, 1, 6), "0.5", "1.80", "loss")]
    day = date(2027, 1, 5)
    made = [parlay(3, day, "dos", "0.5", "2.05", "win"), parlay(4, day, "cinco", "0.25", "5.10", "loss"), parlay(5, day, "dos", "0.5", "1.95", "loss"),
            parlay(6, day, "doscientos", "0.25", "201.00", "loss"), parlay(7, day, "veinte", "0.25", "19.00", None)]
    _, before, counted = os_.report(os_.lines_of(alone), at=AT)
    _, text, same = os_.report(os_.lines_of([*alone, *made]), at=AT)
    assert counted == same == 2
    picks, foot = before.split("\n\nEs pronto")
    assert text == (f"{picks}\n"
                    "\n"
                    "Parlays de PrediGol, desde el 5 de enero: 4 terminados.\n"
                    f"• Con su unidad: {LESS}0,48, con 1,5 puestas, {LESS}31,7 de cada 100.\n"
                    f"• A una unidad cada uno: {LESS}1,95, con 4 puestas, {LESS}48,8 de cada 100.\n"
                    "\n"
                    "Parlays ganados\n"
                    "• De cuota 2: 1 de 2.\n"
                    "• De cuota 5: 0 de 1.\n"
                    "• De cuota 200: 0 de 1.\n"
                    "\n"
                    f"Es pronto{foot.replace('Solo lo ves', 'Los parlays tienen su propia prueba.' + chr(10) + 'Solo lo ves')}")
    assert list(os_.SIZES) == [s.name for s in rules.SIZES] and rules.MOST_UNITS == os_.PARLAY_MAX


def test_the_parlays_of_a_week_without_a_pick_are_told_too() -> None:
    _, text, counted = os_.report(os_.lines_of([parlay(1, date(2027, 1, 9), "dos", "0.5", "2.05", None)]), at=AT)
    assert counted == 0 and text.startswith("Parlays de PrediGol, desde el 9 de enero: ninguno terminado.\n\nEs pronto para sacar conclusiones: faltan 400 picks terminados.")


def test_the_report_of_a_week_with_nothing_over_and_of_none_at_all() -> None:
    _, text, counted = os_.report(os_.lines_of([pick(1, date(2027, 1, 9), "1", "1.90", None)]), at=AT)
    assert counted == 0 and text.startswith("Semana del 4 al 10 de enero: ninguno terminado.\n\nDesde el 9 de enero: ninguno terminado.\n\nEs pronto") and "faltan 400" in text
    assert os_.report([], at=AT) == ("Tus picks, con su unidad", "Todavía no hay ningún pick con unidad.\n\nSolo lo ves tú.", 0)
    assert os_.report(os_.lines_of([pick(1, date(2026, 12, 30), "1", "1.90", "win")]), at=datetime(2027, 1, 4, 13, 10, tzinfo=UTC))[1].startswith("Semana del 28 de diciembre al 3 de enero: 1 terminado.\n"
                                                                                                                                                 "• Con su unidad: +0,9, con 1 puesta, +90 de cada 100.")


def test_with_the_whole_sample_it_says_the_verdict_comes_apart_and_gives_none() -> None:
    lines = os_.lines_of([pick(i, date(2027, 1, 5), "0.5", "1.90", "win" if i % 2 else "loss") for i in range(os_.MIN_LINES)])
    assert "el veredicto te lo cuento aparte" in os_.report(lines, at=AT)[1]


def test_no_word_of_it_is_a_code() -> None:
    text = os_.report(os_.lines_of([pick(1, date(2027, 1, 9), "1", "1.90", "win")]), at=AT)[1]
    assert not [w for w in ("stake", "sombra", "C-17", "D8", "Kelly", "calibr", " u ", "liquidad") if w in text]


def test_the_week_before_is_the_bogota_monday_to_sunday() -> None:
    assert os_.week_before(AT) == (date(2027, 1, 4), date(2027, 1, 10))


def test_the_worker_job_sends_to_the_owners_chat_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    sent: list[tuple[str, str]] = []
    counted: list[int] = []

    class Channel:
        def send(self, title: str, body: str) -> None:
            sent.append((title, body))

        def close(self) -> None:
            return None

    class Conn:
        def __enter__(self) -> Conn:
            return self

        def __exit__(self, *a: object) -> None:
            return None

    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr(scheduler, "now", lambda: AT)
    monkeypatch.setattr(os_, "load", lambda conn, until: os_.lines_of([pick(1, date(2027, 1, 9), "1", "1.60", "win")]))
    monkeypatch.setattr("fbi.notify.service.channel_from_env", lambda: Channel())
    monkeypatch.setattr("fbi.ops.job_book.count", counted.append)
    scheduler._owner_stakes_now.__wrapped__()  # type: ignore[attr-defined]
    assert [t for t, _ in sent] == ["Tus picks, con su unidad"] and counted == [1]
