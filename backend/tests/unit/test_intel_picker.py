"""The two pure pieces of the admin's match picker and dossier (``fbi.api.services.intelligence``): how the text of a search is compared with a
name, and what a pass counted about the research a brief asked for. The queries themselves are held by
``tests/integration/test_intel_picker_and_dossier.py``."""

from __future__ import annotations

from fbi.api.repositories.names import holds
from fbi.api.services import intelligence, match_memory, truth
from fbi.api.services.intelligence import research_counts


def test_a_name_is_looked_for_as_a_person_types_it() -> None:
    """IA-589: «medellin» finds «Independiente Medellín» in the picker, in the list of results and in the memory of the matches too, by the one
    normalisation of a name; a wildcard of LIKE is punctuation and has no key (``tests/integration/test_names_as_typed_ux428.py``)."""
    assert holds("t.name") in intelligence.PICKER_FIND_SQL and holds("c.name") in intelligence.PICKER_FIND_SQL
    for sql in (intelligence.PICKER_FIND_SQL, truth.SCORES_SQL, match_memory.SQL):
        assert "core.search_key(" in sql and "ILIKE" not in sql


def test_a_pass_that_asked_for_nothing_counts_nothing() -> None:
    assert research_counts({}) == {"requested": 0, "asked": 0, "searched": 0, "unserved": {}, "web_searches": 0}


def test_the_research_of_a_pass_is_what_its_counts_say_by_reason() -> None:
    counts = {"research_requested": 1, "research_asked": 3, "research_searched": 1, "web_searches": 4,
              "research_unserved_no_allowance": 1, "research_unserved_near_budget": 1, "research_unserved_pass_budget": 0,
              "evidence_new": 9}
    assert research_counts(counts) == {"requested": 1, "asked": 3, "searched": 1, "web_searches": 4,
                                       "unserved": {"near_budget": 1, "no_allowance": 1}}


def test_counts_that_are_not_numbers_are_zero_not_an_error() -> None:
    counts = {"research_requested": "2", "research_asked": None, "research_searched": "many", "web_searches": [1],
              "research_unserved_no_search_pass": "x"}
    assert research_counts(counts) == {"requested": 2, "asked": 0, "searched": 0, "unserved": {}, "web_searches": 0}
