"""RP-5.6 (IA-239) on the real schema: the count of the reports of absence a confirmed line-up denied.

The world is the one of the post-mortem tests (six finished matches of 1 Aug 2032, each with a pass; ``test_pm_v6_equals_v2.world``), where F5
already holds the plan's case: a player reported out who started, whose line-up came after the only pass - so nobody re-decided the report
and it still says ``CONFIRMED``. Added here:

    F4   the same case, re-decided: a pass saw the line-up (its evidence row is there) and the report is ``OUTDATED``
    F5   a doubt about a player who started, a report that proved right, a line-up row written AFTER the kick-off (it does not count as seen),
         and the reports nobody can judge: three from the web that name the player by name only, one retrieved after the kick-off, one of
         another kind, and a claim of research v2 without a player
    F1   a report by name of a match that has no line-up
    NP   a match with a line-up the AI never passed over

The REAL match review writes the post-mortems the measure reads (``match_review.review_matches``). Nothing is written by the measure; the
transaction is rolled back.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg.types.json import Jsonb
from scripts import ia_denied_reports as script

from fbi.ai import denied_reports as denied
from fbi.ai import gates
from fbi.ai.evidence import EvidenceIn, store
from fbi.intel import match_review

from .conftest import Seed
from .helpers import scalar
from .test_daily_records import AT
from .test_pm_v6_equals_v2 import lineup
from .test_pm_v6_equals_v2 import world as post_match_world
from .test_postmortem_v6 import LATE, Pm

pytestmark = pytest.mark.integration
H = timedelta(hours=1)


def team_of(pm: Pm, name: str, side: str) -> int:
    return int(scalar(pm.db.execute(f"SELECT {side}_team_id FROM core.fixtures WHERE id = %s", (pm.f[name],))))


def kickoff_of(pm: Pm, name: str) -> datetime:
    got: datetime = scalar(pm.db.execute("SELECT kickoff_at FROM core.fixtures WHERE id = %s", (pm.f[name],)))
    return got


def item(pm: Pm, name: str, side: str, *, key: str, kind: str = "injury", assertion: str = "out", status: str = "CONFIRMED",
         player: int | None = None, origin: str = "provider", at: datetime | None = None) -> int:
    """One stored item, written as the collectors leave it: the assertion inside ``attributes``, a web item with its address."""
    return int(scalar(pm.db.execute(
        "INSERT INTO ai.evidence (fixture_id, team_id, provider_player_id, kind, claim, origin, source_name, source_url, source_tier, retrieved_at, "
        "story_key, content_hash, confidence, relevance, attributes, status, status_reason, status_changed_at) VALUES "
        "(%s,%s,%s,%s,%s,%s,'Source',%s,%s,%s,%s,%s,0.9,0.8,%s,%s,'t',%s) RETURNING id",
        (pm.f[name], team_of(pm, name, side), player, kind, f"claim {key}", origin, f"https://example.test/{key}" if origin == "web" else None,
         "media" if origin == "web" else "official", at or AT - H, f"story-{key}", f"hash-{key}",
         Jsonb({"assertion": assertion} | ({} if player is not None else {"player_name": f"Name {key}"})), status, at or AT - H))))


def starter(pm: Pm, name: str, side: str, player: int) -> None:
    pm.cur.execute("INSERT INTO core.fixture_lineup_players (fixture_id, team_side, source, provider_player_id, player_name, shirt_number, "
                   "position, is_starter) VALUES (%s,%s,'api-football',%s,%s,7,'M',true)", (pm.f[name], side, player, f"Starter {player}"))


@pytest.fixture()
def world(db: psycopg.Connection[Any], seed: Seed) -> dict[str, Any]:
    pm = post_match_world(db, seed)
    ids: dict[str, Any] = {"pm": pm, "F4": pm.f["F4"], "F5": pm.f["F5"]}
    ids["denied_standing"] = int(scalar(db.execute("SELECT id FROM ai.evidence WHERE fixture_id = %s AND provider_player_id = 501", (pm.f["F5"],))))
    # F4: reported out, started, and re-decided - a pass saw the line-up before the kick-off
    ids["denied_replaced"] = item(pm, "F4", "home", key="f4-401", player=401, status="OUTDATED")
    item(pm, "F4", "home", key="f4-lineup", kind="lineup", assertion="info", at=AT + H)
    # F5: a doubt about a starter, a report that proved right, and a line-up row from after the kick-off
    starter(pm, "F5", "away", 502)
    ids["doubt"] = item(pm, "F5", "away", key="f5-502", kind="doubtful", assertion="doubtful", status="PROBABLE", player=502)
    ids["right"] = item(pm, "F5", "away", key="f5-503", player=503)
    item(pm, "F5", "away", key="f5-lineup-late", kind="lineup", assertion="info", at=kickoff_of(pm, "F5") + H)
    # the reports nobody can set against a line-up: by name only
    item(pm, "F5", "home", key="f5-n1", origin="web", status="PROBABLE")
    item(pm, "F5", "home", key="f5-n2", origin="web", kind="doubtful", assertion="doubtful", status="OUTDATED")
    item(pm, "F5", "away", key="f5-n3", origin="web", assertion="available", status="PROBABLE")
    item(pm, "F5", "home", key="f5-late", origin="web", status="PROBABLE", at=kickoff_of(pm, "F5") + H)
    item(pm, "F5", "home", key="f5-news", origin="web", kind="news", assertion="info", status="PROBABLE")
    item(pm, "F1", "home", key="f1-n1", origin="web", status="PROBABLE")
    _, created = store(db, EvidenceIn(
        fixture_id=pm.f["F5"], team_id=team_of(pm, "F5", "home"), kind="injury", claim="El equipo llega con una baja en defensa.", origin="web",
        source_name="marca", retrieved_at=AT - H, story_key="web-v2-F5-team", source_url="https://www.marca.com/futbol/f5-v2-team.html",
        published_at=AT - 2 * H, assertion="out", claim_type="OUT", subject_type="TEAM", subject_id=team_of(pm, "F5", "home"),
        fresh_until=AT + 20 * H), at=AT - H)
    assert created
    # NP: a match with a line-up the AI never passed over
    pm.cur.execute("INSERT INTO core.fixtures (provider_fixture_id, competition_season_id, home_team_id, away_team_id, kickoff_at) "
                   "SELECT 7350901, competition_season_id, home_team_id, away_team_id, kickoff_at FROM core.fixtures WHERE id = %s RETURNING id",
                   (pm.f["F4"],))
    pm.f["NP"] = ids["NP"] = int(scalar(pm.cur))
    lineup(pm, "NP", "home", player=901, fetched_hours_after=2)
    reviewed = match_review.review_matches(db, at=LATE)
    assert reviewed.errors == [] and reviewed.matches >= 2, reviewed
    ids["reviewed"] = reviewed.matches
    return ids


def test_the_denied_reports_of_the_window_and_which_were_replaced(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    w = denied.window(db, until=LATE)
    r = w.reviewed
    assert (r.matches, r.judged, r.unreadable) == (world["reviewed"], 4, 0), "501 and 401 denied, 502 a doubt, 503 right"
    assert (r.denied.reports, r.denied.replaced, r.denied.not_replaced) == (2, 1, 1)
    assert r.denied_by_origin == {"provider": denied.Tally(2, 1)} and r.doubts == denied.Tally(1, 1)
    assert r.matches_with_denied == 2 and r.matches_with_not_replaced == (world["F5"],), "F5: the line-up came after its only pass"
    assert w.criterion_met is False


def test_the_review_the_measure_reads_is_the_one_the_match_review_wrote(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    """The stored findings of F5, as ``fbi.intel.match_review`` leaves them, read entry by entry: no entry is unreadable."""
    findings = scalar(db.execute("SELECT findings FROM intel.match_postmortems WHERE fixture_id = %s", (world["F5"],)))
    judged, unreadable = denied.judged_of(world["F5"], findings)
    assert unreadable == 0 and len(judged) == len(findings["evidence"]) == 3
    by_id = {j.evidence_id: (j.verdict, j.status, j.origin, j.replaced) for j in judged}
    assert by_id == {world["denied_standing"]: ("wrong", "CONFIRMED", "provider", False), world["doubt"]: ("started", "PROBABLE", "provider", False),
                     world["right"]: ("right", "CONFIRMED", "provider", False)}


def test_the_latest_review_of_a_match_is_the_one_read(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    db.execute("INSERT INTO intel.match_postmortems (fixture_id, created_at, version, outcome, findings) VALUES (%s, %s, 'pm-old', '{}', %s)",
               (world["F5"], LATE - H, Jsonb({"evidence": []})))
    assert denied.window(db, until=LATE).reviewed.denied == denied.Tally(2, 1), "the older review, with nothing in it, is not the one read"
    db.execute("INSERT INTO intel.match_postmortems (fixture_id, created_at, version, outcome, findings) VALUES (%s, %s, 'pm-next', '{}', %s)",
               (world["F5"], LATE + H, Jsonb({"evidence": [{"evidence_id": 1, "verdict": "bogus", "status": "CONFIRMED"}]})))
    after = denied.window(db, until=LATE).reviewed
    assert (after.denied, after.unreadable) == (denied.Tally(1, 0), 1), "a newer review replaces the match's, and what it cannot read is said"


def test_whether_a_pass_saw_the_line_up(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    s = denied.window(db, until=LATE).seen
    assert (s.with_pass, s.seen, s.not_seen, s.without_pass, s.share) == (2, 1, 1, 1, 0.5), \
        "F4 seen; F5 not (its only line-up row is from after the kick-off); NP has a line-up and no pass"


def test_the_reports_without_a_player_id_are_counted_and_never_judged(db: psycopg.Connection[Any], world: dict[str, Any],
                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    u = denied.window(db, until=LATE).unjudged
    assert (u.reports, u.negative, u.standing, u.by_origin) == (3, 2, 1, {"web": 3}), \
        "of F5's three by name: two say out or doubtful, one of them already outdated; not the late one, the news, F1's (no line-up) nor v2's"
    shown = denied.window(db, until=LATE, typed=True).unjudged
    assert (shown.reports, shown.negative, shown.standing) == (4, 3, 2), "the claim of research v2 counts only when the question says so"
    monkeypatch.setattr("fbi.ai.config.environment", lambda: {"FBI_AI_MODE": "shadow", "FBI_AI_RESEARCH_V2": "on"})
    assert denied.window(db, until=LATE).unjudged.reports == 3, "on without the evidence of its gate: still hidden"
    gates.record_gate(db, gate="research_v2", passed=True, at=AT, evidence={"gate": "research-v2-gate", "days": 7})
    assert denied.window(db, until=LATE).unjudged.reports == 4


def test_the_edges_of_the_window(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    """A match belongs to the window by its kick-off: from the first instant of the window, and not at its last."""
    pm: Pm = world["pm"]
    before = denied.window(db, until=AT)
    assert (before.reviewed.matches, before.seen.with_pass, before.unjudged.reports, before.criterion_met) == (0, 0, 0, None), \
        "no match had kicked off: nothing was reviewed, and nothing is said about the indicator"
    k4, k5 = kickoff_of(pm, "F4"), kickoff_of(pm, "F5")
    assert k5 - k4 == 2 * H, "F4 (and NP, its copy) at +8 h, F5 at +10 h"
    upto = denied.window(db, until=k5)  # the window ends where F5 begins: F5 is outside
    assert upto.reviewed.denied == denied.Tally(1, 0) and upto.criterion_met is True, "only F4's report, which was replaced"
    assert (upto.seen.with_pass, upto.seen.seen, upto.seen.without_pass, upto.unjudged.reports) == (1, 1, 1, 0)
    assert denied.window(db, until=k5 + timedelta(seconds=1)).reviewed.denied == denied.Tally(2, 1)
    assert denied.window(db, until=k4 + timedelta(days=1), days=1).reviewed.denied == denied.Tally(2, 1), "a window that begins at F4's kick-off holds it"
    later = denied.window(db, until=k4 + timedelta(days=1, seconds=1), days=1)
    assert later.reviewed.denied == denied.Tally(1, 1) and later.seen.without_pass == 0, "a second later, F4 and NP are before it"
    # the three readings share the edges: the line-ups and the reports without an id of F5, by its kick-off
    from_k5 = denied.window(db, until=k5 + timedelta(days=1), days=1)
    assert (from_k5.reviewed.denied, from_k5.seen.with_pass, from_k5.seen.seen, from_k5.unjudged.reports) == (denied.Tally(1, 1), 1, 0, 3)
    past_k5 = denied.window(db, until=k5 + timedelta(days=1, seconds=1), days=1)
    assert (past_k5.reviewed.denied, past_k5.seen.with_pass, past_k5.seen.without_pass, past_k5.unjudged.reports) == (denied.Tally(), 0, 0, 0)
    to_k5 = denied.window(db, until=k5 + timedelta(seconds=1))
    assert (to_k5.seen.with_pass, to_k5.seen.without_pass, to_k5.unjudged.reports) == (2, 1, 3), "and a second after its kick-off it is inside"
    with pytest.raises(ValueError, match="at least one day"):
        denied.window(db, until=LATE, days=0)


def test_the_measure_writes_nothing(db: psycopg.Connection[Any], world: dict[str, Any]) -> None:
    def state() -> tuple[Any, ...]:
        return tuple(db.execute(f"SELECT count(*), coalesce(sum(hashtext(t::text)::bigint), 0) FROM {table} t").fetchone()
                     for table in ("ai.evidence", "intel.match_postmortems", "ai.fixture_passes", "core.fixture_lineups"))

    before = state()
    script.report(denied.window(db, until=LATE))
    assert state() == before, "no status is re-decided and no row is added"


def test_the_report_of_the_world_and_what_the_script_refuses(db: psycopg.Connection[Any], world: dict[str, Any],
                                                             capsys: pytest.CaptureFixture[str]) -> None:
    r = script.report(denied.window(db, until=LATE))
    json.dumps(r)
    assert (r["criterion_met"], r["denied_not_replaced"], r["denied"], r["matches_with_not_replaced"]) == \
        (False, 1, {"reports": 2, "replaced": 1, "not_replaced": 1}, [world["F5"]])
    assert r["lineup"] == {"matches_with_pass": 2, "seen_by_a_pass": 1, "not_seen": 1, "share_seen": 0.5, "matches_without_pass": 1}
    assert r["without_player_id"] == {"reports": 3, "negative": 2, "negative_standing": 1, "by_origin": {"web": 3}}
    text = script.render(r)
    assert "NO SE CUMPLE" in text and "Desmentidos (decían «fuera» y fue titular): 2 · sustituidos: 1 · SIN SUSTITUIR: 1" in text
    assert f"Partidos con un desmentido sin sustituir (1): {world['F5']}" in text and "origen provider: 2 desmentidos · sin sustituir 1" in text
    assert "una pasada vio la alineación antes del saque: 1 (50.0 %) · ninguna la vio: 1" in text and "(aparte: 1 partidos con alineación" in text
    assert "sin identificador de jugador (nadie puede contrastarlos con la alineación): 3 · dicen «fuera» o «duda»: 2 · de ellos siguen en pie: 1" in text
    assert script.main(["--until", "2032-08-02T12:00:00"]) == script.CANNOT and "offset" in capsys.readouterr().err
    assert script.main(["--until", LATE.isoformat(), "--days", "0"]) == script.CANNOT and "at least one day" in capsys.readouterr().err
    assert script.main(["--until", LATE.isoformat(), "--dsn", "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"]) == script.CANNOT
    assert "cannot run" in capsys.readouterr().err
