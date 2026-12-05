"""RP-7.2: the quick reading of a match (``quick-reading-v1``) - four lines written by a template from the plan of six questions, in Spanish
and in English: the selection with its frequency in tenths and never a percentage; the facts in favour with their sample and what their
league does; the contrary fact and what is left of the frequency; what the reading stands on, saying so when the web was not searched. A line
with nothing says so; a figure the plan does not state is not stated; and ``check`` holds every reading to its plan."""

from __future__ import annotations

import itertools
import re
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from scripts import ia_content_plan as script

from fbi.chronicle import plan as v1
from fbi.chronicle import plan_v2 as p2
from fbi.chronicle import plan_v2_report as report
from fbi.chronicle import quick_reading as qr
from fbi.forecasting import figure_text
from fbi.narrative.job import FORBIDDEN, fold
from fbi.stats import team

from .test_chronicle_plan import AT, AWAY, AWAY_ID, COMP, HOME, HOME_ID, inp
from .test_chronicle_plan_v2 import HOME_WIN, LOSING, NOTHING, OVER, STATS, S, context, plan, stat

UNDER = p2.Focus("OU", "Under", 2.5, 0.39, "calibrated_no_market", "r-under")
RAW = replace(HOME_WIN, base="raw")


def lines(p: p2.Plan, lang: str = "es") -> dict[str, str]:
    return {x.code: x.text for x in qr.write(p, lang).lines}


# ── the shape ────────────────────────────────────────────────────────────────────────────────────────────

def test_four_lines_in_their_order_in_both_languages_naming_the_same_facts() -> None:
    p = plan()
    both = qr.both(p)
    assert set(both) == set(qr.LANGS) == {"es", "en"} and qr.VERSION == "quick-reading-v1"
    for lang, reading in both.items():
        assert tuple(x.code for x in reading.lines) == qr.LINES == ("seleccion", "a_favor", "en_contra", "informacion")
        assert (reading.lang, reading.fixture_id, reading.plan_hash) == (lang, p.fixture_id, p.hash)
        assert reading.text.count("\n") == 3 and all(x.text and "\n" not in x.text for x in reading.lines)
        assert qr.check(reading, p) == []
    assert [x.facts for x in both["es"].lines] == [x.facts for x in both["en"].lines], "the same facts in the two languages"
    assert both["es"].as_json()["lines"][0] == {"code": "seleccion", "text": both["es"].lines[0].text, "facts": ["F:r-home"]}
    assert qr.write(p, "es") == qr.write(plan(), "es"), "the same plan, the same four lines"
    with pytest.raises(ValueError, match="lang"):
        qr.write(p, "fr")


def test_it_is_pure_and_written_only_from_the_plan() -> None:
    text = Path(qr.__file__).read_text(encoding="utf-8")
    assert re.findall(r"^(?:from|import) fbi[\w.]*.*$", text, flags=re.M) == ["from fbi.chronicle import plan_v2",
                                                                              "from fbi.narrative.job import FORBIDDEN, fold"]
    assert not re.search(r"psycopg|datetime\.now|\.execute\(|os\.environ|anthropic|random", text)


def test_every_code_the_plan_can_give_has_its_words_in_both_languages() -> None:
    assert set(qr.TREND) == {t.key for t in team.TRENDS}, "a sentence for every trend the documents count"
    assert set(qr.CONCLUSION) == set(p2.STATES) and set(qr.LEVEL) == set(p2.LEVELS) and set(qr.COVERAGE) == set(p2.COVERAGE)
    assert set(qr.SELECTION) == set(p2.RELATION) | {("OU", "Over"), ("OU", "Under"), ("AH", "Home"), ("AH", "Away")}, \
        "every selection the plan can relate a trend to"
    pairs = [*qr.SELECTION.values(), *qr.TREND.values(), *qr.PERIOD.values(), *qr.RECENT.values(), qr.LEAGUE, *qr.LEVEL.values(),
             *qr.CONCLUSION.values(), qr.DESCRIPTIVE, *qr.COVERAGE.values(), qr.LINEUPS, qr.OLD_PRICE]
    assert all(len(pair) == 2 and all(isinstance(t, str) and t for t in pair) for pair in pairs)
    for k, lang in enumerate(qr.LANGS):
        for pair in pairs:
            said = pair[k].format(home="A", away="B", team="A", hits=3, n=9, line="2,5", signed="-0,75", pct=40, level="alto")
            assert FORBIDDEN[lang].search(fold(said)) is None, said
            assert "%" not in said


# ── the selection and its frequency ─────────────────────────────────────────────────────────────────────

def test_the_selection_in_plain_language_with_its_frequency_in_tenths() -> None:
    es, en = qr.write(plan(), "es").lines[0], qr.write(plan(), "en").lines[0]
    assert es.text == "Selección: victoria de Getafe. La estimamos en unas 6 de cada 10 ocasiones." and es.facts == ("F:r-home",)
    assert en.text == "Selection: Getafe win. We estimate it happens about 6 in 10 times." and en.facts == ("F:r-home",)
    assert lines(plan(focus=OVER))["seleccion"] == "Selección: más de 2,5 goles en el partido. La estimamos en unas 6 de cada 10 ocasiones."
    assert lines(plan(focus=OVER), "en")["seleccion"] == "Selection: over 2.5 goals in the match. We estimate it happens about 6 in 10 times."
    assert lines(plan(focus=UNDER))["seleccion"].startswith("Selección: menos de 2,5 goles en el partido. La estimamos en unas 4 de cada 10")
    away = p2.Focus("1X2", "Away", 0.0, 0.2, "calibrated_with_market", "r-away")
    assert lines(plan(focus=away))["seleccion"] == "Selección: victoria de Osasuna. La estimamos en unas 2 de cada 10 ocasiones."
    btts = p2.Focus("BTTS", "No", 0.0, 0.43, "calibrated_no_market", "r-b")
    assert lines(plan(focus=btts), "en")["seleccion"] == "Selection: at least one of the teams does not score. We estimate it happens about 4 in 10 times."
    other = p2.Focus("CORNERS", "Over", 9.5, 0.5, "calibrated_no_market", "r-c")
    assert lines(plan(focus=other))["seleccion"].startswith("Selección: CORNERS Over 9,5."), "a selection the table does not know is named by its codes"


@pytest.mark.parametrize(("p", "es", "left_es", "en", "left_en"), [
    (0.58, "unas 6 de cada 10", "unas 4 de cada 10", "about 6 in 10", "about 4 in 10"),
    (0.55, "unas 6 de cada 10", "unas 4 de cada 10", "about 6 in 10", "about 4 in 10"),
    (0.549, "unas 5 de cada 10", "unas 5 de cada 10", "about 5 in 10", "about 5 in 10"),
    (0.25, "unas 3 de cada 10", "unas 7 de cada 10", "about 3 in 10", "about 7 in 10"),
    (0.45, "unas 5 de cada 10", "unas 5 de cada 10", "about 5 in 10", "about 5 in 10"),
    (0.949, "unas 9 de cada 10", "una de cada 10", "about 9 in 10", "about 1 in 10"),
    (0.95, "más de 9 de cada 10", "menos de 1 de cada 10", "more than 9 in 10", "fewer than 1 in 10"),
    (1.0, "más de 9 de cada 10", "menos de 1 de cada 10", "more than 9 in 10", "fewer than 1 in 10"),
    (0.149, "una de cada 10", "unas 9 de cada 10", "about 1 in 10", "about 9 in 10"),
    (0.15, "unas 2 de cada 10", "unas 8 de cada 10", "about 2 in 10", "about 8 in 10"),
    (0.05, "una de cada 10", "unas 9 de cada 10", "about 1 in 10", "about 9 in 10"),
    (0.049, "menos de 1 de cada 10", "más de 9 de cada 10", "fewer than 1 in 10", "more than 9 in 10"),
    (0.0, "menos de 1 de cada 10", "más de 9 de cada 10", "fewer than 1 in 10", "more than 9 in 10"),
])
def test_a_frequency_is_said_in_tenths_and_what_is_left_adds_up_to_ten(p: float, es: str, left_es: str, en: str, left_en: str) -> None:
    assert (qr.frequency(p, "es"), qr.frequency(p, "es", complement=True)) == (es, left_es)
    assert (qr.frequency(p, "en"), qr.frequency(p, "en", complement=True)) == (en, left_en)
    assert 1 <= qr.tenths(p) <= 9, "never «0 de cada 10» nor «10 de cada 10»"


def test_a_figure_the_plan_does_not_state_is_not_stated_and_neither_is_what_is_left_of_it() -> None:
    for unstated in (RAW, replace(HOME_WIN, p=None), replace(HOME_WIN, reading_id=None)):
        p = plan(focus=unstated)
        for lang, none in (("es", "Todavía no hay una cifra que se pueda dar."), ("en", "There is no figure that can be given yet.")):
            reading = qr.write(p, lang)
            assert reading.lines[0].text.endswith(none) and reading.lines[0].facts == ()
            assert not re.search(r"\d+ (?:de cada|in) 10\b", reading.text), "the model's raw number is no argument: no frequency anywhere"
            assert not any(f.startswith("F:") for x in reading.lines for f in x.facts) and qr.check(reading, p) == []


def test_without_a_selection_the_reading_describes_the_match() -> None:
    p = plan(focus=None)
    es, en = lines(p), lines(p, "en")
    assert es["seleccion"] == "Lectura de Getafe - Osasuna: describe el partido, sin selección."
    assert en["seleccion"] == "Reading of Getafe v Osasuna: it describes the match, with no selection."
    assert es["a_favor"].startswith("Lo que más se aparta de su liga: Getafe ganó 13 de 18 partidos esta temporada")
    assert en["a_favor"].startswith("What departs most from its league: Getafe won 13 of 18 matches this season")
    assert es["en_contra"] == "Sin selección no hay nada que poner en contra."
    assert es["informacion"] == "Información: con búsqueda de noticias; alineaciones sin confirmar. Lectura descriptiva: no habla de ninguna selección."
    assert en["informacion"] == "Information: the news was searched; line-ups not confirmed. A descriptive reading: it is about no selection."
    assert "precio" not in es["informacion"], "a price is the price of a selection"


# ── in favour ───────────────────────────────────────────────────────────────────────────────────────────

def test_in_favour_the_facts_with_their_sample_and_what_their_league_does() -> None:
    es, en = qr.write(plan(), "es").line("a_favor"), qr.write(plan(), "en").line("a_favor")
    assert es.text == ("A favor: Getafe ganó 13 de 18 partidos esta temporada (en su liga pasa en 45 de cada 100); "
                       "Osasuna perdió 11 de 18 partidos esta temporada (en su liga pasa en 38 de cada 100).")
    assert en.text == ("In favour: Getafe won 13 of 18 matches this season (in its league it happens in 45 of 100); "
                       "Osasuna lost 11 of 18 matches this season (in its league it happens in 38 of 100).")
    assert es.facts == en.facts == (S(HOME_ID, "win"), S(AWAY_ID, "loss"))
    over = lines(plan(focus=OVER))["a_favor"]
    assert over == "A favor: en 13 de 18 partidos de Getafe hubo más de 2,5 goles esta temporada (en su liga pasa en 52 de cada 100)."
    under = lines(plan(focus=UNDER), "en")["a_favor"]
    assert under == "In favour: 5 of 18 matches of Osasuna had over 2.5 goals this season (in its league it happens in 52 of 100)."


def test_a_line_tells_two_facts_at_most_the_ones_of_most_weight() -> None:
    p = plan(focus=None)
    assert len(p.answer("que_observamos").facts) == 3 and qr.MAX_FACTS == 2
    told = qr.write(p, "es").line("a_favor")
    assert told.facts == p.answer("que_observamos").facts[:2] and told.text.count(";") == 1


def test_the_period_of_a_fact_is_its_documents() -> None:
    at_home = stat(HOME_ID, "win", 8, 9, 45, context="home")
    away_from = stat(AWAY_ID, "loss", 7, 9, 38, context="away")
    said = lines(plan(stats=(at_home, away_from)))["a_favor"]
    assert "Getafe ganó 8 de 9 partidos en casa esta temporada (en su liga" in said and "Osasuna perdió 7 de 9 partidos fuera de casa esta temporada" in said
    recent = stat(HOME_ID, "win", 5, 5, 45, scope="u5")
    assert "Getafe ganó 5 de 5 partidos, los más recientes (en su liga pasa en 45 de cada 100)" in lines(plan(stats=(recent,)))["a_favor"]
    assert "Getafe won 5 of 5 matches, its latest (in its league it happens in 45 of 100)" in lines(plan(stats=(recent,)), "en")["a_favor"]
    recent_home = stat(HOME_ID, "win", 5, 5, 45, scope="u10", context="home")
    assert ", los más recientes en casa (" in lines(plan(stats=(recent_home,)))["a_favor"]


@pytest.mark.parametrize("trend", list(team.TRENDS), ids=lambda t: t.key)
def test_every_trend_has_a_sentence_with_its_sample_its_line_and_its_league(trend: Any) -> None:
    fact = stat(HOME_ID, trend.key, 14, 18, 40, line=trend.line)
    p = plan(stats=(fact,), focus=None)
    for lang in qr.LANGS:
        reading = qr.write(p, lang)
        said = reading.line("a_favor").text
        assert "Getafe" in said and "14" in said and "18" in said and "40" in said and qr.check(reading, p) == [], said
        if "{line}" in qr.TREND[trend.key][0]:
            assert trend.line is not None and qr.number(trend.line, lang) in said, "a trend of a line names its line"
        else:
            assert trend.key in ("win", "draw", "loss", "btts", "scores", "scores_first", "clean_sheet"), "the ones whose words say it all"
        assert "{" not in said and "  " not in said


def test_the_three_silences_of_what_is_observed_have_three_sentences() -> None:
    nothing = lines(plan(stats=()))
    assert nothing["a_favor"] == "No hay estadísticas de estos equipos todavía."
    assert nothing["en_contra"].startswith("En contra: no hay estadísticas de estos equipos con las que contrastar la selección.")
    near = lines(plan(stats=(stat(HOME_ID, "win", 9, 18, 45),)))
    assert near["a_favor"] == "Ninguna tendencia de los dos equipos se aparta de lo habitual en su liga."
    against_only = lines(plan(stats=(STATS[6],)))
    assert against_only["a_favor"] == "A favor: ninguna tendencia de los dos equipos respalda esta selección."
    assert against_only["en_contra"].startswith("En contra: Getafe perdió 3 de 5 partidos, los más recientes")
    english = lines(plan(stats=()), "en")
    assert english["a_favor"] == "There are no statistics of these teams yet." and "to set against the selection" in english["en_contra"]


# ── against ─────────────────────────────────────────────────────────────────────────────────────────────

def test_against_the_contrary_fact_of_most_weight_and_what_is_left_of_the_frequency() -> None:
    es, en = qr.write(plan(), "es").line("en_contra"), qr.write(plan(), "en").line("en_contra")
    assert es.text == ("En contra: Getafe perdió 3 de 5 partidos, los más recientes (en su liga pasa en 29 de cada 100). "
                       "No se cumple en unas 4 de cada 10 ocasiones.")
    assert en.text == "Against: Getafe lost 3 of 5 matches, its latest (in its league it happens in 29 of 100). It does not happen about 4 in 10 times."
    assert es.facts == en.facts == (LOSING, "F:r-home")
    first, third = qr.write(plan(), "es").lines[0].text, es.text
    assert "unas 6 de cada 10" in first and "unas 4 de cada 10" in third, "the two lines add up to ten"


def test_with_no_trend_against_the_line_says_so_and_never_invents_one() -> None:
    none = qr.write(plan(stats=STATS[:1]), "es").line("en_contra")
    assert none.text == "En contra: ninguna tendencia de los dos equipos va en contra de la selección. No se cumple en unas 4 de cada 10 ocasiones."
    assert none.facts == ("F:r-home",)
    raw = qr.write(plan(stats=STATS[:1], focus=RAW), "es").line("en_contra")
    assert raw.text == "En contra: ninguna tendencia de los dos equipos va en contra de la selección." and raw.facts == ()
    english = qr.write(plan(stats=STATS[:1]), "en").line("en_contra")
    assert english.text == "Against: no trend of the two teams goes against the selection. It does not happen about 4 in 10 times."


def test_a_rumour_a_doubt_or_an_absence_is_not_told_at_this_level() -> None:
    p = plan()
    kinds = {i.kind for i in p.items}
    assert {"news.rumour", "absence.doubtful", "absence.out", "news.confirmed"} <= kinds, "the plan holds them"
    by = p.by_id()
    for lang in qr.LANGS:
        reading = qr.write(p, lang)
        named = {by[f].kind for x in reading.lines for f in x.facts if f in by}
        assert named == {"stat.trend", "unknown.lineups"}, "the trends, and whether the line-ups are known: nothing about a person"
        people = [str(i.params.get("player")) for i in p.items if i.params.get("player")]
        assert people and not any(name in reading.text for name in people)


# ── the information ─────────────────────────────────────────────────────────────────────────────────────

def test_the_fourth_line_says_what_the_reading_stands_on_and_its_conclusion() -> None:
    es, en = qr.write(plan(), "es").line("informacion"), qr.write(plan(), "en").line("informacion")
    assert es.text == ("Información: referencia de precio de 6 casas (cuota justa 1,818); con búsqueda de noticias; alineaciones sin confirmar. "
                       "Lectura informativa con respaldo alto: no es una recomendación.")
    assert en.text == ("Information: price reference of 6 bookmakers (fair odds 1.818); the news was searched; line-ups not confirmed. "
                       "An informative reading with high support: it is not a recommendation.")
    assert es.facts == en.facts == ("P:consenso_vigente", "U:alineaciones")
    confirmed = lines(plan(context=context(lineups_confirmed=True)))["informacion"]
    assert "alineaciones" not in confirmed and confirmed.startswith("Información: referencia de precio de 6 casas (cuota justa 1,818); con búsqueda de noticias. ")


def test_when_the_web_was_not_searched_the_fourth_line_says_so() -> None:
    not_searched = lines(plan(coverage=p2.CoverageIn(False)))["informacion"]
    assert "sin búsqueda de noticias para este partido" in not_searched, "the plan's own words"
    assert "no news search was made for this match" in lines(plan(coverage=p2.CoverageIn(False)), "en")["informacion"]
    unknown = lines(plan(coverage=None))["informacion"]
    assert "no consta si se buscaron noticias para este partido" in unknown and "con búsqueda" not in unknown
    assert "there is no record of a news search for this match" in lines(plan(coverage=None), "en")["informacion"]
    assert "respaldo alto" in unknown, "the level is the plan's: a strong trend, a fact that is proved and a price still stand"
    assert "respaldo medio" in lines(plan(coverage=None, price=None))["informacion"]


def test_the_price_is_a_reference_only_with_three_houses_and_an_old_one_says_it_is_old() -> None:
    two = qr.write(plan(price=p2.PriceIn(2, 0.55, None, AT, 5, 1.95, "Bet365")), "es").line("informacion")
    assert "solo 2 casas dan precio: sin referencia de mercado suficiente" in two.text and "cuota justa" not in two.text
    assert two.facts[0] == "P:consenso_vigente"
    one = plan(price=p2.PriceIn(1, 0.55, None, AT, 5))
    assert "solo 1 casa da precio: sin referencia de mercado suficiente" in lines(one)["informacion"]
    assert "only 1 bookmaker prices it: no sufficient market reference" in lines(one, "en")["informacion"]
    assert "only 2 bookmakers price it" in lines(plan(price=p2.PriceIn(2, 0.55, None, AT, 5)), "en")["informacion"]
    none = qr.write(plan(price=None), "es").line("informacion")
    assert "sin precio de mercado para esta selección" in none.text and "P:consenso_vigente" not in none.facts
    assert "no market price for this selection" in lines(plan(price=None), "en")["informacion"]
    old = lines(plan(price=p2.PriceIn(6, 0.55, 1.818, AT - timedelta(hours=4), 181)))["informacion"]
    assert "referencia de precio de 6 casas (cuota justa 1,818, de hace más de tres horas)" in old
    assert "de hace más" not in lines(plan(price=p2.PriceIn(6, 0.55, 1.818, AT - timedelta(hours=3), 180)))["informacion"]
    undated = lines(plan(price=p2.PriceIn(6, 0.55, 1.818, None, None)), "en")["informacion"]
    assert "(fair odds 1.818, of unknown age)" in undated, "a reference of unknown age is not called fresh, and not called old either"
    assert "(cuota justa 1,818, de antigüedad desconocida)" in lines(plan(price=p2.PriceIn(6, 0.55, 1.818, None, None)))["informacion"]
    odd = qr.write(plan(price=p2.PriceIn(p2.MIN_BOOKS, 1.0, None, AT, 5)), "es").line("informacion")
    assert odd.text.startswith("Información: sin referencia de mercado suficiente; "), "three houses and no fair odds: it is not for the houses"
    assert "solo" not in odd.text and "3" not in odd.text and odd.facts[0] == "P:consenso_vigente", "it is still said of the price"
    assert "Information: no sufficient market reference; " in lines(plan(price=p2.PriceIn(5, 1.0, None, AT, 5)), "en")["informacion"]
    whole = lines(plan(price=p2.PriceIn(4, 0.5, 2.0, AT, 5)))["informacion"]
    assert "(cuota justa 2)" in whole


@pytest.mark.parametrize(("word", "state"), [(None, "informativo"), ("APROBADO", "recomendada"), ("CAUTELA", "cautela"), ("WATCH", "en_estudio"),
                                             ("RECHAZADO", "rechazada"), ("ABSTAIN", "abstencion")])
def test_the_conclusion_is_the_sentence_of_its_state_with_the_level_of_evidence(word: str | None, state: str) -> None:
    decision = None if word is None else p2.DecisionIn(word, "decision-v1")
    for changes, level in (({}, "alta"), ({"coverage": None, "price": None}, "media"), ({"coverage": None, "price": None, "stats": ()}, "baja")):
        p = plan(decision=decision, **changes)
        assert p.answer("que_conclusion").block["template"] == f"{state}_{level}"
        for k, lang in enumerate(qr.LANGS):
            reading = qr.write(p, lang)
            closing = reading.line("informacion").text.rsplit(". ", 1)[1]
            assert closing == qr.CONCLUSION[state][k].format(level=qr.LEVEL[level][k]) and qr.check(reading, p) == []
    informative = lines(plan())["informacion"]
    assert informative.endswith("no es una recomendación.") or state != "informativo"


# ── the control ─────────────────────────────────────────────────────────────────────────────────────────

def variants() -> list[p2.Plan]:
    """Plans of every shape the loader can hand over: each focus, each amount of statistics, price, coverage and context."""
    focuses = (HOME_WIN, OVER, UNDER, RAW, replace(HOME_WIN, p=None), p2.Focus("1X2", "Draw", 0.0, 0.27, "calibrated_no_market", "r-d"),
               p2.Focus("BTTS", "Yes", 0.0, 0.96, "calibrated_with_market", "r-y"), p2.Focus("CORNERS", "Over", 9.5, 0.03, "calibrated_no_market", "r-c"),
               None)
    stats = (STATS, STATS[:1], (STATS[6],), (), (stat(HOME_ID, "win", 9, 18, 45),))
    prices = (p2.PriceIn(6, 0.55, 1.818, AT - timedelta(minutes=20), 20, 1.95, "Bet365"), p2.PriceIn(2, 0.55, None, AT, 5), None,
              p2.PriceIn(9, 0.5, 2.0, AT - timedelta(hours=5), 300), p2.PriceIn(6, 0.55, 1.818, None, None), p2.PriceIn(5, 1.0, None, AT, 5))
    coverages = (p2.CoverageIn(True, AT, 2, 3), p2.CoverageIn(False), None)
    contexts = (context(), NOTHING)
    return [plan(focus=f, stats=s, price=pr, coverage=c, context=ctx)
            for f, s, pr, c, ctx in itertools.product(focuses, stats, prices, coverages, contexts)]


def test_every_reading_of_every_shape_of_plan_passes_its_own_control() -> None:
    plans = variants()
    assert len(plans) == 9 * 5 * 6 * 3 * 2 == 1620
    for p in plans:
        for lang in qr.LANGS:
            reading = qr.write(p, lang)
            assert qr.check(reading, p) == [], (reading.text, p.focus)
            assert len(reading.lines) == 4 and "%" not in reading.text and "{" not in reading.text and "None" not in reading.text
            assert figure_text.check(reading.text, {}, version="forecast-v2").accepted, "no percentage, so nothing to cite"
            assert FORBIDDEN[lang].search(fold(reading.text)) is None


def test_the_control_catches_what_a_reading_must_never_do() -> None:
    p = plan()
    good = qr.write(p, "es")
    assert qr.check(good, p) == []

    def with_line(code: str, **changes: Any) -> qr.Reading:
        return replace(good, lines=tuple(replace(x, **changes) if x.code == code else x for x in good.lines))

    moved = with_line("a_favor", text=good.line("a_favor").text.replace("13 de 18", "14 de 18"))
    assert qr.check(moved, p) == ["a_favor: a number no fact gives (14)"]
    percent = with_line("seleccion", text="Selección: victoria de Getafe. La estimamos en el 58 %.")
    assert set(qr.check(percent, p)) == {"seleccion: a percentage sign", "seleccion: a number no fact gives (58)"}
    certain = with_line("informacion", text=good.line("informacion").text + " Es una victoria segura.")
    assert qr.check(certain, p) == ["informacion: forbidden word 'segura'"]
    shouted = with_line("informacion", text=good.line("informacion").text + " GANARÁ.")
    assert qr.check(shouted, p) == ["informacion: forbidden word 'ganara'"], "read in lower case and without accents, as the verifier reads"
    valuable = replace(qr.write(p, "en"), lines=tuple(replace(x, text=x.text + " Great value.") if x.code == "seleccion" else x for x in qr.write(p, "en").lines))
    assert qr.check(valuable, p) == ["seleccion: forbidden word 'value'"]
    invented = with_line("en_contra", facts=("S:99:win:season:all",))
    assert qr.check(invented, p)[0] == "en_contra: a fact the plan does not hold (S:99:win:season:all)"
    uncited = with_line("a_favor", facts=())
    assert qr.check(uncited, p) == ["a_favor: a number no fact gives (13, 18, 45, 100, 11, 18, 38, 100)"], "a number with no fact named"
    shuffled = replace(good, lines=good.lines[::-1])
    assert "the four lines in their order" in qr.check(shuffled, p)
    assert qr.check(replace(good, lines=good.lines[:3]), p) == ["the four lines in their order"]
    assert qr.check(good, plan(focus=OVER))[0] == "another plan"
    assert qr.check(replace(good, lang="fr"), p) == ["language 'fr'"]


def test_a_name_with_a_number_or_with_a_word_of_the_list_is_a_name() -> None:
    named = v1.build(inp(home="Schalke 04", away="Real Valor 1909", scenarios=None))
    stats = (stat(HOME_ID, "win", 13, 18, 45), stat(AWAY_ID, "loss", 11, 18, 38))
    p = plan(context=named, stats=stats)
    for lang in qr.LANGS:
        reading = qr.write(p, lang)
        assert "Schalke 04" in reading.text and "Real Valor 1909" in reading.text and qr.check(reading, p) == []
    assert AWAY != "Real Valor 1909" and HOME != "Schalke 04"


# ── the report's view of a reading ──────────────────────────────────────────────────────────────────────

def test_the_readings_of_a_plan_are_the_two_languages_each_with_what_its_control_finds() -> None:
    p = plan()
    readings, problems = report.readings_of(p)
    assert readings == qr.both(p) and problems == {"es": [], "en": []}
    assert report.VERSION == "plan-v2-report-v2" and report.SHEET == 50


def sheet_of(*plans: p2.Plan) -> dict[str, Any]:
    """A review sheet as ``report.sheet`` builds it, from plans made by hand: each row is the report's own."""
    return {"version": report.VERSION, "reading_version": qr.VERSION, "at": AT.isoformat(), "focus_mode": "resultado_mas_probable", "asked": 50,
            "with_market": 7, "matches": [report.sheet_row(p) for p in plans]}


def test_a_row_of_the_review_sheet_is_the_plans_reading_with_the_facts_of_each_line_and_what_its_level_stands_on() -> None:
    p = plan()
    row = report.sheet_row(p)
    es, en = qr.write(p, "es"), qr.write(p, "en")
    assert (row["fixture_id"], row["hash"], row["match"]) == (7001, p.hash, {"home": HOME, "away": AWAY, "competition": COMP})
    assert [(x["code"], x["es"], x["en"]) for x in row["lines"]] == [(a.code, a.text, b.text) for a, b in zip(es.lines, en.lines, strict=True)]
    assert [[f["id"] for f in x["facts"]] for x in row["lines"]] == [list(a.facts) for a in es.lines], "the facts each line names, under it"
    cited = {c["id"]: c for c in p.answer("que_lo_respalda").block["citations"]}
    assert all(f == cited[f["id"]] for x in row["lines"] for f in x["facts"]), "each with where it comes from, as the plan cites it"
    assert (row["level"], row["supports"], row["contradicted"]) == ("alta", ["estadistica", "contexto", "precio", "busqueda"], False)
    assert row["problems"] == {"es": [], "en": []}
    weighed = report.sheet_row(plan(stats=(STATS[0], stat(AWAY_ID, "win", 14, 18, 40))))
    assert weighed["contradicted"] is True and weighed["level"] == "media", "a contrary fact that weighs as much: never the high level"
    bare = report.sheet_row(plan(focus=None, stats=(), context=NOTHING, price=None, coverage=None))
    assert (bare["level"], bare["supports"], bare["contradicted"]) == ("baja", [], False)
    assert [x["facts"] for x in bare["lines"]] == [[], [], [], []]


def test_the_review_sheet_shows_each_line_with_the_facts_it_names_and_a_box_to_mark() -> None:
    text = script.render_sheet(sheet_of(plan(), plan(focus=None, stats=())))
    assert text.startswith("# Hoja de revisión de la lectura rápida (quick-reading-v1)")
    assert "Partidos con mercado por jugar: 7. En esta hoja: los 2 primeros por hora de inicio (se pidieron 50; no se eligen)." in text
    assert f"## 1. Getafe - Osasuna ({COMP}) · partido 7001" in text and "## 2. Getafe - Osasuna" in text
    assert text.count("¿algo sin hecho? [ ] no  [ ] sí: ") == 8, "a box under each of the four lines of each match"
    assert "**A favor.** A favor: Getafe ganó 13 de 18 partidos esta temporada" in text and "*In favour: Getafe won 13 of 18 matches this season" in text
    assert f"- hecho `{S(HOME_ID, 'win')}`: fuente {STATS[0].document_id}, muestra 18, conocido el " in text, "where the fact comes from and its sample"
    assert "- hecho `F:r-home`: fuente forecast-v2" in text and "- hecho `P:consenso_vigente`: fuente C-14, muestra 6" in text
    assert text.count("- no nombra ningún hecho") == 3, "the three lines of the match with no statistics and no selection that name nothing"
    assert "Reparos del control automático" not in text
    assert ("Nivel de evidencia del plan: alta. Apoyos: una tendencia fuerte, un hecho de contexto cierto, una referencia de precio suficiente, "
            "una búsqueda web hecha.\n") in text, "what the last sentence of the reading stands on, for the reviewer to check it"
    bare = sheet_of(plan(focus=None, stats=(), context=NOTHING, price=None, coverage=None))["matches"][0]
    assert (bare["level"], bare["supports"]) == ("baja", []) and "Nivel de evidencia del plan: baja. Apoyos: ninguno.\n" in script.render_sheet(
        {**sheet_of(plan()), "matches": [bare]})
    weighed = sheet_of(plan(stats=(STATS[0], stat(AWAY_ID, "win", 14, 18, 40))))["matches"][0]
    assert weighed["contradicted"] is True and "Hay un hecho en contra tan pesado como lo mejor a favor." in script.render_sheet(
        {**sheet_of(plan()), "matches": [weighed]})
    assert "Hay un hecho en contra" not in text
    dirty = sheet_of(plan())
    dirty["matches"][0]["problems"] = {"es": ["a_favor: a number no fact gives (14)"], "en": []}
    assert "**Reparos del control automático (es):** a_favor: a number no fact gives (14)" in script.render_sheet(dirty)
    broken = sheet_of(plan())
    broken["matches"].append({"fixture_id": 7002, "error": "KeyError"})
    named = script.render_sheet(broken)
    assert "## 2. Partido 7002: no se pudo escribir su lectura (KeyError)" in named, "named in its place, never left out in silence"
    assert named.count("¿algo sin hecho? [ ] no  [ ] sí: ") == 4, "and with nothing to review"
