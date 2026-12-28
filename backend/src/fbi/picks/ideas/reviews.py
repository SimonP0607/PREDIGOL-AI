"""What a later look does to a pick already given (IA-635; step 5 of the owner's seventh axis). Pure.

A pick is looked at again on every pass until its match starts, and four things can move it: the official line-ups, news of who plays, its price under the least
it is worth, and the data - the reading or the page's figure - saying something else. It ends one of three ways, the owner's: confirmed, changed for another, or
withdrawn. Nothing is said when nothing happened.

Two margins keep a pick from coming and going with the noise. The page's figure has to fall two points under what the idea asks for before it is said to
contradict it, and a price has to pay one and a half per cent less than fair before it is said to be gone; and a pick withdrawn for its price stands again when
the price is worth it again, as it was given.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import counts
from fbi.picks.ideas.choose import Choice, agrees
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import Reading, notes
from fbi.picks.ideas.sheet import Sheet
from fbi.picks.ideas.store import Event, Held, MovedBy

FIGURE_SLACK: Final = 0.02
PRICE_SLACK: Final = 0.015


@dataclass(frozen=True, slots=True)
class Step:
    """What happened to a pick on this look."""

    event: Event
    moved_by: MovedBy
    reason: str | None = None
    price: Price | None = None
    detail: dict[str, Any] = field(default_factory=dict)


def who_plays(reading: Reading, sheet: Sheet) -> list[str]:
    """What is known of who plays, as far as it touches the idea: who is out, who does not start and who is in doubt."""
    signals = (*reading.speaks_for, *reading.speaks_against)
    told = {f"{s.code}:{s.side}:{'|'.join(sorted(str(p['name']) for p in s.params['players'])) if 'players' in s.params else s.params.get('player')}"
            for s in signals if s.confirmed}
    told |= {f"doubt:{n.side}:{n.params['player']}" for n in notes(sheet, reading.idea) if n.code == "doubt"}
    return sorted(told)


def state_of(reading: Reading, sheet: Sheet) -> dict[str, Any]:
    """What an event keeps to be compared with on the next look."""
    return {"who_plays": who_plays(reading, sheet), "lineups": sheet.lineups, "for": list(reading.layers_for), "against": list(reading.layers_against)}


def _figure_fails(reading: Reading, price: Price | None, board: Board) -> bool:
    """Whether the page's figure says the contrary by more than the noise; False while it says nothing."""
    if reading.idea.count is not None:
        return price is not None and price.page is not None and price.page < cat.PAGE_GOALS - FIGURE_SLACK
    if reading.idea.apart:
        more, fewer = (board.get(counts.WHO, x) for x in (("Home", "Away") if reading.idea.side == "home" else ("Away", "Home")))
        if more is None or fewer is None or more.page is None or fewer.page is None:
            return False
        return more.page < cat.PAGE_BETTER - FIGURE_SLACK or more.page - fewer.page < cat.PAGE_AHEAD - FIGURE_SLACK
    if agrees(reading.idea, board) is not False:
        return False
    if reading.idea.side is None:
        total = board.get("OU", "Over" if reading.idea.key == "abierto" else "Under", 2.5)
        return total is not None and total.page is not None and total.page < cat.PAGE_GOALS - FIGURE_SLACK
    result = board.result
    if result is None:
        return False
    mine, theirs = (result[0], result[2]) if reading.idea.side == "home" else (result[2], result[0])
    return mine < cat.PAGE_BETTER - FIGURE_SLACK or mine - theirs < cat.PAGE_AHEAD - FIGURE_SLACK


def review(held: Held, choices: Sequence[Choice], sheet: Sheet, board: Board, *, at: datetime) -> Step | None:
    """What this look does to a pick that was given; None when nothing happened to it."""
    if held.scope != "pick" or held.event == "cambiado":
        return None
    choice = next((c for c in choices if c.idea.name == held.idea), None)
    if choice is None:
        return None
    reading, price = choice.reading, board.get(held.market, held.selection, held.line)
    if price is not None and price.old(at, sheet.kickoff_at):
        price = None  # nobody has asked for it lately: it says nothing
    detail = state_of(reading, sheet)
    first_with_lineups = sheet.lineups and not held.with_lineups
    news = detail["who_plays"] != held.detail.get("who_plays")
    moved_by: MovedBy = "alineacion" if first_with_lineups else "noticia" if news else "dato"
    reading_fails = reading.why_not if reading.why_not in ("sin_razones", "en_contra") else None
    if reading.idea.apart and not counts.of_the_count(reading):
        reading_fails = "sin_razones"
    failed = reading_fails or ("cifra_en_contra" if _figure_fails(reading, price, board) else None)
    over_fair = None if price is None else price.over_fair
    if held.stands:
        if failed is not None:
            return Step("retirado", moved_by, failed, price, detail)
        if over_fair is not None and over_fair < -PRICE_SLACK:
            return Step("retirado", "cuota", "precio_corto", price, detail)
        if first_with_lineups:
            return Step("confirmado", "alineacion", None, price, detail)
        return Step("confirmado", "noticia", None, price, detail) if news else None
    # withdrawn: it stands again when what withdrew it is no longer so
    if failed is not None or over_fair is None or over_fair < 0:
        return Step("retirado", "alineacion", failed or "precio_corto", price, detail) if first_with_lineups else None
    return Step("confirmado", "alineacion" if first_with_lineups else "cuota" if held.moved_by == "cuota" else moved_by, None, price, detail)
