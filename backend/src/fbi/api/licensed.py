"""The houses that may take bets in Colombia, among the ones the provider knows (UX-568): the online operators Coljuegos authorises, read on 28 Dec 2026 in its own
list, last changed on 18 Dec 2026 (https://www.coljuegos.gov.co/publicaciones/juegosonline_pub). «Mis casas y mercados» lists them apart, first, and says so; of the
rest it says nothing.

Of the thirty-odd houses the provider has, three are in that list by their brand: Betano (Kaizen Gaming Colombia), Betsson (Colbet) and Bwin (Bwin Latam). Of the ten
with prices that day, only Betano. When the list changes, this does: it is a fact about the houses, not a switch."""

from __future__ import annotations

from typing import Final

LICENSED_IN_COLOMBIA: Final = frozenset({"betano", "betsson", "bwin"})


def licensed(name: str) -> bool:
    """Whether the house of this name is in Coljuegos' list."""
    return name.strip().casefold() in LICENSED_IN_COLOMBIA
