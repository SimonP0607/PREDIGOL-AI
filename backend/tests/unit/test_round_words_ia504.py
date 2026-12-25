"""IA-504: what a knock-out tie is called and what it decides, by the competition's rules (``fbi.competitions.round_words``), and how the
chronicles tell it. Pure: the repository's rulebooks and words."""

from __future__ import annotations

import fnmatch
from typing import Any

import pytest
from pydantic import ValidationError

from fbi.api.services import story
from fbi.api.services.round_names import round_name
from fbi.competitions import round_words as rw
from fbi.competitions import rules as rl
from fbi.competitions.context import reading_of
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_user_narrative import F, inp

LIB = rl.library()


def ties(kind: str) -> list[tuple[rl.CompetitionRules, int, rl.Tournament, rl.Phase, str]]:
    """Every knock-out round of the rulebooks in force: rules, season, tournament, phase and a label of the provider's."""
    out: list[tuple[rl.CompetitionRules, int, rl.Tournament, rl.Phase, str]] = []
    for file in LIB.files:
        entry = LIB.coverage.entry(file.rules.league_id)
        for season in file.rules.seasons:
            answer = LIB.rules_for(file.rules.league_id, season)
            if entry is None or entry.type != kind or not isinstance(answer, rl.Coded) or answer.file is not file:
                continue
            out.extend((file.rules, season, t, p, label.replace("*", "1")) for t, p in file.rules.phases() if p.format == "knockout"
                       for label in p.rounds)
    return out


# ── the file ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_every_tie_of_a_league_has_its_name() -> None:
    """A rulebook of a league that is added with a play-off says here what the play-off is, or that its label says it."""
    unsaid = [(r.league_id, season, f"{t.key}.{p.key}", label) for r, season, t, p, label in ties("league")
              if (told := rw.told(r.league_id, season, label)) is not None and told.words is None]
    assert len(ties("league")) > 100
    assert unsaid == [], "config/competitions/round_words.yaml: no words for these ties, nor in the title of their league"


CALLED_BY_THEIR_LABEL = {(137, "trentaduesimi"), (137, "sedicesimi"), (147, "speeldag_6")}
"""Rounds with fewer clubs than their label says and called so all the same by the competition: more clubs come in later."""


def test_a_cup_round_its_label_does_not_name_has_words() -> None:
    wrong = [(r.league_id, season, f"{t.key}.{p.key}", label, p.teams) for r, season, t, p, label in ties("cup")
             if (reading := reading_of(label)) is not None and reading.teams is not None and p.teams is not None and reading.teams != p.teams
             and rw.told(r.league_id, season, label) is None and (r.league_id, p.key) not in CALLED_BY_THEIR_LABEL]
    assert wrong == [], "the label says one size and the rules another: config/competitions/round_words.yaml says what the round is"


def test_every_key_is_a_round_of_the_rulebooks() -> None:
    """Words nobody reads are words nobody checks: a phase renamed in its rulebook is renamed here."""
    for league, words in rw.words_file().competitions.items():
        phases = [(t.key, p) for f in LIB.versions(league) for t, p in f.rules.phases() if p.format == "knockout"]
        for key in (*words.rounds, *words.title):
            ref, _, label = key.partition("/")
            tournament, _, phase = ref.rpartition(".")
            mine = [p for t, p in phases if p.key == phase and tournament in ("", t)]
            assert mine, f"{league}: no knock-out phase is called {ref!r}"
            assert not label or any(fnmatch.fnmatchcase(label, pattern) or pattern.endswith("*") for p in mine for pattern in p.rounds), \
                f"{league}: {ref} has no round {label!r}"


@pytest.mark.parametrize("wrong", [
    {"es": "final del playoff", "en": "the play-off final"},  # no article
    {"es": "la final", "en": "the final", "decides_es": "una plaza"},  # in one language only
    {"es": "la final", "en": "the final", "said": ["final"]},  # not the title's, and no word that says of what
    {"es": "la final", "en": "the final", "said": ["last"], "title": True},  # no such round
])
def test_words_that_say_half_are_refused(wrong: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        rw.Words(**wrong)


def test_a_tie_that_gives_a_division_names_it() -> None:
    tie = {"es": "el playoff por una plaza en {to}", "en": "the play-off for a place in {to}"}
    said = {"schema": "round-words/1", "checked_at": "2026-12-22", "ties": {"place": tie}}
    file = rw.RoundWordsFile.model_validate({**said, "competitions": {1: {"to": {"es": "la Serie A", "en": "Serie A"}, "rounds": {"x": "place"}}}})
    assert file.words(1, "x").es == "el playoff por una plaza en la Serie A" and file.words(1, "x").en == "the play-off for a place in Serie A"
    for competition in ({"rounds": {"x": "place"}}, {"rounds": {"x": "nothing"}}, {}, {"title": ["x"], "rounds": {"x": tie}}):
        with pytest.raises(ValidationError):
            rw.RoundWordsFile.model_validate({**said, "competitions": {1: competition}})


# ── what is told of a label ──────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("league", "season", "label", "es", "en", "decides"), [
    (824, 2027, "Round of 32", "la ronda preliminar", "the preliminary round", "quién juega los octavos de final"),  # the Emir Cup's, of 8 clubs
    (40, 2026, "Final", "la final del playoff de ascenso", "the final of the promotion play-offs", "una plaza en la Premier League la próxima temporada"),
    (78, 2026, "Final", "el playoff por una plaza en la Bundesliga", "the play-off for a place in the Bundesliga",
     "una plaza en la Bundesliga la próxima temporada"),
    (88, 2026, "Semi-finals", "la semifinal del playoff europeo", "the semi-final of the European play-offs",
     "quién juega la final del playoff europeo"),
    (136, 2026, "Relegation Round", "el playout por la permanencia", "the relegation play-out", "quién sigue en la Serie B y quién desciende"),
    (240, 2026, "Final", "la final del Clausura", "the Clausura final", None),  # the provider's label has no Clausura…
    (240, 2026, "Clausura - Final", "el repechaje por el ascenso", "the play-off for the second promotion place",
     "el segundo ascenso a la Primera A"),  # … and calls so the tie that comes after
    (253, 2026, "Semi-finals", "las finales de conferencia", "the conference finals", None),
    (2, 2026, "Round of 32", "el playoff de acceso a octavos de final", "the knockout phase play-offs", None),
    (848, 2026, "Playoff round", "el playoff de acceso a la fase liga", "the play-off round", "una plaza en la fase liga"),
    (99, 2026, "Promotion Play-offs - Semi-finals", "las semifinales del playoff de ascenso", "the semi-finals of the promotion play-offs",
     "quién juega la final del playoff de ascenso a la J1"),  # the last part of the label
    (99, 2026, "Promotion Play-offs", "el playoff de ascenso", "the promotion play-offs", "quién sigue en el playoff de ascenso a la J1"),
])
def test_what_a_tie_is(league: int, season: int, label: str, es: str, en: str, decides: str | None) -> None:
    told = rw.told(league, season, label)
    assert told is not None and told.words is not None and told.phase is not None
    assert (told.words.es, told.words.en, told.words.decides_es) == (es, en, decides)


@pytest.mark.parametrize(("league", "season", "label"), [
    (39, 2026, "Regular Season - 3"), (2, 2026, "League Stage - 4"), (2, 2026, "Round of 16"), (97, 2026, "Final"), (143, 2026, "Round of 32"),
    (262, 2026, "Apertura - Final"), (239, 2026, "Clausura - Final"), (128, 2026, "Clausura - Semi-finals"), (103, 2026, "Regular Season - 30"),
    (1168, 2026, "Final"), (None, 2026, "Final"), (40, None, "Final"), (40, 2026, None), (40, 2026, " "),
])
def test_a_label_that_says_it_is_left_alone(league: int | None, season: int | None, label: str | None) -> None:
    assert rw.told(league, season, label) is None


@pytest.mark.parametrize(("league", "season", "label", "named"), [
    (262, 2023, "Apertura - Final", True), (239, 2025, "Clausura - Final", True),  # the rulebook of another season has them for the title
    (254, 2026, "Final", True), (299, 2026, "Clausura - Final", True), (304, 2026, "Apertura - Play Offs", True),  # no rulebook: «labels»
    (475, 2027, "Final", True),  # a rulebook that does not have the final yet
    (253, 2024, "Final", True), (253, 2024, "Semi-finals", False),  # the MLS's, and its conference finals
    (40, 2024, "Final", False), (136, 2024, "Final", False), (240, 2025, "Final", False), (103, 2026, "Final", False),
])
def test_a_season_with_no_rulebook_keeps_only_the_labels_of_the_title(league: int, season: int, label: str, named: bool) -> None:
    assert rw.told(league, season, label) == (None if named else rw.RoundTold(None))


def test_last_seasons_play_offs_have_the_same_names_where_they_were_the_same() -> None:
    final = rw.told(40, 2025, "Final")
    assert final is not None and final.words is not None and final.words.es == "la final del playoff de ascenso"
    changed = rw.told(89, 2025, "Quarter-finals")  # the Eerste Divisie had one more round
    assert changed == rw.RoundTold(None)
    assert rw.told(40, 2029, "Final") == rw.RoundTold(None), "a season after the rulebooks we have is not one of before them"


@pytest.mark.parametrize(("league", "label", "es", "en"), [
    (40, "Final", "Final del playoff de ascenso", "Final of the promotion play-offs"),
    (78, "Final", "Playoff por una plaza en la Bundesliga", "Play-off for a place in the Bundesliga"),
    (253, "Semi-finals", "Finales de conferencia", "Conference finals"),
    (103, "Final", "Eliminatoria", "Knock-out tie"),  # no rulebook
])
def test_the_name_alone_for_a_list(league: int, label: str, es: str, en: str) -> None:
    name = round_name(league, 2026, label, "domestic_league")
    assert name is not None and (name.es, name.en) == (es, en)


def test_a_round_its_label_names_has_no_other_name() -> None:
    assert round_name(39, 2026, "Regular Season - 3", "domestic_league") is None
    assert round_name(143, 2026, "Round of 32", "domestic_cup") is None and round_name(None, None, None) is None
    assert rw.Words(es="la Fase 1B", en="Phase 1B", title=True).label("en") == "Phase 1B"
    final = round_name(40, 2026, "Final", "domestic_league")
    assert final is not None and final.decides_es == "una plaza en la Premier League la próxima temporada"


def test_a_tie_of_a_league_nobody_describes_has_no_name() -> None:
    assert isinstance(LIB.rules_for(72, 2026), rl.NotCoded), "Brazil's Serie B of 2026: no rulebook"
    assert rw.told(72, 2026, "Final") == rw.RoundTold(None)
    assert rw.told(103, 2026, "Final") == rw.RoundTold(None)
    assert rw.told(9_999_999, 2026, "Final", kind="league") == rw.RoundTold(None) and rw.told(9_999_999, 2026, "Final", kind="cup") is None
    assert rw.told(9_999_999, 2026, "Regular Season - 2", kind="league") is None


# ── how the chronicles tell it ───────────────────────────────────────────────────────────────────────────────────────


def of(league: int, season: int, label: str, *, kind: str | None = "single_match", competition: str = "Championship", home: str = "Hull",
       away: str = "Derby", size: int | None = None, facts: tuple[story.Fact, ...] = ()) -> un.NarrativeInput:
    told = rw.told(league, season, label, kind="league")
    tie = {**({"kind": kind} if kind else {}), **({"round_size": size} if size else {}), **({"told": told} if told else {})}
    return inp(news=(), home=home, away=away, competition=competition, tie=tie, caps={"summary": 2, "home": 3, "away": 3},
               facts=(F("P:fixture", "summary", "match_intro", competition=competition, round=label), *facts))


def refused(text: str, lang: str, x: un.NarrativeInput, section: str = "summary") -> str:
    return un.check_sentence(un.SentenceOut(text=text, refs=["P:fixture"]), lang=lang, section=section, inp=x) or ""


def test_the_model_is_given_the_name_and_not_the_label() -> None:
    kind = F("P:dossier.context", "summary", "match_kind", kind="final")
    promotion = of(40, 2026, "Final", facts=(kind,))
    intro, match = (f["params"] for f in promotion.body()["facts"])
    assert intro["round"] is None and intro["round_es"] == "la final del playoff de ascenso" and match["kind"] == "knockout"
    assert un.LAST_NEVER in intro["tie_never"] and un.NOT_THE_TITLE in intro["tie_never"] and "this is the final" not in intro["tie_never"]
    assert [f["params"].get("round") for f in promotion.body(spelled=False)["facts"]] == ["Final", None], "the story keeps the provider's label"
    unsaid = of(72, 2026, "Final", kind="first_leg", facts=(kind,))
    intro, match = (f["params"] for f in unsaid.body()["facts"])
    assert intro["round"] is None and intro["round_es"] == intro["round_en"] == un.ROUND_UNSAID and match["kind"] == "knockout"
    assert intro["tie_es"] == un.TIE_SAID["first_leg"][0]
    title = of(253, 2026, "Final", competition="Major League Soccer", facts=(kind,))
    intro, match = (f["params"] for f in title.body()["facts"])
    assert intro["round_es"] == "la final de la MLS Cup" and match["kind"] == "final" and un.NOT_THE_TITLE not in intro["tie_never"]


@pytest.mark.parametrize(("text", "lang"), [
    ("Hull y Derby se enfrentan en la final de la Championship.", "es"),
    ("Es una final a partido único, con el título en juego para ambos equipos.", "es"),
    ("Es un partido a partido único en el que cada equipo juega por el título de la competición.", "es"),
    ("Hull y Derby se enfrentan en los cuartos de final del playoff de ascenso.", "es"),
    ("Hull y Derby se enfrentan en la final del playoff de ascenso: el ganador avanza a la siguiente ronda.", "es"),
    ("Hull and Derby meet in the final of the Championship.", "en"),
    ("Hull and Derby meet in a single match for the title.", "en"),
])
def test_a_play_off_is_never_told_as_the_leagues_final(text: str, lang: str) -> None:
    assert refused(text, lang, of(40, 2026, "Final")), text


@pytest.mark.parametrize(("text", "lang"), [
    ("Hull y Derby se enfrentan en la final del playoff de ascenso de la Championship, a partido único.", "es"),
    ("Hull y Derby juegan la final por el ascenso, a partido único.", "es"),
    ("Hull and Derby meet in the final of the promotion play-offs of the Championship, a single-match tie.", "en"),
])
def test_its_own_name_stands(text: str, lang: str) -> None:
    assert refused(text, lang, of(40, 2026, "Final")) == ""


def test_a_tie_with_no_name_is_told_without_one() -> None:
    x = of(72, 2026, "Final", kind="first_leg", competition="Serie B", home="Atletico Goianiense", away="Vila Nova", size=4)
    for text in ("Atlético Goianiense recibe a Vila Nova en la final de la Serie B.", "Atlético Goianiense recibe a Vila Nova en una semifinal.",
                 "Atlético Goianiense recibe a Vila Nova con el título en juego."):
        assert refused(text, "es", x), text
    assert refused("Atlético Goianiense recibe a Vila Nova en el partido de ida de una eliminatoria de la Serie B.", "es", x) == ""


def test_a_cup_round_may_be_told_by_its_size_when_it_has_it() -> None:
    third = of(45, 2026, "Round of 64", competition="FA Cup")
    assert refused("Hull recibe a Derby en la tercera ronda de la FA Cup, a partido único.", "es", third) == ""
    assert refused("Hull recibe a Derby en los treintaidosavos de final de la FA Cup, a partido único.", "es", third) == ""
    second = of(45, 2026, "Round of 128", competition="FA Cup")  # 40 clubs
    assert refused("Hull recibe a Derby en la segunda ronda de la FA Cup, a partido único.", "es", second) == ""
    assert "that is not the match's own" in refused("Hull recibe a Derby en la ronda de 128 de la FA Cup.", "es", second)


@pytest.mark.parametrize(("x", "es", "en"), [
    (of(40, 2026, "Final"), "El partido decide una plaza en la Premier League la próxima temporada.",
     "The match decides a place in the Premier League next season."),
    (of(136, 2026, "Final", kind="first_leg"), "La eliminatoria decide una plaza en la Serie A la próxima temporada.",
     "The tie decides a place in Serie A next season."),
    (of(136, 2026, "Final"), "La eliminatoria decide una plaza en la Serie A la próxima temporada.",  # its rules give it two legs
     "The tie decides a place in Serie A next season."),
    (of(40, 2026, "Semi-finals", kind=None), "El cruce decide quién juega la final del playoff de ascenso a la Premier League.",
     "The tie decides who plays in the final of the promotion play-offs to the Premier League."),
])
def test_what_the_tie_decides_is_the_codes_to_tell(x: un.NarrativeInput, es: str, en: str) -> None:
    told = un.decides_told(x)
    assert told is not None and (told["es"]["text"], told["en"]["text"]) == (es, en)
    assert told["es"]["refs"] == ["P:fixture"] and told["es"]["by"] == un.BY_CODE
    assert [s["text"] for s in un.code_told(x)["es"]] == [es], "at the end of the lead"


def test_nothing_is_decided_without_a_rule_that_says_it() -> None:
    for x in (of(72, 2026, "Final"), of(253, 2026, "Final"), of(97, 2026, "Final"), of(39, 2026, "Regular Season - 3")):
        assert un.decides_told(x) is None


@pytest.mark.parametrize(("x", "es", "en"), [
    (of(40, 2026, "Final"), "Hull y Derby se enfrentan en la final del playoff de ascenso de la Championship, a partido único.",
     "Hull and Derby meet in the final of the promotion play-offs of Championship, a single-match tie."),
    (of(78, 2026, "Final", kind="first_leg", competition="Bundesliga"),
     "Hull recibe a Derby en la ida del playoff por una plaza en la Bundesliga.",
     "Hull hosts Derby in the first leg of the play-off for a place in the Bundesliga."),
    (of(824, 2027, "Round of 32", competition="Emir Cup"), "Hull recibe a Derby en la ronda preliminar de la Emir Cup, a partido único.",
     "Hull hosts Derby in the preliminary round of Emir Cup, a single-match tie."),
    (of(240, 2026, "Final", kind="second_leg", competition="Primera B"),
     "Hull recibe a Derby en la vuelta de la final del Clausura de la Primera B.",
     "Hull hosts Derby in the second leg of the Clausura final of Primera B."),
    (of(72, 2026, "Final", kind="second_leg", competition="Serie B"), "Hull recibe a Derby en la vuelta de una eliminatoria de la Serie B.",
     "Hull hosts Derby in the second leg of a tie of Serie B."),
    (of(72, 2026, "Final", competition="Serie B"), "Hull y Derby se enfrentan en la Serie B, a partido único.",
     "Hull and Derby meet in Serie B, a single-match tie."),
])
def test_the_basic_chronicles_first_sentence(x: un.NarrativeInput, es: str, en: str) -> None:
    pair = basic._intro(x, x.facts)
    assert pair is not None and pair[:2] == (es, en)
    assert refused(es, "es", x) == "" and refused(en, "en", x) == "", "and it passes the checks of any chronicle"


def test_a_stage_the_provider_calls_what_it_is_not_has_its_own_name() -> None:
    """The cuadrangulares of Colombia's women's league are filed as «Promotion Group», and nobody goes up from them (IA-514's rulebook)."""
    named = round_name(712, 2026, "Promotion Group - 4", "domestic_league")
    assert named is not None and (named.es, named.en) == ("Cuadrangulares · Jornada 4", "Quadrangular · Matchday 4")
    assert round_name(712, 2026, "Regular Season - 4", "domestic_league") is None
    assert round_name(712, 2026, "Final", "domestic_league") is None, "the final of its title is called by its label"
    assert {p.stage_called for f in rl.library().files for _t, p in f.rules.phases()} - {None} == set(rw.words_file().stages)
