# IA-580 · El cara a cara de los dos equipos, en las tarjetas

**Estado (26-dic-2026): en curso. Sin interruptor propio: va dentro de `FBI_FAMILY_LEAGUE` (IA-575), que está en sombra. Sin migración.**

Sexto eje del dueño: «todo esto tiene que pasar antes por el cruce de los dos equipos, sus estadísticas, su cara a cara […] las estadísticas en el cara a cara» (26-dic-2026).

## La pregunta

Las cifras de un partido salen de las estadísticas de cada equipo. ¿Lo que hicieron esos dos equipos en sus otros enfrentamientos dice algo que esas estadísticas no digan ya?

Se miró cada mercado con los partidos del último año, dichos antes de jugarse, y sus enfrentamientos de los cuatro años anteriores:

| Mercado | Partidos con enfrentamientos | ¿Añade algo? | Mejora en los partidos siguientes (milésimas) |
|---|---|---|---|
| Goles de cada mitad | 27.293 | No | 0,0 y −0,1 (error 0,1) |
| Córners | 17.235 | No | −0,3 (0,2) |
| Tarjetas | 17.021 | Sí, un poco | +0,68 (0,25) |
| Amarillas | 17.021 | Sí, un poco | +0,65 (0,25) |

En goles y córners, lo que pasó otras veces entre los dos ya está en las estadísticas de cada uno: meterlo otra vez estropea la cifra. En las tarjetas, un cruce que se calienta más de lo que tocaba vuelve a calentarse un poco.

## Cuánto

- Ejemplo: dos equipos con seis enfrentamientos, uno por año, y tres tarjetas de más en cada uno pasan de 4,5 tarjetas esperadas a 4,7.
- «De más» se mide contra lo que esos dos equipos daban y recibían en los partidos de alrededor, no contra la media de la liga.
- Pesan más los recientes: uno de hace diez años pesa la mitad. Con pocos enfrentamientos se mueve muy poco.
- El máximo visto en 17.021 partidos: un 11 % más o un 7 % menos.

## Qué cambia

- Las tarjetas y las amarillas que lee «Mercados» llevan el cara a cara encima del nivel de la semana y del de la liga. Los tiros y los córners no.
- La versión de esas tres cuentas pasa a `family-league-v2`. La v1 es del mismo día y no la leyó ningún lector.
- Las líneas se volvieron a medir así: pasan 920 de 973, las mismas de antes y una más.

## Dónde está

- `src/fbi/familylevel/pairs.py` (el cálculo), `src/fbi/familylevel/own.py` y `league.py` (dónde se aplica).
- `scripts/ia_family_pairs.py` (la medida). Pruebas: `tests/unit/test_family_pairs_ia580.py`, `tests/integration/test_family_league_ia575.py`.
