"""The words of PrediGol's bot in Telegram (UX-537), in Spanish and English. The help's own are in ``help.json`` (fbi.customer.bot_help); these are the bot's:
its menu, what it says of the membership, the day and the notices, and the way to a person. A name in braces is filled by fbi.customer.bot."""

from __future__ import annotations

from typing import Final

from fbi.messaging.clock import Locale

ES: Final[dict[str, str]] = {
    # the menu
    "linked": "¡Hola, {name}! 👋 Tu cuenta quedó conectada.",
    "hello": "¡Hola, {name}! 👋",
    "what": "¿Qué necesitas?",
    "k_picks": "⚽ Picks de hoy", "k_picks_n": "⚽ Picks de hoy · {n}", "k_matches": "📅 Mis partidos", "k_membership": "⭐ Mi membresía",
    "k_notices": "🔔 Mis avisos", "k_help": "❓ Ayuda", "k_person": "💬 Hablar con una persona", "k_menu": "↩ Menú",
    # who has not linked an account
    "visitor": "¡Hola! 👋 Soy el bot de PrediGol, una página de análisis de fútbol: pronósticos con sus razones, alineaciones, noticias y las cuotas de cada partido. "
               "No recibe apuestas y es solo para mayores de 18 años.",
    "price": "La membresía cuesta {price} al mes.",
    "visitor_link": "¿Ya tienes cuenta? Conéctala y te digo los picks de hoy, tus partidos y hasta cuándo va tu membresía.",
    "k_link": "Conectar mi cuenta", "k_register": "Crear una cuenta", "k_whatsapp": "Escribir por WhatsApp",
    "link_first": "Para eso necesito saber quién eres. Conecta tu cuenta: el enlace está en tu perfil, en «Avisos y correos».",
    "code_late": "Ese enlace ya no sirve: dura diez minutos y se usa una sola vez. Pide otro en tu perfil, en «Avisos y correos».",
    "gate": "Antes de seguir, entra a PrediGol y acepta los términos.", "k_open": "Abrir PrediGol",
    # the day's picks: the matches, never what is recommended
    "picks_1": "Hoy hay 1 pick", "picks_n": "Hoy hay {n} picks", "picks_past": "Hoy hubo {n}, y sus partidos ya empezaron.", "picks_past_1": "Hoy hubo 1, y su partido ya empezó.",
    "picks_0": "Hoy no hay picks", "picks_0_why": "PrediGol recomienda uno solo cuando la cuota paga más de lo que vale.", "k_why": "¿Por qué?",
    "k_see_picks": "Ver los picks", "k_see_mine": "Ver mis picks", "k_see_match": "Ver el partido", "football_only": "Tienes PrediGol en «Solo fútbol», así que no te muestro picks.", "k_profile": "Abrir mi perfil",
    # the reader's matches
    "matches": "Tus partidos de hoy", "matches_0": "Hoy no juega nadie de los que sigues.", "matches_next": "El próximo: {match}, {when}.",
    "follow": "Todavía no sigues a ningún equipo. Elígelos en la página y aquí te digo cuándo juegan.", "k_follow": "Elegir mis equipos",
    "more": "Y {n} más en la página.", "k_see_matches": "Ver los partidos", "live": "en juego", "over": "final", "put_off": "aplazado",
    # the membership
    "m_trial": "Estás en tu prueba: tienes acceso hasta el {end}.", "m_active": "Membresía activa hasta el {end}.",
    "m_expiring": "Tu membresía termina el {end}.", "m_grace": "Tu membresía terminó el {end}. Sigues con acceso hasta el {grace}.",
    "m_expired": "Tu membresía terminó el {end}.", "m_suspended": "Tu acceso está en pausa. Escríbenos y lo vemos.",
    "m_none": "Todavía no tienes una membresía.", "m_exempt": "Tu cuenta no vence.", "k_renew": "Renovar", "k_see_membership": "Ver mi membresía",
    "pay_there": "Se paga y se avisa el pago en tu perfil. Aquí no se paga nada.", "limited": "Para verlos necesitas una membresía activa.",
    # the notices
    "n_on": "Tus avisos llegan aquí: los picks del día, las alineaciones y los resultados de lo tuyo, y los de tu cuenta. De noche no te escribo.",
    "n_off": "Aquí no te llegan avisos. Si quieres, te escribo los mismos que recibes en tu teléfono.",
    "k_n_on": "🔔 Recibirlos aquí", "k_n_off": "Dejar de recibirlos aquí", "k_n_which": "Elegir cuáles", "k_unlink": "Desconectar este Telegram",
    "n_now_on": "Listo: desde ahora te aviso por aquí.", "n_now_off": "Listo: ya no te aviso por aquí.",
    "unlink": "¿Desconecto este Telegram de tu cuenta? Dejarás de recibir avisos y respuestas aquí.", "k_unlink_yes": "Sí, desconectar", "k_no": "No",
    "unlinked": "Listo. Este Telegram ya no está conectado a ninguna cuenta. Para volver, conéctalo desde tu perfil.",
    # the help
    "help": "Toca un tema o escríbelo con tus palabras.", "reach": "toca «Hablar con una persona»", "k_served": "Me sirvió", "k_not": "No es eso",
    "served": "¡Qué bien! Si necesitas algo más, escríbelo aquí.", "others": "Quizá sea una de estas:", "nothing": "No encontré eso en la ayuda.",
    "suggest": "Quizá te sirva una de estas preguntas, o te comunico con una persona.", "k_topics": "Ver los temas", "k_page": "Abrir en la página",
    "k_responsible": "Juego responsable", "here_too": "O recíbelos aquí, en Telegram.", "here_already": "Aquí, en Telegram, ya te llegan.",
    # a person
    "ask": "Escríbeme tu pregunta en un solo mensaje. La lee {owner} y te responde aquí mismo.", "ask_hint": "Tu pregunta",
    "ask_warn": "No escribas contraseñas, códigos ni datos de tu banco.",
    "got": "Recibido ✅ Es la pregunta {n}.", "by_day": "Te respondemos hoy mismo.", "by_noon": "Te respondemos mañana antes del mediodía.",
    "by_24": "Te respondemos en menos de 24 horas.", "added": "Lo agregué a la pregunta {n} ✅",
    "too_many": "Ya tienes varias preguntas abiertas. Responde en una de ellas, o márcala como resuelta, y abrimos otra.",
    "too_long": "Es muy largo para un mensaje: déjalo en menos de 2.000 letras.", "closed": "Esa pregunta ya está cerrada. Escríbeme una nueva.",
    "off": "Ahora mismo no puedo recibir preguntas aquí. Escríbenos por WhatsApp.",
    "answer": "{owner}:", "question": "Pregunta {n}", "k_solved": "Gracias, resuelto", "k_reply": "Responder",
    "reply": "Escribe tu respuesta para la pregunta {n}.", "solved": "¡Me alegra! La pregunta {n} queda resuelta. Si necesitas algo más, aquí estoy.",
    "only_text": "Por ahora solo leo texto. Escríbemelo con palabras.",
    "photo": "No envíes aquí comprobantes ni datos de tu banco: el pago se avisa en tu perfil, en «Membresía».", "k_pay": "Avisar un pago",
    # the owner
    "o_card": "💬 {name} pregunta", "o_reply": "Responde a este mensaje y le llega.", "k_o_user": "Ver su cuenta", "k_o_console": "Abrir en la consola",
    "o_sent": "Enviado ✅ También quedó en la consola.", "o_kept": "Quedó en la consola, pero no le llegó por aquí: desconectó o detuvo el bot. Le avisamos por correo.",
    "o_closed": "Esa pregunta ya está cerrada.", "o_none": "No hay preguntas de Telegram por responder.", "k_o_open": "💬 Preguntas por responder", "k_o_open_n": "💬 Preguntas por responder · {n}",
    "o_you": "La persona eres tú: aquí te llegan las preguntas de tus lectores. Responde a cada una y se la paso.",
    "o_paid": "Avisó un pago que está por confirmar.", "k_o_paid": "Ver el pago",
    "om_trial": "En su prueba, hasta el {end}.", "om_active": "Con membresía hasta el {end}.", "om_expiring": "Su membresía termina el {end}.",
    "om_grace": "Su membresía terminó el {end}; entra hasta el {grace}.", "om_expired": "Su membresía terminó el {end}.", "om_suspended": "Con el acceso en pausa.",
    "om_none": "Sin membresía.", "om_exempt": "Su cuenta no vence.",
    # the bot's own page in Telegram
    "about": "Tus picks, tus partidos y tu membresía de PrediGol, y ayuda al instante.",
    "description": "Conecta tu cuenta de PrediGol y pregúntame lo que quieras: los picks de hoy, tus partidos, hasta cuándo va tu membresía o cualquier duda. "
                   "Si no sé responderte, te comunico con una persona.\n\nNo doy consejos de apuesta ni pido contraseñas o datos de pago. Solo mayores de 18 años.",
    "c_menu": "Ver el menú", "c_picks": "Los picks de hoy", "c_matches": "Mis partidos de hoy", "c_membership": "Mi membresía", "c_notices": "Mis avisos",
    "c_help": "Resolver una duda", "c_person": "Hablar con una persona",
}

EN: Final[dict[str, str]] = {
    "linked": "Hi, {name}! 👋 Your account is linked.",
    "hello": "Hi, {name}! 👋",
    "what": "What do you need?",
    "k_picks": "⚽ Today's picks", "k_picks_n": "⚽ Today's picks · {n}", "k_matches": "📅 My matches", "k_membership": "⭐ My membership",
    "k_notices": "🔔 My notices", "k_help": "❓ Help", "k_person": "💬 Talk to a person", "k_menu": "↩ Menu",
    "visitor": "Hi! 👋 I'm the bot of PrediGol, a football analysis site: forecasts with their reasons, line-ups, news and the odds of each match. "
               "It takes no bets and is only for people over 18.",
    "price": "The membership costs {price} a month.",
    "visitor_link": "Do you have an account? Link it and I'll tell you today's picks, your matches and when your membership ends.",
    "k_link": "Link my account", "k_register": "Create an account", "k_whatsapp": "Write on WhatsApp",
    "link_first": "For that I need to know who you are. Link your account: the link is in your profile, in «Notices and e-mails».",
    "code_late": "That link no longer works: it lasts ten minutes and is used once. Ask for another in your profile, in «Notices and e-mails».",
    "gate": "Before we go on, open PrediGol and accept the terms.", "k_open": "Open PrediGol",
    "picks_1": "There is 1 pick today", "picks_n": "There are {n} picks today", "picks_past": "There were {n} today, and their matches have started.",
    "picks_past_1": "There was 1 today, and its match has started.",
    "picks_0": "There are no picks today", "picks_0_why": "PrediGol recommends one only when the odds pay more than they are worth.", "k_why": "Why?",
    "k_see_picks": "See the picks", "k_see_mine": "See my picks", "k_see_match": "See the match", "football_only": "You have PrediGol in «Football only», so I don't show you picks.", "k_profile": "Open my profile",
    "matches": "Your matches today", "matches_0": "None of the teams you follow play today.", "matches_next": "The next one: {match}, {when}.",
    "follow": "You don't follow any team yet. Choose them on the site and I'll tell you here when they play.", "k_follow": "Choose my teams",
    "more": "And {n} more on the site.", "k_see_matches": "See the matches", "live": "in play", "over": "full time", "put_off": "postponed",
    "m_trial": "You are on your trial: you have access until {end}.", "m_active": "Membership active until {end}.",
    "m_expiring": "Your membership ends on {end}.", "m_grace": "Your membership ended on {end}. You still have access until {grace}.",
    "m_expired": "Your membership ended on {end}.", "m_suspended": "Your access is paused. Write to us and we'll look into it.",
    "m_none": "You don't have a membership yet.", "m_exempt": "Your account does not expire.", "k_renew": "Renew", "k_see_membership": "See my membership",
    "pay_there": "You pay and tell us about the payment in your profile. Nothing is paid here.", "limited": "To see them you need an active membership.",
    "n_on": "Your notices arrive here: the day's picks, the line-ups and results of what is yours, and your account's. I don't write at night.",
    "n_off": "You get no notices here. If you like, I'll send you the same ones you get on your phone.",
    "k_n_on": "🔔 Get them here", "k_n_off": "Stop getting them here", "k_n_which": "Choose which", "k_unlink": "Unlink this Telegram",
    "n_now_on": "Done: from now on I'll tell you here.", "n_now_off": "Done: I won't tell you here any more.",
    "unlink": "Shall I unlink this Telegram from your account? You'll stop getting notices and answers here.", "k_unlink_yes": "Yes, unlink", "k_no": "No",
    "unlinked": "Done. This Telegram is no longer linked to any account. To come back, link it from your profile.",
    "help": "Tap a topic or write it in your own words.", "reach": "tap «Talk to a person»", "k_served": "It helped", "k_not": "Not that",
    "served": "Great! If you need anything else, write it here.", "others": "Maybe one of these:", "nothing": "I didn't find that in the help.",
    "suggest": "Maybe one of these questions helps, or I can put you in touch with a person.", "k_topics": "See the topics", "k_page": "Open on the site",
    "k_responsible": "Responsible gaming", "here_too": "Or get them here, on Telegram.", "here_already": "Here, on Telegram, you already get them.",
    "ask": "Write your question in a single message. {owner} reads it and answers you right here.", "ask_hint": "Your question",
    "ask_warn": "Don't write passwords, codes or your bank details.",
    "got": "Got it ✅ It is question {n}.", "by_day": "We'll answer today.", "by_noon": "We'll answer tomorrow before noon.",
    "by_24": "We'll answer in less than 24 hours.", "added": "Added to question {n} ✅",
    "too_many": "You already have several open questions. Answer in one of them, or mark it as solved, and we'll open another.",
    "too_long": "That is too long for one message: keep it under 2,000 letters.", "closed": "That question is closed. Write me a new one.",
    "off": "I can't take questions here right now. Write to us on WhatsApp.",
    "answer": "{owner}:", "question": "Question {n}", "k_solved": "Thanks, solved", "k_reply": "Reply",
    "reply": "Write your reply to question {n}.", "solved": "Glad to hear it! Question {n} is solved. If you need anything else, I'm here.",
    "only_text": "For now I only read text. Write it to me in words.",
    "photo": "Don't send receipts or bank details here: you tell us about a payment in your profile, in «Membership».", "k_pay": "Tell us about a payment",
    "o_card": "💬 {name} asks", "o_reply": "Reply to this message and they get it.", "k_o_user": "See their account", "k_o_console": "Open in the console",
    "o_sent": "Sent ✅ It is in the console too.", "o_kept": "It is in the console, but it did not reach them here: they unlinked or stopped the bot. We told them by e-mail.",
    "o_closed": "That question is closed.", "o_none": "No questions from Telegram are waiting.", "k_o_open": "💬 Questions to answer", "k_o_open_n": "💬 Questions to answer · {n}",
    "o_you": "The person is you: your readers' questions arrive here. Reply to each one and I'll pass it on.",
    "o_paid": "They told us about a payment that is waiting to be confirmed.", "k_o_paid": "See the payment",
    "om_trial": "On their trial, until {end}.", "om_active": "With a membership until {end}.", "om_expiring": "Their membership ends on {end}.",
    "om_grace": "Their membership ended on {end}; they have access until {grace}.", "om_expired": "Their membership ended on {end}.",
    "om_suspended": "With their access paused.", "om_none": "Without a membership.", "om_exempt": "Their account does not expire.",
    "about": "Your picks, your matches and your PrediGol membership, and help at once.",
    "description": "Link your PrediGol account and ask me anything: today's picks, your matches, when your membership ends or any question. "
                   "If I can't answer, I put you in touch with a person.\n\nI give no betting advice and never ask for passwords or payment details. Over 18s only.",
    "c_menu": "See the menu", "c_picks": "Today's picks", "c_matches": "My matches today", "c_membership": "My membership", "c_notices": "My notices",
    "c_help": "Get help", "c_person": "Talk to a person",
}


def words(locale: Locale) -> dict[str, str]:
    return ES if locale == "es" else EN
