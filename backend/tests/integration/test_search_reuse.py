"""RP-5.5 (IA-238) on the real schema: the measure of the reuse of searches reads the ledger, the passes and the cache as they are stored.

One world in August 2032, seven days that end at ``UNTIL``:

    A   played two days before the end: a search paid twice in its early day (a repeat), one paid twice in its late hours five hours apart
        (not one: the answer was kept four hours) and one paid twice two hours apart (a repeat); and what is not a payment (a search that
        failed, a call with another purpose, a row without a key)
    B   to be played after the end: paid by v1 and, six hours later, by research v2 behind its prefix (for a person to check)
    C   a payment two hours BEFORE the window and the same key an hour inside it (a repeat of the window); a pair wholly before it (not counted)
    D   two payments of one key that today's kick-off puts in different buckets (the match was moved)
    -   a payment whose match the ledger no longer knows, and its key again three hours later

Nothing is written by the measure; the transaction is rolled back.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_search_reuse as script

from fbi.ai import cache
from fbi.ai import search_reuse as reuse
from fbi.ai.calendar import local_day
from tests.integration.helpers import scalar

from .conftest import Seed

pytestmark = pytest.mark.integration
UNTIL = datetime(2032, 8, 8, 12, 0, tzinfo=UTC)
SINCE = UNTIL - timedelta(days=7)
H = timedelta(hours=1)
KICK_A = UNTIL - 48 * H
KICK_B = UNTIL + 72 * H


def match(db: psycopg.Connection[Any], seed: Seed, n: int, kickoff: datetime) -> int:
    return int(scalar(db.execute(
        "INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
        "VALUES (%s, %s, %s, %s, %s) RETURNING id", (7350100 + n, seed.season_id, seed.home_team_id, seed.away_team_id, kickoff))))


def pay(db: psycopg.Connection[Any], at: datetime, key: str | None, fixture: int | None, *, status: str = "ok", purpose: str = "web_search",
        tier: str = "search", cost: str = "0.005", v2: bool = False) -> int:
    return int(scalar(db.execute(
        "INSERT INTO ai.usage (at, purpose, tier, provider, model, cost_usd, status, fixture_id, input_hash) "
        "VALUES (%s, %s, %s, 'exa', 'exa', %s, %s, %s, %s) RETURNING id",
        (at, purpose, tier, Decimal(cost), status, fixture, None if key is None else (reuse.V2_PREFIX if v2 else "") + key))))


def a_pass(db: psycopg.Connection[Any], fixture: int, kind: str, at: datetime, counts: dict[str, Any]) -> None:
    db.execute("INSERT INTO ai.fixture_passes (fixture_id, day, pass, started_at, finished_at, kickoff_at, status, escalated, reasons, counts, cost_usd) "
               "VALUES (%s, %s, %s, %s, %s, %s, 'ok', false, '{}', %s, 0)", (fixture, local_day(at), kind, at, at, at + 3 * H, Jsonb(counts)))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> dict[str, int]:
    a, b = match(db, seed, 1, KICK_A), match(db, seed, 2, KICK_B)
    c, d = match(db, seed, 3, UNTIL + 30 * 24 * H), match(db, seed, 4, SINCE + 3 * 24 * H + 13 * H)
    ids = {"A": a, "B": b, "C": c, "D": d}
    # A: early (a day), late (four hours), and what is not a payment
    ids["a1"], ids["a2"] = pay(db, KICK_A - 30 * H, "a-early", a), pay(db, KICK_A - 20 * H, "a-early", a, cost="0.007")
    pay(db, KICK_A - 25 * H, "a-early", a, status="failed", cost="0")
    pay(db, KICK_A - 24 * H, "a-early", a, purpose="evidence_extraction", tier="bulk")
    pay(db, KICK_A - 23 * H, None, a)
    ids["a3"], ids["a4"] = pay(db, KICK_A - 6 * H, "a-late", a), pay(db, KICK_A - 1 * H, "a-late", a)
    ids["a5"], ids["a6"] = pay(db, KICK_A - 5 * H, "a-late2", a), pay(db, KICK_A - 3 * H, "a-late2", a)
    # B: v1, then research v2 with the same key behind its prefix
    ids["b1"], ids["b2"] = pay(db, UNTIL - 30 * H, "b", b), pay(db, UNTIL - 24 * H, "b", b, v2=True)
    # C: across the start of the window, and wholly before it
    ids["c1"], ids["c2"] = pay(db, SINCE - 2 * H, "c", c), pay(db, SINCE + 1 * H, "c", c)
    pay(db, SINCE - 20 * H, "c-before", c)
    pay(db, SINCE - 10 * H, "c-before", c)
    # D: one key, two buckets under today's kick-off
    t = SINCE + 3 * 24 * H
    ids["d1"], ids["d2"] = pay(db, t, "d", d), pay(db, t + 2 * H, "d", d)
    # a payment without its match, and the key again
    ids["e1"], ids["e2"] = pay(db, SINCE + 5 * 24 * H, "e", None), pay(db, SINCE + 5 * 24 * H + 3 * H, "e", c)
    # the edges of the window: its last instant is outside
    pay(db, UNTIL, "edge", c)
    pay(db, UNTIL + H, "edge", c)

    a_pass(db, a, "first", KICK_A - 30 * H, {"web_asked": 3, "web_searches": 1, "web_read": 4})
    a_pass(db, a, "pre", KICK_A - 5 * H, {"web_asked": 2, "web_searches": 2})
    a_pass(db, b, "first", UNTIL - 30 * H, {"web_searches": 1})
    a_pass(db, b, "pre", UNTIL - 24 * H, {"v2_demand": 4, "v2_paid": 1, "v2_reused": 2, "research_v2_shadow": 1})
    a_pass(db, c, "first", SINCE - 2 * H, {"web_asked": 9, "web_searches": 9})   # before the window
    a_pass(db, d, "first", UNTIL, {"web_asked": 7, "web_searches": 7})           # its last instant is outside

    cache.put(db, "search", "kx-alive", {"results": []}, at=UNTIL - H, ttl=4 * H)
    assert cache.get(db, "search", "kx-alive", at=UNTIL - H / 2) is not None and cache.get(db, "search", "kx-alive", at=UNTIL - H / 4) is not None
    cache.put(db, "search", "kx-expired", {"results": []}, at=datetime(2020, 1, 1, tzinfo=UTC), ttl=4 * H)
    cache.put(db, "url", "kx-page", {"seen": True}, at=UNTIL - H, ttl=7 * 24 * H)
    return ids


def test_the_window_finds_the_repeats_and_says_what_it_cannot_settle(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    w = reuse.window(db, until=UNTIL)
    assert (w.since, w.until) == (SINCE, UNTIL)
    found = {(x.kind, x.first.id, x.again.id) for x in w.pairs}
    assert found == {("repetida", world["a1"], world["a2"]), ("repetida", world["a5"], world["a6"]), ("repetida", world["c1"], world["c2"]),
                     ("por_comprobar_v2", world["b1"], world["b2"]), ("saque_cambiado", world["d1"], world["d2"]),
                     ("sin_partido", world["e1"], world["e2"])}, "a-late (five hours apart, kept four) and the pair before the window are none"
    assert len(w.repeats) == 3 and len(w.unresolved) == 3 and w.criterion_met is False
    by_id = {p.id: p for p in w.paid}
    assert world["c1"] not in by_id and world["c2"] in by_id, "the payment before the window is read only as the first of a pair"
    assert len(w.paid) == 13, "a1-a6, b1, b2, c2, d1, d2, e1, e2: not the failed search, the other purpose, the row without a key, nor the edge"
    assert (by_id[world["b2"]].path, by_id[world["b2"]].key, by_id[world["b1"]].path) == ("v2", "b", "v1")
    assert by_id[world["e1"]].kickoff_at is None and by_id[world["a1"]].kickoff_at == KICK_A
    repeat = next(x for x in w.repeats if x.again.id == world["a2"])
    assert repeat.gap == 10 * H and repeat.again.cost_usd == Decimal("0.007")


def test_the_rate_of_the_passes_of_the_window(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    w = reuse.window(db, until=UNTIL)
    t = w.total
    assert (t.passes, t.asked, t.paid, t.reused, t.uncounted) == (4, 5, 3, 2, 1) and t.rate == pytest.approx(0.4)
    assert (t.v2_demand, t.v2_paid, t.v2_reused, t.v2_not_asked) == (4, 1, 3, 2) and t.v2_rate == pytest.approx(0.75)
    assert {k: (v.passes, v.asked, v.paid) for k, v in w.by_pass.items()} == {"first": (2, 3, 1), "pre": (2, 2, 2)}
    assert sum(v.passes for v in w.by_day.values()) == 4 and set(w.by_day) == {local_day(KICK_A - 30 * H).isoformat(),
                                                                              local_day(KICK_A - 5 * H).isoformat(),
                                                                              local_day(UNTIL - 30 * H).isoformat(), local_day(UNTIL - 24 * H).isoformat()}


def test_the_cache_is_said_as_it_is_now(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    def now(until: datetime) -> dict[str, tuple[int, int, int, int]]:
        return {c["scope"]: (int(c["rows"]), int(c["alive"]), int(c["hits"]), int(c["rows_hit"])) for c in reuse.window(db, until=until).cache}

    assert now(UNTIL) == {"search": (2, 1, 2, 1), "url": (1, 1, 0, 0)}, "a row that expired in 2020 is not alive; the ones that expire in 2032 are"
    assert now(SINCE - 30 * 24 * H) == now(UNTIL), "the cache is read as it is at this moment, whatever window is asked"


def test_a_shorter_window_and_a_window_with_nothing(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    last_day = reuse.window(db, until=UNTIL, days=1)
    assert [(x.kind, x.again.id) for x in last_day.pairs] == [("por_comprobar_v2", world["b2"])] and last_day.criterion_met is None
    assert last_day.total.passes == 1 and last_day.total.v2_demand == 4, "only the pass of the last day: the one of thirty hours ago is outside"
    nothing = reuse.window(db, until=SINCE - 30 * 24 * H)
    assert (nothing.paid, nothing.pairs, nothing.total.passes, nothing.criterion_met) == ((), (), 0, True)
    assert "nada que medir" in script.render(script.report(nothing))
    with pytest.raises(ValueError, match="at least one day"):
        reuse.window(db, until=UNTIL, days=0)


def test_the_measure_writes_nothing(db: psycopg.Connection[Any], world: dict[str, int]) -> None:
    def state() -> tuple[Any, ...]:
        return tuple(db.execute(f"SELECT count(*), coalesce(sum(hashtext(t::text)::bigint), 0) FROM {table} t").fetchone()
                     for table in ("ai.usage", "ai.fixture_passes", "ai.research_cache"))

    before = state()
    script.report(reuse.window(db, until=UNTIL))
    assert state() == before, "not a row, not a count of the cache (its ``hits`` move only when a pass reads it)"


def test_the_report_of_the_world_and_what_the_script_refuses(db: psycopg.Connection[Any], world: dict[str, int],
                                                             capsys: pytest.CaptureFixture[str]) -> None:
    r = script.report(reuse.window(db, until=UNTIL))
    json.dumps(r)
    assert (r["criterion_met"], r["repeats"], r["repeats_cost_usd"], r["unresolved"], r["paid_searches"]) == (False, 3, "0.017", 3, 13)
    assert r["pairs_by_kind"] == {"repetida": 3, "por_comprobar_v2": 1, "saque_cambiado": 1, "sin_partido": 1}
    assert r["paid_by_path"] == {"v1": 12, "v2": 1} and r["paid_cost_usd"] == "0.067" and len(r["pairs"]) == 6
    text = script.render(r)
    assert "NO SE CUMPLE" in text and "Repetidas dentro de la vigencia: 3 · coste 0.017 USD · por comprobar: 3" in text
    assert "total: 4 pasadas · preguntadas 5 · pagadas 3 · respondidas por la caché 2 (40.0 %)" in text
    assert "1 pasadas pagaron sin contar lo que preguntaron" in text and "v2: pedidas 4, pagadas 1, de la caché 3 (75.0 %)" in text
    assert script.main(["--until", "2032-08-08T12:00:00"]) == script.CANNOT and "offset" in capsys.readouterr().err
    assert script.main(["--until", UNTIL.isoformat(), "--days", "0"]) == script.CANNOT and "at least one day" in capsys.readouterr().err
    assert script.main(["--until", UNTIL.isoformat(), "--dsn", "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"]) == script.CANNOT
    assert "cannot run" in capsys.readouterr().err
