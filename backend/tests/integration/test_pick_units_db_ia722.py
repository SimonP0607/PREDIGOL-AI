"""IA-722 on a real database: a pick keeps the unit it was given with, held to what its match, its competition and its day have out already; the owner's private answer tells it with its why;
his weekly report reads it beside one fixed unit; and what the units rest on is counted in matches nobody had seen."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.core.calendar import local_day
from fbi.ops import owner_stakes
from fbi.picks.ideas import catalogue as cat
from fbi.picks.ideas import units
from fbi.research import units_forward as forward
from tests.integration.conftest import Seed
from tests.integration.helpers import scalar
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import LATER, Match, match, private  # noqa: F401  (the fixture and its match)

pytestmark = pytest.mark.integration


def given(db: psycopg.Connection[Any], fixture_id: int, unit: float | None, *, kickoff: datetime = KO, scope: str = "pick", idea: str = "superior:home", life: tuple[str, ...] = ("publicado",)) -> int:
    """A pick of another match, out already."""
    reading = scalar(db.execute(
        "INSERT INTO intel.pick_readings (fixture_id, version, known_at, kickoff_at, packet_id, data_at, outcome, ideas, digest, code_version) "
        "VALUES (%s, %s, %s, %s, 1, %s, 'pick', '[{}]', %s, 'test') RETURNING id", (fixture_id, cat.VERSION, AT - LATER, kickoff, AT - LATER, "0" * 64)))
    pick = int(scalar(db.execute(
        "INSERT INTO intel.idea_picks (reading_id, fixture_id, version, idea, family, scope, known_at, kickoff_at, market_key, selection, line, p_page, p_page_at, p_houses, houses, odds, "
        "bookmaker_id, bookmaker, price_at, min_odds, band, strength, content, code_version) VALUES (%s, %s, %s, %s, 'resultado', %s, %s, %s, '1X2', 'Home', 0, 0.55, %s, 0.52, 8, 2, 1, "
        "'Casa Uno', %s, 1.8, %s, 5, %s, 'test') RETURNING id",
        (reading, fixture_id, cat.VERSION, idea, scope, AT - LATER, kickoff, AT - LATER, AT - LATER, "estudio" if scope == "estudio" else "prioridad",
         Jsonb({"x": 1} if unit is None else {"stake": {"rule": units.RULE, "units": unit}})))))
    for i, event in enumerate(life):
        db.execute("INSERT INTO intel.idea_pick_events (pick_id, at, event, moved_by) VALUES (%s, %s, %s, 'pase')", (pick, AT - LATER + timedelta(minutes=i), event))
    return pick


def elsewhere(db: psycopg.Connection[Any], world: World, kickoff: datetime = KO) -> int:  # noqa: F811
    """A match of another competition."""
    fixture = world.fixture(kickoff)
    other = scalar(db.execute("INSERT INTO core.competitions (provider_league_id, name, type, entity_scope, competition_type) VALUES (%s, 'Otra Liga', 'league', 'club', 'domestic_league') "
                              "RETURNING id", (880_000 + fixture % 1000,)))
    season = scalar(db.execute("INSERT INTO core.competition_seasons (competition_id, season) VALUES (%s, 2025) RETURNING id", (other,)))
    db.execute("UPDATE core.fixtures SET competition_season_id = %s WHERE id = %s", (season, fixture))
    return fixture


def stakes(m: Match) -> dict[str, dict[str, Any]]:
    return {r["idea"]: r["content"]["stake"] for r in m.rows("idea_picks") if r["fixture_id"] == m.fid}


def test_a_pick_keeps_the_unit_it_was_given_with_and_everything_that_decided_it(match: Match) -> None:  # noqa: F811
    """The best of three houses pays 2,05, what they say together it is worth, and 1,66 for what they say is worth 1,68: half a unit each, because they are three, and the match gets to its one."""
    match.run(AT)
    found = stakes(match)
    assert {i: (s["rule"], s["units"], s["weighed"], s["worth"], s["bound_by"], [h["code"] for h in s["held"]]) for i, s in found.items()} == {
        "superior:home": ("stake-v2", 0.5, 0.5, 0.2, None, ["few_houses"]), "abierto": ("stake-v2", 0.5, 0.5, -1.1, None, ["few_houses"])}
    assert [f["code"] for f in found["superior:home"]["fails"]] == ["draw", "loses"] and [f["code"] for f in found["abierto"]["fails"]] == ["few_goals"]
    assert {i: s["room"] for i, s in found.items()} == {"superior:home": {"partido": 1.0, "competicion": 2.0, "dia": 10.0}, "abierto": {"partido": 0.5, "competicion": 1.5, "dia": 9.5}}
    match.houses.odds[("1X2", "Home")] = ("2.30", "2.25", "2.20")
    match.run(AT + LATER)
    assert stakes(match) == found, "a better price later does not change the unit it was given with"


def test_what_its_competition_has_out_that_day_cuts_it(match: Match, world: World) -> None:  # noqa: F811
    for unit in (1.0, 0.5, 0.25):
        given(match.db, world.fixture(), unit)
    match.run(AT)
    assert {i: (s["units"], s["weighed"], s["bound_by"]) for i, s in stakes(match).items()} == {
        "superior:home": (0.25, 0.5, "competicion"), "abierto": (0.0, 0.5, "competicion")}, "the one with more behind it first; the other goes on being a pick, without a unit"
    assert len(match.rows("idea_picks")) == 5


def test_another_competition_another_day_or_one_that_is_over_takes_no_room(match: Match, world: World) -> None:  # noqa: F811
    db = match.db
    given(db, elsewhere(db, world), 1.0)
    given(db, world.fixture(KO + timedelta(days=1)), 1.0, kickoff=KO + timedelta(days=1))
    given(db, world.fixture(), 1.0, life=("publicado", "retirado"))
    given(db, world.fixture(), 1.0, scope="estudio")
    given(db, world.fixture(), None)
    given(db, world.fixture(), 0.0)
    assert units.room(db, match.fid) == {"partido": 1.0, "competicion": 2.0, "dia": 9.0}, "the one of the other competition is of its day and of nothing else"
    back = given(db, world.fixture(), 0.5, life=("publicado", "retirado", "confirmado"))
    gone = given(db, world.fixture(), 0.25, life=("publicado", "retirado"))
    assert units.room(db, match.fid) == {"partido": 1.0, "competicion": 1.5, "dia": 8.5}, "the last step says how it stands"
    assert units.room(db, match.fid, leaving=[back], back=[gone]) == {"partido": 1.0, "competicion": 1.75, "dia": 8.75}, "and the look that is writing the next one says it first"
    assert units.room(db, 0) == units.LIMITS


def test_a_day_is_bogota_s_and_has_ten_units(match: Match, world: World) -> None:  # noqa: F811
    db, late = match.db, datetime.combine(local_day(KO), datetime.min.time(), tzinfo=KO.tzinfo) + timedelta(days=1, hours=4, minutes=30)
    assert local_day(late) == local_day(KO) and late.date() != KO.date()
    for i in range(10):
        given(db, elsewhere(db, world, late if i % 2 else KO), 1.0 if i else 0.5, kickoff=late if i % 2 else KO)
    assert units.room(db, match.fid) == {"partido": 1.0, "competicion": 2.0, "dia": 0.5}
    match.run(AT)
    assert {i: (s["units"], s["bound_by"]) for i, s in stakes(match).items()} == {"superior:home": (0.5, None), "abierto": (0.0, "dia")}


def test_the_second_pick_of_a_match_takes_what_the_first_one_left(match: Match) -> None:  # noqa: F811
    """The goals are given two hours after the result: the match had half a unit out, and the one that is withdrawn in the very look gives it back."""
    match.houses.odds[("OU", "Over")] = ("1.50", "1.48", "1.47")
    match.run(AT)
    assert set(stakes(match)) == {"superior:home"}
    match.houses.odds[("OU", "Over")] = ("1.66", "1.62", "1.60")
    match.houses.odds[("1X2", "Home")] = ("1.90", "1.88", "1.87")
    match.run(AT + LATER)
    assert match.life()["superior:home"][-1] == ("retirado", "cuota", "precio_corto")
    assert stakes(match)["abierto"]["room"] == {"partido": 1.0, "competicion": 2.0, "dia": 10.0}


def test_the_owner_reads_the_unit_with_its_why_and_a_reader_has_no_route_to_it(match: Match, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    at = AT + timedelta(minutes=5)
    answer = private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=at).json()["data"]
    stake = next(p["stake"] for p in answer["picks"]["items"] if p["idea"]["key"] == "superior")
    assert (stake["units"], stake["worth_pct"], stake["bound_by"], stake["none"]) == (0.5, 0.2, None, None)
    assert [p["text"]["es"] for p in stake["parts"]] == ["La cuota paga 0,1 % más de lo que dicen las casas juntas.",
                                                        "Nuestra cifra va 1,2 puntos por encima de las casas. De eso cuenta una vigésima parte."]
    assert [h["text"]["es"] for h in stake["held_by"]] == ["Solo la cotizan 3 casas, y lo que dicen se mueve más hasta el partido."]
    assert [(f["pct"], f["text"]["es"].split(" gane ")[0]) for f in stake["fails"]] == [(26, "que empaten"), (24, "que")]
    assert private(match, monkeypatch, f"/matches/{match.fid}/idea-picks", at=at, role="USER").status_code in (401, 403, 404)


# ── his weekly report ─────────────────────────────────────────────────────────────────────────

def test_the_weekly_report_reads_each_pick_with_its_unit_and_how_it_ended(match: Match, world: World) -> None:  # noqa: F811
    match.run(AT)
    given(match.db, world.fixture(), None)
    given(match.db, world.fixture(), 1.0, scope="estudio")
    match.ends(2, 0)
    match.settle(KO + timedelta(hours=3))
    lines = owner_stakes.load(match.db, until=local_day(KO))
    assert [(x.kind, x.units, x.legs, x.profit(Decimal(1))) for x in lines] == [
        ("pick", Decimal("0.5"), ((Decimal("2.05"), "win"),), Decimal("1.05")), ("pick", Decimal("0.5"), ((Decimal("1.66"), "loss"),), Decimal(-1))], "one without a unit is not here"
    t = owner_stakes.Totals.of(lines)
    assert (t.lines, t.staked_variable, t.profit_variable, t.staked_fixed, t.profit_fixed) == (2, Decimal(1), Decimal("0.025"), Decimal(2), Decimal("0.05"))
    taken = {r["pick_id"]: r["profit_units"] for r in match.rows("idea_pick_results")}
    assert {x.id: x.profit(Decimal(1)) for x in lines} == taken, "what one unit left is what its own settlement says"
    assert owner_stakes.load(match.db, until=local_day(KO) - timedelta(days=1)) == []
    match.ends(2, 1)
    match.settle(KO + timedelta(hours=5))
    assert [x.legs[0][1] for x in owner_stakes.load(match.db, until=date(2026, 12, 31))] == ["win", "win"], "the last result of each"


def test_one_whose_match_was_not_played_is_not_counted(match: Match) -> None:  # noqa: F811
    match.run(AT)
    for r in match.rows("idea_picks"):
        match.db.execute("INSERT INTO intel.idea_pick_results (pick_id, status, profit_units, basis, settled_at) VALUES (%s, 'void', 0, 'x', %s)", (r["id"], KO + timedelta(hours=3)))
    assert [x.settled for x in owner_stakes.load(match.db, until=local_day(KO))] == [False, False] and forward.read_picks(match.db, rule=units.RULE) == []


# ── what they rest on, in matches nobody had seen ─────────────────────────────────────────────────────

def test_the_prices_and_the_picks_of_the_matches_to_come_are_read_as_their_protocols_say(match: Match, world: World, seed: Seed) -> None:  # noqa: F811
    db = match.db
    match.run(AT)
    match.ends(2, 1)
    match.settle(KO + timedelta(hours=3))
    db.execute("UPDATE market.market_consensus SET n_bookmakers = 6, best_odds = 2.05 WHERE fixture_id = %s AND selection IN ('Home', 'Over')", (match.fid,))
    db.execute("UPDATE market.market_consensus SET n_bookmakers = 2, best_odds = 1.90 WHERE fixture_id = %s AND selection = 'Under'", (match.fid,))
    db.execute("UPDATE market.market_consensus SET n_bookmakers = 6, best_odds = 4.10 WHERE fixture_id = %s AND selection IN ('Draw', 'Away')", (match.fid,))
    found = {(p.market, round(p.page, 3)): p for p in forward.read_prices(db, since=KO - timedelta(days=1), until=KO + timedelta(days=1)) if p.fixture_id == match.fid}
    home, over = found["1X2", 0.5], found["OU", 0.62]
    assert (home.won, home.odds, over.won) == (True, 2.05, True) and home.over_houses == pytest.approx(2.05 * home.houses - 1) and home.profit == pytest.approx(1.05)
    assert all(1.3 <= p.odds <= 3.0 for p in found.values()) and not any(p.market == "OU" and p.page < 0.5 for p in found.values()), "two houses are not enough, and 4,10 is out"
    assert forward.read_prices(db, since=KO + timedelta(days=1), until=KO + timedelta(days=2)) == []
    picks = forward.read_picks(db, rule=units.RULE)
    assert [(p.units, p.weighed, p.each > 0, p.closing) for p in picks] == [(0.5, 0.5, True, 0.484), (0.5, 0.5, True, 0.591)] and forward.read_picks(db, rule="stake-v1") == []
    told = forward.progress(list(found.values()), picks)
    assert told[forward.SHARES] == {"picks": 2, "asked": 400} and told[forward.REASONS] == {"picks": 2, "asked": 200} and told[forward.PRICES]["days"] == 1
