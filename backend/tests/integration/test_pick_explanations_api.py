"""IA-255: the explanations kept when a pick was first seen (IA-254), read in the Admin Console. Reading only; SUPER_ADMIN only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.deps import get_db
from fbi.chronicle import pick_explanation_job as job
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_pick_states import World, stored_parlay
from tests.integration.test_pick_states import world as world

pytestmark = pytest.mark.integration

LIST = "/api/v1/admin/intelligence/explanations"
SHADOW = {"decision": None, "enforced": False, "mode": "shadow"}


def client(db: psycopg.Connection[Any], role: str = "SUPER_ADMIN") -> TestClient:
    app = signed_in(create_app(), role)
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, headers=SAME_SITE, raise_server_exceptions=False)


def keep(world: World) -> None:
    stored_parlay(world, "daily", {"S": SHADOW, "D": SHADOW})
    job.run(world.db, at=datetime.now(UTC), mode_word="shadow", code_version="test")


def test_before_anything_is_kept_the_list_says_sin_dato(world: World) -> None:
    body = client(world.db).get(LIST).json()["data"]
    assert body["available"] is True and body["no_data"] == "sin dato" and body["reason"] == "aun_no_se_guarda_ninguna"
    assert body["totals"]["stored"] == 0 and body["items"] == [] and body["next_cursor"] is None


def test_the_list_counts_what_was_kept_and_shows_the_newest_with_their_match(world: World) -> None:
    keep(world)
    body = client(world.db).get(LIST).json()["data"]
    t = body["totals"]
    assert t["stored"] >= 2 and t["stored"] == t["not_rebuildable"] and t["rebuildable"] == 0, "a world with no statistics: none rebuildable"
    assert sum(t["by_verdict"].values()) == t["stored"]
    ids = [i["pick_id"] for i in body["items"]]
    assert ids == sorted(ids, reverse=True) and world.picks["S"] in ids and world.picks["D"] in ids
    first = body["items"][0]
    assert {"home", "away", "kickoff_at", "market_key", "selection", "odds", "verdict", "conflicts", "rebuildable", "built_at"} <= set(first)
    assert first["built_at"] < first["kickoff_at"]


def test_filters_and_the_cursor_page_the_list(world: World) -> None:
    keep(world)
    c = client(world.db)
    assert c.get(LIST, params={"rebuildable": "true"}).json()["data"]["items"] == []
    every = c.get(LIST).json()["data"]["items"]
    page = c.get(LIST, params={"limit": 1}).json()["data"]
    assert len(page["items"]) == 1 and page["next_cursor"] == page["items"][0]["pick_id"]
    rest = c.get(LIST, params={"limit": 50, "cursor": page["next_cursor"]}).json()["data"]["items"]
    assert [i["pick_id"] for i in page["items"] + rest] == [i["pick_id"] for i in every]
    verdict = every[0]["verdict"]
    only = c.get(LIST, params={"verdict": verdict}).json()["data"]["items"]
    assert only and all(i["verdict"] == verdict for i in only)
    assert c.get(LIST, params={"verdict": "otra"}).status_code == 422


def test_one_pick_is_returned_exactly_as_it_was_kept(world: World) -> None:
    keep(world)
    pick = world.picks["D"]
    body = client(world.db).get(f"{LIST}/{pick}").json()["data"]
    assert body["pick_id"] == pick and body["kept_before_kickoff"] is True and body["version"] == "pick-explanation-v2"
    assert body["explanation"]["pick_id"] == pick and body["explanation"]["verdict"] == body["verdict"]
    assert set(body["basic"]) == {"es", "en", "hash"} and len(body["basic"]["es"]["sections"]) == 11
    stored = world.db.execute("SELECT explanation FROM ai.pick_explanations WHERE pick_id = %s", (pick,)).fetchone()
    assert stored is not None and stored[0] == body["explanation"], "nothing is recomputed on the way out"


def test_a_pick_with_nothing_kept_is_a_404_and_a_reader_gets_403(world: World) -> None:
    keep(world)
    assert client(world.db).get(f"{LIST}/999999999").status_code == 404
    assert client(world.db, "USER").get(LIST).status_code == 403
    assert client(world.db, "USER").get(f"{LIST}/{world.picks['D']}").status_code == 403


def test_the_read_writes_nothing(world: World) -> None:
    keep(world)
    before = world.db.execute("SELECT count(*), max(built_at) FROM ai.pick_explanations").fetchone()
    c = client(world.db)
    c.get(LIST)
    c.get(f"{LIST}/{world.picks['D']}")
    assert world.db.execute("SELECT count(*), max(built_at) FROM ai.pick_explanations").fetchone() == before


def test_ia270_the_card_carries_its_why_and_without_one_it_is_not_a_pick(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """C-01/C-18: with ``FBI_PICK_WHY`` in shadow each card carries the why of its kept explanation and the board counts the picks nothing
    backs; with ``on`` those are not shown, not even in the owner's preview. Off, nothing is read."""
    from tests.integration.test_pick_states import data

    keep(world)
    kept = dict(world.db.execute("SELECT pick_id, verdict FROM ai.pick_explanations").fetchall())
    assert kept and set(kept.values()) == {"sin_respaldo"}, "a world without statistics: nothing backs its picks"
    owner = client(world.db)
    monkeypatch.delenv("FBI_PICK_WHY", raising=False)
    off = data(owner, "/api/v1/picks", preview="shadow", hours=168)
    assert off["without_why"] is None and all(c["why"] is None for c in off["picks"])
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    shadow = data(owner, "/api/v1/picks", preview="shadow", hours=168)
    marked = {c["pick_id"]: c["why"] for c in shadow["picks"]}
    assert marked and all(w is not None for w in marked.values())
    assert {i for i, w in marked.items() if w["verdict"] == "sin_respaldo"} == set(kept) & set(marked)
    assert all(w["es"] is None for i, w in marked.items() if i in kept), "nothing backs it: no sentence is made up"
    # IA-296: this world has no statistics at all - nothing was judged, so the rule takes nothing out and the card says the data are short
    assert all(w["no_statistics"] for i, w in marked.items() if i in kept)
    assert shadow["without_why"] == 0
    monkeypatch.setenv("FBI_PICK_WHY", "on")
    on = data(owner, "/api/v1/picks", preview="shadow", hours=168)
    assert {c["pick_id"] for c in on["picks"]} == set(marked), "a gap of the data never takes a pick out"


def test_ia276_each_card_says_what_the_news_of_its_match_mean_for_it(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """C-21: with ``FBI_PICK_WHY`` in shadow each card carries the news of its match - a home absence is a risk for «Home» - and an empty
    list is «sin noticias»; off, nothing."""
    from tests.integration.test_news_api import evidence
    from tests.integration.test_pick_states import data

    home = int(world.db.execute("SELECT home_team_id FROM core.fixtures WHERE id = %s", (world.fixtures["A"],)).fetchone()[0])  # type: ignore[index]
    evidence(world.db, world.fixtures["A"], home, status="CONFIRMED", claim="El portero titular local es baja por lesión.")
    owner = client(world.db)
    monkeypatch.delenv("FBI_PICK_WHY", raising=False)
    assert all(c["news"] is None for c in data(owner, "/api/v1/picks", preview="shadow", hours=168)["picks"])
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    cards = {c["pick_id"]: c for c in data(owner, "/api/v1/picks", preview="shadow", hours=168)["picks"]}
    a = cards[world.picks["A"]]
    assert a["selection"] == "Home" and [(n["relation"], n["level"]) for n in a["news"]] == [("riesgo", "confirmada")]
    assert all(c["news"] == [] for i, c in cards.items() if c["fixture_id"] != world.fixtures["A"]), "the other matches: «sin noticias»"


def test_ia277_a_shadow_is_never_shown_to_a_reader_and_the_owner_can_review_a_sample(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """In shadow the why, the news and the plausibility mark reach the owner's preview only; the sample lists the kept whys with defects."""
    from tests.integration.test_pick_states import data

    keep(world)
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    monkeypatch.setenv("FBI_PICK_DISPLAY_PROB", "shadow")
    reader = data(client(world.db, "USER"), "/api/v1/picks", hours=168)
    assert reader["picks"] and all(c["why"] is None and c["news"] is None and c["plausibility"] is None for c in reader["picks"])
    assert reader["without_why"] is None
    owner = data(client(world.db), "/api/v1/picks", preview="shadow", hours=168)
    assert any(c["why"] is not None for c in owner["picks"])
    body = client(world.db).get("/api/v1/admin/intelligence/picks/why-sample", params={"n": 10}).json()["data"]
    assert body["available"] and body["totals"]["items"] >= 1 and all("defects" in i for i in body["items"])
    assert body["totals"].get("sin_porque", 0) == body["totals"]["items"] - body["totals"]["with_why"]
    assert client(world.db, "USER").get("/api/v1/admin/intelligence/picks/why-sample").status_code in (401, 403)


def test_ia278_the_reader_route_of_por_que_estas_dos_follows_the_switch(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """«Por qué estas dos» for the parlay a page shows: 404 with FBI_PICK_WHY off; the owner's preview only in shadow; readers with on. Each
    leg carries the same why as its pick's card."""
    from tests.integration.test_pick_states import data

    keep(world)
    owner, reader = client(world.db), client(world.db, "USER")
    monkeypatch.delenv("FBI_PICK_WHY", raising=False)
    assert reader.get("/api/v1/parlays/daily/why").status_code == 404
    monkeypatch.setenv("FBI_PICK_WHY", "shadow")
    assert reader.get("/api/v1/parlays/daily/why").status_code == 404, "a shadow is never shown to a reader"
    body = data(owner, "/api/v1/parlays/daily/why", preview="shadow")
    board = data(owner, "/api/v1/parlays/daily", preview="shadow")
    assert body["version"] == "parlay-why-v2" and [leg["pick_id"] for leg in body["legs"]] == [leg["pick_id"] for leg in board["legs"]]
    assert "Un solo fallo pierde el parlay entero." in body["combination_es"]
    if board["status"] == "ok" and board["independence"] == "distinct_fixtures_and_teams":
        market = 1.0
        for leg in board["legs"]:
            market *= float(leg["p_market"])
        assert body["one_in"] == max(1, round(1 / market)), "IA-290: «1 de cada N» is the market's, not the model's"
    cards = {c["pick_id"]: c for c in data(owner, "/api/v1/picks", preview="shadow", hours=168)["picks"]}
    for leg in body["legs"]:
        if leg["pick_id"] in cards and cards[leg["pick_id"]]["why"] is not None:
            assert leg["es"] == cards[leg["pick_id"]]["why"]["es"], "one source: the leg says what the pick's card says"
    monkeypatch.setenv("FBI_PICK_WHY", "on")
    assert reader.get("/api/v1/parlays/daily/why").status_code == 200
