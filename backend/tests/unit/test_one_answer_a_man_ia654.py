"""IA-654: what the news say of who plays goes with the one answer that is given of each man - in the chronicle's input, in the news the code places in it and in the
review that reads it. The sentences are the ones PrediGol had read of Aston Villa - Liverpool and Ipswich - Chelsea, of 30 Dec 2026."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from fbi.ai import absence_word as aw
from fbi.api.audits import one_account as oa
from fbi.api.audits.one_account import Said, compared
from fbi.api.services.story import Fact
from fbi.narrative import job as un

from .test_narrative_news_ia569 import carried, item

WIRTZ, TSIMIKAS, ARAUJO, VAN_DIJK, GRAVENBERCH, KERKEZ = 203224, 1600, 101814, 290, 542, 206254
LIVERPOOL = frozenset({WIRTZ, TSIMIKAS, ARAUJO, *range(1, 18)})
IN = aw.Known(squad={"away": LIVERPOOL, "home": frozenset(range(300, 320))}, called={"away": frozenset({"wirtz", "tsimikas", "araujo"}), "home": frozenset({"mcginn"})})


@pytest.mark.parametrize(("assertion", "player", "name", "holds"), [
    ("doubtful", VAN_DIJK, "Virgil van Dijk", False), ("info", GRAVENBERCH, "Ryan Gravenberch", False), (None, VAN_DIJK, "Virgil van Dijk", False),
    ("out", KERKEZ, "Milos Kerkez", True), ("available", KERKEZ, "Milos Kerkez", False),
    ("out", WIRTZ, "Florian Wirtz", False), ("doubtful", WIRTZ, "Florian Wirtz", False), ("starts", TSIMIKAS, "Kostas Tsimikas", False),
    ("available", ARAUJO, "Ronald Araujo", True),
    ("out", None, "Florian Wirtz", False), ("out", None, "Conor Bradley", True), ("doubtful", None, "Conor Bradley", False), ("info", None, None, False)])
def test_with_the_official_squad_in_only_who_is_out_of_it_and_who_is_back_in_it_are_told(assertion: str | None, player: int | None, name: str | None, holds: bool) -> None:
    assert aw.agrees(assertion, player, name, "away", known=IN, listed={VAN_DIJK: "out", KERKEZ: "out"}) is holds
    assert aw.agrees(assertion, player, name, None, known=IN, listed={}) is holds, "of a side nobody said, the two squads"


def test_a_sheet_with_too_few_names_says_only_who_is_on_it() -> None:
    short = aw.Known(squad={"away": frozenset({WIRTZ})}, called={"away": frozenset({"wirtz"})})
    assert not aw.agrees("doubtful", WIRTZ, "Florian Wirtz", "away", known=short, listed={})
    assert aw.agrees("doubtful", VAN_DIJK, "Virgil van Dijk", "away", known=short, listed={})
    assert aw.agrees("doubtful", WIRTZ, "Florian Wirtz", None, known=aw.Known(), listed={}), "no squad at all"


@pytest.mark.parametrize(("listed", "confirmed", "said"), [
    ({GRAVENBERCH: "out"}, (), {"out"}),  # the list has him out: «es duda, y Iraola no lo descarta» is not told beside it
    ({}, (GRAVENBERCH,), {"out"}),  # nor when it does not have him and a confirmed fact gives him out
    ({GRAVENBERCH: "doubtful"}, (), {"out", "doubtful", "available", "starts", "info", None}),  # in doubt, what each one says of him is
    ({}, (), {"out", "doubtful", "available", "starts", "info", None}),
    ({VAN_DIJK: "out"}, (VAN_DIJK,), {"out", "doubtful", "available", "starts", "info", None})])  # another man's absence is not his
def test_before_the_squads_who_is_told_as_out_is_only_told_as_out(listed: dict[int, aw.Word], confirmed: tuple[int, ...], said: set[str | None]) -> None:
    known = aw.Known(confirmed=frozenset(confirmed))
    assert {a for a in ("out", "doubtful", "available", "starts", "info", None)
            if aw.agrees(a, GRAVENBERCH, "Ryan Gravenberch", "away", known=known, listed=listed)} == said
    assert aw.agrees("doubtful", None, "Ryan Gravenberch", "away", known=known, listed=listed), "nobody could tell whom it is about"


ABOUT_WHO_PLAYS = (
    "Emery dijo que la baja de Alysson y Lindelof aún no es noticia y que se verá al día siguiente, aunque admitió que podrían estar disponibles en ambos casos.",
    "Iraola dijo que es imposible saber quién estará disponible.",
    "Iraola reconoció que Ryan Gravenberch y Virgil van Dijk son dudas para el partido.",
    "Iraola explicó que varios jugadores no entrenaron durante la semana.",
    "Aluko dijo que Exequiel Palacios y Darnell Furlong progresan bien de sus lesiones.",
    "Aluko dijo que Palacios todavía no se ha reincorporado al grupo.",
    "Alonso dijo que no había novedades sobre la forma física de Joao Pedro.",
    "Aluko dijo que Emersonn vuelve a entrenar a fondo con el equipo.",
    "Iraola dijo que tras una semana muy difícil por una gripe no sabe con quién va a contar.",
    "Emery dijo que Alysson será evaluado el miércoles.",
    "Iraola no descartó a ninguno de los dos.",
    "Emery dijo que no podrá contar con Kamara.")
OF_SOMETHING_ELSE = (
    "Aluko habló del fin de la racha sin porterías a cero del Ipswich, en la previa de su partido ante el Chelsea.",
    "Arne Slot dijo que su equipo saldrá a presionar desde el primer minuto.",
    "Lampard elogió al Brentford y espera un partido difícil.",
    "El entrenador del Fulham dijo que el equipo necesita sumar en casa.")


@pytest.mark.parametrize("claim", ABOUT_WHO_PLAYS)
def test_a_statement_about_who_plays_ends_with_the_squad(claim: str) -> None:
    assert aw.answered(claim, "away", known=IN) and aw.answered(claim, None, known=IN) and not aw.answered(claim, "away", known=aw.Known())
    assert not aw.answered(claim, None, known=replace(IN, squad={"away": LIVERPOOL})), "of a side nobody said, the two squads have to be in"


@pytest.mark.parametrize("claim", OF_SOMETHING_ELSE)
def test_any_other_statement_stays(claim: str) -> None:
    assert not aw.answered(claim, "away", known=IN)


def test_what_the_list_of_a_packet_tells_of_each_man() -> None:
    absences = {"home": {"players": [{"player_id": 9, "type": "Questionable"}, {"player_id": 7, "type": "Missing Fixture"}, {"player_id": None, "type": "x"}]},
                "away": {"players": None}, "version": aw.VERSION}
    assert aw.listed_of(absences) == {9: "doubtful", 7: "out"} and aw.listed_of(None) == {} and aw.listed_of({"home": None}) == {}


# ── the news the code places ─────────────────────────────────────────────────

def test_a_carried_absence_and_a_statement_of_who_plays_are_left_out_once_the_squad_is_in() -> None:
    said = item(910, "away", ABOUT_WHO_PLAYS[2], None, kind="statement", level="baja", speaker="Andoni Iraola")
    other = item(911, "away", OF_SOMETHING_ELSE[1], None, kind="statement", level="baja", speaker="Arne Slot")
    signed = item(912, "away", "El Liverpool fichó a un lateral que se recupera de una lesión.", None, kind="transfer", level="baja")
    old = carried(913, "away", "Jeremie Frimpong", "2026-12-21")
    assert [un._answered(n, IN) for n in (said, other, signed, old)] == [True, False, False, True]
    assert not any(un._answered(n, aw.Known()) for n in (said, other, signed, old)), "before it, all of them are told"


def of_lindelof(claim: str, status: str) -> bool:
    """Whether a statement of the home coach is left out of a chronicle that tells of V. Lindelof as ``status``."""
    said = item(920, "home", claim, None, kind="statement", level="baja", speaker="Unai Emery")
    fact = Fact("P:absences.home.1", "home", "absence", {"side": "home", "player": "V. Lindelof", "status": status, "reason": "Hamstring Injury"})
    inp = un.NarrativeInput(fixture_id=7903, packet_id=1, data_at=datetime(2026, 12, 30, tzinfo=UTC), story_hash="s" * 64, home="Aston Villa",
                            away="Liverpool", competition="Premier League", facts=(fact,), news=(), caps={"home": 3})
    return un._told_already(said, inp, "home")


def test_a_statement_that_says_otherwise_of_a_man_told_as_out_is_not_placed() -> None:
    """Its level is «baja» - the reader of the news did not take it for one of who plays - and it was placed two sentences after his absence."""
    assert of_lindelof(ABOUT_WHO_PLAYS[0], "out")
    assert not of_lindelof(ABOUT_WHO_PLAYS[0], "doubtful"), "a doubt and «podrían estar disponibles» say the same"
    assert not of_lindelof("Emery elogió el partido de Lindelof ante el Leeds.", "out"), "it is not about whether he plays"


# ── the review ─────────────────────────────────────────────────────────────

def cited(player: int | None, assertion: str, status: str = "CONFIRMED", name: str = "Virgil van Dijk") -> dict[str, Any]:
    return {"id": 1, "status": status, "assertion": assertion, "player": player, "name": name}


def test_the_review_reads_the_news_a_chronicle_cites() -> None:
    news = list(oa.of_news([cited(VAN_DIJK, "doubtful"), cited(KERKEZ, "out", name="Milos Kerkez"), cited(511, "out", "PROBABLE", "Leon Goretzka"), cited(None, "doubtful"),
                            cited(ARAUJO, "available", name="Ronald Araujo")]))
    assert [(s.of, s.part, s.value) for s in news] == [(str(VAN_DIJK), "noticia", "doubtful"), (str(KERKEZ), "noticia", "out")]
    rows: list[dict[str, Any]] = [{"side": side, "who": who, "name": f"Jugador {who}"} for side, men in IN.squad.items() for who in sorted(men)]
    checked, apart = compared(7903, [*news, *oa.of_squad(rows, news)])
    assert checked["man"] == 2 and [oa.told(d) for d in apart] == ["La crónica, con una noticia, da a Virgil van Dijk en duda y la convocatoria oficial lo da por fuera."]
    lone = [r for r in rows if r["side"] == "home"]
    assert compared(7903, [*news, *oa.of_squad(lone, news)])[1] == [], "with one squad to come, he may be in it"
    wirtz = list(oa.of_news([cited(WIRTZ, "out", name="Florian Wirtz")]))
    assert [oa.told(d) for d in compared(7903, [*wirtz, *oa.of_squad(rows, wirtz)])[1]] == ["La crónica, con una noticia, da a Florian Wirtz por fuera y la convocatoria oficial lo trae."]


def test_the_list_and_the_news_of_one_chronicle_are_asked_the_same() -> None:
    said = [Said("man", "542", "cronica", "out", "R. Gravenberch"), *oa.of_news([cited(GRAVENBERCH, "doubtful", name="Ryan Gravenberch")])]
    assert [oa.told(d) for d in compared(7903, said)[1]] == ["La crónica da a R. Gravenberch por fuera y la crónica, con una noticia, lo da en duda."]
    assert compared(7903, [replace(said[0], value="doubtful"), said[1]])[1] == []


# ── the tab of news (IA-655) ──────────────────────────────────────────────────────

def test_the_review_reads_the_tab_of_news_as_a_reader_sees_it() -> None:
    def shown(n: str, assertion: str, status: str = "CONFIRMED", news_type: str | None = None) -> Any:
        return SimpleNamespace(id=n, status=status, news_type=news_type, player="Virgil van Dijk", claims=[SimpleNamespace(assertion=assertion)])

    items = [shown("n1", "doubtful"), shown("n2", "out", "OUTDATED"), shown("n3", "out", "RUMOR"), shown("n4", "available"), shown("n5", "doubtful"), shown("n6", "out", news_type="statement")]
    said = list(oa.of_news_tab(items, {"n1": VAN_DIJK, "n2": VAN_DIJK, "n3": VAN_DIJK, "n4": VAN_DIJK, "n6": VAN_DIJK}))
    assert [(s.of, s.part, s.value) for s in said] == [(str(VAN_DIJK), "noticias", "doubtful")], "nobody could tell whom n5 is about"
    rows: list[dict[str, Any]] = [{"side": side, "who": who, "name": f"Jugador {who}"} for side, men in IN.squad.items() for who in sorted(men)]
    assert [oa.told(d) for d in compared(7903, [*said, *oa.of_squad(rows, said)])[1]] == [
        "La pestaña Noticias da a Virgil van Dijk en duda y la convocatoria oficial lo da por fuera."]
