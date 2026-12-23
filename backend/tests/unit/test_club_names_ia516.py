"""IA-516 (23-dec-2026, asked by UX): Colombia's clubs with their accents, and a name this file gave before."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.ingestion import club_names


@pytest.mark.parametrize(("provider_team_id", "says", "name"), [
    (1138, "America de Cali", "América de Cali"), (1137, "Atletico Nacional", "Atlético Nacional"),
    (1128, "Independiente Medellin", "Independiente Medellín"), (1132, "Chico", "Boyacá Chicó"), (1470, "Cucuta", "Cúcuta Deportivo"),
    (1134, "Internacional de Bogota", "Internacional de Bogotá"), (1465, "Union Magdalena", "Unión Magdalena"),
    (1461, "Quindio", "Deportes Quindío"), (1458, "Bogota FC", "Bogotá FC"), (15727, "La Equidad W", "Internacional de Bogotá W")])
def test_colombia_s_clubs_are_written_with_their_accents(provider_team_id: int, says: str, name: str) -> None:
    assert club_names.corrected(provider_team_id, says) == name
    assert club_names.corrected(provider_team_id, name) == name, "a name the provider writes right is kept"


def test_the_women_s_side_keeps_its_men_s_name() -> None:
    names = club_names.read()
    assert names[15727].name == f"{names[1134].name} W" and names[15727].earlier == ("Internacional de Bogota W",)


class _Conn:
    """The statements ``apply`` sends, answered as a table of one club would."""

    def __init__(self, stored: dict[int, str]) -> None:
        self.stored = stored

    def execute(self, sql: str, params: tuple[Any, ...]) -> _Conn:
        name, team, was = params
        self.rowcount = 0
        if self.stored.get(team) in was:
            self.stored[team] = name
            self.rowcount = 1
        return self


def test_a_club_stored_with_a_name_this_file_gave_before_gets_today_s() -> None:
    base = {k: v for k, v in club_names.read().items() if k in (15727, 1138)}
    for stored in ("La Equidad W", "Internacional de Bogota W"):
        conn = _Conn({15727: stored, 1138: "América de Cali"})
        assert club_names.apply(conn, base=base) == 1  # type: ignore[arg-type]
        assert conn.stored == {15727: "Internacional de Bogotá W", 1138: "América de Cali"}
    kept = _Conn({15727: "Otro nombre", 1138: "America de Cali"})
    assert club_names.apply(kept, base=base) == 1 and kept.stored[15727] == "Otro nombre", "a name the provider changed is its own"  # type: ignore[arg-type]


def test_an_earlier_name_is_neither_today_s_nor_the_provider_s() -> None:
    line: dict[str, Any] = {"provider_team_id": 1, "provider_says": "Viejo", "name": "Nuevo", "why": "x" * 20,
                            "source": "https://example.org/a", "checked_on": "2026-12-23"}
    assert club_names.ClubName.model_validate({**line, "earlier": ["Otro"]}).earlier == ("Otro",)
    for bad in ("Nuevo", "Viejo"):
        with pytest.raises(ValueError, match="earlier"):
            club_names.ClubName.model_validate({**line, "earlier": [bad]})
