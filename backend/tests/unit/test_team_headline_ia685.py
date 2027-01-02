"""The headline of a team, one a day at most (IA-685): the rule, on stories built in memory. How it is written, read and taken back is
``tests/integration/test_team_headline_db_ia685.py``."""

from __future__ import annotations

import importlib.util
import re
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import get_args

import pytest

from fbi.api.contracts.news import NewsStatus
from fbi.news import general
from fbi.news import team_headline as rule
from fbi.newsdesk import team_headline
from fbi.newsdesk.reads import Bundle, Entity, Labels
from fbi.newsdesk.team_headline import LONGEST, VERSION, Certainty, Headline
from tests.unit import news_contract_world as world

AT = world.AT
TRABZONSPOR, TOTTENHAM, ARSENAL = 771, 772, 773


def told(headline: str = "Richarlison ficha por el Trabzonspor tras salir del Tottenham", *, key: str = "st-gen-richarlison", kind: str = "transfer", level: str = "dos_origenes",
         outlets: int = 2, hours: float = 3, teams: tuple[tuple[int, str, str], ...] = ((TRABZONSPOR, "Trabzonspor", "protagonista"), (TOTTENHAM, "Tottenham", "mencionado")),
         front_page: bool = False, english: str | None = "Richarlison joins Trabzonspor after leaving Tottenham", summary: str = "El delantero deja el Tottenham y firma hasta 2029.",
         status: str = "activa", publish: str = "link") -> Bundle:
    """A story of the front page, told by ``outlets`` of them, the first ``hours`` ago."""
    s = world.general_text(world.story(key, level=level, category="fichajes", at=AT - timedelta(minutes=5), headline=headline, summary=summary, headline_en=english,
                                       status=status, reason=None if status == "activa" else "lo pidió el dueño"))
    items = [world.item(1000 + n, key, f"Medio {n}", f"https://medio{n}.invalid/nota", seen=AT - timedelta(minutes=10), published=AT - timedelta(hours=hours) + timedelta(minutes=n),
                        level="link") for n in range(outlets)]
    entities = [Entity(i.id, "team", tid, name, role, "alias", Decimal("0.8")) for i in items for tid, name, role in teams]
    return replace(world.bundle(s, items, entities, publish={i.id: publish for i in items}), labels=Labels(kind, "media", front_page))


def one(b: Bundle, **official: bool) -> rule.Candidate | None:
    return rule.candidate(b, at=AT, official=official)


def said(b: Bundle) -> rule.Candidate:
    c = one(b)
    assert c is not None
    return c


# ── which story may be one ────────────────────────────────────────────────────────────────────

def test_a_story_of_the_front_page_is_the_headline_of_the_teams_it_is_about() -> None:
    c = said(told())
    assert c.teams == {TRABZONSPOR, TOTTENHAM}, "whoever follows the club he leaves wants to know too"
    assert c.said == Headline(0, date(2026, 11, 21), AT, "st-gen-richarlison", "Richarlison ficha por el Trabzonspor tras salir del Tottenham",
                              "Richarlison joins Trabzonspor after leaving Tottenham", "transfer", "CONFIRMED", "Medio 0", 2, False)
    assert c.first_at == AT - timedelta(hours=3), "since the first outlet told it"


@pytest.mark.parametrize(("level", "outlets", "certainty"), [
    ("oficial", 1, "CONFIRMED"), ("dos_origenes", 2, "CONFIRMED"), ("declaracion", 2, "CONFIRMED"), ("declaracion", 1, "PROBABLE"), ("un_medio", 1, "PROBABLE"),
    ("rumor", 4, None), (None, 3, None)])
def test_a_rumour_is_no_headline_and_the_rest_say_how_sure_they_are(level: str | None, outlets: int, certainty: str | None) -> None:
    assert rule.certainty_of(level, outlets) == certainty
    c = one(told(level=level or "rumor", outlets=outlets)) if level else None
    assert (c.said.certainty if c else None) == certainty


@pytest.mark.parametrize(("changes", "why"), [
    ({"hours": 25}, "told since yesterday: whoever follows the team knows it"),
    ({"headline": "R" * (LONGEST + 1)}, "it does not fit in the notice of a phone"),
    ({"status": "retirada"}, "the owner withdrew it"),
    ({"publish": "none"}, "none of its articles may be shown now"),
    ({"headline": "El delantero del Trabzonspor, detenido por violencia de género", "kind": "other", "front_page": True}, "nobody is woken by a phone with an accusation"),
    ({"summary": "La fiscalía pidió prisión para el delantero.", "kind": "other", "front_page": True}, "nor by one that only its sentence tells"),
])
def test_what_is_never_a_headline(changes: dict[str, object], why: str) -> None:
    assert one(told(**changes)) is None, why  # type: ignore[arg-type]


def test_a_story_with_no_words_of_ours_or_of_another_reader_is_none() -> None:
    b = told()
    assert one(replace(b, labels=None)) is None, "only the sweep of general news says what kind of news it is and judged how striking"
    assert one(replace(b, story=replace(b.story, headline_es=None))) is None


def test_an_english_headline_that_does_not_fit_is_left_out_and_the_spanish_stays() -> None:
    c = said(told(english="R" * (LONGEST + 1)))
    assert c.said.en is None and c.said.es.startswith("Richarlison")


def test_the_page_of_the_club_or_the_league_is_who_tells_it_when_there_is_one_and_else_the_first() -> None:
    b = told(level="oficial", outlets=3)
    c = rule.candidate(b, at=AT, official={"medio2.invalid": True})
    assert c is not None and c.said.source == "Medio 2" and said(b).said.source == "Medio 0"


def test_the_words_are_those_of_football_of_colombia() -> None:
    assert said(told("El portero del Trabzonspor vuelve al once en la jornada 18", kind="absence")).said.es != "El portero del Trabzonspor vuelve al once en la jornada 18"


# ── of which teams ────────────────────────────────────────────────────────────────────────────�

def test_only_a_transfer_is_news_of_the_other_clubs_and_only_of_the_ones_its_headline_names() -> None:
    three = ((TRABZONSPOR, "Trabzonspor", "protagonista"), (TOTTENHAM, "Tottenham", "mencionado"), (ARSENAL, "Arsenal", "mencionado"))
    assert said(told(teams=three)).teams == {TRABZONSPOR, TOTTENHAM}, "Arsenal is in the page and not in the headline"
    missed = told("Onuachu se pierde el partido ante el Tottenham", kind="absence", teams=three, summary="Lo confirmó el Trabzonspor.")
    assert said(missed).teams == {TRABZONSPOR}, "the rival of a match somebody misses: it is no news of his"


def test_a_story_is_of_the_team_its_words_or_its_man_speak_of() -> None:
    """Read of the 32 stories of the last week of 2026: the page of one named the country a coach left before, and that of another a club for a rule of FIFA."""
    two = ((TOTTENHAM, "Tottenham", "protagonista"), (ARSENAL, "Arsenal", "protagonista"))
    assert said(told("Postecoglou descarta fichajes del Tottenham en enero", kind="statement", teams=two)).teams == {TOTTENHAM}, "the headline names one of them"
    assert said(told("Postecoglou descarta fichajes en enero", kind="statement", teams=two, summary="El técnico del Tottenham no quiere refuerzos.")).teams == {TOTTENHAM}, "or its sentence"
    nobody = told("La FIFA podrá multar hasta con seis meses de salario", kind="discipline", teams=((ARSENAL, "Arsenal", "protagonista"),), summary="La norma rige desde el 1 de enero.")
    assert said(nobody).teams == frozenset(), "a rule of everybody is no news of the club a page took as an example"
    hurt = told("Kulusevski se pierde el derbi ante el Arsenal", kind="absence", teams=((TOTTENHAM, "Tottenham", "protagonista"), (ARSENAL, "Arsenal", "mencionado")), summary="Lo dijo el club.")
    assert said(hurt).teams == frozenset(), "nobody says whose player he is"
    man = [Entity(i.id, "player", 9, "D. Kulusevski", "protagonista", "alias", Decimal("0.8"), seen_as="Dejan Kulusevski") for i in hurt.shown()]
    assert said(replace(hurt, entities=[*hurt.entities, *man])).teams == {TOTTENHAM}, "the page does: he is the man of the headline, and his is the club it is about"


@pytest.mark.parametrize(("headline", "clubs", "named"), [
    ("América de Cali mejora el salario de Luis Quiñones", {1: ("America de Cali",), 2: ("Deportivo Cali",)}, {1}),
    ("Manchester City ficha a Kobbie Mainoo", {1: ("Manchester United",), 2: ("Manchester City",)}, {2}),
    ("El Real Madrid cede a Endrick", {1: ("Real Madrid",), 2: ("Atletico Madrid", "Atlético de Madrid")}, {1}),
    ("Endrick pasa del Real Madrid al Atlético de Madrid", {1: ("Real Madrid",), 2: ("Atletico Madrid", "Atlético de Madrid")}, {1, 2}),
    ("El Atlético Mineiro anuncia a Hulk", {1: ("Atletico-MG", "Atlético Mineiro"), 2: ("Botafogo",)}, {1}),
    ("Inter Miami presenta a su refuerzo", {1: ("Inter",), 2: ("Inter Miami",)}, {2}),
    ("Lamine Yamal renueva hasta 2031", {1: ("Barcelona",)}, set()),
])
def test_a_headline_names_the_club_it_says_most_of(headline: str, clubs: dict[int, tuple[str, ...]], named: set[int]) -> None:
    assert general.clubs_named(headline, clubs) == named


# ── one a day, once ───────────────────────────────────────────────────────────────────────────�

def of(team: int, c: rule.Candidate) -> Headline:
    return replace(c.said, team_id=team)


def test_the_biggest_story_of_a_team_is_its_headline() -> None:
    small = said(told(key="st-gen-uno", level="un_medio", outlets=1))
    sure = said(told("Trabzonspor presenta a su nuevo técnico", key="st-gen-dos", kind="coach", outlets=2))
    big = said(told("Trabzonspor, campeón de la Copa", key="st-gen-tres", kind="stakes", level="un_medio", outlets=1, front_page=True))
    got = {h.team_id: h.news_id for h in rule.choose([small, sure, big], today={}, before={})}
    assert got == {TRABZONSPOR: "st-gen-tres", TOTTENHAM: "st-gen-uno"}, "of the front page first, then confirmed, then by how many tell it"


def test_a_second_story_takes_its_place_the_same_day_only_when_it_is_bigger() -> None:
    first = said(told(key="st-gen-uno", outlets=2))
    other = said(told("Trabzonspor presenta a su nuevo técnico", key="st-gen-dos", kind="coach", outlets=6))
    big = said(told("Trabzonspor, campeón de la Copa", key="st-gen-tres", kind="stakes", front_page=True))
    today = {TRABZONSPOR: of(TRABZONSPOR, first), TOTTENHAM: of(TOTTENHAM, first)}
    assert rule.choose([first, other], today=today, before={}) == [], "more outlets do not change what was told"
    assert [(h.team_id, h.news_id) for h in rule.choose([first, big], today=today, before={})] == [(TRABZONSPOR, "st-gen-tres")]


def test_a_headline_that_no_longer_stands_leaves_its_place_to_another() -> None:
    gone, other = said(told(key="st-gen-uno")), said(told("Trabzonspor presenta a su nuevo técnico", key="st-gen-dos", kind="coach", level="un_medio", outlets=1))
    today = {TRABZONSPOR: of(TRABZONSPOR, gone)}
    assert [h.news_id for h in rule.choose([other], today=today, before={}) if h.team_id == TRABZONSPOR] == ["st-gen-dos"], "smaller, and the only one that stands"
    assert rule.choose([], today=today, before={}) == []


def test_its_own_words_put_right_are_written_again_and_nothing_else_is() -> None:
    now = said(told())
    today = {TRABZONSPOR: of(TRABZONSPOR, now), TOTTENHAM: of(TOTTENHAM, now)}
    assert rule.choose([now], today=today, before={}) == []
    right = said(told("Richarlison firma con el Trabzonspor y deja el Tottenham"))
    assert {(h.team_id, h.es) for h in rule.choose([right], today=today, before={})} == {(t, "Richarlison firma con el Trabzonspor y deja el Tottenham")
                                                                                        for t in (TRABZONSPOR, TOTTENHAM)}


def test_a_story_is_told_to_a_team_once_and_again_only_when_it_is_confirmed() -> None:
    sure = said(told())
    maybe = said(told(level="un_medio", outlets=1))
    key = sure.said.news_id
    told_before: dict[tuple[int, str], Certainty] = {(TRABZONSPOR, key): "PROBABLE", (TOTTENHAM, key): "CONFIRMED"}
    assert [h.team_id for h in rule.choose([sure], today={}, before=told_before)] == [TRABZONSPOR]
    assert [h.team_id for h in rule.choose([maybe], today={}, before=told_before)] == []


# ── the words of others ─────────────────────────────────────────────────────────────────────────

def test_whoever_sends_it_reads_two_tables_and_of_the_stories_five_columns() -> None:
    """What the messenger's user of the database has to be given: nothing of an article, its author or its source."""
    assert set(re.findall(r"\bnews\.[a-z_]+", team_headline.STANDING_SQL)) == {"news.team_headlines", "news.stories"}
    assert set(re.findall(r"\bs\.([a-z_]+)", team_headline.STANDING_SQL)) == {"story_key", "version", "status", "headline_es", "level"}


def test_its_words_are_those_of_the_news() -> None:
    path = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "0220_team_headlines.py"
    spec = importlib.util.spec_from_file_location("migration_0220", path)
    assert spec is not None and spec.loader is not None
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.KINDS == general.TYPES and (migration.revision, migration.down_revision) == ("0220", "0222")
    assert set(get_args(Certainty)) < set(get_args(NewsStatus)) and VERSION == "team-headline-v1"
