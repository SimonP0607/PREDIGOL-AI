"""IA-657: with the official squads in, a statement leaves the news of its match when they have answered it, and only then. The sentences are taken from the ones our reader
of the news wrote for the matches of 27 to 30 Dec 2026, with one man in all the ones that need a name."""

from __future__ import annotations

import pytest

from fbi.ai import absence_word as aw
from fbi.ai import statement_word as sw

STILL_TO_BE_SEEN = (
    "Iraola explicó que es más difícil con Gravenberch y Van Dijk, aunque no sabe con certeza su situación para el partido contra el Villa.",
    "Iraola dijo que es imposible saber qué jugadores estarán disponibles tras una semana muy difícil.",
    "Iraola reconoció que sigue sin estar claro si Van Dijk estará disponible en Villa Park.",
    "Lampard explicó que Jack Rudoni sigue con dolor en el hombro y que el equipo evaluará durante 24 horas si está en condiciones de jugar.",
    "Jaissle dijo que Thiaw sufrió un corte profundo y que se verá en una prueba de aptitud física antes del partido.",
    "De Zerbi dijo que tomará la decisión final sobre el once tras las pruebas físicas del día del partido.",
    "Alonso dijo que no había novedades sobre la forma física de Joao Pedro.",
    "Eustace dijo que Ryan Hedges podría descansar contra el Sheffield United tras una lesión de isquiotibiales.",
    "Le Bris dijo que Wilson Isidor debería estar listo para empezar el partido contra el Manchester United.",
    "Maresca no descarta dejar a Donnarumma fuera del once del Manchester City.",
    "Longwell dijo que el equipo valorará si cambia de portero en Ibrox.",
    "Schumacher dijo que Dalby probablemente estará en la convocatoria para el partido en Middlesbrough.")
TOLD_AS_OUT = (
    "Alonso confirmó que Marco Palestra sufrió una nueva lesión y estará varias semanas fuera de los terrenos de juego.",
    "Alonso dijo que Marco Palestra se perderá unas semanas por una lesión sufrida la semana pasada.",
    "Moyes afirmó que el Everton no contará con Palestra ante el Manchester City, al ser cedido por su club matriz.",
    "Alonso dijo que Marco Palestra no estará disponible para el partido en Ipswich, aunque probablemente regresará en el nuevo año.",
    "Frick dijo que Marco Palestra estará fuera hasta marzo.",
    "Lee Riley dijo que no espera que Palestra regrese en los próximos siete a diez días.",
    "Aluko dijo que Palestra todavía no se ha reincorporado al grupo.",
    "Emery dijo que no podrá contar con Palestra.")
TOLD_AS_BACK = (
    "Marco Silva confirmó que Palestra está recuperado y apto para volver a las opciones del Benfica.",
    "Eustace dijo que Palestra estará disponible para el partido contra el Sheffield United.",
    "De Zerbi confirmó que Palestra volverá a la convocatoria del Tottenham.",
    "Aluko dijo que Palestra vuelve a entrenar a fondo con el equipo.",
    "Griffiths dijo que el regreso de Palestra es un gran refuerzo.")
OF_NOBODY_S_PLACE = (  # each of them left the page until now, for one word of who plays
    "Pochettino afirma que Rashford puede ser decisivo para salvar al Manchester United del descenso, y descarta que el jugador deje el club en enero.",
    "Pochettino admitió que la polémica por la sanción a Folarin Balogun perjudicó a Estados Unidos en el Mundial 2026.",
    "Farioli dijo que Samu aparece con frecuencia en los titulares y que el club quiere mantener cerradas ciertas posiciones en el mercado.",
    "Ricardo Silva afirmó que no hay titulares intocables en el equipo.",
    "Roni Levy dijo que su equipo ha mejorado mucho y que cuenta con una plantilla amplia en la que confía.",
    "Haveron aseguró que las lesiones y sanciones complican la temporada, aunque es lo mismo para todos los equipos.",
    "Drury reconoció que, con tantas bajas, el equipo tuvo que tomar decisiones sobre algunos jugadores en verano.",
    "Aluko dijo que Exequiel Palacios y Darnell Furlong progresan bien de sus lesiones.",
    "Iraola explicó que varios jugadores no entrenaron durante la semana.",
    "Jose Gomes aseguró que su equipo está listo para el partido pese al poco tiempo de preparación.",
    "Lampard elogió al Brentford y espera un partido difícil.")


@pytest.mark.parametrize(("claims", "said"), [(STILL_TO_BE_SEEN, "pending"), (TOLD_AS_OUT, "out"), (TOLD_AS_BACK, "back"), (OF_NOBODY_S_PLACE, None)])
def test_what_a_statement_says_of_who_plays(claims: tuple[str, ...], said: sw.Said | None) -> None:
    assert [(c, sw.of(c)) for c in claims] == [(c, said) for c in claims]


def squads(*names: str) -> aw.Known:
    """The two squads of a match, whole, with these surnames in the away one."""
    return aw.Known(squad={"home": frozenset(range(100, 120)), "away": frozenset(range(200, 220))}, called={"home": frozenset({"enciso"}), "away": frozenset(names)})


def test_the_squad_answers_what_was_to_be_seen_and_what_it_denies() -> None:
    without, with_him = squads("cucurella", "caicedo"), squads("cucurella", "palestra")
    assert all(aw.answered(c, "away", known=without) for c in STILL_TO_BE_SEEN)
    assert not any(aw.answered(c, "away", known=without) for c in TOLD_AS_OUT), "he is not in it: that he is out for weeks is as true as before"
    assert all(aw.answered(c, "away", known=with_him) for c in TOLD_AS_OUT), "he is in it"
    assert all(aw.answered(c, "away", known=without) for c in TOLD_AS_BACK), "nobody of the squad is told as back"
    assert not any(aw.answered(c, "away", known=with_him) for c in TOLD_AS_BACK)
    assert not any(aw.answered(c, "away", known=k) for c in OF_NOBODY_S_PLACE for k in (without, with_him))


def test_before_the_squads_nothing_is_answered() -> None:
    short = aw.Known(squad={"away": frozenset({1, 2})}, called={"away": frozenset({"palestra"})})
    for claim in (*STILL_TO_BE_SEEN, *TOLD_AS_OUT, *TOLD_AS_BACK):
        assert not any(aw.answered(claim, side, known=k) for side in ("away", None) for k in (aw.Known(), short))
