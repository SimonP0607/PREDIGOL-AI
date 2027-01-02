# IA-571 · La probabilidad al lado de cada cuota

**Estado (26-dic-2026): desplegado (#1151). Interruptor `FBI_READER_LINES`, apagado hasta que el dueño vea la muestra. Sin migración.**

Sexto eje del dueño. Su pedido del 26-dic-2026: «quiero que cada cuota tenga su probabilidad para enseñársela al lector, siempre y cuando pues pase por todos los análisis y todas las correcciones que se han hecho por este eje».

## Qué ve el lector

En «Antes del partido» y en «Mercados», la probabilidad de PrediGol salía solo en el resultado, en más o menos de 2,5 y en ambos marcan. El 26-dic, en 59 partidos con 20.373 cuotas, llevaban probabilidad 407: 2 de cada 100.

Con el interruptor encendido la lleva cada cuota cuya línea pasó su prueba: las demás líneas de goles, los hándicaps, la doble oportunidad, apuesta sin empate, los goles de cada equipo y de cada mitad, los córners del partido, de cada equipo y de cada mitad, las tarjetas y los tiros. La que no pasó sale con su cuota y sin porcentaje.

El diseño no cambia: es el mismo «NN % Probabilidad» que ya había.

## De dónde sale cada cifra

Una apuesta tiene una sola cifra en toda la página. En este orden:

| Mercado | De dónde sale |
|---|---|
| Resultado, más o menos de 2,5, ambos marcan | El pronóstico calibrado del partido. Igual que antes, al dígito |
| Córners, tarjetas y mitades que usted firmó | El número que ya enseña la página del partido |
| Las demás líneas de goles, los hándicaps, doble oportunidad, sin empate, goles de cada equipo | Una sola distribución de los marcadores posibles: la más cercana a ese pronóstico, movida lo mínimo para que diga exactamente su resultado, su 2,5 y su ambos marcan |
| Goles de cada mitad, descanso y final, mitad con más goles | La misma distribución. Cada gol cae en la primera mitad con una probabilidad del 44,5 %, medida en 139.209 partidos de cuatro años; desde IA-628, con seis números en vez de uno (`IA_628_LOS_GOLES_DE_CADA_MITAD.md`) |
| Córners, tarjetas, tiros | El modelo de cada familia con el nivel reajustado cada semana (IA-564, IA-567); en tarjetas, amarillas y tiros, también con el de su liga (IA-575). Donde hace falta, la forma corregida |
| Córners de cada mitad | Los del partido, repartidos con la parte que cae en cada mitad (IA-563) |
| Líneas enteras y de cuarto | De las medias líneas de al lado. Es la probabilidad de ganar sin contar lo que se devuelve, que es la que se compara con la cuota |

De ahí salen tres garantías: más de 1,5 nunca es menos probable que más de 2,5; las dos caras de una apuesta suman 100; y el hándicap −0,5 es la victoria.

**Las victorias del local por dos o más.** Al medir salió un fallo: la distribución decía que el local ganaría por dos goles o más el 25,6 % de las veces y ocurrió el 22,6 % (4.346 partidos, igual en noviembre que en diciembre). Dos números lo corrigen, aprendidos de los propios marcadores. Cada mitad de los partidos se juzgó con lo aprendido en la otra: la distancia baja de 2,9 puntos a 0,8. El resultado, el 2,5 y el ambos marcan del pronóstico no se mueven.

**Las mitades, atadas al partido.** Antes las decía un modelo propio que no miraba el pronóstico del partido ni el precio de las casas. Leídas de la distribución del partido aciertan bastante más, en los mismos 3.935 partidos: el error baja 24 milésimas por partido en el ganador de la primera mitad, 25 en el de la segunda y 51 en descanso y final, unas siete veces o más el margen de error. Y ya no se contradicen: el favorito del partido es también el favorito a llegar ganando al descanso.

## La prueba que pasa cada línea

Cada línea se comparó con partidos ya jugados, dicha como la diría producción ese día, solo con lo que se sabía antes. Pasa si, en cada una de sus opciones:

| Qué se mira | Límite |
|---|---|
| Partidos | 3.000 o más (en las mitades, en una de sus dos pruebas) |
| Distancia entre lo dicho y lo ocurrido, todo el recorrido | 1,5 puntos, y nunca más de la mitad de la propia cifra |
| La misma, en los últimos 60 días | 2,5 puntos |
| Distancia media por tramos de probabilidad | 2 puntos |
| Los dos extremos, por separado (desde IA-683) | 3 puntos, o la cuarta parte de lo que se dice; más que el azar y también en la mitad más reciente |

Las mitades pasan dos pruebas: lo que se diría antes del partido y, aparte, cómo caen los goles en cada mitad cuando ya se sabe el marcador final. Tienen que cumplir los límites en las dos.

Los límites se fijaron antes de mirar las líneas. El resultado de cada una viaja con el código en `src/fbi/market/reader_lines.json`: cuántos partidos, qué se dijo, qué ocurrió y si pasó.

**La forma.** Algunos modelos aciertan de media y se pasan de seguros en los extremos. A esos se les corrige la forma con dos números por línea, ajustados siempre con los partidos anteriores a los que se usan para juzgarla. Solo se queda si dice mejor los partidos que no había visto.

## Resultado (26-dic-2026)

Córners, tarjetas y tiros, con partidos del 18-dic-2025 al 25-dic-2026. Los goles, desde noviembre, que es cuando hay pronóstico calibrado guardado; cómo caen en cada mitad, con los 44.725 partidos del último año. **Pasan 485 de las 499 líneas medidas** (sin contar las que se leerían «0 %» o «100 %»).

| Mercado | Líneas que pasan | Partidos por línea | Distancia media (puntos) | La peor |
|---|---|---|---|---|
| Goles del partido: totales | 17 de 17 | 3.392 a 4.346 | 0,3 | 0,6 |
| Hándicap asiático del partido | 21 de 21 | 3.302 a 4.346 | 0,5 | 1,0 |
| Doble oportunidad y sin empate | 2 de 2 | 3.302 a 4.346 | 0,7 | 1,0 |
| Goles de cada equipo | 20 de 22 | 3.327 a 4.346 | 0,5 | 1,2 |
| Goles de cada mitad: totales | 20 de 20 | 2.766 a 4.223 | 0,5 | 1,0 |
| Goles de cada equipo en cada mitad | 27 de 28 | 2.737 a 4.223 | 0,4 | 1,4 |
| Ganador de cada mitad, doble oportunidad y sin empate | 6 de 6 | 2.529 a 4.223 | 0,7 | 1,2 |
| Hándicap de cada mitad | 28 de 28 | 2.529 a 4.223 | 0,3 | 1,1 |
| Ambos marcan en una mitad; par o impar | 4 de 4 | 4.223 | 0,5 | 1,1 |
| Descanso y final | 0 de 1 | 4.223 | 0,6 | 2,0 |
| Mitad con más goles | 3 de 3 | 4.223 | 0,6 | 1,2 |
| Córners: totales | 29 de 29 | 8.102 a 9.186 | 0,4 | 0,9 |
| Córners de cada equipo | 38 de 38 | 15.729 a 18.774 | 0,2 | 0,7 |
| Quién saca más córners | 2 de 2 | 9.186 | 0,2 | 0,3 |
| Córners de cada mitad | 78 de 78 | 6.417 a 16.537 | 0,4 | 1,3 |
| Tarjetas: totales | 17 de 17 | 15.220 a 18.590 | 0,3 | 0,6 |
| Tarjetas de cada equipo | 18 de 18 | 6.491 a 9.117 | 0,5 | 0,9 |
| Quién ve más tarjetas | 2 de 2 | 9.117 | 1,0 | 1,4 |
| Amarillas: totales, de cada equipo y quién más | 34 de 35 | 6.375 a 18.590 | 0,5 | 1,5 |
| Tiros: totales | 31 de 33 | 8.583 a 9.146 | 0,8 | 1,5 |
| Tiros de cada equipo y quién más | 48 de 48 | 17.172 a 18.724 | 0,4 | 1,0 |
| Tiros a puerta: totales | 12 de 19 | 8.329 a 9.190 | 0,7 | 1,3 |
| Tiros a puerta de cada equipo y quién más | 28 de 28 | 15.405 a 18.785 | 0,5 | 1,2 |

Las catorce que no pasan salen con su cuota y sin porcentaje:

- **Descanso y final.** Se dice que el local gana en los dos el 27,6 % de las veces y ocurrió el 25,7 %: 2 puntos, y el límite es 1,5. Las otras ocho opciones están a menos de 1. (Desde IA-597 cada una de las nueve pasa o no por sí sola: salen esas ocho.)
- **Tiros a puerta del partido, de 7 a 10.** El modelo dice 2 puntos de menos: separa demasiado los partidos de muchos tiros a puerta de los de pocos. Se arregla en el modelo, no en el límite.
- **Tiros del partido, 26 y 27, y dos amarillas del local.** Se quedan en el límite: una por la distancia (1,6 puntos) y dos por tramos (2,02 y 2,01).
- **Un gol de cada equipo (línea 1), y un gol del local en la 2.ª mitad.** A las dos primeras les faltan unos 100 partidos para los 3.000; la otra se pasa por tramos (2,3 puntos).

**Liga por liga.** Una línea puede pasar con todas las ligas juntas y fallar en una. Por eso las tarjetas, las amarillas y los tiros llevan además el nivel de su liga, y siete combinaciones de mercado y liga no se dicen (`IA_575_EL_NIVEL_DE_CADA_LIGA.md`).

## Lo que no se enseña

- «0 %» o «100 %»: ninguna de las dos es verdad. Desde IA-597, lo que casi nunca ocurre se dice «<1 %» y lo que casi siempre, «>99 %», donde eso se comprobó (`IA_597_CADA_CUOTA_CON_SU_PROBABILIDAD.md`).
- Un partido con datos en revisión o de una competición que no da para un modelo.
- Los goles, del partido y de cada mitad, cuando el pronóstico no está calibrado.
- Un mercado sin regla con la que comprobarlo después.
- Un mercado en una liga donde lo dicho y lo ocurrido no coinciden (IA-575).

## Lo que la cifra cruza y lo que no

Cruza el ataque y la defensa de los dos equipos, quién juega en casa, la forma reciente y la competición; en los goles del partido, también el precio de las casas.

**El cara a cara** se midió el 26-dic con cuatro años de enfrentamientos. En goles y córners no mejora la cifra: lo que pasó otras veces entre esos dos equipos ya está en las estadísticas de cada uno (27.293 y 17.235 partidos). En tarjetas sí ayuda un poco, y entra con el modelo de tarjetas. **Las bajas y las noticias** todavía no entran en el número: su primera medición es el 5-ene.

**Que la cifra sea fiel no quiere decir que le gane a la casa.** Una diferencia con la cuota no demuestra valor por sí sola. Ningún pick, parlay, crónica ni decisión lee estas cifras.

## Encender, apagar y vigilar

```
predigolctl switch set FBI_READER_LINES=on --why "…"    # enciende (también pide FBI_MARKET_PROBS encendido)
predigolctl switch off FBI_READER_LINES                 # vuelve a como estaba
python -m scripts.ia_reader_lines_score --days 7        # lo que se le dijo al lector contra lo que ocurrió (solo lectura)
```

Volver a medir (en un computador, con las historias exportadas; no toca el servidor):

```
python -m scripts.ia_reader_lines walk MEDIDA historia.csv.gz walk_MEDIDA.pkl
python -m scripts.ia_reader_lines measure --walks CARPETA --forecasts pronosticos.jsonl.gz --halves goles_1h.csv.gz goles_2h.csv.gz --corners corners_por_mitad.jsonl.gz
```

## Dónde está

- `src/fbi/market/reader_lines.py`: la puerta, la forma, las escaleras y el resultado. Puro.
- `src/fbi/market/reader_lines.json`: la medición de cada línea.
- `src/fbi/api/services/reader_lines.py`: lee lo guardado del partido y da la cifra de cada cuota.
- `src/fbi/api/services/market_probs.py`: C-14, que la pone al lado de su cuota.
- `src/fbi/forecasting/score_matrix.py` (`nearest`, `stating`, `half`): la distribución de goles más cercana a un pronóstico calibrado, la que lo dice al dígito y la de cada mitad.
- Contrato C-14 1.5.0: la cifra de una línea medida (`origin` `reader_lines-v1`) viaja también en un mercado que el catálogo tiene en calibración. El estado del mercado sigue diciendo si se puede ofrecer; la medición, si su cifra se puede leer.
