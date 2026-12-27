# IA-575 · El nivel de cada liga en las tarjetas y los tiros

**Estado (26-dic-2026): desplegado (#1151). Interruptor `FBI_FAMILY_LEAGUE`: en sombra desde el despliegue, y antes que `FBI_READER_LINES`. Sin migración.**

Sexto eje del dueño: «no tratar a todos los mercados por igual en todas las ligas» (25-dic-2026).

## Qué se encontró

La probabilidad al lado de cada cuota (IA-571) se prueba con los partidos de todas las ligas juntas. Una línea puede pasar así y fallar en una liga: lo que se dice de más en unas tapa lo que se dice de menos en otras. Se leyó cada mercado liga por liga, un año entero, en su línea del medio:

| Mercado | Partidos | Ligas (100 partidos o más) | Diferencia entre ligas antes | Con el nivel de cada liga |
|---|---|---|---|---|
| Córners | 18.774 | 70 | 1,1 | No lo necesita |
| Tarjetas | 18.590 | 68 | 2,1 | 1,1 |
| Amarillas | 18.590 | 68 | 2,3 | 1,3 |
| Tiros | 18.724 | 67 | 2,1 | 1,2 |
| Tiros a puerta | 18.785 | 69 | 1,4 | No mejora: se queda sin él |

La diferencia vale 1 cuando es solo azar y 2 cuando es el doble de lo que daría el azar. En los goles del partido, con las ligas que tienen 40 partidos o más desde noviembre, está entre 0,9 y 1,3: ahí no se ve nada, y se vuelve a mirar cuando haya más.

Ejemplos, en puntos de probabilidad:

| Liga | Línea | Partidos | Se decía | Ocurrió | Se dice ahora |
|---|---|---|---|---|---|
| Segunda División (España) | Más de 5,5 tarjetas | 445 | 41,4 % | 51,5 % | 45,3 % |
| Bundesliga (Alemania) | Más de 4,5 tarjetas | 286 | 39,1 % | 31,1 % | 36,6 % |
| Ligue 2 (Francia) | Más de 3,5 tarjetas | 277 | 54,5 % | 60,6 % | 57,7 % |
| Eliteserien (Noruega) | Más de 27,5 tiros | 232 | 48,4 % | 58,6 % | 51,2 % |
| Super League 1 (Grecia) | Más de 24,5 tiros | 228 | 47,7 % | 39,9 % | 45,3 % |

## Qué hace

A las tarjetas, las amarillas y los tiros les pone, encima del nivel de la semana (IA-564, IA-567), el de su propia liga: lo que ocurrió entre lo que se había dicho en sus partidos de las últimas 18 semanas.

- Los partidos recientes pesan más: uno de hace 60 días pesa la mitad.
- Con pocos partidos se mueve poco: 60 partidos imaginarios tiran del número hacia «como está». Una liga con 40 partidos en ese tiempo se corrige un tercio del camino; una con 150, la mitad.
- Se mide cada lunes, solo con lo ya jugado, y queda registrado para toda la semana.

**Por qué no se corrige del todo.** Una liga juega pocos partidos y su media baila. Corregir más deprisa hacía decir peor los partidos siguientes.

**Qué gana.** En los partidos que vinieron después, el error baja 0,9 milésimas por partido en tarjetas y amarillas y 2,3 en tiros (dos y cuatro veces el margen de error). En córners y en tiros a puerta no baja, y por eso no lo llevan.

## Dónde no se dice

Aun así hay ligas donde lo dicho y lo ocurrido no coinciden. Si se separan más de un 5 % y más de lo que explica el azar, ese mercado sale en esa liga con su cuota y sin porcentaje. Hoy son siete casos:

| Liga | Mercado | Partidos | Ocurrió frente a lo dicho |
|---|---|---|---|
| Segunda Liga (Portugal) | Córners | 114 | 8 % menos |
| Segunda Liga (Portugal) | Tiros | 114 | 8 % más |
| Segunda Liga (Portugal) | Tiros a puerta | 114 | 14 % más |
| K League 1 (Corea del Sur) | Tiros | 126 | 8 % menos |
| Premier League (Ucrania) | Tiros | 103 | 7 % menos |
| Premier League (Ucrania) | Tiros a puerta | 113 | 9 % menos |
| Bundesliga (Alemania) | Tiros a puerta | 293 | 5 % más |

La lista viaja con la medición (`reader_lines.json`, `quiet`) y cambia cada vez que se vuelve a medir.

## Quién lo lee

Solo la probabilidad al lado de cada cuota. Ningún pick, parlay, crónica ni decisión. La versión con el nivel de la semana solo (IA-564) sigue guardándose al lado de cada familia para la decisión del 9-ene.

Con `FBI_FAMILY_LEAGUE` apagado, las tarjetas, las amarillas y los tiros salen con su cuota y sin porcentaje: el lector nunca recibe una cifra dicha de otra manera que la que se midió.

## Encender, apagar y volver a medir

```
predigolctl switch set FBI_FAMILY_LEAGUE=shadow --why "…"   # guarda las tres cuentas con el nivel de su liga
predigolctl switch off FBI_FAMILY_LEAGUE                    # deja de guardarlas
python -m scripts.ia_reader_lines leagues --walks CARPETA --names ligas.jsonl   # el error de cada liga, en un computador
```

Medir una semana cuesta unos cuatro minutos por cuenta en el servidor, una vez por semana. Si una pasada llega tarde, la cuenta que falte se mide en la siguiente.

## Dónde está

- `src/fbi/familylevel/level.py` (`leagues_at`): el nivel de cada liga. Puro.
- `src/fbi/familylevel/league.py`: las tres cuentas y su versión, `family-league-v2` (la v1, del mismo día, no llevaba el cara a cara de las tarjetas: IA-580).
- `src/fbi/familylevel/own.py` (`Edition`): la semana, su registro y la pasada.
- `src/fbi/market/reader_lines.py` (`LEAGUE_LIMITS`, `Gate.quiet`): dónde no se dice un mercado.
- `scripts/ia_reader_lines.py` (`leagues`): la lectura liga por liga.
