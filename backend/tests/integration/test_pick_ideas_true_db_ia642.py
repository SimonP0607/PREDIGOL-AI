"""IA-642 on a real database: how sure a piece of news is told follows the words it is told with, and a mean is only of the matches that have it."""

from __future__ import annotations

from datetime import timedelta

import pytest

from fbi.ai import evidence
from fbi.ai.evidence import WORDED_AS_EXPECTED, EvidenceIn, store
from fbi.intel import dossier
from fbi.picks.ideas import sheet as sheet_module
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture)
from tests.integration.test_news_certainty_ia554 import OUTLET, SECOND, URL
from tests.integration.test_pick_ideas_db_ia635 import Match, match  # noqa: F401  (match is the fixture)
from tests.integration.test_pick_ideas_press_db_ia641 import side

pytestmark = pytest.mark.integration

HOPE = {OUTLET: "Se espera que {} se pierda el partido por lesión.", SECOND: "{} es poco probable que juegue: el técnico lo mira en el último entrenamiento."}
FACT = {OUTLET: "{} no jugará el partido por lesión.", SECOND: "El técnico contó que {} sigue lesionado y mira el partido desde la tribuna."}


def told(match: Match, player: str, says: dict[str, str]) -> list[tuple[str, str]]:  # noqa: F811
    team, at = side(match, "home")[0], AT - timedelta(hours=3)
    for name in (OUTLET, SECOND):
        store(match.db, EvidenceIn(fixture_id=match.fid, team_id=team, kind="injury", claim=says[name].format(player), origin="web", source_name=name, source_tier="media", retrieved_at=at,
                                   source_url=URL[name] + player.lower(), story_key=f"web:{match.fid}:home:{player.lower()}:injury:out", assertion="out", attributes={"player_name": player}), at=at)
    evidence.refresh_statuses(match.db, match.fid, at=AT - timedelta(hours=1), kickoff=KO, lineup_starters={}, absences_checked_at=None, failing=frozenset())
    rows = match.db.execute("SELECT status, status_reason FROM ai.evidence WHERE fixture_id = %s AND attributes->>'player_name' = %s ORDER BY id", (match.fid, player)).fetchall()
    return [(str(r[0]), str(r[1])) for r in rows]


def test_two_outlets_that_expect_it_leave_it_probable_and_the_review_reads_what_it_always_did(match: Match) -> None:  # noqa: F811
    assert {s for s, _ in told(match, "Bruno", FACT)} == {"CONFIRMED"}
    lowered = told(match, "Tiago", HOPE)
    assert len(lowered) == 2 and {s for s, _ in lowered} == {"PROBABLE"}
    assert all(why.startswith(WORDED_AS_EXPECTED) and why.endswith("[before IA-554: CONFIRMED]") for _, why in lowered)


def test_the_matches_that_have_each_statistic_are_counted_as_the_packet_counts_them(match: Match, seed: Seed) -> None:  # noqa: F811
    db, (home, _), (away, _) = match.db, side(match, "home"), side(match, "away")
    params = {"home": home, "away": away, "kickoff": KO, "at": AT, "n": sheet_module.LAST}
    assert dossier.N == sheet_module.LAST
    of = {"home": home, "away": away}
    before = {str(r[0]): r[1:] for r in db.execute(sheet_module.KNOWN_SQL, params).fetchall()}
    for which, team in of.items():
        listed = [r[0] for r in db.execute(dossier.MATCHES_SQL, {"team": team, "kickoff": KO, "at": AT, "n": dossier.N}).fetchall()]
        stats = db.execute(dossier.STATS_SQL, {"fixtures": listed, "at": AT}).fetchall()
        assert len(listed) >= 1 and before[which][0] <= len(listed) and before[which][0] <= len(stats)
    newest = db.execute(dossier.MATCHES_SQL, {"team": home, "kickoff": KO, "at": AT, "n": 1}).fetchone()
    assert newest is not None
    db.execute("DELETE FROM core.fixture_team_stats WHERE fixture_id = %s", (newest[0],))
    without = {str(r[0]): r[1:] for r in db.execute(sheet_module.KNOWN_SQL, params).fetchall()}["home"]
    at_home = "home" if newest[2] else "away"
    for team_side, shots, sot, corners in ((at_home, 12, None, 5), ("away" if at_home == "home" else "home", 9, 3, 4)):
        db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, fetched_at, shots, shots_on_target, corners, payload_hash) "
                   "VALUES (%s, %s, 'api-football', %s, %s, %s, %s, %s)", (newest[0], team_side, AT - timedelta(days=1), shots, sot, corners, seed.payload_hash))
    now = {str(r[0]): r[1:] for r in db.execute(sheet_module.KNOWN_SQL, params).fetchall()}["home"]
    assert now == (without[0] + 1, without[1], without[2] + 1), "its shots and its corners are known, and how many were on target is not"
    page = sheet_module.read(db, match.fid, at=AT)
    assert page is not None and set(page.counted) == {"home", "away"} and page.counted["home"] == dict(zip(("shots", "sot", "corners"), now, strict=True))


def test_a_league_whose_sheets_come_empty_gives_no_pick_though_its_packet_counts_them(match: Match) -> None:  # noqa: F811
    match.run(AT)
    assert match.rows("idea_picks"), "with the sheets it has two"
    match.db.execute("DELETE FROM core.fixture_team_stats")
    page = sheet_module.read(match.db, match.fid, at=AT)
    assert page is not None and page.last_ten("home")["n_stats"] == 10 and not page.has_stats
