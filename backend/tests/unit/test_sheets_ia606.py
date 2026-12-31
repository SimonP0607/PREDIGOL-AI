"""IA-606: the 28 competitions of the second batch of the prediction markets - cups under way, youth and reserve competitions, the Mineiro - have
their sheet, their entry in the list of rulebooks and their dates, as the first batch (IA-605); and the three tables they have, their zones."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from fbi.ai import context as ctx
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.competitions import review_calendar as rc
from fbi.competitions import rules as rl
from fbi.competitions import sheet as sh

EXPANSION = yaml.safe_load((Path(__file__).resolve().parents[2] / "config" / "expansion.yaml").read_text(encoding="utf-8"))
CANDIDATES = {int(c["league_id"]): c for c in EXPANSION["candidates"]}
BATCHES = {int(b["batch"]): tuple(int(i) for i in b["leagues"]) for b in EXPANSION["batches"]}
SECOND = BATCHES[11]


def entry(league: int) -> sh.CompetitionEntry:
    e = sh.entry_of(league)
    assert e is not None, league
    return e


def test_every_competition_of_the_batch_has_its_sheet_its_rulebook_entry_and_its_dates() -> None:
    assert len(SECOND) == 28
    coverage = {c.league_id: c for c in rl.Library.read().coverage.competitions}
    dated = {i for r in rc.read().reviews if r.done is None for i in r.leagues}
    for i in SECOND:
        e = entry(i)
        assert (e.name, e.country) == (CANDIDATES[i]["name"], CANDIDATES[i]["country"]) and e.format is not None and e.confederation, i
        assert e.note and e.final_phase and e.source is not None, i
        assert coverage[i].status == ("not_coded" if i in (421, 811, 891, 1049) else "coded") and coverage[i].type == ("league" if e.kind == "league" else "cup"), i  # IA-644, IA-677
        assert i in dated, i
    assert {i for i in SECOND if entry(i).kind == "league"} == {629, 421, 702, 703, 1254}
    assert (entry(629).scope, entry(702).pyramid, entry(1191).kind, entry(659).kind) == ("regional", "men", "continental_clubs", "supercup")


def test_none_of_the_two_batches_takes_the_research_of_the_ones_followed_before() -> None:
    held = {e.league_id for e in sh.loaded().sheets.competitions if e.research is not None}
    assert held == {i for n in (10, 11, 12, 13) for i in BATCHES[n]} and all(entry(i).research == "C" and sh.level_for(i) is None for i in held)
    assert len(sh.loaded().sheets.competitions) == 200 + len(held)


@pytest.mark.parametrize(("league", "teams", "through"), [(702, 31, 16), (703, 17, 8), (1254, 8, 0)])
def test_the_play_off_of_a_youth_league_is_its_own(league: int, teams: int, through: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """The Premier League 2's 17th to 24th are worded with a play-off too: the Professional Development League's."""
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)
    (group, said), = REVIEWED_WORDS[(league, 2026)].items()
    words = dict(said)
    rows = [ctx.TableRow(r, r, 3 * (teams - r) + 2, 10, words.get(r)) for r in range(1, teams + 1)]
    got = ctx.row_zones(rows, league_season=(league, 2026), group=group, uefa=True, confederation="UEFA", with_places=True)
    assert got == dict.fromkeys(range(1, through + 1), ("playoff", "playoff"))
