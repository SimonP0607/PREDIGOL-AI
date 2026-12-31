"""The Postpartido of a pick born from the reading of its match (IA-662), on a real database: until the match is read again after it ended it says the analysis is not
there yet; from then on it tells the facts of the match behind how the pick ended - found by the post-mortem's own rule, which never judges these picks - or that
nothing out of the ordinary happened; and of a match with neither events nor statistics it says nothing. The transaction is rolled back."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pytest

from fbi.intel import postmortem
from fbi.picks.ideas import job
from tests.integration.conftest import Seed
from tests.integration.test_match_forecast import AT, KO, world  # noqa: F401  (the fixture and the data)
from tests.integration.test_one_method_ia648 import told
from tests.integration.test_pick_ideas_db_ia635 import Match, match  # noqa: F401  (the match with a reading)

pytestmark = pytest.mark.integration

AFTER = KO + timedelta(hours=3)
READ_AGAIN = KO + timedelta(minutes=150)


def ended(m: Match, home: int, away: int) -> None:
    m.db.execute("UPDATE core.fixtures SET status_short = 'FT', status_group = 'finished' WHERE id = %s", (m.fid,))
    m.db.execute("INSERT INTO core.fixture_results (fixture_id, goals_home, goals_away, settled_at) VALUES (%s, %s, %s, %s)", (m.fid, home, away, KO + timedelta(hours=2)))
    job.run_pass(m.db, at=AFTER, code_version="test", fixture_ids=[], commit=False)


def read_again(m: Match, seed: Seed, at: datetime = READ_AGAIN) -> None:
    m.db.execute("INSERT INTO core.detail_asks (fixture_id, stage, asked_at, payload_hash) VALUES (%s, 'settled', %s, %s)", (m.fid, at, seed.payload_hash))


def events(m: Match, seed: Seed, rows: list[tuple[int, str, str, str]]) -> None:
    for seq, (minute, side, kind, detail) in enumerate(rows):
        m.db.execute("INSERT INTO core.fixture_events (fixture_id, source, seq, minute, team_side, event_type, detail, payload_hash, fetched_at) "
                     "VALUES (%s, 'api-football', %s, %s, %s, %s, %s, %s, %s)", (m.fid, seq, minute, side, kind, detail, seed.payload_hash, READ_AGAIN))


def statistics(m: Match, seed: Seed, home_xg: float, away_xg: float) -> None:
    for side, xg in (("home", home_xg), ("away", away_xg)):
        m.db.execute("INSERT INTO core.fixture_team_stats (fixture_id, team_side, source, fetched_at, shots, shots_on_target, corners, yellow_cards, red_cards, expected_goals, "
                     "payload_hash) VALUES (%s, %s, 'api-football', %s, 12, 5, 6, 2, 0, %s, %s)", (m.fid, side, READ_AGAIN, xg, seed.payload_hash))


def by_market(found: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {p["market_key"]: p for p in found}


def test_a_finished_pick_tells_the_facts_of_its_match_once_the_match_was_read_again(match: Match, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    ended(match, 2, 0)
    first = by_market(told(match, monkeypatch, AFTER))
    assert [(k, p["result"], p["analysed"], p["analysed_at"], p["causes"]) for k, p in first.items()] == [
        ("1X2", "win", False, None, []), ("OU", "loss", False, None, [])], "nobody has read the match again: the analysis is not there yet"
    assert [p["reason"] for p in first.values()] == [None, None], "IA-665: and that is not «a match without data»"
    events(match, seed, [(9, "home", "Goal", "Normal Goal"), (31, "away", "Card", "Red Card"), (70, "home", "Goal", "Penalty")])
    statistics(match, seed, 2.1, 0.4)
    assert not by_market(told(match, monkeypatch, AFTER))["1X2"]["analysed"], "its events alone are not the reading of after the match"
    read_again(match, seed)
    found = by_market(told(match, monkeypatch, AFTER))
    home, over = found["1X2"], found["OU"]
    assert (home["analysed"], over["analysed"]) == (True, True) and datetime.fromisoformat(home["analysed_at"]) == READ_AGAIN
    assert [(c["code"], c["effect"], c["minute"], c["side"]) for c in home["causes"][:3]] == [
        ("red_card", "for", 31, "away"), ("penalty_scored", "for", 70, "home"), ("early_goal", "for", 9, "home")], "the most telling first"
    assert (home["causes"][3]["code"], home["causes"][3]["xg_home"], home["causes"][3]["xg_away"], home["causes"][3]["score"]) == ("xg_supported", 2.1, 0.4, "2-0")
    assert [(c["code"], c["effect"]) for c in over["causes"]] == [("red_card", "neutral"), ("penalty_scored", "neutral"), ("early_goal", "neutral"), ("xg_against", "against")], (
        "a card or a goal is of neither side of a total; and 2.5 expected goals did not back more than 2.5")
    assert all("text" not in c and "verdict" not in c for p in found.values() for c in p["causes"]), "figures only: the words are the page's, and nothing is judged"
    assert home["p_close"] is None and home["status"] == "shadow"


def test_a_match_where_nothing_out_of_the_ordinary_happened_says_so_and_one_without_data_says_nothing(match: Match, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    match.run(AT)
    ended(match, 2, 0)
    read_again(match, seed)
    bare = by_market(told(match, monkeypatch, AFTER))
    assert [(p["analysed"], p["causes"]) for p in bare.values()] == [(False, []), (False, [])], "neither events nor statistics: nothing can be said of what happened"
    assert [p["reason"] for p in bare.values()] == ["sin_datos_del_partido"] * 2, "IA-665: and the answer says that, apart from «not read again yet»"
    events(match, seed, [(40, "home", "Goal", "Normal Goal"), (80, "home", "Goal", "Normal Goal")])
    plain = by_market(told(match, monkeypatch, AFTER))
    assert [(p["analysed"], p["causes"]) for p in plain.values()] == [(True, []), (True, [])], "read, and nothing a model could not see: the page says so"
    assert [p["reason"] for p in plain.values()] == [None, None], "its events came: there is something to say, and it is «nothing out of the ordinary»"


def test_a_match_nobody_read_again_or_whose_pick_is_not_settled_gives_no_reason(match: Match, seed: Seed, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    """IA-665: «without data» is said only of a match that WAS read again after it ended, and only under a pick that has its result."""
    match.run(AT)
    read_again(match, seed, KO - timedelta(hours=1))  # a reading of before the match is the one of the page: it is there, and the pick has no result
    waiting = by_market(told(match, monkeypatch, KO + timedelta(minutes=5)))
    assert waiting and [(p["result"], p["analysed"], p["reason"]) for p in waiting.values()] == [(None, False, None)] * len(waiting)


def test_the_facts_are_the_post_mortems_own_and_a_match_without_a_score_has_none(match: Match, seed: Seed) -> None:  # noqa: F811
    asked: list[dict[str, Any]] = [{"market_key": "1X2", "selection": "Home", "line": 0}, {"market_key": "OU", "selection": "Over", "line": "2.5"}]
    assert postmortem.match_causes(match.db, match.fid, asked) is None, "it has not been played"
    match.run(AT)
    ended(match, 0, 1)
    events(match, seed, [(5, "away", "Goal", "Normal Goal")])
    found = postmortem.match_causes(match.db, match.fid, asked)
    assert found is not None and [[c["code"] for c in of] for of in found] == [["early_goal"], ["early_goal"]]
    assert found[0][0]["effect"] == "against" and found[1][0]["effect"] == "neutral"
    assert found[0] == postmortem.causes_of({"market_key": "1X2", "selection": "Home", "line": 0.0}, [
        {"minute": 5, "team_side": "away", "event_type": "Goal", "detail": "Normal Goal", "comments": None}], {}, {"gh": 0, "ga": 1}, None)
