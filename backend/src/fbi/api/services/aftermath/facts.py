"""Which facts of the reading say something the page's own figure does not say already (IA-675; protocol ``SA-IA675-HECHOS``, registered on 31 December 2026, before the first of its
matches was played). Pure.

A pick leans on facts: that a side comes unbeaten, that both scored in seven of the last ten. The study of the clubs (``SA-IA671-CLUB``) found that most runs do not go on, and the page's
figure already knows the goals of every match: a fact may be true and add nothing. It is asked of EVERY match that had a reading, and not only of the ones that gave a pick: where a
fact points - to a side, to a draw, to more goals or to fewer -, whether that happened more often than the page's figure said.

    dice_mas       it happens more than the figure says, further than chance once paid for all the classes looked at
    al_reves       it happens less: the figure counted it already, and more
    no_anade       whatever it adds is under three points, for sure
    sin_respuesta  the matches do not say yet

IT IS LOOKED AT TWICE AND NO MORE (``LOOKS``), by the report of the first Monday that has the matches: what the first look answers stays answered, and the second asks only the rest. A
class that adds nothing goes to the owner as a proposal - it would still be told, and would count no longer for a pick -; one that says more goes to a test of its own, of whether it
makes the figure better. Neither changes anything by itself.

A CONTROL THAT MUST SAY NOTHING goes with them: the parity of the number of the match, that points to one side or the other. If it speaks, the sums are wrong and nothing is told.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any, Final, Literal, Protocol

from fbi.api.services.aftermath import lines
from fbi.intel import calibration_watch as cw

VERSION: Final = "reading-facts-v1"
PROTOCOL: Final = "SA-IA675-HECHOS"
SINCE: Final = datetime(2027, 1, 1, 5, tzinfo=UTC)
"""The first kick-off it reads."""
LOOKS: Final = (3000, 9000)
"""The matches with a reading and a calibrated figure at which it is looked at."""
LEAST: Final = 400
"""And the ones a class needs to be asked about."""
LEVEL: Final = 0.01
ERRORS: Final = 2.576
SMALL: Final = 0.03
STATED: Final[Mapping[str, tuple[str, str]]] = {"home": ("1X2", "Home"), "draw": ("1X2", "Draw"), "away": ("1X2", "Away"), "open": ("OU", "Over"), "closed": ("OU", "Under")}
CONTROL: Final = "control:numero"
Answer = Literal["dice_mas", "al_reves", "no_anade", "sin_respuesta"]


class Read(Protocol):
    """A match with its account and its seal (``learning.Account``)."""

    @property
    def match(self) -> int: ...
    @property
    def kickoff(self) -> datetime: ...
    @property
    def content(self) -> Mapping[str, Any]: ...
    @property
    def seal(self) -> Mapping[str, Any] | None: ...


def kind(fact: Mapping[str, Any]) -> str:
    """The class of a fact: what it is, and whether it speaks of who wins or of the goals. Toward which side does not make another class."""
    return f"{'goles' if fact['points'] in ('open', 'closed') else 'resultado'}:{fact['code']}"


def rows(a: Read) -> list[cw.Told]:
    """Each fact of a match once, with what the page gave to where it points and whether it happened. Nothing without a calibrated figure, nor of a match of before the protocol."""
    stated = {} if a.seal is None or a.kickoff < SINCE else lines.stated(a.seal)
    found: dict[tuple[str, str], cw.Told] = {}
    for idea in a.content.get("reading") or ():
        for fact in (*idea["for"], *idea["against"]):
            where = STATED.get(fact["points"])
            p = None if where is None else stated.get(where[0], {}).get(where[1])
            if p is not None and fact["went"] is not None:
                found.setdefault((kind(fact), fact["points"]), cw.Told(kind(fact), a.match, p, float(fact["went"])))
    result = (a.content.get("happened") or {}).get("result") if found else None
    if result is not None and "1X2" in stated:
        side = "home" if a.match % 2 == 0 else "away"
        found[(CONTROL, side)] = cw.Told(CONTROL, a.match, stated["1X2"][STATED[side][1]], float(result["winner"] == side))
    return list(found.values())


def matches(accounts: Iterable[Read]) -> int:
    """How many matches can be asked."""
    return sum(1 for a in accounts if rows(a))


def looked(earlier: Iterable[Mapping[str, Any]]) -> tuple[int, dict[str, Any]]:
    """How many looks the reports of before made, and the classes they answered."""
    done = 0
    answered: dict[str, Any] = {}
    for report in earlier:
        given = report.get("facts")
        if given:
            done += 1
            answered |= {r["key"]: r for r in given["rows"] if r["answer"] != "sin_respuesta"}
    return done, answered


def answer(g: cw.Group) -> Answer:
    gap = g.happened - g.said
    if g.away:
        return "dice_mas" if gap > 0 else "al_reves"
    return "no_anade" if gap + ERRORS * g.error < SMALL else "sin_respuesta"


def look(accounts: Sequence[Read], earlier: Iterable[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The look of this Monday, when its matches are there and nobody has made it; None otherwise."""
    done, answered = looked(earlier)
    if done >= len(LOOKS) or (n := matches(accounts)) < LOOKS[done]:
        return None
    asked = [t for a in accounts for t in rows(a) if t.group not in answered]
    groups = cw.by_group(asked, least=LEAST, level=LEVEL)
    control = next((g for g in groups if g.group == CONTROL), None)
    out = [{"key": str(g.group), "answer": answer(g), "n": g.n, "matches": g.matches, "said": round(g.said, 4), "happened": round(g.happened, 4), "error": round(g.error, 4), "z": round(g.z, 2)}
           for g in groups if g.group != CONTROL]
    few = sorted({str(t.group) for t in asked} - {str(g.group) for g in groups})
    return {"version": VERSION, "protocol": PROTOCOL, "look": done + 1, "matches": n, "valid": control is not None and not control.away, "rows": sorted(out, key=lambda r: r["key"]), "few": few}


__all__ = ["CONTROL", "LEAST", "LOOKS", "PROTOCOL", "SINCE", "VERSION", "Answer", "Read", "answer", "kind", "look", "looked", "matches", "rows"]
