"""IA-596: the readers' chronicles of 13 to 27 Dec 2026 read by hand. How sure a piece of news is, in a reader's words; no rumour of anything but an absence; and
the news of the match the code tells in them: once, with who says it, and never that somebody spoke without what he said. The sentences are the ones they told."""

from __future__ import annotations

from dataclasses import replace

import pytest

from fbi.ai import claim_text
from fbi.api.services import news as news_page
from fbi.narrative import job, level_words

from .test_narrative_news_ia569 import item as match_news
from .test_narrative_news_ia569 import texts
from .test_narrative_news_ia569 import told as chronicle
from .test_news_cards import TEAMS, row
from .test_user_narrative import good
from .test_user_narrative import inp as of_the_checks
from .test_user_narrative import news as item


def told(text: str, lang: str = "es") -> str:
    out = job.tidy(text, lang)
    assert job.tidy(out, lang) == out, "told twice, the same"
    return out


@pytest.mark.parametrize(("written", "said"), [
    ("Según Il Secolo XIX, Tutino sería titular en ataque, aunque la información es probable.", "Según Il Secolo XIX, Tutino sería titular en ataque."),
    ("Según Tuttosport, Estupinan no será convocado por un problema en la rodilla; la información es probable y no está confirmada.",
     "Según Tuttosport, Estupinan no será convocado por un problema en la rodilla."),
    ("Según una vista previa del club, Jack Shorrock es inelegible hasta el 1 de enero, un dato probable.",
     "Según una vista previa del club, Jack Shorrock es inelegible hasta el 1 de enero."),
    ("Según una fuente, Jensen Weir regresa tras cumplir su suspensión, algo que solo es probable.", "Según una fuente, Jensen Weir regresa tras cumplir su suspensión."),
    ("Según tgbiancoscudato, Sgarbi podría recuperarse y ser titular, aunque es una información probable.", "Según tgbiancoscudato, Sgarbi podría recuperarse y ser titular."),
    ("Inzaghi aún no ha decidido el once inicial, según sports.asharq.com, en una información probable.", "Inzaghi aún no ha decidido el once inicial, según sports.asharq.com."),
    ("Según Le Parisien, Vitinha y Marquinhos serán ausencias por rotación, según una información probable.", "Según Le Parisien, Vitinha y Marquinhos serán ausencias por rotación."),
    ("Según EFE (Infobae), una información probable, Abraham Paz cuenta con prácticamente toda la plantilla.",
     "Según EFE (Infobae), Abraham Paz cuenta con prácticamente toda la plantilla."),
    ("Nicolaisen figura como lesionado en varias informaciones, aunque son fuentes probables y no confirmadas; según Sport.fr, no figura en la convocatoria.",
     "Nicolaisen figura como lesionado en varias informaciones; según Sport.fr, no figura en la convocatoria."),
    ("Según Sportingnews, un informe probable indica que Okungbowa está lesionado.", "Según Sportingnews, Okungbowa está lesionado."),
    ("Brad Spencer permanece de baja en Falkirk según un informe probable de BBC.", "Brad Spencer permanece de baja en Falkirk según un informe de BBC."),
])
def test_the_level_goes_away_when_the_sentence_says_who_tells_it(written: str, said: str) -> None:
    assert told(written) == said


@pytest.mark.parametrize(("written", "said"), [
    ("Siebe Van der Heyden es duda por sobrecarga muscular, según una información probable.", "Siebe Van der Heyden es duda por sobrecarga muscular, según una información sin confirmar."),
    ("Según una fuente probable, Tye Barton no podrá jugar por suspensión.", "Según una información sin confirmar, Tye Barton no podrá jugar por suspensión."),
    ("Según una fuente probable, Chaiwat Buran se pierde el partido por sanción, aunque la información no está confirmada.",
     "Según una información publicada, Chaiwat Buran se pierde el partido por sanción, aunque la información no está confirmada."),
    ("Sallai está a una tarjeta amarilla de la suspensión, según informes probables.", "Sallai está a una tarjeta amarilla de la suspensión, según informes sin confirmar."),
    ("Tribuna y otras fuentes sitúan más bajas en el Hull, entre ellas Morita, pero son informaciones probables y no confirmadas.",
     "Tribuna y otras fuentes sitúan más bajas en el Hull, entre ellas Morita, pero son informaciones sin confirmar."),
    ("Varios jugadores del Sheffield Wednesday aparecen como lesionados en un agregador, y ese dato es solo probable.",
     "Varios jugadores del Sheffield Wednesday aparecen como lesionados en un agregador, y ese dato no está confirmado."),
    ("Las informaciones sobre los ausentes de Las Palmas también son probables, no confirmadas.", "Las informaciones sobre los ausentes de Las Palmas tampoco están confirmadas."),
])
def test_where_nobody_is_named_it_is_said_as_a_reader_understands_it(written: str, said: str) -> None:
    assert told(written) == said


@pytest.mark.parametrize("written", [
    "Dudu aparece como guardameta en el once probable del Portimonense, según diadejogo.pt.", "El regreso de Joe Grimwood es solo probable, según theseax.com.",
    "Foot Mercato indica a Tristan Aldcroft Panduro con una lesión en el pie, una baja probable.", "Harry McHugh es poco probable que juegue tras salir lesionado, según la vista previa.",
    "Las alineaciones de ambos equipos son solo probables y no confirmadas; la oficial se publicará una hora antes del partido.",
    "El pronóstico de PrediGol ve como desenlace más probable la victoria de Barnet: casi 5 de cada 10 veces."])
def test_a_player_a_line_up_or_a_result_may_be_probable(written: str) -> None:
    assert told(written) == written


@pytest.mark.parametrize(("written", "said"), [
    ("According to Il Secolo XIX, Tutino is likely to start up front, although the report is probable.", "According to Il Secolo XIX, Tutino is likely to start up front."),
    ("Brad Spencer is reported as still out by the Daily Record, which is only a probable report.", "Brad Spencer is reported as still out by the Daily Record."),
    ("Siebe Van der Heyden is doubtful because of muscle overload, according to a probable report.", "Siebe Van der Heyden is doubtful because of muscle overload, according to an unconfirmed report."),
    ("A probable report from Sportingnews says Okungbowa is injured.", "A report from Sportingnews says Okungbowa is injured."),
    ("Jacob Murrell is out with a hamstring injury according to a probable BBC report.", "Jacob Murrell is out with a hamstring injury according to a BBC report."),
    ("Reports on the starting lineups for both sides are probable, not confirmed, and Scott Arfield may not start.",
     "Reports on the starting lineups for both sides are not confirmed, and Scott Arfield may not start."),
    ("M. Felici is out, and reports on Felici's injury, which he is out of, are probable.", "M. Felici is out, and reports on Felici's injury, which he is out of, are probable.")])
def test_the_same_in_english(written: str, said: str) -> None:
    assert told(written, "en") == said


def test_a_sentence_never_ends_up_without_who_tells_it() -> None:
    bare = "Dahud figura como lesionado, aunque el dato es probable."
    assert level_words.level_told(bare, "es", lambda _: False) == "Dahud figura como lesionado, aunque el dato no está confirmado."
    kept = level_words.level_told(bare, "es", lambda t: "probable" in t)
    assert kept == bare, "it would have lost it: left as it was written"


def test_the_words_of_another_language_have_the_spanish_one() -> None:
    assert told("Según Bola na Rede, el onze probable del Braga incluiría a Bernardo Fontes.") == "Según Bola na Rede, el once probable del Braga incluiría a Bernardo Fontes."
    assert told("Según la preview de Wolves, Mohamed Toure no estaría disponible.") == "Según la previa de Wolves, Mohamed Toure no estaría disponible."
    assert told("Venturi aparece como único jugador diffidato del Avellino.") == "Venturi aparece como único jugador apercibido de sanción del Avellino."
    assert told("Moreno y Sohm figuran entre los diffidati del Venezia.") == "Moreno y Sohm figuran entre los apercibidos de sanción del Venezia."
    assert told("El XI esperado incluye a Harry Whitwell, y Calhanoglu no está disponible para esta gara.") == (
        "El once esperado incluye a Harry Whitwell, y Calhanoglu no está disponible para este partido.")
    assert told("According to the preview, the XI is not known.", "en") == "According to the preview, the XI is not known."
    assert told("Juegan en el estadio Pío XI de Alfa.") == "Juegan en el estadio Pío XI de Alfa."


def test_only_an_absence_is_told_as_a_rumour() -> None:
    assert all(job.tellable({"status": "RUMOR", "kind": k}) for k in ("injury", "suspension", "doubtful"))
    assert not any(job.tellable({"status": "RUMOR", "kind": k}) for k in ("news", "coach", "lineup", "transfer", None))
    assert all(job.tellable({"status": s, "kind": "news"}) for s in ("CONFIRMED", "PROBABLE", "CONTRADICTORY"))


PROBABLE = item(102, "PROBABLE", "Mohamed Salah está en duda por unas molestias en el tobillo.", source="www.btfnews.com")


@pytest.mark.parametrize(("text", "ok"), [
    ("Mohamed Salah está en duda por unas molestias en el tobillo.", False), ("Mohamed Salah está en duda por unas molestias en el tobillo, aunque no está confirmado.", True),
    ("BTF News da como duda a Mohamed Salah por unas molestias en el tobillo.", True), ("En btfnews.com dan como duda a Mohamed Salah.", True),
    ("Liverpool tiene en duda a Mohamed Salah por unas molestias en el tobillo.", False)])
def test_a_probable_item_is_no_fact_when_its_outlet_is_named_or_it_is_called_unconfirmed(text: str, ok: bool) -> None:
    inp = of_the_checks(news=(PROBABLE, item(103, "PROBABLE", "Mohamed Salah es duda.", source="liverpool.com")))
    problem = job.check_sentence(job.SentenceOut(text=text, refs=["E:102", "E:103"]), lang="es", section="risks", inp=inp)
    assert problem == (None if ok else "a probable item told as a fact (attribute it)")


@pytest.mark.parametrize(("lang", "text", "ok"), [
    ("es", "Max Watters también se perderá el partido.", True), ("es", "Agbadou y Trossard se perderán el encuentro por sus lesiones.", True), ("es", "Agbadou se va a perder el duelo.", True),
    ("es", "El Liverpool perderá el partido.", False), ("es", "Los dos equipos perderán puntos.", False), ("es", "El Liverpool va a perder.", False),
    ("es", "No es seguro que Gattoni y Curado jueguen.", True), ("es", "Es seguro que Gattoni juega.", False), ("es", "Una baja casi segura.", False),
    ("es", "Magnani está convocado, sin certeza de ser titular.", True), ("es", "La convocatoria no garantiza que vaya a ser titular.", True), ("es", "Garantiza goles.", False),
    ("es", "Arteta aseguró que Saka quiere volver cuanto antes.", True), ("es", "Un medio asegura que Yousef está lesionado.", True), ("es", "El Liverpool se asegura la victoria.", False),
    ("en", "He is training again, with no certainty he will be called up.", True), ("en", "The coach is not sure of Dalby.", True), ("en", "He is certain to start.", False)])
def test_a_word_of_certainty_said_of_who_misses_a_match_or_denied_is_no_promise(lang: str, text: str, ok: bool) -> None:
    assert (job.FORBIDDEN[lang].search(job.fold(text)) is None) is ok


def test_a_list_of_who_is_out_may_rest_on_a_piece_of_news_for_each() -> None:
    names = ("Alfa", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf", "Hotel")
    inp = of_the_checks(news=tuple(item(200 + i, "CONFIRMED", f"{n} no jugará.") for i, n in enumerate(names)))
    said = job.SentenceOut(text=f"{', '.join(names[:-1])} y {names[-1]} no jugarán.", refs=[f"E:{200 + i}" for i in range(8)])
    assert job.check_sentence(said, lang="es", section="risks", inp=inp) is None
    with_a_fact = said.model_copy(update={"refs": [*said.refs[:6], "P:fixture"]})
    assert job.check_sentence(with_a_fact, lang="es", section="risks", inp=inp) == "7 references (1 to 6)"


def written(text: str, english: str, *refs: str) -> job.NarrativeOut:
    data = good()
    data["es"]["risks"], data["en"]["risks"] = [{"text": text, "refs": list(refs)}], [{"text": english, "refs": list(refs)}]
    return job.NarrativeOut.model_validate(data)


def test_a_sentence_that_does_not_say_who_tells_it_gets_its_outlet_from_the_code() -> None:
    """54 of the matches of 25 to 27 Dec 2026 lost a sentence by it: «Dominic Iorfa es duda tras salir al descanso…»."""
    inp = of_the_checks(news=(item(101, "CONFIRMED", "Lisandro Martínez es baja."), PROBABLE, item(103, "RUMOR", "Se dice que el portero no viajó.")))
    out = job.with_its_outlet(written("Mohamed Salah está en duda por unas molestias.", "Mohamed Salah is a doubt with a knock.", "P:absences.away.1", "E:102"), inp)
    assert (out.es.risks[0].text, out.en.risks[0].text) == ("Mohamed Salah está en duda por unas molestias, según btfnews.com.",
                                                            "Mohamed Salah is a doubt with a knock, according to btfnews.com.")
    assert job.with_its_outlet(out, inp) == out and out.es.home == written("x" * 12, "x" * 12, "E:102").es.home, "once, and no other sentence"
    assert job.validate(out, inp).ok
    for text, refs in (("Lisandro Martínez se pierde el partido.", ("E:101",)), ("Mohamed Salah es duda, según Marca.", ("E:102",)),
                       ("Se habla del portero del Manchester United.", ("E:103",)), ("Mohamed Salah es duda por unas molestias.", ("P:absences.away.1",)),
                       ("Mohamed Salah es duda: " + "x" * 330 + ".", ("E:102",))):
        same = written(text, "It is the same in English, whatever it says here.", *refs)
        assert job.with_its_outlet(same, inp).es == same.es, text
    two = of_the_checks(news=(PROBABLE, item(104, "PROBABLE", "Mohamed Salah no se ha entrenado.", source="www.bbc.com")))
    cases: tuple[tuple[str, str, tuple[str, ...], tuple[str, str]], ...] = (
            ("Mohamed Salah es duda por unas molestias, según una información sin confirmar.", "Mohamed Salah is a doubt with a knock, according to an unconfirmed report.",
             ("E:102",), ("Mohamed Salah es duda por unas molestias, según btfnews.com.", "Mohamed Salah is a doubt with a knock, according to btfnews.com.")),
            ("Según una información, Mohamed Salah es duda.", "According to a report, Mohamed Salah is a doubt.", ("E:104",),
             ("Según bbc.com, Mohamed Salah es duda.", "According to bbc.com, Mohamed Salah is a doubt.")),
            ("Mohamed Salah es duda y no se ha entrenado.", "Mohamed Salah is a doubt and has not trained.", ("E:102", "E:104"),
             ("Mohamed Salah es duda y no se ha entrenado, según btfnews.com y bbc.com.", "Mohamed Salah is a doubt and has not trained, according to btfnews.com and bbc.com.")),
            ("Según una información de bbc.com, Mohamed Salah es duda.", "According to a report from bbc.com, Mohamed Salah is a doubt.", ("E:104",),
             ("Según una información de bbc.com, Mohamed Salah es duda.", "According to a report from bbc.com, Mohamed Salah is a doubt.")))
    for text, english, cites, said in cases:
        made = job.with_its_outlet(written(text, english, *cites), two)
        assert (made.es.risks[0].text, made.en.risks[0].text) == said
    nobody = of_the_checks(news=(item(102, "PROBABLE", "Mohamed Salah es duda.", source=None),))
    assert job.with_its_outlet(written("Mohamed Salah es duda.", "Mohamed Salah is a doubt.", "E:102"), nobody).es.risks[0].text == "Mohamed Salah es duda."


# ── the news of the match the code tells ─────────────────────────────────────────────────────────────────────────────────────────

SPOKE = ("Nathan Jones habló en la previa del duelo de Boxing Day ante el Southampton.", "El nuevo fichaje del Whitby Town, Paul Rooney, habló de cara al partido.",
         "Rik De Mil ofreció una rueda de prensa previa al partido, dio novedades sobre los lesionados e hizo balance de la primera mitad de la temporada.",
         "Neil Gibson habló en una entrevista de Alty TV sobre los dos partidos clave que se avecinan tras Navidad, empezando por Scunthorpe.")
SAID = ("Schumacher habló de la sanción de Gaizka Larrazabal tras su expulsión en Watford y afirmó que el equipo tiene opciones para sustituirlo.",
        "Parkinson habló de un punto dulce en el que los jugadores jóvenes han aprovechado las oportunidades.", "Hollerbach quiere ver más disciplina y cohesión en su equipo.",
        "Bruce no tiene ni idea de la gravedad de la lesión de espalda de Dominic Iorfa.")


def test_that_somebody_spoke_is_no_news_without_what_he_said() -> None:
    assert all(claim_text.only_spoke(c) for c in SPOKE) and not any(claim_text.only_spoke(c) for c in SAID)
    page = [replace(row(claim=c, kind="news", assertion="info", player=None), news_type="statement") for c in (SPOKE[0], SAID[0])]
    assert [news_page.is_news(r) for r in page] == [False, True]
    assert news_page.is_news(replace(page[0], news_type="coach")), "who is on the bench is news by itself"
    placed = job._chosen(of_the_checks(context=(match_news(900, "home", SPOKE[0], None, kind="statement", level="baja", speaker="Nathan Jones"),)))
    assert placed == {}


def test_nobody_says_se_informa_de_que() -> None:
    claim = "Se informa de que el Pisa busca un nuevo entrenador para la segunda vuelta."
    assert job._in_its_mouth(claim, "PROBABLE", "pisanews.net", "es") == "Según pisanews.net, el Pisa busca un nuevo entrenador para la segunda vuelta."
    assert job._in_its_mouth(claim, "CONFIRMED", "pisanews.net", "es") == "El Pisa busca un nuevo entrenador para la segunda vuelta."
    assert job._in_its_mouth("It is reported that Pisa are looking for a new coach.", "PROBABLE", "pisanews.net", "en") == (
        "According to pisanews.net, Pisa are looking for a new coach.")


RUDONI = match_news(900, "home", "Lampard explicó que el equipo sigue vigilando la forma física de Jack Rudoni, que sufrió un golpe en el hombro en Bournemouth.", "Lampard one.",
                    kind="statement", level="baja", speaker="Frank Lampard", person="Jack Rudoni")


@pytest.mark.parametrize(("change", "same"), [
    ({"claim": "Lampard se mostró confiado en que Jack Rudoni no se perderá el partido tras el problema de gemelo.", "person": "Frank Lampard"}, True),
    ({"claim": "Lampard dijo que Rudoni podría jugar unos minutos.", "person": "J. Rudoni", "speaker": "Lampard"}, True),
    ({"claim": "Lampard dijo que Haji Wright sigue sin entrenar y que Jack Rudoni tampoco.", "person": "Haji Wright"}, False),
    ({"claim": "Alonso dijo que Jack Rudoni es el jugador que más le preocupa.", "speaker": "Xabi Alonso", "person": "Jack Rudoni"}, False),
    ({"claim": "Lampard dijo que el equipo llega muy bien al duelo en Bournemouth.", "person": "Frank Lampard"}, False),
    ({"claim": "El club anunció el fichaje de Jack Rudoni.", "kind": "transfer", "speaker": None}, False)])
def test_the_same_thing_is_told_once(change: dict[str, str | None], same: bool) -> None:
    given: dict[str, str | None] = {"claim": "", "kind": "statement", "speaker": "Frank Lampard", "person": "Jack Rudoni", **change}
    other = match_news(901, "home", str(given["claim"]), "Lampard two.", kind=str(given["kind"]), level="baja", speaker=given["speaker"], person=given["person"])
    if same:
        assert job.fold(str(RUDONI.person)) != job.fold(str(other.person)), "nor by the name each was read with alone"
    inp = of_the_checks(home="Coventry", away="Chelsea", context=(RUDONI, other))
    assert job.same_matter(RUDONI, other, inp) is same and job.same_matter(other, RUDONI, inp) is same


def test_a_name_in_another_alphabet_and_a_team_are_nobody() -> None:
    one = match_news(900, "away", "Carlos Neto ya se ha despedido del Pattani.", None, kind="transfer", person="Carlos Neto")
    inp = of_the_checks(home="Sisaket United", away="Pattani")
    for person in ("\u0e04\u0e32\u0e23\u0e4c\u0e25\u0e2d\u0e2a", "Pattani", None):
        other = match_news(901, "away", "Pattani FC confirmó la salida de Carlos Neto y le agradeció su contribución.", None, kind="transfer", person=person)
        assert job.same_matter(one, other, inp)


def test_the_page_names_nobody_in_another_alphabet() -> None:
    r = replace(row(claim="Pattani FC confirmó la salida de Carlos Neto.", kind="news", assertion="info", player=None), news_type="transfer", person="Carlos Neto")
    (card,) = news_page.cards([r], TEAMS)
    assert card.person == "Carlos Neto"
    (card,) = news_page.cards([replace(r, person="\u0e04\u0e32\u0e23\u0e4c\u0e25\u0e2d\u0e2a")], TEAMS)
    assert card.person is None


def test_what_the_writer_already_told_of_a_statement_is_not_told_again() -> None:
    again = match_news(900, "home", "Amorim dijo que Lisandro Martínez está cerca de volver, pero que no estará el domingo.", "Amorim said it.", kind="statement", level="baja",
                       speaker="Ruben Amorim", person="Lisandro Martínez")
    other = match_news(901, "home", "Amorim dijo que Benjamin Sesko será titular.", "Amorim said Benjamin Sesko will start.", kind="statement", level="baja",
                       speaker="Ruben Amorim", person="Benjamin Sesko")
    inp = of_the_checks(context=(again, other))
    written = ["Según Amorim, Lisandro Martínez está descartado para el domingo.", "Bruno Fernandes suma 7 goles."]
    assert [x["refs"] for x in job.news_placed(inp)["home"]["es"]] == [["E:900"], ["E:901"]]
    assert [x["refs"] for x in job.news_placed(inp, written)["home"]["es"]] == [["E:901"]]
    assert not job.said_by_the_writer(again, ["Lisandro Martínez es baja por lesión."], inp), "a player told out is not what the coach said of him"
    assert good()["es"]["home"] and next(t for t, by in texts(chronicle(context=(other,)), "es", "home") if by == job.BY_CODE).startswith("Amorim dijo que Benjamin Sesko")
