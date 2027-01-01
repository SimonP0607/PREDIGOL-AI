# IA-704 · Qué hubo de cada cosa que se esperaba

**Octavo eje.** Responde a una pregunta literal del dueño (31-dic-2026): «que hubo muchos goles en un partido donde no se esperaban goles, o en un partido donde ambos no marcaban y sí marcaron, o sea, ¿por qué se dio? Por los goles esperados, por los corners, por los ataques, tiros a puerta, tiros, posición de la pelota».

Las ocho preguntas de la cuenta del partido miran al favorito que no ganó. Ninguna miraba los goles, los córners o las tarjetas que no llegaron, o que llegaron de más.

## Qué se ve

En la cuenta de cada partido, debajo de cada cosa que la página decía, hay dos frases:

- **Lo que hubo.** «Más de 2,5 goles · 61 % · sí: 4 goles. Las ocasiones daban para 2,13 goles entre los dos, con 8 tiros al arco: entraron unos dos más de los que daban.»
- **Lo que suele verse**, cuando se cumple y cuando no: «Cuando la página ve más probable que haya más de 2,5 goles y los hay, las ocasiones dan para 3,44 de promedio y hay 10,9 tiros al arco; cuando no, para 2,60 y 8,0 (3.033 partidos).»

| Lo que se esperaba | Lo que se pone al lado |
|---|---|
| Quién gana | Para cuántos goles daban las ocasiones de cada uno |
| Más o menos de 2,5 goles | Las ocasiones y los tiros al arco de los dos, y si entraron más o menos goles de los que daban |
| Si marcan los dos | Las ocasiones y los tiros al arco del que no marcó; si marcaron los dos, del que tuvo menos |
| Los córners | Los tiros |
| Las tarjetas | Las faltas y las expulsiones |
| Los goles antes del descanso | Nada: nadie da las ocasiones de cada tiempo |

Donde la fuente no da tiros ni ocasiones (18 de 59 competiciones), no se dice nada. Si el partido siguió después del minuto 90, las cifras son de todo el partido, la frase lo avisa y no se comparan con lo que suele verse. Un autogol no sale de ninguna ocasión: se cuenta aparte.

**Cuando los 90 minutos no lo decidieron (IA-710).** Lo que la página dice es de los 90 minutos, y así se escribe lo que pasó: «empataron en los 90 minutos». Al lado de quién ganaba va cómo terminó: «Después, Kashima ganó en los penaltis, 4-3.» Visto en la final de la Copa del Emperador del 1 de enero de 2027, cuya cuenta decía «Gana Kashima: no; empataron» y nada más.

Lo mismo sirve antes del siguiente cruce de los dos: la memoria del club dice cuándo se vieron por última vez, cómo quedó y para cuánto daban las ocasiones de cada uno (IA-705).

## Lo medido

Antes de escribir una frase se preguntó a los partidos qué acompaña a cada cosa. Goles y quién gana: los 6.301 partidos con cifra calibrada del 15 de octubre al 30 de diciembre de 2026. Córners y tarjetas: 19.048 partidos de un año, semana a semana.

| La página veía más probable | | Se cumplió | No se cumplió |
|---|---|---|---|
| Más de 2,5 goles | Ocasiones, para cuántos goles | 3,44 | 2,60 |
| | Tiros al arco | 10,9 | 8,0 |
| Menos de 2,5 goles | Ocasiones | 2,18 | 2,93 |
| | Tiros al arco | 7,0 | 9,6 |
| Marcan los dos | Ocasiones del que menos tuvo | 1,16 | 0,82 |
| No marcan los dos | Ocasiones del que menos tuvo | 0,65 | 0,93 |
| Córners por encima de la línea | Tiros | 27,1 | 24,2 |
| Córners por debajo | Tiros | 25,2 | 28,2 |
| Tarjetas por encima | Faltas · una expulsión, de cada 100 partidos | 25,1 · 24 | 22,4 · 6 |
| Tarjetas por debajo | Faltas · una expulsión | 23,5 · 13 | 26,5 · 35 |

**De los partidos en que se esperaban más de 2,5 goles y no los hubo, en 51 de cada 100 las ocasiones sí daban para 2,5 o más.** En los otros 49 no hubo ocasiones. Cuando se esperaban menos y hubo más, en 65 de cada 100 las ocasiones daban para ellos.

**Se repite.** Las mismas cuentas en las dos mitades de las fechas (hasta el 21 de noviembre y desde el 22): ocasiones 3,43 y 3,45 cuando se cumple; 2,60 y 2,59 cuando no.

## Lo que no acompaña

- **Los córners, la posesión y la expulsión** son los mismos en los partidos con los goles que se esperaban y en los demás: 10,1 córners y 10,3; una expulsión en 18 de cada 100 y en 17.
- **El gol temprano, el penalti, el autogol y el gol del final** aparecen más donde hay más goles, y solo por eso. De cada 100 goles, 12,6 llegan antes del minuto 15 cuando se cumplen los más de 2,5, y 12,7 cuando no; de penalti, 7,0 y 7,4; en propia puerta, 2,9 y 3,3.

Por eso no están en la frase: quedan en la historia del partido, con su minuto.

## Lo que no hace

- **No dice por qué.** Dice lo que se vio y lo que suele verse, cada cosa con su cifra.
- No mueve ninguna probabilidad, ningún pick ni ningún umbral: se conoce después del partido.
- No cambia la regla de lo inesperado (20 % o menos) ni las ocho preguntas.

## Dónde está

`fbi/api/services/aftermath/seen.py` (pura) con sus frecuencias en `rates.json` (`account-rates-v3`, `seen`). Contrato C-20, versión 1.1.0: `expected.items[].seen` y `.usual`. Vale también para las cuentas ya hechas, porque se arma al leerlas con lo que guardaron. Las mediciones están en la carpeta del octavo eje de Intelligence (`goles/` y `cuenta/frecuencias_3.py`).
