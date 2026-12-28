"""IA-617 (AD-B15) on the real schema and over HTTP: ``outcome-cal-v2``, the figures with no price corrected with the level of each league - written, signed
and told to a reader in the page of a match and in a list; never without the goals model in who wins, never in a league that is off, never uncalibrated."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.rows import dict_row, tuple_row

from fbi.api.services import forecast as service
from fbi.outcomecal import levels, store
from fbi.research import outcome_cal as oc
from tests.integration.helpers import scalar
from tests.integration.test_forecast_api import client, markets_of, url
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)

pytestmark = pytest.mark.integration
KNOWN = AT - timedelta(days=1)
WEIGHTS = {"OU": levels.Weights((0.08,), 1.05, (0.36,)), "BTTS": levels.Weights((0.07,), 1.1, (0.27,)),
           "1X2": levels.Weights((-0.37, -0.13), 1.79, (0.64, 0.39))}
LEVEL = {"OU": {"Over": 0.3, "Under": 0.7}, "BTTS": {"Yes": 0.35, "No": 0.65}, "1X2": {"Home": 0.6, "Draw": 0.22, "Away": 0.18}}


def league(db: psycopg.Connection[Any], fid: int) -> int:
    return levels.competitions(db, [fid])[fid]


def fitted(market: str, competition: int, known_at: datetime = KNOWN) -> levels.Fitted:
    t = store.target(market, 2.5 if market == "OU" else 0.0, store.VERSION_LEVELS)
    at = levels.log_odds(market, LEVEL[market])
    seen = tuple(levels.Match(i, competition, (known_at - timedelta(days=1 + i % 9)).date(), (at,) * len(levels.MODELS[market]), "x") for i in range(9))
    return levels.Fitted(t, known_at, WEIGHTS[market], levels.Levels({competition: at}, (0.0,) * len(at)), seen)


def with_no_price(world: World, *, goals: bool = True) -> int:  # noqa: F811
    """A match the three models said, with champions that wait for a price nobody has."""
    fid = world.fixture()
    if goals:
        world.predict_all(fid, "poisson")
    world.predict_all(fid, "elo_ologit", only=("1X2",), shift=0.04)
    world.champion("1X2", "elo_ologit", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
    for market in ("OU", "BTTS"):
        world.champion(market, "poisson", "logit2", {"a": 0.0, "b": 0.5, "c": 0.5})
    world.write(fid)
    assert {r["basis"] for r in world.stored(fid)} == {"needs_price"}
    return fid


def signed(db: psycopg.Connection[Any], competition: int) -> None:
    assert levels.save(db, [fitted(m, competition) for m in WEIGHTS], fitted_at=KNOWN, code_version="ia617") == 3
    for m in WEIGHTS:
        store.sign(db, market=m, line=2.5 if m == "OU" else 0.0, role=store.CHAMPION, signed_by="Simon", signature="¿usamos la corrección por liga? SI HAZLO",
                   at=KNOWN + timedelta(hours=1), version=store.VERSION_LEVELS)


def test_the_page_and_the_list_say_the_three_markets_once_the_owner_signs(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    fid = with_no_price(world)
    before = client(db, "USER", monkeypatch, users=True).get(url(fid)).json()["data"]["forecast"]
    assert (before["status"], before["code"]) == ("not_available", "not_calibrated"), "not signed: as before"
    assert service.result_forecasts(db, [fid], at=AT) == {}
    signed(db, league(db, fid))

    markets = markets_of(client(db, "USER", monkeypatch, users=True).get(url(fid)).json())
    assert set(markets) == {"1X2", "OU", "BTTS"} and {m["basis"] for m in markets.values()} == {"champion"}
    raw: dict[str, dict[str, float]] = {}
    for r in world.stored(fid):
        raw.setdefault(r["market_key"], {})[r["selection"]] = float(r["p_model"])
    goals = {str(s): float(p) for s, p in db.execute(
        "SELECT selection, p_raw FROM models.predictions WHERE fixture_id = %s AND market_key = '1X2' AND model_version_id = %s", (fid, world.version["poisson"]))}
    for market, m in markets.items():
        own = [levels.log_odds(market, raw[market]), *([levels.log_odds(market, goals)] if market == "1X2" else [])]
        want = levels.say(market, WEIGHTS[market], levels.log_odds(market, LEVEL[market]), own)
        assert {o["selection"]: float(o["probability"]) for o in m["outcomes"]} == pytest.approx(want, abs=2e-5), market
    in_the_list = service.result_forecasts(db, [fid], at=AT)[fid]
    page = {o["selection"]: Decimal(str(o["probability"])) for o in markets["1X2"]["outcomes"]}
    assert (in_the_list.home, in_the_list.draw, in_the_list.away) == (page["Home"], page["Draw"], page["Away"]), "one number in both places"
    assert service.likely_results(db, [fid], at=AT)[fid][0] == "Home"
    preview = client(db, "SUPER_ADMIN", monkeypatch, users=True).get(url(fid, preview=True)).json()
    assert set(markets_of(preview)) == {"1X2", "OU", "BTTS"}

    store.sign(db, market="1X2", line=0.0, role=store.RETIRED, signed_by="Simon", signature="retiro quién gana sin cuota", at=AT - timedelta(minutes=1),
               version=store.VERSION_LEVELS)
    assert set(markets_of(client(db, "USER", monkeypatch, users=True).get(url(fid)).json())) == {"OU", "BTTS"}


def test_who_wins_needs_the_two_models_and_a_league_that_is_off_is_told_nothing(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    alone, both = with_no_price(world, goals=False), world.fixture()
    for model in ("poisson", "elo_ologit"):
        world.predict_all(both, model, only=None if model == "poisson" else ("1X2",))
    world.write(both)
    here = league(db, both)
    signed(db, here)
    assert set(service.result_forecasts(db, [alone, both], at=AT)) == {both}, "a cup match the goals model says nothing of"
    assert [r for r in service.stated_rows(db, alone, at=AT) if r["calibration"] == service.CALIBRATED] == []

    monkeypatch.setattr(levels, "off", lambda: frozenset({(store.VERSION_LEVELS, "OU", 2.5, here), (store.VERSION, "BTTS", 0.0, here)}))
    said = {r["market_key"] for r in service.stated_rows(db, both, at=AT) if r["calibration"] == service.CALIBRATED}
    assert said == {"1X2", "BTTS"}, "more than 2.5 is off in this league under the version that speaks; the other version's list says nothing here"


def test_who_wins_is_said_only_in_a_league_and_the_goals_in_a_cup_too(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    fid = with_no_price(world)
    signed(db, league(db, fid))
    assert set(service.result_forecasts(db, [fid], at=AT)) == {fid}

    asked: list[int] = []

    def a_cup(competition: int) -> bool:
        asked.append(competition)
        return False

    monkeypatch.setattr(levels, "kind", a_cup)
    assert service.result_forecasts(db, [fid], at=AT) == {} and service.likely_results(db, [fid], at=AT) == {}
    assert set(markets_of(client(db, "USER", monkeypatch, users=True).get(url(fid)).json())) == {"OU", "BTTS"}
    of_the_provider = db.execute("SELECT provider_league_id FROM core.competitions WHERE id = %s", (league(db, fid),))
    assert set(asked) == {int(scalar(of_the_provider))}, "asked by the provider's number"


def test_while_it_is_not_signed_the_old_correction_speaks_but_in_the_leagues_where_it_is_off(
        db: psycopg.Connection[Any], world: World, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    monkeypatch.setenv(service.NOMARKET_SWITCH, "1")
    fid = with_no_price(world)
    fit = store.Fitted(store.target("OU", 2.5), KNOWN, oc.Fit({"Over": (0.02, 0.46)}, 900, 20), KNOWN.date() - timedelta(days=28),
                       KNOWN.date() - timedelta(days=1), "h" * 64)
    assert store.save(db, [fit], fitted_at=KNOWN, code_version="ia617") == 1
    store.sign(db, market="OU", line=2.5, role=store.CHAMPION, signed_by="Simon", signature="firmo AD-B11 para más/menos 2,5", at=KNOWN)

    def said() -> set[str]:
        return {r["market_key"] for r in service.stated_rows(db, fid, at=AT) if r["calibration"] == service.CALIBRATED}

    assert said() == {"OU"}
    monkeypatch.setattr(levels, "off", lambda: frozenset({(store.VERSION, "OU", 2.5, league(db, fid))}))
    assert said() == set()


def test_a_version_is_signed_apart_and_only_with_a_fit_of_its_own(db: psycopg.Connection[Any]) -> None:
    with pytest.raises(store.NotPassedError):
        store.sign(db, market="1X2", line=0.0, role=store.CHAMPION, signed_by="Simon", signature="sin ningún ajuste todavía", at=AT, version=store.VERSION_LEVELS)
    assert levels.save(db, [fitted("1X2", 5)], fitted_at=KNOWN, code_version="t") == 1
    assert levels.save(db, [fitted("1X2", 5)], fitted_at=AT, code_version="t") == 0, "one row a day"
    assert levels.champion(db, market="1X2", line=0.0, at=AT) is None
    store.sign(db, market="1X2", line=0.0, role=store.CHAMPION, signed_by="Simon", signature="¿usamos la corrección por liga? SI HAZLO", at=KNOWN,
               version=store.VERSION_LEVELS)
    found = levels.champion(db, market="1X2", line=0.0, at=AT)
    assert found is not None and found.weights == WEIGHTS["1X2"] and set(found.levels.by_competition) == {5} and found.known_at == KNOWN
    roles = {s["target"]: s["role"] for s in store.status(db, version=store.VERSION_LEVELS)}
    assert roles == {"A:OU@2.5": None, "A:BTTS@0": None, "A:1X2@0": store.CHAMPION} and {s["role"] for s in store.status(db)} == {None}


def test_the_day_reads_the_matches_that_ended_with_what_each_model_had_said(db: psycopg.Connection[Any], world: World) -> None:  # noqa: F811
    known_at = datetime(2026, 11, 1, 5, 0, tzinfo=UTC)
    played = {}
    for name, ko, goals in (("inside", known_at - timedelta(days=2), (2, 1)), ("just_begun", known_at - timedelta(hours=1), (1, 0)),
                            ("extra_time", known_at - timedelta(days=3), (3, 2)), ("old", known_at - timedelta(days=800), (0, 0))):
        fid = world.fixture(ko)
        db.execute("UPDATE core.fixtures SET status_group = 'finished', status_short = 'FT' WHERE id = %s", (fid,))
        db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ft_goals_home, ft_goals_away) VALUES (%s, %s, %s, %s, %s)",
                   (fid, *goals, *((1, 1) if name == "extra_time" else (None, None))))
        for model in ("poisson", "elo_ologit"):
            world.predict_all(fid, model, cutoff=ko - timedelta(hours=60), only=("1X2",))
            world.predict_all(fid, model, cutoff=ko - timedelta(hours=3), only=("1X2",), shift=0.1)
        played[name] = fid
    here = league(db, played["inside"])
    seen = levels.seen_in(db, known_at=known_at)
    assert seen["OU"][here] == {"Over": 1, "Under": 1} and seen["1X2"][here] == {"Home": 1, "Draw": 1, "Away": 0}, "at ninety minutes, in two years"
    found = {m.fixture_id: m for m in levels.training(db, store.target("1X2", 0.0, store.VERSION_LEVELS), known_at=known_at)}
    assert set(found) == {played["inside"], played["extra_time"]} and found[played["extra_time"]].outcome == "Draw"
    said = {str(s): float(p) for s, p in db.execute("SELECT selection, p_raw FROM models.predictions WHERE fixture_id = %s AND model_version_id = %s AND "
                                                    "data_cutoff_ts < %s", (played["inside"], world.version["elo_ologit"], known_at - timedelta(days=3)))}
    assert found[played["inside"]].models[0] == pytest.approx(levels.log_odds("1X2", said)), "what it said two days before, not what it said that afternoon"
    assert scalar(db.execute("SELECT count(*) FROM intel.outcome_calibrators WHERE version = %s", (levels.VERSION,))) == 0
    day = levels.fit_day(db, at=known_at + timedelta(minutes=15))
    assert [f.weights for f in day] == [None] * 3 and levels.save(db, day, fitted_at=known_at, code_version="t") == 0, "two matches teach nothing"


def test_who_reads_in_dictionaries_is_told_the_same(db: psycopg.Connection[Any], world: World) -> None:  # noqa: F811
    """IA-625: the pages read in tuples; a script or a job whose connection reads in dictionaries got the name of the column for the number of the league."""
    fid = with_no_price(world)
    signed(db, league(db, fid))
    champion = levels.champion(db, market="1X2", line=0.0, at=AT)
    assert champion is not None
    as_tuples = (levels.competitions(db, [fid]), levels.leagues(db, [league(db, fid)]), levels.bind(db, champion, [fid], at=AT))
    db.row_factory = dict_row
    try:
        assert (levels.competitions(db, [fid]), levels.leagues(db, [league(db, fid)]), levels.bind(db, champion, [fid], at=AT)) == as_tuples
    finally:
        db.row_factory = tuple_row
    assert as_tuples[2], "the match has its correction"
