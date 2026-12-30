"""IA-642: what a page expects of who plays is not told as confirmed. The sentences are of the news of 24 to 30 Dec 2026, read one by one."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from fbi.ai.evidence import WORDED_AS_EXPECTED, Row, classify
from fbi.ai.news_wording import expected

AT = datetime(2026, 12, 30, 12, tzinfo=UTC)
KO = datetime(2026, 12, 30, 20, tzinfo=UTC)

HOPED: tuple[tuple[str, str], ...] = (
    ("out", "Gravenberch es poco probable que juegue."),
    ("out", "Gravenberch probablemente volverá a quedar fuera."),
    ("out", "Se espera que Pedro Santos se pierda el partido por lesión."),
    ("out", "Mohamed Touré (hombro) no se espera que esté disponible para el Norwich."),
    ("out", "Dylan Lawlor estaba lesionado en la derrota ante Millwall y Lee Riley no espera que regrese para el partido contra Birmingham."),
    ("out", "Ceri Holland, probable baja ante Crystal Palace."),
    ("out", "Callum O'Hare está lesionado y no jugaría según la previa de The Leader."),
    ("out", "La alineación no confirmada lista a Ahanor como baja por lesión de isquiotibial."),
    ("out", "Tino Livramento sigue siendo la principal duda."),
    ("out", "A Bola: Barreiro recuperado, pero no debería jugar ante el Rio Ave."),
    ("out", "Según una predicción publicada el 24/12/2026, Andi Zeqiri estará ausente por lesión muscular."),
    ("available", "Según la vista previa de Premier League, Hugo Larsson se espera que regrese de lesión."),
    ("available", "Yoane Wissa podría volver a la convocatoria del Newcastle tras cumplir una sanción."),
    ("available", "Arbeloa dijo que espera que Emile Smith Rowe esté disponible, porque ha entrenado con el equipo en los últimos días."),
    ("starts", "Diogo Costa podría volver al arco del Porto."),
    ("starts", "Doron Leidner jugaría como lateral izquierdo en el once probable."),
    ("starts", "Hakon Valdimarsson aparece como titular previsto en portería del Brentford."),
    ("starts", "Julio Soler probablemente sustituirá a Truffert en la defensa."),
    ("starts", "Xavi Sintes es el principal candidato a titular en el centro de la defensa del Estoril."),
)
TOLD: tuple[tuple[str, str], ...] = (
    ("out", "Reece James sigue de baja y, según Xabi Alonso, se espera su regreso en el nuevo año."),
    ("out", "Will Mannion sigue de baja por lesión de gemelo y se espera que se pierda el partido."),
    ("out", "Ewen Jaouen es la única baja de larga duración del Newcastle y no se espera que vuelva hasta febrero."),
    ("out", "Sam Hughes se espera que esté de baja alrededor de cinco semanas."),
    ("out", "Nasser Djiga está fuera del partido, y Wolves espera que esté varias semanas sin jugar."),
    ("out", "Morgan Boyes apunta a volver en enero tras su problema de gemelo, por lo que no jugará este partido."),
    ("out", "Mateta está lesionado y fuera."),
    ("available", "Ronald Araujo está disponible tras cumplir su sanción y podría formar pareja de centrales con Jeremy Jacquet."),
    ("available", "Caspar Jander está disponible de nuevo tras la sanción, aunque podría no ser titular."),
    ("available", "Marvin Elimbi se ha recuperado y probablemente será utilizado en este partido."),
    ("available", "Tom Lawrence estará disponible para el partido y probablemente saldrá desde el banquillo."),
    ("out", "Según la alineación prevista, Schrijvers está sancionado por 1 partido de suspensión."),
    ("starts", "Gil Cohen comenzará como titular en lugar de Brian Karabali."),
    ("doubtful", "Van Dijk debería volver al equipo, aunque Iraola le ve muy cerca de regresar."),
    ("info", "El Glory debería mantener prácticamente el mismo once."),
)


@pytest.mark.parametrize(("assertion", "claim"), HOPED)
def test_what_is_hedged_of_him_is_expected(assertion: str, claim: str) -> None:
    assert expected(claim, assertion)


@pytest.mark.parametrize(("assertion", "claim"), TOLD)
def test_a_fact_stays_one_though_the_date_he_comes_back_is_a_guess(assertion: str, claim: str) -> None:
    assert not expected(claim, assertion)


def test_nothing_to_read_is_no_hedge() -> None:
    assert not expected(None, "out") and not expected("", "starts") and not expected("Podría llover.", None)


def row(i: int, *, guess: bool, tier: str = "media", published: datetime | None = None, origin: str = "web", domain: str | None = None, assertion: str = "out") -> Row:
    return Row(i, 1, 10, None, "bruno", "injury", origin, tier, domain or f"medio{i}.com", assertion, published, AT, "s:1", "RUMOR", {}, expected=guess)


def status(*rows: Row, reader: bool = True) -> tuple[str, str]:
    given: dict[str, Any] = {"failing": frozenset()} if reader else {}
    return classify(list(rows), kickoff=KO, at=AT, lineup_starters={}, absences_checked_at=None, **given)[1]


def test_two_outlets_that_only_expect_it_do_not_confirm_it() -> None:
    assert status(row(1, guess=False), row(2, guess=False))[0] == "CONFIRMED"
    assert status(row(1, guess=True), row(2, guess=True)) == ("PROBABLE", WORDED_AS_EXPECTED)
    assert status(row(1, guess=False), row(2, guess=True)) == ("PROBABLE", WORDED_AS_EXPECTED), "one tells it and the other expects it: one alone does not confirm it"
    assert status(row(1, guess=False), row(2, guess=False), row(3, guess=True))[0] == "CONFIRMED", "two of them tell it as a fact"


def test_the_club_itself_that_says_he_could_be_back_has_not_said_he_is() -> None:
    assert status(row(1, guess=False, tier="club", published=AT))[0] == "CONFIRMED"
    assert status(row(1, guess=True, tier="club", published=AT, assertion="available")) == ("PROBABLE", WORDED_AS_EXPECTED)


def test_it_only_lowers_and_what_a_review_reads_is_what_it_always_was() -> None:
    assert status(row(1, guess=True)) == status(row(1, guess=False)), "one outlet alone was probable already, with its own reason"
    assert status(row(1, guess=True), row(2, guess=True), reader=False)[0] == "CONFIRMED", "the status the reviews read is decided as before IA-554"
