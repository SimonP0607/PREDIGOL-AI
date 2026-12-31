"""IA-650 on a real database: the official squads come in twenty minutes before kick-off, and the match's packet is built again and its chronicle written from it in the very
next run - ahead of the others, without waiting two hours and with a call of its own - ; whatever came in before the packet, or concerns a match that is not near, moves nothing."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import last_minute
from fbi.ai import packet as packets
from fbi.ai.calendar import DAY_TZ
from fbi.ai.packet import Packet, PacketBuilder
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import AT, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_user_narrative import (
    RUN_AT,
    SETTINGS,
    STORY,
    Model,
    S,
    answer,
    count,
    frozen,  # noqa: F401
    match,
    run,
)

pytestmark = pytest.mark.integration

KO = RUN_AT + timedelta(minutes=45)
IN = RUN_AT + timedelta(minutes=20)
"""The official squads, twenty-five minutes before kick-off."""


@pytest.fixture(autouse=True)
def _tracked(db: psycopg.Connection[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    db.execute("UPDATE core.competitions SET is_tracked = true")
    monkeypatch.setattr(packets, "_reused_at", {})


def squads(db: psycopg.Connection[Any], seed: Seed, fid: int, at: datetime, *players: int) -> None:
    """The two official squads of a match, as PrediGol first saw them ``at``; ``players`` are in the home one."""
    for side in ("home", "away"):
        db.execute("INSERT INTO core.fixture_lineups (fixture_id, team_side, source, payload_hash, fetched_at) VALUES (%s, %s, 'api-football', %s, %s)", (fid, side, seed.payload_hash, at))
        for i, who in enumerate((*players, *range(100, 118))[:18] if side == "home" else range(200, 218)):
            db.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, is_starter) VALUES (%s, %s, 'api-football', %s, %s, %s)",
                       (fid, side, who, f"Jugador {who}", i < 11))


def newest(db: psycopg.Connection[Any], fid: int) -> tuple[datetime, dict[str, Any]]:
    row = db.execute("SELECT as_of, content FROM ai.match_packets WHERE fixture_id = %s ORDER BY as_of DESC, id DESC LIMIT 1", (fid,)).fetchone()
    assert row is not None
    return row[0], row[1]


def test_the_packet_is_built_again_once_when_the_squads_come_in(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:  # noqa: F811
    fid, _, _ = match(db, world, seed, ko=KO)
    assert last_minute.follow(db, SETTINGS, at=IN) == {}, "nothing of who plays has come in"
    squads(db, seed, fid, IN)
    assert last_minute.follow(db, SETTINGS, at=IN - timedelta(minutes=1)) == {}, "what is known by that moment"
    assert last_minute.follow(db, SETTINGS, at=IN + timedelta(minutes=2)) == {"packets_brought_up": 1}
    as_of, content = newest(db, fid)
    assert as_of == IN + timedelta(minutes=2) and content["lineups"]["confirmed"] is True, "the same builder as the cycle's, with the squads in"
    assert last_minute.follow(db, SETTINGS, at=IN + timedelta(minutes=12)) == {}
    assert count(db, "ai.match_packets") == 2


def test_a_change_of_the_list_of_absences_counts_and_a_match_that_is_not_near_does_not(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:  # noqa: F811
    fid, _, _ = match(db, world, seed, ko=RUN_AT + last_minute.NEAR - timedelta(minutes=5))
    far, _, _ = match(db, world, seed, past=False, ko=RUN_AT + last_minute.NEAR + timedelta(minutes=5))
    for f in (fid, far):
        db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, player_name, absence_type, reason, "
                   "payload_hash, origin, normalizer_version) VALUES (%s, 'api-football', 9001, %s, 'LISTED', 1, 'Tom Heaton', 'Missing Fixture', 'Knock', %s, 'answer', 'test')",
                   (f, RUN_AT - timedelta(minutes=3), seed.payload_hash))
    assert last_minute.follow(db, SETTINGS, at=RUN_AT) == {"packets_brought_up": 1}
    assert newest(db, fid)[0] == RUN_AT and newest(db, far)[0] == AT, "an hour is soon enough for the other"


def test_a_match_that_fails_is_told_and_left_and_the_rest_waits_when_the_time_is_over(db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
                                                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    fid, _, _ = match(db, world, seed, ko=KO)
    squads(db, seed, fid, IN)

    def broken(self: Any, fixture_id: int, *, at: datetime) -> Packet | None:
        db.execute("SELECT 1/0")
        return None

    monkeypatch.setattr(PacketBuilder, "build", broken)
    assert last_minute.follow(db, SETTINGS, at=IN) == {"packets_behind_failed": 1}
    assert count(db, "ai.match_packets") == 1, "and the transaction is alive"
    times = iter((0.0, last_minute.SECONDS + 1))
    assert last_minute.follow(db, SETTINGS, at=IN, clock=lambda: next(times)) == {"packets_behind_left": 1}


def with_the_squads(ids: dict[str, int]) -> dict[str, Any]:
    """The chronicle once Tom Heaton, in doubt until then, is on the bench - and Mohamed Salah is not: the news that had him in doubt is over (IA-654), and so is the
    rumour of who keeps goal."""
    said = answer(ids)
    for lang, line in (("es", "Lisandro Martínez, titular habitual, es baja por una lesión en el isquiotibial."),
                       ("en", "Lisandro Martínez, a regular starter, is out with a hamstring injury.")):
        said[lang]["home"][1] = S(line, "P:absences.home.1")
        said[lang]["away"] = [s for s in said[lang]["away"] if f"E:{ids['doubt']}" not in s["refs"]]
        said[lang]["risks"] = [S("El Manchester United no podrá contar con Lisandro Martínez." if lang == "es" else "Manchester United will be without Lisandro Martínez.",
                                 "P:absences.home.1")]
    return said


def test_the_chronicle_is_written_again_in_the_same_run_without_waiting_two_hours(db: psycopg.Connection[Any], world: World, seed: Seed,  # noqa: F811
                                                                                  monkeypatch: pytest.MonkeyPatch, frozen: None) -> None:  # noqa: F811
    fid, _, ids = match(db, world, seed, ko=KO)
    model = Model(answer(ids), with_the_squads(ids))
    assert run(db, model).counts["ok"] == 1
    before = newest(db, fid)[1]

    def built(self: Any, fixture_id: int, *, at: datetime) -> Packet:
        home = {**STORY["absences"]["home"], "players": STORY["absences"]["home"]["players"][:1]}
        return Packet(fixture_id=fixture_id, as_of=at, content={**before, "lineups": {"confirmed": True}, "absences": {**STORY["absences"], "home": home}}, sources=[], missing=["stats"],
                      quality={}, version="packet-v8")

    monkeypatch.setattr(PacketBuilder, "build", built)
    ten = timedelta(minutes=10)
    assert run(db, model, later=ten).counts["ok"] == 0 and len(model.asked) == 1, "nothing new: two hours between one and the next"
    squads(db, seed, fid, IN)
    report = run(db, model, later=2 * ten + timedelta(minutes=1))
    assert (report.counts["packets_brought_up"], report.counts["ok"], report.counts["errors"]) == (1, 1, 0), report.counts
    assert "Tom Heaton" in model.asked[0].user and "Tom Heaton" not in model.asked[1].user
    assert f"E:{ids['doubt']}" in model.asked[0].user and f"E:{ids['doubt']}" not in model.asked[1].user and f"E:{ids['injury']}" in model.asked[1].user
    again = run(db, model, later=3 * ten + timedelta(minutes=1))
    assert (again.counts["packets_brought_up"], again.counts["due"], again.counts["ok"], len(model.asked)) == (0, 0, 0, 2), "once: the chronicle is from after them now"


def test_the_two_elevens_are_the_official_line_ups_even_when_no_bench_comes(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:  # noqa: F811
    """IA-667. Felgueiras - Estrela, 31 Dec 2026: the provider gave the two elevens twenty minutes before kick-off and no bench, and the chronicle went on ending «el
    once de cada equipo… tienen la última palabra» under the eleven that already was. In 30 days, 164 of the 2.198 matches with both elevens had fewer than eighteen men."""
    fid, _, _ = match(db, world, seed, ko=KO)

    def in_(at: datetime) -> bool:
        read = un.build_input(db, fid, at=at)
        assert isinstance(read, un.NarrativeInput), read
        return read.squads

    after = IN + timedelta(minutes=2)
    squads(db, seed, fid, IN)
    assert not in_(after), "the packet is the one of before them"
    assert last_minute.follow(db, SETTINGS, at=after) == {"packets_brought_up": 1}
    assert in_(after), "the whole squads"
    db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s AND NOT is_starter", (fid,))
    assert in_(after), "the elevens alone"
    db.execute("DELETE FROM core.fixture_lineup_players WHERE fixture_id = %s AND team_side = 'away' AND provider_player_id = 200", (fid,))
    assert not in_(after), "ten men are not an official line-up: the sheet is still being filled in"


def due(db: psycopg.Connection[Any], at: datetime) -> dict[int, bool]:
    from psycopg.rows import dict_row

    with db.cursor(row_factory=dict_row) as cur:
        cur.execute(un.DUE_SQL, {"kicked": at - un.AFTER_KICKOFF, "until": at + un.AHEAD, "at": at, "recent": at - un.RECHECK_AFTER, "tz": DAY_TZ.key, "early": un.EARLY_UNTIL,
                                 "late": at + un.LATE, "version": un.VERSION})
        return {int(r["fixture_id"]): bool(r["squads"]) for r in cur.fetchall()}


def written(db: psycopg.Connection[Any], fid: int, at: datetime, *, model: str = "claude-haiku-5-5") -> None:
    db.execute("INSERT INTO ai.user_narratives (fixture_id, created_at, version, packet_id, data_at, reading_hash, input_hash, status, content, rejected, provider, model, attempts, usage_ids, "
               "cost_usd) VALUES (%s, %s, %s, (SELECT max(id) FROM ai.match_packets WHERE fixture_id = %s), %s, %s, %s, 'rejected', NULL, '[]', 'anthropic', %s, 1, '{}', 0)",
               (fid, at, un.VERSION, fid, AT, "a" * 64, f"{int(at.timestamp()):064x}", model))


def test_which_matches_the_squads_make_due_and_what_they_may_spend(db: psycopg.Connection[Any], world: World, seed: Seed) -> None:  # noqa: F811
    told, _, _ = match(db, world, seed, ko=KO)
    never, _, _ = match(db, world, seed, past=False, ko=KO + timedelta(minutes=1))
    after, _, _ = match(db, world, seed, past=False, ko=KO + timedelta(minutes=2))
    now = IN + timedelta(minutes=2)
    for i in range(4):
        written(db, told, RUN_AT - timedelta(minutes=i))
    written(db, after, IN + timedelta(minutes=1))
    assert due(db, now) == {never: False}, "one was told an hour ago and the other just now"
    for fid in (told, never, after):
        squads(db, seed, fid, IN)
    assert due(db, now) == {told: True, never: False}, "the one told after them waits, and the one never told has its turn as any other"
    written(db, told, IN + timedelta(minutes=1), model=un.RECHECK_MODEL)
    assert due(db, now) == {told: True, never: False}, "a chronicle the checks made again was not written from them"
    with db.cursor() as cur:
        cur.execute(un.KICKOFF_SQL, {"fixture": told, "at": now, "version": un.VERSION})
        assert cur.fetchone() == (KO, True)
    assert (un.day_calls(KO, now), un.day_calls(KO, now, squads=True), un.day_calls(KO, KO + timedelta(minutes=1), squads=True)) == (4, 5, 3)
    assert due(db, KO + timedelta(minutes=5)).get(told) is not True, "once it has started, the chronicle of before is the one it keeps"


def test_the_squads_go_first(db: psycopg.Connection[Any]) -> None:
    def row(fixture: int, **more: Any) -> dict[str, Any]:
        return {"fixture_id": fixture, "has_pick": False, "tier": 3, "absences": 0, "news": 0, "kickoff_at": KO, "squads": False, "told": True} | more

    rows = [row(1, has_pick=True, tier=1, absences=8, news=4), row(2, squads=True), row(3, tier=1)]
    assert un.candidates(rows) == [2, 1, 3], "the next run would find it started"
