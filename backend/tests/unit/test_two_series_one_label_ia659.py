"""IA-659 (31-dic-2026): the Gran Final of Costa Rica's Apertura, filed by the provider under the label of the final before it.

Cartaginés - Saprissa of 30-dic-2026 is the first leg of the tie that gives the title. Its page said «Final de la segunda ronda · Decide quién
juega la Gran Final», and it had no chronicle: the code's own opening named «la segunda ronda», which the checks of a chronicle read as a round
of a cup and refused, three times in three days, with nobody told. Two things are pinned here: the rules of a day name the match of that day,
and no tie's own words are refused by the checks of the chronicle they open.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.api.audits import one_account as oa
from fbi.api.services.round_names import match_round, round_name
from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions import tie_rules
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_round_words_ia504 import of, refused, ties

LIB = rl.library()
LABEL = "Apertura - Final"
SECOND_PHASE, GRAN_FINAL = (date(2026, 12, 24), date(2026, 12, 27)), (date(2026, 12, 31), date(2027, 1, 3))
"""The days of the two series the provider files under one label, as it stores them (UTC)."""


# ── the rules of a day ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("day", SECOND_PHASE)
def test_the_final_of_the_second_phase_is_read_by_the_rules_of_its_days(day: date) -> None:
    told = rw.told(162, 2026, LABEL, kind="league", on=day)
    assert told is not None and told.words is not None and told.phase == "apertura.final"
    assert (told.words.es, told.words.en, told.words.decides) == ("la final de la segunda fase", "the final of the second phase", "advance")
    assert not told.words.last, "its winner may still have a Gran Final to play"
    named = match_round(162, 2026, LABEL, "domestic_league", day)
    assert named is not None and named.es == "Final de la segunda fase" and named.decides == "advance"


@pytest.mark.parametrize("day", GRAN_FINAL)
def test_the_gran_final_is_read_by_the_rules_of_its_days(day: date) -> None:
    told = rw.told(162, 2026, LABEL, kind="league", on=day)
    assert told is not None and told.words is not None and told.phase == "apertura.gran_final" and told.legs == 2
    assert (told.words.es, told.words.en, told.words.decides, told.words.last) == ("la Gran Final", "the Gran Final", "title", True)
    named = match_round(162, 2026, LABEL, "domestic_league", day)
    assert named is not None and (named.es, named.decides, named.last) == ("Gran Final", "title", True)
    rule = tie_rules.rule_of(162, 2026, LABEL, on=day)
    assert rule is not None and (rule.phase, rule.legs, rule.last) == ("apertura.gran_final", 2, True)


def test_without_a_day_the_label_means_what_it_means_today() -> None:
    """The lists of a competition's rounds have a label and no match: the version in force last."""
    named = round_name(162, 2026, LABEL, "domestic_league")
    assert named is not None and named.es == "Gran Final"
    assert isinstance(answer := LIB.rules_for(162, 2026), rl.Coded) and answer.file.rules.version == 2


def test_the_two_versions_share_the_season_by_their_days() -> None:
    first, second = (f.rules for f in LIB.versions(162))
    assert (first.version, first.valid_to, second.version, second.valid_from) == (1, date(2026, 12, 28), 2, date(2026, 12, 29))
    assert first.state == second.state == "coded", "neither is retired: each reads its own days"
    for day, version in ((date(2026, 8, 1), 1), (date(2026, 12, 28), 1), (date(2026, 12, 29), 2), (date(2027, 5, 20), 2)):
        answer = LIB.rules_for(162, 2026, on=day)
        assert isinstance(answer, rl.Coded) and answer.file.rules.version == version, day
    clausura = rw.told(162, 2026, "Clausura - Final", kind="league", on=date(2027, 5, 19))
    assert clausura is not None and clausura.words is not None and clausura.words.es == "la final de la segunda fase"


def test_the_chronicle_of_the_gran_final_opens_and_stands() -> None:
    """What the pass of the code's chronicle writes of the match of 30-dic-2026, and its checks keep."""
    told = rw.told(162, 2026, LABEL, kind="league", on=GRAN_FINAL[0])
    x = of(162, 2026, LABEL, kind=None, competition="Primera División", home="Cartaginés", away="Deportivo Saprissa", size=4)
    x = replace(x, tie={**x.tie, "told": told})
    pair = basic._intro(x, x.facts)
    assert pair is not None and "Gran Final" in pair[0] and "Gran Final" in pair[1]
    assert refused(pair[0], "es", x) == "" and refused(pair[1], "en", x) == "" and un._same_numbers(pair[0], pair[1], x)
    assert refused("Cartaginés recibe a Deportivo Saprissa en la final de la segunda ronda de la Primera División.", "es", x), "what it said"
    assert refused("Cartaginés recibe a Deportivo Saprissa en las semifinales de la Primera División.", "es", x), "another round is still one"


# ── no tie's own words are refused ────────────────────────────────────────────────────────


def test_the_opening_of_every_tie_passes_the_checks_of_its_chronicle() -> None:
    """Every knock-out round the rulebooks in force name: the opening the code writes of a match of it (``basic._intro``) is kept by the checks
    of any chronicle, in both languages. A word of the file that the checks read as another round leaves its matches without a chronicle."""
    wrong: list[tuple[int, int, str, str, str]] = []
    seen = 0
    for r, season, _t, _p, label in [*ties("league"), *ties("cup")]:
        told = rw.told(r.league_id, season, label, kind="league" if (e := LIB.coverage.entry(r.league_id)) is not None and e.type == "league" else "cup")
        if told is None or told.words is None:
            continue
        seen += 1
        for kind in (None, "first_leg", "single_match"):
            x = of(r.league_id, season, label, kind=kind, competition=r.competition)
            x = replace(x, tie={**x.tie, "told": told})
            pair = basic._intro(x, x.facts)
            assert pair is not None
            for text, lang in ((pair[0], "es"), (pair[1], "en")):
                if why := refused(text, lang, x):
                    wrong.append((r.league_id, season, label, text, why))
            if not un._same_numbers(pair[0], pair[1], x):
                wrong.append((r.league_id, season, label, f"{pair[0]} / {pair[1]}", "the English says other numbers than the Spanish"))
    assert seen > 150
    assert wrong == [], "config/competitions/round_words.yaml: these words are refused by the checks of the chronicle they open"


def test_the_name_of_a_tie_is_a_name_and_nothing_else_is() -> None:
    """The words of the rules are taken out as a name is; what a sentence says besides them is judged as before."""
    trophies = of(1123, 2027, "Final", competition="UAE-Qatar Super Cup")
    trophies = replace(trophies, tie={**trophies.tie, "told": rw.told(1123, 2027, "Final", kind="cup")})
    assert "uno de los cuatro trofeos" in " ".join(trophies.names)
    assert refused("Hull y Derby se enfrentan en la final por uno de los cuatro trofeos de la Supercopa Emiratos-Catar.", "es", trophies) == ""
    assert "numbers not in what it cites" in refused("Hull y Derby se enfrentan en la final por uno de los cinco trofeos.", "es", trophies)
    play_off = of(40, 2026, "Final")
    assert refused("Hull y Derby se enfrentan en los cuartos de final del playoff de ascenso.", "es", play_off), "not the final of the play-off"
    assert un.tie_names({}) == () and un.tie_names(of(39, 2026, "Regular Season - 3").tie) == ()


# ── and when a match has no chronicle, somebody is told ───────────────────────────────────────────────


def test_a_match_with_a_story_to_tell_and_no_chronicle_is_a_difference() -> None:
    """The review of every half an hour asks it of each match of the next hours; a difference that lasts is told to the owner."""
    def reading(state: str | None) -> Any:
        return SimpleNamespace(narrative=None, narrative_state=state, sections=[])

    said = list(oa.of_reading(reading("pending"), (), {}))
    assert [(s.what, s.part, s.value) for s in said] == [("written", "analisis", "yes"), ("written", "cronica", "no")]
    checked, apart = oa.compared(7, said)
    assert checked["written"] == 1 and [d.what for d in apart] == ["written"]
    assert oa.told(apart[0]) == "El análisis tiene los datos del partido y la crónica no está a la vista."
    for state in ("insufficient", None):  # nothing to check of a side, or the readers' chronicle is off: no chronicle is owed
        assert list(oa.of_reading(reading(state), (), {})) == []
