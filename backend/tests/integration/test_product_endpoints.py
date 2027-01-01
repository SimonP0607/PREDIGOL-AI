"""Home, picks, parlays and best prices over HTTP, on a dataset where every number is known.

NOW is far from every other test's dates and the dataset is removed afterwards, so no
other test sees it. Nine fixtures, each with a pick on the home win:

    F1-F6   +2h .. +12h   qualified, fresh price 2.30 vs model 0.50  -> value (EV 0.15)
    F7      +30h          qualified, fresh price 2.30                -> value, multi-day only
    F8      +5h           qualified, price captured 5h ago           -> stale_price
    F9      +6h           qualified, price 1.70                      -> non_positive_ev
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from fbi.api.repositories import product as product_repo
from fbi.core.clock import FrozenClock, SystemClock, set_clock
from fbi.core.config import reset_cache
from fbi.picks.daily import CONSENSUS_LOOKBACK
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.signed_in import SAME_SITE, signed_in

NOW = datetime(2031, 3, 10, 12, 0, tzinfo=UTC)
PICK_COLS = (
    "candidate_id,fixture_id,market_key,selection,model_version_id,calibrator_id,"
    "feature_set_hash,data_cutoff_ts,decision_rule_version,code_version,bookmaker_id,"
    "market_odds,odds_captured_at,p_model,p_calibrated,p_calibrated_lo,p_calibrated_hi,"
    "p_market_fair,fair_odds,edge,price_edge,ev,ev_adjusted,kelly_fraction,stake_units,"
    "selection_reason"
)
PLAN: list[tuple[str, float, str, float]] = [
    # name, kickoff hours from NOW, best price now, price age in hours
    ("F1", 2, "2.30", 0.5), ("F2", 4, "2.30", 0.5), ("F3", 6, "2.30", 0.5), ("F4", 8, "2.30", 0.5),
    ("F5", 10, "2.30", 0.5), ("F6", 12, "2.30", 0.5), ("F7", 30, "2.30", 0.5),
    ("F8", 5, "2.30", 5.0), ("F9", 6.5, "1.70", 0.5),
]


@pytest.fixture(scope="module")
def dataset(migrated_database: str, seed: Seed) -> Iterator[dict[str, Any]]:
    ids: dict[str, Any] = {"fixtures": {}, "teams": [], "picks": {}}
    with psycopg.connect(migrated_database, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO core.competitions (provider_league_id,name,country,type,entity_scope,"
                    "competition_type,is_tracked,logo_url,flag_url,country_code) VALUES (77001,'Liga Test',"
                    "'Spain','league','club','domestic_league',true,'https://media.api-sports.io/football/leagues/"
                    "140.png','https://media.api-sports.io/flags/es.svg','ES') RETURNING id")
        ids["competition"] = scalar(cur)
        cur.execute("INSERT INTO core.competition_seasons (competition_id,season,is_current) VALUES (%s,2030,true) "
                    "RETURNING id", (ids["competition"],))
        season = scalar(cur)
        cur.execute(
            "INSERT INTO models.calibrators (model_version_id,market_key,scope,method,params,n_train,train_from,"
            "train_to,n_val,val_from,val_to,val_ece,val_mce,val_brier,val_logloss,reliability_weight) VALUES "
            "(%s,'1X2','global','isotonic','{}',1000,'2020-01-01','2024-06-30',500,'2024-07-01','2025-06-30',"
            "0.018,0.04,0.19,0.58,0.82) RETURNING id", (seed.model_version_id,))
        ids["calibrator"] = calibrator = scalar(cur)
        for n, (name, hours, price, age) in enumerate(PLAN):
            teams = []
            for side in ("H", "A"):
                cur.execute("INSERT INTO core.teams (provider_team_id,name,logo_url) VALUES (%s,%s,%s) RETURNING id",
                            (880000 + 2 * n + (side == "A"), f"{name}-{side}",
                             f"https://media.api-sports.io/football/teams/{880000 + 2 * n}.png"))
                teams.append(scalar(cur))
            ids["teams"].extend(teams)
            ko = NOW + timedelta(hours=hours)
            cur.execute("INSERT INTO core.fixtures (provider_fixture_id,competition_season_id,home_team_id,"
                        "away_team_id,kickoff_at) VALUES (%s,%s,%s,%s,%s) RETURNING id",
                        (990000 + n, season, teams[0], teams[1], ko))
            fid = scalar(cur)
            ids["fixtures"][name] = fid
            cutoff = NOW - timedelta(days=1)
            cur.execute("INSERT INTO models.predictions (fixture_id,model_version_id,calibrator_id,market_key,"
                        "selection,p_raw,p_calibrated,p_lo,p_hi,feature_set_hash,data_cutoff_ts) VALUES "
                        "(%s,%s,%s,'1X2','Home',0.50,0.50,0.45,0.55,'fh',%s) RETURNING id",
                        (fid, seed.model_version_id, calibrator, cutoff))
            prediction = scalar(cur)
            cur.execute("INSERT INTO picks.pick_candidates (run_id,fixture_id,prediction_id,market_key,selection,"
                        "bookmaker_id,market_odds,p_calibrated,p_market_fair,edge,price_edge,ev,ev_adjusted,decision)"
                        " VALUES (%s,%s,%s,'1X2','Home',%s,2.30,0.50,0.43,0.07,0.08,0.15,0.10,'selected') "
                        "RETURNING id", (seed.run_id, fid, prediction, seed.bookmaker_id))
            candidate = scalar(cur)
            cur.execute(
                f"INSERT INTO picks.picks ({PICK_COLS}) VALUES (%s,%s,'1X2','Home',%s,%s,'fh',%s,'shadow-rule-v2',"
                "'abc',%s,2.30,%s,0.50,0.50,0.45,0.55,0.43,2.0,0.07,0.08,0.15,0.10,0.11,1,'{}') RETURNING id",
                (candidate, fid, seed.model_version_id, calibrator, cutoff, seed.bookmaker_id,
                 cutoff + timedelta(minutes=5)))
            pick = scalar(cur)
            ids["picks"][name] = pick
            cur.execute("UPDATE picks.picks SET status = 'qualified', qualification = "
                        "'{\"qualified\": true}'::jsonb WHERE id = %s", (pick,))
            as_of = NOW - timedelta(hours=age)
            for sel, p_fair, odds in (("Home", "0.43", price), ("Draw", "0.28", "3.40"), ("Away", "0.29", "3.30")):
                cur.execute("INSERT INTO market.market_consensus (fixture_id,market_key,selection,line,as_of,"
                            "devig_method,p_fair,n_bookmakers,overround,best_odds,best_bookmaker_id) VALUES "
                            "(%s,'1X2',%s,0,%s,'shin',%s,5,0.05,%s,%s)",
                            (fid, sel, as_of, p_fair, odds, seed.bookmaker_id))
    yield ids
    with psycopg.connect(migrated_database, autocommit=True) as conn, conn.cursor() as cur:
        fids = list(ids["fixtures"].values())
        picks = list(ids["picks"].values())
        cur.execute("DELETE FROM picks.pick_events WHERE pick_id = ANY(%s)", (picks,))
        cur.execute("DELETE FROM picks.picks WHERE id = ANY(%s)", (picks,))
        cur.execute("DELETE FROM picks.pick_candidates WHERE fixture_id = ANY(%s)", (fids,))
        cur.execute("DELETE FROM models.predictions WHERE fixture_id = ANY(%s)", (fids,))
        cur.execute("DELETE FROM models.calibrators WHERE id = %s", (ids["calibrator"],))
        cur.execute("DELETE FROM core.fixtures WHERE id = ANY(%s)", (fids,))
        cur.execute("DELETE FROM core.teams WHERE id = ANY(%s)", (ids["teams"],))
        cur.execute("DELETE FROM core.competition_seasons WHERE competition_id = %s", (ids["competition"],))
        cur.execute("DELETE FROM core.competitions WHERE id = %s", (ids["competition"],))


@pytest.fixture()
def as_role(dataset: dict[str, Any], migrated_database: str) -> Iterator[Any]:
    mp = pytest.MonkeyPatch()
    mp.setenv("FBI_DATABASE_URL", migrated_database.replace("postgresql://", "postgresql+psycopg://"))
    reset_cache()
    set_clock(FrozenClock(NOW))
    from fbi.api.app import create_app

    clients: list[TestClient] = []

    def make(role: str) -> TestClient:
        c = TestClient(signed_in(create_app(), role), headers=SAME_SITE)
        clients.append(c)
        return c

    yield make
    for c in clients:
        c.close()
    set_clock(SystemClock())
    mp.undo()
    reset_cache()


def data(c: TestClient, path: str) -> dict[str, Any]:
    r = c.get(path)
    assert r.status_code == 200, f"{path}: {r.status_code} {r.text[:300]}"
    body: dict[str, Any] = r.json()["data"]
    return body


def test_the_daily_parlay_takes_the_five_best_legs_that_pass(as_role: Any, dataset: dict[str, Any]) -> None:
    p = data(as_role("USER"), "/api/v1/parlays/daily")
    assert p["status"] == "ok" and p["source"] == "qualified" and len(p["legs"]) == 5
    assert {leg["fixture_id"] for leg in p["legs"]} <= {dataset["fixtures"][f] for f in ("F1", "F2", "F3", "F4",
                                                                                         "F5", "F6")}
    assert p["eligible_legs"] == 6
    assert p["rejections"]["stale_price"] == 1 and p["rejections"]["non_positive_ev"] == 1
    assert Decimal(p["combined_odds"]) == (Decimal("2.30") ** 5).quantize(Decimal("0.01"))
    assert Decimal(p["probability_all_win"]) == (Decimal("0.5") ** 5).quantize(Decimal("0.000001"))
    assert p["independence"] == "distinct_fixtures_and_teams" and p["risk"] == "very_high"
    leg = p["legs"][0]
    assert leg["home"]["logo_url"].startswith("https://") and leg["competition"]["flag_url"].endswith("es.svg")
    assert Decimal(leg["ev"]) == Decimal("0.15")


def test_the_multiday_parlay_reaches_two_days(as_role: Any, dataset: dict[str, Any]) -> None:
    p = data(as_role("USER"), "/api/v1/parlays/multiday")
    assert p["status"] == "ok" and len(p["legs"]) == 7
    assert dataset["fixtures"]["F7"] in {leg["fixture_id"] for leg in p["legs"]}


def test_picks_are_re_priced_and_say_when_they_have_no_value_now(as_role: Any, dataset: dict[str, Any]) -> None:
    """Plan UX, B3 and UX-002 («solo verde»): a reader is shown what may be recommended - a pick without value at the best price
    now is NOT_RECOMMENDED and counted (``withheld``), in the list and on its own match alike; the owner's preview shows it with
    its state and the gate it fails."""
    user = as_role("USER")
    board = data(user, "/api/v1/picks")
    assert board["source"] == "qualified" and len(board["top"]) == 5 and board["reason"] is None
    by_fixture = {p["fixture_id"]: p for p in board["picks"]}
    assert len(by_fixture) == 7 and board["withheld"] == 2, "F8 (stale price) and F9 (no value) stay on their match"
    assert {(p["user_status"], p["status_reason"], p["context_pending"]) for p in board["picks"]} == {
        ("RECOMMENDED", "value", True)}, "the AI's review is not applied: the value rule alone, and it says so"
    good = by_fixture[dataset["fixtures"]["F1"]]
    assert good["value_now"] and good["freshness"] == "fresh" and Decimal(good["fair_odds"]) == Decimal("2.326")
    for name in ("F8", "F9"):
        on_match = data(user, f"/api/v1/picks?fixture_id={dataset['fixtures'][name]}&hours=168")
        assert (on_match["picks"], on_match["top"], on_match["withheld"], on_match["reason"]) == (
            [], [], 1, "no_value_now"), f"{name}: not even its own match shows a reader a pick that is not green"
    owner = as_role("SUPER_ADMIN")
    stale = data(owner, f"/api/v1/picks?fixture_id={dataset['fixtures']['F8']}&hours=168&preview=shadow")
    assert stale["withheld"] == 0 and len(stale["picks"]) == 1 and stale["top"] == []
    s = stale["picks"][0]
    assert s["value_now"] is False and s["value_reason"] == "stale_price" and s["freshness"] == "stale"
    assert (s["user_status"], s["status_reason"], s["context_pending"]) == ("NOT_RECOMMENDED", "no_value_now", False)
    poor = data(owner, f"/api/v1/picks?fixture_id={dataset['fixtures']['F9']}&hours=168&preview=shadow")["picks"][0]
    assert poor["value_now"] is False and poor["value_reason"] == "non_positive_ev" and Decimal(poor["ev"]) < 0
    assert poor["user_status"] == "NOT_RECOMMENDED"
    only_9 = data(user, "/api/v1/picks?max_odds=1.80")
    assert only_9["picks"] == [] and only_9["withheld"] == 1 and only_9["reason"] == "no_value_now"
    none = data(user, "/api/v1/picks?market=BTTS")
    assert none["picks"] == [] and none["withheld"] == 0 and none["reason"] == "no_picks_match_filters"


def candidates(conn: psycopg.Connection[Any]) -> dict[int, dict[str, Any]]:
    rows = product_repo.pick_candidates(conn, now=NOW, until=NOW + timedelta(hours=48), since=NOW - CONSENSUS_LOOKBACK, include_shadow=True)
    return {int(r["pick_id"]): dict(r) for r in rows}


def a_goals_pick(cur: psycopg.Cursor[Any], dataset: dict[str, Any], seed: Seed, fixture_id: int) -> int:
    """A second pick of a match, on «more than 2.5 goals» (in the caller's transaction, which it rolls back)."""
    cutoff = NOW - timedelta(days=1)
    cur.execute("INSERT INTO models.predictions (fixture_id,model_version_id,calibrator_id,market_key,selection,line,p_raw,"
                "p_calibrated,p_lo,p_hi,feature_set_hash,data_cutoff_ts) VALUES (%s,%s,%s,'OU','Over',2.5,0.55,0.55,0.50,0.60,'fh',%s) "
                "RETURNING id", (fixture_id, seed.model_version_id, dataset["calibrator"], cutoff))
    prediction = scalar(cur)
    cur.execute("INSERT INTO picks.pick_candidates (run_id,fixture_id,prediction_id,market_key,selection,line,bookmaker_id,"
                "market_odds,p_calibrated,p_market_fair,edge,price_edge,ev,ev_adjusted,decision) VALUES "
                "(%s,%s,%s,'OU','Over',2.5,%s,1.95,0.55,0.50,0.05,0.05,0.07,0.05,'selected') RETURNING id",
                (seed.run_id, fixture_id, prediction, seed.bookmaker_id))
    candidate = scalar(cur)
    cur.execute(f"INSERT INTO picks.picks ({PICK_COLS},line) VALUES (%s,%s,'OU','Over',%s,%s,'fh',%s,'shadow-rule-v2','abc',%s,1.95,"
                "%s,0.55,0.55,0.50,0.60,0.50,1.818,0.05,0.05,0.07,0.05,0.05,1,'{}',2.5) RETURNING id",
                (candidate, fixture_id, seed.model_version_id, dataset["calibrator"], cutoff, seed.bookmaker_id,
                 cutoff + timedelta(minutes=5)))
    return int(scalar(cur))


def test_a_pick_takes_the_newest_price_of_its_own_selection(dataset: dict[str, Any], seed: Seed, migrated_database: str) -> None:
    """BE-151: the price beside a pick is the newest consensus of its own match, market, selection and line, by the method asked and
    captured in the window, whatever else was captured; a pick without one stays in the list, without a price."""
    f1, f2, f3 = (dataset["fixtures"][n] for n in ("F1", "F2", "F3"))
    with psycopg.connect(migrated_database) as conn, conn.cursor() as cur:
        before = candidates(conn)
        too_old = -int(CONSENSUS_LOOKBACK.total_seconds() // 60) - 1
        cur.execute("DELETE FROM market.market_consensus WHERE fixture_id = %s", (f3,))
        for fid, market, selection, line, minutes, method, odds in (
            (f3, "1X2", "Home", "0", too_old, "shin", "2.20"),  # its only price, older than the window
            (f1, "1X2", "Home", "0", -10, "shin", "2.40"),    # the one to take
            (f1, "1X2", "Home", "0", 5, "shin", "9.90"),      # captured after the moment asked
            (f1, "1X2", "Home", "0", -5, "power", "7.70"),    # another method
            (f1, "AH", "Home", "0", -5, "shin", "1.60"),      # another market, with the same word and line
            (f2, "1X2", "Draw", "0", -5, "shin", "6.60"),     # another selection
            (f2, "OU", "Over", "2.5", -20, "shin", "1.95"),   # the line of the goals pick below
            (f2, "OU", "Over", "3.5", -5, "shin", "3.10"),    # another line of it, newer
        ):
            cur.execute("INSERT INTO market.market_consensus (fixture_id,market_key,selection,line,as_of,devig_method,p_fair,"
                        "n_bookmakers,overround,best_odds,best_bookmaker_id) VALUES (%s,%s,%s,%s,%s,%s,0.42,6,0.05,%s,%s)",
                        (fid, market, selection, line, NOW + timedelta(minutes=minutes), method, odds, seed.bookmaker_id))
        goals = a_goals_pick(cur, dataset, seed, f2)
        after = candidates(conn)
        conn.rollback()
    assert [k for k in after if k != goals] == list(before), "the same picks, in the same order"
    one, two, three = (dataset["picks"][n] for n in ("F1", "F2", "F3"))
    a = after[one]
    assert (a["best_odds"], a["p_fair"], a["n_bookmakers"], a["price_at"]) == (
        Decimal("2.40"), Decimal("0.42"), 6, NOW - timedelta(minutes=10))
    assert a["bookmaker_id"] == seed.bookmaker_id and a["bookmaker"] is not None
    assert after[two] == before[two], "the price of another selection is not its price"
    assert (after[goals]["line"], after[goals]["best_odds"]) == (Decimal("2.5"), Decimal("1.95")), "nor the price of another line"
    assert [after[three][k] for k in ("best_odds", "p_fair", "price_at", "bookmaker_id", "bookmaker", "n_bookmakers")] == [None] * 6
    rest = before.keys() - {one, two, three}
    assert rest and all(after[k] == before[k] for k in rest)


def test_reading_the_candidates_never_compares_every_pick_with_every_price(dataset: dict[str, Any], migrated_database: str) -> None:
    """BE-151: on a full day (4,464 picks) the join tried 18.7 million pairs and the builder ran past the API's 10 s limit. With the
    planner left only the join it had chosen there, no pair of a pick and another selection's price is tried."""
    def rejected(node: dict[str, Any]) -> int:
        return int(node.get("Rows Removed by Join Filter", 0)) + sum(rejected(n) for n in node.get("Plans", []))

    with psycopg.connect(migrated_database) as conn:
        conn.execute("SET LOCAL enable_hashjoin = off")
        conn.execute("SET LOCAL enable_mergejoin = off")
        plan = conn.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + product_repo.PICK_CANDIDATES, {
            "now": NOW, "until": NOW + timedelta(hours=48), "since": NOW - CONSENSUS_LOOKBACK, "include_shadow": True,
            "method": product_repo.CONSENSUS_METHOD, "fixture": None}).fetchone()
    assert plan is not None and rejected(plan[0][0]["Plan"]) == 0


def test_without_enough_qualified_picks_there_is_no_parlay(as_role: Any, dataset: dict[str, Any],
                                                           migrated_database: str) -> None:
    demoted = [dataset["picks"][f] for f in ("F1", "F2", "F3")]
    with psycopg.connect(migrated_database, autocommit=True) as conn:
        conn.execute("UPDATE picks.picks SET status = 'shadow' WHERE id = ANY(%s)", (demoted,))
    try:
        p = data(as_role("USER"), "/api/v1/parlays/daily")
        assert p["status"] == "no_valid_parlay" and p["legs"] == [] and p["combined_odds"] is None
        assert p["eligible_legs"] == 3
        # the owner's shadow preview shows what the layout would look like - and says so
        preview = data(as_role("SUPER_ADMIN"), "/api/v1/parlays/daily?preview=shadow")
        assert preview["status"] == "ok" and preview["source"] == "shadow_preview"
    finally:
        with psycopg.connect(migrated_database, autocommit=True) as conn:
            conn.execute("UPDATE picks.picks SET status = 'qualified' WHERE id = ANY(%s)", (demoted,))


def test_home_carries_what_is_in_play_and_nothing_the_other_routes_own(as_role: Any, dataset: dict[str, Any]) -> None:
    """Plan Inicio, 2.1 and 3.1: the picks and parlays are /daily's, the prices are Cuotas' - /home answers what is in play and
    what ended in the last 24 hours."""
    home = data(as_role("USER"), "/api/v1/home")
    assert home["source"] == "qualified"
    assert home["live"]["status"] == "empty" and home["live"]["reason"] == "no_live_matches"
    assert set(home) == {"source", "data_freshness", "relevant", "at_stake", "live", "results"}
    assert set(home["data_freshness"]) == {"live_at"}
    # what ended in the last 24 hours (plan Inicio, 3.1): a list - its rules are tested in test_home_results
    assert isinstance(home["results"]["data"], list) and len(home["results"]["data"]) <= 18


def test_odds_best_is_retired_and_the_explorer_answers_in_its_place(as_role: Any) -> None:
    """PM-13-07 (UX-232): ``/odds/best`` and its Cuotas page were replaced by the explorer; the route answers 404 now, with the
    same error envelope as any unknown route, for a reader and for the owner (``?preview=shadow`` included)."""
    for role in ("USER", "SUPER_ADMIN"):
        for query in ("", "?market=1X2&picks=false", "?preview=shadow"):
            r = as_role(role).get("/api/v1/odds/best" + query)
            assert r.status_code == 404, (role, query, r.status_code)
    assert as_role("USER").get("/api/v1/odds/board?market=result.1x2&hours=24").status_code == 200


