"""IA-587 (fifth axis): why a player the provider only calls «Inactive» is out, read off PrediGol's own sentences of the pages of the match - and what the
story of a chronicle makes of it. No sentence here is of a real page."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from fbi.ai import absence_cause as ac
from fbi.ai.views import CODE_BLOCKS, model_view
from fbi.api.services import absence_words as aw
from fbi.api.services import reading, story


def fact(claim: str, *, outlet: str = "uno.ejemplo", tier: str = "media", confirmed: bool = False, n: int = 1) -> ac.Told:
    return ac.Told(n, claim, outlet, f"https://{outlet}/{n}", outlet, tier, confirmed)


@pytest.mark.parametrize(("claim", "reason"), [
    ("Pérez está de baja por lesión de rodilla y se perderá el partido.", "Knee Injury"),
    ("Pérez sufrió la rotura del ligamento cruzado de la rodilla.", "ACL Knee Injury"),
    ("Pérez se opera de una mano rota y estará fuera seis semanas.", "Hand Injury"),
    ("Pérez es duda por una lesión de pantorrilla.", "Calf Injury"), ("Pérez necesitará cirugía de isquiotibiales.", "Hamstring Injury"),
    ("Pérez se perdió el último encuentro por enfermedad.", "Illness"), ("Pérez sigue sancionado.", "Suspended"),
    ("Pérez cumplirá sanción por acumulación de tarjetas.", "Yellow Cards"), ("Pérez no jugará tras su expulsión del sábado.", "Red Card"),
    ("Pérez tiene una lesión muscular.", "Muscle Injury"), ("El medio lista a Pérez como lesionado.", "Injury"), ("Pérez fue operado el lunes.", "Surgery"),
    ("Pérez falta por motivos personales.", "Personal Reasons"), ("Pérez no estará disponible.", None), ("El equipo no contará con Pérez.", None),
    ("Pérez será titular por la lesión de Gómez.", None)])
def test_the_cause_a_sentence_gives(claim: str, reason: str | None) -> None:
    got = ac.read(claim)
    assert (None if got is None else got[0]) == reason


def test_every_cause_is_one_the_page_and_the_chronicle_have_words_for() -> None:
    kinds = {"injury": "injury", "suspension": "suspension", "illness": "illness", "other": None}
    for _, phrase, kind in ac.SAID:
        assert aw.label(phrase) is not None and aw.said(phrase) is not None, phrase
        assert phrase == "Surgery" or aw.kind(phrase) in (kinds[kind], "other"), phrase
    assert set(ac.WITHIN) | set(ac.WITHIN.values()) | ac.PLAIN <= {p for _, p, _ in ac.SAID}
    assert all(aw.said(r) is None for r in ac.NO_CAUSE), "a reason that says nothing is one the sentence leaves out"


KNEE, HURT = "Pérez está de baja por lesión de rodilla.", "El medio lista a Pérez como lesionado."


def test_the_most_precise_cause_wins_and_its_outlet_is_the_one_named() -> None:
    c = ac.cause_of([fact(HURT, n=1), fact(KNEE, outlet="dos.ejemplo", n=2)])
    assert c is not None and (c.reason, c.source_name, c.evidence_id, c.sure) == ("Knee Injury", "dos.ejemplo", 2, False)
    twice = ac.cause_of([fact(KNEE, n=1), fact("Pérez se rompió el ligamento cruzado.", outlet="dos.ejemplo", n=2)])
    assert twice is not None and (twice.reason, twice.sure) == ("ACL Knee Injury", True), "the cruciate is of the knee: two outlets, one injury"
    once = ac.cause_of([fact(KNEE, n=1), fact(KNEE, n=2)])
    assert once is not None and not once.sure, "one outlet, one vote"
    club = ac.cause_of([fact(KNEE, tier="club", confirmed=True)])
    assert club is not None and club.sure


def test_two_that_disagree_say_only_what_they_share() -> None:
    ankle = fact("Pérez se perderá el partido por una lesión de tobillo.", outlet="dos.ejemplo", n=2)
    hurt = ac.cause_of([fact(KNEE), ankle])
    assert hurt is not None and (hurt.reason, hurt.sure) == ("Injury", True)
    most = ac.cause_of([fact(KNEE), ankle, fact(KNEE, outlet="tres.ejemplo", n=3)])
    assert most is not None and most.reason == "Knee Injury"
    assert ac.cause_of([fact(KNEE), fact("Pérez sigue sancionado.", outlet="dos.ejemplo", n=2)]) is None, "hurt or banned: nobody knows"
    assert ac.cause_of([fact("Pérez no estará disponible.")]) is None and ac.cause_of([]) is None


@pytest.mark.parametrize(("reason", "needs"), [("Inactive", True), (None, True), ("", True), ("unknown", True), ("Knee Injury", False), ("Rest", False)])
def test_only_a_reason_that_says_nothing_needs_one(reason: str | None, needs: bool) -> None:
    assert ac.needs_one(reason) is needs


def content(reason: str | None, causes: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {"fixture": {"home": {"name": "Local"}, "away": {"name": "Visitante"}},
                           "absences": {"home": {"players": [{"player_id": 90, "name": "J. Pérez", "type": "Missing Fixture", "reason": reason, "key": True}]}}}
    return out if causes is None else {**out, "absence_causes": {"v": ac.VERSION, "players": causes}}


def test_the_chronicle_gives_the_cause_as_any_other_and_never_over_one_the_provider_gives() -> None:
    told = {"90": {"reason": "Knee Injury", "evidence": 7}}
    (f,) = story.absence_facts(content("Inactive", told))
    assert (f.params["reason"], f.params["kind"], f.params["status"]) == ("Knee Injury", "injury", "out")
    (same,) = story.absence_facts(content("Inactive", None))
    assert same.params["reason"] == "Inactive" and same.params["kind"] == "other", "as before, when nobody told"
    (given,) = story.absence_facts(content("Ankle Injury", told))
    assert given.params["reason"] == "Ankle Injury"
    (ban,) = story.absence_facts(content(None, {"90": {"reason": "Suspended", "evidence": 7}}))
    assert ban.params["kind"] == "suspension"


def test_no_model_is_given_the_block() -> None:
    assert "absence_causes" in CODE_BLOCKS and "absence_causes" in reading.PACKET_BLOCKS
    assert "absence_causes" not in model_view(content("Inactive", {"90": {"reason": "Knee Injury"}}))
    assert replace(fact(KNEE), tier="club").tier == "club"
