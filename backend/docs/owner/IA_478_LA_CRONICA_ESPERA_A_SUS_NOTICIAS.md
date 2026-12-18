# IA-478 · La crónica espera a que sus noticias estén calificadas, y guarda una llamada para las últimas horas

*Intelligence, 18-dic-2026. Responde a la pregunta del dueño y de UX sobre la Conference League del 17-dic (`claude/RESPUESTA_UX_A_INTELLIGENCE_CONTRATOS_20261215.md`, punto 11).*

## Qué pasó

El 17-dic, 12 de los 18 partidos de la Conference League llegaron al pitido con la crónica básica, aunque tenían una crónica de la IA escrita esa misma tarde.

- Cada búsqueda web de un partido guarda sus noticias sin calificar. El ciclo siguiente, unos 30 minutos después, las califica: rumor, probable, confirmada o superada por otra.
- La crónica está atada a la lista exacta de noticias con su calificación. Así que una búsqueda cambiaba la historia dos veces: al llegar las noticias y al calificarlas.
- El trabajo escribía entre las dos. La crónica de las 14:13 UTC se escribió ocho minutos después de la búsqueda de las 14:05 y dejó de valer a las 14:35, cuando se calificaron sus 205 noticias.
- Cada partido tenía tres llamadas al día y ya las había gastado (05:17, 07:23 y 14:13). De las 16:24 a las 20:09 UTC, cada pasada anotó entre 12 y 14 partidos parados por ese tope, con US$ 0 gastados.

No fue el presupuesto, ni los turnos, ni los rechazos, ni la prioridad de la competición.

## Cuánto pasa

Del 14 al 17-dic, de 172 partidos con crónica de la IA escrita antes del pitido, 30 estaban en la básica al pitido (2, 3, 9 y 16 por día). En 28 el tope estaba gastado. Creció desde que se investigan todos los partidos en sus dos pasadas.

## Qué cambia

1. **La crónica espera a sus noticias.** Antes de gastar una llamada, el trabajo mira las noticias del paquete en la tabla de noticias. Si alguna está sin calificar, o su calificación acaba de cambiar y el paquete aún no lo recoge, no llama: anota `news_settling` y vuelve a mirar en la pasada siguiente, diez minutos después. No escribe fila ni gasta llamada del día. La espera dura 90 minutos como mucho (`SETTLE_MAX`), para que ningún partido se quede sin crónica porque su paquete no se rehace.
2. **Una llamada reservada para las últimas horas.** El tope sigue en 3 por partido y día (`MAX_PER_DAY`), más 1 dentro de las 6 horas anteriores al pitido (`LAST_HOURS`, `LAST_EXTRA`).

## Qué ve el lector

Después de una búsqueda, la crónica de la IA llega cuando sus noticias están calificadas, y no se pierde media hora más tarde. Mientras tanto ve la básica, como hoy.

## Coste

Baja en un día normal: una búsqueda pide una llamada, no dos. La llamada reservada añade como mucho una por partido (unos US$ 0,005).

## Qué no cambia

Ni el texto, ni los controles, ni el contrato, ni la decisión de Intelligence. Sin interruptor ni migración.

## Cómo se mide después

Cada día, los partidos que están en la básica al pitido teniendo crónica de la IA escrita, y los `day_cap` y `news_settling` de cada pasada (`raw.ingestion_runs`, trabajo `user_narrative`).

## Lo que queda

- Calificar las noticias dentro de la misma pasada que las encuentra, para que la historia cambie una sola vez. Toca lo que lee la decisión de Intelligence, así que se mide antes.
- La cifra de cobertura cuenta crónicas escritas antes del pitido. Tiene que contar también las que están a la vista.
