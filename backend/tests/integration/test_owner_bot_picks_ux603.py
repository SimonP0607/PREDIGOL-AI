"""«Picks de hoy» of the owner's bot on a real database (UX-603): it says of each pick what his page says of it - its words, its price, whose it is and its figure of the
last look (``fbi.picks.ideas.day.told``, IA-661) - in one message that is written over as they end. The picks are the ones a pass of Intelligence gives.
The transaction is rolled back."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, cast

import pytest

from fbi.notify import service, words
from fbi.ownerbot import finish, menu, picks_day
from fbi.ownerbot.hands import HANDS
from fbi.picks.daily import product_day
from fbi.picks.ideas import day, job
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_owner_bot_ux603 import Chat, Kept, read
from tests.integration.test_pick_ideas_db_ia635 import LATER, Match, match  # noqa: F401

pytestmark = pytest.mark.integration

DAY = product_day(KO)
MORNING = datetime(DAY.year, DAY.month, DAY.day, 12, 30, tzinfo=UTC)
"""Half past seven in Bogotá of the day of the match."""


@pytest.fixture()
def picks(match: Match, world: World, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(job.SWITCH, "on")
    monkeypatch.setattr(service, "WEB_BASE", "https://predigolai.com")
    match.db.execute("UPDATE audit.notifications SET status = 'skipped' WHERE status = 'queued'")
    match.db.execute("UPDATE core.competitions c SET is_tracked = true FROM core.competition_seasons s, core.fixtures f "
                     "WHERE s.id = f.competition_season_id AND c.id = s.competition_id AND f.id = %s", (match.fid,))
    match.run(AT)
    priced(world, match.fid)
    return match


def priced(w: World, fid: int) -> None:
    """The houses have it that morning: it counts among the matches of the day."""
    w.consensus(fid, "OU", "2.5", {"Over": 0.55, "Under": 0.45}, as_of=MORNING - timedelta(hours=1))


def other(m: Match, w: World, hours: int, why: str, odds: float | None = None) -> int:
    """Another match of the day, with its price, that was read and gave no pick."""
    fid = w.fixture(KO + timedelta(hours=hours))
    priced(w, fid)
    read(m.db, fid, KO + timedelta(hours=hours), why, odds, at=AT)
    return fid


def ended(m: Match, idea: str, status: str, units: str) -> None:
    m.db.execute("INSERT INTO intel.idea_pick_results (pick_id, status, profit_units, basis, settled_at) SELECT id, %s, %s, 'reg', %s FROM intel.idea_picks WHERE idea = %s",
                 (status, units, KO + timedelta(hours=3), idea))


def test_the_message_says_of_each_pick_what_his_page_says_of_it(picks: Match) -> None:
    said = day.told(picks.db, DAY, moment=MORNING)
    found = picks_day.picks(picks.db, DAY, at=MORNING)
    assert found.evaluation and found.withdrawn == () and [p.id for p in found.given] == [x.pick_id for x in said.standing] and len(found.given) == 2
    for p, x in zip(found.given, said.standing, strict=True):
        assert (p.says.lower(), float(cast(Any, p.odds)), p.bookmaker, round(p.page * 100), p.ended) == (x.selection[0].lower(), x.odds, x.bookmaker, x.pct, None)
    picks.houses.odds[("1X2", "Home")] = ("2.10", "2.00", "1.95")
    picks.run(AT + LATER)
    looked = {p.says: p for p in picks_day.picks(picks.db, DAY, at=AT + LATER).given}
    assert sorted(str(p.odds) for p in looked.values()) == ["1.66", "2.1"], "the price of the last look, as its card, and not the one it was given with"


def test_the_picks_of_the_day_are_one_message_that_fills_up_as_they_end(picks: Match, world: World) -> None:  # noqa: F811
    """In place of one message a pick and another a result: the owner's rule «un solo mensaje», and it is his alone until PrediGol publishes them."""
    db, chat, report = cast(Any, Kept(picks.db)), Chat(), service.NotifyReport()
    other(picks, world, 3, "precio_corto", 1.80)
    [draft] = picks_day.drafts(db, at=MORNING)
    assert (draft.kind, draft.dedup_key, draft.title) == ("picks_day", f"picks_day:{DAY.isoformat()}", "Picks de hoy: 2")
    assert draft.body.startswith("De 2 partidos con cuotas, se analizaron 2 y 1 dio un pick.") and words.clock(KO) in draft.body
    assert "Más de 2,5 goles, a 1,66 en Casa 1" in draft.body and "La cuota pide 60 %." in draft.body
    assert draft.body.endswith("En evaluación: solo los ves tú.") and "El otro: 1 no pagaba lo suficiente." in draft.body, "and why the other match gave none"
    service.record(db, [draft], report=report)
    db.execute("UPDATE audit.notifications SET created_at = %s WHERE dedup_key = %s", (MORNING, draft.dedup_key))  # it is of that day
    service.send_queued(db, chat, at=MORNING, report=report)
    assert [x for x, _, _ in chat.sent] == ["🎯 Picks de hoy: 2"] and picks_day.drafts(db, at=MORNING + timedelta(minutes=10)) == [], "once a day"
    service.keep_up(db, chat, at=MORNING, report=report, hands=HANDS)
    assert chat.over == [], "nothing has changed"

    picks.ends(3, 1)
    ended(picks, "abierto", "win", "0.66")
    after = KO + timedelta(hours=3)
    service.keep_up(db, chat, at=after, report=report, hands=HANDS)
    [(number, title, body)] = chat.over
    assert (number, title) == (1, "🎯 Picks de hoy: 2") and "✅" in body and f" 3{words.DASH}1 " in body, "with the score of its match"
    ended(picks, "superior:home", "loss", "-1")
    service.keep_up(db, chat, at=after, report=report, hands=HANDS)
    assert chat.over[-1][1] == "🎯 Picks de hoy: 1 ganado y 1 perdido" and "Probabilidad" not in chat.over[-1][2]
    service.keep_up(db, chat, at=after + timedelta(hours=1), report=report, hands=HANDS)
    assert len(chat.over) == 2 and len(chat.sent) == 1, "closed: not written again, and never a second message"
    kept = db.execute("SELECT title, payload->>'done', message_id, edited_at IS NOT NULL FROM audit.notifications WHERE dedup_key = %s", (draft.dedup_key,)).fetchone()
    assert kept == ("Picks de hoy: 1 ganado y 1 perdido", "true", 1, True), "the console shows it as he reads it"
    assert finish.week_picks([picks_day.picks(db, DAY, at=after)]) == ["2 en evaluación: 1 ganado y 1 perdido", "\u22120,34 unidades"], "at the price each was given with"


def test_a_pick_taken_back_is_not_told_as_one_that_stands(picks: Match) -> None:
    """His page shows it withdrawn: the message says so of its match, and does not count it."""
    for market, line in ((("1X2", "Home"), ("1.90", "1.88", "1.87")), (("OU", "Over"), ("1.45", "1.44", "1.43"))):
        picks.houses.odds[market] = line
    picks.run(AT + LATER)
    found = picks_day.picks(picks.db, DAY, at=MORNING)
    assert found.given == () and len(found.withdrawn) == 1, "its match once, whatever it had"
    assert picks_day.told(picks.db, DAY, at=MORNING) is None and picks_day.matches(picks.db, DAY, at=MORNING).gave == 0
    seen = menu.answer(cast(Any, Kept(picks.db)), "picks", at=MORNING)
    assert seen.body.startswith("Hoy todavía no hay picks.")


def test_before_six_the_day_has_not_begun(picks: Match) -> None:
    assert picks_day.drafts(picks.db, at=MORNING.replace(hour=10, minute=59)) == [], "5:59 a. m. in Bogotá"
    assert len(picks_day.drafts(picks.db, at=MORNING.replace(hour=11, minute=0))) == 1
