"""The events of a match as its page tells them (UX-413): in a substitution ``player`` is the man who goes off and ``assist`` the one who comes on.

The provider writes them so, and now and then the other way round (2 of the 1,018 of 194 matches with a line-up, 12 to 20-dic-2026). The page told
the direction by the line-ups, taking the man written first for the one who comes on where they did not say: in the 41 of 200 matches of 20 to
23-dic-2026 without a line-up, all the 237 substitutions were told backwards («entra C. Ronaldo, sale K. Coman», five minutes after a goal of the
first), and with a line-up, the ones of a man nobody knows by his number and the ones of a substitute who goes off again. Here the match says it:
who is on the pitch goes off.

Pure: rows in, the contract out. No database."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any

from fbi.api.contracts.center import MatchEvent


def told(rows: Iterable[Mapping[str, Any]], eleven: Collection[int]) -> list[MatchEvent]:
    """The events (``fbi.api.repositories.center.EVENTS``, in the order they happened), each substitution with who goes off first. ``eleven``:
    the provider's numbers of the men who started, of the two sides; empty without a line-up. The men on the pitch are those, the ones a
    substitution brought on and the ones of a goal; a substitution is turned round only when the man written second is one of them and the first is
    not - where nothing says who was on the pitch, it stays as the provider wrote it."""
    on = set(eleven)
    out: list[MatchEvent] = []
    for given in rows:
        row = dict(given)
        first, second, kind = row.pop("first"), row.pop("second"), str(row["type"]).lower()
        if kind == "subst":
            if second in on and first not in on:
                first, second = second, first
                row |= {"player": given["assist"], "player_id": given["assist_id"], "assist": given["player"], "assist_id": given["player_id"]}
            on.discard(first)
        if kind in ("subst", "goal"):
            on |= {n for n in ((second,) if kind == "subst" else (first, second)) if n}
        out.append(MatchEvent(**row))
    return out


__all__ = ["told"]
