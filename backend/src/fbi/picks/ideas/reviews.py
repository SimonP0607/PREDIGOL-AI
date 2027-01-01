"""What a later look does to a pick already given (IA-635; step 5 of the owner's seventh axis). Pure.

A pick is looked at again on every pass until its match starts, and four things can move it: the official line-ups, news of who plays, its price under the least
it is worth, and the data - the reading or the page's figure - saying something else. It ends one of three ways, the owner's: confirmed, changed for another, or
withdrawn. Nothing is said when nothing happened.

Two margins keep a pick from coming and going with the noise. The page's figure has to fall two points under what the idea asks for before it is said to
contradict it, and a price has to pay one and a half per cent less than fair before it is said to be gone; and a pick withdrawn for its price stands again when
the price is worth it again, as it was given - with a figure that knows what the houses say now (IA-712): a price that goes up because they came down is not worth more.

And one of a selection the page has no figure for any more is withdrawn (IA-708): a pick says the number of the page of its match, and there is none to say. Not at the
first look that misses it: a figure can be between two passes of its model. At the second, a quarter of an hour later.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

from fbi.api.services import reading as reading_service
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import counts
from fbi.picks.ideas.catalogue import SIDES, Side
from fbi.picks.ideas.choose import Choice, agrees
from fbi.picks.ideas.prices import Board, Price
from fbi.picks.ideas.reasons import Reading, missing, notes
from fbi.picks.ideas.sheet import Sheet, obj, whole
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


HOW: Final = ("out", "bench", "doubt")
"""How a player who may miss the match is, the heaviest first: he does not play, he does not start, or he is in doubt."""


def _each(told: Sequence[str]) -> dict[tuple[str, str], str]:
    """Each player ``who_plays`` names, with how he is."""
    out: dict[tuple[str, str], str] = {}
    for x in told:
        code, side, names = str(x).split(":", 2)
        how = {"not_starting": "bench", "doubt": "doubt"}.get(code, "out")
        for name in names.split("|"):
            if (was := out.get((side, name))) is None or HOW.index(how) < HOW.index(was):
                out[side, name] = how
    return out


def _since(sheet: Sheet, side: Side, name: str, was: str) -> str | None:
    """How a player is who was missing or in doubt and whom the idea does not name any more: a doubt who does not start or is out, one who starts, or one who is off
    the list. None when he is as he was, or when the line-up does not say."""
    eleven, scorer = sheet.eleven(side), sheet.scorer(side)
    here = next((a for a in missing(sheet, side) if a.player == name), None)
    if here is not None:
        return "out" if here.out and was != "out" else "bench" if was == "doubt" and not here.out and eleven is not None else None
    if eleven is None:
        return "back"
    listed = obj(obj(sheet.content.get("absences")).get(side)).get("players") or []
    ids = [whole(p.get("player_id")) for p in listed if isinstance(p, Mapping) and p.get("name") and reading_service.spelled(p["name"]) == name]
    ids += [scorer.id] if scorer is not None and scorer.name == name else []
    ids += [sheet.called.get((side, name))]
    known = [i for i in ids if i is not None]
    return None if not known else "starts" if any(i in eleven for i in known) else "bench"


def who_is_new(before: Sequence[str], sheet: Sheet, reading: Reading) -> list[dict[str, str]]:
    """What this look found of who plays that the last one did not know, of the players the idea touches: who is out, who does not start and who is in doubt now; and,
    of one who was, whether he starts or is off the list."""
    was, is_ = _each(before), _each(who_plays(reading, sheet))
    new = {who: how for who, how in is_.items() if was.get(who) != how}
    for side in SIDES:
        new |= {(side, name): how for (s, name), before_ in was.items() if s == side and (s, name) not in is_ and (how := _since(sheet, side, name, before_)) is not None}
    order = (*HOW, "starts", "back")
    return [{"player": name, "side": side, "team": sheet.team("home" if side == "home" else "away"), "how": how}
            for (side, name), how in sorted(new.items(), key=lambda x: (order.index(x[1]), x[0]))]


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
    found = who_is_new(held.detail.get("who_plays") or (), sheet, reading)
    news = bool(found)  # and not only that the idea names others: nothing is said when nothing happened
    if news:
        detail["new"] = found
    moved_by: MovedBy = "alineacion" if first_with_lineups else "noticia" if news else "dato"
    reading_fails = reading.why_not if reading.why_not in ("sin_razones", "en_contra") else None
    if reading.idea.apart and not counts.of_the_count(reading):
        reading_fails = "sin_razones"
    unsaid = held.unsaid and price is not None and price.page is None
    failed = reading_fails or ("cifra_en_contra" if _figure_fails(reading, price, board) else "sin_cifra" if unsaid else None)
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
    stale = price is not None and price.stale
    if failed is not None or over_fair is None or over_fair < 0 or stale:
        return Step("retirado", "alineacion", failed or ("cifra_atrasada" if stale and over_fair is not None and over_fair >= 0 else "precio_corto"), price, detail) if first_with_lineups else None
    return Step("confirmado", "alineacion" if first_with_lineups else "cuota" if held.moved_by == "cuota" else moved_by, None, price, detail)
