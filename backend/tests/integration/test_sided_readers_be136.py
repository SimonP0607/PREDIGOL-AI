"""Every reader of the lists of a match reads a match the provider gave the other way round exactly as if it had come right (``sides-v2``, BE-136).

Each query that takes the side of a man from a list is asked twice of the same match: once as it should be, and once with each team given the players
of the other and the rows of ``core.side_corrections`` that say so. The answers must be the same. And for each query to be a real test, the same mistake
WITHOUT those rows must change its answer: a query whose answer never depended on the side does not need the views."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import psycopg
import pytest

from fbi.ai import absence_word, exp_e10, source_record, web_players
from fbi.ai.evidence import EvidenceIn, store
from fbi.api.repositories import center, profile, profiles
from fbi.api.routers import favorites
from fbi.api.services import (
    idle_spells,
    match_intelligence,
    match_memory,
    me_today,
    player_appearances,
    player_highlights,
    player_matches,
    round_recap,
    season_players,
    starters,
)
from fbi.chronicle import account_job, club_sheet_job, seal_job
from fbi.chronicle import review as chronicle_review
from fbi.intel import match_review, memory, postmortem
from fbi.knowledge import layers, reader, season_leaders
from fbi.people import current_coach_store, player_history, sides
from fbi.playermarkets import lab
from fbi.stats import data as stats_data
from tests.integration.helpers import scalar
from tests.integration.test_player_history_store import T0, World, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_side_corrections import MATCH, Pair

SRC = Path(player_history.__file__).resolve().parents[1]
S, L, K = sides.STATISTICS, sides.LINEUPS, sides.COACHES
G, C, U, R = sides.GOALS, sides.CARDS, sides.SUBSTITUTIONS, sides.REVIEWS
VIEWS = {"core.fixture_player_stats_sided": {S}, "core.fixture_lineup_players_sided": {L}, "core.fixture_lineups_sided": {L, K}}
SETS = [*(frozenset({block}) for block in sides.BLOCKS), frozenset({S, L}), frozenset({L, U}), frozenset({L, K}), frozenset({S, L, C}), frozenset({L, K, G, C, U}),
        frozenset(sides.BLOCKS)]
"""The lists that come the other way round together: each alone, the combinations seen in production, and all."""
EVERY_EVENT = frozenset({G, C, U, R})


@dataclass
class Read:
    """A query of a reader, with what it is asked."""

    sql: str
    params: Any
    but: frozenset[str] = frozenset()
    """A list of the view it reads nothing of."""

    @property
    def lists(self) -> frozenset[str]:
        """The lists whose side it reads."""
        kinds = {block for kind, block in sides.KINDS.items() if f"'{kind}'" in self.sql} or set(sides.KINDS.values())
        events = kinds if "core.fixture_events_sided" in self.sql else set()
        return frozenset(events.union(*(blocks for view, blocks in VIEWS.items() if re.search(re.escape(view) + r"\b", self.sql)))) - self.but


@pytest.fixture()
def pair(world: World) -> Pair:  # noqa: F811
    """Two clubs that have played others and, the last match of both, each other: a goal of the home side first, a penalty of the away one, a keeper
    named by the sheet alone, and the counters of only one of the two teams."""
    db = world.db
    db.execute("UPDATE core.competitions SET is_tracked = true WHERE id = (SELECT competition_id FROM core.competition_seasons WHERE id = %s)", (world.club_season,))
    pair = Pair(world, size=6)
    pair.others(5, 10)
    fid = pair.play(pair.home, pair.away, MATCH, without=set(sides.KINDS.values()))
    ours, theirs = pair.men[pair.home], pair.men[pair.away]
    for seq, (side, man, kind, detail) in enumerate((("home", ours[1], "Goal", "Normal Goal"), ("away", theirs[2], "Goal", "Penalty"), ("home", ours[3], "Card", "Red Card"),
                                                     ("home", ours[4], "Goal", "Normal Goal"), ("away", theirs[1], "subst", "Substitution 1"),
                                                     ("home", ours[2], "Var", "Goal cancelled"))):
        pair.event(fid, seq * 11, side, man, kind, detail)
    for man in pair.everyone:
        db.execute("INSERT INTO core.players (provider_player_id, name) VALUES (%s, %s)", (man, f"Juan Prueba {man}"))
    db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, ht_goals_home, ht_goals_away) "
               "SELECT id, 2, 1, 1, 0 FROM core.fixtures WHERE competition_season_id = %s", (world.club_season,))
    db.execute("UPDATE core.fixture_lineup_players SET position = CASE WHEN provider_player_id = ANY(%s) THEN 'G' ELSE 'M' END, shirt_number = 9, grid = '1:1' "
               "WHERE fixture_id = %s", ([ours[0], theirs[0]], fid))
    db.execute("UPDATE core.fixture_lineups SET formation = CASE team_side WHEN 'home' THEN '4-3-3' ELSE '5-3-2' END, coach_name = 'Coach ' || team_side WHERE fixture_id = %s",
               (fid,))
    db.execute("UPDATE core.fixture_lineups SET provider_coach_id = CASE team_side WHEN 'home' THEN 11 ELSE 22 END WHERE fixture_id = %s", (fid,))
    db.execute("UPDATE core.fixture_player_stats SET rating = 7.1, goals = CASE WHEN provider_player_id = ANY(%s) THEN 1 END WHERE fixture_id = %s",
               ([ours[1], ours[4], theirs[2]], fid))
    db.execute("INSERT INTO ai.match_packets (fixture_id, packet_version, as_of, built_at, packet_hash, content) VALUES (%s, 'test', now(), now(), %s, '{}')", (fid, "a" * 64))
    db.execute("UPDATE core.fixture_player_stats SET passes_total = 30, shots_on = 1, shots_total = 2 WHERE fixture_id = %s AND team_side = 'home'", (fid,))
    for table in ("fixture_events", "fixture_lineup_players"):
        db.execute(f"UPDATE core.{table} SET player_name = 'Juan Prueba ' || provider_player_id WHERE fixture_id = %s", (fid,))
    said_of(pair, fid, ours[1])
    return pair


def said_of(pair: Pair, fixture: int, man: int) -> None:
    """What was said of the match before it began: the press and the provider's list, that a starter of the home side would miss it; and what each of the home side
    would do."""
    db, kickoff = pair.world.db, T0 + timedelta(days=MATCH)
    store(db, EvidenceIn(fixture_id=fixture, team_id=pair.home, kind="injury", claim=f"Juan Prueba {man} se pierde el partido.", origin="web", source_name="Diario",
                         retrieved_at=kickoff - timedelta(hours=5), source_url="https://diario.ejemplo.invalid/nota", story_key=f"web:{fixture}:home:{man}", assertion="out",
                         attributes={"player_name": f"Juan Prueba {man}", "squad_player_id": man}), at=kickoff - timedelta(hours=5))
    db.execute("INSERT INTO core.player_availability_obs (fixture_id, source, provider_player_id, observed_at, status, provider_fixture_id, provider_team_id, player_name, "
               "absence_type, reason, payload_hash, origin, normalizer_version) SELECT f.id, 'api-football', %s, %s, 'LISTED', f.provider_fixture_id, t.provider_team_id, 'x', "
               "'Missing Fixture', 'Knee Injury', (SELECT payload_hash FROM core.fixture_lineups WHERE fixture_id = f.id LIMIT 1), 'answer', 'test' "
               "FROM core.fixtures f JOIN core.teams t ON t.id = f.home_team_id WHERE f.id = %s", (man, kickoff - timedelta(hours=5), fixture))
    version = scalar(db.execute("SELECT max(id) FROM models.model_versions"))
    for each in pair.men[pair.home]:
        db.execute("INSERT INTO intel.starter_forecasts (fixture_id, team_id, side, provider_player_id, position, stat, known_at, kickoff_at, side_mean, part, minutes, mean, p_over, "
                   "past_matches, side_version, version, model_version_id, input_hash, code_version) VALUES (%s, %s, 'home', %s, 'M', 'goals', %s, %s, 1.4, 0.1, 80, 0.12, "
                   """'{"0.5": 0.11}', 9, 'test', %s, %s, %s, 'test')""", (fixture, pair.home, each, kickoff - timedelta(minutes=40), kickoff, starters.VERSION, version, "b" * 64))


def reads(pair: Pair) -> dict[str, Read]:
    """Every query that reads a view, asked about the match of the two."""
    db = pair.world.db
    now, since = T0 + timedelta(days=MATCH + 1), T0 - timedelta(days=30)
    fid = int(scalar(db.execute("SELECT max(id) FROM core.fixtures WHERE home_team_id = %s AND away_team_id = %s", (pair.home, pair.away))))
    man = pair.men[pair.home][1]
    his_id = int(scalar(db.execute("SELECT id FROM core.players WHERE provider_player_id = %s", (man,))))
    cs = pair.world.club_season
    competition, season = db.execute("SELECT competition_id, season FROM core.competition_seasons WHERE id = %s", (cs,)).fetchone()  # type: ignore[misc]
    one, some = {"f": fid}, {"ids": [fid]}
    side = {"ids": [fid], "sides": ["home"]}
    search = {"src": "áéíóú", "dst": "aeiou", "prefix": "juan%", "pattern": f"%prueba {man}%", "days": 40_000, "limit": 5}
    db.execute("REFRESH MATERIALIZED VIEW core.search_entries")
    return {
        "center.EVENTS": Read(center.EVENTS, one),
        "center.LINEUPS": Read(center.LINEUPS, one),
        "center.LINEUP_PLAYERS": Read(center.LINEUP_PLAYERS, one),
        "center.PLAYER_STATS": Read(center.PLAYER_STATS, one),
        "center.LIVE_BOARD_EVENTS": Read(center.LIVE_BOARD_EVENTS, some),
        "center.PLAYERS_FOUND": Read(center.PLAYERS_FOUND, {"ids": [his_id], "since": since}),
        "center.PLAYER_BY_SHEETS": Read(center.PLAYER_BY_SHEETS, {"id": his_id, "since": since}),
        "center.PLAYERS_ACTIVE": Read(center.PLAYERS_ACTIVE, {"recent": since, "at": now, "limit": 50, "offset": 0}),
        "profile.TEAM_MATCHES": Read(profile.TEAM_MATCHES, {"team": pair.home, "ko": now, "competition": None, "n": 5}),
        "profiles.LAST_MATCH_SQUAD": Read(profiles.LAST_MATCH_SQUAD, {"id": pair.home, "now": now}),
        "profiles.SCORERS": Read(profiles.SCORERS, {"id": pair.home, "since": since, "now": now, "limit": 10}),
        "profiles.PLAYER_LINES": Read(profiles.PLAYER_LINES, {"pid": man, "since": since, "now": now}),
        "favorites.PLAYERS_SQL": Read(favorites.PLAYERS_SQL, ([his_id],)),
        "favorites.PLAYER_SEARCH_SQL": Read(favorites.PLAYER_SEARCH_SQL, search),
        "favorites.PLAYER_INDEX_SQL": Read(favorites.PLAYER_INDEX_SQL, {"raw": f"Juan Prueba {man}", "limit": 5, "days": 40_000}),
        "idle_spells.MATCHES_SQL": Read(idle_spells.MATCHES_SQL, {"team": pair.home, "before": now, "since": since, "limit": 5, "men": [man]}),
        "match_intelligence.LINEUPS_SQL": Read(match_intelligence.LINEUPS_SQL, one),
        "match_memory.SQL": Read(match_memory.SQL, {"at": now, "limit": 5, **dict.fromkeys(("competition", "coach", "player", "market", "model", "lo", "hi")),
                                                    "team": "%Home Club%"}, but=frozenset({L})),
        "current_coach_store.SHEETS_SQL": Read(current_coach_store.SHEETS_SQL.format(home="", away=""), {"now": now, "days": 40}, but=frozenset({L})),
        "me_today.PLAYER_TEAMS_SQL": Read(me_today.PLAYER_TEAMS_SQL, {"since": since, "ids": [his_id]}),
        "player_appearances.PLAYER_SQL": Read(player_appearances.PLAYER_SQL, {"numbers": [man, pair.bench[pair.home]], "man": man, "named": [], "named_sides": [], "now": now,
                                                                                   "since": since}),
        "player_appearances.SIDES_SQL": Read(player_appearances.SIDES_SQL, side),
        "player_appearances.EVENTS_SQL": Read(player_appearances.EVENTS_SQL, some),
        "player_highlights.RATED_SQL": Read(player_highlights.RATED_SQL, {"fixtures": [fid], "limit": 22}),
        "player_matches.SHEETS_SQL": Read(player_matches.SHEETS_SQL, {**side, "numbers": [man]}),
        "player_matches.GOAL_SQL": Read(player_matches.GOAL_SQL, {"numbers": [pair.men[pair.home][0]], "ids": [fid]}),
        "player_matches.FIRSTS_SQL": Read(player_matches.FIRSTS_SQL, some),
        "round_recap.RATED_SQL": Read(round_recap.RATED_SQL, {"fixtures": [fid]}),
        "season_players.SUMS_SQL": Read(season_players.SUMS_SQL, {"cs": cs, "now": now, **{f"first_{c}": now for _, c in season_players.COUNTS}}),
        "season_leaders.EVENTS_SQL": Read(season_leaders.EVENTS_SQL, some),
        "season_leaders.SHEETS_SQL": Read(season_leaders.SHEETS_SQL, some),
        "stats.EVENTS_SQL": Read(stats_data.EVENTS_SQL, {"fixtures": [fid]}),
        "stats.PLAYERS_SQL": Read(stats_data.PLAYERS_SQL, {"cs": cs, "fixtures": [fid]}),
        "player_history.SHEET_ROWS_SQL": Read(player_history.SHEET_ROWS_SQL, {"players": [man]}),
        "player_history.STAT_ROWS_SQL": Read(player_history.STAT_ROWS_SQL, {"players": [man]}),
        "player_history.LINEUP_SQL": Read(player_history.LINEUP_SQL, {"fixtures": [fid]}),
        "player_history.STATS_SQL": Read(player_history.STATS_SQL, {"fixtures": [fid]}),
        # IA-634: the readers of Intelligence that ask what is true of a match that is over
        "review.LINEUP_SQL": Read(chronicle_review.LINEUP_SQL, {"fixture": fid}),
        "review.STATS_SQL": Read(chronicle_review.STATS_SQL, {"fixture": fid}),
        "match_review.LINEUP_SQL": Read(match_review.LINEUP_SQL, {"fixture": fid}),
        "seal_job.OFFICIAL_SQL": Read(seal_job.OFFICIAL_SQL, one),  # IA-668: the official eleven the seal of a match keeps
        "account_job.SQUADS_SQL": Read(account_job.SQUADS_SQL, one),  # IA-672: who was in each squad, for the account of the match
        "account_job.MEN_SQL": Read(account_job.MEN_SQL, one),
        # IA-673: who scored first, who coached and who started each match, for the memory of the clubs
        "club_sheet_job.MATCHES_SQL": Read(club_sheet_job.MATCHES_SQL, {"competition": competition, "seasons": [season], "at": now}, but=frozenset({L})),
        "club_sheet_job.STARTERS_SQL": Read(club_sheet_job.STARTERS_SQL, some),
        "match_review.REGULARS_SQL": Read(match_review.REGULARS_SQL, {"team": pair.home, "kickoff": now}),
        "postmortem.EVENTS_SQL": Read(postmortem.EVENTS_SQL, {"fixtures": [fid]}),
        "memory.LINEUPS_SQL": Read(memory.LINEUPS_SQL, {"fixtures": [fid]}),
        "web_players.SEEN_SQL": Read(web_players.SEEN_SQL, {"teams": [pair.home, pair.away], "lists_since": since, "reports_since": since}),
        "source_record.RECORD_SQL": Read(source_record.RECORD_SQL, {"since": since, "until": now, "whole": 5}),
        "absence_word.RECORD_SQL": Read(absence_word.RECORD_SQL, {"season": cs, "since": since, "until": now, "whole": 5}),
        "absence_word.SQUAD_SQL": Read(absence_word.SQUAD_SQL, {"fixtures": [fid], "at": now + timedelta(days=36_500)}),  # the sheets of this world are of today
        "source_record.LISTS_SQL": Read(source_record.LISTS_SQL, {"fixtures": [fid]}),
        "starters.SAID_SQL": Read(starters.SAID_SQL, {"f": fid, "version": starters.VERSION}),
        "exp_e10.LISTS_SQL": Read(exp_e10.LISTS_SQL, {"fixtures": [fid]}, but=frozenset({K})),  # IA-688: the official lists EXP-E10 looks for the regular starters in
        "lab.SHEET_SQL": Read(lab.SHEET_SQL, one),
        "lab.STATS_SQL": Read(lab.STATS_SQL, one),
        "reader.EVENTS_SQL": Read(reader.EVENTS_SQL, some),
        "reader.PLAYERS_SQL": Read(reader.PLAYERS_SQL, some),
        "reader.LINEUPS_SQL": Read(reader.LINEUPS_SQL, some),
        "reader.FINGERPRINT_SQL": Read(reader.FINGERPRINT_SQL, {**some, "markets": list(layers.MARKETS), "decision_version": reader.DECISION_LAYER}),
    }


INDIRECT = {"center.PLAYER_AGG": ("center.PLAYERS_FOUND", "center.PLAYER_BY_SHEETS")}
"""A piece of the queries named."""
ELSEWHERE = {"player_history.LOOK_CROSSED_SQL": "test_player_history_store.py", "reader.CROSSED_SQL": "test_match_knowledge_reader.py"}
"""The two that look for sheets the other way round: of a match as it should be they say nothing."""
WITHOUT_STATISTICS = {"player_appearances.PLAYER_SQL", "player_appearances.SIDES_SQL"}
"""They read the sheets of a match only where it has no statistics."""


def answers(db: psycopg.Connection[Any], asked: Mapping[str, Read]) -> dict[str, list[str]]:
    return {name: sorted(repr(row) for row in db.execute(r.sql, r.params).fetchall()) for name, r in asked.items()}


def turn(db: psycopg.Connection[Any], fixture: int, lists: Iterable[str]) -> None:
    """The provider's mistake in those lists of the match: each team is given the men of the other. In the sheets the formation goes with them and the
    coach does not: he is a list of his own."""
    other = "CASE team_side WHEN 'home' THEN 'away' WHEN 'away' THEN 'home' END"
    from_the_other = "FROM core.fixture_lineups o WHERE l.fixture_id = %s AND o.fixture_id = l.fixture_id AND o.team_side <> l.team_side"
    for block in lists:
        if block == L:
            db.execute(f"UPDATE core.fixture_lineup_players SET team_side = {other} WHERE fixture_id = %s", (fixture,))
            db.execute(f"UPDATE core.fixture_lineups l SET formation = o.formation {from_the_other}", (fixture,))
        elif block == K:
            db.execute("UPDATE core.fixture_lineups l SET coach_id = o.coach_id, coach_name = o.coach_name, provider_coach_id = o.provider_coach_id "
                       f"{from_the_other}", (fixture,))
        elif block == S:
            db.execute(f"UPDATE core.fixture_player_stats SET team_side = {other} WHERE fixture_id = %s", (fixture,))
        else:
            kind = next(k for k, b in sides.KINDS.items() if b == block)
            db.execute(f"UPDATE core.fixture_events SET team_side = {other} WHERE fixture_id = %s AND event_type = %s", (fixture, kind))


def keep(db: psycopg.Connection[Any], fixture: int, lists: Iterable[str]) -> None:
    for block in lists:
        db.execute("INSERT INTO core.side_corrections (fixture_id, source, block, reason, men, apart, known_from, version) "
                   "SELECT id, 'api-football', %s, 'matches', 22, 22, kickoff_at, 'sides-v2' FROM core.fixtures WHERE id = %s", (block, fixture))


def test_every_query_that_reads_a_view_is_in_this_file(pair: Pair) -> None:
    """A new reader of the views has to be asked here too: the queries are named after their module, as in ``reads``."""
    found = set()
    for path in sorted(SRC.rglob("*.py")):
        name = None
        for line in path.read_text(encoding="utf-8").splitlines():
            started = re.match(r"(\w+)(?:: Final(?:\[.*\])?)? = f?\"\"\"|def (\w+)", line)
            name = (started.group(1) or started.group(2)) if started else name
            if re.search(r"(?:FROM|JOIN) core\.fixture_\w+_sided", line):
                found.add(f"{'stats' if path.parent.name == 'stats' else path.stem}.{name}")
    asked = reads(pair)
    for piece, whole in INDIRECT.items():
        assert piece in found and all(query in asked for query in whole)
    assert found - INDIRECT.keys() - ELSEWHERE.keys() == asked.keys() - {query for whole in INDIRECT.values() for query in whole}


def told_alike(pair: Pair, asked: Mapping[str, Read], lists: frozenset[str], notice: Iterable[str]) -> None:
    """The answers of a match whose ``lists`` came the other way round are the ones of the same match as it should be, and without the rows that say so
    the ones in ``notice`` are not."""
    db, fid = pair.world.db, asked["center.EVENTS"].params["f"]
    right = answers(db, asked)
    turn(db, fid, lists)
    wrong = answers(db, asked)
    assert {name for name in notice if wrong[name] == right[name]} == set(), "each query notices the mistake in each list whose side it reads"
    keep(db, fid, lists)
    assert answers(db, asked) == right


@pytest.mark.parametrize("lists", SETS, ids=lambda s: "+".join(sorted(s)))
def test_a_match_that_came_the_other_way_round_is_read_as_if_it_had_come_right(pair: Pair, lists: frozenset[str]) -> None:
    asked = reads(pair)
    assert all(answers(pair.world.db, asked).values()), "every query says something of the match"
    notice = {name for name, r in asked.items() if r.lists & lists} if len(lists) == 1 else set()
    told_alike(pair, asked, lists, notice - (WITHOUT_STATISTICS if lists == {L} else set()))


@pytest.mark.parametrize("lists", [s for s in SETS if S not in s and L in s], ids=lambda s: "+".join(sorted(s)))
def test_the_same_of_a_match_with_no_statistics(pair: Pair, lists: frozenset[str]) -> None:
    asked = reads(pair)
    pair.world.db.execute("DELETE FROM core.fixture_player_stats WHERE fixture_id = %s", (asked["center.EVENTS"].params["f"],))
    told_alike(pair, asked, lists, WITHOUT_STATISTICS)
