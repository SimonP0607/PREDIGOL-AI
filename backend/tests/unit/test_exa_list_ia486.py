"""IA-486: the list of absences Exa writes itself, kept in shadow - what is sent, what is read of the answer, and that it is born off."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from fbi.ai import exa_list as xl

AT = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
KICKOFF = datetime(2026, 12, 21, 20, 0, tzinfo=UTC)


def test_it_is_born_off_and_only_its_word_turns_it_on() -> None:
    assert xl.mode({}) == "off" and xl.mode({xl.SWITCH: "on"}) == "off" and xl.mode({xl.SWITCH: "1"}) == "off"
    assert xl.mode({xl.SWITCH: " Shadow "}) == "shadow"


def test_what_is_sent_is_a_deep_search_with_the_schema_and_the_match() -> None:
    body = xl.request_body("Alfa Beta team news", home="Alfa FC", away="Beta FC", kickoff=KICKOFF, at=AT)
    assert body["type"] == "deep" and body["query"] == "Alfa Beta team news" and body["outputSchema"] == xl.SCHEMA
    assert "Alfa FC (home) vs Beta FC (away), 2026-12-21" in body["systemPrompt"] and "Never infer" in body["systemPrompt"]
    assert "highlights" in body["contents"] and "text" not in body["contents"]
    assert xl.key_of(7, "late") == "exa-list:7:late"


def test_each_item_is_checked_on_its_own_and_keeps_its_sources() -> None:
    data = {"results": [{}, {}, {}], "costDollars": {"total": 0.012}, "output": {
        "content": {"absences": [
            {"player": "Delantero Uno", "side": "home", "status": "out", "reason": "lesión muscular"},
            {"player": "X", "side": "home", "status": "out"},                     # a name of one letter
            {"player": "Extremo Dos", "side": "visitor", "status": "out"},        # a side outside the schema
            {"player": "Portero Tres", "side": "away", "status": "available"},    # a status outside the schema
            {"player": "Central Cuatro", "side": "away", "status": "doubtful"}]},
        "grounding": [
            {"field": "absences[0].player", "citations": [{"url": "https://club.example/parte", "title": "Parte"}, {"url": "ftp://no"}]},
            {"field": "absences[0].status", "citations": [{"url": "https://club.example/parte"}, {"url": "https://diario.example/a"}]},
            {"field": "absences[4]", "citations": [{"url": "https://diario.example/b"}]},
            {"field": "other", "citations": [{"url": "https://x.example"}]}]}}
    listed = xl.parse(data)
    assert listed is not None and listed.results == 3 and listed.cost_usd == Decimal("0.012") and listed.priced_by_exa
    assert list(listed.items) == [
        {"player": "Delantero Uno", "side": "home", "status": "out", "reason": "lesión muscular",
         "sources": ["https://club.example/parte", "https://diario.example/a"]},
        {"player": "Central Cuatro", "side": "away", "status": "doubtful", "reason": None, "sources": ["https://diario.example/b"]}]


def test_an_empty_list_is_an_answer_and_no_list_is_none() -> None:
    empty = xl.parse({"output": {"content": {"absences": []}}})
    assert empty is not None and empty.items == () and empty.cost_usd == xl.PRICE and not empty.priced_by_exa
    assert xl.parse({"output": {"content": "text"}}) is None and xl.parse({"results": []}) is None and xl.parse("x") is None
    many = xl.parse({"output": {"content": {"absences": [{"player": f"Jugador {i}", "side": "home", "status": "out"} for i in range(60)]}}})
    assert many is not None and len(many.items) == xl.MAX_ITEMS


def test_the_measure_reads_names_as_a_squad_writes_them() -> None:
    from scripts import ia_exa_list as cli

    assert cli.same("Kylian Mbappé", "K. Mbappe") and cli.same("Mbappé", "Kylian Mbappe") and not cli.same("Kylian Mbappé", "E. Mbappe")
    assert not cli.same("Vinicius", "Rodrygo") and not cli.same("", "Rodrygo")
    squad = [{"team_side": "home", "player_name": "K. Mbappe", "is_starter": True},
             {"team_side": "home", "player_name": "D. Ceballos", "is_starter": False}]
    members = [{"team_id": 1, "player_name": "Eder Militao"}, {"team_id": 2, "player_name": "Pedri"}]
    got = cli.score([("home", "Kylian Mbappé"), ("home", "Dani Ceballos"), ("home", "Éder Militão"), ("home", "Militao"),
                     ("home", "Nadie Conocido"), ("away", "Pedri")], squad, members, {"home": 1, "away": 2})
    assert dict(got) == {"started": 1, "bench": 1, "true": 2, "unknown": 1}
