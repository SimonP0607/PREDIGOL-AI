"""IA-542: what an Asian handicap needs is said in plain words for EVERY line of quarters, not only up to one goal and a half - the
first real pick the owner's preview showed with its whole justification (24-dic-2026) was a +2.25, told as «…con un hándicap asiático
de +2,25 goles». One rule (``handicap_rule``), checked here against the settlement itself."""

from __future__ import annotations

from decimal import Decimal

import pytest

from fbi.picks import settlement
from fbi.picks import why as c

LINES = [q / 4 for q in range(-16, 17)]


@pytest.mark.parametrize("line", LINES)
def test_the_rule_is_what_the_settlement_does_for_every_line_from_minus_four_to_four(line: float) -> None:
    rule = c.handicap_rule(line)
    assert rule is not None
    whole, short = rule
    for margin in range(-8, 9):
        for selection in ("Home", "Away"):
            mine, theirs = (margin, 0) if margin >= 0 else (0, -margin)
            home, away = (mine, theirs) if selection == "Home" else (theirs, mine)
            want = "WIN" if margin >= whole else (short.upper() if (margin == whole - 1 and short is not None) else "LOSS")
            assert settlement.market_outcome("AH", selection, Decimal(str(line)), home, away).name == want, (line, margin, selection)


@pytest.mark.parametrize("line", LINES)
def test_the_sentence_says_the_rule_and_only_the_rule(line: float) -> None:
    said = c.needs("AH", "Home", line, "Local", "Visitante")
    assert said is not None
    es, en = said
    whole, short = c.handicap_rule(line)  # type: ignore[misc]
    halves = {"half_win": ("sale a medias", "comes in by half"), "push": ("queda sin efecto", "is void"),
              "half_loss": ("se pierde la mitad", "half of it is lost")}
    for kind, (word_es, word_en) in halves.items():
        assert (word_es in es) == (kind == short) and (word_en in en) == (kind == short), (line, kind, es, en)
    assert es.startswith("La selección pide que Local ") and en.startswith("The selection needs Local ") and "{" not in es + en
    if whole >= 2:
        assert f"gane por {c._COUNT[0].get(whole, str(whole))} goles o más" in es
    elif whole == 1:
        assert " gane" in es and "goles o más" not in es
    elif whole == 0:
        assert " no pierda" in es and "por más de" not in es
    else:
        assert "no pierda por más de " in es


def test_the_lines_a_reader_meets_most() -> None:
    def es(line: float) -> str:
        return str(c.needs("AH", "Away", line, "Local", "Visitante")[0])  # type: ignore[index]

    assert es(2.25) == "La selección pide que Visitante no pierda por más de un gol; si pierde por dos, sale a medias."
    assert es(2.5) == "La selección pide que Visitante no pierda por más de dos goles."
    assert es(-1.75) == "La selección pide que Visitante gane por tres goles o más; si gana por dos, sale a medias."
    assert es(-3.75) == "La selección pide que Visitante gane por cinco goles o más; si gana por cuatro, sale a medias."
    assert es(0.5) == "La selección pide que Visitante no pierda: le vale ganar o empatar.", "half a goal is a result of the match"
    assert c.needs("AH", "Away", 2.25, "Local", "Visitante")[1] == (  # type: ignore[index]
        "The selection needs Visitante not to lose by more than one goal; if it loses by two, it comes in by half.")
    assert c.handicap_rule(0.3) is None and es(0.3) == "La selección es Visitante con un hándicap asiático de +0,3 goles."
    assert c.handicap_rule(2.25) == (-1, "half_win") and c.handicap_rule(-1.0) == (2, "push") and c.handicap_rule(1.5) == (-1, None)
