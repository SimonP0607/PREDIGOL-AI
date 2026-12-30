# IA-637 · Las frases que escribe el código se leen bien

El 28-dic, para probar los picks del séptimo eje sin partidos reales a mano, se hicieron miles de partidos al azar y se leyó lo que salía. Encontraron diez fallos que las pruebas escritas a mano no veían. El mismo método se pasó después por la crónica que escribe el código, con 1.500 partidos, y salieron cuatro:

| Qué se leía | Qué se lee ahora |
|---|---|
| «En la tabla, Botafogo-SP es 15.º **y Inter** es 1.º.» | «… es 15.º **e Inter** es 1.º.» También «u Osasuna», «u Once Caldas» |
| «crea ocasiones para **1 goles** por partido» | «crea ocasiones para **1 gol** por partido» |
| «hubo más de 2,5 goles **en 10 de los últimos 10** partidos de Hibernian y **en 0 de los últimos 10** de Inter» | «… **en los últimos 10** partidos de Hibernian y **en ninguno de los últimos 10** de Inter» |
| Nada: en la vuelta de una eliminatoria, el propio control quitaba «Hibernian perdió en los penaltis (2-3) su último partido» | La frase se queda |

El último es el único que callaba algo. El control lee «penaltis» y «prórroga» como lo que vale un resultado de hoy en la eliminatoria, y eso lo dice PrediGol en su propia frase. Ahora distingue: si la frase cita un partido anterior que de verdad acabó así, habla de ese partido.

## Dónde está

- `src/fbi/core/spoken.py`: «y» o «e», «o» o «u», en un solo sitio. Lo usan la crónica (también las frases que escribe el modelo), las noticias generales y los picks.
- `src/fbi/narrative/job.py` y `counts.py`: las frases de la tabla, los mercados y las ocasiones, y el control de la vuelta.
- `tests/unit/test_code_sentences_ia637.py`: cien partidos al azar con semilla fija, por la crónica entera, y cada fallo con su caso.

## Al desplegar

Sin interruptor ni migración. Las crónicas que escribe el código se vuelven a escribir solas cuando su texto cambia (IA-537), y las del modelo se vuelven a revisar al arrancar (IA-340): no cuesta llamadas. Vuelta atrás: revertir.
