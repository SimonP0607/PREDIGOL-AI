"""What PrediGol writes in its group in Telegram (UX-538): in Spanish, the group's language, and to many people at once («ustedes»). What it says to one of them goes
to their private chat and is in ``bot_texts``. Never a pick's selection, a price nor a probability: those are in the page."""

from __future__ import annotations

from typing import Final

GENERAL: Final = "Charla"
"""The general topic, which every group has: it is only renamed."""
TOPICS: Final[dict[str, tuple[str, str]]] = {
    "news": ("Anuncios", "📣"),
    "today": ("Partidos de hoy", "⚽️"),
    "challenge": ("El reto del día", "🔎"),
    "help": ("Ayuda", "❓"),
}
"""The other four, with the emoji of their icon (one of those Telegram has for topics; without it, a coloured one)."""
CLOSED: Final = ("news", "today")
"""Where only PrediGol writes. A vote takes votes there all the same."""
ABOUT: Final = "Para hablar de fútbol entre quienes tienen la membresía activa de PrediGol. Solo mayores de 18 años."

RULES: Final = """<b>Este es el grupo de PrediGol</b>
Para hablar de fútbol entre quienes tienen la membresía activa.

<b>Dónde va cada cosa</b>
⚽️ <b>Partidos de hoy:</b> qué se juega y la votación del día.
💬 <b>Charla:</b> lo que quieran.
🔎 <b>El reto del día:</b> cuenten en cuántos lo sacaron, pero no quién es.
❓ <b>Ayuda:</b> pregunten y el bot responde. Lo de su cuenta, en privado.

<b>Tres reglas</b>
1. Respeto.
2. Nada de enlaces, teléfonos ni promociones.
3. Solo mayores de 18 años.

Si un mensaje no debería estar, respóndanle con /reportar.

Los picks no se publican aquí: están en la página. Y nadie de PrediGol les pide dinero ni contraseñas por Telegram."""
K_BOT: Final = "Escribirle al bot"

TODAY: Final = "<b>Hoy juegan</b> · {day} · hora de Colombia"
MORE: Final = "Y {n} más en PrediGol."
MORE_1: Final = "Y 1 más en PrediGol."
YESTERDAY: Final = "<b>La votación de ayer:</b> {home} {home_goals}\u2013{away_goals} {away}. {hits}"
HITS_PERCENT: Final = "Acertó el {n} % de ustedes."
HITS: Final = "Acertaron {n} de {total}."
HITS_1: Final = "Acertó 1 de {total}."
HITS_0: Final = "Nadie lo vio venir."
K_MATCHES: Final = "Ver los partidos"
RESPONSIBLE: Final = ("PrediGol es una plataforma de análisis: no garantiza resultados ni beneficios, no es una casa de apuestas ni recibe dinero de apuestas. "
                      "Solo +18. Juega con responsabilidad.")
"""The line at the foot of every page (``common.disclaimer`` of the web), word by word: on Fridays, before the days with most matches."""
VOTE: Final = "¿Quién gana? {home} \u2013 {away}, {at}"
DRAW: Final = "Empate"
CHALLENGE: Final = "<b>El reto de hoy ya está</b>\nUn jugador escondido, sus pistas y cinco intentos. Cuenten en cuántos lo sacaron, pero no quién es."
K_CHALLENGE: Final = "Jugar"
WELCOME_1: Final = "Hoy llegó una persona al grupo. ¡Te damos la bienvenida! 👋 Cuéntanos de qué equipo eres."
WELCOME: Final = "Hoy llegaron {n} personas al grupo. ¡Bienvenidas! 👋 Cuéntennos de qué equipo son."
NEWS: Final = "<b>Nuevo en PrediGol</b>"
K_NEWS: Final = "Ver qué cambió"

FOREIGN: Final = ("Solo trabajo en el grupo de PrediGol, así que me voy de este. Si lo estás haciendo tú, conecta primero tu cuenta en tu perfil de PrediGol y vuelve a agregarme.")
IN_PRIVATE: Final = "Eso te lo respondo en privado."
K_PRIVATE: Final = "Abrir el chat"
REACH: Final = "escríbele al bot en privado"
"""What an answer of the help says where the page would say how to reach a person."""
NOT_FOUND: Final = "No encontré eso en la ayuda. Escríbeme en privado y te comunico con una persona."
C_REPORT: Final = "Avisar de un mensaje: respóndele con esto"
