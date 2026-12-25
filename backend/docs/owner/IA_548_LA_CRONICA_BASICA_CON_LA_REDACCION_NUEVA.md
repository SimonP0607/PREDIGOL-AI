# IA-548 · La crónica que escribe el código, con la redacción nueva

**Estado (24-dic-2026): construido, probado en local y medido en producción en solo lectura con los 177 partidos de las próximas 72 horas. Va detrás del mismo interruptor que la redacción nueva de la crónica del modelo, `FBI_NARRATIVE_VOICE` (IA-540), que el dueño aprobó ese día: «sí apruebo ese nuevo formato» (IA-547). Sin interruptor nuevo ni migración.**

Tercer cambio del cuarto eje del dueño: «Redacción más humana, futbolística y atractiva».

## Por qué

PrediGol escribe dos crónicas. La del modelo llega en las últimas 26 horas antes del partido. La del código (la «básica») está desde tres días antes y es la que el lector ve mientras tanto, y en los partidos que el modelo no llega a escribir.

IA-540 cambió la redacción de la primera. La segunda seguía siendo una lista: cada dato en una frase suelta, casi todas empezando por el nombre del equipo. Con el interruptor encendido el lector habría visto dos redacciones distintas según el partido.

## Antes y después (partido real: Tottenham – Bournemouth, 26-dic-2026)

**Como se escribe hoy**

> Tottenham suma 2 victorias, 2 empates y 2 derrotas en sus últimos 6 partidos. Su último partido fue una derrota 1-2 como visitante ante Liverpool. En sus últimos 5 partidos en casa, Tottenham tiene 3 victorias y 2 empates. Tottenham lleva 4 partidos sin ganar. Tottenham no cuenta con Savio, T. Adarabioyo ni con M. Mudryk.

**Con la redacción nueva**

> Tottenham viene de caer 1-2 ante Liverpool como visitante y lleva 4 partidos sin ganar. Su balance en los últimos 6 partidos es de 2 victorias, 2 empates y 2 derrotas, con 7 goles a favor y 6 en contra. En casa, sus últimos 5 partidos dejan 3 victorias y 2 empates. No cuenta con Savio (por una lesión muscular), T. Adarabioyo (por una lesión de gemelo) ni M. Mudryk (por una lesión de gemelo). J. Maddison ha marcado 4 goles en 7 partidos recientes. Tottenham genera más de lo que concede: crea ocasiones para 1,55 goles por partido y permite a sus rivales ocasiones para 0,98, en 10 partidos recientes.

Después van, igual que hoy, las frases de la tabla, los rivales y el calendario.

## Qué cambia

| | Hoy | Con la redacción nueva |
|---|---|---|
| Cómo empieza el párrafo de un equipo | Con el balance de sus últimos partidos | Con su último resultado, contado con un verbo de fútbol: «viene de vencer… a», «de empatar… con», «de caer… ante» |
| «Golear» | No se usa | Solo con tres goles o más de diferencia (la misma regla que se le exige al modelo) |
| La racha | Una frase aparte | Va con el último resultado: «…y lleva 4 partidos sin ganar». Solo si los dos datos casan: una racha sin ganar no se cuenta junto a una victoria |
| El balance de los últimos partidos | Victorias, empates y derrotas | Lo mismo, más los goles a favor y en contra de esos partidos |
| El nombre del equipo | En casi todas las frases | Una vez: en la frase que abre el párrafo |
| Las bajas | Solo los nombres | Los nombres y la causa, con las palabras de la página (IA-543): «baja por una tendinitis rotuliana» |
| Los goles de un jugador | «lleva 2 goles en 10 partidos recientes», cuando cabía | «ha marcado…», desde tres goles |
| Lo que genera y concede el equipo | No salía | La misma frase llana que en la crónica del modelo |
| La entradilla | Siempre «X recibe a Y» | Tres formas que se reparten por partido: «X recibe a Y», «Y visita a X», «X y Y se miden» |
| Dos párrafos iguales con otras cifras | Sí | No: el balance y el registro en casa o fuera se dicen de dos maneras, y los dos equipos de un partido nunca usan la misma |

Dos correcciones entran para todos, con el interruptor encendido o apagado:

| Qué | Antes | Ahora |
|---|---|---|
| Dos puntos finales tras un nombre que acaba en punto | «…ante Manisa F.K..» | «…ante Manisa F.K.» |
| «y» delante de un nombre que empieza por i | «Getafe y Ittihad se enfrentan» | «Getafe e Ittihad se enfrentan» |

## Lo que no cambia

- Los datos: la misma historia del partido, con las mismas referencias. Los goles de los últimos partidos se cuentan solo cuando la media guardada corresponde a un total entero; si no, no se cuentan.
- Las comprobaciones: cada frase pasa las de la crónica de los lectores y las cinco de la redacción nueva. Una frase rechazada se retira en los dos idiomas, y el párrafo sigue abriendo con el nombre del equipo.
- El cara a cara, la tabla, los rivales, «mercados a mirar» y lo que falta por saber: iguales.
- Nada de pronóstico, cuota ni valor. Ninguna causa de baja que el dato no dé.

## Medido en producción, en solo lectura (24-dic-2026, 10:45 a. m. hora de Colombia)

Los 177 partidos de las próximas 72 horas, escritos de las dos formas con el código de este PR. No se guardó nada.

| | Hoy | Con la redacción nueva |
|---|---|---|
| Crónicas que pasan las comprobaciones | 177 de 177 | 177 de 177 |
| Frases retiradas por una comprobación | 0 | 0 |
| Veces que el equipo se nombra en sus propias frases | En la mayoría de las frases | 1 (en los 354 párrafos) |
| Párrafos con las bajas | — | 48, de ellos 47 con la causa |
| Párrafos con los goles de un jugador | — | 127 |
| Párrafos con lo que genera y concede | 0 | 172 |
| Palabras de la crónica (mediana) | 293 | 321 |
| Puntos dobles, «y» ante i, palabras prohibidas | — | 0 |

Cómo abre el párrafo: «viene de caer» 121, «de vencer» 101, «de empatar» 98, «de golear» 32, un partido resuelto en los penaltis 2. Con la racha en la misma frase, 125.

## Cómo llega al lector

1. Este PR se despliega sin efecto si `FBI_NARRATIVE_VOICE` está apagado.
2. Con el interruptor encendido, la primera pasada del trabajo tras el despliegue vuelve a escribir cada crónica básica de los próximos tres días (IA-537): sin llamada al modelo y sin costo.
3. Vuelta atrás: `predigolctl switch off FBI_NARRATIVE_VOICE`. La siguiente pasada las escribe como antes.

## Dónde está

- `backend/src/fbi/narrative/basic.py`: `VOICE`, `voiced`, `_latest_voice`, `_form_voice`, `_venue_voice`, `_out_voice`, `_scorer_voice`, `_opened`, `_stop`.
- Pruebas: `backend/tests/unit/test_basic_voice_ia548.py` y, en `backend/tests/integration/test_user_narrative.py`, la del trabajo que guarda la crónica.
