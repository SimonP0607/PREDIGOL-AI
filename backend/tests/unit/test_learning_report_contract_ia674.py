"""C-23 (IA-674): the learning report of a Monday, for the owner alone. The examples UX draws with are made here, by the function that serves the contract, over invented accounts
(``FBI_WRITE_EXAMPLES=1`` rewrites them); the generic tests (``test_intelligence_contract_*.py``) validate them."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any, get_args

import pytest
from scripts import forward_tests

from fbi.api.contracts.intelligence import learning_report as c23
from fbi.api.services import learning_report as service
from fbi.api.services.aftermath import (
    facts,
    forward_say,
    lab_say,
    learning,
    learning_say,
    surprise,
)
from fbi.core.calendar import day_start
from fbi.research import learned, pick_risks

from .test_forward_tests_ia724 import look, row
from .test_learning_report_ia674 import (
    MONDAY,
    NAMES,
    UNTIL,
    account,
    matches,
    unexpected_block,
    verdict,
)
from .test_reading_facts_ia675 import MONDAY as FACTS_MONDAY
from .test_reading_facts_ia675 import UNTIL as FACTS_UNTIL
from .test_reading_facts_ia675 import many

EXAMPLES = Path(__file__).resolve().parents[1] / "fixtures" / "contracts" / "intelligence" / "C-23"
MADE = UNTIL + timedelta(days=1, hours=7, minutes=15)


SIDES = (("Costa Verde", "Puerto Azul"), ("Real Marea", "Atlético Faro"), ("Selva Alta U21", "Río Claro U21"))
"""Invented, by the number of the match; the last one of under-21s."""


def named(n: int) -> dict[str, Any]:
    """A row of ``MATCHES_SQL``."""
    home, away = SIDES[n % len(SIDES)]
    return {"id": n, "kickoff_at": UNTIL - timedelta(days=3), "home_id": 2 * n, "home": home, "is_national": False, "away_id": 2 * n + 1, "away": away, "competition_id": 5,
            "competition": "Liga del Litoral", "country": "Litoral", "flag_url": None}


def served(given: learning.Given) -> c23.LearningReport:
    content = json.loads(json.dumps(learning.report(given)))
    row = {"week": given.week, "version": learning.VERSION, "since": given.since, "until": given.until, "made_at": MADE, "content": content}
    return service.sheet(row, [given.week, given.week - timedelta(days=7)], {m["match"]: named(m["match"]) for m in content["not_expected"]}, moment=MADE + timedelta(minutes=5))


def with_conclusions() -> c23.LearningReport:
    """A study that waits for his yes, a test that ended, an observation, and the eight questions on both sides."""
    red = [unexpected_block(0.13, ["expulsiones", "bajas"]), unexpected_block(0.18, ["expulsiones", "bajas", "domino"], "BTTS", "No"), unexpected_block(0.2, ["expulsiones", "bajas"], "OU", "Under")]
    accounts = [*matches(400, 0.52, unexpected=False), *(account(900 + i, surprise=red[i % 3], happened=i % 3 > 0) for i in range(36))]
    counts = {"waiting": 4, "in_test": 9, "archived": 50, "his_yes": 1}
    return served(learning.Given(MONDAY, UNTIL, accounts, NAMES, [learned.STUDIES[0], learned.STUDIES[2]], [verdict("exito")], counts=counts))


def with_the_facts_of_the_reading() -> c23.LearningReport:
    """The Monday that has the three thousand matches: which kinds of fact say something the page's figure does not."""
    accounts = [*many(1000, 0.62, code="chances_total"), *many(1950, 0.49, code="both_scored", start=1000), *many(1500, 0.40, code="goals_seen", start=3000),
                *many(500, 0.52, code="needs_win", start=5000)]
    return served(learning.Given(FACTS_MONDAY, FACTS_UNTIL, accounts, NAMES))


def with_the_risks_of_a_pick() -> c23.LearningReport:
    """The first report of a month: the risks of a pick measured again, and where each test that waits for a sample stands."""
    measured = look(doubts="quita", rival_absence="suma", price_rising="sin_respuesta", low_league="sin_respuesta", old_figure="sin_respuesta", rumours="sin_respuesta", moves=("cup", "gaps"))
    few = {"old_figure": (19, 1111), "rumours": (14, 1116)}
    for i, r in enumerate(measured["rows"]):
        value = {"quita": -1.9, "suma": 2.1, "no_pesa": round(0.1 * (i % 5) - 0.2, 2), "sin_respuesta": -0.8}[r["answer"]]
        times = 1.58 if r["less_sure"] else round(0.95 + 0.04 * (i % 4), 2)
        r |= {"with": 190 + 13 * i, "without": 940 - 13 * i, "takes": [value, round(value - 0.7, 2), round(value + 0.7, 2)], "moves": [times, round(times * 0.85, 2), round(times * 1.18, 2)],
              "misses": [round(1.5 - 0.4 * i, 1), round(-7.0 - 0.4 * i, 1), round(10.0 - 0.4 * i, 1)]}
        if r["key"] in few:
            r |= {"with": few[r["key"]][0], "without": few[r["key"]][1], "takes": None, "moves": None, "misses": None}
    waiting = {"SA-IA712-IDEAS2": 96, "SA-IA636-COUNTS": 41, "SA-IA722-PRECIO": 11250, "SA-IA722-RAZONES": 88, "SA-IA722-UNITS": 92}
    tests = [row("SA-IA715-HORA", "pasa") | {"answer": None}, *({**row(k, "inconcluso", looks=1), "looks": 0, "have": n, "asked": forward_tests.TESTS[i].sizes[0], "answer": None}
                                                              for i, (k, n) in zip((1, 2, 4, 5, 6), waiting.items(), strict=True))]
    tests.insert(3, row("SA-IA598-COUNTS", "inconcluso"))
    return served(learning.Given(date(2027, 2, 1), day_start(date(2027, 1, 31)), matches(60, 0.65, unexpected=None, until=day_start(date(2027, 1, 31))), NAMES, tests=tests, risks=measured))


def laboratory() -> dict[str, Any]:
    """Where the questions of the laboratory stand on an invented Monday: three answered, one that cannot be, the rest on their way."""
    answered = {"control_mas_selecciones_aciertan_menos": "sustentada", "multidia_difiere_del_mismo_dia": "no_sustentada", "goles_totales_optimista": "al_reves"}
    questions = []
    for i, (code, supposed) in enumerate(lab_say.SUPPOSED.items()):
        state = answered.get(code, "sin_un_lado" if code == "mismo_partido_difiere_de_partidos_distintos" else "en_marcha")
        group = {"sin_un_lado": 0, "en_marcha": 60 + 7 * i}.get(state, 200 + 9 * i)
        came = {"sustentada": {"metric": "hit_rate", "mean_group": 0.094, "mean_baseline": 0.18}, "no_sustentada": {"metric": "hit_rate", "mean_group": 0.171, "mean_baseline": 0.166},
                "al_reves": {"metric": "optimism", "mean_group": 0.036, "mean_baseline": 0.082, "said_group": 0.244, "said_baseline": 0.301}}.get(state, {"metric": "optimism"})
        questions.append({"key": code, "title": supposed[0], "state": state, "group": group, "baseline": 212 if state != "en_marcha" else 75 + 7 * i, "days": 30 if state != "en_marcha" else 19,
                          "asked": 200, "asked_days": 28, **came})
    table = []
    for i, (by, kind) in enumerate(lab_say.KINDS):
        houses = round(0.42 / (1 + i % 6), 4)
        left = round(-0.05 * (1 + i % 6), 4)
        table.append({"by": by, "kind": kind, "combinations": 640 - 31 * i, "days": 41, "enough": 640 - 31 * i >= 200, "houses": houses, "came_in": round(houses + 0.008, 4), "left": left,
                      "left_ci95": [round(left - 0.12, 4), round(left + 0.13, 4)], "announced": round(left - 0.01, 4)})
    return {"version": "parlay-lab-answers-v1", "until": "2027-01-11", "questions": questions, "table": table}


def with_the_parlay_laboratory() -> c23.LearningReport:
    """The Monday the laboratory answers three of its questions."""
    return served(learning.Given(MONDAY, UNTIL, matches(60, 0.65, unexpected=None), NAMES, lab=laboratory()))


def nothing_to_conclude() -> c23.LearningReport:
    return served(learning.Given(MONDAY, UNTIL, matches(60, 0.65, unexpected=None), NAMES))


CASES: dict[str, Callable[[], c23.LearningReport]] = {"con_conclusiones": with_conclusions, "sin_conclusiones": nothing_to_conclude, "con_los_hechos_de_la_lectura": with_the_facts_of_the_reading,
                                                     "con_los_riesgos_de_un_pick": with_the_risks_of_a_pick, "con_el_laboratorio_de_parlays": with_the_parlay_laboratory}


@pytest.mark.parametrize("case", sorted(CASES))
def test_each_example_is_what_the_service_makes(case: str) -> None:
    path, data = EXAMPLES / f"{case}.private.json", CASES[case]().model_dump(mode="json")
    if os.environ.get("FBI_WRITE_EXAMPLES") == "1":
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert json.loads(path.read_text(encoding="utf-8")) == data, f"{path.name}: run with FBI_WRITE_EXAMPLES=1"


def test_the_words_of_the_contract_are_the_ones_the_report_is_made_of() -> None:
    assert set(get_args(c23.Rung)) == set(learning.ORDER) == set(get_args(learned.Rung)) and get_args(c23.QuestionKey) == surprise.QUESTIONS and learning.MOST == c23.MOST
    assert set(get_args(c23.Answer)) == set(get_args(facts.Answer)) == set(learning_say.ANSWERS)


def test_the_questions_are_counted_on_both_sides_and_only_where_they_could_be_answered() -> None:
    row = {q.key: q for q in with_conclusions().questions}
    assert (row["expulsiones"].unexpected.yes, row["expulsiones"].unexpected.answered, row["expulsiones"].others.yes, row["expulsiones"].others.answered) == (36, 36, 0, 400)
    assert row["variable"].unexpected.answered == 0, "nobody knows it: it is not a no"


def test_the_list_of_the_week_has_every_unexpected_match_and_opens_its_account() -> None:
    report = with_conclusions()
    listed = report.unexpected.items
    assert len(listed) == 36 and [m.pct for m in listed] == sorted(m.pct for m in listed) and {m.pct for m in listed} == {13, 18, 20}, "the least likely first"
    first = listed[0]
    assert (first.match.fixture_id, first.match.home.name, first.score.home, first.score.away, first.what.es, first.yes) == (900, "Costa Verde", 1, 2, "gana Puerto Azul", ["expulsiones", "bajas"])
    assert {m.what.es for m in listed} == {"gana Puerto Azul", "no marcan los dos", "menos de 2,5 goles"} and "Under 2.5 goals".lower() in {m.what.en for m in listed}
    none = nothing_to_conclude().unexpected
    assert none.items == [] and none.missing_reason == "sin_datos"


def test_the_table_behind_the_conclusions_says_who_kept_its_word() -> None:
    report = with_conclusions()
    rows = {r.key: r for r in report.figures.items}
    assert {r.about for r in rows.values()} <= set(get_args(c23.About)) == set(learning_say.KINDS)
    away = rows["tramo:BTTS:60-70"]
    assert (away.name.es, away.matches, away.said_pct, away.happened_pct, away.away) == ("Marcan los dos, o no, entre 60 y 70 %", 436, 65.0, 53.2, True)
    assert nothing_to_conclude().figures.items[0].away is False


def test_a_match_that_is_no_more_is_left_out_of_the_list_and_not_out_of_the_count() -> None:
    accounts = [account(900 + i, surprise=unexpected_block()) for i in range(3)]
    content = learning.report(learning.Given(MONDAY, UNTIL, accounts, NAMES))
    row = {"week": MONDAY, "version": learning.VERSION, "since": UNTIL - timedelta(days=7), "until": UNTIL, "made_at": MADE, "content": content}
    told = service.sheet(row, [MONDAY], {n: named(n) for n in (900, 902)}, moment=MADE)
    assert [m.match.fixture_id for m in told.unexpected.items] == [900, 902] and "3 inesperados" in told.head.es
    assert told.unexpected.items[1].what.es == "gana Río Claro Sub-21" and told.unexpected.items[1].what.en == "Río Claro U21 to win", "the names of their page"


def test_the_table_of_the_facts_comes_with_the_monday_that_made_it() -> None:
    look = with_the_facts_of_the_reading().facts
    assert look is not None and look.look == 1 and with_conclusions().facts is None
    assert [(r.key, r.answer, r.said_pct, r.happened_pct) for r in look.rows] == [("goles:both_scored", "no_anade", 50.0, 49.0), ("goles:chances_total", "dice_mas", 50.0, 62.0),
                                                                                  ("goles:goals_seen", "al_reves", 50.0, 40.0), ("goles:needs_win", "sin_respuesta", 50.0, 52.0)]


def test_the_risks_of_a_pick_come_with_the_first_report_of_a_month_ia724() -> None:
    told = with_the_risks_of_a_pick().risks
    assert told is not None and (told.look, told.of, told.sample.es, len(told.rows)) == (1, 6, "1.130 selecciones de 940 partidos", 22) and with_conclusions().risks is None
    rows = {r.code: r for r in told.rows}
    assert [r.code for r in told.rows] == list(get_args(c23.Risk)) == list(pick_risks.RISKS) and set(get_args(c23.Weighs)) == set(get_args(pick_risks.Takes)) == set(forward_say.ANSWERS)
    doubts, cup, news = rows["doubts"], rows["cup"], rows["rumours"]
    assert (doubts.about.es, doubts.name.es, doubts.answer, doubts.answer_text.es, doubts.counted) == (
        "Alineaciones", "jugadores en duda en su equipo", "quita", "Le quita valor que la unidad no contaba", None) and doubts.takes is not None and doubts.takes.high < 0
    assert cup.moves_more and cup.counted is not None and cup.counted.es == "Deja el pick en 0,5 unidades como mucho" and cup.moves is not None and cup.moves.value == 1.58
    assert (news.with_it, news.takes, news.moves, news.misses, news.answer) == (14, None, None, None, "sin_respuesta")
    assert rows["long_odds"].counted is not None and rows["long_odds"].counted.es.startswith("Desde 2,20")


def test_the_tests_that_wait_for_a_sample_come_every_monday_ia724() -> None:
    told = with_the_risks_of_a_pick().tests
    assert told is not None and [t.code for t in told][:2] == ["sa-ia715-hora", "sa-ia712-ideas2"] and set(get_args(c23.Stands)) == set(forward_say.STATES)
    rows = {t.code: t for t in told}
    assert (rows["sa-ia715-hora"].state_text.es, rows["sa-ia715-hora"].have_text.es) == ("Pasó", "400 partidos")
    assert (rows["sa-ia722-precio"].name.es, rows["sa-ia722-precio"].have_text.es, rows["sa-ia722-precio"].have_text.en) == ("Lo que paga la cuota", "11.250 de 25.000 selecciones", "11,250 of 25,000 selections")
    assert rows["sa-ia598-counts"].have_text.es == "450 de 900 partidos" and rows["sa-ia675-hechos"].name.es == "Los hechos de la lectura" and len(told) == 9


def test_a_report_of_before_is_served_without_them_ia724() -> None:
    content = learning.report(learning.Given(MONDAY, UNTIL, [], NAMES))
    old = {k: v for k, v in content.items() if k not in ("tests", "risks")}
    row_ = {"week": MONDAY, "version": learning.VERSION, "since": UNTIL - timedelta(days=7), "until": UNTIL, "made_at": MADE, "content": old}
    told = service.sheet(row_, [MONDAY], {}, moment=MADE)
    assert told.tests is None and told.risks is None and not {"tests", "risks"} & told.model_dump(mode="json").keys()


def test_the_conclusions_come_in_order_with_their_rung() -> None:
    told = with_conclusions().conclusions.items
    assert [c.rung for c in told][:3] == ["su_si", "prueba", "publicado"] and {c.rung for c in told[3:]} == {"observacion"} and len(told) <= c23.MOST
    assert told[0].rung_text.es == "Espera su sí" and told[1].sample.en == "4,153 matches, with the test written before looking at them"
    bare = nothing_to_conclude()
    assert bare.conclusions.items == [] and bare.conclusions.missing_reason == "sin_datos" and bare.moving is None


def test_the_laboratory_comes_every_monday_and_its_answers_are_told_once_ia727() -> None:
    report = with_the_parlay_laboratory()
    (told,) = report.conclusions.items
    assert told.rung == "prueba" and told.text.es == (
        "El laboratorio de parlays contestó 3 de sus 16 preguntas. Se cumple que los de 3 selecciones se ganan menos que los de 2. Se suponía que el método de antes exagera en más "
        "puntos con el total de goles que sin él, y es al revés. Se suponía que los de varios días se ganan distinto que los de un día, y no se ve.")
    assert told.sample.es == "200 combinaciones o más de cada lado, sin ningún partido en común, en 30 días o más" and told.next.es == "No cambia nada por sí solo. Siguen abiertas 12."
    look = report.lab
    assert look is not None and len(look.questions) == 16 and with_conclusions().lab is None
    assert {q.state for q in look.questions} == {"sustentada", "no_sustentada", "al_reves", "sin_un_lado", "en_marcha"} and set(get_args(c23.LabState)) == set(lab_say.STATES)
    assert next(q for q in look.questions if q.state == "en_marcha").have_text.es == "67 y 82 de 200 de cada lado, en 19 de 28 días"
    assert {q.code: q.sides.es for q in look.questions if q.sides is not None} == {
        "control_mas_selecciones_aciertan_menos": "Se ganó el 9,4 %, contra el 18,0 %", "multidia_difiere_del_mismo_dia": "Se ganó el 17,1 %, contra el 16,6 %",
        "goles_totales_optimista": "Decía 24,4 % y se ganó el 20,8 %. En el otro lado decía 30,1 % y se ganó el 21,9 %"}
    two = next(r for r in look.rows if r.code == "selecciones:2")
    assert (two.by, two.name.es, two.houses_pct, two.won_pct, two.announced) == ("selecciones", "2 selecciones", 21.0, 21.8, 11.0) and two.lost.low < two.lost.value == 10.0 < two.lost.high
    assert set(get_args(c23.LabBy)) == {r.by for r in look.rows} and not look.rows[-1].enough
