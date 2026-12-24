"""A name, found as a person types it (UX-428): «medellin» finds «Independiente Medellín»; «st pauli», «FC St. Pauli»; «besiktas», «Beşiktaş».

``core.search_key`` (migration 0145) is the one normalisation of a name: lower case, no accents, punctuation and spaces as one space. Both
sides go through it, so a list asked for by name answers what the search answers (``GET /search/v2``). A list that compared the letters as
they are lost the clubs of Colombia the night their names took their accents (IA-516, 23-dic-2026).

The wildcards of LIKE cannot be written by a person: ``%``, ``_`` and the backslash are punctuation, and the key has none.
"""

from __future__ import annotations


def holds(column: str, param: str = "q") -> str:
    """SQL: the name in ``column`` holds the text of ``param``. The text is folded once, in a subquery of its own, and not for every row; one
    without a letter or a digit has no key and finds nothing."""
    return f"core.search_key({column}) LIKE (SELECT '%%' || core.search_key(%({param})s::text) || '%%')"


def begins(column: str, param: str = "q") -> str:
    """SQL: the name in ``column`` begins with the text of ``param``."""
    return f"core.search_key({column}) LIKE (SELECT core.search_key(%({param})s::text) || '%%')"
