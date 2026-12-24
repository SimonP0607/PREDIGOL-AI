"""IA-541: the whole justification of a pick reaches its match from the explanation kept before it - ``pick_why.kept`` writes what UX-431
draws (``PickWhy.full``) -, a list carries the card's one sentence and the mark, and a pick nothing backs has neither."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from psycopg.types.json import Jsonb

from fbi.api.services import pick_why
from tests.integration.test_pick_explanations_api import client
from tests.integration.test_pick_states import World, data
from tests.integration.test_pick_states import world as world

RIVAL = {"key": "loss", "team": "Visitante", "hits": 12, "n": 18, "scope": "season", "context": "all", "league_pct": 40,
         "direction": "mas_que_la_liga", "subject": "rival", "sample": 18, "side": "away"}
CHOSEN = {"key": "win", "team": "Local", "hits": 6, "n": 9, "scope": "season", "context": "home", "league_pct": 44,
          "direction": "mas_que_la_liga", "subject": "chosen", "sample": 9, "side": "home"}


def backed(*facts: dict[str, Any], against: dict[str, Any] | None = None) -> dict[str, Any]:
    contrary = [] if against is None else [{"code": "hecho_en_contra", "params": against, "es": "x.", "en": "x.", "facts": ["S:9"]}]
    return {"version": "pick-explanation-v2", "parts": [
        {"code": "fundamento", "statements": [{"code": "hecho_a_favor", "params": p, "es": "x.", "en": "x.", "facts": [f"S:{i}"]}
                                              for i, p in enumerate(facts, start=1)]},
        {"code": "en_contra", "statements": [*contrary, {"code": "cifra_distinta", "params": {"pick": 62, "single": 56}, "es": "c", "en": "c"}]},
        {"code": "auditoria", "statements": [{"code": "elegido", "es": "x", "en": "x",
                                              "params": {"decided_at": "2031-05-10T10:30:00+00:00", "data_cutoff": "2031-05-10T10:18:00+00:00"}}]}]}


def keep_one(world: World, pick: int, explanation: dict[str, Any], verdict: str) -> tuple[int, str, str, Any]:
    db = world.db
    row = db.execute("SELECT q.fixture_id, q.market_key, q.selection, q.line, f.kickoff_at FROM picks.picks q "
                     "JOIN core.fixtures f ON f.id = q.fixture_id WHERE q.id = %s", (pick,)).fetchone()
    assert row is not None
    fixture, market, selection, line, kickoff = row
    db.execute(
        "INSERT INTO ai.pick_explanations (pick_id, fixture_id, decided_at, built_at, kickoff_at, version, plan_hash, verdict, conflicts, "
        "rebuildable, explanation, notes) VALUES (%s, %s, %s, %s, %s, 'pick-explanation-v2', %s, %s, %s, true, %s, %s)",
        (pick, fixture, kickoff - timedelta(hours=2), kickoff - timedelta(hours=2), kickoff, "a" * 64, verdict, Jsonb([]),
         Jsonb(explanation), Jsonb({"documents": {"home": {"facts": 4}}})))
    return int(fixture), str(market), str(selection), line


def test_the_match_tells_the_whole_justification_and_the_list_one_sentence(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    db = world.db
    pick, other = sorted(world.picks.values())[:2]
    fixture, market, selection, line = keep_one(world, pick, backed(RIVAL, CHOSEN, against={**CHOSEN, "key": "loss", "hits": 3,
                                                                                           "league_pct": 30}), "en_conflicto")
    keep_one(world, other, {"parts": [{"code": "fundamento", "statements": [
        {"code": "sin_respaldo", "params": {}, "es": "Ningún dato estadístico de los dos equipos respalda esta selección.", "en": "No."}]}]},
        "sin_respaldo")
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    owner = client(db)

    kept = pick_why.kept(db, [(pick, fixture, market, selection, line)])[pick]
    full = kept["full"]
    assert 4 <= len(full["sentences"]) <= 6 and full["data_at"].isoformat() == "2031-05-10T10:18:00+00:00"
    assert full["sentences"][0]["es"] == kept["es"] and kept["against"] and "En contra" not in kept["es"]
    names = db.execute("SELECT th.name, ta.name FROM core.fixtures f JOIN core.teams th ON th.id = f.home_team_id "
                       "JOIN core.teams ta ON ta.id = f.away_team_id WHERE f.id = %s", (fixture,)).fetchone()
    assert names is not None
    needs = [s["es"] for s in full["sentences"] if s["es"].startswith("La selección ")]
    assert len(needs) == 1 and (names[0] in needs[0] or names[1] in needs[0] or market in ("OU", "BTTS") or selection in ("Draw", "12")), needs
    assert "full" not in pick_why.kept(db, [(other, *keep_key(db, other))])[other], "nothing backs it: nothing is made up"

    match = data(owner, "/api/v1/picks", preview="shadow", hours=168, fixture_id=fixture)
    card = next(c for c in [*match["picks"], *match["started"]] if c["pick_id"] == pick)
    sides = [s["side"] for s in card["why"]["full"]["sentences"]]
    assert card["why"]["has_full"] and sides[0] == "for" and sides[-2:] == ["against", "against"], "what can go wrong, and the caution, last"
    assert card["why"]["full"]["sentences"][0]["es"] == card["why"]["es"], "the first sentence is the card's"
    assert card["why"]["full"]["data_at"].startswith("2031-05-10T10:18")
    assert all(set(s) == {"es", "en", "refs", "side"} for s in card["why"]["full"]["sentences"]), "exactly what the contract draws"

    listed = data(owner, "/api/v1/picks", preview="shadow", hours=168)
    lone = next(c for c in listed["picks"] if c["pick_id"] == pick)
    assert lone["why"]["has_full"] and "full" not in lone["why"] and lone["why"]["es"] == card["why"]["es"]
    unbacked = next((c for c in listed["picks"] if c["pick_id"] == other), None)
    assert unbacked is None or ("has_full" not in unbacked["why"] and unbacked["why"]["es"] is None)


def keep_key(db: Any, pick: int) -> tuple[int, str, str, Any]:
    row = db.execute("SELECT fixture_id, market_key, selection, line FROM picks.picks WHERE id = %s", (pick,)).fetchone()
    assert row is not None
    return int(row[0]), str(row[1]), str(row[2]), row[3]
