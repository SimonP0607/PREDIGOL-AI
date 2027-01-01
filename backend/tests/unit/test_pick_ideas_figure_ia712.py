"""IA-712: a pick is not given with a figure of before the houses moved. The page makes its figure again some twenty-four, twelve and three hours before a match and the prices are read every
half an hour: when the houses came down on a selection in between, its price went up, its figure did not, and it seemed to pay its worth. Six of the first 22 picks were born so."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

import pytest

from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import choose, day, prices, reasons, reviews, store, words
from fbi.picks.ideas.prices import Board

from .idea_matches import (
    AT,
    better_away,
    board_of,
    goals,
    open_match,
    price,
    result,
    sheet_of,
    usual_board,
)
from .test_pick_ideas_ia635 import chosen

THEN = {("1X2", "Home", Decimal(0)): 0.20, ("1X2", "Draw", Decimal(0)): 0.24, ("1X2", "Away", Decimal(0)): 0.57, ("OU", "Over", Decimal("2.5")): 0.51, ("OU", "Under", Decimal("2.5")): 0.49}


def moved(board: Board, by: float, *, selection: str = "Away") -> Board:
    """The usual prices, with the houses having come down ``by`` on a result since the page's figure of it was made."""
    return prices.since_the_figure(board, {k: p.houses + (by if k == ("1X2", selection, Decimal(0)) else 0.0) for k, p in board.prices.items() if p.houses is not None})


# ── how far the houses have moved since the figure ────────────────────────────────

def test_each_price_knows_how_far_the_houses_came_down_since_its_figure() -> None:
    board = prices.since_the_figure(usual_board(), THEN)
    away, over = board.get("1X2", "Away"), board.get("OU", "Over", 2.5)
    assert away is not None and over is not None and away.behind == pytest.approx(0.57 - 0.55) and away.stale and over.behind == pytest.approx(0) and not over.stale
    by_two, further = board.get("AH", "Away", -1.5), board.get("OU", "Over", 3.5)
    assert by_two is not None and by_two.behind == away.behind, "a handicap is read off that side winning"
    assert further is not None and further.behind == over.behind, "and any line of goals, off the one of two and a half"
    assert (both := board.get("BTTS", "Yes")) is not None and both.behind is None and not both.stale, "nobody knows what they gave it then"
    assert all(p.behind is None for p in prices.since_the_figure(usual_board(), {}).prices.values())
    unpriced = replace(away, houses=None, behind=None)
    assert prices.since_the_figure(board_of(unpriced), THEN).prices[unpriced.ref].behind is None


def test_a_corner_is_measured_by_itself_and_has_no_figure_of_the_houses_to_follow() -> None:
    corners = price("CORNERS_OU", "Over", 9.5, odds=1.9, page=0.56)
    assert prices.rests_on(corners.ref) == corners.ref and not prices.since_the_figure(board_of(corners), THEN).prices[corners.ref].stale


# ── no pick while it is so ───────────────────────────────────────────────────────

def test_there_is_no_pick_while_its_figure_is_of_before_the_houses_moved() -> None:
    sheet = sheet_of(better_away)
    assert chosen(sheet, usual_board())["superior:away"].outcome == "pick"
    still = chosen(sheet, moved(usual_board(), 0.0149))["superior:away"]
    assert still.outcome == "pick", "under a point and a half is the noise of a price"
    held = chosen(sheet, moved(usual_board(), 0.015))["superior:away"]
    assert (held.outcome, held.why_not) == ("sin_pick", "cifra_atrasada") and cat.BEHIND == 0.015
    assert chosen(sheet, moved(usual_board(), -0.04))["superior:away"].outcome == "pick", "the houses came up on it: the page's figure is under, and it pays more than it says"
    assert chosen(sheet, moved(usual_board(away_odds=1.72), 0.03))["superior:away"].why_not == "precio_corto", "a price that is short anyway says so"
    assert chosen(sheet, moved(usual_board(), 0.04, selection="Home"))["superior:away"].outcome == "pick", "it is asked of the selection of the pick"


def test_it_holds_for_the_goals_too() -> None:
    board = board_of(*result(0.35, 0.28, 0.37, odds=(2.8, 3.4, 2.7)), *goals(0.56, odds=(1.85, 2.1)))
    then = {k: p.houses for k, p in board.prices.items() if p.houses is not None}
    assert chosen(sheet_of(open_match), prices.since_the_figure(board, then))["abierto"].outcome == "pick"
    later = prices.since_the_figure(board, {**then, ("OU", "Over", Decimal("2.5")): 0.60})
    assert chosen(sheet_of(open_match), later)["abierto"].why_not == "cifra_atrasada"


def test_it_is_told_with_how_far_they_came_down() -> None:
    held = chosen(sheet_of(better_away), moved(usual_board(), 0.0353))["superior:away"]
    kept = store.as_row(held)
    assert kept["price"]["behind"] == pytest.approx(0.0353)
    assert words.why_not(kept) == ("Las casas le bajaron 3,5 puntos desde que se hizo nuestra cifra, y un pick no sale con una cifra atrasada.",
                                   "The houses have come down 3.5 points on it since our figure was made, and no pick is given with a figure that is behind.")
    assert day.of_many("cifra_atrasada")[0] == "Las casas se movieron después de nuestra cifra, y un pick no sale con una cifra atrasada."
    assert day.REACHED.index("precio_corto") < day.REACHED.index("cifra_atrasada") < day.REACHED.index("en_duda")
    short = chosen(sheet_of(better_away), usual_board(away_odds=1.72))["superior:away"]
    assert store.digest_of([held]) == store.digest_of([short]), "it comes and goes with the prices: the same reading of the match"


# ── a pick already given ─────────────────────────────────────────────────────────

def test_a_pick_that_stands_waits_for_the_next_figure_and_a_withdrawn_one_does_not_come_back_with_an_old_one() -> None:
    sheet = sheet_of(better_away)
    choice = chosen(sheet, usual_board())["superior:away"]
    assert choice.price is not None
    given = store.Held(id=1, fixture_id=sheet.fixture_id, idea="superior:away", family="resultado", scope="pick", known_at=AT - timedelta(hours=5), kickoff_at=sheet.kickoff_at, market="1X2",
                       selection="Away", line=Decimal(0), odds=Decimal("1.86"), least=Decimal("1.82"), page=0.55, event="publicado", moved_by="pase", event_at=AT - timedelta(hours=5),
                       detail=reviews.state_of(choice.reading, sheet))
    late = moved(usual_board(away_odds=1.95), 0.03)

    def look(held: store.Held, board: Board) -> reviews.Step | None:
        return reviews.review(held, choose.decide(reasons.readings(sheet), sheet, board, at=AT), sheet, board, at=AT)

    assert look(given, late) is None, "what is given stands until the figure says something: nothing happened to it yet"
    gone = replace(given, event="retirado", moved_by="cuota")
    assert look(gone, late) is None, "its price went up because the houses came down on it: it is not worth more"
    back = look(gone, usual_board(away_odds=1.95))
    assert back is not None and (back.event, back.moved_by) == ("confirmado", "cuota")
