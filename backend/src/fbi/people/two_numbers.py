"""One man under two numbers of the provider, or under none (IA-679).

The provider files some men twice: one number in the official line-ups and another in the figures of the matches and in its report of who is out («David Kamara», 493262 in the list of
Tranmere of 29 December 2026 and 644247 in its last ten matches), and it gives others no number at all. Told apart by the number alone they are two men, and what is said of the match before
it starts is wrong of both: the scorer the reading looks for first «does not start» and he does. The account of the match counted him once since IA-676; this is the same rule for
what is said before.

WHO HE IS is told by his name inside ONE LIST - the squad of a side for a match, some twenty men -, and only when it is of one man of it alone. Never from one team to another, and never
when some match had the two numbers in its lists: those are two men who are called alike. Nor when their birth dates differ, unless both are written with the same name and surname: of the
two numbers of David Kamara one was born in September 2005 and the other in January 2006, and it is he who played. In doubt they stay two: two men taken for one is worse than one taken for
two.

``in_match`` asks the database about those two things, and only when a name has been found: the rest is pure. Read only.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from functools import lru_cache
from typing import Any, Final

import psycopg
from psycopg.rows import tuple_row

from fbi.people.identity.names import PARTICLES, names_agree, person_words

RULE: Final = "two-numbers-v1"
"""How a figure that rests on it says who is who."""
APART_SQL: Final = """
SELECT p.a, p.b,
       EXISTS (SELECT 1 FROM core.fixture_lineup_players x JOIN core.fixture_lineup_players y ON y.fixture_id = x.fixture_id AND y.source = x.source
                WHERE x.provider_player_id = p.a AND y.provider_player_id = p.b) AS together,
       EXISTS (SELECT 1 FROM core.players x JOIN core.players y ON y.provider_player_id = p.b WHERE x.provider_player_id = p.a AND x.birth_date <> y.birth_date) AS other_day
  FROM unnest(%(a)s::int[], %(b)s::int[]) AS p(a, b)
"""
"""Of some pairs of numbers, whether some match had both in its lists and whether they were not born the same day."""


def _bare(name: str) -> str:
    return " ".join(w for w in person_words(name) if w not in PARTICLES)


def _joined(name: str) -> tuple[str, str]:
    """The first letter and the rest in one word: «Mohamed Abdel Aati» and «M. Abdelaati»."""
    words = person_words(name)
    return (words[0][:1], "".join(words[1:])) if len(words) > 1 else ("", "".join(words))


@lru_cache(maxsize=65536)
def _same(a: str, b: str) -> bool:
    return names_agree(a, b) or names_agree(_bare(a), _bare(b)) or (len(_joined(a)[1]) > 3 and _joined(a) == _joined(b))


def same_name(a: str | None, b: str | None) -> bool:
    """Whether two names of one match are the same man's: one is the other shortened, with or without its particles, or written in other pieces."""
    return bool(a and b) and _same(str(a), str(b))


def number_in(listed: Mapping[int, str | None], man: int | None, name: str | None) -> int | None:
    """The number a list has of a man: his own or, when it is not in it, the one of the only man of it who goes by his name. None: he is not in it, or nobody can tell which he is."""
    if man is not None and man in listed:
        return man
    fits = [number for number, other in listed.items() if same_name(name, other)]
    return fits[0] if len(fits) == 1 else None


def known_as(listed: Mapping[int, str | None], known: Mapping[int, str | None]) -> dict[int, int]:
    """Of the men of an official list, the ones PrediGol knows by another number: the one of the list -> the one it knows him by. ``known``: the men it had something to say of before
    the list came, by their numbers. One whose number is in the list is that man and nobody else, and two of them who fit the same man are neither."""
    found: dict[int, list[int]] = defaultdict(list)
    for man, name in known.items():
        number = None if man <= 0 or man in listed else number_in(listed, man, name)
        if number is not None and number not in known:
            found[number].append(man)
    return {number: men[0] for number, men in found.items() if len(men) == 1}


def same_in_full(a: str | None, b: str | None) -> bool:
    """Whether two names are the same name and surname, letter by letter."""
    words = person_words(a or "")
    return words == person_words(b or "") and sum(1 for w in words if len(w) > 1) > 1


def in_match(conn: psycopg.Connection[Any], listed: Mapping[int, str | None], known: Mapping[int, str | None]) -> dict[int, int]:
    """``known_as``, without the ones who are two men."""
    found = known_as(listed, known)
    if not found:
        return {}
    with conn.cursor(row_factory=tuple_row) as cur:
        cur.execute(APART_SQL, {"a": list(found), "b": list(found.values())})
        asked = cur.fetchall()
    return {int(a): int(b) for a, b, together, other_day in asked if not together and (not other_day or same_in_full(listed[int(a)], known[int(b)]))}


__all__ = ["RULE", "in_match", "known_as", "number_in", "same_in_full", "same_name"]
