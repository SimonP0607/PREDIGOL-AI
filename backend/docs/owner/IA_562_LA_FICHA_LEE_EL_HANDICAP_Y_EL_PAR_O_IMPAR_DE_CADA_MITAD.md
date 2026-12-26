# IA-562 · La ficha lee el hándicap y el par o impar de cada mitad

**Estado (26-dic-2026): hecho en código y probado en local. Sin interruptor ni migración. Ningún lector ve nada nuevo y ningún pick cambia.**

Sexto eje del dueño, paso 3 del orden que aprobó el 25-dic-2026: los mercados que nuestras casas cotizan y de los que PrediGol no decía nada. De su respuesta de ese día: «La idea aquí es calcular la probabilidad de todo», con cuota o sin ella.

## Qué cambia

| Mercado | Antes | Ahora |
|---|---|---|
| Hándicap asiático de la 1.ª mitad y de la 2.ª | Precio de nuestras casas, sin cifra nuestra | Cifra, cuota propia y cuota mínima en cada línea que se cotiza (medias, enteras y de cuarto). Sin precio, de −1,5 a +1,5 para cada equipo |
| Par o impar de goles de cada mitad | Precio, sin cifra | Cifra, cuota propia y cuota mínima, con precio o sin él |

- **No es un modelo nuevo y no se guarda nada nuevo.** La familia «goles por mitad» ya dice cuántos goles espera de cada equipo en cada mitad. De esas dos medias sale la distribución entera, y de ella el hándicap y el par o impar, con la misma aritmética de la familia: una prueba las mantiene iguales línea por línea, y deja de leer el día que la familia cambie de distribución.
- **No toca el código de las familias**, así que no les abre versión nueva: su medición semanal sigue sin cortes.
- **Coincide con lo que la familia sí guarda** del mismo partido: el hándicap −0,5 es «gana esa mitad» y el hándicap 0 es el «empate no apuesta» de la mitad (comprobado en las pruebas, a cuatro decimales).
- La ficha (IA-559) es del dueño: ningún lector la ve.

## Lo medido

Recorrido de 12 meses de la familia (18-dic-2025 a 25-dic-2026: 29.820 partidos; últimos 60 días: 5.571). Hándicap: parte de la apuesta que gana el local con esa línea. Error = diferencia entre lo dicho y lo ocurrido más un error de muestreo; la ficha usa el mayor de los dos periodos.

| Línea del local | 1.ª mitad: dijo → ocurrió | Error (12 meses · 60 días) | 2.ª mitad: dijo → ocurrió | Error (12 meses · 60 días) |
|---|---|---|---|---|
| −2,5 | 2,20 % → 2,49 % | 0,38 · 0,86 | 3,35 % → 3,77 % | 0,52 · 1,43 |
| −1,5 | 9,83 % → 10,23 % | 0,58 · 1,23 | 12,54 % → 13,61 % | 1,27 · 1,99 |
| −0,5 | 33,25 % → 33,63 % | 0,65 · 0,92 | 36,16 % → 37,48 % | 1,61 · 2,15 |
| +0,5 | 74,91 % → 74,50 % | 0,66 · 1,24 | 72,58 % → 71,79 % | 1,04 · 2,36 |
| +1,5 | 93,84 % → 93,45 % | 0,54 · 1,08 | 91,95 % → 90,87 % | 1,25 · 2,14 |
| +2,5 | 98,86 % → 98,69 % | 0,23 · 0,50 | 98,18 % → 97,85 % | 0,42 · 0,78 |
| Total impar | 45,20 % → 45,59 % | 0,68 · 0,74 | 47,25 % → 47,76 % | 0,80 · 1,91 |

Qué dice:

- La 1.ª mitad queda a menos de un punto en 12 meses. La 2.ª, entre uno y dos: la familia dice de menos sus goles (3 % bajo, ya medido en IA-560) y eso mueve el hándicap. Es lo que corregiría el reajuste semanal del nivel, que está propuesto y pendiente de su sí.
- El empate de la 2.ª mitad (la devolución en la línea 0) lo dice de más: 36,4 % dicho, 34,3 % ocurrido.
- Ninguna de estas cifras está calibrada. En la ficha salen como «con datos», no como «calibrada», y de ahí no puede salir un pick.

Una lectura más sencilla se probó y se descartó: sacar la distribución de la escalera guardada de cada equipo (0,5 a 3,5) con la cola agrupada se aparta de la familia hasta 6,6 puntos en una mitad muy desigual.

## Lo que gana la ficha

Fichas reales de partidos del 26-dic, leídas a las 11:05 p. m. del 25 (hora de Colombia) con el paquete final de la rama y en solo lectura.

| Partido | Selecciones con precio | Con cifra antes | Con cifra ahora | Con error medido | Con cuota mínima |
|---|---|---|---|---|---|
| Newcastle – Manchester City | 482 | 402 | 452 | 460 → 516 | 451 → 507 |
| Rotherham – Rochdale | 331 | 281 | 325 | 420 → 470 | 404 → 454 |
| Aldershot Town – Woking | 404 | 241 | 288 | 248 → 300 | 237 → 289 |

Una fila de ejemplo, el Manchester City −0,5 al descanso: mejor cuota 2,40 (cinco casas), mercado 39,5 %, PrediGol 31,5 %, error medido 1,24 puntos, cuota propia 3,18, cuota mínima 3,31. Clase «con datos», sin calibrar. La cuota que se ofrece queda por debajo de la mínima: no hay valor, y la ficha lo dice.

## Lo que sigue sin cifra

En el Newcastle – Manchester City quedan 30 de 482: córners de la 1.ª mitad (18) y tiros y tiros a puerta (12).

- **Córners de cada mitad.** No salen de los córners del partido sin un reparto medido. Ese reparto ya está medido (26-dic, 8.136 partidos de 79 competiciones con los córners de las dos mitades): el 46,9 % de los córners de un partido cae en la 1.ª mitad, igual en todas las competiciones y estable semana a semana. Va en el siguiente PR, con su error por línea.
- **Tiros y tiros a puerta.** Van el 3-ene, con su propio modelo y su propia medición.

## Dónde está

- `backend/src/fbi/market/half_goals.py`: la aritmética (pura, sin base de datos).
- `backend/src/fbi/api/services/market_sheet.py`: `half_estimate`, que la ficha llama para cada línea con precio y para la escalera sin precio.
- Pruebas: `backend/tests/unit/test_half_markets_ia562.py` y `backend/tests/integration/test_half_markets_ia562.py`.
- Para verlo: `python -m scripts.ia_market_sheet show --fixture ID` (solo lectura).

## Lo que no cambia

- Nada de lo que decide: los picks, las decisiones en sombra de las familias y el paquete de los agentes no leen la ficha.
- Las familias, sus versiones y lo que guardan.
- El estado de estos mercados en el catálogo (`necesita_datos`): la ficha lo lee y no lo edita.
