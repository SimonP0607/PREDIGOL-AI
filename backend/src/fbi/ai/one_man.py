"""One man, however each page writes him (IA-601).

The pages that tell who plays do not agree on how a player is called: «Chadi Riad» and «Chadi Riad Dnanou», «Jorgen» and «Jørgen Strand Larsen»,
«Murillo» and «Murillo Santiago Costa dos Santos». Over the matches of 13 to 30 December 2026, 97 of the 1,228 men named for a match (7.9 %) were
written in two ways or more, in 44 of 118 matches, and each way was somebody else: two lines for the same absence, and a return beside a suspension
without a word about the contradiction.

Who a name is comes from the two squads (``attributes.squad_player_id``, IA-553, ``fbi.ai.mentions``) - never from how much two names look alike -:
``men_of`` only carries it to the facts of the same match told under the same name before the squads could be asked. ``one_name`` says how he is called
where he is named once.

``called`` is a name a reader can read: 45 of the 3,639 facts of those matches named their player only in Thai, Arabic or Japanese letters, with the
Latin ones beside them or in their own sentence, and the site of the Australian league shouts the surnames («Jake NAJDOVSKI»).

Pure: no database, no model, nothing of ``fbi.ai.evidence`` - the reader's news, which never imports the module that decides the statuses, uses it too.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from typing import Final

from fbi.people.identity.names import alias_key

SAID_WORDS: Final = 3
"""A name of more words than this is the one of a passport: nobody is called «Murillo Santiago Costa dos Santos» on a page."""


def men_of(told: Iterable[tuple[int, int | None, str, int | None]]) -> dict[int, int]:
    """Which man each fact on who plays is about, by his id: the one the two squads told or, for a fact nobody was told of, the one another
    fact of the match told under the same name in the same team. Each fact comes as (its id, the team, the name as it is compared, the id
    told). A name that two men of a team go by says neither, and a fact whose man nobody knows is not in the answer."""
    facts = list(told)
    known: dict[tuple[int | None, str], set[int]] = defaultdict(set)
    for _, team, name, man in facts:
        if man is not None and name:
            known[(team, name)].add(man)
    out: dict[int, int] = {}
    for fact, team, name, man in facts:
        same = known.get((team, name), set())
        if man is not None:
            out[fact] = man
        elif len(same) == 1:
            out[fact] = next(iter(same))
    return out


OTHER_ALPHABET: Final = re.compile(r"[^\W\d_a-zA-Z\u00c0-\u024f\u1e00-\u1eff]")
"""A letter of a word that is not written in ours."""
_PARTS: Final = re.compile(r"[()\uff08\uff09\[\]]")
_CAPITALISED: Final = r"[A-Z\u00c0-\u00de\u0100-\u017d][\w'\u2019.-]*"
_SHOUTED: Final = re.compile(r"[A-Z\u00c0-\u00de\u0100-\u017d]{3,}")


def _calm(word: str) -> str:
    """«NAJDOVSKI» -> «Najdovski», «O'NEILL» -> «O'Neill», «McDONALD» -> «McDonald»; «AJ» and «Kone» as they are."""
    return _SHOUTED.sub(lambda m: m.group(0)[0] + m.group(0)[1:].lower(), word)


def called(name: str | None, claim: str = "") -> str | None:
    """The name of a player as a reader can read it: the part of it in our letters («อิรฟาน ดอเลาะ (Irfan Doloh)»), the one his own sentence writes before
    it («Kerim Palić (เคริม ปาลิช) no podrá jugar»), and a shouted surname said in a normal voice. None when nobody wrote it in our letters."""
    whole = " ".join((name or "").split())
    if not whole:
        return None
    if OTHER_ALPHABET.search(whole):
        part = next((p.strip(" -\u2013,") for p in _PARTS.split(whole) if p.strip() and OTHER_ALPHABET.search(p) is None and any(c.isalpha() for c in p)), None)
        if part is None:
            before = re.search(rf"({_CAPITALISED}(?:\s+(?:de|da|do|dos|van|von|al|el|bin)?\s*{_CAPITALISED}){{0,3}}),?\s*\((?:escrit[oa]\s+(?:como\s+)?)?['\"\u2018\u201c\u00ab]?{re.escape(whole)}", claim)
            part = before.group(1) if before else None
        if part is None:
            return None
        whole = part
    return " ".join(_calm(w) for w in whole.split())[:80] or None


def _initialled(words: Sequence[str]) -> bool:
    return any(len(w) == 1 for w in words)


def _surnames_alone(name: Sequence[str], other: Sequence[str]) -> bool:
    """Whether ``name`` is ``other`` without what goes before the surname: «Riad» of «Chadi Riad», «Strand Larsen» of «Jørgen Strand Larsen» - but not
    «Murillo» of «Murillo Santiago Costa», who is called by his first name."""
    if len(other) <= len(name) or other[0] == name[0]:
        return False
    return name[0] in other if len(name) == 1 else list(other[-len(name):]) == list(name)


def one_name(written: Sequence[str]) -> str:
    """How a man is called where he is named once, of the ways the pages wrote him (one per fact, the newest first): not by his surname alone when
    somebody wrote more, not with an initial when somebody wrote his name whole, not by the name of his passport when there is a shorter one; of
    what is left, the one most pages wrote - the shorter of two -, and of its spellings the one with its own letters («Jørgen», not «Jorgen»)."""
    ways: dict[str, list[str]] = defaultdict(list)
    for name in written:
        if alias_key(name):
            ways[alias_key(name)].append(name)
    if not ways:
        return written[0] if written else ""
    words = {key: key.split() for key in ways}

    def only(keep: Iterable[str]) -> None:
        kept = set(keep)
        if kept:
            for key in [k for k in words if k not in kept]:
                del words[key]

    only(k for k, w in words.items() if not any(_surnames_alone(w, x) for x in words.values()))
    only(k for k, w in words.items() if not _initialled(w))
    only(k for k, w in words.items() if len(w) <= SAID_WORDS)
    chosen = max(words, key=lambda k: (len(ways[k]), -len(words[k])))
    spelt = Counter(ways[chosen])
    return max(spelt, key=lambda s: (not s.isascii(), spelt[s]))


__all__ = ["OTHER_ALPHABET", "SAID_WORDS", "called", "men_of", "one_name"]
