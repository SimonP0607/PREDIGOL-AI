# IA-696 · Cómo termina la temporada

*Con IA-698 (el calendario sorteado) e IA-699 (el campeón donde lo decide una fase final).*

De cada club de una liga, en cuántas de cada 100 temporadas termina campeón, en cada zona de su reglamento (copas, play-off, descenso) y en
cada puesto; entre qué puntos acaba; y lo mismo si gana, empata o pierde su próximo partido. También donde la tabla no lo decide todo: ligas que
se parten en grupos, títulos en eliminatorias y ascensos por play-off. Lo pidió usted con su sí a la lámina de UX del
31-dic-2026. **No se publica sin su sí a la muestra.** No toca ningún pronóstico de un partido, ningún pick ni ninguna crónica.

## 1. Cómo se calcula

El motor de «lo que se juega» (IA-082) ya jugaba miles de veces los partidos que faltan y ordenaba cada tabla final con los desempates del
reglamento. Cambia con qué los juega:

1. **La fuerza de cada club** sale de los partidos de su liga de los dos últimos años: cuánto marca y cuánto recibe, los recientes con más peso.
2. **Un club nuevo en la liga** no tiene partidos en ella: el que sube empieza algo por debajo de la media y el que baja, algo por encima.
3. **Lo que no se sabe también cuenta.** En cada temporada jugada se sortea primero qué tan fuerte es de verdad cada club, dentro de lo que
   sus partidos permiten, y esa fuerza cambia un poco cada semana. Esto es lo que le faltaba a la primera versión: daba por sabida la fuerza
   de cada uno y prometía de más (de los que tenían 75 de cada 100 lo lograban entre 62 y 68).
4. Son 4.000 temporadas por lectura. Los sorteos son siempre los mismos para el mismo club, la misma semana y el mismo partido: una cifra
   se mueve porque pasó algo, no porque se volviera a sortear.

Las ligas femeninas llevan sus propios números, porque son más desiguales y cambian más.

**Después de la tabla (IA-699).** Cada temporada jugada sigue: su propia tabla dice quién pasa y contra quién, y esos partidos se juegan con las mismas
fuerzas.

- **Ligas que se parten** (Escocia, Dinamarca, Austria, Serbia, Chequia…): sale del reglamento quién va a cada grupo, a cuántas vueltas y con qué puntos,
  enteros o la mitad. Campeón, copas y descenso son los del final.
- **Títulos en eliminatorias** (Liga MX, Australia, Costa Rica, Honduras, Guatemala, El Salvador, India, Ecuador, Francia femenina) **y ascensos por
  play-off** (Inglaterra, España, Italia, Turquía, Bélgica, Japón, Tailandia): quién entra en cada ronda, a uno o dos partidos, quién contra quién y qué
  decide un empate están en `config/competitions/after_the_table.yaml`, y una prueba lo compara con el reglamento de cada liga. Una prórroga vale un
  tercio de partido y los penales, mitad y mitad.
- **El segundo equipo de un club no asciende**: su puesto es del siguiente. Real Sociedad B puede acabar entre los dos primeros y no sube.

## 2. Si se cumple

Medido en temporadas ya terminadas que la cuenta no había visto, desde seis momentos de cada una, con lo que se sabía ese día:

| A los que daba, de cada 100 | Campeón: decía → pasó | Entre los primeros 2, 3, 4, 6 u 8 | Entre los últimos 1, 2, 3 o 4 |
| --- | --- | --- | --- |
| 0 a 10 | 1,1 → 1,2 | 2,0 → 1,8 | 1,7 → 2,0 |
| 10 a 20 | 14,2 → 13,3 | 14,6 → 14,0 | 14,6 → 14,9 |
| 20 a 30 | 24,4 → 24,2 | 24,7 → 24,2 | 24,6 → 24,5 |
| 30 a 40 | 34,9 → 35,8 | 34,8 → 34,3 | 34,7 → 34,0 |
| 40 a 50 | 44,7 → 46,0 | 44,8 → 45,3 | 44,7 → 44,0 |
| 50 a 60 | 54,5 → 55,4 | 54,8 → 55,8 | 54,7 → 52,7 |
| 60 a 70 | 64,8 → 64,8 | 64,8 → 66,2 | 64,8 → 60,6 |
| 70 a 80 | 74,9 → 77,9 | 74,9 → 75,4 | 74,7 → 74,6 |
| 80 a 90 | 85,0 → 83,1 | 85,0 → 87,0 | 84,9 → 83,0 |
| 90 a 100 | 97,9 → 97,9 | 97,9 → 98,5 | 97,4 → 97,3 |

Son 292 tablas de 141 ligas. Los puntos finales caen dentro del rango que da a cada club (dice 8 de cada 10) entre 80 y 84 de cada 100 veces hasta que van tres
cuartas partes de la temporada, y 91 cuando queda una décima parte.

**Cómo fue el examen, con todo.** Los números de la cuenta se eligieron en 554 tablas cerradas antes de julio de 2025, y la regla para aprobar se
escribió antes de mirar. Hubo dos exámenes:

- **El primero no pasó.** 141 tablas: cumplió la calibración entera y 17 de sus 18 comparaciones, y falló una, la del campeón a mitad de
  temporada (acertaba más que dar a todos los clubes la misma fuerza, pero con tan pocas tablas no se podía asegurar).
- **El segundo pasó.** 151 tablas que nadie había simulado, con la misma cuenta, sin tocar un número, y su regla escrita antes: ningún fallo.

El código de esta pieza da lo mismo que se examinó, y `scripts/lab_season_outlook.py` repite el examen entero. Ninguna de esas tablas puede servir para
elegir otro número.

**Lo que se decide después de la tabla se midió aparte**, una sola vez, con la regla escrita antes y sin elegir ningún número (protocolo
`SA-IA699-FINALES`, 31-dic-2026): 123 temporadas de 29 ligas que se parten y 136 torneos de 29 ligas con eliminatorias, de 2018 a 2026. Las dos partes
pasan, sin ningún fallo.

| A los que daba, de cada 100 | Campeón, en las que se parten | Entre los últimos 1, 2 o 3 | Gana la fase final |
| --- | --- | --- | --- |
| 0 a 10 | 0,7 → 0,4 | 1,2 → 1,5 | 2,4 → 2,3 |
| 10 a 20 | 14,4 → 14,6 | 14,7 → 16,4 | 13,9 → 14,1 |
| 20 a 30 | 24,7 → 23,1 | 24,7 → 25,9 | 24,2 → 24,4 |
| 30 a 40 | 34,6 → 38,3 | 34,7 → 32,7 | 34,0 → 34,9 |
| 40 a 50 | 44,8 → 45,5 | 44,8 → 42,3 | 44,9 → 45,1 |
| 50 a 60 | 55,6 → 62,4 | 54,7 → 52,8 | 54,3 → 58,6 (29 casos) |
| 60 a 70 | 65,1 → 64,2 | 64,7 → 60,1 | – |
| 70 a 80 | 74,7 → 80,2 | 75,0 → 72,4 | – |
| 80 a 90 | 85,2 → 91,5 | 85,2 → 82,3 | – |
| 90 a 100 | 97,8 → 99,7 | 97,9 → 96,9 | – |

Antes de unas eliminatorias casi ningún club pasa de 60 de cada 100: por encima no hay casos para medir. **Desde que empiezan no se dice nada más de quién
las gana**, porque se probó y no pasó (IA-700, `SA-IA700-DENTRO`, 31-dic-2026): en 926 cruces de 74 ligas con la ida jugada, de 70 para arriba prometía 5,6
puntos de más, y el tope escrito antes era 4. En la vuelta la suma de los dos partidos se iguala 23,5 de cada 100 veces y la cuenta, que la juega como un
partido cualquiera, decía 18,2. Otra versión necesita cruces que nadie haya mirado (las copas) y su propio examen, antes de abril de 2027. En los grupos de
una liga que se parte sí se dice: entró en su examen y pasó.

**Se vuelve a medir en junio de 2027**, con las tablas que se cierren de enero en adelante (protocolo `SA-IA696-TEMPORADA`, y su fecha en el calendario de
lecturas, que se lo recuerda en el mensaje de la mañana), **y las fases finales, en enero de 2028**, con las que terminen en 2027. Si no se cumple, la página
deja de enseñar lo que falló.

De las ligas femeninas solo había 19 tablas de 13 ligas. Cumplen dentro de lo que esa muestra permite decir: a las que daba entre 70 y 80 de cada 100 de
ser campeonas lo fueron 90, con diez casos.

## 3. Qué ligas tienen cifras y cuáles no

Solo lo que se examinó: tablas de ocho clubes o más en las que cada uno juega diez partidos o más desde cero. El 31-dic-2026 eran 106. No tienen
fila, y se guarda el porqué:

| Motivo | Cuándo |
| --- | --- |
| `sin_medir` | Una tabla que suma dos torneos o es un promedio, una de menos de ocho clubes o de menos de diez partidos |
| `calendario_incompleto` | Faltan partidos en el calendario y no se pueden deducir (en una liga a una o dos vueltas se deducen: son los cruces que faltan) |
| `sin_historia` | La liga no llega a cien partidos conocidos |

Una liga sin reglamento escrito no tiene fila ni motivo. **Una tabla terminada se queda, con lo que decidió**: la última cifra de una temporada es cómo
terminó, no la de la víspera.

**Ligas sin cifra de campeón o de ascenso**: las que lo deciden con lo que aún no sabemos contar. Play-offs con clubes de otra división (Alemania, Francia,
Países Bajos, los de descenso), eliminatorias por conferencias (MLS) y títulos entre los ganadores de dos torneos. Ahí la tabla dice quién pasa y nada más.

### La Liga BetPlay (IA-698)

La DIMAYOR sortea las veinte fechas un mes antes de empezar y dice los días de cada una poco a poco; el proveedor lista una fecha cuando ya tiene sus
días. El 31-dic-2026 listaba una de las veinte del primer torneo de 2027, y así la tabla no tendría cifras casi hasta el final. El calendario sorteado
es público y está escrito en `config/competitions/drawn_calendars.yaml`: quién contra quién, dónde y en qué fecha. **Sirve solo para jugar lo que
falta**: nada se demuestra con él, ninguna página enseña un partido de ahí, y en cuanto el proveedor lista un partido manda el suyo.

Un calendario copiado con un error no entra: cada club tiene que jugar una vez por fecha, la mitad en casa, y verse con todos. Falta el reglamento de
2027, que la DIMAYOR publica en enero; con él, la Liga BetPlay tiene cifras desde la primera fecha, también de quién es campeón: los cuadrangulares y la
final ya se saben jugar y entraron en el examen con los torneos de otros años. Falta solo escribir en `after_the_table.yaml` lo que diga el reglamento. Cada
torneo nuevo necesita su calendario: el del segundo de 2027 tiene su fecha en el calendario de lecturas.

## 4. Lo que se guarda

`intel.season_outlooks` (migración 0221, de solo añadido): una fila por lectura. La más nueva es la de ahora; la última de cada día hace la línea de la
temporada. `as_of` es el momento en que se sabía lo que dice; `rebuilt` marca los días pasados que se calcularon después, con los resultados de ese
día y nada posterior. Se leen con `season_outlook.newest` y `season_outlook.line`. Así es una fila, recortada
(segunda división de España, 31-dic-2026, el Castellón):

```json
{"tables": [{"key": "season.league", "name": "Segunda División · Liga regular", "group": null, "size": 22, "matches_per_team": 42, "has_split": false, "played": 209, "left": 253,
  "zones": [{"kind": "champion", "target": null, "first": 1, "last": 1, "conditional": false, "by": "table"},
            {"kind": "promotion", "target": "Primera División", "first": 1, "last": 2, "conditional": false, "by": "table"},
            {"kind": "playoff_place", "target": "Play Off por el Ascenso a Primera División", "first": 3, "last": 6, "conditional": false, "by": "table"},
            {"kind": "relegation", "target": "Primera Federación", "first": 19, "last": 22, "conditional": false, "by": "table"},
            {"kind": "promotion", "target": "Primera División", "first": null, "last": null, "conditional": false, "by": "knockout"}],
  "teams": [{"team": 620, "place": 1, "points": 46, "played": 19, "left": 23, "second_team": false,
    "zones": [0.8215, 0.9473, 0.0512, 0.0, 0.9625], "decided": [null, null, null, null, null], "places": [0.8215, 0.1258, 0.0343, 0.012],
    "ends_with": {"low": 79, "mid": 89, "high": 97},
    "next": {"fixture": 29225, "home": false, "win": [0.8705, 0.9684, 0.031, 0.0, 0.9771], "draw": [0.8039, 0.9446, 0.0545, 0.0, 0.9569], "loss": [0.7742, 0.9223, 0.0745, 0.0, 0.9488]}}]}],
 "without": []}
```

- `zones` de cada club va en el orden de `zones` de la tabla; `places`, del primer puesto al último.
- **El nombre de cada línea para el lector** (`label`, en español e inglés: «Ascenso directo», «Play-off de ascenso», «Descenso») lo ponen `newest` y `line`
  al leer la fila, de `fbi.competitions.line_words`. `target` es la nota del reglamento, para quien lo revisa: no se enseña. Una prueba exige nombre para
  cada línea de cada reglamento en vigor.
- **`by` dice qué decide cada línea**: `table`, el puesto al terminar la tabla; `split`, el puesto al final de la temporada en una liga que se parte;
  `knockout`, ganar la fase final (y en un ascenso, subir directo o por el play-off: es el total). `first` y `last` van vacíos en estas últimas.
- **Una liga que se parte es una sola tabla toda la temporada**, con la clave de su primera fase. `places` y `ends_with` son los del final. `has_split` dice si
  ya están los grupos; hasta entonces `left` cuenta solo los partidos de la primera fase.
- **Una cifra no es una prueba.** `decided` dice `in` u `out` solo cuando está demostrado pase lo que pase. Un `1.0` sin `in` se dice «más de 99 de
  cada 100», y un `0.0` sin `out`, «menos de 1».
- Una cifra vacía (`null`) es que no se dice nada: la fase final ya empezó, o un grupo no tiene su tabla.
- `conditional`: el puesto da esa copa si no cambia por quién gane la copa del país o una europea.
- `second_team`: es el segundo equipo de un club y no puede ascender.
- En `next`, un resultado vale `null` si salió en menos de 100 de las temporadas jugadas.
- La medida de arriba, franja por franja, la da `season_outlook.record(by)` con el `by` de la línea: una para las tablas
  (`config/competitions/season_outlook_record.json`) y otra para cada clase de fase final (`season_finals_record.json`).

## 5. Encender, rehacer los días pasados, apagar

- Sale del mismo trabajo de cada hora que «lo que se juega» (`FBI_SCENARIOS=shadow`): una temporada jugada, una lectura y su fila. Sin interruptor
  nuevo.
- Los días de antes: `python -m scripts.ia_scenarios rebuild --sims 2000` (todas las temporadas vivas; de noche, cerca de una hora y media), o de una
  liga con `--league 140 --season 2026`. Un día que ya tiene su fila no se repite.
- Apagar: `FBI_SCENARIOS=off`. Lo escrito se queda. La migración no se puede bajar con filas.

## 6. Lo que cambia en lo que ya existía

- «Lo que se juega» guarda en cada objetivo una probabilidad, que nadie lee en una página: ahora sale de esta cuenta. **Lo demostrado no cambia**: no
  usa ninguna probabilidad.
- Las lecturas pasan de 2.000 a 4.000 temporadas; una tarda de 2 a 6 segundos.
- Se retira el ajuste de goles de la primera versión para este trabajo; queda en el código solo para los dos estudios que la midieron (IA-156).

## 7. Lo que no sabe

- No mira lesiones, fichajes ni cambios de técnico: la fuerza sale de los resultados.
- No sabe qué copa gana un club: por eso los puestos que dependen de una copa van marcados.
- No sabe quién es local en la única vuelta de un grupo hasta que la liga pone el calendario: reparte las localías como cualquier liga a una vuelta.
- Donde el reglamento no dice qué decide un empate (los play-offs ingleses lo dejan a la liga) toma lo usual, y así está escrito en cada caso.
- Con pocas fechas jugadas las cifras son anchas, y así se muestran.
