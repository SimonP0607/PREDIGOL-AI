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
WRITTEN = {199, 298, 375, 384, 385, 420, 421, 544, 629, 659, 680, 697, 702, 703, 708, 716, 720, 732, 871, 1039, 1123, 1129, 1171, 1191, 1254}
"""Written from the document before their matches came in."""
WAITING = {421}
"""IA-644 (30-dic-2026): the others are active, their rounds the ones of the provider's calendar and, of the three with a table, the table too (31, 17 and 8 clubs).
The Campeonato Mineiro since IA-677, when the provider had its 2027. Aruba's play-offs are in no document of the season."""
UNREAD = {811, 891, 1049}
BY_THE_YEAR = {544, 629, 720, 1123}
"""The provider files these under 2027."""
OF_THE_ORGANISER = {697, 702, 703, 871, 1039, 1123}
"""Read in the pages of who runs them: their regulation was not found published, or its order of level clubs was not read."""


def files() -> dict[int, rl.RulesFile]:
    return {f.rules.league_id: f for f in rl.library().files if f.rules.league_id in WRITTEN}


def test_every_competition_of_the_batch_is_active_or_says_what_it_waits_for() -> None:
    lib = rl.library()
    assert set(BATCH["leagues"]) == WRITTEN | UNREAD and len(WRITTEN) + len(UNREAD) == 28
    for league in WRITTEN:
        answer = lib.rules_for(league, 2027 if league in BY_THE_YEAR else 2026)
        assert isinstance(answer, rl.NotCoded) == (league in WAITING) and (league not in WAITING or answer.reason == "pending_review"), league  # type: ignore[union-attr]
    for league in UNREAD:
        entry = lib.coverage.entry(league)
        assert entry is not None and entry.reason in ("no_official_source_read", "source_unreachable") and "28-dec-2026" in str(entry.detail), league


@pytest.mark.parametrize(("league", "phase", "labels"), [
    (199, "league_phase", ("Greek Cup - 1", "Greek Cup - 5")), (199, "qualifying_2", ("Qualifying Round",)), (384, "first_national_round", ("Round of 128",)),
    (384, "liga_leumit_round", ("Round of 64",)), (385, "group_stage", ("Regular season - 5",)), (385, "european_ties", ("Qualification - Play Offs",)),
    (680, "second_round", ("Round of 128",)), (702, "league", ("Regular Season", "Regular Season - 21")), (703, "league", ("Regular Season",)),
    (716, "first_round", ("Round of 16",)), (732, "preliminary", ("Round of 64",)), (871, "group_stage", ("Group Stage", "Group Stage - 6")),
    (544, "first_round", ("Round of 16",)), (629, "fase_classificatoria", ("Regular Season - 1", "Regular Season - 6")), (1123, "finals", ("Qatar - Final",)),
    (1039, "group_stage", ("Group Stage",)), (1191, "qualifying_first", ("1st Qualifying Round - Semi-Finals",)),
    (1191, "qualifying_second", ("1st Qualifying Round - Finals",)), (1254, "league", ("Regular season",))])
def test_a_round_is_called_as_the_provider_calls_it(league: int, phase: str, labels: tuple[str, ...]) -> None:
    """Seen on 30 and 31 Dec 2026, with their matches in. Those of the UEFA Europa Cup are told by their matches: 24, the twelve ties of its first qualifying round, and 32."""
    rules = files()[league].rules
    for label in labels:
        assert [p.key for _t, p in rules.phases() if p.covers(label)] == [phase], (league, label)


def test_each_one_was_read_in_a_document_of_its_season_and_says_what_it_does_not_tell() -> None:
    found = files()
    assert set(found) == WRITTEN
    for league, f in found.items():
        hosts = {urlsplit(s.url).hostname or "" for s in f.rules.sources}
        assert hosts and all(h.split(".")[-2:] != ["wikipedia", "org"] for h in hosts), league
        assert f.rules.seasons == ((2027,) if league in BY_THE_YEAR else (2026,)), league
        assert f.rules.gaps, f"{league}: every one of these leaves something unsaid"


@pytest.mark.parametrize("league", sorted(WRITTEN))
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
