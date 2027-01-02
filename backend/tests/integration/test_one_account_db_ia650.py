"""«Un solo relato» (IA-650) on a real database: the parts of a match's page are read as a reader is given them, what they do not say alike is kept with since when it is seen,
and the owner is told of it when it lasts, once, and in the morning. The transaction is rolled back."""

from __future__ import annotations

import copy
import json
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from fbi.api.audits import one_account as oa
from fbi.api.services import forecast as forecast_service
from fbi.api.services import intelligence, intelligence_console, product, records
from fbi.api.services import reading as reading_service
from fbi.api.switches import READER_LINES
from fbi.intel import leakage
from fbi.notify import coherence, morning, service
from fbi.picks.daily import product_day
from fbi.picks.ideas import job
from tests.integration.conftest import Seed
from tests.integration.test_last_minute_ia650 import squads
from tests.integration.test_match_forecast import AT, KO, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_pick_ideas_db_ia635 import Match, lined_up, match  # noqa: F401
from tests.integration.test_user_narrative import (  # noqa: F401
    RUN_AT,
    STORY,
    Model,
    answer,
    frozen,
    newer_packet,
    run,
)
from tests.integration.test_user_narrative import match as told_match

pytestmark = pytest.mark.integration

SOON = RUN_AT + timedelta(minutes=100)
MARTINEZ, HEATON = 9001, 9002


def still() -> float:
    return 0.0


def with_numbers() -> dict[str, Any]:
    """The story of the chronicle's tests, its two absent men with the number the provider knows them by."""
    content = copy.deepcopy(STORY)
    for man, who in zip(content["absences"]["home"]["players"], (MARTINEZ, HEATON), strict=True):
        man["player_id"] = who
    return content


@pytest.fixture()
def told(db: psycopg.Connection[Any], world: World, seed: Seed, monkeypatch: pytest.MonkeyPatch, frozen: None) -> int:  # noqa: F811
    """A match about to be played, with its chronicle written and shown, and the list of absences its page has."""
    for name, value in ((reading_service.USERS_SWITCH, "1"), (forecast_service.USERS_SWITCH, "1"), (reading_service.NARRATIVE_SWITCH, "on"), (READER_LINES, "off"), (job.SWITCH, "off")):
        monkeypatch.setenv(name, value)
    fid, _, ids = told_match(db, world, seed, content=with_numbers(), ko=SOON)
    assert run(db, Model(answer(ids))).counts["ok"] == 1
    listed(db, seed, fid, MARTINEZ, "Lisandro Martínez", "Missing Fixture", "Hamstring Injury")
    listed(db, seed, fid, HEATON, "Tom Heaton", "Questionable", "Knock")
    return fid


def listed(db: psycopg.Connection[Any], seed: Seed, fid: int, who: int, name: str, kind: str, reason: str) -> None:
    team = db.execute("SELECT provider_team_id FROM core.teams WHERE id = %s", (seed.home_team_id,)).fetchone()
    assert team is not None
    db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s) ON CONFLICT DO NOTHING", (who, name))
    db.execute("INSERT INTO core.player_absences (source, provider_fixture_id, provider_player_id, fixture_id, provider_team_id, player_name, absence_type, reason, payload_hash, fetched_at) "
               "SELECT 'api-football', f.provider_fixture_id, %s, f.id, %s, %s, %s, %s, %s, %s FROM core.fixtures f WHERE f.id = %s",
               (who, team[0], name, kind, reason, seed.payload_hash, AT, fid))


def men(db: psycopg.Connection[Any], fid: int, at: datetime) -> list[str]:
    found = oa.look(db, at=at, clock=still, fixture_ids=[fid])
    assert not found.unread, found.unread
    return [oa.told(d) for d in found.differences if d.what == "man"]


def test_the_chronicle_the_list_and_the_official_squad_are_asked_the_same_of_each_man(db: psycopg.Connection[Any], seed: Seed, told: int) -> None:
    found = oa.look(db, at=RUN_AT, clock=still, fixture_ids=[told])
    assert found.matches == [told] and not found.unread and found.checked["man"] == 2 and found.checked["words"] == 1 and "man" not in found.as_log()["by"], found.differences
    squads(db, seed, told, RUN_AT, HEATON)
    assert men(db, told, RUN_AT) == ["La crónica da a Tom Heaton en duda y la convocatoria oficial lo trae."]
    db.execute("DELETE FROM core.fixture_lineups WHERE fixture_id = %s", (told,))
    db.execute("UPDATE core.player_absences SET absence_type = 'Missing Fixture' WHERE provider_player_id = %s", (HEATON,))
    assert men(db, told, RUN_AT) == ["La crónica da a Tom Heaton en duda y la lista de bajas lo da por fuera."]
    db.execute("DELETE FROM core.player_absences WHERE provider_player_id = %s", (HEATON,))
    assert men(db, told, RUN_AT) == ["La crónica da a Tom Heaton en duda y la lista de bajas ya no lo tiene."]


def test_a_chronicle_from_before_the_data_of_now_is_that_and_its_players_are_not_asked_of(db: psycopg.Connection[Any], told: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading_service.BASIC_SWITCH, "on")
    content = with_numbers()
    content["absences"]["home"]["players"] = content["absences"]["home"]["players"][:1]
    newer_packet(db, told, 5, absences=content["absences"])
    db.execute("DELETE FROM core.player_absences WHERE provider_player_id = %s", (HEATON,))
    found = oa.look(db, at=RUN_AT, clock=still, fixture_ids=[told])
    said = {d.what: oa.told(d) for d in found.differences}
    assert said["words"] == "La crónica es de antes de los últimos datos, que el análisis ya tiene." and "man" not in found.checked, found.differences


def kept(db: psycopg.Connection[Any], at: datetime) -> dict[str, tuple[int, int, list[Any]]]:
    return {r[0]: (r[1], r[2], r[3]) for r in db.execute("SELECT rule, n_checked, n_violations, examples FROM intel.audit_checks WHERE checked_at = %s", (at,)).fetchall()}


def test_what_differs_is_kept_with_since_when_and_a_look_a_moment_later_is_not_taken(db: psycopg.Connection[Any], seed: Seed, told: int) -> None:
    db.execute("DELETE FROM core.player_absences WHERE provider_player_id = %s", (HEATON,))
    first = oa.run(db, at=RUN_AT, clock=still, commit=False)
    assert first is not None and first["matches"] == 1 and first["by"]["man"] == 1
    rows = kept(db, RUN_AT)
    assert rows[oa.SEEN] == (1, 0, [told]) and rows["man"][:2] == (2, 1)
    line = rows["man"][2][0]
    assert (line["match"], line["home"], line["away"], line["kickoff"], line["since"]) == (told, "Manchester United", "Liverpool", SOON.isoformat(), RUN_AT.isoformat())
    assert oa.run(db, at=RUN_AT + timedelta(minutes=10), clock=still, commit=False) is None
    later = RUN_AT + timedelta(minutes=30)
    assert oa.run(db, at=later, clock=still, commit=False) is not None
    assert kept(db, later)["man"][2][0]["since"] == RUN_AT.isoformat(), "seen since the first look"
    long_after = later + 4 * oa.EVERY
    oa.keep(db, oa.look(db, at=long_after, clock=still, fixture_ids=[told]))
    assert kept(db, long_after)["man"][2][0]["since"] == long_after.isoformat(), "whoever stopped looking does not know since when"


def test_the_owner_is_told_once_when_it_lasts_and_in_the_morning(db: psycopg.Connection[Any], seed: Seed, told: int, monkeypatch: pytest.MonkeyPatch) -> None:
    db.execute("DELETE FROM core.player_absences WHERE provider_player_id = %s", (HEATON,))
    monkeypatch.setattr(oa, "boards", lambda conn, *, at: (0, []))

    def looked(at: datetime) -> list[service.Draft]:
        assert oa.run(db, at=at, clock=still, commit=False) is not None
        only = [d for d in service.collect(db, at=at) if d.dedup_key.startswith("coherence:")]
        for d in only:
            db.execute("INSERT INTO audit.notifications (kind, dedup_key, title, body) VALUES (%s, %s, %s, %s) ON CONFLICT (dedup_key) DO NOTHING", (d.kind, d.dedup_key, d.title, d.body))
        return only

    assert looked(RUN_AT) == [], "a while apart is not an error: the analysis is written again"
    second = looked(RUN_AT + timedelta(minutes=30))
    assert [(d.kind, d.dedup_key, d.title) for d in second] == [("job_failing", f"coherence:{told}", "Algo no cuadra en Manchester United - Liverpool")]
    assert "• La crónica da a Tom Heaton en duda y la lista de bajas ya no lo tiene." in second[0].body
    looked(RUN_AT + timedelta(minutes=60))
    assert db.execute("SELECT count(*) FROM audit.notifications WHERE dedup_key LIKE 'coherence:%%'").fetchone() == (1,)
    assert coherence.drafts(db, at=SOON + timedelta(minutes=1)) == [], "once it has started nobody can put it right"
    assert coherence.drafts(db, at=RUN_AT + timedelta(hours=9)) == [], "nor is a look of long ago of now"

    day = product_day(RUN_AT)
    assert coherence.morning_line(db, day) == ["Ayer revisé un partido. Algo no cuadró en Manchester United - Liverpool. Avísale a Intelligence."]
    assert coherence.morning_line(db, day + timedelta(days=1)) == []
    body, _ = morning.finish(db, {"day": (day + timedelta(days=1)).isoformat(), "parts": {}}, at=RUN_AT + timedelta(days=1))
    assert "• Ayer revisé un partido. Algo no cuadró en" in body


def test_a_day_with_nothing_wrong_says_so_and_a_match_far_away_has_its_hour(db: psycopg.Connection[Any]) -> None:
    def row(at: datetime, rule: str, examples: list[Any], n: int = 1) -> None:
        db.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations, examples) VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)",
                   (product_day(at), at, oa.VERSION, rule, n, 0 if rule == oa.SEEN else len(examples), json.dumps(examples)))

    def line(fid: int, since: datetime, kickoff: datetime) -> dict[str, Any]:
        return {"key": f"{fid}:place:home:analisis:tabla", "match": fid, "home": f"Local {fid}", "away": f"Visita {fid}", "kickoff": kickoff.isoformat(), "since": since.isoformat(),
                "es": f"El análisis dice que Local {fid} es 3.º y la tabla, que es 4.º."}

    row(RUN_AT, oa.SEEN, [1, 2, 3], 3)
    row(RUN_AT, "place", [])
    assert coherence.morning_line(db, product_day(RUN_AT)) == ["Ayer revisé 3 partidos: la crónica, las estadísticas, las cuotas y los picks dijeron lo mismo en todos."]
    far, at = RUN_AT + timedelta(hours=8), RUN_AT + timedelta(minutes=30)
    row(at, oa.SEEN, [1, 2, 3, 4], 4)
    row(at, "place", [line(1, RUN_AT, far)])
    assert coherence.drafts(db, at=at) == [], "half an hour is what its analysis takes to be written again"
    at = RUN_AT + timedelta(minutes=80)
    row(at, "place", [line(i, RUN_AT, far) for i in (1, 2, 3)])
    assert [d.dedup_key for d in coherence.drafts(db, at=at)] == ["coherence:1", "coherence:2", "coherence:3"]
    at = RUN_AT + timedelta(minutes=110)
    row(at, "place", [line(i, RUN_AT, far) for i in (1, 2, 3, 4, 5)])
    many = coherence.drafts(db, at=at)
    assert [(d.dedup_key, d.title) for d in many] == [("coherence:many:2026-10-03", "Algo no cuadra en 5 partidos")] and "Y en 2 más." in many[0].body, "then it is what they share"
    assert coherence.morning_line(db, product_day(RUN_AT))[0].startswith("Ayer revisé 4 partidos. Algo no cuadró en Local 1 - Visita 1, ")


def test_the_leak_audit_s_readers_never_read_these_rows(db: psycopg.Connection[Any], told: int) -> None:
    db.execute("INSERT INTO intel.audit_checks (day, checked_at, version, rule, n_checked, n_violations) VALUES (%s, %s, %s, 'evidence_known', 5, 0)",
               (product_day(RUN_AT) - timedelta(days=1), RUN_AT - timedelta(days=1), leakage.VERSION))
    oa.run(db, at=RUN_AT, clock=still, commit=False)
    assert [r["rule"] for r in intelligence.runs(db, limit=1).data["leakage_audit"]] == ["evidence_known"]
    with db.cursor() as cur:
        cur.execute(intelligence_console.AUDIT_SQL, {})
        assert [r[1] for r in cur.fetchall()] == ["evidence_known"], "the last night of the audit, and not the look of a moment ago"


# ── the picks and their boards ─────────────────────────────────────────────────────────────────


@pytest.fixture()
def picks(match: Match, monkeypatch: pytest.MonkeyPatch) -> Match:  # noqa: F811
    monkeypatch.setenv(job.SWITCH, "on")
    match.run(AT)
    return match


def test_a_pick_is_asked_its_figure_its_price_and_its_reasons(picks: Match) -> None:
    found = oa.look(picks.db, at=AT, clock=still, fixture_ids=[picks.fid])
    assert not found.unread, found.unread
    assert found.checked["pct"] >= 2 and found.checked["board"] >= 4
    assert not {"pct", "tenths", "odds", "house", "board"} & set(found.as_log()["by"]), found.differences


def test_the_ideas_of_the_reading_are_a_part_of_the_page_too(picks: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-720: what the reading in force says, as the owner's page is given it (C-19), and nothing when the picks of the reading are off."""
    def parts() -> set[str]:
        unread: Counter[str] = Counter()
        said = oa.of_match(picks.db, picks.fid, at=AT, unread=unread)
        assert not unread, unread
        return {s.part for s in said}

    assert "lectura" in parts()
    monkeypatch.setenv(job.SWITCH, "off")
    assert not {"lectura", "conteos", "pick"} & parts()


def test_a_pick_that_still_waits_for_line_ups_already_out_is_found_and_the_next_pass_ends_it(picks: Match, seed: Seed) -> None:
    """IA-653: until its match is looked at again with them, the pick says «falta la alineación oficial» beside the tab that has it."""
    def waits(at: datetime) -> list[str]:
        return [oa.told(d) for d in oa.look(picks.db, at=at, clock=still, fixture_ids=[picks.fid]).differences if d.what == "waits"]

    assert waits(AT) == []
    squads(picks.db, seed, picks.fid, AT + timedelta(minutes=30))
    assert waits(AT + timedelta(minutes=29)) == [], "they are not known yet"
    assert len(waits(AT + timedelta(minutes=31))) == 2 and all("sigue a la espera de una alineación oficial que ya salió" in w for w in waits(AT + timedelta(minutes=31)))
    picks.packet(lined_up(), AT + timedelta(minutes=32))
    picks.run(AT + timedelta(minutes=33))
    assert waits(AT + timedelta(minutes=34)) == [], picks.life()


def test_the_two_boards_show_the_same_picks_and_only_of_one_method(picks: Match, monkeypatch: pytest.MonkeyPatch) -> None:
    today = KO - timedelta(hours=3)
    n, found = oa.boards(picks.db, at=today)
    assert n >= 6 and found == [], "two on each board, and the two parlays (and, since IA-661, the message of the day beside Picks)"
    whole: Callable[..., Any] = product.picks_board

    def without_picks(*a: Any, **k: Any) -> Any:
        return whole(*a, **k).model_copy(update={"data": whole(*a, **k).data.model_copy(update={"picks": []})})

    monkeypatch.setattr(product, "picks_board", without_picks)
    assert {oa.told(d) for d in oa.boards(picks.db, at=today)[1]} == {"Inicio lo enseña y Picks no lo tiene.", "El mensaje del día lo da en pie y Picks no lo tiene."}
    monkeypatch.setattr(product, "picks_board", whole)
    day: Callable[..., Any] = records.daily_board

    born_of: dict[str, Any] = {"reading": None}

    def with_a_parlay(*a: Any, **k: Any) -> Any:
        return day(*a, **k).model_copy(update={"data": day(*a, **k).data.model_copy(update={"daily_parlay": SimpleNamespace(**born_of)})})

    monkeypatch.setattr(records, "daily_board", with_a_parlay)
    assert [oa.told(d) for d in oa.boards(picks.db, at=today)[1]] == ["Inicio enseña un parlay del método anterior y Picks no tiene sus picks."]
    born_of["reading"] = object()
    assert oa.boards(picks.db, at=today)[1] == [], "one born of the readings of its matches is of this method (IA-726)"
    monkeypatch.setenv(job.SWITCH, "off")
    assert oa.boards(picks.db, at=today) == (0, [])


def test_the_matches_of_a_look_are_the_nearest_and_the_time_it_may_take_is_kept(picks: Match) -> None:
    assert oa.look(picks.db, at=AT, clock=still).matches == [], "it starts in twenty-six hours"
    near = KO - timedelta(hours=3)
    assert oa.look(picks.db, at=near, clock=still).matches == [picks.fid]
    times = iter((0.0, oa.SECONDS + 1))
    found = oa.look(picks.db, at=near, clock=lambda: next(times))
    assert (found.matches, dict(found.unread)) == ([], {"no_time": 1})
