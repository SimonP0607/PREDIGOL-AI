"""IA-601: the Noticias tab tells each thing once. Read in the page of Crystal Palace - Arsenal on 27 Dec 2026: «Chadi Riad» and «Chadi Riad Dnanou» were
two men, «Murillo vuelve» stood beside «Murillo Santiago Costa dos Santos suspendido», one statement of Frank was two cards, the summaries told the date of
their page and «Arsenal no tiene jugadores sancionados» went under «Disponible tras su sanción». Pure: the names (``fbi.ai.one_man``), the sentences
(``fbi.ai.claim_text``), the statuses (``fbi.ai.evidence.classify``) and the cards (``fbi.api.services.news``). The samples are the server's own."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai import claim_text, collectors
from fbi.ai.evidence import CLEAN_RECORD, Row, classify
from fbi.ai.one_man import called, men_of, one_name
from fbi.api.contracts.news import NewsTeam
from fbi.api.services import news

NOW = datetime(2026, 12, 27, 15, 0, tzinfo=UTC)
KO = NOW + timedelta(hours=20)
HOME, AWAY = 1, 2
TEAMS = {HOME: NewsTeam(id=HOME, name="Crystal Palace", side="home"), AWAY: NewsTeam(id=AWAY, name="Arsenal", side="away")}


# ── who a name is, and how he is called ───────────────────────────────────────────────────────

def test_who_he_is_goes_from_the_facts_the_squads_told_to_the_ones_under_the_same_name() -> None:
    told = [(1, HOME, "chadi riad", 77), (2, HOME, "chadi riad dnanou", 77), (3, HOME, "chadi riad", None), (4, AWAY, "chadi riad", None),
            (5, HOME, "ismaila sarr", None)]
    assert men_of(told) == {1: 77, 2: 77, 3: 77}, "not of the other team, and nobody was told who Sarr is"


def test_a_name_two_men_go_by_says_neither() -> None:
    told = [(1, HOME, "garcia", 10), (2, HOME, "garcia", 11), (3, HOME, "garcia", None)]
    assert men_of(told) == {1: 10, 2: 11}


@pytest.mark.parametrize(("written", "one"), [
    (["Chadi Riad Dnanou", "Chadi Riad", "Chadi Riad"], "Chadi Riad"),
    (["Jorgen Strand Larsen", "Jørgen Strand Larsen", "Jorgen Strand Larsen"], "Jørgen Strand Larsen"),
    (["Murillo Santiago Costa dos Santos", "Murillo"], "Murillo"),
    (["Savio Moreira de Oliveira", "Savio", "Sávio", "Savio"], "Sávio"),
    (["Peda", "Peda", "Peda", "Patryk Peda"], "Patryk Peda"),
    (["Strand Larsen", "Strand Larsen", "Jørgen Strand Larsen"], "Jørgen Strand Larsen"),
    (["S. Morris", "S. Morris", "Shayden Morris"], "Shayden Morris"),
    (["Ito", "J. Ito"], "J. Ito"),
    (["Derry John Murkin", "Derry Murkin"], "Derry Murkin"),
    (["Cam Pring", "Cameron Pring", "Cameron Pring"], "Cameron Pring"),
    (["Riad", "Chadi Riad Dnanou"], "Chadi Riad Dnanou"),
    (["J. Ito"], "J. Ito"),
])
def test_how_he_is_called_where_he_is_named_once(written: list[str], one: str) -> None:
    assert one_name(written) == one


@pytest.mark.parametrize(("name", "claim", "read"), [
    ("อิรฟาน ดอเลาะ (Irfan Doloh)", "", "Irfan Doloh"),
    ("Igor Neves (อิกอร์ เนเวส)", "", "Igor Neves"),
    ("เคริม ปาลิช", "Kerim Palić (เคริม ปาลิช) no podrá jugar por sanción por acumulación de tarjetas amarillas en Ayutthaya.", "Kerim Palić"),
    ("โจนาธาร เข็มดี", "Jonathan Khemdee (escrito 'โจนาธาร เข็มดี') está ausente por una lesión previa.", "Jonathan Khemdee"),
    ("植田直通", "Football Channel prevé que Ueda Naomichi sea titular en defensa.", None),
    ("أحمد خالد", "", None),
    ("Jake NAJDOVSKI", "", "Jake Najdovski"),
    ("Shaun McDONALD", "", "Shaun McDonald"),
    ("Aiden O'NEILL", "", "Aiden O'Neill"),
    ("AJ Leitch-Smith", "", "AJ Leitch-Smith"),
    ("Jørgen Strand Larsen", "", "Jørgen Strand Larsen"),
    ("  ", "", None), (None, "", None),
])
def test_a_name_a_reader_can_read(name: str | None, claim: str, read: str | None) -> None:
    assert called(name, claim) == read


# ── what a sentence tells of its page ─────────────────────────────────────────────────────────

@pytest.mark.parametrize(("written", "told"), [
    ("Según el manager Thomas Frank (23 dic 2026), Mateta sufrió una lesión de isquiotibial y está descartado para el partido contra Arsenal.",
     "Según el manager Thomas Frank, Mateta sufrió una lesión de isquiotibial y está descartado para el partido contra Arsenal."),
    ("Frank dijo (23 dic 2026) que Mitchell es 'posiblemente' disponible para Arsenal, sin confirmarlo.",
     "Frank dijo que Mitchell es 'posiblemente' disponible para Arsenal, sin confirmarlo."),
    ("Stadiro (datos del 2026-12-19) indica que M. Belkheir está fuera del próximo partido de La Louvière.",
     "Stadiro indica que M. Belkheir está fuera del próximo partido de La Louvière."),
    ("Según TMW, Cragno no estará disponible para Possanzini por sanción (publicado el 27.12.2026 06:42).",
     "Según TMW, Cragno no estará disponible para Possanzini por sanción."),
    ("Luke Molyneux está fuera por lesión para el Salford City; la fecha de publicación es 25/12/2026.",
     "Luke Molyneux está fuera por lesión para el Salford City."),
    ("Sportytrader, publicado el 25/12/2026, lista a A. Baradji entre los jugadores ausentes del Torreense.",
     "Sportytrader lista a A. Baradji entre los jugadores ausentes del Torreense."),
    ("La previa de Squawka lo marca como baja, sin fecha de publicación ni detalle de lesión.", "La previa de Squawka lo marca como baja."),
    ("Marko Nikolić (escrito 'มาร์โก นิโคลิช') tiene una lesión y está descartado para el partido.",
     "Marko Nikolić tiene una lesión y está descartado para el partido."),
    ("La fuente lista a Luke Thomas (Leicester) como lesionado.", "Luke Thomas (Leicester) figura como lesionado."),
    ("El texto lista a Emile Acquah como lesionado, sin fecha de actualización.", "Emile Acquah figura como lesionado."),
    ("El informe de la fuente, publicado el 25/12/2026, incluye a Tom Parkes (DEF) en la categoría 'Doubtful' de Tamworth.",
     "Tom Parkes figura como duda de Tamworth."),
    ("Priestley Farquharson aparece marcado como 'Out (0%)' en la lista de Crawley Town, aunque sin tipo de lesión indicado.",
     "Priestley Farquharson figura como baja en la lista de Crawley Town."),
    ("Tom Ince aparece como baja por lesión de gemelo con estado 'Out (0%)' en la ficha de predicciones de Squawka.",
     "Tom Ince aparece como baja por lesión de gemelo en la ficha de predicciones de Squawka."),
    ("The Mirror indica que Meslier se espera que se quede fuera.", "The Mirror indica que se espera que Meslier se quede fuera."),
    ("La fuente lista a H. Pugh (Newport County) como lesionado; el nombre aparece abreviado en la fuente.",
     "H. Pugh (Newport County) figura como lesionado."),
    ("La fuente lista a Sonny Cox (Exeter) como duda; el mismo texto indica que podría volver a la convocatoria.",
     "Sonny Cox (Exeter) figura como duda; podría volver a la convocatoria."),
    ("Frank said (23 Dec 2026) that Mateta is out.", "Frank said that Mateta is out."),
])
def test_a_sentence_does_not_talk_of_its_page(written: str, told: str) -> None:
    assert claim_text.undated(written) == told
    assert claim_text.undated(told) == told, "said once, it is said"


@pytest.mark.parametrize("fact", [
    "Según el diario, el Bury ganó (2-1) y no pierde a nadie.",
    "La alineación prevista de Westerlo (4-5-1) repite la del domingo.",
    "Según el técnico del Hitchin Town, Owen Brooks no está disponible el día de Navidad (26 de diciembre).",
    "Yoshio Koizumi fue suspendido en el partido de liga anterior (16 de diciembre).",
    "La fuente publica un once del último partido de Chonburi (20/12/2026).",
    "Sigue de baja, sin fecha de regreso.",
    "Van Dijk hacía trabajo individual y no había entrenado en esos dos días.",
])
def test_a_day_that_is_a_fact_a_score_and_a_formation_stay(fact: str) -> None:
    assert claim_text.undated(fact) == fact


def test_nothing_is_nothing() -> None:
    assert claim_text.undated(None) is None and claim_text.undated("") == ""


def test_the_collector_stores_it_so_with_what_the_extractor_wrote_beside_it() -> None:
    written = "Según Football London (26 dic 2026), Strand Larsen faltó al entrenamiento."
    assert collectors.said(written, own="Football London") == ("Según Football London, Strand Larsen faltó al entrenamiento.", written)
    assert collectors.said("Strand Larsen faltó al entrenamiento.", own="x") == ("Strand Larsen faltó al entrenamiento.", None)


# ── two sentences that tell one thing ─────────────────────────────────────────────────────────

@pytest.mark.parametrize(("a", "b", "same"), [
    ("Frank dijo que no es prioridad fichar a un delantero en el próximo mercado de invierno, porque el equipo tiene tres buenos delanteros.",
     "Frank descartó que fichar a un delantero en el próximo mercado de invierno sea una prioridad, tras la lesión de Mateta, porque considera que tiene "
     "tres buenos delanteros.", True),
    ("Mark Kitching y Ollie Banks volverán a su antiguo club, Oldham.", "Ollie Banks volverá a su antiguo club, Oldham.", True),
    ("Archie Taylor saldrá cedido al Woking hasta final de temporada.", "Leighton Green saldrá cedido al Woking hasta final de temporada.", False),
    ("Frank dijo que el Crystal Palace puede seguir marcando goles pese a la baja de Mateta.",
     "Frank dijo que no es prioridad fichar a un delantero en el próximo mercado de invierno.", False),
    ("Lindsey está contento.", "Lindsey está contento.", False),
])
def test_when_two_sentences_tell_the_same(a: str, b: str, same: bool) -> None:
    """The last one is too short to say: under four words of its own, two sentences are left as they are."""
    assert claim_text.says_the_same(a, b) is same and claim_text.says_the_same(b, a) is same


# ── the status of a man written in two ways ───────────────────────────────────────────────────

def said(i: int, domain: str, player: str, squad: int | None, *, tier: str = "media", kind: str = "injury", assertion: str = "out", team: int = HOME,
         hours_ago: float = 5) -> Row:
    """A fact of the web as v1's collector stores it."""
    attributes: dict[str, Any] = {"player_name": player, "assertion": assertion} | ({} if squad is None else {"squad_player_id": squad})
    return Row(i, 1, team, None, player.lower(), kind, "web", tier, domain, assertion, None, NOW - timedelta(hours=hours_ago),
               f"web:1:{'home' if team == HOME else 'away'}:{player.lower()}:{kind}:{assertion}", "RUMOR", attributes)


def decide(*rows: Row, one_man: bool = True) -> dict[int, tuple[str, str]]:
    return dict(classify(list(rows), kickoff=KO, at=NOW, lineup_starters={}, absences_checked_at=None, failing=frozenset(), one_man=one_man))


def test_two_outlets_that_write_him_in_two_ways_are_two_outlets_on_one_man() -> None:
    two = said(1, "bbc.com", "Chadi Riad", 77), said(2, "standard.co.uk", "Chadi Riad Dnanou", 77)
    assert decide(*two)[1] == decide(*two)[2] == ("CONFIRMED", "2 independent media outlets")
    assert decide(*two, one_man=False)[1][0] == decide(*two, one_man=False)[2][0] == "PROBABLE", "what a pick reads is of the seventh axis"
    apart = said(1, "bbc.com", "Chadi Riad", 77), said(2, "standard.co.uk", "Chadi Riad Dnanou", 78)
    assert decide(*apart)[1][0] == "PROBABLE", "two ids are two men, however alike their names"
    unknown = said(1, "bbc.com", "Chadi Riad", None), said(2, "standard.co.uk", "Chadi Riad Dnanou", None)
    assert decide(*unknown)[1][0] == "PROBABLE", "nobody was told who he is: nothing is guessed from the names"


def test_what_is_newer_of_a_man_is_set_against_what_is_older_whatever_he_is_called() -> None:
    back = said(1, "nottinghampost.com", "Murillo", 88, assertion="available", hours_ago=2)
    out = said(2, "bbc.com", "Murillo Santiago Costa dos Santos", 88, kind="suspension", hours_ago=3)
    got = decide(back, out)
    assert {got[1][0], got[2][0]} & {"CONTRADICTORY", "OUTDATED"}, "a return beside a suspension is not two pieces of news"
    assert decide(back, out, one_man=False)[1][0] == decide(back, out, one_man=False)[2][0] == "PROBABLE"


def test_the_report_of_the_provider_is_told_by_its_own_id_as_it_was() -> None:
    web = said(1, "blog.example.org", "Murillo", 88, tier="unknown", assertion="available", hours_ago=2)
    report = Row(2, 1, HOME, 88, "murillo", "suspension", "provider", "provider", None, "out", None, NOW - timedelta(hours=6), "absence:1:88", "PROBABLE",
                 {"player_name": "Murillo", "assertion": "out"})
    assert decide(web, report) == decide(web, report, one_man=False)
    assert decide(web)[1] == ("PROBABLE", CLEAN_RECORD)


# ── the cards ─────────────────────────────────────────────────────────────────────────────────

def row(i: int, player: str | None, claim: str, *, man: int | None = None, source: str = "bbc.com", status: str = "PROBABLE", kind: str = "injury",
        assertion: str = "out", team: int = HOME, hours_ago: float = 5, **more: Any) -> news.Row:
    when = NOW - timedelta(hours=hours_ago)
    return news.Row(id=i, fixture_id=7, team_id=team, kind=kind, claim=claim, source_name=source, source_url=f"https://{source}/{i}", tier="media",
                    published_at=when, retrieved_at=when, last_seen_at=None, story_key=f"web:7:{team}:{news.name_key(player) or i}:{kind}:{assertion}",
                    status=status, assertion=assertion, player=player, title=None, man=man, **more)


def test_a_man_written_in_two_ways_is_one_card_with_both_outlets() -> None:
    rows = [row(1, "Chadi Riad", "Chadi Riad está de baja por lesión de rodilla.", man=77, source="bbc.com", hours_ago=4),
            row(2, "Chadi Riad Dnanou", "Chadi Riad Dnanou no jugará por lesión de rodilla.", man=77, source="standard.co.uk", hours_ago=2),
            row(3, "Ismaïla Sarr", "Ismaïla Sarr no jugará por lesión de tobillo.", man=78)]
    cards = {c.player: c for c in news.cards(rows, TEAMS)}
    assert set(cards) == {"Chadi Riad", "Ismaïla Sarr"}
    assert [s.url for s in cards["Chadi Riad"].claims[0].sources] == ["https://standard.co.uk/2", "https://bbc.com/1"]
    assert cards["Chadi Riad"].claims[0].text == "Chadi Riad Dnanou no jugará por lesión de rodilla.", "the sentence is the outlet's own"


def test_what_the_outlets_do_not_agree_on_is_one_card_of_one_man() -> None:
    rows = [row(1, "Murillo", "Murillo vuelve tras su lesión.", man=88, status="CONTRADICTORY", assertion="available"),
            row(2, "Murillo Santiago Costa dos Santos", "Murillo está suspendido.", man=88, status="CONTRADICTORY", kind="suspension")]
    (card,) = news.cards(rows, TEAMS)
    assert card.player == "Murillo" and card.status == "CONTRADICTORY" and {c.assertion for c in card.claims} == {"available", "out"}


def test_who_plays_and_nobody_knows_who_he_is_stays_as_it_was() -> None:
    rows = [row(1, "Chadi Riad", "Chadi Riad está de baja por lesión de rodilla."), row(2, "Chadi Riad Dnanou", "Chadi Riad Dnanou no jugará por lesión.")]
    assert {c.player for c in news.cards(rows, TEAMS)} == {"Chadi Riad", "Chadi Riad Dnanou"}
    assert news.one_man(rows) == rows


FRANK = ("Frank dijo que no es prioridad fichar a un delantero en el próximo mercado de invierno, porque el equipo tiene tres buenos delanteros.",
         "Frank descartó que fichar a un delantero en el próximo mercado de invierno sea una prioridad, tras la lesión de Mateta, porque considera que tiene "
         "tres buenos delanteros.")


def spoke(i: int, claim: str, speaker: str, **more: Any) -> news.Row:
    return row(i, None, claim, kind="news", assertion="info", news_type="statement", level="media", person=speaker, **more)


def test_the_same_words_of_a_coach_in_two_outlets_are_one_card() -> None:
    rows = [spoke(1, FRANK[0], "Thomas Frank", source="cpfc.co.uk", hours_ago=2), spoke(2, FRANK[1], "Frank", source="bbc.com", status="CONFIRMED", hours_ago=6)]
    (card,) = news.cards(rows, TEAMS)
    assert card.status == "CONFIRMED" and [s.url for s in card.claims[0].sources] == ["https://bbc.com/2"], "the firmer status, with who carries it"
    (both,) = news.cards([replace(r, status="PROBABLE") for r in rows], TEAMS)
    assert both.status == "PROBABLE" and len(both.claims[0].sources) == 2, "two outlets of one card raise nothing here"
    assert both.claims[0].text == FRANK[1], "told with the sentence that names more people"
    other = spoke(3, FRANK[0].replace("Frank", "Arteta"), "Mikel Arteta", team=AWAY)
    assert len(news.cards([*rows, other], TEAMS)) == 2, "not the one of the other bench"
    assert len(news.cards([rows[0], replace(rows[1], person="Dougie Freedman")], TEAMS)) == 2, "nor the one of another speaker"


@pytest.mark.parametrize(("kind", "assertion", "claim"), [
    ("suspension", "available", "Sports Mole indica que Arsenal no tiene jugadores sancionados para el partido contra Crystal Palace."),
    ("injury", "available", "Arteta dijo que no hay otras lesiones y que se espera tener a todos los jugadores disponibles."),
    ("injury", "info", "No hay bajas reportadas para Al-Jazira."),
])
def test_nobody_is_out_is_news_of_the_line_up(kind: str, assertion: str, claim: str) -> None:
    """Its label was «Disponible tras su sanción», «Recuperado», «Lesión»."""
    (card,) = news.cards([row(1, None, claim, kind=kind, assertion=assertion)], TEAMS)
    assert (card.kind, card.claims[0].assertion, card.relevance, card.claims[0].text) == ("lineup", "info", "medium", claim)
    (named,) = news.cards([row(2, "Declan Rice", "Declan Rice vuelve tras su sanción.", kind="suspension", assertion="available")], TEAMS)
    assert (named.kind, named.claims[0].assertion) == ("suspension", "available"), "a player who is back is back"
    (out,) = news.cards([row(3, None, "El equipo tendrá varias bajas por lesión.", kind="injury")], TEAMS)
    assert (out.kind, out.claims[0].assertion) == ("injury", "out")


def read(player: str | None, claim: str, **more: Any) -> news.Row:
    """A row as ``EVIDENCE_SQL`` gives it."""
    return news._row({"id": 1, "fixture_id": 7, "team_id": HOME, "kind": "lineup", "claim": claim, "source_name": "x.example", "source_url": None,
                      "source_tier": "media", "published_at": NOW, "retrieved_at": NOW, "last_seen_at": None, "story_key": "k", "status": "PROBABLE",
                      "assertion": "starts", "player": player} | more)


def test_a_player_whose_name_nobody_can_read_is_told_by_his_sentence_or_not_at_all() -> None:
    named = read("植田直通", "Football Channel prevé que Ueda Naomichi sea titular en defensa.")
    assert named.player is None and named.unread and news.is_news(named), "its sentence says who"
    pointed = read("أحمد خالد", "El cuerpo técnico de Tersana se habría estabilizado en este jugador como parte del once titular para el partido ante Dayrout.")
    assert pointed.unread and not news.is_news(pointed), "«este jugador», and nobody can tell which"
    assert news.is_news(read("Ahmed Khaled", pointed.claim)), "with his name on the card, it is"
    thai = read("ชัยวัฒน์ บุราณ", "ชัยวัฒน์ บุราณ ติดโทษแบนจากใบแดงในเกมพบชลบุรี")
    assert thai.unread and not news.is_news(thai)
    latin = read("เคริม ปาลิช", "Kerim Palić (เคริม ปาลิช) no podrá jugar por sanción.", told="4321")
    assert (latin.player, latin.unread, latin.man) == ("Kerim Palić", False, 4321)
    nobody = read(None, "Football Channel publica el once probable.")
    assert nobody.player is None and not nobody.unread
