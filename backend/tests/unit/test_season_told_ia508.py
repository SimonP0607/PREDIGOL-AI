"""IA-508: what the page of a competition says at the end of a season.

On 22-dec-2026 a reader's look at the four pages with tables computed by PrediGol found three that were wrong or behind: the Tabla de Cociente of
Liga MX added up this season alone, liguilla included, where the regulation divides six tournaments; the place Colombia gives the winner of its
cup was still «pendiente» three days after the final, and one of the eight clubs with an international place was missing; and the clubs going up
from the second division were told as if it hung on champions already known. The matches are production's, the published figures are cited where
they are used.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_read as tr

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "competitions"
MX: dict[str, Any] = json.loads((FIXTURES / "ia508_liga_mx_2024_2026.json").read_text(encoding="utf-8"))
CO: dict[str, Any] = json.loads((FIXTURES / "ia508_colombia_2026_end.json").read_text(encoding="utf-8"))
UNTIL_NOV: dict[str, Any] = json.loads((FIXTURES / "239_primera_a_2024_2026.json").read_text(encoding="utf-8"))
CUP = "Copa BetPlay DIMAYOR 2026"
NACIONAL, SANTA_FE, AMERICA, BUCARAMANGA, ONCE_CALDAS, MEDELLIN, CALI, JUNIOR = 1137, 1139, 1138, 1131, 1136, 1128, 1127, 1135
CHICO, JAGUARES = 1132, 1133
QUINDIO, REAL_CARTAGENA, ENVIGADO = 1461, 1459, 1129
CRUZ_AZUL, NECAXA, JUAREZ, ATLANTE = 2295, 2288, 2298, 2312


def matches(lines: list[list[Any]]) -> list[st.Match]:
    return [st.Match(*x) for x in lines]


def primera_a() -> list[st.Match]:
    """The three seasons an average counts, to their last match."""
    last = {x[1] for x in CO["primera_a"]}
    before = [st.Match(m[0], m[1], m[2], m[3], *m[5:11]) for m in UNTIL_NOV["matches"] if m[1] not in last]
    return before + matches(CO["primera_a"])


def coded(league: int, season: int = 2026) -> rl.CompetitionRules:
    answer = rl.rules_for(league, season)
    assert isinstance(answer, rl.Coded)
    return answer.rules


def read(league: int, ms: list[st.Match], **kw: Any) -> st.Reading:
    return st.compute(coded(league), 2026, ms, decisions=st.load_decisions(league), **kw)


# ── the Tabla de Cociente ─────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_cociente_of_liga_mx_is_the_published_one_club_by_club() -> None:
    table = read(262, matches(MX["matches"])).table("cociente")
    assert [[r["team"], r["points"], r["played"]] for r in table.rows] == MX["published"]
    first = table.rows[0]
    assert first["team"] == CRUZ_AZUL and first["average_3_cut"] == "2.058" and first["window"] == [2024, 2025, 2026]
    assert not table.complete, "the Clausura 2027 counts and is still to be played"


def test_a_club_new_to_the_division_counts_from_its_first_tournament() -> None:
    table = read(262, matches(MX["matches"])).table("cociente")
    atlante = next(r for r in table.rows if r["team"] == ATLANTE)
    assert atlante["seasons"] == {"2026": {"played": 17, "points": 14}}


def test_a_tie_in_the_cociente_is_broken_over_the_seasons_both_clubs_count() -> None:
    rows = read(262, matches(MX["matches"])).table("cociente").rows
    necaxa, juarez = (next(r for r in rows if r["team"] == t) for t in (NECAXA, JUAREZ))
    assert necaxa["average"] == juarez["average"] == "19/17" and necaxa["position"] + 1 == juarez["position"]
    assert necaxa["decided_by"] == "goal_difference"
    assert (necaxa["tie_scope"]["goal_difference"], juarez["tie_scope"]["goal_difference"]) == (-24, -47), "over 85 matches, not over 17"


def an_average(**table: Any) -> rl.CompetitionRules:
    """Three seasons of one round between A (1), B (2) and C (3); C came up for the third."""
    return rl.CompetitionRules.model_validate({
        "schema": "competition-rules/1", "league_id": 9, "competition": "Liga", "country": "Mexico", "version": 1, "seasons": [2026],
        "points": {"win": 3, "draw": 1, "loss": 0},
        "sources": [{"publisher": "Federación", "title": "Reglamento", "url": "https://example.org/r.pdf", "checked_at": date(2026, 12, 22),
                     "applies_to": "Temporada 2026"}],
        "tournaments": [{"key": "liga", "name": "Liga", "phases": [{
            "key": "fase", "name": "Fase", "format": "league", "rounds": ["J - [0-9]*"], "teams": 3, "schedule": "single_round_robin",
            "matches_per_team": 2, "ranking": {"tiebreakers": ["goal_difference", "lots"]}}]}],
        "tables": [{"key": "cociente", "name": "Cociente", "kind": "average", "counts": ["liga.fase"], "seasons": 3, "metric": "points_per_match",
                    "ranking": {"tiebreakers": ["goal_difference", "lots"]}, **table}]})


PAST = [{"season": s, "rounds": ["J - [0-9]*"]} for s in (2024, 2025)]
LEVEL = [st.Match(2024, 1, "J - 1", "FT", 1, 2, 5, 0), st.Match(2024, 2, "J - 2", "FT", 2, 1, 1, 0),
         st.Match(2025, 3, "J - 1", "FT", 1, 2, 0, 1), st.Match(2025, 4, "J - 2", "FT", 2, 1, 0, 1),
         st.Match(2026, 5, "J - 1", "FT", 1, 3, 0, 1), st.Match(2026, 6, "J - 2", "FT", 2, 3, 0, 1), st.Match(2026, 7, "J - 3", "FT", 2, 1, 2, 2)]


def test_the_scope_of_a_tie_is_what_the_rules_say() -> None:
    whole = st.compute(an_average(past=PAST, ties_over="seasons"), 2026, LEVEL).table("cociente")
    assert [r["team"] for r in whole.rows] == [3, 1, 2], "A and B, level at 7 points in 6: A by its 5-0 of 2024"
    season = st.compute(an_average(past=PAST), 2026, LEVEL).table("cociente")
    assert season.rows[0]["team"] == 3 and season.rows[1]["shared_with"], "on 2026 alone nothing tells A and B apart"


def test_an_average_with_no_earlier_seasons_in_its_rules_is_not_given() -> None:
    reading = st.compute(an_average(), 2026, LEVEL)
    assert reading.tables == () and any("cociente" in p and "not computed" in p for p in reading.decisions.problems)
    old = rl.rules_for(262, 2025)
    assert isinstance(old, rl.Coded) and st.compute(old.rules, 2025, matches(MX["matches"])).tables == (), "the 2025-26 file has the same gap"


def test_an_average_says_over_what_its_ties_are_broken_in_one_way_only() -> None:
    with pytest.raises(ValueError, match="ties_over"):
        an_average(past=PAST, ties_over="seasons", ties_on=["liga.fase"])


def test_every_average_and_every_cup_place_in_force_can_be_computed() -> None:
    averages = cups = 0
    for file in rl.library().files:
        rules = file.rules
        if rules.state != "coded" or max(rules.seasons) < 2026:
            continue
        for table in rules.tables:
            if table.kind == "average":
                averages += 1
                assert len(table.past) == table.seasons - 1, f"{file.path}: {table.key} does not list the earlier seasons it counts"
            for slot in (s for p in table.places for s in p.slots if s.source == "cup_winner"):
                cups += 1
                assert slot.league is not None, f"{file.path}: {slot.slot} does not say which cup gives it"
                assert isinstance(rl.rules_for(slot.league, max(rules.seasons)), rl.Coded), f"{file.path}: the cup of {slot.slot} has no rulebook"
    assert averages >= 3 and cups >= 1


# ── the places of Colombia ────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_eight_international_places_of_colombia_once_the_cup_is_won() -> None:
    """The eight clubs of GolCaracol, 16-dec-2026 («Así quedaron los cupos de equipos colombianos»), each in its competition."""
    table = read(239, primera_a(), cup_winners={CUP: ONCE_CALDAS}).table("reclasificacion")
    assert [(p["slot"], p["team"], p["state"]) for p in table.places] == [
        ("Colombia 1", JUNIOR, "calculado"), ("Colombia 2", SANTA_FE, "calculado"), ("Colombia 3", NACIONAL, "calculado"),
        ("Colombia 4", AMERICA, "calculado"), ("Colombia 1", ONCE_CALDAS, "calculado"), ("Colombia 2", BUCARAMANGA, "calculado"),
        ("Colombia 3", MEDELLIN, "calculado"), ("Colombia 4", CALI, "calculado")]
    assert [(z["target"], z["positions"], set(z["teams"]), z["state"]) for z in table.zones] == [
        ("CONMEBOL Libertadores 2027", [1, 2, 3, 8], {NACIONAL, SANTA_FE, AMERICA, JUNIOR}, "definitivo"),
        ("CONMEBOL Sudamericana 2027", [4, 5, 6, 7], {BUCARAMANGA, ONCE_CALDAS, MEDELLIN, CALI}, "definitivo")]


def test_while_the_cup_is_not_won_its_place_waits_and_nothing_is_definitive() -> None:
    table = read(239, primera_a()).table("reclasificacion")
    assert table.complete and [p["state"] for p in table.places][4:] == ["pendiente", "provisional", "provisional", "provisional"]
    assert {z["state"] for z in table.zones} == {"condicional"}


@pytest.mark.parametrize("winner", [QUINDIO, CHICO])
def test_a_cup_won_by_a_club_that_will_not_play_the_division_stops_the_allocation(winner: int) -> None:
    """Copa Colombia, art. 18: the winner takes the place only if it plays the Liga the year after; a second division side or a relegated one
    is a paragraph this file does not code."""
    table = read(239, primera_a(), cup_winners={CUP: winner}).table("reclasificacion")
    assert [p["state"] for p in table.places][4:] == ["no_calculado"] * 4 and "paragraph" in table.places[4]["reason"]
    assert {z["state"] for z in table.zones} == {"condicional"}


def test_the_two_clubs_that_go_up_are_definitive_once_the_repechaje_is_played() -> None:
    """Quindío and Real Cartagena (Noticias RCN, 28-nov and 8-dec-2026); Envigado, third here and a champion, stays."""
    table = read(240, matches(CO["primera_b"])).table("reclasificacion")
    assert [(z["kind"], z["positions"], z["teams"], z["state"]) for z in table.zones] == [
        ("promotion", [1, 2], [QUINDIO, REAL_CARTAGENA], "definitivo")]
    assert ENVIGADO not in table.zones[0]["teams"]


def test_before_the_second_leg_of_the_repechaje_nobody_goes_up_for_certain() -> None:
    lines = [x if x[2] != "Clausura - Final" or x[4] != REAL_CARTAGENA else [*x[:3], "NS", *x[4:6], None, None, None, None] for x in CO["primera_b"]]
    table = read(240, matches(lines)).table("reclasificacion")
    assert table.complete, "the repechaje does not count in it (art. 16)"
    assert [z["state"] for z in table.zones] == ["condicional"] and table.places[1]["state"] == "pendiente"


# ── who won the cup ───────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_winner_of_the_cup_is_read_from_its_own_final(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[tuple[int, list[int]]] = []

    def of_the_cup(_conn: Any, league: int, seasons: list[int]) -> list[st.Match]:
        asked.append((league, seasons))
        return matches(CO["copa"])

    monkeypatch.setattr(tr, "matches", of_the_cup)
    assert tr.cup_winners(None, coded(239), 2026) == {CUP: ONCE_CALDAS}, "1-0 and 0-1, and 4-3 on penalties"  # type: ignore[arg-type]
    assert asked == [(241, [2026])]


def test_a_cup_still_being_played_has_no_winner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tr, "matches", lambda *_: matches(CO["copa"][:-1]))
    assert tr.cup_winners(None, coded(239), 2026) == {}  # type: ignore[arg-type]
    assert tr.cup_winners(None, coded(240), 2026) == {}, "a table whose places come from no cup asks for none"  # type: ignore[arg-type]
