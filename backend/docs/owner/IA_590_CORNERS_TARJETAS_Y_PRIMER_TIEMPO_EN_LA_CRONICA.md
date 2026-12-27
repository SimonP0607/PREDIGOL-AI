# IA-590 · La crónica habla también de córners, tarjetas, tiros y primer tiempo

**Estado (27-dic-2026): escrito, probado en local y leído con los partidos de ese día en producción (solo lectura). Sin migración ni interruptor nuevo: vive en los dos párrafos que ya están encendidos.**

## Qué pidió el dueño

26-dic-2026: «que no se te salte nada» y «todo tiene que ir entrelazado, tanto el análisis del mercado, la crónica, las noticias y el pick». «Mercados a mirar» y «Qué puede esperarse» solo hablaban de goles. Fecha prometida: 30-dic-2026.

## Qué dice ahora

**En «Mercados a mirar»**, después de los goles y del ambos marcan, con las reglas que el dueño aprobó el 23-dic (los dos equipos con 7 o más de 10, o los dos con 3 o menos) y una más: los dos tienen que alejarse 15 partidos de cada 100 de lo habitual en su competición. Sin ella, en una liga donde 64 de cada 100 partidos llegan al descanso con un gol o ninguno, «7 de 10» sería lo de siempre.

| Caso | Qué dice |
|---|---|
| Los dos coinciden en un recuento (dos como mucho, los más claros) | En cuántos de los últimos 10 partidos de cada uno pasó, la media por partido, lo habitual en su competición y qué pasó después en partidos así |
| No coinciden en ninguno | Una frase con lo que dejaron de media los últimos 10 partidos de cada uno |
| La competición no da un recuento en 50 partidos o más | De ese recuento, nada |

**En «Qué puede esperarse»**, una frase con el pronóstico calibrado de PrediGol de córners, tarjetas y goles antes del descanso. Es la misma cifra que lleva la cuota en «Mercados», y sale el día que esa cifra se enciende para los lectores (`FBI_READER_LINES`, 28-dic). Si los últimos partidos de los dos equipos apuntan a lo mismo, o a lo contrario, lo dice.

## Con qué línea se compara

Con la de cada competición, no con una para todo el fútbol: la que parte en dos sus partidos del último año. En la A-League son 10,5 córners; en la Serie B italiana, 9,5; en Bélgica, 3,5 tarjetas; en la segunda de Portugal, 5,5. Una sola línea contaría la liga y no a los dos equipos, que es lo que enseñó el recuento de los goles (IA-538).

## Qué pasó después en partidos así

Contado el 27-dic-2026 sobre los 139.227 partidos terminados de las competiciones que PrediGol sigue (del 20-dic-2022 al 26-dic-2026; se suman los jugados desde julio de 2024, con la línea y lo habitual de cada competición tal como se conocían ese día).

| Los dos equipos llegan con… | Partidos | Volvió a pasar | Lo habitual allí | Diferencia | En cada mitad del tiempo |
|---|---|---|---|---|---|
| Muchos tiros | 2.872 | 68 de cada 100 | 51 | +17 | 65 y 69 |
| Pocos tiros | 2.062 | 65 | 51 | +15 | 66 y 63 |
| Pocas tarjetas | 1.689 | 60 | 52 | +8 | 58 y 62 |
| Muchas tarjetas | 1.270 | 58 | 52 | +6 | 59 y 56 |
| Muchos córners | 1.622 | 56 | 51 | +5 | 54 y 58 |
| Pocos córners | 1.606 | 56 | 51 | +5 | 56 y 57 |
| Primeros tiempos con goles | 946 | 65 | 60 | +5 | 62 y 67 |
| Primeros tiempos con pocos goles | 2.150 | 63 | 59 | +4 | 64 y 62 |

- Los ocho se cumplen en las dos mitades del tiempo. El de los primeros tiempos con goles **no se dice**: son 946 partidos y hacen falta 1.000.
- La frase dice el peso de cada uno: desde 10 puntos, «el antecedente pesa, aunque no decide el partido»; desde 4, «acompaña, pero no decide»; con menos, «la diferencia es pequeña».
- Esto no dice que haya valor en la cuota: las casas también conocen los tiros y los córners de cada equipo.

## Cómo se lee: los 41 partidos con ficha del 27 y del 28-dic

Leídos uno a uno con el código de esta entrega y los datos de producción (solo lectura). En 11 los dos equipos coinciden en un recuento; en los otros 30 la crónica dice lo que dejó de media cada uno. Contados otra vez aparte, con los partidos exportados el día anterior: 251 de las 268 cifras de equipo salen iguales y las otras 17 se explican (dos partidos de copa cuyos datos no estaban en la copia y seis equipos de la segunda de Portugal con menos de 10 partidos con ese dato en los últimos 400 días); las 134 líneas de competición, iguales.

> **Modena – Palermo (Serie B).** «Donde sí coinciden es en los pocos córners: hubo menos de 9,5 en 7 de los últimos 10 partidos de Modena y en 7 de los últimos 10 de Palermo (8,2 y 7,9 por partido), por encima de lo habitual en su competición (50 de cada 100). Cuando dos equipos llegaron así, volvió a pasar en 56 de cada 100 partidos (1.606 desde julio de 2024), por 51 en general: el antecedente acompaña, pero no decide el partido.» Y en «Qué puede esperarse»: «En otros mercados, espera menos de 10,5 córners (unas 6 de cada 10 veces, como apuntan sus últimos partidos) y que no haya más de un gol antes del descanso (entre 6 y 7 de cada 10).»

> **Coventry – Chelsea (Premier).** «Los últimos 10 partidos de Coventry dejaron de media 9,9 córners y 2,7 tarjetas, y los de Chelsea, 9,8 y 5,9: ni ahí ni en tiros ni en goles del primer tiempo hay un patrón común.»

La misma idea se dice de dos maneras cuando no hay patrón y de tres al hablar de lo que se espera, según el partido, para que las crónicas de una misma jornada no se lean iguales.

## Reglas

| Regla | Detalle |
|---|---|
| Quién lo escribe | El código, en las crónicas del modelo y en las básicas. Ningún modelo recibe estos datos: no cuesta nada |
| Qué se guarda | El bloque `count_form` del paquete del partido (`fbi.ai.count_form`), con la línea, lo habitual y los 10 de cada equipo tal como se conocían en ese momento |
| Un partido con prórroga | Sus córners, tarjetas y tiros no cuentan: el proveedor los da de los 120 minutos y esos mercados acaban a los 90 |
| El recuento de qué pasó después | `config/chronicle/count_patterns.yaml`. Se deja de decir a los 200 días si nadie lo mide otra vez (`python -m scripts.count_patterns measure`), o si se contó sobre menos de 1.000 partidos |
| Lo que no hace | No es un pronóstico ni un juicio sobre la cuota, y la última frase del párrafo lo dice. Ningún pick lee nada de esto |
| Referencias nuevas para la web | `P:markets.corners`, `.cards`, `.shots`, `.goals_1h` y `.counts`; `P:forecast.corners`, `.cards` y `.goals_1h` |
