"""The block «Árbitro designado» served to readers (plan PM, PM-08-02; BE-122): ``GET /matches/{id}/referee``.

The block itself is ``fbi.people.referee_block`` (BE-080): the referee the provider had named, his matches of the 400 days before under
any spelling, and three figures with their sample, their 95 % interval and the same figure for his league. This module only serves it:

* **404 while ``FBI_REFEREE_BLOCK`` is off** (the default), like the other readers' switches. The lawyer and the owner signed DM-08 on
  17-dic-2026 («YA EL ABOGADO VIO Y FIRMO TODO Y YO TAMBIÉN»); the owner turns it on in a window of the kit.
* **A figure the matrix does not grade B or better is never sent**: its value, its interval and its league's value go null and its
  ``visibility`` says why (``sin_cobertura``, ``sin_medir``). The page draws only the ``visible`` ones; the sample stays, it says nothing
  of the person.
* **The envelope says when there is nothing to draw**: ``not_available`` with ``sin_arbitro`` (no referee named), ``sin_identidad`` (a
  name the identity has not placed yet: the block never guesses who he is) or ``sin_cobertura`` / ``sin_medir`` (no figure may be shown).
* Only his public professional performance (cards and penalties in the matches he refereed), never a crossing of a referee with a team.

As of now, kept 60 s per match (``fbi.api.cache.shared``). Reads only; writes nothing; 0 provider requests.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final

from fbi.api.cache import STALE_LONG, shared
from fbi.api.contracts.referees import RefereeBlockOut
from fbi.api.envelope import DataStatus, Envelope, ok, unavailable
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn
from fbi.api.switches import referee_block_on
from fbi.people.referee_block import RefereeBlock, block_of

CACHE_SECONDS: Final = 60
VISIBLE: Final = "visible"


def _guard() -> None:
    if not referee_block_on():
        raise ApiError(404, "not_found", "not found")


def served(block: RefereeBlock) -> RefereeBlockOut:
    """The reader's contract of a block: a figure whose data the matrix does not grade B or better goes without its numbers."""
    doc = block.as_json(exposed=True)
    for figure in doc["figures"]:
        if block.visibility.get(figure["key"]) != VISIBLE:
            figure["value"] = None
            figure["interval95"] = None
            figure["league"]["value"] = None
    return RefereeBlockOut.model_validate(doc)


def reason(block: RefereeBlock) -> str | None:
    """Why there is nothing to draw (``None`` when at least one figure may be shown)."""
    if block.state != "construido":
        return block.state
    shown = [k for k, v in block.visibility.items() if v == VISIBLE]
    if shown:
        return None
    return "sin_medir" if all(v == "sin_medir" for v in block.visibility.values()) else "sin_cobertura"


def match(conn: Conn, fixture_id: int) -> Envelope[RefereeBlockOut]:
    _guard()
    return _cached(conn, fixture_id)


@shared(CACHE_SECONDS, stale=STALE_LONG)
def _cached(conn: Conn, fixture_id: int) -> Envelope[RefereeBlockOut]:
    block = block_of(conn, fixture_id, at=datetime.now(UTC))
    if block is None:
        raise ApiError(404, "not_found", "not found")
    out = served(block)
    why = reason(block)
    if why is not None:
        return unavailable(out, why, status=DataStatus.NOT_AVAILABLE, data_as_of=block.at)
    return ok(out, data_as_of=block.at)
