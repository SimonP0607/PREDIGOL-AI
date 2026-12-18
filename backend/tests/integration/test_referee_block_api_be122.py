"""BE-122 (PM-08-02) over the real application: ``GET /matches/{id}/referee`` answers 404 while ``FBI_REFEREE_BLOCK`` is off; on, the block of
the referee named for the match with his three figures against his league, a figure the matrix does not grade B or better without its
numbers, and ``not_available`` with the reason when there is nothing to draw (no referee named, a league short of B, an unknown match)."""

from __future__ import annotations

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.people import referees as store
from tests.integration import test_referee_identity_store as identity_store
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_referee_block import levels, played
from tests.integration.test_referee_identity_store import World

pytestmark = pytest.mark.integration
world = identity_store.world
ROUTE = "/api/v1/matches/{f}/referee"


def client(db: psycopg.Connection) -> TestClient:
    app = signed_in(create_app(), "USER")
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE)


def oliver(w: World) -> int:
    """Michael Oliver's twelve matches and Anthony Taylor's eight in England, then a match of Oliver's 40 days on."""
    mine = [w.match("England", d, "Michael Oliver" if d % 2 else "M. Oliver", "England" if d % 2 else None) for d in range(1, 13)]
    others = [w.match("England", d, "Anthony Taylor", "England", hour=18) for d in range(1, 9)]
    for k, fid in enumerate(mine):
        played(w, fid, cards=(2, 0, 2, 1 if k == 0 else 0), penalties=1 if k < 3 else 0, shootout=2 if k == 5 else 0)
    for fid in others:
        played(w, fid, cards=(1, 0, 1, 0))
    target = w.match("England", 40, "Michael Oliver", "England")
    store.build(w.db, apply=True)
    return target


def test_off_the_route_answers_404(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FBI_REFEREE_BLOCK", raising=False)
    clear_cache()
    target = oliver(world)
    levels(world, world.seasons["England"], referee="A", yellow_cards="A", events="B")
    assert client(world.db).get(ROUTE.format(f=target)).status_code == 404


def test_on_the_block_of_the_referee_against_his_league(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", "1")
    clear_cache()
    target = oliver(world)
    levels(world, world.seasons["England"], referee="A", yellow_cards="A", events="B")
    answer = client(world.db).get(ROUTE.format(f=target))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    assert body["status"] == "ok"
    data = body["data"]
    assert data["state"] == "construido" and data["exposed"] is True and data["version"] == "referee-block-v1"
    assert data["referee"]["name"] == "Michael Oliver" and data["matches"] == 12
    f = {x["key"]: x for x in data["figures"]}
    assert f["cards_per_match"]["value"] == pytest.approx(round(49 / 12, 3)) and f["cards_per_match"]["n"] == 12
    assert f["penalty_share"]["value"] == pytest.approx(0.25), "the shoot-out is not a penalty awarded"
    assert f["cards_per_match"]["league"] == {"n": 20, "value": pytest.approx(round(65 / 20, 3))}
    assert all(x["interval95"] is not None for x in data["figures"])
    assert data["visibility"] == {"cards_per_match": "visible", "red_card_share": "visible", "penalty_share": "visible"}


def test_a_league_short_of_b_sends_no_figure(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", "1")
    clear_cache()
    target = oliver(world)
    levels(world, world.seasons["England"], referee="C", yellow_cards="A", events="A")
    body = client(world.db).get(ROUTE.format(f=target)).json()
    assert body["status"] == "not_available" and body["reason"] == "sin_cobertura"
    assert body["data"]["state"] == "construido"
    assert all(x["value"] is None and x["interval95"] is None and x["league"]["value"] is None for x in body["data"]["figures"])


def test_only_the_figure_short_of_b_loses_its_numbers(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", "1")
    clear_cache()
    target = oliver(world)
    levels(world, world.seasons["England"], referee="A", yellow_cards="A", events="C")
    body = client(world.db).get(ROUTE.format(f=target)).json()
    assert body["status"] == "ok"
    f = {x["key"]: x for x in body["data"]["figures"]}
    assert f["penalty_share"]["value"] is None and body["data"]["visibility"]["penalty_share"] == "sin_cobertura"
    assert f["cards_per_match"]["value"] is not None and f["red_card_share"]["value"] is not None


def test_no_referee_named_and_an_unknown_match(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FBI_REFEREE_BLOCK", "1")
    clear_cache()
    fid = world.fixture("Spain", 3)
    levels(world, world.seasons["Spain"], referee="A", yellow_cards="A", events="A")
    body = client(world.db).get(ROUTE.format(f=fid)).json()
    assert body["status"] == "not_available" and body["reason"] == "sin_arbitro"
    assert body["data"]["referee"] is None and body["data"]["figures"] == []
    assert client(world.db).get(ROUTE.format(f=999_999_999)).status_code == 404
