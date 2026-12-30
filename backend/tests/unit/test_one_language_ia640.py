"""IA-640: a sentence for a Spanish reader is told in Spanish, in the chronicle and on the cards of the news. The sentences are the ones both told in Dec 2026,
with the players of the cards changed."""

from __future__ import annotations

import pytest

from fbi.ai import claim_text
from fbi.api.services import news
from fbi.core import one_language, spanish
from fbi.narrative import job

from .test_user_narrative import inp as of_the_checks


def told(text: str) -> str:
    out = job.tidy(text, "es")
    assert job.tidy(out, "es") == out, "told twice, the same"
    return out


@pytest.mark.parametrize(("written", "said"), [
    ("Sus expected goals son 1,71 a favor y 1,07 en contra por partido.", "Sus goles esperados son 1,71 a favor y 1,07 en contra por partido."),
    ("Con 2,2 expected goals a favor y 1,53 en contra por partido.", "Con 2,2 goles esperados a favor y 1,53 en contra por partido."),
    ("M. Hermoso es duda por un fastidio muscular en la coscia.", "M. Hermoso es duda por un fastidio muscular en el muslo."),
    ("Ouest-France lo da por convalecencia de la cuisse.", "Ouest-France lo da por convalecencia del muslo."),
    ("Abdoulaye Niang no podría jugar por una entorse de tobillo.", "Abdoulaye Niang no podría jugar por un esguince de tobillo."),
    ("Está de baja por una molestia al ginocchio.", "Está de baja por una molestia a la rodilla."),
    ("La caviglia de Yildiz mejora.", "El tobillo de Yildiz mejora."),
    ("Varela aparece en duda, con un ballottaggio con Cutrone.", "Varela aparece en duda, en duelo por el puesto con Cutrone."),
    ("El ballottaggio entre Esposito y Thuram sigue abierto.", "El duelo por el puesto entre Esposito y Thuram sigue abierto."),
    ("La duda se resolverá solo a ridosso della partita.", "La duda se resolverá solo poco antes del partido."),
    ("Piacentini está en forte dubbio por una lesión de hombro.", "Piacentini está en seria duda por una lesión de hombro."),
    ("Deberá cumplir la segunda jornada de sanción tras un pugno a Valle.", "Deberá cumplir la segunda jornada de sanción tras un puñetazo a Valle."),
    ("Moreno y Sohm figuran entre los diffidati del Venezia en el comunicato del Giudice Sportivo.",
     "Moreno y Sohm figuran entre los apercibidos de sanción del Venezia en el comunicado del juez deportivo."),
    ("Según CremonaSport, Djuric y Gerli estarían entre los infortunados de la Cremonese.", "Según CremonaSport, Djuric y Gerli estarían entre los lesionados de la Cremonese."),
    ("Nespola está de baja por un trauma contusivo en la mano.", "Nespola está de baja por un golpe en la mano."),
    ("M. Wallace está de baja por jumpers knee.", "M. Wallace está de baja por tendinitis rotuliana."),
    ("Erceg tiene una lesión por golpe en estado day-to-day, según OrcaScore.", "Erceg tiene una lesión por golpe que se evalúa día a día, según OrcaScore."),
    ("Dylan Jones se perdió el partido por una lesión leve (knock), sin más datos.", "Dylan Jones se perdió el partido por una lesión leve, sin más datos."),
    ("E. Le Fee está en duda, pendiente de un control de fitness de último momento.", "E. Le Fee está en duda, pendiente de un control físico de último momento."),
    ("Lincoln llega tras empatar 1-1 ante el Derby, en su latest match.", "Lincoln llega tras empatar 1-1 ante el Derby, en su último partido."),
    ("Según el manager Darrell Clarke, Connor Jennings regresa.", "Según el técnico Darrell Clarke, Connor Jennings regresa."),
    ("Un preview de 7M Sport da a Croux con lesión.", "Una previa de 7M Sport da a Croux con lesión."),
    ("Gabri Martínez está fuera de la convocatória por castigo.", "Gabri Martínez está fuera de la convocatoria por castigo."),
    ("Las alineaciones muestran los XI de los últimos partidos.", "Las alineaciones muestran los onces de los últimos partidos.")])
def test_a_word_the_outlet_wrote_is_told_with_the_spanish_one_and_its_article(written: str, said: str) -> None:
    assert told(written) == said


@pytest.mark.parametrize("written", [
    "Según Bola na Rede, Omonia 29is Maiou empató 1-1 y Choisy au Bac perdió.", "Nació en el Pays du Valois y juega en Le Mans.",
    "El manager general del club habló del fichaje.", "Lo publica Football Manager y lo repite La Partita.", "Avanzó en la fase de knock-out.", "Jack Marriott es una duda seria para Reading.", "Josh Eccles ha sido operado del tobillo, sin que se indique el plazo.",
    "Matheus Dias se pierde el partido si recibe un quinto cartón amarillo.", "Klose ve su posible vuelta como un 50-50, según BILD.", "Ganó por forfait la primera ronda."])
def test_what_is_spanish_or_a_name_stays_as_it_was(written: str) -> None:
    assert told(written) == written
    assert one_language.half_told(written) is None


def test_nothing_changes_in_english() -> None:
    assert job.tidy("The manager said his expected goals and the preview were wrong.", "en") == "The manager said his expected goals and the preview were wrong."


HALF_PORTUGUESE = "Avisou que seria traiçoeiro valorizar o momento del Mainz y pidió a su equipo more ganas."
IN_ENGLISH = "Mainz's latest match was a defeat at home to a side of the lower half."


@pytest.mark.parametrize(("text", "words"), [
    (HALF_PORTUGUESE, "traiçoeiro, valorizar, more"), (IN_ENGLISH, "was, defeat, at, home, side")])
def test_a_sentence_half_in_another_language_is_not_told(text: str, words: str) -> None:
    said = job.SentenceOut(text=told(text), refs=["P:form.home"])
    assert job.check_sentence(said, lang="es", section="home", inp=of_the_checks()) == f"is not told in Spanish: {words}"


@pytest.mark.parametrize("text", [
    "Mainz llega tras empatar 4-0 con el Dortmund...", "El último partido del Mainz terminó 2-2 en casa, y antes empató… ganó 3-0 fuera de casa.",
    "Un jugador del Mainz figura de baja por lesión en el isquiotibial... en la pantorrilla."])
def test_a_sentence_cut_or_corrected_half_way_is_not_told(text: str) -> None:
    said = job.SentenceOut(text=told(text), refs=["P:form.home"])
    assert job.check_sentence(said, lang="es", section="home", inp=of_the_checks()) == "is cut, or corrects itself, half-way (…)"


def test_one_word_alone_does_not_refuse_a_sentence_and_english_is_not_asked_for_spanish() -> None:
    assert one_language.other_language("El Mainz fue considerado kadroyu por su club.") == ()
    assert one_language.other_language("El Mainz jugó con a formação de siempre.") == ("formação",)
    one = job.SentenceOut(text="El Mainz llega con a formação de siempre.", refs=["P:form.home"])
    assert "Spanish" not in (job.check_sentence(one, lang="es", section="home", inp=of_the_checks()) or "")
    english = job.SentenceOut(text="The home side was at its best when it was over the halfway line.", refs=["P:form.home"])
    assert "Spanish" not in (job.check_sentence(english, lang="en", section="home", inp=of_the_checks()) or "")


def test_the_address_of_an_outlet_does_not_count() -> None:
    assert one_language.other_language("Según www.the-match-report.com, Salah está en duda.") == ()


# ── the cards of the news ──

@pytest.mark.parametrize(("written", "said"), [
    ("Alfa es sakat y figura en la lista de sakatlar de Bravo para el partido.", "Alfa está lesionado y figura en la lista de lesionados de Bravo para el partido."),
    ("A. Alfa está fuera por sakatl\u0131k (lesión de tobillo).", "A. Alfa está fuera por lesión de tobillo."),
    ("Alfa está cezal\u0131 (sancionado) para el partido.", "Alfa está sancionado para el partido."),
    ("Alfa está squalificato y no podrá jugar contra el Bravo.", "Alfa está sancionado y no podrá jugar contra el Bravo."),
    ("Alfa figura con blessure à la cheville (lesión de tobillo) en la sección de lesiones.", "Alfa figura con lesión de tobillo en la sección de lesiones."),
    ("Alfa aparece con blessure au genou en la lista de bajas de Bravo.", "Alfa aparece con lesión de rodilla en la lista de bajas de Bravo."),
    ("Según Le Parisien, Alfa está blessé desde hace meses por rotura de ligamento.", "Según Le Parisien, Alfa está lesionado desde hace meses por rotura de ligamento."),
    ("Alfa está suspendido (gesperrt) y no puede jugar para Bravo.", "Alfa está suspendido y no puede jugar para Bravo."),
    ("Alfa es duda, con estado 'Da valutare' y sin fecha de regreso.", "Alfa es duda, con estado por evaluar y sin fecha de regreso."),
    ("Alfa aparece como 'Da valutare' en la lista de bajas.", "Alfa aparece como duda en la lista de bajas."),
    ("El técnico dijo que Alfa 'va juca mâine' (jugará mañana) y se entrenó muy bien.", "El técnico dijo que Alfa jugará mañana y se entrenó muy bien."),
    ("Bravo tiene la nómina completa (\"Đầy đủ đội hình\").", "Bravo tiene la nómina completa."),
    ("365Scores indica que حامد الغامدي (Hamed Alfa) está ausente por lesión.", "365Scores indica que Hamed Alfa está ausente por lesión."),
    ("Ali Alfa (علي حسين) está convocado para el partido.", "Ali Alfa está convocado para el partido."),
    ("Alfa (escrito 파블로 사바그) está lesionado.", "Alfa está lesionado."),
    ("Alfa no jugará por acumulación de tarjetas; el texto lo escribe como «ديون لوبي».", "Alfa no jugará por acumulación de tarjetas.")])
def test_a_card_tells_it_in_spanish_and_once(written: str, said: str) -> None:
    assert claim_text.plainly(written) == said
    assert news.own_summary(written, None) == said, "and the card shows it"


@pytest.mark.parametrize("written", [
    "365Scores indica que las opciones de حامد الغامدي de jugar se han reducido por falta de condición física.",
    "Alfa avisou que seria traiçoeiro valorizar o momento del Bravo y pidió a su equipo more ganas de crecer y sumar los tres puntos.",
    "El jugador no poate fi folosit în meciul contra Bravo según el entrenador, que está sin más bajas.",
    "El entrenador dijo que Alfa tiene la cadera... el tobillo hinchado, mejora y se valorará al día siguiente."])
def test_a_card_does_not_show_a_sentence_half_told(written: str) -> None:
    assert spanish.reads_as_spanish(written), "which is why it was shown until now"
    assert news.own_summary(written, None) is None


@pytest.mark.parametrize("written", ["El técnico dijo 'vamos a ganar' (rueda de prensa del lunes).", "Alfa (lesión de tobillo) y Bravo (sancionado) no viajan.",
                                     "Según Nhận định, Bravo tiene la nómina completa.", "Alfa dijo que 'es una final' (sic) y que saldrán a ganar."])
def test_what_is_said_in_spanish_between_quotes_or_brackets_stays(written: str) -> None:
    assert one_language.in_spanish(written) == written
    assert one_language.half_told(written) is None


HALF = "Franclim Carvalho avisou que seria traiçoeiro valorizar o momento del Mainz y pidió a su equipo more ganas."


def test_the_chronicle_does_not_place_a_piece_of_news_half_in_another_language() -> None:
    assert not job._readable(HALF, "es", of_the_checks(), "diadejogo.pt")
    assert job._readable("Franclim Carvalho pidió a su equipo más ganas de sumar los tres puntos.", "es", of_the_checks(), "diadejogo.pt")
    assert job._in_its_mouth("Alfa está squalificato y no viaja.", "CONFIRMED", "tuttosport.com", "es") == "Alfa está sancionado y no viaja."
