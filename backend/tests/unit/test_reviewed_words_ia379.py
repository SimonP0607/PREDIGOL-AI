"""IA-379 (plan, front 1, 1.3): A REVIEW HOLDS FOR THE WORDS IT READ.

IA-375 tells a table's zones only for a season someone read against its rules. The provider changes its words afterwards: on 13-dic-2026 at
23:56 UTC, hours after its review, it moved the 4th of the championship group of Ecuador's Liga Pro from the Copa Libertadores to the
Sudamericana. A table whose words are no longer the reviewed ones tells no zone until someone reads it again."""

from __future__ import annotations

import pytest

from fbi.ai import context as ctx
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.competitions import zone_words

ECUADOR = (242, 2026)
CHAMPIONSHIP = "Liga Pro: Championship Group"


@pytest.fixture(autouse=True)
def _the_production_rule(monkeypatch: pytest.MonkeyPatch) -> None:
    """These tests read the rule production reads (the tests' conftest reads every made-up table's words as reviewed)."""
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)


def rows(words: tuple[tuple[int, str], ...], size: int = 0) -> list[ctx.TableRow]:
    """A table with those words and, up to ``size`` ranks, rows that carry none."""
    worded = dict(words)
    ranks = sorted(set(worded) | set(range(1, size + 1)))
    return [ctx.TableRow(100 + r, r, 30 - r, 10, worded.get(r)) for r in ranks]


SILENT = {(58, 2026), (59, 2026), (931, 2026), (60, 2026), (324, 2026), (308, 2026), (288, 2026), (306, 2026), (506, 2026),
          (146, 2026), (494, 2026), (339, 2026), (234, 2026), (380, 2026), (91, 2026), (340, 2027), (1254, 2026),
          (1095, 2026), (365, 2026), (362, 2026), (563, 2026), (564, 2026)}
"""IA-487: the nine seasons whose tables the provider worded with no zone at all when they were read (21-dic-2026). IA-605 to IA-607: twelve more (27-dic)."""


def test_every_reviewed_season_has_the_words_its_review_read_and_no_other_season_has_any() -> None:
    assert set(REVIEWED_WORDS) == set(ctx.REVIEWED_ZONES)
    for season, tables in REVIEWED_WORDS.items():
        assert tables, season
        for group, words in tables.items():
            assert group.strip() and (words or season in SILENT), (season, group)
            assert list(words) == sorted(words), (season, group, "sorted")
            assert all(rank >= 1 and description.strip() for rank, description in words), (season, group)


def test_a_table_worded_as_its_review_read_it_tells_its_zones_whatever_the_order_of_its_rows() -> None:
    for season, tables in REVIEWED_WORDS.items():
        for group, words in tables.items():
            size = max((r for r, _ in words), default=10) + 2
            told = zone_words.told_table(*season, group, size)  # IA-497: a table of a size its rulebook tells is worded by the rulebook
            worded = words if told is None else tuple(sorted(zone_words.words(told, range(1, size + 1)).items()))
            table = rows(worded, size=size)
            assert ctx.words_reviewed(season, group, table), (season, group)
            assert ctx.words_reviewed(season, group, list(reversed(table))), (season, group, "any order")


def test_ecuadors_championship_group_as_the_provider_words_it_since_13_dic_at_23_56_is_not_the_reviewed_one() -> None:
    reviewed = REVIEWED_WORDS[ECUADOR][CHAMPIONSHIP]
    assert dict(reviewed)[4] == "Promotion - Copa Libertadores (Qualification)", "what the review read"
    now = tuple((r, "Promotion - Copa Sudamericana (Qualification)" if r == 4 else d) for r, d in reviewed)
    assert not ctx.words_reviewed(ECUADOR, CHAMPIONSHIP, rows(now, size=6))
    assert ctx.words_reviewed(ECUADOR, CHAMPIONSHIP, rows(reviewed, size=6))
    assert ctx.words_reviewed(ECUADOR, "Liga Pro: Relegation Group", rows(REVIEWED_WORDS[ECUADOR]["Liga Pro: Relegation Group"], size=8)), (
        "the season's other tables keep their words, and their review")


def test_any_change_of_the_words_is_a_change_and_a_rank_without_words_is_none() -> None:
    season, group = (39, 2026), "Premier League"
    words = REVIEWED_WORDS[season][group]
    assert ctx.words_reviewed(season, group, rows(words, size=20)), "the reviewed words, with the ranks that carry none"
    assert ctx.words_reviewed(season, group, rows(words, size=22)), "two more ranks without words change nothing"
    renamed = tuple((r, d + " ") if r == 5 else (r, d) for r, d in words)
    assert not ctx.words_reviewed(season, group, rows(renamed, size=20)), "a description that is not the same"
    assert not ctx.words_reviewed(season, group, rows(words[1:], size=20)), "a rank that lost its words (or its row)"
    assert not ctx.words_reviewed(season, group, rows((*words, (6, words[4][1])), size=20)), "a rank that gained words"
    moved = tuple((r + 1, d) if d.startswith("Relegation") else (r, d) for r, d in words)
    assert not ctx.words_reviewed(season, group, rows(moved, size=21)), "the same words on other ranks"
    assert not ctx.words_reviewed(season, "Premier League: Championship Round", rows(words, size=20)), "a table the review did not see"
    assert not ctx.words_reviewed((39, 2027), group, rows(words, size=20)), "the next season, not reviewed"


def test_words_of_keeps_the_ranks_that_carry_words_sorted() -> None:
    table = [ctx.TableRow(1, 3, 10, 5, "B"), ctx.TableRow(2, 1, 12, 5, "A"), ctx.TableRow(3, 2, 11, 5, None), ctx.TableRow(4, 4, 9, 5, "")]
    assert ctx.words_of(table) == ((1, "A"), (3, "B"))
