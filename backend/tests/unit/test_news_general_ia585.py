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

from fbi.ai import capability_budget, news_reader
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
    "result_id": "R1", "verdict": "news", "claim": "El defensor Tomás Palacios pasó por el quirófano y se perderá la pretemporada con Estudiantes.",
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
    assert (g.VERSION, hashlib.sha256(g.SYSTEM.encode()).hexdigest()[:12]) == ("news-general-v1", "69771104a204")
    assert g.VERSION.startswith(reads.GENERAL_TEXT), "the news page knows the sweep's stories by the version of their text"
    assert sweep.VERSION.startswith(reads.SWEEP) and sweep.STORY_PREFIX.startswith("st-")
    assert get_args(c06.NewsTypeWord) == g.TYPES and get_args(c06.WeightWord) == news_reader.LEVELS
    assert set(g.CATEGORY) == set(g.CLAIM_TYPE) == set(g.TYPES)
    assert set(g.CATEGORY.values()) <= set(vocab.CATEGORIES) and set(g.CLAIM_TYPE.values()) <= set(vocab.CLAIM_TYPES)
    fields = g.SCHEMA["properties"]["entries"]["items"]
    assert set(fields["required"]) == set(fields["properties"]) == set(g.Entry.model_fields)
    assert set(g.TYPES) >= g.READY and len(g.QUERIES) == 6


def test_its_money_is_declared_with_the_figure_the_owner_was_asked() -> None:
    search, read = capability_budget.get(sweep.SEARCH_PIECE), capability_budget.get(sweep.READ_PIECE)
    assert search is not None and (search.envelope, search.monthly_usd, search.prompts) == ("exa", Decimal("15.00"), (sweep.VERSION,))
    assert read is not None and (read.envelope, read.monthly_usd, read.prompts) == ("production", Decimal("2.00"), (g.VERSION,))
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
    ({"claim": "El artículo cuenta que Tomás Palacios pasó por el quirófano y será baja."}, "meta"),
    ({"stated_as": "rumour", "claim": "Tomás Palacios podría tener una lesión del menisco y perderse la pretemporada."}, "medical_rumour"),
    ({"stated_as": "reported", "claim": "Tomás Palacios fue intervenido del menisco y se perderá la pretemporada."}, None),
    ({"stated_as": "rumour", "headline": "Palacios podría perderse la pretemporada de Estudiantes",
      "claim": "Tomás Palacios podría perderse la pretemporada con Estudiantes."}, None),
])
def test_what_an_entry_may_not_be(changes: dict[str, Any], problem: str | None) -> None:
    assert why(entry(**changes)) == problem
    assert problem is None or problem in g.PROBLEMS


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


@pytest.mark.parametrize(("kind", "level", "player", "weight"), [
    ("coach", "un_medio", "unknown", "alta"), ("coach", "rumor", "unknown", "baja"), ("discipline", "oficial", "unknown", "alta"),
    ("absence", "dos_origenes", "regular", "alta"), ("absence", "un_medio", "squad", "baja"), ("absence", "un_medio", "unknown", "media"),
    ("absence", "rumor", "regular", "baja"), ("transfer", "dos_origenes", "unknown", "media"), ("transfer", "un_medio", "unknown", "baja"),
    ("statement", "declaracion", "unknown", "baja"), ("institutional", "un_medio", "unknown", "baja"), ("opinion", "un_medio", "unknown", "sin_efecto")])
def test_how_much_a_story_weighs(kind: g.NewsType, level: vocab.Level, player: news_reader.Weight, weight: str) -> None:
    assert g.weight(kind, level, player=player) == weight and weight in news_reader.LEVELS


@pytest.mark.parametrize(("hooks", "hook"), [
    (["front_page"], "front_page"), (["front_page", "front_page", "routine"], "front_page"), (["front_page", "notable"], "notable"),
    (["notable", "routine"], "routine"), (["front_page", "notable", "routine"], "routine")])
def test_how_striking_a_story_is_is_what_most_of_its_pages_were_judged_and_the_lower_one_on_a_tie(hooks: list[str], hook: str) -> None:
    assert g.hook_of([told(f"o{i}", hook=h) for i, h in enumerate(hooks)]) == hook


def test_only_what_is_striking_is_shown() -> None:
    """The owner's yes to Muestra 3 (26 Dec 2026): «pero que sean bien llamativas y no cualquier noticia básica de fútbol»."""
    big, notable = told("a", hook="front_page"), told("a", hook="notable")
    assert g.striking([big]) and g.striking([notable, told("b", hook="notable")])
    assert not g.striking([notable]) and not g.striking([notable, notable]), "one outlet, whatever it repeats"
    assert not g.striking([told(o, hook="routine") for o in "abcdef"]), "five outlets carried a defender's knee treatment"
    assert g.striking([told("a", hook="notable", stated_as="reported")], colombian=True)
    assert not g.striking([told("a", hook="notable", stated_as="rumour")], colombian=True)
    assert not g.striking([told("a", hook="routine")], colombian=True)


def test_the_words_a_story_shows_change_only_for_a_firmer_page() -> None:
    rumour, fact, official = told("a", stated_as="rumour"), told("b", stated_as="reported"), told("c", stated_as="official")
    assert g.leading([rumour, fact]) == 1 and g.leading([rumour, fact], now=0) == 1
    assert g.leading([fact, told("d", stated_as="reported")], now=1) == 1, "as firm as the first: the headline stays"
    assert g.leading([rumour, fact, official], now=1) == 2
    assert g.type_of([told("a", type="transfer"), told("b", type="statement"), told("c", type="transfer")]) == "transfer"
    assert g.type_of([told("a", type="statement"), told("b", type="transfer")]) == "transfer", "on a tie, the first of the types"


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


def test_a_player_is_the_one_of_the_squad_or_nobody() -> None:
    rows: list[dict[str, Any]] = [
        {"team_id": 5, "provider_player_id": 90, "player_id": 900, "player_name": "T. Palacios", "name": "T. Palacios", "firstname": "Tomás", "lastname": "Palacios"},
        {"team_id": 5, "provider_player_id": 91, "player_id": None, "player_name": "J. Pérez", "name": None, "firstname": None, "lastname": None}]
    assert sweep.player_in(rows, "Tomás Palacios") == sweep.Player(900, 90, 5, "T. Palacios")
    assert sweep.player_in(rows, "Facundo Campazzo") is None and sweep.player_in([], "Tomás Palacios") is None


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


def test_a_story_says_its_country_only_when_it_is_one() -> None:
    assert sweep.country_of([told("ole")], [5], WORLD) == "Argentina"
    assert sweep.country_of([told("ole")], [], WORLD) == "Argentina", "without a team it knows, what the page says"
    assert sweep.country_of([told("as", country="España")], [], WORLD) == "Spain"
    assert sweep.country_of([told("ole")], [1, 5], WORLD) is None
