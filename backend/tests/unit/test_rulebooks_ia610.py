"""IA-610 (27-dic-2026): the rulebooks of the first batch of leagues of the prediction markets - which are active, what the others wait for, and
the table five of them give, place by place.

``tests/fixtures/competitions/ia610_five_leagues.json`` is what production held that day: the matches played and the provider's tables of a
season of Spain's third division (its first group, 2025/26), Italy's (the third, 2026/27), Belgium's women (2025/26), Scotland's fourth (2026/27)
and Wales's first (2025/26, when it split in two)."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc

ROOT = Path(__file__).resolve().parents[2]
SEASONS: dict[str, Any] = json.loads((ROOT / "tests" / "fixtures" / "competitions" / "ia610_five_leagues.json").read_text(encoding="utf-8"))["seasons"]
BATCH = {int(b["batch"]): b for b in yaml.safe_load((ROOT / "config" / "expansion.yaml").read_text(encoding="utf-8"))["batches"]}[10]
CODED = {91, 110, 138, 142, 146, 184, 190, 208, 274, 275, 297, 310, 346, 368, 373, 382, 387, 418, 419, 435, 436, 492, 699, 942, 943}
SHADOW = {162, 200, 234, 339, 340, 370, 589}
UNREAD = {186, 202, 278, 322, 380, 398, 408, 417, 494, 588, 673}


def test_every_league_of_the_batch_is_active_in_shadow_or_says_why_it_is_not() -> None:
    lib = rl.library()
    assert set(BATCH["leagues"]) == CODED | SHADOW | UNREAD and len(CODED) + len(SHADOW) + len(UNREAD) == 43
    for league in CODED:
        assert isinstance(lib.rules_for(league, 2026), rl.Coded), league
    for league in SHADOW:
        answer = lib.rules_for(league, 2027 if league == 340 else 2026)
        assert isinstance(answer, rl.NotCoded) and answer.reason == "pending_review", league
    for league in UNREAD:
        entry = lib.coverage.entry(league)
        assert entry is not None and entry.reason in ("no_official_source_read", "source_unreachable") and "27-dec-2026" in str(entry.detail), league


def test_each_one_was_read_in_the_document_of_its_season() -> None:
    for f in rl.library().files:
        if f.rules.league_id in CODED | SHADOW:
            assert f.rules.sources and "(IA-610" not in f.rules.sources[0].title and not f.rules.sources[0].url.startswith("https://en.wikipedia.org"), f.path
            assert f.rules.seasons == ((2027,) if f.rules.league_id == 340 else (2026,)), f.path


@pytest.mark.parametrize("key", sorted(SEASONS))
def test_the_table_it_gives_is_the_published_one_place_by_place(key: str) -> None:
    league, season = map(int, key.split("/"))
    held = SEASONS[key]
    found = rl.rules_for(league, 2026)
    assert isinstance(found, rl.Coded)
    rules = replace(found, season=season).rules if season == 2026 else found.rules.model_copy(update={"seasons": (season,)})
    matches = [st.Match(season, i, r, "FT", h, a, gh, ga) for i, (r, h, a, gh, ga) in enumerate(held["matches"])]
    provider = {label: [dict(zip(("team", "rank", "played", "points", "goals_for", "goals_against", "snapshot_at"), (*row, "2026-12-27"), strict=True)) for row in rows]
                for label, rows in held["tables"].items()}
    checks = tc.check(rules, season, matches, provider, decisions=st.load_decisions(league))
    assert checks and all(c.agrees and not c.differences and c.behind == 0 for c in checks), [c.as_json() for c in checks if not c.agrees or c.differences]


def test_two_clubs_left_level_by_three_are_compared_again_on_their_own() -> None:
    """Primera Federación, 2025/26: Barakaldo, Real Madrid Castilla and Pontevedra ended level, and the last two level again among the three. The
    federation put Castilla 5th - the last place of the play-offs - by the two matches between them."""
    held = SEASONS["435/2025"]
    (rows,) = held["tables"].values()
    names = {int(k): v for k, v in held["teams"].items()}
    by_place = {rank: names[team] for team, rank, *_ in rows}
    level = [r for r in rows if r[3] == next(x[3] for x in rows if x[1] == 5)]
    assert len(level) >= 2 and by_place[5].startswith("Real Madrid")
    found = rl.rules_for(435, 2026)
    assert isinstance(found, rl.Coded) and found.rules.tournaments[0].phases[0].ranking is not None
    assert found.rules.tournaments[0].phases[0].ranking.h2h.mode == "restart"


def test_the_points_a_committee_took_are_taken() -> None:
    taken = {league: {a.team: a.points for d in st.load_decisions(league).values() for a in d.adjustments} for league in (184, 943, 274, 275)}
    assert taken[184] and set(taken[184].values()) == {-5} and set(taken[943].values()) == {-6}
    assert sorted(taken[274].values()) == [-2, -2] and len(taken[275]) >= 9
