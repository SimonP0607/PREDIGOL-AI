"""IA-521 in a real database: the packet keeps what each side has done against the clubs that are today in the third of the table its
rival is in (``table_record``), only when its stored results are, win for win, the matches its row of the table counts, and no model is
given that block; the story keeps it and the code writes it at the end of each side's paragraph. And what a side's line-ups say of a
short rest is kept as whole numbers (``PacketBuilder._rotation``).

The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import psycopg
import pytest

from fbi.ai import minutes_facts, views
from fbi.ai import packet as packets
from fbi.ai.packet import PacketBuilder, store_packet
from fbi.api.services import reading as reading_service
from fbi.api.services import story as story_service
from fbi.narrative import job as un
from tests.integration.conftest import Seed
from tests.integration.test_competition_phases_db import rr
from tests.integration.test_minutes_facts_db import AT, KICKOFF, XI, played, start
from tests.integration.test_packet_settled_ia347 import START, WEEK, League

pytestmark = pytest.mark.integration

SIDES = 12
PLAYED = 8
STAGE = "League Stage"


def season(db: psycopg.Connection[Any], league: int) -> tuple[League, dict[int, list[int]], list[list[tuple[int, int]]], datetime]:
    """Twelve sides, one round each against the others: eight rounds played - the home side won every match 1-0 - and the ninth to
    play; the table of those eight rounds, by points and then by the side's number."""
    lg = League(db, league, SIDES)
    pairs = rr(list(lg.team))
    games = lg.rounds(lg.cs, STAGE, pairs, START, PLAYED)
    ko = START + PLAYED * WEEK
    home = {n: sum(1 for games_ in pairs[:PLAYED] for h, _ in games_ if h == n) for n in lg.team}
    table = sorted(lg.team, key=lambda n: (-3 * home[n], n))
    with db.cursor() as cur:
        for rank, n in enumerate(table, 1):
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                        'losses, goals_for, goals_against, "group", description, home_played, home_wins, home_draws, home_losses, '
                        "home_goals_for, home_goals_against, away_played, away_wins, away_draws, away_losses) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, 0, %s, %s, %s, 'Liga', NULL, %s, %s, 0, 0, %s, 0, %s, 0, 0, %s)",
                        (lg.cs, lg.team[n], ko - timedelta(days=2), rank, 3 * home[n], PLAYED, home[n], PLAYED - home[n], home[n],
                         PLAYED - home[n], home[n], home[n], home[n], PLAYED - home[n], PLAYED - home[n]))
    return lg, games, pairs, ko


def expected(pairs: list[list[tuple[int, int]]], side: int, rival: int) -> dict[str, Any] | None:
    """The record of ``side`` against the clubs of the third ``rival`` is in, counted by hand from the rounds played."""
    home = {n: sum(1 for games in pairs[:PLAYED] for h, _ in games if h == n) for n in range(1, SIDES + 1)}
    rank = {n: i for i, n in enumerate(sorted(home, key=lambda n: (-3 * home[n], n)), 1)}
    name, first, last = ("top", 1, 4) if rank[rival] <= 4 else ("bottom", 9, 12) if rank[rival] > 8 else ("middle", 5, 8)
    wins = sum(1 for games in pairs[:PLAYED] for h, a in games if h == side and first <= rank[a] <= last)
    losses = sum(1 for games in pairs[:PLAYED] for h, a in games if a == side and first <= rank[h] <= last)
    if not wins + losses:
        return None
    return {"third": name, "first": first, "last": last, "teams": SIDES, "own": first <= rank[side] <= last, "played": wins + losses,
            "wins": wins, "draws": 0, "losses": losses}


def built(db: psycopg.Connection[Any], fixture: int, ko: datetime) -> packets.Packet:
    got = PacketBuilder(db).build(fixture, at=ko - timedelta(hours=3))
    assert got is not None
    return got


def test_the_packet_keeps_the_record_against_the_rivals_third_and_no_model_is_given_it(db: psycopg.Connection[Any], seed: Seed) -> None:
    _lg, games, pairs, ko = season(db, 99521)
    seen = 0
    for (h, a), fid in zip(pairs[PLAYED], games[PLAYED + 1], strict=True):
        got = built(db, fid, ko)
        want = {side: rec for side, mine, rival in (("home", h, a), ("away", a, h)) if (rec := expected(pairs, mine, rival)) is not None}
        block = got.content.get("table_record")
        assert block == ({"version": packets.TABLE_RECORD, **want} if want else None), (h, a)
        if block is None:
            continue
        seen += 1
        assert {"block": "table_record", "derived_from": ["standings"], "table": "core.fixture_results", "as_of": got.as_of.isoformat(),
                "version": packets.TABLE_RECORD} in got.sources
        # NO MODEL IS GIVEN THE BLOCK: the pick reviewer reads the packet it read, with the hash it had; the brief, the same
        bare = {k: v for k, v in got.content.items() if k != "table_record"}
        without = packets.Packet(got.fixture_id, got.as_of, bare, got.sources, got.missing, got.quality)
        assert "table_record" not in views.review_view(got.content) and views.review_view(got.content) == views.review_view(bare)
        assert views.review_hash(got, views.review_view(got.content)) == views.review_hash(without, views.review_view(bare))
        assert "table_record" not in views.model_view(got.content) and views.model_view(got.content) == views.model_view(bare)
        assert got.hash != without.hash
        # the story keeps what has five matches or more, and the code writes it in that side's paragraph
        facts = story_service.record_facts(got.content)
        assert [f.section for f in facts] == [s for s in ("home", "away") if s in want and want[s]["played"] >= story_service.RECORD_MIN]
        whole = story_service.story_facts(got.content, [], [])
        names = {s: got.content["fixture"][s]["name"] for s in ("home", "away")}
        told = un.side_told(un.NarrativeInput(fixture_id=fid, packet_id=1, data_at=got.as_of, story_hash=whole.hash, home=names["home"],
                                              away=names["away"], competition="x", facts=whole.facts, news=(), caps=dict(whole.caps)))
        for f in facts:
            text = told[f.section]["es"][0]["text"]
            assert text.startswith("Ante los ") and f", como {f.params['rival']}, {f.params['team']} ha sumado " in text, text
            assert f"en {f.params['played']} partidos: " in text and told[f.section]["es"][0]["refs"] == [f"P:table_record.{f.section}"]
        # stored and read back as the reading reads it, it is the same block
        packet_id = store_packet(db, got, built_at=got.as_of)
        row = db.execute("SELECT content->'table_record' FROM ai.match_packets WHERE id = %s", (packet_id,)).fetchone()
        assert row is not None and row[0] == block
    assert seen >= 4, "most matches of the round have a record to keep"


def test_a_side_whose_results_are_not_the_matches_of_its_row_has_no_record(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg, games, pairs, ko = season(db, 99522)
    (h, a), fid = next(((pair, f) for pair, f in zip(pairs[PLAYED], games[PLAYED + 1], strict=True)
                        if expected(pairs, pair[0], pair[1]) and expected(pairs, pair[1], pair[0])))
    whole = built(db, fid, ko).content["table_record"]
    assert set(whole) == {"version", "home", "away"}
    # one result of the home side is lost (the match was abandoned): its row counts eight matches, its results are seven
    lost = db.execute("SELECT f.id FROM core.fixtures f WHERE f.competition_season_id = %s AND f.status_group = 'finished' "
                      "AND %s IN (f.home_team_id, f.away_team_id) AND %s NOT IN (f.home_team_id, f.away_team_id) LIMIT 1",
                      (lg.cs, lg.team[h], lg.team[a])).fetchone()
    assert lost is not None
    db.execute("UPDATE core.fixtures SET status_short = 'ABD' WHERE id = %s", (lost[0],))
    less = built(db, fid, ko).content.get("table_record") or {}
    assert "home" not in less, "nothing is added up for the side whose results do not square with its row"
    other = db.execute("SELECT home_team_id, away_team_id FROM core.fixtures WHERE id = %s", (lost[0],)).fetchone()
    assert other is not None and lg.team[a] not in other
    assert less.get("away") == whole["away"], "the other side's results are still its row's"
    # a table that does not count three points a win is not read at all
    db.execute("UPDATE core.standings SET points = points + 1 WHERE competition_season_id = %s", (lg.cs,))
    assert "table_record" not in built(db, fid, ko).content


def test_a_table_of_eight_has_no_thirds(db: psycopg.Connection[Any], seed: Seed) -> None:
    lg = League(db, 99523, 8)
    pairs = rr(list(lg.team))
    games = lg.rounds(lg.cs, STAGE, pairs, START, 5)
    ko = START + 5 * WEEK
    home = {n: sum(1 for games_ in pairs[:5] for h, _ in games_ if h == n) for n in lg.team}
    with db.cursor() as cur:
        for rank, n in enumerate(sorted(lg.team, key=lambda n: (-3 * home[n], n)), 1):
            cur.execute('INSERT INTO core.standings (competition_season_id, team_id, snapshot_at, rank, points, played, wins, draws, '
                        'losses, goals_for, goals_against, "group", description, home_played, home_wins, home_draws, home_losses, '
                        "home_goals_for, home_goals_against, away_played, away_wins, away_draws, away_losses) "
                        "VALUES (%s, %s, %s, %s, %s, 5, %s, 0, %s, 0, 0, 'Liga', NULL, %s, %s, 0, 0, 0, 0, %s, 0, 0, %s)",
                        (lg.cs, lg.team[n], ko - timedelta(days=2), rank, 3 * home[n], home[n], 5 - home[n], home[n], home[n],
                         5 - home[n], 5 - home[n]))
    content = built(db, games[6][0], ko).content
    assert content["standings"]["home"]["teams"] == 8 and "table_record" not in content


def test_the_line_ups_of_a_side_are_kept_as_whole_numbers(db: psycopg.Connection[Any], seed: Seed) -> None:
    """The side of ``test_minutes_facts_db``: after 3 days its eleven changes by five players, after 7 days by one."""
    start(db, seed)
    builder = PacketBuilder(db)
    assert builder._rotation(seed.home_team_id, KICKOFF, AT) is None, "no line-up at all"
    state = list(XI)
    day, pfid, fresh = 150.0, 9100, 100
    played(db, seed, pfid=pfid, days_before=day, starters=state)
    for gap, changes in [(3, 5), (3, 5), (3, 5), (7, 1), (7, 1), (7, 1)]:
        pfid += 1
        day -= gap
        state = [*state[: 11 - changes], *range(fresh, fresh + changes)]
        fresh += 20
        played(db, seed, pfid=pfid, days_before=day, starters=state)
    got = builder._rotation(seed.home_team_id, KICKOFF, AT)
    assert got == {"version": minutes_facts.VERSION, "short": 3, "longer": 3, "kept_short": 18, "kept_longer": 30}
    assert builder._rotation(seed.home_team_id, KICKOFF - timedelta(days=130), AT) == {
        "version": minutes_facts.VERSION, "short": 3, "longer": 1, "kept_short": 18, "kept_longer": 10}, "only what was played before the match"
    assert builder._rotation(seed.away_team_id, KICKOFF, AT) is None
    assert "table_record" in reading_service.PACKET_BLOCKS and isinstance(KICKOFF, datetime)
