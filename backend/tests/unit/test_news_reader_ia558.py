"""IA-558 (25 Dec 2026): what the reader of the news got wrong or dropped on the eve of its first real day - the seven Premier League
matches of 26-dic, read by hand against their pages - made right by code, with no change of its instruction (``fbi.ai.news_reader``)."""

from __future__ import annotations

import hashlib
from typing import Any

import pytest

from fbi.ai import news_reader as nr

OK: dict[str, Any] = {
    "result_id": "R1", "about": "home", "person": None, "speaker": None, "speaker_role": None, "claim": "", "type": "statement",
    "stated_as": "official", "applies_to": "this_match", "event_date": None}
TEAMS = ("Aston Villa", "Leeds")


def item(**changes: Any) -> nr.Item:
    return nr.Item.model_validate({**OK, **changes})


def said(speaker: str, claim: str, **changes: Any) -> nr.Item:
    return item(speaker=speaker, speaker_role="coach", claim=claim, **changes)


def test_the_instruction_did_not_change() -> None:
    assert (nr.VERSION, hashlib.sha256(nr.SYSTEM.encode()).hexdigest()[:12]) == ("extract-v5", "deeb09b107cb")


# ── a change on the bench told in other words ───────────────────────────────────────────────────

LEFT_THE_BENCH = [
    "El Ipswich se encuentra sin entrenador tras separarse de Gary O'Neil después de la derrota por 4-0 ante el Brighton, y las "
    "conversaciones con Anthony Barry por el cargo se rompieron.",
    "Çağdaş Çavuş dejó de ser entrenador del Sivasspor el 1 de diciembre.",
    "El club Mardin 1969 Spor comunicó que se separó de mutuo acuerdo del técnico Ivaylo Petev y le agradeció su trabajo.",
    "El club rescindió el contrato de su técnico tras la derrota.",
    "El equipo sigue sin técnico desde la marcha de su entrenador.",
    "El club puso fin a la etapa de su entrenador y el puesto sigue vacante.",
]
NOT_A_CHANGE = [
    "El entrenador prepara el partido con trabajo de pases.",
    "El entrenador comparecerá en rueda de prensa el viernes.",
    "El técnico se mostró satisfecho con el entrenamiento de la mañana.",
]


@pytest.mark.parametrize("claim", LEFT_THE_BENCH)
def test_a_club_left_without_its_coach_is_a_change_on_the_bench(claim: str) -> None:
    assert nr.problem(item(type="coach", claim=claim, stated_as="reported")) is None


@pytest.mark.parametrize("claim", NOT_A_CHANGE)
def test_what_a_coach_does_is_still_no_change_on_the_bench(claim: str) -> None:
    assert nr.problem(item(type="coach", claim=claim)) == "not_a_bench_change"


def test_the_change_is_kept_down_to_the_clause_that_tells_it() -> None:
    parsed = nr.parse({"items": [{**OK, "type": "coach", "person": "Gary O'Neil", "stated_as": "reported", "claim": LEFT_THE_BENCH[0]}]},
                      results=["R1"], texts={"R1": "Managerless Ipswich Town parted ways with Gary O'Neil following a 4-0 defeat to Brighton."})
    assert parsed is not None
    kept, dropped = parsed
    assert [i.claim for i in kept] == ["El Ipswich se encuentra sin entrenador tras separarse de Gary O'Neil después de la derrota por 4-0 "
                                       "ante el Brighton."] and not dropped
    assert nr.level(kept[0]) == "alta" and nr.story_who(kept[0], ("Ipswich", "Brentford")) == "gary o'neil"


def test_a_coach_who_complains_says_something() -> None:
    complaint = said("Jakirović", "Jakirović se quejó de que, de todos los laterales del club, solo les queda Norton-Cuffy por la lesión de Lewie "
                                  "Coyle.", stated_as="reported")
    assert nr.problem(complaint) is None
    assert nr.problem(said("Jakirović", "Jakirović tendrá que prescindir de su lateral.")) == "not_a_statement"


# ── Boxing Day is 26 December ─────────────────────────────────────────────────────────────

BOXING = {"R1": "Jaissle's team news update. If he's able to play (on Boxing Day) is a big question mark, so we will need to see.",
          "R2": "The squad trains on Christmas Day before the Boxing Day visit of City.",
          "R3": "El equipo descansará el día de Navidad.",
          "R4": "We train on Christmas and then we travel for the Boxing Day game.",
          "R5": "The players are in on 25 December; the Boxing Day game kicks off at 8pm.",
          "R6": "El técnico dijo que el día de Navidad se entrena, antes del Boxing Day."}
BURN = "Jaissle dijo que hay una gran incógnita sobre si Dan Burn podrá jugar el día de Navidad, pues su lesión de tobillo se evaluará."


def test_boxing_day_is_not_told_as_christmas_day() -> None:
    fixed = nr.boxing_day(said("Matthias Jaissle", BURN), BOXING)
    assert fixed.claim == "Jaissle dijo que hay una gran incógnita sobre si Dan Burn podrá jugar el 26 de diciembre, pues su lesión de tobillo se evaluará."
    assert nr.boxing_day(said("X", "El día de Navidad no se entrena, dijo el técnico."), BOXING).claim == "El 26 de diciembre no se entrena, dijo el técnico."
    assert nr.boxing_day(said("X", "Dijo que jugar en día de Navidad es especial."), BOXING).claim == "Dijo que jugar en 26 de diciembre es especial."


@pytest.mark.parametrize("result", ["R2", "R3", "R4", "R5", "R6"])
def test_a_page_that_speaks_of_christmas_day_or_never_of_boxing_day_is_left_as_it_is(result: str) -> None:
    spoken = said("Matthias Jaissle", BURN, result_id=result)
    assert nr.boxing_day(spoken, BOXING) is spoken


def test_a_sentence_without_the_day_and_an_item_without_its_page_are_left_as_they_are() -> None:
    other = said("Fabian Hurzeler", "Hurzeler dijo que Lewis Dunk se perderá los partidos alrededor de Navidad.")
    assert nr.boxing_day(other, BOXING) is other
    spoken = said("Matthias Jaissle", BURN)
    assert nr.boxing_day(spoken, None) is spoken and nr.boxing_day(spoken, {}) is spoken


def test_the_answer_is_read_with_the_day_made_right() -> None:
    raw = {**OK, "speaker": "Matthias Jaissle", "speaker_role": "coach", "person": "Dan Burn", "claim": BURN}
    parsed = nr.parse({"items": [raw]}, results=["R1"], texts={"R1": BOXING["R1"] + " Matthias Jaissle says captain Dan Burn is a doubt."})
    assert parsed is not None and [i.claim for i in parsed[0]] == [nr.boxing_day(said("Matthias Jaissle", BURN), BOXING).claim]


# ── the story of a statement: who speaks, and of whom or of what ───────────────────────────────────────

def test_what_three_outlets_carry_of_one_statement_is_one_story_and_another_thing_the_coach_said_is_another() -> None:
    league = said("Unai Emery", "Emery dijo que Lindelöf podría reincorporarse a la plantilla después del partido en casa contra el Leeds.",
                  person="Victor Lindelöf")
    club = said("Unai Emery", "Emery dijo que Lindelöf podría volver a unirse al equipo tras el partido contra el Leeds, si todo va bien.",
                person="Victor Lindelöf")
    bbc = said("Unai Emery", "Emery dijo que esperaban que Lindelöf estuviera fuera unas dos semanas y que quizá se una al equipo después "
                             "del partido contra el Leeds.", person="Unai Emery")
    other = said("Unai Emery", "Emery dijo que Goretzka estará fuera tres o cuatro semanas y que aún faltan algunos días para que pueda "
                               "entrenar con el grupo.", person="Unai Emery")
    assert {nr.story_who(i, TEAMS) for i in (league, club, bbc)} == {"unai emery:lindelof"}, "the model named the speaker as the person of the third"
    assert nr.story_who(other, TEAMS) == "unai emery:goretzka"


@pytest.mark.parametrize(("speaker", "person", "claim", "teams", "story"), [
    ("Roberto De Zerbi", "Roberto De Zerbi", "Roberto De Zerbi confirmó que Luca Williams-Barnett está disponible y que Savio sigue sin estar listo.",
     ("Tottenham", "Bournemouth"), "roberto de zerbi:barnett"),
    ("Roberto De Zerbi", None, "De Zerbi explicó que el club todavía no ha hablado con Vina ni con Johan Lange sobre posibles fichajes.",
     ("Tottenham", "Bournemouth"), "roberto de zerbi:vina"),
    ("Andoni Iraola", "Andoni Iraola", "Iraola dijo que Virgil van Dijk no ha entrenado y que todavía hay que esperar.", ("Hull City", "Liverpool"),
     "andoni iraola:dijk"),
    ("Andoni Iraola", "Virgil van Dijk", "Iraola afirmó que Virgil van Dijk está muy cerca de volver.", ("Hull City", "Liverpool"), "andoni iraola:dijk"),
    ("Keith Andrews", "Keith Andrews", "Andrews dijo que tiene plena confianza en Hákon Valdimarsson y Ellery Balcombe.", ("Ipswich", "Brentford"),
     "keith andrews:valdimarsson"),
    ("Keith Andrews", "Keith Andrews", "Andrews dijo que la reacción de Valdimarsson tras la derrota ante el Newcastle ha sido brillante.",
     ("Ipswich", "Brentford"), "keith andrews:valdimarsson"),
    ("Enzo Maresca", "Erling Haaland", "Maresca dijo que habrá que pensar en dar descanso a Erling Haaland.", ("Newcastle", "Manchester City"),
     "enzo maresca:haaland"),
    # a short surname is the same word whether the model names the person or the sentence does
    ("Thomas Frank", "Heung-min Son", "Frank dijo que Son está listo para jugar.", ("Tottenham", "Fulham"), "thomas frank:son"),
    ("Thomas Frank", "Thomas Frank", "Frank dijo que Heung-min Son está listo para jugar.", ("Tottenham", "Fulham"), "thomas frank:son"),
])
def test_of_whom_a_coach_speaks_is_part_of_the_story(speaker: str, person: str | None, claim: str, teams: tuple[str, str], story: str) -> None:
    assert nr.story_who(said(speaker, claim, person=person), teams) == story


@pytest.mark.parametrize(("speaker", "claim", "teams"), [
    ("Daniel Farke", "Farke admitió que el equipo atraviesa una situación complicada para la selección de cara al partido.", TEAMS),
    ("Marco Rose", "Marco Rose dijo que su equipo necesita estar en un nivel muy alto frente al Tottenham.", ("Tottenham", "Bournemouth")),
    ("Enzo Maresca", "Maresca dijo que el partido en el Manchester City de la Premier League será exigente. El equipo llega bien.",
     ("Newcastle", "Manchester City")),
    ("José Gomes", "El entrenador José Gomes habló en la rueda de prensa previa al partido de Navidad.", ("Al Khaleej", "Al Diriyah")),
])
def test_a_statement_that_names_nobody_else_is_the_speakers_own_story(speaker: str, claim: str, teams: tuple[str, str]) -> None:
    assert nr.story_who(said(speaker, claim), teams) == " ".join(nr._fold(speaker).split())
    assert nr.topic(said(speaker, claim), teams) == ""


def test_who_does_not_speak_keeps_the_key_it_had() -> None:
    assert nr.story_who(item(type="transfer", person="Kerr Smith", claim="Kerr Smith firma hasta 2028 con el Inverness."), TEAMS) == "kerr smith"
    assert nr.story_who(item(type="transfer", claim="El club ficha a un delantero."), TEAMS) == "team"
    assert nr.story_who(item(type="coach", person="Gary O'Neil", claim=LEFT_THE_BENCH[0]), ("Ipswich", "Brentford")) == "gary o'neil"
