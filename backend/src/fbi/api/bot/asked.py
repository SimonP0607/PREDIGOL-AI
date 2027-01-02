"""What somebody means (UX-605): a message in their own words, with errors, without accents and with words of here, taken to the door that answers it.

THE ORDER. First whoever may be in danger or whom the game is hurting. Then a sum, which cannot be anything else. Then what is theirs - a payment, notices that do not
arrive, how they are doing -, what is asked of a team or of a league, and the help. What may be two things is asked once, with buttons. Nothing is invented: every answer is
written in ``texts`` or is the help's, and what nobody understood goes to a person with one tap.

Nothing written is kept: ``fbi.api.bot.counts`` counts what a question was about, without whose it was."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final

from fbi.api.bot import care, football, helpbook, person, plan, sums, trouble
from fbi.api.bot.texts import EN, ES
from fbi.api.bot.turn import Turn, press
from fbi.customer import bot_help as help_
from fbi.customer import bot_teams, membership
from fbi.customer.bot_say import e

MAX_ASKED: Final = 300
"""How much of a free message is looked for in the help: a question, not a letter."""
WHY: Final = re.compile(r"\b(por ?que|como|que (es|son|significa)|donde|canal|a que hora|ganad\w*|acertad\w*|why|how|what (is|are|does|time)|where|channel|won)\b")
"""A question that asks why or what is, the help answers: not the button of the same words."""
GROUP: Final = re.compile(r"\b(grupo|group|comunidad)\b")
MINE: Final = r"(membresia|suscripcion|prueba|acceso|membership|trial|access)"
TOLD: Final = r"(avisos?|notificacion\w*|alertas?|notifications?|notices?|alerts?)"
PAGE: Final = r"(pagina|app|aplicacion|predigol|web|sitio|page|site)"
STUCK: Final = r"(no (me )?(carga|abre|sirve|funciona|responde)|se (cayo|cae|queda cargando|traba)|esta (muy )?(caid[ao]|lent[ao])|(is )?(down|slow)|(not|won.?t|doesn.?t) (loading|load|work\w*|open\w*))"


def _said(*pairs: tuple[str, str]) -> tuple[tuple[str, re.Pattern[str]], ...]:
    return tuple((to, re.compile(said)) for to, said in pairs)


SAYS: Final = _said(
    ("ac.w", r"\b(alguien|otra persona|otro)\b.*\b(entr\w+|us\w+|met\w+)\b.*\b(cuenta|sesion)\b|\bme (hackearon|robaron)\b|\bhacked\b|\b(someone|somebody)\b.*\bmy account\b"),
    ("s.p", r"\b(ya )(pague|consigne|transferi)\b|\bhice (el|la|un|una) (pago|transferencia|consignacion)\b|\b(vieron|revisaron|confirmaron|llego|recibieron|aprobaron)\b.*\bpago\b|^(y )?mi pago$|"
            r"\b(estado|va|donde)\b.*\bmi pago\b|\bi (have )?(already )?paid\b|\bmy payment\b"),
    ("n.q", rf"\bno (me )?(llegan?|llego|salen?|suenan?|recibo)\b.*\b{TOLD}\b|\b{TOLD}\b.*\bno (me )?(llegan?|llego|salen?|suenan?)\b|\b(not|don.?t|never)\b.*\b(get|getting|receiv\w+)\b.*\b{TOLD}\b"),
    ("n.a", rf"\b(activar?|activo|encender|prender|prendo|poner|pongo|recibir|turn on|enable|get)\b.*\b{TOLD}\b"),
    ("t.p", rf"\b{PAGE}\b.*\b{STUCK}\b|\b{STUCK}\b.*\b{PAGE}\b|^{STUCK}( nada)?$|\bpantalla (en )?(blanco|negr[oa])\b"),
    ("m.1", r"\b(por|en) donde (empiezo|comienzo|arranco|empezar)\b|\bcomo (empiezo|comienzo|arranco)\b|\bprimeros pasos\b|\bsoy nuev[oa]\b|\b(where|how) do i (start|begin)\b|\bfirst steps\b"),
    ("v.s", r"\b(estafa\w*|fraude|scam|legit|enganos?|enganan|confiables?|de confianza)\b|\b(esto|predigol|la pagina|this)\b.*\b(serio|seria|real|legal|serious)\b|\bes (algo )?(serio|real|verdad)\b"),
    ("j.p", r"\b(como (voy|vamos|van)|puesto|puntos|me faltan?|marcadores|cierran?|tabla)\b.*\bpolla\b|\bpolla\b.*\b(como voy|puesto|puntos|me faltan?|marcadores|tabla)\b|^(la |mi |mis )?pollas?$|"
            r"\bmy pool\b|\b(standing|doing)\b.*\bpool\b"),
    ("j.r", r"^(el )?reto( de hoy| del dia)?$|\b(jugar|juego)\b.*\breto\b|\breto de hoy\b|\btoday.{0,2}s challenge\b"),
    ("j.v", r"\b(contra predigol|quien acierta mas|mis votos|my votes|against predigol)\b"),
    ("y", r"^(y )?como (voy|vamos)\b|\bcomo (van|va|quedo|quedaron)\b.*\b(mis?|lo que guarde|los que guarde)\b|\bmis (picks|parlays|selecciones)\b|\bmi parlay\b|\bhow am i doing\b|\bmy (picks|parlays?)\b"),
    ("p", r"\b(por ?q(ue)?|xq|porq)\b.*\bno (hay|salio|salieron|hubo)\b.*\bpicks?\b|\bwhy\b.*\bno picks\b"),
    ("l.5", r"\b(leer|se lee|se leen|entender|entiendo|read|understand)\b.*\bpicks?\b"),
    ("l.d", r"\b(diccionario|glosario|glossary|dictionary)\b"),
    ("l.n", r"\b(novedades|que hay de nuevo|what.?s new)\b"),
    ("l", r"\b(quiero|quisiera|ensename|como) (a )?aprend\w+\b|\bensename\b|\bdesde cero\b|\bteach me\b|\bwant to learn\b|^(aprender|learn)$"),
    ("cu.p", r"\b(hacer|tomar|tomarme|poner\w*|quiero|necesito)\b.*\b(pausa|descanso)\b|^(una )?pausa$|\btake a break\b"),
    ("cu.x", r"\bauto ?exclu\w*|\bme exclu\w+\b|\bexcluirme\b|\bself.?exclu\w*"),
    ("ac.d", r"\bmis (dispositivos|sesiones)\b|\bsesiones abiertas\b|\bdonde (esta|tengo) abierta\b|\bmy (devices|sessions)\b"),
    ("f:faq:change_email", r"\bme equivoque\b.*\bcorreo\b|\bcorreo\b.*\b(mal escrito|equivocado|que no es)\b|\bwrong e-?mail\b"),
    ("ac", r"^(mi )?(cuenta|perfil)$|^my (account|profile)$"),
    ("n", r"^(mis )?(avisos|notificaciones)$|^(my )?(notices|notifications)$"),
    ("q", r"\b(calculadora|calculator)\b|\b(calcular|calculame|cuanto (me )?pagan?|cuanto ganaria)\b.*\b(cuota|cuotas|apuesta|parlay)\b"))
"""What a reader says in many ways and is one thing. The first that fits is the one, so the narrow ones go before."""
OWN: Final = _said(
    ("p", r"\b(hay|habra|dame|cuantos|cuales|muestrame|are there|any|show me)\b.*\bpicks?\b|\bpicks? (de |del |para )?(hoy|dia|today)\b|\btoday.{0,2}s picks\b|^(los )?picks?$"),
    ("g", r"\b(mis?|my) (partidos?|equipos?|match(es)?|teams?)\b|\bpartidos?\b.*\btengo\b|\bmatches\b.*\bi have\b"),
    ("d1", r"\b(partidos?|juegos|futbol|juegan?|hay|matches|games|plays?|playing)\b.*\b(manana|tomorrow)\b"),
    ("d", r"\b(partidos?|juegos|futbol|juegan?|matches|games|plays?|playing|football)\b.*\b(hoy|today|tonight)\b|\b(hoy|today)\b.*\b(partidos?|juegos|futbol|juegan?|matches|games)\b"),
    ("s", rf"^(mi|my) {MINE}$|\bhasta cuando\b|^(?=.*\b(cuando|when)\b)(?=.*\b(vence|termina|acaba|caduca|ends?|expires?)\b)(?=.*\b{MINE}\b)"))
"""What is a button of the menu when it does not ask why or what is."""
TWICE: Final = re.compile(r"\b(pague|cobraron|consigne|transferi|paid|charged)\b.*\b(dos|2|doble|de mas|twice|double)\b|\b(devolucion|reembolso|refund)\b")
"""A trouble with money: nobody guesses, it goes to a person."""
MISTAKE: Final = re.compile(r"\b(mal|equivocad\w*|error|errad\w*|incorrect\w*|no (es|fue|era|eran|fueron|metio|marco|hizo|jugo)|wrong|incorrect|mistake)\b")
OF_A_MATCH: Final = re.compile(r"\b(gol|goles|marcador|resultado|alineacion|tarjetas?|rojas?|amarillas?|penal\w*|asistencia|minuto|arbitro|estadio|datos?|estadisticas?|goals?|score|line.?ups?|cards?|data|stats)\b")
PRICE: Final = re.compile(r"\b(cuanto (me )?(cuesta|vale|es|sale|cobran|cobra)|precios?|how much|price)\b")
WHAT_COSTS: Final = re.compile(r"\b(membresia|suscripcion|predigol|mes|mensual\w*|plan|pagina|app|membership|month\w*|subscription|cuesta|cobran?)\b")
"""What only the membership does: odds «valen» or «pagan»."""
FOOTBALL: Final = _said(
    ("scorers", r"\b(goleador\w*|maximos? artiller\w*|(top )?scorers?)\b"),
    ("table", r"\b(tabla|posiciones|clasificacion|standings|league table)\b|\b(en que puesto|que puesto|cuantos puntos)\b"),
    ("lineups", r"\b(alineacion\w*|alinean|titulares|once inicial|nomina|line.?ups?|starting (xi|eleven))\b"),
    ("out", r"\bquien(es)? (no juegan?|faltan?|se pierden?)\b|\b(bajas|lesionad[oa]s?|suspendid[oa]s?|ausentes?|ausencias|injur(ies|ed)|suspended|absen\w*|who is out|who.?s out)\b"),
    ("where", r"\b(donde|por donde|en donde|que canal|quien|where|what channel)\b.*\b(dan|veo|ver|vemos|pasan|sale|transmit\w*|televis\w*|watch|on tv|show\w*)\b|\b(canal|transmiten|televisan)\b|\btv\b"),
    ("meetings", r"\b(historial|cara a cara|entre ellos|enfrentamientos|head to head|h2h)\b|\bles ha ido\b"),
    ("form", r"\bcomo (viene|vienen|llegan?|anda|andan)\b|\b(racha|forma)\b|\bultim[oa]s (cinco|5|partidos|resultados)\b|\b(form|last (five|5|matches|results))\b"),
    ("news", r"\b(noticias?|que se dice|rumores|fichajes?|news)\b"))
"""What is asked of a team, or of a league: each one is a button of its card too."""


def asked(turn: Turn, text: str) -> None:
    """A message in the reader's own words."""
    said = text[:MAX_ASKED]
    plain, hurt = " ".join(re.split(r"[^a-z0-9'ñ/.,+$-]+", help_.fold(said))).strip(), help_.hurt(said, turn.locale)
    if hurt is not None:
        (care.crisis if hurt.kind == "crisis" else lambda t: care.hurts(t, ""))(turn)
        return
    if (account := sums.read(said)) is not None:
        sums.answer(turn, account)
        return
    if TWICE.search(plain):
        turn.door = "membership"
        person.offer_to_send(turn, text)
        return
    if MISTAKE.search(plain) and OF_A_MATCH.search(plain) and not re.search(rf"\b{TOLD}\b", plain):
        trouble.wrong(turn, text)
        return
    if (to := next((data for data, r in SAYS if r.search(plain)), None)) is not None:
        press(turn, to)
        return
    if any(football.about(turn, kind, said) for kind, r in FOOTBALL if r.search(plain)):
        return
    about = bot_teams.asked(said)
    if about is not None and football.plays(turn, about):
        return
    own = None if WHY.search(plain) else next((data for data, r in OWN if r.search(plain)), None)
    if own is not None:
        press(turn, own)
        return
    if football.only_a_league(turn, said):
        return
    if about is not None and about.sure:
        turn.door = "football"
        turn.say(turn.said("e_unknown"), [turn.key("k_see_matches", page="/matches")], [turn.key("k_person", "w"), turn.back])
        return
    if len(text) > MAX_ASKED:  # a letter, not a question of the help
        person.offer_to_send(turn, text)
        return
    if PRICE.search(plain) and membership.prices():
        if WHAT_COSTS.search(plain) or turn.reader is None:
            plan.price(turn)
        else:
            which_price(turn)
        return
    _from_the_help(turn, text, said, plain)


def which_price(turn: Turn) -> None:
    """«¿Cuánto vale?», without saying what: it is asked once."""
    turn.say(turn.said("a_which"), [turn.key("k_a_membership", "s.q")], [turn.key("k_a_odds", "q")], [turn.key("k_a_other", "h")])


def _from_the_help(turn: Turn, text: str, said: str, plain: str) -> None:
    found = help_.ask(said, turn.locale, reach=turn.t["reach"])
    if found.kind in ("greeting", "menu"):
        press(turn, "m")
    elif found.kind in ("thanks", "bye"):
        turn.say(_talk(turn, "thanks" if found.kind == "thanks" else "bye"))
    elif found.kind == "wish":
        turn.say(_talk(turn, "wish"), [turn.back])
    elif found.kind == "who":
        turn.say(turn.said("linked_what" if turn.reader else "visitor"), [turn.key("k_all", "m"), turn.key("k_person", "w")])
    elif found.kind == "crisis":
        care.crisis(turn)
    elif found.kind == "person":
        if found.tells:
            person.offer_to_send(turn, text)
        else:
            press(turn, "w")
    elif found.answers and found.answers[0].id == "faq:telegram" and GROUP.search(plain):
        press(turn, "u")
    elif found.answers and found.answers[0].id == "faq:paid":
        press(turn, "s.p")
    elif found.kind == "blocked":
        turn.door = "picks"
        turn.say(helpbook.blocked(turn), [turn.key("k_d_picks", "p"), turn.key("k_responsible", page=care.READ)])
    elif found.kind == "flow" and found.flow is not None:
        press(turn, f"k:{found.flow}:start")
    elif found.answers:
        helpbook.show(turn, found.answers[0].id, found.answers[1:])
    elif not football.only_a_name(turn, said):
        helpbook.nothing(turn, text)


def _talk(turn: Turn, kind: help_.Talk) -> str:
    return e(help_.talk(turn.locale, kind))


# ── an answer to what the bot asked ─────────────────────────────────────────

def _team_name(turn: Turn, _: str, text: str) -> None:
    turn.door = "football"
    if not football.only_a_name(turn, text) and not ((q := bot_teams.asked(text)) is not None and football.plays(turn, q)):
        turn.say(turn.said("e_unknown"), [turn.key("k_mt_find", "g.b")], [turn.back])


def _a_sum(turn: Turn, _: str, text: str) -> None:
    found = sums.read(text)
    if found is None:
        turn.door = "odds"
        turn.say(turn.said("q_not"), [turn.key("k_q_again", "q.1")], [turn.back])
    else:
        sums.answer(turn, found)


def _house(turn: Turn, _: str, text: str) -> None:
    found = sums.read(text)
    if found is None or found.stake is not None or len(found.odds) not in (2, 3):
        turn.door = "odds"
        turn.say(turn.said("q_not_keeps"), [turn.key("k_q_keeps", "q.4")], [turn.back])
    else:
        sums.answer(turn, sums.Sum("margin", found.odds))


PROMPTS: Final[tuple[tuple[str, Callable[[Turn, str, str], None]], ...]] = (
    ("mt_which", _team_name), ("mt_which_follow", _team_name), ("q_ask", _a_sum), ("q_ask_parlay", _a_sum), ("q_ask_keeps", _house),
    ("t_data", lambda turn, _, text: trouble.wrong(turn, text)), ("t_which", trouble.named))
"""What the bot asks for in its own words, and who takes the answer: Telegram quotes the question."""


def replied(turn: Turn, quoted: str, text: str) -> bool:
    """Whether a message answers something the bot had asked, and it was taken."""
    hurt = help_.hurt(text[:MAX_ASKED], turn.locale)
    if hurt is not None and (turn.reader is None or not turn.reader.super_admin):
        return False  # whoever may be in danger is answered that, whatever was asked
    for name, takes in PROMPTS:
        if any(quoted.startswith(t[name]) for t in (ES, EN)):
            takes(turn, quoted, text)
            return True
    return person.replied(turn, quoted, text)
