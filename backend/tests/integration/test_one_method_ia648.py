"""IA-648 on a real database: while the owner's preview shows the picks born from the reading of their match, nothing of the method of before is beside them - no parlay
of its legs on Inicio, on Picks or on Parlays, no pick of it on the Postpartido - and a reader's board, and the owner's with the switch off, stay as they were."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fbi.api.app import create_app
from fbi.api.cache import clear as clear_cache
from fbi.api.deps import get_db
from fbi.api.repositories import product as product_repo
from fbi.api.services import ai_layer, postmatch, product, records
from fbi.api.services import forecast as forecast_service
from fbi.picks.daily import DAY_TZ
from fbi.picks.ideas import job
from tests.integration.signed_in import SAME_SITE, signed_in
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import Match, asked, match  # noqa: F401  (the match with a reading, and how its board is asked)

pytestmark = pytest.mark.integration


@pytest.fixture()
def before(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every time the method of before is asked for something, by its name: what it answers is empty."""
    asked_of: list[str] = []

    def spy(name: str, answer: Any) -> Any:
        def ask(*_: Any, **__: Any) -> Any:
            asked_of.append(name)
            return answer
        return ask

    monkeypatch.setattr(records, "_parlay", spy("the day's parlays", None))
    monkeypatch.setattr(product_repo, "pick_candidates", spy("the parlay board", []))
    monkeypatch.setattr(product, "load_candidates", spy("the parlay built for him", []))
    return asked_of


ROUTES: tuple[tuple[str, dict[str, Any]], ...] = (("/daily", {"day": KO.astimezone(DAY_TZ).date().isoformat()}), ("/parlays/daily", {}), ("/parlays/multiday", {}))


def test_no_parlay_of_the_method_of_before_is_beside_the_new_picks(match: Match, monkeypatch: pytest.MonkeyPatch, before: list[str]) -> None:  # noqa: F811
    match.run(AT)
    for path, q in ROUTES:
        data = asked(match, monkeypatch, path, **q)
        assert before == [], path
        if path == "/daily":
            assert (data["daily_parlay"], data["multiday_parlay"], data["reason"], len(data["set"]["items"])) == (None, None, None, 2)
        else:
            assert (data["status"], data["legs"], data["source"]) == ("no_valid_parlay", [], "shadow_preview"), path


@pytest.mark.parametrize(("role", "mode"), [("USER", "on"), ("SUPER_ADMIN", "off"), ("SUPER_ADMIN", "shadow")])
def test_a_reader_and_the_owner_with_the_switch_off_keep_theirs(match: Match, monkeypatch: pytest.MonkeyPatch, before: list[str], role: str, mode: str) -> None:  # noqa: F811
    for path, q in ROUTES:
        asked(match, monkeypatch, path, role=role, mode=mode, **q)
    assert before.count("the day's parlays") == 2 and before.count("the parlay board") == 2


def test_the_day_before_is_open_while_one_of_its_picks_waits_for_its_result(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    after, played = (KO.astimezone(DAY_TZ).date() + timedelta(days=1)).isoformat(), KO + timedelta(hours=3)
    assert asked(match, monkeypatch, "/daily", at=played, day=after)["previous_day_open"] is True
    match.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (match.fid,))
    match.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 2, 0, %s)", (match.fid, KO + timedelta(hours=2)))
    job.run_pass(match.db, at=played, code_version="test", fixture_ids=[], commit=False)
    assert asked(match, monkeypatch, "/daily", at=played, day=after)["previous_day_open"] is False


def test_the_match_s_page_has_no_value_nor_pick_nor_card_of_the_method_of_before(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """The forecast's own section of the owner's view and «Análisis PrediGol»: what each is asked with, and what it answers."""
    match.run(AT)
    monkeypatch.setattr(forecast_service, "now", lambda: AT + timedelta(minutes=30))
    views: list[bool] = []
    was = ai_layer.match_analysis

    def seen(conn: Any, fixture_id: int, *, evaluation: bool) -> Any:
        views.append(evaluation)
        return was(conn, fixture_id, evaluation=evaluation)

    monkeypatch.setattr(ai_layer, "match_analysis", seen)
    for mode, theirs in (("on", False), ("shadow", True), ("off", True)):
        said = asked(match, monkeypatch, f"/matches/{match.fid}/forecast", mode=mode)
        assert (said["value"] is not None, said["picks"] is not None, len(said["forecast"]["data"]) > 0) == (theirs, theirs, True), mode
        answered(match, monkeypatch, f"/matches/{match.fid}/analysis", mode=mode)
    assert views == [False, True, True]


def test_how_you_are_doing_counts_the_picks_his_board_shows(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    played = KO + timedelta(hours=3)

    def ours(mode: str) -> tuple[dict[str, Any], dict[str, Any]]:
        groups = asked(match, monkeypatch, "/me/history", at=played, mode=mode, period="7d")["groups"]
        return groups["predigol_picks"], groups["predigol_parlays"]

    assert [(g["total"], g["pending"]) for g in ours("on")] == [(2, 2), (0, 0)]
    match.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (match.fid,))
    match.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 2, 0, %s)", (match.fid, KO + timedelta(hours=2)))
    job.run_pass(match.db, at=played, code_version="test", fixture_ids=[], commit=False)
    picks, _ = ours("on")
    assert (picks["total"], picks["won"], picks["lost"], picks["pending"]) == (2, 1, 1, 0)
    assert [g["total"] for g in ours("shadow")] == [0, 0], "the ones of before, and there are none here"


def answered(match: Match, monkeypatch: pytest.MonkeyPatch, path: str, *, mode: str) -> Any:  # noqa: F811
    monkeypatch.setenv(job.SWITCH, mode)
    clear_cache()
    app = signed_in(create_app(), "SUPER_ADMIN")
    app.dependency_overrides[get_db] = lambda: match.db
    r = TestClient(app, headers=SAME_SITE).get(f"/api/v1{path}", params={"preview": "shadow"})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def told(match: Match, monkeypatch: pytest.MonkeyPatch, at: datetime, *, mode: str = "on") -> list[dict[str, Any]]:  # noqa: F811
    monkeypatch.setattr(postmatch, "now", lambda: at)
    return list(answered(match, monkeypatch, f"/matches/{match.fid}/postmatch", mode=mode)["published"])


def test_the_after_match_tells_how_the_picks_of_its_reading_ended(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    after = KO + timedelta(hours=3)
    assert [(p["market_key"], p["selection"], p["result"]) for p in told(match, monkeypatch, after)] == [("1X2", "Home", None), ("OU", "Over", None)]
    match.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (match.fid,))
    match.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, 2, 0, %s)", (match.fid, KO + timedelta(hours=2)))
    job.run_pass(match.db, at=after, code_version="test", fixture_ids=[], commit=False)
    found = told(match, monkeypatch, after)
    assert [(p["market_key"], p["result"], float(p["p_model"]), p["status"], p["analysed"], p["causes"]) for p in found] == [
        ("1X2", "win", 0.5, "shadow", False, []), ("OU", "loss", 0.62, "shadow", False, [])]
    assert told(match, monkeypatch, after, mode="shadow") == [], "while they are only kept, the page is the one of before"
