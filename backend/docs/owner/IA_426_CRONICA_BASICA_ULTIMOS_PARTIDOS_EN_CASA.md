# IA-426 · La crónica básica dice «sus últimos N partidos en casa»

*Intelligence, 16-dic-2026. Sale de leer a mano crónicas básicas (las que escribe el código, a la vista de los lectores desde el 15-dic) del 16-dic.*

## Qué pasaba

La crónica básica contaba el registro de un equipo en un campo así:

- «En casa, Ajax tiene 6 victorias en 6 partidos.»
- «Como visitante, Sarıyer tiene 1 empate y 3 derrotas en 4 partidos.»

Ese registro son los partidos del equipo en ese campo entre sus diez últimos: sus últimos partidos allí, no todos. Contado así, el lector lo lee como todos sus partidos en casa de la temporada. Es lo mismo que IA-386 rechaza desde el 14-dic en la crónica que escribe el modelo.

## Qué hace

La frase dice ahora lo que es:

- «En sus últimos 6 partidos en casa, Ajax tiene 6 victorias.»
- «En sus últimos 4 partidos como visitante, Sarıyer tiene 1 empate y 3 derrotas.»
- En inglés: "In its last 6 home matches, Ajax has 6 wins."

Las cifras no cambian; las frases nuevas pasan las mismas comprobaciones que una frase del modelo.

## Despliegue

Sin interruptor ni migración. La frase nueva sale en las crónicas básicas que se escriban desde el despliegue; las que ya están a la vista cambian cuando cambia la historia de su partido. Para UX no cambia nada de forma.
