"""Who was expected and who played (IA-672): the eleven PrediGol saw against the official one, what became of each man said to be out or in doubt, the regulars who were missing and
nobody said so, and every change with the score of that moment. Pure.

A man's match is told by one word (``FATES``). When there is no official line-up of his side nobody knows it, and it says so: a man is never told to have missed a match because a
list did not come.

WHAT THE CHRONICLE HAD SAID (IA-718). What a page says of who plays once the official line-ups are in is read off them: a man it had out who turns up in one is no longer among the
absent, and «of the 105 it had out, 105 were» was the line-ups agreeing with themselves. What it said BEFORE them can be right or wrong, and that is what is counted: in the
matches of 31 December 2026 and 1 January 2027, 108 of the 117 men it had out as certain were in no squad, and five of the other nine began the match; of the 66 it told in the mouth
of an outlet, 62 were in none. ``said_of_men`` reads them off the references of that chronicle and never off its words; ``told`` says what became of each.

ONE MAN, TWO NUMBERS (IA-676). The provider files some men twice, and the list of a match has one of his numbers and his figures the other: «A. Amer» began and «Abdel Rahman Amer», of
no list, played the 90 minutes. Of the 2,305 men with minutes in the matches of 29 to 31 December 2026, 51 were in no list, in 18 of 77 matches, and the account said of 17 sides that a
man had not begun and that he himself began in his place. ``twins`` joins the two: whoever plays was listed, so a man with minutes and in no list is one of it.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Literal

from fbi.api.services.aftermath import seal
from fbi.api.services.aftermath.happened import SCORES, SIDES
from fbi.knowledge import events as ev
from fbi.people.two_numbers import number_in, same_name

Fate = Literal["titular", "entro", "suplente", "no_convocado", "no_se_sabe"]
STARTED: Final = "titular"
CAME_ON: Final = "entro"
STAYED: Final = "suplente"
LEFT_OUT: Final = "no_convocado"
NOBODY_KNOWS: Final = "no_se_sabe"
REGULAR: Final = 0.70
"""From here PrediGol saw a man in the eleven surely enough to call it an absence when he is not even on the bench: of the ones it gave this or more, 82 in 100 started and 8 were
left out (1,343 men of the matches of 29 to 31 December 2026)."""


@dataclass(frozen=True, slots=True)
class Squad:
    """The official list of a side, and who of it had minutes."""

    eleven: frozenset[int] = frozenset()
    bench: frozenset[int] = frozenset()
    on: frozenset[int] = frozenset()
    """The ones of the bench who came on."""
    twins: Mapping[int, int] = field(default_factory=dict)
    """The number of a man's figures -> the one the list has of him, when they are two (``twins``)."""
    began: frozenset[int] = frozenset()
    """Who began by his figures and is in no list, when nobody can tell which of it he is."""

    @property
    def known(self) -> bool:
        return len(self.eleven) == seal.ELEVEN

    def man(self, number: int) -> int:
        return self.twins.get(number, number)

    def every(self, men: frozenset[int]) -> frozenset[int]:
        """The same men by any number of theirs: a reading knows them by the one of their figures."""
        return men | {number for number, listed in self.twins.items() if listed in men}

    def fate(self, man: int) -> str:
        man = self.man(man)
        if man in self.eleven or man in self.began:
            return STARTED
        if man in self.on:
            return CAME_ON
        if not self.known:
            return NOBODY_KNOWS
        return STAYED if man in self.bench else LEFT_OUT if self.bench else NOBODY_KNOWS


@dataclass(frozen=True, slots=True)
class After:
    """Who played, as it is known when the match is over."""

    squads: Mapping[str, Squad] = field(default_factory=dict)
    names: Mapping[int, str] = field(default_factory=dict)

    def squad(self, side: str) -> Squad:
        return self.squads.get(side, Squad())

    def name(self, man: int, said: str | None = None) -> str | None:
        return self.names.get(man) or said

    def listed(self, side: str, man: int, name: str | None) -> int:
        """The number the official list has of a man: his own or, when it has him by another (IA-718), the one of the only man of it who goes by his name."""
        squad = self.squad(side)
        return number_in({m: self.names.get(m) for m in squad.eleven | squad.bench}, squad.man(man), name) or squad.man(man)


def twins(listed: Mapping[int, str | None], eleven: Iterable[int], figures: Mapping[int, tuple[str | None, bool]]) -> dict[int, int]:
    """The men with minutes who are in no list of their side, each with the number the list has of him: the only one of it who goes by his name or, for a man who began, the only one of
    the eleven without figures of his own. ``figures``: each man with minutes, his name and whether he began. One nobody can tell apart is left out."""
    strays = {man: told for man, told in figures.items() if man not in listed}
    found: dict[int, int] = {}
    for man, (name, _) in strays.items():
        fits = [m for m, other in listed.items() if same_name(name, other)]
        if len(fits) == 1:
            found[man] = fits[0]
    left = [man for man, (_, began) in strays.items() if began and man not in found]
    silent = [m for m in eleven if m not in figures and m not in found.values()]
    if len(left) == len(silent) == 1:
        found[left[0]] = silent[0]
    taken = Counter(found.values())
    return {man: m for man, m in found.items() if taken[m] == 1}


def held(level: str, fate: str) -> bool | None:
    """Whether what was said of a man held: one who was out was in no squad, one who could play was in one. A doubt is a doubt: neither."""
    if fate == NOBODY_KNOWS or level == "doubt":
        return None
    return (fate == LEFT_OUT) == (level == "out")


_CITES: Final = re.compile(r"P:absences\.(home|away)\.(\d+)|E:(\d+)")
LEVELS: Final[Mapping[str, str]] = {"out": "out", "doubtful": "doubt", "available": "back"}
"""What a piece of news says of a man, in the words of the seal. «He starts» is a guess at the eleven, and no word of who is missing."""


def news_cited(sections: Iterable[Mapping[str, Any]]) -> set[int]:
    """The pieces of news a chronicle rests on, by their number."""
    return {int(m.group(3)) for ref in _references(sections) if (m := _CITES.fullmatch(ref)) is not None and m.group(3)}


def _references(sections: Iterable[Mapping[str, Any]]) -> set[str]:
    return {str(ref) for section in sections for sentence in section.get("sentences") or () for ref in sentence.get("refs") or ()}


def said_of_men(sections: Iterable[Mapping[str, Any]], listed: Any, press: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Who a chronicle had out, in doubt or back, one row a man. ``listed``: the list of absences of the packet it was written from, that its references count on; ``press``: what the
    news it cites said of who plays (``fbi.api.services.absence_list.of_the_news``). What it did not tell as confirmed it told in the mouth of its outlet, and the word is not its own
    (``firm``). One of whom it said two things was in doubt."""
    said: dict[tuple[str, int], list[tuple[str, bool, str, Any]]] = {}

    def add(side: str | None, man: Any, name: Any, level: str | None, by: str, firm: bool) -> None:
        if side in SIDES and man is not None and level is not None:
            said.setdefault((side, int(man)), []).append((level, firm, by, name))

    for ref in sorted(_references(sections)):
        m = _CITES.fullmatch(ref)
        if m is None or not m.group(1):
            continue
        men = [p for p in ((listed or {}).get(m.group(1)) or {}).get("players") or () if isinstance(p, Mapping) and p.get("name")]  # as the facts of the story number them
        place = int(m.group(2)) - 1
        if 0 <= place < len(men):
            add(m.group(1), men[place].get("player_id"), men[place]["name"], "doubt" if str(men[place].get("type") or "").startswith("Quest") else "out", "informe", True)
    for t in press:
        add(t["side"], t["player"], t["name"], LEVELS.get(str(t["assertion"])), "noticias", bool(t["firm"]))
    out = []
    for (side, man), rows in sorted(said.items()):
        levels = {level for level, _, _, _ in rows}
        out.append({"side": side, "id": man, "name": next((str(name) for _, _, _, name in rows if name), None), "level": levels.pop() if len(levels) == 1 else "doubt",
                    "firm": any(firm for _, firm, _, _ in rows), "by": sorted({by for _, _, by, _ in rows})})
    return out


def told(said: Iterable[Mapping[str, Any]], after: After) -> list[dict[str, Any]]:
    """What became of each man the chronicle had named before the official line-ups (``said_of_men``). One whom the list has under another number is the man it has, as on the page."""
    out = []
    for r in said:
        man = after.listed(r["side"], int(r["id"]), r["name"])
        fate = after.squad(r["side"]).fate(man)
        out.append({**r, "name": after.name(man, r["name"]), "fate": fate, "held": held(r["level"], fate)})
    return out


def absences(content: Mapping[str, Any], after: After) -> list[dict[str, Any]]:
    """Each man the page knew to be out, in doubt or back, and what his match was."""
    rows = content.get("absences")
    if not isinstance(rows, list):
        return []
    out = []
    for r in rows:
        fate = after.squad(r["side"]).fate(after.listed(r["side"], int(r["id"]), r["name"]))
        out.append({"side": r["side"], "id": r["id"], "name": after.name(int(r["id"]), r["name"]), "level": r["level"], "by": r["from"], "firm": r["firm"], "key": r["key"],
                    "told": r["told"], "fate": fate, "held": held(r["level"], fate)})
    return out


def eleven(content: Mapping[str, Any], after: After, side: str) -> dict[str, Any] | None:
    """The eleven that was expected against the one that was: how many were right, who was seen in it and did not start, and who started and was not. None with one of the two missing."""
    seen = ((content.get("line_ups") or {}).get(side) or {}).get("expected") if isinstance(content.get("line_ups"), Mapping) else None
    squad = after.squad(side)
    if not seen or not squad.known:
        return None
    expected: dict[int, Any] = {}
    for man, p in seen["eleven"]:
        expected.setdefault(after.listed(side, int(man), after.names.get(int(man))), p)
    said = {squad.man(int(r["id"])): r["level"] for r in content.get("absences") or () if isinstance(content.get("absences"), list) and r["side"] == side}
    missed = [{"id": man, "name": after.name(man), "p": p, "fate": squad.fate(man), "said": said.get(man)} for man, p in expected.items() if squad.fate(man) != STARTED]
    instead = sorted(squad.eleven - expected.keys()) if not squad.began & expected.keys() else []
    return {"known_at": seen["known_at"], "right": len(expected) - len(missed), "of": seal.ELEVEN, "missed": sorted(missed, key=lambda m: (-m["p"], m["id"])),
            "instead": [{"id": man, "name": after.name(man)} for man in instead]}


def unannounced(content: Mapping[str, Any], after: After, side: str) -> list[dict[str, Any]]:
    """The men PrediGol saw in the eleven for sure who were not even on the bench, and nobody had said so."""
    found = eleven(content, after, side)
    if found is None:
        return []
    return [{"id": m["id"], "name": m["name"], "p": m["p"]} for m in found["missed"] if m["fate"] == LEFT_OUT and m["said"] is None and m["p"] >= REGULAR * seal.WHOLE]


def changes(events: Iterable[Mapping[str, Any]] | None, side: str) -> list[dict[str, Any]]:
    """Each change of a side: its minute, who came on and for whom, and the score at that moment."""
    return [{"minute": e["minute"], "extra": e["extra"], "on": e["player"], "off": e["other"], "score": e["score"]} for e in events or ()
            if e["kind"] == ev.SUBSTITUTION and e["side"] == side]


def by_substitutes(events: Iterable[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """The goals of the men who came on, with the minutes they had been on."""
    came: dict[tuple[str, int], int] = {}
    out = []
    for e in events or ():
        man = (e["player"] or {}).get("id")
        if e["kind"] == ev.SUBSTITUTION and man is not None:
            came[(e["side"], int(man))] = int(e["minute"])
        elif e["kind"] in SCORES and e["kind"] != ev.OWN_GOAL and man is not None and (e["side"], int(man)) in came:
            out.append({"side": e["side"], "player": e["player"], "minute": e["minute"], "came_on": came[(e["side"], int(man))]})
    return out


def with_added_time(goals: Iterable[Mapping[str, Any]], events: Iterable[Mapping[str, Any]] | None) -> list[tuple[Mapping[str, Any], int | None]]:
    """The goals of the men who came on (``by_substitutes``), each with the minutes of added time its event has, in the order of both (IA-716)."""
    when: dict[tuple[str, int, int], list[int | None]] = defaultdict(list)
    for e in events or ():
        if e["kind"] in SCORES and e["kind"] != ev.OWN_GOAL and (e["player"] or {}).get("id") is not None:
            when[(e["side"], int(e["player"]["id"]), int(e["minute"]))].append(e["extra"])
    out = []
    for g in goals:
        of = when[(g["side"], int(g["player"]["id"]), int(g["minute"]))]
        out.append((g, of.pop(0) if of else None))
    return out


def played(content: Mapping[str, Any], after: After, events: Iterable[Mapping[str, Any]] | None) -> dict[str, Any]:
    listed = None if events is None else list(events)
    return {**{side: {"official": after.squad(side).known, "eleven": eleven(content, after, side), "unannounced": unannounced(content, after, side), "changes": changes(listed, side)}
               for side in SIDES},
            "absences": absences(content, after), "goals_by_substitutes": by_substitutes(listed)}


__all__ = ["CAME_ON", "LEFT_OUT", "LEVELS", "NOBODY_KNOWS", "REGULAR", "STARTED", "STAYED", "After", "Fate", "Squad", "absences", "by_substitutes", "changes", "eleven", "held",
           "news_cited", "played", "said_of_men", "told", "twins", "unannounced", "with_added_time"]
