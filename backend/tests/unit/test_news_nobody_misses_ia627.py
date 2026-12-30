"""IA-627: a news that says nobody of a team is missing is shown when the club says it, or an outlet does and nobody denies it. On the front page of Noticias, 28 Dec
2026: «Previsión sin lesiones ni sanciones en el Arouca» under its three absences, and «Rumor · Al Jandal tiene su nómina completa» from a site of forecasts.
Pure: the sentences (``fbi.ai.claim_text.nobody_misses``) and the cards (``fbi.api.services.news``). The sentences are the server's own."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai.claim_text import a_man_says, as_somebody_tells, nobody_misses
from fbi.api.contracts.news import NewsTeam
from fbi.api.services import news

NOW = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)
GIL, AROUCA = 1, 2
TEAMS = {GIL: NewsTeam(id=GIL, name="Gil Vicente", side="home"), AROUCA: NewsTeam(id=AROUCA, name="Arouca", side="away")}
NONE_OUT = "No hay lesiones ni sanciones reportadas para el Arouca."


def row(n: int, claim: str, **changes: Any) -> news.Row:
    base: dict[str, Any] = {"id": n, "fixture_id": 7, "team_id": AROUCA, "kind": "injury", "claim": claim, "source_name": "x.example", "source_url": None, "tier": "media",
                            "published_at": NOW - timedelta(hours=n), "retrieved_at": NOW, "last_seen_at": None, "story_key": f"s{n}", "status": "PROBABLE",
                            "assertion": "info", "player": None, "title": None}
    return news.Row(**{**base, **changes})


def told(*rows: news.Row) -> list[str | None]:
    return [c.text for card in news.cards(rows, TEAMS) for c in card.claims]


OUT = row(9, "Miguel Puche está lesionado y no jugará ante el Gil Vicente.", assertion="out", player="Miguel Puche")
BANNED = row(8, "Pedro Santos está sancionado y no jugará ante el Gil Vicente.", assertion="out", player="Pedro Santos", kind="suspension")


@pytest.mark.parametrize(("claim", "of"), [
    (NONE_OUT, {"injured", "suspended"}), ("Entella no tiene jugadores sancionados para este partido.", {"suspended"}),
    ("Lamphun Warriors tiene la plantilla completa (sin bajas reportadas).", {"injured", "suspended"}),
    ("No se encontraron bajas confirmadas para Sukhothai FC en el momento del análisis.", {"injured", "suspended"}),
    ("Alloa no ha reportado nuevos problemas de lesión antes del partido ante East Fife.", {"injured"}),
    ("Hollerbach dice que Malines tiene muchas lesiones, pero no se han sumado nuevas lesiones; no nombra jugadores.", set()),
    ("El entrenador de Borneo FC no tiene problemas de lesión serios antes del partido.", {"injured"}),
    ("El entrenador del AFC Fylde, Mahon, dice que el equipo tiene muchas lesiones y escasez de jugadores, sin nombrar a los lesionados.", set()),
    ("Mike Ford dijo que varios jugadores del Banbury United están lesionados, sin identificarlos.", set()),
    ("Russell Martin dijo que varios jugadores de Leicester están enfermos y que habrá cambios en el equipo titular; los nombres exactos no se dan.", set()),
    ("El Times of India reporta que Mohun Bagan lleva tres partidos sin ganar por lesiones que han causado un desequilibrio en el equipo.", set()),
    ("El entrenador Scott Easterlow dice que el Leamington no tiene plantilla amplia y necesita a todos sus jugadores.", set()),
    ("MyWsM menciona una noticia de lesiones, pero el texto disponible no detalla ningún jugador.", set()),
    ("Todos los jugadores están listos para el partido.", {"injured", "suspended"}), ("Llega sin nuevas lesiones.", {"injured"}),
    ("Ningún jugador está lesionado ni suspendido por acumulación de tarjetas.", {"injured", "suspended"}),
    ("El entrenador de York, Lindsey, informa de que no hay otras preocupaciones.", set()),
    # IA-646: under «Baja: Bukayo Saka», on 30 Dec 2026
    ("Sports Mole indica que Arsenal no tiene jugadores descartados.", {"injured", "suspended"}),
    ("Al-Wasl no tiene jugadores no disponibles en FotMob al momento de la publicación.", {"injured", "suspended"}),
    ("Sports Mole indica que Fulham no tiene jugadores dudosos.", set()), ("El técnico no ha descartado a Saka para el partido.", set()),
])
def test_what_a_sentence_says_nobody_misses_by(claim: str, of: set[str]) -> None:
    assert nobody_misses(claim) == of


def test_what_another_story_of_the_team_denies_is_not_told() -> None:
    clean = row(1, NONE_OUT)
    assert told(clean) == [NONE_OUT], "an outlet, and nobody says otherwise"
    assert told(clean, OUT) == [OUT.claim] and told(clean, BANNED) == [BANNED.claim]
    rumour = row(9, OUT.claim, assertion="out", player="Miguel Puche", status="RUMOR")
    assert NONE_OUT in told(clean, rumour), "a rumour denies nobody"
    no_cards = row(1, "Arouca no tiene jugadores sancionados para este partido.")
    assert set(told(no_cards, OUT)) == {no_cards.claim, OUT.claim}, "an injured player says nothing of the suspended"
    assert told(no_cards, BANNED) == [BANNED.claim]
    other = row(1, NONE_OUT, team_id=GIL)
    assert set(told(other, OUT)) == {NONE_OUT, OUT.claim}, "of the other team"


def test_what_no_outlet_we_know_says_is_not_told() -> None:
    full = "Al Jandal tiene la nómina completa para el partido."
    for tier in ("unknown", "aggregator", "social"):
        assert told(row(1, full, tier=tier)) == told(row(1, full, tier=tier, kind="news")) == told(row(1, full, tier=tier, kind="news", player="Al Jandal")) == [], tier
        assert told(row(1, "Varios jugadores del Banbury United están lesionados.", tier=tier)) == ["Varios jugadores del Banbury United están lesionados."]
    assert told(row(1, full)) == [full]
    assert told(row(1, full, tier="unknown", status="CONFIRMED")) == [full], "two that do not copy each other"
    coach = "Neil Harris afirma que el Cambridge United tiene la nómina completa para el partido."
    assert told(row(1, coach, tier="unknown")) == [coach] and told(row(1, coach, tier="unknown"), OUT) == [OUT.claim], "what its coach says, unless it is denied"
    fit = row(1, "Miguel Puche entrenó sin problemas físicos con el grupo.", player="Miguel Puche", assertion="available", tier="unknown")
    assert told(fit) == [fit.claim], "of one player it is news"


def test_what_the_club_or_the_league_says_stays() -> None:
    arteta = "Arteta dijo que no hay otras lesiones y que espera tener a todos los jugadores disponibles."
    for tier in ("club", "competition", "official"):
        assert set(told(row(1, arteta, tier=tier, status="CONFIRMED"), OUT)) == {arteta, OUT.claim}, tier


@pytest.mark.parametrize(("claim", "says"), [
    ("Neil Harris afirma que el Cambridge United tiene una nómina completamente sana para el partido.", True),
    ("Según NNC Netralnews, el entrenador de Borneo FC no tiene problemas de lesión serios antes del partido.", True),
    ("Según el entrenador de Ajman Goran Tufegdzic en rueda de prensa, todos los jugadores están listos para el partido.", True),
    ("TipsKick indica que no hay bajas reportadas para Olympic El Qanah.", False),
    ("La fuente dice que Sukhothai no tiene problemas de lesiones ni sanciones para este partido.", False),
    ("BG Pathum United no tiene información de lesionados ni sancionados; el entrenador es Peerapong Pichitchotirat.", False),
])
def test_what_a_man_of_the_team_says(claim: str, says: bool) -> None:
    assert a_man_says(claim) is says


@pytest.mark.parametrize(("text", "outlet", "said"), [
    ("Necaxa incorporó a Salvador Reyes como defensa para el Clausura 2027.", "enjuegodeportes.com", "Necaxa incorporó a Salvador Reyes como defensa para el Clausura 2027, según enjuegodeportes.com."),
    ("Nathan Broadhead ha vuelto a la titularidad.", "YouTube", "Nathan Broadhead ha vuelto a la titularidad, según un video de YouTube."),
    ("Elliot Smith ha sido cedido al Beverley Town. Vuelve en mayo.", "Grimsby Town FC", "Elliot Smith ha sido cedido al Beverley Town, según Grimsby Town FC. Vuelve en mayo."),
    ("El St. Pauli recupera a Smith.", "Kicker", "El St. Pauli recupera a Smith, según Kicker."),
    ("Kevin Schade aparece como disponible, según Squawka.", "Squawka", None), ("Brunt podría volver al equipo titular.", "The Bolton News", None),
    ("Parkinson dijo que Josh Windass mejora de su lesión.", "YouTube", None), ("FootNews indica que Lazare regresa al grupo.", "FootNews.be", None),
])
def test_a_rumour_says_who_tells_it(text: str, outlet: str, said: str | None) -> None:
    assert as_somebody_tells(text, outlet) == (said or text)


def test_a_card_that_is_a_rumour_is_not_written_as_a_fact() -> None:
    signed = row(1, "Necaxa incorporó a Salvador Reyes como defensa para el Clausura 2027.", kind="news", tier="unknown", status="RUMOR", source_name="www.sloughexpress.co.uk",
                 claim_en="Necaxa have signed defender Salvador Reyes for Clausura 2027.")
    [card] = news.cards([signed], TEAMS)
    name = news.source_name("www.sloughexpress.co.uk")
    assert (card.claims[0].text, card.claims[0].text_en) == (f"Necaxa incorporó a Salvador Reyes como defensa para el Clausura 2027, según {name}.",
                                                             f"Necaxa have signed defender Salvador Reyes for Clausura 2027, according to {name}.")
    [probable] = news.cards([row(1, signed.claim, kind="news", status="PROBABLE")], TEAMS)
    assert probable.claims[0].text == signed.claim, "only a rumour"
