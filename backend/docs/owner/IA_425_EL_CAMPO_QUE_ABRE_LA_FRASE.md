# IA-425 · El campo que abre la frase

*Intelligence, 16-dic-2026. Sale de leer a mano crónicas de lectores del 16-dic. Es una regla del código: vale para la crónica de lectores (v3) y para la v4.*

## Qué pasaba

Cuando la frase empieza por el campo («Como visitante», «En casa», "At home"), todo lo que sigue habla de los partidos en ese campo. Los controles solo miraban el campo pegado a la racha o en el último trozo antes de la coma:

- «Como visitante, el equipo suma dos victorias y cuatro empates en ocho partidos, sin derrotas» (SC Delhi, 16-dic). Como visitante tiene dos derrotas en esos ocho; el «sin derrotas» era de sus últimos seis partidos en cualquier campo.
- «Como visitante tiene un registro de una victoria, un empate y tres derrotas en cinco partidos, con 1,22 goles esperados a favor…» (16-dic, 18:05). Los goles esperados son de todos sus partidos. IA-419 ya rechaza esto, pero las comas de la propia lista («una victoria, un empate y tres derrotas») cortaban la frase antes del campo.
- "At home they have won four of their last five matches, with one draw and no defeats": en casa tiene una derrota y ningún empate.

## Qué hace

- El campo que abre la frase vale para su primer predicado: la racha y la cifra colgada con «, con» se juzgan como si el campo estuviera a su lado.
- Deja de valer en el siguiente predicado («…, y lleva seis partidos sin perder», "…, and have not lost in five"), en otro marco («En sus últimos seis…») o en una frase propia («…, aunque lleva cuatro partidos sin perder», "…, although they have gone four unbeaten").

## Medido (solo lectura, crónicas guardadas del 2 al 16-dic)

- **Lectores (v3), 1.974 crónicas:** 6 frases de 4 crónicas, las 6 falsas (las tres de arriba y su inglés).
- **Con el repaso:** 2 crónicas pierden la frase y se conservan; 1 se retira y se vuelve a escribir en su turno; la otra ya cambiaba sin este cambio.
- **v4, 65 guardadas:** ninguna.
- Una primera versión rechazaba tres frases inglesas ciertas («…, and have not lost in five matches», «…, although they have gone four matches unbeaten»): el siguiente predicado empezaba con el verbo de la propia racha. Se corrigió antes del PR.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Para UX no cambia nada de forma.
