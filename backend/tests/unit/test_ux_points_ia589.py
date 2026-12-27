"""IA-589: what UX saw reading the chronicles of 24-dic-2026 as a reader (points 3, 5, 7 and 8 of its list). Pure: no database, no model."""

from __future__ import annotations

from typing import Any

import pytest

from fbi.api.services import reading as reading_service
from fbi.api.services import story, told_once
from fbi.narrative import basic
from fbi.narrative import job as un

from .test_basic_narrative import FACTS, LIV, MU, F
from .test_basic_voice_ia548 import told as basic_told
from .test_outlook_ia546 import seen
from .test_table_moves_ia354 import AWAY, HOME, SECOND, TOP, content, league
from .test_user_narrative import inp

# ── 3: the scorer who is out ────────────────────────────────────────────────────────────────────────────────────────

def _absent(i: int, player: str, reason: str | None, *, status: str = "out", key: bool | None = None) -> Any:
    return F(f"P:absences.home.{i}", "home", "absence", side="home", team=MU, player=player, reason=reason, status=status, kind="injury", key=key)


def _scorer(player: str, goals: int, matches: int = 8) -> Any:
    return F("P:dossier.players.home", "home", "top_scorer", side="home", team=MU, player=player, goals=goals, minutes=600, matches=matches)


def _home(*facts: Any, lang: str = "es") -> list[dict[str, Any]]:
    rest = tuple(f for f in FACTS if f.code not in ("absence", "top_scorer"))
    return next(sec for sec in basic_told((*rest, *facts))[lang] if sec["key"] == "home")["sentences"]


@pytest.fixture
def voice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(reading_service.VOICE_SWITCH, "on")


def test_a_scorer_who_is_out_is_told_once_and_never_as_if_he_played(voice: None) -> None:
    """«No cuenta con O. McBurnie (por una lesión de pierna)… O. McBurnie ha marcado 7 goles en 8 partidos recientes.» (Leeds, 24-dic-2026)."""
    alone = _home(_absent(1, "O. McBurnie", "Leg Injury"), _scorer("O. McBurnie", 7))
    his = [s for s in alone if "McBurnie" in s["text"]]
    assert [s["text"] for s in his] == ["Le falta O. McBurnie, que ha marcado 7 goles en 8 partidos recientes, baja por una lesión de pierna."]
    assert his[0]["refs"] == ["P:absences.home.1", "P:dossier.players.home"]
    en = [s["text"] for s in _home(_absent(1, "O. McBurnie", "Leg Injury"), _scorer("O. McBurnie", 7), lang="en") if "McBurnie" in s["text"]]
    assert en == ["It is without O. McBurnie, who has scored 7 goals in 8 recent matches, out with a leg injury."]
    # he comes first of the ones who are out, with his goals beside his cause; a reason that names none leaves the goals alone
    several = [s["text"] for s in _home(_absent(1, "J. King", "Ankle Injury", key=True), _absent(2, "O. Bobb", None), _absent(3, "O. McBurnie", "Leg Injury"),
                                        _scorer("O. McBurnie", 7)) if "McBurnie" in s["text"]]
    assert several == ["No cuenta con O. McBurnie (7 goles en 8 partidos recientes; por una lesión de pierna), J. King (por una lesión de tobillo) ni O. Bobb."]
    bare = [s["text"] for s in _home(_absent(1, "O. McBurnie", "Inactive"), _scorer("O. McBurnie", 7)) if "McBurnie" in s["text"]]
    assert bare == ["Le falta O. McBurnie, que ha marcado 7 goles en 8 partidos recientes."]


def test_a_scorer_who_plays_or_is_a_doubt_or_has_two_goals_is_told_as_before(voice: None) -> None:
    plays = [s["text"] for s in _home(_absent(1, "J. King", "Ankle Injury"), _scorer("O. McBurnie", 7))]
    assert "O. McBurnie ha marcado 7 goles en 8 partidos recientes." in plays and "No cuenta con J. King, baja por una lesión de tobillo." in plays
    doubt = [s["text"] for s in _home(_absent(1, "O. McBurnie", "Leg Injury", status="doubt"), _scorer("O. McBurnie", 7))]
    assert "O. McBurnie ha marcado 7 goles en 8 partidos recientes." in doubt and not any("Le falta" in t for t in doubt)
    few = [s["text"] for s in _home(_absent(1, "O. McBurnie", "Leg Injury"), _scorer("O. McBurnie", 2))]
    assert "No cuenta con O. McBurnie, baja por una lesión de pierna." in few and not any("goles en" in t and "McBurnie" in t for t in few)
    # the plain words of before the voice say it the same way
    facts = (_absent(1, "O. McBurnie", "Leg Injury"), _scorer("O. McBurnie", 7))
    out, scores = basic._out(MU, facts), basic._scorer(facts)
    assert out is not None and out[0] == f"{MU} no cuenta con O. McBurnie (7 goles en 8 partidos recientes)." and scores is None
    assert out[1] == f"{MU} is without O. McBurnie (7 goals in 8 recent matches)." and out[2] == ["P:absences.home.1", "P:dossier.players.home"]


# ── 7: a side with half of its matches won points nowhere ───────────────────────────────────────────────────────────

def _first(home: tuple[int, int], away: tuple[int, int], result: str = "home", lang: str = "es") -> dict[str, Any]:
    rest = tuple(f for f in FACTS if f.code != "form")
    forms = (F("P:form.home", "home", "form", side="home", team=MU, n=home[1], wins=home[0], draws=0, losses=home[1] - home[0]),
             F("P:form.away", "away", "form", side="away", team=LIV, n=away[1], wins=away[0], draws=0, losses=away[1] - away[0]))
    out = un.outlook_told(inp(forecast=seen(result=(result, 0.57)), facts=(*rest, *forms), fixture_id=6))
    assert out is not None
    return dict(out[lang][0])


def test_the_moment_of_a_side_that_has_won_half_of_its_matches_is_not_told(monkeypatch: pytest.MonkeyPatch) -> None:
    """«El momento de los dos equipos va en esa dirección: Rangers ha ganado sus últimos 6 partidos y Kilmarnock ha ganado 3 de sus últimos 6.»"""
    monkeypatch.setenv(reading_service.OUTLOOK_SWITCH, "on")
    assert _first((6, 6), (3, 6))["text"].endswith(f" El momento de {MU} va en esa dirección: ha ganado sus últimos 6 partidos.")
    assert _first((6, 6), (3, 6))["refs"][-1] == "P:form.home" and "P:form.away" not in _first((6, 6), (3, 6))["refs"], "only what is told is cited"
    assert _first((3, 6), (0, 6))["text"].endswith(f" El momento de {LIV} va en esa dirección: no ha ganado ninguno de sus últimos 6 partidos.")
    assert _first((3, 6), (6, 6))["text"].endswith(f" El momento de {LIV} dice otra cosa: ha ganado sus últimos 6 partidos.")
    assert _first((0, 6), (3, 6))["text"].endswith(f" El momento de {MU} dice otra cosa: no ha ganado ninguno de sus últimos 6 partidos.")
    assert _first((6, 6), (3, 6), lang="en")["text"].endswith(f" The moment of {MU} points the same way: it has won its last 6 matches.")
    assert _first((3, 6), (6, 6), lang="en")["text"].endswith(f" The moment of {LIV} says otherwise: it has won its last 6 matches.")
    assert "El momento de los dos equipos va en esa dirección" in _first((5, 6), (2, 6))["text"], "both point: both are told"
    assert "El momento" not in _first((5, 6), (3, 6))["text"], "a third of the matches apart: nobody's moment, as before"


# ── 8: the table is not told twice ──────────────────────────────────────────────────────────────────────────────────

LINE = [30, 28, 27, 20, 19, 18, 17, 12, 11, 5]


def _lead(c: dict[str, Any], lang: str = "es") -> list[str]:
    return [x["text"] for x in un.code_told(inp(home=HOME, away=AWAY, facts=story.story_facts(c, [], []).facts))[lang]]


def test_two_sides_on_a_line_are_not_told_again_where_each_one_is() -> None:
    """«Leeds, en plazas internacionales, tiene 2 puntos más que Aston Villa, que está fuera de ellas.», right after the place of each (24-dic-2026)."""
    europe = _lead(content(league([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], TOP), 3, 4))
    assert europe[:2] == [f"{HOME} es 3.º, en plazas internacionales.", f"{AWAY} es 4.º en la tabla, a 2 puntos de las plazas internacionales."]
    assert not any("puntos más que" in x or "los separan" in x for x in europe), "its distance to the line is the one between the two"
    level = _lead(content(league([30, 28, 27, 20, 19, 18, 17, 11, 11, 5], TOP), 9, 8))
    assert any("igualado a puntos con la zona de descenso" in x for x in level) and not any("están igualados a puntos" in x for x in level)


def test_the_points_between_the_two_are_told_when_nothing_has_said_them() -> None:
    apart = content(league([30, 28, 27, 25, 19, 18, 17, 12, 11, 5], TOP), 2, 4)  # the 4th is two points off the 3rd, and three off the 2nd
    assert _lead(apart)[-1] == "A los dos equipos los separan 3 puntos." and _lead(apart, "en")[-1] == "3 points separate the two sides."
    inside = content(league(LINE, TOP), 2, 3)
    assert _lead(inside)[-1] == "A los dos equipos los separa 1 punto." and _lead(inside, "en")[-1] == "1 point separates the two sides."
    tied = content(league([30, 28, 27, 20, 19, 18, 17, 12, 7, 7], TOP), 9, 10)
    assert _lead(tied)[-1] == "Los dos equipos están igualados a puntos."


def test_direct_rivals_and_a_place_that_is_not_told_keep_the_whole_sentence() -> None:
    direct = _lead(content(league([30, 28, 27, 20, 19, 18, 13, 12, 11, 5], TOP), 7, 8))
    assert direct[-1] == f"{HOME} y {AWAY} son rivales directos por la permanencia: los separa 1 punto."
    alone = un.rivals_told(inp(home=HOME, away=AWAY, facts=tuple(story.rival_facts(content(league(LINE, TOP), 8, 9)))))
    assert alone is not None and alone["es"]["text"] == f"{HOME} tiene 1 punto más que {AWAY}, que está en zona de descenso."
    second = story.story_facts(content(league([30, 28, 27, 26, 24, 18, 17, 12, 11, 5], SECOND), 5, 4), [], []).facts
    out = un.rivals_told(inp(home=HOME, away=AWAY, facts=tuple(f for f in second if not (f.code == story.RANK_CODE and f.params.get("side") == "home"))))
    assert out is not None and out["es"]["text"] == f"{AWAY}, en zona de ascenso, tiene 2 puntos más que {HOME}, que está fuera de ella."


def test_the_names_of_a_sentence() -> None:
    def said(text: str) -> list[tuple[str | None, str]]:
        return [(n.initial, " ".join(n.words)) for n in told_once.names(text)]

    assert said("C. Norgaard y Virgil van Dijk son baja; Al-Nassr. Zubimendi es duda. Las bajas de O. Deman de momento.") == [
        ("c", "norgaard"), (None, "virgil dijk"), (None, "al-nassr"), (None, "zubimendi"), ("o", "deman")]
    assert said("Según el club, Tonali y Van Hecke están disponibles, y E. Le Fee no.") == [(None, "tonali"), (None, "van hecke"), ("e", "le fee")]
    first = {x: told_once.names(x)[0] for x in ("R. Walsh", "Reggie Walsh", "Walsh", "T. Walsh", "Reggie Jackson", "Andre Onana", "Onana")}
    assert first["R. Walsh"].same(first["Reggie Walsh"]) and first["Walsh"].same(first["T. Walsh"]) and first["Onana"].same(first["Andre Onana"])
    assert not first["T. Walsh"].same(first["Reggie Walsh"]) and not first["Reggie Jackson"].same(first["Reggie Walsh"])


# ── 5: an absence is told once ──────────────────────────────────────────────────────────────────────────────────────

def _chronicle(side: str, *risks: str, code: str | None = None) -> tuple[list[Any], list[Any]]:
    def body(lang: str) -> list[Any]:
        said = [{"text": x if lang == "es" else f"EN {i}", "refs": ["E:1"]} for i, x in enumerate(risks)]
        said += [] if code is None else [{"text": code if lang == "es" else "EN code", "refs": ["P:missing"], "by": "code"}]
        return [{"key": "summary", "sentences": []}, {"key": "home", "sentences": [{"text": side, "refs": ["E:2"]}]}, {"key": "risks", "sentences": said}]
    return body("es"), body("en")


def _risks(es: list[Any], en: list[Any], *known: str) -> tuple[list[str], list[str]]:
    a, b = told_once.told_once(es, en, known)
    return tuple([s["text"] for x in body if x["key"] == "risks" for s in x["sentences"]] for body in (a, b))  # type: ignore[return-value]


@pytest.mark.parametrize(("side", "risk"), [
    ("Según Bülten61 y A Spor, Andre Onana y Mohamed Salah no vestirán la camiseta por estar de permiso.",
     "Un rumor sin confirmar señala que Andre Onana y Mohamed Salah han abandonado la concentración con permiso y no jugarán."),
    ("J. Garner se pierde el partido por suspensión, y R. Walsh figura como baja.",
     "Reggie Walsh figura como duda por una lesión de pantorrilla tras perderse cuatro partidos, según una fuente."),
    ("Robin Koch está de baja por una lesión de muslo, y Højlund es duda por una lesión de tobillo.",
     "Robin Koch está de baja en el Frankfurt, y Højlund es duda por una lesión de tobillo."),
    ("Will Lankshear está de baja por una herida.",
     "La baja de Will Lankshear es una información probable según The Northern Echo y no está confirmada por todas las fuentes."),
])
def test_a_risk_that_only_tells_again_who_is_out_goes_in_both_languages(side: str, risk: str) -> None:
    es, en = _chronicle(side, risk, "No hay alineaciones confirmadas.")
    assert _risks(es, en, "Eintracht Frankfurt") == (["No hay alineaciones confirmadas."], ["EN 1"])
    assert es[2]["sentences"][0]["text"] == risk, "what is stored is not touched"


@pytest.mark.parametrize(("side", "risk", "why"), [
    ("Bukayo Saka está de baja, según el Bournemouth Echo.", "Zubimendi es duda por lesión de muslo, aunque el Bournemouth Echo lo da disponible.", "another player"),
    ("M. Adopo suma 2 goles en 10 partidos recientes, y Kofler está fuera por lesión.", "M. Adopo es duda por un golpe.", "his goals were told, not his absence"),
    ("S. Dembélé y J. Currie están de baja.", "Un informe indica que Jack Currie podría volver tras un problema ocular.", "he may be back"),
    ("King y Bobb están fuera por lesión.", "Fulham lleva ocho partidos sin ganar y llega con dos ausencias clave, King y Bobb.", "a run too"),
    ("A. Hadj Moussa está de baja.", "Las alineaciones probables no están confirmadas, y las informaciones sobre Hadj Moussa difieren.", "the line-ups"),
    ("Mike Kleijn figura en la sección de bajas.", "Según Foot Mercato, las bajas de Kleijn y Everink aún son probables.", "one of the two had not been told"),
    ("El equipo llega bien.", "Varios jugadores están de baja en los dos equipos.", "names nobody"),
])
def test_a_risk_that_tells_anything_more_stays(side: str, risk: str, why: str) -> None:
    es, en = _chronicle(side, risk)
    assert _risks(es, en, "Fulham") == ([risk], ["EN 0"]), why


def test_the_codes_own_risks_stay_and_a_paragraph_with_nothing_left_goes() -> None:
    side, again = "O. Deman está de baja por una lesión en el pie.", "El Werder Bremen tiene a O. Deman de baja por una lesión en el pie, un jugador clave."
    es, en = _chronicle(side, again, code="De este partido PrediGol no tiene estadísticas: O. Deman es baja.")
    assert _risks(es, en, "Werder Bremen") == (["De este partido PrediGol no tiene estadísticas: O. Deman es baja."], ["EN code"])
    es, en = _chronicle(side, again)
    a, b = told_once.told_once(es, en, ["Werder Bremen"])
    assert [x["key"] for x in a] == [x["key"] for x in b] == ["summary", "home"]
    uneven = [*en[:2], {"key": "risks", "sentences": []}]
    assert told_once.told_once(es, uneven, ["Werder Bremen"]) == (es, uneven), "two languages that do not say the same are left alone"
    assert told_once.told_once([], []) == ([], []) and told_once.VERSION == "told-once-v1"
