"""IA-674: what the accounts of the matches leave to learn, once a week. The questions are always the same, an observation is looked at only once more and in new matches, and there are
five conclusions at most. Every account here is invented."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from fbi.api.services.aftermath import learning, learning_say, say, surprise
from fbi.core.calendar import day_start
from fbi.research import exp_protocol, learned

MONDAY = date(2027, 1, 18)
UNTIL = day_start(date(2027, 1, 17))
NAMES = {5: ("Liga del Litoral (Litoral)", "Liga del Litoral (Litoral)"), 6: ("Copa del Mar", "Copa del Mar")}


def questions(yes: Iterable[str] = ()) -> list[dict[str, Any]]:
    return [{"key": q, "answer": "si" if q in yes else "no_se_sabe" if q == "variable" else "no", "facts": {}} for q in surprise.QUESTIONS]


def unexpected_block(p: float = 0.17, yes: Iterable[str] = (), market: str = "1X2", selection: str = "Away") -> dict[str, Any]:
    return {"unexpected": True, "least": {"market": market, "selection": selection, "p": p}, "questions": questions(yes)}


RESULT = {"result": {"home": 1, "away": 2}}


def account(n: int, *, days: float = 3.0, happened: bool = True, market: str = "BTTS", p: int = 6500, unexpected: bool | None = False, competition: int = 5, chronicle: bool = False,
            until: datetime = UNTIL, content_chronicle: Mapping[str, Any] | None = None, **content: Any) -> learning.Account:
    """A match with one thing told, ``days`` before the end of the week."""
    told = [{"market": market, "outcome": "yes", "line": None, "p": p, "happened": happened, "in_chronicle": chronicle}]
    return learning.Account(n, until - timedelta(days=days), competition, {
        "expected": told, "reading": None, "played": None, "happened": RESULT, "chronicle": content_chronicle,
        "surprise": None if unexpected is None else unexpected_block() if unexpected else {"unexpected": False, "least": None, "questions": questions()}, **content}, None)


def matches(n: int, share: float, **given: Any) -> list[learning.Account]:
    """``n`` matches in which what was told at 65 % happened in ``share`` of them."""
    start = given.pop("start", 0)
    return [account(start + i, happened=i < round(share * n), **given) for i in range(n)]


def given(accounts: Iterable[learning.Account], **more: Any) -> learning.Given:
    return learning.Given(MONDAY, UNTIL, list(accounts), NAMES, **more)


def keys(content: Mapping[str, Any]) -> list[tuple[str, str]]:
    return [(c["key"], c["rung"]) for c in content["conclusions"]]


# ── the questions ─────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("p", "name"), [(0.31, "0-50"), (0.5, "50-60"), (0.65, "60-70"), (0.799, "70-80"), (0.8, "80-100"), (1.0, "80-100")])
def test_the_band_a_probability_falls_in(p: float, name: str) -> None:
    assert learning.band(p, learning.BANDS) == name


def test_every_figure_of_a_match_is_read_in_its_groups() -> None:
    """The six questions, each with the figure that was said before the match: the page's of what an idea says, and not the idea's."""
    fact = {"weight": 1}
    content = {
        "expected": [{"market": "OU", "outcome": "over", "line": 2.5, "p": 6100, "happened": False, "in_chronicle": True}, {"market": "cards", "outcome": "over", "line": 3.5, "p": 7200,
                                                                                                                          "happened": None, "in_chronicle": False}],
        "reading": [{"idea": "superior", "side": "home", "held": True, "for": [fact, fact]}, {"idea": "abierto", "side": None, "held": False, "for": [fact]},
                    {"idea": "corners_altos", "side": None, "held": True, "for": [fact, fact]}],
        "played": {"home": {"eleven": {"missed": [{"id": 2}]}}, "away": {"eleven": None}}, "surprise": unexpected_block(),
        "chronicle": {"by": "modelo", "with_line_ups": False, "with_news": 6}}
    seal = {"stated": [{"market": "1X2", "line": 0, "calibrated": True, "p": {"Home": 5500, "Draw": 2500, "Away": 2000}},
                       {"market": "OU", "line": 2.5, "calibrated": True, "p": {"Over": 6100, "Under": 3900}}],
            "line_ups": {"home": {"expected": {"eleven": [[1, 9500], [2, 7100]]}}, "away": {"expected": {"eleven": [[3, 9900]]}}}}
    rows = {(str(t.group), round(t.said, 4), t.happened) for t in learning.told(learning.Account(7, UNTIL, 5, content, seal))}
    assert rows == {("tramo:OU:60-70", 0.61, 0.0), ("liga:5", 0.61, 0.0), ("cronica", 0.61, 0.0), ("cronica:alineacion:sin", 0.61, 0.0), ("cronica:noticias:con", 0.61, 0.0),
                    ("cronica:autor:modelo", 0.61, 0.0), ("idea:superior:con", 0.55, 1.0), ("idea:abierto:sin", 0.61, 0.0),
                    ("once:90-100", 0.95, 1.0), ("once:70-90", 0.71, 0.0), ("inesperado", round(518 / 6301, 4), 1.0)}
    assert learning.told(learning.Account(8, UNTIL, 5, {"expected": None, "reading": None, "played": None, "surprise": None}, None)) == []


# ── the ladder ────────────────────────────────────────────────────────────────────────────────────

def test_what_is_away_from_its_word_is_an_observation() -> None:
    content = learning.report(given(matches(400, 0.50)))
    assert set(keys(content)) == {("tramo:BTTS:60-70", "observacion"), ("liga:5", "observacion"), ("inesperado", "observacion")}, "and nobody was surprised in 400 matches: that is away too"
    first = next(c for c in content["conclusions"] if c["key"] == "tramo:BTTS:60-70")
    assert (first["figures"]["said"], first["figures"]["happened"], first["figures"]["matches"], first["figures"]["until"]) == (0.65, 0.5, 400, UNTIL.isoformat())
    assert first["es"] == "Cuando la página daba entre 60 y 70 % a que marcaran los dos, o a que no, pasó 50 de cada 100 veces; decía 65." and first["sample_es"] == "400 partidos"


@pytest.mark.parametrize("accounts", [
    matches(400, 0.65, unexpected=None),                    # keeps its word
    matches(400, 0.63, unexpected=None),                    # two points: not worth a conclusion
    matches(45, 0.30, unexpected=None),                     # too few matches
    matches(400, 0.50, days=40.0, unexpected=None)])        # of longer ago than four weeks
def test_what_keeps_its_word_or_has_no_sample_says_nothing(accounts: list[learning.Account]) -> None:
    content = learning.report(given(accounts))
    assert content["conclusions"] == [] and learning_say.NOTHING[0] in learning_say.message(content)[1]


def seen_before(key: str = "tramo:BTTS:60-70", *, matches_: int = 200, happened: float = 0.5, until: datetime = UNTIL - timedelta(days=14)) -> dict[str, Any]:
    return {"conclusions": [{"key": key, "rung": "observacion", "figures": {"until": until.isoformat(), "matches": matches_, "said": 0.65, "happened": happened}}], "held_back": []}


def test_an_observation_is_looked_at_again_only_in_the_matches_that_came_after() -> None:
    old = matches(400, 0.40, days=20.0, unexpected=None)
    few = learning.report(given([*old, *matches(199, 0.50, start=1000, unexpected=None)], earlier=[seen_before()]))
    assert "tramo:BTTS:60-70" in few["waiting"] and not [k for k in keys(few) if k[0] == "tramo:BTTS:60-70"], "199 new matches are not the 200 that showed it"
    enough = learning.report(given([*old, *matches(200, 0.50, start=1000, unexpected=None)], earlier=[seen_before()]))
    assert ("tramo:BTTS:60-70", "se_repite") in keys(enough) and enough["waiting"] == []
    assert next(c["figures"]["matches"] for c in enough["conclusions"] if c["rung"] == "se_repite") == 200


@pytest.mark.parametrize(("share", "happened"), [(0.65, 0.5), (0.62, 0.5), (0.50, 0.8)])
def test_what_does_not_happen_again_is_closed(share: float, happened: float) -> None:
    """It kept its word, it fell short of being sure, or it was away on the other side."""
    content = learning.report(given(matches(200, share, unexpected=None), earlier=[seen_before(happened=happened)]))
    assert ("tramo:BTTS:60-70", "no_se_repite") in keys(content)
    told = next(c for c in content["conclusions"] if c["rung"] == "no_se_repite")
    assert told["next_es"] == "Queda cerrada: en partidos nuevos no volvió a pasar."


def closed(days: int) -> dict[str, Any]:
    """The report that closed it, whose matches ended so many days ago."""
    return {"conclusions": [{"key": "tramo:BTTS:60-70", "rung": "no_se_repite", "figures": {"until": (UNTIL - timedelta(days=days)).isoformat(), "matches": 200, "said": 0.65, "happened": 0.64}}],
            "held_back": []}


def test_what_was_looked_at_twice_is_not_observed_anew_for_four_weeks() -> None:
    accounts = matches(400, 0.45, days=2.0, unexpected=None)
    assert "tramo:BTTS:60-70" not in [k for k, _ in keys(learning.report(given(accounts, earlier=[seen_before(), closed(7)])))]
    assert ("tramo:BTTS:60-70", "observacion") in keys(learning.report(given(accounts, earlier=[seen_before(until=UNTIL - timedelta(days=60)), closed(29)])))


def study(n: int, rung: learned.Rung = "publicado") -> learned.Study:
    return replace(learned.STUDIES[0], key=f"estudio:{n}", rung=rung)


def test_five_at_most_the_further_up_first_and_the_rest_wait() -> None:
    accounts = matches(400, 0.50)
    content = learning.report(given(accounts, studies=[study(i) for i in range(6)] + [study(9, "su_si")]))
    assert keys(content) == [("estudio:9", "su_si"), *((f"estudio:{i}", "publicado") for i in range(4))]
    assert [c["key"] for c in content["held_back"]] == ["estudio:4", "estudio:5"], "an observation is not kept waiting: it is made again next Monday"
    after = learning.report(given(accounts, studies=[study(i) for i in range(6)] + [study(9, "su_si")], earlier=[content]))
    assert keys(after)[:2] == [("estudio:4", "publicado"), ("estudio:5", "publicado")] and len(after["conclusions"]) == 5 and after["held_back"] == []
    assert not {k for k, r in keys(after) if r != "observacion"} & {k for k, _ in keys(content)}, "each is told once"


def test_a_conclusion_is_told_again_only_when_it_moves_up() -> None:
    first = learning.report(given([], studies=[study(1, "su_si")]))
    assert keys(learning.report(given([], studies=[study(1, "su_si")], earlier=[first]))) == []
    assert keys(learning.report(given([], studies=[study(1, "su_si"), study(1, "publicado")], earlier=[first]))) == [("estudio:1", "publicado")]


def test_a_conclusion_that_moved_before_it_was_told_is_told_as_it_stands() -> None:
    """IA-703, read in a rehearsal of the first report: «the correction is tested and waits for your yes», of one that had failed its second test that same evening."""
    yes, later = replace(study(1, "su_si"), on=date(2027, 1, 1)), replace(study(1, "adelante"), on=date(2027, 1, 1))
    assert learned.standing([yes, study(2), later]) == [later, study(2)] or learned.standing([yes, study(2), later]) == [study(2), later]
    assert learned.standing([later, study(1, "su_si")]) == [later], "by its day, whatever the order they are written in"
    first = learning.report(given([], studies=learned.standing(learned.STUDIES)))
    assert sorted((c["key"], c["rung"]) for c in (*first["conclusions"], *first["held_back"])) == [("estudio:alarma_de_calibracion", "publicado"), ("estudio:ambos_marcan_alto", "adelante"), ("estudio:hipotesis_sin_prueba", "seguimiento"),
                                   ("estudio:la_cifra_de_ayer", "publicado"), ("estudio:la_cifra_hasta_la_ultima_hora", "adelante"),
                                   ("estudio:la_cronica_y_quien_juega", "se_repite"), ("estudio:lineas_del_club", "publicado"), ("estudio:lo_que_acompana_a_los_goles", "publicado"), ("estudio:lo_que_la_pagina_no_mira", "prueba"),
                                   ("estudio:lo_que_paga_la_cuota", "adelante")]


def test_a_study_that_was_seen_twice_is_told_once_and_the_next_report_can_be_made() -> None:
    """IA-704: «se repite» is also a rung of the observations of the accounts, that carry the day they were looked up to. A study has none."""
    first = learning.report(given([], studies=[study(1, "se_repite")]))
    assert keys(first) == [("estudio:1", "se_repite")]
    second = learning.report(given([], studies=[study(1, "se_repite")], earlier=[first]))
    assert keys(second) == [] and second["waiting"] == []


# ── what comes from elsewhere ─────────────────────────────────────────────────────────────────────

def verdict(answer: str, **more: Any) -> dict[str, Any]:
    return {"id": 3, "experiment": "EXP-E4", "title": "Modelo jerárquico de tarjetas", "verdict": answer, "n": 4153, "mean": -0.01, "low": -0.02, "high": -0.001, "at": UNTIL + timedelta(hours=9),
            **more}


def test_what_a_test_answered() -> None:
    done = learning.report(given([], verdicts=[verdict("exito")]))["conclusions"][0]
    assert (done["key"], done["rung"], done["es"]) == ("prueba:EXP-E4:3", "prueba", "El modelo nuevo de tarjetas acierta más que el que usa la página, en la mayoría de las ligas.")
    assert done["next_es"] == "Sigue la propuesta para su sí." and done["sample_es"] == "4.153 partidos, con la prueba escrita antes de mirarlos"
    closed = learning.report(given([], verdicts=[verdict("abandono")]))["conclusions"][0]
    assert closed["es"] == "El modelo nuevo de tarjetas no acierta más que el que usa la página." and closed["next_es"] == "La página sigue igual. Se vuelve a mirar solo con datos nuevos."
    without = learning.report(given([], verdicts=[verdict("insuficiente", mean=None, low=None, high=None)]))
    assert without["conclusions"] == [] and without["tests_without_sample"] == 1 and "una prueba corrió y aún no tiene muestra" in learning_say.message(without)[1]


def test_every_test_of_the_plan_has_its_answer_in_plain_words() -> None:
    """IA-707: the owner read «Modelo jerárquico de tarjetas: no cumplió lo que pedía su prueba», which says how it ended and not what was found out."""
    describe = {"EXP-E7", "EXP-E8"}  # they measure, and ask nothing
    assert set(learning_say.ANSWERED) == set(exp_protocol.EXPERIMENTS) - describe
    for which, (yes, no) in learning_say.ANSWERED.items():
        assert learning_say.verdict(which, "x", True) == yes != no == learning_say.verdict(which, "x", False)
        for text in (*yes, *no):
            assert text.endswith(".") and not say.causal(text) and "EXP" not in text and "logar" not in text
    assert learning_say.verdict("EXP-E99", "Otra cosa", False)[0] == "«Otra cosa»: no cumplió lo que pedía su prueba."


def test_what_the_alarm_withdrew() -> None:
    row: dict[str, Any] = {"id": 8, "market": "BTTS", "criteria": {"n": 3000, "matches": 1500, "said": 0.552, "happened": 0.498, "off": True, "worse": False}}
    told = learning.report(given([], withdrawals=[row]))["conclusions"][0]
    assert told["rung"] == "seguimiento" and told["es"] == (
        "La alarma retiró una corrección de ambos marcan: se apartaba de lo que pasó más de lo que da el azar (decía 55,2 de cada 100 y pasó 49,8).")
    worse = learning.report(given([], withdrawals=[{**row, "market": "CORNERS", "criteria": {**row["criteria"], "off": False}}]))["conclusions"][0]
    assert "acertaba menos que la cifra que corregía" in worse["es"]
    studies = [study(1, "su_si"), study(2, "prueba"), study(3, "adelante"), study(4, "seguimiento"), *(study(n, "publicado") for n in (5, 6, 7))]
    whole = learning.report(given([], studies=studies, verdicts=[verdict("abandono")], withdrawals=[row]))
    rungs = [c["rung"] for c in whole["conclusions"]]
    assert rungs == ["su_si", "prueba", "prueba", "adelante", "seguimiento"] and whole["conclusions"][-1]["key"] == "alarma:8", (
        "what happened that week does not wait behind a study of an earlier day")
    assert [c["rung"] for c in whole["held_back"]] == ["seguimiento", "publicado", "publicado", "publicado"]


# ── in words ──────────────────────────────────────────────────────────────────────────────────────

FIGURES = {"n": 900, "matches": 1234, "said": 0.612, "happened": 0.55}


@pytest.mark.parametrize(("key", "es"), [
    ("tramo:1X2:0-50", "Cuando la página daba menos de 50 % al resultado más probable, pasó 55 de cada 100 veces; decía 61,2."),
    ("tramo:corners:80-100", "Cuando la página daba 80 % o más a los córners que anunciaba, pasó 55 de cada 100 veces; decía 61,2."),
    ("liga:5", "En Liga del Litoral (Litoral), lo que la página daba por más probable pasó 55 de cada 100 veces; decía 61,2."),
    ("idea:superior:con", "Cuando la lectura tenía dos hechos o más a favor de que un equipo era mejor, pasó 55 de cada 100 veces; la cifra de la página decía 61,2."),
    ("idea:cerrado:sin", "Cuando la lectura no tenía dos hechos a favor de un partido con menos de tres goles, pasó 55 de cada 100 veces; la cifra de la página decía 61,2."),
    ("once:70-90", "De los jugadores a los que nuestra cuenta de la víspera daba entre 70 y 90 % de ser titulares, lo fueron 55 de cada 100; decía 61,2."),
    ("cronica", "Lo que anunció la crónica pasó 55 de cada 100 veces; decía 61,2."),
    ("cronica:alineacion:sin", "Lo que anunció la crónica escrita antes de la alineación oficial pasó 55 de cada 100 veces; decía 61,2."),
    ("cronica:noticias:con", "Lo que anunció la crónica con noticias del partido pasó 55 de cada 100 veces; decía 61,2."),
    ("cronica:autor:codigo", "Lo que anunció la crónica escrita por reglas pasó 55 de cada 100 veces; decía 61,2."),
    ("inesperado", "Fueron inesperados 55 de cada 100 partidos; lo normal son 61,2.")])
def test_every_group_is_said_in_plain_words(key: str, es: str) -> None:
    told = learning_say.group(key, FIGURES, NAMES)
    assert told[0] == es and "55" in told[1] and "61.2" in told[1] and not any(say.causal(t) for t in told)


def test_a_league_is_called_in_each_language_by_its_own_name() -> None:
    names = {7: ("Copa del Emperador (Japón)", "Emperor's Cup (Japan)")}
    assert learning_say.name("liga:7", names) == names[7] and learning_say.name("liga:8", names) == ("—", "—")
    es, en = learning_say.group("liga:7", FIGURES, names)
    assert es.startswith("En Copa del Emperador (Japón), lo que") and en.startswith("In Emperor's Cup (Japan), what")


def test_no_sentence_of_the_report_says_why() -> None:
    texts = [t for s in learned.STUDIES for t in (s.es, s.en, s.next_es, s.next_en)]
    texts += [t for pair in (*learning_say.FOLLOWS.values(), learning_say.NOTHING) for t in pair]
    texts += [t for passed in (True, False) for t in (*learning_say.verdict("EXP-E99", "x", passed), *learning_say.after_verdict(passed))]
    texts += [t for off in (True, False) for t in learning_say.withdrawn("OU", 0.5, 0.4, off)]
    assert not [t for t in texts if say.causal(t)] and set(learning_say.RUNGS) == set(learning.ORDER)


def test_the_message_of_a_monday() -> None:
    accounts = [*matches(100, 0.65, unexpected=False), *matches(8, 0.65, start=500, unexpected=True)]
    counts = {"waiting": 3, "in_test": 1, "archived": 50, "his_yes": 0}
    title, text = learning_say.message(learning.report(given(accounts, studies=[learned.STUDIES[0]], counts=counts, earlier=[seen_before("liga:6")])))
    assert title == "Informe de aprendizaje de la semana"
    assert text.startswith("Del 10 de enero al 16 de enero: 108 partidos con cuenta; 8 inesperados (7,4 de cada 100; lo normal son 8,2).\n\n1. Publicado. De lo que distingue a un club")
    assert text.endswith("En camino: una observación espera partidos nuevos para mirarse otra vez, una hipótesis está en prueba o en cola, 3 esperan muestra o su prueba escrita y la regla archivó "
                         "50 hipótesis.")
    assert "—" not in text and "IA-" not in text and "EXP-" not in text, "no code of ours in what he reads"


def test_the_week_told_is_the_one_that_has_its_firm_accounts() -> None:
    """From Sunday to Saturday: the matches of the Sunday before the report have none yet."""
    content = learning.report(given([account(1, days=0.5), account(2, days=6.9), account(3, days=7.1), account(4, days=-0.2)]))
    assert content["accounts"]["matches"] == 2


def test_the_list_of_the_week_is_of_its_matches_and_of_no_other_week() -> None:
    accounts = [account(1, surprise=unexpected_block(0.19)), account(2, unexpected=False), account(3, unexpected=None), account(4, surprise=unexpected_block(0.08, ["gol_temprano"], "BTTS", "Yes")),
                account(5, days=9.0, unexpected=True)]
    listed = learning.report(given(accounts))["not_expected"]
    assert [(m["match"], m["least"]["p"], m["yes"], m["goals"]) for m in listed] == [(4, 0.08, ["gol_temprano"], {"home": 1, "away": 2}), (1, 0.19, [], {"home": 1, "away": 2})]


def test_the_figures_of_every_group_looked_at_are_told_and_not_only_the_ones_that_are_away() -> None:
    accounts = [*matches(400, 0.50, unexpected=None), *matches(60, 0.56, start=1000, p=5600, market="OU", competition=6, unexpected=None), *matches(49, 0.7, start=2000, p=8500, unexpected=None)]
    content = learning.report(given(accounts))
    rows = {r["key"]: r for r in content["figures"]}
    assert list(rows) == ["tramo:OU:50-60", "tramo:BTTS:60-70", "liga:6", "liga:5"], "question by question, in the order of the page; 49 matches are too few to be told"
    assert (rows["tramo:BTTS:60-70"]["away"], rows["tramo:OU:50-60"]["away"]) == (True, False) and rows["tramo:OU:50-60"]["matches"] == 60
    assert rows["tramo:OU:50-60"]["name_es"] == "Goles, entre 50 y 60 %" and rows["liga:6"]["name_es"] == "Copa del Mar"
    assert {c["key"] for c in content["conclusions"]} <= {k for k, r in rows.items() if r["away"]}
    assert learning.report(given(matches(49, 0.1, unexpected=None)))["figures"] == []


@pytest.mark.parametrize(("key", "es"), [("tramo:1X2:0-50", "Resultado, menos de 50 %"), ("tramo:goals_1h:80-100", "Goles antes del descanso, 80 % o más"),
                                         ("idea:superior:con", "La lectura, con dos hechos o más a favor de que un equipo era mejor"), ("idea:cerrado:sin", "La lectura, sin dos hechos a favor de un partido con menos "
                                                                                                                                                            "de tres goles"),
                                         ("once:90-100", "Titulares esperados, 90 % o más"), ("cronica", "Lo que anunció la crónica"),
                                         ("cronica:alineacion:con", "Lo que anunció la crónica escrita con la alineación oficial"), ("inesperado", "Partidos inesperados")])
def test_each_group_has_its_name(key: str, es: str) -> None:
    assert learning_say.name(key, NAMES)[0] == es and not say.causal(learning_say.name(key, NAMES)[1]) and learning_say.place(key) >= (0, 0)


def test_how_a_chronicle_was_made_is_asked_apart_ia695() -> None:
    """«Aprender acerca de cómo se hizo la crónica y qué resultados dio»: the same things it announced, by whether it had the line-ups, whether it had news and who wrote it."""
    early = {"by": "modelo", "with_line_ups": False, "with_news": 0}
    late = {"by": "codigo", "with_line_ups": True, "with_news": 3}
    accounts = [*matches(120, 0.65, chronicle=True, unexpected=None, content_chronicle=early), *matches(120, 0.35, start=500, chronicle=True, unexpected=None, content_chronicle=late),
                *matches(60, 0.65, start=900, unexpected=None, content_chronicle=early)]
    rows = {r["key"]: r for r in learning.report(given(accounts))["figures"] if r["key"].startswith("cronica")}
    assert list(rows) == ["cronica", "cronica:alineacion:con", "cronica:alineacion:sin", "cronica:noticias:con", "cronica:noticias:sin", "cronica:autor:modelo", "cronica:autor:codigo"]
    assert rows["cronica"]["matches"] == 240 and {rows[k]["matches"] for k in list(rows)[1:]} == {120}, "a match whose chronicle announced nothing says nothing of how it was made"
    assert rows["cronica:alineacion:con"]["away"] and not rows["cronica:alineacion:sin"]["away"]
    assert learning.ways(None) == () and {k for way in (early, late) for k in learning.ways(way)} == {f"cronica:{k}" for k in learning_say.MADE}


def test_the_studies_are_dated_and_told_whole_somewhere() -> None:
    assert len({(s.key, s.rung) for s in learned.STUDIES}) == len(learned.STUDIES) and all(s.on >= date(2026, 12, 31) and s.where and s.sample_es for s in learned.STUDIES)
    assert datetime.now(UTC).date() >= min(s.on for s in learned.STUDIES)
