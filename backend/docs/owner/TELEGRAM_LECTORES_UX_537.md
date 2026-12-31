# UX-537 y UX-605 · El bot de PrediGol en Telegram, el centro de ayuda de tus lectores

Lo pediste el 26 de diciembre de 2026: respuestas rápidas para el lector, en Telegram. El 30 lo convertiste en un centro de ayuda. Es aparte del
que te escribe a ti. Telegram no cobra por él y no usa IA: contesta con lo que la página ya sabe y ya dice.

## Qué hace

- **Se conecta con un toque.** En Ayuda, en «PrediGol en Telegram», el lector toca «Conectar Telegram». No escribe su correo ni su
  contraseña: el enlace ya dice quién es, sirve una sola vez y dura diez minutos.
- **Le dice lo suyo primero:** hasta cuándo va su membresía, qué le falta y si hoy juega un equipo suyo.
- **Tiene once puertas:** Mi cuenta, Mi membresía, Partidos y equipos, Picks y parlays, Cuotas y cuentas, Aprender, Mis avisos, Juegos, Algo no
  funciona, Cuidarme y Hablar con una persona. Cada una lleva a lo que se resuelve ahí mismo.
- **Entiende cómo escribe la gente:** «cuanod juega nacioanl», «ya consigné y nada», «20 mil a 1.85».
- **Ayuda a cuidarse.** Si alguien dice que el juego le hace daño, eso se contesta antes que nada, con la Línea 106.
- **Lo comunica contigo.** Lo que te pregunta queda en Soporte, como lo que llega por la página, y tu respuesta le llega a su chat.

Desde la página se le pregunta con «Pregúntale al bot», en Membresía y en «Avisos y correos»: se abre ya en ese tema.

## Qué no hace nunca

Pedir contraseñas, códigos ni datos de pago; decir la selección, la cuota o la probabilidad de un pick; cobrar; dar consejos de apuesta; ni
inventar una respuesta: si no sabe, ofrece hablar contigo. Tampoco manda avisos: esos llegan al teléfono (UX-594).

## Cómo sabes si sirve

El lunes, «PrediGol avisos» te dice cuántas preguntas contestó tu bot, de qué fueron y cuántas no entendió. Se cuentan los temas, sin quién preguntó ni
qué escribió.

## Cómo se enciende (cinco minutos, una sola vez)

0. **Antes que nada, protege tu Telegram,** porque quien entre en él se queda con el bot: en Telegram, Ajustes → Privacidad y seguridad →
   **Verificación en dos pasos**, y pon una contraseña y un correo de recuperación. En Ajustes → Dispositivos, cierra lo que no sea tuyo.
1. En Telegram, abre **@BotFather** (el que tiene la marca azul) y escríbele `/newbot`. De nombre, `PrediGol`. De usuario, uno que termine en
   `bot`, por ejemplo `PrediGolBot`. Te da una clave larga: **no la pegues en ningún chat, tampoco en este.**
2. Ponle el escudo: `/setuserpic`, eliges el bot y le mandas la imagen.
3. En el servidor: `sudo predigolctl secret set FBI_TELEGRAM_READERS_TOKEN`. Te pide la clave, la pegas ahí (no se ve) y él la prueba, la guarda
   y arranca lo que hace falta. Son unos tres minutos.
   Es otra clave que la del bot de tus avisos: si pegas esa por error, no la acepta.
4. Entra a Ayuda y, en «PrediGol en Telegram», toca «Conectar Telegram». A ti te pide tu contraseña y tu código. Así te llegan ahí las preguntas
   de tus lectores.

No hay más interruptores: con la clave está todo encendido, y sin ella nada de esto aparece en la página.

## Cómo respondes

Cada pregunta te llega con el nombre del lector, lo que escribió, lo que ya probó con el bot y cómo está su membresía. **Responde a ese mensaje** (deslízalo o mantenlo
pulsado y toca «Responder») y le llega con tu nombre. También queda en la consola, en Soporte, y desde ahí puedes contestar igual que siempre: si
preguntó por Telegram, tu respuesta le llega a Telegram. Si desconectó el bot, le llega por correo y te lo digo.

`/menu` te enseña cuántas esperan respuesta.

**Si una pregunta no llega a tu chat** (Telegram estaba ocupado, o detuviste el bot), te lo dice tu otro bot, el de los avisos, a los dos minutos: está en la
consola (UX-564).

**Tu respuesta es la palabra de PrediGol.** Por ahí no cambies correos ni contraseñas de nadie, aunque te lo pidan: quien escribe puede no ser el
dueño de la cuenta. Para eso está su ficha, en la consola.

## Si pierdes el teléfono o entran en tu Telegram

1. En la página, desde un computador: Ayuda → «PrediGol en Telegram» → **Desconectar**. Desde ese momento no llegan preguntas ahí ni
   se puede responder por ti.
2. En Telegram, desde otro dispositivo tuyo: Ajustes → Dispositivos → **Cerrar las demás sesiones**.
3. Avisa a Seguridad: hay que cambiar la clave del bot, porque quien tenga tu Telegram puede verla en @BotFather. Está en
   `SECRETS_AND_ROTATION.md`, «Bot de los lectores».

## El grupo (UX-538)

Un grupo tuyo, **solo para quienes tienen la membresía activa**: lo decidiste el 27 de diciembre de 2026. Quien está en su prueba todavía no entra.

**Cómo se hace.** Con tu Telegram ya conectado, abre el bot, toca «⭐ Mi membresía», luego «👥 Crear el grupo» y luego el botón que sale abajo. Telegram te deja hacer uno
nuevo y mete al bot como administrador. Ponle «PrediGol · Comunidad» y el escudo. En un minuto te escribe que quedó listo, con el enlace para invitar.
Si le falta algo (los temas, un permiso), te dice qué es y dónde se activa.

**Cómo se entra.** El lector toca «Entrar al grupo» en Ayuda o en el bot. El bot mira su membresía: si está activa, le abre; si no, le dice qué
le falta y le guarda el puesto. Cuando la membresía termina, el bot lo saca a los tres días y se lo dice en privado. Cuando vuelve, le avisa.
A quien agregas tú no lo toca: es tu invitado.

**Si sacas a alguien, sigue fuera con su cuenta,** aunque vuelva con otro Telegram (UX-564). El bot se lo dice en privado y le ofrece escribirte. Para dejarle volver:
quítalo de la lista de eliminados del grupo, agrégalo tú o, cuando te escriba, toca «Dejarle volver al grupo», que sale con su pregunta. El bot se lo dice.

**Qué hay.** Cinco temas: Anuncios, Partidos de hoy, El reto del día, Ayuda y Charla. Cada mañana, sin sonido, los partidos del día, una votación que se
cierra cuando empieza el partido y el reto; a las seis, una sola bienvenida si llegó gente; y lo nuevo de PrediGol, el día que lo hay. Tus comunicados de la
consola salen en Anuncios si marcas Telegram. **Nunca un pick, una cuota ni una probabilidad.**

**Qué cuida.** Quita enlaces, teléfonos y promociones, y se lo explica en privado a quien los puso. También las líneas de «Fulano entró» y «Fulano salió».
En Ayuda contesta con las respuestas de la página; lo de la cuenta de alguien, en privado. Si alguien responde a un mensaje con `/reportar`, te llega a ti.

**Qué se guarda.** El número del chat de quien pidió entrar y si está dentro; y las cuentas que sacaste tú, hasta que las dejes volver o se borren. Nada de lo que se
escribe.

**Cómo se cierra.** Saca al bot del grupo: deja de ofrecerse en la página en el momento.

## Cómo se apaga

En @BotFather, `/revoke`: la clave muere en el momento. En la página deja de ofrecerse cuando se quita la línea del servidor. Los lectores no
pierden nada: sus avisos siguen en su teléfono y sus preguntas siguen en Soporte.

## Qué se guarda de cada lector

El número de su chat con el bot y desde cuándo (`customer.telegram_links`). Ni su nombre, ni su usuario, ni su teléfono de
Telegram. Va en la copia de sus datos, se borra al desconectar y se borra con su cuenta. Lo que escribe para hablar contigo es un ticket más.
También se desconecta solo cuando se recupera la cuenta con una contraseña nueva o cuando la desactivas: si alguien había entrado y conectó su
Telegram, se queda fuera (SEG-043). Al conectarlo, al lector le llega un correo; y un enlace de otra cuenta no puede quitarle el suyo.
Telegram, como empresa, ve los mensajes que pasan por ella: por eso el bot pide que no se escriban datos del banco ni contraseñas.

## Para quien lo mantiene

| Pieza | Dónde |
| --- | --- |
| Qué contesta | `src/fbi/api/bot/`: un módulo por puerta, con sus textos en `texts.py`. Lo que también dicen el grupo y el mensajero, en `src/fbi/customer/bot_texts.py` |
| Cómo entiende lo que le escriben | `src/fbi/api/bot/asked.py`. Lo que nadie entendió ofrece hablar con una persona |
| Cuántas preguntas y de qué | `customer.bot_days` (migración `0218_bot_days.py`): el día, el tema y cuántas |
| Qué canal da un partido | `src/fbi/api/bot/tv.json`, copia de la web: se regenera con `WRITE_TV=1 bun test src/product/tv/botTv.test.ts` |
| La ayuda | `src/fbi/customer/bot_help.py` y `help.json`, copia de la web: se regenera con `WRITE_BOT_HELP=1 bun test src/product/help/botHelp.test.ts` |
| De quién es cada chat | `src/fbi/customer/telegram.py` y la migración `0210_telegram_links.py` |
| Hablar con Telegram | `src/fbi/messaging/telegram.py`. El mensajero registra al arrancar la dirección del bot, sus órdenes y su presentación |
| Lo que llega | `POST /api/v1/telegram/readers`. Telegram repite en una cabecera un secreto que sale de la clave; sin él, la ruta responde 404 |
| Ayuda, en la página | `GET`, `POST /link` y `DELETE` en `/api/v1/me/telegram` |
| El grupo: quién entra, qué se quita y qué contesta | `src/fbi/customer/community.py`, con sus textos en `community_texts.py`, y las migraciones `0211_telegram_group.py` y `0214_telegram_put_out.py` |
| El grupo: prepararlo, lo de cada día y la puerta | `src/fbi/messaging/community.py`, en el bucle del mensajero |

El bot no recuerda nada entre mensajes: sabe a qué contesta un lector porque Telegram le cita el mensaje. Un chat puede preguntar 30 veces por
minuto. Si Telegram rechaza un formato, el mensaje sale otra vez en texto simple; si el lector detuvo el bot, no se le escribe más hasta que vuelva.
