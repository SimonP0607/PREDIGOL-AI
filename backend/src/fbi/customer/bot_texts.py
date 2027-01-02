"""What PrediGol's bot says in Telegram that is not the private chat's alone (UX-537, UX-538), in Spanish and English: what the group and the messenger say to a reader or to the
owner, when a team plays, and the bot's own page. The rest of the private chat is in ``fbi.api.bot.texts``, which begins with these; what is written in the group is in
``fbi.customer.community_texts``. A name in braces is filled by who says it."""

from __future__ import annotations

from typing import Final

from fbi.messaging.clock import Locale

ES: Final[dict[str, str]] = {
    # the ways it leads to, in the group and in the private chat
    "k_person": "💬 Hablar con una persona", "k_link": "Conectar mi cuenta", "k_see_match": "Ver el partido", "k_renew": "Renovar", "k_page": "Abrir en la página",
    "k_responsible": "Juego responsable",
    # when a team plays (UX-578): the bot says it and the group too
    "e_next": "{team} juega {day} {at}", "e_day": "{team} juega {day}", "e_about": "{team} juega hacia {day}", "e_now": "{team} está jugando ahora",
    "e_began": "El partido de {team} empezó {at}", "e_none": "{team} no tiene partidos programados", "e_next_two": "{team} es {day} {at}", "e_day_two": "{team} es {day}",
    "e_about_two": "{team} es hacia {day}", "e_now_two": "{team} se está jugando ahora", "e_began_two": "{team} empezó {at}",
    "e_none_two": "{team}: no hay ninguno programado", "e_no_hour": "La hora está por confirmar.", "e_unsaid": "El día y la hora están por confirmar.",
    "e_last": "El último: {score}, {day}.", "e_was": "Fue {day}.", "e_then": "El próximo: {match}, {day}.", "e_around": "hacia {day}",
    "e_pens": "{home}\u2013{away} en penaltis", "e_player": "Es el equipo de {player}.", "e_where": "Se juega en {place}.",
    # the group (UX-538): what is said of it in the private chat
    "k_g_enter": "Entrar al grupo", "k_g_back": "Volver al grupo", "k_g_go": "Ir al grupo",
    "g_offer": "El grupo de PrediGol es para hablar de fútbol con quienes también tienen la membresía: los partidos del día, una votación y el reto. Los demás verán "
               "tu nombre de Telegram.",
    "g_need": "El grupo es para quienes tienen la membresía activa. En cuanto la tengas, te abro la puerta.",
    "g_visitor": "¡Hola, {name}! Pediste entrar al grupo de PrediGol. Es para quienes tienen la membresía activa: conecta tu cuenta y te abro la puerta.",
    "g_inside": "Listo ✅ Ya estás dentro del grupo.\n\nTres reglas: respeto; nada de enlaces, teléfonos ni promociones; y solo mayores de 18.",
    "g_already": "Ya estás en el grupo.", "g_out": "Tu membresía terminó y saliste del grupo. Cuando la renueves te escribo para que vuelvas.",
    "g_back": "Tu membresía está activa otra vez: ya puedes volver al grupo.",
    "g_taken_out": "Quité tu mensaje del grupo: ahí no van enlaces, teléfonos ni promociones. Los enlaces de PrediGol sí.",
    "g_banned": "Ya no puedes entrar al grupo. Si crees que es un error, escríbenos.", "g_forgiven": "Ya puedes volver al grupo.",
    "g_told": "Gracias por avisar. Ya lo sabe {owner}.", "g_how_to_tell": "Para avisar de un mensaje del grupo, respóndele con /reportar.",
    # the group, to the owner
    "k_g_make": "👥 Crear el grupo", "k_g_choose": "Crear el grupo", "k_g_done": "Ya está", "k_g_see": "Ver el mensaje",
    "g_make": "Toca «Crear el grupo», abajo, donde escribes. Telegram te deja hacer uno nuevo y me agrega como administrador. Ponle «PrediGol · Comunidad» y el "
              "escudo.\n\n"
              "Lo demás lo hago yo: los temas, las reglas y los mensajes de cada día. Entra solo quien tiene la membresía activa.\n\n"
              "¿No te sale el botón? Crea el grupo tú, activa «Temas» en «Editar» y agrégame como administrador.",
    "g_making": "Perfecto. Lo preparo y te aviso: tarda un minuto.", "g_looking": "Lo reviso. Te digo en un momento.",
    "g_ready": "El grupo quedó listo ✅\n\n"
               "Ya se lo ofrezco a tus miembros, en Ayuda y en este chat. Si quieres invitar a alguien, mándale este enlace: solo entra quien tiene la membresía "
               "activa.",
    "g_no_topics": "Al grupo le faltan los temas. Ábrelo, toca su nombre, luego «Editar», y activa «Temas».",
    "g_no_rights": "En el grupo me falta permiso para: {what}. Ábrelo, toca su nombre, luego «Administradores» y mi nombre, y actívalo.",
    "g_state": "En el grupo hay {n} miembros que entraron con su membresía.", "g_state_1": "En el grupo hay 1 miembro que entró con su membresía.",
    "g_state_0": "Todavía no ha entrado nadie al grupo.", "g_waiting": "Pidieron entrar y todavía no tienen la membresía activa: {n}.",
    "g_report": "⚠️ {who} avisó de un mensaje de {author} en el grupo.",
    "g_gone": "Me sacaste del grupo, así que ya no cuido la entrada ni publico nada. Si fue sin querer, agrégame otra vez como administrador.",
    "g_only_one": "Ya tienes un grupo de PrediGol, así que me salí del otro. Para cambiarlo, sácame primero del que tienes.", "k_g_let_back": "Dejarle volver al grupo",
    "g_let_back": "Listo ✅ Ya puede volver al grupo.", "g_not_now": "Telegram no me contestó. Toca el botón otra vez en un momento.",
    "r_can_manage_topics": "gestionar los temas", "r_can_delete_messages": "eliminar mensajes", "r_can_restrict_members": "suspender usuarios",
    "r_can_invite_users": "añadir miembros", "r_can_pin_messages": "anclar mensajes", "r_can_change_info": "cambiar la información del grupo",
    # the bot's own page in Telegram
    "about": "Tu ayuda en PrediGol: tu cuenta, tu membresía, tus avisos, tus equipos y cualquier duda.",
    "description": "Conecta tu cuenta de PrediGol y pregúntame lo que quieras: hasta cuándo va tu membresía, cuándo juega tu equipo y dónde lo dan, cuánto paga una cuota "
                   "o por qué no te llegan los avisos. Si no sé responderte, te comunico con una persona.\n\n"
                   "No doy consejos de apuesta ni pido contraseñas o datos de pago. Solo mayores de 18 años.",
    "c_menu": "Ver el menú", "c_matches": "Mis partidos y equipos", "c_picks": "Los picks de hoy y cómo voy", "c_membership": "Mi membresía y mis pagos",
    "c_notices": "Mis avisos", "c_account": "Mi cuenta", "c_odds": "Cuánto paga una cuota", "c_learn": "Aprender en cinco pasos", "c_games": "La polla y el reto",
    "c_help": "Resolver una duda", "c_person": "Hablar con una persona",
}

EN: Final[dict[str, str]] = {
    # the ways it leads to, in the group and in the private chat
    "k_person": "💬 Talk to a person", "k_link": "Link my account", "k_see_match": "See the match", "k_renew": "Renew", "k_page": "Open on the site",
    "k_responsible": "Responsible gaming",
    # when a team plays (UX-578): the bot says it and the group too
    "e_next": "{team} play {day} {at}", "e_day": "{team} play {day}", "e_about": "{team} are due to play {day}", "e_now": "{team} are playing now",
    "e_began": "{team}'s match began {at}", "e_none": "{team} have no matches scheduled", "e_next_two": "{team} is {day} {at}", "e_day_two": "{team} is {day}",
    "e_about_two": "{team} is due {day}", "e_now_two": "{team} is being played now", "e_began_two": "{team} began {at}", "e_none_two": "{team}: none is scheduled",
    "e_no_hour": "The time is still to be confirmed.", "e_unsaid": "The day and the time are still to be confirmed.", "e_last": "The last one: {score}, {day}.",
    "e_was": "It was {day}.", "e_then": "The next one: {match}, {day}.", "e_around": "{day}, still to be confirmed", "e_pens": "{home}\u2013{away} on penalties",
    "e_player": "{player} plays for them.", "e_where": "It is played at {place}.",
    # the group (UX-538): what is said of it in the private chat
    "k_g_enter": "Join the group", "k_g_back": "Back to the group", "k_g_go": "Go to the group",
    "g_offer": "PrediGol's group is for talking football with others who have the membership too: the day's matches, a vote and the challenge. The others will see "
               "your Telegram name.",
    "g_need": "The group is for people with an active membership. As soon as you have it, I'll open the door.",
    "g_visitor": "Hi, {name}! You asked to join PrediGol's group. It is for people with an active membership: link your account and I'll open the door.",
    "g_inside": "Done ✅ You are in the group.\n\nThree rules: respect; no links, phone numbers or promotions; and over 18s only.",
    "g_already": "You are already in the group.", "g_out": "Your membership ended and you left the group. When you renew it, I'll write so you can come back.",
    "g_back": "Your membership is active again: you can come back to the group.",
    "g_taken_out": "I took your message out of the group: no links, phone numbers or promotions there. PrediGol's own links are fine.",
    "g_banned": "You can no longer join the group. If you think it is a mistake, write to us.", "g_forgiven": "You can come back to the group now.",
    "g_told": "Thanks for telling us. {owner} knows now.", "g_how_to_tell": "To tell us about a message in the group, reply to it with /reportar.",
    # the group, to the owner
    "k_g_make": "👥 Create the group", "k_g_choose": "Create the group", "k_g_done": "Done", "k_g_see": "See the message",
    "g_make": "Tap «Create the group» below, where you type. Telegram lets you make a new one and adds me as an administrator. Name it «PrediGol · Comunidad» and "
              "give it the badge.\n\n"
              "I do the rest: the topics, the rules and each day's messages. Only people with an active membership get in.\n\n"
              "No button? Create the group yourself, turn on «Topics» in «Edit» and add me as an administrator.",
    "g_making": "Great. I'll set it up and tell you: it takes a minute.", "g_looking": "Checking. I'll tell you in a moment.",
    "g_ready": "The group is ready ✅\n\n"
               "I already offer it to your members, in Help and in this chat. To invite someone, send them this link: only people with an active membership "
               "get in.",
    "g_no_topics": "The group has no topics yet. Open it, tap its name, then «Edit», and turn on «Topics».",
    "g_no_rights": "In the group I still need permission to: {what}. Open it, tap its name, then «Administrators» and my name, and turn it on.",
    "g_state": "There are {n} members in the group who came in with their membership.", "g_state_1": "There is 1 member in the group who came in with their membership.",
    "g_state_0": "Nobody has joined the group yet.", "g_waiting": "Asked to join without an active membership: {n}.",
    "g_report": "⚠️ {who} told us about a message by {author} in the group.",
    "g_gone": "You took me out of the group, so I no longer look after the door or post anything. If it was by mistake, add me again as an administrator.",
    "g_only_one": "You already have a PrediGol group, so I left the other one. To change it, take me out of the one you have first.",
    "k_g_let_back": "Let them back into the group", "g_let_back": "Done ✅ They can come back to the group.",
    "g_not_now": "Telegram did not answer. Tap the button again in a moment.", "r_can_manage_topics": "manage topics", "r_can_delete_messages": "delete messages",
    "r_can_restrict_members": "ban users", "r_can_invite_users": "add members", "r_can_pin_messages": "pin messages", "r_can_change_info": "change group info",
    # the bot's own page in Telegram
    "about": "Your help in PrediGol: your account, your membership, your notices, your teams and any question.",
    "description": "Link your PrediGol account and ask me anything: when your membership ends, when your team plays and where to watch it, what some odds pay or why your "
                   "notices don't arrive. If I can't answer, I put you in touch with a person.\n\n"
                   "I give no betting advice and never ask for passwords or payment details. Over 18s only.",
    "c_menu": "See the menu", "c_matches": "My matches and teams", "c_picks": "Today's picks and how I'm doing", "c_membership": "My membership and payments",
    "c_notices": "My notices", "c_account": "My account", "c_odds": "What some odds pay", "c_learn": "Learn in five steps", "c_games": "The pool and the challenge",
    "c_help": "Get help", "c_person": "Talk to a person",
}


def words(locale: Locale) -> dict[str, str]:
    return ES if locale == "es" else EN
