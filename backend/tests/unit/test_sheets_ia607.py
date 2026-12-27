"""IA-607: the 29 competitions of the third batch of the prediction markets (the ones that come back in 2027) and the 12 of the fourth (national
teams and cups by editions) have their sheet, their entry in the list of rulebooks and their dates, as the first two batches; and the tables that
the provider words, their zones."""

from __future__ import annotations

from datetime import date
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
THIRD, FOURTH = BATCHES[12], BATCHES[13]


def entry(league: int) -> sh.CompetitionEntry:
    e = sh.entry_of(league)
    assert e is not None, league
    return e


def test_every_competition_of_the_two_batches_has_its_sheet_its_rulebook_entry_and_its_dates() -> None:
    assert (len(THIRD), len(FOURTH)) == (29, 12)
    coverage = {c.league_id: c for c in rl.Library.read().coverage.competitions}
    dated = {i for r in rc.read().reviews if r.done is None for i in r.leagues}
    for i in (*THIRD, *FOURTH):
        e = entry(i)
        assert (e.name, e.country) == (CANDIDATES[i]["name"], CANDIDATES[i]["country"]) and e.format is not None and e.confederation, i
        assert e.note and e.final_phase and e.source is not None and "encontré" not in e.note, i
        assert coverage[i].status == "not_coded" and coverage[i].type == ("league" if e.kind == "league" else "cup") and i in dated, i
    assert sum(entry(i).kind == "league" for i in THIRD) == 19 and not any(entry(i).kind == "league" for i in FOURTH)
    assert (entry(1130).pyramid, entry(497).division, entry(974).kind, entry(1164).kind) == ("women", 4, "supercup", "continental_clubs")


def test_the_112_competitions_the_owner_asked_for_have_a_sheet() -> None:
    asked = {i for n in (10, 11, 12, 13) for i in BATCHES[n]}
    assert len(asked) == 112 and all(sh.entry_of(i) is not None for i in asked)


def test_a_competition_is_read_again_before_it_starts() -> None:
    """The Argentine third division starts on 6 Feb 2027, the Georgian league by the end of February and the Women's World Cup on 24 June."""
    due = {i: min(r.before for r in rc.read().reviews if r.done is None and i in r.leagues) for i in (*THIRD, *FOURTH)}
    assert due[131] < date(2027, 2, 6) and due[246] < date(2027, 2, 6) and due[327] < date(2027, 2, 28)
    second = {i: sorted(r.before for r in rc.read().reviews if r.done is None and i in r.leagues) for i in (8, 104, 497)}
    assert second[8][-1] < date(2027, 6, 24) and second[104][-1] < date(2027, 4, 3) and second[497][-1] < date(2027, 8, 14)


@pytest.mark.parametrize(("season", "group", "teams", "told"), [
    ((116, 2026), "Premier League: Regular season", 16, {"title": (1,), "europe": (2, 3), "relegation": (14, 15, 16)}),
    ((131, 2026), "Prim B Metro: Regular season", 22, {"promotion": tuple(range(1, 10)), "relegation": (21, 22)}),
    ((104, 2027), "OBOS-ligaen", 16, {"promotion": (1, 2, 3, 4, 5, 6), "relegation": (14, 15, 16)}),
    ((389, 2027), "Premier League", 16, {"title": (1,), "europe": (2, 3), "relegation": (15, 16)}),
    ((489, 2026), "USL League One: Regular season", 18, {"playoff": tuple(range(1, 9))}),
])
def test_the_zones_told_are_the_ones_of_the_sheet(season: tuple[int, int], group: str, teams: int, told: dict[str, tuple[int, ...]]) -> None:
    words = dict(REVIEWED_WORDS[season][group])
    table = ctx.table_zones([words.get(r) for r in range(1, teams + 1)])
    got: dict[str, list[int]] = {}
    for r in range(1, teams + 1):
        kind = ctx.zone_kind(words[r], r, table=table) if r in words else None
        if kind:
            got.setdefault(kind, []).append(r)
    assert {k: tuple(v) for k, v in got.items()} == told


def test_a_season_without_its_rulebook_tells_no_zone() -> None:
    """The provider already words the Argentine third division of 2027 (three down, one of them through a play-off): its rulebook is not published."""
    assert ctx.zone_review_of((131, 2026)) and not ctx.zone_review_of((131, 2027))
    assert ctx.WITHHELD_ZONES[(327, 2026)] == frozenset({"europe"}), "Georgia: UEFA barred the champion and the appeal is open"
