# IA-582 · Cada cuenta con su partido (los córners, los tiros, las tarjetas y las faltas)

Sexto eje del dueño. Lo pidió el 26-dic-2026: «todo esto tiene que pasar antes por el cruce de los dos equipos, sus estadísticas… todo tiene que ir entrelazado».

## 1. Qué cambia

Hasta ahora cada cuenta se calculaba sola: los córners de un partido salían de los córners que sus dos equipos venían haciendo y recibiendo, y de nada más. Ahora cada una lee el partido entero:

| Qué mira | Qué hace |
|---|---|
| La fuerza de los dos equipos, la misma con la que se dice quién gana (`features.elo_ratings`), con el campo contado | El más fuerte hace más córners y más tiros de lo que dice su propio pasado, y recibe menos tarjetas. Un partido desigual tiene menos tarjetas y menos faltas |
| La propia cuenta, de los dos lados | Al que se le dicen muchos hace menos de los que se le dicen, y al revés |
| Otra cuenta del partido | Los tiros esperados, para los córners y los tiros a puerta. Las faltas esperadas, para las tarjetas y las amarillas |

Los goles no entran aquí. La cifra de quién gana y de los goles sale de la página, que ya usa esa misma fuerza. Comprobado en 4.043 partidos desde el 23-oct-2026: sumarle los tiros, los tiros a puerta o los córners esperados no la mejora (de −1,4 a +0,4 milésimas, error 0,7 a 1,2).

## 2. Cuánto mejora

Medido el 26-dic-2026 en los partidos de los últimos doce meses, cada uno dicho antes de jugarse. Milésimas de pérdida logarítmica por partido; más es mejor. «Hacia delante»: aprendido en los primeros seis meses y juzgado en los seis siguientes.

| Cuenta | Partidos | Mejora (error) | Hacia delante (error) | Cuánto mueve la cifra |
|---|---|---|---|---|
| Córners | 18.706 | +20,0 (1,5) | +21,0 (2,0) | de ×0,79 a ×1,22 |
| Tiros a puerta | 18.723 | +19,2 (1,4) | +22,4 (2,0) | de ×0,82 a ×1,22 |
| Tiros | 18.724 | +12,2 (1,2) | +14,6 (1,7) | de ×0,88 a ×1,11 |
| Tarjetas | 17.770 | +11,0 (1,1) | +11,1 (1,5) | de ×0,75 a ×1,16 |
| Amarillas | 17.770 | +9,9 (1,0) | +10,0 (1,4) | de ×0,76 a ×1,16 |
| Faltas | 18.231 | +5,6 (0,8) | +5,3 (1,2) | de ×0,91 a ×1,04 |

Para comparar: saber quién falta da de 3 a 8 milésimas (IA-578) y el cara a cara, 0,7 (IA-580).

**Frente a las casas.** En los mismos partidos, del 1-oct al 25-dic-2026, contra el consenso de tres casas o más sin su margen (Shin). Milésimas de pérdida logarítmica por línea: con signo más, PrediGol acierta menos que las casas; con signo menos, acierta más. Entre paréntesis, el error.

| Mercado | Al cierre: antes | Al cierre: ahora | Un día antes: antes | Un día antes: ahora | Partidos (cierre · un día antes) |
|---|---|---|---|---|---|
| Córners del partido | +2,2 (1,2) | +0,2 (1,0) | −1,1 (1,6) | −3,4 (1,4) | 5.177 · 3.692 |
| Córners del local | +9,8 (2,0) | +3,1 (1,3) | +3,8 (3,1) | −1,2 (2,0) | 4.794 · 1.839 |
| Córners del visitante | +7,1 (2,1) | +2,6 (1,4) | +6,2 (3,2) | −1,4 (2,1) | 4.788 · 1.828 |
| Quién saca más córners | +9,8 (1,7) | +3,9 (1,1) | +6,2 (2,2) | 0,0 (1,5) | 4.248 · 2.581 |
| Tarjetas del partido | +7,3 (4,2) | +0,9 (3,9) | −3,2 (7,7) | −6,7 (7,5) | 1.640 · 561 |

Al cierre, PrediGol iguala a las casas en los totales de córners y de tarjetas, y se queda un poco por detrás en los córners de cada equipo. Un día antes las iguala en todo, y en el total de córners acierta más. Eso no es una ganancia: la cuota que se paga lleva el margen de la casa, y aquí no se ha simulado ninguna apuesta. Los tiros no se pueden comparar todavía (345 partidos con tres casas).

## 3. Cómo se guarda y quién lo lee

- `fbi.familylevel.cross`: qué dice el partido de cada cuenta. Los números y su medición, en `cross.json`, que escribe `scripts/ia_family_cross.py`.
- `fbi.familylevel.match_job`: la última palabra sobre cada cuenta. Lee lo que las familias han guardado del partido, le aplica esto y, encima, quién falta (IA-578), y lo guarda aparte como `family-match-v1`. Cada tres horas para todos los partidos y cada cinco minutos para los que acaban de recibir sus alineaciones.
- Interruptor `FBI_FAMILY_MATCH`: `off`, `shadow` (se guarda y nadie lo lee) y `on` (lo lee la probabilidad al lado de cada cuota). Solo base de datos: no gasta proveedor ni modelo de lenguaje.
- Las líneas que ve el lector se midieron otra vez dichas así (`reader_lines.json`): pasan 928 de 973; antes, 920. Vuelven a decirse los totales de tiros a puerta de 7 a 10. Dejan de decirse quién recibe más tarjetas y más amarillas: el empate se queda 1,5 puntos corto, una centésima por encima del límite.

Lo que falta se deja fuera, no se supone: si un equipo tiene menos de diez partidos en la clasificación de fuerza, o falta la cuenta con la que se lee otra, esa cuenta se queda como la dice su familia.

## 4. Límites

- Es una relación medida, no una causa: que el favorito reciba menos tarjetas no dice por qué.
- La fuerza de un equipo sale de sus resultados. Un fichaje o un entrenador nuevo no la cambian hasta que juega.
- Un partido en campo neutral se cuenta sin ventaja de campo solo cuando la ficha del partido o la regla vigente lo dicen.
