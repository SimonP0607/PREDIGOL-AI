"""IA-611 (28-dic-2026): what the reading by hand of the general news of a day and a half found - a headline that gave as a fact what its own sentence
told as somebody else's, and striking stories shown to nobody: one told by two outlets under two forms of a name, one of no type of the list told by three,
what a Colombian abroad tells, and those whose words followed the page too closely."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from typing import Any

import pytest

from fbi.news import anticopy, sweep
from fbi.news import general as g

SEEN = date(2026, 12, 27)
TITLE = "Jhon Durán ya es accionista del Deportivo Pereira"
TEXT = ("PEREIRA, 27 de diciembre. El delantero colombiano Jhon Durán confirmó este domingo que ya es accionista del Deportivo Pereira, junto a la empresa del "
        "cantante Blessd, que compró la mayoría accionaria del club en noviembre. No hay negociación avanzada por nuevos refuerzos.")
DURAN: dict[str, Any] = {
    "result_id": "R1", "verdict": "news", "type": "institutional", "stated_as": "official", "teams": ["Deportivo Pereira", "Benfica"], "person": "Jhon Durán",
    "country": "Colombia", "hook": "notable",
    "headline": "Jhon Durán ya es accionista del Deportivo Pereira junto a Blessd",
    "claim": "El delantero Jhon Durán confirmó que ya es accionista del Deportivo Pereira, junto a la empresa del cantante Blessd, que compró la mayoría accionaria del club en noviembre."}
AGAIN: dict[str, Any] = {
    "reworded_headline": "Blessd tiene nuevo socio en el Pereira: Jhon Durán entra a la propiedad del club",
    "reworded_headline_en": "Blessd has a new partner at Pereira: Jhon Durán joins the club's owners",
    "reworded_sentence": "Con acciones propias, el atacante Jhon Durán se suma desde diciembre a los dueños del Deportivo Pereira, donde manda la compañía de Blessd.",
    "reworded_sentence_en": "Jhon Durán now holds shares in Deportivo Pereira, the club controlled by the singer Blessd's company."}
CHECK: dict[str, Any] = {
    "case_id": "C1", "news": "Durán compra acciones del Pereira.", "sport": "football", "dated": "now", "headline_fault": None, "headline": "right",
    "headline_fixed": None, "headline_fixed_en": None, "sentence_fault": None, "sentence": "right", "sentence_fixed": None, "sentence_fixed_en": None,
    "others_fault": None, "others": "none", "hook_why": None, "hook": "notable"}
BALDE: dict[str, Any] = {
    "result_id": "R2", "verdict": "news", "type": "transfer", "stated_as": "reported", "teams": ["Barcelona", "Liverpool"], "person": "Alejandro Balde",
    "country": "España", "hook": "notable", "headline": "Flick frena la salida de Balde del Barcelona en enero",
    "claim": "Según Mundo Deportivo, Hansi Flick se opone a que Alejandro Balde salga del Barcelona en enero, pese al interés del Liverpool.",
    "headline_en": "Flick blocks Balde's January exit from Barcelona",
    "claim_en": "According to Mundo Deportivo, Hansi Flick opposes Alejandro Balde leaving Barcelona in January, despite Liverpool's interest."}


def entry(base: dict[str, Any], **changes: Any) -> g.Entry:
    return g.Entry.model_validate({**base, **changes})


def told(outlet: str, base: dict[str, Any], *, known: bool = True, colombian: bool = False, looked: bool = True, **changes: Any) -> g.Told:
    return g.Told(outlet, entry(base, **changes), known=known, colombian=colombian, looked=looked)


# ── who tells it ────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("claim", "who"), [
    ("Según Mundo Deportivo, Hansi Flick se opone a que Balde salga.", ("Mundo Deportivo", "Mundo Deportivo")),
    ("Quiere pelear su puesto en el club, según el Daily Star.", ("el Daily Star", "Daily Star")),
    ("Recomendaron acusar al delantero, según informó Daily Star.", ("Daily Star", "Daily Star")),
    ("Según el periodista José Castro, el DIM habría hecho una propuesta.", ("José Castro", "José Castro")),
    ("Según la periodista Pilar Velásquez, Arias estaría cerca de volver.", ("Pilar Velásquez", "Pilar Velásquez")),
    ("Según The Athletic, una nueva operación frenó su salida.", ("The Athletic", "The Athletic")),
    ("Según Cadena SER, el Valencia habría presentado una oferta.", ("Cadena SER", "Cadena SER")),
    ("Estará fuera entre 10 y 12 semanas, según DH, en el Standard.", ("DH", "DH")),
    ("Según versiones de prensa, Cardona podría irse.", None), ("Balde saldría en enero.", None), (None, None)])
def test_who_a_sentence_of_ours_says_that_tells_the_news(claim: str | None, who: tuple[str, str] | None) -> None:
    assert g.teller(claim) == who


def test_a_headline_does_not_give_as_a_fact_what_its_sentence_tells_as_somebody_else_s() -> None:
    said = g.shown_words(entry(BALDE))
    assert said is not None and said.headline == "Flick frena la salida de Balde del Barcelona en enero, según Mundo Deportivo" and said.claim == BALDE["claim"]
    assert said.headline_en == "Flick blocks Balde's January exit from Barcelona, according to Mundo Deportivo" and said.claim_en == BALDE["claim_en"]
    doubt = g.shown_words(entry(BALDE, claim="Hansi Flick habría frenado la salida de Alejandro Balde del Barcelona, pese al interés del Liverpool."))
    assert doubt is not None and doubt.headline.endswith("en enero, según la prensa"), "a conditional with no name beside it"
    sure = g.shown_words(entry(BALDE, claim="Hansi Flick frenó la salida de Alejandro Balde del Barcelona, pese al interés del Liverpool."))
    assert sure is not None and sure.headline == BALDE["headline"], "what the outlet gives as its own fact is told as the story's certainty says"
    club = g.shown_words(entry(BALDE, stated_as="official", claim="El club anunció que Alejandro Balde se queda y podría debutar en enero con otro número."))
    assert club is not None and club.headline == BALDE["headline"], "what the club announces is a fact whatever else its sentence supposes"


# ── what is worth showing ───────────────────────────────────────────────────────────────


def test_one_player_under_two_forms_of_his_name_is_one_story_of_two_outlets() -> None:
    borre = {**BALDE, "stated_as": "rumour", "country": "Colombia", "teams": ["Deportivo Cali", "River Plate"]}
    a, b = entry(borre, person="Rafael Santos Borré"), entry(borre, person="Santos Borré")
    assert g.same_story(a, b)
    assert g.striking([g.Told("elespectador", a), g.Told("as", b)], colombian=True) and not g.striking([g.Told("elespectador", a)], colombian=True)


def test_news_of_no_type_of_the_list_is_shown_when_two_outlets_of_colombia_tell_it() -> None:
    ten = {**DURAN, "type": "other", "stated_as": "reported", "person": "James Rodríguez", "teams": ["Atlético Nacional"],
           "headline": "James Rodríguez heredaría la 10 de Nacional en 2027"}
    two = [told("rcn", ten), told("semana", ten)]
    assert g.worth_a_headline(two, colombian=True)
    assert not g.worth_a_headline(two) and not g.worth_a_headline(two[:1], colombian=True), "elsewhere, or by one outlet alone, only the front page"
    assert not g.worth_a_headline([told(o, ten, hook="routine") for o in ("rcn", "semana")], colombian=True)


def test_what_a_colombian_tells_abroad_is_news_of_colombia() -> None:
    now = datetime(2026, 12, 27, tzinfo=UTC)
    diaz = {**DURAN, "type": "statement", "stated_as": "reported", "person": "Luis Díaz", "teams": ["Bayern Múnich"], "country": "Alemania"}
    here, there = told("semana", diaz, colombian=True), told("semana", diaz)
    assert sweep.shown(sweep.Story("st-gen-1", [here], now, now), country="Germany") and not sweep.shown(sweep.Story("st-gen-1", [there], now, now), country="Germany")
    his = sweep.Player(1, 2, 3, "L. Díaz", "Colombia")
    assert sweep.Named(((3, "Bayern"),), his, True).colombian and not sweep.Named(((3, "Bayern"),), sweep.Player(1, 2, 3, "H. Kane", "England"), True).colombian
    assert not sweep.Named(((3, "Bayern"),), None, True).colombian
    kept = sweep.entry_of(diaz["claim"], {"headline": diaz["headline"], "news_type": "statement", "colombian": True})
    assert kept.type == "statement"


# ── told again with other words ─────────────────────────────────────────────────────────


def test_the_runs_of_words_a_text_shares_with_its_page() -> None:
    assert anticopy.shared_runs("El gol llegó en el minuto final del partido", "Y el gol llegó en el último minuto", at_least=3) == ["el gol llego en el"]
    assert anticopy.shared_runs("Juega el Deportivo Pereira de Colombia", "vuelve el Deportivo Pereira de Colombia", names=["Deportivo Pereira", "Colombia"]) == [], \
        "a name is not a copy"
    assert anticopy.shared_runs(None, TEXT) == [] and anticopy.shared_runs(DURAN["claim"], None) == []


def test_the_second_look_is_told_what_follows_the_page_too_closely() -> None:
    e = entry(DURAN)
    assert not g.own_words(e, title=TITLE, text=TEXT)
    close = g.too_close(e, title=TITLE, text=TEXT)
    assert set(close) == {"headline", "sentence"} and len(close["sentence"][0].split()) >= len(close["sentence"][-1].split())
    assert any("compro la mayoria accionaria del club en noviembre" in run for run in close["sentence"])
    own = entry(DURAN, headline=AGAIN["reworded_headline"], claim=AGAIN["reworded_sentence"])
    assert g.too_close(own, title=TITLE, text=TEXT) == {}
    assert set(g.too_close(entry(DURAN, headline=AGAIN["reworded_headline"]), title=TITLE, text=TEXT)) == {"sentence"}, "only what does is told again"
    page = {"title": TITLE, "publisher": "ifmnoticias.com", "published_at": None, "text": TEXT}
    asked = json.loads(g.check_message({"C1": (page, e), "C2": (page, own)}, today=SEEN))
    assert asked["cases"][0]["too_close"] == close and "too_close" not in asked["cases"][1]


def again(e: g.Entry, **changes: Any) -> g.Entry | None:
    return g.told_again(e, g.Check.model_validate({**CHECK, **changes}), title=TITLE, text=TEXT, seen=SEEN)


def test_what_followed_the_page_too_closely_is_told_again_in_other_words() -> None:
    new = again(entry(DURAN), **AGAIN)
    assert new is not None and (new.headline, new.claim) == (AGAIN["reworded_headline"], AGAIN["reworded_sentence"])
    assert g.own_words(new, title=TITLE, text=TEXT) and g.english(new)[0] == AGAIN["reworded_headline_en"]
    part = again(entry(DURAN, headline="Blessd tiene un socio nuevo en Pereira: el delantero Jhon Durán"), **AGAIN)
    assert part is not None and part.headline == "Blessd tiene un socio nuevo en Pereira: el delantero Jhon Durán" and part.claim == AGAIN["reworded_sentence"], \
        "a headline that was ours stays"


@pytest.mark.parametrize("changes", [
    {**AGAIN, "reworded_sentence": DURAN["claim"], "reworded_headline": DURAN["headline"]},  # as close as before
    {**AGAIN, "reworded_headline": "Jhon Durán compra el 30 % del Pereira y se une a Blessd"},  # a number the page does not say
    {**AGAIN, "reworded_sentence": "El atacante se suma desde diciembre a los dueños del Deportivo Pereira, donde manda la compañía de Blessd."},  # nobody is named
    {**AGAIN, "reworded_sentence": "Con acciones propias, Jhon Durán se suma desde diciembre a los dueños del club, donde manda la compañía de Blessd."},  # nor the club
    {**AGAIN, "private": ["Blessd"]}, {**AGAIN, "reworded_sentence": None}, {**AGAIN, "reworded_headline": None}, {}])
def test_words_told_again_stand_the_same_checks_or_are_none(changes: dict[str, Any]) -> None:
    assert again(entry(DURAN), **changes) is None


def test_our_own_words_are_not_told_again() -> None:
    own = entry(DURAN, headline=AGAIN["reworded_headline"], claim=AGAIN["reworded_sentence"])
    assert again(own, **{**AGAIN, "reworded_headline": "Otro titular distinto para el Deportivo Pereira"}) is None


def test_a_sentence_told_again_names_everybody_the_first_one_did() -> None:
    old = "Según Julio Sánchez Cristo, Independiente Santa Fe compró al volante Franco Fagúndez al Santos Laguna."
    names = ("Franco Fagúndez", "Independiente Santa Fe", "Santos Laguna", None)
    assert g.names_kept(old, "El volante Fagúndez llega a Santa Fe desde Santos Laguna, contó Sánchez Cristo.", names)
    assert not g.names_kept(old, "El campeón pagó al Santos Laguna por el mediocampista de Uruguay.", names)
    assert g.names_kept("El técnico habló de la lista.", "Habló el técnico.", names), "who was not named before need not be now"


def test_a_fault_that_ends_by_saying_there_is_none_is_none() -> None:
    assert not g.is_wrong("right", "Son prioridades, pero bien; sin fallo grave") and not g.is_wrong("right", "Es correcto. Sin falla.")
    assert g.is_wrong("right", "Dice que ya firmó, y sigue en conversaciones")


# ── the money of the second look ────────────────────────────────────────────────────────


def test_a_page_is_looked_at_when_its_story_could_be_shown() -> None:
    lone, second = told("goal", BALDE, looked=False), told("bein", BALDE, looked=False)
    assert not g.needs_a_look(lone, [], shown=False) and g.needs_a_look(second, [lone], shown=False), "a notable one waits for its second outlet"
    assert g.needs_a_look(told("rcn", {**BALDE, "country": "Colombia"}, looked=False), [], shown=False, colombian=True), "one of Colombia, told as a fact, does not"
    assert g.needs_a_look(told("goal", BALDE, hook="front_page", looked=False), [], shown=False)
    assert not g.needs_a_look(told("goal", BALDE, hook="routine", looked=False), [lone, second], shown=False), "a routine one never leads"
    # of a story that is shown, only what is given as a fact can contradict it or tell it more firmly
    assert g.needs_a_look(second, [lone], shown=True) and not g.needs_a_look(told("bein", BALDE, stated_as="rumour", looked=False), [lone], shown=True)


def test_what_only_the_reader_found_striking_counts_until_the_second_look_sees_one() -> None:
    waiting, seen = told("a", BALDE, looked=False), told("b", BALDE, hook="routine")
    assert g.hook_of([waiting]) == "notable" and g.hook_of([waiting, told("b", BALDE)]) == "notable"
    assert g.hook_of([waiting, seen]) == "routine", "the second look found it routine: the page nobody looked at does not lift it"
    assert g.hook_of([told("a", BALDE), seen]) == "notable", "on a tie of two pages that were seen, the higher"


@pytest.mark.parametrize(("text", "clean"), [
    ("Uribe y Independiente Medellín", "Uribe e Independiente Medellín"), ("Milan y Inter", "Milan e Inter"), ("Millonarios o Once Caldas", "Millonarios u Once Caldas"),
    ("Celta y Iago Aspas", "Celta y Iago Aspas"), ("Barcelona y Real Madrid", "Barcelona y Real Madrid"), ("Kane y Hincapié", "Kane e Hincapié"),
    ("Vuelve y hielo en la rodilla", "Vuelve y hielo en la rodilla")])
def test_and_and_or_before_a_name(text: str, clean: str) -> None:
    assert g.unquoted(text) == clean
