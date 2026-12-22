"""UX-374 against a real database: a search of players by name picks them first and adds up only those, with the reader's own index (C-10) - no
accents needed, a typo forgiven, the known ones first - and, without it or for letters inside a word, by the names that hold the letters."""

from __future__ import annotations

from typing import Any

import psycopg
import pytest

from fbi.api.services import center

from .conftest import Seed

pytestmark = pytest.mark.integration
NAMES = ("Yeison Guzmán", "Guzmán Prieto", "Heung-Min Son", "Brennan Johnson", "100% Fútbol")


def _names(db: psycopg.Connection[Any], q: str, *, limit: int = 50, offset: int = 0) -> list[str]:
    return [p.name for p in center.players(db, q=q, team_id=None, limit=limit, offset=offset).data]


def _seed(db: psycopg.Connection[Any]) -> None:
    for i, name in enumerate(NAMES):
        db.execute("INSERT INTO core.players (provider_player_id, name, position, nationality) VALUES (%s, %s, 'M', 'Colombia')", (989100 + i, name))


def test_with_the_index_no_accent_is_needed_and_a_word_is_enough(db: psycopg.Connection[Any], seed: Seed) -> None:
    _seed(db)
    db.execute("REFRESH MATERIALIZED VIEW core.search_entries")
    assert set(_names(db, "guzman")) == {"Yeison Guzmán", "Guzmán Prieto"}
    assert _names(db, "yeison guzmn") == ["Yeison Guzmán"], "a typo"
    assert _names(db, "son") == ["Heung-Min Son"], "a word that begins so, never «Johnson»"
    both = _names(db, "guzman")
    assert _names(db, "guzman", limit=1) == both[:1] and _names(db, "guzman", limit=1, offset=1) == both[1:]
    assert _names(db, "ohnso") == ["Brennan Johnson"], "letters inside a word: the names that hold them"


def test_without_the_index_the_names_that_hold_the_letters(db: psycopg.Connection[Any], seed: Seed) -> None:
    _seed(db)
    db.execute("REFRESH MATERIALIZED VIEW core.search_entries WITH NO DATA")
    assert _names(db, "son") == ["Brennan Johnson", "Heung-Min Son", "Yeison Guzmán"], "by name"
    assert _names(db, "0% f") == ["100% Fútbol"] and _names(db, "%%%") == [], "a percent sign is a letter, not a wildcard"
    empty = center.players(db, q="nobody-at-all", team_id=None, limit=50, offset=0)
    assert empty.data == [] and empty.reason is not None
