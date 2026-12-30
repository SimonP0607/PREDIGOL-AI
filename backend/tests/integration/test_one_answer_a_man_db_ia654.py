"""IA-654 against PostgreSQL: what the news say of who plays goes with the one answer the chronicle gives of each man - with the list alone and once the official squads
are in -, and the review finds a chronicle that does not. The transaction is rolled back."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.api.audits import one_account as oa
from fbi.api.services import reading as reading_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_last_minute_ia650 import squads
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_narrative_news_ia569 import piece
from tests.integration.test_news_api import evidence as add_evidence
from tests.integration.test_one_account_db_ia650 import HEATON, MARTINEZ, men, told, with_numbers  # noqa: F401
from tests.integration.test_user_narrative import RUN_AT, frozen, newer_packet  # noqa: F401
from tests.integration.test_user_narrative import match as told_match

pytestmark = pytest.mark.integration
SALAH = 9306


def is_player(db: psycopg.Connection[Any], who: int, where: str, *params: Any) -> None:
    """The number the provider knows a man by, as the fact has it since it is written (IA-553); what a fact says never changes, so it is put in with the guard asleep."""
    db.execute("ALTER TABLE ai.evidence DISABLE TRIGGER USER")
    db.execute(f"UPDATE ai.evidence SET attributes = attributes || %s WHERE {where}", (Jsonb({"squad_player_id": who}), *params))
    db.execute("ALTER TABLE ai.evidence ENABLE TRIGGER USER")


def fact(db: psycopg.Connection[Any], fid: int, team: int, side: str, name: str, who: int | None, assertion: str, *, kind: str = "injury",
         status: str = "CONFIRMED") -> dict[str, Any]:
    """A fact about who plays as the news keep it, and as a packet carries it."""
    claim = f"{name}: {assertion}, según la prueba."
    n = add_evidence(db, fid, team, status=status, kind=kind, assertion=assertion, player=name, claim=claim, source="uno.example",
                     url=f"https://uno.example/{name.replace(' ', '-')}/{assertion}/{kind}", retrieved=AT - timedelta(hours=1))
    if who is not None:
        is_player(db, who, "id = %s", n)
    return {"id": n, "kind": kind, "claim": claim, "side": side, "status": status, "origin": "web", "tier": "media", "source": "uno.example"}


def test_the_news_given_to_the_chronicle_say_of_each_man_what_the_chronicle_says(
        db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    monkeypatch.setenv(reading_service.NEWS_SWITCH, "on")
    fid, _, _ = told_match(db, world, seed, content=with_numbers())
    home, away = seed.home_team_id, seed.away_team_id
    martinez, heaton, salah = ("Lisandro Martínez", MARTINEZ), ("Tom Heaton", HEATON), ("Mohamed Salah", SALAH)
    facts = [fact(db, fid, home, "home", *martinez, "out"), fact(db, fid, home, "home", *martinez, "doubtful", kind="doubtful"),
             fact(db, fid, home, "home", *heaton, "doubtful", kind="doubtful"), fact(db, fid, home, "home", *heaton, "available"),
             fact(db, fid, home, "home", *heaton, "starts", kind="lineup", status="PROBABLE"), fact(db, fid, away, "away", *salah, "doubtful", kind="doubtful"),
             fact(db, fid, away, "away", "Curtis Jones", None, "out"), fact(db, fid, away, "away", "Jugador 205", None, "out", status="RUMOR")]
    out, doubt, waits, back, starts, his, nobody, rumour = (int(f["id"]) for f in facts)
    amorim = piece(db, fid, home, "Amorim dijo que es imposible saber si Heaton estará disponible para el partido.", kind="statement", level="baja", speaker="Ruben Amorim")
    slot = piece(db, fid, away, "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto.", kind="statement", level="baja", speaker="Arne Slot")

    newer_packet(db, fid, 5, evidence=facts)
    before = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(before, str)
    assert {n.id for n in before.news} == {out, waits, back, starts, his, nobody, rumour}, "who the list has out is not told as a doubt beside it"
    assert [n.id for n in before.context] == [amorim, slot] or {n.id for n in before.context} == {amorim, slot}
    assert doubt not in {n.id for n in before.news}

    squads(db, seed, fid, AT + timedelta(minutes=9), HEATON)
    same = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(same, str) and same.news == before.news and same.context == before.context, "the packet is from before the squads, and so is its list"
    newer_packet(db, fid, 11, evidence=facts)
    after = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(after, str)
    assert {n.id for n in after.news} == {out, back, nobody}, "Martínez is out, Heaton is on the sheet, and Salah's doubt is over: he is not"
    assert [n.id for n in after.context] == [slot], "what the coach did not know yet is on the next tab"


def test_a_doubt_that_is_over_leaves_no_paragraph_of_risks_with_nothing_to_tell(
        db: psycopg.Connection[Any], world: World, seed: Seed, frozen: None) -> None:  # noqa: F811
    """It would be asked for all the same, come empty and leave the match with no chronicle at the hour it is most read."""
    content = with_numbers()
    content["absences"] = {side: {**content["absences"][side], "players": []} for side in ("home", "away")}
    fid, _, _ = told_match(db, world, seed, content=content)
    only = [fact(db, fid, seed.away_team_id, "away", "Mohamed Salah", SALAH, "doubtful", kind="doubtful", status="PROBABLE")]
    newer_packet(db, fid, 5, evidence=only)
    before = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(before, str) and "risks" in before.caps and len(before.news) == 1
    squads(db, seed, fid, AT + timedelta(minutes=9))
    newer_packet(db, fid, 11, evidence=only)
    after = un.build_input(db, fid, at=RUN_AT)
    assert not isinstance(after, str) and after.news == () and "risks" not in after.caps
    assert dict(before.caps) == {**after.caps, "risks": before.caps["risks"]}, "every other paragraph is asked for as it was"


def test_the_review_finds_a_chronicle_that_doubts_who_the_squad_leaves_out(db: psycopg.Connection[Any], seed: Seed, told: int) -> None:  # noqa: F811
    """The chronicle of these tests tells, with a piece of news, that Salah is a doubt."""
    is_player(db, SALAH, "fixture_id = %s AND kind = 'doubtful' AND status = 'PROBABLE'", told)
    assert men(db, told, RUN_AT) == [], "nobody else speaks of him"
    squads(db, seed, told, RUN_AT, HEATON)
    assert "La crónica, con una noticia, da a Mohamed Salah en duda y la convocatoria oficial lo da por fuera." in men(db, told, RUN_AT)
    db.execute("UPDATE core.fixture_lineup_players SET provider_player_id = %s WHERE fixture_id = %s AND provider_player_id = 200", (SALAH, told))
    assert "La crónica, con una noticia, da a Mohamed Salah en duda y la convocatoria oficial lo trae." in men(db, told, RUN_AT)
    assert oa.VERSION == "one-account-v1"
