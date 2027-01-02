# IA-727 · El laboratorio de parlays contesta sus preguntas

**Estado: en producción desde el 2-ene-2027, 3:49 a. m. Sin migración ni interruptor. Solo lo ve usted, en el informe de los lunes.**

## Qué pasaba

El laboratorio tiene dieciséis preguntas escritas desde el 3 y el 4 de diciembre y arma unas 2.700 combinaciones al día. Con 31 días de datos no había contestado ninguna, y no iba a contestarlas nunca:

- Pide 200 grupos independientes de cada lado, y contaba como un solo grupo todas las combinaciones unidas por alguna selección en común. Con tantas combinaciones salidas de unos 80 partidos, una comparte con otra y esa con una tercera: todas las largas de un mes eran **un grupo**. Catorce de las dieciséis preguntas tenían 25 grupos o menos.
- El informe diario lee las últimas 50.000 combinaciones, que son 19 días, y pide 28.

## Qué cambia

Cambia qué combinaciones se cuentan. Las dieciséis preguntas, el momento en que se registró cada una, su medida, hacia dónde se esperaba la respuesta, los 200 de cada lado y los 28 días son los mismos.

1. **Ninguna comparte un partido con otra.** Día por día, en un orden que sale de su número y nunca de cómo terminó, se toma una de cada lado por turno, si no repite un partido ya tomado. Así 200 son 200.
2. **Para saber cuántas veces se ganan, solo cuentan las que se ganan o se pierden enteras.** Un hándicap de un gol o un total de tres devuelven lo apostado si el partido acaba en la línea. Una combinación con uno de esos cuenta como ganada sin haberlo sido. En los primeros 31 días, las de dos selecciones parecían ganarse 19,9 veces de 100 donde las casas esperaban 17,6; sin esas líneas, 18,0 y 18,0. Las preguntas de dinero cuentan todas.
3. **Cada pregunta se contesta una vez**, con los primeros días completos que llegan a la muestra. Ningún día de después cuenta. El margen se saca volviendo a sortear días enteros y la vara (0,05) se reparte entre las dieciséis.

La regla quedó escrita antes de mirar ninguna respuesta. Lo único que se contó fue cuántas hay.

## Cuánto falta

Contado con los días completos hasta el 27 de diciembre:

| Pregunta | De cada lado | Días |
|---|---|---:|
| ¿Los de 3 selecciones se ganan menos que los de 2? | 281 y 287 | 25 |
| ¿El método de antes exagera más con 4 o más selecciones que con 2? | 184 y 233 | 25 |
| ¿Exagera más con cuota final de 25 o más que entre 2,5 y 5? | 153 y 266 | 25 |
| ¿Los de varios días se ganan distinto que los de uno? | 336 y 356 | 25 |
| ¿Exagera menos con las reglas de la página que sin ellas? | 461 y 460 | 25 |
| ¿Exagera más con «ambos marcan» que sin él? | 356 y 358 | 25 |
| ¿Exagera más con hándicap que sin él? | 285 y 393 | 25 |
| ¿Exagera más con un total de goles que sin él? | 361 y 361 | 25 |
| ¿Se pierde distinto con las reglas de la página que sin ellas? | 505 y 508 | 25 |
| ¿Exagera menos con una selección que con 2? | 449 y 448 | 23 |
| ¿Exagera más con 6 selecciones o más que con 2 a 5? | 88 y 302 | 23 |
| ¿Exagera más donde decía 10 % o menos que donde decía 30 % o más? | 166 y 389 | 23 |
| ¿Los de cuota final menor de 2,5 se ganan más que los de 5 a 10? | 366 y 362 | 23 |
| ¿Exagera menos con doble oportunidad que sin ella? | 148 y 474 | 23 |
| ¿Los de 1 o 2 selecciones pierden menos que los de 4 o más? | 366 y 165 | 23 |
| ¿Dos cosas del mismo partido van distinto que dos de partidos distintos? | 0 y 746 | 25 |

«Exagera» se mide en puntos, como quedó escrito en diciembre: decir 3 % de lo que pasa 1 de cada 100 veces son dos puntos, y decir 24 % de lo que pasa 18 son seis. Una combinación larga puede exagerar en menos puntos y decir el triple de lo que pasa. Por eso cada respuesta trae lo que se decía y lo que se ganó en los dos lados.

A este paso, catorce contestan en los informes del 11 o el 18 de enero, y la de 6 selecciones o más, hacia el 1 de febrero. La última no puede contestarla el laboratorio: no calcula la probabilidad de dos cosas del mismo partido. Esa la mide el eje 10 por otro lado (`IA_726_PARLAYS_QUE_NACEN_DE_LA_LECTURA.md`).

## Qué le llega

- **En el informe de los lunes**, una sola conclusión con las que se contestaron esa semana: las que se cumplen, las que salieron al revés y las que no se ven. Cada una se dice una vez.
- **En su consola** (contrato C-23 1.2.0, campo `lab`): las dieciséis con lo que llevan, sin decir cómo van hasta que contestan, y una tabla de cómo fue cada clase de combinación en los últimos sesenta días. Por número de selecciones, por cuota final, por mercado, y de uno o varios días: lo que esperaban las casas, lo que se ganó, y de cada 100 puestas cuánto se perdió al lado de lo que anunciaban las cuotas.

## Qué no hace

- No reinicia nada ni toca las combinaciones guardadas. El informe diario del laboratorio sigue igual.
- No cambia un parlay, una cifra ni una regla. Lo que se cumple describe esa muestra, y lo que se haga con ello lo decide usted.

## Mirarlo a mano

Solo lectura, en el servidor: `python -m scripts.lab_answers` dice cuántas lleva cada pregunta y nada de cómo van.
