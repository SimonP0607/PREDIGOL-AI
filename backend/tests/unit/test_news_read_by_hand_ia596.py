"""IA-596 (fifth axis): what the reading by hand of the first sweeps found - a headline that says as done what is only offered, the name of somebody private, a
crime told by one outlet - and the four types of news that waited for that reading. Nothing here is the text of a real page."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import news_reader
from fbi.news import general as g
from fbi.news import sweep

from .test_news_general_ia585 import CHECK, OK, SEEN, TEXT, TITLE, entry, looked, told

AT = datetime(2026, 12, 27, 12, tzinfo=UTC)
SAID = "Tomás Palacios pasó por el quirófano; su expareja pidió respeto para la familia."


def test_the_second_look_says_first_what_the_page_leaves_open_and_who_is_private() -> None:
    order = list(g.CHECK_SCHEMA["properties"]["checks"]["items"]["required"])
    assert order.index("left_open") < order.index("headline_fault") and order.index("private") < order.index("headline_fault"), "asked before it judges"
    assert g.CHECK_VERSIONS[-1] == g.CHECK_VERSION and len(set(g.CHECK_VERSIONS)) == 3, "what the earlier versions cost this month still counts"
    got = g.parse_checks({"checks": [{**CHECK, "left_open": " null ", "accused": True, "private": ["Ana  Ejemplo", "", None]}, {**CHECK, "case_id": "C2"}]}, cases=["C1", "C2"])
    assert got is not None and (got["C1"].left_open, got["C1"].accused, got["C1"].private) == (None, True, ("Ana Ejemplo",))
    assert (got["C2"].left_open, got["C2"].accused, got["C2"].private) == (None, False, ()), "an answer without them is still read"


@pytest.mark.parametrize(("verdict", "fault", "wrong"), [
    ("right", None, False), ("wrong", None, True), ("wrong", "Solo se lo ofrecieron.", True), ("right", "Presenta como hecho lo que es una oferta; matiz menor", True),
    ("wrong", "La cláusula es de recompra; es correcto. Sin falla.", False), ("right", "No hay falla real", False)])
def test_a_fault_written_down_is_one_whatever_the_verdict(verdict: str, fault: str | None, wrong: bool) -> None:
    assert g.is_wrong(verdict, fault) is wrong
    assert looked(headline=verdict, headline_fault=fault)[0] == ("headline_wrong" if wrong else "stands")


def test_somebody_private_is_never_named() -> None:
    names = ("Ana Ejemplo",)
    assert g.names_somebody_private("Lo acusa Ána Ejemplo.", names) and g.names_somebody_private("según Ejemplo", names)
    assert not g.names_somebody_private("Lo acusa su expareja.", names) and not g.names_somebody_private(None, names) and not g.names_somebody_private("Ana", ())
    bad = OK["claim"].replace("Estudiantes", "Ana Ejemplo")
    e = entry(claim=bad)

    def look(**changes: Any) -> tuple[g.Outcome, g.Entry]:
        return g.after_look(e, g.Check.model_validate({**CHECK, "private": names, **changes}), title=TITLE, text=TEXT, seen=SEEN)
    assert look()[0] == "sentence_wrong", "a name nobody took out, also when the look says the sentence is right"
    assert look(sentence="wrong", sentence_fixed=bad)[0] == "sentence_wrong"
    outcome, words = look(sentence="wrong", sentence_fixed=SAID)
    assert (outcome, words.claim) == ("put_right", SAID)
    kept = g.after_look(entry(claim_en="Tomás Palacios underwent surgery, says Ana Ejemplo."), g.Check.model_validate({**CHECK, "private": names}), title=TITLE,
                        text=TEXT, seen=SEEN)[1]
    assert (kept.claim, kept.claim_en, kept.headline_en) == (OK["claim"], None, None), "nor in the English: the reader gets the Spanish"
    assert looked(headline_fixed=None, private=("Tomás Palacios",))[0] == "sentence_wrong"


def test_one_outlet_is_not_enough_to_say_that_somebody_is_accused_of_a_crime() -> None:
    kind: dict[str, Any] = {"type": "discipline", "hook": "front_page", "stated_as": "reported"}
    alone = replace(told("a", **kind), accused=True)
    assert g.worth_a_headline([told("a", **kind)]) and not g.worth_a_headline([alone])
    assert not g.worth_a_headline([alone, told("b", **{**kind, "credited_to": "A"})]), "one that repeats it is the same origin"
    assert g.worth_a_headline([alone, told("b", **kind)]) and g.worth_a_headline([alone, told("club", official=True, **{**kind, "stated_as": "official"})])


@pytest.mark.parametrize(("text", "crime"), [
    ("La fiscalía recomendó imputar al delantero", True), ("Detenido un jugador tras una pelea", True), ("Lo investigan por agresiones a su exnovia", True),
    ("El juicio arranca en marzo", True), ("La FIFA le resta 24 puntos al club por manipulación de partidos", False),
    ("Dos fechas de suspensión por la pelea de la final", False), ("El Comité de Ética lo sanciona", False), ("Los hinchas protestan contra la directiva", False)])
def test_what_speaks_of_a_crime(text: str, crime: bool) -> None:
    assert g.speaks_of_a_crime(entry(headline=text, claim=None)) is crime and g.speaks_of_a_crime(entry(headline=None, claim=text)) is crime


@pytest.mark.parametrize("kind", sorted(g.NEEDS_A_SUBJECT))
def test_the_four_types_read_by_hand_are_shown_when_they_are_about_somebody_we_know(kind: str) -> None:
    page = replace(told("a", type=kind, hook="front_page", stated_as="reported", person=None), in_calendar=True)
    assert kind in g.READY and g.worth_a_headline([page]) and not g.worth_a_headline([replace(page, known_subject=False)])
    assert g.worth_a_headline([replace(page, known_subject=False), page]), "one page that says whom is enough"


def test_a_match_moved_is_shown_only_when_our_calendar_has_it() -> None:
    page = told("a", type="schedule", hook="front_page", stated_as="official", person=None)
    assert not page.in_calendar and not g.worth_a_headline([page, told("b", type="schedule", hook="front_page", stated_as="official", person=None)])
    assert g.worth_a_headline([replace(page, in_calendar=True)])
    assert g.worth_a_headline([told("a", type="coach", hook="front_page", stated_as="official")]), "no other type asks for a match"


@pytest.mark.parametrize(("changes", "this_match", "applies"), [
    ({"type": "discipline", "stated_as": "official", "person": None, "claim": "La liga le quita seis puntos a Estudiantes por deudas con su nómina."}, False, "general"),
    ({"type": "institutional", "stated_as": "reported", "person": None, "claim": "El presidente de Estudiantes renuncia y deja una deuda de tres meses."}, False, "general"),
    ({"type": "opinion", "stated_as": "reported", "person": None, "claim": "Los hinchas de Estudiantes protestan contra la directiva por la mala campaña."}, False, "general"),
    ({"type": "schedule", "stated_as": "official", "person": None, "claim": "El partido de Estudiantes se jugará sin público por decisión de la liga."}, True, "this_match")])
def test_the_four_types_are_told_in_the_match_of_their_club(changes: dict[str, Any], this_match: bool, applies: str) -> None:
    item = sweep.for_match(entry(**changes), side="home", this_match=this_match)
    assert item is not None and (item.type, item.applies_to, item.about) == (changes["type"], applies, "home")
    texts = {item.result_id: "La página."}
    assert news_reader.problem(item, texts=texts, ready=sweep.FOR_A_MATCH) is None and news_reader.problem(item, texts=texts) == "type_not_ready", \
        "the match's own reader still keeps the three it was read right in"
    assert news_reader.level(item) in {"baja", "alta", "sin_efecto"}


def test_an_absence_and_what_is_no_type_are_never_told_in_a_match_from_here() -> None:
    assert sweep.for_match(entry(), side="home") is None and sweep.for_match(entry(type="other"), side="home") is None
    assert set(sweep.FOR_A_MATCH) == {"statement", "coach", "transfer", "discipline", "institutional", "schedule", "opinion"}


def test_what_a_page_keeps_of_whom_it_is_about_gives_it_back() -> None:
    page = sweep.Page("https://uno.ejemplo.invalid/x", "k", "uno.ejemplo.invalid", "t", "uno", "2026-12-27T08:00:00Z", "", "q")
    e = entry(type="schedule", person=None)
    known = sweep.evidence_of(page, e, story_key="st-gen-x", item_id=1, level="alta", at=AT, who=sweep.Named(((7, "Uno"), (8, "Dos")), None, False, 55)).attributes
    nobody = sweep.evidence_of(page, e, story_key="st-gen-x", item_id=1, level="alta", at=AT, who=sweep.Named((), None, False)).attributes
    assert (known.get("match_id"), known.get("nobody_known"), nobody.get("match_id"), nobody.get("nobody_known")) == (55, None, None, True)
    seen = sweep.Stood(page, e, "put_right", {"left_open": "los cuatro años"}, accused=True)
    kept = sweep.evidence_of(page, e, story_key="st-gen-x", item_id=1, level="alta", at=AT, stood=seen).attributes
    assert (kept["accused"], kept["left_open"], kept["check_version"]) == (True, "los cuatro años", g.CHECK_VERSION)
    made = sweep.told_by("uno.ejemplo.invalid", "media", e, own_words=True, right=True, accused=True, known_subject=False, in_calendar=True)
    assert (made.accused, made.known_subject, made.in_calendar) == (True, False, True)


class Lists:
    """The official lists of a team, scripted: (days ago, the coach on it)."""

    def __init__(self, teams: dict[int, list[tuple[int, str]]]) -> None:
        self.teams = teams
        self.rows: list[dict[str, Any]] = []

    def cursor(self, **_: Any) -> Lists:
        return self

    def __enter__(self) -> Lists:
        return self

    def __exit__(self, *_: Any) -> None: ...

    def execute(self, _sql: str, args: dict[str, Any]) -> None:
        self.rows = [{"kickoff_at": args["at"] - timedelta(days=d), "coach_name": n} for d, n in self.teams.get(args["team"], [])]

    def fetchall(self) -> list[dict[str, Any]]:
        return self.rows


NOW = [(d, "P. Vanoli") for d in (4, 11, 18, 40)]


@pytest.mark.parametrize(("person", "headline", "teams", "lists", "old"), [
    ("Stefano Pioli", "Stefano Pioli deja la Fiorentina en plena crisis", [1], NOW, True),  # April 2019, on a page stamped with today's date
    ("Paolo Vanoli", "La Fiorentina destituye a Paolo Vanoli", [1], NOW, False),
    ("Raffaele Palladino", "Raffaele Palladino asume como técnico tras la salida de Vanoli", [1], NOW, False),
    ("Paolo Vanoli", "Paolo Vanoli asume como nuevo técnico de la Fiorentina", [1], NOW, True),  # he has been there for forty days
    ("Paolo Vanoli", "Paolo Vanoli asume como nuevo técnico de la Fiorentina", [1], [(4, "P. Vanoli"), (30, "S. Pioli"), (37, "S. Pioli")], False),
    ("Stefano Pioli", "Stefano Pioli deja la Fiorentina en plena crisis", [1], NOW[:2], False),  # two lists say nothing
    ("Luis Enrique", "Luis Enrique deja el PSG", [1], [(4, "Luis Enrique Martínez"), (11, "Luis Enrique Martínez"), (18, "Luis Enrique Martínez")], False),
    ("Thomas Frank", "Thomas Frank deja el Brentford por el Tottenham", [1, 2], NOW, False),  # the first team named is the one he goes to
    (None, "La Fiorentina se queda sin técnico", [1], NOW, False)])
def test_a_coach_of_another_season_is_not_news(person: str | None, headline: str, teams: list[int], lists: list[tuple[int, str]], old: bool) -> None:
    e = entry(type="coach", person=person, headline=headline, claim=headline + ".")
    who = sweep.Named(tuple((t, f"Equipo {t}") for t in teams), None, False)
    conn: Any = Lists({1: lists, 2: [(3, "T. Frank"), (10, "T. Frank")]})
    assert sweep.of_another_time(conn, e, who, at=AT) is old
    assert not sweep.of_another_time(conn, entry(type="statement", person=person, headline=headline), who, at=AT)


def test_only_what_has_no_type_waits() -> None:
    assert g.READY - {"transfer", "absence", "statement", "coach", "stakes"} == g.NEEDS_A_SUBJECT and set(g.TYPES) - g.READY == {"other"}
