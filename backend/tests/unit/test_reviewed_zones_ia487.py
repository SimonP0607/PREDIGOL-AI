"""IA-487 (Plan Maestro, first axis, 4.1): the 24 leagues whose season goes on and nobody had read, read on 21-dic-2026 against the rules of
their 2026-27 season. What the reading tells of each row of each table, with the provider's words of that day (``fbi.ai.reviewed_words``)
and the zones the season does not have taken out (``fbi.ai.context.WITHHELD_ZONES``): only what the rules confirm. Since IA-497 the ones
whose rulebook says what each place gives (``fbi.competitions.zone_words``) are told by it: the places that go down too."""

from __future__ import annotations

import pytest

from fbi.ai import context as ctx
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.competitions import zone_words as zw

BASE = 1000
CONFEDERATION = {262: "CONCACAF", 263: "CONCACAF", 99: "AFC", 100: "AFC", 305: "AFC"}
SIZE = {(318, 2026): 14, (383, 2026): 14, (283, 2026): 16, (218, 2026): 12, (286, 2026): 14, (172, 2026): 14, (235, 2026): 16,
        (262, 2026): 18, (263, 2026): 16, (99, 2026): 20, (305, 2026): 12, (100, 2026): 20, (119, 2026): 12, (120, 2026): 12,
        (207, 2026): 12}
TITLE_ONLY = {1: ("title", "title")}
EIGHT = dict.fromkeys(range(1, 9), ("playoff", "playoff"))
SIX = dict.fromkeys(range(1, 7), ("playoff", "playoff"))
DOWN, STAYS = ("relegation", "relegation"), ("relegation", "relegation_playoff")
TOLD: dict[tuple[int, int], dict[int, tuple[str, str]]] = {
    (318, 2026): TITLE_ONLY | {12: DOWN, 13: DOWN, 14: DOWN},  # the two groups after the split are no places (IA-297, IA-356): the last
    (383, 2026): TITLE_ONLY | {13: DOWN, 14: DOWN},  # places of the league are (IA-497)
    (283, 2026): TITLE_ONLY | {13: STAYS, 14: STAYS, 15: DOWN, 16: DOWN},  # IA-499: the LPF's own page
    (218, 2026): TITLE_ONLY | {12: DOWN},
    (286, 2026): TITLE_ONLY | dict.fromkeys(range(11, 15), DOWN),
    (172, 2026): TITLE_ONLY | {12: STAYS, 13: STAYS, 14: DOWN},
    (235, 2026): TITLE_ONLY | {13: STAYS, 14: STAYS, 15: DOWN, 16: DOWN},
    (262, 2026): EIGHT,  # the top eight to the quarter-finals; nobody goes up from Liga MX
    (263, 2026): EIGHT,  # its «Promotion - Liga de Expansion MX (...)» is its own play-off: no promotion in 2026-27
    (99, 2026): {1: ("promotion", "promotion"), 2: ("promotion", "promotion"), **dict.fromkeys(range(3, 7), ("promotion", "playoff")),
                 18: ("relegation", "relegation"), 19: ("relegation", "relegation"), 20: ("relegation", "relegation")},
    (305, 2026): {1: ("title", "title"), 11: ("relegation", "relegation_playoff"), 12: ("relegation", "relegation")},
    (100, 2026): {1: ("promotion", "promotion"), 2: ("promotion", "promotion"), **dict.fromkeys(range(3, 7), ("promotion", "playoff"))},
    (119, 2026): SIX | TITLE_ONLY | {11: DOWN, 12: DOWN},  # the championship round; the 11th and 12th go down straight, no play-off
    (120, 2026): SIX | {11: DOWN, 12: DOWN},  # the promotion pool, not a promotion place
    (207, 2026): SIX | TITLE_ONLY | {11: STAYS, 12: DOWN},  # the championship group; the 12th goes down straight, only the 11th plays off
}


@pytest.fixture(autouse=True)
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests read the rules production reads (the tests' conftest reads every made-up league as reviewed)."""
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)


def table(season: tuple[int, int], group: str) -> list[ctx.TableRow]:
    """The table as a reader's page gets it: the provider's words, or the rulebook's on the tables it says (IA-497)."""
    n = SIZE[season]
    own = zw.told_table(*season, group, n)
    said = dict(REVIEWED_WORDS[season][group]) if own is None else zw.words(own, range(1, n + 1))
    return [ctx.TableRow(BASE + r, r, 3 * (n - r) + 2, 10, said.get(r)) for r in range(1, n + 1)]


@pytest.mark.parametrize("season", sorted(TOLD))
def test_each_table_tells_only_the_zones_its_rules_confirm(season: tuple[int, int]) -> None:
    confederation = CONFEDERATION.get(season[0], "UEFA")
    for group in REVIEWED_WORDS[season]:
        got = ctx.row_zones(table(season, group), league_season=season, group=group, uefa=confederation == "UEFA",
                            confederation=confederation, with_places=True)
        told = {team - BASE: zone for team, zone in (got or {}).items()}
        assert told == TOLD[season], (season, group)


def test_the_zones_the_rules_do_not_give_are_withheld_and_every_one_is_a_reviewed_season() -> None:
    assert zw.said_by_the_rulebook(305, 2026), "Qatar's AFC places of 2027/28 are not fixed: its rulebook tells the title and what goes down"
    assert ctx.WITHHELD_ZONES[(100, 2026)] == frozenset({"relegation"}), "the J3-JFL exchange is not known yet"
    for season in ((119, 2026), (120, 2026), (207, 2026)):  # IA-497: their rulebooks say what the provider's words do not
        assert season not in ctx.WITHHELD_ZONES and zw.said_by_the_rulebook(*season)
    assert all(ctx.zone_review_of(season) for season in TOLD)


def test_a_table_reviewed_with_no_words_tells_nothing_and_a_word_added_later_is_not_told() -> None:
    season, group = (324, 2026), "Regular Season"  # the I-League: no words, and no rulebook to say them
    assert REVIEWED_WORDS[season][group] == () and not zw.said_by_the_rulebook(*season)
    silent = [ctx.TableRow(BASE + r, r, 3 * (11 - r) + 2, 10, None) for r in range(1, 12)]
    assert ctx.words_reviewed(season, group, silent)
    assert not ctx.row_zones(silent, league_season=season, group=group, confederation="AFC", with_places=True)
    worded = [ctx.TableRow(r.team_id, r.rank, r.points, r.played, "Relegation" if r.rank >= 10 else None) for r in silent]
    assert not ctx.words_reviewed(season, group, worded), "a word the review did not read"
    assert not ctx.row_zones(worded, league_season=season, group=group, confederation="AFC", with_places=True)
