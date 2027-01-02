"""IA-724: the tests that wait for a sample are judged by themselves on the first Monday that has it (``scripts.forward_tests``), each by its own code and with its own numbers, and told once by
the report of that Monday in words anybody reads. Pure: the readings are ``tests/integration/test_pick_risks_db_ia724.py``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any, get_args

import pytest
from scripts import forward_tests as ft
from scripts import ia_counts_ahead, ia_pick_ideas, ia_units

from fbi.api.services.aftermath import both, facts, forward_say, learning, learning_say, say
from fbi.core.calendar import day_start
from fbi.picks.ideas import measure
from fbi.research import fresh_figure, pick_risks, units_forward
from fbi.research import protocol as proto

from .test_learning_report_ia674 import MONDAY, NAMES, UNTIL, matches

AT = datetime(2027, 1, 18, 12, 15, tzinfo=UTC)
ELSEWHERE = {
    "SA-IA270-GUARD": "its switch was turned on by the owner's decision of 9-dic-2026", "SA-IA279-ELIG": "the same one", "SA-IA477-PICKS": "the picks of the old method, judged by its evaluation board",
    "SA-IA635-IDEAS": "closed on 1-ene-2027 without being looked at", "SA-IA671-CLUB": "a study of the past, looked at once", facts.PROTOCOL: "the report, out of its accounts",
    both.PROTOCOL: "the report, out of its accounts", pick_risks.PROTOCOL: "the first report of each month",
    "SA-IA696-TEMPORADA": "by hand with the tables that close in 2027, on the day the review calendar says", "SA-IA699-FINALES": "the same one, with the phases after the table"}


def conn(rows: Any = ()) -> Any:
    class Conn:
        def execute(self, sql: str, params: Any = None) -> Any:
            return type("Cursor", (), {"fetchall": lambda self: list(rows)})()
    return Conn()


def waiting(have: int, *answers: dict[str, Any] | None, days: int = 20, key: str = measure.PROTOCOL) -> ft.Forward:
    """A test with so many of what it asks, and what it would answer at each look."""
    of = next(t for t in ft.TESTS if t.protocol == key)
    return replace(of, read=lambda _conn, _at: ft.Seen(have, days, lambda taken: answers[taken] if taken < len(answers) else None))


# ── which, and by whose numbers ───────────────────────────────────────────────────────────────

def test_no_protocol_that_waits_for_matches_is_left_without_anybody_to_judge_it() -> None:
    """A new one goes in ``TESTS`` or says here who judges it."""
    judged = [t.protocol for t in ft.TESTS]
    assert len(judged) == len(set(judged)) and not set(judged) & set(ELSEWHERE)
    assert set(judged) | set(ELSEWHERE) == set(proto.SA_GATES) | set(proto.LEARNING)


def test_each_asks_what_its_protocol_says() -> None:
    def n(x: int) -> str:
        return f"{x:,}".replace(",", ".")

    for t in ft.TESTS:
        said = proto.require(t.protocol).min_sample
        assert n(t.sizes[0]) in said and n(t.sizes[1]) in said, t.protocol
        assert t.days is None or all(str(d) in said for d in t.days), t.protocol


def test_each_has_its_words_and_says_of_how_many_it_was() -> None:
    assert set(forward_say.TESTS) == {t.protocol for t in ft.TESTS} and set(forward_say.OWN) == {facts.PROTOCOL, both.PROTOCOL}
    units = {t.protocol: t.counts for t in ft.TESTS}
    assert {k: v for k, v in units.items() if v == "matches"}.keys() == {k for k, t in forward_say.TESTS.items() if t.unit is forward_say.MATCH}
    assert {k for k, v in units.items() if v == "selections"} == {k for k, t in forward_say.TESTS.items() if t.unit is forward_say.SELECTION} == {units_forward.PRICES}
    assert set(forward_say.STATES) == {*get_args(ft.State), "contestada"}


# ── from Monday to Monday ───────────────────────────────────────────────────────────────────

def test_before_its_sample_it_is_under_way_and_says_only_how_many_there_are() -> None:
    (row,), failed = ft.asked(conn(), AT, [], tests=[waiting(41, None)])
    assert row == {"protocol": "SA-IA712-IDEAS2", "looks": 0, "state": "en_marcha", "have": 41, "asked": 200, "days": 20, "asked_days": 21, "answer": None} and failed == []


@pytest.mark.parametrize(("word", "state"), [("PASA", "pasa"), ("NO PASA", "no_pasa")])
def test_the_monday_it_has_it_it_answers_and_no_other(word: str, state: str) -> None:
    t = waiting(212, {"verdict": word, "size": 200})
    (row,), _ = ft.asked(conn(), AT, [], tests=[t])
    assert (row["state"], row["looks"], row["asked"], row["answer"]) == (state, 1, 200, {"verdict": state, "size": 200, "n": 200})
    later, _ = ft.asked(conn(), AT + timedelta(days=7), [{"week": "x"}, {"tests": [row]}, {"conclusions": []}], tests=[replace(t, read=never)])
    assert later == [{**row, "answer": None}], "it is not read again, and it is told once"


def never(_conn: Any, _at: datetime) -> ft.Seen:
    raise AssertionError("nobody asks it again")


def test_what_says_nothing_is_asked_once_more_with_the_larger_sample_and_then_closed() -> None:
    unknown = {"verdict": "INCONCLUSO", "size": 200}
    (first,), _ = ft.asked(conn(), AT, [], tests=[waiting(205, unknown)])
    assert (first["state"], first["looks"], first["asked"], first["answer"]["verdict"]) == ("en_marcha", 1, 400, "inconcluso")
    (between,), _ = ft.asked(conn(), AT, [{"tests": [first]}], tests=[waiting(300, unknown, None)])
    assert (between["state"], between["looks"], between["have"], between["asked"], between["answer"]) == ("en_marcha", 1, 300, 400, None)
    (last,), _ = ft.asked(conn(), AT, [{"tests": [first]}, {"tests": [between]}], tests=[waiting(400, unknown, {"verdict": "INCONCLUSO", "size": 400})])
    assert (last["state"], last["looks"], last["asked"], last["answer"]["n"]) == ("sin_respuesta", 2, 400, 400)


def test_one_that_cannot_be_read_stays_where_it_was_and_holds_nobody_back() -> None:
    def broken(_conn: Any, _at: datetime) -> ft.Seen:
        raise TimeoutError

    was = {"protocol": measure.PROTOCOL, "looks": 1, "state": "en_marcha", "have": 220, "asked": 400, "days": 30, "asked_days": 21, "answer": {"verdict": "inconcluso"}}
    rows, failed = ft.asked(conn(), AT, [{"tests": [was]}], tests=[replace(waiting(0), read=broken), waiting(3, None, key=measure.COUNTS_PROTOCOL)])
    assert rows[0] == {**was, "answer": None} and rows[1]["have"] == 3 and failed == ["SA-IA712-IDEAS2: TimeoutError"]
    fresh, _ = ft.asked(conn(), AT, [], tests=[replace(waiting(0), read=broken)])
    assert (fresh[0]["state"], fresh[0]["have"], fresh[0]["looks"]) == ("en_marcha", 0, 0)


def test_only_days_that_are_over_are_read() -> None:
    seen: list[datetime] = []

    def read(_conn: Any, at: datetime) -> ft.Seen:
        seen.append(at)
        return ft.Seen(0, 0, lambda _taken: None)

    ft.asked(conn(), AT, [], tests=[replace(waiting(0), read=read)])
    assert seen == [day_start(date(2027, 1, 18))], "the sample is the same at whatever hour it is asked"


# ── each by its own judge ──────────────────────────────────────────────────────────────────

def of(key: str) -> ft.Forward:
    return next(t for t in ft.TESTS if t.protocol == key)


def test_the_last_hour_s_figure_and_the_units_go_to_their_own_judges(monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[Any] = []

    def judge(name: str) -> Callable[..., dict[str, Any]]:
        def answer(rows: Any, *, widened: bool) -> dict[str, Any]:
            asked.append((name, widened))
            return {"verdict": "inconcluso" if widened else "sin_muestra"}
        return answer

    priced = units_forward.Priced(1, date(2027, 1, 3), "1X2", 0.5, 0.5, 2.0, True)
    monkeypatch.setattr(fresh_figure, "read", lambda _conn, *, since, until: [])
    monkeypatch.setattr(ia_units, "prices", lambda _conn, since, until: [priced] if (since, until) == (day_start(date(2027, 1, 2)), AT) else [])
    monkeypatch.setattr(units_forward, "read_picks", lambda _conn, *, rule: [units_forward.Given(1, date(2027, 1, 3), 0.5, 0.5, c, 1, 1, 1) for c in (0.5, None)] if rule == "stake-v2" else [])
    for module, name in ((fresh_figure, "judge"), (units_forward, "judge_prices"), (units_forward, "judge_reasons"), (units_forward, "judge_shares")):
        monkeypatch.setattr(module, name, judge(name))
    for key, have, name in ((fresh_figure.PROTOCOL, 0, "judge"), (units_forward.PRICES, 1, "judge_prices"), (units_forward.REASONS, 1, "judge_reasons"), (units_forward.SHARES, 2, "judge_shares")):
        seen = of(key).read(conn(), AT)
        assert seen.have == have and seen.judge(0) is None and seen.judge(1) == {"verdict": "inconcluso"} and asked[-2:] == [(name, False), (name, True)]


def kept(n: int, *, version: str = "ideas-v2", kickoff: datetime = AT - timedelta(days=2), closing: float | None = 0.5, days: int = 30) -> list[dict[str, Any]]:
    content = {"evidence": "clara", "layers_for": [1, 2, 3], "reasons": []}
    return [{"id": i, "version": version, "known_at": datetime(2027, 1, 2, 12, tzinfo=UTC) + timedelta(days=i % days), "kickoff_at": kickoff, "idea": "superior:home", "band": "prioridad", "scope": "pick",
             "content": content, "event": "confirmado", "p_page": 0.5, "p_houses": 0.5, "odds": 2.0, "second_odds": None, "status": "win" if i % 2 else "loss", "closing_fair": closing} for i in range(n)]


def test_the_picks_are_judged_at_two_hundred_by_the_rule_of_their_protocol() -> None:
    picks = of(measure.PROTOCOL)
    assert (few := picks.read(conn(kept(199)), AT)).have == 199 and few.judge(0) is None
    enough = picks.read(conn([*kept(230), *kept(50, closing=None), *kept(50, kickoff=AT + timedelta(hours=1))]), AT)
    found = enough.judge(0)
    assert (enough.have, enough.days) == (230, 30) and found is not None and (found["protocol"], found["size"], found["verdict"]) == (measure.PROTOCOL, 200, "PASA") and enough.judge(1) is None
    assert datetime(2026, 12, 30, 5, tzinfo=UTC) == ia_pick_ideas.SINCE


def test_the_counts_of_a_day_before_are_judged_look_by_look(monkeypatch: pytest.MonkeyPatch) -> None:
    def graded(n: int) -> list[ia_counts_ahead.Graded]:
        return [ia_counts_ahead.Graded(date(2027, 1, 1) + timedelta(days=i % 30), "corners", i % 2 == 0, 0.5, 2.1, 2.0, 0.5) for i in range(n)]

    asked: list[datetime] = []

    def chosen(_conn: Any, *, status: str, since: datetime, until: datetime) -> tuple[int, list[Any]]:
        asked.append(until)
        return 0, []

    monkeypatch.setattr(ia_counts_ahead, "chosen", chosen)
    for have, first, second in ((449, None, None), (450, "SIGUE", None), (900, "SIGUE", "NO PASA")):
        monkeypatch.setattr(ia_counts_ahead, "graded", lambda _conn, _chosen, have=have: graded(have))
        seen = of(ia_counts_ahead.PROTOCOL).read(conn(), AT)
        answers = [seen.judge(0), seen.judge(1)]
        assert [None if a is None else a["verdict"] for a in answers] == [first, second] and seen.have == have
        assert answers[0] is None or answers[0]["matches"] == 450, "the first look is of the first 450, however many there are"
    assert set(asked) == {AT - ia_counts_ahead.SETTLED_AFTER}


# ── in the report ───────────────────────────────────────────────────────────────────────────

def row(protocol: str, verdict: str, *, looks: int = 1, **answer: Any) -> dict[str, Any]:
    t = of(protocol)
    state = {"pasa": "pasa", "no_pasa": "no_pasa"}.get(verdict, "en_marcha" if looks == 1 else "sin_respuesta")
    return {"protocol": protocol, "looks": looks, "state": state, "have": t.sizes[looks - 1], "asked": t.sizes[1 if state == "en_marcha" else looks - 1], "days": 30, "asked_days": None,
            "answer": {"verdict": verdict, "n": t.sizes[looks - 1], **answer}}


def given(**more: Any) -> learning.Given:
    return learning.Given(MONDAY, UNTIL, matches(60, 0.65, unexpected=None), NAMES, **more)


def test_what_a_test_answered_is_told_once_by_what_it_found_out() -> None:
    content = learning.report(given(tests=[row("SA-IA715-HORA", "pasa"), row("SA-IA722-PRECIO", "pasa"), row("SA-IA722-UNITS", "inconcluso"), {**row("SA-IA598-COUNTS", "pasa"), "answer": None}]))
    told = {c["key"]: c for c in content["conclusions"]}
    assert [(c["key"], c["rung"]) for c in content["conclusions"]] == [("adelante:SA-IA715-HORA:1", "su_si"), ("adelante:SA-IA722-PRECIO:1", "prueba"), ("adelante:SA-IA722-UNITS:1", "adelante")]
    first = told["adelante:SA-IA715-HORA:1"]
    assert first["es"] == "Con las cuotas de última hora la cifra de la página acierta más en quién gana, y en los goles no empeora." and first["next_es"] == "Espera su sí para publicarse."
    assert first["sample_es"] == "400 partidos, con la prueba escrita antes de mirarlos" and told["adelante:SA-IA722-PRECIO:1"]["sample_es"].startswith("25.000 selecciones, con la prueba escrita antes de mirarlas")
    unknown = told["adelante:SA-IA722-UNITS:1"]
    assert unknown["es"] == "Todavía no se sabe si repartir 1, 0,5 y 0,25 unidades deja al menos lo mismo que poner siempre una." and unknown["next_es"] == "Se mira una sola vez más, con 800 picks."
    after = learning.report(given(tests=[{**t, "answer": None} for t in content["tests"][:3]], earlier=[content]))
    assert [c for c in after["conclusions"] if c["key"].startswith("adelante")] == []


@pytest.mark.parametrize(("answer", "es"), [
    ({"difference_95": (-0.09, -0.01), "value_at_close_95": (-0.02, 0.01)}, "Los picks de la lectura no cumplen: pasa menos de lo que decimos."),
    ({"difference_95": (-0.04, 0.02), "value_at_close_95": (-0.03, -0.01)}, "Los picks de la lectura no cumplen: la cuota a la que se dan vale menos al cierre."),
    ({"difference_95": (-0.09, -0.01), "value_at_close_95": (-0.03, -0.01)}, "Los picks de la lectura no cumplen: pasa menos de lo que decimos y la cuota a la que se dan vale menos al cierre.")])
def test_which_of_the_two_things_a_pick_promises_did_not_hold(answer: dict[str, Any], es: str) -> None:
    assert forward_say.test(row(measure.PROTOCOL, "no_pasa", **answer))[0] == es


def look(*, number: int = 1, valid: bool = True, **answers: Any) -> dict[str, Any]:
    """A look at the risks with what some of them answered; the rest take nothing."""
    rows = [{"key": k, "with": 300, "without": 800, "answer": answers.get(k, "no_pesa"), "less_sure": k in answers.get("moves", ()), "takes": [-0.2, -0.9, 0.5], "moves": [1.1, 0.9, 1.3],
             "misses": [1.0, -4.0, 6.0]} for k in pick_risks.RISKS]
    return {"version": pick_risks.VERSION, "protocol": pick_risks.PROTOCOL, "look": number, "of": 6, "until": UNTIL.isoformat(), "selections": 1130, "matches": 940, "days": 28, "valid": valid, "rows": rows}


def test_the_risks_of_a_month_are_one_conclusion() -> None:
    content = learning.report(given(risks=look(doubts="quita", own_absence="quita", price_rising="sin_respuesta", moves=("cup", "gaps"))))
    (told,) = [c for c in content["conclusions"] if c["key"] == "riesgos:1"]
    assert told["rung"] == "adelante" and told["sample_es"] == "1.130 selecciones de 940 partidos" and told["sample_en"] == "1,130 selections of 940 matches"
    assert told["es"] == ("De los 22 riesgos de un pick, 2 le quitan valor que su unidad no contaba (baja de peso en su equipo y jugadores en duda en su equipo); 19 no le quitan ni 1 de cada 100 puestas; "
                          "de 1 todavía no se sabe. Lo que dicen las casas se mueve más hasta el partido en 2 (falta parte de la lectura y copa, eliminatoria o partido entre países).")
    assert told["next_es"] == "Sigue una regla de la unidad que lo cuente, con su propia prueba. Se miden otra vez en el primer informe de marzo."
    assert content["risks"]["look"] == 1 and learning.report(given(risks=look(valid=False)))["conclusions"] == [], "a void look says nothing"


def test_the_last_look_closes_it() -> None:
    (told,) = [c for c in learning.report(given(risks=look(number=6)))["conclusions"] if c["key"] == "riesgos:6"]
    assert told["rung"] == "prueba" and told["next_es"] == "Era la última medida: con ella se escribe la regla siguiente." and told["es"] == "De los 22 riesgos de un pick, 22 no le quitan ni 1 de cada 100 puestas."


def test_where_every_test_stands_is_listed_with_the_two_the_report_makes_itself() -> None:
    content = learning.report(given(tests=[row("SA-IA715-HORA", "pasa")]))
    assert [(t["protocol"], t["state"], t["have"], t["asked"]) for t in content["tests"]] == [
        ("SA-IA715-HORA", "pasa", 400, 400), (facts.PROTOCOL, "en_marcha", 0, 3000), (both.PROTOCOL, "en_marcha", 0, 2000)]
    done = learning.own_tests(given(earlier=[{"facts": {"rows": []}, "both": {"answer": "se_queda"}}, {"facts": {"rows": []}}]), None, None)
    assert [(t["state"], t["looks"], t["have"], t["asked"]) for t in done] == [("contestada", 2, 9000, 9000), ("contestada", 1, 2000, 2000)]
    again = learning.own_tests(given(earlier=[{"facts": {"rows": []}, "both": {"answer": "sin_respuesta"}}]), None, None)
    assert [(t["state"], t["asked"]) for t in again] == [("en_marcha", 9000), ("en_marcha", 5000)]


def test_how_far_a_test_is_says_what_it_is_waiting_for() -> None:
    hour = {"protocol": "SA-IA715-HORA", "state": "en_marcha", "asked": 400, "asked_days": 14}
    assert forward_say.how_far({**hour, "have": 116, "days": 2}) == ("116 de 400 partidos", "116 of 400 matches")
    assert forward_say.how_far({**hour, "have": 1240, "days": 9}) == ("1.240 partidos, en 9 de los 14 días que pide", "1,240 matches, in 9 of the 14 days it asks for")
    assert forward_say.how_far({**hour, "state": "pasa", "have": 1900, "days": 14})[0] == "400 partidos"


def test_no_sentence_of_these_says_why_nor_names_a_protocol() -> None:
    short = {"difference_95": (-0.1, -0.01), "value_at_close_95": (-0.1, -0.01)}
    rows = [row(t.protocol, v, looks=n, **(short if "IDEAS" in t.protocol or "636" in t.protocol else {})) for t in ft.TESTS for v, n in (("pasa", 1), ("no_pasa", 1), ("inconcluso", 1), ("inconcluso", 2))]
    pairs = [f(r) for r in rows for f in (forward_say.test, forward_say.after, forward_say.sample)]
    every: dict[str, Any] = dict(zip(pick_risks.RISKS, ["quita", "suma", "no_pesa", "sin_respuesta"] * 6, strict=False))
    for a in (look(**every, moves=pick_risks.RISKS), look(number=6, cup="suma", moves=("cup",)), look()):
        pairs += [forward_say.risks(a), forward_say.after_risks(a, learning_say.MONTHS[2]), forward_say.after_risks(a, None)]
    pairs += [words for about in forward_say.RISKS.values() for words in about] + list(forward_say.ANSWERS.values()) + [forward_say.name(k) for k in (*forward_say.TESTS, *forward_say.OWN)]
    for es, en in pairs:
        assert not say.causal(es) and not say.causal(en) and "SA-" not in es + en and "_" not in es + en and "  " not in es + en, (es, en)
    assert set(forward_say.RISKS) == set(pick_risks.RISKS) and forward_say.counted("long_odds", "tope") == forward_say.LONG and forward_say.counted("doubts", None) is None
