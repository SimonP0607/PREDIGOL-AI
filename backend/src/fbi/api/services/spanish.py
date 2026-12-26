"""Whether a sentence PrediGol stored reads as Spanish (IA-570, pure: no model, no database).

WHY A MODULE OF ITS OWN. A piece of news of the web is stored with one sentence, written by the reader of the pages. Most of the time it is
Spanish; when the page is Italian, Greek or Turkish the reader answers in the page's language, and that sentence is never sent
(``fbi.api.services.news.own_summary``). The first filter (UX, October) asked for two common Spanish words and one that no neighbour uses,
from a list of forty: measured in production on 26 Dec 2026 over the 2,677 facts written since the 25th, it kept back 382, and 351 of them
were plain Spanish - «Jugador Uno sigue lesionado», «La fuente lista a Jugador Dos como duda» - so the reader got the card without its
detail. And it let through 66 sentences of 14 days that were Portuguese («... está suspenso para o jogo, segundo ...»): «está» counted as
a word only Spanish has.

THE RULE. Words are read as written: the first word of the sentence and every word in lower case (a name never decides it either way), without
web addresses (``liga.com.au`` is not a Portuguese «com») nor a parenthesis in another script (a player's own spelling of his name). Then:

* at least two common Spanish words (``SPANISH``), and at least twice as many as words of another language;
* a word of another language is one of ``OTHER``, one with a letter Spanish does not have («lesão», «è», «vraća»), or an «e» for «and» where
  Spanish writes «y» («lesionado e fora»);
* and one word its neighbours do not write (``SPANISH_ONLY``); or one only Portuguese shares (``ALSO_PORTUGUESE``: «está», «será») in a
  sentence without a single foreign word; or a sentence whose every word is Spanish: «Jugador Uno aparece como lesionado» is also
  Portuguese, letter by letter, and it is Spanish all the same.

Measured with the same 15,766 facts of 14 days: 2,645 of the 2,677 since the 25th read as Spanish (98.8 %; 85.7 % before), and the 367 pieces
of news among them, all; of the 32 that do not, 26 are Italian. In the 14 days it shows 992 sentences more and stops showing 70, 66 of them
Portuguese.
"""

from __future__ import annotations

import re
from typing import Final


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


SPANISH_ONLY: Final = _words("""
    el los las y según segun lesión están serán jugará jugara jugarán alineación también aunque partido partidos baja bajas
    entrenador entrenadora convocatoria estara estarán podría podria podrían podrá podrán fuera tiene tienen tuvo sigue siguen siga
    seguirá seguirán seguía dijo jugó jugar juegue juega jugador jugadora jugadores jugadoras rodilla fecha fechas sanción sanciones
    suspendido suspendida suspendidos suspensión sancionado sancionada volver volverá vuelve vuelva vuelto volvió vuelta regreso regresa
    regresó regresará regresado tobillo portero portera porteros portería fue fueron puede pueden pudo plantilla hay entrenamiento
    entrenamientos entrenó entrena muslo aún hasta sin tarjeta tarjetas molestia molestias amarilla amarillas roja confirmó confirmación
    banquillo enfermedad enfermo enferma debería deberá gemelo sufrió sufre expulsión enfermería dudoso dudosa duda dudas centrocampista
    mediocampo mediocampista mediapunta delantero delantera delanteros fichado fichó fichaje cedido cesión hombro cadera pantorrilla
    espalda ingle muñeca isquiotibial isquiotibiales aductor más tras junto perderse perdió recuperarse recuperado recuperó
    probablemente posible sería había han debe queda contará siendo previsión predicción predicho prevé dicho artículo izquierdo derecho
    izquierda derecha todavía mañana hoy ayer año meses días enero febrero marzo abril mayo junio julio agosto septiembre octubre
    noviembre diciembre último última momento afronta larga lesionó lesionarse seguro mientras clavícula goles victoria derrota sustituya
    puesto hacia desconocido
    """)
"""Spanish words that Portuguese, Italian, Catalan, French or English do not write that way: one of them settles the doubt."""
ALSO_PORTUGUESE: Final = _words("está será estará")
"""The ones Portuguese writes just the same: they settle it only when nothing else in the sentence is foreign."""

SPANISH: Final = SPANISH_ONLY | ALSO_PORTUGUESE | _words("""
    la del de en es una un que por para con se su sus al lo este esta sobre desde como pero ya porque cuando donde ante titular titulares
    equipo fuente indica informa estar sido ser hace casi no ni o a entre contra lista figura aparece aparecen lesionado lesionada lesionados
    lesion alineacion tambien probable probables once previa vista cita menciona ausente ausentes ausencia ausencias disponible disponibles
    disponibilidad confirma confirmado confirmada incluye incluido incluida semana semanas ligamento ligamentos cruzado sábado domingo lunes
    martes miércoles jueves viernes problema problemas técnico técnica temporada defensa lateral central recuperación rehabilitación espera
    esperan esperado golpe perderá pierde perder anterior previsto prevista forma física continúa suplente suplentes fractura fracturó
    fracturado muscular son largo duración liga jornada tiempo grupo tres dos cuatro cinco seis tarde local visitante inicial oficial parte
    dice estado lugar recientemente opción primera primer segunda segundo expulsado busca publica final signo interrogación impedimento solo
    autor notables acerca poco punta posición
    """)
"""Common words of a Spanish sentence about who plays: two of them, at least."""

OTHER: Final = _words("""
    the is are and of to will has have with for from his he be was not that this after at by on in out injured injury doubt doubtful expected
    miss missing ruled remains but would could should against return returns returned suspended available starting start team player match game
    since still been who their its
    nao uma com em os do da ele foi pelo pela ao aos jogo jogos após fora mas já ainda equipa jogador jogadores treinador seu sua sofreu
    lesionou desfalque desfalca dúvida provável pode sem até mais suspenso expulso cartão amarelo vermelho segue num numa isso sendo
    indisponível afastado baixa diz pois um relvados quinto na feito baliza perto
    il di che non gli dello della delle degli sono per nel nella nelle negli alla alle allo dei anche tra fra ma ed dal dalla dopo ancora
    contro secondo partita gara infortunio infortunato infortunati indisponibile indisponibili indicato indicata assente assenti titolare
    titolari formazione formazioni convocato convocati convocazioni squalificato squalificati squalifica probabile probabili dubbio
    disponibile disponibili fuori panchina rientro rientra recupero recuperato ballottaggio riporta riportato elenca risulta dovrebbe
    potrebbe deve giocare allenatore calciatore difensore attaccante centrocampo coscia ginocchio caviglia lesione giornata squadra
    le les des est une pas du au aux avec selon pour sur qui dans blessure absent absents forfait titulaire contre match sera sa ne et
    indique joueur joueurs suspendu incertain retour
    der die das und ist nicht mit von het een van niet op zijn ook laut fehlt fehlen wegen steht verletzt verletzung nennt als im einer eines
    nach auf zu zur zum sich noch spiel gegen wird wurde wieder am vom aus bei trainer kader opstelling volgens met er meldt wordt tegen
    wedstrijd geblesseerd nog bij heeft aan geen afwezig maar deze dit dat voor worden zou bron
    ve bir ile icin olarak sakat nedeniyle yer oyuncu
    amb els pel seva lesionat
    nije zbog navodi bi din pentru accidentat nie z jest kontuzja przez ikke og ude med skadet av inte som til fra kamp
    """)
"""Words of the languages PrediGol reads that a Spanish sentence does not have."""

LETTERS: Final = frozenset("abcdefghijklmnopqrstuvwxyzáéíóúüñ")
"""The letters of a Spanish word. «não», «è», «für» and «kadroyu» with its own letters say another language by themselves."""
WORD: Final = re.compile(r"[^\W\d_]+")
SITE: Final = re.compile(r"\b[\w-]+(?:\.[a-z]{2,})+\b", re.I)
PAREN: Final = re.compile(r"\([^)]*\)")
LATIN_END: Final = 0x24F


def _another_script(text: str) -> bool:
    return any(ord(c) > LATIN_END and c.isalpha() for c in text)


def _read(text: str) -> list[tuple[str, str]]:
    """The words that say which language it is, each with the one after it: the first one and every one written in lower case."""
    bare = PAREN.sub(lambda m: " " if _another_script(m.group()) else m.group(), SITE.sub(" ", text))
    found = WORD.findall(bare)
    return [(w.lower(), found[i + 1].lower() if i + 1 < len(found) else "") for i, w in enumerate(found) if i == 0 or w == w.lower()]


def _foreign(word: str, following: str, *, first: bool) -> bool:
    if word in OTHER:
        return True
    if not first and any(c not in LETTERS for c in word):
        return True
    return word == "e" and not following.startswith(("i", "í", "hi", "hí"))


def reads_as_spanish(text: str) -> bool:
    """Whether a sentence reads as Spanish (pure): the rule of the module's docstring."""
    words = _read(text)
    spanish = sum(w in SPANISH for w, _ in words)
    foreign = sum(_foreign(w, after, first=i == 0) for i, (w, after) in enumerate(words))
    if spanish < 2 or spanish < 2 * foreign:
        return False
    if any(w in SPANISH_ONLY for w, _ in words) or all(w in SPANISH for w, _ in words[1:]):
        return True
    return foreign == 0 and any(w in ALSO_PORTUGUESE for w, _ in words)


__all__ = ["ALSO_PORTUGUESE", "OTHER", "SPANISH", "SPANISH_ONLY", "reads_as_spanish"]
