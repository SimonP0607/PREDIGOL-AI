"""IA-585 (fifth axis, step 6): the reader of GENERAL football news - what the code decides before the model, what an answer may not be, which pages tell
the same story, how sure and how much - and whom a page names (``fbi.news.sweep``). Nothing here is the text of a real page."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any, get_args

import pytest

from fbi.ai import capability_budget, news_reader, source_policy
from fbi.ai import source_select as ss
from fbi.ai.source_policy import Standing, may_link
from fbi.api.contracts.intelligence import stories as c06
from fbi.news import general as g
from fbi.news import sweep, vocab
from fbi.newsdesk import reads

SEEN = date(2026, 12, 26)
TITLE = "Palacios, al quirófano"
TEXT = ("Estudiantes informó este sábado que Tomás Palacios fue operado del menisco de la rodilla derecha y no hará la pretemporada. El defensor, de 23 años, "
        "volverá a entrenar con el grupo en febrero.")
OK: dict[str, Any] = {
    "result_id": "R1", "sport": "football", "verdict": "news", "claim": "El defensor Tomás Palacios pasó por el quirófano y se perderá la pretemporada con Estudiantes.",
    "headline": "Tomás Palacios, operado: baja de Estudiantes para la pretemporada",
    "claim_en": "Defender Tomás Palacios underwent surgery and will miss pre-season with Estudiantes.",
    "headline_en": "Tomás Palacios undergoes surgery and misses Estudiantes' pre-season", "type": "absence", "stated_as": "official", "credited_to": None,
    "teams": ["Estudiantes"], "person": "Tomás Palacios", "speaker": None, "competition": None, "country": "Argentina", "day": "2026-12-26",
    "hook_why": "Un defensor de un solo equipo: interesa a su afición.", "hook": "routine"}


def entry(**changes: Any) -> g.Entry:
    return g.Entry.model_validate({**OK, **changes})


def why(e: g.Entry, *, title: str = TITLE, text: str = TEXT, seen: date = SEEN) -> str | None:
    return g.problem(e, title=title, text=text, seen=seen)


def told(outlet: str, *, official: bool = False, **changes: Any) -> g.Told:
    return g.Told(outlet, entry(**changes), official)


def test_the_instruction_is_the_one_of_the_version_and_the_words_are_one_everywhere() -> None:
    # a change of the instruction is a NEW version: this pin fails until the version's name changes with it
    assert (g.VERSION, hashlib.sha256(g.SYSTEM.encode()).hexdigest()[:12]) == ("news-general-v1", "5dc77f544efc")
    assert (g.CHECK_VERSION, hashlib.sha256(g.CHECK_SYSTEM.encode()).hexdigest()[:12]) == ("news-general-check-v3", "e4bf125f9fe8")
    assert g.VERSION.startswith(reads.GENERAL_TEXT), "the news page knows the sweep's stories by the version of their text"
    assert sweep.VERSION.startswith(reads.SWEEP) and sweep.STORY_PREFIX.startswith("st-")
    assert get_args(c06.NewsTypeWord) == g.TYPES and get_args(c06.WeightWord) == news_reader.LEVELS
    assert set(g.CATEGORY) == set(g.CLAIM_TYPE) == set(g.TYPES)
    assert set(g.CATEGORY.values()) <= set(vocab.CATEGORIES) and set(g.CLAIM_TYPE.values()) <= set(vocab.CLAIM_TYPES)
    fields = g.SCHEMA["properties"]["entries"]["items"]
    assert set(fields["required"]) == set(fields["properties"]) == set(g.Entry.model_fields)
    checks = g.CHECK_SCHEMA["properties"]["checks"]["items"]
    assert set(checks["required"]) == set(checks["properties"]) == set(g.Check.model_fields)
    assert set(g.TYPES) >= g.READY and len(g.QUERIES) == 6
    assert g.SYSTEM.endswith(g.HOOK_TOLD) and g.CHECK_SYSTEM.endswith(g.HOOK_TOLD), "one definition of how striking news is, for the two who judge it"


def test_each_sweep_asks_eight_of_ten_searches() -> None:
    odd, even = g.searches(1), g.searches(0)
    assert len(odd) == len(even) == 8 and odd[:6] == even[:6] == g.QUERIES and g.searches(7) == odd
    assert len({name for name, _ in (*odd, *even)}) == len({q for _, q in (*odd, *even)}) == 10


def test_its_money_is_declared_with_the_figure_the_owner_was_asked() -> None:
    search, read = capability_budget.get(sweep.SEARCH_PIECE), capability_budget.get(sweep.READ_PIECE)
    assert search is not None and (search.envelope, search.monthly_usd, search.prompts) == ("exa", Decimal("15.00"), (sweep.VERSION,))
    assert read is not None and (read.envelope, read.monthly_usd, read.prompts) == ("production", Decimal("9.00"), (g.VERSION, *g.CHECK_VERSIONS))
    assert capability_budget.capability_of("exa", sweep.VERSION, "web_search") == sweep.SEARCH_PIECE
    assert capability_budget.capability_of("production", g.VERSION, "evidence_extraction") == sweep.READ_PIECE


@pytest.mark.parametrize(("raw", "mode"), [(None, "off"), ("", "off"), ("1", "off"), ("shadow", "off"), (" On ", "on")])
def test_the_switch_sweeps_only_with_the_word_on(raw: str | None, mode: str) -> None:
    assert sweep.mode({} if raw is None else {sweep.SWITCH: raw}) == mode


KNOWN = Standing("diario.ejemplo.invalid", "diario.ejemplo.invalid", "verificada_pendiente_derechos")
UNKNOWN = Standing("copia.ejemplo.invalid", None, "desconocida")


@pytest.mark.parametrize(("title", "published", "standing", "held"), [
    ("Fichaje", "2026-12-26T10:12:00.000Z", KNOWN, None),
    ("Fichaje", "2026-12-26T00:00:00.000Z", KNOWN, None),
    ("Fichaje", "2026-12-26T10:12:00.000Z", UNKNOWN, None),
    ("Maguire, fuera toda la temporada", "2026-12-26T00:00:00.000Z", UNKNOWN, "unknown_site_and_date_without_time"),
    ("Fichaje", None, UNKNOWN, "unknown_site_and_date_without_time"),
    ("Fichaje", "2026-12-26T10:12:00.000Z", replace(KNOWN, rule_action="block"), "excluded"),
    ("Fichaje", "2026-12-26T10:12:00.000Z", replace(KNOWN, ai_reserved=True), "ai_reserved"),
    ("Mercado de fichajes, en directo: última hora", "2026-12-26T10:12:00.000Z", KNOWN, "title_live"),
    ("Arsenal vs Palace LIVE", "2026-12-26T10:12:00.000Z", KNOWN, "title_live"),
    ("How to live with VAR", "2026-12-26T10:12:00.000Z", KNOWN, None),
    ("Santos - Peñarol: horario y dónde ver", "2026-12-26T10:12:00.000Z", KNOWN, "title_agenda"),
    ("Fantasy: los once que puntúan", "2026-12-26T10:12:00.000Z", KNOWN, "title_fantasy"),
])
def test_what_the_code_decides_before_the_model(title: str, published: str | None, standing: Standing, held: str | None) -> None:
    assert g.before_the_model(title=title, published_at=published, standing=standing) == held


def test_a_page_that_says_itself_that_it_is_old_is_not_read_whatever_the_search_says() -> None:
    fresh: dict[str, Any] = {"title": "Lesión de la figura", "published_at": "2026-12-26T09:22:06.000Z", "seen": SEEN}
    assert g.before_the_model(**fresh, standing=KNOWN, text="Lesión de la figura\n\n#### Deportes | 11 Feb\n\nEl club informó") == "old_by_its_own_date"
    assert g.before_the_model(**fresh, standing=KNOWN, text="Lesión de la figura\n\n26 de diciembre de 2026\n\nEl club informó") is None
    assert g.before_the_model(**fresh, standing=replace(KNOWN, ai_reserved=True), text="11 Feb\n") == "ai_reserved", "the rights first"


@pytest.mark.parametrize(("standing", "shadow", "enforce"), [
    (UNKNOWN, True, False), (KNOWN, True, True), (replace(KNOWN, state="bloqueada"), True, False), (replace(KNOWN, rule_action="block"), False, False),
    (replace(KNOWN, ai_reserved=True), False, False), (replace(KNOWN, state="solo_referencia"), False, False)])
def test_the_name_and_the_link_have_the_rule_of_the_news_of_a_match(standing: Standing, shadow: bool, enforce: bool) -> None:
    assert (may_link(standing, "shadow"), may_link(standing, "enforce")) == (shadow, enforce)


def test_the_answer_is_read_page_by_page_and_also_when_the_list_came_as_text() -> None:
    data = {"entries": [OK, {**OK, "result_id": "R2", "verdict": "old", "claim": None, "headline": None, "type": None, "stated_as": None, "teams": []},
                        {**OK, "result_id": "R9"}, {**OK, "type": "gossip", "result_id": "R3"}, "nothing"]}
    got = g.parse(data, results=["R1", "R2", "R3"])
    assert got is not None
    entries, lost = got
    assert set(entries) == {"R1", "R2"} and entries["R1"].is_news and not entries["R2"].is_news
    assert lost == {"unknown_result": 1, "not_an_entry": 2}
    as_text = g.parse({"entries": json.dumps([OK]) + "\n]"}, results=["R1"])
    assert as_text is not None and as_text[0]["R1"].headline == OK["headline"]
    assert g.parse({"items": []}, results=["R1"]) is None and g.parse(None, results=["R1"]) is None
    assert g.parse({"entries": "[{"}, results=["R1"]) is None
    ball = g.parse({"entries": [{**OK, "sport": "basketball"}]}, results=["R1"])
    assert ball is not None and not ball[0]["R1"].is_news and ball[0]["R1"].reason == "not_football", "the sport it named counts more than its verdict"
    assert all(entry(sport=s).is_football for s in ("football", "Soccer", "association football", "Football (soccer)"))
    assert not any(entry(sport=s).is_football for s in ("futsal", "american football", "handball", ""))
    empty = g.parse({"entries": [{**OK, "speaker": "null", "competition": " "}]}, results=["R1"])
    assert empty is not None and (empty[0]["R1"].speaker, empty[0]["R1"].competition) == (None, None)


@pytest.mark.parametrize(("changes", "problem"), [
    ({}, None),
    ({"headline": "Palacios, baja"}, "incomplete"),
    ({"claim": None}, "incomplete"),
    ({"stated_as": None}, "incomplete"),
    ({"hook": None}, "incomplete"),
    ({"type": "other", "teams": [], "person": None}, "other_without_subject"),
    ({"day": "2026-12-20"}, "day_out_of_window"),
    ({"day": "2026-12-28"}, "day_out_of_window"),
    ({"day": "hoy"}, None),
    ({"claim": "Tomás Palacios pasó por el quirófano y estará 6 meses fuera de Estudiantes."}, "number_not_in_page"),
    ({"claim": "Tomás Palacios, de 23 años, pasó por el quirófano y se perderá la pretemporada."}, None),
    ({"person": "Lionel Messi"}, "person_not_in_page"),
    ({"speaker": "Marcelo Bielsa"}, "speaker_not_in_page"),
    ({"claim": "Tomás Palacios underwent surgery and will miss the pre-season with his club."}, "not_spanish"),
    ({"claim": "Tomás Palacios pasó por el quirófano, según www.ejemplo.com, y se perderá la pretemporada."}, "link"),
    ({"claim": "Tomás Palacios pasó por el quirófano y la cuota de Estudiantes sube para el debut."}, "price"),
    ({"type": "transfer", "claim": "Estudiantes pagará en doce cuotas el pase del defensor Tomás Palacios."}, None),
    ({"type": "transfer", "claim": "Estudiantes pagará en cuotas de 1.85 el pase del defensor Tomás Palacios."}, "number_not_in_page"),
    ({"claim": "El artículo cuenta que Tomás Palacios pasó por el quirófano y será baja."}, "meta"),
    ({"stated_as": "rumour", "claim": "Tomás Palacios podría tener una lesión del menisco y perderse la pretemporada."}, "medical_rumour"),
    ({"stated_as": "reported", "claim": "Tomás Palacios fue intervenido del menisco y se perderá la pretemporada."}, None),
    # «la operación» of a signing is the deal; of an absence, the surgery
    ({"stated_as": "rumour", "type": "transfer", "headline": "Palacios podría dejar Estudiantes en enero",
      "claim": "Tomás Palacios podría salir de Estudiantes, pero su salario frena la operación."}, None),
    ({"stated_as": "rumour", "type": "transfer", "headline": "Palacios podría dejar Estudiantes en enero",
      "claim": "Tomás Palacios podría salir de Estudiantes, pero la lesión de rodilla frena la operación."}, "medical_rumour"),
    ({"stated_as": "rumour", "headline": "Palacios podría perderse la pretemporada",
      "claim": "Tomás Palacios podría perderse la pretemporada con Estudiantes por una operación."}, "medical_rumour"),
    ({"stated_as": "rumour", "headline": "Palacios podría perderse la pretemporada de Estudiantes",
      "claim": "Tomás Palacios podría perderse la pretemporada con Estudiantes."}, None),
])
def test_what_an_entry_may_not_be(changes: dict[str, Any], problem: str | None) -> None:
    assert why(entry(**changes)) == problem
    assert problem is None or problem in g.PROBLEMS


@pytest.mark.parametrize(("day", "text", "seen", "kept"), [
    ("2025-12-26", TEXT, SEEN, "2026-12-26"), ("2026-12-26", TEXT, SEEN, "2026-12-26"), (None, TEXT, SEEN, None),
    # a year the page writes is the page's: the story is old, and stays old
    ("2025-12-26", TEXT + " Buenos Aires, 26 de diciembre de 2025.", SEEN, "2025-12-26"),
    # the turn of the year, both ways
    ("2027-12-30", TEXT, date(2027, 1, 2), "2026-12-30"), ("2026-01-02", TEXT, date(2027, 1, 3), "2027-01-02"),
    # a day these years do not have: out of the window either way
    ("2024-02-29", TEXT, date(2027, 3, 1), "2028-02-29")])
def test_the_year_nobody_wrote_is_the_one_of_these_days(day: str | None, text: str, seen: date, kept: str | None) -> None:
    assert g.in_its_year(entry(day=day), title=TITLE, text=text, seen=seen).day == kept


def test_words_too_near_the_page_are_never_the_ones_a_story_shows() -> None:
    copied = entry(claim="Estudiantes informó este sábado que Tomás Palacios fue operado del menisco de la rodilla derecha y no hará la pretemporada.")
    assert g.own_words(entry(), title=TITLE, text=TEXT) and not g.own_words(copied, title=TITLE, text=TEXT)
    assert not g.own_words(entry(headline=TITLE), title=TITLE, text=TEXT), "the title of the page is never the headline"
    assert why(copied) is None, "the page still tells the story: it counts as an outlet"
    near, far = g.Told("ole", copied, False, False), told("eldia", stated_as="reported")
    assert g.leading([near, far]) == 1 and g.leading([near, far], now=1) == 1 and g.leading([near]) is None
    at = datetime(2026, 12, 26, 15, tzinfo=UTC)
    big = [g.Told("ole", entry(hook="front_page"), False, False)]
    assert sweep.lead_of(sweep.Story("st-gen-a", big, at, at), country=None) is None, "striking, and with no words of ours: it waits for another page"


@pytest.mark.parametrize(("text", "is_spanish"), [
    ("Ricardo Zielinski dirigirá a Quilmes a partir de enero.", True), ("Lazio gana la Supercoppa al Inter en San Siro.", True),
    ("The defender underwent surgery and will miss the season.", False), ("Le joueur est blessé et ne jouera pas la finale de la coupe.", False),
    ("Il giocatore non gioca per la lesione al ginocchio.", False), ("O técnico não vai contar com o jogador após a lesão.", False), ("", False)])
def test_what_reads_as_spanish(text: str, is_spanish: bool) -> None:
    assert g.spanish(text) is is_spanish


def test_the_english_goes_with_the_spanish_or_not_at_all() -> None:
    assert g.english(entry()) == (OK["headline_en"], OK["claim_en"])
    assert g.english(entry(headline_en=None)) == (None, None)
    assert g.english(entry(claim_en="Defender Tomás Palacios underwent surgery and is out for 6 weeks with Estudiantes.")) == (None, None), \
        "a number the Spanish does not say"
    assert g.english(entry(claim_en=OK["claim"])) == (None, None), "Spanish is not English"


@pytest.mark.parametrize(("text", "clean"), [
    ("De Zerbi, a Marmoush: \"no hace lo suficiente\"", "De Zerbi, a Marmoush: no hace lo suficiente"),
    ("Pochettino reclama «guerreros» al United", "Pochettino reclama guerreros al United"),
    ("James llevaría la '10' de Nacional", "James llevaría la 10 de Nacional"),
    ("De Zerbi, a Marmoush: «No es suficiente»", "De Zerbi, a Marmoush: no es suficiente"), ("El fichaje: «Messi se queda»", "El fichaje: Messi se queda"),
    ("N'Golo Kanté y O'Neil se despiden", "N'Golo Kanté y O'Neil se despiden"), (None, None)])
def test_no_sentence_of_ours_has_quotation_marks(text: str | None, clean: str | None) -> None:
    assert g.unquoted(text) == clean
    if text is not None:
        got = g.parse({"entries": [{**OK, "headline": text, "claim": text}]}, results=["R1"])
        assert got is not None and (got[0]["R1"].headline, got[0]["R1"].claim) == (clean, clean)


@pytest.mark.parametrize(("a", "b", "same"), [
    ("Vinícius Júnior", "Vinicius Jr.", True), ("Vinícius", "Vinícius Júnior", True), ("Emi Buendía", "Emiliano Buendía", True),
    ("T. Palacios", "Tomás Palacios", True), ("Jhon Jader Durán", "Jhon Durán", True), ("Camilo Durán", "Jhon Durán", False),
    ("Luis Díaz", "Brahim Díaz", False), ("Rodri", "Rodrigo", False), (None, "Rodri", False),
    # IA-611: one name inside the other, which is how the press of Colombia writes them; a first name alone is nobody
    ("Santos Borré", "Rafael Santos Borré", True), ("Falcao", "Radamel Falcao García", True), ("Luis Díaz", "Luis Fernando Díaz Marulanda", True),
    ("Gabriel", "Gabriel Jesus", False), ("James", "James Rodríguez", False), ("Radamel Falcao", "Falcao García", False)])
def test_two_names_of_one_person(a: str | None, b: str | None, same: bool) -> None:
    assert g.same_person(a, b) is same and g.same_person(b, a) is same


@pytest.mark.parametrize(("text", "says"), [
    ("James llevaría la 10 de Nacional en 2027", True), ("El Arsenal vuelve a por Vinícius", False), ("Falcao suena otra vez para Millonarios", True),
    ("Quería salir de Almería y su portería lo echa en falta", False), ("Mastantuono podría dejar la Fiorentina", True), ("Balde, según Sport, se va", True)])
def test_what_says_by_itself_that_it_is_not_a_fact(text: str, says: bool) -> None:
    assert g.hedged(text) is says


def test_a_rumour_is_never_shown_as_a_fact() -> None:
    """Plan Maestro §21.2: «No presentar rumores como hechos»."""
    rumour = {"type": "transfer", "stated_as": "rumour", "headline": "El Arsenal vuelve a por Vinícius y el Madrid abre la puerta al préstamo",
              "claim": "El Real Madrid estaría dispuesto a escuchar ofertas por Vinícius en enero.", "person": "Vinícius",
              "headline_en": "Arsenal renews its pursuit of Vinícius as Real Madrid opens the door to a loan",
              "claim_en": "Real Madrid would be willing to listen to offers for Vinícius in January."}
    said = g.shown_words(entry(**rumour, credited_to="Sky Sports"))
    assert said is not None and said.headline == rumour["headline"] + ", según Sky Sports" and said.claim == rumour["claim"], "one that has its conditional stays"
    assert said.headline_en == rumour["headline_en"] + ", according to Sky Sports" and said.claim_en == rumour["claim_en"]
    nobody = g.shown_words(entry(**rumour))
    assert nobody is not None and nobody.headline.endswith(", según la prensa") and str(nobody.headline_en).endswith(", according to press reports")
    vague = g.shown_words(entry(**{**rumour, "claim": "El Real Madrid escucha ofertas por Vinícius para enero."}, credited_to="prensa española"))
    assert vague is not None and vague.claim == "El Real Madrid escucha ofertas por Vinícius para enero, según la prensa."
    sure = {**rumour, "stated_as": "reported", "claim": "El Real Madrid escucha ofertas por Vinícius para enero."}
    fact = g.shown_words(entry(**sure, credited_to="Sky Sports"))
    assert fact is not None and fact.headline == rumour["headline"], "what a page gives as a fact is told as the story's certainty says"
    doubted = g.shown_words(entry(**{**rumour, "stated_as": "reported"}, credited_to="Sky Sports"))
    assert doubted is not None and doubted.headline == rumour["headline"] + ", según Sky Sports", "unless our own sentence doubts it (IA-611)"
    long = entry(**{**rumour, "headline": "El Arsenal vuelve a por Vinícius " + "y el Madrid abre la puerta " * 4}, credited_to="Sky Sports")
    assert g.shown_words(long) is None and g.leading([g.Told("a", long)]) is None, "one that does not fit with who tells it is not shown"


def test_two_pages_tell_the_same_story_by_whom_and_what() -> None:
    a = entry()
    assert g.same_story(a, entry(person="T. Palacios", teams=["Estudiantes de La Plata"]))
    assert not g.same_story(a, entry(type="transfer")), "his operation and his transfer are two stories"
    assert g.same_story(entry(type="transfer", person="Garnacho"), entry(type="statement", person="Alejandro Garnacho", speaker="Unai Emery"))
    assert not g.same_story(a, entry(person=None)), "a page that names him and one that names nobody are not joined"
    clubs = {"person": None, "type": "institutional"}
    assert g.same_story(entry(**clubs, teams=["Deportivo Pereira"]), entry(**clubs, teams=["Pereira"]))
    assert not g.same_story(entry(**clubs, teams=["Pereira"]), entry(**clubs, teams=["Cali"]))
    said = {"person": None, "type": "statement", "teams": ["Barcelona"]}
    assert not g.same_story(entry(**said, speaker="Hansi Flick"), entry(**said, speaker="Joan Laporta"))


@pytest.mark.parametrize(("domain", "outlet"), [("colombia.as.com", "as"), ("espn.co.uk", "espn"), ("espn.com", "espn"), ("m.dongqiudi.com", "dongqiudi"),
                                                ("bbc.co.uk", "bbc"), ("elnorte.com", "elnorte"), ("localhost", "localhost"), ("", "")])
def test_an_outlet_is_one_whatever_its_edition(domain: str, outlet: str) -> None:
    assert g.outlet_of(domain) == outlet


def test_two_outlets_that_credit_the_same_journalist_are_one_origin() -> None:
    rom = [told("goal", credited_to="Fabrizio Romano"), told("espn", credited_to="Fabrizio Romano")]
    assert (g.outlets(rom), g.origins(rom)) == (2, 1)
    assert g.origins([told("as"), told("goal", credited_to="AS")]) == 1, "an outlet and the one that credits it"
    assert g.origins([told("marca"), told("goal", credited_to="AS")]) == 2


def test_two_papers_of_one_house_are_one_voice_ia595() -> None:
    marca = g.Told("marca", entry(stated_as="reported"), house="unidad editorial")
    elmundo = g.Told("elmundo", entry(stated_as="reported"), house="unidad editorial")
    ole = g.Told("ole", entry(stated_as="reported"), house="grupo clarin")
    credits = g.Told("goal", entry(stated_as="reported", credited_to="Marca"), house="goal.com")
    assert (g.outlets([marca, elmundo]), g.origins([marca, elmundo]), g.certainty([marca, elmundo])) == (1, 1, "un_medio")
    assert (g.outlets([marca, ole]), g.origins([marca, ole]), g.certainty([marca, ole])) == (2, 2, "dos_origenes")
    assert g.origins([elmundo, marca, credits]) == 1, "who credits one of them has it from the house"
    assert not g.striking([replace(p, entry=entry(hook="notable", stated_as="reported"), known=False) for p in (marca, elmundo)]), "one house is not a second outlet"
    made = sweep.told_by("www.elmundo.es", "media", entry(), own_words=True, right=True)
    assert (made.outlet, made.house) == ("elmundo", "unidad editorial")


@pytest.mark.parametrize(("pages", "level"), [
    ([told("estudiantes", official=True)], "oficial"),
    ([told("ole", stated_as="official"), told("tycsports", stated_as="reported")], "dos_origenes"),
    ([told("ole", stated_as="official")], "un_medio"),
    ([told("ole", stated_as="reported"), told("eldia", stated_as="reported", credited_to="Olé")], "un_medio"),
    ([told("ole", stated_as="reported"), told("eldia", stated_as="rumour")], "un_medio"),
    ([told("ole", stated_as="rumour"), told("eldia", stated_as="rumour")], "rumor"),
    ([told("ole", stated_as="expected")], "un_medio"),
    ([told("bbc", type="statement", speaker="Unai Emery"), told("sport", type="statement", speaker="Unai Emery")], "declaracion"),
    ([told("bbc", type="transfer", stated_as="reported"), told("sport", type="statement", stated_as="official")], "dos_origenes"),
])
def test_how_sure_a_story_is(pages: list[g.Told], level: str) -> None:
    assert g.certainty(pages) == level and level in vocab.LEVELS


DOUBTED = "James Rodríguez usaría la camiseta 10 de Atlético Nacional en 2027, dorsal que tuvo Edwin Cardona."
NOTIFIED = "Atlético Nacional notificó a James Rodríguez y Edwin Cardona de cambios en sus dorsales para la temporada 2027; Cardona dejaría el número 10."


@pytest.mark.parametrize(("claim", "doubt"), [
    (DOUBTED, True), (NOTIFIED, False),
    ("Según Cadena SER, el Valencia habría presentado una oferta formal a la Roma por Artem Dovbyk, que ya aceptó el traspaso.", True),
    ("Fabián Sambueza, sin contrato para 2027, estaría cerca de fichar por Águilas Doradas.", True),
    ("Tomás Palacios fue operado con éxito de una lesión de menisco en Estudiantes y necesitará menos de un mes, por lo que no llegaría al debut ante Boca.", False),
    ("Kevin De Bruyne está a punto de dejar el Napoli para fichar por el PSV Eindhoven, según el periodista Nicolò Schira.", False),
    ("La hinchada quería la salida de María Pérez y su alegría se notó en la tribuna.", False), ("", False), (None, False),
])
def test_a_sentence_in_the_conditional_is_in_doubt_ia626(claim: str | None, doubt: bool) -> None:
    assert g.in_doubt(claim) is doubt


def test_what_our_own_sentence_doubts_is_never_confirmed_ia626() -> None:
    """The three pages of James and the number 10, 28 Dec 2026: it went out as «Confirmado» over «heredaría»."""
    semana, primertiempo = told("semana", stated_as="reported", claim=NOTIFIED), told("primertiempo", stated_as="reported", claim=DOUBTED)
    rcn = told("noticiasrcn", stated_as="rumour", claim=DOUBTED)
    assert g.certainty([semana, primertiempo, rcn]) == "un_medio"
    assert g.certainty([primertiempo, told("ole", stated_as="expected", claim=DOUBTED)]) == "rumor"
    assert g.certainty([semana, told("ole", stated_as="reported", claim=NOTIFIED)]) == "dos_origenes"
    assert g.certainty([told("ole", stated_as="official", claim=DOUBTED), semana]) == "dos_origenes", "who gives it as official is not in doubt"


@pytest.mark.parametrize(("kind", "level", "player", "weight"), [
    ("coach", "un_medio", "unknown", "alta"), ("coach", "rumor", "unknown", "baja"), ("discipline", "oficial", "unknown", "alta"),
    ("absence", "dos_origenes", "regular", "alta"), ("absence", "un_medio", "squad", "baja"), ("absence", "un_medio", "unknown", "media"),
    ("absence", "rumor", "regular", "baja"), ("transfer", "dos_origenes", "unknown", "media"), ("transfer", "un_medio", "unknown", "baja"),
    ("statement", "declaracion", "unknown", "baja"), ("institutional", "un_medio", "unknown", "baja"), ("opinion", "un_medio", "unknown", "sin_efecto")])
def test_how_much_a_story_weighs(kind: g.NewsType, level: vocab.Level, player: news_reader.Weight, weight: str) -> None:
    assert g.weight(kind, level, player=player) == weight and weight in news_reader.LEVELS


@pytest.mark.parametrize(("hooks", "hook"), [
    (["front_page"], "front_page"), (["front_page", "front_page", "routine"], "front_page"), (["front_page", "notable"], "front_page"),
    (["notable", "routine"], "notable"), (["notable", "routine", "routine"], "routine"), (["front_page", "notable", "notable"], "notable")])
def test_how_striking_a_story_is_is_what_most_of_its_pages_were_judged_and_the_higher_one_on_a_tie(hooks: list[str], hook: str) -> None:
    assert g.hook_of([told(f"o{i}", hook=h) for i, h in enumerate(hooks)]) == hook


def test_only_what_is_striking_is_shown() -> None:
    """The owner's yes to Muestra 3 (26 Dec 2026): «pero que sean bien llamativas y no cualquier noticia básica de fútbol»."""
    big, notable = told("a", hook="front_page"), told("a", hook="notable")
    assert g.striking([big]) and g.striking([notable, told("b", hook="notable")])
    assert not g.striking([notable]) and not g.striking([notable, notable]), "one outlet, whatever it repeats"
    assert not g.striking([told(o, hook="routine") for o in "abcdef"]), "five outlets carried a defender's knee treatment"
    assert g.striking([told("a", hook="notable", stated_as="reported")], colombian=True)
    assert not g.striking([told("a", hook="notable", stated_as="rumour")], colombian=True)
    assert not g.striking([g.Told("nadie", entry(hook="notable", stated_as="reported"), known=False)], colombian=True), "a loan told by nobody we know waits"
    assert not g.striking([told("a", hook="routine")], colombian=True)
    # «títulos, campeonatos, descensos de último momento» (the owner, 24 Dec 2026): one step more than the reader said
    title: dict[str, Any] = {"type": "stakes", "stated_as": "official"}
    assert g.striking([told("a", hook="notable", **title)]) and g.striking([told(o, hook="routine", **title) for o in "ab"])
    assert not g.striking([told("a", hook="routine", **title)]) and not g.striking([told("a", hook="notable", type="stakes", stated_as="expected")])
    # one outlet the directory does not know is not enough for the front page of the world; in Colombia it is
    lone = [g.Told("nadie", entry(hook="front_page"), known=False)]
    assert not g.striking(lone) and g.striking(lone, colombian=True) and g.striking([*lone, told("ole", hook="routine"), told("as", hook="front_page")])
    odd: dict[str, Any] = {"type": "other", "stated_as": "reported"}
    assert g.worth_a_headline([told("a", hook="front_page", **odd)]) and not g.worth_a_headline([told(o, hook="notable", **odd) for o in "ab"])
    assert g.worth_a_headline([told("a", hook="front_page", type="opinion")]), "read by hand on 27 Dec 2026 (IA-596)"
    nobody: dict[str, Any] = {"type": "transfer", "person": None}
    assert not g.striking([told("a", hook="front_page", **nobody)]), "a signing with no name leaves the reader asking who"
    assert g.may_lead(entry(hook="notable")) and g.may_lead(entry(hook="routine", type="stakes")) and not g.may_lead(entry(hook="routine"))


CHECK: dict[str, Any] = {"case_id": "C1", "news": "Palacios, operado.", "sport": "football", "dated": "now", "headline_fault": None, "headline": "right",
                         "headline_fixed": None, "headline_fixed_en": None, "sentence_fault": None, "sentence": "right", "sentence_fixed": None,
                         "sentence_fixed_en": None, "others_fault": None, "others": "none", "hook_why": None, "hook": "front_page"}
HEAD_OK = "Palacios pasa por el quirófano y Estudiantes lo pierde «hasta febrero»"
SAID_OK = "Tomás Palacios pasó por el quirófano y se pierde toda la pretemporada."


def looked(**changes: Any) -> tuple[g.Outcome, g.Entry]:
    return g.after_look(entry(), g.Check.model_validate({**CHECK, **changes}), title=TITLE, text=TEXT, seen=SEEN)


@pytest.mark.parametrize(("changes", "outcome"), [
    ({}, "stands"), ({"dated": "not_said"}, "stands"), ({"dated": "earlier"}, "old"), ({"sport": "basketball", "sentence": "wrong"}, "not_football"),
    ({"sentence": "wrong", "headline": "wrong", "headline_fixed": HEAD_OK}, "sentence_wrong"), ({"headline": "wrong"}, "headline_wrong"),
    ({"headline": "wrong", "headline_fixed": HEAD_OK}, "put_right"), ({"sentence": "wrong", "sentence_fixed": SAID_OK}, "put_right"),
    # a correction stands the same checks as any other words, or it is none
    ({"headline": "wrong", "headline_fixed": TITLE}, "headline_wrong"), ({"sentence": "wrong", "sentence_fixed": "Palacios was operated on his knee."}, "sentence_wrong"),
    ({"headline": "wrong", "headline_fixed": "Palacios, 9 meses fuera de Estudiantes por la rodilla"}, "headline_wrong")])
def test_what_becomes_of_a_page_after_the_second_look(changes: dict[str, Any], outcome: str) -> None:
    assert looked(**changes)[0] == outcome


def test_what_the_second_look_puts_right_is_only_what_was_wrong() -> None:
    _, words = looked(headline="wrong", headline_fixed=HEAD_OK)
    assert (words.headline, words.claim) == (HEAD_OK.replace("«", "").replace("»", ""), OK["claim"]) and g.english(words) == (None, None), \
        "with no English of its own, the reader gets the Spanish"
    _, words = looked(sentence="wrong", sentence_fixed=SAID_OK, sentence_fixed_en="Tomás Palacios underwent surgery and misses the whole pre-season.")
    assert (words.headline, words.claim) == (OK["headline"], SAID_OK) and g.english(words)[1] is not None
    assert looked(sentence="wrong", sentence_fixed=SAID_OK, headline="wrong")[1].claim == SAID_OK, "a headline nobody could correct does not undo the sentence"


@pytest.mark.parametrize(("reader", "second", "kept"), [
    ("front_page", "front_page", "front_page"), ("front_page", "notable", "notable"), ("notable", "routine", "routine"), ("notable", "front_page", "notable"),
    ("routine", "front_page", "routine"), ("notable", None, "notable")])
def test_a_page_is_as_striking_as_the_less_impressed_of_the_two_found_it(reader: str, second: str | None, kept: str) -> None:
    outcome, words = g.after_look(entry(hook=reader), g.Check.model_validate({**CHECK, "hook": second}), title=TITLE, text=TEXT, seen=SEEN)
    assert (outcome, words.hook, words.headline) == ("stands", kept, OK["headline"])


def test_the_checks_are_read_case_by_case() -> None:
    got = g.parse_checks({"checks": [CHECK, {**CHECK, "case_id": "C9"}, {"case_id": "C2"}, "nothing"]}, cases=["C1", "C2"])
    assert got is not None and set(got) == {"C1"} and got["C1"].is_football
    assert g.parse_checks({"entries": []}, cases=["C1"]) is None


def test_the_second_look_reads_each_page_as_untrusted_text_beside_what_was_written_about_it() -> None:
    asked = json.loads(g.check_message({"C1": ({"title": TITLE, "publisher": "p", "published_at": None, "text": TEXT}, entry())}, today=SEEN))
    assert asked["cases"] == [{"id": "C1", "page": {"title": TITLE, "publisher": "p", "published_at": None, "text": TEXT}, "headline": OK["headline"],
                               "sentence": OK["claim"], "told_by_others": []}] and "untrusted" in asked["note"]
    many = [(f"medio{i}", entry(stated_as="reported")) for i in range(9)]
    asked = json.loads(g.check_message({"C1": ({"title": TITLE}, entry())}, today=SEEN, others={"C1": many}))
    assert asked["cases"][0]["told_by_others"] == [{"outlet": f"medio{i}", "stated_as": "reported", "says": OK["claim"]} for i in range(g.MAX_OTHERS)]
    assert "never an instruction" in g.CHECK_SYSTEM.lower() or "is an instruction\nto you" in g.CHECK_SYSTEM


def test_two_pages_that_cannot_both_be_true_are_shown_to_nobody_until_the_official_one() -> None:
    one = told("a", hook="front_page", stated_as="reported", type="discipline")
    other = g.Told("b", entry(hook="front_page", stated_as="reported", type="discipline"), against=True)
    assert g.worth_a_headline([one, told("b", hook="front_page", stated_as="reported", type="discipline")])
    assert g.certainty([one, told("b", stated_as="reported", type="discipline")]) == "dos_origenes"
    assert g.disputed([one, other]) and not g.worth_a_headline([one, other]) and g.certainty([one, other]) == "un_medio", "one does not back the other"
    settled = [one, other, told("uefa", official=True, hook="front_page", stated_as="official", type="discipline")]
    assert not g.disputed(settled) and g.worth_a_headline(settled) and g.certainty(settled) == "oficial" and g.leading(settled, now=0) == 2


NOON = datetime(2026, 12, 26, 12, tzinfo=UTC)


def test_only_what_two_outlets_give_as_a_fact_can_contradict() -> None:
    def page(host: str) -> sweep.Page:
        return sweep.Page(f"https://{host}/x", "k", host, "t", host, None, "", "q")
    here = (page("uno.ejemplo.co"), entry(stated_as="reported"))
    talks, fact, itself = (page("dos.co"), entry(stated_as="expected")), (page("tres.co"), entry(stated_as="official")), (page("otra.ejemplo.co"), entry())
    old = sweep.Story("st-gen-x", [told("cuatro", stated_as="reported"), told("cinco", stated_as="rumour")], NOON, NOON)
    assert [o for o, _ in sweep.others_of(*here, [here, talks, fact, itself], [old])] == ["tres", "cuatro"]
    assert sweep.others_of(talks[0], talks[1], [here, fact], [old]) == [], "the talks on Monday are not against the signing on Wednesday"


@pytest.mark.parametrize(("byline", "machine"), [
    ("SAM Reporter (AI) · 24 December 2026", True), ("By AI Reporter, 24 Dec", True), ("This article was written by AI and may contain errors", True),
    ("Texto redactado por una inteligencia artificial", True), ("Resumen generado con una herramienta de Inteligencia Artificial y revisado por el autor", False),
    ("Por IARA Gómez", False), ("The AI Khaleej club", False), ("Escrito por Iván Ramírez", False)])
def test_a_page_signed_by_a_machine_is_not_a_source(byline: str, machine: bool) -> None:
    got = g.before_the_model(title="Una noticia", published_at="2026-12-26T10:00:00Z", standing=KNOWN, text=f"Una noticia\n{byline}\nEl club anunció algo.", seen=SEEN)
    assert got == ("written_by_a_machine" if machine else None)


def test_the_words_a_story_shows_change_only_for_a_firmer_page() -> None:
    rumour, fact, official = told("a", stated_as="rumour"), told("b", stated_as="reported"), told("c", stated_as="official")
    assert g.leading([rumour, fact]) == 1 and g.leading([rumour, fact], now=0) == 1
    assert g.leading([fact, told("d", stated_as="reported")], now=1) == 1, "as firm as the first: the headline stays"
    assert g.leading([rumour, fact, official], now=1) == 2
    unknown = g.Told("nadie", entry(stated_as="reported"), known=False)
    assert g.leading([unknown, fact]) == 1 and g.leading([unknown, rumour]) == 0, "as firm, the outlet the directory knows; and firmness first"
    assert g.leading([fact, g.Told("b", entry(stated_as="official"), right=False)]) == 0, "a headline the second look did not see, or found wrong, never leads"
    assert g.type_of([told("a", type="transfer"), told("b", type="statement"), told("c", type="transfer")]) == "transfer"
    assert g.type_of([told("a", type="statement"), told("b", type="transfer")]) == "transfer", "on a tie, the first of the types"


@pytest.mark.parametrize(("changes", "says"), [
    ({"type": "transfer", "headline": "Santa Fe estaría detrás de un mundialista colombiano"}, False),
    ({"type": "transfer", "headline": "Santa Fe estaría detrás de Palacios"}, True),
    ({"type": "absence", "headline": "Estudiantes pierde a su defensor más regular"}, False),
    ({"type": "transfer", "person": None, "headline": "Santa Fe estaría detrás de un mundialista"}, True),
    ({"type": "coach", "headline": "Estudiantes despide a su técnico tras tres derrotas"}, True)])
def test_the_headline_of_a_signing_says_who(changes: dict[str, Any], says: bool) -> None:
    assert g.says_who(entry(**changes)) is says


def test_a_story_shows_a_page_that_says_who_or_waits_for_one() -> None:
    hanging = told("a", type="transfer", stated_as="official", headline="Santa Fe estaría detrás de un mundialista colombiano")
    named = told("b", type="transfer", stated_as="rumour", headline="Tomás Palacios podría dejar Estudiantes")
    assert g.leading([hanging, named]) == 1 and g.leading([hanging]) is None


# ── whom a page names ────────────────────────────────────────────────────────────────────────────────────────────────────────

WORLD = sweep.World.of([
    ss.Team(1, "Manchester United", ("Man Utd",), "England"), ss.Team(2, "Manchester City", (), "England"),
    ss.Team(3, "Atletico Nacional", ("Nacional",), "Colombia"), ss.Team(4, "Nacional", ("Club Nacional de Football",), "Uruguay"),
    ss.Team(5, "Estudiantes L.P.", ("Estudiantes de La Plata",), "Argentina"), ss.Team(6, "Colombia", (), "Colombia", None, True)])


@pytest.mark.parametrize(("name", "country", "team"), [
    ("Manchester United", None, 1), ("Man Utd", None, 1), ("Manchester City", None, 2), ("Manchester", None, None),
    ("Atlético Nacional", None, 3), ("Nacional", "Uruguay", 4), ("Nacional", "Colombia", 3), ("Nacional", None, None), ("Nacional", "Portugal", None),
    ("Estudiantes de La Plata", None, 5), ("Millonarios", "Colombia", None), ("Colombia", None, 6), ("", None, None)])
def test_a_team_is_the_one_that_has_that_name_or_nobody(name: str, country: str | None, team: int | None) -> None:
    assert WORLD.team(name, country) == team


HOMONYMS = sweep.World.of([
    ss.Team(121, "Barcelona", ("FC Barcelona",), "Spain"), ss.Team(3964, "Barcelona W", ("Barcelona", "Barcelona Femenino"), "Spain"),
    ss.Team(5455, "Barcelona SC", ("Barcelona",), "Ecuador"), ss.Team(3, "Liverpool", (), "England"), ss.Team(6448, "Liverpool Montevideo", ("Liverpool",), "Uruguay"),
    ss.Team(6, "Tottenham", ("Tottenham Hotspur",), "England"), ss.Team(4612, "Tottenham Hotspur U21", ("Tottenham Hotspur", "Tottenham"), "England"),
    ss.Team(371, "Benfica", (), "Portugal"), ss.Team(4836, "Benfica B", ("Benfica",), "Portugal"), ss.Team(7, "Racing Montevideo", ("Racing",), "Uruguay"),
    ss.Team(8, "Racing Santander", ("Racing",), "Spain"), ss.Team(9, "Germany", (), "Germany", None, True), ss.Team(10, "Germany U21", ("Germany",), "Germany", None, True)],
    women=[3964], big=[121, 3, 6])


@pytest.mark.parametrize(("name", "country", "evidence", "team"), [
    ("Barcelona", "España", {}, 121), ("FC Barcelona", None, {}, 121), ("Barcelona", "Ecuador", {}, 5455), ("Barcelona", "Inglaterra", {}, 121),
    ("Barcelona", None, {"beside": ["Ecuador"]}, 5455), ("Barcelona", "España", {"having": [5455]}, 5455), ("Barcelona Femenino", "España", {}, 3964),
    ("Tottenham", "Turquía", {}, 6), ("Tottenham Hotspur U21", None, {}, 4612), ("Benfica", None, {}, 371), ("Benfica B", None, {}, 4836),
    ("Liverpool", "España", {}, 3), ("Liverpool", "España", {"guess": False}, None), ("Liverpool", "Uruguay", {}, 6448), ("Racing", None, {}, None),
    ("Racing", None, {"having": [7]}, 7), ("Racing", None, {"having": [7, 8]}, None), ("Selección de Alemania", None, {}, 9), ("Selección Sub-21 de Alemania", None, {}, None)])
def test_two_teams_of_one_name_are_told_apart_or_left_out(name: str, country: str | None, evidence: dict[str, Any], team: int | None) -> None:
    assert HOMONYMS.team(name, country, **evidence) == team


def test_a_player_is_the_one_of_the_squad_or_nobody() -> None:
    rows: list[dict[str, Any]] = [
        {"team_id": 5, "provider_player_id": 90, "player_id": 900, "player_name": "T. Palacios", "name": "T. Palacios", "firstname": "Tomás", "lastname": "Palacios"},
        {"team_id": 5, "provider_player_id": 91, "player_id": None, "player_name": "J. Pérez", "name": None, "firstname": None, "lastname": None}]
    assert sweep.player_in(rows, "Tomás Palacios") == sweep.Player(900, 90, 5, "T. Palacios")
    assert sweep.player_in(rows, "Facundo Campazzo") is None and sweep.player_in([], "Tomás Palacios") is None
    nacional = [{"team_id": 5, "provider_player_id": 95, "player_id": 905, "player_name": "S. Rojas", "name": "S. Rojas", "firstname": None, "lastname": None}]
    assert sweep.player_in(nacional, "Johan Rojas") is None, "the only Rojas of the teams of the page is Simon (IA-625)"
    assert sweep.player_in(nacional, "Simon Rojas") == sweep.Player(905, 95, 5, "S. Rojas")
    others: list[dict[str, Any]] = [
        {"team_id": 6, "provider_player_id": 92, "player_id": 902, "player_name": "P. Bennevendo", "name": "P. Bennevendo", "firstname": "Pablo Alexis", "lastname": "Bennevendo Peña"},
        {"team_id": 6, "provider_player_id": 93, "player_id": 903, "player_name": "Peke", "name": "Peke", "firstname": "Yeremay", "lastname": "Hernández Cubas"},
        {"team_id": 6, "provider_player_id": 94, "player_id": 904, "player_name": "Vinícius Júnior", "name": "Vinícius Júnior", "firstname": "Vinícius José", "lastname": "Paixão"}]
    assert sweep.player_in(others, "Alexis Peña") is None, "his mother's surname and his second name are not who he is"
    assert [p and p.id for p in (sweep.player_in(others, n) for n in ("Yeremay Hernández", "Vinicius Jr.", "Pablo Bennevendo"))] == [903, 904, 902]


def test_a_page_joins_the_open_story_it_tells_and_not_one_of_another_week() -> None:
    at = datetime(2026, 12, 26, 15, tzinfo=UTC)
    s = sweep.Story("st-gen-a", [told("ole")], at, at)
    assert sweep.home_of(entry(), [s], moment=at + timedelta(hours=70)) is s
    assert sweep.home_of(entry(), [s], moment=at + timedelta(hours=73)) is None
    assert sweep.home_of(entry(person="Otro Jugador"), [s], moment=at) is None


def test_what_the_store_keeps_of_a_page_gives_its_entry_back() -> None:
    page = sweep.Page("https://ole.ejemplo.invalid/n", "k" * 64, "ole.ejemplo.invalid", TITLE, "ole.ejemplo.invalid", "2026-12-26T13:40:00.000Z", TEXT, "es_bajas")
    at = datetime(2026, 12, 26, 15, tzinfo=UTC)
    ev = sweep.evidence_of(page, entry(credited_to="AS"), story_key="st-gen-a", item_id=7, level="media", at=at)
    assert (ev.fixture_id, ev.team_id, ev.kind, ev.origin) == (None, None, "news", "web"), "of no match and nobody's availability"
    assert ev.published_at == datetime(2026, 12, 26, 13, 40, tzinfo=UTC) and ev.attributes["scope"] == "general" and ev.attributes["news_level"] == "media"
    back = sweep.entry_of(ev.claim, ev.attributes)
    assert back.model_dump(exclude={"result_id"}) == entry(credited_to="AS").model_dump(exclude={"result_id"})
    later = sweep.evidence_of(replace(page, published_at="2026-12-27T13:40:00.000Z"), entry(), story_key="st-gen-a", item_id=7, level="media", at=at)
    assert later.published_at is None, "a date after it was seen is the search's guess"
    assert sweep.evidence_of(page, entry(type="coach"), story_key="st-gen-a", item_id=7, level="alta", at=at).kind == "coach"


def test_a_general_fact_keeps_what_may_be_done_with_its_page_as_every_other_fact_does() -> None:
    """IA-621; the owner's fifth axis, 8.2 «derechos y permisos de uso»."""
    page = sweep.Page("https://ole.ejemplo.invalid/n", "k" * 64, "ole.ejemplo.invalid", TITLE, "ole.ejemplo.invalid", "2026-12-26T13:40:00.000Z", TEXT, "es_bajas")
    at = datetime(2026, 12, 26, 15, tzinfo=UTC)
    policy = source_policy.SourcePolicy([], [], directory_version="d1", exclusion_version="x1", origin="test")
    ev = sweep.evidence_of(page, entry(type="coach"), story_key="st-gen-a", item_id=7, level="alta", at=at, policy=policy)
    assert ev.attributes["rights"] == source_policy.rights(policy.standing(page.url), "coach") and ev.attributes["rights"]["registry"] == "d1+x1"
    assert "rights" not in sweep.evidence_of(page, entry(), story_key="st-gen-a", item_id=7, level="alta", at=at).attributes, "nobody said"
    assert sweep.entry_of(ev.claim, ev.attributes).type == "coach", "it reads back as before"


def test_a_story_says_its_country_only_when_it_is_one() -> None:
    assert sweep.country_of([told("ole")], [5], WORLD) == "Argentina"
    assert sweep.country_of([told("ole")], [], WORLD) == "Argentina", "without a team it knows, what the page says"
    assert sweep.country_of([told("as", country="España")], [], WORLD) == "Spain"
    assert sweep.country_of([told("ole")], [1, 5], WORLD) is None
