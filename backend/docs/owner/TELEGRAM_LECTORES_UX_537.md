# UX-537 · El bot de PrediGol en Telegram, para tus lectores

Lo pediste el 26 de diciembre de 2026: respuestas rápidas para el lector, en Telegram. Es un bot nuevo, aparte del que te escribe a ti.
Telegram no cobra por él y no usa IA: contesta con lo que la página ya sabe y ya dice.

## Qué hace

- **Se conecta con un toque.** En su perfil, en «Avisos y correos», el lector toca «Conectar Telegram». No escribe su correo ni su
  contraseña: el enlace ya dice quién es, sirve una sola vez y dura diez minutos.
- **Le dice lo suyo:** si hay picks hoy y de qué partidos, los partidos de los equipos que sigue y hasta cuándo va su membresía.
- **Resuelve sus dudas** con las mismas respuestas de la ayuda de la página, escritas con sus palabras o por temas.
- **Lo comunica contigo.** Lo que te pregunta queda en Soporte, como lo que llega por la página, y tu respuesta le llega a su chat.
- **Le manda sus avisos,** los mismos de su teléfono y con las mismas reglas: de noche no, y como mucho tres al día de los que no son de su cuenta.

## Qué no hace nunca

Pedir contraseñas, códigos ni datos de pago; decir la selección, la cuota o la probabilidad de un pick; cobrar; dar consejos de apuesta; ni
inventar una respuesta: si no sabe, ofrece hablar contigo. Tampoco escribe en grupos: solo contesta en privado.

## Cómo se enciende (cinco minutos, una sola vez)

1. En Telegram, abre **@BotFather** (el que tiene la marca azul) y escríbele `/newbot`. De nombre, `PrediGol`. De usuario, uno que termine en
   `bot`, por ejemplo `PrediGolBot`. Te da una clave larga: **no la pegues en ningún chat, tampoco en este.**
2. Ponle el escudo: `/setuserpic`, eliges el bot y le mandas la imagen.
3. En el servidor: `sudo predigolctl secret set FBI_TELEGRAM_READERS_TOKEN`. Te pide la clave, la pegas ahí (no se ve) y él la prueba, la guarda
   y arranca lo que hace falta. Son unos tres minutos.
4. Entra a tu perfil, en «Avisos y correos», y toca «Conectar Telegram». Así te llegan ahí las preguntas de tus lectores.

No hay más interruptores: con la clave está todo encendido, y sin ella nada de esto aparece en la página.

## Cómo respondes

Cada pregunta te llega con el nombre del lector, lo que escribió y cómo está su membresía. **Responde a ese mensaje** (deslízalo o mantenlo
pulsado y toca «Responder») y le llega con tu nombre. También queda en la consola, en Soporte, y desde ahí puedes contestar igual que siempre: si
preguntó por Telegram, tu respuesta le llega a Telegram. Si desconectó el bot, le llega por correo y te lo digo.

`/menu` te enseña cuántas esperan respuesta.

## Cómo se apaga

En @BotFather, `/revoke`: la clave muere en el momento. En la página deja de ofrecerse cuando se quita la línea del servidor. Los lectores no
pierden nada: sus avisos siguen en su teléfono y sus preguntas siguen en Soporte.

## Qué se guarda de cada lector

El número de su chat con el bot, desde cuándo y si quiere avisos ahí (`customer.telegram_links`). Ni su nombre, ni su usuario, ni su teléfono de
Telegram. Va en la copia de sus datos, se borra al desconectar y se borra con su cuenta. Lo que escribe para hablar contigo es un ticket más.
Telegram, como empresa, ve los mensajes que pasan por ella: por eso el bot pide que no se escriban datos del banco ni contraseñas.

## Para quien lo mantiene

| Pieza | Dónde |
| --- | --- |
| Qué contesta | `src/fbi/customer/bot.py`, con sus textos en `bot_texts.py` |
| La ayuda | `src/fbi/customer/bot_help.py` y `help.json`, copia de la web: se regenera con `WRITE_BOT_HELP=1 bun test src/product/help/botHelp.test.ts` |
| De quién es cada chat | `src/fbi/customer/telegram.py` y la migración `0207_telegram_links.py` |
| Hablar con Telegram | `src/fbi/messaging/telegram.py`. El mensajero registra al arrancar la dirección del bot, sus órdenes y su presentación |
| Lo que llega | `POST /api/v1/telegram/readers`. Telegram repite en una cabecera un secreto que sale de la clave; sin él, la ruta responde 404 |
| El perfil | `GET`, `POST /link`, `PUT /notices` y `DELETE` en `/api/v1/me/telegram` |

El bot no recuerda nada entre mensajes: sabe a qué contesta un lector porque Telegram le cita el mensaje. Un chat puede preguntar 30 veces por
minuto. Si Telegram rechaza un formato, el mensaje sale otra vez en texto simple; si el lector detuvo el bot, no se le escribe más hasta que vuelva.
