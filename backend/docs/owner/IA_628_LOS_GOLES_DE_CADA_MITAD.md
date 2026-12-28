# IA-628 · Los goles de cada mitad, como caen de verdad

**Estado (28-dic-2026): construido. Sin migración y sin interruptor nuevo: cambia lo que dice `FBI_READER_LINES` en los mercados de cada mitad.**

Sexto eje del dueño: «quiero que cada cuota tenga su probabilidad». Tres mercados que cotizan casi todas las casas salían con su cuota sola, porque no pasaban su prueba: quién gana la segunda mitad, su doble oportunidad y «el visitante gana al menos una mitad».

## Qué pasaba

Los goles de cada mitad salen de la misma cuenta que los del partido (IA-624). Hasta hoy se repartían uno por uno: cada gol caía en la primera mitad con un 44,5 %, sin mirar lo demás. Con 139.308 partidos de cuatro años (dic-2022 a dic-2026) y su marcador al descanso se ve que no caen así:

| De cada 100 partidos | Se decía | Ocurrió | Ahora se dice |
|---|---:|---:|---:|
| Hay gol en las dos mitades | 55,4 | 56,5 | 56,6 |
| La segunda mitad acaba en empate | 35,7 | 34,7 | 34,7 |
| El que gana al descanso acaba perdiendo | 4,2 | 4,8 | 4,8 |
| Más goles en la primera mitad | 30,4 | 29,5 | 29,7 |
| El local gana al menos una mitad | 56,9 | 57,4 | 57,3 |

## Qué cambia

El reparto usa seis números en vez de uno: la parte de los goles que cae en la primera mitad, cuánto se parecen las dos mitades, cuánto más o menos acaba en empate cada una, cuánto antes marca el local y cuánto más se remonta. El marcador final no se toca: quién gana, los goles y el marcador exacto dicen lo mismo que antes.

- **Aprendido en unos partidos y juzgado en otros.** Con los 94.447 partidos anteriores al 18-dic-2025, dice mejor cómo cayeron los goles en los 44.861 siguientes: 1,6 milésimas por partido, cinco veces el error.
- En las 291 cifras de mitades, la distancia media entre lo dicho antes del partido y lo ocurrido baja de 0,38 a 0,33 puntos; con el marcador final ya conocido, de 0,20 a 0,11.

**962 de 1.001 líneas pasan su prueba** (antes, 960), con los 5.220 partidos ya jugados que tenían pronóstico calibrado:

| Entran | Dijimos | Ocurrió |
|---|---:|---:|
| Segunda mitad: gana el local | 37,5 % | 38,0 % |
| Segunda mitad: empate | 33,0 % | 32,0 % |
| Segunda mitad: gana el visitante | 29,5 % | 30,1 % |
| Doble oportunidad de la segunda mitad, las tres | 70,5 · 67,1 · 62,5 % | 69,9 · 68,0 · 62,1 % |
| El visitante gana al menos una mitad | 46,8 % | 47,2 % |

| Sale | Dijimos | Ocurrió |
|---|---:|---:|
| Más o menos de 1 gol del local en la primera mitad | 25,5 % | 24,0 % |

En los 126 partidos con cuotas del 28 y el 29-dic, 859 cuotas ganan su probabilidad y 248 la pierden:

| Cuotas con probabilidad | Antes | Ahora |
|---|---:|---:|
| Ligas de siempre | 96,9 % | 97,6 % |
| Ligas nuevas | 80,0 % | 80,8 % |
| Inglesas de quinta a octava | 76,7 % | 77,3 % |

A las dos últimas les faltan sobre todo los córners: de esas ligas no hay estadísticas.

«Local al descanso y local al final» sigue sin pasar por una centésima de punto: 27,4 dicho, 25,9 ocurrido. Se vuelve a medir el 30-dic.

## Dónde está

- `src/fbi/forecasting/score_matrix.py`: `Split` (los seis números), `falls` (cómo caen los goles de un marcador), `half`, `by_halves`, `half_time_full_time` y `busier_half`.
- `src/fbi/market/reader_lines.json`: `first_half` y `halves`, medidos el 28-dic. Un fichero sin `halves` reparte los goles uno por uno, como antes.
- `scripts/ia_reader_lines.py`: `fall` los aprende. La prueba usa siempre los partidos anteriores a los que juzga.

Volver atrás es revertir este PR; apagarlo todo, `predigolctl switch off FBI_READER_LINES`.
