# IA-568 · Las faltas del partido y los tiros de cada mitad

**Estado (26-dic-2026): construido y probado. Migración 0200 (la vista de resultados aprende los tiros por mitad). Sin interruptor nuevo: las faltas se escriben con `FBI_FAMILY_OWN`, que ya está en sombra. Hoy solo lo ve el dueño, en la ficha.**

Sexto eje del dueño, punto 9.1: «faltas», «tiros y tiros a puerta». Su respuesta del 25-dic: «calcular la probabilidad de todo», con cuota o sin ella.

## Qué dice ahora la ficha

| Mercado | Líneas | Cuota de las casas |
|---|---|---|
| Faltas del partido | 14,5 a 34,5 | Ninguna de nuestras casas las da |
| Faltas de cada equipo | 6,5 a 17,5 | Ninguna |
| Quién comete más faltas | — | Ninguna |
| Tiros de la 1.ª y de la 2.ª mitad, total y por equipo | Total: 6,5 a 18,5 y 8,5 a 21,5 · equipo: 2,5 a 11,5 y 2,5 a 13,5 | Ninguna |
| Tiros a puerta de la 1.ª y de la 2.ª mitad, total y por equipo | Total: 1,5 a 7,5 y 1,5 a 8,5 · equipo: 0,5 a 4,5 y 0,5 a 5,5 | Ninguna |

Cada línea lleva la probabilidad de PrediGol, su cuota propia, el error medido y la cuota mínima con valor. El día que una casa cotice las faltas, su precio entra solo, como el de los tiros.

## De dónde salen

**Las faltas**: el mismo modelo que los tiros (IA-567): cuántas comete y cuántas provoca cada equipo en su competición, con el nivel de la semana.

**Los tiros de cada mitad**: los del partido repartidos con la parte que cae en cada mitad, como los córners (IA-563). Cada tiro cae en la 1.ª con la misma probabilidad. Medido con los partidos de los últimos 12 meses que tienen las cuatro cifras y suman bien:

| Cuenta | Partidos | 1.ª mitad: total | Local | Visitante |
|---|---|---|---|---|
| Tiros | 18.534 | 45,8 % | 46,2 % | 45,4 % |
| Tiros a puerta | 18.261 | 45,3 % | 45,5 % | 45,05 % |

`python -m scripts.ia_half_corners measure --count shots` (o `shots_on_target`) vuelve a medir la parte y avisa si se movió más de medio punto.

## La prueba

Con los límites de IA-571 y un año de partidos, cada semana solo con lo anterior a ella:

| Mercado | Partidos | Líneas que pasan | Distancia mayor |
|---|---|---|---|
| Faltas: total, equipos y quién comete más | 18.231 | 89 de 89 | 1,0 puntos |
| Tiros de la 1.ª mitad | 16.500 | 59 de 63 | 1,3 |
| Tiros de la 2.ª mitad | 16.500 | 61 de 73 | 1,4 |
| Tiros a puerta de la 1.ª mitad | 16.262 | 31 de 31 | 1,1 |
| Tiros a puerta de la 2.ª mitad | 16.262 | 31 de 37 | 1,2 |

No pasan las líneas del centro del total de la 2.ª mitad (tiros, 10,5 a 16,5; a puerta, 3,5 a 6): se dicen unos 2 puntos por debajo de lo que ocurre. En la ficha salen con el número del modelo, sin sello.

En cuatro competiciones las faltas se apartan más de lo que da el azar (`reader_lines.json`, `quiet`): ahí salen también sin sello.

## Con qué se comprueba

- Las faltas, con la regla `fouls_ft@v1`, que ya existía.
- Los tiros de cada mitad, con cuatro reglas nuevas (`shots_1h@v1`, `shots_2h@v1`, `shots_on_target_1h@v1`, `shots_on_target_2h@v1`). Una cifra se conoce si están las cuatro del partido y las dos mitades suman el total; la 2.ª mitad, además, si no hubo prórroga. La migración 0200 añade ocho columnas a la vista `market.fixture_outcomes`, detrás de todas las que había. No cambia ninguna tabla ni ninguna fila.

## Un cambio en los datos desde julio de 2026

Los tiros por partido fueron de 24,3 a 25,5 en los diez trimestres hasta junio de 2026, y 26,9 y 27,2 en los dos últimos. Subieron los tiros a puerta (de 8,4–8,8 a 9,1–9,4) y sobre todo los que van fuera (de 4,8–5,05 a 5,6–5,7 por equipo); los bloqueados, no. No está claro si cambió el juego o la forma de contarlos. El nivel de cada semana lo recoge; un modelo sin él se quedaría corto.

## Lo que no cambia

- Ningún lector ve nada nuevo: sin cuota no hay fila en Mercados.
- Los picks, Mi parlay y la crónica no las leen.

## Dónde está

- `src/fbi/market/half_counts.py`: la parte de cada mitad, de córners, tiros y tiros a puerta.
- `src/fbi/familylevel/own.py`: las faltas.
- `src/fbi/api/services/market_sheet.py` y `reader_lines.py`: quién las lee.
- `migrations/versions/0200_shots_by_half_outcomes.py` y `src/fbi/market/rules.py`: con qué se comprueban.
