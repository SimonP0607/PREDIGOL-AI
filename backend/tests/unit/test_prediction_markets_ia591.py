"""IA-591 (the owner, 26-dic-2026: the prediction markets «como Kalshi y polymarket»): what is asked for and what it costs, which match of PrediGol an event
is, what the comparison counts and that no reader, no pick and no parlay reads any of it. Pure: no database, no network."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
import yaml
from scripts import ia_prediction_markets as tool

from fbi.ingestion import prediction_markets as pm
from fbi.ops import flow, job_book, run_watchdog
from fbi.providers.the_odds_api.parse import parse_events

from .test_the_odds_api import book, event

ROOT = Path(__file__).resolve().parents[2]
AT = datetime(2026, 12, 27, 10, 37, tzinfo=UTC)


def fixture(i: int, home: str, away: str, kickoff: str) -> dict[str, Any]:
    return {"id": i, "provider_fixture_id": 10 * i, "league": 179, "home": home, "away": away, "kickoff_at": datetime.fromisoformat(kickoff)}


# ── what is asked for ───────────────────────────────────────────────────────────────────────────────────────────────

def test_the_file_asks_for_eleven_competitions_in_calls_of_one_credit() -> None:
    cfg = pm.config()
    assert len(cfg.competitions) == 11 and {"kalshi", "polymarket", "betfair_ex_eu", "pinnacle"} <= set(cfg.asked)
    assert len(cfg.asked) <= 10, "ten venues are one credit"
    assert 31 * len(cfg.competitions) <= 450, "a whole month of days fits in the budget the client keeps to"
    assert (cfg.kind_of("kalshi"), cfg.kind_of("smarkets"), cfg.kind_of("pinnacle"), cfg.kind_of("bet365")) == ("prediction", "exchange", "reference", None)


@pytest.mark.parametrize("change", [
    {"venues": {"prediction": [f"v{i}" for i in range(11)]}},
    {"venues": {"prediction": ["kalshi"], "exchange": ["kalshi"]}},
    {"venues": {}},
    {"competitions": [{"sport": "soccer_epl", "league": 39}, {"sport": "soccer_epl", "league": 40}]},
    {"competitions": [{"sport": "basketball_nba", "league": 1}]},
    {"ahead_days": 30},
])
def test_a_file_that_would_cost_more_or_mean_nothing_does_not_load(change: dict[str, Any]) -> None:
    found = yaml.safe_load(pm.CONFIG_FILE.read_text(encoding="utf-8"))
    pm.ConfigOf.model_validate(found)
    with pytest.raises(ValueError):
        pm.ConfigOf.model_validate({**found, **change})


def test_the_switch_only_knows_off_and_shadow() -> None:
    assert [pm.mode({} if v is None else {pm.SWITCH: v}) for v in (None, "off", "shadow", " Shadow ", "on", "1")] == ["off", "off", "shadow", "shadow", "off", "off"]
    line = next(x for x in (ROOT / "deploy" / "vps" / "switches.conf").read_text(encoding="utf-8").splitlines() if x.startswith(pm.SWITCH))
    assert line.split()[1:3] == ["off,shadow", "off"], "showing them is another decision of the owner's"


# ── which match it is ───────────────────────────────────────────────────────────────────────────────────────────────

def test_a_club_the_two_write_differently_is_found_by_its_alias_and_no_other_is_taken_for_it() -> None:
    spl = next(c for c in pm.config().competitions if c.sport == "soccer_spl")
    ours = [fixture(1, "Heart of Midlothian", "Hibernian", "2026-12-27T12:00:00+00:00"), fixture(2, "St Johnstone", "Heart of Midlothian", "2026-12-30T19:45:00+00:00"),
            fixture(3, "Dundee", "Dundee Utd", "2027-01-02T12:30:00+00:00")]

    def of(home: str, away: str, at: str) -> int | None:
        (e,) = parse_events([event(book("kalshi", 2.1, 3.5, 3.6, teams=(home, away)), home=home, away=away, at=at)])
        return pm.matched(e, ours, spl.aliases)

    assert [of("Hearts", "Hibernian", "2026-12-27T12:00:00Z"), of("St Johnstone", "Hearts", "2026-12-30T19:45:00Z"),
            of("Dundee FC", "Dundee United", "2027-01-02T12:30:00Z")] == [1, 2, 3]
    assert of("Hibernian", "Hearts", "2026-12-27T12:00:00Z") is None, "never flipped"
    assert of("Hearts", "Hibernian", "2026-12-28T12:00:00Z") is None, "another day"
    assert of("Rangers", "Celtic", "2026-12-27T12:00:00Z") is None


def test_an_events_prices_are_rows_of_the_venues_asked_for_and_the_lay_side_is_left_out() -> None:
    back = book("smarkets", 2.1, 3.5, 3.6)
    lay = {"key": "h2h_lay", "outcomes": [{"name": n, "price": 9.9} for n in ("Arsenal", "Chelsea", "Draw")]}
    back["markets"] = [*back["markets"], lay]  # type: ignore[misc]
    (e,) = parse_events([event(book("kalshi", 2.0, 3.4, 3.9), back, book("bet365", 2, 3, 4))])
    rows = pm.quotes(e, 7, pm.config())
    assert [(r["venue"], r["venue_kind"], r["home"], r["draw"], r["away"], r["fixture_id"]) for r in rows] == [
        ("kalshi", "prediction", Decimal("2.000"), Decimal("3.400"), Decimal("3.900"), 7), ("smarkets", "exchange", Decimal("2.100"), Decimal("3.500"), Decimal("3.600"), 7)]


# ── the job ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_job_has_its_row_its_deadline_and_its_place() -> None:
    assert pm.JOB in job_book.BOOKED_JOB_TYPES and run_watchdog.JOB_TIMEOUTS[pm.JOB] == timedelta(minutes=10) and pm.JOB in flow.STAGE_JOBS["sources"]
    assert job_book.job_type_of("prediction_markets_catch_up") == pm.JOB


def test_nothing_a_reader_sees_nor_a_pick_nor_a_parlay_names_these_tables() -> None:
    """In shadow: only the job that writes them and the owner's comparison."""
    named = re.compile(r"prediction_(?:quotes|reads)\b")
    found = {str(p.relative_to(ROOT)) for d in ("src", "apps", "scripts") for p in (ROOT / d).rglob("*.py") if named.search(p.read_text(encoding="utf-8"))}
    assert found == {"src/fbi/ingestion/prediction_markets.py", "scripts/ia_prediction_markets.py"}


# ── the comparison ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_margin_leaves_a_price_and_an_exchange_with_none_only_adds_up() -> None:
    house = {"home": "2.10", "draw": "3.40", "away": "3.50"}
    f = tool.fair(house)
    assert f is not None and sum(f.values()) == pytest.approx(1) and f["home"] > f["draw"] > f["away"]
    assert tool.margin(house) == pytest.approx(1 / 2.1 + 1 / 3.4 + 1 / 3.5 - 1)
    open_book = tool.fair({"home": "2.2", "draw": "3.6", "away": "3.8"})
    assert open_book is not None and sum(open_book.values()) == pytest.approx(1) and tool.margin({"home": 2.2, "draw": 3.6, "away": 3.8}) < 0  # type: ignore[operator]
    assert tool.fair({"home": "2.2", "draw": "3.6"}) is None and tool.fair({"home": "1", "draw": "3", "away": "3"}) is None and tool.margin({}) is None


def test_the_houses_are_the_middle_of_three_or_more_whole_ones() -> None:
    def house(i: int, *prices: str) -> list[dict[str, Any]]:
        return [{"house": i, "selection": s, "odds": o} for s, o in zip(("Home", "Draw", "Away"), prices, strict=False)]

    three = [*house(1, "2.0", "3.4", "4.0"), *house(2, "2.1", "3.4", "3.8"), *house(3, "1.9", "3.5", "4.4"), *house(4, "2.0", "3.3")]
    said = tool.consensus(three)
    assert said is not None and sum(said.values()) == pytest.approx(1) and 0.46 < said["home"] < 0.50
    assert tool.consensus([*house(1, "2.0", "3.4", "4.0"), *house(2, "2.1", "3.4", "3.8")]) is None, "two houses are no consensus"


def test_a_source_is_compared_on_the_matches_the_two_have() -> None:
    sure, even = {"home": 0.6, "draw": 0.25, "away": 0.15}, {"home": 0.4, "draw": 0.3, "away": 0.3}
    rows: list[dict[str, Any]] = [
        {"day": date(2026, 12, 1) + timedelta(days=i % 12), "happened": "home", "p": {tool.HOUSES: even, "kalshi": sure}} for i in range(40)]
    rows += [{"day": date(2026, 12, 1), "happened": "away", "p": {"kalshi": sure, "polymarket": sure}}]
    rows[0]["p"]["polymarket"] = sure
    told = {x["source"]: x for x in tool.compared(rows)}
    assert told["kalshi"]["matches"] == 40 and told["kalshi"]["log_loss"]["gap"] < 0 and told["kalshi"]["log_loss"]["high"] < 0
    assert told["polymarket"] == {"source": "polymarket", "matches": 1, "told": False}, "one match says nothing"
    assert [tool.result(*x) for x in ((2, 1), (0, 0), (0, 3))] == ["home", "draw", "away"]
    loss, brier = tool.losses(sure, "home")
    assert loss == pytest.approx(0.5108, abs=1e-4) and brier == pytest.approx(0.16 + 0.0625 + 0.0225)
