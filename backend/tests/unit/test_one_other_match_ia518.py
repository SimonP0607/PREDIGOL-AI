"""IA-518 (the owner's second axis, 5.1: «Cuando corresponda, también debe calcular combinaciones de resultados de partidos simultáneos»
… «Ambos conservan opciones de alcanzar la final, pero necesitan combinar su resultado con lo que ocurra en el otro partido del grupo»):
A TEAM'S LAST MATCH AND THE ONE OTHER THAT DECIDES WITH IT. The engine finds, for each result of a team's last match of its table, the one
other match that then settles its place whatever the rest give (``scenarios.with_one_other_match``, held here to every way the matches
left can end); the reading carries it, the block keeps it for each objective, the story tells one claim of it and the code writes it:
«Bucaramanga necesita ganar y que Junior no gane a Tolima para clasificarse para la final.» And the place of a side in a table the
provider gives none of - the tables PrediGol computes (IA-514) - is the engine's. Pure: no database, no model."""

from __future__ import annotations

import itertools
import random
from datetime import timedelta
from typing import Any

from fbi.ai import match_stakes as ms
from fbi.api.services import story
from fbi.competitions import scenario_replay as rp
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.narrative import job as un

from .test_match_stakes_ia517 import HOME, aim, block_of, side
from .test_scenarios_v2_ia082 import AT, board, coded, fixtures, make_rules
from .test_user_narrative import inp

AWAY = "Visitante"
FINAL = "la final"
GAINS = {"home": (3, 0), "draw": (1, 1), "away": (0, 3)}


# ── the engine: the one other match that settles a place ────────────────────────────────────────────────────────


def by_hand(points: dict[int, int], pending: list[tuple[int, int]], team: int, n: int
            ) -> tuple[tuple[int, int], dict[str, str]] | None:
    """Every way ALL the matches left can end, for a team with none left: the match each of whose results gives one and the same answer
    whatever the rest give - in, out, or level on points for the place - and not the same for the three; None unless there is exactly
    one."""
    fates: dict[tuple[str, ...], str] = {}
    for combo in itertools.product(sc.OUTCOMES, repeat=len(pending)):
        end = dict(points)
        for (h, a), outcome in zip(pending, combo, strict=True):
            end[h] += GAINS[outcome][0]
            end[a] += GAINS[outcome][1]
        level = sum(1 for u in end if u != team and end[u] >= end[team])
        above = sum(1 for u in end if u != team and end[u] > end[team])
        fates[combo] = "dentro" if level <= n - 1 else "fuera" if above >= n else "igualado"
    found: list[tuple[tuple[int, int], dict[str, str]]] = []
    for k, match in enumerate(pending):
        gives = {o: {fate for combo, fate in fates.items() if combo[k] == o} for o in sc.OUTCOMES}
        if all(len(v) == 1 for v in gives.values()) and len({next(iter(v)) for v in gives.values()}) > 1:
            found.append((match, {str(o): next(iter(gives[o])) for o in sc.OUTCOMES}))
    return found[0] if len(found) == 1 else None


def test_the_one_match_that_settles_a_place_is_what_every_way_the_matches_can_end_says() -> None:
    rng = random.Random(518)
    seen = {"one": 0, "none": 0, "level": 0}
    for _ in range(600):
        teams = list(range(1, rng.choice((4, 5, 6, 7)) + 1))
        points = {t: rng.randint(0, 7) for t in teams}
        team = rng.choice(teams)
        pairs = [(h, a) for h, a in itertools.combinations(teams, 2) if team not in (h, a)]
        pending = rng.sample(pairs, rng.randint(1, min(sc.SWING_LIMIT, len(pairs))))
        b = board(points, pending)
        for n in range(1, len(teams)):
            got = sc.settled_by_one_match(b, team, n)
            assert got == by_hand(points, pending, team, n), (points, pending, team, n)
            seen["none" if got is None else "one"] += 1
            seen["level"] += got is not None and "igualado" in got[1].values()
    assert all(seen.values()), seen


def test_the_matches_that_cannot_move_a_team_are_rightly_left_out() -> None:
    """Up to nine matches left, more than are counted one by one: the engine looks only at the matches of the clubs that can still end
    level with the team or above it. Held to every way ALL of them can end."""
    rng = random.Random(5180)
    seen = {"one": 0, "none": 0, "too_many": 0}
    for _ in range(40):
        teams = list(range(1, rng.choice((7, 8, 9)) + 1))
        points = {t: rng.choice((0, 1, 2, 3, 12, 13, 14, 15, 16, 30)) for t in teams}
        team = rng.choice(teams)
        pairs = [(h, a) for h, a in itertools.combinations(teams, 2) if team not in (h, a)]
        pending = rng.sample(pairs, rng.randint(sc.SWING_LIMIT + 1, 8))
        left = {u: sum(1 for m in pending if u in m) for u in teams}
        swing = {u for u in teams if u != team and left[u] and points[u] <= points[team] <= points[u] + 3 * left[u]}
        live = [m for m in pending if m[0] in swing or m[1] in swing]
        b = board(points, pending)
        for n in range(1, len(teams)):
            got = sc.settled_by_one_match(b, team, n)
            if len(live) > sc.SWING_LIMIT:
                assert got is None, (points, pending, team, n)
                seen["too_many"] += 1
                continue
            assert got == by_hand(points, pending, team, n), (points, pending, team, n)
            seen["none" if got is None else "one"] += 1
    assert all(seen.values()), seen


def test_the_last_round_of_a_group_by_hand() -> None:
    """The owner's example: the last round of a group of four whose winner plays the final. 2 (8 points) receives 3 (9); 1 (9)
    receives 4 (1)."""
    b = board({1: 9, 2: 8, 3: 9, 4: 1}, [(2, 3), (1, 4)])
    # the home side wins and reaches 11 (its guest stays on 9): 1 must not win (12); with a draw the guest is on 10, above its 9
    assert sc.with_one_other_match([b], (2, 3), 2, 1) == {
        "victoria": ((1, 4), {"home": "fuera", "draw": "dentro", "away": "dentro"}), "empate": None, "derrota": None}
    # the guest wins and reaches 12: level with 1 if 1 wins too; with a draw (10) it needs 1 to lose, and 1's draw leaves them level
    assert sc.with_one_other_match([b], (2, 3), 3, 1) == {
        "victoria": ((1, 4), {"home": "igualado", "draw": "dentro", "away": "dentro"}),
        "empate": ((1, 4), {"home": "fuera", "draw": "igualado", "away": "dentro"}), "derrota": None}
    # 1, in the other match: its win (12) is matched only by a win of 3; its draw (10) by a draw of 2 v 3 (3 on 10), and any winner of
    # that match goes above; with a defeat somebody is always above
    assert sc.with_one_other_match([b], (1, 4), 1, 1) == {
        "victoria": ((2, 3), {"home": "dentro", "draw": "dentro", "away": "igualado"}),
        "empate": ((2, 3), {"home": "fuera", "draw": "igualado", "away": "fuera"}), "derrota": None}
    # the last has nothing to reach: no match settles what is already settled
    assert sc.with_one_other_match([b], (1, 4), 4, 1) is None


def test_a_title_on_the_last_day_of_a_league() -> None:
    """Twenty clubs and ten matches left: for the second, two points behind, ONE of the other nine matters."""
    points = {1: 81, 2: 79, 3: 70, **{t: 60 - t for t in range(4, 21)}}
    pending = [(2, 4), (1, 5), (3, 6), *((t, t + 7) for t in range(7, 14))]
    b = board(points, pending)
    got = sc.with_one_other_match([b], (2, 4), 2, 1)
    assert got is not None and got["victoria"] == ((1, 5), {"home": "fuera", "draw": "igualado", "away": "dentro"})
    assert got["empate"] is None and got["derrota"] is None, "with a draw the leader is out of reach whatever it does"
    # one point behind: its win and the leader's draw leave it above; its draw and the leader's defeat, level on points
    got = sc.with_one_other_match([board({**points, 2: 80}, pending)], (2, 4), 2, 1)
    assert got == {"victoria": ((1, 5), {"home": "fuera", "draw": "dentro", "away": "dentro"}),
                   "empate": ((1, 5), {"home": "fuera", "draw": "fuera", "away": "igualado"}), "derrota": None}
    # a third club that a win would leave level with: two matches have a say, and no ONE of them is told
    assert sc.with_one_other_match([board({**points, 2: 80, 3: 80}, pending)], (2, 4), 2, 1) is None


def test_nothing_is_said_of_a_match_that_is_not_the_teams_last_or_of_a_calendar_that_is_not_whole() -> None:
    b = board({1: 9, 2: 8, 3: 9, 4: 1}, [(2, 3), (1, 4)])
    assert sc.with_one_other_match([b], (2, 3), 1, 1) is None, "not its match"
    two_left = board({1: 9, 2: 8, 3: 9, 4: 1}, [(2, 3), (1, 4), (2, 4)])
    assert sc.with_one_other_match([two_left], (2, 3), 2, 1) is None, "it has another match after this one"
    # the guest's win (12) is out of the home side's reach whatever its other match gives, and 1's match alone has a say; its draw
    # (10) is within reach of both: two matches have a say, and no ONE of them is told
    assert sc.with_one_other_match([two_left], (2, 3), 3, 1) == {
        "victoria": ((1, 4), {"home": "igualado", "draw": "dentro", "away": "dentro"}), "empate": None, "derrota": None}
    missing = board({1: 9, 2: 8, 3: 9, 4: 1}, [(2, 3), (1, 4)], {1: 1})
    assert sc.with_one_other_match([missing], (2, 3), 2, 1) is None, "a match of 1's is not on the calendar"
    assert sc.with_one_other_match([board({1: 9, 2: 8, 3: 9, 4: 1}, [(2, 3)], {2: 1})], (2, 3), 2, 1) is None
    # the provider's points differ from ours: said only when the two versions give the same
    theirs = board({1: 10, 2: 8, 3: 9, 4: 1}, [(2, 3), (1, 4)])
    assert sc.with_one_other_match([b, b], (2, 3), 2, 1) is not None
    assert sc.with_one_other_match([b, theirs], (2, 3), 2, 1) is None
    # more matches with a say than are counted one by one
    many = board(dict.fromkeys(range(1, 15), 10), [(1, 2), *((t, t + 6) for t in range(3, 9))])
    assert len(many.pending) - 1 > sc.SWING_LIMIT and sc.with_one_other_match([many], (1, 2), 1, 1) is None


# ── the reading ──────────────────────────────────────────────────────────────────────────────────────────

ZONES = [{"kind": "next_phase", "from": 1, "to": 1, "target": "Final"}]


def last_round() -> tuple[Any, list[sc.Fixture]]:
    """A group of four, twice against each other, five rounds played: 1 and 3 have 9 points (1 the better goal difference), 2 has 8 and
    4 has 1; 2 v 3 and 1 v 4 are left, and the winner of the group plays the final."""
    rules = make_rules(4, ZONES, matches_per_team=6)
    pairs = [(1, 2), (3, 4), (1, 3), (4, 2), (2, 1), (4, 3), (3, 1), (2, 4), (4, 1), (3, 2), (2, 3), (1, 4)]
    results = {0: (1, 1), 1: (1, 0), 2: (1, 0), 3: (0, 1), 4: (1, 1), 5: (0, 1), 6: (0, 1), 7: (1, 0), 8: (1, 1), 9: (1, 0)}
    return rules, fixtures(pairs, results)


def test_a_reading_carries_the_one_other_match_of_each_sides_last_one() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[11, 12])["tables"][0]
    assert {r["team"]: (r["puesto"], r["puntos"], r["jugados"], r["partidos_restantes"]) for r in table["teams"]} == {
        1: (1, 9, 5, 1), 3: (2, 9, 5, 1), 2: (3, 8, 5, 1), 4: (4, 1, 5, 1)}
    assert not any(r["puesto_compartido"] for r in table["teams"]), "1 and 3 are level on points, and the goal difference orders them"
    # the six clubs of a table with two blocks of identical records share their places: no place of them is told
    level = split_table()
    assert all(r["puesto_compartido"] for r in level["teams"]) and {r["puesto"] for r in level["teams"]} == {1, 4}
    home, away = (table["matches"]["11"][s]["objetivos"][0] for s in ("home", "away"))
    other = {"fixture": 12, "home": 1, "away": 4}
    assert home["con_otro_partido"] == {"victoria": {**other, "si": {"home": "fuera", "draw": "dentro", "away": "dentro"}},
                                        "empate": None, "derrota": None}
    assert [home[k]["estado"] for k in ("victoria", "empate", "derrota")] == ["abierto", "descartado", "descartado"]
    assert away["con_otro_partido"]["victoria"] == {**other, "si": {"home": "igualado", "draw": "dentro", "away": "dentro"}}
    assert away["con_otro_partido"]["empate"] == {**other, "si": {"home": "fuera", "draw": "igualado", "away": "dentro"}}
    first = table["matches"]["12"]["home"]["objetivos"][0]
    assert first["con_otro_partido"] == {
        "victoria": {"fixture": 11, "home": 2, "away": 3, "si": {"home": "dentro", "draw": "dentro", "away": "igualado"}},
        "empate": {"fixture": 11, "home": 2, "away": 3, "si": {"home": "fuera", "draw": "igualado", "away": "fuera"}}, "derrota": None}
    assert table["matches"]["12"]["away"]["objetivos"][0]["con_otro_partido"] is None
    # a place that depends on something outside the table: never
    conditional = make_rules(4, [{**ZONES[0], "conditional": True}], matches_per_team=6)
    table = sc.evaluate(coded(conditional), fx, at=AT, focus=[11])["tables"][0]
    assert table["matches"]["11"]["home"]["objetivos"][0]["con_otro_partido"] is None
    assert store.READING >= 3, "a reading with a new shape: the first run writes every live season again"


# ── the block and what is told ───────────────────────────────────────────────────────────────────────────────

NAMES = {"1": "Junior", "4": "Deportes Tolima", "2": HOME, "3": AWAY}


def test_the_block_keeps_the_other_match_of_each_objective_and_names_its_sides() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[11, 12])["tables"][0]
    got = block_of(table, 11, 2, 3)
    assert got is not None and got["group"] is None
    assert (got["home"]["place"], got["home"]["played"], got["home"]["left"]) == (3, 5, 1)
    assert got["home"]["aims"][0]["combo"] == {
        "win": {"fixture": 12, "home": 1, "away": 4, "if": {"home": "fuera", "draw": "dentro", "away": "dentro"}}, "draw": None, "loss": None}
    assert ms.other_teams(got) == [1, 4]
    assert ms.other_teams(block_of(table, 12, 1, 4) or {}) == [2, 3]
    # a reading of before, or one whose rows are not whole: no other match
    old = {**table["matches"]["11"]["home"]["objetivos"][0]}
    row = next(r for r in table["teams"] if r["team"] == 2)
    del old["con_otro_partido"]
    assert ms.aims_of({"objetivos": [old]}, row)[0]["combo"] is None
    for broken in ({"victoria": {"fixture": 12, "home": 1, "away": 4, "si": {"home": "fuera", "draw": "dentro"}}},
                   {"victoria": {"fixture": 12, "home": 1, "si": {"home": "fuera", "draw": "dentro", "away": "dentro"}}},
                   {"victoria": {"fixture": 12, "home": 1, "away": 4, "si": {"home": "fuera", "draw": "dentro", "away": "quizá"}}},
                   {"victoria": "x"}, {"victoria": None, "empate": None, "derrota": None}):
        assert ms.aims_of({"objetivos": [{**old, "con_otro_partido": broken}]}, row)[0]["combo"] is None


def other(result: str, gives: tuple[str, ...], home: int = 1, away: int = 4) -> dict[str, Any]:
    """An objective's combo: with ``result`` of the side's, what the home win, the draw and the away win of ``home`` v ``away`` give."""
    row = {"fixture": 12, "home": home, "away": away, "if": dict(zip(ms.OTHER, gives, strict=True))}
    return {"win": None, "draw": None, "loss": None, result: row}


def told(home: dict[str, Any] | None = None, away: dict[str, Any] | None = None, *, pending: int = 2, lang: str = "es",
         names: dict[str, str] | None = None) -> list[str]:
    """The sentences the code writes of a block with these sides, through the story."""
    block: dict[str, Any] = {"version": ms.VERSION, "basis": ms.BASIS, "reading": 1, "computed_at": AT.isoformat(), "table": "season.league",
                             "group": None, "pending": pending, "calendar": "fixed", "names": NAMES if names is None else names}
    for name, mine in (("home", home), ("away", away)):
        if mine is not None:
            block[name] = mine
    facts = story.stakes_facts({"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "match_stakes": block})
    assert len({f.ref for f in facts}) == len(facts)
    out = un.stakes_told(inp(home=HOME, away=AWAY, facts=tuple(facts)))
    assert [x["refs"] for x in out["es"]] == [x["refs"] for x in out["en"]] and all(x["by"] == un.BY_CODE for x in out["es"] + out["en"])
    return [str(x["text"]) for x in out[lang]]


def final(**changes: Any) -> dict[str, Any]:
    """The objective of a group whose winner plays the final, and whoever is not it is out."""
    return {**aim(within=1, target="final", out=True), **changes}


def test_it_needs_a_win_and_a_result_of_the_other_match() -> None:
    needs = final(draw="descartado", loss="descartado", hands="de_otros", combo=other("win", ("fuera", "dentro", "dentro")))
    assert told(side(needs)) == [f"{HOME} necesita ganar y que Junior no gane a Deportes Tolima para clasificarse para {FINAL}."]
    assert told(side(needs), lang="en") == [f"{HOME} needs a win and for Junior not to beat Deportes Tolima to go through to the final."]
    # it says what «it needs a win: with a draw or a defeat it is out» and «even with a win it needs other results» said, and more
    assert [c["type"] for c in ms.claims(side(needs), 2)] == ["combo"]
    assert [c["type"] for c in ms.claims(side({**needs, "combo": None}), 2)] == ["fail", "hands"]
    # each result of the other match, in words
    for gives, es, en in (
            (("dentro", "fuera", "fuera"), "Junior gane a Deportes Tolima", "Junior to beat Deportes Tolima"),
            (("fuera", "fuera", "dentro"), "Deportes Tolima gane a Junior", "Deportes Tolima to beat Junior"),
            (("fuera", "dentro", "fuera"), "Junior y Deportes Tolima empaten", "Junior and Deportes Tolima to draw"),
            (("dentro", "dentro", "fuera"), "Deportes Tolima no gane a Junior", "Deportes Tolima not to beat Junior"),
            (("dentro", "fuera", "dentro"), "Junior y Deportes Tolima no empaten", "Junior and Deportes Tolima not to draw")):
        mine = side({**needs, "combo": other("win", gives)})
        assert told(mine) == [f"{HOME} necesita ganar y que {es} para clasificarse para {FINAL}."]
        assert told(mine, lang="en") == [f"{HOME} needs a win and for {en} to go through to the final."]


def test_a_result_that_would_leave_it_level_on_points_is_said_and_left_to_the_regulation() -> None:
    level = final(draw="descartado", loss="descartado", combo=other("win", ("fuera", "igualado", "dentro")))
    assert told(side(level)) == [
        f"{HOME} necesita ganar y que Deportes Tolima gane a Junior para clasificarse para {FINAL}; si Junior y Deportes Tolima empatan, "
        "terminaría igualado a puntos y decidirían los criterios de desempate."]
    assert told(side(level), lang="en") == [
        f"{HOME} needs a win and for Deportes Tolima to beat Junior to go through to the final; if Junior and Deportes Tolima draw, "
        "it would finish level on points and the tie-breakers would decide."]
    # level with two of its results
    twice = final(draw="descartado", loss="descartado", combo=other("win", ("igualado", "igualado", "dentro")))
    assert told(side(twice)) == [
        f"{HOME} necesita ganar y que Deportes Tolima gane a Junior para clasificarse para {FINAL}; si Deportes Tolima no gana a Junior, "
        "terminaría igualado a puntos y decidirían los criterios de desempate."]
    # a win that reaches the place with no result of the other match - level at best - is not told as a combination
    never = final(draw="descartado", loss="descartado", hands="de_otros", combo=other("win", ("fuera", "igualado", "igualado")))
    assert told(side(never)) == [f"{HOME} necesita ganar: con un empate o una derrota queda eliminado.",
                                 f"Aun ganando, {HOME} necesita otros resultados para clasificarse para {FINAL}."]


def test_a_win_that_needs_help_when_a_draw_may_be_enough_too() -> None:
    may = final(loss="descartado", combo=other("win", ("fuera", "dentro", "dentro")))
    assert told(side(may)) == [f"Si gana, {HOME} se clasifica para {FINAL} siempre que Junior no gane a Deportes Tolima.",
                               f"Si pierde, {HOME} queda eliminado."]
    assert told(side(may), lang="en") == [f"With a win, {HOME} goes through to the final provided that Junior does not beat Deportes Tolima.",
                                          f"With a defeat, {HOME} is out."]
    title = side({**aim("champion", 1), "combo": other("win", ("fuera", "dentro", "dentro"))})
    assert told(title, pending=10) == [f"Si gana, {HOME} se lleva el título siempre que Junior no gane a Deportes Tolima."]
    down = side({**aim("relegation", 17, sense="evitar", draw="descartado", loss="descartado"),
                 "combo": other("win", ("dentro", "fuera", "fuera"))})
    assert told(down, pending=10) == [f"{HOME} necesita ganar y que Junior gane a Deportes Tolima para evitar el descenso."]


def test_a_draw_or_even_a_defeat_with_a_result_of_the_other_match() -> None:
    # the win is enough on its own, and a draw with a result of the other match
    drawn = final(win="conseguido", loss="descartado", combo=other("draw", ("fuera", "dentro", "igualado"), 2, 3))
    assert told(side(drawn), names={"2": "Santa Fe", "3": "Once Caldas"}) == [
        f"Si gana, {HOME} se clasifica para {FINAL}, pase lo que pase en el otro partido; si pierde, queda eliminado.",
        f"Con un empate, {HOME} se clasifica para {FINAL} si Santa Fe y Once Caldas empatan; si Once Caldas gana a Santa Fe, terminaría "
        "igualado a puntos y decidirían los criterios de desempate."]
    # a draw is enough on its own, and even a defeat with a result of the other match
    lost = final(win="conseguido", draw="conseguido", combo=other("loss", ("dentro", "dentro", "fuera")))
    assert told(side(lost)) == [
        f"A {HOME} le basta un empate para clasificarse para {FINAL}, pase lo que pase en el otro partido.",
        f"Aun perdiendo, {HOME} se clasifica para {FINAL} si Deportes Tolima no gana a Junior."]
    assert told(side(lost), lang="en")[1] == f"Even with a defeat, {HOME} goes through to the final if Deportes Tolima does not beat Junior."
    assert told(side(drawn), names={"2": "Santa Fe", "3": "Once Caldas"}, lang="en")[1] == (
        f"With a draw, {HOME} goes through to the final if Santa Fe and Once Caldas draw; if Once Caldas beats Santa Fe, it would finish "
        "level on points and the tie-breakers would decide.")
    # the other match of a draw is not told while the win itself needs help: one thing at a time, the win first
    both = final(combo={**other("win", ("fuera", "dentro", "dentro")), "draw": other("draw", ("fuera", "fuera", "dentro"))["draw"]})
    assert told(side(both)) == [f"Si gana, {HOME} se clasifica para {FINAL} siempre que Junior no gane a Deportes Tolima."]


def test_the_other_match_where_the_next_phase_has_two_lines() -> None:
    """A league phase with a play-off below the direct places: what a result gives ends in an aside of its own, closed before the
    condition."""
    zones = ("eliminated", "next_phase", "playoff_place")
    direct = {**aim(within=8, target="round of 16"), "combo": other("win", ("fuera", "dentro", "dentro"))}
    playoff = aim("playoff_place", 24, now="conseguido", win="conseguido", draw="conseguido", loss="conseguido", out=True)
    assert told(side(direct, playoff, zones=zones), pending=18) == [
        f"{HOME} ya tiene, como mínimo, un puesto en el playoff.",
        f"Si gana, {HOME} se clasifica directamente para los octavos de final, sin pasar por el playoff, siempre que Junior no gane a "
        "Deportes Tolima."]
    assert told(side(direct, playoff, zones=zones), pending=18, lang="en")[1] == (
        f"With a win, {HOME} goes straight through to the round of 16, without the play-off, provided that Junior does not beat "
        "Deportes Tolima.")
    needs = {**direct, "draw": "descartado", "loss": "descartado"}
    assert told(side(needs, playoff, zones=zones), pending=18)[1] == (
        f"{HOME} necesita ganar y que Junior no gane a Deportes Tolima para clasificarse directamente para los octavos de final, sin pasar "
        "por el playoff.")
    # the play-off place itself, with a result of the other match
    low = {**aim("playoff_place", 24, win="conseguido", loss="descartado", out=True), "combo": other("draw", ("dentro", "fuera", "fuera"))}
    assert told(side(aim(within=8, win="descartado", draw="descartado", loss="descartado", now="descartado", target="round of 16"), low,
                     zones=zones), pending=18)[-1] == (
        f"Con un empate, {HOME} tendrá, como mínimo, un puesto en el playoff si Junior gana a Deportes Tolima.")


def test_the_two_sides_of_the_owners_example() -> None:
    """«Ambos conservan opciones de alcanzar la final, pero necesitan combinar su resultado con lo que ocurra en el otro partido del
    grupo»: from the engine to the sentences, the whole way."""
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[11, 12])["tables"][0]
    got = block_of(table, 11, 2, 3)
    assert got is not None
    assert told(got["home"], got["away"]) == [
        f"{HOME} necesita ganar y que Junior no gane a Deportes Tolima para clasificarse para {FINAL}.",
        f"Si gana, {AWAY} se clasifica para {FINAL} siempre que Junior no gane a Deportes Tolima; si Junior gana a Deportes Tolima, "
        "terminaría igualado a puntos y decidirían los criterios de desempate.",
        f"Si pierde, {AWAY} ya no podrá clasificarse para {FINAL}."]
    assert told(got["home"], got["away"], lang="en") == [
        f"{HOME} needs a win and for Junior not to beat Deportes Tolima to go through to the final.",
        f"With a win, {AWAY} goes through to the final provided that Junior does not beat Deportes Tolima; if Junior beats Deportes Tolima, "
        "it would finish level on points and the tie-breakers would decide.",
        f"With a defeat, {AWAY} can no longer go through to the final."]
    first = block_of(table, 12, 1, 4)
    assert first is not None
    assert told(first["home"], first["away"], names={"2": "América de Cali", "3": "Atlético Bucaramanga"}) == [
        f"Si gana, {HOME} se clasifica para {FINAL} siempre que Atlético Bucaramanga no gane a América de Cali; si Atlético Bucaramanga "
        "gana a América de Cali, terminaría igualado a puntos y decidirían los criterios de desempate.",
        f"Si pierde, {HOME} ya no podrá clasificarse para {FINAL}.",
        f"{AWAY} ya no puede clasificarse para {FINAL}."]


def test_without_the_names_of_the_other_match_what_was_told_before_is_told() -> None:
    needs = final(draw="descartado", loss="descartado", hands="de_otros", combo=other("win", ("fuera", "dentro", "dentro")))
    before = [f"{HOME} necesita ganar: con un empate o una derrota queda eliminado.",
              f"Aun ganando, {HOME} necesita otros resultados para clasificarse para {FINAL}."]
    assert told(side(needs), names={}) == before
    assert told(side(needs), names={"1": "Junior"}) == before
    assert told(side(needs), names={"1": "Junior", "4": ""}) == before


def test_no_sentence_of_the_other_match_has_a_word_the_chronicle_may_not_use() -> None:
    texts: list[tuple[str, str]] = []
    for gives in itertools.product(ms.FATES, repeat=3):
        cases: tuple[tuple[str, dict[str, Any]], ...] = (
            ("win", {"draw": "descartado", "loss": "descartado"}), ("win", {}), ("draw", {"win": "conseguido"}),
            ("loss", {"win": "conseguido", "draw": "conseguido"}))
        for result, more in cases:
            for kind, within, sense in (("next_phase", 1, "lograr"), ("champion", 1, "lograr"), ("promotion", 2, "lograr"),
                                        ("relegation", 17, "evitar")):
                mine = side({**aim(kind, within, sense=sense, **more), "combo": other(result, gives)})
                texts += [(lang, text) for lang in ("es", "en") for text in told(mine, lang=lang)]
    assert len(texts) > 300 and sum("siempre que" in text or "y que" in text for _, text in texts) > 50
    for lang, text in texts:
        assert not un.FORBIDDEN[lang].search(un.fold(text)), text
        assert text.endswith(".") and "  " not in text and "None" not in text, text


# ── the place of a side in a table the provider gives none of ───────────────────────────────────────────────────────


def content(**block: Any) -> dict[str, Any]:
    base = {"table": "season.league", "group": None, "pending": 2, "calendar": "fixed", "names": {},
            "home": {"team": 2, "place": 2, "place_shared": False, "played": 5, "left": 1, "zones": ["next_phase"], "aims": []},
            "away": {"team": 3, "place": 3, "place_shared": False, "played": 5, "left": 1, "zones": ["next_phase"], "aims": []}}
    return {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "match_stakes": {**base, **block}}


def table_of(c: dict[str, Any], lang: str = "es") -> list[str]:
    facts = story.rank_facts(c)
    assert all(f.code == story.RANK_CODE for f in facts)
    out = un.table_told(inp(home=HOME, away=AWAY, facts=tuple(facts)))
    return [str(x["text"]) for x in out[lang]]


def test_a_side_with_no_table_of_the_providers_has_its_place_in_the_table_the_engine_ranks() -> None:
    assert [(f.ref, f.params["rank"], f.params["group"]) for f in story.rank_facts(content())] == [
        ("P:match_stakes.home.place", 2, False), ("P:match_stakes.away.place", 3, False)]
    # IA-632: two positions told alone are one sentence
    assert table_of(content()) == [f"En la tabla, {HOME} es 2.º y {AWAY} es 3.º."]
    assert table_of(content(group="Group B")) == [f"En su grupo, {HOME} es 2.º y {AWAY} es 3.º."]
    assert table_of(content(group="Group B"), "en") == [f"In their group, {HOME} is 2nd and {AWAY} is 3rd."]
    assert table_of(content(group="Eastern Conference")) == [f"En la tabla, {HOME} es 2.º y {AWAY} es 3.º."]
    alone = content(group="Group B")
    alone["match_stakes"]["away"]["place"] = None
    assert table_of(alone) == [f"{HOME} es 2.º en su grupo."] and table_of(alone, "en") == [f"{HOME} is 2nd in its group."]
    # never of a side that has not played a match of it, nor without a place
    fresh = content()
    fresh["match_stakes"]["home"]["played"] = 0
    fresh["match_stakes"]["away"]["place"] = None
    assert story.rank_facts(fresh) == []
    # nor of a side level with another after every criterion: the place is of the two (and a block that does not say is not trusted)
    level = content()
    level["match_stakes"]["home"]["place_shared"] = True
    del level["match_stakes"]["away"]["place_shared"]
    assert story.rank_facts(level) == []
    # the provider's table, when there is one, is the one told: the engine's place is for the sides that have none
    given = content()
    given["standings"] = {"home": {"rank": 1, "points": 9, "played": 5}}
    given["stakes"] = {"home": {"rank": 1}}
    assert [f.ref for f in story.rank_facts(given)] == ["P:stakes.home.rank", "P:match_stakes.away.place"]
    # a block keeps the place of a side that has no objective to tell
    _, fx = last_round()
    table = sc.evaluate(coded(make_rules(4, [{**ZONES[0], "conditional": True}], matches_per_team=6)), fx, at=AT, focus=[11])["tables"][0]
    got = block_of(table, 11, 2, 3)
    assert got is not None and got["home"]["aims"] == [] and (got["home"]["place"], got["home"]["played"]) == (3, 5)
    assert story.stakes_facts({"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "match_stakes": got}) == []


# ── a league that splits ────────────────────────────────────────────────────────────────────────────────────────────


def split_table(upper: str = "Meistergruppe", lower: str | None = "Qualifikationsgruppe") -> dict[str, Any]:
    """Six clubs, twice against each other, nine of ten rounds played: 1, 2 and 3 have 15 points and 4, 5 and 6 have 12, and the
    last round is 5 v 1, 4 v 2 and 6 v 3. The first three go to one group and - unless ``lower`` is None - the other three to another."""
    zones = [{"kind": "next_phase", "from": 1, "to": 3, "target": upper}]
    if lower is not None:
        zones.append({"kind": "next_phase", "from": 4, "to": 6, "target": lower})
    rules = make_rules(6, zones, matches_per_team=10)
    rounds = [[(1, 6), (2, 5), (3, 4)], [(6, 2), (5, 3), (4, 1)], [(2, 1), (3, 6), (4, 5)], [(1, 3), (6, 4), (5, 2)], [(1, 5), (2, 4), (3, 6)],
              [(6, 1), (5, 2), (4, 3)], [(2, 6), (3, 5), (1, 4)], [(1, 2), (6, 3), (5, 4)], [(3, 1), (4, 6), (2, 5)], [(5, 1), (4, 2), (6, 3)]]
    pairs = [m for r in rounds for m in r]
    return sc.evaluate(coded(rules), fixtures(pairs, dict.fromkeys(range(27), (1, 0))), at=AT, focus=[28, 29, 30])["tables"][0]


def test_a_reading_carries_every_line_of_its_table() -> None:
    table = split_table()
    assert table["zones"] == [{"zona": "next_phase", "puestos": [1, 3], "destino": "Meistergruppe", "condicional": False},
                              {"zona": "next_phase", "puestos": [4, 6], "destino": "Qualifikationsgruppe", "condicional": False}]
    # the engine keeps ONE objective of them: the lower line is a place nobody can miss
    assert {o["terminar_entre_los"] for row in table["teams"] for o in row["objetivos"]} == {3}
    assert ms.splits(table["zones"]) and not ms.splits(table["zones"][:1]) and not ms.splits(None)
    assert not ms.splits([table["zones"][0], {**table["zones"][1], "condicional": True}])
    assert not ms.splits([table["zones"][0], {**table["zones"][1], "zona": "eliminated"}])


def test_a_league_that_splits_is_told_by_its_group_for_the_title_and_by_nothing_else() -> None:
    upper = aim(within=3, target="Meistergruppe")
    done = {**upper, "now": "conseguido", "win": "conseguido", "draw": "conseguido", "loss": "conseguido"}
    gone = {**upper, "now": "descartado", "win": "descartado", "draw": "descartado", "loss": "descartado"}
    assert told({**side(done), "split": True}) == [f"{HOME} ya está clasificado para el grupo por el título."]
    assert told({**side(done), "split": True}, lang="en") == [f"{HOME} has already qualified for the championship group."]
    # «it can no longer reach the next phase» would be false of a club that plays it in the other group: its own words, or none
    assert told({**side(gone), "split": True}) == [f"{HOME} ya no puede clasificarse para el grupo por el título."]
    assert told({**side({**upper, "win": "conseguido"}), "split": True}, pending=9) == [
        f"Si gana, {HOME} se clasifica para el grupo por el título, pase lo que pase en los demás partidos."]
    # an upper group the rulebook does not name as the one for the title (a promotion round, «play-off»): nothing
    for target in ("Oprykningsspil", "play-off", None):
        other_group = {**done, "target": target}
        assert told({**side(other_group), "split": True}) == [], target
        assert told({**side({**gone, "target": target}), "split": True}) == [], target
    # only the first line: the second group of a league that splits in three has no words
    second = {**aim(within=4, target="Conference League group (final places 5-8)"), "now": "conseguido"}
    three = {**side({**done, "within": 2, "target": "Championship group (final places 1-4)"}, second), "split": True}
    assert told(three) == [f"{HOME} ya está clasificado para el grupo por el título."]
    # a table that is not known to split is not told as one: the name alone does not say it
    assert told(side(done)) == []
    # and the title, the promotion and the relegation of a table that splits are told as in any other
    champion = {**side(aim("champion", 1, now="conseguido"), zones=("champion", "next_phase")), "split": True}
    assert told(champion) == [f"{HOME} ya tiene el título."]


def test_the_block_of_a_table_that_splits_says_so() -> None:
    table = split_table()
    got = block_of(table, 28, 5, 1)
    assert got is not None and got["home"]["split"] is True and got["away"]["split"] is True
    names = {"home": {"name": HOME}, "away": {"name": AWAY}}
    texts = [str(x["text"]) for x in un.stakes_told(inp(home=HOME, away=AWAY, facts=tuple(
        story.stakes_facts({"fixture": names, "match_stakes": {**got, "names": {}}}))))["es"]]
    assert texts and all("grupo por el título" in text and "siguiente fase" not in text for text in texts), texts
    # the same table with an upper group that is not named as the one for the title: nothing is told of it
    other_table = split_table(upper="Oprykningsspil")
    got = block_of(other_table, 28, 5, 1)
    assert got is not None and story.stakes_facts({"fixture": names, "match_stakes": {**got, "names": {}}}) == []
    # and with one line only - the others are out, or simply not written - it is the next phase of the competition
    single = split_table(upper="quarter-finals", lower=None)
    got = block_of(single, 28, 5, 1)
    assert got is not None and got["home"]["split"] is False
    texts = [str(x["text"]) for x in un.stakes_told(inp(home=HOME, away=AWAY, facts=tuple(
        story.stakes_facts({"fixture": names, "match_stakes": {**got, "names": {}}}))))["es"]]
    assert texts and all("los cuartos de final" in text for text in texts), texts


def test_the_phases_a_line_leads_to_that_are_named() -> None:
    for target, es in (("Round of 32", "los dieciseisavos de final"), ("Fase II - Octavos de final", "los octavos de final"),
                       ("semifinales", "las semifinales"), ("Quarterfinals", "los cuartos de final")):
        done = {**aim(within=2, target=target), "now": "conseguido"}
        assert told(side(done)) == [f"{HOME} ya está clasificado para {es}."], target


# ── the last match of both sides, by the engine ─────────────────────────────────────────────────────────────────────────────


def last_of(c: dict[str, Any], lang: str = "es") -> str | None:
    facts = story.last_facts(c)
    assert all(f.code == story.LAST_CODE for f in facts)
    out = un.last_told(inp(home=HOME, away=AWAY, facts=tuple(facts)))
    return None if out is None else str(out[lang]["text"])


def test_the_last_match_of_both_sides_is_told_from_the_engine_where_the_providers_table_does_not_say_it() -> None:
    assert [f.ref for f in story.last_facts(content())] == ["P:match_stakes.home.left", "P:match_stakes.away.left"]
    assert last_of(content()) == "Es el último partido de los dos equipos en esta fase del torneo."
    assert last_of(content(group="Group B")) == "Es el último partido de los dos equipos en su grupo."
    assert last_of(content(group="Group B"), "en") == "It is both sides' last match of their group."
    assert last_of(content(), "en") == "It is both sides' last match of this phase of the competition."
    # both sides or none; never before a side has played a match of it
    two = content()
    two["match_stakes"]["away"]["left"] = 2
    assert last_of(two) is None
    fresh = content()
    fresh["match_stakes"]["home"]["played"] = 0
    assert last_of(fresh) is None
    # a calendar nobody can vouch for: only when the packet's own check knows the stage whole
    listed = content(calendar="listed")
    assert last_of(listed) is None
    listed["table_games"] = {"home": {"matches": 6}, "away": {"matches": 6}}
    assert last_of(listed) == "Es el último partido de los dos equipos en esta fase del torneo."
    assert last_of(content(calendar="schedule")) is not None
    # the words of the stage, when its label has them
    named = content()
    named["fixture"]["round"] = "Regular Season - 30"
    assert last_of(named) == "Es el último partido de los dos equipos en la fase regular."
    named["fixture"]["round"] = "Clausura - Quadrangular - 6"
    assert last_of(named) == "Es el último partido de los dos equipos en esta fase del torneo."
    named["match_stakes"]["group"] = "Group A"
    assert last_of(named) == "Es el último partido de los dos equipos en su grupo."
    # the provider's «Group Stage» of a phase that is one table by its rules (the QSL Cup's first stage) is no «fase de grupos»
    named["fixture"]["round"] = "Group Stage - 5"
    assert last_of(named) == "Es el último partido de los dos equipos en la fase de grupos."
    named["match_stakes"]["group"] = None
    assert last_of(named) == "Es el último partido de los dos equipos en esta fase del torneo."
    # the provider's table counts another number of matches left for a side: nothing is said
    apart = content()
    apart["stakes"] = {"home": {"remaining": 2}}
    assert last_of(apart) is None
    # and when the provider's table says it with the words of its stage, those are the ones told
    given = content()
    given["fixture"]["round"] = "Group B - 6"
    given["stakes"] = {side_: {"remaining": 1, "settled": False, "rank": 2} for side_ in ("home", "away")}
    given["standings"] = {side_: {"rank": 2, "points": 8, "played": 5} for side_ in ("home", "away")}
    assert [f.ref for f in story.last_facts(given)] == ["P:stakes.home.remaining", "P:stakes.away.remaining"]
    assert last_of(given) == "Es el último partido de los dos equipos en la fase de grupos."


# ── the closing test: a season replayed ─────────────────────────────────────────────────────────────────────────


def test_a_replayed_season_holds_what_was_said_of_the_other_match_to_the_final_table() -> None:
    rules, fx = last_round()
    done = [*fx[:10], sc.Fixture(11, fx[10].round, 2, 3, 1, 0), sc.Fixture(12, fx[11].round, 1, 4, 0, 0)]
    start = AT - timedelta(days=60)
    matches = [rp.Match(f, start + timedelta(days=7 * (i // 2))) for i, f in enumerate(done)]
    report = rp.replay(coded(rules), matches)
    # 2 won and 1 drew: 2 ends first on 11 points. Said before the round: 2 «in» with a win and no win of 1; 1 «out» with a draw and a
    # win of 2; 3 lost, and nothing was said of its defeat with the other match
    assert (report["combos_checked"], report["combos_false"], report["combos_level"]) == (2, 0, 0), report
    assert report["false_claims"] == 0 and report["match_false_claims"] == 0 and report["days_read"] == report["days"] == 6
    # only the days before a last match of a table: the fifth round's, and the last day
    short = rp.replay(coded(rules), matches, only_last=True)
    assert (short["days_read"], short["combos_checked"], short["combos_false"]) == (2, 2, 0), short
    assert rp.last_rounds(coded(rules), matches, {}) == {(start + timedelta(days=28)).date()}
    # 3 and 1 win: the two end level on 12, and what the engine left to the regulation's criteria is counted apart
    level = [*fx[:10], sc.Fixture(11, fx[10].round, 2, 3, 0, 1), sc.Fixture(12, fx[11].round, 1, 4, 1, 0)]
    report = rp.replay(coded(rules), [rp.Match(f, start + timedelta(days=7 * (i // 2))) for i, f in enumerate(level)])
    assert (report["combos_checked"], report["combos_false"], report["combos_level"]) == (0, 0, 2), report
