"""«Por qué estas dos» for the reader (IA-278, second audit C-02 and C-22): ``parlay-why-v1``. Reading only.

The Admin Console had the explanations kept of PrediGol's parlays (IA-259, IA-271); a reader had no route. This one answers for the parlay
the reader IS shown (``product.parlay_board``: the same legs, the same moment) - each leg's short why, the same sentence as its pick's card
(``pick_why.kept``, one source), and the combination in words: how many matches, that they are distinct and treated as independent (their
dependence is not measured for this parlay), and how often all of them win together by PrediGol's own probabilities («1 de cada N»), with
the reminder that a single miss loses the whole parlay. No price is a reason here and nothing is recommended.

It follows ``FBI_PICK_WHY`` (the porqué family): ``off`` - 404; ``shadow`` - the owner's preview only (a reader gets 404); ``on`` - readers.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Final

from fbi.api.contracts.product import Parlay, ParlayWhy, ParlayWhyLeg
from fbi.api.problem import ApiError
from fbi.api.repositories import Conn
from fbi.api.services import pick_why

VERSION: Final = "parlay-why-v1"


def combination_text(n: int, one_in: int | None, independent: bool) -> tuple[str, str]:
    """The combination in words. Pure."""
    if independent:
        es = f"Son {n} partidos distintos, de equipos distintos; se tratan como independientes (su dependencia no se ha medido para este parlay)."
        en = f"They are {n} distinct matches of distinct teams, treated as independent (their dependence has not been measured for this parlay)."
    else:
        es, en = "Hay selecciones que no son independientes entre sí.", "Some selections are not independent of each other."
    if one_in is not None:
        es += f" Según las probabilidades de PrediGol, que ganen todas a la vez pasa 1 de cada {one_in} veces."
        en += f" By PrediGol's probabilities, all of them winning together happens 1 time in {one_in}."
    es += " Un solo fallo pierde el parlay entero."
    en += " A single miss loses the whole parlay."
    return es, en


def of_board(conn: Conn, board: Parlay) -> ParlayWhy:
    """The why of the parlay a page shows (see the module)."""
    known = pick_why.kept(conn, ((leg.pick_id, leg.fixture_id, leg.market_key, leg.selection, leg.line) for leg in board.legs))
    legs = [ParlayWhyLeg(pick_id=leg.pick_id, fixture_id=leg.fixture_id, market_key=leg.market_key, selection=leg.selection, line=leg.line,
                         verdict=(known.get(leg.pick_id) or {}).get("verdict"), es=(known.get(leg.pick_id) or {}).get("es"),
                         en=(known.get(leg.pick_id) or {}).get("en")) for leg in board.legs]
    p = board.probability_all_win
    one_in = max(1, round(1 / float(p))) if p is not None and p > Decimal(0) else None
    es, en = combination_text(len(board.legs), one_in, board.independence == "distinct_fixtures_and_teams")
    return ParlayWhy(version=VERSION, kind=board.kind, status=board.status, legs=legs, one_in=one_in,
                     legs_with_why=sum(1 for leg in legs if leg.es), combination_es=es, combination_en=en)


def parlay_why(conn: Conn, kind: str, *, include_shadow: bool) -> ParlayWhy:
    word = pick_why.mode()
    if word == "off" or (word == "shadow" and not include_shadow):
        raise ApiError(404, "not_found", "the why of the parlay is not shown yet")
    from fbi.api.services import (
        product,  # the board's own module: imported here to keep this module light
    )

    board = product.parlay_board(conn, kind, include_shadow=include_shadow).data  # type: ignore[arg-type]
    assert board is not None
    return of_board(conn, board)


__all__ = ["VERSION", "combination_text", "of_board", "parlay_why"]
