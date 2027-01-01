# IA-584 · Lo que hace cada titular

**Estado (27-dic-2026): construido y probado. Nace apagado: `FBI_FAMILY_STARTERS`. Migración 0206 (`intel.starter_forecasts`). Solo lo ve el dueño; enseñarlo a un lector es su decisión n.º 7.**

Sexto eje del dueño, punto 9.1: los mercados de jugadores, «únicamente con datos y alineaciones suficientes».

## Qué dice

De cada titular, cuando salen las dos alineaciones oficiales (cerca de una hora antes del partido): si marca (uno o más, dos o más), si da una asistencia, si tira al arco una, dos o tres veces, si comete una a cuatro faltas y si ve tarjeta. Antes de la alineación no dice nada, y de los suplentes tampoco.

## De dónde sale

La cuenta esperada de un jugador son tres cosas multiplicadas:

1. **Lo que se espera de su equipo en ese partido**: sus goles, sus tiros al arco, sus faltas y sus tarjetas, las mismas cifras de Mercados, que ya cuentan con el rival y con quién falta.
2. **Su parte**: de lo que su equipo hace mientras él está en la cancha, cuánto hace él. Año y medio de partidos; los recientes pesan más (la mitad cada 300 días). Con pocos partidos manda la parte normal de su puesto.
3. **Sus minutos** cuando sale de titular.

De esa cuenta sale la probabilidad de cada línea. Cada semana se corrige con lo que ocurrió: por línea, por puesto y por competición.

## La prueba

Partidos del 1 de octubre al 27 de diciembre de 2026 (5,272 partidos), cada semana solo con lo que se sabía antes de ella. La prueba es la misma que se pide a una cifra de Mercados (IA-571): a 1,5 puntos o menos en total y a 2 o menos en cada tramo de cinco puntos con mil casos.

| Línea | Titulares | Dijimos | Ocurrió | Peor tramo (puntos) | El 10 % con más opciones: dijimos | Ocurrió |
|---|---|---|---|---|---|---|
| Marca | 114.119 | 9,7 % | 9,6 % | 0,9 | 31,0 % | 30,9 % |
| Marca dos o más | 114.119 | 1,0 % | 1,0 % | 0,5 | 5,7 % | 5,7 % |
| Da una asistencia | 114.119 | 7,3 % | 7,1 % | 1,7 | 17,1 % | 16,6 % |
| 1 tiro al arco o más | 106.498 | 25,9 % | 26,0 % | 1,6 | 63,1 % | 63,1 % |
| 2 tiros al arco o más | 106.498 | 6,9 % | 7,0 % | 1,7 | 27,5 % | 28,2 % |
| 3 tiros al arco o más | 106.498 | 1,7 % | 1,8 % | 1,0 | 9,5 % | 9,4 % |
| 1 falta o más | 106.390 | 56,2 % | 56,4 % | 0,9 | 79,4 % | 79,4 % |
| 2 faltas o más | 106.390 | 24,9 % | 25,0 % | 1,1 | 48,2 % | 48,2 % |
| 3 faltas o más | 106.390 | 8,8 % | 8,9 % | 0,8 | 23,1 % | 22,9 % |
| 4 faltas o más | 106.390 | 2,7 % | 2,6 % | 0,2 | 9,1 % | 8,8 % |
| Ve una tarjeta | 109.648 | 15,5 % | 15,6 % | 0,5 | 26,1 % | 26,1 % |

Las once pasan. «2 faltas o más» no se dice en la segunda división de Bélgica: ahí se aparta más de lo que da el azar.

En «Da una asistencia», el tramo de 20 a 25 % tiene unos 1.400 casos y se mueve entre 1,7 y 2,3 puntos según cuánto pese el puesto; el azar solo ya da 1,1. Es la línea que más hay que mirar en el marcador.

## Un titular con dos números (IA-680, 31-dic-2026)

El proveedor lleva a algunos jugadores con un número en la alineación oficial y con otro en sus cifras. Buscado por el número de la alineación, un titular con meses de partidos era un desconocido: de los 187 que hubo en los 75 días hasta el 30 de diciembre, 165 no tenían ni un solo partido con ese número. Ahora se le suma lo que hizo con los dos, con la misma regla que dice quién es quién en lo demás de la página (`two-numbers-v1`): el mismo nombre dentro de su equipo, solo si es de uno solo, y nunca si los dos números estuvieron alguna vez en la misma alineación.

Medido en esos 187, con lo que se sabía antes de cada partido:

| | Casos | Pasó | Se esperaba antes | Se espera ahora | Mejora (milésimas) |
|---|---:|---:|---:|---:|---|
| Tiros al arco | 178 | 49 | 58,8 | 54,5 | 72,3 ± 17,0 |
| Faltas | 181 | 172 | 182,0 | 175,9 | 61,3 ± 16,6 |
| Goles | 118 | 13 | 17,6 | 16,1 | 16,9 ± 10,7 |
| Tarjetas | 151 | 26 | 28,7 | 27,5 | 4,6 ± 4,2 |
| Asistencias | 93 | 15 | 12,2 | 11,8 | 1,5 ± 8,8 |

## Lo que no se dice

**Los tiros en total de un jugador: no evaluable.** La fuente los cuenta sin los bloqueados: los de todos los jugadores suman tres de cada cuatro tiros de su equipo. Las casas cobran ese mercado con los bloqueados dentro. Y la forma de contarlos cambió dos veces entre septiembre y diciembre.

Tampoco se dicen los tiros al arco ni las faltas en una competición cuyos últimos partidos no los traen (menos de 8 de cada 10 en 90 días). Desde octubre pasa en la 3. Liga alemana, la K League 1 y la Premier League de Ucrania.

## Qué fallaba en el modelo anterior

`player-engine-v2` (IA-129, en sombra desde noviembre) decía que un titular marcaba el 14,0 % de las veces, y marcaba el 10,7 %. Hasta septiembre de 2026 la fuente dejaba **vacía** la cuenta de un jugador cuando era cero (6 de cada 10 en los tiros), y aquel modelo apartaba el vacío con sus minutos: contaba solo los días buenos. Aquí un vacío es un cero, si ese partido trae la cuenta de alguien.

## Dónde se guarda y quién lo lee

`intel.starter_forecasts`, solo de añadir: una fila por titular, cuenta y momento, con lo que se esperaba de su equipo, su parte, sus minutos, la probabilidad de cada línea y la semana con que se corrigió (`models.model_versions`, modelo `family-starters`). Si una alineación se corrige, se dice otra vez. Ninguna página, pick, parlay ni crónica la lee.

- `python -m scripts.ia_starters show PARTIDO`: lo que se dijo de cada titular y, si ya se jugó, lo que hizo.
- `python -m scripts.ia_starters score --days 14`: lo dicho y lo ocurrido, línea a línea.

## Encender y apagar

| Interruptor | Valores | Qué hace |
|---|---|---|
| `FBI_FAMILY_STARTERS` | `off` (de nacimiento), `shadow` | Con `shadow`, el trabajo `family_match`, que mira cada 5 minutos qué alineaciones han llegado, dice y guarda lo de cada titular. Necesita `FBI_FAMILY_MATCH` en `shadow` u `on` |

Apagarlo no borra nada.

## Lo que sigue

- Una semana guardando, y el marcador en la hoja del dueño (4-ene-2027).
- Con su sí: la probabilidad al lado de cada cuota de jugador, con cuotas de tres casas o más, y el contrato para UX.
- Volver a medir: `ia_starters export`, `walk` y `learn` (los pasos están en el propio script). Una medida nueva es un archivo nuevo, y la corrección vuelve a empezar de él.
