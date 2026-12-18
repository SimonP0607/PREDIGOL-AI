"""IA-391 (UX/UI, 15-dic-2026, point 4): the zone of each row of a table, as the reading tells it of that side (``fbi.ai.context.row_zones``).

The web marked each row with the provider's words (UX-325), while the reading and the chronicle tell the zone the rules of the season give.
Each row is read by ``stakes`` itself, with every correction the packet makes before it: only a season whose zones were read against its
rules and a table worded as at that review (IA-375, IA-379), a side's own group (IA-348), the zones a season does not have taken out and a
zone kept on its own places (IA-358, IA-362), no promotion place for a reserve side (IA-312, IA-316), nothing of a side with no match and
no point yet (IA-352). The place of stakes-v6 only when asked for (FBI_CONTEXT_PLACES on)."""

from __future__ import annotations

from typing import get_args

import pytest

from fbi.ai import context as ctx
from fbi.ai.context import TableRow, row_zones
from fbi.ai.reviewed_words import REVIEWED_WORDS
from fbi.api.contracts.center import RowPlace, RowZone

P = "Promotion - "
CL_LP, EL_LP, ECL_Q = P + "Champions League (League phase)", P + "Europa League (League phase)", P + "Conference League (Qualification)"
PREMIER = [(1, 4, CL_LP), (5, 5, EL_LP), (6, 6, ECL_Q), (18, 20, "Relegation - Championship")]
"""The Premier League's words of 8-nov-2026 (``tests/unit/test_zones_real_tables.py``)."""
BASE = 1000


def table(n: int, words: list[tuple[int, int, str]], *, played: int = 10, points: dict[int, int] | None = None) -> list[TableRow]:
    """A table of ``n`` sides, team ``BASE + rank``, points down the ranks, worded rank by rank as ``words`` says (from, to, words)."""
    said = {r: w for a, b, w in words for r in range(a, b + 1)}
    return [TableRow(BASE + r, r, (points or {}).get(r, 3 * (n - r) + 2), played, said.get(r)) for r in range(1, n + 1)]


def by_rank(got: dict[int, tuple[str, str | None]] | None) -> dict[int, tuple[str, str | None]]:
    assert got is not None, "the table's zones were read"
    return {team - BASE: zone for team, zone in got.items()}


@pytest.mark.parametrize("places", [False, True])
def test_each_row_reads_the_zone_and_the_place_the_stakes_give_its_side(places: bool) -> None:
    rows = table(20, PREMIER)
    got = row_zones(rows, league_season=(39, 2026), group="Premier League", uefa=True, confederation="UEFA", with_places=places)
    assert got is not None
    for row in rows:  # the reading's own rule, side by side: ``stakes`` of that side, a zone of ZONE_KINDS, its place with the places on
        st = ctx.stakes(rows, row.team_id, None, with_places=places, uefa=True, confederation="UEFA")
        assert st is not None
        want = None
        if st.zone in ctx.ZONE_KINDS:
            want = (st.zone, st.places.place if places and st.places is not None else None)
        assert got.get(row.team_id) == want, row
    zones = {rank: zone for rank, (zone, _place) in by_rank(got).items()}
    assert zones == {1: "title", 2: "europe", 3: "europe", 4: "europe", 5: "europe", 6: "europe", 18: "relegation", 19: "relegation",
                     20: "relegation"}, "a row in no zone is not in the answer: the 7th to the 17th"
    expected = {1: "title", 2: "ucl", 5: "uel", 6: "uecl", 18: "relegation"} if places else dict.fromkeys((1, 2, 5, 6, 18))
    assert {rank: by_rank(got)[rank][1] for rank in (1, 2, 5, 6, 18)} == expected


def test_a_season_nobody_reviewed_or_a_table_worded_otherwise_gives_no_zone(monkeypatch: pytest.MonkeyPatch) -> None:
    """IA-375 and IA-379: the tests read every season as reviewed (``tests/conftest.py``); the rule itself is put back here."""
    monkeypatch.setattr(ctx, "zones_reviewed", ctx.zone_review_of)
    monkeypatch.setattr(ctx, "words_reviewed", ctx.words_as_reviewed_of)
    group, words = next(iter(REVIEWED_WORDS[(39, 2026)].items()))
    said = dict(words)
    reviewed = [TableRow(BASE + r, r, 3 * (20 - r) + 2, 10, said.get(r)) for r in range(1, 21)]
    assert row_zones(reviewed, league_season=(39, 2026), group=group), "the Premier League worded as its review read it"
    assert row_zones(reviewed, league_season=(99999, 2026), group=group) is None, "a season nobody read against its rules"
    reworded = [TableRow(r.team_id, r.rank, r.points, r.played, "Relegation" if r.rank == 17 else r.description) for r in reviewed]
    assert row_zones(reworded, league_season=(39, 2026), group=group) is None, "the provider words the table otherwise than at the review"
    assert row_zones(reviewed, league_season=(39, 2026), group=group + " (another table)") is None, "a table the review did not see"
    assert row_zones([], league_season=(39, 2026), group=group) is None, "no rows: nothing read"


def test_a_zone_the_season_does_not_have_is_withheld_and_a_zone_keeps_its_own_places() -> None:
    """IA-358: the Indian Super League 2026-27 has no relegation (its 13th worded «Relegation»). IA-362: the 2. Liga of Austria sends two
    down, not the three the provider words."""
    isl = table(13, [(1, 6, P + "Indian Super League (Play Offs: Quarter-finals)"), (13, 13, "Relegation")])
    assert by_rank(row_zones(isl, league_season=(323, 2026), group="Indian Super League")) == dict.fromkeys(range(1, 7), ("playoff", None))
    austria = table(16, [(1, 1, P + "Bundesliga"), (14, 16, "Relegation")])
    assert by_rank(row_zones(austria, league_season=(219, 2026), group="2. Liga")) == {
        1: ("promotion", None), 15: ("relegation", None), 16: ("relegation", None)}


def test_a_reserve_side_takes_no_promotion_place() -> None:
    """IA-312 and IA-316: Liga Portugal 2 of 6-dic-2026 - Sporting CP B 1st and Benfica B 4th cannot go up: the 2nd and the 3rd go up
    straight and the 5th plays the play-off; neither reserve side is in a promotion zone."""
    words = {1: P + "Liga Portugal", 2: P + "Liga Portugal", 3: P + "Liga Portugal (Promotion)", 16: "Liga Portugal 2 (Relegation)",
             17: "Relegation - Liga 3", 18: "Relegation - Liga 3"}
    rows = [TableRow(r, r, 40 - 2 * r, 11, words.get(r)) for r in range(1, 19)]
    got = row_zones(rows, league_season=(95, 2026), group="Liga Portugal 2", uefa=True, confederation="UEFA",
                    reserves=frozenset({1, 4}), with_places=True)
    assert got == {2: ("promotion", "promotion"), 3: ("promotion", "promotion"), 5: ("promotion", "playoff"),
                   16: ("relegation", "relegation_playoff"), 17: ("relegation", "relegation"), 18: ("relegation", "relegation")}
    plain = row_zones(rows, league_season=(95, 2026), group="Liga Portugal 2", uefa=True, confederation="UEFA", with_places=True)
    assert plain is not None and plain[1] == ("promotion", "promotion") and plain[3] == ("promotion", "playoff"), "the same table without reserve sides"


def test_a_side_with_no_match_and_no_point_yet_has_no_zone() -> None:
    """IA-352: before the first match a table's order comes from no result - the reading tells nothing of such a side."""
    start = table(6, [(1, 2, CL_LP), (6, 6, "Relegation")], played=0, points=dict.fromkeys(range(1, 7), 0))
    assert row_zones(start, league_season=(39, 2026), group="Premier League") == {}
    one = [TableRow(r.team_id, r.rank, 3 if r.rank == 1 else 0, 1 if r.rank == 1 else 0, r.description) for r in start]
    assert by_rank(row_zones(one, league_season=(39, 2026), group="Premier League")) == {1: ("title", None)}, \
        "the side that has played is read; the others not yet"


def test_groups_filed_under_one_name_are_read_apart_or_not_at_all() -> None:
    """IA-348: Colombia's quadrangulars of 10-dic-2026, two groups of four under one name, every rank twice. With who plays whom, each
    group's first is in the final's places; without it, nothing is said."""
    final = P + "Primera A (Clausura - Play Offs: Final)"
    rows = [TableRow(1, 1, 11, 6, final), TableRow(2, 1, 11, 6, final), TableRow(3, 2, 9, 6, None), TableRow(4, 2, 9, 6, None),
            TableRow(5, 3, 7, 6, None), TableRow(6, 3, 6, 6, None), TableRow(7, 4, 5, 6, None), TableRow(8, 4, 4, 6, None)]
    a, b = (1, 4, 5, 7), (2, 3, 6, 8)
    pairs = [(h, w) for g in (a, b) for h in g for w in g if h != w]
    assert row_zones(rows, league_season=(239, 2026), group="Clausura", pairs=pairs) == {1: ("playoff", None), 2: ("playoff", None)}
    assert row_zones(rows, league_season=(239, 2026), group="Clausura") == {}, "who plays whom is not known: no group to read"


def test_a_split_table_keeps_only_its_leaders_title() -> None:
    """IA-299: the halves of a split table say which group a side plays after the split, not a place it reaches."""
    scotland = table(12, [(1, 6, P + "Premiership (Championship Group)"), (7, 12, "Premiership (Relegation Group)")])
    got = row_zones(scotland, league_season=(179, 2026), group="Premiership", uefa=True, confederation="UEFA", with_places=True)
    assert by_rank(got) == {1: ("title", "title")}


def test_the_contracts_name_the_same_zones_and_places_as_the_code() -> None:
    assert set(get_args(RowZone)) == ctx.ZONE_KINDS
    assert get_args(RowPlace) == ctx.PLACE_CODES
