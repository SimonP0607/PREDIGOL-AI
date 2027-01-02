"""Who scored and who was sent off, read from a match's events (UX-594): the names a notice of a goal says.

The provider writes the list of events a moment after the score, and corrects it: the names are said only when the goals of the list add up
to the score the notice tells (``goals_of``), as the page does (web/src/product/match/model.ts, ``goalCredit``). A kick of a shoot-out is no
goal, a penalty that was missed neither, and an own goal is filed under one of the two teams: which one is seen against the score.

Pure: it reads rows and returns facts; the words are ``fbi.messaging.push_texts``'.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

Side = Literal["home", "away"]
How = Literal["", "penalty", "own"]
SCORED: Final[Mapping[str, How]] = {"normal goal": "", "penalty": "penalty", "own goal": "own"}
SENT_OFF: Final = frozenset({"red card", "second yellow card"})
OTHER: Final[Mapping[Side, Side]] = {"home": "away", "away": "home"}


def minute_words(minute: int | None, extra: int | None) -> str | None:
    """«78'», «90+3'»."""
    return None if minute is None else f"{minute}{f'+{extra}' if extra else ''}'"


@dataclass(frozen=True, slots=True)
class Goal:
    side: Side
    minute: int
    extra: int | None
    name: str | None
    how: How = ""

    @property
    def at(self) -> str:
        return minute_words(self.minute, self.extra) or ""


@dataclass(frozen=True, slots=True)
class SentOff:
    side: Side
    minute: int
    extra: int | None
    name: str | None

    @property
    def at(self) -> str:
        return minute_words(self.minute, self.extra) or ""


Row = Mapping[str, Any]


def _of_the_match(events: Iterable[Row], kind: str) -> list[Row]:
    found = [e for e in events if str(e["event_type"]).strip().lower() == kind and e["team_side"] in OTHER and "shootout" not in str(e["comments"] or "").lower()]
    return sorted(found, key=lambda e: (int(e["minute"]), int(e["extra_minute"] or 0), int(e["seq"])))


def _name(e: Row) -> str | None:
    return str(e["player_name"] or "").strip()[:40] or None


def goals_of(events: Iterable[Row], score: tuple[int, int]) -> list[Goal] | None:
    """The goals in the order they came, each for whom it counts; None when the list does not add up to the score (yet)."""
    rows = [(e, SCORED[detail]) for e in _of_the_match(events, "goal") if (detail := str(e["detail"] or "").strip().lower()) in SCORED]

    def credited(own_for_the_other: bool) -> list[Goal]:
        return [Goal(OTHER[e["team_side"]] if how == "own" and own_for_the_other else e["team_side"], int(e["minute"]), e["extra_minute"], _name(e), how) for e, how in rows]

    ways = [credited(False), *([credited(True)] if any(how == "own" for _, how in rows) else [])]
    fits = [goals for goals in ways if (sum(g.side == "home" for g in goals), sum(g.side == "away" for g in goals)) == score]
    return fits[0] if len(fits) == 1 else None


def sent_off(events: Sequence[Row]) -> list[SentOff]:
    return [SentOff(e["team_side"], int(e["minute"]), e["extra_minute"], _name(e)) for e in _of_the_match(events, "card") if str(e["detail"] or "").strip().lower() in SENT_OFF]
