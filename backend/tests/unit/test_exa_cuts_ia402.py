"""IA-402: Exa's cuts as the owner reads them (``fbi.ai.exa_cuts``, its pure parts) and the two worker jobs that tell him."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from fbi.ai import coverage_registry
from fbi.ai import exa_cuts as ec

AT = datetime(2026, 12, 19, 20, 30, tzinfo=UTC)  # 15:30 in Bogotá, a Saturday
MORNING = datetime(2026, 12, 20, 5, 20, tzinfo=UTC)  # 00:20 in Bogotá


def line(n: int, hour: int, why: str = "sobre de Exa agotado", level: str = "A") -> ec.Line:
    return ec.Line(n, "Primera A", f"Local {n}", f"Visita {n}", datetime(2026, 12, 19, hour, 0, tzinfo=UTC), level, why)


def notice(reason: str = "day_cap", waiting: tuple[ec.Line, ...] = ()) -> ec.CutNotice:
    return ec.CutNotice(AT, reason, Decimal("6.20"), Decimal("6.20"), Decimal("100"), Decimal("41.35"), waiting)


def test_a_line_says_where_who_when_in_bogota_its_level_and_why() -> None:
    assert line(1, 23).text() == "· Primera A: Local 1 - Visita 1 (18:00, nivel A, sobre de Exa agotado)"


def test_the_money_reasons_are_the_registers_own_and_the_first_one_is_said() -> None:
    assert ec.money_reason(("pasada_sin_busqueda", "sin_cupo", "sobre_de_busquedas_agotado")) == "tope de partidos"
    assert ec.money_reason(("sin_pasada",)) is None and ec.money_reason(()) is None
    assert set(ec.MONEY) <= set(coverage_registry.REASONS) and ec.NO_PASS in coverage_registry.REASONS


def test_the_day_says_its_figures_the_estimate_and_the_matches_cut_by_kick_off() -> None:
    r = ec.DayReport(date(2026, 12, 19), 120, 80, (line(2, 1, "tope de partidos", "C"), line(1, 23)), 3, 1, Decimal("4.80"))
    text = ec.text_day(r)
    assert text.splitlines()[0] == "Investigación web del 19-12-2026 (día de Bogotá)"
    assert "Partidos con cuota: 120.\n1) Investigación de la mañana: 80 de 120. Sin ella por presupuesto o tope: 2 · sin pasada: 3 · otros motivos: 1." in text
    assert "Exa gastó US$ 4,80 ese día." in text
    assert "Un partido investigado costó unos US$ 0,060: cubrir los 2 que faltaron habría costado unos US$ 0,12 más." in text
    assert text.endswith("Sin ninguna investigación, por presupuesto o tope:\n· Primera A: Local 2 - Visita 2 (20:00, nivel C, tope de partidos)\n"
                         "· Primera A: Local 1 - Visita 1 (18:00, nivel A, sobre de Exa agotado)")


def test_a_day_without_cuts_says_so_and_a_day_without_searches_estimates_nothing() -> None:
    clean = ec.text_day(ec.DayReport(date(2026, 12, 19), 50, 50, (), 0, 0, Decimal(2)))
    assert clean.endswith("Ningún partido se quedó sin su investigación de la mañana por presupuesto.") and "Un partido investigado" not in clean
    nothing = ec.text_day(ec.DayReport(date(2026, 12, 19), 10, 0, (line(1, 23),), 0, 0, Decimal(0)))
    assert "Un partido investigado" not in nothing and nothing.endswith("(18:00, nivel A, sobre de Exa agotado)")


def test_a_long_list_names_the_first_forty_and_counts_the_rest() -> None:
    many = tuple(line(n, 23) for n in range(45))
    for text in (ec.text_day(ec.DayReport(date(2026, 12, 19), 60, 15, many, 0, 0, Decimal("1.5"))), ec.text_cut(notice(waiting=many))):
        assert sum(1 for x in text.splitlines() if x.startswith("· ")) == ec.MAX_LINES and text.endswith("… y 5 más.")
        assert len(text) < 4096, "one Telegram message"


def test_the_day_also_says_the_researched_matches_left_without_their_search_before_kick_off_ia440() -> None:
    """16-dec-2026: 48 of 49 researched and 1 cut, all the v1 message said; 23 of the 48 had no search before kick-off, 22 for Claude's budget."""
    late = (line(3, 18, "presupuesto de la pasada", "B"), line(4, 20, "cerca del límite"))
    r = ec.DayReport(date(2026, 12, 19), 49, 48, (line(1, 23, "cerca del límite", "C"),), 0, 0, Decimal("1.34"), refreshed=25, no_refresh=late)
    text = ec.text_day(r)
    assert "1) Investigación de la mañana: 48 de 49. Sin ella por presupuesto o tope: 1" in text
    assert ("\n2) Búsqueda antes del partido, la que actualiza las noticias: 25 la tuvieron · 2 se quedaron sin ella por presupuesto o tope."
            "\nExa gastó US$ 1,34 ese día.") in text
    assert text.count(ec.CLAUDE_NOTE) == 1 and text.index(ec.CLAUDE_NOTE) < text.index("Sin ninguna investigación, por presupuesto o tope:"), "in the head"
    assert text.endswith("Sin ninguna investigación, por presupuesto o tope:\n· Primera A: Local 1 - Visita 1 (18:00, nivel C, cerca del límite)\n\n"
                         "Investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:\n"
                         "· Primera A: Local 3 - Visita 3 (13:00, nivel B, presupuesto de la pasada)\n"
                         "· Primera A: Local 4 - Visita 4 (15:00, nivel A, cerca del límite)")
    only_late = ec.text_day(dataclasses.replace(r, cut=(), no_refresh=(line(4, 20, "tope de partidos"),)))
    assert "Ningún partido se quedó sin su investigación de la mañana por presupuesto.\n\nInvestigados por la mañana, pero sin actualizar" in only_late
    assert ec.CLAUDE_NOTE not in only_late, "the cap of the pass is not Claude's money"
    assert set(ec.CLAUDE) <= set(ec.MONEY.values()) and "sobre de Exa agotado" not in ec.CLAUDE and "tope de partidos" not in ec.CLAUDE


def test_both_lists_name_forty_matches_at_most_and_a_day_without_a_pass_before_kick_off_says_nothing_of_it_ia440() -> None:
    r = ec.DayReport(date(2026, 12, 19), 60, 50, tuple(line(n, 23) for n in range(38)), 0, 0, Decimal("1.5"), refreshed=5,
                     no_refresh=tuple(line(n, 23, "presupuesto de la pasada") for n in range(100, 105)))
    text = ec.text_day(r)
    assert sum(1 for x in text.splitlines() if x.startswith("· ")) == ec.MAX_LINES and text.endswith("… y 3 más.")
    assert len(text) < 4096, "one Telegram message"
    full = ec.text_day(dataclasses.replace(r, cut=tuple(line(n, 23) for n in range(45))))
    assert full.endswith("Investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:\n… y 5 más."), "counted, never lost"
    before = ec.text_day(ec.DayReport(date(2026, 12, 19), 50, 50, (), 0, 0, Decimal(2)))
    assert "antes del partido" not in before and ec.CLAUDE_NOTE not in before


def test_the_cut_says_which_envelope_closed_when_and_what_is_left_waiting() -> None:
    text = ec.text_cut(notice(waiting=(line(1, 23), line(2, 1))))
    assert text.splitlines()[:4] == ["Exa: se agotó el sobre de Exa de hoy a las 15:30 de Bogotá.",
                                     "Hoy: US$ 6,20 de un tope de US$ 6,20 · mes: US$ 41,35 de US$ 100,00.",
                                     "Hasta mañana no se investiga ningún partido más en la web.",
                                     "Partidos de hoy que quedan sin investigar: 2."]
    month = ec.text_cut(dataclasses.replace(notice(), reason="month_spent"))
    assert "el sobre de Exa del mes" in month and "Hasta el mes que viene" in month and month.endswith("sin investigar: 0.")


def test_yesterday_is_the_bogota_day_before() -> None:
    assert ec.yesterday(MORNING) == date(2026, 12, 19)
    assert ec.yesterday(datetime(2026, 12, 20, 4, 59, tzinfo=UTC)) == date(2026, 12, 18), "23:59 of the 19th in Bogotá"


class Channel:
    def __init__(self, sent: list[tuple[str, str]]) -> None:
        self.sent = sent

    def send(self, title: str, body: str) -> None:
        self.sent.append((title, body))

    def close(self) -> None:
        return None


class Conn:
    def __enter__(self) -> Conn:
        return self

    def __exit__(self, *a: object) -> None:
        return None


@pytest.fixture()
def worker(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[Any]]:
    from apps.worker import scheduler

    seen: dict[str, list[Any]] = {"sent": [], "counted": [], "skipped": []}
    monkeypatch.setattr(scheduler, "_connect", lambda: Conn())
    monkeypatch.setattr("fbi.notify.service.channel_from_env", lambda: Channel(seen["sent"]))
    monkeypatch.setattr("fbi.ops.job_book.count", seen["counted"].append)
    monkeypatch.setattr("fbi.ops.job_book.skip", seen["skipped"].append)
    # what the same job says of the competitions reads a database of its own: with one at hand (a session's), its message came between (IA-601)
    monkeypatch.setattr(scheduler, "_competition_watch_now", lambda: None)
    return seen


def test_the_cut_is_told_once_a_day_and_only_when_the_envelope_closed(worker: dict[str, list[Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    state: dict[str, Any] = {"told": False, "notice": None}
    monkeypatch.setattr(scheduler, "now", lambda: AT)
    monkeypatch.setattr(ec, "sent_today", lambda conn, job, day: state["told"] and job == ec.CUT_JOB and day == date(2026, 12, 19))
    monkeypatch.setattr(ec, "cut_notice", lambda conn, at, settings: state["notice"])
    run = scheduler._exa_cut_check_now.__wrapped__  # type: ignore[attr-defined]
    run()
    assert worker["sent"] == [] and worker["skipped"] == ["sobre abierto"] and worker["counted"] == []
    state["notice"] = notice(waiting=(line(1, 23),))
    run()
    assert [t for t, _ in worker["sent"]] == ["Exa: búsquedas cortadas"] and worker["counted"] == [1]
    assert "Local 1 - Visita 1" in worker["sent"][0][1]
    state["told"] = True
    run()
    assert len(worker["sent"]) == 1 and worker["skipped"][-1] == "ya avisado hoy", "once a day"


def test_the_day_report_goes_out_the_morning_after_for_the_bogota_day_before(worker: dict[str, list[Any]],
                                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    asked: list[date] = []

    def report(conn: Any, day: date, at: datetime) -> ec.DayReport:
        asked.append(day)
        return ec.DayReport(day, 3, 3, (), 0, 0, Decimal("0.09"))

    monkeypatch.setattr(scheduler, "now", lambda: MORNING)
    monkeypatch.setattr(ec, "day_report", report)
    scheduler._exa_day_report_now.__wrapped__()  # type: ignore[attr-defined]
    assert asked == [date(2026, 12, 19)]
    assert [t for t, _ in worker["sent"]] == ["Investigación web de ayer"] and worker["counted"] == [1], "IA-565: the title says the day"


def test_without_a_channel_nothing_is_counted_and_nothing_raises(worker: dict[str, list[Any]], monkeypatch: pytest.MonkeyPatch) -> None:
    from apps.worker import scheduler

    monkeypatch.setattr("fbi.notify.service.channel_from_env", lambda: None)
    monkeypatch.setattr(scheduler, "now", lambda: MORNING)
    monkeypatch.setattr(ec, "day_report", lambda conn, day, at: ec.DayReport(day, 0, 0, (), 0, 0, Decimal(0)))
    scheduler._exa_day_report_now.__wrapped__()  # type: ignore[attr-defined]
    assert worker["counted"] == [] and worker["sent"] == []


def test_a_light_day_gets_the_owners_daily_figure_while_the_month_has_room_ia480() -> None:
    """17-dec-2026: US$ 3.51 for the day with US$ 114 left for 15 days; nine matches lost their search before kick-off."""
    from fbi.ai import budget_v3 as b3

    floor: dict[str, Any] = {"target": Decimal("6.00"), "days_left": 15, "monthly": Decimal("185")}
    assert b3.light_day_floor(Decimal("3.5060"), available=Decimal("104.50"), projected=Decimal("140"), **floor) == Decimal("6.0000")
    assert b3.light_day_floor(Decimal("8.00"), available=Decimal("104.50"), projected=Decimal("140"), **floor) == Decimal("8.00"), "never lowers"
    assert b3.light_day_floor(Decimal("2.00"), available=Decimal("45.00"), projected=Decimal("140"), **floor) == Decimal("3.0000"), \
        "never above the average of what is left"
    assert b3.light_day_floor(Decimal("3.50"), available=Decimal("104.50"), projected=Decimal("176"), **floor) == Decimal("3.50"), \
        "the month projects past 95 % of the envelope: the share by load decides alone"
    assert b3.light_day_floor(Decimal("0"), available=Decimal("0"), projected=Decimal("10"), **floor) == Decimal("0")


def test_the_levels_whose_search_the_days_share_never_cuts_are_a_and_b_ia480() -> None:
    from fbi.ai import cycle

    assert frozenset({"A", "B"}) == cycle.PROTECTED_LEVELS


def test_a_match_is_as_important_as_the_clubs_that_play_it_ia480() -> None:
    """17-dec-2026: Real Ávila - Real Madrid (Copa del Rey) was level B and Benfica - Tondela (Taça de Portugal) level C."""
    from datetime import UTC, datetime

    from fbi.ai import day, research_order

    def match(league: int, tier: int | None, club: str | None, market: bool = True) -> day.DayFixture:
        return day.DayFixture(1, datetime(2026, 12, 17, 20, tzinfo=UTC), 1, "Copa", "X", tier, "H", "A", market, None, None, 0.0, False,
                              league, club)

    assert research_order.level_of(match(143, 3, "A")) == "A", "a club of a priority league makes its cup match level A"
    assert research_order.level_of(match(96, 3, "B")) == "B" and research_order.level_of(match(96, 3, None)) == "C"
    assert research_order.level_of(match(96, None, None, market=False)) == "D"
    assert research_order.level_of(match(39, 1, None)) == "A", "the competition's own level is kept"
    assert set(day.CLUB_A_EXTRA) == set(research_order.EXTRA_A) and 239 in day.CLUB_A_LEAGUES and 39 in day.CLUB_A_LEAGUES
    assert day.CLUB_LEVELS == {1: "A", 2: "B"}


def test_the_months_money_and_the_day_ahead_go_in_the_head_ia485() -> None:
    from dataclasses import replace
    from datetime import date
    from decimal import Decimal

    bare = ec.DayReport(date(2026, 12, 20), 118, 118, (), 0, 0, Decimal("2.16"))
    month = ec.MonthView(Decimal("85.93"), Decimal("108.05"), Decimal(200), Decimal("37.59"), Decimal(100), {"A": 15, "B": 7, "C": 1, "D": 3})
    text = ec.text_day(replace(bare, month=month))
    assert ("Presupuesto del mes · Claude: US$ 85,93 de 200,00; al ritmo del calendario cerraría en unos US$ 108,05. "
            "Exa: US$ 37,59 de 100,00.") in text
    assert "Hoy: 26 partidos · nivel A 15 · B 7 · C 1 · D 3." in text
    assert ec.text_day(bare) == "\n".join(line for line in text.split("\n") if not line.startswith(("Presupuesto del mes", "Hoy:")))
    over = ec.MonthView(Decimal(150), Decimal(213), Decimal(200), Decimal(60), Decimal(100), {})
    lines = over.text()
    assert len(lines) == 1 and "(POR ENCIMA del sobre)" in lines[0]


def test_the_sweeps_of_general_news_have_a_line_of_their_own_only_when_there_were_any() -> None:
    from fbi.news import sweep

    assert sweep.VERSION.startswith(ec.GENERAL_NEWS)
    bare = ec.DayReport(date(2026, 12, 29), 60, 60, (), 0, 0, Decimal("2.16"), today=date(2026, 12, 30))
    assert "Noticias generales" not in ec.text_day(bare)
    made = dataclasses.replace(bare, general=ec.GeneralNews(8, 0, Decimal("0.336")))
    assert "Noticias generales: 8 barridos ayer (US$ 0,34)." in ec.text_day(made)
    cut = dataclasses.replace(bare, general=ec.GeneralNews(1, 3, Decimal("0.042")))
    assert "Noticias generales: 1 barrido ayer (US$ 0,04); 3 no se hicieron por presupuesto, para guardar las búsquedas de los partidos." in ec.text_day(cut)
    assert ec.GeneralNews(0, 0, Decimal(0)).text("ayer") is None
