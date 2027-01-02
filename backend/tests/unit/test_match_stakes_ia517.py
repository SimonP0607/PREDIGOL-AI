"""IA-517 (the owner's second axis, «entender qué se juega en cada partido», 5.1 «Motor de escenarios matemáticos»): WHAT THE MATCH DECIDES
FOR EACH SIDE, PROVED. The scenarios engine says whether a place is in a team's own hands (``scenarios.in_own_hands``, held here to every
way the matches left can end), a reading says what its proofs were made from (``scenario_store.proofs``), the packet's block keeps each
side's objectives with what is proved now and after each result (``match_stakes``), the story keeps three claims a side at most and the
code writes them (``job.stakes_told``). Pure: no database, no model."""

from __future__ import annotations

import itertools
import random
from typing import Any

import pytest

from fbi.ai import match_stakes as ms
from fbi.ai import views
from fbi.api.services import reading, story
from fbi.competitions import rules as rl
from fbi.competitions import scenario_store as store
from fbi.competitions import scenarios as sc
from fbi.competitions import season_strengths as ss
from fbi.competitions import stake_words as sw
from fbi.narrative import job as un

from .test_scenarios_v2_ia082 import AT, board, coded, fixtures, make_rules
from .test_user_narrative import inp

HOME, AWAY = "Local", "Visitante"
NEXT = "la siguiente fase del torneo"
OTHERS = ", pase lo que pase en los demás partidos"


# ── the engine: whether a place is in a team's own hands ────────────────────────────────────────────────────────────────


def by_hand(points: dict[int, int], pending: list[tuple[int, int]], team: int, n: int) -> str | None:
    """Every way the other matches can end once ``team`` has won all of its own: the most other teams level with it or above, and the
    most strictly above."""
    final = dict(points)
    for h, a in pending:
        if team in (h, a):
            final[team] += 3
    rest = [m for m in pending if team not in m]
    level = above = 0
    for combo in itertools.product(((3, 0), (1, 1), (0, 3)), repeat=len(rest)):
        end = dict(final)
        for (h, a), (gh, ga) in zip(rest, combo, strict=True):
            end[h] += gh
            end[a] += ga
        level = max(level, sum(1 for u in end if u != team and end[u] >= end[team]))
        above = max(above, sum(1 for u in end if u != team and end[u] > end[team]))
    return "de_si_mismo" if level <= n - 1 else "de_otros" if above >= n else None


def test_whether_a_place_is_in_a_teams_hands_is_what_every_way_the_matches_can_end_says() -> None:
    rng = random.Random(517)
    seen: dict[str | None, int] = {"de_si_mismo": 0, "de_otros": 0, None: 0}
    for _ in range(400):
        teams = list(range(1, rng.choice((4, 5, 6)) + 1))
        points = {t: rng.randint(0, 9) for t in teams}
        pairs = [(h, a) for h, a in itertools.combinations(teams, 2)]
        pending = rng.sample(pairs, rng.randint(1, min(6, len(pairs))))
        b = board(points, pending)
        for team in teams:
            if not any(team in m for m in pending):
                assert sc.in_own_hands(b, team, 1) is None, "nothing left to play: nothing in its hands"
                continue
            for n in range(1, len(teams)):
                got = sc.in_own_hands(b, team, n)
                assert got == by_hand(points, pending, team, n), (points, pending, team, n)
                seen[got] += 1
    assert all(seen.values()), seen


def test_the_hands_of_a_title_by_hand() -> None:
    # the leader two points ahead, each with one match left against somebody else: its own for the leader, somebody else's for the 2nd
    b = board({1: 30, 2: 28, 3: 10, 4: 9}, [(1, 3), (2, 4)])
    assert sc.in_own_hands(b, 1, 1) == "de_si_mismo" and sc.in_own_hands(b, 2, 1) == "de_otros"
    # the same two points, and they play each other: the 2nd goes above with a win
    assert sc.in_own_hands(board({1: 30, 2: 28, 3: 10}, [(2, 1)]), 2, 1) == "de_si_mismo"
    # three points behind and playing each other: a win leaves them level, and the regulation's criteria decide - nothing is said
    assert sc.in_own_hands(board({1: 30, 2: 27, 3: 10}, [(2, 1)]), 2, 1) is None
    # a match that is not on the calendar yet is won too; with one of somebody else's missing, «it needs others» is not proved
    assert sc.in_own_hands(board({1: 30, 2: 28, 3: 10}, [], {2: 1}), 2, 1) == "de_si_mismo"
    assert sc.in_own_hands(board({1: 30, 2: 28, 3: 10, 4: 9}, [(2, 4)], {1: 1}), 2, 1) is None
    assert sc.in_own_hands(board({1: 30, 2: 28, 3: 10, 4: 9}, [(2, 4), (1, 3)]), 2, 1) == "de_otros"


ZONES = [{"kind": "next_phase", "from": 1, "to": 2}, {"kind": "eliminated", "from": 3, "to": 4}]


def last_round() -> tuple[Any, list[sc.Fixture]]:
    """Four teams, once against each other, two rounds played with every home side winning: 6, 3, 3 and 0 points, and 1 v 2 and 3 v 4 to
    play. Two go through."""
    rules = make_rules(4, ZONES, schedule="single_round_robin", matches_per_team=3)
    pairs = [(1, 4), (2, 3), (1, 3), (4, 2), (1, 2), (3, 4)]
    return rules, fixtures(pairs, {0: (1, 0), 1: (1, 0), 2: (1, 0), 3: (1, 0)})


def test_a_reading_says_of_each_match_read_whether_each_objective_is_in_the_sides_hands() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[5, 6])["tables"][0]
    rows = {side: {o["objetivo"]: o for o in table["matches"]["5"][side]["objetivos"]} for side in ("home", "away")}
    # the leader (6) is through with a draw; winning is its own to do
    assert rows["home"]["clasificacion"]["en_su_mano"] == "de_si_mismo"
    assert [rows["home"]["clasificacion"][k]["estado"] for k in ("victoria", "empate", "derrota")] == ["conseguido", "conseguido", "abierto"]
    # the 2nd (3) wins and is level with the leader on 6, and the 4th can reach 6 too: nothing is proved either way
    assert rows["away"]["clasificacion"]["en_su_mano"] is None
    conditional = make_rules(4, [{"kind": "next_phase", "from": 1, "to": 2, "conditional": True}], schedule="single_round_robin", matches_per_team=3)
    table = sc.evaluate(coded(conditional), fx, at=AT, focus=[5])["tables"][0]
    assert table["matches"]["5"]["home"]["objetivos"][0]["en_su_mano"] is None, "a place that depends on something else is never in its hands"


# ── the store: what the proofs of a reading are made from ──────────────────────────────────────────────────────────────


def test_the_proofs_of_a_reading_follow_the_season_and_not_the_window_or_the_model() -> None:
    rules, fx = last_round()
    answer = coded(rules)
    base = store.proofs(answer, fx, {}, {})
    assert base == store.proofs(answer, list(reversed(fx)), {}, None), "the same season, however it is listed"
    played = [*fx[:5], sc.Fixture(6, fx[5].round, 3, 4, 2, 1)]
    assert store.proofs(answer, played, {}, {}) != base, "a result"
    assert store.proofs(answer, fx[:5], {}, {}) != base, "a match of the calendar"
    assert store.proofs(answer, fx, {"League": [sc.ProviderRow(1, 5, 2)]}, {}) != base, "the provider's points"
    assert store.proofs(answer, fx, {}, {"season.league": {1: -3}}) != base, "a sanction"
    other = rl.Coded(rules.league_id, 2026, rl.RulesFile("9999_test/v2.yaml", "1" * 64, rules))
    assert store.proofs(other, fx, {}, {}) != base, "another file of rules"
    model = {"model": "dixon_coles", "spec": "x", "n_train": 10, "train_hash": "y"}
    hashes = {store.input_hash(answer, fx, {}, m, sims=s, seed=1, focus=f) for m, s, f in (
        ({"model": None}, 0, [5]), ({"model": None}, 0, [5, 6]), (model, 2000, [5]))}
    assert len(hashes) == 3, "what a reading is computed from moves with the window and the model; its proofs take neither"


def test_a_reading_carries_what_its_proofs_were_made_from() -> None:
    rules, fx = last_round()
    answer = coded(rules)
    inputs = store.SeasonInputs(1, 1, fx, {f.id: AT for f in fx}, {})
    p = store.Prepared(answer.league_id, 2026, AT, answer, inputs, (5,), {}, ss.MEN, (), {}, {"model": None}, {}, 0, 1,
                       store.input_hash(answer, fx, {}, {"model": None}, sims=0, seed=1, focus=(5,)))
    got = store.compute(p)
    assert got["certified_from"] == p.proofs == store.proofs(answer, fx, {}, {})
    assert "en_su_mano" in got["tables"][0]["matches"]["5"]["home"]["objetivos"][0]
    assert store.EVERY_MINUTES == 60, "the chronicle tells a proof only from a reading of the season as it stands: the engine follows it closely"


# ── the block: each side's objectives, proved ───────────────────────────────────────────────────────────────────────────


def block_of(table: dict[str, Any], fid: int, home: int, away: int) -> dict[str, Any] | None:
    return ms.from_table(table["key"], table["kind"], table["flags"], table["pending"], table["provider_differences"],
                         table["matches"].get(str(fid)), [r for r in table["teams"] if r["team"] in (home, away)], home, away,
                         per_team=table["matches_per_team"], group=table["group"], zones=table["zones"])


def test_the_block_keeps_one_objective_a_line_with_what_each_result_proves() -> None:
    rules, fx = last_round()
    table = sc.evaluate(coded(rules), fx, at=AT, focus=[5, 6])["tables"][0]
    got = block_of(table, 5, 1, 2)
    assert got is not None and (got["table"], got["pending"], got["calendar"]) == ("season.league", 2, "fixed")
    home = got["home"]
    assert (home["team"], home["left"], home["zones"]) == (1, 1, ["eliminated", "next_phase"])
    # the next phase's places end where the eliminated ones begin: ONE objective, the one to reach, that says a side below it is out
    assert {k: v for k, v in home["aims"][0].items() if k != "combo"} == {
        "kind": "next_phase", "sense": "lograr", "within": 2, "target": None, "now": "abierto", "win": "conseguido",
        "draw": "conseguido", "loss": "abierto", "hands": "de_si_mismo", "points": 1, "or_out": True}
    assert len(home["aims"]) == 1
    assert [a["within"] for a in got["away"]["aims"]] == [2] and got["away"]["aims"][0]["win"] == "abierto"
    # nothing of a table that adds up several phases, of a calendar with more matches than its phase allows, or of a match not read
    assert ms.from_table("table.final", "aggregate", [], 2, [], table["matches"]["5"], table["teams"], 1, 2) is None
    assert ms.from_table("season.league", "phase", ["calendario_excede:3"], 2, [], table["matches"]["5"], table["teams"], 1, 2) is None
    assert block_of(table, 99, 1, 2) is None
    # the provider's points differ: the points that would be enough are counted on ours alone, and are not said
    apart = ms.from_table("season.league", "phase", ["datos_discrepantes"], 2, [{"team": 1}], table["matches"]["5"], table["teams"], 1, 2)
    assert apart is not None and apart["home"]["aims"][0]["points"] is None and apart["home"]["aims"][0]["win"] == "conseguido"


def objective(**changes: Any) -> dict[str, Any]:
    base = {"objetivo": "clasificacion", "zona": "next_phase", "sentido": "lograr", "terminar_entre_los": 2, "destino": None,
            "condicional": False, "estado": "abierto", "decidido": {"demostrado": False},
            "necesita": {"puntos_actuales": 6, "puntos_que_lo_aseguran": 7}}
    return {**base, **changes}


def after(win: str = "abierto", draw: str = "abierto", loss: str = "abierto", **changes: Any) -> dict[str, Any]:
    base = {"objetivo": "clasificacion", "terminar_entre_los": 2, "condicional": False, "en_su_mano": None,
            "victoria": {"estado": win, "probabilidad": None}, "empate": {"estado": draw, "probabilidad": None},
            "derrota": {"estado": loss, "probabilidad": None}}
    return {**base, **changes}


def test_nothing_is_kept_that_is_not_proved() -> None:
    row = {"team": 1, "objetivos": [objective()]}
    assert ms.aims_of({"objetivos": [after("conseguido")]}, row)[0]["win"] == "conseguido"
    # a place that depends on something outside the table
    assert ms.aims_of({"objetivos": [after("conseguido", condicional=True)]}, row) == []
    assert ms.aims_of({"objetivos": [after("conseguido")]}, {"team": 1, "objetivos": [objective(condicional=True)]}) == []
    # decided on the points and not proved: the engine withdrew it
    held = {"team": 1, "objetivos": [objective(estado="conseguido", decidido={"demostrado": False})]}
    assert ms.aims_of({"objetivos": [after("conseguido", "conseguido", "conseguido")]}, held) == []
    proved = {"team": 1, "objetivos": [objective(estado="conseguido", decidido={"demostrado": True})]}
    assert ms.aims_of({"objetivos": [after("conseguido", "conseguido", "conseguido")]}, proved)[0]["now"] == "conseguido"
    # what a result proves and the engine's own simulation contradicts is read as open
    doubted = after("conseguido", loss="descartado")
    doubted["victoria"]["probabilidad"], doubted["derrota"]["probabilidad"] = 0.98, 0.01
    got = ms.aims_of({"objetivos": [doubted]}, row)[0]
    assert (got["win"], got["loss"]) == ("abierto", "abierto")
    agreed = after("conseguido", loss="descartado")
    agreed["victoria"]["probabilidad"], agreed["derrota"]["probabilidad"] = 1.0, 0.0
    got = ms.aims_of({"objetivos": [agreed]}, row)[0]
    assert (got["win"], got["loss"]) == ("conseguido", "descartado")
    # an objective of the match the team's row does not have, or a state that is not one
    assert ms.aims_of({"objetivos": [after(terminar_entre_los=3)]}, row) == []
    assert ms.aims_of({"objetivos": [after("ganado")]}, row) == []


# ── what is told ───────────────────────────────────────────────────────────────────────────────────────────────────────


def aim(kind: str = "next_phase", within: int = 2, *, sense: str = "lograr", now: str = "abierto", win: str = "abierto",
        draw: str = "abierto", loss: str = "abierto", hands: str | None = None, points: int | None = None, out: bool = False,
        target: str | None = None) -> dict[str, Any]:
    return {"kind": kind, "sense": sense, "within": within, "target": target, "now": now, "win": win, "draw": draw, "loss": loss,
            "hands": hands, "points": points, "or_out": out}


def side(*aims: dict[str, Any], left: int = 1, zones: tuple[str, ...] | None = None) -> dict[str, Any]:
    return {"team": 1, "place": 1, "left": left, "zones": sorted(zones if zones is not None else {a["kind"] for a in aims}),
            "aims": sorted(aims, key=lambda a: a["within"])}


def told(home: dict[str, Any] | None = None, away: dict[str, Any] | None = None, *, pending: int = 9, lang: str = "es",
         **changes: Any) -> list[str]:
    """The sentences the code writes of a block with these sides, through the story."""
    block: dict[str, Any] = {"version": ms.VERSION, "basis": ms.BASIS, "reading": 1, "computed_at": AT.isoformat(), "table": "season.league",
                             "pending": pending, "calendar": "fixed"}
    for name, mine in (("home", home), ("away", away)):
        if mine is not None:
            block[name] = mine
    content = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "match_stakes": block}
    facts = story.stakes_facts(content)
    assert all(f.code == story.STAKE_CODE and f.section == f.params["side"] and f.ref.startswith(f"P:match_stakes.{f.section}.")
               for f in facts)
    assert len({f.ref for f in facts}) == len(facts)
    out = un.stakes_told(inp(home=HOME, away=AWAY, facts=tuple(facts), **changes))
    assert [x["refs"] for x in out["es"]] == [x["refs"] for x in out["en"]] and all(x["by"] == un.BY_CODE for x in out["es"] + out["en"])
    assert {r for x in out["es"] for r in x["refs"]} <= {f.ref for f in facts}
    return [str(x["text"]) for x in out[lang]]


def test_what_a_result_reaches_and_what_it_loses() -> None:
    assert told(side(aim(win="conseguido", out=True))) == [f"Si gana, {HOME} se clasifica para {NEXT}{OTHERS}."]
    assert told(side(aim(win="conseguido", draw="conseguido", out=True))) == [
        f"A {HOME} le basta un empate para clasificarse para {NEXT}{OTHERS}."]
    assert told(side(aim(loss="descartado", out=True))) == [f"Si pierde, {HOME} queda eliminado."]
    assert told(side(aim(draw="descartado", loss="descartado", out=True))) == [
        f"{HOME} necesita ganar: con un empate o una derrota queda eliminado."]
    # the two on the same line of the table share the sentence
    assert told(side(aim(win="conseguido", loss="descartado", out=True))) == [
        f"Si gana, {HOME} se clasifica para {NEXT}{OTHERS}; si pierde, queda eliminado."]
    assert told(side(aim(win="conseguido", draw="descartado", loss="descartado", out=True))) == [
        f"Si gana, {HOME} se clasifica para {NEXT}{OTHERS}; con un empate o una derrota, queda eliminado."]
    # a table with no place a side is out below: what it loses is the next phase
    assert told(side(aim(loss="descartado"))) == [f"Si pierde, {HOME} ya no podrá clasificarse para {NEXT}."]
    # … whatever the others do: the other match when the table has one left, nothing when this is its last
    assert told(side(aim(win="conseguido")), pending=2) == [f"Si gana, {HOME} se clasifica para {NEXT}, pase lo que pase en el otro partido."]
    assert told(side(aim(win="conseguido")), pending=1) == [f"Si gana, {HOME} se clasifica para {NEXT}."]
    assert told(side(aim(win="conseguido", loss="descartado", out=True)), pending=2, lang="en") == [
        f"With a win, {HOME} goes through to the next phase of the competition, whatever happens in the other match; with a defeat, it is out."]
    assert told(side(aim(draw="descartado", loss="descartado", out=True)), lang="en") == [
        f"{HOME} needs a win: with a draw or a defeat it is out."]
    assert told(side(aim(win="conseguido", draw="conseguido")), lang="en") == [
        f"A draw is enough for {HOME} to go through to the next phase of the competition, whatever happens in the other matches."]


def test_what_is_already_decided() -> None:
    assert told(side(aim(now="conseguido", win="conseguido", draw="conseguido", loss="conseguido"))) == [
        f"{HOME} ya está clasificado para {NEXT}."]
    # out, or relegated: nothing else is told of the side
    out = side(aim(now="descartado", win="descartado", draw="descartado", loss="descartado", out=True),
               aim("relegation", 3, sense="evitar", win="conseguido"))
    assert told(out) == [f"{HOME} ya está eliminado."]
    down = side(aim("champion", 1, now="descartado"), aim("relegation", 17, sense="evitar", now="descartado"))
    assert told(down) == [f"{HOME} ya ha descendido."]
    # it can no longer reach the next phase, in a table that says nothing of who is out
    assert told(side(aim(now="descartado"))) == [f"{HOME} ya no puede clasificarse para {NEXT}."]
    # the title: nothing else
    champion = side(aim("champion", 1, now="conseguido"), aim("relegation", 17, sense="evitar", now="conseguido"))
    assert told(champion) == [f"{HOME} ya tiene el título."]
    assert told(champion, lang="en") == [f"{HOME} has already won the title."]
    # reaching what is to avoid is not told on its own: «ya no puede descender» of a side that never was near it says nothing
    assert told(side(aim("relegation", 17, sense="evitar", now="conseguido"))) == []


def test_the_title_the_promotion_and_the_relegation_in_their_words() -> None:
    assert told(side(aim("champion", 1, win="conseguido", loss="descartado"))) == [
        f"Si gana, {HOME} se lleva el título{OTHERS}; si pierde, ya no podrá llevarse el título."]
    assert told(side(aim("promotion", 2, win="conseguido"))) == [f"Si gana, {HOME} asciende{OTHERS}."]
    # a table with play-off places below, or a promotion place that depends on something else: going up otherwise is still possible
    for zones in (("promotion", "playoff_place"), ("promotion", "playoff_place?"), ("promotion", "promotion?")):
        assert told(side(aim("promotion", 2, loss="descartado"), zones=zones)) == [f"Si pierde, {HOME} ya no podrá ascender directamente."]
    assert told(side(aim("promotion", 2, loss="descartado"))) == [f"Si pierde, {HOME} ya no podrá ascender."]
    assert told(side(aim("relegation", 17, sense="evitar", win="conseguido", loss="descartado"))) == [
        f"Si gana, {HOME} ya no podrá descender{OTHERS}; si pierde, desciende."]
    assert told(side(aim("relegation", 16, sense="evitar", draw="conseguido", win="conseguido"),
                     zones=("relegation", "relegation_playoff"))) == [f"A {HOME} le basta un empate para evitar el descenso directo{OTHERS}."]
    assert told(side(aim("relegation", 17, sense="evitar", draw="descartado", loss="descartado")), lang="en") == [
        f"{HOME} needs a win: with a draw or a defeat it is relegated."]


def test_two_lines_for_the_next_phase_the_second_through_a_play_off() -> None:
    """A UEFA league phase, the Liga MX, the MLS: the first places to the next phase, the next ones to a play-off for it, the rest out."""
    zones = ("eliminated", "next_phase", "playoff_place")
    direct = aim(within=8, win="conseguido", target="round of 16")
    playoff = aim("playoff_place", 24, now="conseguido", win="conseguido", draw="conseguido", loss="conseguido", out=True)
    assert told(side(direct, playoff, zones=zones)) == [
        f"{HOME} ya tiene, como mínimo, un puesto en el playoff.",
        f"Si gana, {HOME} se clasifica directamente para los octavos de final, sin pasar por el playoff{OTHERS}."]
    # a draw reaches the play-off and the win the round of 16: the looser one first
    playoff = aim("playoff_place", 24, win="conseguido", draw="conseguido", loss="descartado", out=True)
    assert told(side(direct, playoff, zones=zones)) == [
        f"A {HOME} le basta un empate para tener, como mínimo, un puesto en el playoff{OTHERS}.",
        f"Si gana, {HOME} se clasifica directamente para los octavos de final, sin pasar por el playoff{OTHERS}.",
        f"Si pierde, {HOME} queda eliminado."]
    assert told(side(aim(within=8, loss="descartado"), aim("playoff_place", 24, now="conseguido"), zones=zones))[1] == (
        f"Si pierde, {HOME} ya no podrá clasificarse directamente para {NEXT}.")


def test_the_run_in_the_points_that_are_enough_and_whose_hands_it_is_in() -> None:
    assert told(side(aim(points=4, hands="de_si_mismo"), left=3)) == [
        f"A {HOME} le bastan 4 puntos en los 3 partidos que le quedan para clasificarse para {NEXT}{OTHERS}."]
    assert told(side(aim(points=1, hands="de_si_mismo"), left=2), lang="en") == [
        f"1 point from its 2 remaining matches is enough for {HOME} to go through to the next phase of the competition, "
        "whatever happens in the other matches."]
    assert told(side(aim(hands="de_si_mismo"), left=2)) == [
        f"{HOME} depende de sí mismo para clasificarse para {NEXT}: lo consigue si gana los 2 partidos que le quedan."]
    assert told(side(aim(hands="de_otros"), left=2)) == [
        f"{HOME} no depende de sí mismo para clasificarse para {NEXT}: aun ganando los 2 partidos que le quedan, necesita otros resultados."]
    # one match left: what a win reaches is told as that; only that it needs others is told
    assert told(side(aim(hands="de_si_mismo", points=3))) == []
    assert told(side(aim(hands="de_otros", draw="descartado", loss="descartado", out=True))) == [
        f"{HOME} necesita ganar: con un empate o una derrota queda eliminado.",
        f"Aun ganando, {HOME} necesita otros resultados para clasificarse para {NEXT}."]
    # before the run-in nothing of it is told: every side «depends on itself» for nearly everything
    assert told(side(aim(points=4, hands="de_si_mismo"), left=ms.RUN_IN + 1)) == []
    # of staying up, when there is nothing above to reach
    assert told(side(aim("champion", 1, now="descartado"), aim("relegation", 17, sense="evitar", points=2, hands="de_si_mismo"), left=2)) == [
        f"A {HOME} le bastan 2 puntos en los 2 partidos que le quedan para evitar el descenso{OTHERS}."]
    assert told(side(aim("relegation", 17, sense="evitar", hands="de_otros"), left=1)) == [
        f"Aun ganando, {HOME} necesita otros resultados para evitar el descenso."]
    assert told(side(aim("relegation", 17, sense="evitar", hands="de_si_mismo"), left=2)) == [], "«depends on itself to stay up» says nothing"
    # an objective a result of this match already reaches is not told again
    assert told(side(aim(win="conseguido", points=3, hands="de_si_mismo"), left=2)) == [f"Si gana, {HOME} se clasifica para {NEXT}{OTHERS}."]


def test_what_the_two_sides_share_is_told_once() -> None:
    final = aim(within=1, win="conseguido", target="final")
    assert told(side(final), side(final), pending=2) == ["El que gane se clasifica para la final, pase lo que pase en el otro partido."]
    assert told(side(final), side(final), pending=2, lang="en") == [
        "Whichever side wins goes through to the final, whatever happens in the other match."]
    draw = aim(win="conseguido", draw="conseguido")
    assert told(side(draw), side(draw)) == [f"A los dos equipos les basta un empate para clasificarse para {NEXT}{OTHERS}."]
    loss = aim(loss="descartado", out=True)
    assert told(side(loss), side(loss)) == ["El que pierda queda eliminado."]
    through = aim(now="conseguido")
    assert told(side(through), side(through)) == [f"{HOME} y {AWAY} ya están clasificados para {NEXT}."]
    gone = aim(now="descartado", out=True)
    assert told(side(gone), side(gone), lang="en") == [f"{HOME} and {AWAY} are already out."]
    # not the same claim word for word: each on its own, the home side's first
    assert told(side(final), side(aim(within=1, win="conseguido", draw="conseguido", target="final")), pending=2) == [
        f"Si gana, {HOME} se clasifica para la final, pase lo que pase en el otro partido.",
        f"A {AWAY} le basta un empate para clasificarse para la final, pase lo que pase en el otro partido."]
    # both need a win: each its own sentence
    need = aim(draw="descartado", loss="descartado", out=True)
    assert told(side(need), side(need)) == [f"{HOME} necesita ganar: con un empate o una derrota queda eliminado.",
                                             f"{AWAY} necesita ganar: con un empate o una derrota queda eliminado."]


def test_an_objective_with_no_words_is_not_told_and_three_claims_a_side_at_most() -> None:
    won: dict[str, Any] = {"win": "conseguido", "loss": "descartado"}
    assert told(side(aim("continental", 4, **won))) == [], "a place abroad"
    assert told(side(aim("playoff_place", 6, **won))) == [], "a play-off place on its own"
    assert told(side(aim("title_playoff", 2, **won))) == []
    assert told(side(aim("relegation_playoff", 15, sense="evitar", **won))) == []
    assert told(side(aim("eliminated", 2, sense="evitar", **won))) == [], "a line below which a side is out and that leads nowhere it names"
    three = (aim(within=6, **won), aim(within=8, **won), aim(within=12, **won))
    assert told(side(*three)) == [], "a league that splits three ways: which next phase is not said by its kind"
    assert told(side(aim(**won), zones=("next_phase", "next_phase?"))) == [], "another place of the same kind depends on something else"
    assert told(side(aim("playoff_place", 24, **won), aim(within=8, **won), zones=("next_phase", "playoff_place", "playoff_place?"))) == []
    assert told(side(aim(within=8, **won, target="a phase with no name here"))) == [f"Si gana, {HOME} se clasifica para {NEXT}{OTHERS}; "
                                                                                    f"si pierde, ya no podrá clasificarse para {NEXT}."]
    many = side(aim(within=8, win="conseguido", target="round of 16"),
                aim("playoff_place", 24, now="conseguido", out=True),
                aim("relegation", 30, sense="evitar", loss="descartado"), left=2, zones=("next_phase", "playoff_place", "relegation"))
    claims = ms.claims(many, 9)
    assert [c["type"] for c in claims] == ["got", "enough", "fail"] and len(claims) == ms.MAX_CLAIMS
    # a version whose model tells the table itself is not written the code's sentences
    assert "some-other-version" not in un.TABLE_VERSIONS and told(side(aim(win="conseguido")), version="some-other-version") == []


def test_no_word_of_a_claim_is_one_a_reader_is_never_told() -> None:
    for words in sw.STAKE_WORDS.values():
        for es, en in (words.got, words.got_both, words.will, words.to, words.lost, words.lost_both, words.lose):
            assert not un.FORBIDDEN["es"].search(un.fold(es)), es
            assert not un.FORBIDDEN["en"].search(un.fold(en)), en
    for pair in (*sw.OUT_OF, *sw.DOWN, *un._WHATEVER, *sw.TARGET_WORDS.values()):
        assert not un.FORBIDDEN["es"].search(un.fold(pair[0])) and not un.FORBIDDEN["en"].search(un.fold(pair[1]))
    every = [
        side(aim(win="conseguido", loss="descartado", out=True)), side(aim(win="conseguido", draw="conseguido")),
        side(aim(draw="descartado", loss="descartado", hands="de_otros", out=True)), side(aim(points=4), left=3),
        side(aim(hands="de_si_mismo"), left=2), side(aim(hands="de_otros"), left=2), side(aim(now="conseguido")),
        side(aim("champion", 1, win="conseguido", loss="descartado")), side(aim("relegation", 17, sense="evitar", win="conseguido", loss="descartado")),
    ]
    for one in every:
        for lang in ("es", "en"):
            for text in (*told(one, lang=lang), *told(one, one, lang=lang)):
                assert not un.FORBIDDEN[lang].search(un.fold(text)), text
                assert not un.SYSTEM_TOKENS.search(text), text
    assert set(sw.TARGET_WORDS) == {None, *ms.TARGETS.values()}, "every phase a line can be named after has its words"
    assert set(sw.STAKE_WORDS) == {"champion", "promotion", "promotion_direct", "relegation", "relegation_direct", "next", "direct", "playoff"}


# ── only the code reads it ────────────────────────────────────────────────────────────────────────────────────────────


def test_no_model_is_given_the_block_and_the_story_is_the_same_story_without_it() -> None:
    assert "match_stakes" in views.CODE_BLOCKS and "match_stakes" in reading.PACKET_BLOCKS
    assert story.STAKE_CODE in story.CODE_ONLY and story.STAKE_CODE in un.NOT_SENT and story.STAKE_CODE not in un.GLOSSARY
    block = {"version": ms.VERSION, "pending": 9, "calendar": "fixed", "home": side(aim(win="conseguido"))}
    content = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}}, "match_stakes": block}
    bare = {"fixture": content["fixture"]}
    assert views.model_view(content) == bare and "match_stakes" not in views.review_view(content)
    with_block, without = story.story_facts(content, [], []), story.story_facts(bare, [], [])
    told = [f.code for f in with_block.facts if f.code != story.UNKNOWN_CODE]  # IA-532: a story with no results says so
    assert told == [story.STAKE_CODE] and with_block.hash != without.hash
    assert with_block.unranked == without.unranked, "a chronicle already written is carried to it: no call"
    assert with_block.caps == without.caps and with_block.richness == without.richness


def test_a_side_the_engine_tells_of_the_next_phase_is_not_told_of_it_again_from_the_providers_table() -> None:
    stakes = {"zone": "playoff", "pressure": "open", "remaining": 1}
    content: dict[str, Any] = {
        "fixture": {"home": {"name": HOME}, "away": {"name": AWAY}},
        "stakes": {"home": stakes, "away": stakes}, "standings": {"home": {"played": 4, "points": 9}, "away": {"played": 4, "points": 7}},
        "table_secured": {"home": True}, "table_enough": {"away": "win"}}
    before = {f.code for f in story.story_facts(content, [], []).facts}
    assert {story.SECURED_CODE, story.ENOUGH_CODE} <= before
    content["match_stakes"] = {"version": ms.VERSION, "pending": 9, "calendar": "fixed", "home": side(aim(now="conseguido")),
                               "away": side(aim(win="conseguido", loss="descartado", out=True))}
    facts = story.story_facts(content, [], []).facts
    assert not {story.SECURED_CODE, story.ENOUGH_CODE} & {f.code for f in facts}
    assert [f.params["type"] for f in facts if f.code == story.STAKE_CODE] == ["got", "enough", "fail"]
    # … and a side it tells of something else, or of nothing, keeps what the provider's table said of it
    content["match_stakes"] = {"version": ms.VERSION, "pending": 9, "calendar": "fixed", "home": side(aim("champion", 1, win="conseguido"))}
    assert {story.SECURED_CODE, story.ENOUGH_CODE} <= {f.code for f in story.story_facts(content, [], []).facts}


@pytest.mark.parametrize("pending", [None, "x"])
def test_a_block_that_is_not_one_tells_nothing(pending: Any) -> None:
    content = {"fixture": {"home": {"name": HOME}, "away": {"name": AWAY}},
               "match_stakes": {"pending": pending, "calendar": "fixed", "home": side(aim(win="conseguido"))}}
    assert story.stakes_facts(content) == []
    assert story.stakes_facts({"fixture": content["fixture"], "match_stakes": "?"}) == []
    assert story.stakes_facts({"match_stakes": {"pending": 2, "calendar": "fixed", "home": side(aim(win="conseguido"))}}) == [], \
        "no name: no sentence"


def test_a_calendar_that_may_not_be_whole_proves_nothing() -> None:
    """Where the regulation does not say how many matches each club plays the engine trusts the calendar as it is listed - and on
    11-dic-2026 the provider held 22 of the 33 rounds of a league."""
    fixture = {"home": {"name": HOME}, "away": {"name": AWAY}}
    sides = {"home": side(aim(win="conseguido")), "away": side(aim(loss="descartado", out=True))}

    def facts(calendar: str | None, games: dict[str, Any] | None = None) -> list[str]:
        block = {"version": ms.VERSION, "pending": 9, **({} if calendar is None else {"calendar": calendar}), **sides}
        content = {"fixture": fixture, "match_stakes": block, **({} if games is None else {"table_games": games})}
        return [f.section for f in story.stakes_facts(content)]

    assert facts("fixed") == facts("schedule") == ["home", "away"]
    # listed, and nothing says the stage is whole: nothing is told - nor of a block that does not say what its calendar rests on
    assert facts("listed") == facts(None) == facts("listed", {"home": {"matches": None}, "away": {"played": 30}}) == []
    # the packet's own check (IA-347: as many rounds as the season before) knows each side's matches of the stage only of a whole one
    assert facts("listed", {"home": {"matches": 46}, "away": {"matches": 46}}) == ["home", "away"]
    assert facts("listed", {"home": {"matches": 46}, "away": {"matches": None}}) == ["home"]
    # what the block says of a table: the regulation's number, a schedule a person read, or the calendar as it is listed
    table, match = {"team": 1, "objetivos": [objective()]}, {"home": {"team": 1, "objetivos": [after("conseguido")]}}
    args: tuple[Any, ...] = ("cup.first_stage", "phase", [], 2, [], match, [table], 1, 2)
    kinds = [got["calendar"] for got in (ms.from_table(*args, per_team=4), ms.from_table(*args, by_schedule=True), ms.from_table(*args))
             if got is not None]
    assert kinds == ["fixed", "schedule", "listed"]
    assert all(len(key) == 3 and why for key, why in ms.WHOLE_BY_SCHEDULE.items())


def test_what_the_match_alone_would_move_is_not_told_beside_a_proof_of_the_same_line() -> None:
    def move(kind: str, now: str | None, to: str | None, at: str = "home") -> story.Fact:
        return story.Fact(f"P:table_moves.{at}.x", at, story.MOVE_CODE, {"side": at, "kind": kind, "zone_now": now, "zone": to})

    def claim(kind: str, words: str, at: str = "home") -> story.Fact:
        return story.Fact(f"P:match_stakes.{at}.x", at, story.STAKE_CODE, {"side": at, "type": kind, "words": words})

    # «with the others on today's points it would move into … with a win» says less than «with a win it …, whatever the others do»
    assert story._proved_too(move("up", None, "playoff"), claim("enough", "next"))
    assert story._proved_too(move("up", "relegation", "playoff"), claim("enough", "direct"))
    assert story._proved_too(move("up", None, "title"), claim("enough", "champion"))
    assert story._proved_too(move("up", None, "promotion"), claim("enough", "promotion_direct"))
    assert story._proved_too(move("up", "relegation", None), claim("enough", "relegation"))
    assert story._proved_too(move("down", "playoff", None), claim("fail", "playoff"))
    assert story._proved_too(move("down", None, "relegation"), claim("fail", "relegation_direct"))
    # another line of the table, the other side, or a proof of the other kind: both are told
    assert not story._proved_too(move("up", None, "playoff"), claim("enough", "relegation"))
    assert not story._proved_too(move("up", None, "playoff"), claim("enough", "next", at="away"))
    assert not story._proved_too(move("up", None, "playoff"), claim("fail", "next"))
    assert not story._proved_too(move("down", "playoff", None), claim("enough", "next"))
    assert not story._proved_too(move("up", None, "europe"), claim("enough", "champion"))
    assert not story._proved_too(move("up", None, "playoff"), claim("got", "next"))
