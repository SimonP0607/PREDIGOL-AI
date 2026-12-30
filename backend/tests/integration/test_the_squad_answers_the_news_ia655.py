"""IA-655 against PostgreSQL: once the official squads of a match are in, what they have answered comes as outdated wherever its news are read - the match's tab, Inicio and
the page of news. The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.api.services import news as service
from fbi.api.services.follows import Follows
from tests.integration.conftest import Seed
from tests.integration.test_last_minute_ia650 import squads
from tests.integration.test_narrative_news_ia569 import piece
from tests.integration.test_news_api import NOW, evidence, fixture
from tests.integration.test_one_answer_a_man_db_ia654 import is_player

pytestmark = pytest.mark.integration

HOUR = timedelta(hours=1)
VAN_DIJK, KERKEZ, WIRTZ, ARAUJO = 290, 291, 205, 206  # the squad of the visitors is 200 to 217


def tab(db: psycopg.Connection[Any], fid: int, at: datetime) -> dict[str, str]:
    shown = service.match_news(db, fid, at=at).data
    assert shown is not None
    return {str(i.player or i.person): i.status for i in shown.items}


def test_what_the_official_squad_has_answered_is_outdated(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(service.USERS_SWITCH, "1")
    fid, away = fixture(db, seed, NOW + HOUR / 3), seed.away_team_id

    def said(name: str, who: int | None, assertion: str, *, kind: str = "injury", status: str = "CONFIRMED", words: str) -> None:
        n = evidence(db, fid, away, status=status, kind=kind, assertion=assertion, player=name, claim=words, url=f"https://www.sport.es/{name}/{assertion}".replace(" ", "-"))
        if who is not None:
            is_player(db, who, "id = %s", n)

    said("Virgil van Dijk", VAN_DIJK, "doubtful", kind="doubtful", words="Virgil van Dijk es duda para el partido y el técnico no lo descarta.")
    said("Milos Kerkez", KERKEZ, "out", kind="suspension", words="Milos Kerkez está sancionado y no jugará el partido.")
    said("Florian Wirtz", WIRTZ, "starts", kind="lineup", status="PROBABLE", words="Florian Wirtz probablemente será titular en el partido.")
    said("Ronald Araujo", ARAUJO, "available", words="Ronald Araujo vuelve a estar disponible tras cumplir su sanción.")
    said("Jugador 207", None, "out", words="El jugador 207 es baja por lesión para este partido.")
    piece(db, fid, away, "Andoni Iraola dijo que es imposible saber quién estará disponible para el partido.", kind="statement", level="baja", speaker="Andoni Iraola",
          at=NOW - HOUR, status="CONFIRMED")
    piece(db, fid, seed.home_team_id, "Unai Emery dijo que su equipo saldrá a presionar desde el primer minuto.", kind="statement", level="baja", speaker="Unai Emery",
          at=NOW - HOUR, status="CONFIRMED")

    squads(db, seed, fid, NOW - timedelta(minutes=5))
    before = tab(db, fid, NOW - timedelta(minutes=10))
    assert before == {"Virgil van Dijk": "CONFIRMED", "Milos Kerkez": "CONFIRMED", "Florian Wirtz": "PROBABLE", "Ronald Araujo": "CONFIRMED", "Jugador 207": "CONFIRMED",
                      "Andoni Iraola": "CONFIRMED", "Unai Emery": "CONFIRMED"}, "asked before the squads came in, as it was"
    after = tab(db, fid, NOW)
    assert after == {**before, "Virgil van Dijk": "OUTDATED", "Florian Wirtz": "OUTDATED", "Jugador 207": "OUTDATED", "Andoni Iraola": "OUTDATED"}, (
        "who is out of the squad is out, who is back is in it; a doubt, an expected starter, an absence it denies and what the coach did not know are over")

    league = db.execute("UPDATE core.competitions c SET is_tracked = true FROM core.competition_seasons cs WHERE cs.competition_id = c.id AND cs.id = %s RETURNING c.id",
                        (seed.season_id,)).fetchone()
    assert league is not None
    home = service.news_for(db, Follows(leagues=(int(league[0]),), teams=(), suggested=True), at=NOW).data
    assert home is not None and {i.item.player for i in home.items} == {"Milos Kerkez", "Ronald Araujo"}, "Inicio tells none of what is over"
    assert {card.player for match, card in service._feed_items(db, at=NOW) if match["id"] == fid} == {"Milos Kerkez", "Ronald Araujo"}, "nor does the page of news"
