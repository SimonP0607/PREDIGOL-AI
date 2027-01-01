# IA-696 · Cómo termina la temporada

De cada club de una liga, en cuántas de cada 100 temporadas termina campeón, en cada zona de su reglamento (copas, play-off, descenso) y en
cada puesto; entre qué puntos acaba; y lo mismo si gana, empata o pierde su próximo partido. Lo pidió usted con su sí a la lámina de UX del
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

**Se vuelve a medir en junio de 2027**, con las tablas que se cierren de enero en adelante (protocolo `SA-IA696-TEMPORADA`, y su fecha en el calendario de
lecturas, que se lo recuerda en el mensaje de la mañana). Si no se cumple, la página deja de enseñar lo que falló.

De las ligas femeninas solo había 19 tablas de 13 ligas. Cumplen dentro de lo que esa muestra permite decir: a las que daba entre 70 y 80 de cada 100 de
ser campeonas lo fueron 90, con diez casos.

## 3. Qué ligas tienen cifras y cuáles no

Solo lo que se examinó: tablas de ocho clubes o más en las que cada uno juega diez partidos o más desde cero. El 31-dic-2026 eran 106. No tienen
fila, y se guarda el porqué:

| Motivo | Cuándo |
| --- | --- |
| `sin_medir` | Un grupo que empieza con puntos de la fase anterior, una tabla que suma dos torneos, una de menos de ocho clubes |
| `calendario_incompleto` | Faltan partidos en el calendario y no se pueden deducir (en una liga a una o dos vueltas se deducen: son los cruces que faltan) |
| `sin_historia` | La liga no llega a cien partidos conocidos |
| `terminada` | Ya se jugó todo |

Una liga sin reglamento escrito no tiene fila ni motivo. Donde el título se decide en una fase que aún no está en el calendario, la tabla dice quién
pasa a esa fase y nada del título.

### La Liga BetPlay (IA-698)

La DIMAYOR sortea las veinte fechas un mes antes de empezar y dice los días de cada una poco a poco; el proveedor lista una fecha cuando ya tiene sus
días. El 31-dic-2026 listaba una de las veinte del primer torneo de 2027, y así la tabla no tendría cifras casi hasta el final. El calendario sorteado
es público y está escrito en `config/competitions/drawn_calendars.yaml`: quién contra quién, dónde y en qué fecha. **Sirve solo para jugar lo que
falta**: nada se demuestra con él, ninguna página enseña un partido de ahí, y en cuanto el proveedor lista un partido manda el suyo.

Un calendario copiado con un error no entra: cada club tiene que jugar una vez por fecha, la mitad en casa, y verse con todos. Falta el reglamento de
2027, que la DIMAYOR publica en enero; con él, la Liga BetPlay tiene cifras desde la primera fecha. El título se decide en los cuadrangulares y la
final: hasta que estén en el calendario, la tabla dice quién se clasifica, no quién es campeón. Cada torneo nuevo necesita su calendario: el del
segundo de 2027 tiene su fecha en el calendario de lecturas.

## 4. Lo que se guarda

`intel.season_outlooks` (migración 0221, de solo añadido): una fila por lectura. La más nueva es la de ahora; la última de cada día hace la línea de la
temporada. `as_of` es el momento en que se sabía lo que dice; `rebuilt` marca los días pasados que se calcularon después, con los resultados de ese
día y nada posterior. Se leen con `season_outlook.newest` y `season_outlook.line`. Así es una fila, recortada (LaLiga, 31-dic-2026):

```json
{"tables": [{"key": "season.league", "name": "Primera División · League", "group": null, "size": 20, "matches_per_team": 38, "played": 172, "left": 208,
  "zones": [{"kind": "champion", "target": null, "first": 1, "last": 1, "conditional": false},
            {"kind": "continental", "target": "UEFA Champions League", "first": 1, "last": 4, "conditional": true}],
  "teams": [{"team": 121, "place": 1, "points": 51, "played": 18, "left": 20,
    "zones": [0.919, 1.0], "decided": [null, null], "places": [0.919, 0.0795, 0.0015, 0.0],
    "ends_with": {"low": 91, "mid": 98, "high": 105},
    "next": {"fixture": 9270, "home": false, "win": [0.9378, 1.0], "draw": [0.8987, 1.0], "loss": [0.8627, 1.0]}}]}],
 "without": []}
```

- `zones` de cada club va en el orden de `zones` de la tabla; `places`, del primer puesto al último.
- **Una cifra no es una prueba.** `decided` dice `in` u `out` solo cuando está demostrado pase lo que pase. Un `1.0` sin `in` se dice «más de 99 de
  cada 100», y un `0.0` sin `out`, «menos de 1».
- `conditional`: el puesto da esa copa si no cambia por quién gane la copa del país o una europea.
- En `next`, un resultado vale `null` si salió en menos de 100 de las temporadas jugadas.
- La medida de arriba, franja por franja, está en `config/competitions/season_outlook_record.json` (`season_outlook.record()`).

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
- Con pocas fechas jugadas las cifras son anchas, y así se muestran.
