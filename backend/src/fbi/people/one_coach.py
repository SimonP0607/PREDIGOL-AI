"""One coach under two numbers of the provider (IA-691).

The provider files many coaches twice - «J. McGlynn» and «John McGlynn», «M. Rose» and «Marco Rose» - and its match sheets go from one number to the other within a week: of the 804 times
the number changed between two matches in a row of 442 clubs (July to December 2026), 541 were the same man. Told apart by the number alone, a club changed its coach yesterday, what he did
before is somebody else's, and the season before says nothing of it any more.

WHO HE IS is told on the bench of ONE CLUB and nowhere else, by the rule that already keeps his career open there (``current_coach.same_person_by_names``: a shared surname, or an initial and
a surname, and the same birth date when both are known), when his name is written in other pieces (``two_numbers.same_name``: «Abdel Aal» and «Abdelaal»), or when it is one letter of the
surname away («Khaled Al Atwi» and «Khaled Al Atawi»). A number that fits two men of that bench is neither of them: in doubt they stay apart. Pure: numbers and names in, no database.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date
from typing import Any, Final

from fbi.people.current_coach import same_person_by_names
from fbi.people.identity.names import person_words
from fbi.people.referee_names import edit_distance_at_most
from fbi.people.two_numbers import same_name

RULE: Final = "one-coach-v1"
LONG: Final = 5
"""Letters a surname needs for one of them to be a way of writing it, and not another surname."""


def _a_letter_apart(x: str, y: str) -> bool:
    """The same first name, or its initial, and a surname that differs in one letter: «K. Dalhoum» and «Karim Delhoum», «Ahmed Abdelaziz» and «Ahmed Abdul Aziz»."""
    a, b = person_words(x), person_words(y)
    if len(a) < 2 or len(b) < 2 or not (a[0].startswith(b[0]) or b[0].startswith(a[0])):
        return False
    his, other = "".join(a[1:]), "".join(b[1:])
    return min(len(his), len(other)) >= LONG and edit_distance_at_most(his, other, 1)


def each_once(newest_first: Iterable[int], names: Mapping[int, Collection[str]], births: Mapping[int, date] | None = None) -> dict[int, int]:
    """Of the numbers that sat on one club's bench, the one each man goes by: that of his newest sheet."""
    born = births or {}
    kin = same_person_by_names({number: tuple(sorted(said)) for number, said in names.items()}, born)

    def same(a: int, b: int) -> bool:
        if a in born and b in born and born[a] != born[b]:
            return False
        return kin(a, b) or any(same_name(x, y) or _a_letter_apart(x, y) for x in names.get(a, ()) for y in names.get(b, ()))

    men: list[list[int]] = []
    for number in dict.fromkeys(newest_first):
        fits = [man for man in men if all(same(number, other) for other in man)]
        if len(fits) == 1:
            fits[0].append(number)
        else:
            men.append([number])
    return {number: man[0] for man in men for number in man}


def _turned(name: str, others: Iterable[str]) -> str:
    """«Ran Ben Shimon» from «Ben Shimon Ran», when another way of writing it («R. Ben Shimon») tells which word is his first name."""
    words = name.split()
    for other in others:
        first, *surname = person_words(other)
        told = person_words(name)
        if len(first) == 1 and surname and len(told) == len(words) and told[-1].startswith(first) and not told[0].startswith(first) and set(surname) <= set(told[:-1]):
            return " ".join((words[-1], *words[:-1]))
    return name


def called(names: Iterable[str]) -> str | None:
    """How he is called, of the ways his name is written: with his first name rather than an initial, and in the fewest words («Marco Rose», never «M. Rose»)."""
    written = sorted({" ".join(n.split()) for n in names if n and n.strip()})
    whole = [n for n in written if len(words := person_words(n)) > 1 and len(words[0]) > 1]
    found = min(whole or written, key=lambda n: (len(person_words(n)), len(n), n), default=None)
    return None if found is None else _turned(found, written)


Benches = Mapping[tuple[int, int], int]
"""(club, number on its bench) -> the number that man goes by there (``each_once``)."""


def benches(rows: Sequence[Mapping[str, Any]], known: Iterable[Mapping[str, Any]]) -> tuple[dict[tuple[int, int], int], dict[int, str]]:
    """Who sat on each bench, a man by one number, and how each is called. ``rows``: the matches in order of time; ``known``: how each number is written (``number``, ``name``,
    ``whole``, ``born``, ``written``)."""
    names, ways, born = {}, {}, {}
    for r in known:
        number = int(r["number"])
        ways[number] = {str(x) for x in (r["name"], *r["written"]) if x}
        names[number] = ways[number] | ({str(r["whole"])} if r["whole"] else set())
        if r["born"] is not None:
            born[number] = r["born"]
    sat: dict[int, list[int]] = defaultdict(list)
    for r in reversed(rows):
        for club, number in ((r["home"], r["kh"]), (r["away"], r["ka"])):
            if number is not None:
                sat[int(club)].append(int(number))
    who: dict[tuple[int, int], int] = {}
    his_ways: dict[int, set[str]] = defaultdict(set)
    for club, numbers in sat.items():
        for number, his in each_once(numbers, names, born).items():
            who[(club, number)] = his
            his_ways[his] |= ways.get(number, set())
    return who, {number: name for number, said in his_ways.items() if (name := called(said)) is not None}


__all__ = ["RULE", "Benches", "benches", "called", "each_once"]
