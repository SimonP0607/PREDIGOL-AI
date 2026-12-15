"""IA-231 (lámina P01 of the list of matches): each match of ``GET /matches`` says PrediGol's result forecast as its own page shows it and whether
its Picks tab shows a reader a pick now - on a real database with a pick in every state (the world of ``test_pick_states``), rolled back.

Nothing is computed for the list: the forecast is the newest 1X2 set of the store the match page reads, and the mark of the pick is the board
of the Picks page as a reader gets it («solo verde», UX-002)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest

from fbi.api.repositories.fixtures import FixtureFilter
from fbi.api.services import forecast as forecast_service
from fbi.api.services import match_list, product
from fbi.api.services import matches as matches_service
from tests.integration.conftest import Seed
from tests.integration.test_pick_states import NOW, World, client, data, world  # noqa: F401  (``world`` is the fixture)

pytestmark = pytest.mark.integration


def forecast(w: World, seed: Seed, name: str, probs: dict[str, str], *, hours_ago: float = 2, calibration: str = "CALIBRATED",
             version: str = forecast_service.VERSION) -> None:
    """One set of the result forecast of a match, written together as the worker writes it (a calibrated one with its calibrator)."""
    calibrator = None
    if calibration == "CALIBRATED":
        found = w.db.execute("SELECT id FROM intel.calibrators WHERE market_key = '1X2' AND version = 'ia231'").fetchone()
        calibrator = found[0] if found is not None else w.db.execute(
            "INSERT INTO intel.calibrators (market_key, model_name, method, version, params, known_at, fitted_at, n_train, train_hash, wf, "
            "gate) VALUES ('1X2', 'dixon_coles', 'logit2', 'ia231', '{}'::jsonb, %s, %s, 500, 'h', '{}'::jsonb, '{}'::jsonb) RETURNING id",
            (NOW - timedelta(days=3), NOW - timedelta(days=3))).fetchone()[0]  # type: ignore[index]
    for selection, p in probs.items():
        w.db.execute(
            "INSERT INTO models.match_forecasts (version, known_at, fixture_id, family, market_key, selection, line, model_name, "
            "model_version_id, data_cutoff_ts, p_model, p, calibration, calibrator_id, basis, input_hash, code_version) "
            "VALUES (%s, %s, %s, 'RESULT', '1X2', %s, 0, 'dixon_coles', %s, %s, %s, %s, %s, %s, %s, 'ia231', 'ia231')",
            (version, NOW - timedelta(hours=hours_ago), w.fixtures[name], selection, seed.model_version_id, NOW - timedelta(days=1),
             Decimal(p), Decimal(p), calibration, calibrator, "champion" if calibration == "CALIBRATED" else "no_champion"))


def listed(w: World, **params: Any) -> dict[str, dict[str, Any]]:
    names = {v: k for k, v in w.fixtures.items()}
    rows = data(client(w.db), "/api/v1/matches", limit=200, **params)
    return {names[r["id"]]: r for r in rows if r["id"] in names}


def test_the_list_marks_exactly_the_matches_whose_picks_a_reader_is_shown(world: World) -> None:  # noqa: F811
    board = data(client(world.db), "/api/v1/picks", hours=168)
    shown = {p["fixture_id"] for p in board["picks"]} | {p["fixture_id"] for p in board["started"]}
    got = listed(world)
    assert set(got) == set(world.fixtures), "the seven matches of the world are in the list"
    assert {name for name, r in got.items() if r["has_pick"]} == {name for name, fid in world.fixtures.items() if fid in shown}
    assert got["A"]["has_pick"] and got["D"]["has_pick"], "recommended now: the Picks tab shows them"
    assert got["K"]["has_pick"], "taken before the kick-off of a match of today: «Ya empezaron hoy» shows it"
    for name, why in (("B", "downgraded by the review"), ("C", "rejected by the review"), ("E", "no value at the best price now"),
                      ("S", "a pick in evaluation is never a pick of a reader")):
        assert got[name]["has_pick"] is False, why


def test_the_mark_follows_the_board_when_the_review_is_applied(world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    world.enforce(monkeypatch)
    board = data(client(world.db), "/api/v1/picks", hours=168)
    shown = {p["fixture_id"] for p in board["picks"]} | {p["fixture_id"] for p in board["started"]}
    assert {r["id"] for r in listed(world).values() if r["has_pick"]} == shown & set(world.fixtures.values())


def test_the_owners_preview_never_reaches_the_list(world: World) -> None:  # noqa: F811
    """The list is one answer for everyone: it reads the board a reader gets, whoever asks."""
    admin = data(client(world.db, "SUPER_ADMIN"), "/api/v1/matches", limit=200)
    by_id = {r["id"]: r for r in admin}
    assert by_id[world.fixtures["S"]]["has_pick"] is False and by_id[world.fixtures["B"]]["has_pick"] is False
    assert match_list.with_pick(world.db) >= {world.fixtures["A"], world.fixtures["D"]}


def test_the_forecast_of_the_list_is_the_one_of_the_match_page(world: World, seed: Seed) -> None:  # noqa: F811
    forecast(world, seed, "A", {"Home": "0.300000", "Draw": "0.300000", "Away": "0.400000"}, hours_ago=5)
    forecast(world, seed, "A", {"Home": "0.512300", "Draw": "0.262100", "Away": "0.225600"}, hours_ago=2)  # the newest set
    got = listed(world)
    page = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}/forecast")
    market = next(m for m in page["forecast"]["data"] if m["market"] == "1X2")
    on_page = {o["selection"]: Decimal(str(o["probability"])) for o in market["outcomes"]}
    mine = got["A"]["forecast"]
    assert {k: Decimal(str(mine[k])) for k in ("home", "draw", "away")} == {"home": on_page["Home"], "draw": on_page["Draw"],
                                                                           "away": on_page["Away"]}
    assert Decimal(str(mine["home"])) == Decimal("0.512300"), "the newest set, untouched"
    assert mine["calibration"] == market["calibration"] == "CALIBRATED", "the page's own label (IA-394: a reader's is calibrated)"
    assert mine["known_at"] == market["known_at"]
    assert got["D"]["forecast"] is None, "a match without a forecast says none"


def test_a_forecast_a_reader_may_not_see_never_reaches_the_list(world: World, seed: Seed,  # noqa: F811
                                                                 monkeypatch: pytest.MonkeyPatch) -> None:
    forecast(world, seed, "A", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"})
    forecast(world, seed, "B", {"Home": "0.6", "Draw": "0.4"})  # an incomplete set: the list draws three or none
    forecast(world, seed, "C", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"}, version="family-v1")  # research, never a reader's
    forecast(world, seed, "D", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"}, hours_ago=-1)  # made after «now»: not known yet
    got = listed(world)
    assert got["A"]["forecast"] is not None
    assert got["B"]["forecast"] is None and got["C"]["forecast"] is None and got["D"]["forecast"] is None
    monkeypatch.setenv(forecast_service.USERS_SWITCH, "0")
    assert listed(world)["A"]["forecast"] is None, "FBI_FORECAST_USERS=0 hides it in the list as on the page"
    page = client(world.db).get(f"/api/v1/matches/{world.fixtures['A']}/forecast").json()
    assert page["data"] is None, "and the page says the same"


def test_an_uncalibrated_set_reaches_neither_the_list_nor_the_page_ia394(world: World, seed: Seed) -> None:  # noqa: F811
    """IA-394 (the owner, 15-dec-2026: «NO PUBLICAR PROBABILIDADES SIN CALIBRAR»): the newest set uncalibrated, the list shows no forecast
    for the match - not an older calibrated one either - and the page says there is none to show."""
    forecast(world, seed, "A", {"Home": "0.4", "Draw": "0.3", "Away": "0.3"}, hours_ago=5)  # an older calibrated set
    forecast(world, seed, "A", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"}, calibration="UNCALIBRATED")  # the newest
    assert listed(world)["A"]["forecast"] is None
    page = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}/forecast")
    assert (page["forecast"]["status"], page["forecast"]["code"], page["forecast"]["data"]) == ("not_available", "not_calibrated", [])


def test_every_other_answer_that_carries_a_match_leaves_the_two_out(world: World, seed: Seed) -> None:  # noqa: F811
    forecast(world, seed, "A", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"})
    one = data(client(world.db), f"/api/v1/matches/{world.fixtures['A']}")
    assert one["match"]["forecast"] is None and one["match"]["has_pick"] is False, "the match's own page has its routes for both"


def test_the_list_the_analyst_reads_stays_without_the_marks(world: World, seed: Seed) -> None:  # noqa: F811
    """``matches.list_matches`` is a tool of the console's analyst, which may not reach the user layer: it never asks the board."""
    forecast(world, seed, "A", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"})
    plain = matches_service.list_matches(world.db, FixtureFilter(fixture_ids=[world.fixtures["A"]]), limit=5, offset=0, order="asc").data
    assert [(m.id, m.forecast, m.has_pick) for m in plain] == [(world.fixtures["A"], None, False)]
    assert listed(world)["A"]["has_pick"] and listed(world)["A"]["forecast"] is not None, "the product's list marks the same match"


def test_a_mark_that_cannot_be_read_leaves_the_list_answering_without_it(world: World, seed: Seed,  # noqa: F811
                                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    """The list of matches is the product's way in: a failure of the board of picks, or of the store of forecasts, costs its own mark only."""
    forecast(world, seed, "A", {"Home": "0.5", "Draw": "0.3", "Away": "0.2"})

    def broken_board(conn: Any, **k: object) -> None:
        conn.execute("SELECT 1 FROM picks.a_table_that_does_not_exist")  # a statement that fails: the transaction must stay usable

    monkeypatch.setattr(product, "picks_board", broken_board)
    got = listed(world)
    assert set(got) == set(world.fixtures) and not any(r["has_pick"] for r in got.values())
    assert got["A"]["forecast"] is not None, "the other mark is read all the same"
    assert world.db.execute("SELECT 1").fetchone() == (1,), "the request's transaction is still usable"
    monkeypatch.undo()
    monkeypatch.setattr(forecast_service, "result_forecasts", lambda *a, **k: 1 / 0)
    got = listed(world)
    assert got["A"]["forecast"] is None and got["A"]["has_pick"], "and the other way round"


def test_an_empty_page_asks_the_board_nothing(world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    def boom(*a: object, **k: object) -> None:
        raise AssertionError("the board is not read for a list with no match")
    monkeypatch.setattr(product, "picks_board", boom)
    assert data(client(world.db), "/api/v1/matches", competition_id=999_999_999) == []
