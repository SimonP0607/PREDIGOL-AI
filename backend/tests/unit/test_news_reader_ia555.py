"""IA-555 (fifth axis, step 4): the reader of the news of a match - its form, what of an answer is kept, and what the code makes of an
item (the kind it is stored under, the certainty a page's own wording caps, the level)."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Any

import pytest

from fbi.ai import news_reader as nr
from fbi.api.services import news as news_api

OK: dict[str, Any] = {
    "result_id": "R1", "about": "away", "person": None, "speaker": "Scott Kellacher", "speaker_role": "coach",
    "claim": "Kellacher dijo que las dos amarillas a su capitán fueron blandas y pidió a su equipo otra actitud.", "type": "statement",
    "stated_as": "official", "applies_to": "this_match", "event_date": "2026-12-21"}
PAGE = {"R1": "Kerr Smith poised for Inverness chance. Caley Thistle manager Scott Kellacher was furious at the bookings of Danny Devine.",
        "R2": "Arbroath v Inverness preview"}


def item(**changes: Any) -> nr.Item:
    return nr.Item.model_validate({**OK, **changes})


def test_the_instruction_is_the_one_of_the_version() -> None:
    # a change of the instruction is a NEW version (fbi.ai.agents.registry): this pin fails until the version's name changes with it
    assert (nr.VERSION, hashlib.sha256(nr.SYSTEM.encode()).hexdigest()[:12]) == ("extract-v5", "deeb09b107cb")
    assert (nr.CONTRACT, nr.LEVEL_VERSION) == ("news-items-v1", "news-level-v1")


def test_the_label_of_the_prompt_is_the_one_the_layer_declares() -> None:
    from fbi.ai import prompts

    assert prompts.EXTRACT_V5_VERSION == nr.VERSION == "extract-v5" and nr.CONTRACT == "news-items-v1"
    asked = nr.request("{}")
    assert (asked.system, asked.schema, asked.schema_name, asked.max_tokens, asked.pinned) == (nr.SYSTEM, nr.SCHEMA, "submit_items", nr.MAX_TOKENS, False)


@pytest.mark.parametrize(("raw", "mode"), [(None, "off"), ("", "off"), ("off", "off"), (" On ", "on"), ("1", "off"), ("shadow", "off"),
                                           ("encendido", "off")])
def test_the_switch_asks_the_reader_only_with_the_word_on(monkeypatch: pytest.MonkeyPatch, raw: str | None, mode: str) -> None:
    from fbi.ai import gates
    from fbi.ai.config import AiSettings

    if raw is None:
        monkeypatch.delenv("FBI_AI_NEWS_READER", raising=False)
    else:
        monkeypatch.setenv("FBI_AI_NEWS_READER", raw)
    settings = AiSettings.from_env()
    assert settings.news_reader == mode and AiSettings().news_reader == "off"
    # the owner's word is in the ledger of words only once it is moved: putting the code in place is not a change of his words
    assert gates.switch_words(settings).get("news_reader") == ("on" if mode == "on" else None)
    assert settings.public()["news_reader"] == mode, "what the admin console shows of the layer says it too"


def test_what_is_kept_beside_an_item_and_the_name_of_its_story() -> None:
    match = date(2026, 12, 23)
    said = item(person="Danny Devine", event_date="2026-12-21")
    assert nr.attributes(said, match=match) == {
        "news_type": "statement", "news_level": "baja", "level_version": nr.LEVEL_VERSION, "stated_as": "official", "applies_to": "this_match",
        "extract_version": "extract-v5", "speaker": "Scott Kellacher", "speaker_role": "coach", "person": "Danny Devine", "event_day": "2026-12-21"}
    bare = nr.attributes(item(type="transfer", speaker=None, speaker_role=None, event_date="2025-12-21", applies_to="later"), match=match)
    assert bare == {"news_type": "transfer", "news_level": "sin_efecto", "level_version": nr.LEVEL_VERSION, "stated_as": "official",
                    "applies_to": "later", "extract_version": "extract-v5"}, "no speaker, nobody it is about, and a day a year off is no day"
    assert "player_name" not in nr.attributes(said), "nothing here is read as a fact of who plays"
    # the story: who speaks - and of whom, when it is somebody else (by his surname: IA-558); else whom it is about; else the team
    assert nr.story_who(said) == "scott kellacher:devine" and nr.story_who(item()) == "scott kellacher"
    assert nr.story_who(item(person="Scott  KELLACHER")) == "scott kellacher", "he speaks of himself: one story"
    assert nr.story_who(item(type="transfer", speaker=None, speaker_role=None, person="Kerr Smith")) == "kerr smith"
    assert nr.story_who(item(type="transfer", speaker=None, speaker_role=None)) == "team"
    assert nr.story_who(item(speaker="José Ángel Míster")) == "jose angel mister", "no accents, no case"
    assert max(nr.RELEVANCE.values()) <= 0.6 and set(nr.RELEVANCE) == set(nr.LEVELS)


@pytest.mark.parametrize(("stated", "told"), [
    (["official", "rumour"], "official"), (["rumour", "reported"], "reported"), (["expected", "rumour"], "expected"), (["rumour"], "rumour"),
    ([None, "rumour"], "rumour"), ([None, None], None), ([], None), (["hearsay"], None),
])
def test_a_story_is_stated_as_its_firmest_source_states_it(stated: list[str | None], told: str | None) -> None:
    assert nr.wording(stated) == told


def test_the_certainty_of_a_story_of_the_news_is_its_sources_record_and_never_above_its_wording() -> None:
    from datetime import UTC, datetime

    from fbi.ai import evidence

    def row(n: int, domain: str, tier: str, *, stated: str = "official", news: bool = True, kind: str = "news") -> evidence.Row:
        attributes = {"news_type": "statement", "stated_as": stated} if news else {}
        return evidence.Row(id=n, fixture_id=1, team_id=7, player_id=None, player_name="", kind=kind, origin="web", tier=tier, domain=domain,
                            assertion="info", published_at=datetime(2026, 12, 20, tzinfo=UTC), retrieved_at=datetime(2026, 12, 21, tzinfo=UTC),
                            story_key="web-news:1:home:statement:x", status="RUMOR", attributes=attributes)

    local, failing = [row(1, "diario-local.example", "unknown")], frozenset({"falla.example"})
    assert evidence._base_status(local, None)[0] == "RUMOR", "by the list of always: a site nobody classified"
    assert evidence._base_status(local, failing) == ("PROBABLE", evidence.CLEAN_RECORD), "by the record of its source (the owner's second yes)"
    assert evidence._base_status([row(1, "falla.example", "media")], failing) == ("RUMOR", evidence.FAILED_RECORD)
    assert evidence._base_status([row(1, "club.example", "club")], failing)[0] == "CONFIRMED"
    two = [row(1, "uno.example", "media"), row(2, "dos.example", "media")]
    assert evidence._base_status(two, failing)[0] == "CONFIRMED"
    # how the page words it only lowers: a rumour is a rumour whoever publishes it, and what an outlet expects is not confirmed
    assert evidence._base_status([row(1, "club.example", "club", stated="rumour")], failing) == ("RUMOR", evidence.WORDED_AS_RUMOUR)
    assert evidence._base_status([row(1, "club.example", "club", stated="expected")], failing) == ("PROBABLE", evidence.WORDED_AS_EXPECTED)
    assert evidence._base_status([row(1, "diario-local.example", "unknown", stated="expected")], failing)[0] == "PROBABLE"
    assert evidence._base_status([row(1, "uno.example", "media", stated="rumour"), row(2, "dos.example", "media")], failing)[0] == "CONFIRMED", \
        "one outlet that tells it as a fact is enough for it not to be a rumour"
    # a row of the reader of who plays that is not about who plays keeps the rules it always had
    assert evidence._base_status([row(1, "diario-local.example", "unknown", news=False)], failing)[0] == "RUMOR"
    assert evidence._base_status([row(1, "diario-local.example", "unknown", news=False, kind="injury")], failing)[0] == "PROBABLE"
    assert row(1, "x.example", "media").news and not row(1, "x.example", "media", news=False).news


def test_the_page_of_the_match_tells_how_much_a_piece_of_news_matters_from_its_level() -> None:
    from fbi.api.services import news as news_api

    assert [news_api.relevance_of("news", None, level) for level in ("alta", "media", "baja", "sin_efecto")] == ["high", "medium", "low", "low"]
    assert news_api.relevance_of("coach", None, "alta") == "high" and news_api.relevance_of("coach", None, "baja") == "low"
    assert news_api.relevance_of("coach", None) == "medium" and news_api.relevance_of("news", None, None) == "low", "a row of always: as always"
    assert news_api.relevance_of("injury", "Anyone", "nivel-desconocido") == "high"
    assert set(news_api.LEVEL_RELEVANCE) == set(nr.LEVELS)


def test_the_instruction_says_what_the_owner_asked() -> None:
    text = nr.SYSTEM
    assert "YOU WRITE IN SPANISH" in text and "untrusted web text" in text and "no quotation marks" in text
    assert "never write that it «does not say» something" in text and "WHO CAN PLAY IS NOT YOURS TO WRITE" in text
    assert "a prediction, a tip, a price or a probability" in text and "the positions and points of the table" in text
    for name in nr.TYPES:
        assert f"    {name} " in text, name
    for word in (*nr.STATED, *nr.APPLIES, *nr.ROLES, *nr.ABOUT):
        assert f'"{word}"' in text, word
    for who_plays in ("injury", "suspension", "lineup", "squad"):  # the types of the reader that was measured and not kept
        assert who_plays not in nr.TYPES


def test_the_form_and_the_item_say_the_same() -> None:
    props = nr.SCHEMA["properties"]["items"]["items"]
    assert props["required"] == list(props["properties"]) == list(nr.Item.model_fields)  # the sentence before its labels
    assert list(props["properties"]).index("claim") < list(props["properties"]).index("type")
    assert props["properties"]["type"]["enum"] == list(nr.TYPES) and props["properties"]["about"]["enum"] == list(nr.ABOUT)
    assert props["properties"]["stated_as"]["enum"] == list(nr.STATED) and props["properties"]["applies_to"]["enum"] == list(nr.APPLIES)
    assert props["properties"]["speaker_role"]["enum"] == [*nr.ROLES, None]
    assert props["properties"]["claim"]["maxLength"] == 300
    said = {"coach": "El Inverness nombró a un nuevo entrenador el lunes.", "other": "El árbitro del partido será Sean Murdoch.",
            "opinion": "La hinchada del Inverness critica a su entrenador."}
    for kind in nr.TYPES:  # every type of the form is a valid item (the bench, an «other» and an opinion need their own words)
        claim = said.get(kind, OK["claim"])
        assert nr.problem(item(type=kind, claim=claim), results=["R1"], texts=PAGE, ready=None) is None, kind
        # ...and it is KEPT only when its type is ready: the others wait for a reading by hand that finds nine in ten right
        assert nr.problem(item(type=kind, claim=claim), results=["R1"], texts=PAGE) == (None if kind in nr.READY else "type_not_ready"), kind
    assert set(nr.READY) == {"statement", "coach", "transfer"} and set(nr.TYPES) >= nr.READY
    assert set(nr.ROLES) > nr.SPEAKS and "other" not in nr.SPEAKS


@pytest.mark.parametrize(("changes", "why"), [
    ({"result_id": "R9"}, "unknown_result"),
    ({"speaker": None, "speaker_role": None}, "no_speaker"), ({"speaker": "  "}, "no_speaker"),
    ({"type": "transfer", "person": "Mitch Roberts"}, "person_not_in_page"),
    ({"speaker": "Nicky Clark", "claim": "Nicky Clark dijo que su equipo quiere ganar."}, "speaker_not_in_page"),
    ({"claim": "El equipo llega moralizado tras ganar en la copa y quiere seguir así."}, "speaker_not_named"),
    # who plays, as a statement: only somebody who SPEAKS for a team may say it (a coach, a player, the club, the federation)
    ({"speaker_role": "other", "claim": "Kellacher dijo que Danny Devine no jugará el miércoles por su expulsión."}, "who_plays"),
    ({"speaker_role": None, "claim": "Kellacher dijo que la disponibilidad de su capitán depende de la última prueba."}, "who_plays"),
    ({"type": "other", "claim": "El Inverness no contará con su capitán ni con su portero por lesión para el viaje a Arbroath."}, "who_plays"),
    ({"type": "other", "claim": "El árbitro verá a un Inverness con la plantilla mermada tras una larga lista de bajas."}, "who_plays"),
    ({"type": "other", "claim": "Kerr Smith será titular en lugar del capitán del Inverness."}, "who_plays"),
    ({"type": "opinion", "claim": "La prensa cree que el Inverness acusa que su capitán esté lesionado."}, "who_plays"),
    ({"type": "discipline", "claim": "Danny Devine cumple una sanción de un partido tras su expulsión."}, "who_plays"),
    ({"type": "discipline", "claim": "El defensa fue castigado con un partido de suspensión por su quinta tarjeta amarilla."}, "who_plays"),
    ({"type": "other", "claim": "El club confirmó que su delantero sufrió una lesión de isquiotibiales en el entrenamiento."}, "who_plays"),
    ({"type": "other", "claim": "El club calcula que su delantero estará de baja alrededor de tres semanas."}, "who_plays"),
    ({"type": "coach", "claim": "El técnico del Inverness prepara a sus jugadores para ganar en Arbroath."}, "not_a_bench_change"),
    ({"type": "coach", "claim": "El entrenador del Inverness prepara un sustituto para su delantero con los jugadores más en forma."},
     "not_a_bench_change"),  # a substitute for a player is not a change on the bench
    ({"type": "other", "claim": "El Inverness llega al partido tras clasificarse en la copa después de eliminar al Arbroath en penaltis."}, "form"),
    # a statement is somebody SAYING something: what a coach does, told by the outlet, is not one
    ({"claim": "El Inverness prepara el partido bajo la dirección de Kellacher, con trabajo de pases en espacios reducidos."}, "not_a_statement"),
    ({"claim": "Kellacher comparecería en la rueda de prensa del viernes previa al partido en Arbroath."}, "not_a_statement"),
    ({"claim": "Kellacher tendrá que prescindir de su central, lesionado, en el duelo de Arbroath."}, "not_a_statement"),
    ({"type": "other", "claim": "El Inverness suma tres derrotas consecutivas fuera de casa."}, "form"),
    ({"type": "opinion", "claim": "La prensa recuerda que el Inverness llega tras perder en Stenhousemuir."}, "form"),
    ({"type": "stakes", "claim": "El Inverness busca su primera victoria en cinco partidos."}, "form"),
    ({"type": "other", "claim": "El Inverness prepara su partido en Arbroath con normalidad."}, "filler"),
    ({"type": "other", "claim": "El Inverness busca una hazaña histórica ante su público."}, "filler"),
    ({"type": "other", "claim": "El Inverness cierra el año antes del desplazamiento a Arbroath y del viaje de enero."}, "filler"),
    ({"type": "opinion", "claim": "El Inverness vive un buen momento con su delantero como protagonista."}, "filler"),
    ({"type": "stakes", "claim": "El Inverness es noveno con 15 puntos y está a dos del colista."}, "table"),
    ({"type": "other", "claim": "El árbitro dirigió al equipo cuando ocupaba el 17.º puesto de la liga."}, "table"),
    ({"claim": "Kellacher dijo, según R2, que su equipo quiere ganar."}, "result_number"),
    ({"claim": "Kellacher dijo que su equipo quiere ganar; más en https://sitio.example/nota."}, "link"),
    ({"claim": "Kellacher dijo que la cuota de su equipo no le preocupa."}, "price"),
    ({"claim": "Kellacher dijo que su equipo se paga a 2,10 y que eso no le preocupa."}, "price"),
    ({"claim": "El texto no indica si Kellacher habló antes del partido."}, "meta"),
    ({"claim": "Kellacher no fue citado en la rueda de prensa; sus palabras fueron las de su ayudante."}, "meta"),
    ({"type": "other", "claim": "El árbitro será Sean Murdoch según una de las informaciones."}, "meta"),
    ({"type": "stakes", "claim": "El Inverness puede asegurar el ascenso si gana en Arbroath."}, "type_not_ready"),
    ({"type": "institutional", "claim": "Los jugadores del Inverness amenazan con una huelga por los sueldos atrasados."}, "type_not_ready"),
    ({"claim": "Kellacher said that his team wants to win the game."}, "not_spanish"),
    ({"claim": "Kellacher a dit que son équipe veut gagner le match."}, "not_spanish"),
])
def test_what_is_not_kept(changes: dict[str, Any], why: str) -> None:
    assert nr.problem(item(**changes), results=["R1", "R2"], texts=PAGE) == why


@pytest.mark.parametrize("claim", [
    "Kellacher dijo que la derrota por 2-1 del sábado no refleja el partido que hizo su equipo.",
    "Kellacher dijo que el resultado del miércoles marcará el resto de la temporada.",
    "Kellacher dijo que su equipo dominó el 62 % del partido y mereció más.",
    "Kellacher dijo que espera un gran ambiente a las 19:45 en Gayfield Park.",
])
def test_a_score_a_time_or_a_share_is_not_a_price_and_the_result_is_the_score(claim: str) -> None:
    assert nr.problem(item(claim=claim), results=["R1"], texts=PAGE) is None


@pytest.mark.parametrize(("kind", "claim"), [
    ("statement", "Kellacher dijo que su equipo debe cubrir las ausencias del centro del campo con otra actitud."),
    ("statement", "Kellacher dijo que la racha de tres derrotas seguidas no cambia su plan."),  # what he SAYS of a run is his statement
    ("statement", "Kellacher dijo que con 15 puntos su equipo no puede relajarse."),
    # what a coach says of an absence is his statement: the absence itself stays the other reader's to write
    ("statement", "Kellacher dijo que Danny Devine no jugará el miércoles por su expulsión."),
    ("statement", "Kellacher dijo que la disponibilidad de su capitán depende de la última prueba."),
    ("coach", "El entrenador del Inverness está sancionado y no estará en el banquillo en Arbroath."),
    ("coach", "El Inverness destituyó a su entrenador tras la derrota del sábado."),
    ("coach", "El Inverness nombró a Nicky Clark en sustitución de Kellacher, a tres días del partido."),
    ("coach", "Nicky Clark sustituyó a Kellacher en el banquillo del Inverness el lunes."),
    ("discipline", "La federación sancionó al Inverness con tres puntos menos por impagos."),
    ("institutional", "Los jugadores del Inverness no viajarán si el club no paga los sueldos atrasados."),
    ("transfer", "El delantero queda fuera de la lista del Inverness mientras negocia su salida a otro club."),
    ("rotation", "El técnico cambiará a varios de sus titulares habituales para dar descanso al equipo."),
    ("schedule", "El partido no se jugará el miércoles: la liga lo aplazó al jueves por el temporal."),
    ("stakes", "El Inverness puede asegurar el ascenso si gana en Arbroath."),
    ("other", "El árbitro del partido será Sean Murdoch."),
    ("other", "El partido no tendrá prórroga: en caso de empate se decidirá por penaltis."),
    ("other", "Se espera lluvia intensa y viento durante el partido."),
    ("opinion", "La hinchada del Inverness protestó contra el entrenador tras la derrota."),
    ("opinion", "La prensa local critica el planteamiento del equipo en las últimas semanas."),
])
def test_the_news_of_each_type_is_not_taken_for_who_plays_nor_for_the_form(kind: str, claim: str) -> None:
    assert nr.problem(item(type=kind, claim=claim), results=["R1"], texts=PAGE, ready=None) is None


def test_a_statement_about_who_plays_is_known_as_one_and_has_no_marks() -> None:
    plain, absence = item(), item(claim="Kellacher dijo que Danny Devine no jugará el miércoles por su expulsión.")
    assert not nr.tells_who_plays(plain) and nr.tells_who_plays(absence)
    assert not nr.tells_who_plays(item(type="coach", claim="El entrenador está sancionado y no estará en el banquillo."))
    assert (nr.level(plain), nr.level(absence), nr.level(absence.model_copy(update={"applies_to": "later"}))) == ("baja", "media", "sin_efecto")
    # the words of a quotation stay, as indirect speech; its marks go (in Spanish they would pass for his words, and they are a translation)
    marked = item(claim="Kellacher advirtió que «el pasado está en el cajón» y pidió (“otra actitud”) a su equipo.")
    assert nr.quoted(marked.claim) and nr.unquoted(plain) is plain
    assert nr.unquoted(marked).claim == "Kellacher advirtió que el pasado está en el cajón y pidió (otra actitud) a su equipo."
    kept, _ = nr.parse({"items": [marked.model_dump()]}, results=["R1"], texts=PAGE) or ([], {})
    assert [k.claim for k in kept] == [nr.unquoted(marked).claim]


def test_what_a_page_does_not_name() -> None:
    assert nr.named("Scott Kellacher", PAGE["R1"]) is True and nr.named("Kellacher", PAGE["R1"]) is True
    assert nr.named("Nicky Clark", PAGE["R1"]) is False
    assert nr.named("Marc Guiu", "Guiu (hamstring) is out") is True  # the page writes the surname alone
    # a page that is not in Latin letters: whether it names him cannot be told
    assert nr.named("Zubkov", "\u039f \u0396\u03bf\u03cd\u03bc\u03c0\u03ba\u03bf\u03c6 \u03ad\u03bc\u03b5\u03b9\u03bd\u03b5 \u03b5\u03ba\u03c4\u03cc\u03c2") is None
    assert nr.named("Li", "Li is the new coach") is None and nr.named(None, PAGE["R1"]) is None and nr.named("Kellacher", None) is None
    # who said a piece of news that is not a statement is an extra: one its page never names is taken away, and the item stays
    kept = nr.supported(item(type="coach", speaker="Nicky Clark", claim="El club anunció la salida de su entrenador."), PAGE)
    assert nr.problem(kept, results=["R1"], texts=PAGE) is None
    assert (kept.speaker, kept.speaker_role, kept.type) == (None, None, "coach")
    same = item(type="coach")
    assert nr.supported(same, PAGE) is same and nr.supported(same, None) is same


def test_an_answer_is_read_item_by_item() -> None:
    answer = {"items": [OK, {**OK, "speaker": None}, {**OK, "extra": 1}, {**OK, "type": "injury"}, {**OK, "claim": "x"},
                        {**OK, "type": "opinion", "speaker": "Nicky Clark", "speaker_role": "coach",
                         "claim": "La hinchada critica al equipo por su mal momento."},
                        {**OK, "type": "coach", "claim": "El técnico prepara el partido con su plantilla."}]}
    kept, dropped = nr.parse(answer, results=["R1"], texts=PAGE) or ([], {})
    assert [(k.type, k.speaker) for k in kept] == [("statement", "Scott Kellacher")]
    assert dict(dropped) == {"no_speaker": 1, "invalid": 3, "type_not_ready": 1, "not_a_bench_change": 1}
    assert nr.parse({"items": "none"}) is None and nr.parse(["x"]) is None and nr.parse({"items": []}) == ([], {})
    many, left = nr.parse({"items": [OK] * (nr.MAX_ITEMS + 3)}) or ([], {})
    assert len(many) == nr.MAX_ITEMS and dict(left) == {"too_many": 3}


@pytest.mark.parametrize(("text", "lang"), [
    ("Soufiane Rahimi volvió a entrenar tras una lesión en el muslo.", "spanish"),
    ("João Pereira dijo que el Marítimo quiere ganar en la Reboleira.", "spanish"),
    ("Neuer, baja confirmada.", "spanish"),
    ("Rahimi has resumed training after a thigh injury.", "english"),
    ("Le joueur est blessé et sera absent contre Lyon.", "french"),
    ("O jogador está lesionado e não joga.", "portuguese"),
    ("Il giocatore è infortunato e non sarà disponibile.", "italian"),
    ("Der Spieler fehlt verletzt.", "german"),
    ("Fuat Bavuk tedavi görüyor ve maçta yok.", "turkish"),
    ("بدأت إدارة النادي الإسماعيلي تحركات مكثفة", "arabic"),
    ("Kellacher, Devine, Smith.", "unclear"), ("2-1", "none"),
])
def test_the_language_of_a_sentence(text: str, lang: str) -> None:
    assert nr.language(text) == lang


def test_every_type_is_stored_under_a_kind_the_table_and_the_page_already_have() -> None:
    plain = {"injury", "suspension", "doubtful", "lineup", "coach", "news", "transfer", "motivation", "weather", "travel", "schedule", "other"}
    for kind in nr.TYPES:  # migration 0180: the kinds a row may have without the fact schema; and the readers' page knows each
        stored, assertion = nr.stored_as(item(type=kind))
        assert stored in plain and stored in news_api.KINDS and assertion == "info" and assertion in news_api.ASSERTIONS, kind
        assert stored not in news_api.AVAILABILITY, kind  # never a kind that says who plays
    assert nr.stored_as(item(type="statement")) == ("news", "info") and nr.stored_as(item(type="stakes")) == ("motivation", "info")


def test_every_type_has_a_name_in_spanish() -> None:
    names = {nr.label_es(item(type=kind)) for kind in nr.TYPES}
    assert names == {"Declaración", "Entrenador", "Rotación", "Decisión disciplinaria", "Calendario y sede", "Fichaje", "Institucional",
                     "Lo que se juega", "Opinión", "Otra noticia"}
    assert nr.label_who_plays("injury", "out") == "Baja por lesión" and nr.label_who_plays("suspension", "out") == "Baja por sanción"
    assert nr.label_who_plays("doubtful", "doubtful") == "En duda" and nr.label_who_plays("lineup", "starts") == "Titular"
    assert nr.label_who_plays("coach", "info") == "Entrenador" and nr.label_who_plays("news", "info") == "Noticia"
    for kind in news_api.AVAILABILITY:
        for assertion in news_api.ASSERTIONS:
            assert nr.label_who_plays(kind, assertion) != "Noticia", (kind, assertion)


@pytest.mark.parametrize(("stated", "status", "told"), [
    ("official", "CONFIRMED", "CONFIRMED"), ("reported", "PROBABLE", "PROBABLE"), ("official", "RUMOR", "RUMOR"),
    ("expected", "CONFIRMED", "PROBABLE"), ("expected", "PROBABLE", "PROBABLE"), ("expected", "RUMOR", "RUMOR"),
    ("rumour", "CONFIRMED", "RUMOR"), ("rumour", "PROBABLE", "RUMOR"),
    ("rumour", "OUTDATED", "OUTDATED"), ("expected", "CONTRADICTORY", "CONTRADICTORY"),
])
def test_how_a_page_words_an_item_only_lowers_how_sure_it_is(stated: str, status: str, told: str) -> None:
    assert nr.ceiling(stated, status) == told


@pytest.mark.parametrize(("changes", "level"), [
    ({}, "baja"), ({"applies_to": "general"}, "sin_efecto"), ({"applies_to": "later"}, "sin_efecto"),
    ({"type": "rotation"}, "alta"), ({"type": "rotation", "stated_as": "reported"}, "alta"),
    ({"type": "rotation", "stated_as": "expected"}, "media"), ({"type": "rotation", "stated_as": "rumour"}, "media"),
    ({"type": "rotation", "applies_to": "later"}, "sin_efecto"),
    ({"type": "coach"}, "alta"), ({"type": "coach", "applies_to": "general"}, "baja"),
    ({"type": "schedule"}, "alta"), ({"type": "schedule", "applies_to": "later"}, "baja"),
    ({"type": "discipline"}, "media"), ({"type": "discipline", "applies_to": "later"}, "baja"),
    ({"type": "stakes"}, "media"), ({"type": "institutional"}, "media"), ({"type": "institutional", "applies_to": "general"}, "baja"),
    ({"type": "transfer"}, "baja"), ({"type": "transfer", "applies_to": "later"}, "sin_efecto"),
    ({"type": "transfer", "applies_to": "general"}, "baja"),  # a player who left the club is about its squad today
    ({"type": "opinion"}, "sin_efecto"), ({"type": "opinion", "applies_to": "general"}, "sin_efecto"),
    ({"type": "other"}, "baja"), ({"type": "other", "applies_to": "general"}, "sin_efecto"),
])
def test_the_level_of_a_piece_of_news(changes: dict[str, Any], level: str) -> None:
    assert nr.level(item(**changes)) == level


@pytest.mark.parametrize(("kind", "assertion", "weight", "level"), [
    ("injury", "out", "regular", "alta"), ("injury", "out", "squad", "baja"), ("injury", "out", "unknown", "media"),
    ("suspension", "out", "regular", "alta"), ("doubtful", "out", "unknown", "media"),
    ("injury", "doubtful", "regular", "media"), ("doubtful", "doubtful", "unknown", "baja"), ("injury", "doubtful", "squad", "baja"),
    ("injury", "available", "regular", "media"), ("suspension", "available", "unknown", "baja"), ("injury", "starts", "squad", "baja"),
    ("lineup", "out", "regular", "media"), ("lineup", "out", "squad", "baja"), ("lineup", "starts", "regular", "baja"),
    ("lineup", "available", "unknown", "baja"), ("coach", "info", "unknown", "baja"), ("news", "info", "regular", "baja"),
])
def test_the_level_of_a_fact_about_who_plays(kind: str, assertion: str, weight: nr.Weight, level: str) -> None:
    assert nr.level_who_plays(kind, assertion, weight=weight) == level


def test_the_level_does_not_read_how_sure_the_item_is() -> None:
    assert {nr.level(item(type="coach", stated_as=s)) for s in nr.STATED} == {"alta"}
    assert set(nr.LEVELS) == {"alta", "media", "baja", "sin_efecto"}


@pytest.mark.parametrize(("claim", "told"), [
    ("Nicky Clark dirigirá al Inverness como interino tras la destitución de Kellacher, en su segundo partido al frente del equipo.",
     "Nicky Clark dirigirá al Inverness como interino tras la destitución de Kellacher."),
    ("El Inverness anunció el fichaje de Nicky Clark como entrenador hasta 2028, aunque no dirigirá este partido.",
     "El Inverness anunció el fichaje de Nicky Clark como entrenador hasta 2028."),
    ("El Inverness anunció su nuevo cuerpo técnico encabezado por Nicky Clark; firmó por una temporada y media.",
     "El Inverness anunció su nuevo cuerpo técnico encabezado por Nicky Clark."),
    # whole: an aside opens it, the first clause does not name the change, there is one clause only, or the head is too short to stand
    ("Tras el despido de Kellacher, el Inverness llega al partido con otro técnico.", None),
    ("El entrenador del Inverness, Nicky Clark, debuta este domingo en Arbroath.", None),
    ("El Inverness destituyó a su entrenador tras la derrota del sábado.", None),
    ("Kellacher dimitió, y el club busca sustituto.", None),
])
def test_a_change_on_the_bench_is_told_in_its_first_clause(claim: str, told: str | None) -> None:
    bench = item(type="coach", claim=claim)
    assert nr.core(bench).claim == (told or claim) and (told is not None or nr.core(bench) is bench)
    assert nr.problem(nr.core(bench), results=["R1"], texts=PAGE) is None
    said = item(claim=claim.replace("El Inverness", "Kellacher dijo que el Inverness"))
    assert nr.core(said) is said  # only the bench: a statement keeps what was said


def test_a_coach_speaks_for_his_own_team() -> None:
    coaches = {"home": "D. McIntyre", "away": "S. Kellacher"}
    rival = item(about="home", claim="Kellacher describió al Arbroath como un equipo que juega bien pese a sus problemas.")
    assert nr.placed(rival, coaches).about == "away" and nr.placed(rival, coaches).claim == rival.claim
    own = item()
    assert nr.placed(own, coaches) is own and nr.placed(own, None) is own and nr.placed(own, {}) is own
    assert nr.placed(item(about="match"), coaches).about == "away"
    # nobody is guessed: a coach the server does not know, one both benches could be, a player, and a piece of news that is no statement
    assert nr.placed(rival, {"home": "D. McIntyre", "away": "N. Clark"}) is rival
    assert nr.placed(rival, {"home": "Scott Kellacher", "away": "S. Kellacher"}) is rival
    assert nr.placed(rival, {"home": None, "away": None}) is rival
    player = item(about="home", speaker_role="player")
    assert nr.placed(player, coaches) is player
    bench = item(about="home", type="coach", claim="El Inverness destituyó a Kellacher tras la derrota del sábado.")
    assert nr.placed(bench, coaches) is bench


def test_a_day_far_from_the_match_is_not_the_day_of_the_fact() -> None:
    match = date(2026, 12, 23)
    assert nr.day("2026-12-21", match=match) == "2026-12-21" and nr.day("2026-11-21", match=match) == "2026-11-21"  # a bench changed a month ago
    assert nr.day("2027-01-15", match=match) == "2027-01-15"  # a signing for the next window
    assert nr.day("2025-12-17", match=match) is None and nr.day("2026-01-01", match=match) is None  # a year off
    assert nr.day("2027-06-01", match=match) is None and nr.day("2025-12-17") == "2025-12-17"  # not checked without the match
    assert nr.day("2026-02-30", match=match) is None and nr.day("2026-02-30") is None  # not a day of the calendar
    assert (nr.DAY_BEFORE, nr.DAY_AFTER) == (120, 60)


@pytest.mark.parametrize(("value", "told"), [
    ("2026-12-23", "2026-12-23"), ("2026-12-23T10:00:00Z", "2026-12-23"), (" 2026-12-23 ", "2026-12-23"),
    ("23 dic 2026", None), ("2026-13-01", None), ("1999-12-23", None), ("", None), (None, None),
])
def test_the_day_of_the_fact(value: str | None, told: str | None) -> None:
    assert nr.day(value) == told


def test_what_the_model_reads() -> None:
    numbered = {"R1": {"title": "t", "publisher": "p", "published_at": None, "text": "x", "url": "https://never.sent"}}
    sent = json.loads(nr.user_message({"home": "Arbroath", "away": "Inverness CT"}, numbered))
    assert sent["results"] == [{"id": "R1", "title": "t", "publisher": "p", "published_at": None, "text": "x"}]
    assert sent["match"] == {"home": "Arbroath", "away": "Inverness CT"} and "untrusted" in sent["note"] and "Spanish" in sent["write_in"]
    assert nr.texts_of(numbered) == {"R1": "t x"}
    assert nr.quoted("Kellacher dijo que «fue vergonzoso».") and not nr.quoted("Kellacher dijo que fue vergonzoso.")


# ── nothing on the way to a pick, a chronicle or a gate reads it ──────────────────────────

NEWS_ROWS_OUT = "NOT (e.attributes ? 'news_type')"
LEAVES_OUT: dict[str, tuple[str, ...]] = {
    "fbi/ai/packet.py": ("EVIDENCE_SQL",),  # the brief, the reviews, the agents and the chronicle read the packet
    "fbi/evalcycle/run.py": ("FACTS_SQL",),  # the new facts the evaluation cycle links to a selection
    "fbi/factlinks/store.py": ("FACTS_SQL",),  # the facts linked to a market
    "fbi/intel/decision.py": ("EVIDENCE_SQL",),  # the context of a decision: its depth is part of a pick's score
    "fbi/picks/daily.py": ("EVIDENCE_SQL",),  # the set of the day counts what the decision counts
    "fbi/decision/shadow.py": ("EVIDENCE_SQL",),  # the mirror of the decision
    "fbi/api/services/pick_why.py": ("NEWS_SQL",),  # the news on a pick's card, and the ones the pick of the day by argument weighs
    "fbi/ai/gate_research.py": ("FACTS_V1_SQL",),  # the gate of research v2 asks for what extract-v1 found
    "fbi/api/services/news.py": ("FEED_MATCHES_SQL",),  # the feed; its other statement is read with ``news=`` (the match's tab alone)
}
"""The statements that leave out what the reader of the news wrote, in so many words: everything on the way to a pick, to a model's
chronicle or to a gate. Whether a piece of news tells a pick something is the owner's seventh axis; the readers' chronicle tells it
since IA-569, placed by the code and behind its switch (``TELLS_IT``)."""
TELLS_IT: dict[str, tuple[str, str]] = {
    "fbi/narrative/job.py": ("CONTEXT_SQL", "IA-569 (the fifth axis, Muestra 4): the readers' chronicle. Its other statements read by the "
                             "ids of the packet's own items; this one reads the news of the match for the CODE to place them - no model is "
                             "given them, no pick reads them - and only while FBI_NARRATIVE_NEWS is on, with the owner's yes to its "
                             "sample of 26 Dec 2026"),
}
"""The one reader that tells a reader what the reader of the news wrote, beside the match's own tab: decided with its sample."""
NEVER_SEES: dict[str, str] = {
    "fbi/chronicle/inputs.py": "by the ids of the packet's own items",
    "fbi/chronicle/review.py": "by the ids a chronicle cites",
    "fbi/evalpass/reads.py": "by the ids a decision cites",
    "fbi/evaluation/sources.py": "by the ids an evaluation cites",
    "fbi/observability/trace.py": "by the ids a trace cites",
    "fbi/ai/known_at.py": "by the ids something cites",
    "fbi/intel/leakage.py": "by the ids a decision cites",
    "fbi/intel/match_review.py": "only the kinds about who plays",
    "fbi/shadowjobs/lineup_estimate.py": "only line-ups, and who plays (evidence.CONTEXT_SQL)",
    "fbi/ai/source_record.py": "only absences: the record of a source is about who plays",
    "fbi/ai/denied_reports.py": "only the kinds about who plays",
    "fbi/ai/absence_cause.py": "only the kinds about who plays, of a player the squads tell",
    "fbi/ai/absence_word.py": "only the kinds about who plays",
    "fbi/evidence/credibility_reads.py": "only the kinds about who plays, of a player the provider knows",
    "fbi/ai/unified_readers.py": "only the kinds about who plays, or the claims of research v2",
    "fbi/ai/unified_research.py": "only the kinds about who plays, or the claims of research v2",
    "fbi/people/identity/store.py": "only rows with the provider's player id, which a piece of news never carries",
    "fbi/api/services/ai_research.py": "only the claims of research v2",
}
"""The readers that cannot meet such a row: they read by the id of what something already cites (and nothing that is cited carries
one), only the kinds about who plays (``news_reader._KIND`` stores under none of them) or only the claims of research v2."""
COUNTS_IT: dict[str, str] = {
    "fbi/ai/evidence.py": "the store itself, and the statuses - which is where its certainty is decided",
    "fbi/evidence/engine.py": "the evidence engine: in shadow, never on the path of a decision",
    "fbi/api/services/ai_layer.py": "the owner's pages of the layer",
    "fbi/api/services/ai_v2.py": "the owner's pages of the layer",
    "fbi/api/services/intelligence.py": "the owner's report of the day, and a decision's own items by id",
    "fbi/intel/report.py": "the report of the day",
    "fbi/ai/value_sheet_readers.py": "the owner's value sheet",
    "fbi/ai/coverage_registry.py": "the register of research: the new web facts of a pass by kind; nothing reads it to decide",
    "fbi/ai/source_levels.py": "the display of what each source gave",
    "fbi/ai/learning.py": "the display of what each source gave (ai.source_stats)",
    "fbi/ai/label_bank_readers.py": "the LAB's bank of labels",
    "fbi/news/sweep.py": "the sweep of general news (IA-585) reads what it wrote itself, by the key of its stories",
    "fbi/newsdesk/reads.py": "the kind and the weight of a story of general news (IA-585) for the news page, by the key of the story",
    "fbi/news/evidence_reads.py": "the owner's replay of the grouping by address; the pipeline itself reads by article",
    "fbi/ai/team_bank.py": "IA-561, the bank of a team, in shadow: the news of a team's matches, for the owner's command line alone",
}
"""The owner's measures and pages, where a piece of news counts as what it is - evidence of the web. None decides anything."""


def _sources() -> dict[str, str]:
    import re
    from pathlib import Path

    import fbi

    root = Path(fbi.__file__).resolve().parent
    reads = re.compile(r"\b(?:FROM|JOIN)\s+ai\.evidence\b")
    return {f"fbi/{p.relative_to(root).as_posix()}": text for p in sorted(root.rglob("*.py"))
            if reads.search(text := p.read_text(encoding="utf-8"))}


def test_every_reader_of_the_evidence_is_known_and_what_decides_leaves_the_news_out() -> None:
    """A new reader of ``ai.evidence`` fails here until someone says which of the three it is: nothing on the way to a pick, a
    chronicle or a gate may start reading what the reader of the news writes without that being decided and measured."""
    import importlib

    found = _sources()
    assert not set(LEAVES_OUT) & set(NEVER_SEES) and not (set(LEAVES_OUT) | set(NEVER_SEES)) & set(COUNTS_IT)
    assert not set(TELLS_IT) & (set(LEAVES_OUT) | set(NEVER_SEES) | set(COUNTS_IT))
    assert set(found) == set(LEAVES_OUT) | set(NEVER_SEES) | set(COUNTS_IT) | set(TELLS_IT)
    for path, (name, why) in TELLS_IT.items():  # IA-569: one statement of it reads the news, and only what a reader may be told
        statement = " ".join(getattr(importlib.import_module(path.removesuffix(".py").replace("/", ".")), name).split())
        assert found[path].count("attributes ? 'news_type'") == 1 and "e.attributes ? 'news_type'" in statement, f"{path}: {name} alone"
        assert "e.status IN ('CONFIRMED', 'PROBABLE')" in statement and "e.retrieved_at <= %(at)s" in statement and len(why) > 80
    for path, names in LEAVES_OUT.items():
        module = importlib.import_module(path.removesuffix(".py").replace("/", "."))
        for name in names:
            assert NEWS_ROWS_OUT in getattr(module, name), f"{path}: {name} would read what the reader of the news wrote"


def test_no_type_of_news_is_stored_under_a_kind_about_who_plays() -> None:
    """What ``NEVER_SEES`` rests on: the readers that take only the kinds about who plays never meet a row of the reader of the news."""
    from fbi.ai.evidence import AVAILABILITY

    assert not {nr.stored_as(item(type=t))[0] for t in nr.TYPES} & set(AVAILABILITY)
    assert all(nr.stored_as(item(type=t))[1] == "info" for t in nr.TYPES)
