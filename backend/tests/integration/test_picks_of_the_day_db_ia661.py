"""The picks of a day as the owner's message tells them (IA-661), on a real database: they are the ones of Picks, with the words, the price and the figure of their cards; one
withdrawn is told with its why; a match without one says the reason of the idea that got furthest; and the review of every half an hour puts the message beside the page.
The transaction is rolled back."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import pytest

from fbi.api.audits import one_account as oa
from fbi.api.services import idea_picks, product
from fbi.picks.daily import product_day
from fbi.picks.ideas import day, job
from fbi.statmath import formulas as fx
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import LATER, Match, match  # noqa: F401

pytestmark = pytest.mark.integration

DAY = product_day(KO)


@pytest.fixture()
def picks(match: Match, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(job.SWITCH, "on")
    match.run(AT)
    return match


def cards(m: Match, at: datetime) -> list[Any]:
    return list(product.picks_board(m.db, include_shadow=True, competition_id=None, market=None, min_odds=None, max_odds=None, hours=168, at=at).data.picks)


def test_the_message_tells_the_picks_of_picks_with_their_words_their_price_and_their_figure(picks: Match) -> None:
    told, shown = day.told(picks.db, DAY, moment=AT), cards(picks, AT)
    assert [t.pick_id for t in told.standing] == [p.pick_id for p in shown] and len(shown) == 2
    sheet = {p.id: p for p in idea_picks.build(picks.db, moment=AT, fixture_id=picks.fid).picks.items}
    for t, p in zip(told.standing, shown, strict=True):
        mine = sheet[t.pick_id]
        assert (t.odds, t.pct) == (round(float(p.best_odds), 3), int(fx.half_up(float(p.p_model) * 100)))
        assert t.bookmaker == mine.selection.bookmaker, "whose price it is, as its card says"
        assert t.selection == (mine.selection.label.es, mine.selection.label.en) and (t.home, t.away) == (mine.match.home.name, mine.match.away.name)
        assert (t.fixture_id, t.kickoff_at, t.state, t.front, t.apart, t.result) == (picks.fid, KO, "a_la_espera", True, False, None)
        assert t.note == next((s.es, s.en) for s in mine.text if s.role == "depends")
    assert (told.day, told.matches, told.without, told.moved, told.studied) == (DAY, 1, (), (), 0) and told.read_at is not None and told.at == AT
    assert day.told(picks.db, product_day(AT), moment=AT).standing == (), "its match is of the day after"


def test_a_pick_that_was_looked_at_again_is_told_with_the_price_of_that_look(picks: Match) -> None:
    picks.houses.odds[("1X2", "Home")] = ("2.10", "2.00", "1.95")
    picks.run(AT + LATER)
    told, shown = day.told(picks.db, DAY, moment=AT + LATER), {p.pick_id: p for p in cards(picks, AT + LATER)}
    assert sorted((t.odds, t.pct, t.pays) for t in told.standing) == [(1.66, 62, True), (2.1, 50, True)]
    assert all((t.odds, t.pct) == (round(float(shown[t.pick_id].best_odds), 3), int(fx.half_up(float(shown[t.pick_id].p_model) * 100))) for t in told.standing)


def test_a_pick_withdrawn_is_told_with_its_why_and_a_match_left_without_one_says_it_had_it(picks: Match) -> None:
    picks.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    picks.run(AT + LATER)
    told = day.told(picks.db, DAY, moment=AT + LATER)
    assert [(t.state, t.selection[0]) for t in told.moved] == [("retirado", told.moved[0].selection[0])] and len(told.standing) == 1
    assert told.moved[0].note is not None and told.moved[0].note[0].startswith("Retirado") and "1,90" in told.moved[0].note[0], told.moved[0].note
    assert told.without == (), "its match still has the other"
    picks.houses.odds[("OU", "Over")] = ("1.45", "1.44", "1.43")
    picks.run(AT + 2 * LATER)
    told = day.told(picks.db, DAY, moment=AT + 2 * LATER)
    assert (len(told.standing), len(told.moved)) == (0, 2)
    assert [(w.code, w.matches, w.text[0]) for w in told.without] == [("retirado", 1, "Tenían un pick y se retiró o se cambió.")]


def test_a_match_without_a_pick_is_told_by_the_idea_that_got_furthest(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(job.SWITCH, "on")
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.houses.odds[("OU", "Over")] = ("1.45", "1.44", "1.43")
    match.run(AT)
    told = day.told(match.db, DAY, moment=AT)
    assert (told.standing, told.moved, told.matches) == ((), (), 1)
    assert [(w.code, w.matches, w.text[0]) for w in told.without] == [("precio_corto", 1, "Lectura clara, sin pick: la mejor cuota no llega a lo justo.")]


def test_the_review_of_every_half_an_hour_puts_the_message_beside_picks(picks: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    today = KO - timedelta(hours=3)
    n, found = oa.boards(picks.db, at=today)
    assert n >= 12 and found == [], "the two boards and their parlays, and each pick of the message: that Picks has it, that the message has it, and its figures"
    whole = day.told

    def another_price(*a: Any, **k: Any) -> day.Day:
        said = whole(*a, **k)
        return replace(said, standing=(replace(said.standing[0], odds=9.99), *said.standing[1:]))

    monkeypatch.setattr(day, "told", another_price)
    first = whole(picks.db, DAY, moment=today).standing[0]
    assert [oa.told(d) for d in oa.boards(picks.db, at=today)[1]] == [
        f"El mensaje del día da 9,99 y {first.pct} % y Picks da {f'{first.odds:.2f}'.replace('.', ',')} y {first.pct} %."]

    def one_less(*a: Any, **k: Any) -> day.Day:
        said = whole(*a, **k)
        return replace(said, standing=said.standing[1:])

    monkeypatch.setattr(day, "told", one_less)
    assert [oa.told(d) for d in oa.boards(picks.db, at=today)[1]] == ["Picks lo enseña y el mensaje del día no lo trae."]

    def broken(*a: Any, **k: Any) -> day.Day:
        raise ValueError("a pick it cannot tell")

    monkeypatch.setattr(day, "told", broken)
    assert [oa.told(d) for d in oa.boards(picks.db, at=today)[1]] == ["El mensaje del día no se pudo leer y Picks sí."]
