"""«Sin noticia nueva» in the news of a match (IA-572, the owner's fifth axis; his yes to its sample, 26-dic-2026), on a real database: who was
told out for an earlier match of his team and has had no news since, apart from the news and with no status, only with its switch, only while
the match has not started, and gone the moment somebody speaks of him or an official list names him. The world is the one of the bank (IA-561):
Alfa FC played Beta FC two days ago and visits Gama FC tomorrow."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import team_bank
from fbi.api.cache import clear as clear_cache
from fbi.api.contracts.news import CarriedAbsence, MatchNews
from fbi.api.services import news
from fbi.api.switches import NEWS_CARRIED
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_ai_research_entities import AT, STRIKER, World, build
from tests.integration.test_team_bank_ia561 import OUTLET, fact, lineup, told

pytestmark = pytest.mark.integration
H = timedelta(hours=1)


@pytest.fixture()
def played(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> World:
    """Alfa FC named the striker in its two lists before; he was told out for the match already played, which did not list him."""
    w = build(db, kickoff_a=AT - 48 * H)
    for days in (16, 9):
        kickoff = w.kickoff_a - timedelta(days=days)
        fid = int(scalar(db.execute(
            "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
            "SELECT %s, competition_season_id, home_team_id, away_team_id, %s FROM core.fixtures WHERE id = %s RETURNING id",
            (9_820_300 + days, kickoff, w.a))))
        lineup(w, seed, fid, "home", [STRIKER, *range(700, 717)], at=kickoff - H)
    told(w, seed)
    monkeypatch.setattr(news, "now", lambda: AT)
    monkeypatch.setenv(NEWS_CARRIED, "on")
    return w


def said(w: World) -> list[CarriedAbsence] | None:
    clear_cache()
    body = news.match_news(w.db, w.b, at=AT).data
    assert isinstance(body, MatchNews)
    return body.carried


def test_who_was_out_for_the_last_match_and_has_had_no_news_is_told_apart_from_the_news(played: World) -> None:
    clear_cache()
    answer = news.match_news(played.db, played.b, at=AT)
    assert answer.data is not None and answer.data.items == [] and answer.status == "empty", "it is no news of this match"
    carried = answer.data.carried
    assert carried is not None and [(c.team.name, c.team.side, c.player, c.kind) for c in carried] == [("Alfa FC", "away", "Delantero Uno", "injury")], (
        "never the keeper: the team was not naming him")
    one = carried[0]
    assert (one.last_word_on, one.rival, one.missed_squads) == (date(2026, 10, 24), "Beta FC", 0)
    assert {s.name for s in one.sources} == {"El Espectador", "Marca"} and all(s.url for s in one.sources), "who told it then, with its page"
    assert one.text_es == "Fue baja por lesión el 24 de octubre. Desde entonces no hay noticia nueva sobre su estado."
    assert one.text_en == "Out injured on 24 October. No new word since."


def test_it_goes_when_somebody_speaks_of_him_or_a_list_names_him(played: World, seed: Seed) -> None:
    assert said(played)
    fact(played, played.b, OUTLET, "Delantero Uno", STRIKER, kind="doubtful", assertion="doubtful", at=AT - H)
    assert said(played) == [], "he is news of this match now"


def test_only_with_its_switch_and_before_the_match_starts(played: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(NEWS_CARRIED)
    assert said(played) is None
    monkeypatch.setenv(NEWS_CARRIED, "on")
    monkeypatch.setattr(news, "now", lambda: played.kickoff_b + H)
    assert said(played) is None, "its own line-ups speak then"


def test_a_failure_of_the_bank_never_breaks_the_news(played: World, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(conn: Any, teams: Any, *, at: Any) -> None:
        conn.execute("SELECT 1/0")

    monkeypatch.setattr(team_bank, "read", broken)
    assert said(played) is None
    assert played.db.execute("SELECT 1").fetchone() == (1,), "the failure stayed inside its savepoint"


def test_a_match_the_bank_does_not_look_at_yet_carries_nothing(played: World) -> None:
    played.db.execute("UPDATE core.fixtures SET kickoff_at = %s WHERE id = %s", (AT + timedelta(days=12), played.b))
    assert said(played) == []
