"""The name a reader is seen by (SEG-044): the same rule for whoever signs up and for whoever changes it later."""

from __future__ import annotations

import pytest

from fbi.auth import names
from fbi.customer import pools


@pytest.mark.parametrize(("raw", "kept"), [
    ("Lucía", "Lucía"), ("  El  Tigre 9 ", "El Tigre 9"), ("Ñato-10", "Ñato-10"), ("J. Pérez", "J. Pérez"), ("Søren", "Søren"),
    ("Jose\u0301", "José"), ("los_del_barrio", "los_del_barrio"), ("x" * 24, "x" * 24), ("Ayudante", "Ayudante"),
    ("Laura M.", "Laura M."), ("D'Angelo", "D'Angelo"), ("O\u2019Connor", "O\u2019Connor"),
])
def test_a_name_like_anybodys_is_kept(raw: str, kept: str) -> None:
    assert names.clean(raw) == kept


@pytest.mark.parametrize("raw", [
    "", "  ", "yo", "x" * 25, ".punto", "guion-",
    "gana en bit.ly", "www.apuesta", "t.me", "escribe a@b.co", "https://x.y", "apuestas.club", "wa.me 57",  # a page
    "Nequi 3001234567", "300 123 45 67", "57-300-1234567",  # a mobile
    "PrediGol", "predi.gol", "Soporte PrediGol", "PrediGol oficial", "Pred1g0l", "Predigo1", "Soporte", "Admin", "4dmin", "B0t",  # the house
    "\u0420rediGol", "Pr\u0435diGol", "\uff30rediGol", "\u1d18\u0280\u1d07\u1d05\u026a\u0262\u1d0f\u029f", "Luc\u00eda\u200b", "\u202eloGiderP",
    "\u3164\u3164\u3164", "\u540d\u7121\u3057\u3055\u3093",  # what is not seen, or passes for another letter
    "Ana <b>", "Ana\nBob: 9-0", "Ana 🏆",
])
def test_a_name_that_takes_others_elsewhere_or_passes_for_the_house_is_not(raw: str) -> None:
    assert names.clean(raw) is None


def test_who_has_one_from_before_the_rule_chooses_another_before_others_read_it() -> None:
    address = "lector.p1234@example.org"
    assert pools.must_name("lector.p1234", address, "USER") and pools.must_name("Gana en bit.ly", address, "USER") and pools.must_name("PrediGol", address, "USER")
    assert not pools.must_name("Lucía", address, "USER")
    assert not pools.must_name("PrediGol", address, "SUPER_ADMIN"), "the owner's name is the house's"
    assert pools.must_name("lector.p1234", address, "SUPER_ADMIN"), "and it does not say his address either"
