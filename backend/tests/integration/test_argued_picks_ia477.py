"""IA-477 on a built world: the evaluation set of the day chosen by its argument (``daily-set-v8``), the set of qualified picks untouched.

The world of ``test_daily_records`` (AT is 2032-08-01 12:00 UTC; F1-F3 qualified, F4-F7 shadow, every pick «1X2 Home» whose raw probability
is 0.50 or 0.55), and what PrediGol Intelligence knows of each:

    F1  price 2.30  calibrated 0.50  a fact in favour          band B: a pick only once a probable piece of news weakens its rival
    F2  price 2.30  not decided by Intelligence                 never a pick
    F3  price 2.10  a key absence reported on the chosen side   never a pick
    F4  price 1.95  calibrated 0.55  two facts in favour        band A: the first pick
    F5  price 1.95  calibrated 0.55  its review says REJECT     never a pick
    F6  price 1.95  calibrated 0.55  no fact in its favour      never a pick
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from itertools import count
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb

from fbi.api.services.explanation import pick_explanation
from fbi.api.services.records import daily_board
from fbi.picks import argued
from fbi.picks.daily import build_daily_sets, product_day

from .conftest import Seed
from .helpers import scalar
from .test_daily_records import AT, World

pytestmark = pytest.mark.integration
_keys = count(1)
D = Decimal


def decide(w: World, name: str, *, p_cal: str | None = "0.55", reasons: tuple[str, ...] = ("ev_cal_below",)) -> None:
    fid = w.fixtures[name]
    kickoff = scalar(w.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    w.db.execute(
        "INSERT INTO intel.decisions (decision_version, known_at, checkpoint, fixture_id, kickoff_at, market_key, selection, line, pick_id, "
        "model_name, odds, price_at, p_model, p_cal, p_market, ev_cal, edge_cal, stake_units, filters, state, reasons, context_status, input_hash)"
        " VALUES ('decision-v1', %s, 'T-6h', %s, %s, '1X2', 'Home', 0, %s, 'elo_ologit', 1.95, %s, 0.50, %s, 0.43, 0.01, 0.01, 0, '[]', "
        "'RECHAZADO', %s, 'PENDING', %s)",
        (AT - timedelta(hours=1), fid, kickoff, w.picks[name], AT - timedelta(hours=1), p_cal, list(reasons), f"ia477-{name}"))


def explain(w: World, name: str, *, facts: int = 1, conflicts: tuple[str, ...] = ("cifra_distinta",), contrary: bool = False) -> None:
    """An explanation kept for the pick before its match, with ``facts`` football facts in its favour (none: «sin respaldo»)."""
    fid = w.fixtures[name]
    kickoff = scalar(w.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (fid,)))
    favour = [{"code": "hecho_a_favor", "es": f"El equipo elegido ganó {6 - i} de sus 8 partidos en casa esta temporada.",
               "en": f"The chosen side won {6 - i} of its 8 home matches this season.", "facts": [f"S:{i}"]} for i in range(facts)] or \
        [{"code": "sin_respaldo", "es": "Ningún dato estadístico de los dos equipos respalda esta selección: no se inventa una razón.",
          "en": "No statistical datum of the two teams backs this selection: a reason is not made up."}]
    against = [{"code": "hecho_en_contra", "es": "El equipo elegido empató 4 de sus 8 partidos en casa esta temporada.",
                "en": "The chosen side drew 4 of its 8 home matches this season.", "facts": ["S:9"]}] if contrary else []
    verdict = "sin_respaldo" if not facts else ("en_conflicto" if conflicts else "explicable")
    w.db.execute(
        "INSERT INTO ai.pick_explanations (pick_id, fixture_id, decided_at, built_at, kickoff_at, version, plan_hash, verdict, conflicts, "
        "rebuildable, explanation, notes) VALUES (%s, %s, %s, %s, %s, 'pick-explanation-v2', %s, %s, %s, true, %s, %s)",
        (w.picks[name], fid, AT - timedelta(hours=2), AT - timedelta(hours=2), kickoff, "a" * 64, verdict, Jsonb(list(conflicts)),
         Jsonb({"parts": [{"code": "fundamento", "statements": favour}, {"code": "en_contra", "statements": against}]}),
         Jsonb({"documents": {"home": {"facts": 4 if facts else 0}}})))


def news(w: World, name: str, *, side: str, kind: str = "injury", status: str = "PROBABLE", assertion: str = "out") -> None:
    fid = w.fixtures[name]
    teams = w.db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (fid,)).fetchone()
    assert teams is not None
    team = teams[0] if side == "home" else teams[1]
    key, seen = next(_keys), AT - timedelta(hours=3)
    w.db.execute(
        "INSERT INTO ai.evidence (fixture_id, team_id, kind, claim, origin, source_name, source_url, source_domain, source_tier, retrieved_at, "
        "story_key, content_hash, confidence, relevance, attributes, status, status_reason, status_changed_at) VALUES (%s, %s, %s, %s, 'web', "
        "'www.marca.com', %s, NULL, 'media', %s, %s, %s, 0.6, 0.6, %s, %s, 'test', %s)",
        (fid, team, kind, f"Noticia de prueba {key} sobre un jugador.", f"https://www.marca.com/ia477-{key}", seen, f"ia477-{key}",
         f"{key:064x}", Jsonb({"assertion": assertion}), status, seen))


def researched(w: World, name: str, decision: str = "APPROVE") -> None:
    """The match's pass of the day with a web search, and the review of its pick."""
    w.day_pass(name, web=True)
    w.review(name, decision, day_pass=False)


def items(w: World, source: str = "evaluation") -> list[dict[str, Any]]:
    rows = w.db.execute(
        "SELECT i.rank, i.fixture_id, i.pick_id, i.odds, i.p_model, i.p_low, i.ev, i.inputs, s.rule_version FROM picks.daily_set_items i "
        "JOIN picks.daily_sets s ON s.id = i.set_id WHERE s.source = %s AND s.day = %s ORDER BY i.rank", (source, product_day(AT))).fetchall()
    cols = ("rank", "fixture_id", "pick_id", "odds", "p_model", "p_low", "ev", "inputs", "rule_version")
    return [dict(zip(cols, r, strict=True)) for r in rows]


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv("FBI_AI_MODE", "shadow")
    monkeypatch.delenv("FBI_PICK_WHY", raising=False)
    w = World(db, seed)
    for name in ("F4", "F5", "F6"):
        w.price(name, "1.95", AT - timedelta(minutes=5))
    decide(w, "F1", p_cal="0.50")
    decide(w, "F3", reasons=("ev_cal_below", "key_absence_reported"))
    for name in ("F4", "F5", "F6"):
        decide(w, name)
    explain(w, "F1")
    explain(w, "F3")
    explain(w, "F4", facts=2)
    explain(w, "F5")
    explain(w, "F6", facts=0, conflicts=())
    for name in ("F1", "F2", "F3", "F4", "F6"):
        researched(w, name)
    researched(w, "F5", "REJECT")
    return w


def test_with_the_switch_off_the_evaluation_set_is_the_one_of_the_rule_before(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(argued.SWITCH, raising=False)
    build_daily_sets(world.db, at=AT)
    got = items(world)
    assert got and {i["inputs"]["rule_version"] for i in got} == {"daily-set-v5"} and all("argued" not in i["inputs"] for i in got)
    assert {i["p_model"] for i in got} <= {D("0.500000"), D("0.550000")}, "the raw probability of the scan, as before"


def test_the_day_takes_the_argued_selections_alone_with_the_calibrated_figure(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(argued.SWITCH, "argued")
    report = build_daily_sets(world.db, at=AT)
    got = items(world)
    assert [i["fixture_id"] for i in got] == [world.fixtures["F4"]], "F1 is band B without news in its favour; the others stop earlier"
    pick = got[0]
    assert (pick["rule_version"], pick["inputs"]["rule_version"], pick["rank"]) == ("daily-set-v8", "daily-set-v8", 1)
    assert pick["p_model"] == D("0.550000") and pick["odds"] == D("1.950") and pick["ev"] == D("0.072500"), "0.55 x 1.95 - 1, the calibrated value"
    told = pick["inputs"]["argued"]
    assert (told["p_raw"], told["p_cal"], told["band"], told["facts"], told["score"]) == ("0.500000", "0.550000", "A", 2, 2)
    assert told["decision"]["reasons"] == ["ev_cal_below"] and told["explanation"]["verdict"] == "en_conflicto"
    assert told["why"] == "El equipo elegido ganó 6 de sus 8 partidos en casa esta temporada."
    assert pick["inputs"]["ai"]["web_searched"] is True and pick["inputs"]["ai"]["decision"] == "APPROVE"
    assert report.by_source["evaluation"] == 1

    read = argued.read(world.db, at=AT + timedelta(minutes=1))
    assert read.stops == {"not_decided": 1, "decision_key_absence_reported": 1, "review_against": 1, "no_fact_in_favour": 1,
                          "band_b_without_news": 1}, "F2, F3, F5, F6 and F1 - each with the stage that stopped it (F7 is beyond 24 hours)"
    assert read.candidates == 6 and [o.fixture_id for o in read.options] == [world.fixtures["F4"]]

    qualified = items(world, "qualified")
    assert [i["fixture_id"] for i in qualified] == [world.fixtures["F3"], world.fixtures["F1"]], "the readers' set, by the rule before"
    assert {i["inputs"]["rule_version"] for i in qualified} == {"daily-set-v5"} and all("argued" not in i["inputs"] for i in qualified)

    build_daily_sets(world.db, at=AT + timedelta(minutes=2))
    assert len(items(world)) == 1, "idempotent: nothing is added twice"


def test_band_b_enters_with_news_in_its_favour_and_news_against_or_a_player_back_are_read_as_they_are(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(argued.SWITCH, "argued")
    news(world, "F1", side="away")  # the rival of F1's home side is weakened: in favour of «1X2 Home»
    news(world, "F4", side="home", kind="suspension", assertion="available")  # back from his suspension: no risk for F4
    news(world, "F4", side="away", status="RUMOR")  # a rumour is told, never counted
    build_daily_sets(world.db, at=AT)
    got = items(world)
    assert [(i["fixture_id"], i["inputs"]["argued"]["band"]) for i in got] == [(world.fixtures["F4"], "A"), (world.fixtures["F1"], "B")]
    assert got[1]["p_model"] == D("0.500000") and got[1]["inputs"]["argued"]["news"]["confirma"] == 1
    assert got[0]["inputs"]["argued"]["news"] == {"confirma": 0, "riesgo": 0, "contadas": ["confirmada", "probable"], "del_partido": 2}

    board = daily_board(world.db, day=product_day(AT), include_shadow=True, at=AT + timedelta(minutes=1)).data
    assert board is not None and board.set is not None
    assert [(i.match.fixture_id, i.p_model) for i in board.set.items] == [
        (world.fixtures["F4"], D("0.550000")), (world.fixtures["F1"], D("0.500000"))], "the card shows the calibrated probability"


def test_the_sheet_of_the_pick_states_the_figure_of_its_card(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """«¿Por qué este pick?» of a pick chosen by its argument states the calibrated probability frozen with it, and judges its value now with
    it; a pick the rule before chose keeps the number it always had."""
    monkeypatch.setenv(argued.SWITCH, "argued")
    build_daily_sets(world.db, at=AT)
    pick = world.picks["F4"]
    sheet = pick_explanation(world.db, pick, preview=True, at=AT + timedelta(minutes=1)).data
    assert sheet is not None and sheet.day is not None and sheet.day.rank == 1
    assert (sheet.market.p_model, sheet.market.p_low, sheet.market.p_high) == (D("0.550000"), D("0.450000"), None)
    assert sheet.market.value_now is True, "0.55 at 1.95"
    other = pick_explanation(world.db, world.picks["F6"], preview=True, at=AT + timedelta(minutes=1)).data
    assert other is not None and other.day is None and other.market.p_model == D("0.500000"), "not a pick of the day: its own number"


def test_the_sheet_of_a_pick_of_the_rule_before_keeps_its_number(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(argued.SWITCH, raising=False)
    build_daily_sets(world.db, at=AT)
    first = items(world)[0]
    sheet = pick_explanation(world.db, first["pick_id"], preview=True, at=AT + timedelta(minutes=1)).data
    assert sheet is not None and sheet.day is not None and sheet.market.p_model == first["p_model"] and sheet.market.p_high is not None


def test_a_confirmed_absence_on_the_chosen_side_keeps_the_selection_out(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(argued.SWITCH, "argued")
    news(world, "F4", side="home", status="CONFIRMED")
    build_daily_sets(world.db, at=AT)
    assert items(world) == []
    assert argued.read(world.db, at=AT).stops["news_against"] == 1


def test_a_failure_of_the_rule_leaves_the_day_without_evaluation_picks_and_the_pass_goes_on(
        world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(argued.SWITCH, "argued")

    def broken(conn: psycopg.Connection[Any], *, at: datetime) -> Any:
        conn.execute("SELECT 1 FROM ai.a_table_that_does_not_exist")

    monkeypatch.setattr(argued, "read", broken)
    report = build_daily_sets(world.db, at=AT)
    assert items(world) == [], "never the picks of the rule before"
    assert [i["fixture_id"] for i in items(world, "qualified")] == [world.fixtures["F3"], world.fixtures["F1"]]
    assert report.by_source == {"qualified": 2}
    assert scalar(world.db.execute("SELECT 1")) == 1, "the connection is usable: the failure stayed inside its savepoint"
