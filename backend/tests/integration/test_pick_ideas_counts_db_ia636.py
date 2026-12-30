"""IA-636 on a real database: a corner in evaluation is given with the page's figure though one house alone prices it, kept in its own catalogue, settled on the corners of
the match, closed with the last price of that house, graded reason by reason and shown to the owner in his list and never on the front."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest

from fbi.api.contracts.intelligence.base import Missing, Probability
from fbi.api.contracts.intelligence.market_probs import MarketProbsPrivate
from fbi.api.services import market_probs, reader_lines
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import job, settle
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import LATER, Match, asked, match, packet, private  # noqa: F401  (the match and its owner)
from tests.unit.idea_matches import counted

pytestmark = pytest.mark.integration

OVER = 0.57
NOTHING = Missing(missing_reason="sin_datos")


def many_corners() -> dict[str, Any]:
    """A match whose goals and result say nothing, and whose last matches had corners and shots."""
    c = packet()
    c["form"]["home"] |= {"sequence": "WLDWLL", "ppg": 1.17}
    c["form"]["away"] |= {"sequence": "LWDLWL", "ppg": 1.17}
    for side in ("home", "away"):
        c["dossier"]["teams"][side]["all"] |= {"xg_for": 1.3, "xg_against": 1.3, "over_2_5": 5}
    c["count_form"]["counts"] |= {"corners": counted(9.5, (8, 112), (7, 104)), "shots": counted(24.5, (6, 285), (7, 291))}
    return c


@pytest.fixture()
def corners(match: Match, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    """One house prices the corners, the page states them and the switch of the counts is on."""
    monkeypatch.setenv(job.COUNTS_SWITCH, "on")
    match.houses.odds |= {("CORNERS_OU", "Over"): ("1.95",), ("CORNERS_OU", "Under"): ("1.80",)}  # type: ignore[dict-item]
    build = market_probs.build

    def stated(conn: psycopg.Connection[Any], fixture_id: int, *, at: datetime, **more: Any) -> MarketProbsPrivate:
        def figure(selection: str) -> Probability:
            return Probability.of(OVER if selection == "Over" else 1 - OVER, calibration="calibrada", as_of=at - timedelta(minutes=5), origin=reader_lines.ORIGIN, evaluation=NOTHING,
                                  evaluation_version=NOTHING, interval=NOTHING)

        answer = build(conn, fixture_id, at=at, **more)
        items = [m if m.unit != "CORNERS_OU" else m.model_copy(update={"selections": [
            s.model_copy(update={"model": figure(s.selection), "figure_base": "calibrated_model_only"}) for s in m.selections]}) for m in answer.markets.items]
        return answer.model_copy(update={"markets": answer.markets.model_copy(update={"items": items})})

    monkeypatch.setattr(market_probs, "build", stated)
    match.packet(many_corners(), AT - timedelta(minutes=30))
    return match


def test_a_corner_is_given_apart_with_one_house_and_the_page_s_figure(corners: Match) -> None:
    report = corners.run(AT)
    assert (report.looked, report.readings, report.given, report.failed, report.unbacked) == (1, 2, 1, 0, []), "a reading of each catalogue"
    pick, = corners.rows("idea_picks")
    assert (pick["version"], pick["idea"], pick["family"], pick["market_key"], pick["selection"], str(pick["line"]), pick["houses"]) == (
        cat.COUNTS_VERSION, "muchos_corners", "corners", "CORNERS_OU", "Over", "9.50", 1)
    assert float(pick["p_page"]) == pytest.approx(OVER) and str(pick["min_odds"]) == "1.76" and len(pick["content"]["answers"]) == 10
    kept = {r["version"]: (r["outcome"], len(r["ideas"])) for r in corners.rows("pick_readings")}
    assert kept == {cat.VERSION: ("sin_pick", len(cat.IDEAS)), cat.COUNTS_VERSION: ("pick", len(cat.COUNT_IDEAS))}
    assert corners.run(AT + LATER).rows == 0, "a look that finds nothing new keeps nothing"


def test_it_is_withdrawn_when_its_price_falls_and_settled_on_the_corners_of_the_match(corners: Match) -> None:
    corners.run(AT)
    corners.houses.odds[("CORNERS_OU", "Over")] = ("1.70",)  # type: ignore[assignment]
    corners.run(AT + LATER)
    assert corners.life() == {"muchos_corners": [("publicado", "pase", None), ("retirado", "cuota", "precio_corto")]}
    corners.ends(0, 0)
    assert corners.settle(KO + timedelta(hours=3)).settled == 0, "nobody has counted them yet"
    payload = scalar(corners.db.execute("SELECT hash FROM raw.ingestion_payloads LIMIT 1"))
    for side, taken, shots in (("home", 7, 9), ("away", 4, 11)):
        corners.db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, shots, corners, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s, %s, %s)",
                           (corners.fid, side, shots, taken, payload, KO + timedelta(hours=2)))
    done = corners.settle(KO + timedelta(hours=7))
    assert (done.settled, done.graded) == (1, 1)
    result, = corners.rows("idea_pick_results")
    assert (result["status"], str(result["profit_units"])) == ("win", "0.9500")
    fair = settle.closes_of(corners.db, [(corners.fid, "CORNERS_OU", "Over", Decimal("9.5"))])[corners.fid, "CORNERS_OU", "Over", Decimal("9.5")].p_fair
    assert float(result["closing_fair"]) == pytest.approx(fair, abs=1e-6) and 0.5 < fair < 0.55 and result["detail"]["clv"] == pytest.approx(1.95 * fair - 1, abs=1e-5)
    assert {(g["code"], g["went"], g["seen"]) for g in corners.rows("idea_reason_grades")} == {("count_seen", True, True), ("shots_volume", True, False)}


def test_the_owner_sees_it_in_his_list_and_never_on_the_front(corners: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    corners.run(AT)
    board = asked(corners, monkeypatch, "/picks")
    card, = board["picks"]
    assert (card["market_key"], card["selection"], card["model"], card["bookmaker"]) == ("corners_over_under.FT.match", "Over", cat.COUNTS_VERSION, "Casa 1")
    assert board["top"] == [] and board["markets"] == [], "it is no filter of the page and no pick of the front"
    assert asked(corners, monkeypatch, "/daily", day=KO.date().isoformat()).get("set") is None
    sheet = private(corners, monkeypatch, f"/matches/{corners.fid}/idea-picks", at=AT + timedelta(minutes=5)).json()["data"]
    assert sheet["front"] == [] and [p["idea"]["apart"] for p in sheet["picks"]["items"]] == [True] and len(sheet["reading"]["ideas"]) == len(cat.EVERY)
    assert [p["selection"]["market_key"] for p in sheet["picks"]["items"]] == [card["market_key"]], "one key for a market, in the list and in the pick's own page (IA-656)"
    assert [i["idea"]["key"] for i in sheet["reading"]["ideas"]][:4] == ["superior", "superior", "abierto", "cerrado"], "the result and the goals first"


def test_nothing_of_a_count_is_read_without_its_switch(corners: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(job.COUNTS_SWITCH, "off")
    report = corners.run(AT)
    assert (report.readings, report.given) == (1, 0) and {r["version"] for r in corners.rows("pick_readings")} == {cat.VERSION}
    assert [job.with_counts({job.COUNTS_SWITCH: w}) for w in ("on", " ON ", "off", "shadow", "1", "")] == [True, True, False, False, False, False] and not job.with_counts({})


def test_the_two_catalogues_wait_together(corners: Match) -> None:
    corners.run(AT)
    assert job.due(corners.db, AT + timedelta(minutes=15)) == [corners.fid], "a match with a pick of either is looked at on every pass"
