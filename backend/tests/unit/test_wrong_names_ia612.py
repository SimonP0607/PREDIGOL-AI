"""IA-612 (27-dic-2026): the search answered «Enisey» to «Manchester City», and «Instituto de Córdoba» to «Emelec»."""

from __future__ import annotations

from pathlib import Path

import pytest

from fbi.people.identity import names as nm
from fbi.people.identity import wrong_names as w
from fbi.people.identity.rules import AliasRow


def row(entity_id: int, alias: str, source: str, *, kind: str = "team") -> AliasRow:
    return AliasRow(kind, entity_id, alias, nm.alias_key(alias), "full", (), nm.script_of(alias), source, "", "rt1")


def test_the_file_is_read_and_no_name_is_one_of_the_club_itself() -> None:
    found = w.loaded()
    assert len(found) == 8 and {n.provider_team_id for n in found} == {1089, 1005, 567, 2807, 478, 2047, 2649}
    for n in found:
        assert n.alias is None or not set(nm.alias_key(n.alias).split()) >= set(nm.alias_key(n.club).split()), n


def test_only_those_names_go_and_only_of_that_register() -> None:
    wrong = w.keys({1089: 10, 2649: 20})
    assert wrong == {(10, "reep", "manchester city"), (20, "wikidata", None)}, "a club we do not have is not there"
    rows = [row(10, "Manchester City", "reep"), row(10, "Enisey Krasnoyarsk", "reep"), row(10, "Manchester City", "wikidata"), row(16, "Manchester City", "reep"),
            row(20, "FK Borac Banja Luka", "wikidata"), row(20, "FK Borac Čačak", "reep"), row(20, "Banja Luka", "wikidata", kind="player")]
    assert [(r.entity_id, r.alias, r.source) for r in w.without(rows, wrong)] == [
        (10, "Enisey Krasnoyarsk", "reep"), (10, "Manchester City", "wikidata"), (16, "Manchester City", "reep"), (20, "FK Borac Čačak", "reep"), (20, "Banja Luka", "wikidata")]


@pytest.mark.parametrize("text", [
    "schema: wrong-club-names/1\nnames:\n  - {provider_team_id: 1, club: Uno, register: reep, alias: Dos, why: short, checked_on: 2026-12-27}\n",
    "schema: wrong-club-names/1\nnames:\n" + "  - {provider_team_id: 1, club: Uno, register: reep, alias: Dos, why: 'Another club, of another country.', checked_on: 2026-12-27}\n" * 2,
    "schema: wrong-club-names/1\nnames:\n  - {provider_team_id: 1, club: Uno, register: anybody, why: 'Another club, of another country.', checked_on: 2026-12-27}\n"])
def test_a_line_without_its_reason_twice_or_of_another_register_is_refused(tmp_path: Path, text: str) -> None:
    path = tmp_path / "wrong_names.yaml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(w.WrongNamesError):
        w.read(path)
