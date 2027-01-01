"""The calendar a league has drawn and the provider does not list yet (IA-698): the file is whole, a match the provider lists takes the place of the
drawn one, and a table is played out with them only when they make its calendar exactly whole. Nothing is proved with them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.competitions import drawn_calendar as dc
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_strengths as ss
from fbi.competitions.rules import CompetitionRules

AT = datetime(2027, 1, 20, 12, tzinfo=UTC)


def colombia() -> dc.Calendar:
    [one] = dc.loaded().of(239, 2027)
    return one


def small(**change: Any) -> dc.Calendar:
    """Four clubs, all against all once, and a round more of rivals."""
    return dc.Calendar.model_validate({
        "league_id": 1, "season": 2027, "competition": "Liga de prueba", "rounds": "Apertura - {n}", "source": "https://example.com", "published": "2026-12-22",
        "checked_on": "2026-12-31", "checked": "a list of four clubs made for this test", "clubs": {1: "A", 2: "B", 3: "C", 4: "D"},
        "matches": {1: "1-2 3-4", 2: "3-1 4-2", 3: "2-1 4-3", 4: "1-4 2-3"}} | change)


def test_the_liga_betplay_of_2027_is_whole() -> None:
    c = colombia()
    assert (len(c.matches), len(c.clubs), {len(c.round(n)) for n in c.matches}) == (20, 20, {10}) and c.label(14) == "Apertura - 14"
    pairs = [p for n in c.matches for p in c.round(n)]
    assert len(set(pairs)) == 200 and all(sum(1 for h, _ in pairs if h == t) == 10 for t in c.clubs), "ten at home and ten away"
    twice = {frozenset(p) for p in pairs if p[::-1] in pairs}
    assert twice == {frozenset(p) for p in c.round(10)}, "only the derbies are played twice, once at each ground"
    names = {frozenset(c.clubs[t] for t in p) for p in twice}
    assert {frozenset({"Millonarios", "Independiente Santa Fe"}), frozenset({"Atlético Nacional", "Independiente Medellín"})} <= names
    assert dc.loaded().of(239, 2026) == ()


@pytest.mark.parametrize(("change", "why"), [
    ({"matches": {1: "1-2 3-4", 2: "3-1 4-1", 3: "2-1 4-3", 4: "1-4 2-3"}}, "every club plays once"),
    ({"matches": {1: "1-2 3-4", 2: "3-1 4-2", 3: "1-2 4-3", 4: "1-4 2-3"}}, "twice at the same ground"),
    ({"matches": {1: "1-2 3-4", 2: "3-1 4-2", 3: "2-1 4-3"}}, "never meet"),
    ({"matches": {1: "1-2 3-4", 2: "1-3 4-2", 3: "2-1 4-3", 4: "1-4 2-3"}}, "as many at home as away"),
    ({"matches": {1: "1-2 3-4", 3: "3-1 4-2"}}, "numbered from 1"),
])
def test_a_list_copied_with_a_mistake_is_refused(change: dict[str, Any], why: str) -> None:
    with pytest.raises(ValidationError, match=why):
        small(**change)


def test_a_match_the_provider_lists_takes_the_place_of_the_drawn_one() -> None:
    c = small()
    assert [(n, h, a) for n, _, h, a in c.left([])] == [(1, 1, 2), (1, 3, 4), (2, 3, 1), (2, 4, 2), (3, 2, 1), (3, 4, 3), (4, 1, 4), (4, 2, 3)]
    first = [("Apertura - 1", 1, 2), ("Apertura - 1", 3, 4), ("Apertura - Final", 1, 2)]
    assert [(n, h, a) for n, _, h, a in c.left(first)] == [(2, 3, 1), (2, 4, 2), (3, 2, 1), (3, 4, 3), (4, 1, 4), (4, 2, 3)], "a final is not a round"
    assert (2, 3, 1) not in [(n, h, a) for n, _, h, a in c.left([("Apertura - 2", 1, 3)])], "played at the other ground"
    both = c.left([("Apertura - 3", 1, 2)])  # the derby of round 3, filed with the sides of the first: the first is the one listed
    assert (1, 1, 2) not in [(n, h, a) for n, _, h, a in both] and (3, 2, 1) in [(n, h, a) for n, _, h, a in both]


def rules(**phase: Any) -> CompetitionRules:
    return CompetitionRules.model_validate({
        "schema": "competition-rules/1", "league_id": 1, "competition": "Liga", "country": "Prueba", "version": 1, "seasons": [2027], "points": {"win": 3, "draw": 1, "loss": 0},
        "sources": [{"publisher": "Prueba", "title": "Reglamento", "url": "https://example.com/r.pdf", "checked_at": "2026-12-31", "applies_to": "2027", "articles": "art. 1"}],
        "state": "coded", "tournaments": [{"key": "liga_i", "name": "Liga I", "phases": [
            {"key": "fase_1", "name": "Fase I", "format": "league", "rounds": ["Apertura - [0-9]*"], "teams": 4, "schedule": "other", "matches_per_team": 4,
             "ranking": {"tiebreakers": ["goal_difference", "lots"]}, "zones": [{"kind": "next_phase", "from": 1, "to": 2}]} | phase]}]})


def drawn(c: dc.Calendar, listed: list[sc.Fixture]) -> tuple[sc.Fixture, ...]:
    return tuple(sc.Fixture(-(n * store.ROUND + k), c.label(n), h, a) for n, k, h, a in c.left((f.round, f.home, f.away) for f in listed))


def test_a_table_is_played_out_with_the_drawn_matches_only_when_they_make_its_calendar_whole() -> None:
    c, r = small(), rules()
    listed = [sc.Fixture(10, "Apertura - 1", 1, 2), sc.Fixture(11, "Apertura - 1", 3, 4)]
    extra = drawn(c, listed)
    [spec], _ = sc.tables_of(r, listed, unlisted=extra)
    board, _ = sc.board_of(spec, r.points)
    left = sc.off_calendar(spec, board)
    assert left is not None and [(m.fixture.round, m.fixture.home, m.fixture.away, m.venue) for m in left] == [
        ("Apertura - 2", 3, 1, True), ("Apertura - 2", 4, 2, True), ("Apertura - 3", 2, 1, True), ("Apertura - 3", 4, 3, True), ("Apertura - 4", 1, 4, True), ("Apertura - 4", 2, 3, True)]
    assert spec.fixtures == tuple(listed) and board.phantom == dict.fromkeys((1, 2, 3, 4), 3), "what is proved still counts them against anybody"
    for short in ((), extra[1:]):
        [other], _ = sc.tables_of(r, listed, unlisted=short)
        assert sc.off_calendar(other, sc.board_of(other, r.points)[0]) is None
    whole = [*listed, *(sc.Fixture(20 + i, f.round, f.home, f.away) for i, f in enumerate(extra))]
    [full], _ = sc.tables_of(r, whole, unlisted=drawn(c, whole))
    assert full.unlisted == () and sc.off_calendar(full, sc.board_of(full, r.points)[0]) == ()


def test_each_drawn_match_has_its_week_and_its_ground() -> None:
    c = small()
    listed = [sc.Fixture(10, "Apertura - 1", 1, 2), sc.Fixture(11, "Apertura - 1", 3, 4)]
    wanted = {f.id: sc.ToPlay(f) for f in (*listed, *drawn(c, listed))}
    first = datetime(2027, 1, 23, 21, tzinfo=UTC)
    days = {(m.home, m.away): (m.kickoff_at - first, m.neutral) for m in store.matches_left(wanted, {10: first, 11: first}, at=AT)}
    assert days == {(1, 2): (timedelta(0), False), (3, 4): (timedelta(0), False), (3, 1): (ss.WEEK, False), (4, 2): (ss.WEEK, False), (2, 1): (2 * ss.WEEK, False),
                    (4, 3): (2 * ss.WEEK, False), (1, 4): (3 * ss.WEEK, False), (2, 3): (3 * ss.WEEK, False)}
