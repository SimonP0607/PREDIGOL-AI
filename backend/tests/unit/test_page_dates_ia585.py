"""IA-585 (fifth axis, 8.2 «Procedencia y vigencia»): the date a page gives itself, and when it says the page is old whatever the search says. The heads are
written for the test in the forms the press writes them; none is a real page's."""

from __future__ import annotations

from datetime import date

import pytest

from fbi.news import page_dates as p

SEEN = date(2026, 12, 26)


@pytest.mark.parametrize(("head", "old"), [
    ("La figura, lesionada - Radio Ejemplo\n\n#### Deportes | 11 Feb\n\n# La figura, lesionada", date(2026, 2, 11)),
    ("# El presidente responde\n\n16:57, 22-ago\n\nEl presidente descartó la venta.", date(2026, 8, 22)),
    ("Soccer | Example News\n\n 30/11/26 | 11:55 am | Example League\n\n## A draw", date(2026, 11, 30)),
    ("Published August 6, 2026 | by A. Writer\n\nText", date(2026, 8, 6)),
    ("Mi 12. November 2026\n\nText", date(2026, 11, 12)),
    ("6 Ağustos 2026 Perşembe\n\nMetin", date(2026, 8, 6)),
    ("2025-12-26 10:00\n\nText", date(2025, 12, 26)),
])
def test_a_page_whose_own_date_line_is_old_is_old(head: str, old: date) -> None:
    assert p.old_by_its_own_date(head, seen=SEEN) == old


@pytest.mark.parametrize("head", [
    "", "Un texto sin ninguna fecha",
    "Fichaje\n\n24/12/2026 - 15:59 CET\n\nTexto", "Signing\n\nDec 24, 2026 09:30\n\nText", "Fichaje\n\nJue, 24 Dic 2026 2:27 pm", "26 Aral\u0131k 2026",
    "Published August 6, 2026\n\nhace 3 horas", "Injury news\n\n6 August 2026\n\nUpdated 20 minutes ago", "Notizia\n\n6 agosto 2026\n\n2 ore fa",
    # a date a sentence says is not the page's own, and a day still to come says nothing
    "On 6 August 2026 the club announced the new contract of its star, who stays until 2032 and says he is happy",
    "El 6 de agosto de 2026 firmó hasta 2032", "In vista della gara del 26 gennaio la squadra si allena senza il suo capitano, che resta in dubbio",
    "Sudamericano\n\nDel 4 al 22 de enero de 2027", "Torneo\n\n7 de febrero de 2027",
])
def test_a_near_date_a_sentence_or_no_date_make_no_page_old(head: str) -> None:
    assert p.old_by_its_own_date(head, seen=SEEN) is None


def test_the_order_of_the_numbers_is_read_every_way_it_can_be() -> None:
    assert p.old_by_its_own_date("Text\n\n12/25/2026\n", seen=SEEN) is None, "month first"
    assert p.old_by_its_own_date("長崎 vs 浦和\n\n26/12/19 13:00\n", seen=date(2026, 12, 19)) is None, "year first, in Japan"
    assert p.old_by_its_own_date("Text\n\n26/12/19\n", seen=date(2026, 12, 19)) == date(2019, 12, 26), "and nowhere else"
    assert p.old_by_its_own_date("2026年3月1日\n\n記事", seen=SEEN) == date(2026, 3, 1)
    assert p.old_by_its_own_date("Text\n\n31/02/2026\n", seen=SEEN) is None, "no such day"


def test_only_the_head_of_the_page_is_read() -> None:
    assert p.old_by_its_own_date("x" * p.HEAD + "\n\n30/11/26\n", seen=SEEN) is None
    assert p.old_by_its_own_date(None, seen=SEEN) is None
