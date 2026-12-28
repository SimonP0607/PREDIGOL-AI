"""IA-618 (28-dec-2026): the table the provider leaves unopened, short of a club or without what the league decided, put right from the season's matches;
and four rulebooks more of the first batch of the prediction markets - Morocco, Tunisia, El Salvador and Hong Kong.

``tests/fixtures/competitions/ia618_five_leagues.json`` is what production held on 27-dec-2026 of those four seasons and of Greece's second division;
Guatemala's is in ``ia615_two_leagues.json``."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import pytest

from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions import season_tables as st
from fbi.competitions import table_check as tc
from fbi.ingestion import own_table as ot
from fbi.ingestion.details import STANDING_COLUMNS

ROOT = Path(__file__).resolve().parents[2]
SEASONS: dict[str, Any] = {k: v for name in ("ia615_two_leagues.json", "ia618_five_leagues.json")
                           for k, v in json.loads((ROOT / "tests" / "fixtures" / "competitions" / name).read_text(encoding="utf-8"))["seasons"].items()}
MARSA, SAHEL, MONASTIR = 10368, 990, 992
ANNULLED = 1607435

HKFA = """Warriors 10 8 0 2 20 9 24 | Kitchee 9 7 2 0 26 9 23 | North District 10 7 2 1 24 9 23 | Wofoo Tai Po 10 4 1 5 17 15 13 | Eastern 10 3 2 5 18 19 11
| Eastern District 9 3 2 4 16 19 11 | Southern District 9 3 1 5 13 16 10 | BC Rangers 12 2 4 6 12 22 10 | Hong Kong FC 9 2 3 4 10 18 9 | Shatin 9 2 2 5 11 20 8
| Kowloon City 9 1 3 5 9 20 6"""
"""The table of hkfa.com on 28-dec-2026, club by club (played, won, drawn, lost, for, against, points), with the names the provider writes."""


def rules_of(league: int) -> rl.CompetitionRules:
    found = rl.rules_for(league, 2026)
    assert isinstance(found, rl.Coded), league
    return found.rules


def held(league: int) -> tuple[list[ot.Row], list[st.Match], dict[int, str]]:
    x = SEASONS[f"{league}/2026"]
    given = [row(team, rank, played=played, points=points, goals_for=scored, goals_against=against, group=label)
             for label, rows in x["tables"].items() for team, rank, played, points, scored, against in rows]
    return given, [st.Match(2026, *m) for m in x["matches"]], {int(k): v for k, v in x["teams"].items()}


def row(team: int, rank: int, *, played: int = 0, points: int = 0, group: str = "Liga", **more: Any) -> ot.Row:
    return {**dict.fromkeys(STANDING_COLUMNS), "provider_team_id": team, "rank": rank, "played": played, "points": points, '"group"': group, **more}


def provider(rows: Iterable[ot.Row]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(str(r['"group"']), []).append({"team": r["provider_team_id"], "snapshot_at": "2026-12-28",
                                                      **{k: r[k] for k in ("rank", "played", "points", "goals_for", "goals_against")}})
    return out


# ── a table that counts nothing ──────────────────────────────────────────────────────────────────────────────────────────────


def test_hong_kong_s_table_is_the_one_the_federation_publishes() -> None:
    given, matches, names = held(380)
    assert len(given) == 11 and not any(r["played"] or r["points"] for r in given) and sum(m.counts for m in matches) == 53
    found = ot.righted(given, matches, season=2026, rules=rules_of(380), decisions=st.load_decisions(380))
    assert found is not None and found.why == "unopened" and len(found.ours) == 11
    ours = [f"{names[r['provider_team_id']]} {r['played']} {r['wins']} {r['draws']} {r['losses']} {r['goals_for']} {r['goals_against']} {r['points']}" for r in found.rows]
    assert ours == [" ".join(x.split()) for x in HKFA.split("|")]
    assert [r["rank"] for r in found.rows] == list(range(1, 12)) and {r['"group"'] for r in found.rows} == {"Premier League"}
    first = found.rows[0]
    assert (first["form"], first["home_played"], first["away_played"], first["goals_diff"], first["description"]) == ("LWWWL", 6, 4, 11, None)
    assert all(r["home_played"] + r["away_played"] == r["played"] and r["home_goals_for"] + r["away_goals_for"] == r["goals_for"] for r in found.rows)


def test_without_a_rulebook_or_with_two_tournaments_nothing_is_made_up() -> None:
    given, matches, _ = held(380)
    assert ot.righted(given, matches, season=2026, rules=None) is None
    assert ot.righted(given, [m for m in matches if not m.counts], season=2026, rules=rules_of(380)) is None, "nothing played yet: a table at zero is right"
    # El Salvador once the Clausura opens: twelve clubs with no match in it, after a whole Apertura
    apertura, played, _names = held(370)
    clausura = [row(r["provider_team_id"], i, group="Primera Division: Clausura") for i, r in enumerate(apertura, start=1)]
    assert ot.suspect(clausura) == "unopened" and ot.righted(clausura, played, season=2026, rules=rules_of(370), decisions=st.load_decisions(370)) is None


def test_a_table_that_is_one_is_never_looked_at_twice() -> None:
    for league in (200, 370):
        given, matches, _ = held(league)
        assert ot.suspect(given) is None and ot.righted(given, matches, season=2026, rules=rules_of(league)) is None, league
    groups = [row(t, r, group=g) for g in "AB" for t, r in ((ord(g), 1), (ord(g) + 10, 2))]
    assert ot.suspect(groups) is None and ot.suspect([]) is None, "two tables: a group not begun counts nothing"
    assert ot.suspect([row(1, 1, points=-3), row(2, 2)]) is None, "points taken before the first match: the table says something"


# ── a table short of a club ──────────────────────────────────────────────────────────────────────────────────────────────────


def test_tunisia_s_sixth_is_back_in_its_place_and_nobody_else_moves() -> None:
    """Kawarji, 27-dec-2026, after the 12th matchday: US Monastir sixth with 22 points of 12 matches, between CS Sfaxien's 23 and CA Bizertin's 19."""
    given, matches, names = held(202)
    assert MONASTIR not in {r["provider_team_id"] for r in given} and names[MONASTIR].startswith("US Monastir")
    found = ot.righted(given, matches, season=2026, rules=None, decisions=st.load_decisions(202))
    assert found is not None and (found.why, found.ours, len(found.rows)) == ("short", (MONASTIR,), 16)
    mine = found.rows[5]
    assert (mine["rank"], mine["points"], mine["played"], mine["wins"], mine["draws"], mine["losses"], mine["goals_for"], mine["goals_against"]) == (6, 22, 12, 6, 4, 2, 17, 11)
    assert [r for r in found.rows if r["provider_team_id"] != MONASTIR] == given, "the rows of the provider, as they came"
    assert found.rows[4]["points"] >= mine["points"] >= found.rows[6]["points"]
    checks = tc.check(rules_of(202), 2026, matches, provider(found.rows), decisions=st.load_decisions(202))
    assert checks and all(c.agrees and not c.differences for c in checks)


def league_of(n: int) -> tuple[list[ot.Row], list[st.Match]]:
    """``n`` clubs, each beating every one numbered after it: 1 is first and ``n`` last."""
    matches = [st.Match(2026, 100 * a + b, "Regular Season - 1", "FT", a, b, 1, 0) for a in range(1, n + 1) for b in range(a + 1, n + 1)]
    said = ot.tallies(matches)
    return [{**row(t, t), **said[t]} for t in range(1, n + 1)], matches


def test_a_club_is_added_only_where_the_table_shows_the_hole() -> None:
    whole, matches = league_of(8)
    found = ot.righted([r for r in whole if r["rank"] != 3], matches, season=2026, rules=None)
    assert found is not None and found.ours == (3,) and [r["provider_team_id"] for r in found.rows] == list(range(1, 9))
    assert ot.righted(whole[:-1], matches, season=2026, rules=None) is None, "the last one missing: no place is skipped, it may have been thrown out"
    closed = [{**r, "rank": i} for i, r in enumerate((r for r in whole if r["rank"] != 3), start=1)]
    assert ot.righted(closed, matches, season=2026, rules=None) is None, "a club left out and its place filled: the provider's decision"
    two = ot.righted([r for r in whole if r["rank"] not in (2, 5)], matches, season=2026, rules=None)
    assert two is not None and two.ours == (2, 5)


def test_a_table_that_counts_something_else_is_not_ours_to_complete() -> None:
    whole, matches = league_of(8)
    short = [r for r in whole if r["rank"] != 3]
    assert ot.righted([{**r, "points": r["points"] + 1} for r in short], matches, season=2026, rules=None) is None
    another = [*matches, st.Match(2026, 999, "Championship Round - 1", "FT", 1, 2, 0, 0)]
    assert ot.righted(short, another, season=2026, rules=None) is None, "matches of two stages: which of them the table counts is not said"
    assert ot.righted([{**r, "rank": {4: 5, 5: 4}.get(r["rank"], r["rank"])} for r in short], matches, season=2026, rules=None) is None, "an order that is not the points'"


def test_the_letters_are_the_last_five_and_the_newest_goes_first() -> None:
    scores = [(1, 0), (0, 0), (0, 2), (3, 1), (1, 1), (2, 0)]
    said = ot.tallies([st.Match(2026, i, f"Regular Season - {i}", "FT", 1, 2, h, a) for i, (h, a) in enumerate(scores, start=1)])
    assert (said[1]["form"], said[2]["form"]) == ("WDWLD", "LDLWD")
    assert said[1]["home_played"] == 6 and said[1]["away_played"] == 0 and said[2]["away_losses"] == 3


# ── a table without what the league decided ─────────────────────────────────────────────────────────────────────────────────


def by_name(rows: Iterable[ot.Row], names: dict[int, str]) -> dict[str, tuple[int, int]]:
    return {names[r["provider_team_id"]]: (r["rank"], r["points"]) for r in rows}


def test_guatemala_s_match_is_the_one_its_league_gave() -> None:
    """ligagt.org, 27-dec-2026: Mixco third with 38, Comunicaciones eighth with 29. The provider counts the 1-1 played: 36 and 30, fourth and seventh."""
    given, matches, names = held(339)
    was = by_name(given, names)
    assert (was["Mixco"], was["Xelajú"], was["Comunicaciones"], was["Cobán Imperial"]) == ((4, 36), (3, 37), (7, 30), (8, 29))
    found = ot.righted(given, matches, season=2026, rules=rules_of(339), decisions=st.load_decisions(339))
    assert found is not None and found.why == "decided" and {names[t] for t in found.ours} == {"Mixco", "Comunicaciones"}
    now = by_name(found.rows, names)
    assert (now["Mixco"], now["Xelajú"], now["Cobán Imperial"], now["Comunicaciones"]) == ((3, 38), (4, 37), (7, 29), (8, 29))
    assert [r["rank"] for r in found.rows] == list(range(1, 13))
    untouched = {names[t] for t in names} - {"Mixco", "Xelajú", "Cobán Imperial", "Comunicaciones"}
    assert {k: now[k] for k in untouched if k in now} == {k: was[k] for k in untouched if k in was}, "nobody else moves"
    mixco = next(r for r in found.rows if names[r["provider_team_id"]] == "Mixco")
    assert (mixco["wins"], mixco["draws"], mixco["losses"], mixco["goals_for"], mixco["goals_against"], mixco["goals_diff"]) == (11, 5, 6, 36, 28, 8)
    assert mixco["home_played"] + mixco["away_played"] == mixco["played"] == 22, "the matches the table adds up, not the ones of the final phase"


def test_greece_s_third_was_the_seventh() -> None:
    """Goalpost, 21-dec-2026: Panserraikos seventh with 27, four points taken. No rulebook is on file: the others keep the provider's order."""
    given, matches, names = held(494)
    assert by_name(given, names)["Panserraikos"] == (3, 31) and isinstance(rl.rules_for(494, 2026), rl.NotCoded)
    found = ot.righted(given, matches, season=2026, rules=None, decisions=st.load_decisions(494))
    assert found is not None and (found.why, [names[t] for t in found.ours]) == ("decided", ["Panserraikos"])
    assert [(names[r["provider_team_id"]], r["points"]) for r in found.rows][:8] == [
        ("Marko", 34), ("Panionios", 31), ("Larisa", 30), ("Kallithea", 29), ("Ellas Syros", 28), ("Niki Volos", 28), ("Panserraikos", 27), ("Panthrakikos", 22)]
    counted = [{**r, "points": r["points"] - 4} if r["provider_team_id"] == found.ours[0] else r for r in given]
    assert ot.righted(counted, matches, season=2026, rules=None, decisions=st.load_decisions(494)) is None, "the day the provider takes them, nothing is taken twice"
    late = matches[:-1]
    assert ot.righted(given, late, season=2026, rules=None, decisions=st.load_decisions(494)) is not None, "another club's match not in yet changes nothing"


def test_the_words_of_a_place_stay_in_it() -> None:
    whole, matches = league_of(6)
    worded = [{**r, "description": {1: "Promotion", 2: "Promotion - Play Offs", 6: "Relegation"}.get(r["rank"])} for r in whole]
    taken = st.Decisions.model_validate({"schema": "competition-decisions/1", "league_id": 1, "season": 2026, "adjustments": [
        {"team": 1, "points": -7, "phase": "season.league", "source": "https://federacion.example/acta", "decided_on": "2026-12-01", "evidence": "x" * 30}]})
    found = ot.righted(worded, matches, season=2026, rules=None, decisions={2026: taken})
    assert found is not None and [r["provider_team_id"] for r in found.rows] == [2, 3, 1, 4, 5, 6], "15 less 7: between the 9 of one and the 6 of the next"
    assert [r["description"] for r in found.rows] == ["Promotion", "Promotion - Play Offs", None, None, None, "Relegation"]


def test_a_difference_nobody_wrote_down_is_left_to_the_watch() -> None:
    given, matches, names = held(339)
    other = next(r["provider_team_id"] for r in given if names[r["provider_team_id"]] == "Marquense")
    moved = [{**r, "points": r["points"] - 3} if r["provider_team_id"] == other else r for r in given]
    assert ot.righted(moved, matches, season=2026, rules=rules_of(339), decisions=st.load_decisions(339)) is None
    for league in (200, 202, 370):  # what these leagues decided is in the provider's table already
        given, matches, _names = held(league)
        found = ot.righted(given, matches, season=2026, rules=rules_of(league), decisions=st.load_decisions(league))
        assert found is None or found.why == "short", league


# ── a match annulled ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_a_match_annulled_counts_for_nothing_until_it_is_played_again() -> None:
    _given, matches, _names = held(202)
    decisions = st.load_decisions(202)
    done = st.apply_decisions(matches, decisions)
    (m,) = [x for x in done.matches if x.fixture == ANNULLED]
    assert (m.home, m.away, m.counts, m.home_goals, m.status) == (MARSA, SAHEL, False, None, "PST") and not done.problems
    assert [a["result"] for a in done.applied] == [None] and done.unverified == 1
    table = next(p for p in st.compute(rules_of(202), 2026, matches, decisions=decisions).phases)
    assert {r["team"]: (r["played"], r["points"]) for r in table.rows if r["team"] in (MARSA, SAHEL)} == {MARSA: (11, 9), SAHEL: (11, 14)}
    again = [x if x.fixture != ANNULLED else st.Match(2026, ANNULLED, x.round, "FT", x.home, x.away, 2, 2) for x in matches]
    replayed = st.apply_decisions(again, decisions)
    assert next(x for x in replayed.matches if x.fixture == ANNULLED).counts and len(replayed.problems) == 1, "another score: it counts, and the decision is read again"


@pytest.mark.parametrize(("kind", "result"), [("annulled", {"home": 1, "away": 0}), ("awarded", None)])
def test_a_decision_gives_a_result_and_an_annulled_match_has_none(kind: str, result: dict[str, int] | None) -> None:
    with pytest.raises(ValueError, match="annulled match has none"):
        st.Decision.model_validate({"fixture": 1, "round": "Regular Season - 1", "home": 1, "away": 2, "kind": kind, "result": result, "evidence": "x" * 30})


# ── the four rulebooks ───────────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("league", [200, 202, 370, 380])
def test_each_table_is_the_one_its_rulebook_gives(league: int) -> None:
    given, matches, _names = held(league)
    rules, decisions = rules_of(league), st.load_decisions(league)
    found = ot.righted(given, matches, season=2026, rules=rules, decisions=decisions)
    checks = tc.check(rules, 2026, matches, provider(given if found is None else found.rows), decisions=decisions)
    late = 1 if league == 200 else 0  # a match of Morocco was over and the provider's table did not count it yet
    assert checks and all(c.agrees and not c.differences and c.behind == late for c in checks), [c.as_json() for c in checks]
    assert tc.calendar(rules, 2026, matches).holds, "every round of the calendar is one of its phases"


def test_what_was_decided_off_the_pitch() -> None:
    (widad,) = [a for d in st.load_decisions(200).values() for a in d.adjustments]
    assert (widad.team, widad.points) == (3458, -4)
    (balboa,) = st.load_decisions(370)[2026].decisions
    assert balboa.kind == "awarded" and balboa.result is not None and (balboa.result.home, balboa.result.away) == (0, 3)
    assert not any(x.verified for d in (*st.load_decisions(202).values(), *st.load_decisions(370).values()) for x in d.decisions)


def test_who_goes_down_is_said_only_where_the_regulation_says_it() -> None:
    down = {league: [z for _t, p in rules_of(league).phases() for z in p.zones if z.kind == "relegation"] for league in (200, 202, 380)}
    assert not down[200] and not down[202] and [(z.from_, z.to) for z in down[380]] == [(11, 11)]
    assert all("relegation" in {g.topic for g in rules_of(league).gaps} for league in (200, 202)), "and it is said that it is not known"


def test_el_salvador_s_play_in_has_its_name() -> None:
    told = rw.told(370, 2026, "Quarter-finals", kind="league")
    assert told is not None and "Play In" in str(told) and "semifinales" in str(told)
