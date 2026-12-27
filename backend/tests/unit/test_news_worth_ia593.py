"""IA-593 (27 Dec 2026): the news of 171 matches read as a reader does, with the list UX sent the day before («a un lector no le dicen nada»). What is no
news goes; what is left says something, names its player and says it in Spanish. Every sentence here was written in production between 14 and 27 Dec 2026."""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from fbi.ai import claim_text
from fbi.api.services import news
from tests.unit.test_news_cards import NOW, TEAMS, row

NOTHING = [
    ("lineup", "Se publicó el último once de Chiangrai United del 19/12/2026, que no es una alineación confirmada para este partido."),
    ("lineup", "Aparece en la última alineación titular registrada de Crewe (17/12/2026), no en una alineación confirmada para este partido."),
    ("lineup", "DAZN muestra la alineación previa de Fylde ante Southend del 18 de diciembre, que incluye a Pickford; no es la alineación para este partido."),
    ("lineup", "El Basingstoke Gazette publicó la alineación inicial del partido perdido 6-2 en Frome el 19 de diciembre; no es una alineación confirmada para el "
               "26 de diciembre."),
    ("lineup", "Una preview menciona a A. Flips entre las opciones del mediocampo, sin confirmar que sea titular."),
    ("lineup", "Airdrie aún no ha anunciado su once titular para el partido en Hamilton."),
    ("lineup", "No hay en la fuente mención de Juanpe para Kashiwa; ignorar."),
    ("coach", "John Rankin es el técnico de Airdrie."),
    ("coach", "Nick Green aparece citado como codirector técnico del Kettering Town en el artículo, sin datos sobre disponibilidad para el partido."),
    ("news", "La fuente menciona a Jordan Esprit como delantero del Bracknell Town."),
    ("news", "El artículo lo menciona como posible opción de pase al área, sin confirmar alineación."),
    ("news", "Una vista previa del club citada en Windsor Today señala a Ruben Shakpoke como jugador clave de Slough; no dice si está disponible."),
    ("news", "La vista previa no informa de bajas ni de alineaciones de Salisbury para este partido."),
    ("injury", "No hay datos de lesionados ni sancionados para Sukhothai FC."),
    ("injury", "BG Pathum United no tiene información de lesionados ni sancionados; el técnico es Peerapong Pichitchotirat."),
    ("injury", "La ficha lista a Favour Fawunmi sin estado de disponibilidad ni fecha."),
    ("schedule", "El Dépor visita al CD Mirandés en Anduva este miércoles 16 de diciembre a las 21:00"),
]

SOMETHING = [
    ("injury", "Di Paola dijo que James Hammond estaba sin estar en plena forma en la FA Trophy; no hay información sobre su disponibilidad para el sábado."),
    ("injury", "La fuente lista a Josh Koroma con lesión de isquiotibial, sin estado de disponibilidad."),
    ("injury", "Marco Rose afirmó que no tiene nuevas preocupaciones por lesiones antes del partido."),
    ("injury", "No se reportan lesionados ni sancionados en Sukhothai FC."),
    ("lineup", "Richie Wellens podría repetir el último once ante el Mansfield; el texto no confirma la alineación."),
    ("lineup", "AS México lista a Brian Rodríguez como posible titular de América; es una proyección periodística, no una alineación confirmada."),
    ("lineup", "Rhône FM menciona a Damien Möschinger como posible reemplazo de Lavanchy, sin confirmación."),
    ("lineup", "L'Est Républicain indica que Jeannin no está en la lista de Sochaux."),
    ("lineup", "Lee Bonis aparece en una alineación prevista del Chesterfield, pero el texto indica que no hay información oficial de plantilla."),
    ("coach", "Steve Watson fue nombrado técnico de Spennymoor Town el 12 de diciembre de 2026, según un medio de aficionados del 23 de diciembre."),
    ("coach", "Wayne Scott, técnico interino, dirigirá al equipo en Bury Town el 26 de diciembre."),
    ("news", "Victor Madu, defensa central cedido por Coventry City, se ha incorporado al Banbury United."),
    ("news", "Will Hatfield se está recuperando de forma y ganando minutos."),
    ("schedule", "El partido de Wimborne contra Sholing, previsto a las 15:00, fue aplazado."),
]


@pytest.mark.parametrize(("kind", "claim"), NOTHING)
def test_what_is_no_news_is_told_apart(kind: str, claim: str) -> None:
    assert claim_text.tells_nothing(claim, kind)


@pytest.mark.parametrize(("kind", "claim"), SOMETHING)
def test_what_tells_something_stays(kind: str, claim: str) -> None:
    assert not claim_text.tells_nothing(claim, kind)


TAKEN_OUT = [
    ("Dan Moss aparece con lesión de LCA en la lista del equipo visitante, sin marca de baja en el texto.", "Dan Moss aparece con lesión de LCA en la lista del equipo visitante."),
    ("Joe Kirby marcó para Hanwell Town el 19 de diciembre; no dice nada sobre su disponibilidad para el 26 de diciembre.",
     "Joe Kirby marcó para Hanwell Town el 19 de diciembre."),
    ("Zak Mills había regresado, pero no consta si estará disponible para el partido del 26 de diciembre.", "Zak Mills había regresado."),
    ("James Hammond jugó con gripe en Salisbury, según el técnico; su estado actual para el partido es desconocido.",
     "James Hammond jugó con gripe en Salisbury, según el técnico."),
    ("El técnico de Barrow, Adam Murray, dijo que el equipo tiene varias lesiones recientes, sin nombrar jugadores.",
     "El técnico de Barrow, Adam Murray, dijo que el equipo tiene varias lesiones recientes."),
    ("Liam Sercombe marcó el gol de la victoria 1-0 del Weston en el minuto 60 (partido anterior, no informa de disponibilidad).",
     "Liam Sercombe marcó el gol de la victoria 1-0 del Weston en el minuto 60."),
    ("Stephan Negru no jugó contra Tranmere; el técnico dice que no es una lesión seria, sin confirmar su disponibilidad para Shrewsbury.",
     "Stephan Negru no jugó contra Tranmere; el técnico dice que no es una lesión seria."),
    ("Ryan Fosso aparece en la lista de bajas de Standard con motivo desconocido.", "Ryan Fosso aparece en la lista de bajas de Standard."),
    ("El Maidenhead iba a anunciar a Goran Babic como cuarto fichaje de Pitt el miércoles; no se confirma que vaya a jugar.",
     "El Maidenhead iba a anunciar a Goran Babic como cuarto fichaje de Pitt el miércoles."),
]


@pytest.mark.parametrize(("written", "told"), TAKEN_OUT)
def test_a_fact_that_does_not_say_who_plays_loses_the_notes_about_it(written: str, told: str) -> None:
    assert claim_text.tidy(written, info=True) == told


def test_for_any_other_fact_those_words_are_a_hedge_and_stay() -> None:
    hedged = "Alonso espera a Joao Pedro, sin confirmar que juegue el domingo."
    assert claim_text.tidy(hedged) == hedged
    assert claim_text.tidy("Bradley sigue fuera; no se confirma que vuelva en enero.") == "Bradley sigue fuera; no se confirma que vuelva en enero."


def test_a_sentence_that_points_at_the_player_names_him() -> None:
    assert claim_text.naming("WhoScored lo marca como duda.", "Craig Halkett") == "WhoScored marca a Craig Halkett como duda."
    assert claim_text.naming("Sport5 lo incluye en el once probable de Hapoel Haifa.", "Sali Pahima") == "Sport5 incluye a Sali Pahima en el once probable de Hapoel Haifa."
    for as_it_is in ("Craig Halkett es duda por un golpe.", "El técnico lo tiene claro.", None):
        assert claim_text.naming(as_it_is, "Craig Halkett") == as_it_is
    assert claim_text.naming("WhoScored los marca como duda.", "A. Bais, B. Al Naimi") == "WhoScored los marca como duda.", "a list of names is not a player"


@pytest.mark.parametrize(("written", "told"), [
    ("Will Mannion (calf) se perderá el partido.", "Will Mannion (pantorrilla) se perderá el partido."),
    ("Anthony Pantazopoulos no está disponible por una lesión de isquiotibial (hamstring).", "Anthony Pantazopoulos no está disponible por una lesión de isquiotibial."),
    ("El preview da a Plea como baja, según el preview del 18 dic.", "La previa da a Plea como baja, según la previa del 18 dic."),
    ("Makhaula aparece en el XI titular previsto de Orlando Pirates.", "Makhaula aparece en el once titular previsto de Orlando Pirates."),
    ("Kimmich figura como baja en la lista de ausencias del liveticker.", "Kimmich figura como baja en la lista de ausencias del minuto a minuto."),
    ("Leverkusen (tercero) no tiene bajas.", "Leverkusen (tercero) no tiene bajas."),
    ("Caracciolo está diffidato, según el Pisa.", "Caracciolo está a una amarilla de la suspensión, según el Pisa."),
    ("Zeqiri está forfait para el partido.", "Zeqiri es baja para el partido."),
    ("El Bochum anuncia un forfait en defensa.", "El Bochum anuncia una baja en defensa."),
    ("El informe lo lista en 'Einsatz fraglich' para Barnsley.", "El informe lo lista en duda para Barnsley."),
])
def test_what_was_left_in_english_is_said_in_spanish(written: str, told: str) -> None:
    assert claim_text.plainly(written) == told


def test_what_two_outlets_agree_on_does_not_open_with_the_name_of_one() -> None:
    said = "Sports Mole indica que Haji Wright (muslo) está fuera para el Coventry."
    two = [row(claim=said, source="sportsmole.co.uk", url="https://sportsmole.co.uk/1", status="CONFIRMED", player="Haji Wright", story="s", title=None),
           row(claim="Según BBC, Haji Wright no jugará.", source="bbc.com", url="https://bbc.com/2", status="CONFIRMED", player="Haji Wright", story="s", title=None,
               retrieved=NOW - timedelta(hours=5))]
    (card,) = news.cards(two, TEAMS)
    assert card.claims[0].text == "Haji Wright (muslo) está fuera para el Coventry." and len(card.claims[0].sources) == 2
    (alone,) = news.cards([replace(two[0], status="PROBABLE")], TEAMS)
    assert alone.claims[0].text == said, "one outlet alone: who says it is part of what is known"
    assert claim_text.unsourced("Alonso dice que Emegha estará fuera unas semanas.", ["chelseafc.com"]) == "Alonso dice que Emegha estará fuera unas semanas.", (
        "a coach is not an outlet")


def test_a_sentence_in_the_language_of_its_page_gives_way_to_the_headline() -> None:
    italian = row(claim="Bandinelli è infortunato e non sarà a disposizione dell'Empoli.", player="Bandinelli", title=None)
    told = replace(italian, headline_es="Bandinelli lesionado, baja para el Empoli", headline_en="Bandinelli injured, out for Empoli")
    (card,) = news.cards([told], TEAMS)
    assert (card.claims[0].text, card.claims[0].text_en) == ("Bandinelli lesionado, baja para el Empoli.", "Bandinelli injured, out for Empoli.")
    assert news.cards([italian], TEAMS)[0].claims[0].text is None, "with none, the web words it from what it knows"
    against = [replace(told, status="CONTRADICTORY", story_key="a"), replace(told, id=2, status="CONTRADICTORY", story_key="b", assertion="starts")]
    assert all(c.text is None for c in news.cards(against, TEAMS)[0].claims), "a headline would take a side"


def test_only_what_tells_something_reaches_the_page() -> None:
    nothing = row(claim="John Rankin es el técnico de Airdrie.", kind="coach", assertion="info", player="John Rankin", title=None)
    assert not news.is_news(nothing)
    assert news.is_news(replace(nothing, news_type="coach")), "what the reader of the news wrote was judged by it"
    assert news.is_news(replace(nothing, assertion="out")), "whoever says that somebody is out always tells something"
    foreign = replace(nothing, claim="Tegen Beveren stond de ploeg compact")
    assert not news.is_news(foreign) and news.is_news(replace(foreign, headline_es="Beveren, un rival compacto"))
