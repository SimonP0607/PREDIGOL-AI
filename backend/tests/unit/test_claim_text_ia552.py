"""IA-552 (fifth axis, step 1): the sentence of a web fact never names a search result by the number the server gave it, nor ends on what
the page «does not say» (``fbi.ai.claim_text``). Every sentence here is one the extractor wrote in production (24 Dec 2026), with the
names as they came."""

from __future__ import annotations

import re

import pytest

from fbi.ai import claim_text
from fbi.ai.claim_text import RESULT, names_result, tidy, tidy_en
from fbi.ai.collectors import said
from fbi.api.services import news
from fbi.api.services.pick_why import shown_claim

OPENS = [
    ("Según R4, Fuat Bavuk está en tratamiento por lesión.", "Fuat Bavuk está en tratamiento por lesión."),
    ("R2 indica que Tramoni está ausente por molestia en el gemelo.", "Tramoni está ausente por molestia en el gemelo."),
    ("R4 lista a Tristan Do en la alineación prevista de Chonburi.", "La fuente lista a Tristan Do en la alineación prevista de Chonburi."),
    ("E:R4 indica que Sabri Guendouz tiene molestias lumbares y está en evaluación; el entrenador se muestra optimista.",
     "Sabri Guendouz tiene molestias lumbares y está en evaluación; el entrenador se muestra optimista."),
    ("Según R1 (cyprusnewsdigest.com, 19 dic 2026), Wheeler no estará disponible para Karmiotissa; es un reporte de medios, no confirmado "
     "oficialmente.", "Wheeler no estará disponible para Karmiotissa; es un reporte de medios, no confirmado oficialmente."),
    ("R3 (BBC) dice que la plantilla de viaje incluye como disponibles a Tomas Magnusson, Oisin McEntee y Rogers Mato; esto contradice en "
     "parte R4, que los marca como en evaluación.", "La plantilla de viaje incluye como disponibles a Tomas Magnusson, Oisin McEntee y Rogers Mato."),
]
"""A number that opens the sentence is the extractor attributing what it read: it goes, with or without knowing whose result it is."""

COMPARES = [
    ("R1 indica que Jakub Stolarczyk (Leicester) está lesionado; R2 lo describe como lesión de ligamento cruzado (ACL) de septiembre.",
     "Jakub Stolarczyk (Leicester) está lesionado."),
    ("TMW no lista a Mina entre los disponibles; el texto de R2 habla de un programa personalizado para Mina.",
     "TMW no lista a Mina entre los disponibles."),
    ("Según R4, Wes Burns aparece como suspendido en Leicester City; contradice R5 y R2, que indican que puede jugar, así que es una "
     "incertidumbre.", "Wes Burns aparece como suspendido en Leicester City."),
    ("Según TelecomAsia, Tawfik Mohamed está fuera por una lesión de rodilla; la misma fuente afirma también que no hay problemas médicos, lo "
     "que es contradictorio. Además aparece como titular en las listas de R1 y R2.",
     "Según TelecomAsia, Tawfik Mohamed está fuera por una lesión de rodilla; la misma fuente afirma también que no hay problemas médicos, lo "
     "que es contradictorio."),
    ("El informe de plantilla del 18 de diciembre de 2026 da a T. Bloxham como baja (inactivo); puede cambiar. Contradice en parte a R2.",
     "El informe de plantilla del 18 de diciembre de 2026 da a T. Bloxham como baja (inactivo); puede cambiar."),
    ("Una alineación prevista (no confirmada) incluye a Aaron Calver como defensor del Auckland, pese a que R4 lo marca como no disponible.",
     "Una alineación prevista (no confirmada) incluye a Aaron Calver como defensor del Auckland."),
    ("Según R2, Daghmoum aparece en la alineación probable de Al Masry, aunque R1 lo da como sancionado; la contradicción queda sin resolver.",
     "Daghmoum aparece en la alineación probable de Al Masry."),
    ("Según kvcwesterlo.be (19.12.2026), Rik De Mil deberá prescindir de Christian Burgess por lesión, aunque el texto de R1 se refiere a "
     "Westerlo y el contexto de la frase es ambiguo.", "Según kvcwesterlo.be (19.12.2026), Rik De Mil deberá prescindir de Christian Burgess por lesión."),
    ("thefalse9.com indica que Moyes está castigado sin poder estar en la banda, según el mismo texto que R1.",
     "Thefalse9.com indica que Moyes está castigado sin poder estar en la banda."),
]
"""A later clause that compares results goes whole, and so does the turn of the first clause that leads to a number."""

NOTES = [
    ("Sports Mole indica que Rubén Sánchez seguirá ausente por lesión, lo que contradice la información de EFE (R3) sobre su recuperación.",
     "Sports Mole indica que Rubén Sánchez seguirá ausente por lesión, lo que contradice la información de EFE sobre su recuperación."),
    ("Según Sports Mole (R6, publicado el 19 dic 2026), Joao Pedro no se espera que sea titular; sería una opción desde el banquillo.",
     "Según Sports Mole (publicado el 19 dic 2026), Joao Pedro no se espera que sea titular; sería una opción desde el banquillo."),
    ("La página de lesiones de la Premier League (R2, 18 dic 2026) lista a Hato con lesión de espalda.",
     "La página de lesiones de la Premier League (18 dic 2026) lista a Hato con lesión de espalda."),
    ("El club incluye a Mbappé en la convocatoria de 22 jugadores (listado completo en R1).",
     "El club incluye a Mbappé en la convocatoria de 22 jugadores."),
    ("Según tdedfocus (R3), Dennis Amato dirige a Lamphun Warrior; no se indica cambio de entrenador.",
     "Según tdedfocus, Dennis Amato dirige a Lamphun Warrior."),
]
"""A number in brackets goes; what the brackets said besides stays."""

INSIDE = [
    ("Josh Ruffels aparece como lesionado para el Shrewsbury en R1.", "R1", "Josh Ruffels aparece como lesionado para el Shrewsbury en la fuente."),
    ("Según el club Dynamo R4, Kenneth Schmidt no puede viajar por una lesión de larga duración.", "R4",
     "Según el club Dynamo, Kenneth Schmidt no puede viajar por una lesión de larga duración."),
    ("Según el club R3, Sebastian Jung no jugará por una lesión de rodilla y una enfermedad.", "R3",
     "Según el club, Sebastian Jung no jugará por una lesión de rodilla y una enfermedad."),
    ("Según la alineación probable de R2, Mittelstädt aparece en la probable titular de Stuttgart.", "R2",
     "Según la alineación probable de la fuente, Mittelstädt aparece en la probable titular de Stuttgart."),
    ("La base de datos de R1 no registra nuevas lesiones de BK Häcken (W) en los últimos 30 días.", "R1",
     "La base de datos de la fuente no registra nuevas lesiones de BK Häcken (W) en los últimos 30 días."),
    ("Rafael Guzzo, según R2 y R3, está suspendido tras la expulsión frente al Nacional; R1 solo indica que no es mencionado aquí.", "R3",
     "Rafael Guzzo, según la fuente y otras fuentes, está suspendido tras la expulsión frente al Nacional."),
    ("Josh Ruffels aparece como lesionado para el Shrewsbury en R1.", "R4", "Josh Ruffels aparece como lesionado para el Shrewsbury en otra fuente."),
    ("R2 indica que Tramoni está ausente por molestia en el gemelo.", "R5", "Otra fuente indica que Tramoni está ausente por molestia en el gemelo."),
    ("Según R4, Fuat Bavuk está en tratamiento por lesión.", "R1", "Según otra fuente, Fuat Bavuk está en tratamiento por lesión."),
]
"""A number inside the fact itself is told by whose result it is - only when the item's own number is known."""

UNSAID = [
    ("Según R1, Solomon (ソロモン) aparece entre los lesionados de Cerezo Osaka; el texto no precisa si se perderá el partido.",
     "Solomon (ソロモン) aparece entre los lesionados de Cerezo Osaka."),
    ("Lucas Odunston fue retirado como precaución en el partido contra Bamber Bridge; su situación para este partido no se indica.",
     "Lucas Odunston fue retirado como precaución en el partido contra Bamber Bridge."),
    ("El artículo indica que Jesper Hansen sigue ausente, sin detallar la causa.", "Jesper Hansen sigue ausente."),
    ("Arthur Avom Ebong no viaja al partido, según el texto; no se indica el motivo.", "Arthur Avom Ebong no viaja al partido."),
    ("El texto menciona que Tanlongo hizo la antevisión junto al entrenador, pero no dice que esté disponible ni que vaya a jugar; su estado de "
     "convocatoria no se indica.", "Tanlongo hizo la antevisión junto al entrenador."),
    ("Diego López es lesionado y seguirá sin poder jugar según el texto.", "Diego López es lesionado y seguirá sin poder jugar."),
    ("Según R3, fue llamado del sub-21 para entrenar con el primer equipo; no se dice si jugará.",
     "Fue llamado del sub-21 para entrenar con el primer equipo."),
    ("Según R2 (artículo de predicción), Deveron Fonville (NEC) no puede jugar por lesión; la fuente no indica fecha exacta de la baja.",
     "Deveron Fonville (NEC) no puede jugar por lesión."),
    ("Redditch United anuncia el fichaje de Mitchell Roberts, defensor zurdo de 26 años; el texto no indica su disponibilidad para el partido.",
     "Redditch United anuncia el fichaje de Mitchell Roberts, defensor zurdo de 26 años."),
    ("R3 (Sporting News, 19 Dec 2026) indica que Anon Amornlertsak no estará disponible por lesión para Rayong; no hay fecha de la lesión y la "
     "fuente es un sitio de transmisión en vivo.", "Anon Amornlertsak no estará disponible por lesión para Rayong."),
    ("Según el texto, Christou fue operado de la zona inguinal y abdominal y no está en la convocatoria.",
     "Christou fue operado de la zona inguinal y abdominal y no está en la convocatoria."),
    ("El artículo señala que el extremo Mohammed Al-Rashidi es uno de los candidatos a entrar en el once; no es una confirmación de alineación.",
     "El extremo Mohammed Al-Rashidi es uno de los candidatos a entrar en el once; no es una confirmación de alineación."),
    ("Sgarbi figura entre los convocados, aunque no está al cien por cien según el artículo.",
     "Sgarbi figura entre los convocados, aunque no está al cien por cien."),
    ("El artículo dice que Pattani FC está dirigido por un entrenador nuevo, sin dar nombre ni fecha de su llegada; no informa de bajas.",
     "Pattani FC está dirigido por un entrenador nuevo, sin dar nombre ni fecha de su llegada."),
    ("Mardin 1969 Spor completó sus preparativos para el partido ante Sariyer; la nota no informa de bajas ni de alineación.",
     "Mardin 1969 Spor completó sus preparativos para el partido ante Sariyer."),
]
"""What the page «does not say» is a note of the extractor about its reading: it goes, and the fact stays."""

KEPT = [
    "Wheeler no estará disponible para Karmiotissa; es un reporte de medios, no confirmado oficialmente.",
    "Se prevé que Diego Sánchez sea titular; el texto lo califica de previsible, no confirmado.",
    "X está lesionado, pero no se confirma su ausencia.",
    "Mikel Rodríguez está de baja por lesión según el artículo de AS.",
    "Patrik Carlgren no viaja con el Nantes para este partido, según el artículo publicado el 18/12/2026 a las 10h15.",
    "El informe de plantilla da a M. Ihiekwe como baja (contusión muscular); puede cambiar.",
    "El club anunció la baja de Longoni; no informa de plazos.",
    "Delantero Uno no jugará por lesión.",
    "Sin bajas.",
    "Real Madrid recupera a Rodrygo para el partido",
]
"""A hedge about the FACT is the fact's: it stays. And a sentence with nothing to take out comes back to the letter."""

READ_BACK = [
    ("Josh Ruffels aparece como lesionado para el Shrewsbury en R1.", "Josh Ruffels aparece como lesionado para el Shrewsbury en la fuente."),
    ("Según el club Dynamo R4, Kenneth Schmidt no puede viajar por una lesión de larga duración.",
     "Según el club Dynamo, Kenneth Schmidt no puede viajar por una lesión de larga duración."),
    ("Según la alineación probable de R2, Mittelstädt aparece en la probable titular de Stuttgart.",
     "Según la alineación probable de la fuente, Mittelstädt aparece en la probable titular de Stuttgart."),
    ("La tabla de R1 indica que Courtney Clarke está lesionado y fuera.", "La tabla de la fuente indica que Courtney Clarke está lesionado y fuera."),
    ("La web R5 indica que BK Häcken no tiene bajas.", "La web indica que BK Häcken no tiene bajas."),
    ("El preview R1 indica 'Out: Nil' para Smouha, sin detallar jugadores; es una entrada genérica y no confirma bajas concretas.",
     "El preview indica 'Out: Nil' para Smouha; es una entrada genérica y no confirma bajas concretas."),
    ("Según R3 (10.12.2026), Fritz Fleck figura con una lesión sin detallar en la lista de bajas, en contraste con R1 que lo da disponible.",
     "Fritz Fleck figura con una lesión sin detallar en la lista de bajas."),
]
"""Read back from a stored row: a clause that names ONE result and compares nothing is describing the page the item was read from."""

NOT_SHOWN = [
    "Rafael Guzzo, según R2 y R3, está suspendido tras la expulsión frente al Nacional.",
    "Bowen es duda por una lesión de tobillo y eso contradice R2.",
    "La lista de R4 coincide con R4 en que Sabitzer es duda por enfermedad.",
    "El texto no indica bajas para el Pattani.",
    "No se indica si Kittiphat está lesionado, disponible o convocado.",
    "Según R1, baja.",
    "R4",
]
"""Read back from a stored row, two results inside the fact - or one set against something - have no owner; and a sentence that opens by
what the text does not say tells nothing that happened. Neither is shown."""

ENGLISH = [
    ("According to R2, Tristan Do (Chonburi) received a red card in his last match; the text does not say how long the ban is.",
     "Tristan Do (Chonburi) received a red card in his last match."),
    ("R4 indicates Chonburi have a full squad; this contradicts R2 and R5 about Tristan Do's suspension.", "The source indicates Chonburi have a full squad."),
    ("R3 lists Tristan Do in Chonburi's expected lineup; it is an unconfirmed expectation.",
     "The source lists Tristan Do in Chonburi's expected lineup; it is an unconfirmed expectation."),
    ("R4 reports that Agyei did not travel to Ankara and was not included in the squad.", "Agyei did not travel to Ankara and was not included in the squad."),
    ("R1 lists Dan Agyei with a muscle injury as absent for Kocaelispor; the source says the information may change before the match.",
     "The source lists Dan Agyei with a muscle injury as absent for Kocaelispor; the source says the information may change before the match."),
    ("Haidara is out with a thigh injury.", "Haidara is out with a thigh injury."),
    ("Agyei is listed as injured in R1.", None),
    (None, None),
]

EVERY = ([s for s, _ in OPENS + COMPARES + NOTES + UNSAID + READ_BACK] + [s for s, _, _ in INSIDE] + KEPT + NOT_SHOWN)


@pytest.mark.parametrize(("written", "stored"), OPENS + COMPARES + NOTES + UNSAID)
def test_the_sentence_without_the_number_and_without_what_the_page_does_not_say(written: str, stored: str) -> None:
    assert tidy(written) == stored, "read back from a stored row"
    number = RESULT.search(written)
    if number:  # ...and the same when the collector writes it, knowing the item's own number
        opens = re.match(rf"(?:Según |E:)?{claim_text.ID}", written)
        own = opens.group(0) if opens else "R9"
        assert tidy(written, own=own) == stored, "written by the collector"


@pytest.mark.parametrize(("written", "own", "stored"), INSIDE)
def test_a_number_inside_the_fact_is_told_by_whose_result_it_is_when_that_is_known(written: str, own: str, stored: str) -> None:
    assert tidy(written, own=own) == stored


@pytest.mark.parametrize(("written", "shown"), READ_BACK)
def test_read_back_the_one_result_a_clause_names_is_the_page_the_item_was_read_from(written: str, shown: str) -> None:
    assert tidy(written) == shown


@pytest.mark.parametrize("written", KEPT)
def test_a_hedge_about_the_fact_stays_and_a_clean_sentence_comes_back_to_the_letter(written: str) -> None:
    assert tidy(written) == written and tidy(written, own="R1") == written
    assert tidy(f"  {written}  ") == written, "but for the spaces around it"


@pytest.mark.parametrize("written", NOT_SHOWN)
def test_what_cannot_be_mended_is_not_shown(written: str) -> None:
    assert tidy(written) is None


@pytest.mark.parametrize("written", EVERY)
def test_no_sentence_ever_comes_out_with_a_number_and_tidying_twice_changes_nothing(written: str) -> None:
    for own in (None, "R1", "R2", "R3", "R4", "R9"):
        out = tidy(written, own=own)
        if out is None:
            continue
        assert not names_result(out), out
        assert tidy(out) == out and tidy(out, own=own) == out, "what was tidied has nothing left to take out"
        assert len(out) <= len(" ".join(written.split())) + len(" y otras fuentes") + len("Según otra fuente, "), "nothing is added but who said it"
        added = set(re.findall(r"[^\W\d_]+", out.lower())) - set(re.findall(r"[^\W\d_]+", written.lower()))
        assert added <= {"la", "fuente", "otra", "otras", "fuentes", "según", "y", "a"}, f"words the sentence did not have: {added}"


@pytest.mark.parametrize(("stored", "shown"), ENGLISH)
def test_the_english_summary_already_stored_loses_the_number_too(stored: str | None, shown: str | None) -> None:
    out = tidy_en(stored)
    assert out == shown and not names_result(out)
    assert out is None or tidy_en(out) == out


def test_nothing_and_a_number_alone_say_nothing() -> None:
    assert tidy(None) is None and tidy("") is None and tidy("   ") is None
    assert names_result("Según R4, baja") and names_result("E:R12 dice") and not names_result("Río Ave, R. Madrid, CR7, RB Leipzig, 4R, R100")
    assert not names_result(None) and not names_result("")


# ── the reader's card ────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_card_of_a_stored_fact_shows_the_fact_and_not_the_number() -> None:
    assert news.own_summary("Según R4, Fuat Bavuk está en tratamiento por lesión.", "Gaziantep FK: parte médico") == \
        "Fuat Bavuk está en tratamiento por lesión."
    assert news.own_summary("Según R1, Solomon aparece entre los lesionados de Cerezo Osaka; el texto no precisa si se perderá el partido.",
                            None) == "Solomon aparece entre los lesionados de Cerezo Osaka."
    assert news.own_summary("Rafael Guzzo, según R2 y R3, está suspendido tras la expulsión frente al Nacional.", None) is None, "no owner"
    assert news.own_summary("Delantero Uno no jugará por lesión.", None) == "Delantero Uno no jugará por lesión.", "as always"
    assert news.own_summary("Según R2, Ballet is out with a knee injury for the match.", None) is None, "and it still has to read as Spanish"


def test_the_card_of_a_pick_goes_through_the_same_door() -> None:
    row = {"origin": "web", "claim": "R2 indica que Tramoni está ausente por molestia en el gemelo.", "title": None}
    assert shown_claim(row) == "Tramoni está ausente por molestia en el gemelo."
    assert shown_claim(row | {"claim": "Tramoni figura como baja en R2, lo que no coincide con R4 ni con el parte del club."}) == \
        "Tramoni figura como baja en la fuente."
    assert shown_claim(row | {"claim": "Tramoni figura como baja en R2 y en R4, según el parte del club."}) is None


def test_the_headline_and_the_english_summary_of_a_stored_item_never_name_a_number() -> None:
    base = {"id": 1, "fixture_id": 7, "team_id": 3, "kind": "injury", "claim": "Según R2, Agyei no viajó a Ankara.", "source_name": "fanatik.com.tr",
            "source_url": "https://www.fanatik.com.tr/a", "source_tier": "media", "published_at": None, "retrieved_at": None, "last_seen_at": None,
            "story_key": "web:7:home:agyei:injury:out", "status": "PROBABLE", "assertion": "out", "player": "Agyei", "title": None,
            "content_hash": "x"}
    row = news._row(base | {"headline_es": "Agyei no viajó a Ankara", "headline_en": "R2: Agyei did not travel",
                            "claim_en": "R4 reports that Agyei did not travel to Ankara and was not included in the squad."}, translated=True)
    assert row.headline_es == "Agyei no viajó a Ankara" and row.headline_en is None
    assert row.claim_en == "Agyei did not travel to Ankara and was not included in the squad."
    inside = news._row(base | {"headline_es": "Baja según R2", "headline_en": None, "claim_en": "Agyei is listed as injured in R1."}, translated=True)
    assert inside.headline_es is None and inside.claim_en is None
    assert news._row(base | {"headline_es": "Baja según R2", "claim_en": "x"}).headline_es is None, "and nothing at all while the narrative is off"


# ── the collector ────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_collector_stores_the_tidy_sentence_and_keeps_what_the_extractor_wrote() -> None:
    written = "Según R4, Fuat Bavuk está en tratamiento por lesión; el texto no indica la fecha de regreso."
    assert said(written, own="R4") == ("Fuat Bavuk está en tratamiento por lesión.", written)
    assert said("Josh Ruffels aparece como lesionado para el Shrewsbury en R1.", own="R1") == (
        "Josh Ruffels aparece como lesionado para el Shrewsbury en la fuente.", "Josh Ruffels aparece como lesionado para el Shrewsbury en R1.")


def test_the_collector_stores_a_clean_sentence_to_the_letter_and_one_left_saying_nothing_as_it_came() -> None:
    assert said("Delantero Uno  no jugará por lesión.", own="R1") == ("Delantero Uno  no jugará por lesión.", None), "not even its spaces"
    assert said("Según R1, baja.", own="R1") == ("Según R1, baja.", None), "the card does not show it: test_what_cannot_be_mended_is_not_shown"
    assert said("El texto no indica bajas para el Pattani.", own="R2") == ("El texto no indica bajas para el Pattani.", None)
