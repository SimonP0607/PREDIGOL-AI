"""The morning message says which day each figure is of (IA-565, ``exa-cuts-v3``).

The owner, 26-dec-2026: «me llegó esta notificación del bot y dice 9 partidos cuando hay más de 130 en el día, ¿qué pasó?». The message was
the account of Christmas day, sent the morning after under a title that said «del día», and its last line was the 137 matches of the day
that had just begun. No figure was wrong; none said its day."""

from __future__ import annotations

import dataclasses
import re
from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal

from fbi.ai import exa_cuts as ec

from .test_exa_cuts_ia402 import line

CHRISTMAS, BOXING = date(2026, 12, 25), date(2026, 12, 26)
MONTH = ec.MonthView(Decimal("89.35"), Decimal("98.09"), Decimal(200), Decimal("42.22"), Decimal(100), {"A": 35, "B": 99, "C": 3, "D": 0},
                     today=BOXING)
LATE = dataclasses.replace(line(1, 12, "tope de partidos"), competition="Pro League", home="Al-Jazira", away="Al-Dhafra",
                           kickoff_at=datetime(2026, 12, 25, 12, 50, tzinfo=UTC))
OWNERS = ec.DayReport(CHRISTMAS, 9, 9, (), 0, 0, Decimal("0.68"), refreshed=7, no_refresh=(LATE,), month=MONTH, today=BOXING)
"""The message of 26-dec-2026 as the register had it: 9 matches with a price on Christmas day, 137 on Boxing day."""


def test_the_message_the_owner_misread_now_says_yesterday_and_today_apart() -> None:
    assert ec.text_day(OWNERS).split("\n") == [
        "AYER, 25-12-2026 (día de Bogotá) · investigación web",
        "Ayer hubo 9 partidos con cuota.",
        "1) Investigación de la mañana: 9 de 9. Sin ella por presupuesto o tope: 0 · sin pasada: 0 · otros motivos: 0.",
        "2) Búsqueda antes del partido, la que actualiza las noticias: 7 la tuvieron · 1 se quedó sin ella por presupuesto o tope.",
        "Exa gastó US$ 0,68 ayer.",
        "Ningún partido se quedó sin su investigación de la mañana por presupuesto.",
        "Presupuesto del mes · Claude: US$ 89,35 de 200,00; al ritmo del calendario cerraría en unos US$ 98,09. Exa: US$ 42,22 de 100,00.",
        "",
        "HOY, 26-12-2026: 137 partidos · nivel A 35 · B 99 · C 3 · D 0. Lo que se investigue hoy se cuenta en el informe de mañana.",
        "",
        "De ayer, investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:",
        "· Pro League: Al-Jazira - Al-Dhafra (07:50, nivel A, tope de partidos)",
    ]
    assert ec.DAY_TITLE == "Investigación web de ayer" and ec.VERSION == "exa-cuts-v3"


def test_no_figure_moved_only_the_day_each_one_is_of_is_said() -> None:
    """The same report without its day (a reading made by hand, any other day) keeps the words of before: the counts are the same."""
    before = ec.text_day(dataclasses.replace(OWNERS, today=None, month=dataclasses.replace(MONTH, today=None)))
    assert before.startswith("Investigación web del 25-12-2026 (día de Bogotá)\nPartidos con cuota: 9.\n1) Investigación de la mañana: 9 de 9.")
    assert "Exa gastó US$ 0,68 ese día." in before and "\nHoy: 137 partidos · nivel A 35 · B 99 · C 3 · D 0." in before
    assert "\n\nInvestigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:\n· Pro League" in before
    numbers = re.compile(r"\d+(?:,\d+)?")
    assert Counter(numbers.findall(ec.text_day(OWNERS))) == Counter(numbers.findall(before)) + Counter(["26", "12", "2026"]), \
        "every number of before, and the date of today"


def test_it_says_yesterday_only_the_morning_after() -> None:
    assert OWNERS.of_yesterday
    for today in (None, CHRISTMAS, date(2026, 12, 27), date(2026, 12, 24)):
        r = dataclasses.replace(OWNERS, today=today)
        assert not r.of_yesterday and ec.text_day(r).startswith("Investigación web del 25-12-2026 (día de Bogotá)"), today
        assert "ayer" not in ec.text_day(r).lower().replace("de mañana", "")


def test_one_match_is_said_in_the_singular_and_the_two_lists_say_whose_day_they_are() -> None:
    one = dataclasses.replace(OWNERS, with_market=1, searched=0, cut=(line(2, 23),), refreshed=1, no_refresh=(LATE, LATE))
    text = ec.text_day(one)
    assert "Ayer hubo 1 partido con cuota." in text and "1 la tuvo · 2 se quedaron sin ella" in text
    assert "\n\nDe ayer, sin ninguna investigación, por presupuesto o tope:\n· Primera A: Local 2 - Visita 2" in text
    assert text.index("HOY, 26-12-2026") < text.index("De ayer, sin ninguna"), "today is in the head: the channel never cuts it"
    none = dataclasses.replace(OWNERS, month=dataclasses.replace(MONTH, levels={}))
    assert "HOY" not in ec.text_day(none), "a day ahead with no match says nothing of it"
    bare = dataclasses.replace(OWNERS, month=None, no_refresh=())
    assert ec.text_day(bare).endswith("Ningún partido se quedó sin su investigación de la mañana por presupuesto.")


def test_a_long_day_still_fits_one_message_with_today_before_the_lists() -> None:
    many = dataclasses.replace(OWNERS, with_market=120, searched=70, cut=tuple(line(n, 23) for n in range(45)),
                               no_refresh=tuple(line(n, 20, "tope de partidos") for n in range(100, 110)))
    text = ec.text_day(many)
    assert len(text) < 4096 and sum(1 for x in text.splitlines() if x.startswith("· ")) == ec.MAX_LINES
    assert text.index("HOY, 26-12-2026") < text.index("De ayer, sin ninguna") < text.index("De ayer, investigados")
    assert text.endswith("De ayer, investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:\n… y 10 más.")
