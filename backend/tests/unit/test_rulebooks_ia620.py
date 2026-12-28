"""IA-620 (28-dic-2026): the rulebooks of the second batch of the prediction markets - which are written, what each waits for, and that their sheets say
what they say."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml

from fbi.competitions import rules as rl
from fbi.competitions import sheet

ROOT = Path(__file__).resolve().parents[2]
BATCH = {int(b["batch"]): b for b in yaml.safe_load((ROOT / "config" / "expansion.yaml").read_text(encoding="utf-8"))["batches"]}[11]
SHADOW = {199, 298, 375, 384, 385, 420, 544, 629, 659, 680, 697, 702, 703, 708, 716, 720, 732, 871, 1039, 1123, 1129, 1171, 1191, 1254}
"""Written from the document before their matches came in: nothing changes for a reader until their rounds and their tables are compared."""
UNREAD = {421, 811, 891, 1049}
BY_THE_YEAR = {544, 629, 720, 1123}
"""The provider files these under 2027."""
OF_THE_ORGANISER = {697, 702, 703, 871, 1039, 1123}
"""Read in the pages of who runs them: their regulation was not found published, or its order of level clubs was not read."""


def files() -> dict[int, rl.RulesFile]:
    return {f.rules.league_id: f for f in rl.library().files if f.rules.league_id in SHADOW}


def test_every_competition_of_the_batch_is_in_shadow_or_says_why_it_is_not_written() -> None:
    lib = rl.library()
    assert set(BATCH["leagues"]) == SHADOW | UNREAD and len(SHADOW) + len(UNREAD) == 28
    for league in SHADOW:
        answer = lib.rules_for(league, 2027 if league in BY_THE_YEAR else 2026)
        assert isinstance(answer, rl.NotCoded) and answer.reason == "pending_review", league
    for league in UNREAD:
        entry = lib.coverage.entry(league)
        assert entry is not None and entry.reason in ("no_official_source_read", "source_unreachable") and "28-dec-2026" in str(entry.detail), league


def test_each_one_was_read_in_a_document_of_its_season_and_says_what_it_does_not_tell() -> None:
    found = files()
    assert set(found) == SHADOW
    for league, f in found.items():
        hosts = {urlsplit(s.url).hostname or "" for s in f.rules.sources}
        assert hosts and all(h.split(".")[-2:] != ["wikipedia", "org"] for h in hosts), league
        assert f.rules.seasons == ((2027,) if league in BY_THE_YEAR else (2026,)), league
        assert f.rules.gaps, f"{league}: every one of these leaves something unsaid"


@pytest.mark.parametrize("league", sorted(SHADOW))
def test_the_sheet_and_the_rulebook_agree_on_how_many_matches_a_tie_has(league: int) -> None:
    """«mixed» in a sheet counts the matches of the groups too."""
    entry = sheet.loaded().by_id[league]
    legs = {p.knockout.legs for _t, p in files()[league].rules.phases() if p.knockout is not None}
    if len(legs) > 1:
        assert entry.legs == "mixed", (league, entry.legs, legs)
    elif legs:
        assert entry.legs in ("mixed", {1: "single", 2: "two_legged"}[next(iter(legs))]), (league, entry.legs, legs)


def test_what_the_regulations_settled_is_no_longer_unconfirmed_in_the_sheets() -> None:
    sheets = sheet.loaded().by_id
    for league in (384, 385, 659, 708):
        assert not sheets[league].unconfirmed, league
    for league in (199, 384, 385, 420, 629, 659, 708, 732, 1129):
        page = next(e for e in sheets[league].evidence if e.field == "final_phase")
        assert page.official, league
