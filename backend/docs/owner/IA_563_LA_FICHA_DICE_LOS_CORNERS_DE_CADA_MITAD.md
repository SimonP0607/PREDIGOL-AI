# IA-563 · La ficha dice los córners de cada mitad

**Estado (26-dic-2026): hecho en código y probado en local. Sin interruptor nuevo ni migración. Ningún lector ve nada nuevo y ningún pick cambia.**

Sexto eje del dueño, paso 3. De su respuesta del 25-dic-2026: «qué probabilidad hay para que haya córners al primer tiempo, cuántos córners al segundo tiempo… sin necesidad de una cuota, y que nosotros podamos establecer una cuota».

## Qué cambia

| Mercado | Antes | Ahora |
|---|---|---|
| Córners de la 1.ª mitad, más/menos (el único de córners por mitad que cotizan nuestras casas) | Precio, sin cifra nuestra | Cifra, cuota propia y cuota mínima en cada línea que se cotiza. Sin precio, de 1,5 a 8,5 |
| Córners de la 2.ª mitad, más/menos | Nada | Sin precio: cifra y cuota propia de 1,5 a 9,5 |
| Córners de cada equipo en cada mitad | Nada | Sin precio: cifra y cuota propia de 0,5 a 5,5 |

- **Cómo sale.** La familia «córners del partido» ya dice cuántos córners espera del partido y de cada equipo. Faltaba un dato: qué parte cae en cada mitad. Se midió y es una sola cifra: **el 47,25 % de los córners de un partido se saca en la 1.ª mitad**. Con ella, cada mitad sale de lo que la familia ya guarda.
- **No es un modelo de goles aplicado a córners.** Parte del modelo de córners, que tiene su propia medición, y le añade un reparto medido aparte.
- **No toca el código de las familias**, así que no les abre versión nueva.
- **Solo líneas de medio córner.** En las enteras unas casas devuelven la apuesta y otras la dan por perdida.
- **Sin precio también.** Los cinco mercados que ninguna casa nuestra cotiza salen en la ficha como «no se ofrece: sin cuotas», con su probabilidad y su cuota propia. Es lo que usted pidió para poder decir «no aparece en la casa, pero tiene valor».
- Solo se dice mientras la regla que liquida los córners por mitad está en vigor (lo está desde el 25-nov). Sin regla, la cifra no se podría comprobar y no sale.

## El reparto, medido

47.033 partidos de 95 competiciones con los córners de las dos mitades (1-ene-2024 a 25-dic-2026).

| Qué se midió | Resultado |
|---|---|
| Parte de los córners que cae en la 1.ª mitad | 47,24 % |
| Leído semana a semana durante un año (54 lecturas, cada una solo con lo anterior a ella) | Entre 47,24 % y 47,33 % |
| Por semestres | Entre 47,0 % y 47,7 % (algo menos de julio a diciembre: juegan otras competiciones) |
| Local · visitante | 47,5 % · 47,0 % |
| Una cifra por competición en vez de una para todas | No predice mejor (0,0004, con error 0,0003) |
| Esa cifra frente a repartir por mitades iguales | Predice mejor (0,0033, con error 0,0009) |
| Variación de la 1.ª mitad frente a repartir cada córner al azar con ese porcentaje | 1,05 veces |

Por eso es una sola cifra para todos los partidos: 47,25 %. `python -m scripts.ia_half_corners measure` la vuelve a medir cuando se quiera (un año entero, para que no pese qué competiciones están jugando) y avisa si se aparta más de medio punto: entonces toca versión nueva, con su medición.

## Se probó también un modelo propio, y no gana

Lo natural era preguntarse si los córners de una mitad merecen su propio modelo, ajustado solo con los córners de esa mitad. Se midió en los mismos 15.400 partidos de 12 meses:

| | Modelo propio de la mitad frente a esta lectura |
|---|---|
| Total de la 1.ª mitad | Igual (0,0001 mejor, con error 0,0008) |
| Total de la 2.ª mitad | Algo peor (0,0013, con error 0,0008) |
| Córners de cada equipo en una mitad | Peor (entre 0,0015 y 0,0026 en las líneas centrales, con error 0,0007) |

Una mitad tiene la mitad de los córners: un modelo de una sola mitad aprende de cada equipo con la mitad de la información. Se queda la lectura.

## Lo que acierta, línea por línea

Recorrido de 12 meses de la familia en los 16.537 partidos que tienen córners por mitad (18-dic-2025 a 25-dic-2026; últimos 60 días: 3.283). El reparto usado en cada semana es el que se conocía antes de ella. Error = diferencia entre lo dicho y lo ocurrido más un error de muestreo; la ficha usa el mayor de los dos periodos.

| Total, línea | 1.ª mitad: dijo → ocurrió | Error (12 meses · 60 días) | 2.ª mitad: dijo → ocurrió | Error (12 meses · 60 días) |
|---|---|---|---|---|
| 1,5 | 93,21 % → 93,27 % | 0,26 · 0,77 | 95,39 % → 95,80 % | 0,57 · 1,05 |
| 2,5 | 81,75 % → 82,26 % | 0,81 · 1,22 | 86,67 % → 87,26 % | 0,85 · 1,76 |
| 3,5 | 65,34 % → 66,57 % | 1,60 · 2,80 | 72,91 % → 73,84 % | 1,27 · 2,98 |
| 4,5 | 47,30 % → 48,67 % | 1,75 · 3,16 | 56,24 % → 57,07 % | 1,22 · 2,27 |
| 5,5 | 31,08 % → 32,24 % | 1,53 · 3,37 | 39,71 % → 41,12 % | 1,79 · 3,35 |
| 6,5 | 18,63 % → 19,58 % | 1,26 · 1,56 | 25,75 % → 26,90 % | 1,49 · 3,27 |
| 7,5 | 10,27 % → 10,78 % | 0,76 · 2,22 | 15,41 % → 16,50 % | 1,38 · 2,54 |
| 8,5 | 5,24 % → 5,65 % | 0,60 · 1,58 | 8,56 % → 9,32 % | 0,98 · 1,20 |

Por equipo, el error va de 0,9 a 3,0 puntos (el mayor, el local en la 1.ª mitad a 3,5 córners).

Qué dice:

- **Dice de menos: entre uno y dos puntos en 12 meses y algo más de tres en los últimos 60 días.** No es el reparto: es el nivel de la familia, que en 12 meses espera 9,64 córners por partido y salen 9,79, y que en los últimos meses se queda más corta. Con el nivel corregido con sus propios últimos 28 días (la versión reajustada que está propuesta y pendiente de su sí), la diferencia de los 12 meses no pasa de 0,6 puntos en ninguna línea.
- **El total de la 2.ª mitad no dice más que el promedio de la competición.** Medido contra ese promedio, la ganancia es cero. En la 1.ª mitad es pequeña, y por equipo es clara. Es un mercado donde el valor, si lo hay, vendrá de la información del partido y no de la cifra sola.
- Ninguna de estas cifras está calibrada. En la ficha salen como «con datos», no como «calibrada», y de ahí no puede salir un pick.

## Lo que gana la ficha

Fichas reales de partidos del 26-dic, leídas a las 12:50 a. m. (hora de Colombia) con el paquete de la rama, en solo lectura y con el catálogo medido esa noche (ver abajo). «Antes» es la ficha del 25-dic (IA-560); el cambio suma el de IA-562 (hándicap y par o impar de cada mitad).

| Partido | Con precio y con cifra | Sin precio y con cifra (cuota propia) | Con error medido | Con cuota mínima |
|---|---|---|---|---|
| Newcastle – Manchester City | 402 → 470 de 482 | 92 → 164 | 460 → 598 | 451 → 589 |
| Rotherham – Rochdale | 281 → 331 de 331 | 173 → 255 | 420 → 552 | 404 → 536 |
| Aldershot Town – Woking | 241 → 288 de 404 | 41 → 46 | 248 → 300 | 237 → 289 |

- En el Newcastle – Manchester City solo quedan sin cifra los tiros y los tiros a puerta (12 selecciones). En el Rotherham – Rochdale, ninguna.
- El Aldershot – Woking no gana nada de córners: la familia no dijo los córners de ese partido (su competición no tiene datos para ello), así que de sus mitades no se dice nada.
- Una fila de ejemplo, «más de 4,5 córners en la 1.ª mitad» del Newcastle – Manchester City: mejor cuota 1,80 (cinco casas), mercado 54,5 %, PrediGol 54,5 %, error medido 3,2 puntos, cuota propia 1,84, cuota mínima 1,95. La cuota que se ofrece queda por debajo de la mínima: no hay valor, y la ficha lo dice.
- Sin precio, «más de 4,5 córners en la 2.ª mitad» del mismo partido: 63,6 %, cuota propia 1,57, cuota mínima 1,63.

## El catálogo de mercados no se medía desde el 17-nov

El catálogo (`market-states-v1`, su decisión n.º 7) es la foto de qué mercados tienen regla, tres casas, modelo y calibrador. La que lee el producto se midió el 17-nov-2026. Para ella, los córners de la 1.ª mitad siguen siendo un mercado sin regla, y por eso la ficha no les pegaba la cifra a las cuotas.

Medido de nuevo el 26-dic con los mismos umbrales (solo lectura), cambian dos mercados de 342:

| Mercado | 17-nov | 26-dic | Qué vería el lector |
|---|---|---|---|
| Córners de la 1.ª mitad | No se ofrece: sin regla | Necesita datos: 151 partidos con precio, mediana de 4 casas | Mi parlay lo acepta con tres casas (lo que usted aprobó el 24-dic) |
| Doble oportunidad | En validación | Evaluable: tiene calibradores validados | En Probabilidades diría «Probabilidad de PrediGol», pero la página no guarda todavía esa cifra para el lector |

**Este PR no cambia la foto del producto**: lo de la doble oportunidad lo ve el lector y es decisión suya. La ficha, que solo ve usted, puede leerse con la medición nueva:

```
python -m scripts.ia_market_states report --json > catalogo.json
python -m scripts.ia_market_sheet show --fixture ID --catalogue catalogo.json
```

## Lo que no cambia

- Nada de lo que decide: los picks, las decisiones en sombra de las familias y el paquete de los agentes no leen la ficha.
- Las familias, sus versiones y lo que guardan.
- Lo que ve un lector, incluido el catálogo de mercados que lee el producto.

## Dónde está

- `backend/src/fbi/market/half_corners.py`: el reparto medido y la aritmética (pura, sin base de datos).
- `backend/src/fbi/api/services/market_sheet.py`: `corner_half_estimate`, para cada línea con precio y para las escaleras sin precio.
- `backend/scripts/ia_half_corners.py`: vuelve a medir el reparto (solo lectura).
- Pruebas: `backend/tests/unit/test_half_corners_ia563.py` y `backend/tests/integration/test_half_corners_ia563.py`.
- Para verlo: `python -m scripts.ia_market_sheet show --fixture ID` (solo lectura).
