# IA-546 · «Qué puede esperarse»: el cierre de la crónica

**Estado (24-dic-2026): construido, medido en producción en solo lectura y desplegado apagado desde el 24-dic a las 10:43 a. m. (hora de Colombia). El dueño leyó la muestra ese día y dijo que sí a las 12:18 p. m.: «sí a la respuesta que me pides». La web ya dibuja el párrafo (UX-447, #1069). IA-550 añade la línea de `FBI_NARRATIVE_OUTLOOK` a la lista de interruptores, con sus palabras y la fecha; se enciende con `predigolctl switch set` en cuanto ese despliegue llega a producción.**

Puntos 7.2 y 7.3 del cuarto eje del dueño: «Hecho… Interpretación… Expectativa: qué escenario es razonable considerar, con su incertidumbre. No quiero que una posibilidad termine narrándose como algo seguro» y «explica qué puede favorecer un partido con goles, un encuentro cerrado, ambos equipos marcando… un determinado resultado».

## Qué añade

| Parte de la crónica | Qué cuenta | Quién la escribe |
|---|---|---|
| Entradilla, un párrafo por equipo, enfrentamientos | Hechos | El modelo y el código |
| Mercados a mirar | Interpretación: qué tienen en común los partidos ya jugados | El código |
| **Qué puede esperarse** (nuevo) | Expectativa: el pronóstico calibrado que la página ya muestra, dicho en palabras | El código |
| Riesgos | Lo que no se sabe y lo que puede cambiarlo | El modelo y el código |

No estima nada nuevo. Usa el pronóstico que el lector ya ve en la conclusión de la lectura, que solo se muestra cuando está calibrado.

## Cómo se dice

| Mercado | Probabilidad de lo más probable | Cómo se dice |
|---|---|---|
| Resultado | 60 de 100 o más | «ve como desenlace más probable la victoria de X» |
| Resultado | De 50 a 60 | «se inclina por la victoria de X, sin que sea un desenlace claro» |
| Resultado | Menos de 50 | «ve un partido abierto: el desenlace más probable, la victoria de X, se da…» |
| Goles (línea 2,5) | 60 o más | «apunta a un partido con goles» o «de pocos goles» |
| Goles | De 55 a 60 | «se inclina, sin mucha distancia, por…» |
| Goles | Menos de 55 | «no se decanta» |
| Ambos marcan | 60 o más | «ve más probable que marquen los dos equipos» o «que al menos uno se quede sin marcar» |
| Ambos marcan | De 55 a 60 | «se inclina por…» |
| Ambos marcan | Menos de 55 | No se dice, salvo que los goles tampoco se decanten |

| Detalle | Regla |
|---|---|
| Cuántas veces | En décimas y en palabras: «unas 5 de cada 10 veces», «algo más de 5», «entre 5 y 6», «casi 6». Nunca «10 de 10» ni un porcentaje |
| Los partidos jugados | Si los últimos 10 de un equipo fueron así en 7 o más, «van en esa dirección»; en 3 o menos, «dicen lo contrario». Es el 7 de 10 que eligió el dueño el 23-dic |
| El momento | Con el resultado, quién llega mejor: partidos ganados de los últimos de cada uno, si hay media diferencia o más (3 de 6) |
| Copa a partido único o vuelta | «la victoria de X en los 90 minutos» |
| Cierre | Siempre: es lo más probable con lo que se sabe hoy, no lo que va a pasar |
| Palabras | Ninguna de cuota, valor, apuesta ni consejo |

## Ejemplos reales (partidos del 25 y 26-dic, escritos el 24-dic con el código de este cambio)

**Aston Villa – Leeds (Premier League).** «El pronóstico de PrediGol ve un partido abierto: el desenlace más probable, la victoria de Aston Villa, se da algo más de 4 de cada 10 veces. En goles no se decanta: unas 5 de cada 10 veces se superan los 2,5 goles. Se inclina por que marquen los dos equipos: entre 5 y 6 de cada 10 veces. Los últimos partidos de Leeds dicen lo contrario. Es lo que PrediGol ve más probable con lo que se sabe hoy, no lo que va a pasar: las alineaciones y el propio partido pueden cambiarlo.»

**Sheffield Utd – Middlesbrough (Championship).** «Ningún desenlace pasa de la mitad en el pronóstico de PrediGol: el más probable, la victoria de Middlesbrough, se da entre 4 y 5 de cada 10 veces. El momento de los dos equipos va en esa dirección: Middlesbrough ha ganado 4 de sus últimos 6 partidos y Sheffield Utd, 1. Los goles quedan en el aire: unas 5 de cada 10 veces se superan los 2,5 goles. Y ve algo más probable que marquen los dos equipos: entre 5 y 6 de cada 10 veces. Los últimos partidos de Middlesbrough dicen lo contrario. Es una expectativa con los datos de hoy, no una promesa: el once de cada equipo y el propio partido tienen la última palabra.»

**Al-Jazira – Al-Dhafra (Pro League de Emiratos).** «El pronóstico de PrediGol ve como desenlace más probable la victoria de Al-Jazira: unas 8 de cada 10 veces. El momento de los dos equipos va en esa dirección: Al-Jazira ha ganado 5 de sus últimos 6 partidos y Al-Dhafra, 2. En goles apunta a un partido con goles: entre 6 y 7 de cada 10 veces se superan los 2,5 goles. Es una expectativa con los datos de hoy, no una promesa: el once de cada equipo y el propio partido tienen la última palabra.»

## Medido en producción (24-dic-2026, solo lectura)

| Qué | Resultado |
|---|---|
| Partidos de las próximas 72 horas | 173; los 173 tienen pronóstico calibrado visible y los 173 tendrían el párrafo |
| Frases por párrafo | De 2 a 4 (104 partidos con 4) |
| Resultado: claro, inclinado, abierto | 32, 50 y 67 |
| Goles: claro, inclinado, sin decantarse | 57, 67 y 28; en 21 partidos ni goles ni ambos marcan se decantan |
| Ambos marcan: claro, inclinado | 37 y 86 |
| Frases con los partidos jugados a favor y en contra | 166 y 26 |
| Frases con el momento a favor y en contra | 33 y 2 |
| Frases con una palabra prohibida o un porcentaje | 0 |

### Lo que dice se cumple como lo dice

1.449 partidos terminados en 21 días que tenían pronóstico visible antes de empezar. Cuántas veces de cada 100 se cumplió lo más probable, según lo lejos que estaba.

| Probabilidad mostrada | Resultado | Goles | Ambos marcan |
|---|---|---|---|
| 70 o más | 78 (227 partidos) | 76 (115) | 71 (7) |
| De 65 a 70 | 65 (103) | 67 (175) | 73 (62) |
| De 60 a 65 | 60 (108) | 63 (276) | 63 (251) |
| De 55 a 60 | 60 (149) | 57 (368) | 59 (490) |
| De 50 a 55 | 50 (187) | 53 (431) | 54 (554) |
| Menos de 50 | 40 (658) | — | — |

## Cómo se mantiene al día

| Caso | Qué pasa |
|---|---|
| El pronóstico se mueve | La crónica mostrada se vuelve a juzgar en la siguiente pasada (10 minutos) y el párrafo se escribe de nuevo. Sin llamada al modelo y sin coste |
| El pronóstico deja de estar calibrado o no existe | No hay párrafo |
| Identidad de la crónica | El pronóstico no forma parte de ella ni se envía al modelo |
| Crónica básica | Lleva el mismo párrafo |

## Para encenderlo

| Paso | Quién |
|---|---|
| Sí a la muestra | Dueño: **sí, el 24-dic-2026 a las 12:18 p. m.** |
| Dibujar el párrafo de clave `outlook` («Qué puede esperarse») entre «mercados a mirar» y los riesgos | UX: **hecho (UX-447, #1069)**, con la nota del pie ajustada |
| Línea de `FBI_NARRATIVE_OUTLOOK` en `deploy/vps/switches.conf` | Intelligence: **IA-550**. Ese despliegue toca `deploy/vps` y hace su propia copia de seguridad |
| `predigolctl switch set FBI_NARRATIVE_OUTLOOK=on` | Intelligence, en cuanto llegue el despliegue. Vuelta atrás: `predigolctl switch off FBI_NARRATIVE_OUTLOOK` |

## Dónde está

- `backend/src/fbi/narrative/job.py`: `outlook_told`, `likely_seen`, `_times`, `_played_with`, `_moment`, `forecast_moments`.
- `backend/src/fbi/api/services/reading.py`: `OUTLOOK_SWITCH`, `OUTLOOK_KEY`, `outlook_mode`.
- `backend/src/fbi/api/services/forecast.py`: `last_said`.
- `backend/src/fbi/api/contracts/reading.py`: la clave `outlook` en `NarrativeKey`.
- Pruebas: `backend/tests/unit/test_outlook_ia546.py` y `test_a_chronicle_closes_with_what_may_be_expected_only_with_its_switch_ia546` en `tests/integration/test_user_narrative.py`.
