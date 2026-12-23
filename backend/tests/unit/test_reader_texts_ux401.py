"""UX-401: what a reader reads speaks for PrediGol. No sentence the API gives a screen names a data provider, nor blames one for what is
missing (the owner's rule of 23-dic-2026: «cobertura limitada», «no disponible»). The sentences the web prints as they come are the
``*_ES`` constants of the contracts, the expected table's label and formula, and the referee block's rule; the web's own are held by
``web/src/lib/i18n/ownVoice.test.ts``."""

from __future__ import annotations

import importlib
import pkgutil
import re

import pytest

import fbi.api.contracts as contracts
from fbi.competitions import expected_table
from fbi.people import referee_block

PROVIDER = re.compile(r"proveedor|api-?\s?football|api-sports|football-data|the odds api|sportmonks|exa\b|wikidata", re.IGNORECASE)


def _sentences() -> list[tuple[str, str]]:
    out = [("expected_table.LABEL", expected_table.LABEL), ("expected_table.FORMULA", expected_table.FORMULA),
           ("referee_block.RULE", referee_block.RULE)]
    for info in pkgutil.walk_packages(contracts.__path__, contracts.__name__ + "."):
        module = importlib.import_module(info.name)
        out += [(f"{info.name}.{name}", value) for name, value in vars(module).items() if name.endswith("_ES") and isinstance(value, str)]
    return out


def test_the_contracts_sentences_are_found() -> None:
    names = {name.rsplit(".", 1)[1] for name, _ in _sentences()}
    assert {"RULE_ES", "SOURCE_ES", "RATING_ES", "NOTE_ES", "LABEL", "FORMULA", "RULE"} <= names


@pytest.mark.parametrize(("name", "text"), _sentences(), ids=lambda v: v if isinstance(v, str) and "." in v and " " not in v else "")
def test_no_sentence_of_a_reader_names_a_provider(name: str, text: str) -> None:
    assert not PROVIDER.search(text), name
