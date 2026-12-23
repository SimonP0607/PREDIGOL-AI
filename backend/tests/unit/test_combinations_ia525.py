"""IA-525 (the owner, 23-dic-2026: «¿Quieres las combinaciones de tres o más partidos como tabla en la ficha?» - «Si»): WHAT A SIDE'S LAST
MATCH NEEDS OF EVERY OTHER THAT DECIDES WITH IT, however many they are. The engine counts it - at least so many of these rivals must end
behind - and that count is held here to every way the matches left can end; the reading carries it, the block keeps it for each objective
the chronicle has words for, and the API gives it to the web as rows a reader can check: the rival, its points, its match, and where each
result of it leaves it. Pure: no database, no model."""

from __future__ import annotations

import itertools
import random
from datetime import timedelta
from typing import Any

from fbi.ai import match_stakes as ms
from fbi.api.contracts.common import TeamRef
from fbi.api.services import combinations as service
from fbi.competitions import scenario_replay as rp
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import stake_words as sw
from fbi.narrative import job as un

from .test_one_other_match_ia518 import GAINS, last_round
from .test_scenarios_v2_ia082 import AT, board, coded, fixtures, make_rules

# ── the engine: counted, and held to every way the matches left can end ─────────────────────────────


def ends(points: dict[int, int], pending: list[tuple[int, int]]) -> list[dict[int, int]]:
    """The final points of every way ALL the matches left can end."""
    out = []
    for combo in itertools.product(sc.OUTCOMES, repeat=len(pending)):
        end = dict(points)
        for (h, a), outcome in zip(pending, combo, strict=True):
            for team, gain in ((h, GAINS[outcome][0]), (a, GAINS[outcome][1])):
                if team in end:
                    end[team] += gain
        out.append(end)
    return out


def fate(end: dict[int, int], team: int, n: int) -> str:
    level = sum(1 for u in end if u != team and end[u] >= end[team])
    above = sum(1 for u in end if u != team and end[u] > end[team])
    return "dentro" if level <= n - 1 else "fuera" if above >= n else "igualado"


def test_what_it_needs_of_the_others_is_what_every_way_the_matches_can_end_says() -> None:
    rng = random.Random(525)
    seen = {"open": 0, "settled": 0, "criteria_only": 0, "two_left": 0, "outsider": 0, "level_at_most": 0, "three_or_more": 0}
    for _ in range(900):
        teams = list(range(1, rng.choice((4, 5, 6, 7, 8)) + 1))
        points = {t: rng.randint(0, 6) for t in teams}
        team = rng.choice(teams)
        pairs = [(h, a) for h, a in itertools.combinations([*teams, 90, 91], 2) if team not in (h, a) and (h, a) != (90, 91)]
        pending = rng.sample(pairs, rng.randint(1, min(6, len(pairs))))
        b, all_ends = board(points, pending), ends(points, pending)
        for n in range(1, len(teams)):
            need, fates = sc.needs_of_the_others(b, team, n), [fate(e, team, n) for e in all_ends]
            where = (points, pending, team, n)
            if need is None:
                assert len(set(fates)) == 1 and fates[0] != "igualado", where
                seen["settled"] += 1
                continue
            seen["open"] += 1
            assert need.points == points[team] and need.not_above <= need.behind, where
            assert need.certain == ("dentro" in fates), where
            assert need.certain or "igualado" in fates, (where, "a place nothing can give is out, and out is not open")
            rivals = {r.team: r for r in need.rivals}
            seen["criteria_only"] += not need.certain
            seen["three_or_more"] += len({m for m in pending if m[0] in rivals or m[1] in rivals}) >= 2
            for end, got in zip(all_ends, fates, strict=True):
                behind = sum(1 for u in rivals if end[u] < end[team])
                above = sum(1 for u in rivals if end[u] > end[team])
                said = "dentro" if behind >= need.behind else "fuera" if len(rivals) - above < need.not_above else "igualado"
                assert said == got, (where, end, need)
            for u, r in rivals.items():
                left = [m for m in pending if u in m]
                assert (r.points, r.left) == (points[u], len(left)), where
                assert (r.by_result is None) == (r.left != 1), where
                seen["two_left"] += r.left > 1
                seen["level_at_most"] += r.above_with is None
                seen["outsider"] += any(90 in m or 91 in m for m in left)
                for end in all_ends:  # the points that leave it level, and the fewest that put it above
                    took = end[u] - points[u]
                    assert (end[u] == end[team]) == (took == r.level_with), (where, u)
                    assert (end[u] > end[team]) == (r.above_with is not None and took >= r.above_with), (where, u)
                if r.by_result is not None:
                    at_home = left[0][0] == u
                    for word, outcome in (("victoria", "home" if at_home else "away"), ("empate", "draw"), ("derrota", "away" if at_home else "home")):
                        end_of = points[u] + GAINS[outcome][0 if at_home else 1]
                        stands = "detras" if end_of < points[team] else "igualado" if end_of == points[team] else "por_encima"
                        assert r.by_result[word] == stands, (where, u, word)
    assert all(seen.values()), seen


def test_nothing_is_counted_of_a_team_with_a_match_left_or_of_a_calendar_that_is_not_whole() -> None:
    points, pending = {1: 9, 2: 8, 3: 7, 4: 1}, [(2, 3)]
    assert sc.needs_of_the_others(board(points, pending), 1, 1) is not None
    assert sc.needs_of_the_others(board(points, [*pending, (1, 4)]), 1, 1) is None, "its own match is left"
    assert sc.needs_of_the_others(board(points, pending, {4: 1}), 1, 1) is None, "a match is missing from the calendar"
    assert sc.needs_of_the_others(board(points, pending), 1, 0) is None and sc.needs_of_the_others(board(points, pending), 1, 4) is None


def test_the_last_round_of_a_league_by_hand() -> None:
    """A table of ten, one round left: the side of 14 points plays its last match and the first four go through."""
    points = {1: 20, 2: 17, 3: 16, 4: 15, 5: 14, 6: 13, 7: 13, 8: 12, 9: 5, 10: 4}
    pending = [(5, 10), (3, 4), (6, 9), (7, 1), (8, 2)]
    needs = sc.with_the_others([board(points, pending)], (5, 10), 5, 4)
    assert needs is not None and list(needs) == ["victoria", "empate", "derrota"]
    win = needs["victoria"]  # 17 points: 1 is above; 2 (17, plays 8), 3 and 4 (16 and 15, play each other) can end level or above
    # one is above and two more may be: of these three, one behind it is enough, and one at least must not pass it
    assert win is not None and (win.points, win.behind, win.not_above, win.certain) == (17, 1, 1, True)
    assert [(r.team, r.points, r.left, r.level_with, r.above_with) for r in win.rivals] == [(2, 17, 1, 0, 1), (3, 16, 1, 1, 3), (4, 15, 1, None, 3)]
    assert win.rivals[0].by_result == {"victoria": "por_encima", "empate": "por_encima", "derrota": "igualado"}
    assert win.rivals[1].by_result == {"victoria": "por_encima", "empate": "igualado", "derrota": "detras"}
    assert win.rivals[2].by_result == {"victoria": "por_encima", "empate": "detras", "derrota": "detras"}
    draw = needs["empate"]  # 15 points: 1, 2 and 3 above; 4 is level already, and 6, 7 and 8 can pass or reach it
    # three are above: nobody else may pass it, and 4, level already, can only be left to the regulation's criteria
    assert draw is not None and (draw.points, draw.behind, draw.not_above, draw.certain) == (15, 4, 4, False)
    assert [(r.team, r.level_with, r.above_with) for r in draw.rivals] == [(4, 0, 1), (6, None, 3), (7, None, 3), (8, 3, None)]
    # 14 points: 4 is above it already, and with four above the place is lost
    assert needs["derrota"] is None and sc.certify(board(points, pending).fixed(5, 10, "away"), 5, 4).state == "descartado"
    assert sc.with_the_others([board(points, pending)], (5, 10), 3, 4) is None, "3 does not play that match"
    assert sc.with_the_others([board(points, [*pending, (5, 9)])], (5, 10), 5, 4) is None, "it is not its last match"
    other = board({**points, 2: 14}, pending)
    both = sc.with_the_others([board(points, pending), other], (5, 10), 5, 4)
    assert both is None or both["victoria"] is None, "two versions of the points that do not say the same: nothing is said"


def test_a_reading_carries_what_each_sides_last_match_needs() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[11, 12])["tables"][0]
    home = table["matches"]["11"]["home"]["objetivos"][0]["con_los_demas"]
    assert home == {"victoria": {
        "puntos": 11, "detras": 1, "sin_pasarlo": 1, "seguro": True,
        "rivales": [{"team": 1, "puntos": 9, "restantes": 1, "iguala_con": None, "pasa_con": 3, "partido": {"fixture": 12, "home": 1, "away": 4},
                     "si": {"victoria": "por_encima", "empate": "detras", "derrota": "detras"}}]}, "empate": None, "derrota": None}
    away = table["matches"]["12"]["away"]["objetivos"][0]
    assert away["con_los_demas"] is None and away["victoria"]["estado"] == "descartado"
    conditional = make_rules(4, [{"kind": "next_phase", "from": 1, "to": 1, "target": "Final", "conditional": True}], matches_per_team=6)
    table = sc.evaluate(coded(conditional), fx, at=AT, focus=[11])["tables"][0]
    assert table["matches"]["11"]["home"]["objetivos"][0]["con_los_demas"] is None, "a place that depends on something outside the table"
    early = [*fx[:9], *(sc.Fixture(f.id, f.round, f.home, f.away) for f in fx[9:])]
    table = sc.evaluate(coded(rules), early, at=AT, focus=[11, 12])["tables"][0]
    assert table["matches"]["11"]["home"]["objetivos"][0]["con_los_demas"] is None, "not its last match"
    assert store.READING == 4, "a reading with a new shape: the first run writes every live season again"


def test_a_replayed_season_holds_what_was_needed_to_the_final_table() -> None:
    rules, fx = last_round()
    start = AT - timedelta(days=60)

    def report(last: tuple[tuple[int, int], tuple[int, int]]) -> dict[str, Any]:
        done = [*fx[:10], sc.Fixture(11, fx[10].round, 2, 3, *last[0]), sc.Fixture(12, fx[11].round, 1, 4, *last[1])]
        return rp.replay(coded(rules), [rp.Match(f, start + timedelta(days=7 * (i // 2))) for i, f in enumerate(done)])

    got = report(((1, 0), (0, 0)))  # 2 won and 1 drew: 2 is in, 1 out; of the defeat of 3 nothing was needed
    assert (got["needs_checked"], got["needs_false"], got["needs_level"], got["needs_most"]) == (2, 0, 0, 2), got
    got = report(((0, 1), (1, 0)))  # 3 and 1 won: level on 12, and the regulation's criteria decide
    assert (got["needs_checked"], got["needs_false"], got["needs_level"]) == (0, 0, 2), got


def test_a_false_need_would_be_caught() -> None:
    need = {"puntos": 11, "detras": 1, "sin_pasarlo": 1, "seguro": True,
            "rivales": [{"team": 1, "partido": {"fixture": 12}, "si": {"victoria": "por_encima", "empate": "detras", "derrota": "detras"}}]}
    played = {12: sc.Fixture(12, "r", 1, 4, 0, 0)}
    points = {("t", 2): 11, ("t", 1): 10, ("t", 3): 9, ("t", 4): 2}
    assert rp._needs_held(need, points, "t", 2, 1, 1, played) == "ok"
    assert rp._needs_held(need, points, "t", 2, 1, 2, played) == "false", "enough behind it, and it did not end within the place"
    assert rp._needs_held({**need, "puntos": 12}, points, "t", 2, 1, 1, played) == "false", "not the points it ended with"
    assert rp._needs_held(need, {**points, ("t", 1): 12}, "t", 2, 1, 2, played) == "false", "a draw was said to leave it behind"
    wins = {12: sc.Fixture(12, "r", 1, 4, 1, 0)}
    assert rp._needs_held(need, {**points, ("t", 1): 12}, "t", 2, 1, 2, wins) == "ok"
    assert rp._needs_held(need, {**points, ("t", 1): 12}, "t", 2, 1, 1, wins) == "false"


def test_a_rival_with_two_matches_left_is_told_by_the_points_it_needs() -> None:
    """Five clubs, one rests in each round: 1 plays its last match (at 4's) with a round to go, and 5 has two left."""
    rules = make_rules(5, [{"kind": "next_phase", "from": 1, "to": 2, "target": "Final"}], matches_per_team=4)
    pairs = [(1, 2), (3, 4), (5, 1), (2, 3), (4, 5), (1, 3), (2, 4), (4, 1), (3, 5), (5, 2)]
    results = {0: (0, 1), 1: (1, 1), 2: (0, 1), 3: (1, 0), 4: (1, 0), 5: (0, 1), 6: (1, 0)}
    table = sc.evaluate(coded(rules), fixtures(pairs, results), at=AT, focus=[8])["tables"][0]
    assert {r["team"]: (r["puntos"], r["partidos_restantes"]) for r in table["teams"]} == {1: (3, 1), 2: (9, 1), 3: (4, 1), 4: (4, 1), 5: (0, 2)}
    win = table["matches"]["8"]["away"]["objetivos"][0]["con_los_demas"]["victoria"]
    assert win == {"puntos": 6, "detras": 2, "sin_pasarlo": 2, "seguro": True, "rivales": [
        {"team": 3, "puntos": 4, "restantes": 1, "iguala_con": None, "pasa_con": 3, "partido": {"fixture": 9, "home": 3, "away": 5},
         "si": {"victoria": "por_encima", "empate": "detras", "derrota": "detras"}},
        {"team": 5, "puntos": 0, "restantes": 2, "iguala_con": 6, "pasa_con": None, "partido": None, "si": None}]}


# ── what the page is given ──────────────────────────────────────────────────────────────────────────


def content_of(table: dict[str, Any], fixture: int, home: int, away: int, calendar: int | None = 6) -> dict[str, Any]:
    """A packet's blocks as the reading service has them, from one table of a reading."""
    part = ms.from_table(table["key"], table["kind"], table["flags"], table["pending"], table["provider_differences"], table["matches"][str(fixture)],
                         [r for r in table["teams"] if r["team"] in (home, away)], home, away, per_team=calendar, group=table["group"], zones=table["zones"])
    assert part is not None
    return {"match_stakes": {"version": ms.VERSION, "reading": 7, "computed_at": AT.isoformat(), **part, "names": {}},
            "fixture": {"home": {"name": f"Side {home}"}, "away": {"name": f"Side {away}"}}}


def sides_of(table: dict[str, Any], fixture: int, home: int, away: int, *, unnamed: tuple[int, ...] = (), calendar: int | None = 6
             ) -> tuple[Any, Any]:
    content, match = content_of(table, fixture, home, away, calendar), table["matches"][str(fixture)]
    teams, fixtures_named = service.named_in(content, match)
    refs = {t: TeamRef(id=t, name=f"Side {t}", provider_team_id=1000 + t) for t in teams if t not in unnamed}
    points = {int(r["team"]): int(r["puntos"]) for r in table["teams"]}
    return tuple(service.side_of(content, s, match, points, refs, dict.fromkeys(fixtures_named, AT)) for s in ("home", "away"))  # type: ignore[return-value]


def test_the_page_is_given_rows_it_can_draw() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[11, 12])["tables"][0]
    home, away = sides_of(table, 11, 2, 3)
    assert (home.team.name, home.place, home.points, away.place, away.points) == ("Side 2", 3, 8, 2, 9)
    aim = home.objectives[0]
    assert (aim.code, aim.phase, aim.within, aim.es) == ("advance", "final", 1, "clasificarse para la final")
    win, draw, loss = aim.results
    assert (win.state, win.points, win.behind, win.not_above, win.certain) == ("others", 11, 1, 1, True)
    rival = win.rivals[0]
    assert (rival.team.name, rival.points, rival.left, rival.if_wins, rival.if_draws, rival.if_loses) == ("Side 1", 9, 1, "above", "behind", "behind")
    assert rival.match is not None and (rival.match.fixture_id, rival.match.home.id, rival.match.away.id, rival.match.kickoff_at) == (12, 1, 4, AT)
    assert [(r.state, r.points, r.behind, r.rivals) for r in (draw, loss)] == [("out", None, None, [])] * 2
    # a club that cannot be named, a calendar nobody knows whole: nothing of it
    assert sides_of(table, 11, 2, 3, unnamed=(1,)) == (None, None)
    assert sides_of(table, 11, 2, 3, calendar=None) == (None, None)


def test_when_no_combination_puts_enough_behind_no_number_of_them_is_given() -> None:
    """As in the last round of the quadrangulars of Colombia's second division (19-nov-2026): the two sides that meet are level on points, and
    with a draw they end level with each other whatever the rest do. The most it gives is the regulation's criteria."""
    rules = make_rules(4, [{"kind": "next_phase", "from": 1, "to": 1, "target": "final"}], matches_per_team=6)
    pairs = [(1, 2), (3, 4), (1, 3), (4, 2), (2, 1), (4, 3), (3, 1), (2, 4), (4, 1), (3, 2), (1, 4), (2, 3)]
    results = {0: (0, 1), 1: (0, 1), 2: (1, 0), 3: (1, 1), 4: (0, 0), 5: (0, 1), 6: (0, 1), 7: (0, 1), 8: (1, 1), 9: (1, 0)}
    table = sc.evaluate(coded(rules), fixtures(pairs, results), at=AT, focus=[11, 12])["tables"][0]
    rows = {r["team"]: r["puntos"] for r in table["teams"]}
    assert rows == {1: 8, 2: 5, 3: 6, 4: 8}, rows
    need = table["matches"]["11"]["home"]["objetivos"][0]["con_los_demas"]["empate"]
    assert (need["detras"], need["sin_pasarlo"], need["seguro"], len(need["rivales"])) == (2, 1, False, 1)
    home, _away = sides_of(table, 11, 1, 4)
    draw = home.objectives[0].results[1]
    assert (draw.state, draw.points, draw.behind, draw.not_above, draw.certain) == ("others", 9, None, 1, False)


def test_level_with_clubs_that_have_finished_is_no_combination() -> None:
    """1 plays the last match of the table: with a draw it ends level with 2, which has finished, and no other result has a say."""
    rules = make_rules(4, [{"kind": "next_phase", "from": 1, "to": 1, "target": "final"}], matches_per_team=3, schedule="single_round_robin")
    pairs = [(1, 2), (3, 4), (1, 3), (2, 4), (2, 3), (4, 1)]
    results = {0: (1, 1), 1: (0, 0), 2: (1, 0), 3: (0, 0), 4: (1, 0)}  # 1 has 4 points, 2 has 5 and 4 has 2
    table = sc.evaluate(coded(rules), fixtures(pairs, results), at=AT, focus=[6])["tables"][0]
    side = table["matches"]["6"]["away"]["objetivos"][0]
    assert side["con_los_demas"]["empate"] == {"puntos": 5, "detras": 1, "sin_pasarlo": 0, "seguro": False, "rivales": []}
    content = content_of(table, 6, 4, 1, 3)
    aim = service.open_aims(content, "away")[0][1]
    objective = service._objective("next", aim, side, {}, {})
    assert objective is not None and [r.state for r in objective.results] == ["in", "level", "out"]
    assert sides_of(table, 6, 4, 1, calendar=3) == (None, None), "no match of the others decides: there is no table"


def test_every_objective_with_words_has_its_code_and_nothing_reads_as_a_likelihood() -> None:
    assert set(service.CODES) == set(sw.STAKE_WORDS) and set(service.PHASES) == {t for t in sw.TARGET_WORDS if t is not None}
    for words in sw.STAKE_WORDS:
        for target in sw.TARGET_WORDS:
            es, en = sw.objective(words, target) or ("", "")
            assert es and en and "{t}" not in es + en
            for lang, text in (("es", es), ("en", en)):
                assert not un.FORBIDDEN[lang].search(un.fold(text)), text
    assert sw.objective("europe", None) is None and sw.objective("next", "moon") is None


def test_the_criteria_are_those_of_the_format_tab() -> None:
    rules, _fx = last_round()
    assert service.ties_of(rules, "season.league") == (["goal_difference", "goals_for", "lots"], [])
    assert service.ties_of(rules, "season.other:Group A") == ([], [])
