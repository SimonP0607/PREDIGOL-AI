# IA-541 · El porqué del pick: una frase en la tarjeta y la justificación completa en el partido

**Estado (24-dic-2026): construido, probado y medido con las explicaciones reales de producción. Sin interruptor nuevo: sigue a `FBI_PICK_WHY`, que está encendido. Sin migración. La web ya lo dibuja (UX-431).**

Paso 4 del cuarto eje del dueño («Redacción más humana, futbolística y atractiva») y su decisión del 23-dic-2026: «quiero que los pics lleven una justificación larga de 4 a 6 frases… mostrarle todos los puntos buenos al usuario de por qué se seleccionó ese pic. Y las tarjetas… muestran una frase corta de por qué el pic, la que dé más valor… selecciona el pic y que lo dirige al partido para mostrar la justificación completa con sus argumentos.»

## Qué cambia

| Dónde | Antes | Ahora |
|---|---|---|
| La tarjeta (Inicio, Picks, cada selección de un parlay) | «El rival, Morton, perdió 12 de sus 18 partidos esta temporada, más que la media de su liga (40 de cada 100). En contra: …» | Una frase, la de más peso: «Su rival, Morton, ha perdido 12 de sus 18 partidos esta temporada, por encima de lo habitual en su liga (40 de cada 100).» |
| El partido | Nada | La justificación completa, de 4 a 6 frases |
| Lo que pesa en contra | En la tarjeta, detrás de «En contra:» | En el partido, aparte, bajo «Qué puede salir mal». La tarjeta guarda la marca de que lo hay |

## La justificación, frase por frase

Un ejemplo real (Bournemouth – Coventry, Bournemouth con hándicap asiático −1,25):

| Parte | Frase |
|---|---|
| 1. El argumento de más peso: es la frase de la tarjeta | «Su rival, Coventry, ha perdido 10 de sus 15 partidos esta temporada, por encima de lo habitual en su liga (35 de cada 100).» |
| 2. Los demás datos a favor, hasta dos más | «Además, Coventry no ha empatado ninguno de sus 15 partidos esta temporada, por debajo de lo habitual en su liga (30 de cada 100).» |
| 3. Qué pide la selección, en llano | «La selección pide que Bournemouth gane por dos goles o más; si gana por uno, se pierde la mitad.» |
| 4. Qué puede salir mal: el dato en contra de más peso, o que no hay ninguno | «Entre los datos de los dos equipos, ninguno va en contra de la selección.» |
| 5. La cautela, con la muestra más corta si es de menos de 10 partidos | «Con prudencia: son partidos ya jugados, que acompañan la selección pero no deciden este.» |

Otro, con un dato en contra (RB Leipzig – Borussia Dortmund, Dortmund no pierde): «En contra pesa que su rival, RB Leipzig, ha ganado 5 de sus 6 partidos en casa esta temporada, por encima de lo habitual en su liga (49 de cada 100). Con prudencia: el dato con menos partidos se apoya en solo 6, y lo ya jugado no decide este partido.»

## Las palabras

| Antes | Ahora |
|---|---|
| «El equipo elegido, X, ganó…» | «X ha ganado…» (la tarjeta ya dice cuál es la selección) |
| «El rival, X, perdió…» | «Su rival, X, ha perdido…»; la segunda vez, solo «X» |
| «…más que la media de su liga (40 de cada 100)» | «…por encima de lo habitual en su liga (40 de cada 100)» |
| «perdió 6 de sus 6 partidos» | «ha perdido sus 6 partidos» |
| «Napoli vio más de 3,5 goles en 3 de sus 15 partidos» | «En 3 de los 15 partidos de Napoli esta temporada hubo más de 3,5 goles» |

## Qué pide cada selección

| Selección | Frase |
|---|---|
| Gana un equipo | «La selección pide que X gane el partido: el empate no le sirve.» |
| Empate | «La selección pide que el partido termine en empate, con el marcador que sea.» |
| Doble oportunidad | «La selección pide que X no pierda: le vale ganar o empatar.» |
| Más de 2,5 goles | «La selección pide 3 goles o más en el partido, los marque quien los marque.» |
| Menos de 1,5 goles | «La selección pide que el partido termine con un gol como mucho.» |
| Ambos marcan | «La selección pide que marquen los dos equipos, gane quien gane.» |
| Hándicap asiático | Una frase por línea, de −1,5 a +1,5, con lo que pasa en cada resultado. Comprobadas una a una contra la liquidación real (`fbi.picks.settlement`) |

## Lo que no cambia

- Qué picks se eligen: la cuenta de argumentos (`argument_size`) y la regla «sin porqué no hay pick» son las mismas.
- De dónde sale el texto: de la explicación guardada antes del partido. Ninguna razón escrita después de elegir.
- Nunca la cuota, el mercado ni la diferencia con él.
- Un pick que nada respalda no tiene frase ni justificación.

## Medido en producción (solo lectura, explicaciones de 5 días, con el código de este PR)

| Qué | Resultado |
|---|---|
| Selecciones con explicación | 2.253 |
| Con porqué | 1.261 |
| Frases por justificación | 4 en 625 · 5 en 455 · 6 en 181 |
| Palabras por justificación | Mediana 95; mínimo 64; máximo 159; 99 pasan de 130 |
| Frase de la tarjeta | Mediana 26 palabras; máximo 32 |
| Con un dato en contra | 708 |
| La cautela nombra una muestra de menos de 10 partidos | 779 |
| Frases con un código, un hueco o sin lo que pide la selección | 0 |
| Por mercado | Hándicap asiático 654 · goles 447 · gana un equipo 98 · doble oportunidad 35 · ambos marcan 27 |

## Lo que queda fuera, y dónde va

| Qué | Por qué no aquí | Dónde |
|---|---|---|
| La forma reciente, el campo y los enfrentamientos directos como argumentos | Hoy no entran en la explicación del pick. Añadirlos cambia qué picks se eligen, y eso se mide | Eje 7, selección de picks |
| «Mercados a mirar» dentro de la justificación de un pick de goles | Hace falta leer la crónica del partido al servir el pick | Siguiente paso de este eje |
| Córners, tarjetas y primer tiempo | No hay recuento por línea | Eje 6 |

## Dónde está

- `backend/src/fbi/picks/why.py`: `why_short_of` (la tarjeta), `full_of` (el partido), `needs`, `sentence`.
- `backend/src/fbi/api/services/pick_why.py`: `kept` entrega `full`; `told` (UX-431) lo pone en el partido y deja la marca en las listas.
- Contrato: `PickWhy.full` y `PickWhy.has_full`, los de UX-431. No se añade ningún campo.
- Pruebas: `backend/tests/unit/test_pick_justification_ia541.py`, `backend/tests/integration/test_pick_justification_ia541.py`.
