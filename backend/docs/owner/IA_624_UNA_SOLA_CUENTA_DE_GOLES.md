# IA-624 · Una sola cuenta de goles: también «ambos marcan»

**Estado (28-dic-2026): construido. Sin migración y sin interruptor nuevo: cambia lo que dice `FBI_READER_LINES`, que se enciende para los lectores el 28-dic. Con él apagado, todo sigue como hoy.**

## Qué pasaba

El pronóstico de un partido dice tres cosas: quién gana, si hay más de 2,5 goles y si marcan los dos. Cada una se corregía por su lado, con su propia cuota.

La de «ambos marcan» deja de valer a las seis horas; las otras dos, a los cuatro días. Así que, en los días previos, la página decía el resultado y los goles con cuota, y «ambos marcan» sin ella. Dos consecuencias:

- **Saltaba.** Medido en 1.095 partidos: entre unas horas antes y el saque cambiaba 5 puntos o más en 37 de cada 100, y 10 o más en 8 de cada 100.
- **Podía contradecir a las otras dos.** Swindon – Exeter, 28-dic: «más de 2,5 goles, 54 %» y «ambos marcan, 43 %». Con ese resultado y esos goles, lo que cuadra es un 58 %. En uno de cada veinte partidos no existía ninguna cuenta de goles que dijera las tres, y entonces ninguna otra cuota de goles llevaba probabilidad: en ese partido, 88 de 682.

## Qué cambia

**Todo lo que se apuesta sobre los goles sale de una sola cuenta: la que dice el resultado y el total.** «Ambos marcan» es una suma sobre ella, como el marcador exacto o el hándicap.

- Vale cuando el resultado y el total llevan cuota de casas. Donde ninguna casa cotiza el partido, «ambos marcan» sigue con su corrección por liga (IA-617).
- Cambia en todas partes a la vez: el pronóstico, «Mercados», la crónica y la polla leen la misma cifra.
- «Cómo le va a PrediGol» califica la cifra que la página dice.

## Medido

5.221 partidos ya jugados, del 23-oct al 25-dic, con el pronóstico que estaba en vigor al empezar:

| «Ambos marcan» | Dijimos | Ocurrió | Distancia por tramos |
|---|---|---|---|
| De la cuenta de goles, 5.221 partidos | 55,7 % | 55,6 % | 1,3 puntos |
| De la cuenta de goles, 4.364 partidos que tenían también la suya | 55,5 % | 55,9 % | 1,3 puntos |
| Con su propia cuota, los mismos 4.364 | 54,3 % | 55,9 % | 1,8 puntos |

Las dos aciertan lo mismo: la diferencia es de 0,1 milésimas por partido, con un margen de entre −1,8 y +1,6. En el marcador exacto, que resume toda la cuenta, también (−1,1 milésimas, error 1,6).

Con la cuenta nueva y 857 partidos más, **960 de 1.001 líneas pasan su prueba** (antes, 953 de 1.000):

| Entran | Dijimos | Ocurrió |
|---|---|---|
| Más o menos de 1 gol del local | 68,5 % | 68,6 % |
| Más o menos de 1 gol del visitante | 57,5 % | 57,2 % |
| Empate y ambos marcan | 17,0 % | 17,9 % |
| Local y más de 1,5 goles | 36,1 % | 35,0 % |
| Local con 1 gol exacto | 31,4 % | 32,2 % |
| Goles del local, impar | 47,2 % | 48,1 % |
| 1-1 al descanso | 10,7 % | 11,8 % |

| Salen | Dijimos | Ocurrió |
|---|---|---|
| Quién gana la segunda mitad: el empate | 33,9 % | 32,0 % |

Ese mercado y su doble oportunidad se quedan sin porcentaje hasta que pasen. Pasan desde IA-628, con el reparto de los goles entre las dos mitades medido de nuevo.

## Volver atrás

`predigolctl switch off FBI_READER_LINES` deja el pronóstico y «Mercados» como estaban. Volver solo a las tres cifras por separado es revertir este PR.

## Dónde está

- `src/fbi/forecasting/score_matrix.py`: `RESULT_AND_TOTAL`, `nearest` y `stating` con los mercados que se les pidan, y `both_score_many`, para muchos partidos a la vez.
- `src/fbi/api/services/reader_lines.py`: `whole_match`, la cuenta de goles de un partido.
- `src/fbi/api/services/forecast.py`: `both_from_the_goals`, dentro de `stated_rows`, de donde leen todos.
- `src/fbi/api/services/transparency.py`: `both_as_told`.
- `src/fbi/market/reader_lines.json`: medido de nuevo el 28-dic con `scripts/ia_reader_lines.py`. Ahora mide también «ambos marcan» y usa todo partido con el resultado y el total calibrados.
- AD-B13 (`proto-ad-b13-v1`) seguirá contando su muestra. Un PASA ya no haría falta para el lector.
