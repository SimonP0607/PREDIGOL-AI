"""IA-642: what a reading of the 51 picks of 30 Dec 2026, one by one, found that was not true: a price that pays less than fair told as fair, a mean of the shots of ONE match
told as how a side plays, «7 días» beside «cuatro días», and who the report has out while the news confirm he may play."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest

from fbi.picks.ideas import answers, choose, counts, reasons, words
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas.catalogue import AWAY_BETTER
from fbi.picks.ideas.reasons import Note
from fbi.picks.ideas.sheet import NewsLine, Sheet, told_out

from .idea_matches import AT, absent, better_away, board_of, news_item, result, sheet_of

ENOUGH = {"shots": 10, "sot": 10, "corners": 10}


def kept(odds: float, page: float) -> dict[str, Any]:
    """The pick of the away side at a price and a figure of the page, as it is kept."""
    sheet = sheet_of(better_away)
    rest = (1 - page) / 2
    board = board_of(*result(rest, rest, page, odds=(3.6, 3.5, odds)))
    choice = next(c for c in choose.decide(reasons.readings(sheet), sheet, board, at=AT) if c.idea.name == AWAY_BETTER.name)
    assert choice.price is not None, choice.why_not
    return answers.content(choice, sheet)


def lines(content: dict[str, Any], n: int, lang: str = "es") -> list[str]:
    return list(content["answers"][n - 1][lang])


def test_one_kept_to_be_studied_that_pays_less_than_fair_says_so() -> None:
    content = kept(3.31, 0.27)
    assert "La cuota paga 11 % menos de lo justo." in lines(content, 7) and "The price pays 11% less than fair." in lines(content, 7, "en")
    assert lines(content, 8)[-1] == "Que la cuota suba a 3,71: hoy paga menos de lo justo."
    assert lines(content, 8, "en")[-1] == "The price rising to 3.71: today it pays less than fair." and answers.unbacked(content) == []


def test_one_that_pays_more_or_what_is_fair_is_told_as_always() -> None:
    more = kept(1.86, 0.55)
    assert "La cuota paga 2 % más de lo justo." in lines(more, 7) and lines(more, 8)[-1] == "Que la cuota baje de 1,82: por debajo ya no paga lo justo."
    assert "La cuota paga lo justo." in lines(kept(1.82, 0.55), 7)


@pytest.mark.parametrize(("days", "rival", "es", "en"), [
    (4, 7, "Portimonense descansó 4 días y Farense, 7 días", "Portimonense had 4 days of rest and Farense 7 days"),
    (3, 4, "Portimonense descansó tres días y Farense, cuatro días", "Portimonense had three days of rest and Farense four days"),
    (1, 9, "Portimonense descansó un día y Farense, 9 días", "Portimonense had one day of rest and Farense 9 days")])
def test_two_rests_are_written_in_the_same_way(days: int, rival: int, es: str, en: str) -> None:
    assert words.note(Note("rest", "P:schedule", "home", {"team": "Portimonense", "rival": "Farense", "days": days, "rival_days": rival})) == (es, en)


def shots(c: dict[str, Any]) -> None:
    """The shots on target of a league nobody counts expected goals in: one side far above the other."""
    for side, (made, allowed) in {"home": (3.0, 7.0), "away": (2.0, 1.0)}.items():
        c["stats"][side] = {"n": 10, "n_xg": 0}
        c["dossier"]["teams"][side]["all"] |= {"sot": made, "sot_against": allowed, "xg_for": None, "xg_against": None}


def test_the_mean_of_one_match_is_not_how_a_side_plays() -> None:
    sheet = sheet_of(shots)
    codes = lambda s: {x.code for x in reasons.signals(s)}  # noqa: E731
    assert "shots_ahead" in codes(replace(sheet, counted={"home": ENOUGH, "away": ENOUGH}))
    assert "shots_ahead" not in codes(replace(sheet, counted={"home": ENOUGH, "away": ENOUGH | {"sot": 1}}))
    assert "shots_ahead" in codes(sheet), "a sheet nobody counted is read as its packet says"


def test_a_league_whose_sheets_come_empty_has_no_statistics() -> None:
    sheet = replace(sheet_of(better_away), counted={"home": ENOUGH, "away": {"shots": 1, "sot": 1, "corners": 0}})
    assert not sheet.has_stats and sheet.with_stats("away") == 1 and replace(sheet, counted={"home": ENOUGH, "away": ENOUGH}).has_stats
    choices = choose.decide(reasons.readings(sheet), sheet, board_of(*result(0.21, 0.24, 0.55)), at=AT)
    assert {c.why_not for c in choices if not c.idea.apart} == {"sin_estadistica"}
    assert replace(sheet, counted={"home": ENOUGH, "away": {}}).with_stats("away") == 0


def test_the_corners_are_counted_apart_from_the_shots() -> None:
    def many(c: dict[str, Any]) -> None:
        c["dossier"]["teams"]["home"]["all"] |= {"corners": 9.0, "corners_against": 2.0}
        c["dossier"]["teams"]["home"]["home"] |= {"corners": 9.0}

    sheet = sheet_of(many)
    codes = lambda s: {x.code for x in counts.signals(s)}  # noqa: E731
    assert {"corners_ahead", "corners_ground"} <= codes(replace(sheet, counted={"home": ENOUGH, "away": ENOUGH}))
    assert not {"corners_ahead", "corners_ground"} & codes(replace(sheet, counted={"home": ENOUGH | {"corners": 2}, "away": ENOUGH}))


def said(**more: Any) -> NewsLine:
    return news_item("n5", player="Tiago Sá", man=8, side="away", **more)


def reported(c: dict[str, Any]) -> None:
    better_away(c)
    c["absences"]["away"]["players"] = [absent("Tiago Sá", player_id=8, first_choice_gk=True)]


def read(item: NewsLine) -> Sheet:
    sheet = sheet_of(reported, news=[item])
    return replace(sheet, told=told_out(sheet.news))


@pytest.mark.parametrize(("item", "out"), [
    (said(kind="injury", assertion="doubtful", status="CONFIRMED"), False), (said(kind="injury", assertion="available", status="CONFIRMED"), False),
    (said(kind="lineup", assertion="starts", status="CONFIRMED"), False), (said(kind="injury", assertion="available", status="PROBABLE"), True),
    (said(kind="injury", assertion="doubtful", status="PROBABLE"), True), (said(kind="injury", assertion="out", status="PROBABLE"), True)])
def test_who_the_report_has_out_is_a_doubt_when_the_news_confirm_he_may_play(item: NewsLine, out: bool) -> None:
    sheet = read(item)
    assert [(a.player, a.out) for a in reasons.missing(sheet, "away")] == [("Tiago Sá", out)]
    assert ("keeper_out" in {s.code for s in reasons.signals(sheet)}) is out, "a reason is a fact, and one of the two is not right"


def test_who_is_back_and_nobody_reported_is_nobodys_absence() -> None:
    sheet = sheet_of(better_away, news=[said(kind="injury", assertion="available", status="CONFIRMED")])
    assert reasons.missing(replace(sheet, told=told_out(sheet.news)), "away") == []


def test_what_is_confirmed_of_a_man_in_doubt_is_the_doubt() -> None:
    sheet = sheet_of(better_away, news=[replace(said(kind="injury", assertion="doubtful", status="CONFIRMED"), es="Tiago Sá podría volver", en="Tiago Sá could be back")])
    board = board_of(*result(0.21, 0.24, 0.55, odds=(3.6, 3.5, 1.86)))
    content = answers.content(next(c for c in choose.decide(reasons.readings(sheet), sheet, board, at=AT) if c.idea.name == AWAY_BETTER.name), sheet)
    (es,), (en,) = lines(content, 4), lines(content, 4, "en")
    assert es.startswith("Tiago Sá podría volver (duda confirmada") and en.startswith("Tiago Sá could be back (a confirmed doubt")


def test_the_lines_it_is_measured_with_did_not_move() -> None:
    assert (cat.MIN_WITH_STATS, cat.SHOTS_MATCHES, cat.CHANCES_MATCHES, cat.GROUND_WITH_STATS) == (5, 6, 5, 5) and Decimal("1.30") == cat.LOWEST
