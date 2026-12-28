"""IA-627: a news that says nobody of a team is missing is shown when the club says it, or an outlet does and nobody denies it. On the front page of Noticias, 28 Dec
2026: «Previsión sin lesiones ni sanciones en el Arouca» under its three absences, and «Rumor · Al Jandal tiene su nómina completa» from a site of forecasts.
Pure: the sentences (``fbi.ai.claim_text.nobody_misses``) and the cards (``fbi.api.services.news``). The sentences are the server's own."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from fbi.ai.claim_text import nobody_misses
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
    ("El entrenador de York, Lindsey, informa de que no hay otras preocupaciones.", set()),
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
        assert told(row(1, full, tier=tier)) == [], tier
        assert told(row(1, "Varios jugadores del Banbury United están lesionados.", tier=tier)) == ["Varios jugadores del Banbury United están lesionados."]
    assert told(row(1, full)) == [full]
    assert told(row(1, full, tier="unknown", status="CONFIRMED")) == [full], "two that do not copy each other"


def test_what_the_club_or_the_league_says_stays() -> None:
    arteta = "Arteta dijo que no hay otras lesiones y que espera tener a todos los jugadores disponibles."
    for tier in ("club", "competition", "official"):
        assert set(told(row(1, arteta, tier=tier, status="CONFIRMED"), OUT)) == {arteta, OUT.claim}, tier
