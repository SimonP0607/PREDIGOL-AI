# IA-529 · Los últimos resultados, como terminaron

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor, sin migración y sin campos nuevos en la API.**

## Qué pasaba

La crónica contaba cada partido anterior por su marcador a los 90 minutos, que es el que usan los mercados.

> «Su último resultado fue un empate 1-1 como visitante ante el Antequera en la Copa del Rey.» El Villarreal quedó eliminado ahí, 4-2 en los penaltis.

> «Empató 2-2 como visitante con el Sestao River en la Copa del Rey.» El Espanyol perdió 4-3 en la prórroga.

Lo mismo pasaba en la forma, en el registro de local o de visitante y en las rachas: una eliminatoria ganada en la prórroga contaba como un empate.

## Cuánto

| Qué se miró (23-dic, solo lectura) | Resultado |
|---|---|
| Crónicas del modelo en 45 días | 2.530 |
| … con un partido así entre los cinco últimos de un equipo | 372 |
| Frases que contaban uno de esos partidos | 383 |
| … que hablaban de penaltis | 4 |
| Partidos de los próximos siete días | 207 |
| … cuya historia cambia | 45 |
| … con otro marcador final en un resultado | 17 resultados |
| … con una tanda que no se contaba | 26 resultados y 4 enfrentamientos |

## Qué hace ahora

- **Los resultados y los enfrentamientos se cuentan como terminaron.** El marcador incluye la prórroga, y de una tanda se dice quién la ganó: «y cayó en los penaltis (2-4)».
- **La forma, el registro en un campo y las rachas también** (`fbi.ai.as_ended`, `as-ended-v1`). Un partido decidido en los penaltis sigue siendo un empate en esas cuentas, como en las estadísticas de los torneos. Vale para la crónica, para la ficha y para la explicación de un parlay.
- **Los modelos no cambian.** El análisis de picks sigue leyendo los 90 minutos, que es donde se liquidan sus mercados. Las cifras nuevas van en un bloque del paquete que solo lee el código.
- **Un control nuevo** quita una frase que:
  - cuenta una tanda que ningún partido citado tuvo;
  - da por ganador al que la perdió;
  - cuenta el partido sin decir que se decidió en los penaltis.
- **La crónica básica** lo dice igual: «Su último partido, 1-1 como visitante ante Antequera, lo perdió en los penaltis (2-4).»

## Comprobado

- **En los 207 partidos de siete días:** las 45 crónicas básicas que cambian pasan todos los controles. Un ejemplo de racha: un equipo que «llevaba 9 partidos sin ganar» había ganado 2-0 en la prórroga; ahora son 4.
- **Pruebas:** las frases publicadas, en los dos idiomas, verdaderas y falsas; y el recorrido entero en una base de datos real.

## Lo que no cubre

- **110 de las 703 tandas de los últimos 400 días no tienen marcador en el proveedor.** De esas no se sabe quién ganó: el partido se cuenta como empate, sin más.
- **El registro del cara a cara** («3 victorias, 2 empates…») sigue contando los 90 minutos, y la ficha lo dice así.
